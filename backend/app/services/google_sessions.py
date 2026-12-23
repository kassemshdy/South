"""Sessions made in the connected Google account (the owners' request, 21 Dec 2026).

Sign-ups were not all added to the WhatsApp group by hand, so some never got
the session link. With an activity's «create in Google» box ticked, saving it
with a date makes, in the account connected at /admin/site-settings
(admin@janoubona.net):

- a copy of the feedback-form **template** for this session, whose link
  becomes the activity's ``feedback_url``. The template holds the general
  questions, in the owners' wording; it is created once and then edited by
  staff in Google Forms, and each copy can be edited too;
- an event in the site's own **"Janoubona sessions" calendar**, with a Google
  Meet link that becomes the activity's ``meeting_url``, and every sign-up
  that gave an email as a guest, so Google sends them the invitation.

Narrow on purpose: the connection asks for ``calendar.app.created`` (only
calendars this site creates) and ``drive.file`` (only files it creates), so
nothing else in the account is reachable. Inert without the connection or
without the calendar scope, which an older Drive-only connection lacks until
a manager connects again. A failure never stops the activity from saving: it
is logged and shown to staff as ``google_sync_error``.
"""

from __future__ import annotations

import logging
import uuid
from datetime import timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.i18n import translate
from app.models.activity import Activity, ActivityRegistration
from app.models.site_setting import SiteSetting
from app.services import gdrive_oauth

logger = logging.getLogger(__name__)

CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.app.created"
CALENDARS = "https://www.googleapis.com/calendar/v3/calendars"
FORMS = "https://forms.googleapis.com/v1/forms"
DRIVE_FILES = gdrive_oauth.DRIVE_FILES
CALENDAR_NAME = "Janoubona sessions"
TIME_ZONE = "Asia/Beirut"
DEFAULT_LENGTH = timedelta(hours=1)

#: ``site_settings`` rows; never served to the public site.
CALENDAR_KEY = "gsessions:calendar"
TEMPLATE_KEY = "gsessions:form_template"

#: The template's general questions: (title key, option count); 0 = paragraph.
QUESTIONS: tuple[tuple[str, int], ...] = (
    ("gforms.q1", 3),
    ("gforms.q2", 3),
    ("gforms.q3", 4),
    ("gforms.q4", 5),
    ("gforms.q5", 0),
)


class GoogleError(Exception):
    """A Google call that did not work, worded for staff."""


def connection_scopes(connection: gdrive_oauth.Connection | None) -> set[str]:
    return set((connection.scopes or "").split()) if connection else set()


def can_schedule(db: Session, settings: Settings) -> bool:
    return CALENDAR_SCOPE in connection_scopes(gdrive_oauth.load(db, settings))


def template_edit_url(db: Session) -> str | None:
    row = db.get(SiteSetting, TEMPLATE_KEY)
    return f"https://docs.google.com/forms/d/{row.value}/edit" if row else None


