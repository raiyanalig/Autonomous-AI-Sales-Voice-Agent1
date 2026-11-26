"""add_customer_memory_tables

Revision ID: b3126a94fa0d
Revises: 99d586f34f07
Create Date: 2026-11-26 05:59:22.928629

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'b3126a94fa0d'
down_revision: Union[str, Sequence[str], None] = '99d586f34f07'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Ensure parent composite unique constraint exists on messages before creating FK.
    op.create_unique_constraint('uq_messages_tenant_id', 'messages', ['tenant_id', 'id'])

    op.create_table(
        'customer_memory_preferences',
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('customer_id', sa.UUID(), nullable=False),
        sa.Column('memory_enabled', sa.Boolean(), nullable=False),
        sa.Column(
            'consent_status',
            sa.Enum(
                'unknown', 'granted', 'denied', 'opted_out',
                name='memory_consent_status_enum',
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column('retention_days', sa.Integer(), nullable=True),
        sa.Column('updated_by', sa.String(length=100), nullable=True),
        sa.Column('consented_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('opted_out_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(
            'retention_days IS NULL OR retention_days >= 1',
            name=op.f('ck_customer_memory_preferences_retention_days_positive'),
        ),
        sa.ForeignKeyConstraint(
            ['tenant_id', 'customer_id'],
            ['customers.tenant_id', 'customers.id'],
            name='fk_customer_memory_prefs_tenant_customer',
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['tenant_id'],
            ['tenants.id'],
            name=op.f('fk_customer_memory_preferences_tenant_id_tenants'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_customer_memory_preferences')),
        sa.UniqueConstraint('tenant_id', 'customer_id', name='uq_customer_memory_prefs_tenant_customer'),
    )
    op.create_index(
        op.f('ix_customer_memory_preferences_tenant_id'),
        'customer_memory_preferences',
        ['tenant_id'],
        unique=False,
    )

    op.create_table(
        'customer_memory_facts',
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('customer_id', sa.UUID(), nullable=False),
        sa.Column('memory_key', sa.String(length=64), nullable=False),
        sa.Column(
            'memory_value',
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'),
            nullable=False,
        ),
        sa.Column('confidence_score', sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column(
            'source_type',
            sa.Enum(
                'explicit', 'extracted',
                name='memory_source_type_enum',
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column('source_conversation_id', sa.UUID(), nullable=True),
        sa.Column('source_message_id', sa.UUID(), nullable=True),
        sa.Column(
            'status',
            sa.Enum(
                'active', 'superseded', 'deleted',
                name='memory_status_enum',
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column('is_confirmed', sa.Boolean(), nullable=False),
        sa.Column('superseded_by_id', sa.UUID(), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(
            'confidence_score >= 0 AND confidence_score <= 1',
            name=op.f('ck_customer_memory_facts_confidence_range'),
        ),
        sa.ForeignKeyConstraint(
            ['superseded_by_id'],
            ['customer_memory_facts.id'],
            name=op.f('fk_customer_memory_facts_superseded_by_id_customer_memory_facts'),
            ondelete='SET NULL',
        ),
        sa.ForeignKeyConstraint(
            ['tenant_id', 'customer_id'],
            ['customers.tenant_id', 'customers.id'],
            name='fk_customer_memory_facts_tenant_customer',
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['tenant_id', 'source_conversation_id'],
            ['conversations.tenant_id', 'conversations.id'],
            name='fk_customer_memory_facts_tenant_conversation',
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['tenant_id', 'source_message_id'],
            ['messages.tenant_id', 'messages.id'],
            name='fk_customer_memory_facts_tenant_message',
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['tenant_id'],
            ['tenants.id'],
            name=op.f('fk_customer_memory_facts_tenant_id_tenants'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_customer_memory_facts')),
    )
    op.create_index('ix_customer_memory_expires_at', 'customer_memory_facts', ['expires_at'], unique=False)
    op.create_index(
        op.f('ix_customer_memory_facts_tenant_id'),
        'customer_memory_facts',
        ['tenant_id'],
        unique=False,
    )
    op.create_index(
        'ix_customer_memory_tenant_customer_status',
        'customer_memory_facts',
        ['tenant_id', 'customer_id', 'status'],
        unique=False,
    )
    op.create_index(
        'uq_customer_memory_active_key',
        'customer_memory_facts',
        ['tenant_id', 'customer_id', 'memory_key'],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        'uq_customer_memory_active_key',
        table_name='customer_memory_facts',
        postgresql_where=sa.text("status = 'active'"),
    )
    op.drop_index('ix_customer_memory_tenant_customer_status', table_name='customer_memory_facts')
    op.drop_index(op.f('ix_customer_memory_facts_tenant_id'), table_name='customer_memory_facts')
    op.drop_index('ix_customer_memory_expires_at', table_name='customer_memory_facts')
    op.drop_table('customer_memory_facts')
    op.drop_index(op.f('ix_customer_memory_preferences_tenant_id'), table_name='customer_memory_preferences')
    op.drop_table('customer_memory_preferences')
    op.drop_constraint('uq_messages_tenant_id', 'messages', type_='unique')
