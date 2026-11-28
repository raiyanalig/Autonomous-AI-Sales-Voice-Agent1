"""Request and response contracts for organization management."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.permissions import OrganizationRole
from app.db.models.organization import OrganizationStatus
from app.db.models.organization_membership import MembershipStatus


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    status: OrganizationStatus
    created_at: datetime
    updated_at: datetime
    membership_role: OrganizationRole


class UpdateOrganizationRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)


class MemberResponse(BaseModel):
    membership_id: UUID
    user_id: UUID
    full_name: str
    email: EmailStr
    role: OrganizationRole
    status: MembershipStatus
    created_at: datetime
    updated_at: datetime


class AddMemberRequest(BaseModel):
    email: EmailStr
    role: OrganizationRole = OrganizationRole.REPRESENTATIVE


class UpdateMemberRequest(BaseModel):
    role: OrganizationRole | None = None
    status: MembershipStatus | None = None
