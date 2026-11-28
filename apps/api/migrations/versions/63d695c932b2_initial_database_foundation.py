"""initial database foundation

Revision ID: 63d695c932b2
Revises:
Create Date: 2026-11-28 05:25:46.257730

Reviewed and extended by hand after autogeneration:

* enables pgvector for future RAG work;
* creates organizations and organization_settings;
* applies row-level security with transaction-scoped tenant context;
* grants the restricted runtime role access without letting it own tables.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import get_settings

# revision identifiers, used by Alembic.
revision: str = "63d695c932b2"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TENANT_PREDICATE = "nullif(current_setting('app.current_tenant_id', true), '')::uuid"


def _runtime_role() -> str:
    role = get_settings().database_runtime_role
    # Identifiers cannot be parameterized; restrict to a safe shape. The value
    # comes from validated application settings, never from a request.
    if not role.replace("_", "").isalnum() or not role[0].isalpha():
        raise ValueError("Unsafe database runtime role name")
    return role


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "organizations",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "active",
                "suspended",
                name="organization_status",
                native_enum=False,
                length=20,
            ),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organizations")),
        sa.UniqueConstraint("slug", name=op.f("uq_organizations_slug")),
        sa.CheckConstraint(
            "status IN ('active', 'suspended')",
            name=op.f("ck_organizations_organization_status_check"),
        ),
    )
    op.create_table(
        "organization_settings",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("value", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_organization_settings_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organization_settings")),
        sa.UniqueConstraint(
            "organization_id",
            "key",
            name="uq_organization_settings_organization_id_key",
        ),
    )

    # Row-level security: reads and writes must match the transaction-local
    # tenant. Missing context yields NULL, so no rows match.
    op.execute("ALTER TABLE organizations ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE organizations FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY organizations_tenant_isolation ON organizations
        USING (id = {_TENANT_PREDICATE})
        WITH CHECK (id = {_TENANT_PREDICATE})
        """
    )

    op.execute("ALTER TABLE organization_settings ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE organization_settings FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY organization_settings_tenant_isolation
        ON organization_settings
        USING (organization_id = {_TENANT_PREDICATE})
        WITH CHECK (organization_id = {_TENANT_PREDICATE})
        """
    )

    role = _runtime_role()
    op.execute(f"GRANT USAGE ON SCHEMA public TO {role}")
    op.execute(
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON organizations, organization_settings TO {role}"
    )
    # New tables created by the migration role are usable by the runtime role;
    # RLS still governs which rows are visible.
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {role}"
    )


def downgrade() -> None:
    role = _runtime_role()
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        f"REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLES FROM {role}"
    )

    op.execute(
        "DROP POLICY IF EXISTS organization_settings_tenant_isolation ON organization_settings"
    )
    op.execute("ALTER TABLE organization_settings NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE organization_settings DISABLE ROW LEVEL SECURITY")

    op.execute("DROP POLICY IF EXISTS organizations_tenant_isolation ON organizations")
    op.execute("ALTER TABLE organizations NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE organizations DISABLE ROW LEVEL SECURITY")

    op.drop_table("organization_settings")
    op.drop_table("organizations")

    op.execute("DROP EXTENSION IF EXISTS vector")
