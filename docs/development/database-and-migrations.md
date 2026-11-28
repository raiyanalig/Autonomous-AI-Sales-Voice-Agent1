# Database, Migrations and Tenant Isolation

| Field | Value |
| --- | --- |
| Document | PostgreSQL, pgvector, Alembic, database roles, RLS and Redis |
| Scope | `apps/api`, `infra/docker` |
| Stage | Phase 3 |
| Status | Active |

---

## 1. What this phase provides

| Area | Status |
| --- | --- |
| PostgreSQL 16 with pgvector | Implemented (`pgvector/pgvector:pg16`) |
| Async SQLAlchemy 2.x engine and sessions | Implemented |
| `asyncpg` driver | Implemented |
| Alembic async migrations | Implemented; database at head |
| `organizations` and `organization_settings` models | Implemented |
| Repository and service layers | Implemented |
| Separate migration and runtime database roles | Implemented and tested |
| PostgreSQL row-level security (RLS) | Implemented and tested with the restricted role |
| Transaction-scoped tenant context | Implemented and tested |
| Async Redis client and readiness probe | Implemented and tested |
| Database and Redis readiness checks | Implemented |
| Integration tests against real PostgreSQL and Redis | Implemented |

Not part of this phase: authentication, membership/RBAC tables, CRM entities,
embedding/vector columns, Celery workers, object storage and the voice stack.

---

## 2. Components

| Path | Responsibility |
| --- | --- |
| `apps/api/app/core/config.py` | Validates `DATABASE_URL`, `MIGRATION_DATABASE_URL`, `DATABASE_RUNTIME_ROLE` and `REDIS_URL` |
| `apps/api/app/db/base.py` | Declarative base and constraint naming convention |
| `apps/api/app/db/session.py` | Async engine, session factory, request dependency, readiness probe |
| `apps/api/app/db/tenant.py` | Validates a tenant ID and sets transaction-local context |
| `apps/api/app/db/models/` | `Organization`, `OrganizationSetting`, shared timestamp mixin |
| `apps/api/app/repositories/` | Statement building and flushing; no commits |
| `apps/api/app/services/` | Use cases and transaction boundaries; sets tenant context |
| `apps/api/app/core/redis.py` | Async Redis client, PING probe, shutdown |
| `apps/api/app/api/v1/routes/health.py` | Liveness and readiness endpoints |
| `apps/api/migrations/` | Alembic environment and versioned migrations |
| `infra/docker/docker-compose.yml` | PostgreSQL, Redis, API and web services |
| `infra/docker/postgres/init/01-runtime-role.sh` | Creates the restricted runtime role on first initialization |

---

## 3. Local stack

Copy the Compose environment template once, then start the stack:

```bash
cp infra/docker/.env.example infra/docker/.env
docker compose -f infra/docker/docker-compose.yml up --build
```

| Service | Default host address |
| --- | --- |
| PostgreSQL (pgvector) | `127.0.0.1:5432` |
| Redis | `127.0.0.1:6379` |
| API | `http://127.0.0.1:8000` |
| API docs | `http://127.0.0.1:8000/docs` |
| Dashboard | `http://127.0.0.1:3000` |

Override host ports with `DB_HOST_PORT`, `REDIS_HOST_PORT`, `API_HOST_PORT` and
`WEB_HOST_PORT` without editing the Compose file. Inside the Compose network,
services use the DNS names `db` and `redis`, never `localhost`.

Apply migrations after the database is healthy:

```bash
docker compose -f infra/docker/docker-compose.yml exec api uv run alembic upgrade head
```

> The runtime-role init script runs **only when the PostgreSQL data volume is
> empty**. If a persistent volume already exists, the script does not run
> again. Create the role manually or recreate the volume deliberately. See
> §11.

---

## 4. Database roles

Two credentials are used on purpose.

| Role | Used by | Attributes | Owns schema objects |
| --- | --- | --- | --- |
| `salespilot_admin` | Alembic (`MIGRATION_DATABASE_URL`) | Local bootstrap role; superuser in the Compose stack | Yes |
| `salespilot_app` | API runtime (`DATABASE_URL`) | `NOSUPERUSER`, `NOBYPASSRLS`, `NOCREATEDB`, `NOCREATEROLE`, `NOINHERIT` | No |

The runtime role receives:

- `CONNECT` on the database.
- `USAGE` on schema `public`, without `CREATE`.
- `SELECT`, `INSERT`, `UPDATE`, `DELETE` on business tables.
- No privileges on `alembic_version` (revoked in `9d4e7a1c2b30`).

