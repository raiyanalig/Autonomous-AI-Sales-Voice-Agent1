# Module 2: FastAPI Backend Foundation — Complete Guide

This guide explains the backend architecture built in **Module 2** for **SalesPilot AI**, along with beginner-friendly explanations of every core backend concept so you can understand, demonstrate, and explain the design clearly in technical interviews.

---

## Part 1: Core Backend Concepts (Beginner-Friendly)

### 1. What FastAPI Is
**FastAPI** is a modern Python web framework used to build backend APIs. It sits on top of **Starlette** (for high-speed async HTTP routing and middleware) and **Pydantic** (for automatic data validation). Its biggest advantages are:
- Standard Python type hints drive automatic request parsing, validation, and interactive documentation.
- Native `async`/`await` support makes it well-suited for I/O-heavy workloads like database queries, external LLM calls, and voice APIs.

### 2. What an API Is
An **API (Application Programming Interface)** is a contract between two pieces of software. Just like a restaurant menu defines what dishes you can order and what you will receive back without needing to enter the kitchen, an API defines the URLs, input formats, and output formats that our React frontend uses to talk to our Python backend.

### 3. REST API Architecture
**REST (Representational State Transfer)** is an architectural style for building web APIs over HTTP:
- Everything is modeled around resources (e.g., `/api/v1/health`, `/api/v1/demo/validate`, and in future modules `/api/v1/leads`).
- Each HTTP request is **stateless**—it carries everything the server needs to process it.
- Clients and servers remain decoupled: React does not care how Python stores or computes data, only that the HTTP/JSON contract holds.

### 4. HTTP Methods
HTTP methods describe the **action** a client wants to perform:
- `GET`: Read data safely without modifying server state (e.g., `GET /api/v1/health`).
- `POST`: Submit data to create a resource or trigger an operation (e.g., `POST /api/v1/demo/validate`).
- `PUT` / `PATCH`: Replace (`PUT`) or partially update (`PATCH`) an existing resource.
- `DELETE`: Remove a resource.
- `OPTIONS`: Browser preflight check asking the server whether a cross-origin request is allowed (CORS).

### 5. HTTP Status Codes
Status codes tell the client what happened at a glance:
- `200 OK`: Request succeeded.
- `201 Created`: New resource created successfully (used in future CRM `POST` endpoints).
- `400 Bad Request`: Malformed request syntax.
- `404 Not Found`: The requested route or resource does not exist.
- `422 Unprocessable Content`: Valid JSON syntax, but field validation failed (e.g., invalid email or age below 18).
- `500 Internal Server Error`: Unexpected bug or unhandled failure on the server.

### 6. JSON
**JSON (JavaScript Object Notation)** is a lightweight, human-readable text format for structured data using key-value pairs, arrays, numbers, booleans, and strings:

```json
{
  "status": "healthy",
  "application": "SalesPilot AI"
}
```

Both Python (`dict` / Pydantic) and JavaScript/React (`JSON.parse` / `response.json()`) work natively with JSON.

### 7. Pydantic
**Pydantic** validates and converts data using Python type annotations. When a request arrives at FastAPI:
1. Pydantic checks field types (`str`, `int`, `EmailStr`).
2. It enforces constraints (`min_length=2`, `ge=18`, `le=120`) and custom validators (`normalize_name`).
3. If validation fails, FastAPI automatically raises `RequestValidationError` (`422`) before your route code even runs.
4. `pydantic-settings` uses the same mechanism to validate `.env` configuration at startup (`Settings`).

### 8. Middleware
**Middleware** is code that wraps every HTTP request before it reaches your route handler and again before the response leaves the server. In SalesPilot AI:
- `RequestIDMiddleware` assigns/validates an `X-Request-ID`, binds it to the logging context, measures request duration, logs method/path/status/time, and adds `X-Request-ID` to the response headers.
- `CORSMiddleware` handles cross-origin browser permissions.

### 9. CORS (Cross-Origin Resource Sharing)
Browsers enforce the **Same-Origin Policy**: JavaScript loaded from `http://localhost:5173` (Vite) cannot read responses from `http://localhost:8000` (FastAPI) unless the backend explicitly permits it via `Access-Control-Allow-Origin` headers.
- Our `Settings` loads `CORS_ORIGINS` from environment variables.
- In `production`, `Settings.validate_production_safety` forbids combining wildcard `"*"` with `CORS_ALLOW_CREDENTIALS=True`, protecting authenticated users from untrusted origins.

### 10. Exception Handling
Without centralized exception handling, different errors return inconsistent HTML or leak internal Python stack traces. In `app/core/exceptions.py`, `register_exception_handlers()` catches:
- `StarletteHTTPException` (404/405/custom HTTP errors)
- `RequestValidationError` (422 Pydantic validation failures)
- `Exception` (500 unexpected server errors)

Every error returns our consistent `ErrorResponse` JSON with `request_id`. When `ENVIRONMENT == "production"` and `DEBUG == False`, internal exception types and stack traces are never sent to clients.

### 11. Async vs. Synchronous Functions
- **Synchronous (`def`)**: Executes step by step and blocks the worker thread while waiting on I/O. FastAPI runs `def` routes in a threadpool.
- **Asynchronous (`async def`)**: Pauses at `await` during I/O (network calls, database queries, LLM APIs), allowing the event loop to serve thousands of concurrent requests efficiently.
- In `backend/app/`, route handlers (`health_check`, `readiness_check`, `validate_demo_payload`) and ASGI middleware (`RequestIDMiddleware.__call__`) use `async def` so the foundation is ready for async PostgreSQL drivers and async AI SDKs in later modules.

