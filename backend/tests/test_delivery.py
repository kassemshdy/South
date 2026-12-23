"""A shop's delivery terms (the owners' request, 22 Dec 2026): set by the
owner or by staff, shown publicly on the shop and on each of its products."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.taxonomy import Category, Location
from app.models.user import User
from tests.conftest import admin_headers, sign_in
from tests.test_goods_origin import _approved_business

TERMS = {
    "delivery_available": True,
    "delivery_fee": "3.00",
    "delivery_currency": "USD",
    "delivery_free_over": "50.00",
    "delivery_areas": "  Nabatieh, Tyre  ",
    "delivery_time": "1-3",
    "pickup_available": True,
}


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


def test_the_owner_sets_delivery_and_visitors_see_it_on_the_shop_and_its_products(
    client: TestClient, db: Session, category: Category, location: Location
) -> None:
    business_id = _shop(client, db, category, location)
    headers = sign_in(client, "03990001")
    saved = client.put(f"/api/businesses/{business_id}", headers=headers, json=TERMS)
    assert saved.status_code == 200, saved.text

    manage = client.get(f"/api/businesses/{business_id}/manage", headers=headers).json()
    slug = manage["slug"]
    shop = client.get(f"/api/businesses/{slug}").json()
    assert shop["delivery_fee"] == "3.00" and shop["delivery_currency"] == "USD"
    assert shop["delivery_free_over"] == "50.00"
    assert shop["delivery_areas"] == "Nabatieh, Tyre"
    assert shop["pickup_available"] is True

    item_slug = shop["items"][0]["slug"]
    product = client.get(f"/api/items/{item_slug}").json()
    assert product["business"]["delivery_fee"] == "3.00"
    assert product["business"]["delivery_time"] == "1-3"

    # A fee alone keeps the currency already saved.
    again = client.put(
        f"/api/businesses/{business_id}", headers=headers, json={"delivery_fee": "4.00"}
    )
    assert again.status_code == 200, again.text


def test_an_amount_needs_a_currency(
    client: TestClient, db: Session, category: Category, location: Location
) -> None:
    business_id = _shop(client, db, category, location)
    headers = sign_in(client, "03990001")
    refused = client.put(
        f"/api/businesses/{business_id}", headers=headers, json={"delivery_fee": "2.00"}
    )
    assert refused.status_code == 422
    cleared = client.put(
        f"/api/businesses/{business_id}",
        headers=headers,
        json={"delivery_fee": "2.00", "delivery_currency": None},
    )
    assert cleared.status_code == 422


def test_staff_set_delivery_for_a_shop(
    client: TestClient, db: Session, admin: User, category: Category, location: Location
) -> None:
    business_id = _shop(client, db, category, location)
    staff = admin_headers(client)
    saved = client.post(
        f"/api/admin/businesses/{business_id}/delivery",
        headers=staff,
        json={"delivery_available": False, "pickup_available": True},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["delivery_available"] is False
    assert saved.json()["pickup_available"] is True
    assert client.post(f"/api/admin/businesses/{business_id}/delivery", json={}).status_code == 401
