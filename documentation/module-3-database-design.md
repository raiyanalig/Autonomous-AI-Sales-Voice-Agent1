# Module 3: PostgreSQL Database & Data Models — Design Guide

This document explains the relational database architecture, SQLAlchemy 2.x ORM models, Alembic migrations, multi-tenant isolation, and operational patterns implemented in **Module 3** of **SalesPilot AI**.

---

## Part 1: Core Database Concepts (Beginner-Friendly)

### 1. Why PostgreSQL?
PostgreSQL is an enterprise-grade, open-source relational database trusted for strict data integrity, complex indexing, JSONB support, timezone-aware timestamps, and extensibility. Crucially for **SalesPilot AI**, PostgreSQL also supports **`pgvector`**—meaning our future RAG and semantic memory embeddings can live inside the same ACID database alongside our CRM records rather than requiring a separate vector store.

### 2. What Is a Relational Database?
A relational database organizes data into structured **tables** (rows and columns) linked together through keys. Instead of duplicating a customer's name and email inside every conversation, lead, and appointment row, we store the customer once in `customers` and reference their `id` from child tables—eliminating inconsistency and enforcing valid relationships at the database engine level.

### 3. What Is SQLAlchemy?
**SQLAlchemy** (version 2.x in this project) is Python's premier SQL toolkit and ORM. We use synchronous SQLAlchemy sessions with the `psycopg` (v3) driver in Module 3 so database transactions, error handling, and debugging remain straightforward and predictable, while keeping `app/database/` modular enough to introduce async engines later if needed.

### 4. What Is an ORM?
An **ORM (Object-Relational Mapper)** maps Python classes (`Customer`, `Lead`, `Appointment`) to PostgreSQL tables, and Python attributes (`customer.full_name`) to table columns. Instead of assembling error-prone SQL strings by hand, you write typed Python queries (`select(Customer).where(Customer.tenant_id == tenant_id)`), and SQLAlchemy generates parameterized SQL safely—protecting against SQL injection.

### 5. Primary Keys and Foreign Keys
- **Primary Key (`id`)**: A unique identifier for every row in a table. SalesPilot AI uses **UUIDv4** (`UUID(as_uuid=True)`) primary keys instead of auto-incrementing integers so IDs cannot be guessed sequentially (`customers/1`, `customers/2`) across tenants or distributed systems.
- **Foreign Key (`tenant_id`, `customer_id`)**: A column referencing a key in another table. PostgreSQL rejects inserts or updates that point to non-existent parent rows. In SalesPilot AI, child tables use **composite foreign keys** like `(tenant_id, customer_id) -> customers(tenant_id, id)` so the database itself forbids cross-tenant links.

### 6. Database Relationships
Relationships define how tables connect:
- **One-to-Many**: One `Tenant` has many `Users`, `Customers`, `Leads`, `Conversations`, and `KnowledgeDocuments`; one `Conversation` has many `Messages`.
- **One-to-One**: One `Conversation` has at most one `CallSummary` (enforced by `UniqueConstraint("tenant_id", "conversation_id")`).
- **Optional Relationship**: An `Appointment` has an optional `assigned_user_id` (can be unassigned initially), and an `AuditLog` has an optional `user_id` (`NULL` for automated system actions).

### 7. One-to-Many Relationships in SQLAlchemy
Using `relationship()` with `Mapped[List[...]]` on the parent and `Mapped[...]` on the child lets Python navigate `tenant.customers` or `conversation.messages` cleanly, while `back_populates` keeps both sides synchronized in memory.

### 8. Database Indexes
An **index** is a sorted lookup structure (typically a B-tree) that lets PostgreSQL find matching rows without scanning the entire table. Every tenant-owned table indexes `tenant_id`, plus common query paths such as:
- `ix_messages_tenant_conversation_created` `(tenant_id, conversation_id, created_at)` for fast chronological chat/call transcript loading.
- `ix_leads_tenant_status` `(tenant_id, status)` for dashboard pipeline filtering (`HOT`, `WARM`, etc.).
- `ix_appointments_tenant_start_time` `(tenant_id, start_time)` for calendar range queries.

### 9. ACID Properties
PostgreSQL guarantees **ACID** transactions:
- **Atomicity**: All changes in a transaction succeed together or roll back completely (e.g., seeding a customer and their lead).
- **Consistency**: Every constraint (`CHECK score BETWEEN 0 AND 100`, `CHECK end_time > start_time`, foreign keys, `NOT NULL`) holds before and after every transaction.
- **Isolation**: Concurrent requests do not see half-written uncommitted changes.
- **Durability**: Once `db.commit()` succeeds, data survives crashes and restarts.

