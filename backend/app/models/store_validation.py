"""A store's readiness protocol (the owners' request, 24 Dec 2026).

One row per shop: what the owner declared about how they sell (a WhatsApp
Business account, ads, how often they post), the quality checks only staff
can judge, and where the shop is in the flow -- not requested, requested,
validated or returned with notes. Everything that can be measured (logo,
products with photos, map pin, linked accounts, Shopify) is computed in
``app/services/store_validation.py`` from the listing itself, never stored,
so it cannot drift from the page.

The owner fills in their half and asks; only staff validate. Nothing here is
public (the owners' decision): no visitor-facing schema reads this table.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, uuid_pk

if TYPE_CHECKING:
    from app.models.business import Business

#: Stored as text so a state can be added without a migration.
VALIDATION_STATES = ("NOT_REQUESTED", "REQUESTED", "VALIDATED", "RETURNED")


class StoreValidation(Base, TimestampMixin):
    __tablename__ = "store_validations"

    id: Mapped[uuid.UUID] = uuid_pk()
    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="NOT_REQUESTED")

    # --- Declared by the owner ------------------------------------------
    whatsapp_business: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    runs_ads: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    posts_per_week: Mapped[int | None] = mapped_column(Integer, nullable=True)
    avg_views: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Added from the owners' second list (24 Dec 2026): the offer, getting
    # customers, content and WhatsApp Business practices.
    has_guarantee: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    has_main_offer: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    has_first_order_hook: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    warm_outreach: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cold_outreach: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    posts_reels: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    replies_fast: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    wa_catalog: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    wa_greeting: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # --- Judged by staff (null: not checked yet) -------------------------
    logo_quality: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    photo_quality: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    content_quality: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    behind_scenes: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    wa_profile: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    #: Written by staff for the owner: what to fix when the request is returned.
    staff_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    business: Mapped[Business] = relationship()
