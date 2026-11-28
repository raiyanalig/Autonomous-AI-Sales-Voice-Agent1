"""SalesPilot AI API application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.redis import close_redis_client
from app.db.session import dispose_engine
from app.middleware.request_id import RequestIDMiddleware

settings = get_settings()
configure_logging(settings)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Release pooled database and cache connections on shutdown.

    Startup deliberately does not fail when PostgreSQL or Redis is down:
    readiness reports the degraded state, while liveness stays independent.
    """
    yield
    await close_redis_client()
    await dispose_engine()


app = FastAPI(
    title=settings.app_name,
    description=(f"{settings.app_name}: autonomous AI sales voice agent and CRM backend."),
    version=settings.app_version,
    # Debug traceback responses are disabled in every environment: they would
    # bypass the standardized error envelope and expose internal detail to
    # clients. Diagnostics go to structured logs instead.
    debug=False,
    lifespan=lifespan,
)

# CORS is added before the request ID middleware so that request IDs are
# assigned to preflight responses too (the last added middleware is outermost).
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    # Refresh and CSRF cookies must travel between the web origin and the API.
    # Credentials are enabled only for the explicit origin allow-list above.
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Accept",
        "Content-Type",
        "X-Request-ID",
        "X-CSRF-Token",
        "Authorization",
    ],
    expose_headers=["X-Request-ID", "Retry-After"],
    max_age=600,
)
app.add_middleware(RequestIDMiddleware)
register_exception_handlers(app)
app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/", tags=["system"], summary="Service information")
async def read_root() -> dict[str, str]:
    """Return basic service identification for the running API."""
    return {
        "application": "SalesPilot AI",
        "service": "API",
        "status": "running",
        "version": settings.app_version,
    }
