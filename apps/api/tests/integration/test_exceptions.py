"""Integration tests for centralized exception handling and error envelopes."""

import logging

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.core.exceptions import register_exception_handlers
from app.middleware.request_id import RequestIDMiddleware


@pytest.fixture(name="broken_app")
def broken_app_fixture() -> FastAPI:
    """Return an app with routes that fail in each supported way."""
    app = FastAPI()
    app.add_middleware(RequestIDMiddleware)
    register_exception_handlers(app)

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("database password=hunter2 at C:\\secret\\internal_module.py")

    @app.get("/forbidden")
    async def forbidden() -> None:
        raise HTTPException(status_code=403, detail="Not allowed")

    @app.get("/items/{item_id}")
    async def item(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    return app


@pytest.fixture(name="broken_client")
def broken_client_fixture(broken_app: FastAPI) -> TestClient:
    return TestClient(broken_app, raise_server_exceptions=False)


def test_http_exception_preserves_status_and_detail(broken_client) -> None:
    response = broken_client.get("/forbidden")

    assert response.status_code == 403
    body = response.json()["error"]
    assert body["code"] == "FORBIDDEN"
    assert body["message"] == "Not allowed"
    assert body["details"] == []


def test_not_found_uses_resource_not_found_code(broken_client) -> None:
    response = broken_client.get("/missing-resource")

    assert response.status_code == 404
    body = response.json()["error"]
    assert body["code"] == "RESOURCE_NOT_FOUND"
    assert body["message"] == "The requested resource was not found."


def test_validation_error_uses_standard_envelope(broken_client) -> None:
    response = broken_client.get("/items/not-a-number")

    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "VALIDATION_ERROR"
    assert body["message"] == "The request contains invalid fields."
    assert isinstance(body["details"], list)
    assert body["details"][0]["field"] == "path.item_id"
    assert "not-a-number" not in response.text


def test_validation_details_do_not_include_submitted_values(broken_client) -> None:
    response = broken_client.get("/items/leaked-value-123")
    details = response.json()["error"]["details"]

    assert "leaked-value-123" not in response.text
    assert set(details[0]) == {"field", "message", "type"}


def test_unhandled_exception_returns_generic_response(broken_client) -> None:
    response = broken_client.get("/boom")

    assert response.status_code == 500
    body = response.json()["error"]
    assert body["code"] == "INTERNAL_SERVER_ERROR"
    assert body["message"] == "An unexpected error occurred. Please try again later."


def test_internal_details_are_not_exposed(broken_client) -> None:
    response = broken_client.get("/boom")
    text = response.text

    for leaked in ("hunter2", "RuntimeError", "Traceback", "internal_module", ".py"):
        assert leaked not in text


def test_unhandled_exception_is_logged(
    broken_client,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.ERROR, logger="salespilot.api"):
        broken_client.get("/boom")

    assert any(record.message == "Unhandled exception" for record in caplog.records)
    logged = " ".join(str(record.exc_info) for record in caplog.records)
    assert "RuntimeError" in logged


def test_request_id_is_consistent_between_header_and_body(broken_client) -> None:
    request_id = "exception-req-0001"

    for path in ("/forbidden", "/missing-resource", "/items/not-a-number", "/boom"):
        response = broken_client.get(path, headers={"X-Request-ID": request_id})
        assert response.headers["X-Request-ID"] == request_id
        assert response.json()["error"]["request_id"] == request_id


def test_existing_application_uses_standard_error_envelope(client, api_prefix: str) -> None:
    response = client.get(f"{api_prefix}/unknown")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert "X-Request-ID" in response.headers
