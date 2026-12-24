"""The store readiness protocol (the owners' request, 24 Dec 2026).

A checklist per shop, in three kinds of line:

- ``auto``: measured from the listing as it is now (logo, products with a
  photo, description, map pin, WhatsApp, linked accounts, followers,
  Shopify, views). Computed on every read, never stored.
- ``owner``: what the owner declares about how they sell.
- ``staff``: quality only a person can judge.

The owner may ask for validation once every required line they can act on
passes; staff validate only when every required line passes, their own
checks included, or return it with notes. The thresholds below are
placeholders for the owners to tune.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ValidationError
from app.models.analytics import ListingViewDaily
from app.models.business import Business
from app.models.enums import SocialPlatform, ViewSubject
from app.models.store_validation import StoreValidation
from app.models.user import User
from app.schemas.store_validation import (
    OwnerDeclarationIn,
    StaffChecksIn,
    StoreValidationOut,
    ValidationItemOut,
)

#: Placeholders, to be tuned by the owners.
MIN_PRODUCTS_WITH_PHOTO = 5
MIN_DESCRIPTION_CHARS = 80
MIN_INSTAGRAM_FOLLOWERS = 500
MIN_POSTS_PER_WEEK = 3
MIN_AVG_VIEWS = 300
MIN_VIEWS_30D = 50


@dataclass(frozen=True)
class _Item:
    key: str
    source: str
    required: bool
    passed: bool
    value: int | None = None


class StoreValidationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def row(self, business: Business) -> StoreValidation:
        found = self.db.execute(
            select(StoreValidation).where(StoreValidation.business_id == business.id)
        ).scalar_one_or_none()
        if found is not None:
            return found
        # Not added until something is written: reading a checklist must
        # not create rows for every shop staff happen to open.
        return StoreValidation(
            business_id=business.id, status="NOT_REQUESTED", whatsapp_business=False, runs_ads=False
        )

    def _persisted(self, business: Business) -> StoreValidation:
        row = self.row(business)
        if row not in self.db:
            self.db.add(row)
        return row

    # --- The checklist --------------------------------------------------

    def _views_30d(self, business: Business) -> int:
        since = date.today() - timedelta(days=29)
        total = self.db.execute(
            select(func.coalesce(func.sum(ListingViewDaily.views), 0)).where(
                ListingViewDaily.subject_type == ViewSubject.BUSINESS,
                ListingViewDaily.subject_id == business.id,
                ListingViewDaily.day >= since,
            )
        ).scalar_one()
        return int(total)

    def items(self, business: Business, row: StoreValidation) -> list[_Item]:
        platforms = {link.platform for link in business.social_links if link.url}
        with_photo = sum(
            1 for item in business.items if item.is_available and (item.image_url or item.images)
        )
        text = business.description or business.short_description or ""
        followers = business.instagram_followers
        link = business.store_link
        views = self._views_30d(business)
        return [
            _Item("logo", "auto", True, bool(business.logo_url)),
            _Item("products", "auto", True, with_photo >= MIN_PRODUCTS_WITH_PHOTO, with_photo),
            _Item("description", "auto", True, len(text.strip()) >= MIN_DESCRIPTION_CHARS),
            _Item("map_pin", "auto", True, business.latitude is not None),
            _Item("whatsapp_number", "auto", True, bool(business.whatsapp)),
            _Item("instagram", "auto", True, SocialPlatform.INSTAGRAM in platforms),
            _Item("facebook", "auto", False, SocialPlatform.FACEBOOK in platforms),
            _Item(
                "followers",
                "auto",
                False,
                (followers or 0) >= MIN_INSTAGRAM_FOLLOWERS,
                followers,
            ),
            _Item("shopify", "auto", False, bool(link is not None and link.is_live)),
            _Item("views", "auto", False, views >= MIN_VIEWS_30D, views),
            _Item("whatsapp_business", "owner", True, row.whatsapp_business),
            _Item("ads", "owner", False, row.runs_ads),
            _Item(
                "posting",
                "owner",
                False,
                (row.posts_per_week or 0) >= MIN_POSTS_PER_WEEK,
                row.posts_per_week,
            ),
            _Item(
                "avg_views", "owner", False, (row.avg_views or 0) >= MIN_AVG_VIEWS, row.avg_views
            ),
            _Item("logo_quality", "staff", True, row.logo_quality is True),
            _Item("photo_quality", "staff", True, row.photo_quality is True),
            _Item("content_quality", "staff", False, row.content_quality is True),
        ]

    def describe(self, business: Business) -> StoreValidationOut:
        row = self.row(business)
        items = self.items(business, row)
        score = round(100 * sum(item.passed for item in items) / len(items))
        owner_ready = all(item.passed for item in items if item.required and item.source != "staff")
        everything = all(item.passed for item in items if item.required)
        return StoreValidationOut(
            business_id=business.id,
            status=row.status,
            score=score,
            items=[ValidationItemOut(**item.__dict__) for item in items],  # type: ignore[arg-type]
            whatsapp_business=row.whatsapp_business,
            runs_ads=row.runs_ads,
            posts_per_week=row.posts_per_week,
            avg_views=row.avg_views,
            logo_quality=row.logo_quality,
            photo_quality=row.photo_quality,
            content_quality=row.content_quality,
            staff_notes=row.staff_notes,
            requested_at=row.requested_at,
            decided_at=row.decided_at,
            can_request=owner_ready and row.status in ("NOT_REQUESTED", "RETURNED"),
            can_validate=everything and row.status != "VALIDATED",
        )

    # --- The owner --------------------------------------------------------

    def declare(self, business: Business, payload: OwnerDeclarationIn) -> StoreValidationOut:
        row = self._persisted(business)
        data = payload.model_dump(exclude_unset=True)
        for flag in ("whatsapp_business", "runs_ads"):
            if data.get(flag) is not None:
                setattr(row, flag, data[flag])
        for number in ("posts_per_week", "avg_views"):
            if number in data:
                setattr(row, number, data[number])
        self.db.commit()
        return self.describe(business)

    def request(self, business: Business) -> StoreValidationOut:
        if not self.describe(business).can_request:
            raise ValidationError("validation.not_ready", code="validation_not_ready")
        row = self._persisted(business)
        row.status = "REQUESTED"
        row.requested_at = datetime.now(UTC)
        self.db.commit()
        return self.describe(business)

    # --- Staff ------------------------------------------------------------

    def check(self, business: Business, payload: StaffChecksIn) -> StoreValidationOut:
        row = self._persisted(business)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(row, field, value.strip() or None if isinstance(value, str) else value)
        self.db.commit()
        return self.describe(business)

    def validate(self, business: Business, admin: User) -> StoreValidationOut:
        if not self.describe(business).can_validate:
            raise ConflictError("validation.not_complete", code="validation_not_complete")
        row = self._persisted(business)
        row.status = "VALIDATED"
        row.decided_at = datetime.now(UTC)
        row.decided_by_id = admin.id
        self.db.commit()
        return self.describe(business)

    def send_back(self, business: Business, admin: User, notes: str) -> StoreValidationOut:
        row = self._persisted(business)
        row.status = "RETURNED"
        row.staff_notes = notes.strip()
        row.decided_at = datetime.now(UTC)
        row.decided_by_id = admin.id
        self.db.commit()
        return self.describe(business)
