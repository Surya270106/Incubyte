import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    field_serializer,
    field_validator,
    model_validator,
)

_MAX_POSTGRES_INTEGER = 2_147_483_647
_MAX_EVENT_PRICE = Decimal("9999999999.99")
_ISO8601_OFFSET_PATTERN = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})"
)


def _decimal_from_text(value: object, *, require_text: bool) -> Decimal:
    if isinstance(value, Decimal):
        amount = value
    elif isinstance(value, str):
        try:
            amount = Decimal(value.strip())
        except InvalidOperation as error:
            raise ValueError("Price must be a valid decimal amount.") from error
    elif require_text:
        raise ValueError("Price must be supplied as a decimal string.")
    else:
        raise ValueError("Price must be a decimal amount.")

    if not amount.is_finite():
        raise ValueError("Price must be finite.")
    if amount < 0:
        raise ValueError("Price cannot be negative.")
    exponent = amount.as_tuple().exponent
    if not isinstance(exponent, int) or exponent < -2:
        raise ValueError("Price may have at most two decimal places.")
    if amount > _MAX_EVENT_PRICE:
        raise ValueError("Price exceeds the supported amount.")
    return amount


def _require_explicit_offset(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must include an explicit UTC offset.")
    return value


def _require_iso8601_offset_text(value: object) -> object:
    if not isinstance(value, str) or _ISO8601_OFFSET_PATTERN.fullmatch(value) is None:
        raise ValueError("Timestamp must be ISO-8601 and include an explicit UTC offset.")
    return value


def _document_decimal_query_as_string(schema: dict[str, Any]) -> None:
    """Describe URL decimal filters as the string inputs the API accepts."""
    schema.pop("anyOf", None)
    schema.pop("default", None)
    schema["type"] = "string"


class EventEditableFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    venue: str = Field(min_length=1)
    category: str = Field(min_length=1)
    starts_at: datetime
    ticket_price: Decimal

    @field_validator("event_code", "name", "venue", "category", mode="before")
    @classmethod
    def trim_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("event_code")
    @classmethod
    def uppercase_event_code(cls, value: str) -> str:
        return value.upper()

    @field_validator("starts_at", mode="before")
    @classmethod
    def timestamp_must_be_iso_text(cls, value: object) -> object:
        return _require_iso8601_offset_text(value)

    @field_validator("starts_at")
    @classmethod
    def timestamp_must_have_offset(cls, value: datetime) -> datetime:
        return _require_explicit_offset(value)

    @field_validator("ticket_price", mode="before", json_schema_input_type=str)
    @classmethod
    def parse_price(cls, value: object) -> Decimal:
        return _decimal_from_text(value, require_text=True)


class EventCreateRequest(EventEditableFields):
    total_seats: Annotated[StrictInt, Field(gt=0, le=_MAX_POSTGRES_INTEGER)]


class EventUpdateRequest(EventEditableFields):
    pass


class AddSeatsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seats: Annotated[StrictInt, Field(gt=0, le=_MAX_POSTGRES_INTEGER)]


class EventSearchQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    venue: str | None = None
    category: str | None = None
    start_from: datetime | None = None
    start_to: datetime | None = None
    min_price: Decimal | None = Field(
        default=None, json_schema_extra=_document_decimal_query_as_string
    )
    max_price: Decimal | None = Field(
        default=None, json_schema_extra=_document_decimal_query_as_string
    )
    page: int = Field(default=1, ge=1, le=1_000_000)
    page_size: int = Field(default=20, ge=1, le=100)

    @field_validator("name", "venue", "category", mode="before")
    @classmethod
    def trim_filter(cls, value: object) -> object:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Search filters must be text.")
        normalized = value.strip()
        if not normalized:
            raise ValueError("Search filters cannot be blank.")
        return normalized

    @field_validator("start_from", "start_to", mode="before")
    @classmethod
    def query_timestamp_must_be_text(cls, value: object) -> object:
        return None if value is None else _require_iso8601_offset_text(value)

    @field_validator("start_from", "start_to")
    @classmethod
    def filter_timestamps_must_have_offsets(cls, value: datetime | None) -> datetime | None:
        return _require_explicit_offset(value) if value is not None else None

    @field_validator("min_price", "max_price", mode="before", json_schema_input_type=str | None)
    @classmethod
    def parse_price_filters(cls, value: object) -> Decimal | None:
        if value is None:
            return None
        return _decimal_from_text(value, require_text=False)

    @model_validator(mode="after")
    def validate_ranges(self) -> Self:
        if (
            self.start_from is not None
            and self.start_to is not None
            and self.start_from >= self.start_to
        ):
            raise ValueError("start_from must be earlier than start_to.")
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("min_price cannot exceed max_price.")
        return self


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_code: str
    name: str
    venue: str
    category: str
    starts_at: datetime
    ticket_price: Decimal
    currency_code: Literal["INR"] = "INR"
    total_seats: int
    available_seats: int

    @field_serializer("ticket_price")
    def serialize_ticket_price(self, value: Decimal) -> str:
        return format(value, ".2f")


class EventPageResponse(BaseModel):
    items: list[EventResponse]
    page: int
    page_size: int
    total: int
