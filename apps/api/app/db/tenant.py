"""Transaction-local PostgreSQL tenant context for row-level security."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

TENANT_SETTING_NAME = "app.current_tenant_id"
USER_SETTING_NAME = "app.current_user_id"


class TenantContextError(RuntimeError):
    """Raised when tenant or user context cannot be established safely."""


def parse_tenant_id(value: str) -> UUID:
    """Validate an untrusted tenant identifier before it reaches SQL."""
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError) as exc:
        raise TenantContextError("Invalid tenant identifier") from exc


async def set_tenant_context(session: AsyncSession, organization_id: UUID) -> None:
    """Bind the tenant to the current transaction.

    The third ``set_config`` argument is ``true``, which makes the setting
    transaction-local: it disappears at COMMIT/ROLLBACK and never leaks to
    another request that reuses the pooled connection.
    """
    if not isinstance(organization_id, UUID):
        raise TenantContextError("Tenant identifier must be a UUID")
    if not session.in_transaction():
        raise TenantContextError("Tenant context must be set inside an explicit transaction")

    await session.execute(
        text("SELECT set_config(:setting, :tenant_id, true)"),
        {"setting": TENANT_SETTING_NAME, "tenant_id": str(organization_id)},
    )


async def set_user_context(session: AsyncSession, user_id: UUID) -> None:
    """Bind the authenticated user to the current transaction.

    Used by the narrowly scoped membership self-read policy, which lets a user
    list their own memberships across organizations without exposing anyone
    else's membership rows. Like the tenant setting, it is transaction-local.
    """
    if not isinstance(user_id, UUID):
        raise TenantContextError("User identifier must be a UUID")
    if not session.in_transaction():
        raise TenantContextError("User context must be set inside an explicit transaction")

    await session.execute(
        text("SELECT set_config(:setting, :user_id, true)"),
        {"setting": USER_SETTING_NAME, "user_id": str(user_id)},
    )
