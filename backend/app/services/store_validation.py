"""The store readiness protocol (the owners' request, 24 Dec 2026).

A checklist per shop, grouped the way a coach would walk through it (the
owners' second list, 24 Dec 2026, drawing on Hormozi's offer and "core
four", Gary Vaynerchuk's content habits and the e-commerce basics): the
page, the offer, proof, getting customers, content, WhatsApp Business and
results. Each line is one of three kinds:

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
from app.models.enums import SocialPlatform, VerificationDocumentKind, ViewSubject
from app.models.order import Order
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
MIN_REVIEWS = 3
MIN_RATING = 4.0
MIN_PLATFORMS = 2

#: What the owner declares, as yes or no.
OWNER_FLAGS = (
    "whatsapp_business",
    "runs_ads",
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
#: What staff judge; null until judged.
STAFF_CHECKS = (
    "logo_quality",
    "photo_quality",
    "content_quality",
    "behind_scenes",
    "wa_profile",
)


@dataclass(frozen=True)
class _Item:
    key: str
    group: str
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
            business_id=business.id,
            status="NOT_REQUESTED",
            **dict.fromkeys(OWNER_FLAGS, False),
        )

    def _persisted(self, business: Business) -> StoreValidation:
        row = self.row(business)
        if row not in self.db:
            self.db.add(row)
        return row

    # --- The checklist --------------------------------------------------

    def _last_30_days(self, business: Business) -> tuple[int, int]:
        """Page views and WhatsApp/call presses in the last 30 days."""
        since = date.today() - timedelta(days=29)
        views, clicks = self.db.execute(
            select(
                func.coalesce(func.sum(ListingViewDaily.views), 0),
                func.coalesce(func.sum(ListingViewDaily.contact_clicks), 0),
            ).where(
                ListingViewDaily.subject_type == ViewSubject.BUSINESS,
                ListingViewDaily.subject_id == business.id,
                ListingViewDaily.day >= since,
            )
        ).one()
        return int(views), int(clicks)

    def _orders(self, business: Business) -> int:
        return int(
            self.db.execute(
                select(func.count()).select_from(Order).where(Order.business_id == business.id)
            ).scalar_one()
        )

    def items(self, business: Business, row: StoreValidation) -> list[_Item]:
        platforms = {link.platform for link in business.social_links if link.url}
        available = [item for item in business.items if item.is_available]
        with_photo = sum(1 for item in available if item.image_url or item.images)
        priced = bool(available) and all(item.price is not None for item in available)
        text = business.description or business.short_description or ""
        followers = business.instagram_followers
        link = business.store_link
        views, clicks = self._last_30_days(business)
        orders = self._orders(business)
        reviews = business.rating_count or 0
        rating = float(business.rating_average or 0)
        owner = business.owner
        id_verified = bool(
            owner is not None and owner.document_of(VerificationDocumentKind.IDENTITY)
        )
        delivery = business.delivery_available is not None or bool(business.pickup_available)

        def flag(key: str, group: str, required: bool = False) -> _Item:
            return _Item(key, group, "owner", required, bool(getattr(row, key)))

        def judged(key: str, group: str, required: bool = False) -> _Item:
            return _Item(key, group, "staff", required, getattr(row, key) is True)

        return [
            # The page itself.
            _Item("logo", "page", "auto", True, bool(business.logo_url)),
            _Item(
                "products", "page", "auto", True, with_photo >= MIN_PRODUCTS_WITH_PHOTO, with_photo
            ),
            _Item("description", "page", "auto", True, len(text.strip()) >= MIN_DESCRIPTION_CHARS),
            _Item("map_pin", "page", "auto", True, business.latitude is not None),
            _Item("whatsapp_number", "page", "auto", True, bool(business.whatsapp)),
            judged("logo_quality", "page", required=True),
            judged("photo_quality", "page", required=True),
            # The offer (Hormozi: value, guarantee, a reason to buy now).
            _Item("prices", "offer", "auto", True, priced),
            _Item("delivery", "offer", "auto", True, delivery),
            flag("has_guarantee", "offer", required=True),
            flag("has_main_offer", "offer"),
            flag("has_first_order_hook", "offer"),
            # Proof and trust.
            _Item(
                "reviews",
                "proof",
                "auto",
                False,
                reviews >= MIN_REVIEWS and rating >= MIN_RATING,
                reviews,
            ),
            _Item("video", "proof", "auto", False, bool(business.youtube_video_id)),
            _Item("id_verified", "proof", "auto", False, id_verified),
            # Getting customers (Hormozi's core four).
            flag("warm_outreach", "customers"),
            flag("cold_outreach", "customers"),
            flag("runs_ads", "customers"),
            # Content (Gary Vaynerchuk: volume, native video, document, reply).
            _Item("instagram", "content", "auto", True, SocialPlatform.INSTAGRAM in platforms),
            _Item("facebook", "content", "auto", False, SocialPlatform.FACEBOOK in platforms),
            _Item(
                "platforms",
                "content",
                "auto",
                False,
                len(platforms - {SocialPlatform.WHATSAPP, SocialPlatform.WEBSITE}) >= MIN_PLATFORMS,
            ),
            _Item(
                "followers",
                "content",
                "auto",
                False,
                (followers or 0) >= MIN_INSTAGRAM_FOLLOWERS,
                followers,
            ),
            _Item(
                "posting",
                "content",
                "owner",
                False,
                (row.posts_per_week or 0) >= MIN_POSTS_PER_WEEK,
                row.posts_per_week,
            ),
            _Item(
                "avg_views",
                "content",
                "owner",
                False,
                (row.avg_views or 0) >= MIN_AVG_VIEWS,
                row.avg_views,
            ),
            flag("posts_reels", "content"),
            flag("replies_fast", "content"),
            judged("behind_scenes", "content"),
            judged("content_quality", "content"),
            # WhatsApp Business (Meta).
            flag("whatsapp_business", "whatsapp", required=True),
            flag("wa_catalog", "whatsapp"),
            flag("wa_greeting", "whatsapp"),
            judged("wa_profile", "whatsapp"),
            # Results.
            _Item("shopify", "results", "auto", False, bool(link is not None and link.is_live)),
            _Item("views", "results", "auto", False, views >= MIN_VIEWS_30D, views),
            _Item("contact_clicks", "results", "auto", False, clicks > 0, clicks),
            _Item("orders", "results", "auto", False, orders > 0, orders),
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
            declared={key: bool(getattr(row, key)) for key in OWNER_FLAGS},
            judged={key: getattr(row, key) for key in STAFF_CHECKS},
            posts_per_week=row.posts_per_week,
            avg_views=row.avg_views,
            staff_notes=row.staff_notes,
            requested_at=row.requested_at,
            decided_at=row.decided_at,
            can_request=owner_ready and row.status in ("NOT_REQUESTED", "RETURNED"),
            can_validate=everything and row.status != "VALIDATED",
        )

    # --- The owner --------------------------------------------------------

    def declare(self, business: Business, payload: OwnerDeclarationIn) -> StoreValidationOut:
        row = self._persisted(business)
        for key, value in (payload.declared or {}).items():
            if key in OWNER_FLAGS:
                setattr(row, key, bool(value))
        data = payload.model_dump(exclude_unset=True)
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
        for key, value in (payload.judged or {}).items():
            if key in STAFF_CHECKS:
                setattr(row, key, value)
        if "staff_notes" in payload.model_fields_set:
            row.staff_notes = (payload.staff_notes or "").strip() or None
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
