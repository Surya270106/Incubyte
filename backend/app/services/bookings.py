from decimal import Decimal
from typing import TypedDict
from uuid import UUID, uuid4

from app.core.errors import (
    BookingAlreadyCancelled,
    BookingAmountExceeded,
    BookingNotFound,
    EventAlreadyStarted,
    EventNotFound,
    InsufficientSeats,
)
from app.db.clock import DatabaseClockReader
from app.models.booking import Booking
from app.models.event import Event
from sqlalchemy import func, select
from sqlalchemy.orm import Session

_MAX_NUMERIC_12_2 = Decimal("9999999999.99")


class BookingPage(TypedDict):
    items: list[dict[str, object]]
    page: int
    page_size: int
    total: int


def booking_summary(booking: Booking, event: Event) -> dict[str, object]:
    return {
        "id": booking.id,
        "user_id": booking.user_id,
        "event_id": booking.event_id,
        "tickets": booking.tickets,
        "ticket_price_at_booking": booking.ticket_price_at_booking,
        "total_price": booking.total_price,
        "booked_at": booking.booked_at,
        "status": booking.status,
        "currency_code": "INR",
        "event": {
            "id": event.id,
            "event_code": event.event_code,
            "name": event.name,
            "venue": event.venue,
            "category": event.category,
            "starts_at": event.starts_at,
        },
    }


def book_tickets(
    session: Session,
    *,
    user_id: UUID,
    event_id: UUID,
    tickets: int,
    database_clock: DatabaseClockReader,
) -> tuple[Booking, Event]:
    try:
        event = session.scalar(
            select(Event)
            .where(Event.id == event_id, Event.deleted_at.is_(None))
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if event is None:
            raise EventNotFound

        database_now = database_clock(session)
        if event.starts_at <= database_now:
            raise EventAlreadyStarted
        if event.available_seats < tickets:
            raise InsufficientSeats

        total_price = event.ticket_price * tickets
        if total_price > _MAX_NUMERIC_12_2:
            raise BookingAmountExceeded

        booking = Booking(
            id=uuid4(),
            user_id=user_id,
            event_id=event.id,
            tickets=tickets,
            ticket_price_at_booking=event.ticket_price,
            total_price=total_price,
            status="confirmed",
        )
        event.available_seats -= tickets
        session.flush([event])
        session.add(booking)
        session.commit()
        session.refresh(booking)
        return booking, event
    except Exception:
        session.rollback()
        raise


def list_user_bookings(
    session: Session, *, user_id: UUID, page: int, page_size: int
) -> BookingPage:
    filters = Booking.user_id == user_id
    total = session.scalar(select(func.count()).select_from(Booking).where(filters)) or 0
    rows = session.execute(
        select(Booking, Event)
        .join(Event, Event.id == Booking.event_id)
        .where(filters)
        .order_by(Booking.booked_at.desc(), Booking.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [booking_summary(booking, event) for booking, event in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


def cancel_booking(
    session: Session,
    *,
    user_id: UUID,
    booking_id: UUID,
    database_clock: DatabaseClockReader,
) -> tuple[Booking, Event]:
    try:
        booking = session.scalar(
            select(Booking)
            .where(Booking.id == booking_id, Booking.user_id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if booking is None:
            raise BookingNotFound

        event = session.scalar(
            select(Event)
            .where(Event.id == booking.event_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if event is None:
            raise RuntimeError("A booking references a missing event.")
        if booking.status != "confirmed":
            raise BookingAlreadyCancelled

        database_now = database_clock(session)
        if event.starts_at <= database_now:
            raise EventAlreadyStarted

        booking.status = "cancelled"
        event.available_seats += booking.tickets
        session.commit()
        session.refresh(booking)
        return booking, event
    except Exception:
        session.rollback()
        raise
