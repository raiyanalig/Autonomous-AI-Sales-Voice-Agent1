"""Global user persistence. Users are not tenant-scoped."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.user import User


class UserRepository:
    """Identity lookups and writes. Never commits."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        full_name: str,
        email: str,
        normalized_email: str,
        password_hash: str,
        user_id: UUID | None = None,
    ) -> User:
        user = User(
            id=user_id or uuid4(),
            full_name=full_name,
            email=email,
            normalized_email=normalized_email,
            password_hash=password_hash,
            is_active=True,
        )
        self._session.add(user)
        await self._session.flush()
        return user

    async def get_by_id(self, user_id: UUID, *, for_update: bool = False) -> User | None:
        if for_update:
            result = await self._session.execute(
                select(User).where(User.id == user_id).with_for_update()
            )
            return result.scalar_one_or_none()
        return await self._session.get(User, user_id, populate_existing=True)

    async def get_by_normalized_email(
        self, normalized_email: str, *, for_update: bool = False
    ) -> User | None:
        statement = select(User).where(User.normalized_email == normalized_email)
        if for_update:
            statement = statement.with_for_update()
        result = await self._session.execute(statement)
        return result.scalar_one_or_none()

    async def set_password_hash(self, user: User, password_hash: str) -> None:
        user.password_hash = password_hash
        await self._session.flush()

    async def touch_last_login(self, user: User, when: datetime) -> None:
        user.last_login_at = when
        await self._session.flush()
