"""FastAPI application factory, middleware wiring, and OpenAPI configuration."""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import v1_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger
from app.database.session import reset_engine
from app.middleware.request_id import RequestIDMiddleware


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Log application startup and shutdown lifecycle events."""
    logger.info(
        "Starting %s v%s (environment=%s, api_version=%s)",
        settings.APP_NAME,
        settings.APP_VERSION,
        settings.ENVIRONMENT,
        settings.API_VERSION,
    )
    yield
    reset_engine()
    logger.info("Shutting down %s", settings.APP_NAME)


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=settings.APP_DESCRIPTION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # Middleware runs in reverse registration order:
    # RequestIDMiddleware wraps CORSMiddleware so every response (including CORS preflight)
    # receives an X-Request-ID header and structured timing logs.
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
        allow_methods=settings.CORS_ALLOWED_METHODS,
        allow_headers=settings.CORS_ALLOWED_HEADERS,
        expose_headers=[settings.REQUEST_ID_HEADER],
    )
    application.add_middleware(RequestIDMiddleware)

    register_exception_handlers(application)
    application.include_router(v1_router, prefix=settings.API_V1_PREFIX)

    @application.get("/", tags=["Root"], summary="API Root")
    async def root() -> dict[str, str]:
        """Provide basic service discovery links for the API root."""
        return {
            "application": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "api_version": settings.API_VERSION,
            "health": f"{settings.API_V1_PREFIX}/health",
            "readiness": f"{settings.API_V1_PREFIX}/health/ready",
            "docs": "/docs",
        }

    return application


app = create_application()
