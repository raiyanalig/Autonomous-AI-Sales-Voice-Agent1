"""Transaction boundary helpers for request-scoped sessions.

FastAPI dependencies may already have executed a read on the request session
(for example to validate an access token), which opens SQLAlchemy's implicit
transaction. Services still need a clear commit/rollback boundary, so
:func:`atomic` joins the existing transaction instead of calling
``session.begin()`` a second time.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession


async def ensure_transaction(session: AsyncSession) -> None:
    """Open the session's implicit transaction if it is not already open."""
    if not session.in_transaction():
        await session.begin()


@asynccontextmanager
async def atomic(session: AsyncSession) -> AsyncIterator[None]:
    """Run a block atomically and commit on success.

    If the caller already opened a transaction, it is committed here so the
    whole request (including dependency reads) shares one boundary. On failure
    the transaction is rolled back and the exception propagates.
    """
    if session.in_transaction():
        try:
            yield
        except BaseException:
            await session.rollback()
            raise
        else:
            await session.commit()
        return

    async with session.begin():
        yield
