"""Development activities: read by anyone, written by administrators.

The owners' ticket (29 Oct 2026): announcement photographs in a carousel
on the home page, each opening a page of its own, and the same list on a
page in the menu. An administrator keeps an activity or archives it; an
archived one, or one still without its photograph, is invisible to every
public route, its own address included.
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, File, Form, Path, Query, UploadFile, status
from sqlalchemy import Select, String, case, func, select
from sqlalchemy.orm import Session

from app.core.captcha import verify_captcha
from app.core.dependencies import AdminUser, AppSettings, ClientIp, DbSession
from app.core.errors import ConflictError, NotFoundError, RateLimitedError, ValidationError
from app.core.i18n import translate
from app.core.rate_limit import DatabaseRateLimiter, RateLimitRule
from app.core.uploads import read_at_most
from app.models.activity import (
    Activity,
    ActivityRegistration,
    CarouselSlide,
    registration_open,
)
from app.models.enums import ActivityRegistrationMode, ImageKind
from app.schemas.activity import (
    ActivityIn,
    ActivityOut,
    ActivityRegistrationIn,
    ActivityRegistrationOut,
    ActivityRegistrationResult,
    ActivityUpdateIn,
    AdminActivityOut,
    AdminCarouselOut,
    AdminCarouselSlideOut,
    CarouselAddActivityIn,
    CarouselOrderIn,
    CarouselSettingsIn,
    CarouselSlideOut,
    CarouselSlideUpdateIn,
    _http_url,
)
from app.schemas.common import MessageResponse
from app.services import google_sessions
from app.services.carousel import CarouselService, has_ended
from app.services.images import ImageService
from app.services.slug import slugify_name, unique_slug
from app.storage.factory import get_storage

public_router = APIRouter(tags=["activities"])
admin_router = APIRouter(prefix="/admin/activities", tags=["admin-activities"])
carousel_admin_router = APIRouter(prefix="/admin/carousel", tags=["admin-carousel"])

MAX_LISTED = 60


def _ordered(stmt: Select[tuple[Activity]]) -> Select[tuple[Activity]]:
    return stmt.order_by(Activity.sort_order.asc(), Activity.created_at.desc())


def _public() -> Select[tuple[Activity]]:
    return select(Activity).where(Activity.is_archived.is_(False), Activity.image_url.is_not(None))


logger = logging.getLogger(__name__)

# The short link: the first eight characters of the activity's id
# (``/a/c84969c1``), or the whole id. An Arabic slug is mangled or cut off when
# it is pasted into WhatsApp or Instagram (the owners' request, 15 Dec 2026).
_SHORT_CODE = re.compile(r"^[0-9a-f]{8}$")


def find_public_activity(db: Session, key: str) -> Activity | None:
    """An activity by its slug, its id, or its short code."""
    activity = db.execute(_public().where(Activity.slug == key)).scalar_one_or_none()
    if activity is not None:
        return activity
    lowered = key.lower()
    try:
        return db.execute(_public().where(Activity.id == uuid.UUID(lowered))).scalar_one_or_none()
    except ValueError:
        pass
    if _SHORT_CODE.match(lowered):
        matches = (
            db.execute(_public().where(func.cast(Activity.id, String).like(f"{lowered}%")).limit(2))
            .scalars()
            .all()
        )
        # Two ids sharing eight characters is unlikely; when it happens the
        # code names neither rather than guessing.
        if len(matches) == 1:
            return matches[0]
    return None


def _slug_exists(db: DbSession, slug: str, exclude_id: uuid.UUID | None = None) -> bool:
    stmt = select(Activity.id).where(Activity.slug == slug)
    if exclude_id is not None:
        stmt = stmt.where(Activity.id != exclude_id)
    return db.execute(stmt.limit(1)).scalar_one_or_none() is not None


# --- Public ----------------------------------------------------------------


@public_router.get("/activities", response_model=list[ActivityOut])
def list_activities(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=MAX_LISTED)] = MAX_LISTED,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> list[ActivityOut]:
    """Kept activities: upcoming and current first, soonest first; then
    those without dates; then finished ones, newest first (the owners'
    ticket, 31 Oct 2026). ``offset`` pages through them for "load more"."""
    now = datetime.now(UTC)
    end = func.coalesce(Activity.ends_at, Activity.starts_at)
    group = case((end.is_(None), 1), (end >= now, 0), else_=2)
    stmt = (
        _public()
        .order_by(
            group,
            case((end >= now, Activity.starts_at)).asc().nulls_last(),
            func.coalesce(end, Activity.created_at).desc(),
        )
        .limit(limit)
        .offset(offset)
    )
    rows = list(db.execute(stmt).scalars())
    counts = _registration_counts(db)
    return [_public_out(row, counts.get(row.id, 0), now) for row in rows]


def _public_out(activity: Activity, count: int, now: datetime | None = None) -> ActivityOut:
    out = ActivityOut.model_validate(activity)
    out.registration_open = registration_open(activity, count, has_ended(activity, now))
    return out


@public_router.get("/carousel", response_model=list[CarouselSlideOut])
def carousel(db: DbSession) -> list[CarouselSlideOut]:
    """The announcements carousel, in the administrators' order: the home
    page and /activities read the same list."""
    return [_public_slide(slide) for slide in CarouselService(db).visible()]


def _public_slide(slide: CarouselSlide) -> CarouselSlideOut:
    if slide.activity is not None:
        return CarouselSlideOut(
            id=slide.id,
            title=slide.activity.title,
            # The 16:9 card crop when set: the carousel frame is 16:9 too.
            image_url=slide.activity.card_image_url or slide.activity.image_url or "",
            href=f"/activities/{slide.activity.slug}",
        )
    return CarouselSlideOut(
        id=slide.id,
        title=slide.title,
        image_url=slide.image_url or "",
        href=slide.link_url,
        external=bool(slide.link_url),
    )


@public_router.get("/activities/{slug}", response_model=ActivityOut)
def get_activity(slug: Annotated[str, Path(max_length=180)], db: DbSession) -> ActivityOut:
    activity = find_public_activity(db, slug)
    if activity is None:
        raise NotFoundError("activity.not_found")
    return _public_out(activity, _registration_count(db, activity.id))


def _registered(activity: Activity) -> ActivityRegistrationResult:
    return ActivityRegistrationResult(
        message=translate("activity.registered"),
        meeting_url=activity.meeting_url,
        group_url=activity.group_url,
        feedback_url=activity.feedback_url,
    )


@public_router.post(
    "/activities/{slug}/register",
    response_model=ActivityRegistrationResult,
    status_code=status.HTTP_201_CREATED,
)
def register_for_activity(
    slug: Annotated[str, Path(max_length=180)],
    payload: ActivityRegistrationIn,
    db: DbSession,
    settings: AppSettings,
    client_ip: ClientIp,
) -> ActivityRegistrationResult:
    """Sign up on the site (the owners' ticket, 4 Nov 2026).

    Open only while the activity takes sign-ups here and has not ended. The
    same limits as a workshop sign-up: per address, site-wide per day, and
    the captcha when one is configured. Who signed up reaches staff only.
    """
    activity = find_public_activity(db, slug)
    if activity is None:
        raise NotFoundError("activity.not_found")
    if not registration_open(activity, _registration_count(db, activity.id), has_ended(activity)):
        raise ValidationError("activity.registration_closed", code="registration_closed")

    limiter = DatabaseRateLimiter(db)
    if client_ip:
        per_ip = limiter.hit(
            RateLimitRule(
                bucket="activity_ip",
                limit=settings.partner_per_ip_limit,
                window_seconds=settings.partner_per_ip_window_seconds,
            ),
            client_ip,
        )
        if not per_ip.allowed:
            raise RateLimitedError(per_ip.retry_after_seconds, "activity.rate_limited")
    overall = limiter.hit(
        RateLimitRule(
            bucket="activity_global",
            limit=settings.partner_per_day_limit,
            window_seconds=86400,
        ),
        "all",
    )
    if not overall.allowed:
        raise RateLimitedError(overall.retry_after_seconds, "activity.rate_limited")
    if activity.ask_residence and not payload.residence:
        raise ValidationError("activity.residence_required", code="residence_required")
    if activity.ask_occupation and not payload.occupation:
        raise ValidationError("activity.occupation_required", code="occupation_required")
    if activity.ask_community and payload.in_community is None:
        raise ValidationError("activity.community_required", code="community_required")
    if not activity.require_captcha:
        pass  # staff turned the check off for this activity
    elif payload.captcha_token is None and payload.captcha_error:
        # The check failed inside the visitor's browser and its retries failed
        # too (in-app browsers, shared mobile addresses): the sign-up is let
        # through on the rate limits above alone (the owners' decision, 15 Dec
        # 2026). Logged with Cloudflare's code so the cause can be read.
        logger.warning(
            "Captcha unavailable in browser; activity sign-up let through",
            extra={"captcha_error": payload.captcha_error},
        )
    else:
        verify_captcha(payload.captcha_token, settings, client_ip=client_ip)

    already = db.execute(
        select(ActivityRegistration.id)
        .where(
            ActivityRegistration.activity_id == activity.id,
            ActivityRegistration.phone_number == payload.phone_number,
        )
        .limit(1)
    ).scalar_one_or_none()
    if already is not None:
        # The same number twice is the same person pressing again, not a
        # second seat (15 Dec 2026): the first sign-up stands and they read
        # the same answer, so nothing new is stored -- except an email the
        # first one lacked, so the invitation can still reach them.
        first = db.get(ActivityRegistration, already)
        if first is not None and payload.email and not first.email:
            first.email = payload.email
            db.commit()
            google_sessions.sync_activity(db, settings, activity)
        return _registered(activity)

    db.add(
        ActivityRegistration(
            activity_id=activity.id,
            full_name=payload.full_name,
            phone_number=payload.phone_number,
            background=payload.background if activity.ask_background else None,
            residence=payload.residence if activity.ask_residence else None,
            occupation=payload.occupation if activity.ask_occupation else None,
            in_community=payload.in_community if activity.ask_community else None,
            email=payload.email,
        )
    )
    db.commit()
    if payload.email and activity.google_event_id:
        # Added to the event: Google emails them the invitation and Meet link.
        google_sessions.sync_activity(db, settings, activity)
    return _registered(activity)


# --- Administrators --------------------------------------------------------


def _registration_counts(db: DbSession) -> dict[uuid.UUID, int]:
    rows = db.execute(
        select(ActivityRegistration.activity_id, func.count()).group_by(
            ActivityRegistration.activity_id
        )
    ).all()
    return {row[0]: int(row[1]) for row in rows}


def _registration_count(db: DbSession, activity_id: uuid.UUID) -> int:
    return int(
        db.execute(
            select(func.count())
            .select_from(ActivityRegistration)
            .where(ActivityRegistration.activity_id == activity_id)
        ).scalar_one()
    )


def _get_or_404(db: DbSession, activity_id: uuid.UUID) -> Activity:
    activity = db.get(Activity, activity_id)
    if activity is None:
        raise NotFoundError("activity.not_found")
    return activity


def _admin_out(db: DbSession, activity: Activity) -> AdminActivityOut:
    out = AdminActivityOut.model_validate(activity)
    out.in_carousel = CarouselService(db).slide_for(activity.id) is not None
    out.registration_count = _registration_count(db, activity.id)
    out.registration_open = registration_open(
        activity, out.registration_count, has_ended(activity)
    )
    return out


@admin_router.get("", response_model=list[AdminActivityOut])
def admin_list_activities(db: DbSession, admin: AdminUser) -> list[AdminActivityOut]:
    """Every activity, archived included, newest first."""
    rows = list(db.execute(_ordered(select(Activity))).scalars())
    in_carousel = set(
        db.execute(
            select(CarouselSlide.activity_id).where(CarouselSlide.activity_id.is_not(None))
        ).scalars()
    )
    counts = _registration_counts(db)
    now = datetime.now(UTC)
    outs = []
    for row in rows:
        out = AdminActivityOut.model_validate(row)
        out.in_carousel = out.id in in_carousel
        out.registration_count = counts.get(out.id, 0)
        out.registration_open = registration_open(
            row, out.registration_count, has_ended(row, now)
        )
        outs.append(out)
    return outs


@admin_router.get("/{activity_id}/registrations", response_model=list[ActivityRegistrationOut])
def list_activity_registrations(
    activity_id: uuid.UUID, db: DbSession, admin: AdminUser
) -> list[ActivityRegistrationOut]:
    """Who signed up on the site, the latest first."""
    _get_or_404(db, activity_id)
    rows = db.execute(
        select(ActivityRegistration)
        .where(ActivityRegistration.activity_id == activity_id)
        .order_by(ActivityRegistration.created_at.desc())
    ).scalars()
    return [ActivityRegistrationOut.model_validate(row) for row in rows]


@admin_router.get("/{activity_id}/audience")
def activity_audience(activity_id: uuid.UUID, db: DbSession, admin: AdminUser) -> dict[str, object]:
    """Who signed up, in totals only: no name and no phone number leaves here
    (15 Dec 2026), so the connector can describe an audience without reading
    the list itself. One person per phone number; the first sign-up counts."""
    activity = _get_or_404(db, activity_id)
    rows = db.execute(
        select(ActivityRegistration)
        .where(ActivityRegistration.activity_id == activity_id)
        .order_by(ActivityRegistration.created_at.asc())
    ).scalars()
    people: dict[str, ActivityRegistration] = {}
    total = 0
    for row in rows:
        total += 1
        people.setdefault(row.phone_number, row)

    def tally(values: list[str | None]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for value in values:
            key = " ".join((value or "").split()) or "(none)"
            counts[key] = counts.get(key, 0) + 1
        return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))

    beirut = ZoneInfo("Asia/Beirut")
    unique = list(people.values())
    return {
        "activity_id": str(activity.id),
        "title": activity.title,
        "kind": activity.kind.value if activity.kind else None,
        "starts_at": activity.starts_at.isoformat() if activity.starts_at else None,
        "registration_limit": activity.registration_limit,
        "sign_ups": total,
        "people": len(unique),
        "repeat_sign_ups": total - len(unique),
        "asked": {
            "background": activity.ask_background,
            "residence": activity.ask_residence,
            "occupation": activity.ask_occupation,
            "community": activity.ask_community,
        },
        "by_background": tally([r.background for r in unique]),
        "by_residence": tally([r.residence for r in unique]),
        "by_occupation": tally([r.occupation for r in unique]),
        "in_community": {
            "yes": sum(1 for r in unique if r.in_community is True),
            "no": sum(1 for r in unique if r.in_community is False),
            "unanswered": sum(1 for r in unique if r.in_community is None),
        },
        "by_day_beirut": tally(
            [r.created_at.astimezone(beirut).date().isoformat() for r in unique]
        ),
        "by_hour_beirut": dict(
            sorted(tally([f"{r.created_at.astimezone(beirut).hour:02d}" for r in unique]).items())
        ),
    }


@admin_router.post("", response_model=AdminActivityOut, status_code=status.HTTP_201_CREATED)
def create_activity(
    payload: ActivityIn, db: DbSession, admin: AdminUser, settings: AppSettings
) -> AdminActivityOut:
    slug = (
        slugify_name(payload.slug, fallback_prefix="activity")
        if payload.slug
        else unique_slug(payload.title, lambda s: _slug_exists(db, s), fallback_prefix="activity")
    )
    if _slug_exists(db, slug):
        raise ConflictError("activity.duplicate_slug", code="duplicate_slug")
    activity = Activity(slug=slug, **payload.model_dump(exclude={"slug"}))
    db.add(activity)
    db.commit()
    google_sessions.sync_activity(db, settings, activity)
    db.refresh(activity)
    return _admin_out(db, activity)


@admin_router.put("/{activity_id}", response_model=AdminActivityOut)
def update_activity(
    activity_id: uuid.UUID,
    payload: ActivityUpdateIn,
    db: DbSession,
    admin: AdminUser,
    settings: AppSettings,
) -> AdminActivityOut:
    activity = _get_or_404(db, activity_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("slug"):
        slug = slugify_name(data["slug"], fallback_prefix="activity")
        if _slug_exists(db, slug, exclude_id=activity_id):
            raise ConflictError("activity.duplicate_slug", code="duplicate_slug")
        data["slug"] = slug
    else:
        data.pop("slug", None)
    in_carousel = data.pop("in_carousel", None)
    for field in (
        "title",
        "body",
        "is_archived",
        "sort_order",
        "kind",
        "registration_mode",
        "show_calendar",
        "ask_background",
        "ask_residence",
        "ask_occupation",
        "ask_community",
        "require_captcha",
        "google_sync",
    ):
        # Not nullable: an explicit null leaves the value as it was.
        if field in data and data[field] is None:
            data.pop(field)
    for field, value in data.items():
        setattr(activity, field, value)
    if activity.ends_at is not None and (
        activity.starts_at is None or activity.ends_at <= activity.starts_at
    ):
        raise ValidationError("activity.ends_before_start", code="invalid_dates")
    if (
        activity.registration_mode is ActivityRegistrationMode.EXTERNAL
        and not activity.register_url
    ):
        raise ValidationError("activity.external_needs_link", code="missing_register_url")
    carousel = CarouselService(db)
    if activity.is_archived or in_carousel is False:
        # Archived activities leave the carousel; the list keeps them.
        carousel.remove_activity(activity, commit=False)
    elif in_carousel:
        carousel.add_activity(activity, commit=False)
    db.commit()
    google_sessions.sync_activity(db, settings, activity)
    db.refresh(activity)
    return _admin_out(db, activity)


@admin_router.post("/{activity_id}/image", response_model=AdminActivityOut)
def upload_activity_image(
    activity_id: uuid.UUID,
    db: DbSession,
    admin: AdminUser,
    settings: AppSettings,
    file: Annotated[UploadFile, File(description="Announcement image")],
) -> AdminActivityOut:
    activity = _get_or_404(db, activity_id)
    service = ImageService(get_storage(), settings)
    service.delete(activity.image_storage_key)
    stored = service.process_and_store(
        data=read_at_most(file.file, settings.max_upload_bytes),
        content_type=file.content_type,
        owner_id=activity.id,
        kind=ImageKind.COVER,
        prefix="activities",
    )
    first_photo = activity.image_url is None
    activity.image_url, activity.image_storage_key = stored.url, stored.key
    if first_photo and not activity.is_archived:
        # Its first photograph puts it first in the carousel, with no extra
        # step; taken out later, it stays out.
        CarouselService(db).add_activity(activity, commit=False)
    db.commit()
    db.refresh(activity)
    return _admin_out(db, activity)


@admin_router.post("/{activity_id}/card-image", response_model=AdminActivityOut)
def upload_activity_card_image(
    activity_id: uuid.UUID,
    db: DbSession,
    admin: AdminUser,
    settings: AppSettings,
    file: Annotated[UploadFile, File(description="16:9 crop for cards and link previews")],
) -> AdminActivityOut:
    """The card and link-preview image, cropped by the administrator in the
    browser; the photograph itself is left as it is."""
    activity = _get_or_404(db, activity_id)
    service = ImageService(get_storage(), settings)
    stored = service.process_and_store(
        data=read_at_most(file.file, settings.max_upload_bytes),
        content_type=file.content_type,
        owner_id=activity.id,
        kind=ImageKind.COVER,
        prefix="activities",
    )
    service.delete(activity.card_image_storage_key)
    activity.card_image_url, activity.card_image_storage_key = stored.url, stored.key
    db.commit()
    db.refresh(activity)
    return _admin_out(db, activity)


@admin_router.delete("/{activity_id}/card-image", response_model=AdminActivityOut)
def delete_activity_card_image(
    activity_id: uuid.UUID, db: DbSession, admin: AdminUser, settings: AppSettings
) -> AdminActivityOut:
    """Back to the photograph for cards and link previews."""
    activity = _get_or_404(db, activity_id)
    ImageService(get_storage(), settings).delete(activity.card_image_storage_key)
    activity.card_image_url = activity.card_image_storage_key = None
    db.commit()
    db.refresh(activity)
    return _admin_out(db, activity)


@admin_router.delete("/{activity_id}", response_model=MessageResponse)
def delete_activity(
    activity_id: uuid.UUID, db: DbSession, admin: AdminUser, settings: AppSettings
) -> MessageResponse:
    activity = _get_or_404(db, activity_id)
    images = ImageService(get_storage(), settings)
    images.delete(activity.image_storage_key)
    images.delete(activity.card_image_storage_key)
    if activity.google_event_id:
        with httpx.Client(timeout=20) as client:
            google_sessions.GoogleSessions(db, settings, client).cancel(activity)
    db.delete(activity)
    db.commit()
    return MessageResponse(message=translate("activity.deleted"))


# --- The carousel manager --------------------------------------------------


def _admin_slide(slide: CarouselSlide, now: datetime) -> AdminCarouselSlideOut:
    activity = slide.activity
    if activity is not None:
        hidden: Literal["ARCHIVED", "NO_IMAGE", "ENDED"] | None = None
        if activity.is_archived:
            hidden = "ARCHIVED"
        elif not activity.image_url:
            hidden = "NO_IMAGE"
        elif has_ended(activity, now):
            hidden = "ENDED"
        return AdminCarouselSlideOut(
            id=slide.id,
            kind="ACTIVITY",
            position=slide.position,
            activity_id=activity.id,
            title=activity.title,
            image_url=activity.card_image_url or activity.image_url or "",
            href=f"/activities/{activity.slug}",
            ends_at=activity.ends_at,
            hidden_reason=hidden,
        )
    return AdminCarouselSlideOut(
        id=slide.id,
        kind="CUSTOM",
        position=slide.position,
        title=slide.title,
        image_url=slide.image_url or "",
        href=slide.link_url,
        external=bool(slide.link_url),
        link_url=slide.link_url,
    )


def _carousel_out(db: DbSession) -> AdminCarouselOut:
    service = CarouselService(db)
    now = datetime.now(UTC)
    autoremove = service.autoremove_expired()
    slides = [_admin_slide(slide, now) for slide in service.all()]
    if not autoremove:
        for slide in slides:
            if slide.hidden_reason == "ENDED":
                slide.hidden_reason = None
    return AdminCarouselOut(slides=slides, autoremove_expired=autoremove)


@carousel_admin_router.get("", response_model=AdminCarouselOut)
def admin_carousel(db: DbSession, admin: AdminUser) -> AdminCarouselOut:
    """Every slide in order, with why a visitor does not see one, if not."""
    return _carousel_out(db)


@carousel_admin_router.put("/order", response_model=AdminCarouselOut)
def reorder_carousel(payload: CarouselOrderIn, db: DbSession, admin: AdminUser) -> AdminCarouselOut:
    CarouselService(db).reorder(payload.slide_ids)
    return _carousel_out(db)


@carousel_admin_router.post("/activities", response_model=AdminCarouselOut)
def add_activity_slide(
    payload: CarouselAddActivityIn, db: DbSession, admin: AdminUser
) -> AdminCarouselOut:
    activity = _get_or_404(db, payload.activity_id)
    if activity.is_archived:
        raise ValidationError("carousel.archived", code="carousel_archived")
    CarouselService(db).add_activity(activity)
    return _carousel_out(db)


@carousel_admin_router.post("/custom", response_model=AdminCarouselOut)
def add_custom_slide(
    db: DbSession,
    admin: AdminUser,
    settings: AppSettings,
    file: Annotated[UploadFile, File(description="Slide image")],
    title: Annotated[str | None, Form(max_length=200)] = None,
    link_url: Annotated[str | None, Form(max_length=500)] = None,
) -> AdminCarouselOut:
    """A slide of its own: an image, an optional title and an optional link."""
    try:
        link = _http_url(link_url)
    except ValueError as exc:
        raise ValidationError("activity.link_scheme", code="invalid_url") from exc
    stored = ImageService(get_storage(), settings).process_and_store(
        data=read_at_most(file.file, settings.max_upload_bytes),
        content_type=file.content_type,
        owner_id=uuid.uuid4(),
        kind=ImageKind.COVER,
        prefix="carousel",
    )
    CarouselService(db).add_custom(
        image_url=stored.url,
        image_storage_key=stored.key,
        title=(title or "").strip() or None,
        link_url=link,
    )
    return _carousel_out(db)


@carousel_admin_router.put("/settings", response_model=AdminCarouselOut)
def carousel_settings(
    payload: CarouselSettingsIn, db: DbSession, admin: AdminUser
) -> AdminCarouselOut:
    CarouselService(db).set_autoremove_expired(payload.autoremove_expired)
    return _carousel_out(db)


@carousel_admin_router.put("/{slide_id}", response_model=AdminCarouselOut)
def update_custom_slide(
    slide_id: uuid.UUID, payload: CarouselSlideUpdateIn, db: DbSession, admin: AdminUser
) -> AdminCarouselOut:
    """A custom slide's title and link; an activity's slide reads its own."""
    slide = CarouselService(db).get(slide_id)
    if slide.activity_id is not None:
        raise ValidationError("carousel.not_custom", code="carousel_not_custom")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(slide, field, value)
    db.commit()
    return _carousel_out(db)


@carousel_admin_router.delete("/{slide_id}", response_model=AdminCarouselOut)
def delete_slide(
    slide_id: uuid.UUID, db: DbSession, admin: AdminUser, settings: AppSettings
) -> AdminCarouselOut:
    """Out of the carousel. An activity stays on the activities list."""
    service = CarouselService(db)
    key = service.delete(service.get(slide_id))
    if key:
        ImageService(get_storage(), settings).delete(key)
    return _carousel_out(db)
