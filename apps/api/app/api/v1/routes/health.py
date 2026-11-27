"""Health check endpoints.

Liveness reports that the process is running. Readiness reports that the
application is able to serve normal requests.

Only application-level readiness is checked at this stage. PostgreSQL, Redis,
Celery and other external dependencies are not integrated yet, so they are
deliberately not reported as healthy. Their checks are added to this module
when those services are implemented.
"""

from typing import Literal

from fastapi import APIRouter, status
from pydantic import BaseModel

from app.core.config import get_settings

SERVICE_NAME = "salespilot-api"

router = APIRouter(prefix="/health")


class LivenessResponse(BaseModel):
    """Response contract for the liveness probe."""

    status: Literal["ok"]
    service: str


class ReadinessChecks(BaseModel):
    """Checks performed by the readiness probe."""

    application: Literal["ready"]


class ReadinessResponse(BaseModel):
    """Response contract for the readiness probe."""

    status: Literal["ready"]
    service: str
    checks: ReadinessChecks


@router.get(
    "/live",
    status_code=status.HTTP_200_OK,
    summary="Liveness probe",
    description=(
        "Reports whether the API process is running and able to respond. "
        "No dependency checks are performed, so this must not be used to "
        "decide whether external services are available."
    ),
    response_description="The API process is alive.",
)
async def liveness() -> LivenessResponse:
    """Return liveness information for the running process."""
    return LivenessResponse(status="ok", service=SERVICE_NAME)


@router.get(
    "/ready",
    status_code=status.HTTP_200_OK,
    summary="Readiness probe",
    description=(
        "Reports whether the application is ready to accept normal requests. "
        "At present this checks application readiness and configuration "
        "availability only. External dependencies (PostgreSQL, Redis, Celery) "
        "are not integrated yet and are intentionally not reported as healthy; "
        "their checks will be added as those services are implemented."
    ),
    response_description="The application is ready to serve requests.",
)
async def readiness() -> ReadinessResponse:
    """Return readiness information for the application."""
    get_settings()
    return ReadinessResponse(
        status="ready",
        service=SERVICE_NAME,
        checks=ReadinessChecks(application="ready"),
    )
