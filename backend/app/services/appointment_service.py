"""Internal PostgreSQL appointment scheduling service with overlap & idempotency guards."""

from datetime import datetime, timedelta, timezone
import uuid
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.appointment import Appointment
from app.models.audit_log import AuditLog
from app.models.enums import AppointmentStatus, UserRole
from app.models.user import User
from app.schemas.crm import AvailabilityCheckResponse, TimeSlot
from app.services.crm_service import get_customer_details


def normalize_utc_datetime(dt: datetime) -> datetime:
    """Require timezone-aware datetimes or normalize explicit offsets to UTC."""
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Timestamps must include an explicit timezone offset (e.g., 'Z' or '+00:00').",
        )
    return dt.astimezone(timezone.utc)


def _resolve_assigned_rep(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    assigned_user_id: Optional[uuid.UUID],
) -> Optional[uuid.UUID]:
    """Validate an explicit sales rep within `tenant_id` or pick default active rep."""
    if assigned_user_id is not None:
        rep = db.scalar(
            select(User).where(
                User.tenant_id == tenant_id,
                User.id == assigned_user_id,
                User.is_active.is_(True),
            )
        )
        if rep is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Assigned representative not found or inactive for the current tenant.",
            )
        return rep.id

    default_rep = db.scalar(
        select(User)
        .where(
            User.tenant_id == tenant_id,
            User.is_active.is_(True),
            User.role.in_([UserRole.SALES_AGENT, UserRole.ADMIN, UserRole.OWNER]),
        )
        .order_by(User.created_at.asc())
        .limit(1)
    )
    return default_rep.id if default_rep is not None else None


def _find_overlapping_appointment(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    assigned_user_id: Optional[uuid.UUID],
    start_utc: datetime,
    end_utc: datetime,
    exclude_appointment_id: Optional[uuid.UUID] = None,
) -> Optional[Appointment]:
    """Check for any SCHEDULED appointment overlapping [start_utc, end_utc)."""
    stmt = select(Appointment).where(
        Appointment.tenant_id == tenant_id,
        Appointment.status == AppointmentStatus.SCHEDULED,
        Appointment.start_time < end_utc,
        Appointment.end_time > start_utc,
    )
    if assigned_user_id is not None:
        stmt = stmt.where(Appointment.assigned_user_id == assigned_user_id)
    else:
        stmt = stmt.where(Appointment.assigned_user_id.is_(None))
    if exclude_appointment_id is not None:
        stmt = stmt.where(Appointment.id != exclude_appointment_id)
    return db.scalar(stmt.limit(1))


def check_appointment_availability(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    start_time: datetime,
    end_time: Optional[datetime] = None,
    duration_minutes: int = 30,
    assigned_user_id: Optional[uuid.UUID] = None,
) -> AvailabilityCheckResponse:
    """Verify slot availability and suggest open UTC slots on the requested date."""
    start_utc = normalize_utc_datetime(start_time)
    end_utc = (
        normalize_utc_datetime(end_time)
        if end_time is not None
        else start_utc + timedelta(minutes=duration_minutes)
    )
    if end_utc <= start_utc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="end_time must be strictly after start_time.",
        )

    rep_id = _resolve_assigned_rep(
        db,
        tenant_id=tenant_id,
        assigned_user_id=assigned_user_id,
    )
    conflict = _find_overlapping_appointment(
        db,
        tenant_id=tenant_id,
        assigned_user_id=rep_id,
        start_utc=start_utc,
        end_utc=end_utc,
    )

    # Suggest open slots on that same UTC day within working hours
    day_start = start_utc.replace(
        hour=settings.APPOINTMENT_WORK_START_HOUR,
        minute=0,
        second=0,
        microsecond=0,
    )
    day_end = start_utc.replace(
        hour=settings.APPOINTMENT_WORK_END_HOUR,
        minute=0,
        second=0,
        microsecond=0,
    )
    if settings.APPOINTMENT_WORK_END_HOUR == 24:
        day_end = (start_utc + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)

    day_stmt = select(Appointment).where(
        Appointment.tenant_id == tenant_id,
        Appointment.status == AppointmentStatus.SCHEDULED,
        Appointment.start_time < day_end,
        Appointment.end_time > day_start,
    )
    if rep_id is not None:
        day_stmt = day_stmt.where(Appointment.assigned_user_id == rep_id)
    else:
        day_stmt = day_stmt.where(Appointment.assigned_user_id.is_(None))
    existing_day = list(db.scalars(day_stmt).all())

    step = timedelta(minutes=settings.APPOINTMENT_DEFAULT_DURATION_MINUTES)
    slots: List[TimeSlot] = []
    cursor = day_start
    while cursor + step <= day_end and len(slots) < 8:
        slot_end = cursor + step
        overlaps_any = any(
            appt.start_time.astimezone(timezone.utc) < slot_end
            and appt.end_time.astimezone(timezone.utc) > cursor
            for appt in existing_day
        )
        if not overlaps_any:
            slots.append(TimeSlot(start_time=cursor, end_time=slot_end))
        cursor = slot_end

    return AvailabilityCheckResponse(
        requested_start=start_utc,
        requested_end=end_utc,
        is_available=(conflict is None),
        assigned_user_id=rep_id,
        conflict_reason=(
            "Requested time slot overlaps an existing scheduled appointment."
            if conflict is not None
            else None
        ),
        available_slots=slots,
    )


