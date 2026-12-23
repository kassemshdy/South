"""Model → schema conversion.

Kept in one module so the rule "public payloads never contain moderation fields
or the owner's login phone" is visible in a single place.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from datetime import date
from decimal import Decimal
from typing import Any, TypeVar

from app.core.pagination import Page
from app.core.pins import public_pin
from app.core.work_videos import WorkVideo
from app.models.article import Article
from app.models.business import Business, BusinessItem, ModerationAction
from app.models.enums import BusinessStatus, Currency, ImageKind, TalentKind
from app.models.feedback import FeedbackAttachment, FeedbackComment, FeedbackTicket
from app.models.talent import TalentModerationAction, TalentProfile, TalentSkill
from app.models.taxonomy import Category, Location
from app.models.testimonial import Testimonial
from app.models.user import User
from app.schemas.article import AdminArticleOut, ArticleOut
from app.schemas.business import (
    BusinessDetailOut,
    BusinessImageOut,
    BusinessSummaryOut,
    OwnerBusinessOut,
    SocialLinkOut,
)
from app.schemas.common import PageMeta, PaginatedResponse
from app.schemas.delivery import DeliveryOut
from app.schemas.feedback import (
    FeedbackAttachmentOut,
    FeedbackCommentOut,
    FeedbackReporterContactOut,
    FeedbackSubmissionOut,
    FeedbackTicketDetailOut,
    FeedbackTicketSummaryOut,
    FeedbackUserOut,
)
from app.schemas.identity import OwnerIdentityOut
from app.schemas.item import BusinessItemOut, ItemImageOut
from app.schemas.moderation import (
    AdminBusinessOut,
    AdminTalentOut,
    AdminUserDetailOut,
    AdminUserOut,
    ModerationActionOut,
)
from app.schemas.product import ProductBusinessRef, ProductDetailOut, ProductSummaryOut
from app.schemas.talent import (
    OwnerTalentOut,
    TalentCourseOut,
    TalentDetailOut,
    TalentEducationOut,
    TalentExperienceOut,
    TalentFaqOut,
    TalentImageOut,
    TalentLanguageOut,
    TalentServiceOfferOut,
    TalentSkillOut,
    TalentSummaryOut,
    TalentVideoOut,
)
from app.schemas.taxonomy import CategoryOut, LocationOut
from app.schemas.testimonial import AdminTestimonialOut, OwnerTestimonialOut, TestimonialOut
from app.schemas.verification import BusinessDocumentOut
from app.services.storefront import buy_url, online_store_url

RecordT = TypeVar("RecordT")
SchemaT = TypeVar("SchemaT")


def article_out(article: Article) -> ArticleOut:
    return ArticleOut.model_validate(article)


def admin_article_out(article: Article) -> AdminArticleOut:
    return AdminArticleOut.model_validate(article)


def category_out(
    category: Category | None, *, business_count: int = 0, item_count: int = 0
) -> CategoryOut | None:
    if category is None:
        return None
    data = CategoryOut.model_validate(category)
    return data.model_copy(update={"business_count": business_count, "item_count": item_count})


def location_out(
    location: Location | None, *, business_count: int = 0, **counts: int
) -> LocationOut | None:
    """``counts`` takes ``item_count``, ``service_count`` and ``job_count``."""
    if location is None:
        return None
    data = LocationOut.model_validate(location)
    return data.model_copy(update={"business_count": business_count, **counts})


def item_out(item: BusinessItem) -> BusinessItemOut:
    return BusinessItemOut.model_validate(item).model_copy(
        update={"buy_url": buy_url(item), "category": category_out(item.effective_category)}
    )


def _gallery(business: Business) -> list[BusinessImageOut]:
    return [
        BusinessImageOut.model_validate(image)
        for image in sorted(business.images, key=lambda i: i.sort_order)
        if image.kind is ImageKind.GALLERY
    ]


def _public_numbers(listing: Business | TalentProfile) -> tuple[str | None, str | None]:
    """The phone and WhatsApp a visitor may see: none, when the owner chose
    to keep them private. The owner's own view reads the columns directly."""
    if not listing.phone_public:
        return None, None
    return listing.phone, listing.whatsapp


