"""The store readiness protocol (the owners' request, 24 Dec 2026).

The owner reads their checklist, declares how they sell and asks for
validation; staff judge quality, then validate or return it with notes.
Nothing here is public.
"""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Query
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.dependencies import AdminUser, DbSession, OwnedBusiness
from app.core.errors import NotFoundError
from app.models.business import Business, BusinessItem
from app.models.enums import BusinessStatus
from app.models.store_validation import StoreValidation
from app.repositories.business import BusinessRepository
from app.schemas.store_validation import (
    OwnerDeclarationIn,
    ReturnIn,
    StaffChecksIn,
    StoreValidationOut,
    ValidationRowOut,
)
from app.services.store_validation import StoreValidationService

owner_router = APIRouter(prefix="/businesses", tags=["store-validation"])
admin_router = APIRouter(prefix="/admin", tags=["admin-store-validation"])


# --- Owner ------------------------------------------------------------------


@owner_router.get("/{business_id}/validation", response_model=StoreValidationOut)
def my_validation(business: OwnedBusiness, db: DbSession) -> StoreValidationOut:
    return StoreValidationService(db).describe(business)


@owner_router.put("/{business_id}/validation", response_model=StoreValidationOut)
def declare(
    payload: OwnerDeclarationIn, business: OwnedBusiness, db: DbSession
) -> StoreValidationOut:
    return StoreValidationService(db).declare(business, payload)


@owner_router.post("/{business_id}/validation/request", response_model=StoreValidationOut)
def request_validation(business: OwnedBusiness, db: DbSession) -> StoreValidationOut:
    return StoreValidationService(db).request(business)


# --- Staff ------------------------------------------------------------------


def _load(db: DbSession, business_id: uuid.UUID) -> Business:
    business = BusinessRepository(db).get_for_admin(business_id)
    if business is None:
        raise NotFoundError("business.not_found")
    return business


@admin_router.get("/validations", response_model=list[ValidationRowOut])
def list_validations(
    db: DbSession,
    admin: AdminUser,
    status: Literal["REQUESTED", "VALIDATED", "RETURNED", "ALL"] = Query(default="REQUESTED"),
) -> list[ValidationRowOut]:
    """Shops by state, highest score first. ``ALL`` ranks every approved shop,
    asked or not, so staff can see who is nearly ready."""
    stmt = (
        select(Business)
        .options(
            selectinload(Business.social_links),
            selectinload(Business.items).selectinload(BusinessItem.images),
            selectinload(Business.store_link),
        )
        .order_by(Business.name)
    )
    if status == "ALL":
        stmt = stmt.where(Business.status == BusinessStatus.APPROVED)
    else:
        stmt = stmt.join(StoreValidation, StoreValidation.business_id == Business.id).where(
            StoreValidation.status == status
        )
    service = StoreValidationService(db)
    rows = []
    for business in db.execute(stmt).scalars().unique().all():
        described = service.describe(business)
        rows.append(
            ValidationRowOut(
                business_id=business.id,
                name=business.name,
                slug=business.slug,
                status=described.status,
                score=described.score,
                requested_at=described.requested_at,
            )
        )
    rows.sort(key=lambda row: row.score, reverse=True)
    return rows


@admin_router.get("/businesses/{business_id}/validation", response_model=StoreValidationOut)
def get_validation(business_id: uuid.UUID, db: DbSession, admin: AdminUser) -> StoreValidationOut:
    return StoreValidationService(db).describe(_load(db, business_id))


@admin_router.put("/businesses/{business_id}/validation", response_model=StoreValidationOut)
def staff_checks(
    business_id: uuid.UUID, payload: StaffChecksIn, db: DbSession, admin: AdminUser
) -> StoreValidationOut:
    return StoreValidationService(db).check(_load(db, business_id), payload)


@admin_router.post(
    "/businesses/{business_id}/validation/validate", response_model=StoreValidationOut
)
def validate(business_id: uuid.UUID, db: DbSession, admin: AdminUser) -> StoreValidationOut:
    return StoreValidationService(db).validate(_load(db, business_id), admin)


@admin_router.post("/businesses/{business_id}/validation/return", response_model=StoreValidationOut)
def send_back(
    business_id: uuid.UUID, payload: ReturnIn, db: DbSession, admin: AdminUser
) -> StoreValidationOut:
    return StoreValidationService(db).send_back(_load(db, business_id), admin, payload.notes)