The init script also sets `ALTER DEFAULT PRIVILEGES` so tables created later by
the migration role are usable by the runtime role. RLS still decides which rows
are visible.

**Production note.** The local Compose administrator is a superuser for
convenience. A production migration role should still own the schema but should
not be a superuser or carry `BYPASSRLS` outside controlled migrations.

---

## 5. Migrations

Alembic reads the schema-owning URL from `MIGRATION_DATABASE_URL`; the value in
`alembic.ini` is a placeholder and is overridden by `migrations/env.py`.

Common commands, run from `apps/api`:

```bash
uv run alembic current          # applied revision
uv run alembic heads            # available head(s)
uv run alembic upgrade head     # apply pending migrations
uv run alembic downgrade -1     # roll back one revision
uv run alembic revision --autogenerate -m "describe change"
uv run alembic check            # fail if models drift from migrations
```

Export the migration URL first when running outside Compose:

```bash
# Bash
export MIGRATION_DATABASE_URL="postgresql+asyncpg://salespilot_admin:local_admin_change_me@localhost:5432/salespilot"

# PowerShell
$env:MIGRATION_DATABASE_URL="postgresql+asyncpg://salespilot_admin:local_admin_change_me@localhost:5432/salespilot"
```

Current head: **`9d4e7a1c2b30`** (initial foundation plus the runtime-privilege
revocation). `alembic check` reports no new upgrade operations.

Rules:

- Review autogenerated migrations by hand; Alembic does not infer RLS,
  extensions or grants.
- Never edit a migration that has already been applied. Add a new revision.
- Keep the downgrade path working for local development.
- Run `alembic check` in review to catch model/migration drift.

---

## 6. Models

### `organizations`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | `uuid` | Primary key; also the tenant identifier |
| `name` | `varchar(200)` | Required |
| `slug` | `varchar(100)` | Required, unique, immutable by convention |
| `status` | `varchar(20)` | `active` or `suspended`; check constraint |
| `created_at`, `updated_at` | `timestamptz` | Server defaults; `updated_at` maintained by the ORM |

### `organization_settings`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | `uuid` | Primary key |
| `organization_id` | `uuid` | FK to `organizations.id`, `ON DELETE CASCADE` |
| `key` | `varchar(100)` | Unique per organization |
| `value` | `jsonb` | Required |
| `created_at`, `updated_at` | `timestamptz` | Server defaults |

The unique constraint `(organization_id, key)` is the conflict target for the
atomic upsert in `OrganizationSettingRepository`.

---

## 7. Row-level security and tenant context

Both tenant-owned tables have RLS enabled and forced:

```sql
ALTER TABLE organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE organizations FORCE ROW LEVEL SECURITY;
ALTER TABLE organization_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE organization_settings FORCE ROW LEVEL SECURITY;
```

Policies apply to reads and writes:

```sql
CREATE POLICY organizations_tenant_isolation ON organizations
USING (id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
WITH CHECK (id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

CREATE POLICY organization_settings_tenant_isolation ON organization_settings
USING (organization_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
WITH CHECK (organization_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
```

`set_tenant_context()` calls:

```sql
SELECT set_config('app.current_tenant_id', :tenant_id, true);
```

The third argument (`true`) makes the setting **transaction-local**. It
disappears at `COMMIT`/`ROLLBACK`, so a pooled connection cannot leak one
tenant's context into the next request. The helper refuses to run outside an
explicit transaction.

Missing context evaluates to `NULL`, and `column = NULL` matches no rows, so a
query without tenant context returns zero tenant rows rather than all rows.

### Why the runtime role matters

The tests exercise RLS through `DATABASE_URL` (`salespilot_app`), not through
the schema owner. A superuser or a role with `BYPASSRLS` would bypass these
policies, so testing with the runtime role is the only meaningful verification.

### Manual check

```bash
docker compose -f infra/docker/docker-compose.yml exec db \
  psql -U salespilot_app -d salespilot
```

```sql
BEGIN;
SELECT set_config('app.current_tenant_id', '<organization-uuid>', true);
SELECT id, slug FROM organizations;          -- only that tenant
COMMIT;

SELECT count(*) FROM organizations;          -- 0: context was cleared
```

RLS does **not** protect Redis, object storage, logs or analytics exports. Those
surfaces need their own tenant scoping.

---

## 8. Repositories and services

- Repositories build and execute statements and `flush()`; they never commit.
- Services own the transaction boundary (`async with session.begin()`) and set
  the tenant context before repository calls.
