# Module 5: Contextual Memory Management — Architecture & Guide

This document explains the persistent, multi-tenant, privacy-aware customer memory architecture implemented in **Module 5** for **SalesPilot AI**.

---

## Part 1: Memory Concepts Explained

### 1. Short-Term Memory
**Short-term memory** (implemented in Module 4) consists of the recent turns (`USER` and `ASSISTANT` rows from `messages`) within the **current** active conversation, bounded by `LLM_CONTEXT_MESSAGE_LIMIT` (default `10`). Once a conversation ends and a customer opens a brand-new conversation weeks later, short-term memory starts empty.

### 2. Long-Term Memory
**Long-term memory** persists structured, verified business facts about a customer across separate conversations in `customer_memory_facts`—such as `company_name`, `company_size`, `current_crm`, `product_interest`, `budget`, and `purchase_timeline`.

### 3. Conversation History vs. Persistent Memory
- **Conversation History (`messages`)**: Verbatim chronological transcript of every turn inside a specific session.
- **Persistent Memory (`customer_memory_facts`)**: Compact, deduplicated, versioned key-value business facts extracted at checkpoints, linked back to their source conversation and message for full auditability without duplicating entire chat logs.

### 4. Structured Memory Storage
Ordinary structured customer facts are stored in **PostgreSQL** (`customer_memory_facts` with `JSONB` values, `Numeric(4, 3)` confidence, `CHECK` constraints, and partial unique indexes)—**not** in a vector database. Relational tables provide atomic updates, exact key lookups, and versioned superseding.

### 5. Memory Extraction
`MemoryExtractor` (`app/memory/memory_extractor.py`) reuses the Module 4 `LLMProvider` abstraction (`GeminiProvider` via `google-genai`) with `MEMORY_EXTRACTION_SYSTEM_PROMPT` and low temperature (`0.1`) to extract structured JSON candidates (`{"memories": [...]}`). Instead of running an extra LLM call on every chat message, extraction runs at **conversation completion** (`POST /api/v1/conversations/{id}/complete` or `end_conversation=True`) or via explicit `POST /api/v1/conversations/{id}/memory/extract`.

### 6. Confidence Scores
Every extracted candidate carries a `confidence_score` between `0.0` and `1.0`. `MemoryValidator` (`app/memory/memory_validator.py`) rejects candidates below `MEMORY_CONFIDENCE_THRESHOLD` (default `0.75`) so ambiguous guesses are never persisted automatically.

### 7. Memory Retrieval
When a customer starts or continues a conversation, `MemoryRetriever` (`app/memory/memory_retriever.py`):
1. Verifies tenant and customer ownership.
2. Confirms explicit consent (`memory_enabled == True` and `consent_status == "granted"`).
3. Fetches active, non-expired facts ordered by priority (`company_name`, `company_size`, `industry`, `current_crm`, `product_interest`, `budget`, etc.).
4. Formats a concise `CUSTOMER CONTEXT:` prompt block within `MEMORY_RETRIEVAL_LIMIT` and `MEMORY_CONTEXT_MAX_CHARS`.

### 8. Memory Updates & 9. Memory Versioning
When a customer corrects an existing fact (e.g., changing `company_size` from `50` to `65`), `MemoryRepository.upsert_fact()` does **not** overwrite the old row in place:
1. Finds the existing `status = 'active'` row for `(tenant_id, customer_id, memory_key)`.
2. Marks the old row `status = 'superseded'` inside the same database transaction.
3. Inserts the new `status = 'active'` row (`65`) with its new `source_conversation_id` and `source_message_id`.
4. Links `old_row.superseded_by_id = new_row.id`.

A PostgreSQL **partial unique index** (`uq_customer_memory_active_key ON (tenant_id, customer_id, memory_key) WHERE status = 'active'`) guarantees at the database level that only one active fact exists per key while preserving unlimited historical versions.

### 10. Context Assembly & 11. Token Limitations
Long-term memory is injected into the system prompt only when consented and relevant, and strictly capped by `MEMORY_RETRIEVAL_LIMIT` (default `8` facts) and `MEMORY_CONTEXT_MAX_CHARS` (default `1200` chars). Short-term history remains bounded by `LLM_CONTEXT_MESSAGE_LIMIT` (default `10` messages), keeping prompt size predictable and preventing token overflow.

### 12. Memory Privacy & Data Retention Policy
- **Explicit Consent (`customer_memory_preferences`)**: Defaults to `memory_enabled=False`, `consent_status='unknown'`. Consent is never assumed when `unknown`, `denied`, or `opted_out`.
- **When Memory Is Disabled**: No long-term extraction runs, no memories are injected into LLM prompts, and `GET /memory` returns empty results.
- **Retention & Expiry**: Every stored fact computes `expires_at = now_utc + retention_days` (per-customer override or `MEMORY_DEFAULT_RETENTION_DAYS = 180`). Expired facts are excluded from retrieval.
- **Deletion vs. Conversation History**: `DELETE /api/v1/customers/{customer_id}/memory` sets `CustomerMemoryFact.status = 'deleted'` and scrubs `memory_value = {"deleted": true}` while **preserving** `Conversation` and `Message` rows intact for operational/compliance records.

