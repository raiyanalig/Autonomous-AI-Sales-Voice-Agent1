"""Tests for Module 7: Agentic AI function calling, CRM, appointments, escalation, and summary."""

from datetime import datetime, timedelta, timezone
import json
from types import SimpleNamespace
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.agent.agent_service import AgentOrchestratorService, get_agent_service
from app.agent.tool_executor import AgentToolExecutor
from app.ai.base import LLMProvider
from app.ai.exceptions import LLMTimeoutError
from app.ai.provider import GeminiProvider
from app.ai.schemas import (
    AgentTurnResult,
    ExecutedToolTrace,
    LLMGenerationConfig,
    LLMMessage,
    TokenUsage,
)
from app.intelligence.intelligence_service import (
    ConversationIntelligenceService,
    get_intelligence_service,
)
from app.models.appointment import Appointment
from app.models.audit_log import AuditLog
from app.models.call_summary import CallSummary
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.enums import (
    AppointmentStatus,
    ConversationChannel,
    ConversationStatus,
    LeadStatus,
)
from app.models.lead import Lead
from app.models.tenant import Tenant
from app.rag.embeddings import MockEmbeddingProvider
from app.rag.knowledge_service import KnowledgeService, get_knowledge_service
from app.services.customer_service import get_or_create_demo_tenant


class ScriptedAgentProvider(LLMProvider):
    """Fake LLMProvider driving multi-turn tool calling for end-to-end scenario tests."""

    provider_name = "gemini"

    def __init__(self, script_fn, intelligence_payload: dict | None = None) -> None:
        self._script_fn = script_fn
        self._intelligence_payload = intelligence_payload or {
            "qualification": {
                "company_size": 75,
                "budget_available": "CONFIRMED",
                "budget_amount": 30000.0,
                "budget_currency": "USD",
                "product_interest": "SalesPilot CRM",
                "purchase_intention_level": "HIGH",
                "purchase_intention_summary": "Ready to evaluate Enterprise CRM",
                "purchase_timeline": "Next week",
                "timeline_urgency": "IMMEDIATE",
                "business_requirements": ["Lead scoring", "Calendar sync"],
                "current_solution": "Excel",
                "has_decision_authority": "YES",
            },
            "sentiment": {
                "sentiment": "POSITIVE",
                "frustration": False,
                "urgency": "HIGH",
                "buying_interest": "HIGH",
                "objections": [],
                "human_handoff_required": False,
                "summary": "Customer inquired about Enterprise CRM and booked a demo.",
                "recommended_action": "Prepare custom demo environment.",
            },
        }
        self.system_prompts: list[str] = []

    def generate_reply(self, **_kwargs):
        raise NotImplementedError

    def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema,
        config: LLMGenerationConfig,
    ) -> str:
        if response_schema.__name__ == "_SummaryNarrativePayload":
            return json.dumps(
                {
                    "summary": "Customer discussed SalesPilot CRM, qualified as HOT, and scheduled a demo.",
                    "recommended_action": "Host discovery demo tomorrow at 11:00 UTC.",
                }
            )
        return json.dumps(self._intelligence_payload)

    def generate_with_tools(
        self,
        *,
        system_prompt: str,
        history: list[LLMMessage],
        user_message: str,
        tools,
        tool_executor,
        config: LLMGenerationConfig,
        max_steps: int = 5,
    ) -> AgentTurnResult:
        self.system_prompts.append(system_prompt)
        reply, traces = self._script_fn(
            system_prompt=system_prompt,
            history=history,
            user_message=user_message,
            tool_executor=tool_executor,
        )
        return AgentTurnResult(
            response_text=reply,
            provider="gemini",
            model=config.model,
            executed_tools=traces,
            usage=TokenUsage(prompt_tokens=40, completion_tokens=20, total_tokens=60),
            duration_ms=30.0,
            is_mock=False,
        )


