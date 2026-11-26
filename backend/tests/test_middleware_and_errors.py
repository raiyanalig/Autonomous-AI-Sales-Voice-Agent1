"""Tests for middleware, Request ID tracing, exception handling, CORS, and config."""

import uuid

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings


def test_unknown_route_returns_404_json(client: TestClient) -> None:
    """Unknown endpoints should return structured 404 JSON with Request ID."""
    response = client.get("/api/v1/nonexistent")

    assert response.status_code == 404
    payload = response.json()
    assert payload["error"] == "http_error"
    assert payload["status_code"] == 404
    assert payload["path"] == "/api/v1/nonexistent"
    assert payload["request_id"] == response.headers.get("X-Request-ID")


def test_unexpected_error_handled_safely_in_production(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unhandled exceptions should return 500 JSON without leaking internal messages."""
    from app.api.v1.endpoints import health as health_endpoint
    from app.core import exceptions as exceptions_module

    def raise_internal_error() -> None:
        raise RuntimeError("sensitive internal connection string")

    monkeypatch.setattr(health_endpoint, "get_health_status", raise_internal_error)
    monkeypatch.setattr(exceptions_module.settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(exceptions_module.settings, "DEBUG", False)

    response = client.get("/api/v1/health")

    assert response.status_code == 500
    payload = response.json()
    assert payload["error"] == "internal_server_error"
    assert payload["status_code"] == 500
    assert payload["details"] is None
    assert "sensitive internal connection string" not in response.text
    assert payload["request_id"] == response.headers.get("X-Request-ID")


def test_request_id_generated_and_echoed_safely(client: TestClient) -> None:
    """Missing X-Request-ID generates a UUID4; valid client ID is preserved."""
    generated_response = client.get("/api/v1/health")
    generated_id = generated_response.headers.get("X-Request-ID")
    assert generated_id is not None
    assert str(uuid.UUID(generated_id)) == generated_id

    custom_id = "trace-salespilot-123"
    echoed_response = client.get(
        "/api/v1/health",
        headers={"X-Request-ID": custom_id},
    )
    assert echoed_response.headers.get("X-Request-ID") == custom_id

    invalid_response = client.get(
        "/api/v1/health",
        headers={"X-Request-ID": "bad header with spaces!"},
    )
    sanitized_id = invalid_response.headers.get("X-Request-ID")
    assert sanitized_id != "bad header with spaces!"
    assert str(uuid.UUID(sanitized_id)) == sanitized_id


def test_cors_allows_configured_origin_and_blocks_unknown_origin(
    client: TestClient,
) -> None:
    """Allowed Vite origin receives CORS headers; untrusted origin does not."""
    preflight = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "http://localhost:5173"

    actual_get = client.get(
        "/api/v1/health",
        headers={"Origin": "http://localhost:5173"},
    )
    assert actual_get.status_code == 200
    assert actual_get.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "X-Request-ID" in (actual_get.headers.get("access-control-expose-headers") or "")

    disallowed = client.options(
        "/api/v1/health",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert disallowed.headers.get("access-control-allow-origin") is None


def test_settings_reject_unsafe_production_configuration() -> None:
    """Production environment must reject DEBUG=True and wildcard CORS with credentials."""
    with pytest.raises(ValidationError):
        Settings(
            ENVIRONMENT="production",
            DEBUG=True,
            CORS_ORIGINS=["https://app.salespilot.ai"],
        )

    with pytest.raises(ValidationError):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            CORS_ORIGINS=["*"],
            CORS_ALLOW_CREDENTIALS=True,
        )
