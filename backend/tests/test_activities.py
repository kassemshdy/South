"""Development activities (29 Oct 2026): announced in a carousel on the
home page and on a page of their own, written and archived by staff only."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api.v1.home import SECTIONS, HomeSection, _normalise
from app.models.user import User
from tests.conftest import admin_headers, sign_in
from tests.samples import ar
from tests.test_permissions import _invite


def _jpeg() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (800, 450), (200, 220, 210)).save(buffer, format="JPEG")
    return buffer.getvalue()


def _body(**extra: object) -> dict[str, object]:
    return {
        "title": ar("business.first"),
        "body": ar("business.applicant_description"),
        **extra,
    }


def _create(
    client: TestClient, headers: dict[str, str], *, image: bool = True, **extra: object
) -> dict:
    created = client.post("/api/admin/activities", headers=headers, json=_body(**extra))
    assert created.status_code == 201, created.text
    activity = created.json()
    if image:
        uploaded = client.post(
            f"/api/admin/activities/{activity['id']}/image",
            headers=headers,
            files={"file": ("a.jpg", _jpeg(), "image/jpeg")},
        )
        assert uploaded.status_code == 200, uploaded.text
        activity = uploaded.json()
    return activity


def test_an_archived_activity_leaves_every_public_route(client: TestClient, admin: User) -> None:
    headers = admin_headers(client)
    kept = _create(client, headers, slug="kept")
    archived = _create(client, headers, slug="archived")
    put = client.put(
        f"/api/admin/activities/{archived['id']}", headers=headers, json={"is_archived": True}
    )
    assert put.status_code == 200 and put.json()["is_archived"] is True

    assert [a["slug"] for a in client.get("/api/activities").json()] == [kept["slug"]]
    assert client.get(f"/api/activities/{kept['slug']}").status_code == 200
    assert client.get(f"/api/activities/{archived['slug']}").status_code == 404

    # Kept again, it is back.
    client.put(
        f"/api/admin/activities/{archived['id']}", headers=headers, json={"is_archived": False}
    )
    assert client.get(f"/api/activities/{archived['slug']}").status_code == 200


def test_no_photograph_no_announcement(client: TestClient, admin: User) -> None:
    headers = admin_headers(client)
    bare = _create(client, headers, image=False, slug="bare")
    assert client.get("/api/activities").json() == []
    assert client.get(f"/api/activities/{bare['slug']}").status_code == 404


def test_upcoming_first_then_undated_then_finished(client: TestClient, admin: User) -> None:
    """The owners' ticket of 31 Oct 2026: upcoming and current first, the
    soonest first; finished ones last, the most recent first."""
    headers = admin_headers(client)
    now = datetime.now(UTC)

    def at(days: int) -> str:
        return (now + timedelta(days=days)).isoformat()

    _create(client, headers, slug="later", starts_at=at(10))
    _create(client, headers, slug="soon", starts_at=at(2))
    _create(client, headers, slug="undated")
    _create(client, headers, slug="long-ago", starts_at=at(-30), ends_at=at(-29))
    _create(client, headers, slug="last-week", starts_at=at(-7), ends_at=at(-6))
    _create(client, headers, slug="running", starts_at=at(-1), ends_at=at(3))
    slugs = [a["slug"] for a in client.get("/api/activities").json()]
    assert slugs == ["running", "soon", "later", "undated", "last-week", "long-ago"]
    page = [a["slug"] for a in client.get("/api/activities?limit=2&offset=2").json()]
    assert page == ["later", "undated"]


def test_staff_write_edit_and_delete(client: TestClient, admin: User) -> None:
    headers = admin_headers(client)
    starts = datetime.now(UTC) + timedelta(days=5)
    activity = _create(
        client,
        headers,
        slug="dated",
        starts_at=starts.isoformat(),
        ends_at=(starts + timedelta(hours=2)).isoformat(),
        location=ar("business.first"),
    )
    assert activity["image_url"]

    edited = client.put(
        f"/api/admin/activities/{activity['id']}",
        headers=headers,
        json={"summary": ar("business.first")},
    )
    assert edited.status_code == 200 and edited.json()["summary"] == ar("business.first")

    backwards = client.put(
        f"/api/admin/activities/{activity['id']}",
        headers=headers,
        json={"ends_at": (starts - timedelta(hours=1)).isoformat()},
    )
    assert backwards.status_code == 422

    listed = client.get("/api/admin/activities", headers=headers).json()
    assert [a["slug"] for a in listed] == ["dated"]

    deleted = client.delete(f"/api/admin/activities/{activity['id']}", headers=headers)
    assert deleted.status_code == 200
    assert client.get("/api/activities").json() == []


def test_only_content_staff_may_write(client: TestClient, admin: User) -> None:
    manager = admin_headers(client)
    editor = _invite(client, manager, "EDITOR", "editor@example.com")
    support = _invite(client, manager, "SUPPORT", "support@example.com")
    owner = sign_in(client, "03960202")

    _create(client, editor, slug="by-editor")
    assert client.post("/api/admin/activities", headers=support, json=_body()).status_code == 403
    assert client.post("/api/admin/activities", headers=owner, json=_body()).status_code == 403
    assert client.post("/api/admin/activities", json=_body()).status_code == 401
    assert client.get("/api/admin/activities", headers=owner).status_code == 403


def test_the_carousel_arrives_shown_after_the_slogan_on_a_saved_layout(
    client: TestClient, admin: User
) -> None:
    assert "activities" in SECTIONS
    saved = [{"id": name, "visible": True} for name in ("cover", "hero", "slogan", "search")]
    # A layout saved before the section existed: it arrives in place, shown.
    layout = _normalise([HomeSection(**section) for section in saved])
    ids = [section.id for section in layout]
    assert ids[:5] == ["cover", "hero", "slogan", "activities", "search"]
    assert next(s for s in layout if s.id == "activities").visible is True

    # Hidden by an administrator, it stays hidden.
    hidden = _normalise(
        [*(HomeSection(**s) for s in saved), HomeSection(id="activities", visible=False)]
    )
    assert next(s for s in hidden if s.id == "activities").visible is False


# --- The carousel (the owners' ticket, 31 Oct 2026) ------------------------


def _slides(client: TestClient) -> list[str | None]:
    return [slide["title"] for slide in client.get("/api/carousel").json()]


def test_a_new_photograph_puts_the_activity_first_in_the_carousel(
    client: TestClient, admin: User
) -> None:
    headers = admin_headers(client)
    first = _create(client, headers, slug="first", title="First one")
    second = _create(client, headers, slug="second", title="Second one")
    assert _slides(client) == ["Second one", "First one"]
    assert first["in_carousel"] and second["in_carousel"]
    slide = client.get("/api/carousel").json()[0]
    assert slide["href"] == "/activities/second" and slide["external"] is False


def test_taking_a_slide_out_keeps_the_activity_listed(client: TestClient, admin: User) -> None:
    headers = admin_headers(client)
    activity = _create(client, headers, slug="kept", title="Kept one")
    removed = client.put(
        f"/api/admin/activities/{activity['id']}", headers=headers, json={"in_carousel": False}
    )
    assert removed.json()["in_carousel"] is False
    assert _slides(client) == []
    assert [a["slug"] for a in client.get("/api/activities").json()] == ["kept"]
    # A later edit does not put it back on its own.
    client.put(f"/api/admin/activities/{activity['id']}", headers=headers, json={"location": "x"})
    assert _slides(client) == []


def test_archiving_takes_it_out_of_the_carousel(client: TestClient, admin: User) -> None:
    headers = admin_headers(client)
    activity = _create(client, headers, slug="gone", title="Gone")
    client.put(
        f"/api/admin/activities/{activity['id']}", headers=headers, json={"is_archived": True}
    )
    assert _slides(client) == []
    assert client.get("/api/admin/carousel", headers=headers).json()["slides"] == []


def test_finished_activities_leave_unless_the_setting_is_off(
    client: TestClient, admin: User
) -> None:
    headers = admin_headers(client)
    now = datetime.now(UTC)
    _create(
        client,
        headers,
        slug="done",
        title="Done",
        starts_at=(now - timedelta(days=3)).isoformat(),
        ends_at=(now - timedelta(days=2)).isoformat(),
    )
    assert _slides(client) == []
    managed = client.get("/api/admin/carousel", headers=headers).json()
    assert managed["autoremove_expired"] is True
    assert managed["slides"][0]["hidden_reason"] == "ENDED"
    client.put("/api/admin/carousel/settings", headers=headers, json={"autoremove_expired": False})
    assert _slides(client) == ["Done"]


def test_custom_slides_are_added_reordered_and_removed(client: TestClient, admin: User) -> None:
    headers = admin_headers(client)
    _create(client, headers, slug="a", title="Activity A")
    added = client.post(
        "/api/admin/carousel/custom",
        headers=headers,
        files={"file": ("b.jpg", _jpeg(), "image/jpeg")},
        data={"title": "Partner", "link_url": "https://partner.example"},
    )
    assert added.status_code == 200, added.text
    assert _slides(client) == ["Partner", "Activity A"]
    custom = client.get("/api/carousel").json()[0]
    assert custom["href"] == "https://partner.example" and custom["external"] is True

    ids = [slide["id"] for slide in added.json()["slides"]]
    client.put("/api/admin/carousel/order", headers=headers, json={"slide_ids": ids[::-1]})
    assert _slides(client) == ["Activity A", "Partner"]

    client.delete(f"/api/admin/carousel/{ids[0]}", headers=headers)
    assert _slides(client) == ["Activity A"]

    refused = client.post(
        "/api/admin/carousel/custom",
        headers=headers,
        files={"file": ("b.jpg", _jpeg(), "image/jpeg")},
        data={"link_url": "javascript:alert(1)"},
    )
    assert refused.status_code == 422


def test_registration_link_must_be_http(client: TestClient, admin: User) -> None:
    headers = admin_headers(client)
    bad = client.post(
        "/api/admin/activities", headers=headers, json=_body(register_url="javascript:x")
    )
    assert bad.status_code == 422
    good = _create(
        client,
        headers,
        slug="reg",
        register_url="https://forms.example/x",
        register_label="  ",
        kind="WORKSHOP",
    )
    public = client.get("/api/activities/reg").json()
    assert public["register_url"] == "https://forms.example/x"
    assert public["register_label"] is None and public["kind"] == "WORKSHOP"
    assert public["show_calendar"] is True and good["kind"] == "WORKSHOP"


# --- Signing up on the site (the owners' ticket, 4 Nov 2026) -----------------


def _sign_up(client: TestClient, slug: str, phone: str = "70 111 444"):
    return client.post(
        f"/api/activities/{slug}/register",
        json={"full_name": ar("order.customer"), "phone_number": phone},
    )


def test_people_sign_up_on_the_site_by_default_and_only_staff_see_who(
    client: TestClient, admin: User
) -> None:
    headers = admin_headers(client)
    activity = _create(client, headers, slug="on-site")
    assert activity["registration_mode"] == "ON_SITE"

    signed = _sign_up(client, "on-site")
    assert signed.status_code == 201, signed.text

    public = client.get("/api/activities/on-site").text
    # The whole number, not a fragment of it: "111" alone also turned up by
    # chance in the random name of the activity's photo file.
    assert "70111444" not in public and ar("order.customer") not in public

    listed = client.get(
        f"/api/admin/activities/{activity['id']}/registrations", headers=headers
    ).json()
    assert [row["full_name"] for row in listed] == [ar("order.customer")]
    assert listed[0]["phone_number"].endswith("70111444")
    assert client.get("/api/admin/activities", headers=headers).json()[0]["registration_count"] == 1
    assert client.get(f"/api/admin/activities/{activity['id']}/registrations").status_code == 401


def test_the_sign_up_asks_for_a_background_and_staff_see_the_answer(
    client: TestClient, admin: User
) -> None:
    """The owners' ticket, 15 Nov 2026: student, graduate, job seeker..."""
    headers = admin_headers(client)
    activity = _create(client, headers, slug="background")
    url = "/api/activities/background/register"
    person = {"full_name": ar("order.customer"), "phone_number": "70 111 555"}

    assert client.post(url, json={**person, "background": "astronaut"}).status_code == 422
    assert client.post(url, json={**person, "background": "job_seeker"}).status_code == 201
    # Optional for the API, so a page loaded before the release still signs up.
    assert client.post(url, json={**person, "phone_number": "70 111 666"}).status_code == 201

    listed = client.get(
        f"/api/admin/activities/{activity['id']}/registrations", headers=headers
    ).json()
    assert sorted(str(row["background"]) for row in listed) == ["None", "job_seeker"]