### 12. API Versioning
Prefixing routes with `/api/v1` (`API_V1_PREFIX`) allows future breaking changes to be introduced under `/api/v2` without breaking existing frontend clients or mobile integrations still calling `/api/v1`.

### 13. Request Lifecycle
Every HTTP request travels through the backend in this order:
1. **ASGI Server (Uvicorn)** receives raw TCP/HTTP bytes and creates an ASGI `scope`.
2. **`RequestIDMiddleware`** generates or validates `X-Request-ID`, stores it in `request.state` and `contextvars`, and starts a timer.
3. **`CORSMiddleware`** checks the `Origin` header (and short-circuits `OPTIONS` preflight requests if applicable).
4. **FastAPI Router** matches `/api/v1/...` to the endpoint function.
5. **Pydantic** parses and validates request JSON against the input schema (or raises `422`).
6. **Endpoint & Service Layer** executes business logic (`health_service.py`, etc.).
7. **Response Serialization** validates the return object against `response_model` and serializes JSON.
8. **Middleware Exit** injects `X-Request-ID` into response headers, logs `method`, `path`, `status`, and `duration_ms`, and resets `contextvars`.

### 14. Swagger Documentation
FastAPI automatically builds an OpenAPI 3 specification from your routers, docstrings, status codes, and Pydantic models:
- `/docs`: Interactive **Swagger UI** where you can inspect schemas and click **Try it out**.
- `/redoc`: Clean **ReDoc** API reference page.
- `/openapi.json`: Machine-readable OpenAPI schema used by client generators and API gateways.

### 15. Pytest
**Pytest** is Python's standard testing framework. Combined with FastAPI's `TestClient`, it lets us send simulated HTTP requests (`GET`, `POST`, `OPTIONS`) directly to the FastAPI app in memory—fast, deterministic, and without needing a live TCP port.

---

## Part 2: Execution Flow from React to FastAPI and Back

When a user opens the SalesPilot AI dashboard in their browser:

1. **React Mount (`AppLayout.jsx` → `useBackendHealth.js`)**:
   - The `useBackendHealth` hook calls `fetchHealthStatus()` in `frontend/src/services/healthService.js`.
2. **Central API Client (`frontend/src/services/apiClient.js`)**:
   - Reads `VITE_API_BASE_URL` (default `http://localhost:8000`), sets an `AbortController` 6-second timeout, and sends `GET http://localhost:8000/api/v1/health` with `Accept: application/json` and `Content-Type: application/json`.
3. **FastAPI Middleware (`RequestIDMiddleware` → `CORSMiddleware`)**:
   - `RequestIDMiddleware` generates a UUID4 `request_id` and records `start_time`.
   - `CORSMiddleware` confirms `Origin` is in `settings.CORS_ORIGINS` and prepares `Access-Control-Allow-Origin` and `Access-Control-Expose-Headers: X-Request-ID`.
4. **Router & Service (`app/api/v1/endpoints/health.py` → `app/services/health_service.py`)**:
   - `health_check()` calls `get_health_status()`, returning `HealthResponse(status="healthy", application="SalesPilot AI")`.
5. **Response Back to React**:
   - `RequestIDMiddleware` attaches `X-Request-ID` to response headers and logs `HTTP GET /api/v1/health -> 200 (X.XX ms)`.
   - `apiClient.js` parses the JSON, `healthService.js` computes latency, and `useBackendHealth` updates the Header badge (`API Connected`) and Dashboard card (`Connected to SalesPilot AI`).

---

## Part 3: Key Classes & Functions Code Walkthrough

| Symbol | File | Responsibility |
|---|---|---|
| `Settings` | `app/core/config.py` | Loads `.env` config with `pydantic-settings`, parses comma-separated CORS lists, validates log levels, and blocks unsafe `production` settings (`DEBUG=True` or wildcard `*` CORS with credentials). |
| `create_application()` | `app/main.py` | Factory building the `FastAPI` instance, attaching `CORSMiddleware` + `RequestIDMiddleware`, registering exception handlers, and mounting `v1_router` under `/api/v1`. |
| `RequestIDMiddleware` | `app/middleware/request_id.py` | Pure ASGI middleware validating/generating `X-Request-ID`, binding `contextvars`, injecting response headers, and safely logging method, path, status, and duration. |
| `RequestIDFilter` | `app/core/logging.py` | Logging filter injecting `req=<request_id>` into every Python log line automatically. |
| `register_exception_handlers()` | `app/core/exceptions.py` | Normalizes 4xx/422/500 errors into `ErrorResponse` JSON with `request_id` while hiding internal exception details in production. |
| `get_health_status()` / `get_readiness_status()` | `app/services/health_service.py` | Returns liveness (`healthy`) and honest readiness status (`configuration: ok`, `database: not_configured`, `ai_services: not_configured`). |
| `DemoValidationRequest` | `app/schemas/demo.py` | Demonstrates required (`name`, `email`, `age`), optional (`company`, `role`), and field-validated constraints (`EmailStr`, `ge=18`, `le=120`, whitespace trimming). |
