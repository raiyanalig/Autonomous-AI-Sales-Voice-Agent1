"""Abstract LLM provider interface decoupling business logic from specific AI SDKs."""

from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List

from pydantic import BaseModel

from app.ai.schemas import (
    AgentTurnResult,
    LLMGenerationConfig,
    LLMMessage,
    LLMProviderResult,
    ToolDefinition,
)


class LLMProvider(ABC):
    """Contract implemented by all Generative AI model providers."""

    provider_name: str

    @abstractmethod
    def generate_reply(
        self,
        *,
        system_prompt: str,
        history: List[LLMMessage],
        user_message: str,
        config: LLMGenerationConfig,
        structured: bool = True,
    ) -> LLMProviderResult:
        """Generate an assistant response given system instructions, history, and user input."""

    def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[BaseModel],
        config: LLMGenerationConfig,
    ) -> str:
        """Generate a schema-constrained JSON string using the underlying LLM provider."""
        raise NotImplementedError(
            f"{type(self).__name__} does not implement generate_structured_json()."
        )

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
        """Execute a multi-step tool-calling conversation loop."""
        raise NotImplementedError(
            f"{type(self).__name__} does not implement generate_with_tools()."
        )
