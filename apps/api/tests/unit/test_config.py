"""Unit tests for centralized application configuration."""

import pytest
from pydantic import ValidationError

from app.core.config import DEFAULT_JWT_SECRET, Settings, get_settings

# Staging and production require an explicit strong secret and secure cookies.
PRODUCTION_OVERRIDES = {
    "JWT_SECRET_KEY": "a" * 48,
    "REFRESH_COOKIE_SECURE": "true",
}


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
        **PRODUCTION_OVERRIDES,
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
    overrides = PRODUCTION_OVERRIDES if environment in ("staging", "production") else {}
    settings = build_settings(APP_ENV=environment, **overrides)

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


def test_default_cors_origins() -> None:
    settings = Settings()

    assert settings.cors_allowed_origins == [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]


def test_cors_origins_accept_comma_separated_values(build_settings) -> None:
    settings = build_settings(
        CORS_ALLOWED_ORIGINS="https://app.example.com, https://admin.example.com"
    )

    assert settings.cors_allowed_origins == [
        "https://app.example.com",
        "https://admin.example.com",
    ]


def test_cors_origins_reject_invalid_scheme(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(CORS_ALLOWED_ORIGINS="ftp://example.com")


def test_cors_wildcard_is_allowed_outside_production(build_settings) -> None:
    settings = build_settings(
        APP_ENV="staging",
        CORS_ALLOWED_ORIGINS="*",
        **PRODUCTION_OVERRIDES,
    )

    assert settings.cors_allowed_origins == ["*"]


def test_cors_wildcard_is_rejected_in_production(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(
            APP_ENV="production",
            CORS_ALLOWED_ORIGINS="*",
            **PRODUCTION_OVERRIDES,
        )


def test_database_and_redis_defaults() -> None:
    settings = Settings()

    assert settings.database_url.get_secret_value().startswith("postgresql+asyncpg://")
    assert settings.migration_database_url.get_secret_value().startswith("postgresql+asyncpg://")
    assert settings.database_url.get_secret_value() != (
        settings.migration_database_url.get_secret_value()
    )
    assert settings.database_pool_size == 5
    assert settings.database_max_overflow == 10
    assert settings.database_pool_timeout == 30.0
    assert settings.database_echo is False
    assert settings.database_runtime_role == "salespilot_app"
    assert settings.redis_url == "redis://localhost:6379/0"


def test_database_urls_are_masked_in_repr() -> None:
    settings = Settings()

    assert "change_me" not in repr(settings)
    assert "change_me" not in str(settings)


def test_database_url_requires_asyncpg_scheme(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(DATABASE_URL="postgresql://user:pass@localhost:5432/db")


def test_migration_url_requires_asyncpg_scheme(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(MIGRATION_DATABASE_URL="postgres://user:pass@localhost/db")


@pytest.mark.parametrize(
    "override",
    [
        {"DATABASE_POOL_SIZE": "0"},
        {"DATABASE_MAX_OVERFLOW": "-1"},
        {"DATABASE_POOL_TIMEOUT": "0"},
    ],
)
def test_database_pool_bounds_are_validated(build_settings, override) -> None:
    with pytest.raises(ValidationError):
        build_settings(**override)


def test_redis_url_requires_redis_scheme(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(REDIS_URL="http://localhost:6379/0")


# ---------------------------------------------------------------------------
# Phase 4: authentication configuration validators
# ---------------------------------------------------------------------------


def test_jwt_defaults() -> None:
    settings = Settings()

    assert settings.jwt_algorithm == "HS256"
    assert settings.jwt_issuer == "salespilot-api"
    assert settings.jwt_audience == "salespilot-web"
    assert settings.access_token_expire_minutes == 15
    assert settings.refresh_token_expire_days == 30
    assert settings.refresh_token_family_days == 30
    assert settings.refresh_cookie_name == "salespilot_refresh"
    assert settings.refresh_cookie_path == "/api/v1/auth"
    assert settings.refresh_cookie_secure is False
    assert settings.refresh_cookie_samesite == "lax"
    assert settings.csrf_cookie_name == "salespilot_csrf"
    assert settings.csrf_header_name == "X-CSRF-Token"


def test_local_environment_accepts_default_jwt_secret(build_settings) -> None:
    settings = build_settings(APP_ENV="local")

    assert settings.jwt_secret_key.get_secret_value() == DEFAULT_JWT_SECRET


def test_development_environment_accepts_default_jwt_secret(build_settings) -> None:
    settings = build_settings(APP_ENV="development")

    assert settings.jwt_secret_key.get_secret_value() == DEFAULT_JWT_SECRET


def test_staging_rejects_default_jwt_secret(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(APP_ENV="staging", REFRESH_COOKIE_SECURE="true")


def test_production_rejects_default_jwt_secret(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(APP_ENV="production")


def test_production_rejects_short_jwt_secret(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(
            APP_ENV="production",
            JWT_SECRET_KEY="short-secret",
            REFRESH_COOKIE_SECURE="true",
        )


def test_production_requires_secure_refresh_cookie(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(
            APP_ENV="production",
            JWT_SECRET_KEY="a" * 48,
            REFRESH_COOKIE_SECURE="false",
        )


def test_samesite_none_requires_secure_cookie(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(REFRESH_COOKIE_SAMESITE="none", REFRESH_COOKIE_SECURE="false")


def test_samesite_none_with_secure_cookie_is_valid(build_settings) -> None:
    settings = build_settings(REFRESH_COOKIE_SAMESITE="none", REFRESH_COOKIE_SECURE="true")

    assert settings.refresh_cookie_samesite == "none"
    assert settings.refresh_cookie_secure is True


def test_password_lengths_are_consistent(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(PASSWORD_MIN_LENGTH="20", PASSWORD_MAX_LENGTH="12")


def test_password_defaults() -> None:
    settings = Settings()

    assert settings.password_min_length == 12
    assert settings.password_max_length == 128
    assert settings.password_require_letter is True
    assert settings.password_require_digit is True
    assert settings.password_require_symbol is False
    assert settings.require_email_verification is False


def test_refresh_family_never_exceeds_refresh_days() -> None:
    settings = Settings()

    assert settings.refresh_token_family_days <= settings.refresh_token_expire_days


# ---------------------------------------------------------------------------
# Phase 6: LiveKit configuration validators
# ---------------------------------------------------------------------------


def test_livekit_defaults_are_disabled() -> None:
    settings = Settings()

    assert settings.livekit_url == "ws://127.0.0.1:7880"
    assert settings.livekit_internal_url == ""
    assert settings.livekit_api_key.get_secret_value() == ""
    assert settings.livekit_api_secret.get_secret_value() == ""
    assert settings.livekit_agent_name == "salespilot-voice-agent"
    assert settings.livekit_token_ttl_seconds == 600
    assert settings.livekit_configured is False


def test_livekit_credentials_load_from_environment(build_settings) -> None:
    settings = build_settings(
        LIVEKIT_API_KEY="devkey",
        LIVEKIT_API_SECRET="dev-secret",
        LIVEKIT_URL="ws://localhost:7880",
        LIVEKIT_INTERNAL_URL="ws://livekit:7880",
    )

    assert settings.livekit_configured is True
    assert settings.livekit_api_secret.get_secret_value() == "dev-secret"
    assert settings.livekit_internal_url == "ws://livekit:7880"


def test_livekit_secrets_are_masked_in_repr(build_settings) -> None:
    settings = build_settings(LIVEKIT_API_KEY="visible-key", LIVEKIT_API_SECRET="hidden-secret")

    assert "visible-key" not in repr(settings)
    assert "hidden-secret" not in repr(settings)


def test_livekit_key_requires_secret(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(LIVEKIT_API_KEY="devkey")


def test_livekit_secret_requires_key(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(LIVEKIT_API_SECRET="secret")


def test_livekit_url_requires_websocket_scheme(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(LIVEKIT_URL="http://localhost:7880")


def test_livekit_internal_url_trailing_slash_is_trimmed(build_settings) -> None:
    settings = build_settings(LIVEKIT_INTERNAL_URL="ws://livekit:7880/")

    assert settings.livekit_internal_url == "ws://livekit:7880"


def test_livekit_ttl_bounds_are_validated(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(LIVEKIT_TOKEN_TTL_SECONDS="10")


def test_production_rejects_livekit_dev_credentials(build_settings) -> None:
    with pytest.raises(ValidationError):
        build_settings(
            APP_ENV="production",
            LIVEKIT_API_KEY="devkey",
            LIVEKIT_API_SECRET="secret",
            **PRODUCTION_OVERRIDES,
        )


def test_production_allows_custom_livekit_keys(build_settings) -> None:
    settings = build_settings(
        APP_ENV="production",
        LIVEKIT_API_KEY="prod-key",
        LIVEKIT_API_SECRET="a" * 48,
        **PRODUCTION_OVERRIDES,
    )

    assert settings.livekit_configured is True
