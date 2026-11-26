"""Pydantic schemas for LLM requests, structured outputs, and provider responses."""

from enum import StrEnum
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class DetectedIntent(StrEnum):
    """General conversational intent categories supported in Module 4."""

    GREETING = "GREETING"
    PRODUCT_QUESTION = "PRODUCT_QUESTION"
    BUSINESS_REQUIREMENT = "BUSINESS_REQUIREMENT"
    GENERAL_ENQUIRY = "GENERAL_ENQUIRY"
    HUMAN_ASSISTANCE = "HUMAN_ASSISTANCE"
    UNKNOWN = "UNKNOWN"


class LLMMessage(BaseModel):
    """Normalized conversational turn passed to an LLM provider."""

    role: Literal["user", "assistant", "system"]
    content: str = Field(..., min_length=1)


class LLMGenerationConfig(BaseModel):
    """Runtime generation parameters separated from application history limits."""

    model: str
    temperature: float = Field(default=0.3, ge=0.0, le=1.0)
    max_output_tokens: int = Field(default=512, ge=64, le=4096)
    timeout_seconds: float = Field(default=30.0, ge=1.0, le=120.0)


class TokenUsage(BaseModel):
    """Optional token usage counters reported by the LLM provider."""

    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None


class StructuredSalesOutput(BaseModel):
    """Validated structured response returned by the SalesPilot AI assistant."""

    response_text: str = Field(
        ...,
        min_length=1,
        description="Natural-language reply to show the customer.",
    )
    detected_intent: DetectedIntent = Field(
        default=DetectedIntent.UNKNOWN,
        description="High-level conversational intent category.",
    )
    requires_human_assistance: bool = Field(
        default=False,
        description="True when the customer should be offered a human sales specialist.",
    )

    @field_validator("response_text")
    @classmethod
    def ensure_non_blank_response(cls, value: str) -> str:
        """Reject empty or whitespace-only assistant replies."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("response_text cannot be empty or whitespace-only.")
        return cleaned


class LLMProviderResult(BaseModel):
    """Normalized result returned by any LLMProvider implementation."""

    response_text: str
    detected_intent: DetectedIntent = DetectedIntent.UNKNOWN
    requires_human_assistance: bool = False
    provider: str
    model: str
    usage: Optional[TokenUsage] = None
    duration_ms: float = 0.0
    is_mock: bool = False


class ToolDefinition(BaseModel):
    """Schema describing a backend tool exposed to the LLM for function calling."""

    name: str
    description: str
    parameters_json_schema: Dict[str, Any]


class ExecutedToolTrace(BaseModel):
    """Recorded execution trace of a backend tool invoked by the AI agent."""

    tool_name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)
    success: bool
    result: Dict[str, Any] = Field(default_factory=dict)


class AgentTurnResult(BaseModel):
    """Final LLM response plus all executed tool traces for an agentic turn."""

    response_text: str
    provider: str
    model: str
    executed_tools: List[ExecutedToolTrace] = Field(default_factory=list)
    usage: Optional[TokenUsage] = None
    duration_ms: float = 0.0
    is_mock: bool = False
