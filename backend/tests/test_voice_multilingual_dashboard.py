"""Module 8 automated tests: STT, TTS, Multilingual Voice Agent, Dashboard & CRM Integration."""

import base64
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from typing import Any, Callable, Dict, List

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy.orm import Session

from app.agent.agent_service import AgentOrchestratorService, get_agent_service
from app.ai.base import LLMProvider
from app.ai.schemas import (
    AgentTurnResult,
    DetectedIntent,
    ExecutedToolTrace,
    LLMGenerationConfig,
    LLMMessage,
    LLMProviderResult,
    TokenUsage,
    ToolDefinition,
)
from app.core.config import Settings
from app.intelligence.intelligence_service import (
    ConversationIntelligenceService,
    get_intelligence_service,
)
from app.models.customer_memory import CustomerMemoryFact, CustomerMemoryPreference
from app.models.enums import (
    ConversationChannel,
    MemoryConsentStatus,
    MemorySourceType,
    MemoryStatus,
)
from app.rag.embeddings import MockEmbeddingProvider
from app.rag.knowledge_service import KnowledgeService, get_knowledge_service
from app.services.customer_service import create_customer_for_tenant, get_or_create_demo_tenant
from app.schemas.customer import DemoCustomerCreate
from app.voice.stt_service import DeepgramSTTProvider, MockSTTProvider, STTService, WhisperSTTProvider, get_stt_service
from app.voice.tts_service import (
    ElevenLabsTTSProvider,
    MockTTSProvider,
    TTSAudioCache,
    TTSService,
    build_pcm_wav_audio,
    get_tts_service,
)


class ScriptedMultilingualAgentProvider(LLMProvider):
    """Deterministic scripted LLM provider simulating Gemini multilingual & tool calls."""

    provider_name = "scripted-voice-mock"

    def __init__(
        self,
        *,
        script_fn: Callable[[str, List[LLMMessage], str, Callable], tuple[str, List[ExecutedToolTrace]]],
        intel_queue: List[dict],
    ) -> None:
        self._script_fn = script_fn
        self._intel_queue = list(intel_queue)

    def generate_reply(
        self,
        *,
        system_prompt: str,
        history: List[LLMMessage],
        user_message: str,
        config: LLMGenerationConfig,
        structured: bool = True,
    ) -> LLMProviderResult:
        return LLMProviderResult(
            response_text="Short scripted call summary.",
            detected_intent=DetectedIntent.GENERAL_INQUIRY,
            requires_human_assistance=False,
            provider=self.provider_name,
            model="scripted-model",
            usage=TokenUsage(prompt_tokens=1, completion_tokens=1, total_tokens=2),
            duration_ms=1.0,
            is_mock=True,
        )

    def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type,
        config: LLMGenerationConfig,
    ) -> str:
        if response_schema.__name__ == "ConversationIntelligencePayload":
            payload = self._intel_queue.pop(0) if self._intel_queue else {
                "qualification": {
                    "company_size": 80,
                    "budget_available": "CONFIRMED",
                    "budget_amount": 35000.0,
                    "budget_currency": "USD",
                    "product_interest": "SalesPilot CRM",
                    "purchase_intention_level": "HIGH",
                    "purchase_intention_summary": "Ready to evaluate and book demo",
                    "purchase_timeline": "this month",
                    "timeline_urgency": "IMMEDIATE",
                    "business_requirements": ["Voice AI automation", "CRM integration"],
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
                    "summary": "Customer is enthusiastic about SalesPilot CRM and booked a demo.",
                    "recommended_action": "Conduct scheduled product demo",
                },
            }
            return json.dumps(payload)
        return json.dumps({"memories": []})

    def generate_with_tools(
        self,
        *,
        system_prompt: str,
        history: List[LLMMessage],
        user_message: str,
        tools: List[ToolDefinition],
        tool_executor: Callable[[str, Dict[str, Any]], Dict[str, Any]],
        config: LLMGenerationConfig,
        max_steps: int = 5,
    ) -> AgentTurnResult:
        text, traces = self._script_fn(system_prompt, history, user_message, tool_executor)
        return AgentTurnResult(
            response_text=text,
            provider=self.provider_name,
            model="scripted-model",
            executed_tools=traces,
            usage=TokenUsage(prompt_tokens=5, completion_tokens=5, total_tokens=10),
            duration_ms=2.0,
            is_mock=True,
        )