def test_an_activity_can_ask_for_residence_instead_of_background(
    client: TestClient, admin: User
) -> None:
    """Ticket 6f0b9420, 22 Nov 2026: no background question, main residence only."""
    headers = admin_headers(client)
    activity = _create(client, headers, slug="residence")
    put = client.put(
        f"/api/admin/activities/{activity['id']}",
        headers=headers,
        json={"ask_background": False, "ask_residence": True},
    )
    assert put.status_code == 200, put.text
    public = client.get("/api/activities/residence").json()
    assert public["ask_background"] is False and public["ask_residence"] is True

    url = "/api/activities/residence/register"
    person = {"full_name": ar("order.customer"), "phone_number": "70 111 777"}
    assert client.post(url, json={**person, "residence": "  "}).status_code == 422
    signed = client.post(url, json={**person, "residence": " Tyre ", "background": "student"})
    assert signed.status_code == 201, signed.text

    listed = client.get(
        f"/api/admin/activities/{activity['id']}/registrations", headers=headers
    ).json()
    assert [(row["residence"], row["background"]) for row in listed] == [("Tyre", None)]


def test_an_activity_can_ask_for_the_job_or_profession(client: TestClient, admin: User) -> None:
    """The owners' request, 8 Dec 2026: consultations and training sessions."""
    headers = admin_headers(client)
    activity = _create(client, headers, slug="occupation")
    put = client.put(
        f"/api/admin/activities/{activity['id']}",
        headers=headers,
        json={"ask_occupation": True},
    )
    assert put.status_code == 200, put.text
    assert client.get("/api/activities/occupation").json()["ask_occupation"] is True

    url = "/api/activities/occupation/register"
    person = {"full_name": ar("order.customer"), "phone_number": "70 111 888"}
    assert client.post(url, json={**person, "occupation": " "}).status_code == 422
    signed = client.post(url, json={**person, "occupation": " Nurse "})
    assert signed.status_code == 201, signed.text

    listed = client.get(
        f"/api/admin/activities/{activity['id']}/registrations", headers=headers
    ).json()
    assert [row["occupation"] for row in listed] == ["Nurse"]


