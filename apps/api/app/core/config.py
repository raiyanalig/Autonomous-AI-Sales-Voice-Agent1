"""Centralized application configuration.

All application settings are read from environment variables (and, for local
development, from the API service's own ``.env`` file). No other module should
read ``os.environ`` directly.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BASE_DIR / ".env"

AppEnvironment = Literal["local", "development", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    """Validated application settings."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = Field(default="SalesPilot AI API", min_length=1)
    app_version: str = Field(default="0.1.0", min_length=1)
    app_env: AppEnvironment = "local"
    debug: bool = True
    log_level: LogLevel = "INFO"
    api_v1_prefix: str = Field(default="/api/v1", pattern=r"^/")


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance.

    Cached so that settings are validated once per process and every caller
    receives the same immutable configuration.
    """
    return Settings()
