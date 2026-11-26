"""Tests for Module 4 LLM integration, conversation persistence, and error handling."""

from types import SimpleNamespace
import uuid

from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.base import LLMProvider
from app.ai.llm_service import LLMService, get_llm_service
from app.ai.provider import GeminiProvider
from app.ai.schemas import (
    DetectedIntent,
    LLMGenerationConfig,
    LLMMessage,
    LLMProviderResult,
    StructuredSalesOutput,
    TokenUsage,
)
from app.core.config import Settings, settings
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.enums import ConversationChannel, ConversationStatus, MessageRole
from app.models.message import Message
from app.models.tenant import Tenant


class RecordingFakeProvider(LLMProvider):
    """Fake LLMProvider recording supplied history for unit/integration assertions."""

    provider_name = "gemini"

    def __init__(self, reply_text: str = "Hello! How can I help your sales team?") -> None:
        self.reply_text = reply_text
        self.calls: list[dict] = []

    def generate_reply(
        self,
        *,
        system_prompt: str,
        history: list[LLMMessage],
        user_message: str,
        config: LLMGenerationConfig,
        structured: bool = True,
    ) -> LLMProviderResult:
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "history": history,
                "user_message": user_message,
                "config": config,
                "structured": structured,
            }
        )
        return LLMProviderResult(
            response_text=self.reply_text,
            detected_intent=DetectedIntent.BUSINESS_REQUIREMENT,
            requires_human_assistance=False,
            provider="gemini",
            model=config.model,
            usage=TokenUsage(prompt_tokens=20, completion_tokens=12, total_tokens=32),
            duration_ms=42.5,
            is_mock=False,
        )


