"""Versioned REST endpoints for appointment availability, booking, listing, and rescheduling."""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.dependencies import get_db
from app.models.enums import AppointmentStatus
from app.schemas.common import ErrorResponse
from app.schemas.crm import (
    AppointmentCreateRequest,
    AppointmentListResponse,
    AppointmentResponse,
    AppointmentUpdateRequest,
    AvailabilityCheckRequest,
    AvailabilityCheckResponse,
)
from app.services import appointment_service
from app.services.customer_service import get_or_create_demo_tenant

router = APIRouter(prefix="/appointments", tags=["Appointments"])


def _ensure_trusted_demo_context() -> None:
    if settings.ENVIRONMENT == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authentication is required in production.",
        )


@router.post(
    "/check-availability",
    response_model=AvailabilityCheckResponse,
    status_code=status.HTTP_200_OK,
    summary="Check appointment slot availability",
)
def check_availability(
    payload: AvailabilityCheckRequest,
    db: Session = Depends(get_db),
) -> AvailabilityCheckResponse:
    """Verify whether the requested UTC slot is free and list open slots."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    return appointment_service.check_appointment_availability(
        db,
        tenant_id=demo_tenant.id,
        start_time=payload.start_time,
        end_time=payload.end_time,
        duration_minutes=payload.duration_minutes,
        assigned_user_id=payload.assigned_user_id,
    )


@router.post(
    "",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
    },
    summary="Book a confirmed appointment",
)
def create_appointment(
    payload: AppointmentCreateRequest,
    db: Session = Depends(get_db),
) -> AppointmentResponse:
    """Create a confirmed appointment with overlap and idempotency protections."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    appt = appointment_service.book_appointment(
        db,
        tenant_id=demo_tenant.id,
        customer_id=payload.customer_id,
        title=payload.title,
        start_time=payload.start_time,
        end_time=payload.end_time,
        duration_minutes=payload.duration_minutes,
        assigned_user_id=payload.assigned_user_id,
        source_conversation_id=payload.source_conversation_id,
        description=payload.description,
        idempotency_key=payload.idempotency_key,
        confirmed=payload.confirmed,
    )
    return AppointmentResponse.model_validate(appt)


@router.get(
    "",
    response_model=AppointmentListResponse,
    status_code=status.HTTP_200_OK,
    summary="List tenant-scoped appointments",
)
def list_tenant_appointments(
    customer_id: Optional[uuid.UUID] = Query(default=None),
    status_filter: Optional[AppointmentStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> AppointmentListResponse:
    """List appointments strictly scoped to the current tenant."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    appts = appointment_service.list_appointments(
        db,
        tenant_id=demo_tenant.id,
        customer_id=customer_id,
        status_filter=status_filter,
    )
    return AppointmentListResponse(
        count=len(appts),
        appointments=[AppointmentResponse.model_validate(a) for a in appts],
    )


@router.patch(
    "/{appointment_id}",
    response_model=AppointmentResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
    },
    summary="Reschedule, update, or cancel an appointment",
)
def patch_appointment(
    appointment_id: uuid.UUID,
    payload: AppointmentUpdateRequest,
    db: Session = Depends(get_db),
) -> AppointmentResponse:
    """Update or reschedule a tenant-owned appointment after checking overlaps."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    appt = appointment_service.update_appointment(
        db,
        tenant_id=demo_tenant.id,
        appointment_id=appointment_id,
        title=payload.title,
        description=payload.description,
        start_time=payload.start_time,
        end_time=payload.end_time,
        status_value=payload.status,
        assigned_user_id=payload.assigned_user_id,
    )
    return AppointmentResponse.model_validate(appt)
