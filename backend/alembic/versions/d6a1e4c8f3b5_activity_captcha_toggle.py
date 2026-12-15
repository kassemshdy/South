"""Per-activity choice of the robot check on the sign-up form (15 Dec 2026):
on by default, so every existing activity keeps it until staff untick it.

Revision ID: d6a1e4c8f3b5
Revises: c5f9d3b7e2a4
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "d6a1e4c8f3b5"
down_revision = "c5f9d3b7e2a4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "activities",
        sa.Column("require_captcha", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    # Dropping nothing: undoing this is a new migration (AGENTS.md).
    pass
