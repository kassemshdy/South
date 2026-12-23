"""Sessions made in the connected Google account (21 Dec 2026).

Google is simulated with ``httpx.MockTransport``. These pin that a ticked
activity gets a Meet link and a copy of the feedback-form template, that the
links stay off the public routes, that a sign-up's email is added to the
event, that a Google failure never stops the activity from saving, and that
nothing at all is called without a connection that includes the calendar.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.v1 import activities as activity_routes
from app.core.config import Settings, get_settings
from app.models.user import User
from app.services import gdrive_oauth, google_sessions
from tests.conftest import admin_headers
from tests.samples import ar
from tests.test_activities import _create

MEET = "https://meet.google.com/abc-defg-hij"
RESPONDER = "https://docs.google.com/forms/d/e/copy/viewform"


class FakeGoogle:
    def __init__(self, fail_events: bool = False) -> None:
        self.calls: list[tuple[str, str, Any]] = []
        self.fail_events = fail_events

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url).split("?")[0]
        try:
            body = json.loads(request.content) if request.content else None
        except ValueError:  # the token request is a form, not JSON
            body = None
        self.calls.append((request.method, url, body))
        if url == gdrive_oauth.TOKEN_URL:
            return httpx.Response(200, json={"access_token": "a1", "expires_in": 3600})
        if url == google_sessions.CALENDARS and request.method == "POST":
            return httpx.Response(200, json={"id": "cal-1"})
        if url == google_sessions.FORMS and request.method == "POST":
            return httpx.Response(200, json={"formId": "template-1"})
        if url.endswith(":batchUpdate"):
            return httpx.Response(200, json={})
        if url.endswith("/template-1/copy"):
            return httpx.Response(200, json={"id": "copy-1"})
        if url == f"{google_sessions.FORMS}/copy-1":
            return httpx.Response(200, json={"formId": "copy-1", "responderUri": RESPONDER})
        if "/events" in url:
            if self.fail_events:
                return httpx.Response(403, json={"error": "nope"})
            if request.method == "DELETE":
                return httpx.Response(204)
            return httpx.Response(200, json={"id": "event-1", "hangoutLink": MEET})
        return httpx.Response(404)

    def made(self, method: str, fragment: str) -> list[Any]:
        return [body for m, url, body in self.calls if m == method and fragment in url]


@pytest.fixture
def google(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeGoogle]:
    settings: Settings = get_settings().model_copy(
        update={
            "gdrive_oauth_client_id": "client-id",
            "gdrive_oauth_client_secret": "client-secret",
            "public_base_url": "https://janoubona.example",
        }
    )
    client.app.dependency_overrides[get_settings] = lambda: settings  # type: ignore[attr-defined]
    fake = FakeGoogle()
    real_client = httpx.Client

    def mocked(**kwargs: Any) -> httpx.Client:
        return real_client(transport=httpx.MockTransport(fake), timeout=kwargs.get("timeout"))

    monkeypatch.setattr(google_sessions.httpx, "Client", mocked)
    monkeypatch.setattr(activity_routes.httpx, "Client", mocked)
    connection = gdrive_oauth.Connection(
        refresh_token="r",
        email="admin@janoubona.net",
        folder_id="f",
        connected_at="2026-12-21T00:00:00+00:00",
        scopes=f"openid {google_sessions.CALENDAR_SCOPE}",
    )
    monkeypatch.setattr(gdrive_oauth, "load", lambda db, settings: connection)
    yield fake
    client.app.dependency_overrides.pop(get_settings, None)  # type: ignore[attr-defined]


def _session(client: TestClient, headers: dict[str, str], **extra: object) -> dict:
    return _create(
        client,
        headers,
        slug="online",
        starts_at="2026-12-28T17:00:00Z",
        google_sync=True,
        **extra,
    )


def test_a_ticked_activity_gets_a_meet_link_and_its_own_feedback_form(
    client: TestClient, admin: User, google: FakeGoogle
) -> None:
    headers = admin_headers(client)
    activity = _session(client, headers)

    assert activity["meeting_url"] == MEET
    assert activity["feedback_url"] == RESPONDER
    assert activity["google_event_id"] == "event-1"
    assert activity["google_sync_error"] is None
    # The template is made once, then copied for this session.
    assert len(google.made("POST", google_sessions.FORMS + "/template-1:batchUpdate")) == 1
    event = google.made("POST", "/events")[0]
    assert event["conferenceData"]["createRequest"]["conferenceSolutionKey"]["type"] == "hangoutsMeet"
    assert RESPONDER in event["description"]

    public = client.get("/api/activities/online").text
    assert MEET not in public and RESPONDER not in public

    # Saving again updates the same event and keeps the same form.
    client.put(f"/api/admin/activities/{activity['id']}", headers=headers, json={"title": "x" * 5})
    assert len(google.made("PATCH", "/events/event-1")) == 1
    assert len(google.made("POST", "/template-1/copy")) == 1


def test_a_sign_up_with_an_email_is_added_to_the_event(
    client: TestClient, admin: User, google: FakeGoogle
) -> None:
    _session(client, admin_headers(client))
    signed = client.post(
        "/api/activities/online/register",
        json={
            "full_name": ar("order.customer"),
            "phone_number": "70 111 460",
            "email": " Guest@Example.com ",
        },
    )
    assert signed.status_code == 201, signed.text
    assert signed.json()["meeting_url"] == MEET
    patched = google.made("PATCH", "/events/event-1")[-1]
    assert patched["attendees"] == [{"email": "guest@example.com"}]

    bad = client.post(
        "/api/activities/online/register",
        json={"full_name": ar("order.customer"), "phone_number": "70 111 461", "email": "nope"},
    )
    assert bad.status_code == 422


def test_a_google_failure_never_stops_the_activity_from_saving(
    client: TestClient, admin: User, google: FakeGoogle
) -> None:
    google.fail_events = True
    activity = _session(client, admin_headers(client))
    assert activity["id"]
    assert activity["google_sync_error"]
    assert activity["meeting_url"] is None


def test_deleting_the_activity_cancels_its_event(
    client: TestClient, admin: User, google: FakeGoogle
) -> None:
    headers = admin_headers(client)
    activity = _session(client, headers)
    client.delete(f"/api/admin/activities/{activity['id']}", headers=headers)
    assert google.made("DELETE", "/events/event-1")


def test_nothing_is_called_without_the_calendar_scope(
    client: TestClient, admin: User, google: FakeGoogle, monkeypatch: pytest.MonkeyPatch
) -> None:
    older = gdrive_oauth.Connection(
        refresh_token="r", email="a@b.c", folder_id="f", connected_at="2026-11-13T00:00:00+00:00"
    )
    monkeypatch.setattr(gdrive_oauth, "load", lambda db, settings: older)
    activity = _session(client, admin_headers(client))
    assert activity["meeting_url"] is None
    assert google.calls == []
