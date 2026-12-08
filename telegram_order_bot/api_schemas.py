from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .validation import normalize_phone_number


class AddCartItemRequest(BaseModel):
    product_id: int = Field(gt=0)


class ChangeCartQuantityRequest(BaseModel):
    delta: int = Field(ge=-98, le=98)

    @model_validator(mode="after")
    def delta_must_not_be_zero(self) -> ChangeCartQuantityRequest:
        if self.delta == 0:
            raise ValueError("delta must not be zero")
        return self


class CheckoutRequest(BaseModel):
    customer_name: str = Field(min_length=2, max_length=80)
    phone: str = Field(min_length=5, max_length=40)
    note: str = Field(default="", max_length=500)

    @field_validator("customer_name", "phone")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty.")
        return value

    @field_validator("phone")
    @classmethod
    def validate_phone_number(cls, value: str) -> str:
        return normalize_phone_number(value)

    @field_validator("note")
    @classmethod
    def strip_note(cls, value: str) -> str:
        return value.strip()


class OrderItemResponse(BaseModel):
    product_id: int | None
    product_name: str
    unit_price_minor: int = Field(gt=0)
    quantity: int = Field(ge=1, le=99)


class OrderResponse(BaseModel):
    id: int = Field(gt=0)
    customer_name: str
    phone: str
    note: str
    status: Literal["pending", "accepted", "completed", "cancelled"]
    total_minor: int = Field(ge=0)
    created_at: str
    items: list[OrderItemResponse]
