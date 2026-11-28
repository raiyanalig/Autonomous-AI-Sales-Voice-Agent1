"""phase5 crm companies contacts leads activities

Revision ID: 81fa3e222de6
Revises: faa978fb2290
Create Date: 2026-11-28 09:40:39.974404

Reviewed and extended by hand after autogeneration:

* four tenant-owned CRM tables with organization foreign keys and indexes;
* row-level security on every table using the transaction-local tenant id;
* grants for the restricted runtime role.

The default pipeline is a fixed enum (new -> contacted -> qualified ->
demo_scheduled -> proposal -> won/lost); no pipeline table is introduced.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.core.config import get_settings

# revision identifiers, used by Alembic.
revision: str = "81fa3e222de6"
down_revision: str | Sequence[str] | None = "faa978fb2290"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TENANT_PREDICATE = "nullif(current_setting('app.current_tenant_id', true), '')::uuid"
_CRM_TABLES = ("companies", "contacts", "leads", "activities")


def _runtime_role() -> str:
    role = get_settings().database_runtime_role
    if not role.replace("_", "").isalnum() or not role[0].isalpha():
        raise ValueError("Unsafe database runtime role name")
    return role


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("website", sa.String(length=255), nullable=True),
        sa.Column("industry", sa.String(length=100), nullable=True),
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
            name=op.f("fk_companies_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_companies")),
    )
    op.create_index("ix_companies_organization_id", "companies", ["organization_id"])
    op.create_index("ix_companies_organization_id_name", "companies", ["organization_id", "name"])

    op.create_table(
        "contacts",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("job_title", sa.String(length=120), nullable=True),
        sa.Column("company_id", sa.UUID(), nullable=True),
        sa.Column(
            "preferred_language",
            sa.Enum(
                "english",
                "hindi",
                name="preferred_language",
                native_enum=False,
                length=20,
            ),
            server_default="english",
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
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_contacts_company_id_companies"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_contacts_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contacts")),
    )
    op.create_index("ix_contacts_company_id", "contacts", ["company_id"])
    op.create_index("ix_contacts_organization_id", "contacts", ["organization_id"])
    op.create_index("ix_contacts_organization_id_email", "contacts", ["organization_id", "email"])

    op.create_table(
        "leads",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("contact_id", sa.UUID(), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column(
            "source",
            sa.Enum(
                "website",
                "referral",
                "outbound",
                "event",
                "other",
                name="lead_source",
                native_enum=False,
                length=20,
            ),
            server_default="other",
            nullable=False,
        ),
        sa.Column(
            "priority",
            sa.Enum(
                "low",
                "medium",
                "high",
                name="lead_priority",
                native_enum=False,
                length=10,
            ),
            server_default="medium",
            nullable=False,
        ),
        sa.Column(
            "stage",
            sa.Enum(
                "new",
                "contacted",
                "qualified",
                "demo_scheduled",
                "proposal",
                "won",
                "lost",
                name="lead_stage",
                native_enum=False,
                length=20,
            ),
            server_default="new",
            nullable=False,
        ),
        sa.Column("assigned_membership_id", sa.UUID(), nullable=True),
        sa.Column("estimated_value", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "estimated_value IS NULL OR estimated_value >= 0",
            name=op.f("ck_leads_lead_estimated_value_non_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["assigned_membership_id"],
            ["organization_memberships.id"],
            name=op.f("fk_leads_assigned_membership_id_organization_memberships"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_leads_company_id_companies"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["contact_id"],
            ["contacts.id"],
            name=op.f("fk_leads_contact_id_contacts"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_leads_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_leads")),
    )
    op.create_index("ix_leads_assigned_membership_id", "leads", ["assigned_membership_id"])
    op.create_index("ix_leads_company_id", "leads", ["company_id"])
    op.create_index("ix_leads_contact_id", "leads", ["contact_id"])
    op.create_index(
        "ix_leads_organization_id_archived_at", "leads", ["organization_id", "archived_at"]
    )
    op.create_index("ix_leads_organization_id_stage", "leads", ["organization_id", "stage"])

    op.create_table(
        "activities",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("lead_id", sa.UUID(), nullable=False),
        sa.Column(
            "activity_type",
            sa.Enum(
                "call",
                "email",
                "meeting",
                "note",
                "task",
                name="activity_type",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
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
            ["lead_id"],
            ["leads.id"],
            name=op.f("fk_activities_lead_id_leads"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_activities_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_activities")),
    )
    op.create_index("ix_activities_lead_id_created_at", "activities", ["lead_id", "created_at"])
    op.create_index("ix_activities_organization_id", "activities", ["organization_id"])

    # ------------------------------------------------------------- tenant RLS
    for table in _CRM_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"""
            CREATE POLICY {table}_tenant_isolation ON {table}
            USING (organization_id = {_TENANT_PREDICATE})
            WITH CHECK (organization_id = {_TENANT_PREDICATE})
            """
        )

    role = _runtime_role()
    op.execute(
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON companies, contacts, leads, activities TO {role}"
    )


def downgrade() -> None:
    role = _runtime_role()
    op.execute(f"REVOKE ALL PRIVILEGES ON companies, contacts, leads, activities FROM {role}")

    for table in reversed(_CRM_TABLES):
        op.execute(f"DROP POLICY IF EXISTS {table}_tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    op.drop_index("ix_activities_organization_id", table_name="activities")
    op.drop_index("ix_activities_lead_id_created_at", table_name="activities")
    op.drop_table("activities")
    op.drop_index("ix_leads_organization_id_stage", table_name="leads")
    op.drop_index("ix_leads_organization_id_archived_at", table_name="leads")
    op.drop_index("ix_leads_contact_id", table_name="leads")
    op.drop_index("ix_leads_company_id", table_name="leads")
    op.drop_index("ix_leads_assigned_membership_id", table_name="leads")
    op.drop_table("leads")
    op.drop_index("ix_contacts_organization_id_email", table_name="contacts")
    op.drop_index("ix_contacts_organization_id", table_name="contacts")
    op.drop_index("ix_contacts_company_id", table_name="contacts")
    op.drop_table("contacts")
    op.drop_index("ix_companies_organization_id_name", table_name="companies")
    op.drop_index("ix_companies_organization_id", table_name="companies")
    op.drop_table("companies")