class GoogleSessions:
    def __init__(self, db: Session, settings: Settings, client: httpx.Client) -> None:
        self.db, self.settings, self.client = db, settings, client
        self.connection = gdrive_oauth.load(db, settings)
        self._token: str | None = None

    @property
    def ready(self) -> bool:
        return CALENDAR_SCOPE in connection_scopes(self.connection)

    # --- plumbing ---------------------------------------------------------

    def _headers(self) -> dict[str, str]:
        if self._token is None:
            assert self.connection is not None
            fetch = gdrive_oauth.refresher(self.settings, self.connection.refresh_token)
            self._token = str(fetch(self.client)["access_token"])
        return {"Authorization": f"Bearer {self._token}"}

    def _call(self, method: str, url: str, **kwargs: Any) -> dict[str, Any]:
        response = self.client.request(method, url, headers=self._headers(), **kwargs)
        if response.status_code >= 400:
            raise GoogleError(f"Google {method} {url.split('?')[0]} -> {response.status_code}")
        if not response.content:
            return {}
        body: dict[str, Any] = response.json()
        return body

    def _setting(self, key: str) -> str | None:
        row = self.db.get(SiteSetting, key)
        return row.value if row else None

    def _keep(self, key: str, value: str) -> None:
        row = self.db.get(SiteSetting, key)
        if row is None:
            self.db.add(SiteSetting(key=key, value=value))
        else:
            row.value = value

    # --- the calendar and the template ------------------------------------

    def calendar_id(self) -> str:
        known = self._setting(CALENDAR_KEY)
        if known:
            return known
        made = self._call("POST", CALENDARS, json={"summary": CALENDAR_NAME, "timeZone": TIME_ZONE})
        self._keep(CALENDAR_KEY, str(made["id"]))
        return str(made["id"])

    def template_id(self) -> str:
        known = self._setting(TEMPLATE_KEY)
        if known:
            return known
        title = translate("gforms.template_title", locale="ar")
        made = self._call("POST", FORMS, json={"info": {"title": title, "documentTitle": title}})
        form_id = str(made["formId"])
        requests: list[dict[str, Any]] = [
            {
                "updateFormInfo": {
                    "info": {"description": translate("gforms.template_description", locale="ar")},
                    "updateMask": "description",
                }
            }
        ]
        for index, (key, options) in enumerate(QUESTIONS):
            question: dict[str, Any] = (
                {
                    "choiceQuestion": {
                        "type": "RADIO",
                        "options": [
                            {"value": translate(f"{key}.o{n}", locale="ar")}
                            for n in range(1, options + 1)
                        ],
                    }
                }
                if options
                else {"textQuestion": {"paragraph": True}}
            )
            requests.append(
                {
                    "createItem": {
                        "item": {
                            "title": translate(f"{key}.title", locale="ar"),
                            "questionItem": {"question": {"required": bool(options), **question}},
                        },
                        "location": {"index": index},
                    }
                }
            )
        requests.append(
            {
                "createItem": {
                    "item": {
                        "description": translate("gforms.closing", locale="ar"),
                        "textItem": {},
                    },
                    "location": {"index": len(QUESTIONS)},
                }
            }
        )
        self._call("POST", f"{FORMS}/{form_id}:batchUpdate", json={"requests": requests})
        self._keep(TEMPLATE_KEY, form_id)
        return form_id

    def _copy(self, template: str, title: str) -> dict[str, Any]:
        return self._call(
            "POST", f"{DRIVE_FILES}/{template}/copy", params={"fields": "id"}, json={"name": title}
        )

    def _feedback_form(self, activity: Activity) -> None:
        """A copy of the template for this session, unless it already has a form."""
        if activity.google_form_id or activity.feedback_url:
            return
        title = translate("gforms.copy_title", locale="ar", title=activity.title)[:250]
        try:
            copy = self._copy(self.template_id(), title)
        except GoogleError:
            # The template was deleted in Google: make it again, once.
            stale = self.db.get(SiteSetting, TEMPLATE_KEY)
            if stale is not None:
                self.db.delete(stale)
                self.db.flush()
            copy = self._copy(self.template_id(), title)
        form_id = str(copy["id"])
        self._call(
            "POST",
            f"{FORMS}/{form_id}:batchUpdate",
            json={
                "requests": [
                    {"updateFormInfo": {"info": {"title": title}, "updateMask": "title"}}
                ]
            },
        )
        form = self._call("GET", f"{FORMS}/{form_id}")
        activity.google_form_id = form_id
        activity.feedback_url = str(form.get("responderUri") or "") or None

    # --- the event ---------------------------------------------------------

    def _attendees(self, activity: Activity) -> list[dict[str, str]]:
        emails = self.db.execute(
            select(ActivityRegistration.email)
            .where(ActivityRegistration.activity_id == activity.id)
            .where(ActivityRegistration.email.is_not(None))
            .order_by(ActivityRegistration.created_at)
        ).scalars()
        return [{"email": e} for e in dict.fromkeys(emails) if e]

    def _event_body(self, activity: Activity) -> dict[str, Any]:
        assert activity.starts_at is not None
        end = activity.ends_at or activity.starts_at + DEFAULT_LENGTH
        page = f"{self.settings.public_base_url.rstrip('/')}/a/{str(activity.id)[:8]}"
        description = "\n\n".join(
            part for part in (activity.summary, activity.feedback_url, page) if part
        )
        return {
            "summary": activity.title,
            "description": description,
            "start": {"dateTime": activity.starts_at.isoformat(), "timeZone": TIME_ZONE},
            "end": {"dateTime": end.isoformat(), "timeZone": TIME_ZONE},
            "attendees": self._attendees(activity),
            "guestsCanSeeOtherGuests": False,
        }

    def sync(self, activity: Activity) -> None:
        """Make or update the form and the event; record why if Google refuses."""
        if not (activity.google_sync and activity.starts_at and self.ready):
            return
        try:
            self._feedback_form(activity)
            events = f"{CALENDARS}/{self.calendar_id()}/events"
            body = self._event_body(activity)
            params = {"conferenceDataVersion": 1, "sendUpdates": "all"}
            if activity.google_event_id:
                event = self._call(
                    "PATCH", f"{events}/{activity.google_event_id}", params=params, json=body
                )
            else:
                body["conferenceData"] = {
                    "createRequest": {
                        "requestId": str(uuid.uuid4()),
                        "conferenceSolutionKey": {"type": "hangoutsMeet"},
                    }
                }
                event = self._call("POST", events, params=params, json=body)
                activity.google_event_id = str(event["id"])
            link = event.get("hangoutLink")
            if link:
                activity.meeting_url = str(link)
            activity.google_sync_error = None
        except (GoogleError, httpx.HTTPError, KeyError, ValueError) as error:
            logger.warning("Google session sync failed", extra={"activity_id": str(activity.id)})
            activity.google_sync_error = str(error)[:300]

    def cancel(self, activity: Activity) -> None:
        """The activity is gone: cancel its event, telling the guests."""
        if not (activity.google_event_id and self.ready):
            return
        try:
            self._call(
                "DELETE",
                f"{CALENDARS}/{self.calendar_id()}/events/{activity.google_event_id}",
                params={"sendUpdates": "all"},
            )
        except (GoogleError, httpx.HTTPError):
            logger.warning("Google event cancel failed", extra={"activity_id": str(activity.id)})


def sync_activity(db: Session, settings: Settings, activity: Activity) -> None:
    """Run after the activity is committed; commits what Google gave back."""
    if not activity.google_sync:
        return
    with httpx.Client(timeout=20) as client:
        sessions = GoogleSessions(db, settings, client)
        if not sessions.ready:
            return
        sessions.sync(activity)
    db.commit()