def book_appointment(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    customer_id: uuid.UUID,
    title: str,
    start_time: datetime,
    end_time: Optional[datetime] = None,
    duration_minutes: int = 30,
    assigned_user_id: Optional[uuid.UUID] = None,
    source_conversation_id: Optional[uuid.UUID] = None,
    description: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    confirmed: bool = True,
) -> Appointment:
    """Persist a confirmed appointment after checking idempotency and overlap."""
    if not confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit customer confirmation is required before booking an appointment.",
        )

    get_customer_details(db, tenant_id=tenant_id, customer_id=customer_id)

    if idempotency_key:
        existing_idem = db.scalar(
            select(Appointment).where(
                Appointment.tenant_id == tenant_id,
                Appointment.idempotency_key == idempotency_key,
            )
        )
        if existing_idem is not None:
            return existing_idem

    start_utc = normalize_utc_datetime(start_time)
    end_utc = (
        normalize_utc_datetime(end_time)
        if end_time is not None
        else start_utc + timedelta(minutes=duration_minutes)
    )
    if end_utc <= start_utc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="end_time must be strictly after start_time.",
        )

    rep_id = _resolve_assigned_rep(
        db,
        tenant_id=tenant_id,
        assigned_user_id=assigned_user_id,
    )
    conflict = _find_overlapping_appointment(
        db,
        tenant_id=tenant_id,
        assigned_user_id=rep_id,
        start_utc=start_utc,
        end_utc=end_utc,
    )
    if conflict is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Time slot conflicts with an existing scheduled appointment for this representative.",
        )

    appointment = Appointment(
        tenant_id=tenant_id,
        customer_id=customer_id,
        assigned_user_id=rep_id,
        source_conversation_id=source_conversation_id,
        idempotency_key=idempotency_key,
        title=title.strip(),
        description=description.strip() if description else None,
        start_time=start_utc,
        end_time=end_utc,
        status=AppointmentStatus.SCHEDULED,
    )
    db.add(appointment)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if idempotency_key:
            existing_idem = db.scalar(
                select(Appointment).where(
                    Appointment.tenant_id == tenant_id,
                    Appointment.idempotency_key == idempotency_key,
                )
            )
            if existing_idem is not None:
                return existing_idem
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Appointment could not be booked due to a conflict.",
        ) from exc

    db.add(
        AuditLog(
            tenant_id=tenant_id,
            user_id=None,
            action="BOOK_APPOINTMENT",
            entity_type="appointment",
            entity_id=appointment.id,
            details={"start_time": start_utc.isoformat()},
        )
    )
    db.commit()
    db.refresh(appointment)
    return appointment


def list_appointments(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    customer_id: Optional[uuid.UUID] = None,
    status_filter: Optional[AppointmentStatus] = None,
) -> List[Appointment]:
    """List appointments strictly scoped to `tenant_id`."""
    stmt = select(Appointment).where(Appointment.tenant_id == tenant_id)
    if customer_id is not None:
        stmt = stmt.where(Appointment.customer_id == customer_id)
    if status_filter is not None:
        stmt = stmt.where(Appointment.status == status_filter)
    return list(db.scalars(stmt.order_by(Appointment.start_time.asc())).all())


def get_appointment_details(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    appointment_id: uuid.UUID,
) -> Appointment:
    """Fetch a tenant-owned appointment or raise 404."""
    appt = db.scalar(
        select(Appointment).where(
            Appointment.tenant_id == tenant_id,
            Appointment.id == appointment_id,
        )
    )
    if appt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found for the current tenant.",
        )
    return appt


def update_appointment(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    appointment_id: uuid.UUID,
    title: Optional[str] = None,
    description: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    status_value: Optional[AppointmentStatus] = None,
    assigned_user_id: Optional[uuid.UUID] = None,
) -> Appointment:
    """Reschedule, update, or cancel an existing tenant-owned appointment."""
    appt = get_appointment_details(db, tenant_id=tenant_id, appointment_id=appointment_id)

    target_rep = (
        _resolve_assigned_rep(db, tenant_id=tenant_id, assigned_user_id=assigned_user_id)
        if assigned_user_id is not None
        else appt.assigned_user_id
    )

    if start_time is not None and end_time is not None:
        new_start = normalize_utc_datetime(start_time)
        new_end = normalize_utc_datetime(end_time)
        if new_end <= new_start:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="end_time must be strictly after start_time.",
            )
        target_status = status_value or appt.status
        if target_status == AppointmentStatus.SCHEDULED:
            conflict = _find_overlapping_appointment(
                db,
                tenant_id=tenant_id,
                assigned_user_id=target_rep,
                start_utc=new_start,
                end_utc=new_end,
                exclude_appointment_id=appt.id,
            )
            if conflict is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Rescheduled time slot conflicts with an existing appointment.",
                )
        appt.start_time = new_start
        appt.end_time = new_end

    if assigned_user_id is not None:
        appt.assigned_user_id = target_rep
    if title is not None:
        appt.title = title.strip()
    if description is not None:
        appt.description = description.strip() or None
    if status_value is not None:
        appt.status = status_value

    db.add(
        AuditLog(
            tenant_id=tenant_id,
            user_id=None,
            action="UPDATE_APPOINTMENT",
            entity_type="appointment",
            entity_id=appt.id,
            details={"status": appt.status.value},
        )
    )
    db.commit()
    db.refresh(appt)
    return appt
