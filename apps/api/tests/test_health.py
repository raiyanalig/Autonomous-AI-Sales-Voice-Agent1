"""Tests for API routing, versioning and health checks."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app

client = TestClient(app)
API_PREFIX = get_settings().api_v1_prefix


def test_root_endpoint_still_works() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "application": "SalesPilot AI",
        "service": "API",
        "status": "running",
        "version": get_settings().app_version,
    }


def test_liveness_returns_http_200() -> None:
    response = client.get(f"{API_PREFIX}/health/live")

    assert response.status_code == 200


def test_liveness_returns_expected_payload() -> None:
    response = client.get(f"{API_PREFIX}/health/live")

    assert response.json() == {"status": "ok", "service": "salespilot-api"}


def test_readiness_returns_http_200() -> None:
    response = client.get(f"{API_PREFIX}/health/ready")

    assert response.status_code == 200


def test_readiness_response_structure() -> None:
    response = client.get(f"{API_PREFIX}/health/ready")
    body = response.json()

    assert body["status"] == "ready"
    assert body["service"] == "salespilot-api"
    assert body["checks"] == {"application": "ready"}
    assert "postgres" not in str(body).lower()
    assert "redis" not in str(body).lower()


def test_endpoints_use_configured_version_prefix() -> None:
    spec = client.get("/openapi.json").json()
    prefixed_health_paths = {
        path for path in spec["paths"] if path.startswith(f"{API_PREFIX}/health/")
    }

    assert prefixed_health_paths == {
        f"{API_PREFIX}/health/live",
        f"{API_PREFIX}/health/ready",
    }
    assert client.get(f"{API_PREFIX}/health/live").status_code == 200


def test_openapi_contains_expected_routes_and_tags() -> None:
    spec = client.get("/openapi.json").json()

    assert "/" in spec["paths"]
    assert f"{API_PREFIX}/health/live" in spec["paths"]
    assert f"{API_PREFIX}/health/ready" in spec["paths"]

    liveness = spec["paths"][f"{API_PREFIX}/health/live"]["get"]
    readiness = spec["paths"][f"{API_PREFIX}/health/ready"]["get"]
    assert liveness["tags"] == ["health"]
    assert readiness["tags"] == ["health"]


@pytest.mark.parametrize(
    "path",
    [
        f"{API_PREFIX}/does-not-exist",
        "/api/v2/health/live",
        "/health/live",
    ],
)
def test_unregistered_routes_return_404(path: str) -> None:
    assert client.get(path).status_code == 404
