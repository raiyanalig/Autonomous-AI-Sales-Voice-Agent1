"""Validation rules for customer memory facts, consent, and tenant ownership."""

import re
import uuid
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.memory.schemas import (
    SUPPORTED_MEMORY_KEYS,
    ExtractedMemoryCandidate,
    ValidatedMemoryFact,
)
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.customer_memory import CustomerMemoryPreference
from app.models.enums import MemoryConsentStatus, MemorySourceType, MessageRole
from app.models.message import Message

_ALLOWED_CHANNELS = frozenset({"WEB", "VOICE", "TELEPHONE", "EMAIL"})
_SENSITIVE_VALUE_PATTERNS = (
    re.compile(r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b"),  # credit card pattern
    re.compile(r"(?:password|api[_ -]?key|secret|ssn|aadhaar|pan\s+card)\s*[:=]", re.I),
)


class MemoryValidationError(ValueError):
    """Raised when tenant, customer, consent, or source ownership checks fail."""


class MemoryValidator:
    """Validates candidate memories against schema, confidence, consent, and ownership."""

    def __init__(self, confidence_threshold: Optional[float] = None) -> None:
        self.confidence_threshold = (
            confidence_threshold
            if confidence_threshold is not None
            else settings.MEMORY_CONFIDENCE_THRESHOLD
        )

    def ensure_customer_and_consent(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
    ) -> Tuple[Customer, Optional[CustomerMemoryPreference], bool]:
        """Verify customer belongs to tenant and check explicit memory consent.

        Returns:
            (customer, preference, is_allowed) where `is_allowed` is True ONLY
            when `memory_enabled` is True and `consent_status == GRANTED`.
        """
        customer = db.scalar(
            select(Customer).where(
                Customer.tenant_id == tenant_id,
                Customer.id == customer_id,
            )
        )
        if customer is None:
            raise MemoryValidationError(
                "Customer does not exist or does not belong to the current tenant."
            )

        pref = db.scalar(
            select(CustomerMemoryPreference).where(
                CustomerMemoryPreference.tenant_id == tenant_id,
                CustomerMemoryPreference.customer_id == customer_id,
            )
        )
        if pref is None:
            return customer, None, False

        is_allowed = (
            bool(pref.memory_enabled)
            and pref.consent_status == MemoryConsentStatus.GRANTED
        )
        return customer, pref, is_allowed

    def validate_source_conversation(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
        conversation_id: uuid.UUID,
    ) -> Conversation:
        """Ensure source conversation exists and belongs to both tenant and customer."""
        conversation = db.scalar(
            select(Conversation).where(
                Conversation.tenant_id == tenant_id,
                Conversation.id == conversation_id,
                Conversation.customer_id == customer_id,
            )
        )
        if conversation is None:
            raise MemoryValidationError(
                "Source conversation not found for this tenant and customer."
            )
        return conversation

    def validate_source_message(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID,
    ) -> Message:
        """Ensure source message exists and belongs to the tenant and conversation."""
        msg = db.scalar(
            select(Message).where(
                Message.tenant_id == tenant_id,
                Message.conversation_id == conversation_id,
                Message.id == message_id,
            )
        )
        if msg is None:
            raise MemoryValidationError(
                "Source message does not belong to this tenant and conversation."
            )
        return msg

    def _contains_sensitive_pattern(self, value: Any) -> bool:
        serialized = str(value)
        return any(pattern.search(serialized) for pattern in _SENSITIVE_VALUE_PATTERNS)

    def _normalize_value_for_key(self, key: str, raw_value: Any) -> Any:
        """Validate data types, constraints, and lengths for each supported key."""
        if raw_value is None or self._contains_sensitive_pattern(raw_value):
            raise ValueError(f"Invalid or disallowed content for key '{key}'.")

        if key == "company_size":
            if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float, str)):
                raise ValueError("company_size must be a positive integer.")
            if isinstance(raw_value, float) and not raw_value.is_integer():
                raise ValueError("company_size must be a whole number.")
            parsed = int(raw_value)
            if parsed < 1 or parsed > 10_000_000:
                raise ValueError("company_size must be between 1 and 10,000,000.")
            return parsed

        if key == "budget":
            if isinstance(raw_value, dict):
                amount = raw_value.get("amount")
                currency = str(raw_value.get("currency", "USD")).strip().upper()
                if isinstance(amount, bool) or not isinstance(amount, (int, float)):
                    raise ValueError("budget.amount must be numeric.")
                if amount < 0 or amount > 1_000_000_000:
                    raise ValueError("budget.amount is out of valid range.")
                if not re.match(r"^[A-Z]{3}$", currency):
                    raise ValueError("budget.currency must be a 3-letter ISO code.")
                return {"amount": round(float(amount), 2), "currency": currency}
            if isinstance(raw_value, (int, float)) and not isinstance(raw_value, bool):
                if raw_value < 0:
                    raise ValueError("budget cannot be negative.")
                return {"amount": round(float(raw_value), 2), "currency": "USD"}
            if isinstance(raw_value, str):
                cleaned = raw_value.strip()
                if not cleaned or len(cleaned) > 80:
                    raise ValueError("budget string length must be 1-80 characters.")
                return cleaned
            raise ValueError("budget must be an object, number, or short string.")

        if key == "business_requirements":
            if isinstance(raw_value, str):
                cleaned = raw_value.strip()
                if not cleaned or len(cleaned) > 300:
                    raise ValueError("business_requirements string must be 1-300 chars.")
                return [cleaned]
            if isinstance(raw_value, list):
                cleaned_items: List[str] = []
                for item in raw_value[:10]:
                    if not isinstance(item, str):
                        raise ValueError("business_requirements items must be strings.")
                    s = item.strip()
                    if s:
                        if len(s) > 150:
                            raise ValueError("Requirement item exceeds 150 characters.")
                        cleaned_items.append(s)
                if not cleaned_items:
                    raise ValueError("business_requirements list cannot be empty.")
                return cleaned_items
            raise ValueError("business_requirements must be a string or list of strings.")

        if key == "preferred_channel":
            if not isinstance(raw_value, str):
                raise ValueError("preferred_channel must be a string.")
            normalized = raw_value.strip().upper()
            if normalized not in _ALLOWED_CHANNELS:
                raise ValueError(
                    f"preferred_channel must be one of {sorted(_ALLOWED_CHANNELS)}."
                )
            return normalized

        # Remaining string fields: company_name, industry, current_crm,
        # product_interest, purchase_timeline, discussed_product, sales_objection
        if not isinstance(raw_value, str):
            raise ValueError(f"{key} must be a string.")
        cleaned = raw_value.strip()
        max_len = 300 if key == "sales_objection" else 150
        if not cleaned or len(cleaned) > max_len:
            raise ValueError(f"{key} must be 1-{max_len} characters.")
        return cleaned

    def validate_candidates(
        self,
        *,
        candidates: List[ExtractedMemoryCandidate],
        conversation_id: uuid.UUID,
        customer_messages: List[Message],
    ) -> Tuple[List[ValidatedMemoryFact], List[str]]:
        """Validate extracted candidates, filtering out low-confidence or invalid facts."""
        accepted_by_key: dict[str, ValidatedMemoryFact] = {}
        rejected_reasons: List[str] = []

        # Map zero-based transcript index over customer messages for traceability.
        fallback_msg_id = customer_messages[-1].id if customer_messages else None

        for candidate in candidates:
            key = candidate.key.strip().lower()
            if key not in SUPPORTED_MEMORY_KEYS:
                rejected_reasons.append(f"Unsupported key '{candidate.key}'.")
                continue

            if candidate.confidence < self.confidence_threshold:
                rejected_reasons.append(
                    f"Low confidence ({candidate.confidence:.2f} < {self.confidence_threshold:.2f}) for '{key}'."
                )
                continue

            try:
                normalized_value = self._normalize_value_for_key(key, candidate.value)
            except ValueError as exc:
                rejected_reasons.append(str(exc))
                continue

            source_msg_id = fallback_msg_id
            if (
                candidate.source_message_index is not None
                and 0 <= candidate.source_message_index < len(customer_messages)
            ):
                candidate_msg = customer_messages[candidate.source_message_index]
                if candidate_msg.role == MessageRole.USER:
                    source_msg_id = candidate_msg.id

            confidence_dec = Decimal(str(candidate.confidence)).quantize(
                Decimal("0.001"), rounding=ROUND_HALF_UP
            )
            accepted_by_key[key] = ValidatedMemoryFact(
                memory_key=key,
                memory_value=normalized_value,
                confidence_score=confidence_dec,
                source_type=candidate.source_type,
                source_conversation_id=conversation_id,
                source_message_id=source_msg_id,
                is_confirmed=(candidate.source_type == MemorySourceType.EXPLICIT),
            )

        return list(accepted_by_key.values()), rejected_reasons
