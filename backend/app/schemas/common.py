"""Reusable common Pydantic schemas shared across API modules."""

from typing import Any, Optional

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    """Consistent error payload returned across API exception handlers."""

    error: str = Field(..., description="Machine-readable error identifier.")
    message: str = Field(..., description="Human-readable summary of the error.")
    status_code: int = Field(..., description="HTTP status code.")
    path: str = Field(..., description="Request path where the error occurred.")
    request_id: Optional[str] = Field(
        default=None,
        description="Correlation ID for tracing this request in server logs.",
    )
    details: Optional[Any] = Field(
        default=None,
        description="Optional structured validation details.",
    )


class DependencyStatus(BaseModel):
    """Status descriptor for an individual service dependency."""

    status: str = Field(
        ...,
        examples=["ok", "not_configured"],
        description="Current state of the dependency.",
    )
    detail: str = Field(..., description="Human-readable explanation of the check result.")
