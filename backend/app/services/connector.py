"""Janoubona as a client of the shared Shopify Connector.

The connector (its own repository and service) holds the Shopify app, every
store's token and the Cloudflare zone; Janoubona only:

- asks it for an authorize URL when an owner presses Connect,
- tells it what each product is (through the outbox, so a rolled-back edit
  sends nothing and a crash after commit loses nothing),
- mirrors what it reports back through signed webhooks: the store's status
  and address in ``StoreLink``, each product's buy link in ``ItemLink``.

Our ids are the connector's refs: a business id is a ``store_ref``, an item
id a ``product_ref``. The connector never learns anything else about them.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
import uuid
from datetime import UTC, date, datetime
from typing import Any
from urllib.parse import quote

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, ConflictError, NotFoundError, ValidationError
from app.core.i18n import DEFAULT_LOCALE, translate
from app.models.business import Business, BusinessItem
from app.models.enums import BusinessStatus, SocialPlatform
from app.models.integration import IntegrationOutbox, ItemLink, StoreLink
from app.schemas.integration import ShopifySetupIn
from app.services import outbox

logger = logging.getLogger(__name__)

SIGNATURE_TOLERANCE_SECONDS = 300

#: The connector's error codes, mapped to the messages our owners read.
_ERRORS: dict[str, tuple[type[AppError], str, str]] = {
    "bad_shop": (ValidationError, "shopify.bad_shop", "shopify_bad_shop"),
    "bad_subdomain": (ValidationError, "shopify.bad_subdomain", "bad_subdomain"),
    "reserved_subdomain": (ValidationError, "shopify.reserved_subdomain", "reserved_subdomain"),
    "subdomain_taken": (ConflictError, "shopify.subdomain_taken", "subdomain_taken"),
    "subdomain_failed": (ConflictError, "shopify.subdomain_failed", "subdomain_failed"),
    "subdomains_off": (NotFoundError, "shopify.subdomains_off", "subdomains_off"),
    "store_not_found": (NotFoundError, "shopify.not_connected", "not_connected"),
    "not_connected": (NotFoundError, "shopify.not_connected", "not_connected"),
    "reconnect_required": (ConflictError, "shopify.reconnect_required", "reconnect_required"),
    "shop_taken": (ConflictError, "shopify.shop_taken", "shop_taken"),
    "default_app": (ValidationError, "shopify.default_app", "default_app"),
    "bad_app": (ValidationError, "shopify.bad_app", "bad_app"),
    "app_exists": (ConflictError, "shopify.app_exists", "app_exists"),
    "no_store_app": (ValidationError, "shopify.no_store_app", "no_store_app"),
}


class ConnectorUnavailable(Exception):
    """The connector could not be reached or answered unexpectedly."""


class ConnectorClient:
    def __init__(self, settings: Settings, http: httpx.Client) -> None:
        assert settings.connector_url and settings.connector_api_key
        self._base = settings.connector_url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {settings.connector_api_key}"}
        self._http = http

    def _call(self, method: str, path: str, json: Any = None) -> dict[str, Any]:
        try:
            response = self._http.request(
                method, self._base + path, headers=self._headers, json=json
            )
        except httpx.HTTPError as exc:
            raise ConnectorUnavailable(type(exc).__name__) from exc
        if response.status_code == 204:
            return {}
        try:
            body: dict[str, Any] = response.json()
        except ValueError as exc:
            raise ConnectorUnavailable(f"connector answered {response.status_code}") from exc
        if response.status_code >= 400:
            code = (body.get("error") or {}).get("code", "")
            if code in _ERRORS:
                error_class, message_key, our_code = _ERRORS[code]
                raise error_class(message_key, code=our_code)
            raise ConnectorUnavailable(f"connector answered {response.status_code} {code}")
        return body

    def tenant(self) -> dict[str, Any]:
        return self._call("GET", "/v1/tenant")

    def connect(self, store_ref: str, shop: str, return_url: str, page_url: str) -> str:
        body = self._call(
            "POST",
            f"/v1/stores/{store_ref}/connect",
            {"shop": shop, "return_url": return_url, "page_url": page_url},
        )
        return str(body["authorize_url"])

    def put_store_app(
        self, store_ref: str, shop: str, name: str, client_id: str, secret: str
    ) -> dict[str, Any]:
        return self._call(
            "PUT",
            f"/v1/stores/{store_ref}/app",
            {"shop": shop, "name": name, "client_id": client_id, "secret": secret},
        )

    def put_setup(self, store_ref: str, setup: dict[str, Any]) -> None:
        self._call("PUT", f"/v1/stores/{store_ref}/setup", setup)

    def put_page(self, store_ref: str, page_url: str) -> None:
        self._call("PUT", f"/v1/stores/{store_ref}/page", {"page_url": page_url})

    def store(self, store_ref: str) -> dict[str, Any] | None:
        try:
            return self._call("GET", f"/v1/stores/{store_ref}")
        except NotFoundError:
            return None

    def disconnect(self, store_ref: str) -> None:
        try:
            self._call("DELETE", f"/v1/stores/{store_ref}")
        except NotFoundError:
            return

    def subdomain(self, store_ref: str, subdomain: str) -> dict[str, Any]:
        return self._call("POST", f"/v1/stores/{store_ref}/subdomain", {"subdomain": subdomain})

    def put_profile(self, store_ref: str, profile: dict[str, Any]) -> None:
        self._call("PUT", f"/v1/stores/{store_ref}/profile", profile)

    def put_product(
        self, store_ref: str, product_ref: str, product: dict[str, Any]
    ) -> dict[str, Any]:
        return self._call("PUT", f"/v1/stores/{store_ref}/products/{product_ref}", product)

    def delete_product(self, store_ref: str, product_ref: str) -> None:
        try:
            self._call("DELETE", f"/v1/stores/{store_ref}/products/{product_ref}")
        except NotFoundError:
            return


# --- What a product is, for the connector ---------------------------------------


#: Our platforms the connector can place in a theme. WhatsApp and a website
#: have no slot in Dawn-family themes, so they are not sent.
PROFILE_PLATFORMS = {
    SocialPlatform.INSTAGRAM: "instagram",
    SocialPlatform.FACEBOOK: "facebook",
    SocialPlatform.TIKTOK: "tiktok",
    SocialPlatform.YOUTUBE: "youtube",
}


def store_profile(business: Business, settings: Settings) -> dict[str, Any]:
    """The shop as its Shopify store's theme shows it: name, logo, social links."""
    return {
        "name": business.name,
        "logo_url": _absolute(business.logo_url, settings) if business.logo_url else None,
        "social": {
            PROFILE_PLATFORMS[link.platform]: link.url
            for link in business.social_links
            if link.platform in PROFILE_PLATFORMS and link.url.startswith("https://")
        },
    }


