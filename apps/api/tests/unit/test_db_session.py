"""Unit tests for engine and session factory configuration."""

import pytest

from app.core.config import Settings
from app.db.session import (
    SessionFactory,
    build_engine,
    check_database_connection,
    get_db_session,
)


async def test_build_engine_uses_asyncpg_with_configured_pool() -> None:
    settings = Settings(
        _env_file=None,
        database_pool_size=7,
        database_max_overflow=3,
        database_pool_timeout=12.0,
        database_echo=False,
    )

    engine = build_engine(settings)
    try:
        assert engine.url.drivername == "postgresql+asyncpg"
        assert engine.pool.size() == 7
        assert engine.pool.timeout() == 12.0
        assert engine.echo is False
        assert engine.pool._pre_ping is True  # pool_pre_ping is enabled
    finally:
        await engine.dispose()


def test_session_factory_does_not_expire_objects_on_commit() -> None:
    assert SessionFactory.kw["expire_on_commit"] is False
    assert SessionFactory.kw["autoflush"] is False


async def test_get_db_session_rolls_back_when_the_caller_raises(monkeypatch) -> None:
    class FakeSession:
        rolled_back = False

        async def rollback(self) -> None:
            self.rolled_back = True

    session = FakeSession()

    class FakeSessionContext:
        async def __aenter__(self) -> FakeSession:
            return session

        async def __aexit__(self, *exc_info: object) -> bool:
            return False

    monkeypatch.setattr("app.db.session.SessionFactory", lambda: FakeSessionContext())

    dependency = get_db_session()
    assert await anext(dependency) is session
    with pytest.raises(RuntimeError, match="boom"):
        await dependency.athrow(RuntimeError("boom"))

    assert session.rolled_back is True


async def test_check_database_connection_returns_false_when_engine_fails(
    monkeypatch,
) -> None:
    class FailingEngine:
        def connect(self) -> None:
            raise RuntimeError("database down")

    monkeypatch.setattr("app.db.session.engine", FailingEngine())

    assert await check_database_connection() is False
