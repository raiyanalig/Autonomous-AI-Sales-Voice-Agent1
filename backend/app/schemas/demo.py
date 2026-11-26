"""Schemas demonstrating Pydantic request and response validation."""

from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


class DemoValidationRequest(BaseModel):
    """Input model demonstrating required, optional, typed, and constrained fields."""

    name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        examples=["Rahul"],
        description="Full name (2-100 non-whitespace characters).",
    )
    email: EmailStr = Field(
        ...,
        examples=["rahul@example.com"],
        description="Valid email address.",
    )
    age: int = Field(
        ...,
        ge=18,
        le=120,
        examples=[22],
        description="Age in years (must be between 18 and 120).",
    )
    company: Optional[str] = Field(
        default=None,
        max_length=120,
        examples=["Acme Corp"],
        description="Optional company name.",
    )
    role: Optional[str] = Field(
        default=None,
        max_length=80,
        examples=["Sales Manager"],
        description="Optional job title.",
    )

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        """Trim surrounding whitespace and reject blank-only names."""
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Name must contain at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("company", "role")
    @classmethod
    def normalize_optional_text(cls, value: Optional[str]) -> Optional[str]:
        """Convert whitespace-only optional strings to None."""
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class DemoValidationResponse(BaseModel):
    """Structured response returned when DemoValidationRequest succeeds."""

    valid: bool = Field(default=True, description="Indicates the payload passed validation.")
    message: str = Field(
        ...,
        examples=["Payload validated successfully."],
        description="Human-readable validation summary.",
    )
    validated_data: DemoValidationRequest = Field(
        ...,
        description="Normalized and validated input data (not persisted).",
    )
    request_id: Optional[str] = Field(
        default=None,
        description="Correlation ID associated with this request.",
    )
