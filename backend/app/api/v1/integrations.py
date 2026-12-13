"""A shop's own Shopify store, through the shared Shopify Connector.

Every route answers 404 while ``CONNECTOR_URL`` and its companions are
unset, which is also how the admin page knows not to offer it.

Only administrators connect a shop's store, on the shop's behalf (the owners'
decision, 4 Nov 2026): a shop owner never sees Shopify in their dashboard.
The admin routes ask the connector; the connector's webhooks arrive at
``/integrations/connector/webhooks``, authenticated by its signature (not by
our session), checked before anything is read.
"""

from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Iterator
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, select

from app.core.config import Settings
from app.core.dependencies import AdminUser, AppSettings, DbSession
from app.core.errors import AppError, NotFoundError
from app.core.i18n import translate
from app.models.business import Business, BusinessItem
from app.models.enums import BusinessStatus
from app.models.integration import IntegrationOutbox, ItemLink, StoreLink
from app.schemas.common import MessageResponse
from app.schemas.integration import (
    ShopifyAppIn,
    ShopifyAppOut,
    ShopifyAppSetupOut,
    ShopifyControlsIn,
    ShopifyInstallIn,
    ShopifyInstallOut,
    ShopifySetupIn,
    ShopifySetupOut,
    ShopifyShopOut,
    ShopifyStatusOut,
    SubdomainIn,
    SyncQueuedOut,
)
from app.services import outbox
from app.services.connector import (
    ConnectorUnavailable,
    StoreConnectionService,
    handle_event,
    verify_signature,
)

logger = logging.getLogger(__name__)

admin_router = APIRouter(prefix="/admin", tags=["admin-shopify"])
public_router = APIRouter(tags=["integrations"])

HTTP_TIMEOUT = 20.0


def get_http_client() -> Iterator[httpx.Client]:
    """One outbound client per request; replaced in tests."""
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        yield client


HttpClient = Annotated[httpx.Client, Depends(get_http_client)]


def require_connector(settings: AppSettings) -> Settings:
    if not settings.connector_enabled:
        raise NotFoundError("shopify.unavailable")
    return settings


ConnectorSettings = Annotated[Settings, Depends(require_connector)]


def _unavailable() -> AppError:
    return AppError("shopify.unavailable", code="connector_unavailable", status_code=503)


def _status(
    db: DbSession, business: Business, tenant: dict[str, Any], store: dict[str, Any] | None
) -> ShopifyStatusOut:
    raw_setup = tenant.get("app_setup")
    base = ShopifyStatusOut(
        app_setup=ShopifyAppSetupOut(**raw_setup) if isinstance(raw_setup, dict) else None,
        connected=False,
        signup_url=tenant.get("signup_url"),
        subdomains_available=bool(tenant.get("subdomains_available")),
        subdomain_base=tenant.get("subdomain_base") or "",
    )
    if store is None:
        return base
    link = business.store_link
    synced = db.scalar(
        select(func.count())
        .select_from(ItemLink)
        .join(BusinessItem, BusinessItem.id == ItemLink.item_id)
        .where(BusinessItem.business_id == business.id, ItemLink.state == "SYNCED")
    )
    pending = db.scalar(
        select(func.count())
        .select_from(IntegrationOutbox)
        .where(IntegrationOutbox.business_id == business.id, IntegrationOutbox.done_at.is_(None))
    )
    return base.model_copy(
        update={
            "connected": store.get("status") == "CONNECTED",
            "shop_domain": store.get("shop_domain"),
            "status": store.get("status"),
            "storefront_url": store.get("storefront_url"),
            "currency": store.get("currency"),
            "subdomain": store.get("subdomain"),
            "subdomain_hostname": store.get("subdomain_hostname"),
            "subdomain_live": bool(store.get("subdomain_live")),
            "connected_at": store.get("connected_at"),
            "last_sync_at": store.get("last_sync_at"),
            "last_error": store.get("last_error"),
            "synced_products": synced or 0,
            # Ours still to send, plus the connector's still to push.
            "pending_pushes": (pending or 0) + int(store.get("jobs_pending") or 0),
            "setup": ShopifySetupOut.from_report(store.get("setup")),
            "sync_paused": bool(link and link.sync_paused),
            "hidden": bool(link and link.hidden),
        }
    )


