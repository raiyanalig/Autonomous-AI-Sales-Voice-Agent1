"""Shared pytest fixtures for the SalesPilot API test suite.

Tests must not depend on the developer's shell environment, a personal
``.env`` file, or any external service. The autouse fixture below removes
ambient configuration and disables dotenv loading for every test.
"""

from __future__ import annotations

import io
import logging
from collections.abc import Callable, Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.logging import JsonFormatter
from app.main import app as application

_ENV_FIELDS = (
    "APP_NAME",
    "APP_VERSION",
    "APP_ENV",
    "DEBUG",
    "LOG_LEVEL",
    "API_V1_PREFIX",
    "CORS_ALLOWED_ORIGINS",
    "DATABASE_URL",
    "MIGRATION_DATABASE_URL",
    "DATABASE_POOL_SIZE",
    "DATABASE_MAX_OVERFLOW",
    "DATABASE_POOL_TIMEOUT",
    "DATABASE_ECHO",
    "DATABASE_RUNTIME_ROLE",
    "REDIS_URL",
    "JWT_SECRET_KEY",
    "JWT_ALGORITHM",
    "JWT_ISSUER",
    "JWT_AUDIENCE",
    "ACCESS_TOKEN_EXPIRE_MINUTES",
    "REFRESH_TOKEN_EXPIRE_DAYS",
    "REFRESH_TOKEN_FAMILY_DAYS",
    "REFRESH_COOKIE_NAME",
    "REFRESH_COOKIE_PATH",
    "REFRESH_COOKIE_SECURE",
    "REFRESH_COOKIE_SAMESITE",
    "CSRF_COOKIE_NAME",
    "CSRF_HEADER_NAME",
    "PASSWORD_MIN_LENGTH",
    "PASSWORD_MAX_LENGTH",
    "PASSWORD_REQUIRE_LETTER",
    "PASSWORD_REQUIRE_DIGIT",
    "PASSWORD_REQUIRE_SYMBOL",
    "REQUIRE_EMAIL_VERIFICATION",
    "AUTH_LOGIN_RATE_LIMIT",
    "AUTH_LOGIN_RATE_WINDOW_SECONDS",
    "AUTH_LOGIN_IP_RATE_LIMIT",
    "AUTH_REGISTER_RATE_LIMIT",
    "AUTH_REGISTER_RATE_WINDOW_SECONDS",
    "AUTH_REFRESH_RATE_LIMIT",
    "AUTH_REFRESH_RATE_WINDOW_SECONDS",
    "LIVEKIT_URL",
    "LIVEKIT_INTERNAL_URL",
    "LIVEKIT_API_KEY",
    "LIVEKIT_API_SECRET",
    "LIVEKIT_AGENT_NAME",
    "LIVEKIT_TOKEN_TTL_SECONDS",
    "KNOWLEDGE_STORAGE_DIR",
    "KNOWLEDGE_MAX_UPLOAD_BYTES",
    "KNOWLEDGE_CHUNK_SIZE",
    "KNOWLEDGE_CHUNK_OVERLAP",
    "EMBEDDINGS_PROVIDER",
    "EMBEDDING_MODEL",
    "EMBEDDING_DIMENSIONS",
    "RETRIEVAL_TOP_K",
    "RETRIEVAL_MIN_SCORE",
)


@pytest.fixture(autouse=True)
def isolate_environment(monkeypatch: pytest.MonkeyPatch, request) -> Iterator[None]:
    """Detach tests from ambient configuration and the local .env file.

    Integration tests are explicitly allowed to read the environment because
    they must reach real PostgreSQL and Redis instances.
    """
    if request.node.get_closest_marker("integration") is None:
        for name in _ENV_FIELDS:
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(name="application")
def application_fixture() -> FastAPI:
    """Return the configured FastAPI application."""
    return application


@pytest.fixture(name="client")
def client_fixture() -> TestClient:
    """Return a TestClient bound to the application."""
    return TestClient(application)


@pytest.fixture(name="api_prefix")
def api_prefix_fixture() -> str:
    """Return the configured API version prefix."""
    return get_settings().api_v1_prefix


@pytest.fixture(name="build_settings")
def build_settings_fixture(
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[..., Settings]:
    """Return a factory that sets environment variables and builds Settings."""

    def _build(**environment: str) -> Settings:
        for name, value in environment.items():
            monkeypatch.setenv(name, value)
        return Settings()

    return _build


@pytest.fixture(name="json_log_capture")
def json_log_capture_fixture() -> Iterator[io.StringIO]:
    """Capture root-log emissions formatted as JSON lines."""
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    handler.setLevel(logging.DEBUG)

    root = logging.getLogger()
    previous_level = root.level
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    try:
        yield stream
    finally:
        root.removeHandler(handler)
        root.setLevel(previous_level)