def test_scenarios_1_2_3_4_6_rag_crm_booking_reschedule_and_summary(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """End-to-end: RAG -> Lead/CRM update -> Check & Confirm Book -> Reschedule -> Call Summary."""
    tenant = get_or_create_demo_tenant(db_session)
    customer = Customer(
        tenant_id=tenant.id,
        full_name="Priya Patel",
        email="priya@acme-demo.com",
        company_name="Acme Demo Inc",
    )
    db_session.add(customer)
    db_session.commit()
    db_session.refresh(customer)

    tomorrow_11 = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
        hour=11, minute=0, second=0, microsecond=0
    )
    tomorrow_14 = tomorrow_11.replace(hour=14)
    booked_appt_holder: dict[str, str] = {}

    def script_fn(*, system_prompt, history, user_message, tool_executor):
        traces: list[ExecutedToolTrace] = []
        lowered = user_message.lower()

        if "what does your crm" in lowered:
            # Scenario 1: RAG answer grounded in uploaded doc
            return (
                "SalesPilot CRM automates lead qualification and costs $79/user/month.",
                traces,
            )

        if "want to buy" in lowered:
            # Scenario 2: Update customer + lead in CRM
            c_out = tool_executor(
                "update_customer",
                {"customer_id": str(customer.id), "company_size": "75"},
            )
            traces.append(
                ExecutedToolTrace(
                    tool_name="update_customer",
                    arguments={"company_size": "75"},
                    success=c_out["success"],
                    result=c_out,
                )
            )
            l_out = tool_executor(
                "update_lead",
                {
                    "customer_id": str(customer.id),
                    "status": "HOT",
                    "score": 88,
                    "product_interest": "SalesPilot CRM",
                    "budget": 30000,
                    "purchase_intent": "Wants to buy Enterprise CRM",
                },
            )
            traces.append(
                ExecutedToolTrace(
                    tool_name="update_lead",
                    arguments={"status": "HOT", "score": 88},
                    success=l_out["success"],
                    result=l_out,
                )
            )
            return "Great! I have updated your CRM profile and would love to help you get started.", traces

        if "yes, confirm" in lowered:
            # Scenario 3b: Book after explicit confirmation
            booked = tool_executor(
                "book_appointment",
                {
                    "customer_id": str(customer.id),
                    "title": "SalesPilot CRM Demo",
                    "start_time": tomorrow_11.isoformat(),
                    "duration_minutes": 30,
                    "customer_confirmed": True,
                },
            )
            booked_appt_holder["id"] = booked["appointment_id"]
            traces.append(
                ExecutedToolTrace(
                    tool_name="book_appointment",
                    arguments={"start_time": tomorrow_11.isoformat(), "customer_confirmed": True},
                    success=booked["success"],
                    result=booked,
                )
            )
            return f"Your demo is confirmed for {tomorrow_11.isoformat()}.", traces

        if "11 am" in lowered:
            # Scenario 3a: Check availability and verify unconfirmed booking is refused
            avail = tool_executor(
                "check_appointment_availability",
                {"start_time": tomorrow_11.isoformat(), "duration_minutes": 30},
            )
            traces.append(
                ExecutedToolTrace(
                    tool_name="check_appointment_availability",
                    arguments={"start_time": tomorrow_11.isoformat()},
                    success=avail["success"],
                    result=avail,
                )
            )
            unconfirmed = tool_executor(
                "book_appointment",
                {
                    "customer_id": str(customer.id),
                    "title": "SalesPilot CRM Demo",
                    "start_time": tomorrow_11.isoformat(),
                    "customer_confirmed": False,
                },
            )
            assert unconfirmed["success"] is False
            assert unconfirmed["requires_confirmation"] is True
            return "Tomorrow at 11:00 UTC is available. Please confirm if I should book it.", traces

        if "reschedule" in lowered:
            # Scenario 4: Check new slot availability and reschedule existing appointment
            avail = tool_executor(
                "check_appointment_availability",
                {"start_time": tomorrow_14.isoformat(), "duration_minutes": 30},
            )
            traces.append(
                ExecutedToolTrace(
                    tool_name="check_appointment_availability",
                    arguments={"start_time": tomorrow_14.isoformat()},
                    success=avail["success"],
                    result=avail,
                )
            )
            resched = tool_executor(
                "reschedule_appointment",
                {
                    "appointment_id": booked_appt_holder["id"],
                    "start_time": tomorrow_14.isoformat(),
                    "end_time": (tomorrow_14 + timedelta(minutes=30)).isoformat(),
                },
            )
            traces.append(
                ExecutedToolTrace(
                    tool_name="reschedule_appointment",
                    arguments={"appointment_id": booked_appt_holder["id"]},
                    success=resched["success"],
                    result=resched,
                )
            )
            return f"Done! Rescheduled your appointment to {tomorrow_14.isoformat()}.", traces

        return "Thank you for speaking with SalesPilot AI!", traces

    embedder = MockEmbeddingProvider(dimensions=768)
    fake_provider = ScriptedAgentProvider(script_fn)
    db_client.app.dependency_overrides[get_knowledge_service] = lambda: KnowledgeService(
        embedding_provider=embedder
    )
    db_client.app.dependency_overrides[get_agent_service] = lambda: AgentOrchestratorService(
        provider=fake_provider
    )
    db_client.app.dependency_overrides[get_intelligence_service] = (
        lambda: ConversationIntelligenceService(provider=fake_provider)
    )

    # Upload company product doc for Scenario 1
    up = db_client.post(
        "/api/v1/knowledge/upload",
        files={
            "file": (
                "crm_product.txt",
                b"SalesPilot CRM product automates lead qualification and costs $79 per user per month.",
                "text/plain",
            )
        },
    )
    assert up.status_code == 201

    # Turn 1 (Scenario 1 - RAG)
    t1 = db_client.post(
        "/api/v1/agent/chat",
        json={
            "conversation_id": None,
            "customer_id": str(customer.id),
            "message": "What does the SalesPilot CRM product automate and what does it cost per user?",
        },
    )
    assert t1.status_code == 200
    conv_id = t1.json()["conversation_id"]
    assert len(t1.json()["sources"]) >= 1
    assert t1.json()["sources"][0]["filename"] == "crm_product.txt"

    # Turn 2 (Scenario 2 - CRM & Lead update)
    t2 = db_client.post(
        "/api/v1/agent/chat",
        json={
            "conversation_id": conv_id,
            "message": "We want to buy SalesPilot CRM for our 75 employees.",
        },
    )
    assert t2.status_code == 200
    assert {tr["tool_name"] for tr in t2.json()["executed_tools"]} == {
        "update_customer",
        "update_lead",
    }
    assert db_client.get(f"/api/v1/customers/{customer.id}").json()["company_size"] == "75"
    assert db_client.get(f"/api/v1/leads?customer_id={customer.id}").json()["count"] >= 1

    # Turn 3 (Scenario 3a - Availability check, awaiting confirmation)
    t3 = db_client.post(
        "/api/v1/agent/chat",
        json={
            "conversation_id": conv_id,
            "message": "Can we book a meeting tomorrow at 11 AM?",
        },
    )
    assert t3.status_code == 200
    assert db_client.get(f"/api/v1/appointments?customer_id={customer.id}").json()["count"] == 0

    # Turn 4 (Scenario 3b - Confirmed booking)
    t4 = db_client.post(
        "/api/v1/agent/chat",
        json={
            "conversation_id": conv_id,
            "message": "Yes, confirm that 11 AM slot.",
        },
    )
    assert t4.status_code == 200
    appts = db_client.get(f"/api/v1/appointments?customer_id={customer.id}").json()["appointments"]
    assert len(appts) == 1
    assert appts[0]["status"] == "SCHEDULED"

    # Turn 5 (Scenario 4 - Reschedule + Scenario 6 - End conversation & Call Summary)
    t5 = db_client.post(
        "/api/v1/agent/chat",
        json={
            "conversation_id": conv_id,
            "message": "Actually, please reschedule to 2 PM tomorrow.",
            "end_conversation": True,
        },
    )
    assert t5.status_code == 200
    assert t5.json()["conversation_status"] == "COMPLETED"
    summary_data = t5.json()["call_summary"]
    assert summary_data is not None
    assert summary_data["customer_name"] == "Priya Patel"
    assert summary_data["company_name"] == "Acme Demo Inc"
    assert summary_data["appointment_status"] == "SCHEDULED"
    assert summary_data["lead_score"] == 100

    # Verify GET /api/v1/conversations/{id}/summary returns stored summary
    summary_get = db_client.get(f"/api/v1/conversations/{conv_id}/summary")
    assert summary_get.status_code == 200
    assert summary_get.json()["product_interest"] == "SalesPilot CRM"