def test_an_activity_can_ask_about_the_community_group(client: TestClient, admin: User) -> None:
    """Ticket 5e2b13a3, 9 Dec 2026: yes or no, and the answer is required."""
    headers = admin_headers(client)
    activity = _create(client, headers, slug="community")
    put = client.put(
        f"/api/admin/activities/{activity['id']}", headers=headers, json={"ask_community": True}
    )
    assert put.status_code == 200, put.text
    assert client.get("/api/activities/community").json()["ask_community"] is True

    url = "/api/activities/community/register"
    person = {"full_name": ar("order.customer"), "phone_number": "70 111 999"}
    assert client.post(url, json=person).status_code == 422
    signed = client.post(url, json={**person, "in_community": False})
    assert signed.status_code == 201, signed.text

    listed = client.get(
        f"/api/admin/activities/{activity['id']}/registrations", headers=headers
    ).json()
    assert [row["in_community"] for row in listed] == [False]


def test_an_external_link_or_no_sign_up_closes_the_form(client: TestClient, admin: User) -> None:
    headers = admin_headers(client)
    _create(
        client,
        headers,
        slug="external",
        registration_mode="EXTERNAL",
        register_url="https://forms.example/x",
    )
    _create(client, headers, slug="none", registration_mode="NONE")
    assert _sign_up(client, "external").status_code == 422
    assert _sign_up(client, "none").status_code == 422

    # External needs its link, on create and on edit.
    refused = client.post(
        "/api/admin/activities", headers=headers, json=_body(registration_mode="EXTERNAL")
    )
    assert refused.status_code == 422
    on_site = _create(client, headers, slug="switch")
    switched = client.put(
        f"/api/admin/activities/{on_site['id']}",
        headers=headers,
        json={"registration_mode": "EXTERNAL"},
    )
    assert switched.status_code == 422


