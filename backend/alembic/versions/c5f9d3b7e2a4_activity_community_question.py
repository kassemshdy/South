"""Per-activity sign-up question: has the person joined the Janoubona
Community WhatsApp group (yes/no; ticket 5e2b13a3, 9 Dec 2026).

Revision ID: c5f9d3b7e2a4
Revises: b4e8c2a6d9f1
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "c5f9d3b7e2a4"
down_revision = "b4e8c2a6d9f1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "activities",
        sa.Column("ask_community", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "activity_registrations",
        sa.Column("in_community", sa.Boolean(), nullable=True),
    )


def downgrade() -> None:
    # Dropping nothing: undoing this is a new migration (AGENTS.md).
    pass