def _absolute(url: str, settings: Settings) -> str:
    if url.startswith(("http://", "https://")):
        return url
    return settings.public_base_url.rstrip("/") + "/" + url.lstrip("/")


# The store faces the site's own visitors, so its product text is in the
# site's language whoever happened to save the product.
STORE_LOCALE = DEFAULT_LOCALE


def _store_date(value: date) -> str:
    return translate(
        "shopify.date", STORE_LOCALE, day=value.day,
        month=translate(f"shopify.month.{value.month}", STORE_LOCALE), year=value.year,
    )


def product_details(item: BusinessItem) -> dict[str, Any] | None:
    """The product page's own facts, under the same labels, for the store."""
    facts: list[tuple[str, str | None]] = [
        ("good_type", item.good_type),
        ("brand", item.brand_name),
        ("net_weight", item.net_weight),
        ("manufactured_at", _store_date(item.manufactured_at) if item.manufactured_at else None),
        ("expiry_date", _store_date(item.expiry_date) if item.expiry_date else None),
        ("ingredients", item.ingredients),
    ]
    rows = [
        {"label": translate(f"shopify.details.{key}", STORE_LOCALE), "value": value.strip()}
        for key, value in facts
        if value and value.strip()
    ]
    if not rows:
        return None
    return {"heading": translate("shopify.details.heading", STORE_LOCALE), "rows": rows}


def product_payload(item: BusinessItem, settings: Settings) -> dict[str, Any]:
    images = [item.image_url] if item.image_url else []
    images += [image.url for image in item.images]
    urls = [_absolute(u, settings) for u in dict.fromkeys(images)]
    return {
        "title": item.title,
        "description": item.description,
        "price": str(item.price) if item.price is not None else None,
        "currency": item.currency.value,
        # Shopify downloads images itself, so only public https addresses.
        "images": [u for u in urls if u.startswith("https://")],
        "available": item.is_available and item.business.status is BusinessStatus.APPROVED,
        "vendor": item.brand_name,
        "product_type": (item.good_type or "").strip() or None,
        "tags": [item.good_type.strip()] if item.good_type and item.good_type.strip() else [],
        "details": product_details(item),
    }