def _business(db: DbSession, business_id: uuid.UUID) -> Business:
    business = db.get(Business, business_id)
    if business is None:
        raise NotFoundError("business.not_found")
    return business


@admin_router.get("/shopify/shops", response_model=list[ShopifyShopOut])
def shopify_shops(
    db: DbSession, admin: AdminUser, settings: ConnectorSettings
) -> list[ShopifyShopOut]:
    """Approved shops for the admin page's picker, with what the mirror knows.

    Read from our own tables only, so the list costs no call to the connector.
    """
    rows = db.execute(
        select(Business, StoreLink)
        .outerjoin(StoreLink, StoreLink.business_id == Business.id)
        .where(Business.status == BusinessStatus.APPROVED)
        .order_by(Business.name)
    ).all()
    return [
        ShopifyShopOut(
            id=business.id,
            name=business.name,
            slug=business.slug,
            owner_id=business.owner_id,
            status=link.status if link else None,
            shop_domain=link.shop_domain if link else None,
            sync_paused=bool(link and link.sync_paused),
            hidden=bool(link and link.hidden),
        )
        for business, link in rows
    ]


@admin_router.get("/businesses/{business_id}/shopify", response_model=ShopifyStatusOut)
def shopify_status(
    business_id: uuid.UUID,
    admin: AdminUser,
    db: DbSession,
    settings: ConnectorSettings,
    http: HttpClient,
) -> ShopifyStatusOut:
    business = _business(db, business_id)
    try:
        tenant, store = StoreConnectionService(db, settings, http).status(business)
    except ConnectorUnavailable as exc:
        raise _unavailable() from exc
    return _status(db, business, tenant, store)


@admin_router.post(
    "/businesses/{business_id}/shopify/install", response_model=ShopifyInstallOut
)
def shopify_install(
    payload: ShopifyInstallIn,
    business_id: uuid.UUID,
    admin: AdminUser,
    db: DbSession,
    settings: ConnectorSettings,
    http: HttpClient,
) -> ShopifyInstallOut:
    """The URL the browser goes to next; the connector sends it back to the admin page."""
    business = _business(db, business_id)
    try:
        url = StoreConnectionService(db, settings, http).start(business, payload.shop)
    except ConnectorUnavailable as exc:
        raise _unavailable() from exc
    return ShopifyInstallOut(authorize_url=url)


@admin_router.put("/businesses/{business_id}/shopify/app", response_model=ShopifyAppOut)
def shopify_app(
    payload: ShopifyAppIn,
    business_id: uuid.UUID,
    admin: AdminUser,
    db: DbSession,
    settings: ConnectorSettings,
    http: HttpClient,
) -> ShopifyAppOut:
    """Register the store's own Shopify app on the connector, before it is installed.

    Replaces the operator page for this step: the client id and secret pasted
    from Shopify's Dev Dashboard go to the connector, which keeps the secret
    encrypted; nothing of it is stored or logged here.
    """
    business = _business(db, business_id)
    try:
        app = StoreConnectionService(db, settings, http).register_app(
            business, payload.shop, payload.name, payload.client_id, payload.secret
        )
    except ConnectorUnavailable as exc:
        raise _unavailable() from exc
    return ShopifyAppOut(
        shop=str(app.get("shop", "")), name=str(app.get("name", "")),
        client_id=str(app.get("client_id", "")),
    )


@admin_router.post("/businesses/{business_id}/shopify/sync", response_model=SyncQueuedOut)
def shopify_sync(
    business_id: uuid.UUID,
    admin: AdminUser,
    db: DbSession,
    settings: ConnectorSettings,
    http: HttpClient,
) -> SyncQueuedOut:
    business = _business(db, business_id)
    return SyncQueuedOut(queued=StoreConnectionService(db, settings, http).sync_now(business))


@admin_router.post(
    "/businesses/{business_id}/shopify/profile", response_model=MessageResponse
)
def shopify_profile(
    business_id: uuid.UUID,
    admin: AdminUser,
    db: DbSession,
    settings: ConnectorSettings,
    http: HttpClient,
) -> MessageResponse:
    """Send the shop's logo and social links into its store's theme."""
    business = _business(db, business_id)
    try:
        StoreConnectionService(db, settings, http).push_profile(business)
    except ConnectorUnavailable as exc:
        raise _unavailable() from exc
    return MessageResponse(message=translate("shopify.profile_queued"))


