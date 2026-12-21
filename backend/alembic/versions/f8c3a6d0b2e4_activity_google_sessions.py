"""Activities made in Google Calendar with a Meet link and a feedback form
copied from a template (the owners' request, 21 Dec 2026), and an optional
email on a sign-up so Google can send the invitation.

Revision ID: f8c3a6d0b2e4
Revises: e7b2f5a9c1d3
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "f8c3a6d0b2e4"
down_revision = "e7b2f5a9c1d3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "activities",
        sa.Column("google_sync", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("activities", sa.Column("google_event_id", sa.String(200), nullable=True))
    op.add_column("activities", sa.Column("google_form_id", sa.String(200), nullable=True))
    op.add_column("activities", sa.Column("google_sync_error", sa.String(300), nullable=True))
    op.add_column("activity_registrations", sa.Column("email", sa.String(254), nullable=True))


def downgrade() -> None:
    # Dropping nothing: undoing this is a new migration (AGENTS.md).
    pass
