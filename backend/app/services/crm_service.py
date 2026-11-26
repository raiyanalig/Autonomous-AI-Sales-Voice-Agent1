"""Tenant-isolated CRM service for customers and leads."""

from decimal import Decimal
import uuid
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.customer import Customer
from app.models.enums import LeadStatus
from app.models.lead import Lead
from app.schemas.customer import DemoCustomerCreate
from app.services.customer_service import (
    create_customer_for_tenant,
    get_customer_by_id_for_tenant,
)


def search_customers(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    query: Optional[str] = None,
    email: Optional[str] = None,
    phone_number: Optional[str] = None,
    limit: int = 10,
) -> List[Customer]:
    """Search customers strictly within `tenant_id` by email, phone, name, or company."""
    stmt = select(Customer).where(Customer.tenant_id == tenant_id)
    if email:
        stmt = stmt.where(Customer.email == email.strip().lower())
    if phone_number:
        stmt = stmt.where(Customer.phone_number == phone_number.strip())
    if query:
        pattern = f"%{query.strip()}%"
        stmt = stmt.where(
            or_(
                Customer.full_name.ilike(pattern),
                Customer.email.ilike(pattern),
                Customer.company_name.ilike(pattern),
            )
        )
    return list(db.scalars(stmt.order_by(Customer.created_at.desc()).limit(limit)).all())


def get_customer_details(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    customer_id: uuid.UUID,
) -> Customer:
    """Return a tenant-owned customer or raise 404."""
    customer = get_customer_by_id_for_tenant(
        db,
        tenant_id=tenant_id,
        customer_id=customer_id,
    )
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found for the current tenant.",
        )
    return customer


def create_customer_record(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    full_name: str,
    email: Optional[str] = None,
    phone_number: Optional[str] = None,
    company_name: Optional[str] = None,
    company_size: Optional[str] = None,
    source: Optional[str] = "ai_agent",
) -> Customer:
    """Create a tenant-scoped customer record, preventing duplicate emails."""
    if email:
        payload = DemoCustomerCreate(
            full_name=full_name,
            email=email,
            phone_number=phone_number,
            company_name=company_name,
            company_size=company_size,
            source=source,
        )
        customer = create_customer_for_tenant(db, tenant_id=tenant_id, payload=payload)
    else:
        customer = Customer(
            tenant_id=tenant_id,
            full_name=full_name.strip(),
            phone_number=phone_number.strip() if phone_number else None,
            company_name=company_name.strip() if company_name else None,
            company_size=company_size.strip() if company_size else None,
            source=source,
        )
        db.add(customer)
        db.commit()
        db.refresh(customer)

    db.add(
        AuditLog(
            tenant_id=tenant_id,
            user_id=None,
            action="CRM_CREATE_CUSTOMER",
            entity_type="customer",
            entity_id=customer.id,
            details={"source": source},
        )
    )
    db.commit()
    return customer


def update_customer_record(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    customer_id: uuid.UUID,
    full_name: Optional[str] = None,
    email: Optional[str] = None,
    phone_number: Optional[str] = None,
    company_name: Optional[str] = None,
    company_size: Optional[str] = None,
) -> Customer:
    """Update fields on an existing tenant-owned customer record."""
    customer = get_customer_details(db, tenant_id=tenant_id, customer_id=customer_id)

    if full_name is not None and full_name.strip():
        customer.full_name = full_name.strip()
    if email is not None and email.strip():
        normalized_email = email.strip().lower()
        conflict = db.scalar(
            select(Customer).where(
                Customer.tenant_id == tenant_id,
                Customer.email == normalized_email,
                Customer.id != customer_id,
            )
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Another customer already uses email '{normalized_email}'.",
            )
        customer.email = normalized_email
    if phone_number is not None:
        customer.phone_number = phone_number.strip() or None
    if company_name is not None:
        customer.company_name = company_name.strip() or None
    if company_size is not None:
        customer.company_size = company_size.strip() or None

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Customer update conflicts with an existing record.",
        ) from exc

    db.refresh(customer)
    return customer