def business_summary(business: Business) -> BusinessSummaryOut:
    phone, whatsapp = _public_numbers(business)
    return BusinessSummaryOut(
        id=business.id,
        name=business.name,
        slug=business.slug,
        short_description=business.short_description,
        logo_url=business.logo_url,
        cover_url=business.cover_url,
        phone=phone,
        whatsapp=whatsapp,
        category=category_out(business.category),
        custom_category_text=business.custom_category_text,
        location=location_out(business.location),
        rating_average=(
            float(business.rating_average) if business.rating_average is not None else None
        ),
        rating_count=business.rating_count,
        goods_origin=business.goods_origin,
        displaced_from=business.owner.published_displacement,
        created_at=business.created_at,
    )


def _delivery(business: Business) -> dict[str, Any]:
    """The shop's delivery terms, public by design (22 Dec 2026)."""
    return DeliveryOut.model_validate(business).model_dump()


def business_detail(
    business: Business, testimonials: Sequence[Testimonial] | None = None
) -> BusinessDetailOut:
    """Public profile. Contains only what the owner chose to publish.

    ``testimonials`` is an explicit argument rather than read off
    ``business.testimonials`` on purpose. Reading the relationship would put
    every status one forgotten filter away from the public payload; requiring
    the caller to pass a list means the only way to publish one is to fetch
    it from ``TestimonialService.public_for``, whose name says what it
    returns. Default empty, so a new call site publishes nothing by omission.
    """
    return BusinessDetailOut(
        **business_summary(business).model_dump(),
        testimonials=[
            TestimonialOut.model_validate(entry) for entry in (testimonials or [])
        ],
        description=business.description,
        institution_name=business.institution_name,
        founding_date=business.founding_date,
        production_nature=business.production_nature,
        email=business.email,
        website=business.website,
        youtube_video_id=business.youtube_video_id,
        address_text=business.address_text,
        latitude=public_pin(business.latitude, business.longitude)[0],
        longitude=public_pin(business.latitude, business.longitude)[1],
        maps_url=business.maps_url,
        years_of_experience=business.years_of_experience,
        images=_gallery(business),
        social_links=[SocialLinkOut.model_validate(link) for link in business.social_links],
        items=[item_out(item) for item in sorted(business.items, key=lambda i: i.sort_order)],
        approved_at=business.approved_at,
        online_store_url=online_store_url(business),
        **_delivery(business),
    )


def owner_testimonial(testimonial: Testimonial) -> OwnerTestimonialOut:
    return OwnerTestimonialOut.model_validate(testimonial)


def admin_testimonial(testimonial: Testimonial) -> AdminTestimonialOut:
    """Platform view — the moderation state plus which listing it is on, so
    the admin survey can name and link through to it."""
    business = testimonial.business
    profile = testimonial.talent_profile
    return AdminTestimonialOut(
        **owner_testimonial(testimonial).model_dump(),
        business_id=business.id if business else None,
        business_name=business.name if business else None,
        business_slug=business.slug if business else None,
        talent_id=profile.id if profile else None,
        talent_name=profile.display_name if profile else None,
        talent_slug=profile.slug if profile else None,
    )


def owner_business(business: Business) -> OwnerBusinessOut:
    """Owner's own view — adds moderation state and the rejection reason."""
    return OwnerBusinessOut(
        **{
            **business_detail(business).model_dump(),
            # The owner's own numbers, shown or not to the public.
            "phone": business.phone,
            "whatsapp": business.whatsapp,
        },
        phone_public=business.phone_public,
        owner_relation=business.owner_relation,
        status=business.status,
        rejection_reason=business.rejection_reason,
        submitted_at=business.submitted_at,
        updated_at=business.updated_at,
        documents=[
            BusinessDocumentOut.model_validate(document)
            for document in business.documents
        ],
    )


