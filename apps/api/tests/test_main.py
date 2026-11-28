"""Application-level tests for documentation, metadata and lifespan."""

from fastapi.testclient import TestClient

import app.main as main_module
from app.core.config import get_settings


def test_swagger_ui_is_served(client) -> None:
    response = client.get("/docs")

    assert response.status_code == 200
    assert "swagger-ui" in response.text


def test_redoc_is_served(client) -> None:
    response = client.get("/redoc")

    assert response.status_code == 200


def test_openapi_metadata_matches_settings(client) -> None:
    settings = get_settings()
    spec = client.get("/openapi.json").json()

    assert spec["info"]["title"] == settings.app_name
    assert spec["info"]["version"] == settings.app_version
    assert spec["info"]["description"]


def test_lifespan_releases_database_and_redis_connections(monkeypatch) -> None:
    closed = {"database": False, "redis": False}

    async def fake_dispose_engine() -> None:
        closed["database"] = True

    async def fake_close_redis_client() -> None:
        closed["redis"] = True

    monkeypatch.setattr(main_module, "dispose_engine", fake_dispose_engine)
    monkeypatch.setattr(main_module, "close_redis_client", fake_close_redis_client)

    with TestClient(main_module.app):
        pass

    assert closed == {"database": True, "redis": True}
