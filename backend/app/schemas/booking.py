from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_serializer


class BookingCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tickets: Annotated[StrictInt, Field(gt=0)]


class BookingEventSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_code: str
    name: str
    venue: str
    category: str
    starts_at: datetime


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    event_id: UUID
    tickets: int
    ticket_price_at_booking: Decimal
    total_price: Decimal
    booked_at: datetime
    status: Literal["confirmed", "cancelled"]
    currency_code: Literal["INR"] = "INR"
    event: BookingEventSummary

    @field_serializer("ticket_price_at_booking", "total_price")
    def serialize_amount(self, value: Decimal) -> str:
        return format(value, ".2f")


class BookingPageResponse(BaseModel):
    items: list[BookingResponse]
    page: int
    page_size: int
    total: int
