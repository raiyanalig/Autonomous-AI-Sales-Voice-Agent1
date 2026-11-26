"""PostgreSQL repository for versioned customer memory facts and consent preferences."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.memory.schemas import ValidatedMemoryFact
from app.models.customer_memory import CustomerMemoryFact, CustomerMemoryPreference
from app.models.enums import MemoryConsentStatus, MemoryStatus


class MemoryRepository:
    """Tenant-isolated data access layer for customer memories and preferences."""

    def get_preference(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
    ) -> Optional[CustomerMemoryPreference]:
        """Fetch memory consent preferences for a tenant-owned customer."""
        return db.scalar(
            select(CustomerMemoryPreference).where(
                CustomerMemoryPreference.tenant_id == tenant_id,
                CustomerMemoryPreference.customer_id == customer_id,
            )
        )

    def upsert_preference(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
        memory_enabled: bool,
        consent_status: MemoryConsentStatus,
        retention_days: Optional[int] = None,
        updated_by: Optional[str] = "api",
    ) -> CustomerMemoryPreference:
        """Create or update explicit customer memory consent preferences."""
        now_utc = datetime.now(timezone.utc)
        pref = self.get_preference(db, tenant_id=tenant_id, customer_id=customer_id)

        # Safety invariant: memory cannot be active unless consent is GRANTED.
        effective_enabled = bool(
            memory_enabled and consent_status == MemoryConsentStatus.GRANTED
        )

        if pref is None:
            pref = CustomerMemoryPreference(
                tenant_id=tenant_id,
                customer_id=customer_id,
                memory_enabled=effective_enabled,
                consent_status=consent_status,
                retention_days=retention_days,
                updated_by=updated_by,
                consented_at=now_utc if effective_enabled else None,
                opted_out_at=(
                    now_utc
                    if consent_status
                    in (MemoryConsentStatus.DENIED, MemoryConsentStatus.OPTED_OUT)
                    else None
                ),
            )
            db.add(pref)
        else:
            pref.memory_enabled = effective_enabled
            pref.consent_status = consent_status
            if retention_days is not None:
                pref.retention_days = retention_days
            pref.updated_by = updated_by
            if effective_enabled:
                pref.consented_at = now_utc
            elif consent_status in (
                MemoryConsentStatus.DENIED,
                MemoryConsentStatus.OPTED_OUT,
            ):
                pref.opted_out_at = now_utc

        db.flush()
        return pref

    def get_active_facts(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
        limit: Optional[int] = None,
        now_utc: Optional[datetime] = None,
    ) -> List[CustomerMemoryFact]:
        """Return only active, non-expired facts for a specific tenant and customer."""
        reference_time = now_utc or datetime.now(timezone.utc)
        stmt = (
            select(CustomerMemoryFact)
            .where(
                CustomerMemoryFact.tenant_id == tenant_id,
                CustomerMemoryFact.customer_id == customer_id,
                CustomerMemoryFact.status == MemoryStatus.ACTIVE,
                or_(
                    CustomerMemoryFact.expires_at.is_(None),
                    CustomerMemoryFact.expires_at > reference_time,
                ),
            )
            .order_by(
                CustomerMemoryFact.is_confirmed.desc(),
                CustomerMemoryFact.updated_at.desc(),
            )
        )
        if limit is not None:
            stmt = stmt.limit(limit)
        return list(db.scalars(stmt).all())

    def get_fact_history(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
        memory_key: Optional[str] = None,
    ) -> List[CustomerMemoryFact]:
        """Return all versions (active, superseded, deleted) for traceability."""
        stmt = select(CustomerMemoryFact).where(
            CustomerMemoryFact.tenant_id == tenant_id,
            CustomerMemoryFact.customer_id == customer_id,
        )
        if memory_key is not None:
            stmt = stmt.where(CustomerMemoryFact.memory_key == memory_key)
        return list(
            db.scalars(stmt.order_by(CustomerMemoryFact.created_at.asc())).all()
        )

    def upsert_fact(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
        fact: ValidatedMemoryFact,
        expires_at: Optional[datetime] = None,
    ) -> Tuple[CustomerMemoryFact, bool]:
        """Store a new active fact or supersede an outdated value atomically.

        Returns:
            (stored_fact, did_supersede_previous)
        """
        existing_active = db.scalar(
            select(CustomerMemoryFact).where(
                CustomerMemoryFact.tenant_id == tenant_id,
                CustomerMemoryFact.customer_id == customer_id,
                CustomerMemoryFact.memory_key == fact.memory_key,
                CustomerMemoryFact.status == MemoryStatus.ACTIVE,
            )
        )

        if existing_active is not None:
            # If value is identical, refresh metadata/expiry without churning versions.
            if existing_active.memory_value == fact.memory_value:
                existing_active.confidence_score = max(
                    existing_active.confidence_score, fact.confidence_score
                )
                existing_active.is_confirmed = (
                    existing_active.is_confirmed or fact.is_confirmed
                )
                if fact.source_conversation_id is not None:
                    existing_active.source_conversation_id = fact.source_conversation_id
                if fact.source_message_id is not None:
                    existing_active.source_message_id = fact.source_message_id
                existing_active.expires_at = expires_at
                db.flush()
                return existing_active, False

            # Correction detected: mark prior active version as SUPERSEDED first so the
            # partial unique index `(tenant_id, customer_id, memory_key) WHERE status = 'active'`
            # permits inserting the new version inside the same transaction.
            existing_active.status = MemoryStatus.SUPERSEDED
            db.flush()

            new_fact = CustomerMemoryFact(
                tenant_id=tenant_id,
                customer_id=customer_id,
                memory_key=fact.memory_key,
                memory_value=fact.memory_value,
                confidence_score=fact.confidence_score,
                source_type=fact.source_type,
                source_conversation_id=fact.source_conversation_id,
                source_message_id=fact.source_message_id,
                status=MemoryStatus.ACTIVE,
                is_confirmed=fact.is_confirmed,
                expires_at=expires_at,
            )
            db.add(new_fact)
            db.flush()
            existing_active.superseded_by_id = new_fact.id
            db.flush()
            return new_fact, True

        new_fact = CustomerMemoryFact(
            tenant_id=tenant_id,
            customer_id=customer_id,
            memory_key=fact.memory_key,
            memory_value=fact.memory_value,
            confidence_score=fact.confidence_score,
            source_type=fact.source_type,
            source_conversation_id=fact.source_conversation_id,
            source_message_id=fact.source_message_id,
            status=MemoryStatus.ACTIVE,
            is_confirmed=fact.is_confirmed,
            expires_at=expires_at,
        )
        db.add(new_fact)
        db.flush()
        return new_fact, False

    def delete_customer_memories(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
    ) -> int:
        """Mark customer long-term memories as deleted and redact stored fact values.

        Does NOT touch Conversation or Message history tables.
        """
        facts = list(
            db.scalars(
                select(CustomerMemoryFact).where(
                    CustomerMemoryFact.tenant_id == tenant_id,
                    CustomerMemoryFact.customer_id == customer_id,
                    CustomerMemoryFact.status != MemoryStatus.DELETED,
                )
            ).all()
        )
        for fact in facts:
            fact.status = MemoryStatus.DELETED
            fact.memory_value = {"deleted": True}
        db.flush()
        return len(facts)
