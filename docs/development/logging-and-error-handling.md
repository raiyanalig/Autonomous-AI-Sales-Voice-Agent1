# Logging and Error Handling

| Field | Value |
| --- | --- |
| Document | Structured logging, request correlation and centralized exception handling |
| Scope | `apps/api` |
| Stage | C1.5 |
| Status | Active |

---

## 1. Overview

Three concerns are implemented together because they depend on each other:

1. **Structured logging** — one JSON object per line, with a consistent field set.
2. **Request correlation** — every request gets an ID that appears in the response header, every related log line, and every error body.
3. **Centralized error handling** — one response envelope for every failure, with internal detail confined to logs.

No external logging or observability library is used. Everything is Python's standard `logging` plus `contextvars`.

---

## 2. Structured logging

### 2.1 Format

`app/core/logging.py` installs a single JSON handler on the root logger. Each record is serialized as one line:

```json
{"timestamp": "2026-11-27T23:15:33.625Z", "level": "INFO", "logger": "salespilot.api", "message": "Request completed", "request_id": "1f6b8e1d-eac4-4a05-8421-49ff9d9f546d", "event": "request.completed", "method": "GET", "path": "/", "status_code": 200, "duration_ms": 0.81}
```

| Field | Always present | Meaning |
| --- | --- | --- |
| `timestamp` | Yes | UTC, ISO 8601, millisecond precision, `Z` suffix |
| `level` | Yes | `DEBUG` … `CRITICAL` |
| `logger` | Yes | Logger name (application logs use `salespilot.api`) |
| `message` | Yes | Human-readable event description |
| `request_id` | When bound | Request correlation ID |
| `event` | When supplied | Stable machine-readable event name |
| `method`, `path` | Request logs | Request method and path **without** query string |
| `status_code`, `duration_ms` | Request completion | Response status and elapsed milliseconds |
| `exception` | Unhandled errors | Formatted traceback, logs only |

Only an explicit allowlist of extra fields is serialized (`event`, `method`, `path`, `status_code`, `duration_ms`). Arbitrary attributes attached by third-party libraries cannot leak into the stream.

### 2.2 Configuration

`configure_logging(settings)` runs once at application import. It is safe to call repeatedly:

- the root level is synchronized with `LOG_LEVEL`;
- the handler is added only if one is not already present (identified by an internal marker), so repeated imports, reloads or test runs cannot duplicate output;
- `httpx`, `httpx2`, `httpcore`, `httpcore2` and `urllib3` are pinned to `WARNING`, because those libraries log full request URLs — including query strings — at `INFO`.

Because `LOG_LEVEL` is validated centrally (C1.3), an invalid level cannot reach this function.

---

## 3. Request correlation

### 3.1 Storage

`app/core/request_context.py` stores the ID in a `ContextVar`. Each request runs in its own task context, so concurrent requests never see each other's IDs. The middleware resets the variable in a `finally` block.

### 3.2 Accepted IDs

A client may supply `X-Request-ID`. It is accepted only when it matches `^[A-Za-z0-9._:-]{8,64}$` — short, printable, header-safe. Anything malformed, too long, empty, or containing spaces/punctuation outside the set is **replaced** with a new UUID. Client input is never trusted for log or header content.

### 3.3 Propagation

| Surface | Contains the ID |
| --- | --- |
| Response header | `X-Request-ID` |
| Every log record during the request | `request_id` field |
| Error body | `error.request_id` |
| `request.state.request_id` | Available to handlers |

Response headers are only set when absent, so an error handler that already set the header does not produce a duplicate.

---

## 4. Middleware lifecycle

`app/middleware/request_id.py` is pure ASGI middleware (not `BaseHTTPMiddleware`), so context propagates correctly and request bodies are never buffered or read.

```
connection
  └─ normalize/generate ID
  └─ bind ContextVar, store in scope state
  └─ log "Request started"  (event=request.started)
  └─ inner app (routing, handlers)
       └─ response start → set X-Request-ID if missing
  └─ finally:
       log "Request completed" (event=request.completed, status, duration_ms)
       reset ContextVar
```

Exactly two lifecycle records are emitted per request — one start, one completion. The completion record reports the status actually sent, or `500` when an exception prevented a response from starting.

Not logged: request bodies, query strings, `Authorization`, `Cookie`, arbitrary headers, or file system paths.

---

## 5. Exception handling

`app/core/exceptions.py` registers three handlers in `register_exception_handlers(app)`:

| Exception | Status | Code | Message source |
| --- | --- | --- | --- |
| `StarletteHTTPException` | Preserved | Mapped from status | Deliberate `detail` when safe, otherwise a default |
| `RequestValidationError` | 422 | `VALIDATION_ERROR` | Fixed message + field-level details |
| Any unhandled `Exception` | 500 | `INTERNAL_SERVER_ERROR` | Fixed generic message |