### 13. Tenant Isolation
Every memory preference and fact stores `tenant_id` and enforces composite foreign keys `(tenant_id, customer_id)`, `(tenant_id, source_conversation_id)`, and `(tenant_id, source_message_id)`. All endpoints resolve `demo_tenant` server-side and reject cross-tenant access with `404 Not Found`.

---

## Part 2: Extraction & Retrieval Workflow Diagram

```mermaid
flowchart TD
    UserMsg["Customer Message (POST /api/v1/chat)"] --> AuthCtx["Resolve Trusted Demo Tenant & Customer"]
    AuthCtx --> CheckConsent{"Consent Granted?<br/>(memory_enabled=true & granted)"}

    CheckConsent -- "Yes" --> Retrieve["MemoryRetriever: Load Active Non-Expired Facts"]
    CheckConsent -- "No" --> SkipMem["Skip Memory Context"]

    Retrieve --> Assemble["Assemble System Prompt + Customer Context + Recent Chat History"]
    SkipMem --> Assemble

    Assemble --> LLM["LLMService -> GeminiProvider"]
    LLM --> SaveTurn["Persist USER & ASSISTANT Messages in PostgreSQL"]

    SaveTurn --> Checkpoint{"Conversation Ended<br/>or Explicit Extract?"}
    Checkpoint -- "No" --> ReturnReply["Return ChatResponse"]
    Checkpoint -- "Yes" --> ConsentExtract{"Consent & Extraction Enabled?"}

    ConsentExtract -- "No" --> ReturnReply
    ConsentExtract -- "Yes" --> Extract["MemoryExtractor (LLMProvider JSON)"]
    Extract --> Validate["MemoryValidator (Keys, Types, Confidence >= 0.75, Ownership)"]
    Validate --> Upsert["MemoryRepository: Supersede Old -> Insert New Active Fact"]
    Upsert --> ReturnReply
```

---

## Part 3: Python Module Reference

| File | Responsibility |
|---|---|
| `app/models/customer_memory.py` | `CustomerMemoryPreference` and `CustomerMemoryFact` ORM models with composite tenant FKs and partial unique index. |
| `app/memory/schemas.py` | Allowed `SUPPORTED_MEMORY_KEYS` whitelist, extraction envelope, preference, fact, and deletion schemas. |
| `app/memory/prompts.py` | Isolated `MEMORY_EXTRACTION_SYSTEM_PROMPT` prohibiting invented facts or sensitive PII. |
| `app/memory/memory_extractor.py` | Calls `LLMProvider.generate_structured_json()` to produce candidate facts indexed to customer messages. |
| `app/memory/memory_validator.py` | Validates keys, types, confidence thresholds, sensitive patterns, tenant/customer/message ownership, and consent. |
| `app/memory/memory_repository.py` | Pure PostgreSQL CRUD + atomic superseding (`active -> superseded`) and memory redaction/deletion. |
| `app/memory/memory_retriever.py` | Filters active non-expired memories by consent, ranks by priority, and formats `CUSTOMER CONTEXT`. |
| `app/memory/memory_service.py` | High-level orchestrator for preferences, extraction, checkpoint resilience, audit logging, and deletion. |
| `app/api/v1/endpoints/memory.py` | Exposes `GET/DELETE /customers/{id}/memory`, `PATCH /memory-preferences`, `POST /conversations/{id}/memory/extract`, and `/complete`. |

---

## Part 4: Realistic Returning Customer Interaction Example

1. **First Conversation** (`customer_id` has granted memory consent):
   - Customer: *"My company is ABC Technologies. We have 50 employees and use Excel for managing customers."*
   - Conversation ends (`POST /api/v1/conversations/{conv1_id}/complete`).
   - Extractor stores `company_name="ABC Technologies"`, `company_size=50`, `current_crm="Excel"`.
2. **Second Conversation** (`conversation_id=null`, same `customer_id`):
   - `MemoryRetriever` injects `CUSTOMER CONTEXT: Company: ABC Technologies. Company size: 50 employees. Current CRM: Excel.`
   - AI responds: *"Welcome back! I remember that your company, ABC Technologies, has around 50 employees and currently uses Excel for customer management. Are you still exploring CRM solutions?"*
3. **Correction**:
   - Customer: *"We now have 65 employees."*
   - Checkpoint extraction supersedes `company_size=50` (`status='superseded'`, linked via `superseded_by_id`) and inserts `company_size=65` (`status='active'`).