def _record_item(db: Session, item_id: uuid.UUID, data: dict[str, Any]) -> None:
    link = db.scalars(select(ItemLink).where(ItemLink.item_id == item_id)).first()
    if link is None:
        link = ItemLink(item_id=item_id, state=str(data.get("state") or "QUEUED"))
        db.add(link)
    link.state = str(data.get("state") or link.state)
    link.handle = data.get("handle")
    link.active = bool(data.get("active"))
    link.buy_url = data.get("buy_url")
    link.error = data.get("error")
    if link.state == "SYNCED":
        link.synced_at = datetime.now(UTC)


def make_handlers(settings: Settings, http: httpx.Client) -> dict[str, outbox.Handler]:
    """The outbox handlers, bound to one HTTP client for the worker's life."""
    client = ConnectorClient(settings, http)

    def upsert(db: Session, entry: IntegrationOutbox) -> None:
        item = db.get(BusinessItem, uuid.UUID(entry.payload["item_id"]))
        if item is None or item.business_id != entry.business_id:
            return
        link = item.business.store_link
        if link is None or not link.is_live:
            return
        reply = client.put_product(
            str(item.business_id), str(item.id), product_payload(item, settings)
        )
        _record_item(db, item.id, reply)
        logger.info(
            "Product sent to the connector",
            extra={"business_id": str(item.business_id), "item_id": str(item.id)},
        )

    def delete(db: Session, entry: IntegrationOutbox) -> None:
        client.delete_product(str(entry.business_id), str(entry.payload["item_id"]))
        logger.info("Product removal sent", extra={"business_id": str(entry.business_id)})

    return {outbox.ITEM_UPSERT: upsert, outbox.ITEM_DELETE: delete}


# --- What an administrator does for a shop ---------------------------------------


def admin_page_url(settings: Settings, business_id: uuid.UUID) -> str:
    """Where Shopify's approval screen returns: the admin page, on that shop."""
    return settings.public_base_url.rstrip("/") + f"/admin/shopify?business={business_id}"


def shop_page_url(settings: Settings, business: Business) -> str:
    """The shop's public page, which the app page in Shopify links to."""
    return settings.public_base_url.rstrip("/") + f"/business/{quote(business.slug)}"


class StoreConnectionService:
    def __init__(self, db: Session, settings: Settings, http: httpx.Client) -> None:
        self._db = db
        self._settings = settings
        self._client = ConnectorClient(settings, http)

    def start(self, business: Business, shop: str) -> str:
        if business.status is not BusinessStatus.APPROVED:
            raise ValidationError("shopify.not_approved", code="shopify_not_approved")
        return self._client.connect(
            str(business.id),
            shop,
            admin_page_url(self._settings, business.id),
            shop_page_url(self._settings, business),
        )

    def register_app(
        self, business: Business, shop: str, name: str, client_id: str, secret: str
    ) -> dict[str, Any]:
        """The store's own Shopify app, registered on the connector before install.

        The secret goes straight through: this application never stores it.
        """
        if business.status is not BusinessStatus.APPROVED:
            raise ValidationError("shopify.not_approved", code="shopify_not_approved")
        return self._client.put_store_app(str(business.id), shop, name, client_id, secret)

    def status(self, business: Business) -> tuple[dict[str, Any], dict[str, Any] | None]:
        return self._client.tenant(), self._client.store(str(business.id))

    def disconnect(self, business: Business) -> None:
        self._client.disconnect(str(business.id))
        link = business.store_link
        if link is not None:
            self._db.delete(link)
        self._forget_item_links(business)
        self._db.commit()

    def subdomain(self, business: Business, subdomain: str) -> dict[str, Any]:
        reply = self._client.subdomain(str(business.id), subdomain)
        _record_store(self._db, business, reply)
        self._db.commit()
        return reply

    def push_profile(self, business: Business) -> None:
        """Send the shop's logo and social links for its store's live theme."""
        link = business.store_link
        if link is None or not link.is_live:
            raise NotFoundError("shopify.not_connected")
        self._client.put_profile(str(business.id), store_profile(business, self._settings))

    def setup(self, business: Business, rate: ShopifySetupIn) -> None:
        """Ask the connector to give Lebanon an active USD market and this delivery rate."""
        link = business.store_link
        if link is None or not link.is_live:
            raise NotFoundError("shopify.not_connected")
        self._client.put_setup(str(business.id), {
            "country": "LB",
            "currency": "USD",
            "rate": {
                "name": rate.rate_name,
                "price": str(rate.price),
                "description": rate.description or None,
            },
        })

    def sync_now(self, business: Business) -> int:
        link = business.store_link
        if link is None or not link.is_live:
            raise NotFoundError("shopify.not_connected")
        if link.sync_paused:
            raise AppError("shopify.sync_paused", code="sync_paused", status_code=409)
        count = outbox.enqueue_full_sync(self._db, business)
        self._db.commit()
        # Also refresh the shop's page linked from the app in Shopify: stores
        # connected before it was sent get it here. Never worth failing a sync.
        try:
            self._client.put_page(str(business.id), shop_page_url(self._settings, business))
        except (AppError, ConnectorUnavailable):
            logger.warning("Shop page not sent", extra={"business_id": str(business.id)})
        return count

    def _forget_item_links(self, business: Business) -> None:
        for link in self._db.scalars(
            select(ItemLink).join(BusinessItem).where(BusinessItem.business_id == business.id)
        ):
            self._db.delete(link)


