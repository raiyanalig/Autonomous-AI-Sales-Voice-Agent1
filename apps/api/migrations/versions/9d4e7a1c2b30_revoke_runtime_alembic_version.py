"""revoke runtime privileges on alembic_version

The runtime role needs the business tables, not Alembic's bookkeeping. The
initial migration granted the runtime role DML on every table created by the
migration role (via default privileges), which also covered ``alembic_version``.
Revoking it keeps the runtime role at the least privilege it actually needs.

Revision ID: 9d4e7a1c2b30
Revises: 63d695c932b2
Create Date: 2026-11-28
"""

from collections.abc import Sequence

from alembic import op

from app.core.config import get_settings

# revision identifiers, used by Alembic.
revision: str = "9d4e7a1c2b30"
down_revision: str | Sequence[str] | None = "63d695c932b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _runtime_role() -> str:
    role = get_settings().database_runtime_role
    # Identifiers cannot be parameterized; restrict to a safe shape. The value
    # comes from validated application settings, never from a request.
    if not role.replace("_", "").isalnum() or not role[0].isalpha():
        raise ValueError("Unsafe database runtime role name")
    return role


def upgrade() -> None:
    op.execute(f"REVOKE ALL PRIVILEGES ON TABLE alembic_version FROM {_runtime_role()}")


def downgrade() -> None:
    op.execute(
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE alembic_version TO {_runtime_role()}"
    )
