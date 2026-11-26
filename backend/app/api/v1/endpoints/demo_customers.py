"""Development-only database demonstration endpoints for customer persistence.

IMPORTANT: These endpoints are intended solely to demonstrate PostgreSQL +
SQLAlchemy persistence and tenant-scoped queries in Module 3. They rely on a
server-resolved development demo tenant context and DO NOT implement production
authentication or authorization (planned for a later module).
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.dependencies import get_db
from app.schemas.common import ErrorResponse
from app.schemas.customer import (
    DemoCustomerCreate,
    DemoCustomerListResponse,
    DemoCustomerResponse,
)
from app.services.customer_service import (
    DEMO_TENANT_SLUG,
    create_customer_for_tenant,
    get_or_create_demo_tenant,
    list_customers_for_tenant,
)

router = APIRouter(prefix="/demo", tags=["Demo & Database"])


def _ensure_non_production() -> None:
    """Prevent unauthenticated development demo endpoints from running in production."""
    if settings.ENVIRONMENT == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Development demo database endpoints are disabled in production.",
        )


@router.post(
    "/customers",
    response_model=DemoCustomerResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_409_CONFLICT: {
            "model": ErrorResponse,
            "description": "Customer email already exists in the demo tenant.",
        },
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "model": ErrorResponse,
            "description": "Pydantic request validation error.",
        },
    },
    summary="Create a demo customer in PostgreSQL (dev only)",
    description=(
        "Development-only endpoint without production authentication. Validates the "
        "payload via Pydantic and persists the customer inside the trusted demo tenant."
    ),
)
def create_demo_customer(
    payload: DemoCustomerCreate,
    db: Session = Depends(get_db),
) -> DemoCustomerResponse:
    """Persist a new customer inside the development demo tenant."""
    _ensure_non_production()
    demo_tenant = get_or_create_demo_tenant(db)
    customer = create_customer_for_tenant(
        db,
        tenant_id=demo_tenant.id,
        payload=payload,
    )
    return DemoCustomerResponse.model_validate(customer)


@router.get(
    "/customers",
    response_model=DemoCustomerListResponse,
    status_code=status.HTTP_200_OK,
    summary="List demo customers from PostgreSQL (dev only)",
    description=(
        "Development-only endpoint without production authentication. Returns customers "
        "strictly filtered to the trusted demo tenant without exposing other tenants."
    ),
)
def list_demo_customers(
    db: Session = Depends(get_db),
) -> DemoCustomerListResponse:
    """Retrieve all customers belonging to the development demo tenant."""
    _ensure_non_production()
    demo_tenant = get_or_create_demo_tenant(db)
    customers = list_customers_for_tenant(db, tenant_id=demo_tenant.id)
    return DemoCustomerListResponse(
        tenant_slug=DEMO_TENANT_SLUG,
        count=len(customers),
        customers=[DemoCustomerResponse.model_validate(c) for c in customers],
    )