def staff_name(user: User | None) -> str | None:
    """How a staff member is named on an admin screen: their display name,
    else their email. Only ever for an administrator's account, so an
    owner's name never lands in a "decided by" field."""
    if user is None or not user.is_admin:
        return None
    return user.display_name or user.email


def _moderation_action(action: ModerationAction | TalentModerationAction) -> ModerationActionOut:
    return ModerationActionOut.model_validate(action).model_copy(
        update={"actor_name": staff_name(action.actor)}
    )


def admin_business(business: Business) -> AdminBusinessOut:
    """Review payload — administrators may see the owner's account details."""
    return AdminBusinessOut(
        **owner_business(business).model_dump(),
        owner_id=business.owner_id,
        owner_phone=business.owner.phone_number if business.owner else None,
        owner_personal_phone=business.owner.personal_phone_number if business.owner else None,
        owner_identity=owner_identity(business.owner),
        owner_has_verification_document=bool(
            business.owner and business.owner.verification_document is not None
        ),
        owner_has_verification_document_back=bool(
            business.owner and business.owner.verification_document_back is not None
        ),
        owner_has_cv_document=bool(
            business.owner and business.owner.cv_document is not None
        ),
        owner_display_name=business.owner.display_name if business.owner else None,
        moderation_actions=[
            _moderation_action(action)
            for action in sorted(business.moderation_actions, key=lambda a: a.created_at)
        ],
        approved_by_name=staff_name(business.approver),
        outreach_contacted_at=business.outreach_contacted_at,
        outreach_contacted_by_name=staff_name(business.outreach_contacter),
        outreach_note=business.outreach_note,
        instagram_followers=business.instagram_followers,
        facebook_followers=business.facebook_followers,
        followers_checked_at=business.followers_checked_at,
    )


def _product_business_ref(business: Business) -> ProductBusinessRef:
    phone, whatsapp = _public_numbers(business)
    return ProductBusinessRef(
        id=business.id,
        name=business.name,
        slug=business.slug,
        phone=phone,
        whatsapp=whatsapp,
        category=category_out(business.category),
        location=location_out(business.location),
        displaced_from=business.owner.published_displacement,
        **_delivery(business),
    )


def product_summary(item: BusinessItem) -> ProductSummaryOut:
    return ProductSummaryOut(
        id=item.id,
        slug=item.slug,
        title=item.title,
        price=item.price,
        currency=item.currency,
        image_url=item.image_url,
        goods_origin=item.goods_origin,
        business=_product_business_ref(item.business),
        category=category_out(item.effective_category),
    )


def _item_gallery(item: BusinessItem) -> list[ItemImageOut]:
    return [ItemImageOut.model_validate(image) for image in item.images]


def product_detail(item: BusinessItem) -> ProductDetailOut:
    return ProductDetailOut(
        **product_summary(item).model_dump(),
        description=item.description,
        created_at=item.created_at,
        good_type=item.good_type,
        brand_name=item.brand_name,
        ingredients=item.ingredients,
        manufactured_at=item.manufactured_at,
        expiry_date=item.expiry_date,
        net_weight=item.net_weight,
        external_link=item.external_link,
        images=_item_gallery(item),
        buy_url=buy_url(item),
    )


def talent_skill_out(
    skill: TalentSkill | None, *, talent_count: int = 0, **counts: int
) -> TalentSkillOut | None:
    """``counts`` takes ``service_count`` and ``job_count``."""
    if skill is None:
        return None
    data = TalentSkillOut.model_validate(skill)
    return data.model_copy(update={"talent_count": talent_count, **counts})


def _talent_gallery(profile: TalentProfile) -> list[TalentImageOut]:
    return [
        TalentImageOut.model_validate(image)
        for image in sorted(profile.images, key=lambda i: i.sort_order)
        if image.kind is ImageKind.GALLERY
    ]