### 10. Database Transactions
In `app/database/dependencies.py`, `get_db()` opens a session per HTTP request, rolls back (`db.rollback()`) if an unhandled exception occurs so failed writes never leave partial state, and closes (`db.close()`) the session in `finally`.

### 11. Connection Pooling
Opening a fresh TCP + TLS + authentication handshake to PostgreSQL on every API call is slow. SQLAlchemy's engine maintains a **connection pool** (`pool_size=5`, `max_overflow=10`, `pool_timeout=30`, `pool_recycle=1800`, `pool_pre_ping=True`). `get_db()` borrows a live connection from the pool and returns it when `db.close()` runs.

### 12. Alembic Migrations
**Alembic** tracks schema evolution through versioned Python migration scripts under `backend/alembic/versions/` instead of ad-hoc `ALTER TABLE` commands.

Common commands (run from `backend/`):
- **Generate a migration**: `alembic revision --autogenerate -m "describe_change"`
- **Apply all migrations**: `alembic upgrade head`
- **Revert the latest migration**: `alembic downgrade -1` (or `alembic downgrade base` to revert all)
- **Inspect current database revision**: `alembic current`
- **View migration history**: `alembic history --verbose`

### 13. Multi-Tenant Architecture & Current Auth Limitation
SalesPilot AI is a **shared-database, shared-schema multi-tenant** SaaS platform:
- Every tenant-owned business table includes `tenant_id` (`NOT NULL`, indexed, FK to `tenants.id`).
- Composite foreign keys (`(tenant_id, child_fk) -> parent(tenant_id, id)`) guarantee at the PostgreSQL engine level that records cannot link across tenants.
- Email uniqueness is scoped per tenant (`uq_users_tenant_email`, `uq_customers_tenant_email`).
- Service/repository queries always filter by `tenant_id`.

> **Module 3 Security Boundary (Known Limitation):** Authentication and JWT/session middleware are not implemented yet. Therefore, never trust an arbitrary `tenant_id` sent by a frontend request body or query parameter. In Module 3, `/api/v1/demo/customers` uses a fixed server-side development demo tenant (`salespilot-demo`) and blocks execution when `ENVIRONMENT == "production"`.

### 14. Deletion and Retention Decisions
- **Historical & Financial/CRM Records (`RESTRICT`)**: `Tenant`, `User`, `Customer`, `Conversation`, `Message`, `Lead`, `Appointment`, `CallSummary`, and `AuditLog` use `ondelete="RESTRICT"`. You cannot accidentally cascade-delete a customer and wipe out call transcripts, qualification history, or audit logs; inactive tenants or staff use soft deactivation (`is_active = False`).
- **Derived RAG Artifacts (`CASCADE`)**: `KnowledgeDocument -> DocumentChunk` uses `ondelete="CASCADE"` (`cascade="all, delete-orphan"`), because text chunks are derived index artifacts that have no independent business meaning once their source document is intentionally removed.

---

