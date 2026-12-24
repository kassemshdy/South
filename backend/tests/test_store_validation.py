"""The store readiness protocol (the owners' request, 24 Dec 2026).

Pinned: the owner may ask only once every required line they can act on
passes; only staff validate, and only when every required line passes,
their quality checks included; another owner cannot read it; and nothing of
it reaches a visitor.
"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business import Business, BusinessItem, BusinessSocialLink
from app.models.enums import SocialPlatform
from app.models.taxonomy import Category, Location
from app.models.user import User
from tests.conftest import admin_headers, make_owner, sign_in
from tests.test_goods_origin import _approved_business


def _shop(client: TestClient, db: Session, category: Category, location: Location) -> str:
    return _approved_business(
        client,
        db,
        phone="03990001",
        name_key="business.manakish",
        item_key="item.zaatar_local",
        category=category,
        location=location,
        origin=None,
    )


def _make_ready(db: Session, business_id: str) -> None:
    """Everything the listing itself can show, so only the declarations and
    the staff checks are left."""
    business = db.get(Business, uuid.UUID(business_id))
    assert business is not None
    business.logo_url = "/media/logos/x.webp"
    business.description = "x" * 120
    business.whatsapp = "+96103990001"
    business.delivery_available = True
    business.latitude = 33.27  # type: ignore[assignment]
    business.longitude = 35.2  # type: ignore[assignment]
    for index in range(5):
        db.add(
            BusinessItem(
                business_id=business.id,
                title=f"Item {index}",
                slug=f"ready-item-{index}",
                image_url="/media/items/x.webp",
                price=5,
                is_available=True,
            )
        )
    for existing in business.items:
        existing.price = 5  # type: ignore[assignment]
    db.add(
        BusinessSocialLink(
            business_id=business.id,
            platform=SocialPlatform.INSTAGRAM,
            url="https://instagram.com/example",
        )
    )
    db.commit()


def _items(payload: dict) -> dict[str, bool]:
    return {item["key"]: item["passed"] for item in payload["items"]}


def test_the_owner_asks_and_staff_validate(
    client: TestClient, db: Session, category: Category, location: Location, admin: User
) -> None:
    business_id = _shop(client, db, category, location)
    owner = sign_in(client, "03990001")
    path = f"/api/businesses/{business_id}/validation"

    first = client.get(path, headers=owner).json()
    assert first["status"] == "NOT_REQUESTED" and first["can_request"] is False
    assert client.post(f"{path}/request", headers=owner).status_code == 422

    _make_ready(db, business_id)
    declared = client.put(
        path,
        headers=owner,
        json={"declared": {"whatsapp_business": True, "has_guarantee": True}, "posts_per_week": 4},
    )
    assert declared.status_code == 200, declared.text
    body = declared.json()
    assert _items(body)["posting"] is True and body["can_request"] is True
    groups = {item["group"] for item in body["items"]}
    assert groups == {"page", "offer", "proof", "customers", "content", "whatsapp", "results"}

    asked = client.post(f"{path}/request", headers=owner)
    assert asked.status_code == 200 and asked.json()["status"] == "REQUESTED"

    staff = admin_headers(client)
    queue = client.get("/api/admin/validations", headers=staff).json()
    assert [row["business_id"] for row in queue] == [business_id]

    admin_path = f"/api/admin/businesses/{business_id}/validation"
    # The quality checks are still unjudged.
    assert client.post(f"{admin_path}/validate", headers=staff).status_code == 409
    checked = client.put(
        admin_path, headers=staff, json={"judged": {"logo_quality": True, "photo_quality": True}}
    )
    assert checked.status_code == 200 and checked.json()["can_validate"] is True
    done = client.post(f"{admin_path}/validate", headers=staff)
    assert done.status_code == 200 and done.json()["status"] == "VALIDATED"
    assert client.get(path, headers=owner).json()["status"] == "VALIDATED"


def test_staff_return_it_with_notes_the_owner_reads(
    client: TestClient, db: Session, category: Category, location: Location, admin: User
) -> None:
    business_id = _shop(client, db, category, location)
    owner = sign_in(client, "03990001")
    returned = client.post(
        f"/api/admin/businesses/{business_id}/validation/return",
        headers=admin_headers(client),
        json={"notes": "Better product photos, please."},
    )
    assert returned.status_code == 200, returned.text
    mine = client.get(f"/api/businesses/{business_id}/validation", headers=owner).json()
    assert mine["status"] == "RETURNED" and mine["staff_notes"] == "Better product photos, please."


def test_only_the_owner_and_staff_reach_it_and_visitors_see_nothing(
    client: TestClient, db: Session, category: Category, location: Location
) -> None:
    business_id = _shop(client, db, category, location)
    path = f"/api/businesses/{business_id}/validation"
    assert client.get(path).status_code == 401
    make_owner("03990009")
    stranger = sign_in(client, "03990009")
    assert client.get(path, headers=stranger).status_code == 404
    assert (
        client.put(path, headers=stranger, json={"declared": {"runs_ads": True}}).status_code == 404
    )

    owner = sign_in(client, "03990001")
    client.put(path, headers=owner, json={"declared": {"runs_ads": True}})
    # An owner cannot judge their own quality or validate themselves.
    admin_path = f"/api/admin/businesses/{business_id}/validation"
    assert (
        client.put(admin_path, headers=owner, json={"judged": {"logo_quality": True}}).status_code
        == 403
    )
    assert client.post(f"{admin_path}/validate", headers=owner).status_code == 403

    slug = db.execute(
        select(Business.slug).where(Business.id == uuid.UUID(business_id))
    ).scalar_one()
    public = client.get(f"/api/businesses/{slug}").text
    for field in ("runs_ads", "whatsapp_business", "has_guarantee", "staff_notes", "logo_quality"):
        assert field not in public
