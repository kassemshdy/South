"""Router composition. Route order matters: static segments before path params."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    activities,
    analytics,
    articles,
    auth,
    business_documents,
    businesses,
    feedback,
    home,
    images,
    integrations,
    items,
    jobs,
    menu,
    open_service_requests,
    orders,
    page_covers,
    pages,
    partner_api,
    partners,
    phone_auth,
    reels,
    registration,
    search,
    service_requests,
    site_settings,
    south_map,
    store_validation,
    stories,
    talent,
    talent_images,
    taxonomy,
    team,
    testimonials,
    workshops,
)
from app.api.v1.admin import applications as admin_applications
from app.api.v1.admin import articles as admin_articles
from app.api.v1.admin import businesses as admin_businesses
from app.api.v1.admin import export as admin_export
from app.api.v1.admin import feedback as admin_feedback
from app.api.v1.admin import gdrive as admin_gdrive
from app.api.v1.admin import growth_programme as admin_growth_programme
from app.api.v1.admin import items as admin_items
from app.api.v1.admin import staff as admin_staff
from app.api.v1.admin import stats as admin_stats
from app.api.v1.admin import talent as admin_talent
from app.api.v1.admin import taxonomy as admin_taxonomy
from app.api.v1.admin import users as admin_users

api_router = APIRouter(prefix="/api")

api_router.include_router(auth.router)
api_router.include_router(taxonomy.router)

# Admin routes are registered before the owner/public business routes so that
# "/api/admin/businesses/..." is never captured by "/api/businesses/{slug}".
api_router.include_router(admin_applications.router)
api_router.include_router(admin_articles.router)
api_router.include_router(admin_businesses.router)
api_router.include_router(admin_gdrive.admin_router)
api_router.include_router(admin_gdrive.public_router)
api_router.include_router(admin_growth_programme.router)
api_router.include_router(admin_export.router)
api_router.include_router(admin_feedback.router)
api_router.include_router(admin_items.router)
api_router.include_router(admin_talent.router)
api_router.include_router(admin_taxonomy.router)
api_router.include_router(admin_staff.router)
api_router.include_router(admin_stats.router)
api_router.include_router(admin_users.router)
api_router.include_router(orders.admin_router)
api_router.include_router(page_covers.admin_router)
api_router.include_router(team.admin_router)
api_router.include_router(reels.admin_router)
api_router.include_router(stories.admin_router)
api_router.include_router(pages.admin_router)
api_router.include_router(site_settings.admin_router)
api_router.include_router(home.admin_router)
api_router.include_router(menu.admin_router)
api_router.include_router(jobs.admin_router)
api_router.include_router(testimonials.admin_router)
api_router.include_router(partner_api.admin_router)

api_router.include_router(feedback.router)
api_router.include_router(stories.owner_router)
api_router.include_router(analytics.owner_router)
# Owner testimonial routes before the public business routes, so
# "/api/businesses/{business_id}/testimonials" is never captured by
# "/api/businesses/{slug}".
api_router.include_router(testimonials.owner_router)
api_router.include_router(orders.owner_router)
api_router.include_router(integrations.admin_router)
api_router.include_router(integrations.public_router)
api_router.include_router(businesses.owner_router)
api_router.include_router(store_validation.owner_router)
api_router.include_router(store_validation.admin_router)
api_router.include_router(business_documents.router)
api_router.include_router(images.router)
api_router.include_router(items.router)
# Likewise "/api/my/talent/..." before "/api/talent/{slug}".
api_router.include_router(service_requests.owner_router)
api_router.include_router(talent.owner_router)
api_router.include_router(talent_images.router)
api_router.include_router(testimonials.public_router)
api_router.include_router(orders.public_router)
api_router.include_router(businesses.public_router)
api_router.include_router(articles.router)
api_router.include_router(registration.router)
api_router.include_router(phone_auth.router)
api_router.include_router(phone_auth.admin_router)
api_router.include_router(search.router)
api_router.include_router(south_map.router)
api_router.include_router(open_service_requests.public_router)
api_router.include_router(open_service_requests.admin_router)
api_router.include_router(partners.public_router)
api_router.include_router(partner_api.router)
api_router.include_router(partners.admin_router)
api_router.include_router(workshops.public_router)
api_router.include_router(workshops.admin_router)
api_router.include_router(activities.public_router)
api_router.include_router(activities.admin_router)
api_router.include_router(activities.carousel_admin_router)
api_router.include_router(items.public_router)
api_router.include_router(service_requests.public_router)
api_router.include_router(talent.public_router)
api_router.include_router(page_covers.public_router)
api_router.include_router(team.public_router)
api_router.include_router(reels.public_router)
api_router.include_router(pages.public_router)
api_router.include_router(site_settings.public_router)
api_router.include_router(home.public_router)
api_router.include_router(menu.public_router)
api_router.include_router(jobs.public_router)

__all__ = ["api_router"]
