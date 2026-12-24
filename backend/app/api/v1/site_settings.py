"""The site's own contact details and social accounts: read by anyone, set by
an admin. See ``SiteSetting``."""

from __future__ import annotations

import json

from fastapi import APIRouter
from sqlalchemy import select

from app.core.dependencies import AdminUser, DbSession
from app.core.urls import youtube_video_id
from app.models.site_setting import SITE_SETTING_KEYS, SiteSetting
from app.schemas.growth_report import OfferPopupOut
from app.schemas.site_setting import (
    CredentialsMessageIn,
    CredentialsMessageOut,
    JobLinksIn,
    JobLinksOut,
    RejectionMessageIn,
    SiteSettingsIn,
    SiteSettingsOut,
)
from app.services.growth_report import GrowthReportService

public_router = APIRouter(prefix="/site-settings", tags=["site-settings"])
admin_router = APIRouter(prefix="/admin/site-settings", tags=["admin-site-settings"])


def _current(db: DbSession) -> SiteSettingsOut:
    rows = {row.key: row.value for row in db.execute(select(SiteSetting)).scalars()}
    return SiteSettingsOut(**{key: rows.get(key) for key in SITE_SETTING_KEYS})


@public_router.get("", response_model=SiteSettingsOut)
def site_settings(db: DbSession) -> SiteSettingsOut:
    return _current(db)


@public_router.get("/offer-popup", response_model=OfferPopupOut)
def offer_popup(db: DbSession) -> OfferPopupOut:
    """The offer to sellers, for the visitors' popup, while it is on."""
    return GrowthReportService(db).offer_popup()


@admin_router.get("", response_model=SiteSettingsOut)
def admin_site_settings(db: DbSession, admin: AdminUser) -> SiteSettingsOut:
    return _current(db)


@admin_router.put("", response_model=SiteSettingsOut)
def update_site_settings(
    payload: SiteSettingsIn, db: DbSession, admin: AdminUser
) -> SiteSettingsOut:
    values = payload.model_dump()
    # Stored as an id, so the page composes the embed address itself and
    # renders nothing an administrator typed (see youtube_video_id).
    for video in ("home_video", "offer_video"):
        if values.get(video):
            values[video] = youtube_video_id(values[video])
    for key in SITE_SETTING_KEYS:
        value = values.get(key)
        row = db.get(SiteSetting, key)
        if value is None:
            if row is not None:
                db.delete(row)
        elif row is None:
            db.add(SiteSetting(key=key, value=str(value)))
        else:
            row.value = str(value)
    db.commit()
    return _current(db)


#: Kept out of ``SITE_SETTING_KEYS`` on purpose: those are served to every
#: visitor, and this may carry a private WhatsApp group's invite link.
CREDENTIALS_MESSAGE_KEY = "credentials_message"


@admin_router.get("/credentials-message", response_model=CredentialsMessageOut)
def credentials_message(db: DbSession, admin: AdminUser) -> CredentialsMessageOut:
    row = db.get(SiteSetting, CREDENTIALS_MESSAGE_KEY)
    return CredentialsMessageOut(message=row.value if row else None)


@admin_router.put("/credentials-message", response_model=CredentialsMessageOut)
def set_credentials_message(
    payload: CredentialsMessageIn, db: DbSession, admin: AdminUser
) -> CredentialsMessageOut:
    """The administrator's wording for the message a password is sent in.
    Only the template is stored: it is filled with the password in the
    administrator's browser, and the server never holds the plaintext."""
    row = db.get(SiteSetting, CREDENTIALS_MESSAGE_KEY)
    if payload.message is None:
        if row is not None:
            db.delete(row)
    elif row is None:
        db.add(SiteSetting(key=CREDENTIALS_MESSAGE_KEY, value=payload.message))
    else:
        row.value = payload.message
    db.commit()
    return CredentialsMessageOut(message=payload.message)


#: Admin-only like the credentials message: the owners' wording for a
#: rejection, which may name a group or a contact they keep private.
REJECTION_MESSAGE_KEY = "rejection_message"


@admin_router.get("/rejection-message", response_model=CredentialsMessageOut)
def rejection_message(db: DbSession, admin: AdminUser) -> CredentialsMessageOut:
    row = db.get(SiteSetting, REJECTION_MESSAGE_KEY)
    return CredentialsMessageOut(message=row.value if row else None)


@admin_router.put("/rejection-message", response_model=CredentialsMessageOut)
def set_rejection_message(
    payload: RejectionMessageIn, db: DbSession, admin: AdminUser
) -> CredentialsMessageOut:
    """The wording a rejection is sent in; null goes back to the site's own."""
    row = db.get(SiteSetting, REJECTION_MESSAGE_KEY)
    if payload.message is None:
        if row is not None:
            db.delete(row)
    elif row is None:
        db.add(SiteSetting(key=REJECTION_MESSAGE_KEY, value=payload.message))
    else:
        row.value = payload.message
    db.commit()
    return CredentialsMessageOut(message=payload.message)


#: The jobs pages' sidebar (the owners' request, 9 Nov 2026), stored as
#: JSON. Public by nature: every link in it is shown to every visitor.
JOB_LINKS_KEY = "job_links"


def _job_links(db: DbSession) -> JobLinksOut:
    row = db.get(SiteSetting, JOB_LINKS_KEY)
    return JobLinksOut(links=json.loads(row.value) if row else None)


@public_router.get("/job-links", response_model=JobLinksOut)
def job_links(db: DbSession) -> JobLinksOut:
    return _job_links(db)


@admin_router.put("/job-links", response_model=JobLinksOut)
def set_job_links(payload: JobLinksIn, db: DbSession, admin: AdminUser) -> JobLinksOut:
    row = db.get(SiteSetting, JOB_LINKS_KEY)
    if payload.links is None:
        if row is not None:
            db.delete(row)
    else:
        value = json.dumps(
            [link.model_dump() for link in payload.links], ensure_ascii=False
        )
        if row is None:
            db.add(SiteSetting(key=JOB_LINKS_KEY, value=value))
        else:
            row.value = value
    db.commit()
    return _job_links(db)
