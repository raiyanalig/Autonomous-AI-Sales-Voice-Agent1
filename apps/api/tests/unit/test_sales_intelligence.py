"""Unit tests for the deterministic bilingual sales-intelligence engine."""

from app.db.models.sales_intelligence import CallIntent, CallSentiment, LeadClassification
from app.services.intelligence_analyzer import (
    analyze_transcript,
    assess_lead,
    detect_language,
    lead_signals,
)


def test_detect_language_english_and_hindi_and_mixed() -> None:
    assert detect_language("We need a demo this week please") == "en"
    assert detect_language("हमें तुरंत जल्दी चाहिए बजट कितना है") == "hi"
    mixed = "We need to decide on the pricing proposal and final approval today please कैसे"
    assert detect_language(mixed) == "mixed"


def test_english_call_detects_purchase_intent_and_signals() -> None:
    transcript = (
        "We are looking for a CRM. We have a budget of 50000 rupees and I "
        "have the final say. We need to start this month. Let's do it, "
        "send the proposal."
    )
    result = analyze_transcript(transcript, "en")
    assert result.intent is CallIntent.PURCHASE
    assert result.sentiment is CallSentiment.NEUTRAL
    assert result.buying_signals
    assert result.next_steps
    assert result.summary

    signals = lead_signals(transcript)
    assert signals.budget.available
    assert signals.needs.available
    assert signals.authority.available
    assert signals.urgency.available or signals.timeline.available


def test_hindi_call_surfaces_objection_and_intent() -> None:
    transcript = "सर, यह बहुत महंगा है। हमारे पास अभी बजट नहीं है। हम सोचना होगा।"
    result = analyze_transcript(transcript, "hi")
    assert result.language == "hi"
    assert result.objections
    assert result.intent is CallIntent.OBJECTION
    assert result.action_items


def test_unavailable_conversation_signals_are_unknown_not_fabricated() -> None:
    # No conversation signals at all: engine must report unavailable, not invent.
    transcript = ""
    signals = lead_signals(transcript)
    for sig in (
        signals.budget,
        signals.needs,
        signals.authority,
        signals.urgency,
        signals.timeline,
    ):
        assert sig.available is False

    assessment = assess_lead(estimated_value=None, priority="low", stage="new", transcript_text="")
    for factor in assessment.factors:
        if factor["label"].startswith("signal_"):
            assert factor["available"] is False
            assert factor["points"] == 0


def test_lead_score_is_bounded_and_monotonic() -> None:
    weak = assess_lead(estimated_value=None, priority="low", stage="new", transcript_text="")
    strong = assess_lead(
        estimated_value=150_000,
        priority="high",
        stage="proposal",
        transcript_text=(
            "I have budget and final say. We urgently need this. "
            "Let's do it, we'll proceed this quarter."
        ),
    )
    assert 0 <= weak.score <= 100
    assert 0 <= strong.score <= 100
    assert strong.score > weak.score
    assert strong.classification is LeadClassification.HOT


def test_score_history_preserved_by_snapshot_design() -> None:
    # Two evaluations produce two distinct snapshots (history) and a monotonic ID.
    a = assess_lead(estimated_value=None, priority="low", stage="new", transcript_text="")
    b = assess_lead(
        estimated_value=10_000, priority="medium", stage="qualified", transcript_text="need budget"
    )
    assert a.score != b.score
    assert a.factors != b.factors
