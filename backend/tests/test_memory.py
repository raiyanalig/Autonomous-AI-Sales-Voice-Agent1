"""Tests for Module 5 contextual customer memory, consent, extraction, versioning, and privacy."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.base import LLMProvider
from app.ai.exceptions import LLMResponseError, LLMTimeoutError
from app.ai.llm_service import LLMService, get_llm_service
from app.ai.schemas import (
    DetectedIntent,
    LLMGenerationConfig,
    LLMMessage,
    LLMProviderResult,
    TokenUsage,
)
from app.memory.memory_extractor import MemoryExtractor
from app.memory.memory_repository import MemoryRepository
from app.memory.memory_service import MemoryService, get_memory_service
from app.memory.memory_validator import MemoryValidator
from app.memory.schemas import ExtractedMemoryCandidate, ValidatedMemoryFact
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.customer_memory import CustomerMemoryFact
from app.models.enums import (
    ConversationChannel,
    ConversationStatus,
    MemoryConsentStatus,
    MemorySourceType,
    MemoryStatus,
    MessageRole,
)
from app.models.message import Message
from app.models.tenant import Tenant
from app.services.customer_service import get_or_create_demo_tenant


class ScriptedMemoryLLMProvider(LLMProvider):
    """Fake LLMProvider supporting both chat replies and scripted extraction JSON."""

    provider_name = "gemini"

    def __init__(self, extraction_payloads: list[str] | None = None) -> None:
        self.extraction_payloads = list(extraction_payloads or [])
        self.chat_system_prompts: list[str] = []
        self.fail_extraction_with: Exception | None = None

    def generate_reply(
        self,
        *,
        system_prompt: str,
        history: list[LLMMessage],
        user_message: str,
        config: LLMGenerationConfig,
        structured: bool = True,
    ) -> LLMProviderResult:
        self.chat_system_prompts.append(system_prompt)
        if "CUSTOMER CONTEXT:" in system_prompt:
            reply = "Welcome back! I see your company details from our earlier chat."
        else:
            reply = "Thanks! Tell me more about your workflow."

        return LLMProviderResult(
            response_text=reply,
            detected_intent=DetectedIntent.BUSINESS_REQUIREMENT,
            requires_human_assistance=False,
            provider="gemini",
            model=config.model,
            usage=TokenUsage(prompt_tokens=20, completion_tokens=10, total_tokens=30),
            duration_ms=15.0,
            is_mock=False,
        )

    def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema,
        config: LLMGenerationConfig,
    ) -> str:
        if self.fail_extraction_with is not None:
            raise self.fail_extraction_with
        if self.extraction_payloads:
            return self.extraction_payloads.pop(0)
        return json.dumps({"memories": []})


def _create_demo_customer(db: Session, email: str = "rahul.memory@example.test") -> Customer:
    tenant = get_or_create_demo_tenant(db)
    customer = Customer(
        tenant_id=tenant.id,
        full_name="Rahul Sharma",
        email=email,
        company_name="ABC Technologies",
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def _grant_consent(client: TestClient, customer_id: uuid.UUID) -> None:
    resp = client.patch(
        f"/api/v1/customers/{customer_id}/memory-preferences",
        json={
            "memory_enabled": True,
            "consent_status": "granted",
            "retention_days": 90,
        },
    )
    assert resp.status_code == 200
    assert resp.json()["memory_enabled"] is True


def test_extract_and_store_explicit_customer_facts(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Explicit facts extracted from a conversation are validated, traced, and stored."""
    customer = _create_demo_customer(db_session)
    _grant_consent(db_client, customer.id)

    extraction_json = json.dumps(
        {
            "memories": [
                {
                    "key": "company_name",
                    "value": "ABC Technologies",
                    "confidence": 0.99,
                    "source_type": "explicit",
                    "source_message_index": 0,
                },
                {
                    "key": "company_size",
                    "value": 50,
                    "confidence": 0.99,
                    "source_type": "explicit",
                    "source_message_index": 0,
                },
                {
                    "key": "current_crm",
                    "value": "Excel",
                    "confidence": 0.99,
                    "source_type": "explicit",
                    "source_message_index": 0,
                },
                {
                    "key": "budget",
                    "value": {"amount": 50000, "currency": "INR"},
                    "confidence": 0.98,
                    "source_type": "explicit",
                    "source_message_index": 0,
                },
            ]
        }
    )
    fake_llm = ScriptedMemoryLLMProvider([extraction_json])
    db_client.app.dependency_overrides[get_llm_service] = lambda: LLMService(provider=fake_llm)
    db_client.app.dependency_overrides[get_memory_service] = lambda: MemoryService(
        extractor=MemoryExtractor(provider=fake_llm)
    )

    chat_resp = db_client.post(
        "/api/v1/chat",
        json={
            "conversation_id": None,
            "customer_id": str(customer.id),
            "message": (
                "My company is ABC Technologies. We have 50 employees and currently "
                "use Excel for customer management. Our budget is around ₹50,000."
            ),
        },
    )
    assert chat_resp.status_code == 200
    conv_id = chat_resp.json()["conversation_id"]

    extract_resp = db_client.post(f"/api/v1/conversations/{conv_id}/memory/extract")
    assert extract_resp.status_code == 200
    body = extract_resp.json()
    assert body["status"] == "completed"
    assert body["saved_count"] == 4
    assert body["superseded_count"] == 0

    mem_resp = db_client.get(f"/api/v1/customers/{customer.id}/memory")
    assert mem_resp.status_code == 200
    mem_data = mem_resp.json()
    assert mem_data["count"] == 4
    by_key = {m["memory_key"]: m for m in mem_data["memories"]}
    assert by_key["company_name"]["memory_value"] == "ABC Technologies"
    assert by_key["company_size"]["memory_value"] == 50
    assert by_key["current_crm"]["memory_value"] == "Excel"
    assert by_key["budget"]["memory_value"] == {"amount": 50000.0, "currency": "INR"}
    assert by_key["company_size"]["source_conversation_id"] == conv_id
    assert by_key["company_size"]["source_message_id"] is not None


