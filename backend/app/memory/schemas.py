"""Pydantic schemas and allowed-key definitions for contextual customer memory."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import MemoryConsentStatus, MemorySourceType, MemoryStatus

# Whitelist of supported structured business memory keys.
# Arbitrary LLM-generated keys outside this set are rejected by MemoryValidator.
SUPPORTED_MEMORY_KEYS: frozenset[str] = frozenset(
    {
        "company_name",
        "company_size",
        "industry",
        "current_crm",
        "product_interest",
        "budget",
        "purchase_timeline",
        "business_requirements",
        "discussed_product",
        "sales_objection",
        "preferred_channel",
    }
)


class ExtractedMemoryCandidate(BaseModel):
    """Unvalidated candidate fact produced by the LLM extraction step."""

    key: str = Field(..., min_length=1, max_length=64)
    value: Any
    confidence: float = Field(..., ge=0.0, le=1.0)
    source_type: MemorySourceType = MemorySourceType.EXTRACTED
    source_message_index: Optional[int] = Field(
        default=None,
        ge=0,
        description="Zero-based index of the customer message supporting this fact.",
    )


class MemoryExtractionEnvelope(BaseModel):
    """Top-level JSON container returned by the structured memory extractor."""

    memories: List[ExtractedMemoryCandidate] = Field(default_factory=list)


class ValidatedMemoryFact(BaseModel):
    """Validated, normalized memory fact ready for repository persistence."""

    memory_key: str
    memory_value: Any
    confidence_score: Decimal
    source_type: MemorySourceType
    source_conversation_id: Optional[uuid.UUID] = None
    source_message_id: Optional[uuid.UUID] = None
    is_confirmed: bool = False


class MemoryPreferenceUpdate(BaseModel):
    """Request schema for updating a customer's memory consent & retention settings."""

    memory_enabled: bool = Field(
        ...,
        description="Whether long-term memory extraction and recall are permitted.",
    )
    consent_status: MemoryConsentStatus = Field(
        ...,
        description="Explicit consent status: unknown, granted, denied, or opted_out.",
    )
    retention_days: Optional[int] = Field(
        default=None,
        ge=1,
        le=3650,
        description="Optional per-customer retention window in days (1-3650).",
    )
    updated_by: Optional[str] = Field(
        default="api",
        max_length=100,
        description="Actor label recording who updated the preference.",
    )


class MemoryPreferenceResponse(BaseModel):
    """Response schema representing a customer's current memory consent settings."""

    model_config = ConfigDict(from_attributes=True)

    customer_id: uuid.UUID
    tenant_id: uuid.UUID
    memory_enabled: bool
    consent_status: MemoryConsentStatus
    retention_days: Optional[int] = None
    consented_at: Optional[datetime] = None
    opted_out_at: Optional[datetime] = None
    updated_at: datetime


class MemoryFactResponse(BaseModel):
    """Public API representation of a stored customer memory fact."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    memory_key: str
    memory_value: Any
    confidence_score: float
    source_type: MemorySourceType
    source_conversation_id: Optional[uuid.UUID] = None
    source_message_id: Optional[uuid.UUID] = None
    status: MemoryStatus
    is_confirmed: bool
    superseded_by_id: Optional[uuid.UUID] = None
    expires_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class CustomerMemoryListResponse(BaseModel):
    """Response schema for GET /api/v1/customers/{customer_id}/memory."""

    customer_id: uuid.UUID
    memory_enabled: bool
    consent_status: MemoryConsentStatus
    count: int
    memories: List[MemoryFactResponse]


class MemoryExtractionResult(BaseModel):
    """Outcome summary returned by memory extraction operations."""

    conversation_id: uuid.UUID
    customer_id: uuid.UUID
    status: str = Field(
        ...,
        examples=["completed", "skipped_consent", "skipped_disabled", "failed"],
    )
    saved_count: int = 0
    superseded_count: int = 0
    rejected_count: int = 0
    memories: List[MemoryFactResponse] = Field(default_factory=list)
    detail: Optional[str] = None


class MemoryDeletionResponse(BaseModel):
    """Confirmation payload returned when long-term customer memories are deleted."""

    customer_id: uuid.UUID
    deleted_count: int
    conversation_history_preserved: bool = True
    message: str


class ExplicitMemoryCreateRequest(BaseModel):
    """Optional validated schema for internal explicit memory storage."""

    memory_key: str
    memory_value: Any
    confidence_score: float = Field(default=1.0, ge=0.0, le=1.0)
    is_confirmed: bool = True

    @field_validator("memory_key")
    @classmethod
    def check_supported_key(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in SUPPORTED_MEMORY_KEYS:
            raise ValueError(f"Unsupported memory key '{value}'.")
        return normalized
