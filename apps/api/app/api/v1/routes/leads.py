"""Lead, assignment, stage and activity endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.organization import OrganizationContext, require_permission
from app.api.v1.schemas.crm import (
    ActivityCreate,
    ActivityResponse,
    LeadAssignmentUpdate,
    LeadCreate,
    LeadResponse,
    LeadStageUpdate,
    LeadUpdate,
    Page,
)
from app.core.permissions import Permission
from app.db.models.activity import Activity
from app.db.models.lead import LeadStage
from app.db.session import get_db_session
from app.repositories.lead_repository import LeadRecord
from app.services.activity_service import ActivityService
from app.services.lead_service import LeadService

router = APIRouter(prefix="/leads", tags=["leads"])


def _lead_response(record: LeadRecord) -> LeadResponse:
    lead = record.lead
    return LeadResponse(
        id=lead.id,
        contact_id=lead.contact_id,
        contact_name=record.contact_name,
        company_id=lead.company_id,
        company_name=record.company_name,
        title=lead.title,
        source=lead.source,
        priority=lead.priority,
        stage=lead.stage,
        assigned_membership_id=lead.assigned_membership_id,
        assignee_name=record.assignee_name,
        estimated_value=(float(lead.estimated_value) if lead.estimated_value is not None else None),
        archived_at=lead.archived_at,
        created_at=lead.created_at,
        updated_at=lead.updated_at,
    )


def _activity_response(activity: Activity) -> ActivityResponse:
    return ActivityResponse(
        id=activity.id,
        lead_id=activity.lead_id,
        activity_type=activity.activity_type,
        subject=activity.subject,
        description=activity.description,
        due_date=activity.due_date,
        created_at=activity.created_at,
        updated_at=activity.updated_at,
    )


@router.get("", response_model=Page[LeadResponse], summary="List leads")
async def list_leads(
    q: str | None = Query(default=None, max_length=200),
    stage: LeadStage | None = Query(default=None),
    include_archived: bool = Query(default=False),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    context: OrganizationContext = Depends(require_permission(Permission.SALES_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> Page[LeadResponse]:
    records, total = await LeadService(session, context.membership).list(
        organization_id=context.organization.id,
        search=q,
        stage=stage,
        include_archived=include_archived,
        limit=limit,
        offset=offset,
    )
    return Page(
        items=[_lead_response(record) for record in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "",
    response_model=LeadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a lead",
)
async def create_lead(
    payload: LeadCreate,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
) -> LeadResponse:
    service = LeadService(session, context.membership)
    lead = await service.create(
        organization_id=context.organization.id,
        contact_id=payload.contact_id,
        company_id=payload.company_id,
        title=payload.title,
        source=payload.source,
        priority=payload.priority,
        stage=payload.stage,
        assigned_membership_id=payload.assigned_membership_id,
        estimated_value=payload.estimated_value,
    )
    record = await service.get(organization_id=context.organization.id, lead_id=lead.id)
    return _lead_response(record)


@router.get("/{lead_id}", response_model=LeadResponse, summary="Get a lead")
async def get_lead(
    lead_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> LeadResponse:
    record = await LeadService(session, context.membership).get(
        organization_id=context.organization.id, lead_id=lead_id
    )
    return _lead_response(record)


@router.patch("/{lead_id}", response_model=LeadResponse, summary="Update a lead")
async def update_lead(
    lead_id: UUID,
    payload: LeadUpdate,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
) -> LeadResponse:
    service = LeadService(session, context.membership)
    await service.update(
        organization_id=context.organization.id,
        lead_id=lead_id,
        title=payload.title,
        contact_id=payload.contact_id,
        company_id=payload.company_id,
        source=payload.source,
        priority=payload.priority,
        estimated_value=payload.estimated_value,
    )
    record = await service.get(organization_id=context.organization.id, lead_id=lead_id)
    return _lead_response(record)


@router.post(
    "/{lead_id}/archive",
    response_model=LeadResponse,
    summary="Archive a lead",
)
async def archive_lead(
    lead_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
) -> LeadResponse:
    service = LeadService(session, context.membership)
    await service.archive(organization_id=context.organization.id, lead_id=lead_id)
    record = await service.get(organization_id=context.organization.id, lead_id=lead_id)
    return _lead_response(record)


@router.patch(
    "/{lead_id}/stage",
    response_model=LeadResponse,
    summary="Move a lead to another pipeline stage",
)
async def set_lead_stage(
    lead_id: UUID,
    payload: LeadStageUpdate,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
) -> LeadResponse:
    service = LeadService(session, context.membership)
    await service.set_stage(
        organization_id=context.organization.id,
        lead_id=lead_id,
        stage=payload.stage,
    )
    record = await service.get(organization_id=context.organization.id, lead_id=lead_id)
    return _lead_response(record)


@router.patch(
    "/{lead_id}/assignment",
    response_model=LeadResponse,
    summary="Assign or unassign a lead",
)
async def assign_lead(
    lead_id: UUID,
    payload: LeadAssignmentUpdate,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_ASSIGN)),
    session: AsyncSession = Depends(get_db_session),
) -> LeadResponse:
    service = LeadService(session, context.membership)
    await service.assign(
        organization_id=context.organization.id,
        lead_id=lead_id,
        membership_id=payload.assigned_membership_id,
    )
    record = await service.get(organization_id=context.organization.id, lead_id=lead_id)
    return _lead_response(record)


@router.delete(
    "/{lead_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a lead permanently",
)
async def delete_lead(
    lead_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_DELETE)),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    await LeadService(session, context.membership).delete(
        organization_id=context.organization.id, lead_id=lead_id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{lead_id}/activities",
    response_model=list[ActivityResponse],
    summary="List activities for a lead",
)
async def list_activities(
    lead_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> list[ActivityResponse]:
    activities = await ActivityService(session, context.membership).list(
        organization_id=context.organization.id, lead_id=lead_id
    )
    return [_activity_response(activity) for activity in activities]


@router.post(
    "/{lead_id}/activities",
    response_model=ActivityResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add an activity to a lead",
)
async def create_activity(
    lead_id: UUID,
    payload: ActivityCreate,
    context: OrganizationContext = Depends(require_permission(Permission.SALES_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
) -> ActivityResponse:
    activity = await ActivityService(session, context.membership).create(
        organization_id=context.organization.id,
        lead_id=lead_id,
        activity_type=payload.activity_type,
        subject=payload.subject,
        description=payload.description,
        due_date=payload.due_date,
    )
    return _activity_response(activity)