def test_reject_malformed_extraction_and_unsupported_keys_and_low_confidence(
    db_session: Session,
) -> None:
    """Malformed JSON raises LLMResponseError; unsupported keys and low confidence are rejected."""
    customer = _create_demo_customer(db_session, "val@example.test")
    conv = Conversation(
        tenant_id=customer.tenant_id,
        customer_id=customer.id,
        channel=ConversationChannel.WEB,
        status=ConversationStatus.ACTIVE,
    )
    db_session.add(conv)
    db_session.flush()
    msg = Message(
        tenant_id=customer.tenant_id,
        conversation_id=conv.id,
        role=MessageRole.USER,
        content="Maybe around 10 employees, not sure.",
    )
    db_session.add(msg)
    db_session.commit()

    bad_provider = ScriptedMemoryLLMProvider(["{broken-json"])
    extractor = MemoryExtractor(provider=bad_provider)
    with pytest.raises(LLMResponseError):
        extractor.extract_from_messages(conversation_id=conv.id, messages=[msg])

    validator = MemoryValidator(confidence_threshold=0.75)
    candidates = [
        ExtractedMemoryCandidate(
            key="arbitrary_secret_key",
            value="hack",
            confidence=0.99,
            source_type=MemorySourceType.EXPLICIT,
        ),
        ExtractedMemoryCandidate(
            key="company_size",
            value=10,
            confidence=0.45,
            source_type=MemorySourceType.EXTRACTED,
        ),
        ExtractedMemoryCandidate(
            key="company_size",
            value=-5,
            confidence=0.95,
            source_type=MemorySourceType.EXPLICIT,
        ),
        ExtractedMemoryCandidate(
            key="industry",
            value="Logistics",
            confidence=0.90,
            source_type=MemorySourceType.EXPLICIT,
            source_message_index=0,
        ),
    ]
    accepted, rejected = validator.validate_candidates(
        candidates=candidates,
        conversation_id=conv.id,
        customer_messages=[msg],
    )
    assert len(accepted) == 1
    assert accepted[0].memory_key == "industry"
    assert len(rejected) == 3


