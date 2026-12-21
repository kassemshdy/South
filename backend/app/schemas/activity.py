from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, computed_field, field_validator, model_validator

from app.core.i18n import translate
from app.core.phone import normalize_phone
from app.models.enums import ActivityKind, ActivityRegistrationMode
from app.schemas.common import ORMModel
from app.services.images import thumbnail_url


def _http_url(value: str | None) -> str | None:
    """A registration or slide link: empty, or an http(s) address."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if not cleaned.lower().startswith(("http://", "https://")):
        raise ValueError(translate("activity.link_scheme"))
    return cleaned


_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _blank_none(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip() or None


#: An administrator's hand on the sign-up form (the owners' ticket, 16 Nov
#: 2026): keep it open past the limit, or close it now.
RegistrationOverride = Literal["OPEN", "CLOSED"]


class ActivityIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=10)
    summary: str | None = Field(default=None, max_length=300)
    slug: str | None = Field(default=None, max_length=180)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    location: str | None = Field(default=None, max_length=200)
    sort_order: int = Field(default=0, ge=-1000, le=1000)
    kind: ActivityKind = ActivityKind.ACTIVITY
    registration_mode: ActivityRegistrationMode = ActivityRegistrationMode.ON_SITE
    register_url: str | None = Field(default=None, max_length=500)
    meeting_url: str | None = Field(default=None, max_length=500)
    group_url: str | None = Field(default=None, max_length=500)
    feedback_url: str | None = Field(default=None, max_length=500)
    google_sync: bool = False
    register_label: str | None = Field(default=None, max_length=60)
    show_calendar: bool = True
    ask_background: bool = True
    ask_residence: bool = False
    ask_occupation: bool = False
    ask_community: bool = False
    require_captcha: bool = True
    registration_limit: int | None = Field(default=None, ge=1, le=100_000)
    registration_override: RegistrationOverride | None = None

    _register_url = field_validator("register_url")(classmethod(lambda cls, v: _http_url(v)))
    _private_links = field_validator("meeting_url", "group_url", "feedback_url")(
        classmethod(lambda cls, v: _http_url(v))
    )
    _register_label = field_validator("register_label")(classmethod(lambda cls, v: _blank_none(v)))

    @model_validator(mode="after")
    def _ends_after_it_starts(self) -> ActivityIn:
        if self.ends_at is not None and (self.starts_at is None or self.ends_at <= self.starts_at):
            raise ValueError("ends_at must be after starts_at")
        return self

    @model_validator(mode="after")
    def _external_needs_its_link(self) -> ActivityIn:
        if self.registration_mode is ActivityRegistrationMode.EXTERNAL and not self.register_url:
            raise ValueError(translate("activity.external_needs_link"))
        return self


class ActivityUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    body: str | None = Field(default=None, min_length=10)
    summary: str | None = Field(default=None, max_length=300)
    slug: str | None = Field(default=None, max_length=180)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    location: str | None = Field(default=None, max_length=200)
    sort_order: int | None = Field(default=None, ge=-1000, le=1000)
    # Archiving is an edit: the administrator keeps it or puts it away.
    is_archived: bool | None = None
    kind: ActivityKind | None = None
    registration_mode: ActivityRegistrationMode | None = None
    register_url: str | None = Field(default=None, max_length=500)
    meeting_url: str | None = Field(default=None, max_length=500)
    group_url: str | None = Field(default=None, max_length=500)
    feedback_url: str | None = Field(default=None, max_length=500)
    google_sync: bool | None = None
    register_label: str | None = Field(default=None, max_length=60)
    show_calendar: bool | None = None
    ask_background: bool | None = None
    ask_residence: bool | None = None
    ask_occupation: bool | None = None
    ask_community: bool | None = None
    require_captcha: bool | None = None
    # Null clears either: no limit, and the limit decides again.
    registration_limit: int | None = Field(default=None, ge=1, le=100_000)
    registration_override: RegistrationOverride | None = None
    # The form's "show in carousel" box: true puts it first, false takes it
    # out. Needs the photograph.
    in_carousel: bool | None = None

    _register_url = field_validator("register_url")(classmethod(lambda cls, v: _http_url(v)))
    _private_links = field_validator("meeting_url", "group_url", "feedback_url")(
        classmethod(lambda cls, v: _http_url(v))
    )
    _register_label = field_validator("register_label")(classmethod(lambda cls, v: _blank_none(v)))


class ActivityOut(ORMModel):
    """What a visitor reads: kept activities that have their photograph."""

    id: uuid.UUID
    slug: str
    title: str
    summary: str | None = None
    body: str
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    location: str | None = None
    image_url: str | None = None
    # The 16:9 crop for cards and link previews; None means use image_url.
    card_image_url: str | None = None
    kind: ActivityKind = ActivityKind.ACTIVITY
    registration_mode: ActivityRegistrationMode = ActivityRegistrationMode.ON_SITE
    register_url: str | None = None
    register_label: str | None = None
    show_calendar: bool = True
    ask_background: bool = True
    ask_residence: bool = False
    ask_occupation: bool = False
    ask_community: bool = False
    require_captcha: bool = True
    # Whether the on-site form takes a sign-up now (the limit, the
    # administrator's override and the dates together); never the count.
    registration_open: bool = False

    @computed_field  # type: ignore[prop-decorator]
    @property
    def image_thumb_url(self) -> str | None:
        return thumbnail_url(self.image_url)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def card_thumb_url(self) -> str | None:
        """What a card draws: the 16:9 crop when there is one, else the photograph."""
        return thumbnail_url(self.card_image_url or self.image_url)


class AdminActivityOut(ActivityOut):
    # Staff only: a public ActivityOut never carries these.
    meeting_url: str | None = None
    group_url: str | None = None
    feedback_url: str | None = None
    google_sync: bool = False
    google_event_id: str | None = None
    google_sync_error: str | None = None
    is_archived: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime
    in_carousel: bool = False
    registration_count: int = 0
    registration_limit: int | None = None
    registration_override: str | None = None


#: The answers to the sign-up form's background question (the owners'
#: ticket, 15 Nov 2026), in the order the form shows them.
RegistrationBackground = Literal["student", "new_graduate", "job_seeker", "employed", "other"]


class ActivityRegistrationIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=80)
    phone_number: str = Field(min_length=6, max_length=20)
    background: RegistrationBackground | None = None
    residence: str | None = Field(default=None, max_length=80)
    occupation: str | None = Field(default=None, max_length=120)
    in_community: bool | None = None
    # Optional: given, Google sends the calendar invitation (21 Dec 2026).
    email: str | None = Field(default=None, max_length=254)
    captcha_token: str | None = Field(default=None, max_length=4096)
    # Cloudflare's error code when its check could not be completed in the
    # browser at all; the sign-up then rests on the rate limits alone.
    captcha_error: str | None = Field(default=None, max_length=40)

    @field_validator("full_name")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()

    @field_validator("residence", "occupation")
    @classmethod
    def _residence(cls, value: str | None) -> str | None:
        return (value or "").strip() or None

    @field_validator("phone_number")
    @classmethod
    def _normalize(cls, value: str) -> str:
        return normalize_phone(value)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str | None) -> str | None:
        cleaned = (value or "").strip().lower()
        if not cleaned:
            return None
        if not _EMAIL.fullmatch(cleaned):
            raise ValueError(translate("activity.email_invalid"))
        return cleaned


class ActivityRegistrationResult(BaseModel):
    """The answer to a sign-up: the thanks, and the links that only someone
    who signed up receives."""

    message: str
    meeting_url: str | None = None
    group_url: str | None = None
    feedback_url: str | None = None


class ActivityRegistrationOut(ORMModel):
    """The administrator's view of a sign-up; there is no other."""

    email: str | None = None
    id: uuid.UUID
    full_name: str
    phone_number: str
    background: str | None = None
    residence: str | None = None
    occupation: str | None = None
    in_community: bool | None = None
    created_at: datetime


