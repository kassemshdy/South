from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, pg_enum, uuid_pk
from app.models.enums import (
    BusinessStatus,
    Currency,
    GoodsOrigin,
    ImageKind,
    ModerationActionType,
    OwnerRelation,
    SocialPlatform,
)

if TYPE_CHECKING:
    from app.models.integration import ItemLink, StoreLink
    from app.models.order import Order
    from app.models.taxonomy import Category, Location
    from app.models.testimonial import Testimonial
    from app.models.user import User


class Business(Base, TimestampMixin):
    """A business listing and its moderation state."""

    __tablename__ = "businesses"
    __table_args__ = (
        Index("ix_businesses_status_created_at", "status", "created_at"),
        Index("ix_businesses_status_approved_at", "status", "approved_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Set only when category is the seeded "other" row (slug "other"); the
    # owner's own words for a category that doesn't fit the fixed list.
    custom_category_text: Mapped[str | None] = mapped_column(String(120), nullable=True)
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("locations.id", ondelete="SET NULL"), nullable=True, index=True
    )

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(180), unique=True, index=True, nullable=False)
    short_description: Mapped[str | None] = mapped_column(String(300), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # --- Producer detail (public) ----------------------------------------
    # A goods producer is described by more than a trade name: the registered
    # establishment name can differ from the name it trades under, and what it
    # actually makes is what a buyer searches for. All three are published —
    # unlike the owner's identity, which lives on User and never is.
    institution_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # When the establishment was founded, or when it started producing. A date
    # rather than a year: a workshop that opened last spring should be able to
    # say so.
    founding_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    production_nature: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Years in this trade, which is not the same as the establishment's age:
    # someone who spent fifteen years at a bakery before opening their own
    # last year has both, and the buyer cares about the fifteen. Published
    # for that reason, alongside the founding date.
    years_of_experience: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # --- Who is listing this (never published) ---------------------------
    # Owner, manager or employee. A reviewer's question -- is this person
    # entitled to list on behalf of this establishment -- so it reaches the
    # owner and an administrator and stops there, the same boundary the
    # account holder's identity fields keep. Per business rather than per
    # account: one person may own one place and manage another.
    owner_relation: Mapped[OwnerRelation | None] = mapped_column(
        pg_enum(OwnerRelation, "owner_relation"), nullable=True
    )

    # Made in the South, or imported. Chosen by the door the owner came
    # through, and the default each new product takes -- the products carry
    # their own mark, so a shop selling both appears under both doors. See
    # ``GoodsOrigin``. Every listing that predates the split is local, which
    # is what the platform only accepted until then.
    goods_origin: Mapped[GoodsOrigin] = mapped_column(
        pg_enum(GoodsOrigin, "goods_origin"),
        nullable=False,
        default=GoodsOrigin.LOCAL,
        server_default=GoodsOrigin.LOCAL.value,
    )

    # Public contact details — deliberately separate from the owner's login
    # phone, which is never published.
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    whatsapp: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Whether the numbers above are shown to visitors. The owners asked that
    # everyone listing give a number, and choose whether the public sees it:
    # hidden, it still reaches the team and the dashboard, and a visitor
    # contacts the owner through a message on the site instead.
    phone_public: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    # The stars on this listing's *published* testimonials, kept here so the
    # directory sorts on a column. Written only by TestimonialService.
    rating_average: Mapped[float | None] = mapped_column(Numeric(3, 2), nullable=True)
    rating_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # An owner-recorded introduction, stored as the eleven-character YouTube
    # id rather than the link they pasted: the page composes the embed URL
    # from it, so no owner-supplied string is ever handed to a browser. See
    # ``app.core.urls.youtube_video_id``.
    youtube_video_id: Mapped[str | None] = mapped_column(String(20), nullable=True)

    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    logo_storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cover_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cover_storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)

    address_text: Mapped[str | None] = mapped_column(String(400), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    maps_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    status: Mapped[BusinessStatus] = mapped_column(
        pg_enum(BusinessStatus, "business_status"),
        default=BusinessStatus.DRAFT,
        nullable=False,
        index=True,
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Delivery terms, set by the owner or staff and shown publicly (the
    # owners' request, 22 Dec 2026). ``delivery_available`` None means "not
    # said"; the charge and the free-above threshold share one currency.
    delivery_available: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    delivery_fee: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    delivery_currency: Mapped[Currency | None] = mapped_column(
        pg_enum(Currency, "currency"), nullable=True
    )
    delivery_free_over: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    delivery_areas: Mapped[str | None] = mapped_column(String(200), nullable=True)
    delivery_time: Mapped[str | None] = mapped_column(String(80), nullable=True)
    pickup_available: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Staff following up a shop with nothing on sale (the owners' request,
    # 6 Nov 2026): when it was contacted, by whom, and what they noted.
    # Read only through AdminBusinessOut; no public schema carries them.
    outreach_contacted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    outreach_contacted_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    outreach_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Follower counts of the shop's own Instagram and Facebook pages, fetched
    # through Apify once a day (the owners' request, 9 Nov 2026) so staff can
    # sort shops by them. Null until read; staff-only like the outreach note.
    instagram_followers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    facebook_followers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    followers_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Arabic-normalized haystack maintained by BusinessService on every write.
    # Keeping it denormalized lets a trigram index serve substring search.
    search_text: Mapped[str] = mapped_column(Text, default="", nullable=False)

    owner: Mapped[User] = relationship(back_populates="businesses", foreign_keys=[owner_id])
    approver: Mapped[User | None] = relationship(foreign_keys=[approved_by])
    outreach_contacter: Mapped[User | None] = relationship(foreign_keys=[outreach_contacted_by])
    category: Mapped[Category | None] = relationship(back_populates="businesses")
    location: Mapped[Location | None] = relationship(back_populates="businesses")

    images: Mapped[list[BusinessImage]] = relationship(
        back_populates="business",
        cascade="all, delete-orphan",
        order_by="BusinessImage.sort_order",
    )
    social_links: Mapped[list[BusinessSocialLink]] = relationship(
        back_populates="business", cascade="all, delete-orphan"
    )
    documents: Mapped[list[BusinessDocument]] = relationship(
        back_populates="business",
        cascade="all, delete-orphan",
        order_by="BusinessDocument.created_at",
    )
    items: Mapped[list[BusinessItem]] = relationship(
        back_populates="business",
        cascade="all, delete-orphan",
        order_by="BusinessItem.sort_order",
    )
    moderation_actions: Mapped[list[ModerationAction]] = relationship(
        back_populates="business",
        cascade="all, delete-orphan",
        order_by="ModerationAction.created_at",
    )
    testimonials: Mapped[list[Testimonial]] = relationship(
        back_populates="business",
        cascade="all, delete-orphan",
        order_by="Testimonial.created_at.desc()",
    )
    orders: Mapped[list[Order]] = relationship(
        back_populates="business",
        cascade="all, delete-orphan",
        order_by="Order.created_at.desc()",
    )
    # The shop's own Shopify store, as the connector reports it.
    store_link: Mapped[StoreLink | None] = relationship(
        back_populates="business", cascade="all, delete-orphan", uselist=False
    )

    @property
    def is_public(self) -> bool:
        return self.status is BusinessStatus.APPROVED


class BusinessImage(Base):
    """Metadata for an image; the bytes live in object storage."""

    __tablename__ = "business_images"
    __table_args__ = (
        Index("ix_business_images_business_kind_sort", "business_id", "kind", "sort_order"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    kind: Mapped[ImageKind] = mapped_column(
        pg_enum(ImageKind, "image_kind"), default=ImageKind.GALLERY, nullable=False
    )
    caption: Mapped[str | None] = mapped_column(String(300), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    business: Mapped[Business] = relationship(back_populates="images")


class BusinessDocument(Base):
    """An official paper an owner attached to a listing — the commercial
    register, a municipal licence, a health permit.

    Deliberately its own table rather than a kind on
    :class:`~app.models.verification.OwnerVerificationDocument`. That table
    answers *is this a real person*, holds one row per owner per kind, and is
    redacted out of every agent-facing payload because it is personal. This
    one answers *is this a real establishment*, belongs to the business rather
    than the account — one owner may hold papers for two shops — and describes
    a trading entity, not a human being. Folding them together would mean
    weakening the per-owner uniqueness that makes the first table's invariant
    readable.

    Like that table it has **no public url column**: the bytes are reachable
    only through the admin-gated download route, never linked from a page. A
    commercial register carries the owner's name and the establishment's
    address, so publishing it is exactly the disclosure the identity boundary
    exists to prevent.

    ``label`` is the owner's own words for what the paper is. A fixed enum was
    the obvious alternative and is wrong here: paperwork across the South is
    not uniform, and a list that omits whatever a given municipality issues
    would push people into filing the wrong thing.
    """

    __tablename__ = "business_documents"
    __table_args__ = (
        Index("ix_business_documents_business_created", "business_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    business: Mapped[Business] = relationship(back_populates="documents")


class BusinessSocialLink(Base, TimestampMixin):
    __tablename__ = "business_social_links"
    __table_args__ = (
        UniqueConstraint("business_id", "platform", name="uq_business_social_platform"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[SocialPlatform] = mapped_column(
        pg_enum(SocialPlatform, "social_platform"), nullable=False
    )
    url: Mapped[str] = mapped_column(String(500), nullable=False)

    business: Mapped[Business] = relationship(back_populates="social_links")


class BusinessItem(Base, TimestampMixin):
    """A product, service or menu item — one concept, three presentations."""

    __tablename__ = "business_items"
    __table_args__ = (Index("ix_business_items_business_sort", "business_id", "sort_order"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(180), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[Currency] = mapped_column(
        pg_enum(Currency, "currency"), default=Currency.USD, nullable=False
    )
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    image_storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # The fields below only ever apply to a physical good -- a service or menu
    # item simply leaves them unset, the same way a talent profile leaves
    # fields unset that don't describe its trade.
    good_type: Mapped[str | None] = mapped_column(String(160), nullable=True)
    brand_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    ingredients: Mapped[str | None] = mapped_column(Text, nullable=True)
    manufactured_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    net_weight: Mapped[str | None] = mapped_column(String(80), nullable=True)
    external_link: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Arabic-normalized haystack for the independent products directory,
    # maintained by BusinessItemService the same way Business.search_text is.
    search_text: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # Made in the South, or imported -- per product, because a shop that sells
    # both registers once and each of its goods is shown under its own door.
    # A new product takes its shop's mark unless the owner says otherwise.
    goods_origin: Mapped[GoodsOrigin] = mapped_column(
        pg_enum(GoodsOrigin, "goods_origin"),
        nullable=False,
        default=GoodsOrigin.LOCAL,
        server_default=GoodsOrigin.LOCAL.value,
    )

    # The product's own category (the owners' ticket, 16 Nov 2026), for a
    # shop that sells in more than one. Null means it follows its shop's,
    # which is every product saved before and the common case: change the
    # shop's category and those follow, while one set here stays.
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )

    business: Mapped[Business] = relationship(back_populates="items")
    # joined: every card shows it, and a shop page lists up to 200.
    category: Mapped[Category | None] = relationship(lazy="joined")
    images: Mapped[list[BusinessItemImage]] = relationship(
        back_populates="item",
        order_by="BusinessItemImage.sort_order",
        cascade="all, delete-orphan",
    )
    # selectin: a shop page lists up to 200 items, each with a buy link.
    item_link: Mapped[ItemLink | None] = relationship(
        back_populates="item", cascade="all, delete-orphan", uselist=False, lazy="selectin"
    )

    @property
    def effective_category(self) -> Category | None:
        """What a visitor sees: its own category, else its shop's."""
        return self.category or self.business.category


class BusinessItemImage(Base):
    """Gallery image metadata for a product/service item; bytes live in object storage.

    An item's single ``image_url`` is its card thumbnail (see the existing
    upload-photo endpoint); this table is the additional gallery a buyer opens
    to see more of the actual good, mirroring ``BusinessImage``/``TalentImage``.
    """

    __tablename__ = "business_item_images"
    __table_args__ = (Index("ix_business_item_images_item_sort", "item_id", "sort_order"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("business_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    caption: Mapped[str | None] = mapped_column(String(300), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    item: Mapped[BusinessItem] = relationship(back_populates="images")


class ModerationAction(Base):
    """Append-only audit trail of every moderation decision."""

    __tablename__ = "moderation_actions"

    id: Mapped[uuid.UUID] = uuid_pk()
    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Null when the actor is the owner (a SUBMIT action).
    admin_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[ModerationActionType] = mapped_column(
        pg_enum(ModerationActionType, "moderation_action_type"), nullable=False
    )
    from_status: Mapped[BusinessStatus | None] = mapped_column(
        pg_enum(BusinessStatus, "business_status"), nullable=True
    )
    to_status: Mapped[BusinessStatus] = mapped_column(
        pg_enum(BusinessStatus, "business_status"), nullable=False
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    business: Mapped[Business] = relationship(back_populates="moderation_actions")
    actor: Mapped[User | None] = relationship(foreign_keys=[actor_id])


class BusinessSlugAlias(Base):
    """An address a listing had before it was renamed. It keeps answering,
    so a link already shared still reaches the shop, whose page then moves
    to its current address (the owners' request, 6 Nov 2026)."""

    __tablename__ = "business_slug_aliases"

    slug: Mapped[str] = mapped_column(String(200), primary_key=True)
    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
