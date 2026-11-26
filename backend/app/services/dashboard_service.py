"""Tenant-scoped PostgreSQL aggregation services for Dashboard, Analytics, and Conversations."""

import uuid
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.appointment import Appointment
from app.models.call_summary import CallSummary
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.enums import (
    AppointmentStatus,
    ConversationChannel,
    LeadStatus,
    MessageRole,
)
from app.models.lead import Lead
from app.models.message import Message
from app.schemas.crm import CallSummaryResponse
from app.schemas.dashboard import (
    ConversationDetailResponse,
    ConversationMessageItem,
    DashboardOverviewResponse,
    LeadBreakdown,
    RecentAppointmentItem,
    RecentConversationItem,
    SentimentBreakdown,
)


def list_customers_for_crm(db: Session, *, tenant_id: uuid.UUID) -> List[Customer]:
    """Return all customers strictly scoped to the current tenant, newest first."""
    stmt = (
        select(Customer)
        .where(Customer.tenant_id == tenant_id)
        .order_by(Customer.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def list_conversations_with_details(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    limit: int = 50,
) -> List[RecentConversationItem]:
    """List conversations with customer names, message counts, and summary indicators."""
    stmt = (
        select(Conversation, Customer.full_name, Customer.company_name)
        .join(
            Customer,
            (Customer.tenant_id == Conversation.tenant_id)
            & (Customer.id == Conversation.customer_id),
        )
        .where(Conversation.tenant_id == tenant_id)
        .order_by(Conversation.started_at.desc())
        .limit(limit)
    )
    rows = db.execute(stmt).all()
    if not rows:
        return []

    conv_ids = [row[0].id for row in rows]
    msg_counts_rows = db.execute(
        select(Message.conversation_id, func.count(Message.id))
        .where(
            Message.tenant_id == tenant_id,
            Message.conversation_id.in_(conv_ids),
            Message.role.in_([MessageRole.USER, MessageRole.ASSISTANT]),
        )
        .group_by(Message.conversation_id)
    ).all()
    msg_counts = {cid: int(cnt) for cid, cnt in msg_counts_rows}

    summary_conv_ids = set(
        db.scalars(
            select(CallSummary.conversation_id).where(
                CallSummary.tenant_id == tenant_id,
                CallSummary.conversation_id.in_(conv_ids),
            )
        ).all()
    )

    items: List[RecentConversationItem] = []
    for conv, cust_name, company_name in rows:
        items.append(
            RecentConversationItem(
                id=conv.id,
                customer_id=conv.customer_id,
                customer_name=cust_name,
                company_name=company_name,
                channel=conv.channel,
                status=conv.status,
                language=conv.language,
                escalated_to_human=conv.escalated_to_human,
                message_count=msg_counts.get(conv.id, 0),
                has_summary=conv.id in summary_conv_ids,
                started_at=conv.started_at,
                ended_at=conv.ended_at,
            )
        )
    return items


def get_conversation_detail(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    conversation_id: uuid.UUID,
) -> ConversationDetailResponse:
    """Fetch a single tenant-owned conversation with ordered transcript and CallSummary."""
    row = db.execute(
        select(Conversation, Customer.full_name, Customer.company_name)
        .join(
            Customer,
            (Customer.tenant_id == Conversation.tenant_id)
            & (Customer.id == Conversation.customer_id),
        )
        .where(
            Conversation.tenant_id == tenant_id,
            Conversation.id == conversation_id,
        )
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found for the current tenant.",
        )

    conv, cust_name, company_name = row
    messages = list(
        db.scalars(
            select(Message)
            .where(
                Message.tenant_id == tenant_id,
                Message.conversation_id == conversation_id,
            )
            .order_by(Message.created_at.asc())
        ).all()
    )
    summary_row: Optional[CallSummary] = db.scalar(
        select(CallSummary).where(
            CallSummary.tenant_id == tenant_id,
            CallSummary.conversation_id == conversation_id,
        )
    )

    return ConversationDetailResponse(
        id=conv.id,
        customer_id=conv.customer_id,
        customer_name=cust_name,
        company_name=company_name,
        channel=conv.channel,
        status=conv.status,
        language=conv.language,
        escalated_to_human=conv.escalated_to_human,
        escalation_reason=conv.escalation_reason,
        started_at=conv.started_at,
        ended_at=conv.ended_at,
        messages=[
            ConversationMessageItem(
                id=m.id,
                role=m.role,
                content=m.content,
                created_at=m.created_at,
            )
            for m in messages
        ],
        call_summary=CallSummaryResponse.model_validate(summary_row) if summary_row else None,
    )


def build_dashboard_overview(db: Session, *, tenant_id: uuid.UUID) -> DashboardOverviewResponse:
    """Compute real-time CRM, conversation, sentiment, and booking KPIs from PostgreSQL."""
    total_conversations = int(
        db.scalar(
            select(func.count(Conversation.id)).where(Conversation.tenant_id == tenant_id)
        )
        or 0
    )
    voice_conversations = int(
        db.scalar(
            select(func.count(Conversation.id)).where(
                Conversation.tenant_id == tenant_id,
                Conversation.channel.in_([ConversationChannel.VOICE, ConversationChannel.TELEPHONE]),
            )
        )
        or 0
    )
    web_conversations = max(0, total_conversations - voice_conversations)

    total_customers = int(
        db.scalar(select(func.count(Customer.id)).where(Customer.tenant_id == tenant_id)) or 0
    )

    # Lead breakdown
    lead_counts_rows = db.execute(
        select(Lead.status, func.count(Lead.id))
        .where(Lead.tenant_id == tenant_id)
        .group_by(Lead.status)
    ).all()
    lead_map = {status_val: int(cnt) for status_val, cnt in lead_counts_rows}
    lead_breakdown = LeadBreakdown(
        hot=lead_map.get(LeadStatus.HOT, 0),
        warm=lead_map.get(LeadStatus.WARM, 0),
        cold=lead_map.get(LeadStatus.COLD, 0),
        converted=lead_map.get(LeadStatus.CONVERTED, 0),
        lost=lead_map.get(LeadStatus.LOST, 0),
    )
    total_leads = sum(lead_map.values())
    qualified_leads = lead_breakdown.hot + lead_breakdown.warm + lead_breakdown.converted

    # Appointment breakdown
    appt_counts_rows = db.execute(
        select(Appointment.status, func.count(Appointment.id))
        .where(Appointment.tenant_id == tenant_id)
        .group_by(Appointment.status)
    ).all()
    appt_map = {status_val: int(cnt) for status_val, cnt in appt_counts_rows}
    scheduled_count = appt_map.get(AppointmentStatus.SCHEDULED, 0)
    completed_count = appt_map.get(AppointmentStatus.COMPLETED, 0)
    cancelled_count = appt_map.get(AppointmentStatus.CANCELLED, 0)
    appointments_booked = scheduled_count + completed_count

    if total_conversations > 0:
        conversion_rate = round(
            min(100.0, (qualified_leads / total_conversations) * 100.0),
            1,
        )
    else:
        conversion_rate = 0.0

    # Sentiment breakdown from CallSummary
    summaries_all = list(
        db.scalars(
            select(CallSummary)
            .where(CallSummary.tenant_id == tenant_id)
            .order_by(CallSummary.created_at.desc())
        ).all()
    )
    pos = neu = neg = unk = frustrated = 0
    for s in summaries_all:
        sent = (s.sentiment or "").strip().upper()
        if sent == "POSITIVE":
            pos += 1
        elif sent == "NEUTRAL":
            neu += 1
        elif sent == "NEGATIVE":
            neg += 1
        else:
            unk += 1
        if s.frustration:
            frustrated += 1

    sentiment_breakdown = SentimentBreakdown(
        positive=pos,
        neutral=neu,
        negative=neg,
        unknown=unk,
        frustrated_count=frustrated,
    )

    recent_conversations = list_conversations_with_details(db, tenant_id=tenant_id, limit=8)

    recent_appt_rows = db.execute(
        select(Appointment, Customer.full_name)
        .join(
            Customer,
            (Customer.tenant_id == Appointment.tenant_id)
            & (Customer.id == Appointment.customer_id),
        )
        .where(Appointment.tenant_id == tenant_id)
        .order_by(Appointment.start_time.desc())
        .limit(8)
    ).all()
    recent_appointments = [
        RecentAppointmentItem(
            id=appt.id,
            customer_id=appt.customer_id,
            customer_name=cust_name,
            title=appt.title,
            status=appt.status,
            start_time=appt.start_time,
            end_time=appt.end_time,
        )
        for appt, cust_name in recent_appt_rows
    ]

    latest_call_summaries = [
        CallSummaryResponse.model_validate(item) for item in summaries_all[:8]
    ]

    return DashboardOverviewResponse(
        total_conversations=total_conversations,
        voice_conversations=voice_conversations,
        web_conversations=web_conversations,
        total_customers=total_customers,
        total_leads=total_leads,
        qualified_leads=qualified_leads,
        lead_breakdown=lead_breakdown,
        appointments_booked=appointments_booked,
        appointments_scheduled=scheduled_count,
        appointments_completed=completed_count,
        appointments_cancelled=cancelled_count,
        conversion_rate=conversion_rate,
        sentiment_breakdown=sentiment_breakdown,
        recent_conversations=recent_conversations,
        recent_appointments=recent_appointments,
        latest_call_summaries=latest_call_summaries,
    )
