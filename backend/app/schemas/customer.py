"""Pydantic schemas for the development demo customer endpoints."""

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class DemoCustomerCreate(BaseModel):
    """Request schema for creating a customer inside the development demo tenant."""

    full_name: str = Field(
        ...,
        min_length=2,
        max_length=150,
        examples=["Rahul Sharma"],
        description="Customer full name.",
    )
    email: EmailStr = Field(
        ...,
        examples=["rahul@example.com"],
        description="Customer email address (unique per tenant).",
    )
    phone_number: Optional[str] = Field(
        default=None,
        min_length=7,
        max_length=30,
        examples=["9876543210"],
        description="Optional contact phone number.",
    )
    company_name: Optional[str] = Field(
        default=None,
        max_length=150,
        examples=["ABC Technologies"],
        description="Optional company or organization name.",
    )
    company_size: Optional[str] = Field(
        default=None,
        max_length=50,
        examples=["51-200"],
        description="Optional company headcount bracket.",
    )
    source: Optional[str] = Field(
        default="demo_api",
        max_length=80,
        examples=["web_form"],
        description="Acquisition source label.",
    )

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        """Trim surrounding whitespace and reject blank-only names."""
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("full_name must contain at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Normalize email to lowercase for consistent uniqueness checks."""
        return str(value).strip().lower()

    @field_validator("phone_number", "company_name", "company_size", "source")
    @classmethod
    def normalize_optional_fields(cls, value: Optional[str]) -> Optional[str]:
        """Strip whitespace and convert empty strings to None."""
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class DemoCustomerResponse(BaseModel):
    """Response schema representing a persisted customer record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    full_name: str
    email: Optional[str] = None
    phone_number: Optional[str] = None
    company_name: Optional[str] = None
    company_size: Optional[str] = None
    source: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class DemoCustomerListResponse(BaseModel):
    """Response schema for listing tenant-scoped demo customers."""

    tenant_slug: str
    count: int
    customers: List[DemoCustomerResponse]
