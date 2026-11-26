"""Pydantic schemas for CRM, Appointments, Escalation, and Call Summaries."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import AppointmentStatus, LeadStatus


class CustomerDetailResponse(BaseModel):
    """Detailed tenant-scoped customer record."""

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


class LeadDetailResponse(BaseModel):
    """Detailed tenant-scoped lead qualification record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    customer_id: uuid.UUID
    source_conversation_id: Optional[uuid.UUID] = None
    status: LeadStatus
    score: int
    company_size: Optional[int] = None
    budget: Optional[Decimal] = None
    product_interest: Optional[str] = None
    current_solution: Optional[str] = None
    purchase_timeline: Optional[str] = None
    purchase_intent: Optional[str] = None
    business_requirements: Optional[List[str]] = None
    scoring_breakdown: Optional[dict[str, int]] = None
    missing_information: Optional[List[str]] = None
    qualification_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class LeadListResponse(BaseModel):
    """List response for GET /api/v1/leads."""

    count: int
    leads: List[LeadDetailResponse]


class AvailabilityCheckRequest(BaseModel):
    """Request payload for checking appointment slot availability."""

    start_time: datetime = Field(
        ...,
        description="Timezone-aware start datetime to check (UTC preferred).",
    )
    end_time: Optional[datetime] = Field(
        default=None,
        description="Optional end datetime; defaults to start_time + duration_minutes.",
    )
    duration_minutes: int = Field(default=30, ge=15, le=180)
    assigned_user_id: Optional[uuid.UUID] = None


class TimeSlot(BaseModel):
    """Available candidate appointment slot in UTC."""

    start_time: datetime
    end_time: datetime


class AvailabilityCheckResponse(BaseModel):
    """Result of checking appointment availability for an assigned representative."""

    requested_start: datetime
    requested_end: datetime
    is_available: bool
    assigned_user_id: Optional[uuid.UUID] = None
    conflict_reason: Optional[str] = None
    available_slots: List[TimeSlot] = Field(default_factory=list)


class AppointmentCreateRequest(BaseModel):
    """Request payload for booking a confirmed appointment."""

    customer_id: uuid.UUID
    assigned_user_id: Optional[uuid.UUID] = None
    source_conversation_id: Optional[uuid.UUID] = None
    title: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_minutes: int = Field(default=30, ge=15, le=180)
    idempotency_key: Optional[str] = Field(default=None, min_length=1, max_length=128)
    confirmed: bool = Field(
        default=True,
        description="Explicit customer confirmation is required before booking.",
    )

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("title must have at least 2 non-whitespace characters.")
        return cleaned


class AppointmentUpdateRequest(BaseModel):
    """Request payload for rescheduling or cancelling an appointment."""

    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    status: Optional[AppointmentStatus] = None
    assigned_user_id: Optional[uuid.UUID] = None

    @model_validator(mode="after")
    def check_time_pair(self) -> "AppointmentUpdateRequest":
        if (self.start_time is None) != (self.end_time is None):
            raise ValueError("Both start_time and end_time must be provided when rescheduling.")
        return self


class AppointmentResponse(BaseModel):
    """Persisted appointment representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    customer_id: uuid.UUID
    assigned_user_id: Optional[uuid.UUID] = None
    source_conversation_id: Optional[uuid.UUID] = None
    idempotency_key: Optional[str] = None
    title: str
    description: Optional[str] = None
    start_time: datetime
    end_time: datetime
    status: AppointmentStatus
    created_at: datetime
    updated_at: datetime


class AppointmentListResponse(BaseModel):
    """List response for GET /api/v1/appointments."""

    count: int
    appointments: List[AppointmentResponse]


class CallSummaryResponse(BaseModel):
    """Comprehensive conversation summary returned by GET /conversations/{id}/summary."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    conversation_id: uuid.UUID
    customer_name: Optional[str] = None
    company_name: Optional[str] = None
    summary: str
    key_requirements: Optional[Any] = None
    product_interest: Optional[str] = None
    budget_info: Optional[str] = None
    purchase_intention: Optional[str] = None
    objections: Optional[List[str]] = None
    sentiment: Optional[str] = None
    frustration: Optional[bool] = None
    urgency: Optional[str] = None
    buying_interest: Optional[str] = None
    human_handoff_required: Optional[bool] = None
    lead_score: Optional[int] = None
    appointment_status: Optional[str] = None
    recommended_action: Optional[str] = None
    created_at: datetime
    updated_at: datetime
