"""Unified conversation intelligence service for lead qualification & sentiment storage."""

from decimal import Decimal
import uuid
from typing import List, Optional, Tuple

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.base import LLMProvider
from app.ai.exceptions import LLMResponseError
from app.ai.provider import get_llm_provider
from app.ai.schemas import LLMGenerationConfig
from app.core.config import Settings, settings
from app.core.logging import logger
from app.intelligence.lead_scorer import score_lead_signals
from app.intelligence.prompts import CONVERSATION_INTELLIGENCE_SYSTEM_PROMPT
from app.intelligence.schemas import (
    ConversationIntelligencePayload,
    LeadQualificationResult,
    SentimentSummaryResponse,
)
from app.models.call_summary import CallSummary
from app.models.enums import MessageRole
from app.models.lead import Lead
from app.models.message import Message


class ConversationIntelligenceService:
    """Analyzes conversations once for both qualification signals and sentiment, then persists."""

    def __init__(
        self,
        provider: Optional[LLMProvider] = None,
        active_settings: Optional[Settings] = None,
    ) -> None:
        self._settings = active_settings or settings
        self._provider = provider

    def _resolve_provider(self) -> LLMProvider:
        if self._provider is not None:
            return self._provider
        return get_llm_provider(self._settings)

    def _format_transcript(self, messages: List[Message]) -> str:
        lines: List[str] = []
        for msg in messages:
            if msg.role == MessageRole.USER:
                lines.append(f"Customer: {msg.content}")
            elif msg.role == MessageRole.ASSISTANT:
                lines.append(f"Assistant: {msg.content}")
        return "\n".join(lines)

    def analyze_and_persist(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
        conversation_id: uuid.UUID,
        messages: List[Message],
    ) -> Tuple[LeadQualificationResult, SentimentSummaryResponse]:
        """Run single-pass structured analysis and store Lead & CallSummary in PostgreSQL."""
        transcript = self._format_transcript(messages)
        provider = self._resolve_provider()
        config = LLMGenerationConfig(
            model=self._settings.LLM_MODEL,
            temperature=0.1,
            max_output_tokens=self._settings.LLM_MAX_OUTPUT_TOKENS,
            timeout_seconds=self._settings.LLM_TIMEOUT_SECONDS,
        )

        raw_json = provider.generate_structured_json(
            system_prompt=CONVERSATION_INTELLIGENCE_SYSTEM_PROMPT,
            user_prompt=f"Analyze this sales conversation transcript:\n\n{transcript}",
            response_schema=ConversationIntelligencePayload,
            config=config,
        )

        try:
            parsed = ConversationIntelligencePayload.model_validate_json(raw_json)
        except ValidationError as exc:
            logger.warning(
                "Malformed conversation intelligence output | conv=%s",
                conversation_id,
            )
            raise LLMResponseError(
                "Conversation intelligence returned malformed structured output.",
                provider=provider.provider_name,
                conversation_id=str(conversation_id),
            ) from exc

        signals = parsed.qualification
        sentiment_data = parsed.sentiment

        score, classification, breakdown, reasons, missing = score_lead_signals(signals)

        # Upsert Lead linked to this conversation & customer within the same tenant
        lead = db.scalar(
            select(Lead).where(
                Lead.tenant_id == tenant_id,
                Lead.customer_id == customer_id,
                Lead.source_conversation_id == conversation_id,
            )
        )
        budget_dec = (
            Decimal(str(round(signals.budget_amount, 2)))
            if signals.budget_amount is not None
            else None
        )
        if lead is None:
            lead = Lead(
                tenant_id=tenant_id,
                customer_id=customer_id,
                source_conversation_id=conversation_id,
                status=classification,
                score=score,
                company_size=signals.company_size,
                budget=budget_dec,
                product_interest=signals.product_interest,
                current_solution=signals.current_solution,
                purchase_timeline=signals.purchase_timeline,
                purchase_intent=signals.purchase_intention_summary,
                business_requirements=signals.business_requirements,
                scoring_breakdown=breakdown.model_dump(),
                missing_information=missing,
                qualification_reason=" ".join(reasons),
            )
            db.add(lead)
        else:
            lead.status = classification
            lead.score = score
            lead.company_size = signals.company_size
            lead.budget = budget_dec
            lead.product_interest = signals.product_interest
            lead.current_solution = signals.current_solution
            lead.purchase_timeline = signals.purchase_timeline
            lead.purchase_intent = signals.purchase_intention_summary
            lead.business_requirements = signals.business_requirements
            lead.scoring_breakdown = breakdown.model_dump()
            lead.missing_information = missing
            lead.qualification_reason = " ".join(reasons)

        # Upsert CallSummary with sentiment analysis results (1:1 with conversation)
        call_summary = db.scalar(
            select(CallSummary).where(
                CallSummary.tenant_id == tenant_id,
                CallSummary.conversation_id == conversation_id,
            )
        )
        if call_summary is None:
            call_summary = CallSummary(
                tenant_id=tenant_id,
                conversation_id=conversation_id,
                summary=sentiment_data.summary,
                sentiment=sentiment_data.sentiment.value,
                frustration=sentiment_data.frustration,
                urgency=sentiment_data.urgency.value,
                buying_interest=sentiment_data.buying_interest.value,
                objections=sentiment_data.objections,
                human_handoff_required=sentiment_data.human_handoff_required,
                key_requirements=signals.business_requirements,
                recommended_action=sentiment_data.recommended_action,
            )
            db.add(call_summary)
        else:
            call_summary.summary = sentiment_data.summary
            call_summary.sentiment = sentiment_data.sentiment.value
            call_summary.frustration = sentiment_data.frustration
            call_summary.urgency = sentiment_data.urgency.value
            call_summary.buying_interest = sentiment_data.buying_interest.value
            call_summary.objections = sentiment_data.objections
            call_summary.human_handoff_required = sentiment_data.human_handoff_required
            call_summary.key_requirements = signals.business_requirements
            call_summary.recommended_action = sentiment_data.recommended_action

        db.commit()
        db.refresh(lead)
        db.refresh(call_summary)

        logger.info(
            "Saved lead qualification & sentiment | conv=%s | score=%d (%s) | sentiment=%s | handoff=%s",
            conversation_id,
            score,
            classification.value,
            sentiment_data.sentiment.value,
            sentiment_data.human_handoff_required,
        )

        lead_result = LeadQualificationResult(
            lead_id=lead.id,
            customer_id=customer_id,
            score=score,
            classification=classification,
            scoring_factors=breakdown,
            qualification_reasons=reasons,
            missing_information=missing,
            extracted_fields=signals,
        )
        sentiment_result = SentimentSummaryResponse(
            summary_id=call_summary.id,
            conversation_id=conversation_id,
            sentiment=sentiment_data.sentiment,
            frustration=sentiment_data.frustration,
            urgency=sentiment_data.urgency,
            buying_interest=sentiment_data.buying_interest,
            objections=sentiment_data.objections,
            human_handoff_required=sentiment_data.human_handoff_required,
            summary=sentiment_data.summary,
            recommended_action=sentiment_data.recommended_action,
        )
        return lead_result, sentiment_result


def get_intelligence_service() -> ConversationIntelligenceService:
    """FastAPI dependency factory for ConversationIntelligenceService."""
    return ConversationIntelligenceService()
