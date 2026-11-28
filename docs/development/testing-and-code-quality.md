# Testing and Code Quality

| Field | Value |
| --- | --- |
| Document | Testing, coverage, linting and pre-commit workflow |
| Scope | `apps/api` and repository-level hooks |
| Stage | C1.6 |
| Status | Active |

---

## 1. Testing philosophy

- **Behaviour over internals.** Assert what a caller observes — HTTP responses, JSON payloads, public return values — not private helpers.
- **Deterministic by default.** Tests must not read a developer's `.env`, depend on ambient environment variables, call external services, or share mutable state between cases.
- **Two layers, different jobs.** Unit tests pin down pure logic quickly; integration tests prove the FastAPI application is wired correctly.
- **Coverage is a smoke alarm, not a certificate.** A high percentage says code executed; it does not say the assertions were meaningful. A test that calls an endpoint without checking the response raises coverage and tests nothing.

---

## 2. Layout

```
apps/api/tests/
├── conftest.py                     # shared fixtures (autouse isolation)
├── test_main.py                    # Swagger, ReDoc, OpenAPI metadata, lifespan
├── unit/
│   ├── test_config.py              # Settings defaults, overrides, validation
│   ├── test_db_session.py          # engine/session config, dependency rollback
│   ├── test_error_schema.py        # Error envelope model contract
│   ├── test_logging.py             # JSON fields, levels, redaction, idempotence
│   ├── test_redis.py               # Redis client factory, probe and shutdown
│   ├── test_request_context.py     # ID generation, validation, ContextVar isolation
│   └── test_tenant.py              # tenant ID validation and transaction guards
└── integration/
    ├── conftest.py                 # real PostgreSQL/Redis fixtures and tenant seeding
    ├── test_cors.py                # allowed/denied origins and preflight
    ├── test_database.py            # schema, constraints, JSONB, pgvector, Alembic head
    ├── test_exceptions.py          # 403/404/422/500 envelopes and leakage checks
    ├── test_health.py              # routing, versioning, health endpoints
    ├── test_redis_connectivity.py  # Redis and database readiness probes
    ├── test_repositories.py        # repositories and service transaction boundaries
    ├── test_request_id.py          # header propagation, concurrency
    └── test_rls.py                 # tenant isolation with the restricted runtime role
```

Naming: files `test_*.py`, functions `test_*`, one behaviour per test. pytest is configured with `testpaths = ["tests"]` and `pythonpath = ["."]`, so `app` imports resolve without installation.

---

## 3. Shared fixtures

`conftest.py` provides:

| Fixture | Scope | Purpose |
| --- | --- | --- |
| `isolate_environment` | autouse, function | Deletes `APP_*` env vars, disables `.env` loading via `Settings.model_config`, clears the `get_settings` cache before and after each test |
| `application` | function | The configured FastAPI app |
| `client` | function | `TestClient` bound to the app |
| `api_prefix` | function | Prefix from settings (`/api/v1`) so tests never hardcode it |
| `build_settings` | function | Factory: sets env vars then constructs `Settings` |
| `json_log_capture` | function | Attaches a `JsonFormatter` handler to root, yields the `StringIO`, restores level and removes the handler afterwards |

`tests/integration/conftest.py` adds fixtures that require real services:

| Fixture | Purpose |
| --- | --- |
| `app_engine` | Engine bound to `DATABASE_URL` (restricted runtime role) |
| `admin_engine` | Engine bound to `MIGRATION_DATABASE_URL` (schema owner) |
| `app_session_factory` | Async session factory for runtime-role tests |
| `tenants` | Seeds two isolated tenants and their settings, then deletes them |

The autouse isolation is what makes the suite portable: a developer with a populated `apps/api/.env` or an exported `APP_ENV` gets the same results as CI.

Tests that exercise failures build their own app (`broken_app` / `broken_client` in `test_exceptions.py`) instead of registering deliberately crashing routes on the real application.

---

## 4. Unit tests

| Area | What is asserted |
| --- | --- |
| Settings | Defaults, env overrides, all four environments, invalid env and log level rejection, prefix pattern, case-insensitive names, unrelated vars ignored, cached accessor identity |
| Request context | UUID generation, accepted/rejected ID patterns, set/reset, nested tokens, isolation across concurrent asyncio tasks |
| Logging | Valid single-line JSON, required fields, request ID inclusion, exception field, level applied, noisy HTTP loggers pinned to WARNING, no duplicate handlers |
| Error schema | Envelope shape, `details` defaulting to `[]`, detail field set, required `request_id` |

