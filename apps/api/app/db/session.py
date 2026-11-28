"""Async SQLAlchemy engine, session factory and readiness probe."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings
from app.core.logging import API_LOGGER_NAME

logger = logging.getLogger(API_LOGGER_NAME)


def build_engine(settings: Settings | None = None) -> AsyncEngine:
    """Create an async engine from centralized settings.

    Kept as a factory so tests can inspect pool configuration without
    connecting, and so future read replicas can be added deliberately.
    """
    resolved = settings or get_settings()
    return create_async_engine(
        resolved.database_url.get_secret_value(),
        pool_size=resolved.database_pool_size,
        max_overflow=resolved.database_max_overflow,
        pool_timeout=resolved.database_pool_timeout,
        pool_pre_ping=True,
        echo=resolved.database_echo,
    )


engine: AsyncEngine = build_engine()
SessionFactory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one session per request.

    The session is never shared across concurrent tasks. Commit and rollback
    are the caller's responsibility; an unhandled exception rolls back.
    """
    async with SessionFactory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def check_database_connection() -> bool:
    """Return True when a lightweight query succeeds."""
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return True
    except Exception:
        # Never log the connection string or the driver exception message: it
        # can contain host details. The structured event is enough to alert on.
        logger.warning(
            "Database readiness check failed",
            extra={"event": "readiness.database_failed"},
        )
        return False


async def dispose_engine() -> None:
    """Release pooled connections during application shutdown."""
    await engine.dispose()
