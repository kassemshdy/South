from __future__ import annotations

from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.i18n import translate
from app.core.phone import normalize_optional_phone
from app.core.urls import normalize_social_url
from app.models.enums import SocialPlatform


class SiteSettingsOut(BaseModel):
    """The site's public contact details; a field that is unset is null."""

    contact_phone: str | None = None
    contact_whatsapp: str | None = None
    contact_email: str | None = None
    social_facebook: str | None = None
    social_instagram: str | None = None
    # A YouTube id, never the link that was pasted -- see youtube_video_id.
    home_video: str | None = None
    offer_video: str | None = None


class SiteSettingsIn(BaseModel):
    """The whole set at once: a field left empty clears that setting.

    Every value is validated the way an owner's listing is, because each one
    is rendered as a link on every page: a phone number is normalised, and a
    social link must be an http(s) address on that platform's own site -- so a
    ``javascript:`` URL or a look-alike host can never reach the footer.
    """

    contact_phone: str | None = Field(default=None, max_length=25)
    contact_whatsapp: str | None = Field(default=None, max_length=25)
    contact_email: EmailStr | None = None
    social_facebook: str | None = Field(default=None, max_length=500)
    social_instagram: str | None = Field(default=None, max_length=500)
    # A YouTube link, stored as its id by the route.
    home_video: str | None = Field(default=None, max_length=500)
    offer_video: str | None = Field(default=None, max_length=500)

    @field_validator("*", mode="before")
    @classmethod
    def _blank_is_unset(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value.strip() if isinstance(value, str) else value

    @field_validator("contact_phone", "contact_whatsapp")
    @classmethod
    def _phones(cls, value: str | None) -> str | None:
        return normalize_optional_phone(value)

    @field_validator("social_facebook")
    @classmethod
    def _facebook(cls, value: str | None) -> str | None:
        return normalize_social_url(SocialPlatform.FACEBOOK, value) if value else None

    @field_validator("social_instagram")
    @classmethod
    def _instagram(cls, value: str | None) -> str | None:
        return normalize_social_url(SocialPlatform.INSTAGRAM, value) if value else None


#: The placeholder a credentials message must keep. The password is sent
#: on its own, as a second message, so a line holding ``{password}`` is
#: dropped from this one (the owners' request, 6 Nov 2026): copied out of
#: the middle of a message on a phone, it arrived with extra characters.
CREDENTIALS_PLACEHOLDERS = ("{phone}",)


class CredentialsMessageOut(BaseModel):
    """The WhatsApp message a new password is sent in; null for the
    site's own default."""

    message: str | None = None


class CredentialsMessageIn(BaseModel):
    """The administrator's own wording, with a channel or group link if they
    like. It must still carry the username; the password follows in a
    message of its own."""

    message: str | None = Field(default=None, max_length=2000)

    @field_validator("message", mode="before")
    @classmethod
    def _blank_is_default(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value.strip() if isinstance(value, str) else value

    @field_validator("message")
    @classmethod
    def _carries_the_login(cls, value: str | None) -> str | None:
        if value is not None and not all(p in value for p in CREDENTIALS_PLACEHOLDERS):
            raise ValueError(translate("site_settings.credentials_placeholders_missing"))
        return value


class RejectionMessageIn(BaseModel):
    """The owners' wording for the WhatsApp message that tells an applicant
    they were not accepted (23 Dec 2026). ``{reason}`` is filled with the
    reviewer's notes in the administrator's browser, so it must be there."""

    message: str | None = Field(default=None, max_length=2000)

    @field_validator("message", mode="before")
    @classmethod
    def _blank_is_default(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value.strip() if isinstance(value, str) else value

    @field_validator("message")
    @classmethod
    def _carries_the_reason(cls, value: str | None) -> str | None:
        if value is not None and "{reason}" not in value:
            raise ValueError(translate("site_settings.rejection_reason_missing"))
        return value


#: Who a useful link on the jobs pages is for: employers browsing the
#: candidates on /jobs, people looking for work on /vacancies, or both.
JobLinkAudience = Literal["employers", "seekers", "both"]


class JobLink(BaseModel):
    """One useful link in the jobs pages' sidebar, e.g. the civil-society
    directory or the official employment platform."""

    title: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=1, max_length=500)
    note: str | None = Field(default=None, max_length=160)
    audience: JobLinkAudience = "both"

    @field_validator("title", "url", "note", mode="before")
    @classmethod
    def _trimmed(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    @field_validator("url")
    @classmethod
    def _web_address(cls, value: str) -> str:
        """Rendered as a link on two public pages, so only an http(s)
        address with a host: never ``javascript:`` or a bare word."""
        parsed = urlparse(value if "://" in value else f"https://{value}")
        bad_host = "." not in parsed.netloc or any(c.isspace() for c in value)
        if parsed.scheme not in ("http", "https") or bad_host:
            raise ValueError(translate("site_settings.job_link_invalid_url"))
        return parsed.geturl()


class JobLinksOut(BaseModel):
    """The sidebar's links in their order; null while an administrator has
    not set any, so the site shows its own starting list."""

    links: list[JobLink] | None = None


class JobLinksIn(BaseModel):
    """The whole list at once; null goes back to the site's starting list
    and an empty list hides the sidebar."""

    links: list[JobLink] | None = Field(default=None, max_length=30)