def _skill_tags(profile: TalentProfile) -> list[str]:
    """The taxonomy skill, then the person's own extras, at most eight.

    ``skills_text`` is free text; commas, the Arabic comma and new lines are
    what people separate a list with.
    """
    tags: list[str] = []
    if profile.skill is not None and profile.skill.slug != "other":
        tags.append(profile.skill.name_ar)
    elif profile.custom_skill_text:
        tags.append(profile.custom_skill_text)
    for part in re.split(r"[,\n\u060c;]+", profile.skills_text or ""):
        cleaned = " ".join(part.split()).strip(" .-")
        if cleaned and len(cleaned) <= 40 and cleaned not in tags:
            tags.append(cleaned)
    return tags[:8]


def _cv_offered(profile: TalentProfile) -> bool:
    """A CV the public page may offer for download: a job seeker's or, since
    23 Dec 2026, a service provider's, only with ``cv_public`` on."""
    return bool(
        profile.cv_public
        and profile.owner is not None
        and profile.owner.cv_document is not None
    )


def _id_verified(profile: TalentProfile) -> bool:
    return bool(
        profile.status is BusinessStatus.APPROVED
        and profile.owner is not None
        and profile.owner.verification_document is not None
    )


def _starting_price(profile: TalentProfile) -> tuple[Decimal | None, Currency | None]:
    """The lowest priced service, in dollars when any is in dollars: two
    currencies cannot be compared, and most prices here are in dollars."""
    priced = [offer for offer in profile.service_offers if offer.price_from is not None]
    if not priced:
        return None, None
    usd = [offer for offer in priced if offer.currency is Currency.USD]
    lowest = min(usd or priced, key=lambda offer: offer.price_from or Decimal(0))
    return lowest.price_from, lowest.currency


def talent_summary(profile: TalentProfile) -> TalentSummaryOut:
    phone, whatsapp = _public_numbers(profile)
    starting_price, starting_currency = (
        _starting_price(profile) if profile.kind is TalentKind.SERVICE else (None, None)
    )
    return TalentSummaryOut(
        id=profile.id,
        display_name=profile.display_name,
        slug=profile.slug,
        kind=profile.kind,
        photo_url=profile.public_photo_url,
        cover_url=profile.cover_url,
        phone=phone,
        whatsapp=whatsapp,
        years_experience=profile.years_experience,
        skill=talent_skill_out(profile.skill),
        custom_skill_text=profile.custom_skill_text,
        skill_specialty=profile.skill_specialty,
        work_mode=profile.work_mode,
        rating_average=(
            float(profile.rating_average) if profile.rating_average is not None else None
        ),
        rating_count=profile.rating_count,
        location=location_out(profile.location),
        displaced_from=profile.owner.published_displacement,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
        desired_title=profile.desired_title,
        availability=profile.availability,
        education_level=profile.education_level,
        has_cv=_cv_offered(profile),
        id_verified=_id_verified(profile),
        skill_tags=_skill_tags(profile),
        work_types=sorted(
            (row.work_type for row in profile.work_types), key=lambda w: w.value
        ),
        starting_price=starting_price,
        starting_price_currency=starting_currency,
    )