def test_no_sign_up_once_it_has_ended_or_while_hidden(client: TestClient, admin: User) -> None:
    headers = admin_headers(client)
    past = datetime.now(UTC) - timedelta(days=2)
    _create(client, headers, slug="ended", starts_at=past.isoformat())
    _create(client, headers, slug="no-photo", image=False)

    assert _sign_up(client, "ended").status_code == 422
    assert _sign_up(client, "no-photo").status_code == 404


def _wide_jpeg() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (1600, 900), (40, 90, 60)).save(buffer, format="JPEG")
    return buffer.getvalue()


def test_a_card_image_is_used_for_cards_and_link_previews(client: TestClient, admin: User) -> None:
    """A tall poster stays whole on the activity's page; the cards and the
    link preview use the 16:9 crop (the owners' request, 6 Nov 2026)."""
    headers = admin_headers(client)
    activity = _create(client, headers, slug="poster")
    assert activity["card_image_url"] is None
    # Without a crop, a card draws the photograph.
    assert activity["card_thumb_url"] == activity["image_thumb_url"]

    uploaded = client.post(
        f"/api/admin/activities/{activity['id']}/card-image",
        headers=headers,
        files={"file": ("card.jpg", _wide_jpeg(), "image/jpeg")},
    )
    assert uploaded.status_code == 200, uploaded.text
    card = uploaded.json()
    assert card["card_image_url"] and card["card_image_url"] != card["image_url"]
    assert card["image_url"] == activity["image_url"]  # the poster is untouched
    assert card["card_thumb_url"] and card["card_thumb_url"] != card["image_thumb_url"]

    public = client.get("/api/activities/poster").json()
    assert public["card_image_url"] == card["card_image_url"]
    # The carousel frame is 16:9 as well, so its slide uses the crop.
    slides = client.get("/api/carousel").json()
    slides = slides.get("items", slides) if isinstance(slides, dict) else slides
    assert any(s["image_url"] == card["card_image_url"] for s in slides), slides

    removed = client.delete(f"/api/admin/activities/{activity['id']}/card-image", headers=headers)
    assert removed.status_code == 200
    assert removed.json()["card_image_url"] is None
    assert removed.json()["card_thumb_url"] == activity["image_thumb_url"]


