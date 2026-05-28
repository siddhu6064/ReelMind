"""
Centralized exception handling for ReelMind API.
All errors return a consistent { error, code, message } JSON schema.
"""
from typing import Any

import structlog
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

logger = structlog.get_logger(__name__)


# ── Error response schema ─────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    error: str
    code: str
    message: str
    details: dict[str, Any] | None = None


def error_response(
    status_code: int,
    error: str,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(
            error=error,
            code=code,
            message=message,
            details=details,
        ).model_dump(exclude_none=True),
    )


# ── Custom exception classes ──────────────────────────────────────────────────

class ReelMindError(Exception):
    """Base exception for all ReelMind domain errors."""

    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details
        super().__init__(message)


class NotFoundError(ReelMindError):
    def __init__(self, resource: str, resource_id: str = "") -> None:
        super().__init__(
            message=f"{resource} not found",
            code="NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details={"resource": resource, "id": resource_id} if resource_id else None,
        )


class ForbiddenError(ReelMindError):
    def __init__(self, message: str = "Access denied") -> None:
        super().__init__(
            message=message,
            code="FORBIDDEN",
            status_code=status.HTTP_403_FORBIDDEN,
        )


class FreeTierLimitError(ReelMindError):
    def __init__(self, limit_type: str, limit: int) -> None:
        super().__init__(
            message=f"Free tier limit reached: {limit_type}",
            code="FREE_TIER_LIMIT",
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            details={"limit_type": limit_type, "limit": limit},
        )


class UnsupportedPlatformError(ReelMindError):
    def __init__(self, url: str) -> None:
        super().__init__(
            message="This video platform is not supported",
            code="UNSUPPORTED_PLATFORM",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details={"url": url},
        )


class ProcessingError(ReelMindError):
    def __init__(self, message: str, note_id: str = "") -> None:
        super().__init__(
            message=message,
            code="PROCESSING_ERROR",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details={"note_id": note_id} if note_id else None,
        )


class InvalidURLError(ReelMindError):
    def __init__(self, url: str) -> None:
        super().__init__(
            message="Invalid or unsupported video URL",
            code="INVALID_URL",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details={"url": url},
        )


# ── Exception handlers to register on FastAPI app ────────────────────────────

def register_exception_handlers(app: FastAPI) -> None:

    @app.exception_handler(ReelMindError)
    async def reelmind_error_handler(
        request: Request, exc: ReelMindError
    ) -> JSONResponse:
        # Only log 5xx errors as errors; 4xx as warnings
        if exc.status_code >= 500:
            logger.error(
                "reelmind_error",
                code=exc.code,
                message=exc.message,
                path=str(request.url),
            )
        else:
            logger.warning(
                "reelmind_client_error",
                code=exc.code,
                message=exc.message,
                path=str(request.url),
            )
        return error_response(
            status_code=exc.status_code,
            error=exc.__class__.__name__,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        logger.warning(
            "validation_error",
            path=str(request.url),
            errors=exc.errors(),
        )
        return error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error="ValidationError",
            code="VALIDATION_ERROR",
            message="Request validation failed",
            details={"errors": exc.errors()},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception(
            "unhandled_exception",
            path=str(request.url),
            error=str(exc),
            exc_info=exc,
        )
        return error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error="InternalServerError",
            code="INTERNAL_ERROR",
            message="An unexpected error occurred",
        )
