"""Tests for centralized application configuration."""

from collections.abc import Iterator

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings

ENV_FIELDS = (
    "APP_NAME",
    "APP_VERSION",
    "APP_ENV",
    "DEBUG",
    "LOG_LEVEL",
    "API_V1_PREFIX",
)


@pytest.fixture(autouse=True)
def isolate_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Detach tests from the developer's shell environment and local .env file."""
    for name in ENV_FIELDS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def build_settings(monkeypatch: pytest.MonkeyPatch):
    """Return a factory that sets environment variables and builds Settings."""

    def _build(**environment: str) -> Settings:
        for name, value in environment.items():
            monkeypatch.setenv(name, value)
        return Settings()

    return _build


def test_default_settings() -> None:
    settings = Settings()

    assert settings.app_name == "SalesPilot AI API"
    assert settings.app_version == "0.1.0"
    assert settings.app_env == "local"
    assert settings.debug is True
    assert settings.log_level == "INFO"
    assert settings.api_v1_prefix == "/api/v1"


def test_environment_variable_override(build_settings) -> None:
    settings = build_settings(
        APP_ENV="staging",
        DEBUG="false",
        LOG_LEVEL="ERROR",
        API_V1_PREFIX="/api/v2",
    )

    assert settings.app_env == "staging"
    assert settings.debug is False
    assert settings.log_level == "ERROR"
    assert settings.api_v1_prefix == "/api/v2"


def test_custom_application_name(build_settings) -> None:
    settings = build_settings(APP_NAME="Acme Voice API")

    assert settings.app_name == "Acme Voice API"


def test_custom_application_version(build_settings) -> None:
    settings = build_settings(APP_VERSION="1.4.2")

    assert settings.app_version == "1.4.2"


@pytest.mark.parametrize(
    "environment",
    ["local", "development", "staging", "production"],
)
def test_valid_environment_values(build_settings, environment: str) -> None:
    settings = build_settings(APP_ENV=environment)

    assert settings.app_env == environment


def test_invalid_environment_value_is_rejected(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(APP_ENV="qa")


@pytest.mark.parametrize("level", ["TRACE", "verbose", "INFO "])
def test_invalid_log_level_is_rejected(build_settings, level: str) -> None:
    with pytest.raises(ValidationError):
        build_settings(LOG_LEVEL=level)


def test_api_prefix_requires_leading_slash(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(API_V1_PREFIX="api/v1")


def test_environment_variable_names_are_case_insensitive(build_settings) -> None:
    settings = build_settings(app_name="Lowercase Configured API")

    assert settings.app_name == "Lowercase Configured API"


def test_unrelated_environment_variables_are_ignored(build_settings) -> None:
    settings = build_settings(UNRELATED_SETTING="ignored")

    assert settings.app_name == "SalesPilot AI API"


def test_settings_accessor_returns_a_cached_instance() -> None:
    first = get_settings()
    second = get_settings()

    assert isinstance(first, Settings)
    assert first is second

    get_settings.cache_clear()
    rebuilt = get_settings()

    assert rebuilt is not first
    assert rebuilt == first


def test_settings_accessor_reflects_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_NAME", "Configured Voice API")

    assert get_settings().app_name == "Configured Voice API"