def list_leads_for_tenant(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    status_filter: Optional[LeadStatus] = None,
    customer_id: Optional[uuid.UUID] = None,
) -> List[Lead]:
    """List leads strictly scoped to `tenant_id`."""
    stmt = select(Lead).where(Lead.tenant_id == tenant_id)
    if status_filter is not None:
        stmt = stmt.where(Lead.status == status_filter)
    if customer_id is not None:
        stmt = stmt.where(Lead.customer_id == customer_id)
    return list(db.scalars(stmt.order_by(Lead.updated_at.desc())).all())


def get_lead_details(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    lead_id: Optional[uuid.UUID] = None,
    customer_id: Optional[uuid.UUID] = None,
) -> Lead:
    """Fetch a lead by `lead_id` or latest lead for `customer_id` within `tenant_id`."""
    if lead_id is not None:
        lead = db.scalar(
            select(Lead).where(
                Lead.tenant_id == tenant_id,
                Lead.id == lead_id,
            )
        )
    elif customer_id is not None:
        lead = db.scalar(
            select(Lead)
            .where(
                Lead.tenant_id == tenant_id,
                Lead.customer_id == customer_id,
            )
            .order_by(Lead.updated_at.desc())
            .limit(1)
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either lead_id or customer_id must be provided.",
        )

    if lead is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found for the current tenant.",
        )
    return lead


def update_lead_record(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    customer_id: Optional[uuid.UUID] = None,
    lead_id: Optional[uuid.UUID] = None,
    status_value: Optional[LeadStatus] = None,
    score: Optional[int] = None,
    company_size: Optional[int] = None,
    budget: Optional[float] = None,
    product_interest: Optional[str] = None,
    current_solution: Optional[str] = None,
    purchase_timeline: Optional[str] = None,
    purchase_intent: Optional[str] = None,
    qualification_reason: Optional[str] = None,
    source_conversation_id: Optional[uuid.UUID] = None,
) -> Lead:
    """Update an existing lead or create one for a tenant-owned customer."""
    if score is not None and not (0 <= score <= 100):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Lead score must be between 0 and 100.",
        )

    lead: Optional[Lead] = None
    if lead_id is not None:
        lead = get_lead_details(db, tenant_id=tenant_id, lead_id=lead_id)
    elif customer_id is not None:
        get_customer_details(db, tenant_id=tenant_id, customer_id=customer_id)
        lead = db.scalar(
            select(Lead)
            .where(Lead.tenant_id == tenant_id, Lead.customer_id == customer_id)
            .order_by(Lead.updated_at.desc())
            .limit(1)
        )
        if lead is None:
            lead = Lead(
                tenant_id=tenant_id,
                customer_id=customer_id,
                source_conversation_id=source_conversation_id,
                status=status_value or LeadStatus.COLD,
                score=score if score is not None else 0,
            )
            db.add(lead)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either lead_id or customer_id must be provided.",
        )

    if status_value is not None:
        lead.status = status_value
    if score is not None:
        lead.score = score
    if company_size is not None:
        lead.company_size = company_size
    if budget is not None:
        lead.budget = Decimal(str(round(budget, 2)))
    if product_interest is not None:
        lead.product_interest = product_interest.strip()
    if current_solution is not None:
        lead.current_solution = current_solution.strip()
    if purchase_timeline is not None:
        lead.purchase_timeline = purchase_timeline.strip()
    if purchase_intent is not None:
        lead.purchase_intent = purchase_intent.strip()
    if qualification_reason is not None:
        lead.qualification_reason = qualification_reason.strip()
    if source_conversation_id is not None and lead.source_conversation_id is None:
        lead.source_conversation_id = source_conversation_id

    db.commit()
    db.refresh(lead)
    return lead