def test_returning_customer_recall_and_correction_preserves_history(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Memories persist across separate conversations and corrections supersede old versions."""
    customer = _create_demo_customer(db_session, "returning@example.test")
    _grant_consent(db_client, customer.id)

    conv1_extract = json.dumps(
        {
            "memories": [
                {
                    "key": "company_name",
                    "value": "ABC Technologies",
                    "confidence": 0.99,
                    "source_type": "explicit",
                    "source_message_index": 0,
                },
                {
                    "key": "company_size",
                    "value": 50,
                    "confidence": 0.99,
                    "source_type": "explicit",
                    "source_message_index": 0,
                },
                {
                    "key": "current_crm",
                    "value": "Excel",
                    "confidence": 0.99,
                    "source_type": "explicit",
                    "source_message_index": 0,
                },
            ]
        }
    )
    conv2_correction = json.dumps(
        {
            "memories": [
                {
                    "key": "company_size",
                    "value": 65,
                    "confidence": 0.99,
                    "source_type": "explicit",
                    "source_message_index": 0,
                }
            ]
        }
    )
    fake_llm = ScriptedMemoryLLMProvider([conv1_extract, conv2_correction])
    db_client.app.dependency_overrides[get_llm_service] = lambda: LLMService(provider=fake_llm)
    db_client.app.dependency_overrides[get_memory_service] = lambda: MemoryService(
        extractor=MemoryExtractor(provider=fake_llm)
    )

    # First conversation + complete triggers checkpoint extraction
    conv1_resp = db_client.post(
        "/api/v1/chat",
        json={
            "conversation_id": None,
            "customer_id": str(customer.id),
            "message": "My company is ABC Technologies. We have 50 employees and use Excel.",
            "end_conversation": True,
        },
    )
    assert conv1_resp.status_code == 200
    assert conv1_resp.json()["memory_used"] is False

    # Second conversation for the same customer must inject CUSTOMER CONTEXT
    conv2_resp = db_client.post(
        "/api/v1/chat",
        json={
            "conversation_id": None,
            "customer_id": str(customer.id),
            "message": "We now have 65 employees.",
        },
    )
    assert conv2_resp.status_code == 200
    conv2_data = conv2_resp.json()
    assert conv2_data["memory_used"] is True
    assert "ABC Technologies" in fake_llm.chat_system_prompts[1]
    assert "50 employees" in fake_llm.chat_system_prompts[1]
    assert "Excel" in fake_llm.chat_system_prompts[1]

    # Complete second conversation -> supersedes company_size 50 with 65
    complete_resp = db_client.post(
        f"/api/v1/conversations/{conv2_data['conversation_id']}/complete"
    )
    assert complete_resp.status_code == 200
    ext = complete_resp.json()["memory_extraction"]
    assert ext["status"] == "completed"
    assert ext["superseded_count"] == 1

    # Active memories show 65; repository history keeps 50 as SUPERSEDED
    active_resp = db_client.get(f"/api/v1/customers/{customer.id}/memory")
    active_by_key = {m["memory_key"]: m for m in active_resp.json()["memories"]}
    assert active_by_key["company_size"]["memory_value"] == 65

    repo = MemoryRepository()
    history = repo.get_fact_history(
        db_session,
        tenant_id=customer.tenant_id,
        customer_id=customer.id,
        memory_key="company_size",
    )
    assert len(history) == 2
    assert history[0].status == MemoryStatus.SUPERSEDED
    assert history[0].memory_value == 50
    assert history[0].superseded_by_id == history[1].id
    assert history[1].status == MemoryStatus.ACTIVE
    assert history[1].memory_value == 65


def test_respects_disabled_and_unknown_memory_preferences(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """When memory consent is unknown or opted out, extraction and injection are blocked."""
    customer = _create_demo_customer(db_session, "optout@example.test")
    fake_llm = ScriptedMemoryLLMProvider(
        [
            json.dumps(
                {
                    "memories": [
                        {
                            "key": "company_name",
                            "value": "Secret Co",
                            "confidence": 0.99,
                            "source_type": "explicit",
                        }
                    ]
                }
            )
        ]
    )
    db_client.app.dependency_overrides[get_llm_service] = lambda: LLMService(provider=fake_llm)
    db_client.app.dependency_overrides[get_memory_service] = lambda: MemoryService(
        extractor=MemoryExtractor(provider=fake_llm)
    )

    # Consent starts UNKNOWN -> extraction endpoint rejects with 409; chat does not inject
    chat_resp = db_client.post(
        "/api/v1/chat",
        json={
            "conversation_id": None,
            "customer_id": str(customer.id),
            "message": "My company is Secret Co.",
        },
    )
    assert chat_resp.status_code == 200
    assert chat_resp.json()["memory_used"] is False
    conv_id = chat_resp.json()["conversation_id"]

    blocked_extract = db_client.post(f"/api/v1/conversations/{conv_id}/memory/extract")
    assert blocked_extract.status_code == 409

    # Grant, extract, then opt out -> opted-out customer receives no memory recall
    _grant_consent(db_client, customer.id)
    assert db_client.post(f"/api/v1/conversations/{conv_id}/memory/extract").status_code == 200

    opt_out_resp = db_client.patch(
        f"/api/v1/customers/{customer.id}/memory-preferences",
        json={"memory_enabled": False, "consent_status": "opted_out"},
    )
    assert opt_out_resp.status_code == 200
    assert opt_out_resp.json()["memory_enabled"] is False

    assert db_client.get(f"/api/v1/customers/{customer.id}/memory").json()["count"] == 0

    next_chat = db_client.post(
        "/api/v1/chat",
        json={
            "conversation_id": None,
            "customer_id": str(customer.id),
            "message": "Hello again",
        },
    )
    assert next_chat.status_code == 200
    assert next_chat.json()["memory_used"] is False
    assert "CUSTOMER CONTEXT:" not in fake_llm.chat_system_prompts[-1]


def test_cross_tenant_memory_isolation_and_missing_customer(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Cross-tenant customer/conversation access and unknown customer IDs return 404."""
    other_tenant = Tenant(name="Other Memory Org", slug="other-memory-org")
    db_session.add(other_tenant)
    db_session.flush()

    other_customer = Customer(
        tenant_id=other_tenant.id,
        full_name="Other Tenant User",
        email="other@isolated.test",
    )
    db_session.add(other_customer)
    db_session.flush()

    other_conv = Conversation(
        tenant_id=other_tenant.id,
        customer_id=other_customer.id,
        channel=ConversationChannel.WEB,
        status=ConversationStatus.ACTIVE,
    )
    db_session.add(other_conv)
    db_session.commit()

    assert db_client.get(f"/api/v1/customers/{other_customer.id}/memory").status_code == 404
    assert (
        db_client.patch(
            f"/api/v1/customers/{other_customer.id}/memory-preferences",
            json={"memory_enabled": True, "consent_status": "granted"},
        ).status_code
        == 404
    )
    assert db_client.delete(f"/api/v1/customers/{other_customer.id}/memory").status_code == 404
    assert (
        db_client.post(f"/api/v1/conversations/{other_conv.id}/memory/extract").status_code == 404
    )
    assert db_client.get(f"/api/v1/customers/{uuid.uuid4()}/memory").status_code == 404


def test_delete_customer_memories_preserves_conversation_history(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Deleting customer memories scrubs long-term facts without deleting messages."""
    customer = _create_demo_customer(db_session, "delete-mem@example.test")
    _grant_consent(db_client, customer.id)

    fake_llm = ScriptedMemoryLLMProvider(
        [
            json.dumps(
                {
                    "memories": [
                        {
                            "key": "company_name",
                            "value": "DeleteMe Corp",
                            "confidence": 0.99,
                            "source_type": "explicit",
                        }
                    ]
                }
            )
        ]
    )
    db_client.app.dependency_overrides[get_llm_service] = lambda: LLMService(provider=fake_llm)
    db_client.app.dependency_overrides[get_memory_service] = lambda: MemoryService(
        extractor=MemoryExtractor(provider=fake_llm)
    )

    chat_resp = db_client.post(
        "/api/v1/chat",
        json={
            "conversation_id": None,
            "customer_id": str(customer.id),
            "message": "My company is DeleteMe Corp.",
            "end_conversation": True,
        },
    )
    conv_id = uuid.UUID(chat_resp.json()["conversation_id"])

    del_resp = db_client.delete(f"/api/v1/customers/{customer.id}/memory")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted_count"] == 1
    assert del_resp.json()["conversation_history_preserved"] is True

    assert db_client.get(f"/api/v1/customers/{customer.id}/memory").json()["count"] == 0

    stored_msgs = db_session.scalars(
        select(Message).where(Message.conversation_id == conv_id)
    ).all()
    assert len(stored_msgs) == 2

    deleted_facts = db_session.scalars(
        select(CustomerMemoryFact).where(CustomerMemoryFact.customer_id == customer.id)
    ).all()
    assert len(deleted_facts) == 1
    assert deleted_facts[0].status == MemoryStatus.DELETED
    assert deleted_facts[0].memory_value == {"deleted": True}


def test_expired_memories_are_not_retrieved(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Memories whose expires_at is in the past must not be returned or injected."""
    customer = _create_demo_customer(db_session, "expired@example.test")
    _grant_consent(db_client, customer.id)

    repo = MemoryRepository()
    past_time = datetime.now(timezone.utc) - timedelta(days=1)
    future_time = datetime.now(timezone.utc) + timedelta(days=30)

    repo.upsert_fact(
        db_session,
        tenant_id=customer.tenant_id,
        customer_id=customer.id,
        fact=ValidatedMemoryFact(
            memory_key="industry",
            memory_value="Retail",
            confidence_score=Decimal("0.950"),
            source_type=MemorySourceType.EXPLICIT,
            is_confirmed=True,
        ),
        expires_at=past_time,
    )
    repo.upsert_fact(
        db_session,
        tenant_id=customer.tenant_id,
        customer_id=customer.id,
        fact=ValidatedMemoryFact(
            memory_key="company_name",
            memory_value="Fresh Co",
            confidence_score=Decimal("0.950"),
            source_type=MemorySourceType.EXPLICIT,
            is_confirmed=True,
        ),
        expires_at=future_time,
    )
    db_session.commit()

    resp = db_client.get(f"/api/v1/customers/{customer.id}/memory")
    assert resp.status_code == 200
    keys = [m["memory_key"] for m in resp.json()["memories"]]
    assert keys == ["company_name"]


def test_extraction_failure_and_chat_resilience(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Explicit extract raises 504 on timeout; checkpoint extraction fails safely without breaking chat."""
    customer = _create_demo_customer(db_session, "resilient@example.test")
    _grant_consent(db_client, customer.id)

    failing_llm = ScriptedMemoryLLMProvider()
    failing_llm.fail_extraction_with = LLMTimeoutError(
        "Extraction timed out.", provider="gemini"
    )
    db_client.app.dependency_overrides[get_llm_service] = lambda: LLMService(provider=failing_llm)
    db_client.app.dependency_overrides[get_memory_service] = lambda: MemoryService(
        extractor=MemoryExtractor(provider=failing_llm)
    )

    # Ordinary chat with end_conversation=True MUST succeed even though extraction fails
    chat_resp = db_client.post(
        "/api/v1/chat",
        json={
            "conversation_id": None,
            "customer_id": str(customer.id),
            "message": "We are exploring CRM options.",
            "end_conversation": True,
        },
    )
    assert chat_resp.status_code == 200
    conv_id = chat_resp.json()["conversation_id"]

    # Explicit extraction endpoint returns controlled 504 error
    extract_resp = db_client.post(f"/api/v1/conversations/{conv_id}/memory/extract")
    assert extract_resp.status_code == 504
    assert extract_resp.json()["error"] == "llm_timeout"
