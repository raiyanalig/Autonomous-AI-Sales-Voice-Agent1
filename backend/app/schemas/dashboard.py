"""Pydantic response schemas for Business Dashboard, Analytics, and Conversation Views."""

from datetime import datetime
import uuid
from typing import List, Optional

from pydantic import BaseModel

from app.models.enums import (
    AppointmentStatus,
    ConversationChannel,
    ConversationStatus,
    MessageRole,
)
from app.schemas.crm import CallSummaryResponse, CustomerDetailResponse


class LeadBreakdown(BaseModel):
    """Counts of CRM leads across qualification statuses."""

    hot: int = 0
    warm: int = 0
    cold: int = 0
    converted: int = 0
    lost: int = 0


class SentimentBreakdown(BaseModel):
    """Aggregated sentiment counts from generated CallSummary rows."""

    positive: int = 0
    neutral: int = 0
    negative: int = 0
    unknown: int = 0
    frustrated_count: int = 0


class RecentConversationItem(BaseModel):
    """Summary row for a conversation displayed in dashboard & conversations list."""

    id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    company_name: Optional[str] = None
    channel: ConversationChannel
    status: ConversationStatus
    language: Optional[str] = None
    escalated_to_human: bool = False
    message_count: int = 0
    has_summary: bool = False
    started_at: datetime
    ended_at: Optional[datetime] = None


class RecentAppointmentItem(BaseModel):
    """Summary row for an appointment displayed on the dashboard."""

    id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    title: str
    status: AppointmentStatus
    start_time: datetime
    end_time: datetime


class DashboardOverviewResponse(BaseModel):
    """Live PostgreSQL-backed KPI and recent activity payload for the React dashboard."""

    total_conversations: int
    voice_conversations: int
    web_conversations: int
    total_customers: int
    total_leads: int
    qualified_leads: int
    lead_breakdown: LeadBreakdown
    appointments_booked: int
    appointments_scheduled: int
    appointments_completed: int
    appointments_cancelled: int
    conversion_rate: float
    sentiment_breakdown: SentimentBreakdown
    recent_conversations: List[RecentConversationItem]
    recent_appointments: List[RecentAppointmentItem]
    latest_call_summaries: List[CallSummaryResponse]


class CustomerListResponse(BaseModel):
    """List of tenant-scoped CRM customers."""

    count: int
    customers: List[CustomerDetailResponse]


class ConversationMessageItem(BaseModel):
    """Single message turn returned inside conversation detail view."""

    id: uuid.UUID
    role: MessageRole
    content: str
    created_at: datetime


class ConversationListResponse(BaseModel):
    """List of tenant-scoped conversations."""

    count: int
    conversations: List[RecentConversationItem]


class ConversationDetailResponse(BaseModel):
    """Full conversation metadata, ordered transcript, and optional summary."""

    id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    company_name: Optional[str] = None
    channel: ConversationChannel
    status: ConversationStatus
    language: Optional[str] = None
    escalated_to_human: bool = False
    escalation_reason: Optional[str] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
    messages: List[ConversationMessageItem]
    call_summary: Optional[CallSummaryResponse] = None