## Part 2: Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    TENANTS ||--o{ USERS : employs
    TENANTS ||--o{ CUSTOMERS : owns
    TENANTS ||--o{ CONVERSATIONS : scopes
    TENANTS ||--o{ MESSAGES : scopes
    TENANTS ||--o{ LEADS : scopes
    TENANTS ||--o{ APPOINTMENTS : scopes
    TENANTS ||--o{ CALL_SUMMARIES : scopes
    TENANTS ||--o{ KNOWLEDGE_DOCUMENTS : owns
    TENANTS ||--o{ DOCUMENT_CHUNKS : scopes
    TENANTS ||--o{ AUDIT_LOGS : records

    CUSTOMERS ||--o{ CONVERSATIONS : participates_in
    CONVERSATIONS ||--o{ MESSAGES : contains
    CONVERSATIONS ||--o| CALL_SUMMARIES : summarized_by
    CUSTOMERS ||--o{ LEADS : qualified_as
    CUSTOMERS ||--o{ APPOINTMENTS : books
    USERS ||--o{ APPOINTMENTS : assigned_to
    USERS ||--o{ AUDIT_LOGS : performs
    KNOWLEDGE_DOCUMENTS ||--o{ DOCUMENT_CHUNKS : split_into
```

---

## Part 3: Table-by-Table Reference

| Table | Purpose | Key Columns & Rules |
|---|---|---|
| `tenants` | Registered SaaS businesses on SalesPilot AI | `id` (UUID PK), `name`, `slug` (unique), `subscription_status`, `is_active`, UTC `created_at`/`updated_at` |
| `users` | Organization staff and admins | `tenant_id` FK, `full_name`, `email` (unique per tenant), `password_hash` (never plaintext), `role` (`OWNER`/`ADMIN`/`SALES_AGENT`/`VIEWER`), `is_active` |
| `customers` | External prospects & client contacts | `tenant_id` FK, `full_name`, `phone_number`, `email` (unique per tenant when non-null), `company_name`, `company_size`, `source` |
| `conversations` | Web/voice/telephone interaction sessions | `(tenant_id, customer_id)` composite FK, `channel` (`WEB`/`VOICE`/`TELEPHONE`), `status` (`ACTIVE`/`COMPLETED`/`FAILED`), `started_at`, `ended_at` |
| `messages` | Ordered conversation turns | `(tenant_id, conversation_id)` composite FK, `role` (`USER`/`ASSISTANT`/`SYSTEM`/`TOOL`), `content`, composite index `(tenant_id, conversation_id, created_at)` |
| `leads` | BANT qualification scores & sales stages | `(tenant_id, customer_id)` composite FK, `status` (`HOT`/`WARM`/`COLD`/`CONVERTED`/`LOST`), `score` (`0 <= score <= 100`), `budget`, `purchase_timeline`, `purchase_intent`, `qualification_reason` |
| `appointments` | UTC-scheduled sales meetings | `(tenant_id, customer_id)` + nullable `(tenant_id, assigned_user_id)` composite FKs, `title`, `description`, `start_time`, `end_time` (`end_time > start_time`), `status` |
| `call_summaries` | Post-call AI summary & next step (1:1 with conversation) | Unique `(tenant_id, conversation_id)` composite FK, `summary`, `sentiment`, `key_requirements` (`JSONB`), `recommended_action` |
| `knowledge_documents` | Uploaded RAG source documents | `tenant_id` FK, `filename`, `file_type`, `file_size >= 0`, `processing_status` (`PENDING`/`PROCESSING`/`COMPLETED`/`FAILED`) |
| `document_chunks` | Text chunks reserved for future `pgvector` embeddings | `(tenant_id, document_id)` composite FK (`CASCADE`), `chunk_index >= 0`, `content`, `metadata` (`JSONB`). *Future RAG module adds `embedding` vector column.* |
| `audit_logs` | Non-sensitive operational audit trail | `tenant_id` FK, nullable `(tenant_id, user_id)` composite FK (allows `NULL` for system actions), `action`, `entity_type`, `entity_id`, `details` (`JSONB`, no secrets/PII) |

---

## Part 4: Example SQL Queries for SalesPilot AI

1. **List all hot leads with customer details for a specific tenant:**
```sql
SELECT c.full_name, c.company_name, l.score, l.budget, l.purchase_timeline
FROM leads l
JOIN customers c
  ON c.tenant_id = l.tenant_id AND c.id = l.customer_id
WHERE l.tenant_id = :tenant_id
  AND l.status = 'HOT'
ORDER BY l.score DESC, l.created_at DESC;
```

2. **Retrieve chronological transcript messages for a conversation:**
```sql
SELECT m.role, m.content, m.created_at
FROM messages m
WHERE m.tenant_id = :tenant_id
  AND m.conversation_id = :conversation_id
ORDER BY m.created_at ASC;
```

3. **Fetch upcoming scheduled appointments with assigned sales rep and customer:**
```sql
SELECT a.title, a.start_time, a.end_time, c.full_name AS customer_name, u.full_name AS rep_name
FROM appointments a
JOIN customers c
  ON c.tenant_id = a.tenant_id AND c.id = a.customer_id
LEFT JOIN users u
  ON u.tenant_id = a.tenant_id AND u.id = a.assigned_user_id
WHERE a.tenant_id = :tenant_id
  AND a.status = 'SCHEDULED'
  AND a.start_time >= NOW()
ORDER BY a.start_time ASC;
```

4. **Count conversations by channel and status for tenant analytics:**
```sql
SELECT channel, status, COUNT(*) AS total_sessions
FROM conversations
WHERE tenant_id = :tenant_id
GROUP BY channel, status
ORDER BY channel, status;
```

5. **Inspect recent audit events for a tenant (excluding sensitive data):**
```sql
SELECT a.created_at, a.action, a.entity_type, a.entity_id, u.email AS actor_email
FROM audit_logs a
LEFT JOIN users u
  ON u.tenant_id = a.tenant_id AND u.id = a.user_id
WHERE a.tenant_id = :tenant_id
ORDER BY a.created_at DESC
LIMIT 50;
```
