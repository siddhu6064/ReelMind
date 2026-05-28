"""
ReelMind API — main FastAPI application.
Handles lifespan (DB connect/disconnect), middleware, CORS, and router registration.
"""
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import sentry_sdk
import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration

from app.config import settings
from app.database import close_db, connect_db
from app.exceptions import register_exception_handlers
from app.middleware import RequestIDMiddleware, StructuredLoggingMiddleware, RateLimitMiddleware
from app.routers import health, notes, collections, users, jobs, chat, notion, billing

# ── Logging setup ─────────────────────────────────────────────────────────────

def configure_logging() -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer()
            if settings.is_production
            else structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
    logging.basicConfig(
        format="%(message)s",
        level=logging.DEBUG if not settings.is_production else logging.INFO,
    )


# ── Sentry ────────────────────────────────────────────────────────────────────

def configure_sentry() -> None:
    if settings.sentry_dsn:
        sentry_sdk.init(
            dsn=settings.sentry_dsn,
            environment=settings.sentry_environment,
            traces_sample_rate=settings.sentry_traces_sample_rate,
            integrations=[
                FastApiIntegration(transaction_style="endpoint"),
                StarletteIntegration(transaction_style="endpoint"),
            ],
            send_default_pii=False,
        )


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    configure_logging()
    configure_sentry()

    logger = structlog.get_logger(__name__)
    logger.info("reelmind_starting", environment=settings.environment)

    await connect_db()
    logger.info("reelmind_ready")

    yield

    await close_db()
    logger.info("reelmind_shutdown")


# ── App factory ───────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    app = FastAPI(
        title="ReelMind API",
        description="AI-powered video note-taking — turn any video into structured knowledge",
        version=settings.api_version,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
        lifespan=lifespan,
    )

    # ── Middleware (order matters — outermost first) ──────────────────────────
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(StructuredLoggingMiddleware)

    if settings.is_production:
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=["api.reelmind.app", "*.railway.app"],
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    # ── Body size limit (10 MB — prevent abuse)
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    from starlette_compress import CompressMiddleware
    # Limit via uvicorn --limit-max-requests; set limit_concurrency in config
    # FastAPI/Starlette body limit via custom check in dependencies

    # ── Exception handlers ────────────────────────────────────────────────────
    register_exception_handlers(app)

    # ── Routers ───────────────────────────────────────────────────────────────
    prefix = f"/api/{settings.api_version}"

    app.include_router(health.router, tags=["health"])
    app.include_router(notes.router,       prefix=prefix, tags=["notes"])
    app.include_router(collections.router, prefix=prefix, tags=["collections"])
    app.include_router(users.router,       prefix=prefix, tags=["users"])
    app.include_router(jobs.router,        prefix=prefix, tags=["jobs"])
    app.include_router(chat.router,        prefix=prefix, tags=["chat"])
    app.include_router(notion.router,      prefix=prefix, tags=["notion"])
    app.include_router(billing.router,     prefix=prefix, tags=["billing"])

    return app


app = create_app()
