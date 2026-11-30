"""Deterministic, offline sales-intelligence analysis (Phase 10).

English-Hindi rule-based engine. It is intentionally deterministic and does not
call a paid LLM: it matches bilingual keyword/signal lexicons against the
transcript text (including code-switched Hindi in Latin script). Signals that
are not found are marked ``available=False`` so callers can surface "unknown"
instead of fabricating data.

All functions are pure and dependency-free so they are cheap to unit test.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.db.models.sales_intelligence import (
    CallIntent,
    CallSentiment,
    LeadClassification,
)

# --------------------------------------------------------------------------- lexicons

_BUDGET = (
    "budget",
    "price",
    "pricing",
    "cost",
    "costs",
    "afford",
    "how much",
    "quote",
    "fees",
    "paid",
    "billing",
    "cheap",
    "expensive",
    "rupees",
    "rs",
    "lakh",
    "lakhs",
    "-\u0930\u0941",  # रु, rupees
    "कीमत",
    "बजट",
    "कितना",
    "खर्च",
    "दाम",
    "भाव",
    "रुपये",  # price/budget/how much/cost/rate/rupees
)
_NEEDS = (
    "need",
    "needs",
    "need to",
    "want",
    "wants",
    "looking for",
    "require",
    "requires",
    "problem",
    "issue",
    "struggling",
    "looking to",
    "चाहिए",
    "ज़रूरत",
    "जरूरत",
    "समस्या",
    "दिक्कत",
    "चाहता",
    "चाहती",
)
_AUTHORITY = (
    "i decide",
    "i can decide",
    "i have the final say",
    "i approve",
    "my team reports to me",
    "i run",
    "i manage",
    "my call",
    "i sign off",
    "मैं तय",
    "मैं ही",
    "मंज़ूरी",
    "मंजूरी",
    "निर्णय",
    "मेरे पास",
    "मैं अपरूव",
    "मुझे मंजूर",
)
_URGENCY = (
    "asap",
    "urgent",
    "soon",
    "immediately",
    "right away",
    "quickly",
    "this week",
    "today",
    "now",
    "जल्दी",
    "जल्द",
    "तुरंत",
    "अभी",
    "आज",
    "फौरन",
)
_TIMELINE = (
    "this month",
    "next month",
    "this quarter",
    "next quarter",
    "within two weeks",
    "by december",
    "by january",
    "by march",
    "before the end",
    "in a few weeks",
    "इस महीने",
    "अगले महीने",
    "कुछ हफ्तों",
    "इस हफ्ते",
    "इस सप्ताह",
    "अगले सप्ताह",
    "दिसंबर तक",
)
_BUYING = (
    "let's do it",
    "lets do it",
    "sign me up",
    "we'll proceed",
    "we will proceed",
    "send the proposal",
    "send the contract",
    "ready to start",
    "let's move forward",
    "we're in",
    "we are in",
    "interested",
    "go ahead",
    "please send the offer",
    "हम करते हैं",
    "हम करेंगे",
    "प्रस्ताव भेजें",
    "मंजूर",
    "हाँ चलते हैं",
    "शुरू करते हैं",
    "आगे बढ़ो",
    "ऑफ़र भेजो",
)
_OBJECTIONS = (
    "too expensive",
    "not in budget",
    "no budget",
    "not the right time",
    "we already have",
    "already have",
    "need to think",
    "think about it",
    "not interested",
    "maybe later",
    "price is high",
    "too costly",
    "महंगा",
    "बजट नहीं",
    "अभी नहीं",
    "सोचना होगा",
    "पहले से है",
    "ज़्यादा खर्च",
    "बाद में",
    "ज़रूरत नहीं",
)
_POSITIVE = (
    "great",
    "love",
    "perfect",
    "excellent",
    "happy",
    "good",
    "amazing",
    "perfect fit",
    "sounds good",
    "बहुत अच्छा",
    "बढ़िया",
    "सही",
    "पसंद",
    "शानदार",
    "अच्छा",
)
_NEGATIVE = (
    "annoying",
    "bad",
    "too much",
    "not good",
    "hate",
    "frustrating",
    "slow",
    "unhappy",
    "waste",
    "खराब",
    "बुरा",
    "मुश्किल",
    "परेशान",
    "निराश",
    "धीमा",
)
_QUESTION = ("how", "what", "when", "which", "can you", "could you", "क्या", "कैसे", "कब", "कौन")
_SUPPORT = ("help", "support", "issue", "not working", "broken", "error", "मदद", "सपोर्ट", "गड़बड़")

_HINDI_CHARS = set(
    "\u0900\u0901\u0902\u0903\u0904\u0905\u0906\u0907\u0908\u0909\u090a\u090b\u090c\u090d"
    "\u090e\u090f\u0910\u0911\u0912\u0913\u0914\u0915\u0916\u0917\u0918\u0919\u091a\u091b"
    "\u091c\u091d\u091e\u091f\u0920\u0921\u0922\u0923\u0924\u0925\u0926\u0927\u0928\u0929"
    "\u092a\u092b\u092c\u092d\u092e\u092f\u0930\u0931\u0932\u0933\u0934\u0935\u0936\u0937"
    "\u0938\u0939\u093a\u093b\u093c\u093d\u093e\u093f\u0940\u0941\u0942\u0943\u0944\u0945"
    "\u0946\u0947\u0948\u0949\u094a\u094b\u094c\u094d\u0956\u0957\u0958\u0959\u095a\u095b"
    "\u095c\u095d\u095e\u095f\u0960\u0961\u0962\u0963\u0964"
)


def detect_language(text: str) -> str:
    """Return ``hi``, ``en`` or ``mixed`` based on script + lexicon evidence."""
    hindi_chars = sum(1 for ch in text if ch in _HINDI_CHARS)
    ratio = hindi_chars / max(len(text), 1)
    if ratio >= 0.03:
        return "hi" if ratio >= 0.08 else "mixed"
    return "en"


def _find(text_lower: str, phrases: tuple[str, ...]) -> list[str]:
    return [p for p in phrases if p in text_lower]


# ----------------------------------------------------------------- structure


@dataclass(frozen=True)
class Signal:
    label: str
    evidence: list[str] = field(default_factory=list)

    @property
    def available(self) -> bool:
        return bool(self.evidence)


@dataclass(frozen=True)
class LeadSignals:
    budget: Signal
    needs: Signal
    authority: Signal
    urgency: Signal
    timeline: Signal

    def as_dict(self) -> dict:
        return {
            "budget": {
                "label": self.budget.label,
                "available": self.budget.available,
                "evidence": self.budget.evidence,
            },
            "needs": {
                "label": self.needs.label,
                "available": self.needs.available,
                "evidence": self.needs.evidence,
            },
            "authority": {
                "label": self.authority.label,
                "available": self.authority.available,
                "evidence": self.authority.evidence,
            },
            "urgency": {
                "label": self.urgency.label,
                "available": self.urgency.available,
                "evidence": self.urgency.evidence,
            },
            "timeline": {
                "label": self.timeline.label,
                "available": self.timeline.available,
                "evidence": self.timeline.evidence,
            },
        }


@dataclass(frozen=True)
class TranscriptAnalysis:
    language: str
    summary: str
    sentiment: CallSentiment
    sentiment_reasons: list[str]
    intent: CallIntent
    objections: list[str]
    buying_signals: list[str]
    action_items: list[str]
    next_steps: list[str]


@dataclass(frozen=True)
class LeadAssessment:
    score: int
    classification: LeadClassification
    explanation: str
    signals: dict
    factors: list[dict]


def lead_signals(text: str) -> LeadSignals:
    """Detect BANT-style signals from transcript text."""
    t = (text or "").lower()
    return LeadSignals(
        budget=Signal("budget", _find(t, _BUDGET)),
        needs=Signal("needs", _find(t, _NEEDS)),
        authority=Signal("authority", _find(t, _AUTHORITY)),
        urgency=Signal("urgency", _find(t, _URGENCY)),
        timeline=Signal("timeline", _find(t, _TIMELINE)),
    )


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in text.replace("।", ".").split(".") if s.strip()]


def _extractive_summary(text: str, priority_sentence: str | None = None) -> str:
    sentences = _sentences(text or "")
    if not sentences:
        return "Call transcript was empty."
    chosen: list[str] = []
    if priority_sentence and priority_sentence in text:
        chosen.append(priority_sentence)
    for sentence in sentences:
        if len(chosen) >= 2:
            break
        if sentence not in chosen:
            chosen.append(sentence)
    summary = " ".join(chosen)
    if len(summary) > 280:
        summary = summary[:280].rsplit(" ", 1)[0] + "…"
    return summary or "Conversation covered the lead's requirements."


def analyze_transcript(text: str, language_hint: str = "en") -> TranscriptAnalysis:
    """Analyze one call transcript into structured, callable intelligence."""
    raw = text or ""
    t = raw.lower()
    detected = detect_language(raw)
    # Prefer the hint for display language, but fall back to the detected one.
    language = language_hint if language_hint in ("en", "hi") else detected

    positive = _find(t, _POSITIVE)
    negative = _find(t, _NEGATIVE)
    if len(positive) > len(negative):
        sentiment = CallSentiment.POSITIVE
        reasons = [f"Positive language: {positive[0]}"] if positive else ["Positive tone"]
    elif negative:
        sentiment = CallSentiment.NEGATIVE
        reasons = [f"Negative language: {negative[0]}"]
    else:
        sentiment = CallSentiment.NEUTRAL
        reasons = ["Neither clearly positive nor negative language detected"]

    objections = _find(t, _OBJECTIONS)
    buying = _find(t, _BUYING)
    questions = _find(t, _QUESTION)
    offers_support = _find(t, _SUPPORT)

    if buying and objections:
        intent = CallIntent.OBJECTION
    elif buying:
        intent = CallIntent.PURCHASE
    elif objections:
        intent = CallIntent.OBJECTION
    elif questions:
        intent = CallIntent.INFORMATION
    elif offers_support:
        intent = CallIntent.SUPPORT
    else:
        intent = CallIntent.OTHER

    action_items: list[str] = []
    if objections:
        action_items.append(f"Address the objection: {objections[0]}")
    if buying:
        action_items.append("Prepare and send the proposal / contract")
    if _find(t, _BUDGET):
        action_items.append("Confirm the budget and total price")

    next_steps: list[str] = []
    if buying:
        next_steps.append("Send the agreement and confirm the start date")
    elif intent is CallIntent.INFORMATION or intent is CallIntent.OTHER:
        next_steps.append("Send requested information and schedule a follow-up call")
    else:
        next_steps.append("Schedule a follow-up call to revisit open questions")

    priority_sentence = next(
        (s for s in _sentences(raw) if any(b in s.lower() for b in _BUYING)), None
    )

    return TranscriptAnalysis(
        language=language,
        summary=_extractive_summary(raw, priority_sentence),
        sentiment=sentiment,
        sentiment_reasons=reasons,
        intent=intent,
        objections=objections,
        buying_signals=buying,
        action_items=action_items,
        next_steps=next_steps,
    )


def assess_lead(
    *,
    estimated_value: int | None,
    priority: str,
    stage: str,
    transcript_text: str,
) -> LeadAssessment:
    """Compute an explainable 0-100 score + Hot/Warm/Cold from CRM + transcript.

    Unavailable inputs contribute no points and are never guessed; they are
    reported with ``available=False`` so the UI can show them as unknown.
    """
    signals = lead_signals(transcript_text)
    negatives = _find(transcript_text.lower(), _OBJECTIONS)
    sentiment_words = _find(transcript_text.lower(), _NEGATIVE)

    factors: list[dict] = []

    def ff(label: str, points: int, reason: str) -> None:
        factors.append({"label": label, "points": int(points), "reason": reason, "available": True})

    # ---- CRM fields
    if estimated_value is None:
        factors.append(
            {
                "label": "estimated_value",
                "points": 0,
                "reason": "No estimated value recorded",
                "available": False,
            }
        )
    elif estimated_value >= 100_000:
        ff("estimated_value", 20, f"High estimated value (${estimated_value:,})")
    elif estimated_value >= 50_000:
        ff("estimated_value", 15, f"Estimated value (${estimated_value:,})")
    elif estimated_value >= 10_000:
        ff("estimated_value", 10, f"Estimated value (${estimated_value:,})")
    else:
        ff("estimated_value", 5, f"Small estimated value (${estimated_value:,})")

    ff("priority", {"high": 8, "medium": 4, "low": 0}.get(priority, 2), f"Priority: {priority}")

    stage_points = {
        "won": 18,
        "proposal": 16,
        "demo_scheduled": 13,
        "qualified": 11,
        "contacted": 7,
        "new": 3,
        "lost": 0,
    }
    ff("stage", stage_points.get(stage, 3), f"Pipeline stage: {stage}")

    # ---- conversion signals (only when actually present)
    for sig in (signals.budget, signals.needs, signals.authority):
        if sig.available:
            ff(f"signal_{sig.label}", 12, f"{sig.label}: {'; '.join(sig.evidence)}")
        else:
            factors.append(
                {
                    "label": f"signal_{sig.label}",
                    "points": 0,
                    "reason": f"No {sig.label} mentioned in calls",
                    "available": False,
                }
            )
    for sig in (signals.urgency, signals.timeline):
        if sig.available:
            ff(f"signal_{sig.label}", 8, f"{sig.label}: {'; '.join(sig.evidence)}")
        else:
            factors.append(
                {
                    "label": f"signal_{sig.label}",
                    "points": 0,
                    "reason": f"No {sig.label} mentioned in calls",
                    "available": False,
                }
            )

    buying = _find(transcript_text.lower(), _BUYING)
    if sentiment_words:
        ff("conversation_negative", -3, "Negative sentiment in call")
    if negatives:
        ff("conversation_objection", -5, "Objection raised in call")

    # ---- final assembly
    raw = sum(int(f["points"]) for f in factors)
    score = max(0, min(100, raw))

    hot = (
        signals.budget.available
        and signals.needs.available
        and signals.authority.available
        and (signals.urgency.available or signals.timeline.available)
    ) or score >= 70
    cold = score < 40
    if hot:
        classification = LeadClassification.HOT
        explanation = (
            "Hot lead — confirmed budget, clear need and a decision-maker with "
            f"timing signals. Score {score}/100."
        )
    elif cold:
        classification = LeadClassification.COLD
        explanation = (
            "Cold lead — limited signals and a low score, so follow-up is "
            f"lower priority. Score {score}/100."
        )
    else:
        classification = LeadClassification.WARM
        explanation = (
            "Warm lead — some interest signals present but key information "
            f"(budget, timing) is still missing. Score {score}/100."
        )
    if buying:
        explanation += " The buyer signalled readiness to move forward."

    factors.sort(key=lambda f: f["points"], reverse=True)
    return LeadAssessment(
        score=int(score),
        classification=classification,
        explanation=explanation,
        signals=signals.as_dict(),
        factors=factors,
    )