def test_stt_deepgram_and_whisper_providers_and_audio_validation(client: TestClient) -> None:
    """Verify Deepgram & Whisper HTTP payloads, format checks, language checks, and error mapping."""
    sample_wav = build_pcm_wav_audio(text="Hello SalesPilot pricing", language="en")
    assert sample_wav[:4] == b"RIFF"
    assert sample_wav[8:12] == b"WAVE"

    # 1. Deepgram auto-detect Hindi transcript via httpx MockTransport
    captured_dg: dict[str, Any] = {}

    def dg_handler(request: httpx.Request) -> httpx.Response:
        captured_dg["auth"] = request.headers.get("authorization")
        captured_dg["params"] = dict(request.url.params)
        return httpx.Response(
            200,
            json={
                "metadata": {"duration": 2.4},
                "results": {
                    "channels": [
                        {
                            "detected_language": "hi",
                            "alternatives": [
                                {"transcript": "मुझे SalesPilot की कीमत बताइए", "confidence": 0.97}
                            ],
                        }
                    ]
                },
            },
        )

    dg_provider = DeepgramSTTProvider(
        api_key="dg-secret-key",
        http_client=httpx.Client(transport=httpx.MockTransport(dg_handler)),
    )
    stt_svc = STTService(provider=dg_provider)
    client.app.dependency_overrides[get_stt_service] = lambda: stt_svc

    res = client.post(
        "/api/v1/voice/transcribe",
        files={"audio": ("speech.wav", sample_wav, "audio/wav")},
        data={"language": "auto"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["text"] == "मुझे SalesPilot की कीमत बताइए"
    assert body["detected_language"] == "hi"
    assert body["language_name"] == "Hindi"
    assert body["provider"] == "deepgram"
    assert body["is_mock"] is False
    assert captured_dg["auth"] == "Token dg-secret-key"
    assert captured_dg["params"]["detect_language"] == "true"

    # 2. Whisper explicit Punjabi transcription
    def whisper_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("authorization") == "Bearer oa-secret-key"
        return httpx.Response(
            200,
            json={
                "text": "ਮੈਨੂੰ ਡੈਮੋ ਬੁੱਕ ਕਰਨਾ ਹੈ",
                "language": "punjabi",
                "duration": 1.9,
            },
        )

    wh_provider = WhisperSTTProvider(
        api_key="oa-secret-key",
        http_client=httpx.Client(transport=httpx.MockTransport(whisper_handler)),
    )
    client.app.dependency_overrides[get_stt_service] = lambda: STTService(provider=wh_provider)
    res_pa = client.post(
        "/api/v1/voice/transcribe",
        files={"audio": ("punjabi.wav", sample_wav, "audio/wav")},
        data={"language": "pa"},
    )
    assert res_pa.status_code == 200
    assert res_pa.json()["detected_language"] == "pa"
    assert res_pa.json()["language_name"] == "Punjabi"

    # 3. Reject unsupported audio formats, empty files, and unsupported languages
    bad_fmt = client.post(
        "/api/v1/voice/transcribe",
        files={"audio": ("notes.txt", b"not audio data", "text/plain")},
        data={"language": "en"},
    )
    assert bad_fmt.status_code == 415
    assert bad_fmt.json()["error"] == "unsupported_audio_format"

    empty_file = client.post(
        "/api/v1/voice/transcribe",
        files={"audio": ("empty.wav", b"", "audio/wav")},
        data={"language": "en"},
    )
    assert empty_file.status_code == 400

    bad_lang = client.post(
        "/api/v1/voice/transcribe",
        files={"audio": ("speech.wav", sample_wav, "audio/wav")},
        data={"language": "fr"},
    )
    assert bad_lang.status_code == 422
    assert bad_lang.json()["error"] == "unsupported_language"

    # 4. Upstream STT timeout / failure handling without leaking keys
    def timeout_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("upstream slow")

    timeout_svc = STTService(
        provider=DeepgramSTTProvider(
            api_key="dg-secret-key",
            http_client=httpx.Client(transport=httpx.MockTransport(timeout_handler)),
        )
    )
    client.app.dependency_overrides[get_stt_service] = lambda: timeout_svc
    timeout_res = client.post(
        "/api/v1/voice/transcribe",
        files={"audio": ("speech.wav", sample_wav, "audio/wav")},
        data={"language": "en"},
    )
    assert timeout_res.status_code == 504
    assert "dg-secret-key" not in timeout_res.text
    client.app.dependency_overrides.clear()


def test_tts_elevenlabs_caching_and_mock_wav_audio(client: TestClient) -> None:
    """Verify ElevenLabs HTTP request, TTL cache deduplication, error handling, and mock WAV bytes."""
    call_count = {"n": 0}
    fake_mp3 = b"ID3\x03\x00\x00\x00\x00\x00\x00FAKE_MP3_STREAM"

    def eleven_handler(request: httpx.Request) -> httpx.Response:
        call_count["n"] += 1
        assert request.headers.get("xi-api-key") == "el-secret-key"
        body = json.loads(request.content.decode("utf-8"))
        assert body["model_id"] == "eleven_multilingual_v2"
        return httpx.Response(200, content=fake_mp3, headers={"content-type": "audio/mpeg"})

    el_provider = ElevenLabsTTSProvider(
        api_key="el-secret-key",
        http_client=httpx.Client(transport=httpx.MockTransport(eleven_handler)),
    )
    cache = TTSAudioCache(max_entries=16, ttl_seconds=60)
    tts_svc = TTSService(provider=el_provider, cache=cache)
    client.app.dependency_overrides[get_tts_service] = lambda: tts_svc

    # First call hits provider (MISS)
    r1 = client.post(
        "/api/v1/voice/synthesize",
        json={"text": "Hello Priya, your demo is confirmed.", "language": "en"},
    )
    assert r1.status_code == 200
    assert r1.headers["content-type"].startswith("audio/mpeg")
    assert r1.headers["x-tts-cache"] == "MISS"
    assert r1.content == fake_mp3
    assert call_count["n"] == 1

    # Identical repeat call served from cache without hitting provider (HIT)
    r2 = client.post(
        "/api/v1/voice/synthesize",
        json={"text": "Hello Priya, your demo is confirmed.", "language": "en"},
    )
    assert r2.status_code == 200
    assert r2.headers["x-tts-cache"] == "HIT"
    assert r2.content == fake_mp3
    assert call_count["n"] == 1

    # MockTTSProvider generates genuine RIFF/WAVE playable audio
    mock_tts = TTSService(provider=MockTTSProvider(), cache=TTSAudioCache())
    client.app.dependency_overrides[get_tts_service] = lambda: mock_tts
    r_mock = client.post(
        "/api/v1/voice/synthesize",
        json={"text": "नमस्ते, आपका स्वागत है।", "language": "hi"},
    )
    assert r_mock.status_code == 200
    assert r_mock.headers["x-voice-mock"] == "true"
    assert r_mock.content[:4] == b"RIFF"
    assert r_mock.content[8:12] == b"WAVE"

    # Rate limit failure hides secret
    def rate_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"detail": "quota exceeded"})

    err_tts = TTSService(
        provider=ElevenLabsTTSProvider(
            api_key="el-secret-key",
            http_client=httpx.Client(transport=httpx.MockTransport(rate_handler)),
        ),
        cache=TTSAudioCache(),
    )
    client.app.dependency_overrides[get_tts_service] = lambda: err_tts
    r_err = client.post("/api/v1/voice/synthesize", json={"text": "Test fail", "language": "en"})
    assert r_err.status_code == 429
    assert "el-secret-key" not in r_err.text
    client.app.dependency_overrides.clear()


