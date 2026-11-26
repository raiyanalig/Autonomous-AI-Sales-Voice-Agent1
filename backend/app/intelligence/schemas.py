"""Pydantic schemas for rule-based lead qualification and sentiment analysis."""

import uuid
from enum import StrEnum
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.models.enums import LeadStatus


class SentimentLabel(StrEnum):
    """High-level customer sentiment polarity."""

    POSITIVE = "POSITIVE"
    NEUTRAL = "NEUTRAL"
    NEGATIVE = "NEGATIVE"


class UrgencyLevel(StrEnum):
    """Urgency level detected in the customer's conversation."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class BuyingInterestLevel(StrEnum):
    """Buying intent strength detected from customer statements."""

    NONE = "NONE"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class ExtractedQualificationSignals(BaseModel):
    """Observable qualification signals extracted from conversation text (no invented scores)."""

    company_size: Optional[int] = Field(default=None, ge=1, le=10_000_000)
    budget_available: Literal["CONFIRMED", "EXPLORING", "NONE", "UNKNOWN"] = "UNKNOWN"
    budget_amount: Optional[float] = Field(default=None, ge=0.0)
    budget_currency: Optional[str] = Field(default=None, max_length=10)
    product_interest: Optional[str] = Field(default=None, max_length=150)
    purchase_intention_level: Literal["HIGH", "MEDIUM", "LOW", "NONE"] = "NONE"
    purchase_intention_summary: Optional[str] = Field(default=None, max_length=255)
    purchase_timeline: Optional[str] = Field(default=None, max_length=100)
    timeline_urgency: Literal["IMMEDIATE", "NEAR_TERM", "LONG_TERM", "UNKNOWN"] = "UNKNOWN"
    business_requirements: List[str] = Field(default_factory=list)
    current_solution: Optional[str] = Field(default=None, max_length=150)
    has_decision_authority: Literal["YES", "PARTIAL", "NO", "UNKNOWN"] = "UNKNOWN"


class SentimentAnalysisData(BaseModel):
    """Structured customer sentiment, frustration, urgency, and escalation output."""

    sentiment: SentimentLabel = SentimentLabel.NEUTRAL
    frustration: bool = False
    urgency: UrgencyLevel = UrgencyLevel.LOW
    buying_interest: BuyingInterestLevel = BuyingInterestLevel.LOW
    objections: List[str] = Field(default_factory=list)
    human_handoff_required: bool = False
    summary: str = Field(..., min_length=1, max_length=1000)
    recommended_action: str = Field(..., min_length=1, max_length=255)


class ConversationIntelligencePayload(BaseModel):
    """Combined structured output produced in a single LLM call to avoid extra calls."""

    qualification: ExtractedQualificationSignals
    sentiment: SentimentAnalysisData


class ScoringFactorBreakdown(BaseModel):
    """Transparent per-factor breakdown totaling 0-100 points."""

    purchase_intention: int = Field(..., ge=0, le=30)
    budget_availability: int = Field(..., ge=0, le=25)
    purchase_timeline: int = Field(..., ge=0, le=20)
    company_requirements: int = Field(..., ge=0, le=15)
    decision_making_authority: int = Field(..., ge=0, le=10)


class LeadQualificationResult(BaseModel):
    """Persisted rule-based lead qualification summary returned to callers."""

    lead_id: uuid.UUID
    customer_id: uuid.UUID
    score: int = Field(..., ge=0, le=100)
    classification: LeadStatus
    scoring_factors: ScoringFactorBreakdown
    qualification_reasons: List[str]
    missing_information: List[str]
    extracted_fields: ExtractedQualificationSignals


class SentimentSummaryResponse(BaseModel):
    """Persisted sentiment analysis summary returned to callers."""

    summary_id: uuid.UUID
    conversation_id: uuid.UUID
    sentiment: SentimentLabel
    frustration: bool
    urgency: UrgencyLevel
    buying_interest: BuyingInterestLevel
    objections: List[str]
    human_handoff_required: bool
    summary: str
    recommended_action: str
