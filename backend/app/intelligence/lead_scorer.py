"""Transparent rule-based lead scoring engine (0-100 points)."""

from typing import List, Tuple

from app.intelligence.schemas import (
    ExtractedQualificationSignals,
    ScoringFactorBreakdown,
)
from app.models.enums import LeadStatus


def score_lead_signals(
    signals: ExtractedQualificationSignals,
) -> Tuple[int, LeadStatus, ScoringFactorBreakdown, List[str], List[str]]:
    """Apply transparent deterministic weights to extracted qualification signals.

    Rubric (100 points total):
    - Purchase intention: 30 points
    - Budget availability: 25 points
    - Purchase timeline: 20 points
    - Company requirements: 15 points
    - Decision-making authority: 10 points

    Unknown fields always receive 0 points and are recorded in `missing_information`.
    """
    reasons: List[str] = []
    missing: List[str] = []

    # 1. Purchase intention (max 30)
    if signals.purchase_intention_level == "HIGH":
        intent_pts = 30
        reasons.append("High purchase intention (+30).")
    elif signals.purchase_intention_level == "MEDIUM":
        intent_pts = 18
        reasons.append("Moderate evaluation / purchase intention (+18).")
    elif signals.purchase_intention_level == "LOW":
        intent_pts = 8
        reasons.append("Low / early-stage purchase intention (+8).")
    else:
        intent_pts = 0
        missing.append("Purchase intention not yet clear.")

    # 2. Budget availability (max 25)
    if signals.budget_available == "CONFIRMED":
        budget_pts = 25
        budget_desc = (
            f"{signals.budget_amount} {signals.budget_currency or ''}".strip()
            if signals.budget_amount is not None
            else "confirmed"
        )
        reasons.append(f"Budget available ({budget_desc}) (+25).")
    elif signals.budget_available == "EXPLORING":
        budget_pts = 12
        reasons.append("Budget is currently under evaluation (+12).")
    else:
        budget_pts = 0
        if signals.budget_available == "NONE":
            reasons.append("Customer indicated no budget currently allocated (0).")
        else:
            missing.append("Budget availability and range unknown.")

    # 3. Purchase timeline (max 20)
    if signals.timeline_urgency == "IMMEDIATE":
        timeline_pts = 20
        reasons.append(
            f"Immediate purchase timeline ({signals.purchase_timeline or 'short-term'}) (+20)."
        )
    elif signals.timeline_urgency == "NEAR_TERM":
        timeline_pts = 12
        reasons.append(
            f"Near-term purchase timeline ({signals.purchase_timeline or '1-3 months'}) (+12)."
        )
    elif signals.timeline_urgency == "LONG_TERM":
        timeline_pts = 5
        reasons.append(
            f"Long-term purchase timeline ({signals.purchase_timeline or '3+ months'}) (+5)."
        )
    else:
        timeline_pts = 0
        missing.append("Purchase timeline not provided.")

    # 4. Company requirements (max 15)
    req_count = len(signals.business_requirements)
    if req_count >= 2 or (req_count == 1 and signals.current_solution):
        req_pts = 15
        reasons.append("Clear business requirements and workflow context (+15).")
    elif req_count == 1 or signals.current_solution or signals.product_interest:
        req_pts = 8
        reasons.append("Partial product/workflow requirements identified (+8).")
    else:
        req_pts = 0
        missing.append("Specific business requirements and current solution unknown.")

    # 5. Decision-making authority (max 10)
    if signals.has_decision_authority == "YES":
        authority_pts = 10
        reasons.append("Confirmed decision-making authority (+10).")
    elif signals.has_decision_authority == "PARTIAL":
        authority_pts = 5
        reasons.append("Participant in buying/evaluation decision (+5).")
    else:
        authority_pts = 0
        if signals.has_decision_authority == "NO":
            reasons.append("Contact is not the final decision-maker (0).")
        else:
            missing.append("Decision-making authority not confirmed.")

    if signals.company_size is None:
        missing.append("Company size not provided.")

    total_score = intent_pts + budget_pts + timeline_pts + req_pts + authority_pts
    if total_score >= 70:
        classification = LeadStatus.HOT
    elif total_score >= 40:
        classification = LeadStatus.WARM
    else:
        classification = LeadStatus.COLD

    breakdown = ScoringFactorBreakdown(
        purchase_intention=intent_pts,
        budget_availability=budget_pts,
        purchase_timeline=timeline_pts,
        company_requirements=req_pts,
        decision_making_authority=authority_pts,
    )
    return total_score, classification, breakdown, reasons, missing
