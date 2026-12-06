"""token_metadata: name and symbol read from the token contract

Revision ID: d1e2f3a4b5c6
Revises: c8d9e0f1a2b3
Create Date: 2026-12-06
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = 'd1e2f3a4b5c6'
down_revision = 'c8d9e0f1a2b3'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'token_metadata',
        sa.Column('chain', sa.Text(), nullable=False),
        sa.Column('token_address', sa.Text(), nullable=False),
        sa.Column('name', sa.Text()),
        sa.Column('symbol', sa.Text()),
        sa.Column('status', sa.Text(), nullable=False),   # ok | partial | failed
        sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('chain', 'token_address'),
    )


def downgrade() -> None:
    op.drop_table('token_metadata')
