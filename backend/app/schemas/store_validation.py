"""The store readiness protocol's payloads (24 Dec 2026). Staff and the
listing's own owner only: no public schema carries any of it."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ItemSource = Literal["auto", "owner", "staff"]


class ValidationItemOut(BaseModel):
    """One line of the checklist. ``value`` is the number behind a measured
    item (products with a photo, followers, views) when there is one."""

    key: str
    group: str
    source: ItemSource
    required: bool
    passed: bool
    value: int | None = None


class StoreValidationOut(BaseModel):
    business_id: uuid.UUID
    status: str
    score: int
    items: list[ValidationItemOut]
    #: What the owner declared, by key (``OWNER_FLAGS``).
    declared: dict[str, bool]
    #: What staff judged, by key (``STAFF_CHECKS``); null until judged.
    judged: dict[str, bool | None]
    posts_per_week: int | None
    avg_views: int | None
    staff_notes: str | None
    requested_at: datetime | None
    decided_at: datetime | None
    #: Every required item the owner can act on passes.
    can_request: bool
    #: Every required item passes, staff checks included.
    can_validate: bool


class OwnerDeclarationIn(BaseModel):
    #: Yes/no answers by key; unknown keys are ignored.
    declared: dict[str, bool] | None = None
    posts_per_week: int | None = Field(default=None, ge=0, le=100)
    avg_views: int | None = Field(default=None, ge=0, le=100_000_000)


class StaffChecksIn(BaseModel):
    #: Judgements by key; null clears one. Unknown keys are ignored.
    judged: dict[str, bool | None] | None = None
    staff_notes: str | None = Field(default=None, max_length=2000)


class ReturnIn(BaseModel):
    notes: str = Field(min_length=1, max_length=2000)


class ValidationRowOut(BaseModel):
    """One shop in the admin list, ranked by score."""

    business_id: uuid.UUID
    name: str
    slug: str
    status: str
    score: int
    requested_at: datetime | None
