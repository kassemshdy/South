"""Which staff role may do what in the admin area.

Every administrator account carries a ``StaffRole``. Rather than a check in
each of the admin routes, ``require_admin`` looks the route up here by its
method and path template, so the whole policy is one table to read and one
test (``tests/test_permissions.py``) to keep honest:

- every staff role may **read** the admin area (any GET), except the
  documents, export and staff list behind ``RESTRICTED_READS``;
- every **write** must be listed in ``WRITES``; one that is not is the
  manager's alone, so a new admin route is closed until someone decides who
  may use it, rather than open to every member of staff.

The owners' decisions (26 Oct 2026): reviewers moderate, support handles
tickets, orders and owners' passwords, content editors run the editorial
pages, viewers only look; staff, exports, permanent deletes and the site's
settings are the manager's.
"""

from __future__ import annotations

from app.models.enums import StaffRole

M = StaffRole.MANAGER
R = StaffRole.REVIEWER
S = StaffRole.SUPPORT
E = StaffRole.EDITOR
A = StaffRole.ACTIVITIES
RS = StaffRole.REELS

#: Reads closed to some staff: ID scans, CVs and a business's official
#: papers (reviewers and the manager), the export and the staff list (the
#: manager).
RESTRICTED_READS: dict[str, frozenset[StaffRole]] = {
    path: frozenset({M, R})
    for path in (
        "/api/admin/users/{user_id}/verification-document",
        "/api/admin/users/{user_id}/verification-document/download",
        "/api/admin/users/{user_id}/verification-document-back",
        "/api/admin/users/{user_id}/verification-document-back/download",
        "/api/admin/users/{user_id}/cv-document",
        "/api/admin/users/{user_id}/cv-document/download",
        "/api/admin/businesses/{business_id}/documents/{document_id}/download",
        "/api/admin/job-openings/{job_id}/id-document",
        "/api/admin/job-openings/{job_id}/applications/{application_id}/cv",
    )
} | {
    # A spreadsheet of every account's identity and every customer's phone.
    "/api/admin/export/{dataset}.csv": frozenset({M}),
    # Every identity paper on the site in one file.
    "/api/admin/export/id-documents.zip": frozenset({M}),
    "/api/admin/staff": frozenset({M}),
    # Employers' names and numbers: the roles that act on the requests.
    "/api/admin/employer-requests": frozenset({M, R, S}),
    # Whoever may issue an owner's password may see whether theirs is current.
    "/api/admin/users/{user_id}/credentials": frozenset({M, R, S}),
}

_MODERATE = frozenset({M, R})
_SUPPORT = frozenset({M, S})
_CREDENTIALS = frozenset({M, R, S})
_CONTENT = frozenset({M, E})
# Reviewers add and rename categories while reviewing shops (the owners'
# request, 12 Nov 2026); deleting and merging stay with the roles above.
_CATEGORIES = frozenset({M, E, R})
# The two single-area roles (the owners' ticket, 5 Nov 2026): each reads the
# whole admin area like every role, and writes only its own area.
_ACTIVITIES = frozenset({M, E, A})
_REELS = frozenset({M, E, RS})
_STORIES = frozenset({M, R, RS})

