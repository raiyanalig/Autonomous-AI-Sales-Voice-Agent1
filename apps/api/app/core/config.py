"""Centralized application configuration.

All application settings are read from environment variables (and, for local
development, from the API service's own ``.env`` file). No other module should
read ``os.environ`` directly.
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BASE_DIR / ".env"

AppEnvironment = Literal["local", "development", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

DEFAULT_CORS_ORIGINS = ("http://localhost:3000", "http://127.0.0.1:3000")

# Local development placeholders only. Real credentials are injected per
# environment and never committed; the URLs are SecretStr values so they are
# masked in reprs and logs.
DEFAULT_DATABASE_URL = "postgresql+asyncpg://salespilot_app:change_me_app@localhost:5432/salespilot"
DEFAULT_MIGRATION_DATABASE_URL = (
    "postgresql+asyncpg://salespilot_admin:change_me_admin@localhost:5432/salespilot"
)
DEFAULT_REDIS_URL = "redis://localhost:6379/0"

# Local development placeholder. Staging and production reject this value in
# the model validator below, so it can never be used as a silent fallback.
DEFAULT_JWT_SECRET = "local-development-only-jwt-secret-change-me-0123456789"


class Settings(BaseSettings):
    """Validated application settings."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
        validate_default=True,
    )

    app_name: str = Field(default="SalesPilot AI API", min_length=1)
    app_version: str = Field(default="0.1.0", min_length=1)
    app_env: AppEnvironment = "local"
    debug: bool = True
    log_level: LogLevel = "INFO"
    api_v1_prefix: str = Field(default="/api/v1", pattern=r"^/")
    cors_allowed_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: list(DEFAULT_CORS_ORIGINS)
    )

    # Database: two credentials on purpose. The runtime URL uses the restricted
    # role; the migration URL uses the schema-owning role.
    database_url: SecretStr = DEFAULT_DATABASE_URL
    migration_database_url: SecretStr = DEFAULT_MIGRATION_DATABASE_URL
    database_pool_size: int = Field(default=5, ge=1, le=50)
    database_max_overflow: int = Field(default=10, ge=0, le=100)
    database_pool_timeout: float = Field(default=30.0, gt=0)
    database_echo: bool = False
    database_runtime_role: str = Field(default="salespilot_app", pattern=r"^[a-z_][a-z0-9_]*$")

    redis_url: str = Field(default=DEFAULT_REDIS_URL, min_length=1)

    # Authentication. The access token is short-lived and held in memory by
    # the browser; the refresh token is an opaque value in an HttpOnly cookie.
    jwt_secret_key: SecretStr = DEFAULT_JWT_SECRET
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    jwt_issuer: str = Field(default="salespilot-api", min_length=1)
    jwt_audience: str = Field(default="salespilot-web", min_length=1)
    access_token_expire_minutes: int = Field(default=15, ge=1, le=120)
    refresh_token_expire_days: int = Field(default=30, ge=1, le=365)
    # Absolute lifetime of a refresh-token family. Rotation never extends it.
    refresh_token_family_days: int = Field(default=30, ge=1, le=365)

    refresh_cookie_name: str = Field(default="salespilot_refresh", min_length=1)
    refresh_cookie_path: str = Field(default="/api/v1/auth", pattern=r"^/")
    refresh_cookie_secure: bool = False
    refresh_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    csrf_cookie_name: str = Field(default="salespilot_csrf", min_length=1)
    csrf_header_name: str = Field(default="X-CSRF-Token", min_length=1)

    password_min_length: int = Field(default=12, ge=8, le=128)
    password_max_length: int = Field(default=128, ge=16, le=1024)
    password_require_letter: bool = True
    password_require_digit: bool = True
    password_require_symbol: bool = False

    # No email delivery integration exists yet. Keep verification optional in
    # local development and document the production dependency.
    require_email_verification: bool = False

    auth_login_rate_limit: int = Field(default=5, ge=1, le=1000)
    auth_login_rate_window_seconds: int = Field(default=300, ge=1)
    auth_login_ip_rate_limit: int = Field(default=20, ge=1, le=10000)
    auth_register_rate_limit: int = Field(default=5, ge=1, le=1000)
    auth_register_rate_window_seconds: int = Field(default=3600, ge=1)
    auth_refresh_rate_limit: int = Field(default=30, ge=1, le=10000)
    auth_refresh_rate_window_seconds: int = Field(default=60, ge=1)

    # Voice. Credentials are empty by default so the API can run without voice
    # in tests and environments that do not use it; /voice/token then returns a
    # clear 503 instead of minting an unusable token. `livekit_url` is returned
    # to the browser, while `livekit_internal_url` is only used server-side
    # (for example ws://livekit:7880 inside Docker).
    livekit_url: str = Field(default="ws://127.0.0.1:7880", min_length=1)
    livekit_internal_url: str = Field(default="")
    livekit_api_key: SecretStr = SecretStr("")
    livekit_api_secret: SecretStr = SecretStr("")
    livekit_agent_name: str = Field(
        default="salespilot-voice-agent",
        pattern=r"^[a-z0-9][a-z0-9_-]{2,63}$",
    )
    livekit_token_ttl_seconds: int = Field(default=600, ge=60, le=3600)

    # ------------------------------------------------------------------
    # Phase 9: knowledge base, embeddings and RAG
    # ------------------------------------------------------------------
    # Original documents are stored on a local directory in development until
    # an object store (e.g. MinIO) is configured.
    knowledge_storage_dir: str = Field(default="storage/knowledge", min_length=1)
    knowledge_max_upload_bytes: int = Field(default=20 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)
    # Document text -> semantic chunks.
    knowledge_chunk_size: int = Field(default=500, ge=50, le=2000)
    knowledge_chunk_overlap: int = Field(default=50, ge=0, le=200)

    # Embedding provider. `mock` is the default so the API, tests and default
    # stack run without downloading a model; `sentence_transformers` uses a
    # local multilingual model and requires the optional `rag` extra.
    embeddings_provider: Literal["mock", "sentence_transformers"] = "mock"
    embedding_model: str = "paraphrase-multilingual-MiniLM-L12-v2"
    # Dimensionality of the vector column. Must match the model output.
    # MiniLM-L12-v2 uses 384 dimensions.
    embedding_dimensions: int = Field(default=384, ge=1, le=4096)

    # Retrieval defaults (overridable per request).
    retrieval_top_k: int = Field(default=5, ge=1, le=50)
    retrieval_min_score: float = Field(default=0.0, ge=-1.0, le=1.0)

    @property
    def livekit_configured(self) -> bool:
        return bool(
            self.livekit_api_key.get_secret_value() and self.livekit_api_secret.get_secret_value()
        )

    @field_validator("database_url", "migration_database_url")
    @classmethod
    def _require_asyncpg_url(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith("postgresql+asyncpg://"):
            raise ValueError("Database URLs must use the postgresql+asyncpg:// scheme")
        return value

    @field_validator("redis_url")
    @classmethod
    def _require_redis_url(cls, value: str) -> str:
        if not value.startswith(("redis://", "rediss://")):
            raise ValueError("REDIS_URL must use the redis:// or rediss:// scheme")
        return value

    @field_validator("cors_allowed_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: object) -> object:
        """Accept a comma-separated environment value or a list."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("livekit_url", "livekit_internal_url")
    @classmethod
    def _require_websocket_url(cls, value: str) -> str:
        if value and not value.startswith(("ws://", "wss://")):
            raise ValueError("LiveKit URLs must use the ws:// or wss:// scheme")
        return value.rstrip("/")

    @field_validator("cors_allowed_origins")
    @classmethod
    def _validate_cors_origins(cls, value: list[str]) -> list[str]:
        for origin in value:
            if origin != "*" and not origin.startswith(("http://", "https://")):
                raise ValueError(f"Invalid CORS origin: {origin!r}")
        return value

    @model_validator(mode="after")
    def _reject_wildcard_origins_in_production(self) -> "Settings":
        if self.app_env == "production" and "*" in self.cors_allowed_origins:
            raise ValueError("Wildcard CORS origins are not allowed in production")
        return self

    @model_validator(mode="after")
    def _validate_auth_security(self) -> "Settings":
        if self.password_max_length < self.password_min_length:
            raise ValueError("PASSWORD_MAX_LENGTH must be >= PASSWORD_MIN_LENGTH")

        if self.refresh_cookie_samesite == "none" and not self.refresh_cookie_secure:
            raise ValueError("SameSite=None cookies require REFRESH_COOKIE_SECURE=true")

        if self.app_env in ("staging", "production"):
            secret = self.jwt_secret_key.get_secret_value()
            if secret == DEFAULT_JWT_SECRET:
                raise ValueError(
                    "JWT_SECRET_KEY must be set to a strong, unique value outside local development"
                )
            if len(secret) < 32:
                raise ValueError("JWT_SECRET_KEY must be at least 32 characters")
            if not self.refresh_cookie_secure:
                raise ValueError("REFRESH_COOKIE_SECURE must be true in staging and production")

        key = self.livekit_api_key.get_secret_value()
        secret = self.livekit_api_secret.get_secret_value()
        if bool(key) != bool(secret):
            raise ValueError("LIVEKIT_API_KEY and LIVEKIT_API_SECRET must be set together")
        if self.app_env in ("staging", "production") and key == "devkey":
            raise ValueError("LiveKit development credentials are not allowed outside local use")

        return self


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance.

    Cached so that settings are validated once per process and every caller
    receives the same immutable configuration.
    """
    return Settings()
