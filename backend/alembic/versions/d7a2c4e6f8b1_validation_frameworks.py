"""More of the readiness protocol (the owners' second list, 24 Dec 2026):
the offer, getting customers, content and WhatsApp Business practices the
owner declares, and two more checks staff judge. Columns are only added.

Revision ID: d7a2c4e6f8b1
Revises: c5f8a1d3e7b9
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "d7a2c4e6f8b1"
down_revision = "c5f8a1d3e7b9"
branch_labels = None
depends_on = None

OWNER_FLAGS = (
    "has_guarantee",
    "has_main_offer",
    "has_first_order_hook",
    "warm_outreach",
    "cold_outreach",
    "posts_reels",
    "replies_fast",
    "wa_catalog",
    "wa_greeting",
)


def upgrade() -> None:
    for name in OWNER_FLAGS:
        op.add_column(
            "store_validations",
            sa.Column(name, sa.Boolean(), nullable=False, server_default="false"),
        )
    op.add_column("store_validations", sa.Column("behind_scenes", sa.Boolean(), nullable=True))
    op.add_column("store_validations", sa.Column("wa_profile", sa.Boolean(), nullable=True))


def downgrade() -> None:
    # Nothing is dropped here (the owners' rule).
    pass
