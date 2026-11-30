"""Sales intelligence endpoints (lead qualification, scoring, call analysis).

These attach to a lead and reuse the lead visibility + permission rules. Call
transcripts are persisted so intelligence survives the transient voice worker.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.organization import OrganizationContext, require_permission
from app.api.v1.schemas.sales_intelligence import (
    CallAnalysisCreate,
    CallAnalysisResponse,
    LeadIntelligenceResponse,
    LeadScoreResponse,
)
from app.core.permissions import Permission
from app.db.models.sales_intelligence import CallAnalysis, LeadScore
from app.db.session import get_db_session
from app.services.sales_intelligence_service import SalesIntelligenceService

router = APIRouter(prefix="/leads/{lead_id}", tags=["sales-intelligence"])


def _score_response(score: LeadScore) -> LeadScoreResponse:
    return LeadScoreResponse(
        id=score.id,
        lead_id=score.lead_id,
        language=score.language,
        score=score.score,
        classification=score.classification,
        explanation=score.explanation,
        signals=score.signals,
        factors=score.factors,
        created_at=score.created_at,
        updated_at=score.updated_at,
    )


def _call_response(analysis: CallAnalysis) -> CallAnalysisResponse:
    return CallAnalysisResponse(
        id=analysis.id,
        lead_id=analysis.lead_id,
        activity_id=analysis.activity_id,
        language=analysis.language,
        summary=analysis.summary,
        sentiment=analysis.sentiment,
        intent=analysis.intent,
        objections=analysis.objections,
        buying_signals=analysis.buying_signals,
        action_items=analysis.action_items,
        next_steps=analysis.next_steps,
        created_at=analysis.created_at,
        updated_at=analysis.updated_at,
    )


@router.get(
    "/intelligence",
    response_model=LeadIntelligenceResponse,
    summary="Current lead score, qualification and recent call analyses",
)
async def get_lead_intelligence(
    lead_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> LeadIntelligenceResponse:
    score, analyses = await SalesIntelligenceService(session, context.membership).current(
        organization_id=context.organization.id, lead_id=lead_id
    )
    return LeadIntelligenceResponse(
        score=_score_response(score) if score else None,
        analyses=[_call_response(a) for a in analyses],
    )


@router.get(
    "/score-history",
    response_model=list[LeadScoreResponse],
    summary="Full explainable score history for a lead",
)
async def get_score_history(
    lead_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> list[LeadScoreResponse]:
    history = await SalesIntelligenceService(session, context.membership).score_history(
        organization_id=context.organization.id, lead_id=lead_id
    )
    return [_score_response(score) for score in history]


@router.get(
    "/calls",
    response_model=list[CallAnalysisResponse],
    summary="List analysed call transcripts for a lead",
)
async def list_call_analyses(
    lead_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> list[CallAnalysisResponse]:
    analyses = await SalesIntelligenceService(session, context.membership).list_call_analyses(
        organization_id=context.organization.id, lead_id=lead_id
    )
    return [_call_response(a) for a in analyses]


@router.post(
    "/analyze",
    response_model=LeadScoreResponse,
    summary="Recompute the explainable lead score and qualification",
)
async def reanalyze_lead(
    lead_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
) -> LeadScoreResponse:
    score = await SalesIntelligenceService(session, context.membership).reanalyze_lead(
        organization_id=context.organization.id, lead_id=lead_id
    )
    return _score_response(score)


@router.post(
    "/call-analysis",
    response_model=CallAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Persist and analyse a call transcript",
)
async def create_call_analysis(
    lead_id: UUID,
    payload: CallAnalysisCreate,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
) -> CallAnalysisResponse:
    analysis = await SalesIntelligenceService(session, context.membership).analyze_call(
        organization_id=context.organization.id,
        lead_id=lead_id,
        transcript=payload.transcript,
        language=payload.language,
        activity_id=payload.activity_id,
    )
    return _call_response(analysis)