@admin_router.post("/businesses/{business_id}/shopify/setup", response_model=MessageResponse)
def shopify_setup(
    business_id: uuid.UUID,
    payload: ShopifySetupIn,
    admin: AdminUser,
    db: DbSession,
    settings: ConnectorSettings,
    http: HttpClient,
) -> MessageResponse:
    """Put Lebanon in an active USD market in the shop's store, with this delivery rate."""
    business = _business(db, business_id)
    try:
        StoreConnectionService(db, settings, http).setup(business, payload)
    except ConnectorUnavailable as exc:
        raise _unavailable() from exc
    return MessageResponse(message=translate("shopify.setup_queued"))


@admin_router.put(
    "/businesses/{business_id}/shopify/controls", response_model=ShopifyShopOut
)
def shopify_controls(
    payload: ShopifyControlsIn,
    business_id: uuid.UUID,
    admin: AdminUser,
    db: DbSession,
    settings: ConnectorSettings,
) -> ShopifyShopOut:
    """Pause the sync, or take Shopify off the site, without unlinking the store.

    Kept on our side only: the store, its token and its products in Shopify
    are untouched, so turning a switch back is instant. Resuming the sync
    sends every product, since changes made while paused were not queued.
    """
    business = _business(db, business_id)
    link = business.store_link
    if link is None:
        raise NotFoundError("shopify.not_connected")
    resumed = payload.sync_paused is False and link.sync_paused
    if payload.sync_paused is not None:
        link.sync_paused = payload.sync_paused
    if payload.hidden is not None:
        link.hidden = payload.hidden
    db.flush()
    if resumed and link.is_live:
        outbox.enqueue_full_sync(db, business)
    db.commit()
    logger.info(
        "Shopify switches changed",
        extra={"business_id": str(business.id), "sync_paused": link.sync_paused,
               "hidden": link.hidden, "admin_id": str(admin.id)},
    )
    return ShopifyShopOut(
        id=business.id, name=business.name, slug=business.slug, owner_id=business.owner_id,
        status=link.status, shop_domain=link.shop_domain,
        sync_paused=link.sync_paused, hidden=link.hidden,
    )


@admin_router.delete("/businesses/{business_id}/shopify", response_model=MessageResponse)
def shopify_disconnect(
    business_id: uuid.UUID,
    admin: AdminUser,
    db: DbSession,
    settings: ConnectorSettings,
    http: HttpClient,
) -> MessageResponse:
    business = _business(db, business_id)
    try:
        StoreConnectionService(db, settings, http).disconnect(business)
    except ConnectorUnavailable as exc:
        raise _unavailable() from exc
    return MessageResponse(message=translate("shopify.disconnected"))


@admin_router.post(
    "/businesses/{business_id}/shopify/subdomain", response_model=ShopifyStatusOut
)
def shopify_subdomain(
    payload: SubdomainIn,
    business_id: uuid.UUID,
    admin: AdminUser,
    db: DbSession,
    settings: ConnectorSettings,
    http: HttpClient,
) -> ShopifyStatusOut:
    business = _business(db, business_id)
    service = StoreConnectionService(db, settings, http)
    try:
        service.subdomain(business, payload.subdomain)
        tenant, store = service.status(business)
    except ConnectorUnavailable as exc:
        raise _unavailable() from exc
    return _status(db, business, tenant, store)


@public_router.post("/integrations/connector/webhooks", include_in_schema=False)
async def connector_webhook(
    request: Request, db: DbSession, settings: ConnectorSettings
) -> Response:
    body = await request.body()
    assert settings.connector_webhook_secret
    if not verify_signature(
        settings.connector_webhook_secret, body, request.headers.get("X-Connector-Signature")
    ):
        return Response(status_code=status.HTTP_401_UNAUTHORIZED)
    try:
        envelope = json.loads(body)
        event, data = str(envelope["event"]), dict(envelope["data"])
    except (ValueError, KeyError, TypeError):
        return Response(status_code=status.HTTP_400_BAD_REQUEST)
    # Synchronous database work; keep it off the event loop.
    await run_in_threadpool(handle_event, db, event, data)
    return Response(status_code=status.HTTP_200_OK)
