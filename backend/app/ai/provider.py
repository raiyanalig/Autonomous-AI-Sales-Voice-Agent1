"""Concrete LLM provider implementations (Google Gemini via google-genai and Dev Mock)."""

import time
from typing import Any, Callable, Dict, List

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.ai.base import LLMProvider
from app.ai.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMProviderError,
    LLMRateLimitError,
    LLMResponseError,
    LLMTimeoutError,
)
from app.ai.schemas import (
    AgentTurnResult,
    DetectedIntent,
    ExecutedToolTrace,
    LLMGenerationConfig,
    LLMMessage,
    LLMProviderResult,
    StructuredSalesOutput,
    TokenUsage,
    ToolDefinition,
)
from app.core.config import Settings, settings


class GeminiProvider(LLMProvider):
    """Google Gemini provider backed by the official `google-genai` SDK."""

    provider_name = "gemini"

    def __init__(self, api_key: str | None) -> None:
        if not api_key:
            raise LLMConfigurationError(
                "GEMINI_API_KEY is not configured. Set GEMINI_API_KEY in .env to enable Gemini AI.",
                provider=self.provider_name,
                retryable=False,
            )
        self._api_key = api_key

    def _build_contents(
        self,
        history: List[LLMMessage],
        user_message: str,
    ) -> List[types.Content]:
        """Convert normalized conversation turns into Gemini Content objects."""
        contents: List[types.Content] = []
        for item in history:
            # Gemini API expects 'user' and 'model' roles inside multi-turn contents.
            gemini_role = "model" if item.role == "assistant" else "user"
            contents.append(
                types.Content(
                    role=gemini_role,
                    parts=[types.Part.from_text(text=item.content)],
                )
            )
        contents.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_message)],
            )
        )
        return contents

    def _extract_usage(self, response: types.GenerateContentResponse) -> TokenUsage | None:
        """Extract token counts from Gemini usage_metadata when available."""
        usage_meta = getattr(response, "usage_metadata", None)
        if usage_meta is None:
            return None
        return TokenUsage(
            prompt_tokens=getattr(usage_meta, "prompt_token_count", None),
            completion_tokens=getattr(usage_meta, "candidates_token_count", None),
            total_tokens=getattr(usage_meta, "total_token_count", None),
        )

    def _map_api_error(self, exc: genai_errors.APIError) -> LLMProviderError:
        """Translate google-genai APIError codes into controlled internal errors."""
        status_code = getattr(exc, "code", None)
        if status_code in (401, 403):
            return LLMAuthenticationError(
                "AI provider rejected authentication credentials. Verify GEMINI_API_KEY.",
                provider=self.provider_name,
            )
        if status_code == 429:
            return LLMRateLimitError(
                "AI provider rate limit exceeded. Please retry shortly.",
                provider=self.provider_name,
            )
        if status_code in (408, 504):
            return LLMTimeoutError(
                "AI provider request timed out. Please retry.",
                provider=self.provider_name,
            )
        return LLMProviderError(
            "AI provider failed to generate a response. Please retry.",
            provider=self.provider_name,
        )

    def generate_reply(
        self,
        *,
        system_prompt: str,
        history: List[LLMMessage],
        user_message: str,
        config: LLMGenerationConfig,
        structured: bool = True,
    ) -> LLMProviderResult:
        """Call Google Gemini and return a validated LLMProviderResult."""
        started_at = time.perf_counter()
        timeout_ms = int(config.timeout_seconds * 1000)

        gen_config_kwargs: dict = {
            "system_instruction": system_prompt,
            "temperature": config.temperature,
            "max_output_tokens": config.max_output_tokens,
            "http_options": types.HttpOptions(timeout=timeout_ms),
        }
        if structured:
            gen_config_kwargs["response_mime_type"] = "application/json"
            gen_config_kwargs["response_schema"] = StructuredSalesOutput

        generation_config = types.GenerateContentConfig(**gen_config_kwargs)
        contents = self._build_contents(history, user_message)

        try:
            client = genai.Client(api_key=self._api_key)
            response = client.models.generate_content(
                model=config.model,
                contents=contents,
                config=generation_config,
            )
        except genai_errors.APIError as exc:
            raise self._map_api_error(exc) from exc
        except (TimeoutError, httpx.TimeoutException) as exc:
            raise LLMTimeoutError(
                "AI provider request timed out before completing.",
                provider=self.provider_name,
            ) from exc
        except Exception as exc:
            raise LLMProviderError(
                "Unable to reach AI provider due to a network or SDK error.",
                provider=self.provider_name,
            ) from exc

        duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
        raw_text = (getattr(response, "text", None) or "").strip()
        if not raw_text:
            raise LLMResponseError(
                "AI provider returned an empty response.",
                provider=self.provider_name,
            )

        if structured:
            try:
                parsed = StructuredSalesOutput.model_validate_json(raw_text)
            except ValidationError as exc:
                raise LLMResponseError(
                    "AI provider returned malformed structured output.",
                    provider=self.provider_name,
                ) from exc

            return LLMProviderResult(
                response_text=parsed.response_text,
                detected_intent=parsed.detected_intent,
                requires_human_assistance=parsed.requires_human_assistance,
                provider=self.provider_name,
                model=config.model,
                usage=self._extract_usage(response),
                duration_ms=duration_ms,
                is_mock=False,
            )

        return LLMProviderResult(
            response_text=raw_text,
            detected_intent=DetectedIntent.GENERAL_ENQUIRY,
            requires_human_assistance=False,
            provider=self.provider_name,
            model=config.model,
            usage=self._extract_usage(response),
            duration_ms=duration_ms,
            is_mock=False,
        )

    def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[BaseModel],
        config: LLMGenerationConfig,
    ) -> str:
        """Execute a single-turn schema-constrained JSON generation call via Gemini."""
        timeout_ms = int(config.timeout_seconds * 1000)
        generation_config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=config.temperature,
            max_output_tokens=config.max_output_tokens,
            response_mime_type="application/json",
            response_schema=response_schema,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        contents = [
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_prompt)],
            )
        ]

        try:
            client = genai.Client(api_key=self._api_key)
            response = client.models.generate_content(
                model=config.model,
                contents=contents,
                config=generation_config,
            )
        except genai_errors.APIError as exc:
            raise self._map_api_error(exc) from exc
        except (TimeoutError, httpx.TimeoutException) as exc:
            raise LLMTimeoutError(
                "AI provider request timed out before completing.",
                provider=self.provider_name,
            ) from exc
        except Exception as exc:
            raise LLMProviderError(
                "Unable to reach AI provider due to a network or SDK error.",
                provider=self.provider_name,
            ) from exc

        raw_text = (getattr(response, "text", None) or "").strip()
        if not raw_text:
            raise LLMResponseError(
                "AI provider returned an empty response.",
                provider=self.provider_name,
            )
        return raw_text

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
        """Run a Gemini function-calling loop executing trusted backend tools."""
        started_at = time.perf_counter()
        timeout_ms = int(config.timeout_seconds * 1000)

        declarations = [
            types.FunctionDeclaration(
                name=t.name,
                description=t.description,
                parametersJsonSchema=t.parameters_json_schema,
            )
            for t in tools
        ]
        gemini_tools = [types.Tool(function_declarations=declarations)] if declarations else None

        gen_config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=config.temperature,
            max_output_tokens=config.max_output_tokens,
            tools=gemini_tools,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )

        contents = self._build_contents(history, user_message)
        executed_traces: List[ExecutedToolTrace] = []
        last_usage: TokenUsage | None = None
        client = genai.Client(api_key=self._api_key)

        for _step in range(max_steps):
            try:
                response = client.models.generate_content(
                    model=config.model,
                    contents=contents,
                    config=gen_config,
                )
            except genai_errors.APIError as exc:
                raise self._map_api_error(exc) from exc
            except (TimeoutError, httpx.TimeoutException) as exc:
                raise LLMTimeoutError(
                    "AI provider request timed out before completing.",
                    provider=self.provider_name,
                ) from exc
            except Exception as exc:
                raise LLMProviderError(
                    "Unable to reach AI provider due to a network or SDK error.",
                    provider=self.provider_name,
                ) from exc

            last_usage = self._extract_usage(response)
            function_calls = list(getattr(response, "function_calls", None) or [])

            if not function_calls:
                raw_text = (getattr(response, "text", None) or "").strip()
                if not raw_text:
                    raise LLMResponseError(
                        "AI provider returned an empty final response.",
                        provider=self.provider_name,
                    )
                duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
                return AgentTurnResult(
                    response_text=raw_text,
                    provider=self.provider_name,
                    model=config.model,
                    executed_tools=executed_traces,
                    usage=last_usage,
                    duration_ms=duration_ms,
                    is_mock=False,
                )

            # Append model turn requesting tool call(s)
            candidates = getattr(response, "candidates", None) or []
            if candidates and getattr(candidates[0], "content", None) is not None:
                contents.append(candidates[0].content)

            response_parts: List[types.Part] = []
            for fc in function_calls:
                tool_name = getattr(fc, "name", "")
                raw_args = dict(getattr(fc, "args", None) or {})
                tool_output = tool_executor(tool_name, raw_args)
                executed_traces.append(
                    ExecutedToolTrace(
                        tool_name=tool_name,
                        arguments=raw_args,
                        success=bool(tool_output.get("success", False)),
                        result=tool_output,
                    )
                )
                response_parts.append(
                    types.Part.from_function_response(
                        name=tool_name,
                        response=tool_output,
                    )
                )
            contents.append(types.Content(role="user", parts=response_parts))

        raise LLMResponseError(
            "AI agent exceeded maximum tool execution steps without producing a final response.",
            provider=self.provider_name,
        )