---

## 5. Integration tests

| Area | What is asserted |
| --- | --- |
| Routing | `/`, `/api/v1/health/live`, `/api/v1/health/ready`, unversioned and `/api/v2` paths 404 |
| Health | Status codes and exact payloads; readiness returns 503 when a dependency check fails |
| Database | pgvector extension, Alembic head, JSONB round-trip, constraints, runtime privilege on `alembic_version` |
| RLS | Tenant A/B isolation, write rejection, missing-context zero rows, transaction-local clearing, runtime role cannot bypass RLS |
| Repositories | Organization and setting CRUD, upsert, service transaction boundaries |
| Redis | `PING`, readiness probe, client shutdown |
| Request IDs | Generated UUID, supplied ID echoed, malformed ID replaced, header matches error body, 10 concurrent requests keep distinct IDs |
| Errors | 403 preserves detail; 404 → `RESOURCE_NOT_FOUND`; 422 → `VALIDATION_ERROR` with field names and no submitted values; 500 → generic message with no traceback, path, or exception text; consistent request ID across header and body |
| Documentation | `/docs`, `/redoc`, and OpenAPI title/version matching settings |

Integration tests are marked `integration` and require real PostgreSQL and Redis. They fail rather than skip when configuration is missing:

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

Do not substitute SQLite for these tests: it has no PostgreSQL RLS, `JSONB`, `set_config`, roles or `pgvector`. See `docs/development/database-and-migrations.md`.

---

## 6. Coverage

```bash
uv run pytest --cov=app --cov-report=term-missing
uv run pytest --cov=app --cov-report=html
```

Current result: **99% statements** (481 statements, 3 missed). A `fail_under = 95` floor is configured in `[tool.coverage.report]`, so a regression that drops below 95% fails the coverage run.

Deliberately uncovered, and why:

| Location | Why it is uncovered |
| --- | --- |
| `app/core/exceptions.py` fallback branches (87, 132) | Defensive paths for requests that bypass middleware or carry no request ID |
| `app/core/logging.py` level fallback (71) | Defensive branch; settings already guarantee a valid level |

**Coverage versus quality.** These numbers measure execution, not correctness. The suite's value is in its assertions: payload equality, absence of leaked values, concurrency isolation, and handler behaviour. Chasing 100% by testing defensive branches in isolation would add little. Critical areas that deserve more testing as they appear: booking idempotency, tenant isolation, and any financial or compliance calculation.

---

## 7. Ruff

Configuration lives in `apps/api/pyproject.toml`:

```toml
[tool.ruff]
line-length = 100
target-version = "py312"
src = ["app", "tests"]

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I", "B", "UP", "SIM", "C4"]

[tool.ruff.lint.isort]
known-first-party = ["app"]
```

| Rule group | Catches |
| --- | --- |
| `E4`, `E7`, `E9` | Import and statement-level errors (excluding `E501`, left to the formatter) |
| `F` | Unused imports and variables, undefined names |
| `I` | Import ordering |
| `B` | Likely bugs (mutable defaults, blind except, etc.) |
| `UP` | Outdated syntax for Python 3.12 |
| `SIM` | Simplifiable code |
| `C4` | Comprehension issues |

Commands:

```bash
uv run ruff check .
uv run ruff check . --fix
uv run ruff format --check .
uv run ruff format .
```

Formatting was applied once in this module across six files; every change was line joining/wrapping with no semantic effect, verified by re-running the suite.

---

## 8. Pre-commit

Root-level `.pre-commit-config.yaml`:

| Hook | Version | Scope |
| --- | --- | --- |
| `trailing-whitespace` | pre-commit-hooks v5.0.0 | Repo-wide, Markdown line breaks preserved, `docs/product/` and `README.md` excluded |
| `end-of-file-fixer` | v5.0.0 | Same exclusions |
| `check-yaml` | v5.0.0 | All YAML |
| `check-merge-conflict` | v5.0.0 | All files |
| `check-added-large-files` | v5.0.0 | 1 MB limit |
| `ruff --fix` | ruff-pre-commit v0.17.6 | `apps/api/**/*.py` |
| `ruff-format` | v0.17.6 | `apps/api/**/*.py` |

