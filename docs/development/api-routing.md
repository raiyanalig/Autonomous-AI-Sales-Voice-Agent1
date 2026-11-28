# API Routing and Versioning

| Field | Value |
| --- | --- |
| Document | API routing, versioning and health checks |
| Scope | `apps/api` HTTP surface |
| Stage | C1.4 |
| Status | Active |

---

## 1. Directory structure

```
apps/api/app/
├── main.py                      # application factory and router registration
├── core/
│   └── config.py                # settings, including api_v1_prefix
└── api/
    ├── __init__.py
    └── v1/
        ├── __init__.py
        ├── router.py            # central v1 router; wires feature modules
        └── routes/
            ├── __init__.py
            └── health.py        # liveness and readiness endpoints
```

---

## 2. Router responsibilities

| Layer | Responsibility | Must not |
| --- | --- | --- |
| `app/main.py` | Create the FastAPI application, apply metadata, mount version routers under the configured prefix, keep the unversioned root endpoint | Define feature endpoints or business logic |
| `app/api/v1/router.py` | Own the v1 surface: import route modules and register them with tags | Implement endpoint behaviour |
| `app/api/v1/routes/*.py` | Define endpoints, their paths, response models and tags | Know about the application object or other versions |

Wiring is one line in `main.py`:

```python
app.include_router(api_router, prefix=settings.api_v1_prefix)
```

Adding a feature module is a two-line change in `app/api/v1/router.py`:

```python
from app.api.v1.routes import health, leads

api_router.include_router(health.router, tags=["health"])
api_router.include_router(leads.router, tags=["leads"])
```

This keeps every endpoint's dependencies and imports out of the entry point, so `main.py` stays stable as the surface grows, and a route module can be tested in isolation.

---

## 3. Versioning convention

**What versioning means.** The URL carries the contract version: `/api/v1/...`. A client written against v1 keeps working when v2 is introduced, because v2 lives at a different prefix instead of changing v1's behaviour.

**Why `/api/v1`.** It separates the public contract from the unversioned operational surface (the root endpoint and `/docs`). The prefix is not hardcoded: it comes from `API_V1_PREFIX` in `app/core/config.py`, so the same code can be mounted differently per environment if that is ever required.

**How v2 would be introduced.**

1. Create `app/api/v2/` with its own `router.py` and `routes/`.
2. Register it in `main.py` under its own prefix (`/api/v2`).
3. Leave `app/api/v1/` untouched except for security fixes.

Both versions run side by side in the same process; neither imports the other. Shared behaviour moves to a neutral package rather than being imported across versions.

**Why implementations stay out of the entry point.** A versioned module can be deleted, or moved to maintenance, without touching application startup. It also prevents accidental coupling where a v1 endpoint imports v2 code.

**How this protects clients.** Frontend and external integrations depend on stable paths and response shapes. Breaking changes ship as a new version; existing clients keep their contract and migrate deliberately.

---

## 4. Health endpoints

Base path: `/api/v1/health`.

| Endpoint | Purpose | Status codes |
| --- | --- | --- |
| `GET /api/v1/health/live` | Is the process running and able to respond? | 200 |
| `GET /api/v1/health/ready` | Is the application ready to serve normal requests? | 200 |

### 4.1 Liveness

```http
GET /api/v1/health/live
```

```json
{
  "status": "ok",
  "service": "salespilot-api"
}
```

Performs no dependency checks. It answers a single question: is this process alive? Orchestrators use it to decide whether to restart a container, so it must not fail because of a downstream outage.

### 4.2 Readiness

```http
GET /api/v1/health/ready
```

```json
{
  "status": "ready",
  "service": "salespilot-api",
  "checks": {
    "database": "ok",
    "redis": "ok"
  }
}
```

### 4.3 Liveness vs readiness

| | Liveness | Readiness |
| --- | --- | --- |
| Question | Is the process alive? | Can it serve normal traffic? |
| Failure meaning | Restart the process | Remove it from rotation, do not restart |
| Depends on external services | No | Yes — PostgreSQL (`SELECT 1`) and Redis (`PING`) |
| Current scope | Process responds | Dependencies reachable; returns 503 when either is unavailable |

### 4.4 Readiness scope

Readiness checks PostgreSQL with a lightweight `SELECT 1` and Redis with `PING`. The endpoint returns **200** only when both are reachable and **503 Service Unavailable** otherwise:

```json
{
  "status": "not_ready",
  "service": "salespilot-api",
  "checks": {
    "database": "ok",
    "redis": "unavailable"
  }
}
```

Failure details are logged as structured events and never returned. Readiness must never return secret values, credentials, connection strings, or internal hostnames. Report a status per dependency, not its configuration.

Liveness remains dependency-free: a database outage must not cause an orchestrator to restart a healthy process.

---

## 5. Example requests

**PowerShell**

```powershell
Invoke-RestMethod http://127.0.0.1:8000/
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/live
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/ready
```

**Bash**

```bash
curl -s http://127.0.0.1:8000/
curl -s http://127.0.0.1:8000/api/v1/health/live
curl -s http://127.0.0.1:8000/api/v1/health/ready
curl -s http://127.0.0.1:8000/openapi.json
```

The unversioned root endpoint is preserved for service identification:

```json
{
  "application": "SalesPilot AI",
  "service": "API",
  "status": "running",
  "version": "0.1.0"
}
```

---

## 6. Tags and documentation

Route tags are assigned centrally in `router.py`, so the Swagger UI groups endpoints by domain (`health`, and later `leads`, `calls`, `knowledge`). Tags are part of the public documentation contract; renaming one is a documentation change, not an internal refactor.

---

## 7. Testing

`tests/integration/test_health.py` verifies, using FastAPI's `TestClient`:

- the root endpoint still behaves as before
- both health endpoints return 200 with the expected payloads
- readiness returns 503 when a dependency check fails (checks are monkeypatched; real connectivity is covered by the integration suite)
- the versioned prefix is applied from configuration
- OpenAPI includes the expected paths and tags
- unregistered paths — including unversioned health paths and `/api/v2/...` — return 404

Run:

```bash
uv run pytest -m "not integration" -v   # no external services
uv run pytest -m integration -v         # real PostgreSQL and Redis
```

See `docs/development/database-and-migrations.md` for the integration-test environment variables.

Note for this FastAPI version: included routers appear in `app.routes` as a single wrapper object, so tests assert observable behaviour (HTTP responses and `openapi.json`) rather than internal route objects.

---

## 8. Adding the next endpoint module

1. Create `app/api/v1/routes/<domain>.py` with `router = APIRouter(prefix="/<domain>")`.
2. Define request/response models beside the endpoints.
3. Register it in `app/api/v1/router.py` with a tag.
4. Add tests under `tests/`.
5. Document the paths in this file.
