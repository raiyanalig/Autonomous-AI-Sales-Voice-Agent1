"""Versioned CRM inspection endpoints for customers, leads, and call summaries."""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.dependencies import get_db
from app.models.enums import LeadStatus
from app.schemas.common import ErrorResponse
from app.schemas.crm import (
    CallSummaryResponse,
    CustomerDetailResponse,
    LeadDetailResponse,
    LeadListResponse,
)
from app.schemas.dashboard import (
    ConversationDetailResponse,
    ConversationListResponse,
    CustomerListResponse,
)
from app.services import crm_service, dashboard_service, summary_service
from app.services.customer_service import get_or_create_demo_tenant

router = APIRouter(tags=["CRM & Summaries"])


def _ensure_trusted_demo_context() -> None:
    if settings.ENVIRONMENT == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authentication is required in production.",
        )


@router.get(
    "/customers",
    response_model=CustomerListResponse,
    status_code=status.HTTP_200_OK,
    summary="List tenant-scoped CRM customers",
)
def list_customers(
    db: Session = Depends(get_db),
) -> CustomerListResponse:
    """List all customers strictly scoped to the current tenant."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    customers = dashboard_service.list_customers_for_crm(db, tenant_id=demo_tenant.id)
    return CustomerListResponse(
        count=len(customers),
        customers=[CustomerDetailResponse.model_validate(c) for c in customers],
    )


@router.get(
    "/customers/{customer_id}",
    response_model=CustomerDetailResponse,
    status_code=status.HTTP_200_OK,
    responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
    summary="Retrieve customer CRM details",
)
def get_customer_detail(
    customer_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> CustomerDetailResponse:
    """Return customer details strictly scoped to the current tenant."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    customer = crm_service.get_customer_details(
        db,
        tenant_id=demo_tenant.id,
        customer_id=customer_id,
    )
    return CustomerDetailResponse.model_validate(customer)


@router.get(
    "/leads",
    response_model=LeadListResponse,
    status_code=status.HTTP_200_OK,
    summary="List tenant-scoped CRM leads",
)
def list_leads(
    status_filter: Optional[LeadStatus] = Query(default=None, alias="status"),
    customer_id: Optional[uuid.UUID] = Query(default=None),
    db: Session = Depends(get_db),
) -> LeadListResponse:
    """Return leads strictly filtered to the current tenant."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    leads = crm_service.list_leads_for_tenant(
        db,
        tenant_id=demo_tenant.id,
        status_filter=status_filter,
        customer_id=customer_id,
    )
    return LeadListResponse(
        count=len(leads),
        leads=[LeadDetailResponse.model_validate(lead) for lead in leads],
    )


@router.get(
    "/conversations/{conversation_id}/summary",
    response_model=CallSummaryResponse,
    status_code=status.HTTP_200_OK,
    responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
    summary="Retrieve conversation call summary",
)
def get_call_summary(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> CallSummaryResponse:
    """Return the stored CallSummary for a tenant-owned conversation."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    summary = summary_service.get_conversation_summary(
        db,
        tenant_id=demo_tenant.id,
        conversation_id=conversation_id,
    )
    return CallSummaryResponse.model_validate(summary)


@router.get(
    "/conversations",
    response_model=ConversationListResponse,
    status_code=status.HTTP_200_OK,
    summary="List tenant-scoped conversations",
)
def list_conversations(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> ConversationListResponse:
    """List conversations with customer names, message counts, and summary availability."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    items = dashboard_service.list_conversations_with_details(
        db,
        tenant_id=demo_tenant.id,
        limit=limit,
    )
    return ConversationListResponse(count=len(items), conversations=items)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
    status_code=status.HTTP_200_OK,
    responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
    summary="Retrieve conversation transcript and summary",
)
def get_conversation_details(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
    """Fetch full ordered messages and optional summary for a tenant-owned conversation."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    return dashboard_service.get_conversation_detail(
        db,
        tenant_id=demo_tenant.id,
        conversation_id=conversation_id,
    )
