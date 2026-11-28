"""CRM overview and pipeline metadata endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.organization import OrganizationContext, require_permission
from app.api.v1.schemas.crm import (
    OverviewResponse,
    PipelineStage,
    RecentActivity,
    StageSummary,
)
from app.core.permissions import Permission
from app.db.models.lead import DEFAULT_PIPELINE_STAGES, STAGE_LABELS
from app.db.session import get_db_session
from app.services.crm_overview_service import CRMOverviewService

router = APIRouter(prefix="/crm", tags=["crm"])


@router.get(
    "/pipeline",
    response_model=list[PipelineStage],
    summary="The default sales pipeline stages",
)
async def get_pipeline(
    _: OrganizationContext = Depends(require_permission(Permission.SALES_READ)),
) -> list[PipelineStage]:
    return [
        PipelineStage(stage=stage, label=STAGE_LABELS[stage], order=index)
        for index, stage in enumerate(DEFAULT_PIPELINE_STAGES)
    ]


@router.get(
    "/overview",
    response_model=OverviewResponse,
    summary="CRM metrics for the active organization",
)
async def get_overview(
    context: OrganizationContext = Depends(require_permission(Permission.SALES_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> OverviewResponse:
    overview = await CRMOverviewService(session).get(organization_id=context.organization.id)
    by_stage = {stage: (count, value) for stage, count, value in overview.stage_counts}

    return OverviewResponse(
        companies=overview.companies,
        contacts=overview.contacts,
        leads_total=overview.leads_total,
        leads_open=overview.leads_open,
        leads_archived=overview.leads_archived,
        pipeline_value=float(overview.pipeline_value),
        stages=[
            StageSummary(
                stage=stage,
                label=STAGE_LABELS[stage],
                count=by_stage.get(stage, (0, 0))[0],
                value=float(by_stage.get(stage, (0, 0))[1]),
            )
            for stage in DEFAULT_PIPELINE_STAGES
        ],
        recent_activities=[
            RecentActivity(
                id=activity.id,
                lead_id=activity.lead_id,
                lead_title=lead_title,
                activity_type=activity.activity_type,
                subject=activity.subject,
                created_at=activity.created_at,
            )
            for activity, lead_title in overview.recent_activities
        ],
    )
