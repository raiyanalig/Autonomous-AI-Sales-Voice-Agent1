"""Environment-based application settings powered by Pydantic."""

from functools import lru_cache
from typing import List, Literal, Optional

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

VALID_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


class Settings(BaseSettings):
    """Central configuration for the SalesPilot AI backend.

    Loads values from environment variables or `.env` files and validates
    critical invariants at startup.
    """

    APP_NAME: str = "SalesPilot AI"
    APP_VERSION: str = "0.8.0"
    API_VERSION: str = "v1"
    APP_DESCRIPTION: str = (
        "Autonomous AI Sales Agent & Intelligent CRM API. "
        "Module 8 adds Voice AI (STT & TTS), multilingual support (English, Hindi, Punjabi), "
        "real-time dashboard analytics, and production container deployment."
    )
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = Field(default=8000, ge=1, le=65535)
    API_V1_PREFIX: str = "/api/v1"

    REQUEST_ID_HEADER: str = "X-Request-ID"

    # --- Database (PostgreSQL + SQLAlchemy 2.x + psycopg) ---
    DATABASE_URL: Optional[str] = None
    TEST_DATABASE_URL: Optional[str] = None
    DB_POOL_SIZE: int = Field(default=5, ge=1, le=50)
    DB_MAX_OVERFLOW: int = Field(default=10, ge=0, le=100)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=1, le=120)
    DB_POOL_RECYCLE: int = Field(default=1800, ge=60)
    DB_ECHO: bool = False

    # --- LLM / Generative AI (Module 4) ---
    LLM_PROVIDER: Literal["gemini", "mock"] = "gemini"
    GEMINI_API_KEY: Optional[str] = Field(default=None, repr=False)
    LLM_MODEL: str = "gemini-2.5-flash"
    LLM_TEMPERATURE: float = Field(default=0.3, ge=0.0, le=1.0)
    LLM_MAX_OUTPUT_TOKENS: int = Field(default=512, ge=64, le=4096)
    LLM_TIMEOUT_SECONDS: float = Field(default=30.0, ge=1.0, le=120.0)
    # Application conversation history limit (distinct from the model's token context window)
    LLM_CONTEXT_MESSAGE_LIMIT: int = Field(default=10, ge=1, le=50)
    DEMO_COMPANY_KNOWLEDGE: Optional[str] = None

    # --- Contextual Customer Memory (Module 5) ---
    MEMORY_EXTRACTION_ENABLED: bool = True
    MEMORY_CONFIDENCE_THRESHOLD: float = Field(default=0.75, ge=0.0, le=1.0)
    MEMORY_DEFAULT_RETENTION_DAYS: int = Field(default=180, ge=1, le=3650)
    MEMORY_RETRIEVAL_LIMIT: int = Field(default=8, ge=1, le=25)
    MEMORY_CONTEXT_MAX_CHARS: int = Field(default=1200, ge=200, le=4000)
    # Only enable memory for fictional development fixtures when explicitly configured
    DEMO_FIXTURE_MEMORY_ENABLED: bool = False

    # --- RAG, Lead Qualification & Sentiment Analysis (Module 6) ---
    EMBEDDING_MODEL: str = "gemini-embedding-001"
    EMBEDDING_DIMENSIONS: int = Field(default=768, ge=64, le=3072)
    RAG_CHUNK_SIZE: int = Field(default=600, ge=100, le=4000)
    RAG_CHUNK_OVERLAP: int = Field(default=100, ge=0, le=1000)
    RAG_TOP_K: int = Field(default=4, ge=1, le=20)
    RAG_MIN_SIMILARITY: float = Field(default=0.25, ge=0.0, le=1.0)
    RAG_MAX_FILE_SIZE_BYTES: int = Field(default=5 * 1024 * 1024, ge=1024)

    # --- Agentic AI & Appointment Scheduling (Module 7) ---
    AGENT_MAX_TOOL_STEPS: int = Field(default=5, ge=1, le=12)
    APPOINTMENT_WORK_START_HOUR: int = Field(default=9, ge=0, le=23)
    APPOINTMENT_WORK_END_HOUR: int = Field(default=17, ge=1, le=24)
    APPOINTMENT_DEFAULT_DURATION_MINUTES: int = Field(default=30, ge=15, le=180)

    # --- Voice AI, STT, TTS & Multilingual (Module 8) ---
    STT_PROVIDER: Literal["deepgram", "whisper", "mock"] = "deepgram"
    DEEPGRAM_API_KEY: Optional[str] = Field(default=None, repr=False)
    DEEPGRAM_MODEL: str = "nova-2"
    OPENAI_API_KEY: Optional[str] = Field(default=None, repr=False)
    WHISPER_MODEL: str = "whisper-1"
    STT_TIMEOUT_SECONDS: float = Field(default=30.0, ge=1.0, le=120.0)
    VOICE_MAX_AUDIO_BYTES: int = Field(default=10 * 1024 * 1024, ge=1024)

    TTS_PROVIDER: Literal["elevenlabs", "mock"] = "elevenlabs"
    ELEVENLABS_API_KEY: Optional[str] = Field(default=None, repr=False)
    ELEVENLABS_VOICE_ID: str = "21m00Tcm4TlvDq8ikWAM"
    ELEVENLABS_VOICE_ID_HI: Optional[str] = None
    ELEVENLABS_VOICE_ID_PA: Optional[str] = None
    ELEVENLABS_MODEL_ID: str = "eleven_multilingual_v2"
    ELEVENLABS_STABILITY: float = Field(default=0.5, ge=0.0, le=1.0)
    ELEVENLABS_SIMILARITY_BOOST: float = Field(default=0.75, ge=0.0, le=1.0)
    TTS_TIMEOUT_SECONDS: float = Field(default=30.0, ge=1.0, le=120.0)
    TTS_CACHE_TTL_SECONDS: int = Field(default=600, ge=10, le=86400)
    TTS_CACHE_MAX_ENTRIES: int = Field(default=128, ge=1, le=2048)

    # Accepts either a comma-separated string or a JSON list in .env
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOWED_METHODS: List[str] = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
    CORS_ALLOWED_HEADERS: List[str] = [
        "Accept",
        "Authorization",
        "Content-Type",
        "X-Request-ID",
    ]

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @field_validator("LOG_LEVEL")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        """Ensure LOG_LEVEL maps to a recognized Python logging level."""
        normalized = value.strip().upper()
        if normalized not in VALID_LOG_LEVELS:
            raise ValueError(
                f"LOG_LEVEL must be one of {', '.join(VALID_LOG_LEVELS)}, got '{value}'."
            )
        return normalized

    @field_validator("API_V1_PREFIX")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        """Normalize API prefix to start with '/' and omit trailing slashes."""
        cleaned = value.strip()
        if not cleaned.startswith("/"):
            cleaned = f"/{cleaned}"
        return cleaned.rstrip("/") or "/api/v1"

    @field_validator("CORS_ORIGINS", "CORS_ALLOWED_METHODS", "CORS_ALLOWED_HEADERS", mode="before")
    @classmethod
    def parse_comma_separated_list(cls, value: str | List[str]) -> List[str]:
        """Allow comma-separated strings from environment variables."""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator(
        "DATABASE_URL",
        "TEST_DATABASE_URL",
        "GEMINI_API_KEY",
        "DEMO_COMPANY_KNOWLEDGE",
        "DEEPGRAM_API_KEY",
        "OPENAI_API_KEY",
        "ELEVENLABS_API_KEY",
        "ELEVENLABS_VOICE_ID_HI",
        "ELEVENLABS_VOICE_ID_PA",
    )
    @classmethod
    def normalize_optional_secrets_and_urls(cls, value: Optional[str]) -> Optional[str]:
        """Strip whitespace and treat empty optional strings as unset."""
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @model_validator(mode="after")
    def validate_production_safety(self) -> "Settings":
        """Enforce stricter security defaults when ENVIRONMENT is 'production'."""
        if self.ENVIRONMENT == "production":
            if self.DEBUG:
                raise ValueError("DEBUG must be False when ENVIRONMENT is 'production'.")
            if "*" in self.CORS_ORIGINS and self.CORS_ALLOW_CREDENTIALS:
                raise ValueError(
                    "Wildcard '*' in CORS_ORIGINS is not allowed with credentials in production."
                )
            if self.LLM_PROVIDER == "mock":
                raise ValueError(
                    "LLM_PROVIDER='mock' is not allowed when ENVIRONMENT is 'production'."
                )
            if self.STT_PROVIDER == "mock":
                raise ValueError(
                    "STT_PROVIDER='mock' is not allowed when ENVIRONMENT is 'production'."
                )
            if self.TTS_PROVIDER == "mock":
                raise ValueError(
                    "TTS_PROVIDER='mock' is not allowed when ENVIRONMENT is 'production'."
                )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance to avoid repeated .env parsing."""
    return Settings()


settings = get_settings()
