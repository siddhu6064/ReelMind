"""
Middleware stack for ReelMind API.
- RequestIDMiddleware       — X-Request-ID on every request/response
- StructuredLoggingMiddleware — structured JSON request logs
- RateLimitMiddleware       — per-user sliding window: 100 rpm free / 500 rpm pro
"""
import time, uuid
from collections import defaultdict, deque
from typing import Deque
import structlog
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

logger = structlog.get_logger(__name__)
_SKIP_LOG = {"/health", "/health/"}
_EXEMPT_RL = {"/health", "/health/", "/api/v1/billing/webhook", "/api/v1/billing/clerk"}
_windows: dict[str, deque] = defaultdict(deque)
_WINDOW = 60


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        rid = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        structlog.contextvars.bind_contextvars(request_id=rid)
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        structlog.contextvars.clear_contextvars()
        return response


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path in _SKIP_LOG:
            return await call_next(request)
        t0 = time.perf_counter()
        response = await call_next(request)
        ms = round((time.perf_counter() - t0) * 1000, 2)
        fn = logger.info if response.status_code < 400 else logger.warning
        fn("http_request", method=request.method, path=request.url.path, status=response.status_code, duration_ms=ms)
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Sliding-window rate limiter keyed on Clerk user ID.
    Free: 100 req/min. Pro: 500 req/min.
    Returns 429 with Retry-After header when exceeded.
    """
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path in _EXEMPT_RL:
            return await call_next(request)

        clerk_id = await self._clerk_id(request)
        if not clerk_id:
            return await call_next(request)

        limit = await self._limit(clerk_id)
        now = time.time()
        w = _windows[clerk_id]
        while w and w[0] < now - _WINDOW:
            w.popleft()

        if len(w) >= limit:
            retry = int(_WINDOW - (now - w[0])) + 1
            logger.warning("rate_limit_exceeded", clerk_id=clerk_id, count=len(w), limit=limit)
            return JSONResponse(
                status_code=429,
                content={"error": "RateLimitExceeded", "code": "RATE_LIMIT_EXCEEDED",
                         "message": f"Too many requests. Limit: {limit} per minute."},
                headers={"Retry-After": str(retry)},
            )

        w.append(now)
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, limit - len(w)))
        return response

    async def _clerk_id(self, request: Request) -> str | None:
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return None
        try:
            from app.auth import verify_jwt
            return verify_jwt(auth.removeprefix("Bearer ").strip()).get("sub")
        except Exception:
            return None

    async def _limit(self, clerk_id: str) -> int:
        from app.config import settings
        try:
            from app.models.user import UserDocument
            user = await UserDocument.find_one(UserDocument.clerk_id == clerk_id)
            if user and user.tier == "pro":
                return settings.rate_limit_pro_rpm
        except Exception:
            pass
        return settings.rate_limit_free_rpm
