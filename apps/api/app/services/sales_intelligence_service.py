"""Sales intelligence use cases: transcript persistence + lead scoring.

Persists call transcripts and their analysis to PostgreSQL (so results are not
lost when the transient voice-agent worker restarts), recomputes explainable
lead scores, and records score history. Tenant isolation is enforced by
PostgreSQL RLS via the transaction-local tenant context; this service adds the
representative's least-privilege visibility rule on top (same as activities).
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import CRMNotFoundError, PermissionDeniedError
from app.core.permissions import OrganizationRole
from app.db.models.activity import Activity
from app.db.models.lead import Lead
from app.db.models.organization_membership import OrganizationMembership
from app.db.models.sales_intelligence import CallAnalysis, LeadScore
from app.db.tenant import set_tenant_context
from app.db.transaction import atomic
from app.repositories.lead_repository import LeadRepository
from app.services.intelligence_analyzer import (
    analyze_transcript,
    assess_lead,
)

# How many recent call transcripts feed the lead score.
_LEAD_SCORE_TRANSCRIPT_LIMIT = 5


class SalesIntelligenceService:
    def __init__(self, session: AsyncSession, actor: OrganizationMembership) -> None:
        self._session = session
        self._actor = actor
        self._leads = LeadRepository(session)

    async def _visible_lead(self, lead_id: UUID) -> Lead:
        lead = await self._leads.get_by_id(lead_id)
        if lead is None:
            raise CRMNotFoundError()
        if (
            self._actor.role is OrganizationRole.REPRESENTATIVE
            and lead.assigned_membership_id != self._actor.id
        ):
            raise PermissionDeniedError("You can only analyse leads assigned to you.")
        return lead

    async def _verify_activity(self, lead_id: UUID, activity_id: UUID | None) -> None:
        if activity_id is None:
            return
        activity = await self._session.get(Activity, activity_id)
        if activity is None or activity.lead_id != lead_id:
            raise CRMNotFoundError()

    async def analyze_call(
        self,
        *,
        organization_id: UUID,
        lead_id: UUID,
        transcript: str,
        language: str = "en",
        activity_id: UUID | None = None,
    ) -> CallAnalysis:
        transcript = (transcript or "").strip()
        if not transcript:
            raise CRMNotFoundError("A non-empty transcript is required.")

        result = analyze_transcript(transcript, language)

        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            await self._visible_lead(lead_id)
            await self._verify_activity(lead_id, activity_id)

            analysis = CallAnalysis(
                organization_id=organization_id,
                lead_id=lead_id,
                activity_id=activity_id,
                language=result.language,
                transcript=transcript,
                summary=result.summary,
                sentiment=result.sentiment,
                intent=result.intent,
                objections=result.objections,
                buying_signals=result.buying_signals,
                action_items=result.action_items,
                next_steps=result.next_steps,
            )
            self._session.add(analysis)
            await self._session.flush()

            # A new call ends -> refresh the explainable score in the same txn.
            await self._recompute_score(organization_id=organization_id, lead_id=lead_id)

        return analysis

    async def reanalyze_lead(self, *, organization_id: UUID, lead_id: UUID) -> LeadScore:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            await self._visible_lead(lead_id)
            return await self._recompute_score(organization_id=organization_id, lead_id=lead_id)

    async def _recompute_score(self, *, organization_id: UUID, lead_id: UUID) -> LeadScore:
        lead = await self._leads.get_by_id(lead_id)
        if lead is None:
            raise CRMNotFoundError()

        transcripts = await self._recent_transcripts(
            lead_id=lead_id, limit=_LEAD_SCORE_TRANSCRIPT_LIMIT
        )
        transcript_text = "\n".join(t.transcript for t in transcripts) if transcripts else ""

        estimated = None if lead.estimated_value is None else int(lead.estimated_value)
        assessment = assess_lead(
            estimated_value=estimated,
            priority=lead.priority.value,
            stage=lead.stage.value,
            transcript_text=transcript_text,
        )

        snapshot = LeadScore(
            organization_id=organization_id,
            lead_id=lead_id,
            language="en",
            score=assessment.score,
            classification=assessment.classification,
            explanation=assessment.explanation,
            signals=assessment.signals,
            factors=assessment.factors,
        )
        self._session.add(snapshot)
        await self._session.flush()
        return snapshot

    async def _recent_transcripts(self, *, lead_id: UUID, limit: int) -> list[CallAnalysis]:
        result = await self._session.execute(
            select(CallAnalysis)
            .where(CallAnalysis.lead_id == lead_id)
            .order_by(CallAnalysis.created_at.desc(), CallAnalysis.id.desc())
            .limit(limit)
        )
        return list(result.scalars())

    async def current(self, *, organization_id: UUID, lead_id: UUID):
        """Return the latest score snapshot plus recent call analyses."""
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            await self._visible_lead(lead_id)
            score = (
                await self._session.execute(
                    select(LeadScore)
                    .where(LeadScore.lead_id == lead_id)
                    .order_by(LeadScore.created_at.desc(), LeadScore.id.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            analyses = await self._recent_transcripts(lead_id=lead_id, limit=5)
            return score, analyses

    async def score_history(self, *, organization_id: UUID, lead_id: UUID) -> list[LeadScore]:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            await self._visible_lead(lead_id)
            result = await self._session.execute(
                select(LeadScore)
                .where(LeadScore.lead_id == lead_id)
                .order_by(LeadScore.created_at.desc(), LeadScore.id.desc())
            )
            return list(result.scalars())

    async def list_call_analyses(
        self, *, organization_id: UUID, lead_id: UUID
    ) -> list[CallAnalysis]:
        async with atomic(self._session):
            await set_tenant_context(self._session, organization_id)
            await self._visible_lead(lead_id)
            return await self._recent_transcripts(lead_id=lead_id, limit=100)