def test_only_content_staff_set_a_card_image(client: TestClient, admin: User) -> None:
    headers = admin_headers(client)
    activity = _create(client, headers, slug="staff-only")
    viewer = _invite(client, headers, "VIEWER", "viewer-card@example.com")
    refused = client.post(
        f"/api/admin/activities/{activity['id']}/card-image",
        headers=viewer,
        files={"file": ("card.jpg", _wide_jpeg(), "image/jpeg")},
    )
    assert refused.status_code == 403
    assert (
        client.delete(
            f"/api/admin/activities/{activity['id']}/card-image", headers=viewer
        ).status_code
        == 403
    )


def test_the_form_closes_at_its_limit_and_staff_can_force_it_either_way(
    client: TestClient, admin: User
) -> None:
    """The owners' ticket, 16 Nov 2026."""
    headers = admin_headers(client)
    activity = _create(client, headers, slug="limited", registration_limit=1)
    edit = f"/api/admin/activities/{activity['id']}"
    assert client.get("/api/activities/limited").json()["registration_open"] is True

    assert _sign_up(client, "limited", "70 111 001").status_code == 201
    # Full: the page says so and the form refuses, without publishing the count.
    public = client.get("/api/activities/limited").json()
    assert public["registration_open"] is False and "registration_count" not in public
    assert _sign_up(client, "limited", "70 111 003").status_code == 422

    # Forced open: past the limit.
    client.put(edit, headers=headers, json={"registration_override": "OPEN"})
    assert _sign_up(client, "limited", "70 111 003").status_code == 201

    # Forced closed: whatever the count, even with the limit cleared.
    client.put(
        edit,
        headers=headers,
        json={"registration_override": "CLOSED", "registration_limit": None},
    )
    assert client.get("/api/activities/limited").json()["registration_open"] is False
    assert _sign_up(client, "limited", "70 111 004").status_code == 422

    # Back to the limit deciding: none now, so open.
    back = client.put(edit, headers=headers, json={"registration_override": None}).json()
    assert back["registration_override"] is None and back["registration_limit"] is None
    assert back["registration_count"] == 2
    assert _sign_up(client, "limited", "70 111 004").status_code == 201


