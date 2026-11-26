"""Health and readiness check response schemas."""

from typing import Dict

from pydantic import BaseModel, Field

from app.schemas.common import DependencyStatus


class HealthResponse(BaseModel):
    """Schema returned by the liveness health check endpoint."""

    status: str = Field(..., examples=["healthy"], description="Current health state of the API.")
    application: str = Field(
        ...,
        examples=["SalesPilot AI"],
        description="Name of the running application.",
    )


class ReadinessResponse(BaseModel):
    """Schema returned by the readiness check endpoint."""

    status: str = Field(
        ...,
        examples=["ready"],
        description="Overall application readiness status.",
    )
    application: str = Field(
        ...,
        examples=["SalesPilot AI"],
        description="Name of the running application.",
    )
    environment: str = Field(
        ...,
        examples=["development"],
        description="Active runtime environment.",
    )
    api_version: str = Field(..., examples=["v1"], description="Active API version.")
    checks: Dict[str, DependencyStatus] = Field(
        ...,
        description="Explicit status of checked vs. planned infrastructure dependencies.",
    )
