"""Shared Pytest fixtures for API and isolated PostgreSQL database tests."""

import os
from pathlib import Path
from typing import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.config import settings
from app.database.dependencies import get_db
from app.database.session import create_sqlalchemy_engine
from app.main import create_application

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _resolve_test_database_url() -> str | None:
    """Resolve TEST_DATABASE_URL from env/settings, guarding against dev DB misuse."""
    test_url = os.getenv("TEST_DATABASE_URL") or settings.TEST_DATABASE_URL
    if not test_url:
        return None
    if settings.DATABASE_URL and test_url == settings.DATABASE_URL:
        raise RuntimeError(
            "TEST_DATABASE_URL must point to an isolated test database, not DATABASE_URL."
        )
    return test_url


@pytest.fixture
def client() -> Iterator[TestClient]:
    """Provide a FastAPI TestClient that does not re-raise server exceptions into tests."""
    application = create_application()
    with TestClient(application, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def test_db_engine() -> Iterator[Engine]:
    """Run Alembic migrations against an isolated PostgreSQL test database."""
    test_url = _resolve_test_database_url()
    if not test_url:
        pytest.skip("TEST_DATABASE_URL is not set; skipping PostgreSQL integration tests.")

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", test_url)

    # Apply full migration history to a clean schema in the isolated test DB
    engine = create_sqlalchemy_engine(test_url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))

    command.upgrade(alembic_cfg, "head", tag=None)

    try:
        yield engine
    finally:
        with engine.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
        engine.dispose()


@pytest.fixture
def db_session(test_db_engine: Engine) -> Iterator[Session]:
    """Provide a clean PostgreSQL session per test and truncate tables on teardown."""
    TestingSessionLocal = sessionmaker(
        bind=test_db_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
        with test_db_engine.begin() as conn:
            conn.execute(
                text(
                    "TRUNCATE TABLE customer_memory_facts, customer_memory_preferences, "
                    "audit_logs, document_chunks, knowledge_documents, "
                    "call_summaries, messages, conversations, appointments, leads, "
                    "customers, users, tenants RESTART IDENTITY CASCADE;"
                )
            )


@pytest.fixture
def db_client(
    test_db_engine: Engine,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[TestClient]:
    """Provide a FastAPI TestClient wired to the isolated PostgreSQL test session."""
    test_url = _resolve_test_database_url()
    assert test_url is not None
    monkeypatch.setattr(settings, "DATABASE_URL", test_url)

    application = create_application()

    def _override_get_db() -> Iterator[Session]:
        try:
            yield db_session
        except Exception:
            db_session.rollback()
            raise

    application.dependency_overrides[get_db] = _override_get_db
    with TestClient(application, raise_server_exceptions=False) as test_client:
        yield test_client
    application.dependency_overrides.clear()
