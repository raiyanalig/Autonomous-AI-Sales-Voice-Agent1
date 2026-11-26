"""Tests for Module 6: RAG knowledge base, rule-based lead qualification, and sentiment."""

import json
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.base import LLMProvider
from app.ai.llm_service import LLMService, get_llm_service
from app.ai.schemas import (
    DetectedIntent,
    LLMGenerationConfig,
    LLMMessage,
    LLMProviderResult,
    TokenUsage,
)
from app.intelligence.intelligence_service import (
    ConversationIntelligenceService,
    get_intelligence_service,
)
from app.intelligence.lead_scorer import score_lead_signals
from app.intelligence.schemas import ExtractedQualificationSignals
from app.models.call_summary import CallSummary
from app.models.document_chunk import DocumentChunk
from app.models.enums import DocumentProcessingStatus, LeadStatus
from app.models.knowledge_document import KnowledgeDocument
from app.models.lead import Lead
from app.models.tenant import Tenant
from app.rag.embeddings import MockEmbeddingProvider
from app.rag.knowledge_service import KnowledgeService, get_knowledge_service


def _build_minimal_pdf(text: str) -> bytes:
    """Create a minimal valid single-page PDF 1.4 containing extractable text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream_body = f"BT\n/F1 12 Tf\n72 720 Td\n({escaped}) Tj\nET\n".encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        ),
        (
            f"4 0 obj\n<< /Length {len(stream_body)} >>\nstream\n".encode("latin-1")
            + stream_body
            + b"endstream\nendobj\n"
        ),
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    pdf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("latin-1")
    )
    return bytes(pdf)


class ScriptedModule6LLMProvider(LLMProvider):
    """Fake LLMProvider inspecting RAG context and returning scripted intelligence JSON."""

    provider_name = "gemini"

    def __init__(self, intelligence_payload: dict | None = None) -> None:
        self.chat_system_prompts: list[str] = []
        self.intelligence_payload = intelligence_payload or {
            "qualification": {
                "company_size": 80,
                "budget_available": "CONFIRMED",
                "budget_amount": 12000.0,
                "budget_currency": "USD",
                "product_interest": "Enterprise CRM Plan",
                "purchase_intention_level": "HIGH",
                "purchase_intention_summary": "Ready to start pilot this month",
                "purchase_timeline": "2 weeks",
                "timeline_urgency": "IMMEDIATE",
                "business_requirements": [
                    "Automated lead scoring",
                    "Voice call summaries",
                ],
                "current_solution": "Spreadsheets",
                "has_decision_authority": "YES",
            },
            "sentiment": {
                "sentiment": "POSITIVE",
                "frustration": False,
                "urgency": "HIGH",
                "buying_interest": "HIGH",
                "objections": [],
                "human_handoff_required": False,
                "summary": "Customer is excited to evaluate Enterprise CRM within 2 weeks.",
                "recommended_action": "Share Enterprise pilot onboarding checklist.",
            },
        }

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
        has_rag = "KNOWLEDGE BASE CONTEXT (verified company documents" in system_prompt
        if has_rag:
            reply = "According to our company guide, the Enterprise Plan is $99 per user/month."
        else:
            reply = (
                "That specific company information is unavailable in our knowledge base. "
                "Would you like me to connect you with a human specialist?"
            )
        return LLMProviderResult(
            response_text=reply,
            detected_intent=DetectedIntent.PRODUCT_QUESTION,
            requires_human_assistance=(not has_rag),
            provider="gemini",
            model=config.model,
            usage=TokenUsage(prompt_tokens=30, completion_tokens=15, total_tokens=45),
            duration_ms=25.0,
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
        return json.dumps(self.intelligence_payload)


def test_upload_pdf_and_txt_store_embeddings_and_list_delete(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Uploading PDF and TXT files extracts text, creates chunks with embeddings, and deletes cleanly."""
    embedder = MockEmbeddingProvider(dimensions=768)
    db_client.app.dependency_overrides[get_knowledge_service] = lambda: KnowledgeService(
        embedding_provider=embedder
    )

    txt_bytes = (
        b"SalesPilot Pricing Guide: The Starter Plan costs $29 per user per month. "
        b"All plans include a 14-day refund policy for annual subscriptions."
    )
    txt_resp = db_client.post(
        "/api/v1/knowledge/upload",
        files={"file": ("pricing_guide.txt", txt_bytes, "text/plain")},
    )
    assert txt_resp.status_code == 201
    txt_doc = txt_resp.json()
    assert txt_doc["filename"] == "pricing_guide.txt"
    assert txt_doc["file_type"] == "txt"
    assert txt_doc["processing_status"] == "COMPLETED"
    assert txt_doc["chunk_count"] >= 1

    pdf_bytes = _build_minimal_pdf(
        "SalesPilot Enterprise Plan costs 99 USD per user per month with SOC2 support."
    )
    pdf_resp = db_client.post(
        "/api/v1/knowledge/upload",
        files={"file": ("enterprise_brochure.pdf", pdf_bytes, "application/pdf")},
    )
    assert pdf_resp.status_code == 201
    pdf_doc = pdf_resp.json()
    assert pdf_doc["filename"] == "enterprise_brochure.pdf"
    assert pdf_doc["file_type"] == "pdf"
    assert pdf_doc["processing_status"] == "COMPLETED"
    assert pdf_doc["chunk_count"] >= 1

    # Verify chunks & embeddings persisted in PostgreSQL
    chunks = db_session.scalars(
        select(DocumentChunk).where(
            DocumentChunk.document_id == uuid.UUID(pdf_doc["id"])
        )
    ).all()
    assert len(chunks) >= 1
    assert chunks[0].embedding is not None
    assert len(chunks[0].embedding) == 768
    assert "99 USD" in chunks[0].content

    # Unsupported extension rejected
    bad_resp = db_client.post(
        "/api/v1/knowledge/upload",
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_resp.status_code == 400

    # List & Delete
    list_resp = db_client.get("/api/v1/knowledge/documents")
    assert list_resp.status_code == 200
    assert list_resp.json()["count"] == 2

    del_resp = db_client.delete(f"/api/v1/knowledge/documents/{txt_doc['id']}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True
    assert db_client.get("/api/v1/knowledge/documents").json()["count"] == 1


def test_rag_retrieval_grounded_answer_citations_and_missing_info(
    db_client: TestClient,
) -> None:
    """Chat retrieves relevant chunks, returns source references, and handles missing info safely."""
    embedder = MockEmbeddingProvider(dimensions=768)
    fake_llm = ScriptedModule6LLMProvider()
    db_client.app.dependency_overrides[get_knowledge_service] = lambda: KnowledgeService(
        embedding_provider=embedder
    )
    db_client.app.dependency_overrides[get_llm_service] = lambda: LLMService(provider=fake_llm)
    db_client.app.dependency_overrides[get_intelligence_service] = (
        lambda: ConversationIntelligenceService(provider=fake_llm)
    )

    doc_text = (
        b"Enterprise Plan Pricing: Our Enterprise Plan costs $99 per user per month. "
        b"It includes unlimited CRM pipelines and priority 24/7 support."
    )
    upload_resp = db_client.post(
        "/api/v1/knowledge/upload",
        files={"file": ("enterprise_pricing.txt", doc_text, "text/plain")},
    )
    assert upload_resp.status_code == 201
    doc_id = upload_resp.json()["id"]

    # Relevant question -> retrieves chunk, injects RAG context, returns source citation
    hit_resp = db_client.post(
        "/api/v1/chat",
        json={
            "conversation_id": None,
            "message": "What is the price of the Enterprise Plan per user?",
        },
    )
    assert hit_resp.status_code == 200
    hit_data = hit_resp.json()
    assert "99" in hit_data["response"]
    assert len(hit_data["sources"]) >= 1
    assert hit_data["sources"][0]["document_id"] == doc_id
    assert hit_data["sources"][0]["filename"] == "enterprise_pricing.txt"
    assert "KNOWLEDGE BASE CONTEXT (verified company documents" in fake_llm.chat_system_prompts[0]

    # Completely unrelated question with high similarity threshold -> no fabricated context
    ks = KnowledgeService(embedding_provider=embedder)
    ks._settings = ks._settings.model_copy(update={"RAG_MIN_SIMILARITY": 0.90})
    db_client.app.dependency_overrides[get_knowledge_service] = lambda: ks

    miss_resp = db_client.post(
        "/api/v1/chat",
        json={
            "conversation_id": None,
            "message": "Do you manufacture aerospace titanium rockets?",
        },
    )
    assert miss_resp.status_code == 200
    miss_data = miss_resp.json()
    assert miss_data["sources"] == []
    assert "unavailable" in miss_data["response"].lower()
    assert "KNOWLEDGE BASE CONTEXT (verified company documents" not in fake_llm.chat_system_prompts[1]


def test_rule_based_lead_scoring_hot_warm_cold_and_unknown_fields() -> None:
    """Rule-based scorer accurately classifies HOT, WARM, COLD and gives 0 to unknowns."""
    hot_signals = ExtractedQualificationSignals(
        company_size=120,
        budget_available="CONFIRMED",
        budget_amount=25000,
        budget_currency="USD",
        product_interest="SalesPilot CRM",
        purchase_intention_level="HIGH",
        purchase_timeline="2 weeks",
        timeline_urgency="IMMEDIATE",
        business_requirements=["Lead scoring", "Voice calls"],
        current_solution="Excel",
        has_decision_authority="YES",
    )
    score, status_val, factors, reasons, missing = score_lead_signals(hot_signals)
    assert score == 100
    assert status_val == LeadStatus.HOT
    assert factors.purchase_intention == 30
    assert factors.budget_availability == 25
    assert factors.purchase_timeline == 20
    assert factors.company_requirements == 15
    assert factors.decision_making_authority == 10
    assert missing == []

    warm_signals = ExtractedQualificationSignals(
        purchase_intention_level="MEDIUM",  # 18
        budget_available="EXPLORING",       # 12
        timeline_urgency="NEAR_TERM",       # 12
        business_requirements=["Pipeline"], # 8
        has_decision_authority="PARTIAL",   # 5
    )
    w_score, w_status, _w_factors, _w_reasons, w_missing = score_lead_signals(warm_signals)
    assert w_score == 55
    assert w_status == LeadStatus.WARM
    assert "Company size not provided." in w_missing

    cold_signals = ExtractedQualificationSignals()  # All unknown
    c_score, c_status, _c_factors, _c_reasons, c_missing = score_lead_signals(cold_signals)
    assert c_score == 0
    assert c_status == LeadStatus.COLD
    assert len(c_missing) >= 4


def test_sentiment_positive_neutral_negative_and_postgres_storage(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Chat persists Lead qualification and POSITIVE/NEUTRAL/NEGATIVE CallSummary sentiments."""
    scenarios = [
        (
            "POSITIVE",
            False,
            "HIGH",
            "HIGH",
            [],
            False,
            "We love the platform and have $12,000 budget ready to start this month!",
            LeadStatus.HOT,
        ),
        (
            "NEUTRAL",
            False,
            "LOW",
            "LOW",
            [],
            False,
            "Just browsing options for later.",
            LeadStatus.COLD,
        ),
        (
            "NEGATIVE",
            True,
            "HIGH",
            "NONE",
            ["Too expensive", "Missing integration"],
            True,
            "This is terrible and frustrating, I want a human immediately!",
            LeadStatus.COLD,
        ),
    ]

    for sentiment, frustration, urgency, interest, objections, handoff, msg_text, expected_lead in scenarios:
        intel_payload = {
            "qualification": (
                {
                    "company_size": 80,
                    "budget_available": "CONFIRMED",
                    "budget_amount": 12000.0,
                    "budget_currency": "USD",
                    "product_interest": "CRM",
                    "purchase_intention_level": "HIGH",
                    "purchase_intention_summary": "Ready to buy",
                    "purchase_timeline": "2 weeks",
                    "timeline_urgency": "IMMEDIATE",
                    "business_requirements": ["Lead scoring", "Reporting"],
                    "current_solution": "Excel",
                    "has_decision_authority": "YES",
                }
                if expected_lead == LeadStatus.HOT
                else {
                    "purchase_intention_level": "LOW",
                    "budget_available": "UNKNOWN",
                    "timeline_urgency": "UNKNOWN",
                    "business_requirements": [],
                    "has_decision_authority": "UNKNOWN",
                }
            ),
            "sentiment": {
                "sentiment": sentiment,
                "frustration": frustration,
                "urgency": urgency,
                "buying_interest": interest,
                "objections": objections,
                "human_handoff_required": handoff,
                "summary": f"Summary for {sentiment} conversation.",
                "recommended_action": "Escalate to manager" if handoff else "Follow up",
            },
        }

        fake_llm = ScriptedModule6LLMProvider(intelligence_payload=intel_payload)
        db_client.app.dependency_overrides[get_llm_service] = lambda p=fake_llm: LLMService(provider=p)
        db_client.app.dependency_overrides[get_intelligence_service] = (
            lambda p=fake_llm: ConversationIntelligenceService(provider=p)
        )

        resp = db_client.post(
            "/api/v1/chat",
            json={"conversation_id": None, "message": msg_text},
        )
        assert resp.status_code == 200
        body = resp.json()
        conv_id = uuid.UUID(body["conversation_id"])

        assert body["lead_qualification"]["classification"] == expected_lead.value
        assert body["sentiment_analysis"]["sentiment"] == sentiment
        assert body["sentiment_analysis"]["frustration"] is frustration
        assert body["sentiment_analysis"]["urgency"] == urgency
        assert body["sentiment_analysis"]["human_handoff_required"] is handoff

        # Verify persisted rows in PostgreSQL
        db_lead = db_session.scalar(
            select(Lead).where(Lead.source_conversation_id == conv_id)
        )
        assert db_lead is not None
        assert db_lead.status == expected_lead

        db_summary = db_session.scalar(
            select(CallSummary).where(CallSummary.conversation_id == conv_id)
        )
        assert db_summary is not None
        assert db_summary.sentiment == sentiment
        assert db_summary.frustration is frustration
        assert db_summary.urgency == urgency
        assert db_summary.human_handoff_required is handoff


def test_knowledge_base_tenant_isolation(
    db_client: TestClient,
    db_session: Session,
) -> None:
    """Knowledge documents and chunks owned by another tenant are never exposed or retrieved."""
    embedder = MockEmbeddingProvider(dimensions=768)
    db_client.app.dependency_overrides[get_knowledge_service] = lambda: KnowledgeService(
        embedding_provider=embedder
    )

    other_tenant = Tenant(name="Rival Tenant", slug="rival-rag-tenant")
    db_session.add(other_tenant)
    db_session.flush()

    other_doc = KnowledgeDocument(
        tenant_id=other_tenant.id,
        filename="secret_rival_pricing.txt",
        file_type="txt",
        file_size=120,
        processing_status=DocumentProcessingStatus.COMPLETED,
    )
    db_session.add(other_doc)
    db_session.flush()

    secret_text = "Rival Corp secret discount price is $1 per user."
    db_session.add(
        DocumentChunk(
            tenant_id=other_tenant.id,
            document_id=other_doc.id,
            chunk_index=0,
            content=secret_text,
            embedding=embedder.embed_query(secret_text),
            embedding_model=embedder.model_name,
        )
    )
    db_session.commit()

    # Demo tenant cannot list, delete, or retrieve rival tenant's document
    assert db_client.get("/api/v1/knowledge/documents").json()["count"] == 0
    assert db_client.delete(f"/api/v1/knowledge/documents/{other_doc.id}").status_code == 404

    ks = KnowledgeService(embedding_provider=embedder)
    from app.services.customer_service import get_or_create_demo_tenant

    demo_tenant = get_or_create_demo_tenant(db_session)
    retrieved = ks.retrieve_relevant_chunks(
        db_session,
        tenant_id=demo_tenant.id,
        query_text="secret discount price",
    )
    assert retrieved == []
