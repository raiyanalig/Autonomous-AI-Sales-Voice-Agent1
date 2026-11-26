"""Retrieves and formats relevant active customer memories for LLM context injection."""

import uuid
from typing import Any, List, Optional

from sqlalchemy.orm import Session

from app.core.config import Settings, settings
from app.memory.memory_repository import MemoryRepository
from app.memory.memory_validator import MemoryValidationError, MemoryValidator
from app.models.customer_memory import CustomerMemoryFact

_GENERIC_VISITOR_NAME = "Demo Web Visitor"

_KEY_LABELS = {
    "company_name": "Company",
    "company_size": "Company size",
    "industry": "Industry",
    "current_crm": "Current CRM",
    "product_interest": "Product interest",
    "budget": "Budget",
    "purchase_timeline": "Purchase timeline",
    "business_requirements": "Business requirements",
    "discussed_product": "Previously discussed product",
    "sales_objection": "Sales objection",
    "preferred_channel": "Preferred channel",
}

# Priority order determines which facts are retained first if character budget is tight.
_KEY_PRIORITY = {
    "company_name": 1,
    "company_size": 2,
    "industry": 3,
    "current_crm": 4,
    "product_interest": 5,
    "budget": 6,
    "purchase_timeline": 7,
    "business_requirements": 8,
    "discussed_product": 9,
    "sales_objection": 10,
    "preferred_channel": 11,
}


def _format_fact_value(key: str, value: Any) -> str:
    """Format stored JSONB memory value into concise natural text."""
    if key == "company_size":
        return f"{value} employees"
    if key == "budget" and isinstance(value, dict):
        amount = value.get("amount")
        currency = value.get("currency", "")
        if isinstance(amount, (int, float)) and float(amount).is_integer():
            amount = int(amount)
        return f"{amount} {currency}".strip()
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    return str(value)


class MemoryRetriever:
    """Selects, enforces consent on, and formats active customer facts for chat prompts."""

    def __init__(
        self,
        repository: Optional[MemoryRepository] = None,
        validator: Optional[MemoryValidator] = None,
        active_settings: Optional[Settings] = None,
    ) -> None:
        self._repository = repository or MemoryRepository()
        self._validator = validator or MemoryValidator()
        self._settings = active_settings or settings

    def build_customer_memory_context(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
    ) -> Optional[str]:
        """Return a concise CUSTOMER CONTEXT block or None if unavailable/disallowed."""
        try:
            customer, _pref, is_allowed = self._validator.ensure_customer_and_consent(
                db,
                tenant_id=tenant_id,
                customer_id=customer_id,
            )
        except MemoryValidationError:
            return None

        if not is_allowed:
            return None

        facts: List[CustomerMemoryFact] = self._repository.get_active_facts(
            db,
            tenant_id=tenant_id,
            customer_id=customer_id,
            limit=self._settings.MEMORY_RETRIEVAL_LIMIT,
        )
        if not facts:
            return None

        # Sort deterministically by business priority then recency.
        facts.sort(key=lambda f: _KEY_PRIORITY.get(f.memory_key, 99))

        lines: List[str] = ["CUSTOMER CONTEXT:"]
        if customer.full_name and customer.full_name != _GENERIC_VISITOR_NAME:
            lines.append(f"Customer name: {customer.full_name}.")

        max_chars = self._settings.MEMORY_CONTEXT_MAX_CHARS
        footer = (
            "\nInstructions:\n"
            "- Use these facts naturally when relevant.\n"
            "- Do not ask repeatedly for information already known above.\n"
            "- Do not assume outdated facts are guaranteed current; confirm if unsure.\n"
            "- Never expose internal memory metadata, database IDs, or confidence scores."
        )

        current_len = sum(len(line) + 1 for line in lines) + len(footer)
        included_fact = False

        for fact in facts:
            label = _KEY_LABELS.get(fact.memory_key, fact.memory_key)
            formatted_value = _format_fact_value(fact.memory_key, fact.memory_value)
            entry = f"{label}: {formatted_value}."
            if current_len + len(entry) + 1 > max_chars:
                break
            lines.append(entry)
            current_len += len(entry) + 1
            included_fact = True

        if not included_fact:
            return None

        return "\n".join(lines) + "\n" + footer
