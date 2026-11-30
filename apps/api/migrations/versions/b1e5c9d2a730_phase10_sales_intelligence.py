"""phase10 sales intelligence - lead scoring and call analysis

Revision ID: b1e5c9d2a730
Revises: a7c9f1b3d45e

Creates the tenant-owned sales intelligence tables:

* ``lead_scores`` — single explainable scoring snapshot per evaluation. Each
  recomputation inserts a new row so the full history of score changes is
  retained; the latest row is the "current" score.
* ``call_analyses`` — structured analysis of one call transcript (summary,
  sentiment, intent, objections, buying signals, action items, next steps)
  together with the raw transcript it was derived from.

Both tables get PostgreSQL row-level security with the transaction-local
tenant predicate used by the other tables, plus grants for the restricted
runtime role.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.core.config import get_settings

# revision identifiers, used by Alembic.
revision: str = "b1e5c9d2a730"
down_revision: str | Sequence[str] | None = "a7c9f1b3d45e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TENANT_PREDICATE = "nullif(current_setting('app.current_tenant_id', true), '')::uuid"
_SA_TABLES = ("lead_scores", "call_analyses")


def _runtime_role() -> str:
    role = get_settings().database_runtime_role
    if not role.replace("_", "").isalnum() or not role[0].isalpha():
        raise ValueError("Unsafe database runtime role name")
    return role


def _enable_tenant_rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY {table}_tenant_isolation ON {table}
        USING (organization_id = {_TENANT_PREDICATE})
        WITH CHECK (organization_id = {_TENANT_PREDICATE})
        """
    )


def upgrade() -> None:
    op.create_table(
        "lead_scores",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("lead_id", sa.Uuid(), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column(
            "classification",
            sa.Enum("hot", "warm", "cold", name="lead_classification"),
            nullable=False,
        ),
        sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
        sa.Column("signals", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("factors", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_lead_scores_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["lead_id"],
            ["leads.id"],
            name=op.f("fk_lead_scores_lead_id_leads"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lead_scores")),
        sa.CheckConstraint("score >= 0 AND score <= 100", name="lead_score_range"),
        sa.CheckConstraint(
            "classification IN ('hot', 'warm', 'cold')", name="lead_classification_check"
        ),
    )
    op.create_index("ix_lead_scores_organization_id", "lead_scores", ["organization_id"])
    op.create_index("ix_lead_scores_lead_id_created_at", "lead_scores", ["lead_id", "created_at"])

    op.create_table(
        "call_analyses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("lead_id", sa.Uuid(), nullable=False),
        sa.Column("activity_id", sa.Uuid(), nullable=True),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("transcript", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "sentiment",
            sa.Enum("positive", "neutral", "negative", name="call_sentiment"),
            nullable=False,
        ),
        sa.Column(
            "intent",
            sa.Enum(
                "purchase",
                "information",
                "objection",
                "support",
                "other",
                name="call_intent",
            ),
            nullable=False,
        ),
        sa.Column("objections", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("buying_signals", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("action_items", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("next_steps", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_call_analyses_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["lead_id"],
            ["leads.id"],
            name=op.f("fk_call_analyses_lead_id_leads"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["activity_id"],
            ["activities.id"],
            name=op.f("fk_call_analyses_activity_id_activities"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_call_analyses")),
    )
    op.create_index("ix_call_analyses_organization_id", "call_analyses", ["organization_id"])
    op.create_index(
        "ix_call_analyses_lead_id_created_at", "call_analyses", ["lead_id", "created_at"]
    )

    # ------------------------------------------------------------- tenant RLS
    for table in _SA_TABLES:
        _enable_tenant_rls(table)

    role = _runtime_role()
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON " + ", ".join(_SA_TABLES) + f" TO {role}")


def downgrade() -> None:
    role = _runtime_role()
    op.execute("REVOKE ALL PRIVILEGES ON " + ", ".join(_SA_TABLES) + f" FROM {role}")

    for table in _SA_TABLES:
        op.execute(f"DROP POLICY IF EXISTS {table}_tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    op.drop_index("ix_call_analyses_lead_id_created_at", table_name="call_analyses")
    op.drop_index("ix_call_analyses_organization_id", table_name="call_analyses")
    op.drop_table("call_analyses")
    op.drop_index("ix_lead_scores_lead_id_created_at", table_name="lead_scores")
    op.drop_index("ix_lead_scores_organization_id", table_name="lead_scores")
    op.drop_table("lead_scores")
    op.execute("DROP TYPE IF EXISTS call_intent")
    op.execute("DROP TYPE IF EXISTS call_sentiment")
    op.execute("DROP TYPE IF EXISTS lead_classification")
