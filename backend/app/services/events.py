from datetime import datetime
from uuid import UUID, uuid4

from app.core.errors import (
    EventAlreadyStarted,
    EventCapacityExceeded,
    EventCodeConflict,
    EventNotFound,
    EventStartTimeLocked,
)
from app.db.clock import DatabaseClockReader
from app.models.booking import Booking
from app.models.event import Event
from app.schemas.event import EventCreateRequest, EventSearchQuery, EventUpdateRequest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

_POSTGRES_INTEGER_MAX = 2_147_483_647


def _event_code_constraint(exception: IntegrityError) -> bool:
    diagnostic = getattr(exception.orig, "diag", None)
    return getattr(diagnostic, "constraint_name", None) == "uq_events_event_code"


def _commit(session: Session) -> None:
    try:
        session.commit()
    except IntegrityError as exception:
        session.rollback()
        if _event_code_constraint(exception):
            raise EventCodeConflict from exception
        raise


def create_event(session: Session, request: EventCreateRequest) -> Event:
    event = Event(
        id=uuid4(),
        event_code=request.event_code,
        name=request.name,
        venue=request.venue,
        category=request.category,
        starts_at=request.starts_at,
        ticket_price=request.ticket_price,
        total_seats=request.total_seats,
        available_seats=request.total_seats,
    )
    session.add(event)
    _commit(session)
    session.refresh(event)
    return event


def _lock_active_event(session: Session, event_id: UUID) -> Event:
    event = session.scalar(
        select(Event)
        .where(Event.id == event_id, Event.deleted_at.is_(None))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if event is None:
        session.rollback()
        raise EventNotFound
    return event


def update_event(session: Session, event_id: UUID, request: EventUpdateRequest) -> Event:
    event = _lock_active_event(session, event_id)
    if event.starts_at != request.starts_at:
        existing_booking_id = session.scalar(
            select(Booking.id).where(Booking.event_id == event.id).limit(1)
        )
        if existing_booking_id is not None:
            session.rollback()
            raise EventStartTimeLocked

    duplicate_id = session.scalar(
        select(Event.id).where(
            Event.event_code == request.event_code,
            Event.id != event.id,
        )
    )
    if duplicate_id is not None:
        session.rollback()
        raise EventCodeConflict

    event.event_code = request.event_code
    event.name = request.name
    event.venue = request.venue
    event.category = request.category
    event.starts_at = request.starts_at
    event.ticket_price = request.ticket_price
    _commit(session)
    session.refresh(event)
    return event


def soft_delete_event(session: Session, event_id: UUID) -> None:
    event = _lock_active_event(session, event_id)
    deleted_at = session.scalar(select(func.clock_timestamp()))
    event.deleted_at = deleted_at
    _commit(session)


def add_event_seats(
    session: Session,
    event_id: UUID,
    seats: int,
    *,
    database_clock: DatabaseClockReader,
) -> Event:
    event = _lock_active_event(session, event_id)
    database_now = database_clock(session)
    if event.starts_at <= database_now:
        session.rollback()
        raise EventAlreadyStarted
    if event.total_seats > _POSTGRES_INTEGER_MAX - seats:
        session.rollback()
        raise EventCapacityExceeded

    event.total_seats += seats
    event.available_seats += seats
    _commit(session)
    session.refresh(event)
    return event


def _contains_pattern(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _event_filters(
    query: EventSearchQuery | None,
    database_now: datetime,
) -> list[ColumnElement[bool]]:
    filters: list[ColumnElement[bool]] = [
        Event.deleted_at.is_(None),
        Event.starts_at > database_now,
    ]
    if query is None:
        return filters
    if query.name is not None:
        filters.append(Event.name.ilike(_contains_pattern(query.name), escape="\\"))
    if query.venue is not None:
        filters.append(Event.venue.ilike(_contains_pattern(query.venue), escape="\\"))
    if query.category is not None:
        filters.append(func.lower(Event.category) == query.category.lower())
    if query.start_from is not None:
        filters.append(Event.starts_at >= query.start_from)
    if query.start_to is not None:
        filters.append(Event.starts_at < query.start_to)
    if query.min_price is not None:
        filters.append(Event.ticket_price >= query.min_price)
    if query.max_price is not None:
        filters.append(Event.ticket_price <= query.max_price)
    return filters


def list_events(
    session: Session,
    *,
    page: int,
    page_size: int,
    database_clock: DatabaseClockReader,
    query: EventSearchQuery | None = None,
) -> dict[str, object]:
    database_now = database_clock(session)
    filters = _event_filters(query, database_now)
    total = session.scalar(select(func.count()).select_from(Event).where(*filters)) or 0
    events = session.scalars(
        select(Event)
        .where(*filters)
        .order_by(Event.starts_at.asc(), Event.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {"items": events, "page": page, "page_size": page_size, "total": total}
