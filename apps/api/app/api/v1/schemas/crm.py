"""Request and response contracts for the CRM endpoints."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.db.models.activity import ActivityType
from app.db.models.contact import PreferredLanguage
from app.db.models.lead import LeadPriority, LeadSource, LeadStage


class Page[T](BaseModel):
    """Simple offset pagination envelope."""

    items: list[T]
    total: int
    limit: int
    offset: int


# --------------------------------------------------------------------- company
class CompanyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    website: str | None = Field(default=None, max_length=255)
    industry: str | None = Field(default=None, max_length=100)


class CompanyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    website: str | None = Field(default=None, max_length=255)
    industry: str | None = Field(default=None, max_length=100)


class CompanyResponse(BaseModel):
    id: UUID
    name: str
    website: str | None
    industry: str | None
    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------- contact
class ContactCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    job_title: str | None = Field(default=None, max_length=120)
    company_id: UUID | None = None
    preferred_language: PreferredLanguage = PreferredLanguage.ENGLISH


class ContactUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    job_title: str | None = Field(default=None, max_length=120)
    company_id: UUID | None = None
    preferred_language: PreferredLanguage | None = None


class ContactResponse(BaseModel):
    id: UUID
    full_name: str
    email: str | None
    phone: str | None
    job_title: str | None
    company_id: UUID | None
    company_name: str | None
    preferred_language: PreferredLanguage
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------------------ lead
class LeadCreate(BaseModel):
    contact_id: UUID
    company_id: UUID | None = None
    title: str = Field(min_length=1, max_length=200)
    source: LeadSource = LeadSource.OTHER
    priority: LeadPriority = LeadPriority.MEDIUM
    stage: LeadStage = LeadStage.NEW
    assigned_membership_id: UUID | None = None
    estimated_value: float | None = Field(default=None, ge=0, le=999_999_999.99)


class LeadUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    contact_id: UUID | None = None
    company_id: UUID | None = None
    source: LeadSource | None = None
    priority: LeadPriority | None = None
    estimated_value: float | None = Field(default=None, ge=0, le=999_999_999.99)


class LeadStageUpdate(BaseModel):
    stage: LeadStage


class LeadAssignmentUpdate(BaseModel):
    assigned_membership_id: UUID | None = None


class LeadResponse(BaseModel):
    id: UUID
    contact_id: UUID
    contact_name: str
    company_id: UUID | None
    company_name: str | None
    title: str
    source: LeadSource
    priority: LeadPriority
    stage: LeadStage
    assigned_membership_id: UUID | None
    assignee_name: str | None
    estimated_value: float | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


# -------------------------------------------------------------------- activity
class ActivityCreate(BaseModel):
    activity_type: ActivityType
    subject: str = Field(min_length=1, max_length=200)
    description: str | None = None
    due_date: datetime | None = None


class ActivityResponse(BaseModel):
    id: UUID
    lead_id: UUID
    activity_type: ActivityType
    subject: str
    description: str | None
    due_date: datetime | None
    created_at: datetime
    updated_at: datetime


# -------------------------------------------------------------------- overview
class StageSummary(BaseModel):
    stage: LeadStage
    label: str
    count: int
    value: float


class PipelineStage(BaseModel):
    stage: LeadStage
    label: str
    order: int


class RecentActivity(BaseModel):
    id: UUID
    lead_id: UUID
    lead_title: str
    activity_type: ActivityType
    subject: str
    created_at: datetime


class OverviewResponse(BaseModel):
    companies: int
    contacts: int
    leads_total: int
    leads_open: int
    leads_archived: int
    pipeline_value: float
    stages: list[StageSummary]
    recent_activities: list[RecentActivity]
