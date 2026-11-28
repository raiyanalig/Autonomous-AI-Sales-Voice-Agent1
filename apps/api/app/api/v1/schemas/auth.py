"""Request and response contracts for authentication."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.permissions import OrganizationRole
from app.db.models.organization import OrganizationStatus
from app.db.models.organization_membership import MembershipStatus


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=1, max_length=1024)
    organization_name: str = Field(min_length=2, max_length=200)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=1024)


class SelectOrganizationRequest(BaseModel):
    organization_id: UUID


class UserResponse(BaseModel):
    """Public identity. Password hashes and normalized email never appear."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: EmailStr
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None


class MembershipSummary(BaseModel):
    """One organization the user belongs to."""

    organization_id: UUID
    organization_name: str
    organization_slug: str
    organization_status: OrganizationStatus
    role: OrganizationRole
    status: MembershipStatus


class AuthResponse(BaseModel):
    """Login, registration and organization-selection response."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse
    active_organization: MembershipSummary | None
    organizations: list[MembershipSummary]
    csrf_token: str


class MeResponse(BaseModel):
    user: UserResponse
    active_organization: MembershipSummary | None
    organizations: list[MembershipSummary]


class CsrfResponse(BaseModel):
    csrf_token: str


class StatusResponse(BaseModel):
    status: str
