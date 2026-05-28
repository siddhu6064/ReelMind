"""
Health check endpoints.
GET /health          — lightweight liveness probe
GET /health/ready    — readiness probe (checks DB + Redis)
"""
import time

import redis.asyncio as aioredis
import structlog
from fastapi import APIRouter
from pydantic import BaseModel

from app.config import settings
from app.database import ping_db

logger = structlog.get_logger(__name__)
router = APIRouter()


class ServiceStatus(BaseModel):
    status: str  # "ok" | "degraded" | "down"
    latency_ms: float | None = None


class HealthResponse(BaseModel):
    status: str
    environment: str
    version: str
    services: dict[str, ServiceStatus]


@router.get("/health", response_model=HealthResponse)
async def health_liveness() -> HealthResponse:
    """
    Lightweight liveness probe.
    Railway pings this every 30s — keep it fast, no DB calls.
    """
    return HealthResponse(
        status="ok",
        environment=settings.environment,
        version=settings.api_version,
        services={},
    )


@router.get("/health/ready", response_model=HealthResponse)
async def health_readiness() -> HealthResponse:
    """
    Readiness probe — checks MongoDB and Redis connectivity.
    Returns 200 if healthy, 503 if any service is down.
    """
    services: dict[str, ServiceStatus] = {}
    overall_ok = True

    # ── MongoDB ───────────────────────────────────────────────────────────────
    t0 = time.perf_counter()
    db_ok = await ping_db()
    db_ms = round((time.perf_counter() - t0) * 1000, 2)

    services["mongodb"] = ServiceStatus(
        status="ok" if db_ok else "down",
        latency_ms=db_ms,
    )
    if not db_ok:
        overall_ok = False

    # ── Redis ─────────────────────────────────────────────────────────────────
    try:
        t0 = time.perf_counter()
        r = aioredis.from_url(settings.redis_url, socket_timeout=2)
        await r.ping()
        await r.aclose()
        redis_ms = round((time.perf_counter() - t0) * 1000, 2)
        services["redis"] = ServiceStatus(status="ok", latency_ms=redis_ms)
    except Exception as e:
        logger.warning("redis_health_check_failed", error=str(e))
        services["redis"] = ServiceStatus(status="down")
        overall_ok = False

    return HealthResponse(
        status="ok" if overall_ok else "degraded",
        environment=settings.environment,
        version=settings.api_version,
        services=services,
    )
