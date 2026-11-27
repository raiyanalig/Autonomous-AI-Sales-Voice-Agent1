"""SalesPilot AI API application entry point."""

from fastapi import FastAPI

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.middleware.request_id import RequestIDMiddleware

settings = get_settings()
configure_logging(settings)

app = FastAPI(
    title=settings.app_name,
    description=(
        f"{settings.app_name}: autonomous AI sales voice agent and CRM backend."
    ),
    version=settings.app_version,
    # Debug traceback responses are disabled in every environment: they would
    # bypass the standardized error envelope and expose internal detail to
    # clients. Diagnostics go to structured logs instead.
    debug=False,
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
