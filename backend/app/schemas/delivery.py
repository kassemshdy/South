"""A shop's delivery terms (the owners' request, 22 Dec 2026).

Public by design: a visitor deciding whether to order needs them. The same
shape is written by the owner (through ``BusinessUpdateIn``) and by staff
(``POST /api/admin/businesses/{id}/delivery``).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Self

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.i18n import translate
from app.models.enums import Currency
from app.schemas.common import ORMModel


class DeliveryOut(ORMModel):
    delivery_available: bool | None = None
    delivery_fee: Decimal | None = None
    delivery_currency: Currency | None = None
    delivery_free_over: Decimal | None = None
    delivery_areas: str | None = None
    delivery_time: str | None = None
    pickup_available: bool = False


class DeliveryFields(BaseModel):
    """Every field optional: omitted keeps it, null clears it."""

    delivery_available: bool | None = None
    delivery_fee: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    delivery_currency: Currency | None = None
    delivery_free_over: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    delivery_areas: str | None = Field(default=None, max_length=200)
    delivery_time: str | None = Field(default=None, max_length=80)
    pickup_available: bool | None = None

    @field_validator("delivery_areas", "delivery_time")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        return (value or "").strip() or None

    @model_validator(mode="after")
    def _amounts_need_a_currency(self) -> Self:
        # Only what this request says; the stored currency is checked by
        # BusinessService.update, which sees both.
        amounts = (self.delivery_fee, self.delivery_free_over)
        cleared = "delivery_currency" in self.model_fields_set and self.delivery_currency is None
        if cleared and any(a is not None for a in amounts):
            raise ValueError(translate("business.delivery_currency_required"))
        return self


class DeliveryIn(DeliveryFields):
    """Staff's edit of a shop's delivery terms."""
