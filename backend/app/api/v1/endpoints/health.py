"""Health and readiness check API endpoints."""

from fastapi import APIRouter, status

from app.schemas.health import HealthResponse, ReadinessResponse
from app.services.health_service import get_health_status, get_readiness_status

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Check backend liveness",
    description="Returns the operational liveness status and application name for SalesPilot AI.",
)
async def health_check() -> HealthResponse:
    """Verify that the FastAPI backend process is running and responsive."""
    return get_health_status()


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    status_code=status.HTTP_200_OK,
    summary="Check application readiness",
    description=(
        "Reports configuration readiness and explicitly documents dependencies "
        "(such as PostgreSQL and AI services) that are not yet integrated."
    ),
)
async def readiness_check() -> ReadinessResponse:
    """Verify that the application is configured and report dependency status."""
    return get_readiness_status()