def talent_detail(
    profile: TalentProfile, testimonials: Sequence[Testimonial] | None = None
) -> TalentDetailOut:
    """Public profile. Contains only what the person chose to publish.

    ``testimonials`` is explicit for the reason given on ``business_detail``:
    the only way to publish one is to fetch it from
    ``TestimonialService.public_for``.

    Note what is *not* here: the owner's legal name, birth year, gender,
    marital status and civil-record places. Those describe the person rather
    than the work, belong to the account, and reach an administrator only
    through :func:`owner_identity`.
    """
    return TalentDetailOut(
        **talent_summary(profile).model_dump(),
        bio=profile.bio,
        email=profile.email,
        website=profile.website,
        preferred_contact=profile.preferred_contact,
        youtube_video_id=profile.youtube_video_id,
        latitude=public_pin(profile.latitude, profile.longitude)[0],
        longitude=public_pin(profile.latitude, profile.longitude)[1],
        images=_talent_gallery(profile),
        approved_at=profile.approved_at,
        testimonials=[
            TestimonialOut.model_validate(entry) for entry in (testimonials or [])
        ],
        highest_degree=profile.highest_degree,
        specialization=profile.specialization,
        university=profile.university,
        education_years=profile.education_years,
        graduation_date=profile.graduation_date,
        study_focus=profile.study_focus,
        experience=profile.experience,
        professional_training=profile.professional_training,
        skills_text=profile.skills_text,
        services_offered=profile.services_offered,
        hobbies=profile.hobbies,
        employment_type=profile.employment_type,
        remote_capable=profile.remote_capable,
        languages=[
            TalentLanguageOut.model_validate(language)
            for language in sorted(profile.languages, key=lambda item: item.sort_order)
        ],
        social_links=[SocialLinkOut.model_validate(link) for link in profile.social_links],
        work_areas=[
            out
            for out in (location_out(area.location) for area in profile.work_areas)
            if out is not None
        ],
        experiences=[
            TalentExperienceOut.model_validate(entry) for entry in _timeline(profile)
        ],
        service_offers=[
            TalentServiceOfferOut.model_validate(offer) for offer in profile.service_offers
        ],
        faqs=[TalentFaqOut.model_validate(faq) for faq in profile.faqs],
        work_videos=[
            TalentVideoOut(platform=video.platform, url=parsed.url, embed_url=parsed.embed_url)
            for video in profile.work_videos
            for parsed in (WorkVideo(video.platform, video.key),)
        ],
        education=[TalentEducationOut.model_validate(entry) for entry in profile.education],
        courses=[TalentCourseOut.model_validate(entry) for entry in profile.courses],
    )


def _timeline(profile: TalentProfile) -> list[Any]:
    """Experience newest first: a current job, then by start date."""
    return sorted(
        profile.experiences,
        key=lambda e: (e.is_current, e.start_date or date.min, -e.sort_order),
        reverse=True,
    )


def owner_talent(profile: TalentProfile) -> OwnerTalentOut:
    """Owner's own view — the public profile plus its moderation state."""
    return OwnerTalentOut(
        **{
            **talent_detail(profile).model_dump(),
            # The owner's own numbers, shown or not to the public.
            "phone": profile.phone,
            "whatsapp": profile.whatsapp,
            # And their own photo, hidden from the public or not.
            "photo_url": profile.photo_url,
        },
        phone_public=profile.phone_public,
        photo_hidden=profile.photo_hidden,
        cv_public=profile.cv_public,
        team_message=profile.team_message,
        status=profile.status,
        rejection_reason=profile.rejection_reason,
        submitted_at=profile.submitted_at,
    )


def owner_identity(user: User | None) -> OwnerIdentityOut | None:
    """The account holder's identity, for a review payload.

    Returns ``None`` rather than an all-null block when nothing has been
    filled in, so a reviewer can tell "not provided" from "provided empty".
    """
    if user is None:
        return None
    identity = OwnerIdentityOut.model_validate(user)
    if not identity.model_dump(exclude_none=True):
        return None
    return identity


def admin_talent(profile: TalentProfile) -> AdminTalentOut:
    """Review payload — administrators may see the account's own details."""
    return AdminTalentOut(
        **owner_talent(profile).model_dump(),
        owner_id=profile.owner_id,
        owner_phone=profile.owner.phone_number if profile.owner else None,
        owner_personal_phone=profile.owner.personal_phone_number if profile.owner else None,
        owner_identity=owner_identity(profile.owner),
        owner_has_verification_document=bool(
            profile.owner and profile.owner.verification_document is not None
        ),
        owner_has_verification_document_back=bool(
            profile.owner and profile.owner.verification_document_back is not None
        ),
        owner_has_cv_document=bool(
            profile.owner and profile.owner.cv_document is not None
        ),
        owner_display_name=profile.owner.display_name if profile.owner else None,
        moderation_actions=[
            _moderation_action(action)
            for action in sorted(profile.moderation_actions, key=lambda a: a.created_at)
        ],
        approved_by_name=staff_name(profile.approver),
    )


