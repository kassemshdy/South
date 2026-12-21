"""Development activities announced on the home page.

The owners' ticket (29 Oct 2026): a carousel of announcement photos on the
home page, each opening a page with the details and a way to add it to a
calendar, and the same activities on a page of their own in the menu. Like
a workshop it is written by an administrator only, with no draft step -- an
administrator keeps it or archives it, and an archived activity is gone from
every public route.

People sign up for it on the site itself by default, with an external link
as the administrator's alternative (the owners' ticket, 4 Nov 2026). Like a
workshop sign-up, a registration carries a stranger's name and phone number,
so it is read by administrators only: no public route reads it.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, pg_enum, uuid_pk
from app.models.enums import ActivityKind, ActivityRegistrationMode


class Activity(Base, TimestampMixin):
    __tablename__ = "activities"
    __table_args__ = (Index("ix_activities_archived_order", "is_archived", "sort_order"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    slug: Mapped[str] = mapped_column(String(180), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str | None] = mapped_column(String(300), nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)

    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # Required before it is shown: the carousel is photographs. It is
    # uploaded after the activity is created, so an activity without one is
    # kept off the public routes rather than refused.
    image_url: Mapped[str | None] = mapped_column(String, nullable=True)
    image_storage_key: Mapped[str | None] = mapped_column(String, nullable=True)
    # A 16:9 crop for the list cards and link previews (the owners' request,
    # 6 Nov 2026): the photograph above is often a tall poster, shown whole
    # on the activity's own page. Without one, both use the photograph.
    card_image_url: Mapped[str | None] = mapped_column(String, nullable=True)
    card_image_storage_key: Mapped[str | None] = mapped_column(String, nullable=True)

    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Lower first; ties go to the newest. Superseded for the carousel by
    # CarouselSlide.position (the owners' ticket, 31 Oct 2026); kept so old
    # rows keep their place in any list that still reads it.
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # --- The activities redesign (the owners' ticket, 31 Oct 2026) -------
    kind: Mapped[ActivityKind] = mapped_column(
        pg_enum(ActivityKind, "activity_kind"),
        nullable=False,
        default=ActivityKind.ACTIVITY,
        server_default=ActivityKind.ACTIVITY.value,
    )
    # How people sign up: the form on the activity's page, the link below,
    # or not at all.
    registration_mode: Mapped[ActivityRegistrationMode] = mapped_column(
        pg_enum(ActivityRegistrationMode, "activity_registration_mode"),
        nullable=False,
        default=ActivityRegistrationMode.ON_SITE,
        server_default=ActivityRegistrationMode.ON_SITE.value,
    )
    # A link out to wherever people sign up (a form, a WhatsApp chat), used
    # when ``registration_mode`` is EXTERNAL.
    register_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Given only to someone who has signed up, in the answer to the sign-up and
    # in the calendar event made from it -- never on the public page
    # (15 Dec 2026): the session's call, and the group it is announced in.
    meeting_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    group_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # The form people fill in after the session (a Google Form, say).
    feedback_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Made in the connected Google account (21 Dec 2026): staff tick it, and
    # saving the activity with a date creates or updates the calendar event
    # (with its Meet link) and a copy of the feedback-form template.
    google_sync: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    google_event_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    google_form_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Why the last attempt failed, shown to staff; cleared when one works.
    google_sync_error: Mapped[str | None] = mapped_column(String(300), nullable=True)
    # The button's text; the catalog's own when empty.
    register_label: Mapped[str | None] = mapped_column(String(60), nullable=True)
    show_calendar: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    # The on-site form closes by itself at this many sign-ups (the owners'
    # ticket, 16 Nov 2026); null means no limit.
    registration_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # The administrator's hand on the form: "OPEN" keeps it open past the
    # limit, "CLOSED" shuts it whatever the count; null lets the limit and
    # the dates decide. See ``registration_open``.
    registration_override: Mapped[str | None] = mapped_column(String(10), nullable=True)
    # Which questions the on-site form asks besides name and phone (ticket
    # 6f0b9420, 22 Nov 2026): the background question, and the main place of
    # residence.
    ask_background: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    ask_residence: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    # "The job or profession" (the owners' request, 8 Dec 2026), for
    # consultations and training sessions.
    ask_occupation: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    # "Have you been added to the Janoubona Community?" yes/no (ticket
    # 5e2b13a3, 9 Dec 2026), so the organiser knows whom to add.
    ask_community: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    # Whether the sign-up form shows Cloudflare's robot check (staff choose
    # per activity, 15 Dec 2026). Off, the rate limits alone protect it.
    require_captcha: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )


def registration_open(activity: Activity, count: int, ended: bool) -> bool:
    """Whether the form on the activity's page takes a sign-up right now.

    Only for the on-site form, and never after the activity has ended. An
    administrator's "CLOSED" shuts it; their "OPEN" keeps it open however
    many have signed up; otherwise it closes at ``registration_limit``.
    """
    if activity.registration_mode is not ActivityRegistrationMode.ON_SITE or ended:
        return False
    if activity.registration_override == "CLOSED":
        return False
    if activity.registration_override == "OPEN":
        return True
    return activity.registration_limit is None or count < activity.registration_limit


class ActivityRegistration(Base, TimestampMixin):
    """One person's sign-up for an activity, from the form on its page."""

    __tablename__ = "activity_registrations"

    id: Mapped[uuid.UUID] = uuid_pk()
    activity_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(80), nullable=False)
    phone_number: Mapped[str] = mapped_column(String(20), nullable=False)
    # "Your academic and professional background right now?" (the owners'
    # ticket, 15 Nov 2026): one of ``REGISTRATION_BACKGROUNDS``. Null on the
    # sign-ups taken before the question was asked.
    background: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # "Main place of residence", free text, when the activity asks for it.
    residence: Mapped[str | None] = mapped_column(String(80), nullable=True)
    # The job or profession, free text, when the activity asks for it.
    occupation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # The yes/no answer about the community group, when the activity asks it.
    in_community: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # Optional (21 Dec 2026): given, the person is added to the Google event
    # and Google emails them the invitation with the Meet link.
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)

    activity: Mapped[Activity] = relationship()


class CarouselSlide(Base):
    """One slide of the announcements carousel, on the home page and /activities.

    Either an activity's photograph (``activity_id``) or a custom slide with
    its own image, title and link -- a partner banner, a campaign. One table
    holds the order of both, so the two pages show the same slides in the
    same order. Lower ``position`` first.
    """

    __tablename__ = "carousel_slides"

    id: Mapped[uuid.UUID] = uuid_pk()
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0, index=True)
    activity_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), nullable=True, unique=True
    )
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    image_storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    link_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    activity: Mapped[Activity | None] = relationship()