WRITES: dict[tuple[str, str], frozenset[StaffRole]] = {
    # Moderation
    **{
        ("POST", f"/api/admin/businesses/{{business_id}}/{action}"): _MODERATE
        for action in (
            "approve",
            "reject",
            "suspend",
            "reactivate",
            "send-to-review",
            "goods-origin",
            "images",
            "category",
            "place",
            "delivery",
        )
    },
    ("DELETE", "/api/admin/businesses/{business_id}/items/{item_id}"): _MODERATE,
    # The other direction of the talent conversion, for the same roles.
    ("POST", "/api/admin/businesses/{business_id}/convert-to-talent"): _MODERATE,
    # The products page: editing a product or its photo (11 Nov 2026).
    ("PUT", "/api/admin/businesses/{business_id}/items/{item_id}"): _MODERATE,
    ("POST", "/api/admin/businesses/{business_id}/items/{item_id}/image"): _MODERATE,
    ("POST", "/api/admin/businesses/drafts/send-to-review"): _MODERATE,
    # Moving map locations to their suggestions: whoever may fix a place.
    ("POST", "/api/admin/stats/stray-pins/apply"): _MODERATE,
    ("POST", "/api/admin/businesses/{business_id}/items/move"): _MODERATE,
    # Following up shops with nothing on sale: the roles that talk to owners.
    ("PUT", "/api/admin/businesses/{business_id}/outreach"): _CREDENTIALS,
    # The growth programme (the owners' decision, 18 Nov 2026): the shops
    # staff take through contact, content, listing, Shopify and ads.
    ("POST", "/api/admin/growth-programme"): _MODERATE,
    ("PUT", "/api/admin/growth-programme/{business_id}"): _MODERATE,
    ("DELETE", "/api/admin/growth-programme/{business_id}"): _MODERATE,
    ("POST", "/api/admin/businesses/{business_id}/sms"): _CREDENTIALS,
    # Runs paid Apify scrapers: the manager's, like the other settings.
    ("POST", "/api/admin/businesses/followers/refresh"): frozenset({M}),
    **{
        ("POST", f"/api/admin/talent/{{profile_id}}/{action}"): _MODERATE
        for action in (
            "approve",
            "reject",
            "suspend",
            "reactivate",
            "images",
            "skill",
            "place",
            "cv-visibility",
            "convert-to-business",
        )
    },
    # Owners' photo stories are reviewed like the listings they belong to.
    ("POST", "/api/admin/stories/{story_id}/approve"): _STORIES,
    ("POST", "/api/admin/stories/{story_id}/reject"): _STORIES,
    ("DELETE", "/api/admin/stories/{story_id}"): _STORIES,
    ("POST", "/api/admin/testimonials/{testimonial_id}/approve"): _MODERATE,
    ("POST", "/api/admin/testimonials/{testimonial_id}/reject"): _MODERATE,
    ("DELETE", "/api/admin/testimonials/{testimonial_id}"): _MODERATE,
    # Seeing an owner's account as they do, read-only: the roles that may
    # already read their documents, so it opens nothing new to anyone.
    ("POST", "/api/admin/users/{user_id}/view-as"): _MODERATE,
    # Owners' passwords: whoever approves, and whoever answers "I forgot".
    ("POST", "/api/admin/users/{user_id}/credentials"): _CREDENTIALS,
    # Support
    ("POST", "/api/admin/feedback/tickets"): _SUPPORT,
    ("PUT", "/api/admin/feedback/tickets/{ticket_id}"): _SUPPORT,
    ("DELETE", "/api/admin/feedback/tickets/{ticket_id}"): _SUPPORT,
    ("POST", "/api/admin/feedback/tickets/{ticket_id}/attachments"): _SUPPORT,
    ("DELETE", "/api/admin/feedback/tickets/{ticket_id}/attachments/{attachment_id}"): _SUPPORT,
    ("POST", "/api/admin/feedback/tickets/{ticket_id}/comments"): _SUPPORT,
    ("POST", "/api/admin/feedback/tickets/{ticket_id}/move"): _SUPPORT,
    ("POST", "/api/admin/discarded-applications/{application_id}/dismiss"): _SUPPORT,
    # Marking an employer's request contacted or hired.
    ("POST", "/api/admin/employer-requests/{request_id}/status"): _CREDENTIALS,
    # Adds it to the account: deciding it is that person is a review call.
    ("POST", "/api/admin/discarded-applications/{application_id}/attach"): _MODERATE,
    ("DELETE", "/api/admin/partners/{request_id}"): _SUPPORT,
    ("POST", "/api/admin/partners/{request_id}/solve"): _SUPPORT,
    ("POST", "/api/admin/partners/{request_id}/reopen"): _SUPPORT,
    ("DELETE", "/api/admin/service-requests/{request_id}"): _SUPPORT,
    ("POST", "/api/admin/service-requests/{request_id}/solve"): _SUPPORT,
    ("POST", "/api/admin/service-requests/{request_id}/reopen"): _SUPPORT,
    # Content
    ("POST", "/api/admin/articles"): _CONTENT,
    ("PUT", "/api/admin/articles/{article_id}"): _CONTENT,
    ("DELETE", "/api/admin/articles/{article_id}"): _CONTENT,
    ("POST", "/api/admin/articles/{article_id}/image"): _CONTENT,
    ("DELETE", "/api/admin/articles/{article_id}/image"): _CONTENT,
    ("POST", "/api/admin/articles/{article_id}/publish"): _CONTENT,
    ("POST", "/api/admin/articles/{article_id}/unpublish"): _CONTENT,
    ("POST", "/api/admin/page-covers/{page_key}"): _CONTENT,
    ("DELETE", "/api/admin/page-covers/{page_key}"): _CONTENT,
    # The home page's section order: the editorial pages' people.
    ("PUT", "/api/admin/home/layout"): _CONTENT,
    # The site menu's items, order and names (29 Oct 2026).
    ("PUT", "/api/admin/menu"): _CONTENT,
    # Job openings (29 Oct 2026): written like the editorial pages; an
    # application -- a stranger's CV -- is deleted by those who may read it.
    ("POST", "/api/admin/job-openings"): _CONTENT,
    ("PUT", "/api/admin/job-openings/{job_id}"): _CONTENT,
    ("DELETE", "/api/admin/job-openings/{job_id}"): _CONTENT,
    ("POST", "/api/admin/job-openings/{job_id}/publish"): _CONTENT,
    ("POST", "/api/admin/job-openings/{job_id}/unpublish"): _CONTENT,
    ("POST", "/api/admin/job-openings/{job_id}/image"): _CONTENT,
    ("DELETE", "/api/admin/job-openings/{job_id}/image"): _CONTENT,
    ("PUT", "/api/admin/pages/{key}"): _CONTENT,
    ("PUT", "/api/admin/team/{slot}"): _CONTENT,
    ("POST", "/api/admin/team/{slot}/photo"): _CONTENT,
    ("DELETE", "/api/admin/team/{slot}/photo"): _CONTENT,
    # Workshops: written like articles, by the editorial pages' people.
    ("POST", "/api/admin/workshops"): _CONTENT,
    ("POST", "/api/admin/workshops/examples"): _CONTENT,
    ("PUT", "/api/admin/workshops/{workshop_id}"): _CONTENT,
    ("DELETE", "/api/admin/workshops/{workshop_id}"): _CONTENT,
    ("POST", "/api/admin/workshops/{workshop_id}/publish"): _CONTENT,
    ("POST", "/api/admin/workshops/{workshop_id}/unpublish"): _CONTENT,
    ("POST", "/api/admin/workshops/{workshop_id}/image"): _CONTENT,
    ("DELETE", "/api/admin/workshops/{workshop_id}/image"): _CONTENT,
    # The home page's activity announcements (30 Oct 2026): the same people.
    ("POST", "/api/admin/activities"): _ACTIVITIES,
    ("PUT", "/api/admin/activities/{activity_id}"): _ACTIVITIES,
    ("DELETE", "/api/admin/activities/{activity_id}"): _ACTIVITIES,
    ("POST", "/api/admin/activities/{activity_id}/image"): _ACTIVITIES,
    ("POST", "/api/admin/activities/{activity_id}/card-image"): _ACTIVITIES,
    ("DELETE", "/api/admin/activities/{activity_id}/card-image"): _ACTIVITIES,
    # The announcements carousel (the owners' ticket, 31 Oct 2026).
    ("PUT", "/api/admin/carousel/order"): _ACTIVITIES,
    ("POST", "/api/admin/carousel/activities"): _ACTIVITIES,
    ("POST", "/api/admin/carousel/custom"): _ACTIVITIES,
    ("PUT", "/api/admin/carousel/settings"): _ACTIVITIES,
    ("PUT", "/api/admin/carousel/{slide_id}"): _ACTIVITIES,
    ("DELETE", "/api/admin/carousel/{slide_id}"): _ACTIVITIES,
    # The home page's Instagram reels.
    ("POST", "/api/admin/reels"): _REELS,
    ("PUT", "/api/admin/reels/order"): _REELS,
    ("PUT", "/api/admin/reels/{reel_id}"): _REELS,
    ("DELETE", "/api/admin/reels/{reel_id}"): _REELS,
    ("POST", "/api/admin/reels/{reel_id}/cover"): _REELS,
    ("DELETE", "/api/admin/reels/{reel_id}/cover"): _REELS,
    ("POST", "/api/admin/categories"): _CATEGORIES,
    ("PUT", "/api/admin/categories/{category_id}"): _CATEGORIES,
    ("DELETE", "/api/admin/categories/{category_id}"): _CONTENT,
    **{
        (method, path): _CONTENT
        for kind, key in (
            ("locations", "location_id"),
            ("talent-skills", "skill_id"),
        )
        for method, path in (
            ("POST", f"/api/admin/{kind}"),
            ("PUT", f"/api/admin/{kind}/{{{key}}}"),
            ("DELETE", f"/api/admin/{kind}/{{{key}}}"),
        )
    },
    # The manager's alone, listed so the decision is visible rather than a
    # fall-through: permanent deletes, site settings, staff.
    # The Google Drive copy of every file, ID scans included: the manager's.
    ("POST", "/api/admin/gdrive/connect"): frozenset({M}),
    ("POST", "/api/admin/gdrive/disconnect"): frozenset({M}),
    ("POST", "/api/admin/gdrive/run"): frozenset({M}),
    # Merging a category moves every shop in it at once.
    ("POST", "/api/admin/categories/{category_id}/merge"): frozenset({M}),
    # A shop or a services profile, but never the account: reviewers clear
    # out the one an owner should not have (the owners' ask, 15 Nov 2026).
    ("DELETE", "/api/admin/businesses/{business_id}"): _MODERATE,
    ("DELETE", "/api/admin/talent/{profile_id}"): _MODERATE,
    ("DELETE", "/api/admin/users/{user_id}"): frozenset({M}),
    ("PUT", "/api/admin/site-settings"): frozenset({M}),
    ("PUT", "/api/admin/site-settings/credentials-message"): frozenset({M}),
    ("PUT", "/api/admin/site-settings/rejection-message"): frozenset({M}),
    # The store readiness protocol (24 Dec 2026): judged by those who
    # approve listings.
    ("PUT", "/api/admin/businesses/{business_id}/validation"): _MODERATE,
    ("POST", "/api/admin/businesses/{business_id}/validation/validate"): _MODERATE,
    ("POST", "/api/admin/businesses/{business_id}/validation/return"): _MODERATE,
    ("PUT", "/api/admin/site-settings/job-links"): _CONTENT,
    ("PUT", "/api/admin/site-settings/sms-signup"): frozenset({M}),
    # The growth page's sales goal and offer: the owners' strategy.
    ("PUT", "/api/admin/growth-plan"): frozenset({M}),
    # Keys to the partner feed (Yalla Pay, AdsTalk): who reads the directory
    # by machine is the owners' strategy, like the growth plan.
    # Connecting a shop's own Shopify store on its behalf (4 Nov 2026).
    ("POST", "/api/admin/businesses/{business_id}/shopify/install"): frozenset({M}),
    ("POST", "/api/admin/businesses/{business_id}/shopify/sync"): frozenset({M}),
    ("POST", "/api/admin/businesses/{business_id}/shopify/subdomain"): frozenset({M}),
    ("POST", "/api/admin/businesses/{business_id}/shopify/profile"): frozenset({M}),
    ("POST", "/api/admin/businesses/{business_id}/shopify/setup"): frozenset({M}),
    ("DELETE", "/api/admin/businesses/{business_id}/shopify"): frozenset({M}),
    ("PUT", "/api/admin/businesses/{business_id}/shopify/controls"): frozenset({M}),
    ("PUT", "/api/admin/businesses/{business_id}/shopify/app"): frozenset({M}),
    ("POST", "/api/admin/api-partners"): frozenset({M}),
    ("POST", "/api/admin/api-partners/{partner_id}/rotate"): frozenset({M}),
    ("POST", "/api/admin/api-partners/{partner_id}/revoke"): frozenset({M}),
    ("POST", "/api/admin/staff"): frozenset({M}),
    ("PATCH", "/api/admin/staff/{user_id}"): frozenset({M}),
    ("POST", "/api/admin/staff/{user_id}/password"): frozenset({M}),
}

ALL_STAFF = frozenset(StaffRole)
#: Who may open an owner's account read-only (kept beside its WRITES entry).
VIEW_AS_ROLES = _MODERATE
MANAGER_ONLY = frozenset({M})


def allowed_roles(method: str, path: str) -> frozenset[StaffRole]:
    """Who may call this admin route. Unknown writes are the manager's."""
    if method in ("GET", "HEAD", "OPTIONS"):
        return RESTRICTED_READS.get(path, ALL_STAFF)
    return WRITES.get((method, path), MANAGER_ONLY)
