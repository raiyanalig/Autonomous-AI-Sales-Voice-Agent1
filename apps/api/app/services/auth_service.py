"""Authentication use cases: registration, login, rotation, logout, selection.

Every mutating operation runs in one database transaction. Registration in
particular is atomic: user, organization, owner membership, initial settings and
the first authentication session either all exist or none do.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.schemas.auth import MembershipSummary
from app.core.audit import AuditEventType
from app.core.config import Settings, get_settings
from app.core.errors import (
    EmailAlreadyRegisteredError,
    InvalidRefreshTokenError,
    MembershipRequiredError,
    SessionRequiredError,
    WeakPasswordError,
)
from app.core.permissions import OrganizationRole
from app.core.security.emails import normalize_email
from app.core.security.passwords import (
    PasswordPolicyError,
    hash_password,
    validate_password_policy,
    verify_and_update_password,
    verify_password,
)
from app.core.security.tokens import (
    create_access_token,
    generate_csrf_token,
    generate_refresh_token,
    hash_refresh_token,
)
from app.core.slugs import unique_slug
from app.db.models.auth_session import AuthSession
from app.db.models.organization import OrganizationStatus
from app.db.models.user import User
from app.db.tenant import set_tenant_context, set_user_context
from app.db.transaction import atomic
from app.repositories.audit_repository import AuditRepository
from app.repositories.auth_session_repository import AuthSessionRepository
from app.repositories.membership_repository import MembershipRepository
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.organization_setting_repository import OrganizationSettingRepository
from app.repositories.user_repository import UserRepository
from app.services.membership_service import MembershipService


@dataclass(frozen=True)
class AuthResult:
    """Everything a route needs to build the response and set cookies."""

    user: User
    access_token: str
    expires_in: int
    refresh_token: str
    csrf_token: str
    active_organization: MembershipSummary | None
    organizations: list[MembershipSummary]


class AuthService:
    """Identity and session use cases."""

    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._users = UserRepository(session)
        self._memberships = MembershipRepository(session)
        self._organizations = OrganizationRepository(session)
        self._settings_repo = OrganizationSettingRepository(session)
        self._auth_sessions = AuthSessionRepository(session)
        self._audit = AuditRepository(session)
        self._membership_service = MembershipService(session)

    # ------------------------------------------------------------------ register
    async def register(
        self,
        *,
        full_name: str,
        email: str,
        password: str,
        organization_name: str,
        user_agent: str | None,
        ip_hash: str | None,
        request_id: str | None,
    ) -> AuthResult:
        try:
            validate_password_policy(password, self._settings)
        except PasswordPolicyError as exc:
            raise WeakPasswordError(
                details=[
                    {"field": "password", "message": message, "type": "password_policy"}
                    for message in exc.violations
                ]
            ) from exc

        normalized_email = normalize_email(email)
        password_hash = hash_password(password, self._settings)
        now = datetime.now(UTC)
        organization_id = uuid4()

        async with atomic(self._session):
            if await self._users.get_by_normalized_email(normalized_email) is not None:
                raise EmailAlreadyRegisteredError()

            user = await self._users.create(
                full_name=full_name.strip(),
                email=str(email).strip(),
                normalized_email=normalized_email,
                password_hash=password_hash,
            )

            # The new organization is its own tenant for the inserts below.
            await set_tenant_context(self._session, organization_id)
            organization = await self._organizations.create(
                name=organization_name.strip(),
                slug=unique_slug(organization_name),
                organization_id=organization_id,
            )
            await self._memberships.create(
                user_id=user.id,
                organization_id=organization_id,
                role=OrganizationRole.OWNER,
            )
            await self._settings_repo.upsert(
                organization_id=organization_id,
                key="workspace",
                value={"onboarding_completed": False, "timezone": "UTC"},
            )

            await self._audit.add(
                event_type=AuditEventType.USER_REGISTERED,
                actor_user_id=user.id,
                organization_id=organization.id,
                target_type="user",
                target_id=str(user.id),
                request_id=request_id,
            )
            await self._audit.add(
                event_type=AuditEventType.ORGANIZATION_CREATED,
                actor_user_id=user.id,
                organization_id=organization.id,
                target_type="organization",
                target_id=str(organization.id),
                request_id=request_id,
            )

            await self._users.touch_last_login(user, now)
            auth_session, refresh_token, csrf_token = await self._create_session(
                user_id=user.id,
                active_organization_id=organization.id,
                user_agent=user_agent,
                ip_hash=ip_hash,
                now=now,
            )
            summaries = await self._membership_service.list_summaries(user.id)
            active = self._membership_service.active_organization(summaries)
            access_token, expires_in = create_access_token(
                user_id=user.id,
                session_id=auth_session.id,
                organization_id=active.organization_id if active else None,
                settings=self._settings,
            )

        return AuthResult(
            user=user,
            access_token=access_token,
            expires_in=expires_in,
            refresh_token=refresh_token,
            csrf_token=csrf_token,
            active_organization=active,
            organizations=summaries,
        )

    # --------------------------------------------------------------------- login
    async def login(
        self,
        *,
        email: str,
        password: str,
        user_agent: str | None,
        ip_hash: str | None,
        request_id: str | None,
    ) -> AuthResult | None:
        """Return an auth result, or None for any invalid-credential case.

        None covers unknown email, wrong password and inactive account. The
        route returns the same generic 401 for all three, so the API does not
        reveal whether an account exists or is suspended.
        """
        normalized_email = normalize_email(email)
        now = datetime.now(UTC)

        async with atomic(self._session):
            user = await self._users.get_by_normalized_email(normalized_email)

            if user is None:
                verify_password(password, None)
                await self._audit.add(
                    event_type=AuditEventType.LOGIN_FAILED,
                    request_id=request_id,
                    metadata={"reason": "unknown_email"},
                )
                return None

            valid, updated_hash = verify_and_update_password(
                password, user.password_hash, self._settings
            )
            if not valid or not user.is_active:
                await self._audit.add(
                    event_type=AuditEventType.LOGIN_FAILED,
                    actor_user_id=user.id,
                    request_id=request_id,
                    metadata={"reason": "invalid_credentials" if not valid else "inactive"},
                )
                return None

            if updated_hash is not None:
                await self._users.set_password_hash(user, updated_hash)

            await self._users.touch_last_login(user, now)
            await set_user_context(self._session, user.id)
            auth_session, refresh_token, csrf_token = await self._create_session(
                user_id=user.id,
                active_organization_id=None,
                user_agent=user_agent,
                ip_hash=ip_hash,
                now=now,
            )
            summaries = await self._membership_service.list_summaries(user.id)
            active = self._membership_service.active_organization(summaries)
            if active is not None:
                await self._auth_sessions.set_active_organization(
                    auth_session, active.organization_id
                )
                await set_tenant_context(self._session, active.organization_id)

            await self._audit.add(
                event_type=AuditEventType.LOGIN_SUCCEEDED,
                actor_user_id=user.id,
                organization_id=active.organization_id if active else None,
                target_type="session",
                target_id=str(auth_session.id),
                request_id=request_id,
            )
            access_token, expires_in = create_access_token(
                user_id=user.id,
                session_id=auth_session.id,
                organization_id=active.organization_id if active else None,
                settings=self._settings,
            )

        return AuthResult(
            user=user,
            access_token=access_token,
            expires_in=expires_in,
            refresh_token=refresh_token,
            csrf_token=csrf_token,
            active_organization=active,
            organizations=summaries,
        )

    # ------------------------------------------------------------------- refresh
    async def refresh(
        self,
        *,
        refresh_token: str | None,
        user_agent: str | None,
        ip_hash: str | None,
        request_id: str | None,
    ) -> AuthResult | None:
        if not refresh_token:
            raise InvalidRefreshTokenError()

        token_hash = hash_refresh_token(refresh_token)
        now = datetime.now(UTC)

        async with atomic(self._session):
            current = await self._auth_sessions.get_by_refresh_hash_for_update(token_hash)
            if current is None:
                return None

            if current.revoked_at is not None:
                # A rotated token being presented again means the old value was
                # replayed. Revoke the entire family, including the live token.
                if current.replaced_by_session_id is not None:
                    await self._auth_sessions.revoke_family(
                        current.token_family_id,
                        reason="replay_detected",
                        when=now,
                    )
                    await self._audit.add(
                        event_type=AuditEventType.SESSION_REPLAY_DETECTED,
                        actor_user_id=current.user_id,
                        target_type="session_family",
                        target_id=str(current.token_family_id),
                        request_id=request_id,
                    )
                return None

            if current.expires_at <= now or current.family_expires_at <= now:
                await self._auth_sessions.revoke(current, reason="expired", when=now)
                return None

            user = await self._users.get_by_id(current.user_id)
            if user is None or not user.is_active:
                await self._auth_sessions.revoke(current, reason="user_inactive", when=now)
                return None

            await set_user_context(self._session, user.id)
            active_organization_id = current.active_organization_id
            if active_organization_id is not None:
                membership = await self._memberships.get_active(
                    user_id=user.id, organization_id=active_organization_id
                )
                if membership is None:
                    active_organization_id = None

            auth_session, new_refresh, csrf_token = await self._create_session(
                user_id=user.id,
                active_organization_id=active_organization_id,
                user_agent=user_agent,
                ip_hash=ip_hash,
                now=now,
                token_family_id=current.token_family_id,
                family_expires_at=current.family_expires_at,
            )
            await self._auth_sessions.mark_rotated(
                current,
                replaced_by_session_id=auth_session.id,
                used_at=now,
            )

            summaries = await self._membership_service.list_summaries(user.id)
            active = self._membership_service.find_active(summaries, active_organization_id)
            if active is None:
                active_organization_id = None
            else:
                await set_tenant_context(self._session, active.organization_id)

            access_token, expires_in = create_access_token(
                user_id=user.id,
                session_id=auth_session.id,
                organization_id=active_organization_id,
                settings=self._settings,
            )

        return AuthResult(
            user=user,
            access_token=access_token,
            expires_in=expires_in,
            refresh_token=new_refresh,
            csrf_token=csrf_token,
            active_organization=active,
            organizations=summaries,
        )

    # -------------------------------------------------------------------- logout
    async def logout(
        self,
        *,
        user_id: UUID,
        session_id: UUID,
        request_id: str | None,
    ) -> None:
        now = datetime.now(UTC)
        async with atomic(self._session):
            auth_session = await self._auth_sessions.get_by_id(session_id)
            if auth_session is not None and auth_session.user_id == user_id:
                await self._auth_sessions.revoke(auth_session, reason="logout", when=now)
                await self._audit.add(
                    event_type=AuditEventType.LOGOUT,
                    actor_user_id=user_id,
                    target_type="session",
                    target_id=str(session_id),
                    request_id=request_id,
                )

    async def logout_all(self, *, user_id: UUID, request_id: str | None) -> None:
        now = datetime.now(UTC)
        async with atomic(self._session):
            await self._auth_sessions.revoke_all_for_user(user_id, reason="logout_all", when=now)
            await self._audit.add(
                event_type=AuditEventType.LOGOUT_ALL,
                actor_user_id=user_id,
                target_type="user",
                target_id=str(user_id),
                request_id=request_id,
            )

    # --------------------------------------------------------- select organization
    async def select_organization(
        self,
        *,
        user: User,
        session_id: UUID,
        organization_id: UUID,
        request_id: str | None,
    ) -> AuthResult:
        now = datetime.now(UTC)
        async with atomic(self._session):
            await self._membership_service.require_active_membership(
                user_id=user.id, organization_id=organization_id
            )
            await set_tenant_context(self._session, organization_id)
            organization = await self._membership_service.get_organization_or_raise(organization_id)
            if organization.status is not OrganizationStatus.ACTIVE:
                raise MembershipRequiredError()

            auth_session = await self._auth_sessions.get_by_id(session_id)
            if auth_session is None or auth_session.user_id != user.id:
                raise SessionRequiredError()

            await self._auth_sessions.set_active_organization(auth_session, organization_id)
            auth_session.last_used_at = now

            summaries = await self._membership_service.list_summaries(user.id)
            active = self._membership_service.find_active(summaries, organization_id)
            if active is None:
                raise MembershipRequiredError()

            await set_tenant_context(self._session, organization_id)
            await self._audit.add(
                event_type=AuditEventType.ORGANIZATION_SELECTED,
                actor_user_id=user.id,
                organization_id=organization_id,
                target_type="organization",
                target_id=str(organization_id),
                request_id=request_id,
            )
            access_token, expires_in = create_access_token(
                user_id=user.id,
                session_id=auth_session.id,
                organization_id=organization_id,
                settings=self._settings,
            )
            csrf_token = generate_csrf_token()
            refresh_token = ""  # the refresh cookie is unchanged by selection

        return AuthResult(
            user=user,
            access_token=access_token,
            expires_in=expires_in,
            refresh_token=refresh_token,
            csrf_token=csrf_token,
            active_organization=active,
            organizations=summaries,
        )

    # ------------------------------------------------------------------------ me
    async def me(
        self, *, user: User, active_organization_id: UUID | None
    ) -> tuple[list[MembershipSummary], MembershipSummary | None]:
        async with atomic(self._session):
            summaries = await self._membership_service.list_summaries(user.id)
            active = self._membership_service.find_active(summaries, active_organization_id)
        return summaries, active

    # ------------------------------------------------------------------- helpers
    async def _create_session(
        self,
        *,
        user_id: UUID,
        active_organization_id: UUID | None,
        user_agent: str | None,
        ip_hash: str | None,
        now: datetime,
        token_family_id: UUID | None = None,
        family_expires_at: datetime | None = None,
    ) -> tuple[AuthSession, str, str]:
        family_expires = family_expires_at or (
            now + timedelta(days=self._settings.refresh_token_family_days)
        )
        expires_at = min(
            now + timedelta(days=self._settings.refresh_token_expire_days),
            family_expires,
        )
        refresh_token = generate_refresh_token()
        auth_session = await self._auth_sessions.create(
            user_id=user_id,
            refresh_token_hash=hash_refresh_token(refresh_token),
            token_family_id=token_family_id or uuid4(),
            expires_at=expires_at,
            family_expires_at=family_expires,
            active_organization_id=active_organization_id,
            user_agent=user_agent,
            ip_hash=ip_hash,
        )
        return auth_session, refresh_token, generate_csrf_token()
