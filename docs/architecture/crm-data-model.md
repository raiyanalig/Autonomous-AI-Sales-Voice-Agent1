# CRM Data Model

Phase 5 adds four tenant-owned tables to the existing multi-tenant database:
`companies`, `contacts`, `leads` and `activities`. They use the same
PostgreSQL RLS model as organizations and memberships.

## Entity relationships

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ COMPANIES : owns
    ORGANIZATIONS ||--o{ CONTACTS : owns
    ORGANIZATIONS ||--o{ LEADS : owns
    ORGANIZATIONS ||--o{ ACTIVITIES : owns
    COMPANIES ||--o{ CONTACTS : "employs (optional)"
    COMPANIES ||--o{ LEADS : "account (optional)"
    CONTACTS ||--o{ LEADS : "primary contact"
    LEADS ||--o{ ACTIVITIES : "timeline"
    ORGANIZATION_MEMBERSHIPS ||--o{ LEADS : "assigned to (optional)"
```

Every table has `organization_id`, `id` (UUID), `created_at` and `updated_at`.
The application never accepts an organization id from the client: it comes from
the authenticated membership selected at login.

## Tables

### companies

| Column | Notes |
| --- | --- |
| `name` | Required, 200 chars |
| `website` | Optional, 255 chars (stored as entered; no URL validation) |
| `industry` | Optional, 100 chars |

Indexes: `(organization_id)` and `(organization_id, name)`.

### contacts

| Column | Notes |
| --- | --- |
| `full_name` | Required |
| `email`, `phone`, `job_title` | Optional |
| `company_id` | Optional FK to `companies` (`ON DELETE SET NULL`) |
| `preferred_language` | `english` or `hindi`, default `english` |

Indexes: organization, company, and `(organization_id, email)`. Email is not
unique because the same person can be recorded more than once while data is
being cleaned up; the MVP does not deduplicate contacts.

### leads

| Column | Notes |
| --- | --- |
| `contact_id` | Required FK (`RESTRICT`): a contact in use cannot be deleted |
| `company_id` | Optional FK (`SET NULL`) |
| `title` | Required opportunity name |
| `source` | `website`, `referral`, `outbound`, `event`, `other` |
| `priority` | `low`, `medium`, `high` |
| `stage` | Fixed pipeline stage (below) |
| `assigned_membership_id` | Optional FK to `organization_memberships` (`SET NULL`) |
| `estimated_value` | Optional numeric(12,2), must be >= 0 |
| `archived_at` | `NULL` while active; set when archived |

Indexes: `(organization_id, stage)`, `(organization_id, archived_at)`,
contact, company and assignee. Assignment is validated in the service: the
membership must belong to the same organization and be active.

### activities

| Column | Notes |
| --- | --- |
| `lead_id` | Required FK (`ON DELETE CASCADE`) |
| `activity_type` | `call`, `email`, `meeting`, `note`, `task` |
| `subject` | Required, 200 chars |
| `description` | Optional free text |
| `due_date` | Optional timestamptz (useful for tasks) |

Activities are append-only in this phase: the UI shows the timeline and creates
entries, but does not edit or delete them. Index: `(lead_id, created_at)` plus
organization.

## Default pipeline

There is exactly one pipeline. It is a Python/PostgreSQL enum, not a pipeline
table, because stage customization is out of scope:

`new → contacted → qualified → demo_scheduled → proposal → won / lost`

Any stage can move to any other stage in the MVP; the backend does not enforce a
linear transition graph. A lead can be archived from any stage. Won and lost
leads remain in the list and pipeline board until archived.

## Tenant isolation

All four tables enable and **force** row-level security:

```sql
ALTER TABLE leads ENABLE ROW LEVEL SECURITY;
ALTER TABLE leads FORCE ROW LEVEL SECURITY;
CREATE POLICY leads_tenant_isolation ON leads
USING (organization_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
WITH CHECK (organization_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
```

The runtime role `salespilot_app` is not a superuser, cannot bypass RLS, and
does not own the tables. It receives `SELECT, INSERT, UPDATE, DELETE` on the
four tables only. Requests set the tenant with a transaction-local
`set_config('app.current_tenant_id', :tenant_id, true)` before repository work.

Consequences:

- A cross-tenant `GET /leads/{id}` returns **404**, not 403, because the row is
  invisible.
- Foreign keys cannot bypass RLS. Passing another tenant's contact or company id
  while creating a lead fails service validation with **422**.
- SQLite is never used to claim tenant isolation; integration tests run against
  real PostgreSQL with the runtime role.

## Delete behaviour

| Action | Result |
| --- | --- |
| Delete company | Companies referenced by contacts/leads become `NULL` |
| Delete contact | **409** if any lead references it; otherwise deleted |
| Delete lead | Activities are deleted with it; requires `sales:delete` |
| Archive lead | Set `archived_at`; hidden by default, excluded from metrics |

Hard deletes are limited to Owner, Admin and Manager (`sales:delete`).
Representatives can archive their own assigned leads but cannot delete records.

## Migration

Revision `81fa3e222de6` (`phase5 crm companies contacts leads activities`)
depends on `faa978fb2290`. It creates the tables, indexes, RLS policies and
runtime grants. It was reviewed after autogeneration and validated with:

```bash
alembic upgrade head
alembic downgrade -1
alembic upgrade head
```

on a throwaway database.