def test_scenario_5_frustration_negative_sentiment_and_human_escalation(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Scenario 5: Frustrated customer triggers negative sentiment & logged human escalation."""
    frustrated_intel = {
        "qualification": {
            "purchase_intention_level": "LOW",
            "budget_available": "UNKNOWN",
            "timeline_urgency": "UNKNOWN",
            "business_requirements": [],
            "has_decision_authority": "UNKNOWN",
        },
        "sentiment": {
            "sentiment": "NEGATIVE",
            "frustration": True,
            "urgency": "HIGH",
            "buying_interest": "NONE",
            "objections": ["Unresolved technical issue"],
            "human_handoff_required": True,
            "summary": "Customer is frustrated and wants immediate human help.",
            "recommended_action": "Have senior account manager follow up.",
        },
    }

    def escalate_script(*, system_prompt, history, user_message, tool_executor):
        out = tool_executor(
            "escalate_to_human",
            {"reason": "Customer expressed serious frustration and requested a human."},
        )
        return (
            "I am sorry for the frustration. I have logged an escalation for a human specialist.",
            [
                ExecutedToolTrace(
                    tool_name="escalate_to_human",
                    arguments={"reason": "Customer expressed serious frustration"},
                    success=out["success"],
                    result=out,
                )
            ],
        )

    fake_provider = ScriptedAgentProvider(
        escalate_script,
        intelligence_payload=frustrated_intel,
    )
    db_client.app.dependency_overrides[get_agent_service] = lambda: AgentOrchestratorService(
        provider=fake_provider
    )
    db_client.app.dependency_overrides[get_intelligence_service] = (
        lambda: ConversationIntelligenceService(provider=fake_provider)
    )

    resp = db_client.post(
        "/api/v1/agent/chat",
        json={
            "conversation_id": None,
            "message": "This is terrible! Transfer me to a real human right now!",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["escalated_to_human"] is True
    assert body["sentiment_analysis"]["sentiment"] == "NEGATIVE"
    assert body["sentiment_analysis"]["frustration"] is True
    assert body["sentiment_analysis"]["human_handoff_required"] is True

    conv = db_session.scalar(
        select(Conversation).where(Conversation.id == uuid.UUID(body["conversation_id"]))
    )
    assert conv is not None
    assert conv.escalated_to_human is True
    assert "frustration" in (conv.escalation_reason or "").lower()


def test_tool_executor_blocks_unknown_tools_invalid_args_and_db_errors(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ToolExecutor rejects unauthorized tools, invalid schemas, and handles DB failures safely."""
    tenant = get_or_create_demo_tenant(db_session)
    customer = Customer(tenant_id=tenant.id, full_name="Tool Test", email="tool@example.com")
    db_session.add(customer)
    db_session.flush()
    conv = Conversation(
        tenant_id=tenant.id,
        customer_id=customer.id,
        channel=ConversationChannel.WEB,
        status=ConversationStatus.ACTIVE,
    )
    db_session.add(conv)
    db_session.commit()

    executor = AgentToolExecutor(
        db_session,
        tenant_id=tenant.id,
        default_customer_id=customer.id,
        default_conversation_id=conv.id,
    )

    # Unauthorized / unknown tool
    bad_tool = executor.execute("execute_arbitrary_sql", {"sql": "DROP TABLE customers;"})
    assert bad_tool["success"] is False
    assert bad_tool["error"] == "unauthorized_tool"

    # Invalid arguments (score > 100)
    bad_args = executor.execute("update_lead", {"score": 999})
    assert bad_args["success"] is False
    assert bad_args["error"] == "invalid_arguments"

    # Simulated database failure inside tool
    def boom(*_args, **_kwargs):
        raise SQLAlchemyError("simulated DB failure")

    monkeypatch.setattr("app.services.crm_service.search_customers", boom)
    db_err = executor.execute("search_customer", {"query": "Tool"})
    assert db_err["success"] is False
    assert db_err["error"] == "database_error"


def test_appointments_conflict_idempotency_reschedule_and_cross_tenant(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Tests REST appointment overlap, idempotency, reschedule, and tenant isolation."""
    tenant = get_or_create_demo_tenant(db_session)
    customer = Customer(tenant_id=tenant.id, full_name="Booking Client", email="book@example.com")
    db_session.add(customer)

    other_tenant = Tenant(name="Isolated Tenant", slug="isolated-m7")
    db_session.add(other_tenant)
    db_session.flush()
    other_customer = Customer(
        tenant_id=other_tenant.id,
        full_name="Other Client",
        email="other@m7.com",
    )
    db_session.add(other_customer)
    db_session.flush()
    other_appt = Appointment(
        tenant_id=other_tenant.id,
        customer_id=other_customer.id,
        title="Private Other Meeting",
        start_time=datetime.now(timezone.utc) + timedelta(days=3),
        end_time=datetime.now(timezone.utc) + timedelta(days=3, minutes=30),
        status=AppointmentStatus.SCHEDULED,
    )
    db_session.add(other_appt)
    db_session.commit()

    slot_start = (datetime.now(timezone.utc) + timedelta(days=2)).replace(
        hour=11, minute=0, second=0, microsecond=0
    )
    slot_end = slot_start + timedelta(minutes=30)

    # Check availability -> available
    avail_resp = db_client.post(
        "/api/v1/appointments/check-availability",
        json={"start_time": slot_start.isoformat(), "duration_minutes": 30},
    )
    assert avail_resp.status_code == 200
    assert avail_resp.json()["is_available"] is True

    # Book with idempotency key
    book_payload = {
        "customer_id": str(customer.id),
        "title": "Demo Call",
        "start_time": slot_start.isoformat(),
        "end_time": slot_end.isoformat(),
        "idempotency_key": "idem-key-123",
        "confirmed": True,
    }
    b1 = db_client.post("/api/v1/appointments", json=book_payload)
    assert b1.status_code == 201
    b2 = db_client.post("/api/v1/appointments", json=book_payload)
    assert b2.status_code == 201
    assert b1.json()["id"] == b2.json()["id"]  # Idempotent: same appointment returned

    # Overlapping booking without idempotency key -> 409 Conflict
    conflict_resp = db_client.post(
        "/api/v1/appointments",
        json={
            "customer_id": str(customer.id),
            "title": "Overlapping Call",
            "start_time": (slot_start + timedelta(minutes=15)).isoformat(),
            "end_time": (slot_end + timedelta(minutes=15)).isoformat(),
            "confirmed": True,
        },
    )
    assert conflict_resp.status_code == 409

    # Reschedule via PATCH
    new_start = slot_start + timedelta(hours=2)
    new_end = new_start + timedelta(minutes=30)
    patch_resp = db_client.patch(
        f"/api/v1/appointments/{b1.json()['id']}",
        json={"start_time": new_start.isoformat(), "end_time": new_end.isoformat()},
    )
    assert patch_resp.status_code == 200

    # Cross-tenant isolation: other_tenant's customer, appointment, and list are hidden
    assert db_client.get(f"/api/v1/customers/{other_customer.id}").status_code == 404
    assert (
        db_client.patch(
            f"/api/v1/appointments/{other_appt.id}",
            json={"status": "CANCELLED"},
        ).status_code
        == 404
    )
    listed_ids = [a["id"] for a in db_client.get("/api/v1/appointments").json()["appointments"]]
    assert str(other_appt.id) not in listed_ids


def test_agent_handles_llm_provider_failure_and_gemini_tool_roundtrip(
    db_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Agent preserves user message on LLM timeout (504) and GeminiProvider executes function_calls."""
    class FailingAgentLLM(LLMProvider):
        provider_name = "gemini"

        def generate_reply(self, **_kwargs):
            raise NotImplementedError

        def generate_with_tools(self, **_kwargs):
            raise LLMTimeoutError("Agent LLM timed out", provider="gemini")

    db_client.app.dependency_overrides[get_agent_service] = lambda: AgentOrchestratorService(
        provider=FailingAgentLLM()
    )
    err_resp = db_client.post(
        "/api/v1/agent/chat",
        json={"conversation_id": None, "message": "Book a demo"},
    )
    assert err_resp.status_code == 504
    assert err_resp.json()["error"] == "llm_timeout"
    assert err_resp.json()["details"]["conversation_id"] is not None

    # Verify GeminiProvider.generate_with_tools loop with mocked genai.Client
    calls_counter = {"n": 0}

    class MockGenAIClient:
        def __init__(self, api_key: str) -> None:
            self.models = SimpleNamespace(generate_content=self._gen)

        def _gen(self, **_kwargs):
            calls_counter["n"] += 1
            if calls_counter["n"] == 1:
                return SimpleNamespace(
                    function_calls=[
                        SimpleNamespace(name="search_customer", args={"query": "Acme"})
                    ],
                    candidates=[SimpleNamespace(content=SimpleNamespace(role="model", parts=[]))],
                    usage_metadata=None,
                    text=None,
                )
            return SimpleNamespace(
                function_calls=[],
                candidates=[],
                usage_metadata=SimpleNamespace(
                    prompt_token_count=12,
                    candidates_token_count=8,
                    total_token_count=20,
                ),
                text="Found 1 matching customer in the CRM.",
            )

    monkeypatch.setattr("app.ai.provider.genai.Client", MockGenAIClient)
    provider = GeminiProvider(api_key="unit-test-key")
    from app.agent.tool_schemas import SearchCustomerInput
    from app.ai.schemas import ToolDefinition

    turn = provider.generate_with_tools(
        system_prompt="Agent prompt",
        history=[],
        user_message="Find Acme",
        tools=[
            ToolDefinition(
                name="search_customer",
                description="Search CRM",
                parameters_json_schema=SearchCustomerInput.model_json_schema(),
            )
        ],
        tool_executor=lambda name, args: {"success": True, "count": 1},
        config=LLMGenerationConfig(model="gemini-2.5-flash"),
    )
    assert turn.response_text == "Found 1 matching customer in the CRM."
    assert len(turn.executed_tools) == 1
    assert turn.executed_tools[0].tool_name == "search_customer"
    assert turn.executed_tools[0].success is True
