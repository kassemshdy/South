"""Per-activity sign-up question: the job or profession (the owners'
request, 8 Dec 2026, for consultations and training sessions).

Revision ID: b4e8c2a6d9f1
Revises: a9d3f7b1c5e8
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "b4e8c2a6d9f1"
down_revision = "a9d3f7b1c5e8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "activities",
        sa.Column("ask_occupation", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "activity_registrations",
        sa.Column("occupation", sa.String(length=120), nullable=True),
    )


def downgrade() -> None:
    # Dropping nothing: undoing this is a new migration (AGENTS.md).
    pass