- `OrganizationRepository` provides create, get by id/slug, update and list.
- `OrganizationSettingRepository` provides an atomic PostgreSQL upsert, get,
  list and delete.
- `populate_existing=True` is used on reads so a session that already holds an
  object does not return stale data after a tenant-context change.

When routes are added, they should call a service rather than a repository
directly.

---

## 9. Redis

`app/core/redis.py` builds an async client from `REDIS_URL` with:

- `decode_responses=True`.
- 3-second socket and connect timeouts.
- A 30-second health-check interval.
- A lazily created process-wide client.

`check_redis_connection()` returns `False` on any failure and logs a structured
event without exposing the URL. `close_redis_client()` is called during
application shutdown.

Redis is used for readiness now; caching, rate limits and queues arrive in later
phases. PostgreSQL remains the source of truth for business records.

---

## 10. Readiness

| Endpoint | Checks | Failure |
| --- | --- | --- |
| `GET /api/v1/health/live` | Process responds | Never checks dependencies |
| `GET /api/v1/health/ready` | PostgreSQL `SELECT 1`, Redis `PING` | `503` with `status: not_ready` |

Readiness returns only safe status values (`ok` / `unavailable`). It never
returns credentials, connection strings or internal hostnames. Liveness stays
dependency-free so an orchestrator does not restart a healthy process during a
database outage.

---

## 11. Integration tests

Integration tests are marked `integration` and require real PostgreSQL and
Redis. They fail (rather than skip) when configuration is missing.

```bash
# Bash
export DATABASE_URL="postgresql+asyncpg://salespilot_app:local_app_change_me@localhost:5432/salespilot"
export MIGRATION_DATABASE_URL="postgresql+asyncpg://salespilot_admin:local_admin_change_me@localhost:5432/salespilot"
export REDIS_URL="redis://localhost:6379/0"
uv run pytest -m integration

# PowerShell
$env:DATABASE_URL="postgresql+asyncpg://salespilot_app:local_app_change_me@localhost:5432/salespilot"
$env:MIGRATION_DATABASE_URL="postgresql+asyncpg://salespilot_admin:local_admin_change_me@localhost:5432/salespilot"
$env:REDIS_URL="redis://localhost:6379/0"
uv run pytest -m integration
```

| File | Coverage |
| --- | --- |
| `tests/integration/test_database.py` | Connectivity, pgvector, Alembic head, JSONB, constraints, runtime privilege on `alembic_version` |
| `tests/integration/test_rls.py` | Tenant A/B isolation, write rejection, missing context, transaction clearing, role attributes |
| `tests/integration/test_repositories.py` | Repository CRUD, upsert, service transaction boundaries |
| `tests/integration/test_redis_connectivity.py` | Redis `PING` and both readiness probes |

Run the fast suite without external services:

```bash
uv run pytest -m "not integration"
```

Do **not** substitute SQLite for these tests. SQLite has no PostgreSQL RLS,
`JSONB`, `set_config`, roles or `pgvector`.

---

## 12. Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `role "salespilot_app" does not exist` | Persistent volume predates the init script | Create the role manually or recreate the volume deliberately |
| `extension "vector" is not available` | Wrong image | Use `pgvector/pgvector:pg16`; the migration runs `CREATE EXTENSION IF NOT EXISTS vector` |
| `permission denied for table organizations` | Runtime role lacks grants | Apply migrations as the migration role; check default privileges |
| RLS query returns zero rows | Tenant context not set, or set outside a transaction | Call `set_tenant_context()` inside `async with session.begin()` |
| `new row violates row-level security policy` | Writing a row for a different tenant | Set the context to the row's tenant before inserting |
| `alembic` cannot connect | Missing `MIGRATION_DATABASE_URL` | Export it or run inside the API container |
| Port already allocated | Another stack uses the port | Override `DB_HOST_PORT`, `REDIS_HOST_PORT`, `API_HOST_PORT` or `WEB_HOST_PORT` |
| Readiness stays `503` | PostgreSQL or Redis unreachable | Check `docker compose ps` and the API logs |

---

## 13. Security notes

- Never run the application with the migration/superuser role.
- Keep `DATABASE_URL` and `MIGRATION_DATABASE_URL` in a secret manager outside
  local development; never commit real credentials.
- Set tenant context transaction-locally and only after authenticating the user
  and verifying organization membership (arrives in a later phase).
- Test cross-tenant access with the runtime role, not with a privileged role.
- Treat RLS as one layer of defense; repositories and services should still
  scope by tenant.
- Remember that RLS does not cover Redis, object storage, logs or exports.
