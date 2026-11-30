"""phase9 knowledge base, embeddings and durable conversation memory

Revision ID: a7c9f1b3d45e
Revises: 81fa3e222de6

Creates the tenant-owned RAG and memory tables:

* ``knowledge_documents`` — uploaded company documents and their processing
  status (PDF/DOCX/TXT).
* ``knowledge_chunks`` — extracted semantic chunks with pgvector embeddings.
* ``conversation_memories`` — durable per-customer conversation summaries and
  structured facts.

Every table gets PostgreSQL row-level security with the transaction-local
tenant predicate used by the other tables, plus grants for the restricted
runtime role. An HNSW index powers cosine similarity search on the chunk
embeddings.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

from app.core.config import get_settings
from app.db.models.knowledge import EMBEDDING_DIMENSIONS

# revision identifiers, used by Alembic.
revision: str = "a7c9f1b3d45e"
down_revision: str | Sequence[str] | None = "81fa3e222de6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TENANT_PREDICATE = "nullif(current_setting('app.current_tenant_id', true), '')::uuid"
_KNOWLEDGE_TABLES = ("knowledge_documents", "knowledge_chunks")
_MEMORY_TABLES = ("conversation_memories",)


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
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "knowledge_documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            nullable=False,
        ),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("object_key", sa.String(length=512), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "uploaded",
                "processing",
                "ready",
                "error",
                "deleted",
                name="knowledge_document_status",
            ),
            nullable=False,
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("metadata_json", sa.Text(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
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
            name=op.f("fk_knowledge_documents_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_documents")),
        sa.CheckConstraint(
            "status IN ('uploaded', 'processing', 'ready', 'error', 'deleted')",
            name="knowledge_document_status_check",
        ),
        sa.CheckConstraint("size_bytes > 0", name="knowledge_document_size_positive"),
    )
    op.create_index(
        "ix_knowledge_documents_organization_id",
        "knowledge_documents",
        ["organization_id"],
    )
    op.create_index(
        "uq_knowledge_documents_object_key",
        "knowledge_documents",
        ["object_key"],
        unique=True,
    )

    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source_filename", sa.String(length=255), nullable=False),
        sa.Column("source_page", sa.Integer(), nullable=True),
        sa.Column("embedding", Vector(EMBEDDING_DIMENSIONS), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["knowledge_documents.id"],
            name=op.f("fk_knowledge_chunks_document_id_knowledge_documents"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_knowledge_chunks_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_chunks")),
        sa.CheckConstraint("chunk_index >= 0", name="knowledge_chunk_index_nonnegative"),
    )
    op.create_index(
        "ix_knowledge_chunks_organization_id",
        "knowledge_chunks",
        ["organization_id"],
    )
    op.create_index(
        "ix_knowledge_chunks_document_id",
        "knowledge_chunks",
        ["document_id"],
    )
    op.execute(
        "CREATE INDEX ix_knowledge_chunks_embedding ON knowledge_chunks "
        "USING hnsw (embedding vector_cosine_ops)"
    )

    op.create_table(
        "conversation_memories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("customer_key", sa.String(length=128), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("facts", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retained", sa.Boolean(), nullable=False, server_default="false"),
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
            name=op.f("fk_conversation_memories_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_conversation_memories")),
    )
    op.create_index(
        "ix_conversation_memories_organization_id",
        "conversation_memories",
        ["organization_id"],
    )
    op.create_index(
        "ix_conversation_memories_customer_key",
        "conversation_memories",
        ["customer_key"],
    )

    # ------------------------------------------------------------- tenant RLS
    for table in (*_KNOWLEDGE_TABLES, *_MEMORY_TABLES):
        _enable_tenant_rls(table)

    role = _runtime_role()
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON "
        + ", ".join((*_KNOWLEDGE_TABLES, *_MEMORY_TABLES))
        + f" TO {role}"
    )


def downgrade() -> None:
    role = _runtime_role()
    op.execute(
        "REVOKE ALL PRIVILEGES ON "
        + ", ".join((*_KNOWLEDGE_TABLES, *_MEMORY_TABLES))
        + f" FROM {role}"
    )

    for table in (*_KNOWLEDGE_TABLES, *_MEMORY_TABLES):
        op.execute(f"DROP POLICY IF EXISTS {table}_tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    op.execute("DROP INDEX IF EXISTS ix_knowledge_chunks_embedding")
    op.drop_table("conversation_memories")
    op.drop_table("knowledge_chunks")
    op.drop_table("knowledge_documents")
    op.execute("DROP TYPE IF EXISTS knowledge_document_status")
