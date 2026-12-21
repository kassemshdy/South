"""Per-activity meeting, group and feedback-form links, shown only to people who sign up
(15 Dec 2026): sign-ups were not all added to the group by hand, so they
never received the session link.

Revision ID: e7b2f5a9c1d3
Revises: d6a1e4c8f3b5
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "e7b2f5a9c1d3"
down_revision = "d6a1e4c8f3b5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("activities", sa.Column("meeting_url", sa.String(500), nullable=True))
    op.add_column("activities", sa.Column("group_url", sa.String(500), nullable=True))
    op.add_column("activities", sa.Column("feedback_url", sa.String(500), nullable=True))


def downgrade() -> None:
    # Dropping nothing: undoing this is a new migration (AGENTS.md).
    pass