def test_chat_creates_new_conversation_and_persists_messages(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """POST /api/v1/chat with conversation_id=None creates conversation + 2 messages."""
    fake_provider = RecordingFakeProvider("Certainly! Tell me about your team size.")
    db_client.app.dependency_overrides[get_llm_service] = lambda: LLMService(
        provider=fake_provider
    )

    response = db_client.post(
        "/api/v1/chat",
        json={
            "conversation_id": None,
            "message": "I need CRM software for my company.",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    conv_id = uuid.UUID(payload["conversation_id"])
    assert payload["response"] == "Certainly! Tell me about your team size."
    assert payload["provider"] == "gemini"
    assert payload["model"] == settings.LLM_MODEL
    assert payload["detected_intent"] == "BUSINESS_REQUIREMENT"
    assert payload["requires_human_assistance"] is False
    assert payload["is_mock"] is False

    conv = db_session.scalar(select(Conversation).where(Conversation.id == conv_id))
    assert conv is not None
    assert conv.status == ConversationStatus.ACTIVE

    msgs = list(
        db_session.scalars(
            select(Message)
            .where(Message.conversation_id == conv_id)
            .order_by(Message.created_at.asc())
        ).all()
    )
    assert [(m.role, m.content) for m in msgs] == [
        (MessageRole.USER, "I need CRM software for my company."),
        (MessageRole.ASSISTANT, "Certainly! Tell me about your team size."),
    ]


def test_chat_continues_existing_conversation_and_loads_recent_context_limit(
    db_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Continuing a conversation sends up to LLM_CONTEXT_MESSAGE_LIMIT recent turns."""
    monkeypatch.setattr(settings, "LLM_CONTEXT_MESSAGE_LIMIT", 2)
    fake_provider = RecordingFakeProvider("Got it, thanks for sharing!")
    db_client.app.dependency_overrides[get_llm_service] = lambda: LLMService(
        provider=fake_provider
    )

    turn1 = db_client.post("/api/v1/chat", json={"conversation_id": None, "message": "Hi"})
    conv_id = turn1.json()["conversation_id"]

    turn2 = db_client.post(
        "/api/v1/chat",
        json={"conversation_id": conv_id, "message": "We have 25 reps."},
    )
    assert turn2.status_code == 200
    assert [(m.role, m.content) for m in fake_provider.calls[1]["history"]] == [
        ("user", "Hi"),
        ("assistant", "Got it, thanks for sharing!"),
    ]

    turn3 = db_client.post(
        "/api/v1/chat",
        json={"conversation_id": conv_id, "message": "We want faster follow-ups."},
    )
    assert turn3.status_code == 200
    # Context limit of 2 keeps only the most recent 2 turns (turn 2 user + turn 2 assistant)
    assert len(fake_provider.calls[2]["history"]) == 2
    assert [(m.role, m.content) for m in fake_provider.calls[2]["history"]] == [
        ("user", "We have 25 reps."),
        ("assistant", "Got it, thanks for sharing!"),
    ]

    history_resp = db_client.get(f"/api/v1/chat/{conv_id}/messages")
    assert history_resp.status_code == 200
    assert len(history_resp.json()["messages"]) == 6


def test_chat_rejects_invalid_nonexistent_and_completed_conversation_ids(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Invalid UUID -> 422; unknown UUID -> 404; completed conversation -> 409."""
    invalid_uuid_resp = db_client.post(
        "/api/v1/chat",
        json={"conversation_id": "not-a-uuid", "message": "Hello"},
    )
    assert invalid_uuid_resp.status_code == 422

    missing_resp = db_client.post(
        "/api/v1/chat",
        json={"conversation_id": str(uuid.uuid4()), "message": "Hello"},
    )
    assert missing_resp.status_code == 404

    fake_provider = RecordingFakeProvider("Hi there!")
    db_client.app.dependency_overrides[get_llm_service] = lambda: LLMService(
        provider=fake_provider
    )
    first = db_client.post("/api/v1/chat", json={"conversation_id": None, "message": "Hello"})
    conv_id = uuid.UUID(first.json()["conversation_id"])

    conv = db_session.scalar(select(Conversation).where(Conversation.id == conv_id))
    assert conv is not None
    conv.status = ConversationStatus.COMPLETED
    db_session.commit()

    closed_resp = db_client.post(
        "/api/v1/chat",
        json={"conversation_id": str(conv_id), "message": "One more question"},
    )
    assert closed_resp.status_code == 409


def test_chat_prevents_cross_tenant_conversation_access(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Conversations owned by another tenant must return 404 on chat & history endpoints."""
    other_tenant = Tenant(name="Other Corp", slug="other-corp-chat")
    db_session.add(other_tenant)
    db_session.flush()

    other_customer = Customer(
        tenant_id=other_tenant.id,
        full_name="Other Client",
        email="client@other-chat.test",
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

    chat_resp = db_client.post(
        "/api/v1/chat",
        json={"conversation_id": str(other_conv.id), "message": "Can I hijack this?"},
    )
    assert chat_resp.status_code == 404

    hist_resp = db_client.get(f"/api/v1/chat/{other_conv.id}/messages")
    assert hist_resp.status_code == 404


def test_missing_api_credentials_returns_503_and_preserves_user_message(
    db_client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing GEMINI_API_KEY fails safely with 503 and preserves conversation_id for retry."""
    monkeypatch.setattr(settings, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)

    resp = db_client.post(
        "/api/v1/chat",
        json={"conversation_id": None, "message": "Hello SalesPilot"},
    )

    assert resp.status_code == 503
    body = resp.json()
    assert body["error"] == "llm_not_configured"
    assert body["details"]["retryable"] is False
    preserved_conv_id = uuid.UUID(body["details"]["conversation_id"])

    msgs = list(
        db_session.scalars(
            select(Message).where(Message.conversation_id == preserved_conv_id)
        ).all()
    )
    assert len(msgs) == 1
    assert msgs[0].role == MessageRole.USER
    assert msgs[0].content == "Hello SalesPilot"


def test_provider_timeout_and_safe_retry_without_duplicate_user_message(
    db_client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Timeout returns 504; retrying the same message does NOT duplicate USER message."""
    monkeypatch.setattr(settings, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "fake-test-key")

    class TimeoutClient:
        def __init__(self, api_key: str) -> None:
            self.models = SimpleNamespace(generate_content=self._raise_timeout)

        def _raise_timeout(self, **_kwargs):
            raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr("app.ai.provider.genai.Client", TimeoutClient)

    first_attempt = db_client.post(
        "/api/v1/chat",
        json={"conversation_id": None, "message": "Tell me about CRM automation."},
    )
    assert first_attempt.status_code == 504
    err = first_attempt.json()
    assert err["error"] == "llm_timeout"
    assert err["details"]["retryable"] is True
    conv_id = err["details"]["conversation_id"]

    # Now provider recovers and user retries with the returned conversation_id
    class SuccessClient:
        def __init__(self, api_key: str) -> None:
            self.models = SimpleNamespace(generate_content=self._ok)

        def _ok(self, **_kwargs):
            return SimpleNamespace(
                text='{"response_text":"I can help automate your CRM!","detected_intent":"PRODUCT_QUESTION","requires_human_assistance":false}',
                usage_metadata=SimpleNamespace(
                    prompt_token_count=10,
                    candidates_token_count=8,
                    total_token_count=18,
                ),
            )

    monkeypatch.setattr("app.ai.provider.genai.Client", SuccessClient)

    retry_attempt = db_client.post(
        "/api/v1/chat",
        json={"conversation_id": conv_id, "message": "Tell me about CRM automation."},
    )
    assert retry_attempt.status_code == 200
    assert retry_attempt.json()["response"] == "I can help automate your CRM!"

    msgs = list(
        db_session.scalars(
            select(Message)
            .where(Message.conversation_id == uuid.UUID(conv_id))
            .order_by(Message.created_at.asc())
        ).all()
    )
    assert [(m.role, m.content) for m in msgs] == [
        (MessageRole.USER, "Tell me about CRM automation."),
        (MessageRole.ASSISTANT, "I can help automate your CRM!"),
    ]


def test_provider_rate_limit_and_malformed_response_handling(
    db_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Rate limits return 429 and malformed/empty AI output returns 502."""
    monkeypatch.setattr(settings, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "fake-test-key")

    class RateLimitClient:
        def __init__(self, api_key: str) -> None:
            self.models = SimpleNamespace(generate_content=self._raise_429)

        def _raise_429(self, **_kwargs):
            raise genai_errors.APIError(429, {"error": {"message": "Quota exceeded"}})

    monkeypatch.setattr("app.ai.provider.genai.Client", RateLimitClient)
    rate_resp = db_client.post(
        "/api/v1/chat",
        json={"conversation_id": None, "message": "Hello"},
    )
    assert rate_resp.status_code == 429
    assert rate_resp.json()["error"] == "llm_rate_limit"

    class MalformedClient:
        def __init__(self, api_key: str) -> None:
            self.models = SimpleNamespace(generate_content=self._bad_json)

        def _bad_json(self, **_kwargs):
            return SimpleNamespace(text="{not valid json", usage_metadata=None)

    monkeypatch.setattr("app.ai.provider.genai.Client", MalformedClient)
    malformed_resp = db_client.post(
        "/api/v1/chat",
        json={"conversation_id": None, "message": "Hello"},
    )
    assert malformed_resp.status_code == 502
    assert malformed_resp.json()["error"] == "llm_invalid_response"


def test_structured_output_validation_and_gemini_provider_parsing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """StructuredSalesOutput validates allowed intents and rejects blank replies."""
    valid = StructuredSalesOutput(
        response_text="Happy to connect you with our team.",
        detected_intent=DetectedIntent.HUMAN_ASSISTANCE,
        requires_human_assistance=True,
    )
    assert valid.detected_intent == DetectedIntent.HUMAN_ASSISTANCE
    assert valid.requires_human_assistance is True

    with pytest.raises(ValidationError):
        StructuredSalesOutput(
            response_text="   ",
            detected_intent=DetectedIntent.GREETING,
            requires_human_assistance=False,
        )

    with pytest.raises(ValidationError):
        StructuredSalesOutput.model_validate_json(
            '{"response_text": "Hi", "detected_intent": "BOOK_MEETING", "requires_human_assistance": false}'
        )

    # Verify GeminiProvider uses HttpOptions timeout in ms and parses structured output
    captured = {}

    class SpyClient:
        def __init__(self, api_key: str) -> None:
            captured["api_key"] = api_key
            self.models = SimpleNamespace(generate_content=self._ok)

        def _ok(self, **kwargs):
            captured["kwargs"] = kwargs
            return SimpleNamespace(
                text='{"response_text":"Welcome!","detected_intent":"GREETING","requires_human_assistance":false}',
                usage_metadata=SimpleNamespace(
                    prompt_token_count=15,
                    candidates_token_count=5,
                    total_token_count=20,
                ),
            )

    monkeypatch.setattr("app.ai.provider.genai.Client", SpyClient)
    provider = GeminiProvider(api_key="unit-test-secret-never-logged")
    result = provider.generate_reply(
        system_prompt="System prompt",
        history=[LLMMessage(role="user", content="Prev"), LLMMessage(role="assistant", content="Ans")],
        user_message="Hi!",
        config=LLMGenerationConfig(
            model="gemini-2.5-flash",
            temperature=0.3,
            max_output_tokens=256,
            timeout_seconds=12.5,
        ),
        structured=True,
    )
    assert result.response_text == "Welcome!"
    assert result.detected_intent == DetectedIntent.GREETING
    assert result.usage is not None and result.usage.total_tokens == 20
    assert captured["kwargs"]["config"].http_options.timeout == 12500


def test_settings_reject_mock_provider_in_production() -> None:
    """Production settings must disallow the offline mock LLM provider."""
    with pytest.raises(ValidationError):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            LLM_PROVIDER="mock",
            CORS_ORIGINS=["https://app.salespilot.ai"],
        )