Flow for an unexpected failure:

```
route raises
  → middleware finally: log completion (500), reset context
  → ServerErrorMiddleware: call unhandled_exception_handler
  → log "Unhandled exception" with exc_info and request_id
  → return generic 500 envelope + X-Request-ID
```

**Important:** FastAPI is constructed with `debug=False` in every environment. With `debug=True`, Starlette returns its own traceback page and bypasses the installed 500 handler — that would break the error contract and expose internals. The `DEBUG` setting remains available for other diagnostics; response-level tracebacks are never enabled.

### 5.1 Status-to-code mapping

`400 BAD_REQUEST`, `401 UNAUTHORIZED`, `403 FORBIDDEN`, `404 RESOURCE_NOT_FOUND`, `405 METHOD_NOT_ALLOWED`, `409 CONFLICT`, `415 UNSUPPORTED_MEDIA_TYPE`, `422 VALIDATION_ERROR`, `429 RATE_LIMITED`, anything else `HTTP_ERROR`.

---

## 6. Error response schema

Every failing request returns:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The request contains invalid fields.",
    "details": [
      { "field": "path.item_id", "message": "Input should be a valid integer", "type": "int_parsing" }
    ],
    "request_id": "42c2568e-db6d-4e9d-96d3-85bc4b7ad6a8"
  }
}
```

| Field | Notes |
| --- | --- |
| `code` | Stable machine-readable identifier |
| `message` | Safe, human-readable summary |
| `details` | Always an array; empty except for validation errors |
| `request_id` | Matches the `X-Request-ID` response header |

`details` entries contain only `field`, `message` and `type`. Pydantic's `input`, `ctx` and `url` are deliberately dropped, so submitted values never appear.

Guarantees:

- HTTP status always matches the failure, never `200`.
- No stack traces, SQL, environment variables, file paths or internal exception messages in responses.
- Exceptions are never silently swallowed.

---

## 7. Security considerations

| Risk | Control |
| --- | --- |
| Credential leakage in logs | Headers are never logged; HTTP client loggers pinned to WARNING |
| Sensitive query parameters in logs | Query string is never logged; only `scope["path"]` |
| Customer conversation content in logs | Request bodies are never read or logged |
| Internal detail in responses | Fixed messages; traceback only in server logs |
| Error values echoed back | Validation details exclude submitted values |
| Log injection via request ID | Strict character and length validation, replaced when invalid |
| Traceback pages in production | FastAPI `debug` disabled unconditionally |
| Duplicate handlers on reload | Marker-based idempotent handler installation |

Logs still contain request paths, status codes, timings and error tracebacks. Access to the log stream must be restricted accordingly.

---

## 8. Examples

**Success**

```http
GET /api/v1/health/live
X-Request-ID: 6f0f2b9e-6b3c-4c74-9f6c-6c1f9b1e2a10
```

```json
{ "status": "ok", "service": "salespilot-api" }
```

**Not found**

```http
GET /api/v1/does-not-exist
X-Request-ID: error-req-0042
```

```json
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "The requested resource was not found.",
    "details": [],
    "request_id": "error-req-0042"
  }
}
```

**Internal failure**

```json
{
  "error": {
    "code": "INTERNAL_SERVER_ERROR",
    "message": "An unexpected error occurred. Please try again later.",
    "details": [],
    "request_id": "9d0d0b1e-..."
  }
}
```

---

## 9. Inspecting logs

The handler writes to stdout, so `uvicorn` / `fastapi dev` output is line-delimited JSON.

**Bash**

```bash
uv run fastapi dev app/main.py --host 127.0.0.1 --port 8000
# filter one request
... | grep '"request_id": "6f0f2b9e'
# pretty-print a line
... | jq .
```

**PowerShell**

```powershell
uv run fastapi dev app/main.py --host 127.0.0.1 --port 8000
# pretty-print captured output
Get-Content .\api.log | ForEach-Object { $_ | ConvertFrom-Json } | Format-Table timestamp, level, message, status_code, duration_ms
```

**Test-time capture**

```python
stream = io.StringIO()
handler = logging.StreamHandler(stream)
handler.setFormatter(JsonFormatter())
logging.getLogger().addHandler(handler)
```

---

## 10. Known limitations

- Uvicorn's own access log is separate from this configuration and may include the query string. Disable or filter it per environment when sensitive parameters are possible.
- Logs are written to stdout only; rotation, retention and shipping are deployment concerns.
- No OpenTelemetry tracing, Prometheus metrics or Grafana dashboards yet (future modules).
- `DEBUG` no longer controls response tracebacks — by design; it remains available for other diagnostics.
- Error codes are a fixed set; domain-specific codes will be added with business endpoints.
- Tracebacks are written to logs; log storage must be treated as sensitive.
