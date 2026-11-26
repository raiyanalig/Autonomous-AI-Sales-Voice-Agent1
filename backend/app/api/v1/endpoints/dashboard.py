"""Versioned Business Dashboard and Analytics API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.dependencies import get_db
from app.schemas.dashboard import DashboardOverviewResponse
from app.services import dashboard_service
from app.services.customer_service import get_or_create_demo_tenant

router = APIRouter(prefix="/dashboard", tags=["Dashboard & Analytics"])


@router.get(
    "/overview",
    response_model=DashboardOverviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Get real PostgreSQL-backed KPIs, sentiment breakdown, and recent CRM activity",
)
def get_dashboard_overview(
    db: Session = Depends(get_db),
) -> DashboardOverviewResponse:
    """Aggregate live tenant-scoped conversations, customers, leads, appointments, and summaries."""
    if settings.ENVIRONMENT == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authentication is required in production before accessing dashboard overview.",
        )
    demo_tenant = get_or_create_demo_tenant(db)
    return dashboard_service.build_dashboard_overview(db, tenant_id=demo_tenant.id)
