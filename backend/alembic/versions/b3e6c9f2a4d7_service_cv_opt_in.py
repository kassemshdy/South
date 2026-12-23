"""A service profile's CV may be shown publicly (the owners' ticket, 23 Dec
2026). Until now only a job seeker's could, so a service provider uploaded
theirs for the reviewers alone and never saw the choice; their ``cv_public``
is set off here so nobody's existing CV is published without asking.
They (or staff, on their word) turn it on.

Revision ID: b3e6c9f2a4d7
Revises: a1d4b7e9c3f6
"""

from __future__ import annotations

from alembic import op

revision = "b3e6c9f2a4d7"
down_revision = "a1d4b7e9c3f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE talent_profiles SET cv_public = false WHERE kind = 'SERVICE'")


def downgrade() -> None:
    # Nothing to undo: a job seeker's flag is untouched, and a service's was
    # never read before this revision.
    pass
