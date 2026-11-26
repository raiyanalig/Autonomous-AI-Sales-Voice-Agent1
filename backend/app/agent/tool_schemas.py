"""Validated Pydantic input schemas for all agentic CRM and scheduling tools."""

from datetime import datetime
import uuid
from typing import Optional

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import AppointmentStatus, LeadStatus


class SearchCustomerInput(BaseModel):
    """Search existing customers within the current tenant."""

    query: Optional[str] = Field(default=None, max_length=150)
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = Field(default=None, max_length=30)


class CreateCustomerInput(BaseModel):
    """Create a new customer profile in CRM."""

    full_name: str = Field(..., min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = Field(default=None, min_length=7, max_length=30)
    company_name: Optional[str] = Field(default=None, max_length=150)
    company_size: Optional[str] = Field(default=None, max_length=50)
    source: Optional[str] = Field(default="ai_agent", max_length=80)


class UpdateCustomerInput(BaseModel):
    """Update an existing customer's CRM fields (defaults to current chat customer if omitted)."""

    customer_id: Optional[uuid.UUID] = None
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = Field(default=None, min_length=7, max_length=30)
    company_name: Optional[str] = Field(default=None, max_length=150)
    company_size: Optional[str] = Field(default=None, max_length=50)


class GetLeadDetailsInput(BaseModel):
    """Retrieve CRM lead qualification details for a customer or lead ID."""

    customer_id: Optional[uuid.UUID] = None
    lead_id: Optional[uuid.UUID] = None


class UpdateLeadInput(BaseModel):
    """Update lead classification, score, or qualification fields."""

    customer_id: Optional[uuid.UUID] = None
    lead_id: Optional[uuid.UUID] = None
    status: Optional[LeadStatus] = None
    score: Optional[int] = Field(default=None, ge=0, le=100)
    company_size: Optional[int] = Field(default=None, ge=1, le=10_000_000)
    budget: Optional[float] = Field(default=None, ge=0.0)
    product_interest: Optional[str] = Field(default=None, max_length=150)
    current_solution: Optional[str] = Field(default=None, max_length=150)
    purchase_timeline: Optional[str] = Field(default=None, max_length=100)
    purchase_intent: Optional[str] = Field(default=None, max_length=255)
    qualification_reason: Optional[str] = Field(default=None, max_length=1000)


class CheckAvailabilityInput(BaseModel):
    """Check representative calendar availability for a proposed UTC time slot."""

    start_time: datetime = Field(
        ...,
        description="Timezone-aware ISO-8601 start time (e.g., 2026-11-27T11:00:00Z).",
    )
    end_time: Optional[datetime] = None
    duration_minutes: int = Field(default=30, ge=15, le=180)
    assigned_user_id: Optional[uuid.UUID] = None


class BookAppointmentInput(BaseModel):
    """Book a confirmed appointment only after the customer explicitly confirms."""

    customer_id: Optional[uuid.UUID] = None
    title: str = Field(..., min_length=2, max_length=200)
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_minutes: int = Field(default=30, ge=15, le=180)
    assigned_user_id: Optional[uuid.UUID] = None
    description: Optional[str] = Field(default=None, max_length=2000)
    idempotency_key: Optional[str] = Field(default=None, min_length=1, max_length=128)
    customer_confirmed: bool = Field(
        default=False,
        description="Must be true ONLY after customer explicitly confirms the date and time.",
    )


class GetAppointmentDetailsInput(BaseModel):
    """Fetch a specific appointment or list appointments for the current customer."""

    appointment_id: Optional[uuid.UUID] = None
    customer_id: Optional[uuid.UUID] = None


class RescheduleAppointmentInput(BaseModel):
    """Reschedule or cancel an existing tenant-owned appointment."""

    appointment_id: uuid.UUID
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    status: Optional[AppointmentStatus] = None
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)


class EscalateToHumanInput(BaseModel):
    """Escalate the active conversation for human specialist follow-up."""

    conversation_id: Optional[uuid.UUID] = None
    reason: str = Field(..., min_length=3, max_length=500)
