"""Integration tests for routing, versioning and health endpoints."""

import pytest

from app.core.config import get_settings


def test_root_endpoint_still_works(client) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "application": "SalesPilot AI",
        "service": "API",
        "status": "running",
        "version": get_settings().app_version,
    }


def test_liveness_returns_http_200(client, api_prefix: str) -> None:
    response = client.get(f"{api_prefix}/health/live")

    assert response.status_code == 200


def test_liveness_returns_expected_payload(client, api_prefix: str) -> None:
    response = client.get(f"{api_prefix}/health/live")

    assert response.json() == {"status": "ok", "service": "salespilot-api"}


def test_readiness_returns_http_200(client, api_prefix: str, monkeypatch) -> None:
    monkeypatch.setattr(
        "app.api.v1.routes.health.check_database_connection",
        _healthy,
    )
    monkeypatch.setattr("app.api.v1.routes.health.check_redis_connection", _healthy)

    response = client.get(f"{api_prefix}/health/ready")

    assert response.status_code == 200


def test_readiness_response_structure(client, api_prefix: str, monkeypatch) -> None:
    monkeypatch.setattr(
        "app.api.v1.routes.health.check_database_connection",
        _healthy,
    )
    monkeypatch.setattr("app.api.v1.routes.health.check_redis_connection", _healthy)

    response = client.get(f"{api_prefix}/health/ready")
    body = response.json()

    assert body["status"] == "ready"
    assert body["service"] == "salespilot-api"
    assert body["checks"] == {"database": "ok", "redis": "ok"}


def test_readiness_returns_503_when_a_dependency_is_down(
    client, api_prefix: str, monkeypatch
) -> None:
    async def unhealthy() -> bool:
        return False

    monkeypatch.setattr(
        "app.api.v1.routes.health.check_database_connection",
        _healthy,
    )
    monkeypatch.setattr("app.api.v1.routes.health.check_redis_connection", unhealthy)

    response = client.get(f"{api_prefix}/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"] == {"database": "ok", "redis": "unavailable"}


async def _healthy() -> bool:
    return True


def test_endpoints_use_configured_version_prefix(client, api_prefix: str) -> None:
    spec = client.get("/openapi.json").json()
    prefixed_health_paths = {
        path for path in spec["paths"] if path.startswith(f"{api_prefix}/health/")
    }

    assert prefixed_health_paths == {
        f"{api_prefix}/health/live",
        f"{api_prefix}/health/ready",
    }
    assert client.get(f"{api_prefix}/health/live").status_code == 200


def test_openapi_contains_expected_routes_and_tags(client, api_prefix: str) -> None:
    spec = client.get("/openapi.json").json()

    assert "/" in spec["paths"]
    assert f"{api_prefix}/health/live" in spec["paths"]
    assert f"{api_prefix}/health/ready" in spec["paths"]

    liveness = spec["paths"][f"{api_prefix}/health/live"]["get"]
    readiness = spec["paths"][f"{api_prefix}/health/ready"]["get"]
    assert liveness["tags"] == ["health"]
    assert readiness["tags"] == ["health"]


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/does-not-exist",
        "/api/v2/health/live",
        "/health/live",
    ],
)
def test_unregistered_routes_return_404(client, path: str) -> None:
    assert client.get(path).status_code == 404
