"""A shop's delivery terms (the owners' request, 22 Dec 2026): whether it
delivers, a fixed charge in the shop's currency, free above an amount, the
areas it reaches, how long it takes, and whether pickup is possible.

Revision ID: a1d4b7e9c3f6
Revises: f8c3a6d0b2e4
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "a1d4b7e9c3f6"
down_revision = "f8c3a6d0b2e4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    currency = postgresql.ENUM("USD", "LBP", name="currency", create_type=False)
    op.add_column("businesses", sa.Column("delivery_available", sa.Boolean(), nullable=True))
    op.add_column("businesses", sa.Column("delivery_fee", sa.Numeric(12, 2), nullable=True))
    op.add_column("businesses", sa.Column("delivery_currency", currency, nullable=True))
    op.add_column("businesses", sa.Column("delivery_free_over", sa.Numeric(12, 2), nullable=True))
    op.add_column("businesses", sa.Column("delivery_areas", sa.String(200), nullable=True))
    op.add_column("businesses", sa.Column("delivery_time", sa.String(80), nullable=True))
    op.add_column(
        "businesses",
        sa.Column("pickup_available", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    # Dropping nothing: undoing this is a new migration (AGENTS.md).
    pass
