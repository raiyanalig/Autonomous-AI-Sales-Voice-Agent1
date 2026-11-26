"""Synchronous SQLAlchemy 2.x engine, connection pooling, and session management."""

from typing import Optional

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.logging import logger


class DatabaseConfigurationError(RuntimeError):
    """Raised when a database operation is attempted without a valid DATABASE_URL."""


_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker[Session]] = None
_configured_url: Optional[str] = None


def create_sqlalchemy_engine(database_url: str) -> Engine:
    """Create a pooled SQLAlchemy 2.x engine for PostgreSQL using psycopg."""
    return create_engine(
        database_url,
        echo=settings.DB_ECHO,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_timeout=settings.DB_POOL_TIMEOUT,
        pool_recycle=settings.DB_POOL_RECYCLE,
        pool_pre_ping=True,
        future=True,
    )


def get_engine() -> Engine:
    """Return the cached SQLAlchemy Engine, initializing it from settings if needed."""
    global _engine, _session_factory, _configured_url

    db_url = settings.DATABASE_URL
    if not db_url:
        raise DatabaseConfigurationError(
            "DATABASE_URL is not configured. Set DATABASE_URL in .env to enable PostgreSQL."
        )

    if _engine is None or _configured_url != db_url:
        if _engine is not None:
            _engine.dispose()
        _engine = create_sqlalchemy_engine(db_url)
        _session_factory = sessionmaker(
            bind=_engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
            class_=Session,
        )
        _configured_url = db_url
        logger.info("Initialized SQLAlchemy PostgreSQL engine with connection pooling.")

    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the configured sessionmaker bound to the active PostgreSQL engine."""
    get_engine()
    assert _session_factory is not None
    return _session_factory


def SessionLocal() -> Session:
    """Create a new synchronous SQLAlchemy Session."""
    factory = get_session_factory()
    return factory()


def reset_engine() -> None:
    """Dispose the active engine and clear cached factories (used in tests/shutdown)."""
    global _engine, _session_factory, _configured_url
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
    _configured_url = None


def check_database_connection() -> tuple[str, str]:
    """Verify PostgreSQL connectivity with a lightweight SELECT 1 probe.

    Returns:
        (status, detail) where status is 'ok', 'not_configured', or 'unavailable'.
    """
    if not settings.DATABASE_URL:
        return (
            "not_configured",
            "DATABASE_URL is not set. Configure PostgreSQL in .env to enable connectivity checks.",
        )

    try:
        engine = get_engine()
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return ("ok", "PostgreSQL connection pool responded to SELECT 1.")
    except SQLAlchemyError as exc:
        logger.error("PostgreSQL readiness check failed: %s", type(exc).__name__)
        return ("unavailable", f"PostgreSQL connection failed ({type(exc).__name__}).")
