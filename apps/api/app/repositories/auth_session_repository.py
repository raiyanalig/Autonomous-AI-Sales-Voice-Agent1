"""Authentication-session persistence with row locking for rotation."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.auth_session import AuthSession


class AuthSessionRepository:
    """Session statements. Never commits."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        user_id: UUID,
        refresh_token_hash: str,
        token_family_id: UUID,
        expires_at: datetime,
        family_expires_at: datetime,
        active_organization_id: UUID | None = None,
        user_agent: str | None = None,
        ip_hash: str | None = None,
        session_id: UUID | None = None,
    ) -> AuthSession:
        auth_session = AuthSession(
            id=session_id or uuid4(),
            user_id=user_id,
            refresh_token_hash=refresh_token_hash,
            token_family_id=token_family_id,
            active_organization_id=active_organization_id,
            user_agent=user_agent[:255] if user_agent else None,
            ip_hash=ip_hash,
            expires_at=expires_at,
            family_expires_at=family_expires_at,
        )
        self._session.add(auth_session)
        await self._session.flush()
        return auth_session

    async def get_by_id(self, session_id: UUID) -> AuthSession | None:
        return await self._session.get(AuthSession, session_id, populate_existing=True)

    async def get_by_refresh_hash_for_update(self, refresh_token_hash: str) -> AuthSession | None:
        """Lock the row for rotation.

        Concurrent refreshes with the same token serialize here. The first
        rotates and revokes the row; the second observes the revoked row and is
        treated as replay, which revokes the family.
        """
        result = await self._session.execute(
            select(AuthSession)
            .where(AuthSession.refresh_token_hash == refresh_token_hash)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def mark_rotated(
        self,
        auth_session: AuthSession,
        *,
        replaced_by_session_id: UUID,
        used_at: datetime,
    ) -> None:
        auth_session.revoked_at = used_at
        auth_session.revoked_reason = "rotated"
        auth_session.last_used_at = used_at
        auth_session.replaced_by_session_id = replaced_by_session_id
        await self._session.flush()

    async def revoke(
        self,
        auth_session: AuthSession,
        *,
        reason: str,
        when: datetime,
    ) -> None:
        if auth_session.revoked_at is None:
            auth_session.revoked_at = when
            auth_session.revoked_reason = reason
            await self._session.flush()

    async def revoke_family(
        self,
        token_family_id: UUID,
        *,
        reason: str,
        when: datetime,
    ) -> None:
        await self._session.execute(
            update(AuthSession)
            .where(
                AuthSession.token_family_id == token_family_id,
                AuthSession.revoked_at.is_(None),
            )
            .values(revoked_at=when, revoked_reason=reason)
        )
        await self._session.flush()

    async def revoke_all_for_user(
        self,
        user_id: UUID,
        *,
        reason: str,
        when: datetime,
    ) -> None:
        await self._session.execute(
            update(AuthSession)
            .where(
                AuthSession.user_id == user_id,
                AuthSession.revoked_at.is_(None),
            )
            .values(revoked_at=when, revoked_reason=reason)
        )
        await self._session.flush()

    async def set_active_organization(
        self, auth_session: AuthSession, organization_id: UUID | None
    ) -> None:
        auth_session.active_organization_id = organization_id
        await self._session.flush()