def test_voice_turn_deduplication_and_isolated_tts_failure(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Verify retry turn_id prevents duplicate CRM bookings and TTS failure preserves AI response."""
    tenant = get_or_create_demo_tenant(db_session)
    customer = create_customer_for_tenant(
        db_session,
        tenant_id=tenant.id,
        payload=DemoCustomerCreate(
            full_name="Retry Guard User",
            email="retry@example.com",
            company_name="RetryCorp",
        ),
    )
    tomorrow_11 = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
        hour=11, minute=0, second=0, microsecond=0
    )
    tool_calls_executed = {"book": 0}

    def script_fn(system_prompt: str, history: List[LLMMessage], msg: str, tool_exec: Callable):
        tool_calls_executed["book"] += 1
        booked = tool_exec(
            "book_appointment",
            {
                "customer_id": str(customer.id),
                "title": "Idempotent Demo",
                "start_time": tomorrow_11.isoformat(),
                "customer_confirmed": True,
            },
        )
        return (
            "Your demo is confirmed.",
            [
                ExecutedToolTrace(
                    tool_name="book_appointment",
                    arguments={"customer_confirmed": True},
                    success=booked["success"],
                    result=booked,
                )
            ],
        )

    # Simulate TTS provider failing while STT + Agent succeed
    def failing_tts_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="TTS unavailable")

    fake_llm = ScriptedMultilingualAgentProvider(script_fn=script_fn, intel_queue=[])
    db_client.app.dependency_overrides[get_stt_service] = lambda: STTService(provider=MockSTTProvider())
    db_client.app.dependency_overrides[get_tts_service] = lambda: TTSService(
        provider=ElevenLabsTTSProvider(
            api_key="el-test",
            http_client=httpx.Client(transport=httpx.MockTransport(failing_tts_handler)),
        ),
        cache=TTSAudioCache(),
    )
    db_client.app.dependency_overrides[get_agent_service] = lambda: AgentOrchestratorService(
        provider=fake_llm
    )

    wav = build_pcm_wav_audio(text="Yes book my demo", language="en")
    turn_uuid = "client-turn-dedup-001"

    r1 = db_client.post(
        "/api/v1/voice/turn",
        files={"audio": ("turn1.wav", wav, "audio/wav")},
        data={"customer_id": str(customer.id), "language": "en", "turn_id": turn_uuid},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["response"] == "Your demo is confirmed."
    assert d1["tts_status"] == "failed"
    assert d1["deduplicated"] is False
    assert tool_calls_executed["book"] == 1

    # Client retries the exact same turn_id -> CRM booking must NOT run twice
    r2 = db_client.post(
        "/api/v1/voice/turn",
        files={"audio": ("turn1.wav", wav, "audio/wav")},
        data={
            "conversation_id": d1["conversation_id"],
            "language": "en",
            "turn_id": turn_uuid,
        },
    )
    assert r2.status_code == 200
    assert r2.json()["deduplicated"] is True
    assert tool_calls_executed["book"] == 1
    assert db_client.get(f"/api/v1/appointments?customer_id={customer.id}").json()["count"] == 1


def test_module8_complete_18_step_final_integration(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Complete 18-step end-to-end multilingual voice test: EN -> HI -> PA + Dashboard."""
    tenant = get_or_create_demo_tenant(db_session)
    customer = create_customer_for_tenant(
        db_session,
        tenant_id=tenant.id,
        payload=DemoCustomerCreate(
            full_name="Simran Kaur",
            email="simran@kisancloud.io",
            company_name="KisanCloud Pvt Ltd",
        ),
    )
    # Step 6 precondition: Granted memory consent + existing customer memory
    db_session.add(
        CustomerMemoryPreference(
            tenant_id=tenant.id,
            customer_id=customer.id,
            memory_enabled=True,
            consent_status=MemoryConsentStatus.GRANTED,
        )
    )
    db_session.add(
        CustomerMemoryFact(
            tenant_id=tenant.id,
            customer_id=customer.id,
            memory_key="current_crm",
            memory_value="Excel spreadsheets",
            confidence_score=Decimal("0.95"),
            source_type=MemorySourceType.EXPLICIT,
            status=MemoryStatus.ACTIVE,
        )
    )
    db_session.commit()

    embedder = MockEmbeddingProvider()
    db_client.app.dependency_overrides[get_knowledge_service] = lambda: KnowledgeService(
        embedding_provider=embedder
    )

    # Step 5 precondition: Upload RAG doc
    up = db_client.post(
        "/api/v1/knowledge/upload",
        files={
            "file": (
                "salespilot_pricing.txt",
                b"SalesPilot CRM Voice AI plan costs $79 per user per month and automates lead qualification.",
                "text/plain",
            )
        },
    )
    assert up.status_code == 201

    tomorrow_11 = (datetime.now(timezone.utc) + timedelta(days=2)).replace(
        hour=11, minute=0, second=0, microsecond=0
    )

    def multilingual_script(
        system_prompt: str,
        history: List[LLMMessage],
        user_message: str,
        tool_exec: Callable,
    ):
        traces: List[ExecutedToolTrace] = []
        if "Voice AI plan" in user_message or "pricing" in user_message.lower():
            assert "KNOWLEDGE BASE CONTEXT" in system_prompt
            assert "Excel spreadsheets" in system_prompt
            return (
                "SalesPilot CRM Voice AI costs $79 per user/month and replaces Excel seamlessly.",
                traces,
            )

        if "Language Directive: Hindi (hi)" in system_prompt:
            c_res = tool_exec(
                "update_customer",
                {"customer_id": str(customer.id), "company_size": "90"},
            )
            l_res = tool_exec(
                "update_lead",
                {
                    "customer_id": str(customer.id),
                    "status": "HOT",
                    "score": 92,
                    "product_interest": "SalesPilot CRM",
                    "budget": 40000,
                },
            )
            av_res = tool_exec(
                "check_appointment_availability",
                {"start_time": tomorrow_11.isoformat(), "duration_minutes": 30},
            )
            traces.extend(
                [
                    ExecutedToolTrace(tool_name="update_customer", arguments={}, success=c_res["success"], result=c_res),
                    ExecutedToolTrace(tool_name="update_lead", arguments={}, success=l_res["success"], result=l_res),
                    ExecutedToolTrace(tool_name="check_appointment_availability", arguments={}, success=av_res["success"], result=av_res),
                ]
            )
            return (
                f"बिल्कुल सिमरन जी! {tomorrow_11.strftime('%Y-%m-%d %H:%M UTC')} का स्लॉट उपलब्ध है। क्या मैं बुकिंग कन्फर्म कर दूँ?",
                traces,
            )

        if "Language Directive: Punjabi (pa)" in system_prompt:
            bk_res = tool_exec(
                "book_appointment",
                {
                    "customer_id": str(customer.id),
                    "title": "SalesPilot CRM Voice Demo",
                    "start_time": tomorrow_11.isoformat(),
                    "duration_minutes": 30,
                    "customer_confirmed": True,
                },
            )
            traces.append(
                ExecutedToolTrace(tool_name="book_appointment", arguments={"customer_confirmed": True}, success=bk_res["success"], result=bk_res)
            )
            return (
                f"ਧੰਨਵਾਦ ਸਿਮਰਨ ਜੀ! ਤੁਹਾਡੀ ਡੈਮੋ ਅਪੌਇੰਟਮੈਂਟ {tomorrow_11.strftime('%Y-%m-%d %H:%M UTC')} ਲਈ ਬੁੱਕ ਹੋ ਗਈ ਹੈ।",
                traces,
            )

        return "How can I assist you further?", traces

    fake_llm = ScriptedMultilingualAgentProvider(script_fn=multilingual_script, intel_queue=[])
    db_client.app.dependency_overrides[get_stt_service] = lambda: STTService(provider=MockSTTProvider())
    db_client.app.dependency_overrides[get_tts_service] = lambda: TTSService(
        provider=MockTTSProvider(), cache=TTSAudioCache()
    )
    db_client.app.dependency_overrides[get_agent_service] = lambda: AgentOrchestratorService(
        provider=fake_llm
    )
    db_client.app.dependency_overrides[get_intelligence_service] = (
        lambda: ConversationIntelligenceService(provider=fake_llm)
    )

    def make_mock_wav(lang: str, text: str) -> bytes:
        base = build_pcm_wav_audio(text=text, language=lang)
        meta = json.dumps({"language": lang, "text": text}).encode("utf-8")
        return base + b"\nMOCK:" + meta

    # Turn 1: English speech -> RAG + Memory + TTS WAV
    wav_en = make_mock_wav("en", "What does the SalesPilot CRM Voice AI plan cost and pricing?")
    t1 = db_client.post(
        "/api/v1/voice/turn",
        files={"audio": ("en.wav", wav_en, "audio/wav")},
        data={"customer_id": str(customer.id), "language": "auto", "turn_id": "t-1"},
    )
    assert t1.status_code == 200
    d1 = t1.json()
    conv_id = d1["conversation_id"]
    assert d1["detected_language"] == "en"
    assert d1["memory_used"] is True
    assert len(d1["sources"]) >= 1
    assert d1["tts_status"] == "ok"
    audio1 = base64.b64decode(d1["audio_base64"])
    assert audio1[:4] == b"RIFF"

    # Turn 2: Switch to Hindi -> CRM update + Lead update + Availability check
    wav_hi = make_mock_wav("hi", "हमारी 90 लोगों की टीम है और कल 11 बजे डेमो मीटिंग बुक करनी है।")
    t2 = db_client.post(
        "/api/v1/voice/turn",
        files={"audio": ("hi.wav", wav_hi, "audio/wav")},
        data={"conversation_id": conv_id, "language": "hi", "turn_id": "t-2"},
    )
    assert t2.status_code == 200
    d2 = t2.json()
    assert d2["detected_language"] == "hi"
    assert {tr["tool_name"] for tr in d2["executed_tools"]} == {
        "update_customer",
        "update_lead",
        "check_appointment_availability",
    }
    assert d2["tts_status"] == "ok"

    # Turn 3: Switch to Punjabi -> Book confirmed appointment + End Conversation + Call Summary
    wav_pa = make_mock_wav("pa", "ਹਾਂਜੀ, ਕੱਲ੍ਹ 11 ਵਜੇ ਵਾਲਾ ਡੈਮੋ ਸਲੋਟ ਪੱਕਾ ਕਰ ਦਿਓ।")
    t3 = db_client.post(
        "/api/v1/voice/turn",
        files={"audio": ("pa.wav", wav_pa, "audio/wav")},
        data={
            "conversation_id": conv_id,
            "language": "pa",
            "turn_id": "t-3",
            "end_conversation": "true",
        },
    )
    assert t3.status_code == 200
    d3 = t3.json()
    assert d3["detected_language"] == "pa"
    assert d3["conversation_status"] == "COMPLETED"
    assert d3["call_summary"] is not None
    assert d3["call_summary"]["customer_name"] == "Simran Kaur"
    assert d3["call_summary"]["appointment_status"] == "SCHEDULED"

    # Verify Dashboard Overview & Management APIs return real PostgreSQL records
    dash = db_client.get("/api/v1/dashboard/overview")
    assert dash.status_code == 200
    overview = dash.json()
    assert overview["total_conversations"] == 1
    assert overview["voice_conversations"] == 1
    assert overview["total_customers"] == 1
    assert overview["qualified_leads"] == 1
    assert overview["appointments_booked"] == 1
    assert overview["conversion_rate"] == 100.0
    assert overview["sentiment_breakdown"]["positive"] >= 1
    assert len(overview["recent_conversations"]) == 1
    assert len(overview["recent_appointments"]) == 1
    assert len(overview["latest_call_summaries"]) == 1

    conv_detail = db_client.get(f"/api/v1/conversations/{conv_id}")
    assert conv_detail.status_code == 200
    assert conv_detail.json()["channel"] == ConversationChannel.VOICE.value
    assert conv_detail.json()["language"] == "pa"
    assert len(conv_detail.json()["messages"]) == 6


def test_settings_reject_mock_voice_providers_in_production() -> None:
    """Production validation forbids mock STT and mock TTS providers."""
    with pytest.raises(ValueError, match="STT_PROVIDER"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            LLM_PROVIDER="gemini",
            STT_PROVIDER="mock",
            TTS_PROVIDER="elevenlabs",
        )
    with pytest.raises(ValueError, match="TTS_PROVIDER"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            LLM_PROVIDER="gemini",
            STT_PROVIDER="deepgram",
            TTS_PROVIDER="mock",
        )
