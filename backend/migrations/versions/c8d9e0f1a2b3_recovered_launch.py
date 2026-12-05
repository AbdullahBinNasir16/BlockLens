"""recovered launches: missed during outages, scored after the fact, training only

Revision ID: c8d9e0f1a2b3
Revises: b7a8c9d0e1f2
Create Date: 2026-12-05

A separate table, not columns on live_prediction. Every forward evaluation
(scoreboard, paper agent, Phase 8/9/11, Phase 12) reads live_prediction, so
a recovered row cannot reach a forward metric unless a query names this
table on purpose. `is_recovered` is constrained true so a row can never be
mistaken for a forward prediction wherever it is copied.
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = 'c8d9e0f1a2b3'
down_revision = 'b7a8c9d0e1f2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'recovered_launch',
        sa.Column('token_address', sa.String(66), nullable=False),
        sa.Column('chain', sa.String(16), nullable=False),
        sa.Column('pool_key', sa.String(66), nullable=False),
        sa.Column('dex', sa.String(32), nullable=False),
        sa.Column('created_block', sa.BigInteger(), nullable=False),
        sa.Column('launch_ts', sa.DateTime(timezone=True), nullable=False),
        sa.Column('as_of_ts', sa.DateTime(timezone=True), nullable=False),
        sa.Column('sample_stratum', sa.String(32), nullable=False),
        sa.Column('is_recovered', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('launch_type', sa.String(16)),
        sa.Column('swaps_by_cutoff', sa.Integer()),
        sa.Column('features', JSONB()),
        sa.Column('reserve_cutoff', sa.Numeric()),
        sa.Column('reserve_6h', sa.Numeric()),
        sa.Column('label_source', sa.String(24)),
        sa.Column('price_ratio_proxy', sa.Float()),
        sa.Column('buyer_loss_proxy', sa.Boolean()),
        sa.Column('price_ratio_exact', sa.Float()),
        sa.Column('buyer_loss_exact', sa.Boolean()),
        sa.Column('exact_resolved_at', sa.DateTime(timezone=True)),
        sa.Column('notes', sa.Text()),
        sa.Column('recovered_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('token_address', 'chain'),
        sa.CheckConstraint('is_recovered', name='ck_recovered_launch_is_recovered'),
        sa.CheckConstraint("label_source is null or label_source in ('pool_price_proxy', 'resolver_exact')",
                           name='ck_recovered_launch_label_source'),
    )
    op.create_index('ix_recovered_launch_launch', 'recovered_launch', ['chain', 'launch_ts'])


def downgrade() -> None:
    op.drop_index('ix_recovered_launch_launch', table_name='recovered_launch')
    op.drop_table('recovered_launch')