Setup and use:

```bash
uv run --project apps/api pre-commit install        # once per clone
uv run --project apps/api pre-commit run --all-files
uv run --project apps/api pre-commit run            # staged files only
uv run --project apps/api pre-commit autoupdate     # bump pinned versions
```

**Updating versions:** run `pre-commit autoupdate`, then keep the ruff hook `rev` aligned with the `ruff` version in `apps/api/pyproject.toml`. Mismatched versions produce different lint results locally versus in hooks.

**Monorepo note:** hooks are scoped with `files: ^apps/api/.*\.py$`, so future services are not linted by a configuration they do not own. Ruff still discovers `apps/api/pyproject.toml` because pre-commit passes absolute file paths.

**Caveat:** `run --all-files` operates on git-tracked files. To check files you have created but not yet staged, pass them explicitly:

```bash
uv run --project apps/api pre-commit run --files $(git ls-files -co --exclude-standard apps/api)
```

---

## 9. Common commands

Run from the repository root; `--project apps/api` selects the service without changing directory.

| Task | Command |
| --- | --- |
| Install dependencies | `uv sync --project apps/api` |
| Run all tests (requires PostgreSQL/Redis) | `uv run --project apps/api pytest` |
| Run unit/HTTP tests only | `uv run --project apps/api pytest -m "not integration"` |
| Run integration tests | `uv run --project apps/api pytest -m integration` (export DB/Redis URLs) |
| Run one test file | `uv run --project apps/api pytest tests/unit/test_config.py` |
| Run tests matching a keyword | `uv run --project apps/api pytest -k request_id` |
| Stop at first failure | `uv run --project apps/api pytest -x` |
| Coverage summary | `uv run --project apps/api pytest --cov=app --cov-report=term-missing` |
| HTML coverage report | `uv run --project apps/api pytest --cov=app --cov-report=html` |
| Lint | `uv run --project apps/api ruff check .` |
| Lint and fix | `uv run --project apps/api ruff check . --fix` |
| Check formatting | `uv run --project apps/api ruff format --check .` |
| Format | `uv run --project apps/api ruff format .` |
| Pre-commit (all files) | `uv run --project apps/api pre-commit run --all-files` |
| Start the API | `uv run --project apps/api fastapi dev app/main.py --host 127.0.0.1 --port 8000` |

Equivalent from inside `apps/api`: drop `--project apps/api`.

---

## 10. Adding a test

1. Decide whether the behaviour is pure logic (`tests/unit/`) or requires the HTTP stack (`tests/integration/`).
2. Name the file and function after the behaviour, e.g. `test_supplied_request_id_is_rejected_when_too_long`.
3. Use the shared `client`, `api_prefix`, `build_settings`, or `json_log_capture` fixtures rather than constructing duplicates.
4. Assert the observable contract, including the negative case (what must *not* appear).
5. Run `uv run --project apps/api pytest tests/unit/test_your_file.py -v`.
6. Before committing: `uv run --project apps/api ruff check . && uv run --project apps/api pytest --cov=app`.

---

## 11. Debugging

```bash
uv run --project apps/api pytest -x -vv --last-failed      # rerun the last failure
uv run --project apps/api pytest --pdb                     # drop into the debugger on failure
uv run --project apps/api pytest --setup-show              # show fixture setup/teardown
uv run --project apps/api pytest -k "logging and not httpx"
```

If a test passes alone but fails in the suite, suspect leaked global state — a logger level, a handlers list, or a cached settings object. The autouse isolation fixture covers the last two; custom fixtures that mutate global logging must restore it in `finally`.

---

## 12. Known limitations

- No CI pipeline is configured yet; these checks run locally and through the git hook.
- Tests run sequentially; there is no `pytest-xdist` parallelisation.
- Coverage is statement-only (no branch coverage), which understates uncovered paths.
- No mutation testing; assertion quality is reviewed manually.
- The Windows checkout warns that Git will normalise LF to CRLF on checkout (`core.autocrlf`); `.editorconfig` requests LF, but the repository's Git setting governs the worktree.
- `pre-commit run --all-files` ignores untracked files; use `--files` for new work before staging.
- Hook environments download on first run; air-gapped machines need a pre-populated `~/.cache/pre-commit`.