def test_the_short_link_and_the_id_open_the_same_activity(client: TestClient, admin: User) -> None:
    """An Arabic slug is mangled when pasted into a chat (15 Dec 2026): the
    first eight characters of the id, or the whole id, open it too."""
    headers = admin_headers(client)
    activity = _create(client, headers, slug="short-link")
    short = activity["id"][:8]

    for key in (short, short.upper(), activity["id"]):
        found = client.get(f"/api/activities/{key}")
        assert found.status_code == 200, key
        assert found.json()["slug"] == "short-link"

    signed = _sign_up(client, short)
    assert signed.status_code == 201, signed.text
    assert client.get("/api/activities/0000000z").status_code == 404

    # An archived activity is no more reachable by its code than by its slug.
    put = client.put(
        f"/api/admin/activities/{activity['id']}", headers=headers, json={"is_archived": True}
    )
    assert put.status_code == 200
    assert client.get(f"/api/activities/{short}").status_code == 404


def test_a_check_that_failed_in_the_browser_lets_the_sign_up_through(
    client: TestClient, admin: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The owners' decision (15 Dec 2026): when Cloudflare's check cannot be
    completed on the phone, the sign-up rests on the rate limits alone."""
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "turnstile_secret_key", "secret")
    headers = admin_headers(client)
    _create(client, headers, slug="captcha-fallback")

    refused = _sign_up(client, "captcha-fallback")
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "captcha_required"

    signed = client.post(
        "/api/activities/captcha-fallback/register",
        json={
            "full_name": ar("order.customer"),
            "phone_number": "70 111 445",
            "captcha_error": "300030",
        },
    )
    assert signed.status_code == 201, signed.text


def test_staff_can_turn_the_robot_check_off_for_one_activity(
    client: TestClient, admin: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On by default; unticked, the form takes a sign-up with no check at all
    (staff choose per activity, 15 Dec 2026)."""
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "turnstile_secret_key", "secret")
    headers = admin_headers(client)
    checked = _create(client, headers, slug="checked")
    unchecked = _create(client, headers, slug="unchecked", require_captcha=False)
    assert checked["require_captcha"] is True
    assert unchecked["require_captcha"] is False
    assert client.get("/api/activities/unchecked").json()["require_captcha"] is False

    assert _sign_up(client, "checked").status_code == 422
    signed = _sign_up(client, "unchecked")
    assert signed.status_code == 201, signed.text

    # Ticked again, the check is back; a null leaves it as it was.
    client.put(
        f"/api/admin/activities/{unchecked['id']}", headers=headers, json={"require_captcha": None}
    )
    assert client.get("/api/activities/unchecked").json()["require_captcha"] is False
    client.put(
        f"/api/admin/activities/{unchecked['id']}", headers=headers, json={"require_captcha": True}
    )
    assert _sign_up(client, "unchecked", phone="70 111 446").status_code == 422


