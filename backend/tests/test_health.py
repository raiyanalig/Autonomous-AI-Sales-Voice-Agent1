"""Tests for health, readiness, discovery, and OpenAPI/Swagger endpoints."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings


def test_health_endpoint_returns_http_200(client: TestClient) -> None:
    """GET /api/v1/health should return HTTP 200 OK."""
    response = client.get("/api/v1/health")

    assert response.status_code == 200


def test_health_response_contains_correct_application_name(client: TestClient) -> None:
    """GET /api/v1/health should return exact status and application name."""
    response = client.get("/api/v1/health")

    assert response.json() == {
        "status": "healthy",
        "application": "SalesPilot AI",
    }


def test_readiness_endpoint_reports_configuration_and_unconfigured_deps(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """GET /api/v1/health/ready reports not_configured when DATABASE_URL is unset."""
    monkeypatch.setattr(settings, "DATABASE_URL", None)
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["application"] == "SalesPilot AI"
    assert payload["api_version"] == "v1"
    assert payload["checks"]["configuration"]["status"] == "ok"
    assert payload["checks"]["database"]["status"] == "not_configured"
    assert payload["checks"]["ai_services"]["status"] == "not_configured"


def test_root_endpoint_returns_discovery_links(client: TestClient) -> None:
    """GET / should return application metadata and documentation links."""
    response = client.get("/")

    assert response.status_code == 200
    payload = response.json()
    assert payload["application"] == "SalesPilot AI"
    assert payload["health"] == "/api/v1/health"
    assert payload["readiness"] == "/api/v1/health/ready"
    assert payload["docs"] == "/docs"


def test_swagger_and_redoc_available(client: TestClient) -> None:
    """OpenAPI schema, Swagger UI, and ReDoc should be reachable."""
    openapi_response = client.get("/openapi.json")
    docs_response = client.get("/docs")
    redoc_response = client.get("/redoc")

    assert openapi_response.status_code == 200
    assert openapi_response.json()["info"]["title"] == "SalesPilot AI"
    assert docs_response.status_code == 200
    assert redoc_response.status_code == 200
