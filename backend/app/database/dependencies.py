"""FastAPI database session dependency with automatic cleanup and rollback."""

from typing import Generator

from sqlalchemy.orm import Session

from app.database.session import SessionLocal


def get_db() -> Generator[Session, None, None]:
    """Provide a scoped SQLAlchemy Session per request and ensure clean teardown.

    Rolls back active transactions on unhandled exceptions and always closes
    the session so pooled connections return cleanly to the pool.
    """
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