# --- Webhooks from the connector ---------------------------------------------------


def verify_signature(secret: str, body: bytes, header: str | None) -> bool:
    """``t=<unix>,v1=<hex HMAC-SHA256(secret, "{t}." + body)>``, at most 5 minutes old."""
    if not header:
        return False
    try:
        parts = dict(p.split("=", 1) for p in header.split(","))
        timestamp = int(parts["t"])
    except (ValueError, KeyError):
        return False
    if abs(time.time() - timestamp) > SIGNATURE_TOLERANCE_SECONDS:
        return False
    expected = hmac.new(
        secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, parts.get("v1", ""))


def _record_store(db: Session, business: Business, data: dict[str, Any]) -> StoreLink:
    link = business.store_link
    if link is None:
        link = StoreLink(business_id=business.id, status=str(data.get("status") or "PENDING"))
        db.add(link)
        business.store_link = link
    link.status = str(data.get("status") or link.status)
    link.shop_domain = data.get("shop_domain")
    link.storefront_url = data.get("storefront_url")
    link.subdomain = data.get("subdomain")
    link.subdomain_hostname = data.get("subdomain_hostname")
    link.currency = data.get("currency")
    link.last_error = data.get("last_error")
    return link


def _uuid(value: Any) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None


def handle_event(db: Session, event: str, data: dict[str, Any]) -> None:
    business_id = _uuid(data.get("store_ref"))
    business = db.get(Business, business_id) if business_id else None
    if business is None:
        return
    if event in ("store.connected", "store.updated"):
        was_live = business.store_link is not None and business.store_link.is_live
        link = _record_store(db, business, data)
        if event == "store.connected":
            link.connected_at = datetime.now(UTC)
        db.flush()
        if link.is_live and not was_live and not link.sync_paused:
            # Newly connected: send every product.
            outbox.enqueue_full_sync(db, business)
    elif event == "store.disconnected":
        if business.store_link is not None:
            db.delete(business.store_link)
        for item_link in db.scalars(
            select(ItemLink).join(BusinessItem).where(BusinessItem.business_id == business.id)
        ):
            db.delete(item_link)
    elif event in ("product.synced", "product.failed"):
        item_id = _uuid(data.get("product_ref"))
        item = db.get(BusinessItem, item_id) if item_id else None
        if item is not None and item.business_id == business.id:
            _record_item(db, item.id, data)
    db.commit()


# --- When a listing or an account is deleted ----------------------------------------


def remember_stores(businesses: list[Business]) -> list[str]:
    return [str(b.id) for b in businesses if b.store_link is not None]


def forget_stores(store_refs: list[str], settings: Settings) -> None:
    """After the commit: tell the connector, which revokes and removes the DNS record."""
    if not store_refs or not settings.connector_enabled:
        return
    with httpx.Client(timeout=20) as http:
        client = ConnectorClient(settings, http)
        for ref in store_refs:
            try:
                client.disconnect(ref)
            except Exception:
                logger.warning("Telling the connector a listing was deleted failed", exc_info=True)
