"""Health check endpoints.

Liveness reports that the process is running and never touches external
services. Readiness checks PostgreSQL and Redis with lightweight probes and
returns 503 when either dependency is unavailable.
"""

import asyncio
from typing import Literal

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from app.core.redis import check_redis_connection
from app.db.session import check_database_connection

SERVICE_NAME = "salespilot-api"

router = APIRouter(prefix="/health")


class LivenessResponse(BaseModel):
    """Response contract for the liveness probe."""

    status: Literal["ok"]
    service: str


class ReadinessChecks(BaseModel):
    """Dependency checks performed by the readiness probe."""

    database: Literal["ok", "unavailable"]
    redis: Literal["ok", "unavailable"]


class ReadinessResponse(BaseModel):
    """Response contract for the readiness probe."""

    status: Literal["ready", "not_ready"]
    service: str
    checks: ReadinessChecks


@router.get(
    "/live",
    status_code=status.HTTP_200_OK,
    summary="Liveness probe",
    description=(
        "Reports whether the API process is running and able to respond. "
        "No database or cache checks are performed; a dependency outage must "
        "not cause an orchestrator to restart a healthy process."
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
        "Reports whether the application can serve normal requests by checking "
        "PostgreSQL (SELECT 1) and Redis (PING). Returns 503 when a dependency "
        "is unavailable. Failure details stay in server logs; the response "
        "contains only safe status values."
    ),
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ReadinessResponse,
            "description": "One or more dependencies are unavailable.",
        }
    },
    response_description="The application is ready to serve requests.",
)
async def readiness(response: Response) -> ReadinessResponse:
    """Return readiness information for the application."""
    database_ok, redis_ok = await asyncio.gather(
        check_database_connection(),
        check_redis_connection(),
    )

    ready = database_ok and redis_ok
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if ready else "not_ready",
        service=SERVICE_NAME,
        checks=ReadinessChecks(
            database="ok" if database_ok else "unavailable",
            redis="ok" if redis_ok else "unavailable",
        ),
    )
