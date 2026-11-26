"""PostgreSQL database, model, constraint, tenant isolation, and demo API tests."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.dependencies import get_db
from app.database.seed import seed_database
from app.database.session import check_database_connection, reset_engine
from app.models.appointment import Appointment
from app.models.audit_log import AuditLog
from app.models.call_summary import CallSummary
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.document_chunk import DocumentChunk
from app.models.enums import (
    AppointmentStatus,
    ConversationChannel,
    ConversationStatus,
    DocumentProcessingStatus,
    LeadStatus,
    MessageRole,
    SubscriptionStatus,
    UserRole,
)
from app.models.knowledge_document import KnowledgeDocument
from app.models.lead import Lead
from app.models.message import Message
from app.models.tenant import Tenant
from app.models.user import User
from app.services.customer_service import (
    get_customer_by_id_for_tenant,
    list_customers_for_tenant,
)


def _make_tenant(db: Session, slug: str, name: str = "Test Corp") -> Tenant:
    tenant = Tenant(
        name=name,
        slug=slug,
        subscription_status=SubscriptionStatus.ACTIVE,
        is_active=True,
    )
    db.add(tenant)
    db.flush()
    return tenant


def test_database_connection_and_readiness_when_configured(
    db_client: TestClient,
) -> None:
    """PostgreSQL SELECT 1 check and /api/v1/health/ready should report database=ok."""
    reset_engine()
    status_value, detail = check_database_connection()
    assert status_value == "ok"
    assert "SELECT 1" in detail

    response = db_client.get("/api/v1/health/ready")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["checks"]["database"]["status"] == "ok"
    reset_engine()


def test_all_models_creation_and_relationships(db_session: Session) -> None:
    """All 11 ORM models should persist and navigate SQLAlchemy relationships cleanly."""
    tenant = _make_tenant(db_session, "alpha-corp", "Alpha Corp")

    user = User(
        tenant_id=tenant.id,
        full_name="Alice Admin",
        email="alice@alpha.test",
        password_hash="hashed_secret_value",
        role=UserRole.ADMIN,
    )
    customer = Customer(
        tenant_id=tenant.id,
        full_name="Bob Prospect",
        email="bob@prospect.test",
        phone_number="555-0199",
        company_name="Prospect LLC",
        company_size="11-50",
        source="web",
    )
    db_session.add_all([user, customer])
    db_session.flush()

    now_utc = datetime.now(timezone.utc)
    conversation = Conversation(
        tenant_id=tenant.id,
        customer_id=customer.id,
        channel=ConversationChannel.VOICE,
        status=ConversationStatus.COMPLETED,
        started_at=now_utc - timedelta(minutes=10),
        ended_at=now_utc,
    )
    db_session.add(conversation)
    db_session.flush()

    message = Message(
        tenant_id=tenant.id,
        conversation_id=conversation.id,
        role=MessageRole.USER,
        content="We need 10 seats next month.",
    )
    lead = Lead(
        tenant_id=tenant.id,
        customer_id=customer.id,
        status=LeadStatus.HOT,
        score=85,
        budget=Decimal("12000.00"),
        purchase_timeline="30 days",
        purchase_intent="Team rollout",
        qualification_reason="Confirmed budget and timeline.",
    )
    appointment = Appointment(
        tenant_id=tenant.id,
        customer_id=customer.id,
        assigned_user_id=user.id,
        title="Product Demo",
        description="Walk through CRM workflow",
        start_time=now_utc + timedelta(days=1),
        end_time=now_utc + timedelta(days=1, minutes=30),
        status=AppointmentStatus.SCHEDULED,
    )
    summary = CallSummary(
        tenant_id=tenant.id,
        conversation_id=conversation.id,
        summary="Prospect wants 10 seats within 30 days.",
        sentiment="positive",
        key_requirements={"seats": 10},
        recommended_action="Send proposal after demo",
    )
    doc = KnowledgeDocument(
        tenant_id=tenant.id,
        filename="pricing.pdf",
        file_type="pdf",
        file_size=2048,
        processing_status=DocumentProcessingStatus.COMPLETED,
    )
    db_session.add_all([message, lead, appointment, summary, doc])
    db_session.flush()

    chunk = DocumentChunk(
        tenant_id=tenant.id,
        document_id=doc.id,
        chunk_index=0,
        content="Enterprise tier includes unlimited AI summaries.",
        chunk_metadata={"page": 1},
    )
    audit = AuditLog(
        tenant_id=tenant.id,
        user_id=user.id,
        action="CREATE_LEAD",
        entity_type="lead",
        entity_id=lead.id,
        details={"score": 85},
    )
    db_session.add_all([chunk, audit])
    db_session.commit()

    db_session.refresh(tenant)
    assert len(tenant.users) == 1
    assert len(tenant.customers) == 1
    assert conversation.call_summary is not None
    assert conversation.call_summary.id == summary.id
    assert len(conversation.messages) == 1
    assert len(doc.chunks) == 1
    assert appointment.assigned_user.id == user.id


def test_required_fields_and_foreign_key_constraints(db_session: Session) -> None:
    """Missing required columns and invalid foreign keys should raise IntegrityError."""
    tenant = _make_tenant(db_session, "fk-corp")

    # Missing required `full_name` on Customer
    bad_customer = Customer(tenant_id=tenant.id, email="noname@example.test")
    db_session.add(bad_customer)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Non-existent customer_id on Lead
    orphan_lead = Lead(
        tenant_id=tenant.id,
        customer_id=uuid.uuid4(),
        status=LeadStatus.COLD,
        score=20,
    )
    db_session.add(orphan_lead)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_unique_constraints_enforced(db_session: Session) -> None:
    """Unique tenant slugs and tenant-scoped customer/user emails must be enforced."""
    tenant_a = _make_tenant(db_session, "unique-slug")
    db_session.commit()

    duplicate_tenant = Tenant(name="Other", slug="unique-slug")
    db_session.add(duplicate_tenant)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    user_1 = User(
        tenant_id=tenant_a.id,
        full_name="User One",
        email="dup@tenant.test",
        password_hash="hash1",
        role=UserRole.VIEWER,
    )
    db_session.add(user_1)
    db_session.commit()

    user_2 = User(
        tenant_id=tenant_a.id,
        full_name="User Two",
        email="dup@tenant.test",
        password_hash="hash2",
        role=UserRole.VIEWER,
    )
    db_session.add(user_2)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_lead_score_and_appointment_time_constraints(db_session: Session) -> None:
    """PostgreSQL CHECK constraints must reject scores outside 0..100 and invalid times."""
    tenant = _make_tenant(db_session, "check-corp")
    customer = Customer(tenant_id=tenant.id, full_name="Lead Target", email="target@check.test")
    db_session.add(customer)
    db_session.flush()

    for invalid_score in (-1, 101):
        db_session.add(
            Lead(
                tenant_id=tenant.id,
                customer_id=customer.id,
                status=LeadStatus.WARM,
                score=invalid_score,
            )
        )
        with pytest.raises(IntegrityError):
            db_session.flush()
        db_session.rollback()

    now_utc = datetime.now(timezone.utc)
    bad_appt = Appointment(
        tenant_id=tenant.id,
        customer_id=customer.id,
        title="Invalid Window",
        start_time=now_utc + timedelta(hours=2),
        end_time=now_utc + timedelta(hours=1),
        status=AppointmentStatus.SCHEDULED,
    )
    db_session.add(bad_appt)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_deletion_rules_protect_historical_records_and_cascade_chunks(
    db_session: Session,
) -> None:
    """Deleting a customer with leads is RESTRICTed, while document chunks CASCADE."""
    tenant = _make_tenant(db_session, "delete-corp")
    customer = Customer(tenant_id=tenant.id, full_name="Protected Client", email="prot@del.test")
    doc = KnowledgeDocument(
        tenant_id=tenant.id,
        filename="faq.txt",
        file_type="txt",
        file_size=128,
    )
    db_session.add_all([customer, doc])
    db_session.flush()

    db_session.add(Lead(tenant_id=tenant.id, customer_id=customer.id, score=50))
    db_session.add(
        DocumentChunk(
            tenant_id=tenant.id,
            document_id=doc.id,
            chunk_index=0,
            content="Chunk content",
        )
    )
    db_session.commit()

    # Historical customer cannot be deleted when linked leads exist (RESTRICT)
    db_session.delete(customer)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Deleting derived KnowledgeDocument removes its DocumentChunks cleanly (CASCADE)
    db_session.delete(doc)
    db_session.commit()
    remaining_chunks = db_session.scalars(
        select(DocumentChunk).where(DocumentChunk.tenant_id == tenant.id)
    ).all()
    assert remaining_chunks == []


def test_multi_tenant_isolation_at_service_and_database_layers(
    db_session: Session,
) -> None:
    """Tenants cannot read or reference each other's customer records."""
    tenant_a = _make_tenant(db_session, "tenant-a", "Tenant A")
    tenant_b = _make_tenant(db_session, "tenant-b", "Tenant B")

    # Same email is permitted across distinct tenants
    cust_a = Customer(tenant_id=tenant_a.id, full_name="Shared Email A", email="shared@org.test")
    cust_b = Customer(tenant_id=tenant_b.id, full_name="Shared Email B", email="shared@org.test")
    db_session.add_all([cust_a, cust_b])
    db_session.commit()

    a_customers = list_customers_for_tenant(db_session, tenant_a.id)
    assert [c.id for c in a_customers] == [cust_a.id]
    assert get_customer_by_id_for_tenant(db_session, tenant_id=tenant_b.id, customer_id=cust_a.id) is None

    # Database composite FK prevents cross-tenant Lead -> Customer linkage
    cross_tenant_lead = Lead(
        tenant_id=tenant_b.id,
        customer_id=cust_a.id,
        status=LeadStatus.WARM,
        score=60,
    )
    db_session.add(cross_tenant_lead)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_demo_customer_api_create_list_duplicate_and_isolation(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """POST/GET /api/v1/demo/customers persists, rejects duplicates, and isolates tenants."""
    other_tenant = _make_tenant(db_session, "external-tenant", "External Tenant")
    db_session.add(
        Customer(
            tenant_id=other_tenant.id,
            full_name="Private Other Tenant Customer",
            email="private@other.test",
        )
    )
    db_session.commit()

    payload = {
        "full_name": "Rahul Sharma",
        "email": "rahul@example.com",
        "phone_number": "9876543210",
        "company_name": "ABC Technologies",
    }
    create_resp = db_client.post("/api/v1/demo/customers", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["full_name"] == "Rahul Sharma"
    assert created["email"] == "rahul@example.com"
    assert created["company_name"] == "ABC Technologies"

    # Duplicate email in demo tenant must return 409 Conflict
    dup_resp = db_client.post("/api/v1/demo/customers", json=payload)
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"] == "http_error"

    # GET returns demo tenant record(s) only, never `other_tenant`
    list_resp = db_client.get("/api/v1/demo/customers")
    assert list_resp.status_code == 200
    list_data = list_resp.json()
    assert list_data["count"] == 1
    emails = [c["email"] for c in list_data["customers"]]
    assert emails == ["rahul@example.com"]
    assert "private@other.test" not in emails


def test_seed_script_is_idempotent(db_session: Session) -> None:
    """Running seed_database twice populates demo data once without duplicates."""
    first = seed_database(db_session)
    assert first["tenants"] == 1
    assert first["users"] == 2
    assert first["customers"] == 5
    assert first["leads"] == 5
    assert first["appointments"] == 2
    assert first["conversations"] >= 2
    assert first["messages"] >= 4

    second = seed_database(db_session)
    assert all(count == 0 for count in second.values())


def test_get_db_session_cleanup_and_rollback(
    test_db_engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """get_db() must close the session cleanly and roll back on unhandled exceptions."""
    test_url = str(test_db_engine.url.render_as_string(hide_password=False))
    monkeypatch.setattr(settings, "DATABASE_URL", test_url)
    reset_engine()

    gen = get_db()
    session = next(gen)
    closed_flag = {"closed": False, "rolled_back": False}

    original_close = session.close
    original_rollback = session.rollback

    def tracked_close() -> None:
        closed_flag["closed"] = True
        original_close()

    def tracked_rollback() -> None:
        closed_flag["rolled_back"] = True
        original_rollback()

    session.close = tracked_close  # type: ignore[method-assign]
    session.rollback = tracked_rollback  # type: ignore[method-assign]

    assert session.execute(text("SELECT 1")).scalar() == 1
    with pytest.raises(RuntimeError):
        gen.throw(RuntimeError("simulated request failure"))

    assert closed_flag["rolled_back"] is True
    assert closed_flag["closed"] is True
    reset_engine()
