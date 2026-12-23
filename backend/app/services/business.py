"""Business lifecycle: create, update, and keep the search haystack in sync."""

from __future__ import annotations

import logging
import re
import uuid

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.arabic import build_search_text
from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.i18n import LazyJoin
from app.core.urls import (
    normalize_maps_url,
    normalize_social_url,
    normalize_url,
    youtube_video_id,
)
from app.models.business import Business, BusinessSlugAlias, BusinessSocialLink
from app.models.enums import BusinessStatus, ImageKind, ViewSubject
from app.models.user import User
from app.repositories.business import BusinessRepository
from app.repositories.taxonomy import CategoryRepository, LocationRepository
from app.schemas.business import BusinessCreateIn, BusinessUpdateIn, SocialLinkIn
from app.services.analytics import ViewCounterService
from app.services.slug import slugify_name, unique_slug
from app.services.verification import has_identity_document

logger = logging.getLogger(__name__)

# Fields an owner must supply before a listing can be reviewed. Kept here rather
# than in the schema because they are required *at submission*, not at save:
# the wizard deliberately allows saving an incomplete draft.
SUBMISSION_REQUIREMENTS: tuple[tuple[str, str], ...] = (
    ("name", "business.field.name"),
    ("short_description", "business.field.short_description"),
    ("category_id", "business.field.category"),
    ("location_id", "business.field.location"),
)


