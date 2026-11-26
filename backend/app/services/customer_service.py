"""Tenant-scoped customer repository/service functions enforcing data isolation."""

import uuid
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.enums import SubscriptionStatus
from app.models.tenant import Tenant
from app.schemas.customer import DemoCustomerCreate

DEMO_TENANT_SLUG = "salespilot-demo"
DEMO_TENANT_NAME = "SalesPilot Demo Corp"


def get_or_create_demo_tenant(db: Session) -> Tenant:
    """Resolve the trusted server-side development demo tenant.

    Note: In Module 3 (before authentication is implemented), demo endpoints
    use this fixed server-managed tenant context rather than trusting any
    client-supplied tenant_id.
    """
    tenant = db.scalar(select(Tenant).where(Tenant.slug == DEMO_TENANT_SLUG))
    if tenant is None:
        tenant = Tenant(
            name=DEMO_TENANT_NAME,
            slug=DEMO_TENANT_SLUG,
            subscription_status=SubscriptionStatus.TRIAL,
            is_active=True,
        )
        db.add(tenant)
        db.commit()
        db.refresh(tenant)
    return tenant


def list_customers_for_tenant(db: Session, tenant_id: uuid.UUID) -> List[Customer]:
    """Return customers belonging strictly to `tenant_id`, newest first."""
    stmt = (
        select(Customer)
        .where(Customer.tenant_id == tenant_id)
        .order_by(Customer.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def get_customer_by_id_for_tenant(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    customer_id: uuid.UUID,
) -> Optional[Customer]:
    """Retrieve a single customer only if it belongs to `tenant_id`."""
    stmt = select(Customer).where(
        Customer.tenant_id == tenant_id,
        Customer.id == customer_id,
    )
    return db.scalar(stmt)


def create_customer_for_tenant(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    payload: DemoCustomerCreate,
) -> Customer:
    """Create a customer scoped to `tenant_id`, raising 409 Conflict on duplicate email."""
    existing = db.scalar(
        select(Customer).where(
            Customer.tenant_id == tenant_id,
            Customer.email == payload.email,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A customer with email '{payload.email}' already exists for this tenant.",
        )

    customer = Customer(
        tenant_id=tenant_id,
        full_name=payload.full_name,
        email=payload.email,
        phone_number=payload.phone_number,
        company_name=payload.company_name,
        company_size=payload.company_size,
        source=payload.source,
    )
    db.add(customer)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A customer with email '{payload.email}' already exists for this tenant.",
        ) from exc

    db.refresh(customer)
    return customer