class MockLLMProvider(LLMProvider):
    """Explicitly labelled development mock provider for offline testing only."""

    provider_name = "mock"

    def generate_reply(
        self,
        *,
        system_prompt: str,
        history: List[LLMMessage],
        user_message: str,
        config: LLMGenerationConfig,
        structured: bool = True,
    ) -> LLMProviderResult:
        """Return a clearly marked development mock response (never real AI)."""
        lowered = user_message.lower()
        has_memory_context = "CUSTOMER CONTEXT:" in system_prompt
        has_rag_context = "KNOWLEDGE BASE CONTEXT (verified company documents" in system_prompt
        if has_rag_context and any(
            word in lowered for word in ("price", "pricing", "plan", "policy", "refund", "feature", "cost")
        ):
            kb_section = system_prompt.split("KNOWLEDGE BASE CONTEXT (verified company documents", 1)[1].strip()
            first_excerpt = kb_section.splitlines()[1] if len(kb_section.splitlines()) > 1 else kb_section
            intent = DetectedIntent.PRODUCT_QUESTION
            reply = f"[Development Mock Mode] Based on our company documents: {first_excerpt[:240]}"
            human_needed = False
        elif has_memory_context and not history and any(
            word in lowered for word in ("hello", "hi", "hey", "back", "crm")
        ):
            context_section = system_prompt.split("CUSTOMER CONTEXT:", 1)[1].split(
                "Instructions:", 1
            )[0].strip()
            intent = DetectedIntent.GREETING
            reply = (
                "[Development Mock Mode] Welcome back! Here is what I recall from our "
                f"previous conversation: {context_section.replace(chr(10), ' ')} "
                "Are you still exploring CRM solutions?"
            )
            human_needed = False
        elif any(word in lowered for word in ("hello", "hi", "hey")):
            intent = DetectedIntent.GREETING
            reply = (
                "[Development Mock Mode] Hello! I am the SalesPilot AI assistant. "
                "What business problem are you hoping to solve today?"
            )
            human_needed = False
        elif any(word in lowered for word in ("human", "person", "agent", "price", "pricing")):
            intent = DetectedIntent.HUMAN_ASSISTANCE
            reply = (
                "[Development Mock Mode] Exact pricing and live human handoff are not "
                "available in offline mock mode. I can flag this for a human specialist."
            )
            human_needed = True
        else:
            intent = DetectedIntent.BUSINESS_REQUIREMENT
            reply = (
                "[Development Mock Mode] Thanks for sharing your requirements. "
                "Could you tell me your company size and target timeline?"
            )
            human_needed = False

        return LLMProviderResult(
            response_text=reply,
            detected_intent=intent,
            requires_human_assistance=human_needed,
            provider=self.provider_name,
            model="mock-dev-model",
            usage=TokenUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0),
            duration_ms=1.0,
            is_mock=True,
        )

    def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[BaseModel],
        config: LLMGenerationConfig,
    ) -> str:
        """Offline deterministic extraction simulator for development mock mode only."""
        import json
        import re

        if response_schema.__name__ == "ConversationIntelligencePayload":
            lowered = user_prompt.lower()
            is_negative = any(w in lowered for w in ("angry", "frustrated", "terrible", "useless", "cancel"))
            is_positive = any(w in lowered for w in ("great", "love", "excited", "ready", "awesome"))
            sentiment = "NEGATIVE" if is_negative else ("POSITIVE" if is_positive else "NEUTRAL")
            size_m = re.findall(r"(\d{1,6})\s+employees", user_prompt, flags=re.I)
            return json.dumps(
                {
                    "qualification": {
                        "company_size": int(size_m[-1]) if size_m else None,
                        "budget_available": "CONFIRMED" if ("budget" in lowered or "$" in lowered or "₹" in lowered) else "UNKNOWN",
                        "budget_amount": 50000.0 if "50000" in lowered or "50,000" in lowered else None,
                        "budget_currency": "INR" if "₹" in lowered else ("USD" if "$" in lowered else None),
                        "product_interest": "CRM Software" if "crm" in lowered else None,
                        "purchase_intention_level": "HIGH" if ("buy" in lowered or "ready" in lowered or "pilot" in lowered) else ("MEDIUM" if "crm" in lowered else "LOW"),
                        "purchase_intention_summary": "Interested in CRM platform" if "crm" in lowered else None,
                        "purchase_timeline": "this month" if "this month" in lowered else None,
                        "timeline_urgency": "IMMEDIATE" if ("urgent" in lowered or "this month" in lowered or "asap" in lowered) else "UNKNOWN",
                        "business_requirements": ["Lead automation"] if "crm" in lowered else [],
                        "current_solution": "Excel" if "excel" in lowered else None,
                        "has_decision_authority": "YES" if ("founder" in lowered or "ceo" in lowered or "approve" in lowered) else "UNKNOWN",
                    },
                    "sentiment": {
                        "sentiment": sentiment,
                        "frustration": is_negative,
                        "urgency": "HIGH" if (is_negative or "urgent" in lowered or "asap" in lowered) else "MEDIUM",
                        "buying_interest": "HIGH" if ("buy" in lowered or "ready" in lowered) else "MEDIUM",
                        "objections": ["Pricing concern"] if "expensive" in lowered else [],
                        "human_handoff_required": is_negative or ("human" in lowered),
                        "summary": "Customer discussed CRM requirements in development mock mode.",
                        "recommended_action": "Escalate to human agent" if is_negative else "Continue discovery",
                    },
                }
            )

        customer_lines = "\n".join(
            line for line in user_prompt.splitlines() if "Customer:" in line
        )
        text_to_scan = customer_lines or user_prompt

        memories = []
        company_matches = re.findall(
            r"(?:company is|work at|from)\s+([A-Z][A-Za-z0-9 &.,-]{1,60}?)(?:\.|,| and | with |$)",
            text_to_scan,
        )
        if company_matches:
            memories.append(
                {
                    "key": "company_name",
                    "value": company_matches[-1].strip(),
                    "confidence": 0.95,
                    "source_type": "explicit",
                }
            )
        size_matches = re.findall(r"(\d{1,6})\s+employees", text_to_scan, flags=re.IGNORECASE)
        if size_matches:
            memories.append(
                {
                    "key": "company_size",
                    "value": int(size_matches[-1]),
                    "confidence": 0.96,
                    "source_type": "explicit",
                }
            )
        if re.search(r"\bexcel\b", text_to_scan, flags=re.IGNORECASE):
            memories.append(
                {
                    "key": "current_crm",
                    "value": "Excel",
                    "confidence": 0.95,
                    "source_type": "explicit",
                }
            )
        if re.search(r"\bcrm\b", text_to_scan, flags=re.IGNORECASE):
            memories.append(
                {
                    "key": "product_interest",
                    "value": "CRM Software",
                    "confidence": 0.90,
                    "source_type": "explicit",
                }
            )
        return json.dumps({"memories": memories})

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
        """Offline deterministic tool-calling simulator for development mock mode only."""
        from datetime import datetime, timedelta, timezone

        lowered = user_message.lower()
        traces: List[ExecutedToolTrace] = []
        tomorrow_11am = (
            datetime.now(timezone.utc) + timedelta(days=1)
        ).replace(hour=11, minute=0, second=0, microsecond=0)
        is_hindi = "Language Directive: Hindi (hi)" in system_prompt
        is_punjabi = "Language Directive: Punjabi (pa)" in system_prompt

        if any(w in lowered for w in ("frustrated", "angry", "terrible", "human", "agent", "person", "नाराज़", "इंसान", "ਗੁੱਸੇ", "ਇਨਸਾਨ")):
            out = tool_executor(
                "escalate_to_human",
                {"reason": f"Customer requested human assistance or expressed frustration: {user_message[:120]}"},
            )
            traces.append(
                ExecutedToolTrace(
                    tool_name="escalate_to_human",
                    arguments={"reason": "Customer requested human assistance"},
                    success=bool(out.get("success", False)),
                    result=out,
                )
            )
            if is_hindi:
                reply = "[Development Mock Mode] आपकी परेशानी के लिए खेद है। मैंने मानव सेल्स विशेषज्ञ के लिए CRM एस्केलेशन दर्ज कर दिया है।"
            elif is_punjabi:
                reply = "[Development Mock Mode] ਤੁਹਾਡੀ ਪਰੇਸ਼ਾਨੀ ਲਈ ਮੁਆਫ਼ੀ। ਮੈਂ ਮਨੁੱਖੀ ਸੇਲਜ਼ ਮਾਹਿਰ ਲਈ CRM ਐਸਕੇਲੇਸ਼ਨ ਦਰਜ ਕਰ ਦਿੱਤੀ ਹੈ।"
            else:
                reply = (
                    "[Development Mock Mode] I understand your frustration and have logged an escalation "
                    "for a human sales specialist to follow up with you."
                )
        elif any(w in lowered for w in ("confirm", "yes", "book it", "हाँ", "कन्फर्म", "ਹਾਂ", "ਪੱਕਾ")) and any(
            "11" in m.content or "meeting" in m.content.lower() or "slot" in m.content.lower() or "डेमो" in m.content or "ਡੈਮੋ" in m.content
            for m in history
        ):
            out = tool_executor(
                "book_appointment",
                {
                    "title": "SalesPilot AI Discovery Call",
                    "start_time": tomorrow_11am.isoformat(),
                    "duration_minutes": 30,
                    "customer_confirmed": True,
                },
            )
            traces.append(
                ExecutedToolTrace(
                    tool_name="book_appointment",
                    arguments={"start_time": tomorrow_11am.isoformat(), "customer_confirmed": True},
                    success=bool(out.get("success", False)),
                    result=out,
                )
            )
            if out.get("success"):
                if is_hindi:
                    reply = f"[Development Mock Mode] आपकी अपॉइंटमेंट {tomorrow_11am.strftime('%Y-%m-%d %H:%M UTC')} के लिए CRM में कन्फर्म हो गई है।"
                elif is_punjabi:
                    reply = f"[Development Mock Mode] ਤੁਹਾਡੀ ਅਪੌਇੰਟਮੈਂਟ {tomorrow_11am.strftime('%Y-%m-%d %H:%M UTC')} ਲਈ CRM ਵਿੱਚ ਪੱਕੀ ਹੋ ਗਈ ਹੈ।"
                else:
                    reply = (
                        f"[Development Mock Mode] Your appointment is confirmed and saved in the CRM "
                        f"for {tomorrow_11am.strftime('%Y-%m-%d %H:%M UTC')}."
                    )
            else:
                reply = f"[Development Mock Mode] Could not book slot: {out.get('error', 'conflict')}."
        elif any(w in lowered for w in ("meeting", "schedule", "appointment", "tomorrow", "book", "डेमो", "मीटिंग", "अपॉइंटमेंट", "ਡੈਮੋ", "ਮੀਟਿੰਗ", "ਬੁੱਕ")):
            out = tool_executor(
                "check_appointment_availability",
                {"start_time": tomorrow_11am.isoformat(), "duration_minutes": 30},
            )
            traces.append(
                ExecutedToolTrace(
                    tool_name="check_appointment_availability",
                    arguments={"start_time": tomorrow_11am.isoformat()},
                    success=bool(out.get("success", False)),
                    result=out,
                )
            )
            if out.get("is_available"):
                if is_hindi:
                    reply = (
                        f"[Development Mock Mode] {tomorrow_11am.strftime('%Y-%m-%d %H:%M UTC')} "
                        "का स्लॉट उपलब्ध है। क्या मैं इस अपॉइंटमेंट को कन्फर्म और बुक कर दूँ?"
                    )
                elif is_punjabi:
                    reply = (
                        f"[Development Mock Mode] {tomorrow_11am.strftime('%Y-%m-%d %H:%M UTC')} "
                        "ਦਾ ਸਲੋਟ ਉਪਲਬਧ ਹੈ। ਕੀ ਮੈਂ ਇਹ ਅਪੌਇੰਟਮੈਂਟ ਪੱਕੀ ਕਰ ਦਿਆਂ?"
                    )
                else:
                    reply = (
                        f"[Development Mock Mode] {tomorrow_11am.strftime('%Y-%m-%d at %H:%M UTC')} "
                        "is available. Would you like me to confirm and book that appointment?"
                    )
            else:
                reply = (
                    "[Development Mock Mode] That exact slot is taken. Please pick another time "
                    "from our available slots."
                )
        else:
            if is_hindi:
                reply = (
                    "[Development Mock Mode] नमस्ते! मैं SalesPilot AI सेल्स एजेंट हूँ। मैं आपके लिए कंपनी की "
                    "जानकारी देख सकता हूँ, लीड अपडेट कर सकता हूँ और डेमो बुक कर सकता हूँ।"
                )
            elif is_punjabi:
                reply = (
                    "[Development Mock Mode] ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਮੈਂ SalesPilot AI ਸੇਲਜ਼ ਏਜੰਟ ਹਾਂ। ਮੈਂ ਤੁਹਾਡੀ ਕੰਪਨੀ ਦੀ "
                    "ਜਾਣਕਾਰੀ ਸਾਂਝੀ ਕਰ ਸਕਦਾ ਹਾਂ ਅਤੇ ਡੈਮੋ ਅਪੌਇੰਟਮੈਂਟ ਬੁੱਕ ਕਰ ਸਕਦਾ ਹਾਂ।"
                )
            else:
                reply_res = self.generate_reply(
                    system_prompt=system_prompt,
                    history=history,
                    user_message=user_message,
                    config=config,
                    structured=False,
                )
                reply = reply_res.response_text

        return AgentTurnResult(
            response_text=reply,
            provider=self.provider_name,
            model="mock-dev-model",
            executed_tools=traces,
            usage=TokenUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0),
            duration_ms=2.0,
            is_mock=True,
        )


def get_llm_provider(active_settings: Settings | None = None) -> LLMProvider:
    """Instantiate the configured LLMProvider from application settings."""
    cfg = active_settings or settings
    provider_key = cfg.LLM_PROVIDER.lower()

    if provider_key == "gemini":
        return GeminiProvider(api_key=cfg.GEMINI_API_KEY)
    if provider_key == "mock":
        if cfg.ENVIRONMENT == "production":
            raise LLMConfigurationError(
                "Mock LLM provider cannot be used in production.",
                provider="mock",
                retryable=False,
            )
        return MockLLMProvider()

    raise LLMConfigurationError(
        f"Unsupported LLM_PROVIDER '{cfg.LLM_PROVIDER}'.",
        provider=cfg.LLM_PROVIDER,
        retryable=False,
    )