class BusinessService:
    def __init__(self, db: Session) -> None:
        self._db = db
        self._repo = BusinessRepository(db)
        self._categories = CategoryRepository(db)
        self._locations = LocationRepository(db)

    # --- Creation and updates ---------------------------------------------

    def create(self, owner: User, payload: BusinessCreateIn) -> Business:
        self._validate_taxonomy(payload.category_id, payload.location_id)

        business = Business(
            owner_id=owner.id,
            name=payload.name,
            slug=unique_slug(payload.name, self._repo.slug_exists),
            short_description=payload.short_description,
            description=payload.description,
            institution_name=payload.institution_name,
            founding_date=payload.founding_date,
            production_nature=payload.production_nature,
            years_of_experience=payload.years_of_experience,
            owner_relation=payload.owner_relation,
            goods_origin=payload.goods_origin,
            category_id=payload.category_id,
            custom_category_text=payload.custom_category_text,
            location_id=payload.location_id,
            phone=payload.phone,
            whatsapp=payload.whatsapp,
            phone_public=payload.phone_public is not False,
            email=payload.email,
            website=normalize_url(payload.website) if payload.website else None,
            youtube_video_id=(
                youtube_video_id(payload.video_url) if payload.video_url else None
            ),
            address_text=payload.address_text,
            latitude=payload.latitude,
            longitude=payload.longitude,
            maps_url=normalize_maps_url(payload.maps_url) if payload.maps_url else None,
            status=BusinessStatus.DRAFT,
        )
        # Add (and flush) before deriving the haystack: on a transient object
        # not yet attached to the session, relationship access (business.category,
        # business.location) silently returns None regardless of the FK columns
        # above, which would index every new business with a blank category and
        # location.
        self._repo.add(business)
        business.search_text = self._build_search_text(business)

        if payload.social_links:
            self._replace_social_links(business, payload.social_links)

        self._db.commit()
        logger.info(
            "Business created",
            extra={"business_id": str(business.id), "owner_id": str(owner.id)},
        )
        return self._reload(business.id)

    def update(self, business: Business, payload: BusinessUpdateIn) -> Business:
        data = payload.model_dump(exclude_unset=True)
        social_links = data.pop("social_links", None)
        # Popped, not set: the request carries a link and the column holds an
        # id, so leaving it in `data` would setattr a `video_url` attribute
        # onto the model that no column ever reads.
        if "video_url" in data:
            raw_video = data.pop("video_url")
            data["youtube_video_id"] = youtube_video_id(raw_video) if raw_video else None

        if "category_id" in data or "location_id" in data:
            self._validate_taxonomy(
                data.get("category_id", business.category_id),
                data.get("location_id", business.location_id),
            )

        if "website" in data:
            data["website"] = normalize_url(data["website"]) if data["website"] else None
        if "maps_url" in data:
            data["maps_url"] = normalize_maps_url(data["maps_url"]) if data["maps_url"] else None

        if data.get("pickup_available", False) is None:
            data.pop("pickup_available")  # the column is never null
        for field, value in data.items():
            setattr(business, field, value)
        if (
            business.delivery_fee is not None or business.delivery_free_over is not None
        ) and business.delivery_currency is None:
            self._db.rollback()
            raise ValidationError(
                "business.delivery_currency_required", code="delivery_currency_required"
            )

        self._follow_name(business)
        business.search_text = self._build_search_text(business)

        if social_links is not None:
            self._replace_social_links(
                business, [SocialLinkIn.model_validate(link) for link in social_links]
            )

        self._db.commit()
        logger.info("Business updated", extra={"business_id": str(business.id)})
        return self._reload(business.id)

    def delete(self, business: Business) -> None:
        # Images cascade at the database level; storage objects are cleaned up
        # by the caller, which holds the storage backend.
        business_id = business.id
        # View counters do not cascade -- their subject_id carries no foreign
        # key, because it points at one of three tables. See ViewSubject.
        ViewCounterService(self._db).forget(ViewSubject.BUSINESS, business_id)
        for item in list(business.items):
            ViewCounterService(self._db).forget(ViewSubject.PRODUCT, item.id)
        self._repo.delete(business)
        self._db.commit()
        logger.info("Business deleted", extra={"business_id": str(business_id)})

    def refresh_search_text(self, business: Business) -> None:
        """Re-derive the haystack after items change."""
        business.search_text = self._build_search_text(business)
        self._db.flush()

    # --- Submission readiness ---------------------------------------------

    def missing_requirements(self, business: Business) -> list[str]:
        """Translation keys for the fields still needed before review.

        Keys rather than text: the caller renders them in the reader's locale.
        """
        missing = [
            key
            for field, key in SUBMISSION_REQUIREMENTS
            if not getattr(business, field, None)
        ]
        has_logo = business.logo_url or any(
            image.kind is ImageKind.LOGO for image in business.images
        )
        if not has_logo:
            missing.append("business.field.logo")
        if not (business.phone or business.whatsapp):
            missing.append("business.field.contact")
        # The owners made a pin compulsory for every seller; the town is
        # enough. Checked against None: 0.0 is a coordinate.
        if business.latitude is None or business.longitude is None:
            missing.append("business.field.map_pin")
        # A shop is reviewed with something to sell and with its owner's ID
        # (the owners' decision, 9 Nov 2026), now that anyone can open an
        # account by SMS and fill a listing alone.
        if not business.items:
            missing.append("business.field.items")
        if not has_identity_document(self._db, business.owner_id):
            missing.append("business.field.identity")
        if (
            business.category is not None
            and business.category.slug == "other"
            and not (business.custom_category_text or "").strip()
        ):
            missing.append("business.field.custom_category")
        return missing

    def assert_ready_for_review(self, business: Business) -> None:
        missing = self.missing_requirements(business)
        if missing:
            raise ValidationError(
                "business.incomplete",
                code="incomplete_business",
                details={"missing": missing},
                params={"missing": LazyJoin(tuple(missing))},
            )

    # --- internals ---------------------------------------------------------

    def _reload(self, business_id: uuid.UUID) -> Business:
        business = self._repo.get_with_relations(business_id)
        if business is None:  # pragma: no cover - only on concurrent deletion
            raise NotFoundError("business.not_found")
        return business

    def _validate_taxonomy(
        self, category_id: uuid.UUID | None, location_id: uuid.UUID | None
    ) -> None:
        if category_id is not None and self._categories.get(category_id) is None:
            raise ValidationError("business.unknown_category", code="unknown_category")
        if location_id is not None and self._locations.get(location_id) is None:
            raise ValidationError("business.unknown_location", code="unknown_location")

    def _replace_social_links(self, business: Business, links: list[SocialLinkIn]) -> None:
        seen: set[str] = set()
        normalized: list[BusinessSocialLink] = []

        for link in links:
            if not link.url or not link.url.strip():
                continue
            if link.platform.value in seen:
                raise ConflictError(
                    "business.duplicate_social_platform",
                    code="duplicate_social_platform",
                )
            seen.add(link.platform.value)
            normalized.append(
                BusinessSocialLink(
                    business_id=business.id,
                    platform=link.platform,
                    url=normalize_social_url(link.platform, link.url),
                )
            )

        business.social_links.clear()
        self._db.flush()
        for link_model in normalized:
            business.social_links.append(link_model)
        self._db.flush()

    def _follow_name(self, business: Business) -> None:
        """Give the listing the address its name makes, once the name and the
        address have parted (a rename, or a first name later replaced -- the
        owners' report, 6 Nov 2026). The old address is kept as an alias, so
        a link already shared still reaches the shop. An address that already
        fits the name, ``-2`` suffix and all, is left alone."""
        base = slugify_name(business.name)
        current = business.slug
        if current == base or re.fullmatch(rf"{re.escape(base)}-\d+", current or ""):
            return
        new = unique_slug(
            business.name, lambda slug: self._repo.slug_exists(slug, exclude_id=business.id)
        )
        if new == current:
            return
        if current:
            self._db.merge(BusinessSlugAlias(slug=current, business_id=business.id))
        # Back to an address it once had: that one is no longer an alias.
        self._db.execute(
            delete(BusinessSlugAlias).where(BusinessSlugAlias.slug == new)
        )
        business.slug = new
        logger.info(
            "Business address follows its name",
            extra={"business_id": str(business.id), "old_slug": current, "new_slug": new},
        )

    def _build_search_text(self, business: Business) -> str:
        item_titles = " ".join(item.title for item in business.items) if business.items else ""
        if business.category is None:
            category = ""
        elif business.category.slug == "other" and business.custom_category_text:
            # Otherwise every "Other" business would index the same literal
            # category name and none of them would be findable by what they
            # actually are.
            category = business.custom_category_text
        else:
            category = business.category.name_ar
        location = business.location.name_ar if business.location else ""
        return build_search_text(
            business.name,
            business.short_description,
            business.description,
            # A buyer searches for what a place makes and, sometimes, for the
            # registered name on its paperwork. The founding date is not text
            # anyone searches by, so it stays out.
            business.institution_name,
            business.production_nature,
            business.address_text,
            category,
            location,
            item_titles,
        )