def feedback_user_out(user: User | None) -> FeedbackUserOut | None:
    if user is None:
        return None
    return FeedbackUserOut.model_validate(user)


def feedback_attachment_out(attachment: FeedbackAttachment) -> FeedbackAttachmentOut:
    return FeedbackAttachmentOut.model_validate(attachment)


def feedback_comment_out(comment: FeedbackComment) -> FeedbackCommentOut:
    return FeedbackCommentOut(
        id=comment.id,
        body=comment.body,
        author_id=comment.author_id,
        author_display_name=comment.author.display_name if comment.author else None,
        created_at=comment.created_at,
    )


def feedback_submission(ticket: FeedbackTicket) -> FeedbackSubmissionOut:
    """The receipt for a reported problem -- and nothing else about the board.

    Built field by field rather than from the model, so adding a column to
    FeedbackTicket can never quietly widen what a reporter is shown.
    """
    return FeedbackSubmissionOut(
        id=ticket.id,
        title=ticket.title,
        created_at=ticket.created_at,
    )


def feedback_ticket_summary(ticket: FeedbackTicket) -> FeedbackTicketSummaryOut:
    return FeedbackTicketSummaryOut(
        id=ticket.id,
        title=ticket.title,
        status=ticket.status,
        priority=ticket.priority,
        sort_order=ticket.sort_order,
        reporter=FeedbackUserOut.model_validate(ticket.reporter),
        assignee=feedback_user_out(ticket.assignee),
        github_issue_number=ticket.github_issue_number,
        attachment_count=len(ticket.attachments),
        comment_count=len(ticket.comments),
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
    )


def feedback_ticket_detail(ticket: FeedbackTicket) -> FeedbackTicketDetailOut:
    return FeedbackTicketDetailOut(
        **feedback_ticket_summary(ticket).model_dump(),
        description=ticket.description,
        page_path=ticket.page_path,
        client_context=ticket.client_context,
        resolved_at=ticket.resolved_at,
        reporter_contact=FeedbackReporterContactOut(
            name=ticket.reporter.full_name or ticket.reporter.display_name,
            phone=ticket.reporter.phone_number,
        ),
        attachments=[feedback_attachment_out(a) for a in ticket.attachments],
        comments=[feedback_comment_out(c) for c in ticket.comments],
    )


def admin_user(user: User, *, business_count: int = 0) -> AdminUserOut:
    data = AdminUserOut.model_validate(user)
    # Set explicitly: the identity columns sit on the user itself, so
    # model_validate has no nested attribute to build the block from.
    return data.model_copy(
        update={"business_count": business_count, "identity": owner_identity(user)}
    )


def admin_user_detail(
    user: User, *, businesses: list[Business], talent_profile: TalentProfile | None
) -> AdminUserDetailOut:
    base = admin_user(user, business_count=len(businesses))
    return AdminUserDetailOut(
        **base.model_dump(),
        businesses=[admin_business(business) for business in businesses],
        talent_profile=admin_talent(talent_profile) if talent_profile else None,
    )


def paginate(
    page: Page[RecordT], mapper: Callable[[RecordT], SchemaT]
) -> PaginatedResponse[SchemaT]:
    return PaginatedResponse(
        items=[mapper(item) for item in page.items],
        meta=PageMeta(
            total=page.total,
            page=page.page,
            page_size=page.page_size,
            total_pages=page.total_pages,
            has_next=page.has_next,
            has_previous=page.has_previous,
        ),
    )
