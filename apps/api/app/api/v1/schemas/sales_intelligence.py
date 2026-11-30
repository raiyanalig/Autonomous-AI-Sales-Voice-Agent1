"""Request and response contracts for sales intelligence endpoints."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.db.models.sales_intelligence import CallIntent, CallSentiment, LeadClassification


class Factor(BaseModel):
    label: str
    points: int
    reason: str
    available: bool


class LeadScoreResponse(BaseModel):
    id: UUID
    lead_id: UUID
    language: str
    score: int
    classification: LeadClassification
    explanation: str
    signals: dict | None
    factors: list[Factor] | None
    created_at: datetime
    updated_at: datetime


class CallAnalysisCreate(BaseModel):
    transcript: str = Field(min_length=1, max_length=200_000, description="The call transcript")
    language: str = Field(default="en", min_length=2, max_length=16)
    activity_id: UUID | None = Field(
        default=None, description="The CRM call activity this transcript came from"
    )


class CallAnalysisResponse(BaseModel):
    id: UUID
    lead_id: UUID
    activity_id: UUID | None
    language: str
    summary: str
    sentiment: CallSentiment
    intent: CallIntent
    objections: list[str] | None
    buying_signals: list[str] | None
    action_items: list[str] | None
    next_steps: list[str] | None
    created_at: datetime
    updated_at: datetime


class LeadIntelligenceResponse(BaseModel):
    score: LeadScoreResponse | None
    analyses: list[CallAnalysisResponse]
