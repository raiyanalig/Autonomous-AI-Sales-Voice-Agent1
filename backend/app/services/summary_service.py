"""Human escalation and full conversation call summarisation service."""

from datetime import datetime, timezone
import json
import uuid
from typing import Optional

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.base import LLMProvider
from app.ai.provider import get_llm_provider
from app.ai.schemas import LLMGenerationConfig
from app.core.config import settings
from app.core.logging import logger
from app.models.appointment import Appointment
from app.models.audit_log import AuditLog
from app.models.call_summary import CallSummary
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.enums import MessageRole
from app.models.lead import Lead
from app.models.message import Message


class _SummaryNarrativePayload(BaseModel):
    summary: str = Field(..., min_length=1, max_length=1000)
    recommended_action: str = Field(..., min_length=1, max_length=255)


def escalate_conversation_to_human(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    conversation_id: uuid.UUID,
    reason: str,
) -> dict:
    """Persist human escalation status and reason without fabricating live transfer."""
    conversation = db.scalar(
        select(Conversation).where(
            Conversation.tenant_id == tenant_id,
            Conversation.id == conversation_id,
        )
    )
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found for the current tenant.",
        )

    now_utc = datetime.now(timezone.utc)
    conversation.escalated_to_human = True
    conversation.escalation_reason = reason.strip()[:500]
    conversation.escalated_at = now_utc

    summary = db.scalar(
        select(CallSummary).where(
            CallSummary.tenant_id == tenant_id,
            CallSummary.conversation_id == conversation.id,
        )
    )
    if summary is not None:
        summary.human_handoff_required = True

    db.add(
        AuditLog(
            tenant_id=tenant_id,
            user_id=None,
            action="ESCALATE_TO_HUMAN",
            entity_type="conversation",
            entity_id=conversation.id,
            details={"escalated_at": now_utc.isoformat()},
        )
    )
    db.commit()

    return {
        "escalated": True,
        "status": "ESCALATION_LOGGED",
        "conversation_id": str(conversation.id),
        "reason": conversation.escalation_reason,
        "escalated_at": now_utc.isoformat(),
        "note": (
            "Escalation recorded in CRM for human specialist follow-up. "
            "No live phone/chat transfer occurred because live transfer is not integrated."
        ),
    }


def generate_and_store_call_summary(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    conversation_id: uuid.UUID,
    llm_provider: Optional[LLMProvider] = None,
) -> CallSummary:
    """Assemble and store a complete CallSummary from conversation, lead, and appointment."""
    conversation = db.scalar(
        select(Conversation).where(
            Conversation.tenant_id == tenant_id,
            Conversation.id == conversation_id,
        )
    )
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found for the current tenant.",
        )

    customer = db.scalar(
        select(Customer).where(
            Customer.tenant_id == tenant_id,
            Customer.id == conversation.customer_id,
        )
    )
    messages = list(
        db.scalars(
            select(Message)
            .where(
                Message.tenant_id == tenant_id,
                Message.conversation_id == conversation.id,
                Message.role.in_([MessageRole.USER, MessageRole.ASSISTANT]),
            )
            .order_by(Message.created_at.asc())
        ).all()
    )
    lead = db.scalar(
        select(Lead)
        .where(
            Lead.tenant_id == tenant_id,
            Lead.customer_id == conversation.customer_id,
        )
        .order_by(Lead.updated_at.desc())
        .limit(1)
    )
    latest_appt = db.scalar(
        select(Appointment)
        .where(
            Appointment.tenant_id == tenant_id,
            Appointment.customer_id == conversation.customer_id,
        )
        .order_by(Appointment.created_at.desc())
        .limit(1)
    )

    existing_summary = db.scalar(
        select(CallSummary).where(
            CallSummary.tenant_id == tenant_id,
            CallSummary.conversation_id == conversation.id,
        )
    )

    transcript = "\n".join(
        f"{'Customer' if m.role == MessageRole.USER else 'Assistant'}: {m.content}"
        for m in messages
    )

    narrative_text = (
        existing_summary.summary
        if existing_summary is not None and existing_summary.summary
        else f"Conversation with {customer.full_name if customer else 'customer'} ({len(messages)} messages)."
    )
    recommended_action = (
        existing_summary.recommended_action
        if existing_summary is not None and existing_summary.recommended_action
        else ("Escalate to human specialist" if conversation.escalated_to_human else "Follow up with customer")
    )

    # Attempt crisp LLM narrative summary if provider is configured; gracefully fall back if unavailable.
    if transcript:
        try:
            provider = llm_provider or get_llm_provider(settings)
            raw = provider.generate_structured_json(
                system_prompt=(
                    "Summarize this sales conversation objectively in 1-2 sentences and "
                    "recommend the single clearest next CRM action. Return JSON: "
                    '{"summary": "...", "recommended_action": "..."}'
                ),
                user_prompt=transcript,
                response_schema=_SummaryNarrativePayload,
                config=LLMGenerationConfig(
                    model=settings.LLM_MODEL,
                    temperature=0.2,
                    max_output_tokens=256,
                    timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
                ),
            )
            parsed = _SummaryNarrativePayload.model_validate_json(raw)
            narrative_text = parsed.summary
            recommended_action = parsed.recommended_action
        except Exception as exc:
            logger.debug(
                "Using deterministic call summary fallback | conv=%s | reason=%s",
                conversation.id,
                type(exc).__name__,
            )

    customer_name = customer.full_name if customer else None
    company_name = customer.company_name if customer else None
    budget_info = (
        f"{lead.budget}" if lead is not None and lead.budget is not None else None
    )
    appt_status = (
        latest_appt.status.value if latest_appt is not None else "NOT_BOOKED"
    )

    if existing_summary is None:
        summary_obj = CallSummary(
            tenant_id=tenant_id,
            conversation_id=conversation.id,
            summary=narrative_text,
            customer_name=customer_name,
            company_name=company_name,
            product_interest=lead.product_interest if lead else None,
            budget_info=budget_info,
            purchase_intention=lead.purchase_intent if lead else None,
            lead_score=lead.score if lead else None,
            appointment_status=appt_status,
            sentiment="NEUTRAL",
            human_handoff_required=conversation.escalated_to_human,
            key_requirements=lead.business_requirements if lead else None,
            recommended_action=recommended_action,
        )
        db.add(summary_obj)
    else:
        summary_obj = existing_summary
        summary_obj.summary = narrative_text
        summary_obj.customer_name = customer_name
        summary_obj.company_name = company_name
        summary_obj.product_interest = lead.product_interest if lead else summary_obj.product_interest
        summary_obj.budget_info = budget_info or summary_obj.budget_info
        summary_obj.purchase_intention = lead.purchase_intent if lead else summary_obj.purchase_intention
        summary_obj.lead_score = lead.score if lead else summary_obj.lead_score
        summary_obj.appointment_status = appt_status
        summary_obj.human_handoff_required = bool(
            summary_obj.human_handoff_required or conversation.escalated_to_human
        )
        if lead is not None and lead.business_requirements:
            summary_obj.key_requirements = lead.business_requirements
        summary_obj.recommended_action = recommended_action

    db.commit()
    db.refresh(summary_obj)
    return summary_obj


def get_conversation_summary(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    conversation_id: uuid.UUID,
) -> CallSummary:
    """Return the persisted CallSummary for a tenant-owned conversation or raise 404."""
    summary = db.scalar(
        select(CallSummary).where(
            CallSummary.tenant_id == tenant_id,
            CallSummary.conversation_id == conversation_id,
        )
    )
    if summary is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Call summary not found for this conversation.",
        )
    return summary