def test_the_same_number_twice_is_one_sign_up(client: TestClient, admin: User) -> None:
    """Pressing again, or coming back, does not add a second row (15 Dec 2026)."""
    headers = admin_headers(client)
    activity = _create(client, headers, slug="once")
    first = _sign_up(client, "once", phone="70 111 447")
    again = _sign_up(client, "once", phone="+961 70 111 447")
    assert first.status_code == again.status_code == 201
    assert again.json() == first.json()
    listed = client.get(
        f"/api/admin/activities/{activity['id']}/registrations", headers=headers
    ).json()
    assert len(listed) == 1


def test_the_audience_is_totals_with_no_name_or_number(client: TestClient, admin: User) -> None:
    """For the connector (15 Dec 2026): who signed up, counted, never listed."""
    headers = admin_headers(client)
    activity = _create(
        client, headers, slug="audience", ask_residence=True, ask_community=True
    )
    for phone, town, joined in (
        ("70 111 450", "Tyre", True),
        ("70 111 451", "Tyre ", False),
        ("70 111 452", "Nabatieh", False),
    ):
        signed = client.post(
            "/api/activities/audience/register",
            json={
                "full_name": ar("order.customer"),
                "phone_number": phone,
                "background": "other",
                "residence": town,
                "in_community": joined,
            },
        )
        assert signed.status_code == 201, signed.text

    found = client.get(f"/api/admin/activities/{activity['id']}/audience", headers=headers)
    assert found.status_code == 200, found.text
    audience = found.json()
    assert audience["people"] == 3 and audience["repeat_sign_ups"] == 0
    assert audience["by_residence"] == {"Tyre": 2, "Nabatieh": 1}
    assert audience["in_community"] == {"yes": 1, "no": 2, "unanswered": 0}
    assert sum(audience["by_hour_beirut"].values()) == 3
    assert "70111450" not in found.text and ar("order.customer") not in found.text
    assert client.get(f"/api/admin/activities/{activity['id']}/audience").status_code == 401


def test_the_meeting_and_group_links_reach_only_people_who_sign_up(
    client: TestClient, admin: User
) -> None:
    """Sign-ups were not all added to the group, so never got the session link
    (15 Dec 2026): the answer to the sign-up carries it, the public page never."""
    headers = admin_headers(client)
    meet = "https://meet.google.com/abc-defg-hij"
    group = "https://chat.whatsapp.com/ExampleInvite"
    form = "https://forms.gle/ExampleFeedback"
    activity = _create(
        client, headers, slug="links", meeting_url=meet, group_url=group, feedback_url=form
    )
    assert activity["meeting_url"] == meet and activity["group_url"] == group

    public = client.get("/api/activities/links").text
    listed = client.get("/api/activities").text
    assert meet not in public and group not in public and form not in public
    assert meet not in listed and group not in listed

    signed = _sign_up(client, "links")
    assert signed.status_code == 201, signed.text
    assert signed.json()["meeting_url"] == meet
    assert signed.json()["group_url"] == group
    assert signed.json()["feedback_url"] == form
    # The same number again gets the same links, not a second seat.
    again = _sign_up(client, "links")
    assert again.json()["meeting_url"] == meet

    refused = client.post(
        "/api/admin/activities", headers=headers, json=_body(slug="bad", meeting_url="meet.google.com/x")
    )
    assert refused.status_code == 422