class CarouselSlideOut(BaseModel):
    """A slide as a visitor sees it."""

    id: uuid.UUID
    title: str | None = None
    image_url: str
    # An activity's own page (internal) or a custom slide's link (external);
    # null when a custom slide has no link.
    href: str | None = None
    external: bool = False

    @computed_field  # type: ignore[prop-decorator]
    @property
    def image_thumb_url(self) -> str | None:
        return thumbnail_url(self.image_url)


class AdminCarouselSlideOut(CarouselSlideOut):
    kind: Literal["ACTIVITY", "CUSTOM"]
    position: int
    activity_id: uuid.UUID | None = None
    link_url: str | None = None
    ends_at: datetime | None = None
    # Why a visitor does not see it right now, if they do not.
    hidden_reason: Literal["ARCHIVED", "NO_IMAGE", "ENDED"] | None = None


class AdminCarouselOut(BaseModel):
    slides: list[AdminCarouselSlideOut]
    autoremove_expired: bool


class CarouselOrderIn(BaseModel):
    slide_ids: list[uuid.UUID] = Field(max_length=200)


class CarouselAddActivityIn(BaseModel):
    activity_id: uuid.UUID


class CarouselSlideUpdateIn(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    link_url: str | None = Field(default=None, max_length=500)

    _link = field_validator("link_url")(classmethod(lambda cls, v: _http_url(v)))
    _title = field_validator("title")(classmethod(lambda cls, v: _blank_none(v)))


class CarouselSettingsIn(BaseModel):
    autoremove_expired: bool
