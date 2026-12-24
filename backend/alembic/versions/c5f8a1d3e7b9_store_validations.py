"""A store's readiness protocol (the owners' request, 24 Dec 2026): what the
owner declared, the quality checks staff judge, and the request's state.

Revision ID: c5f8a1d3e7b9
Revises: b3e6c9f2a4d7
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "c5f8a1d3e7b9"
down_revision = "b3e6c9f2a4d7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "store_validations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "business_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("businesses.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("status", sa.String(20), nullable=False, server_default="NOT_REQUESTED"),
        sa.Column("whatsapp_business", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("runs_ads", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("posts_per_week", sa.Integer(), nullable=True),
        sa.Column("avg_views", sa.Integer(), nullable=True),
        sa.Column("logo_quality", sa.Boolean(), nullable=True),
        sa.Column("photo_quality", sa.Boolean(), nullable=True),
        sa.Column("content_quality", sa.Boolean(), nullable=True),
        sa.Column("staff_notes", sa.Text(), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "decided_by_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )


def downgrade() -> None:
    # Nothing is dropped here (the owners' rule): undoing this is a new
    # migration through app.database.migration_safety.
    pass
