from typing import Annotated
from uuid import UUID

from app.api.dependencies import get_current_user, get_database_clock_reader, require_admin
from app.db.clock import DatabaseClockReader
from app.db.session import get_db
from app.models.user import User
from app.schemas.booking import BookingCreateRequest, BookingResponse
from app.schemas.errors import error_responses
from app.schemas.event import (
    AddSeatsRequest,
    EventCreateRequest,
    EventPageResponse,
    EventResponse,
    EventSearchQuery,
    EventUpdateRequest,
)
from app.services.bookings import book_tickets, booking_summary
from app.services.events import (
    add_event_seats,
    create_event,
    list_events,
    soft_delete_event,
    update_event,
)
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

router = APIRouter()


@router.post(
    "/{event_id}/book",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="book_event",
    responses=error_responses(401, 404, 409, 422, 500),
)
def book(
    event_id: UUID,
    payload: BookingCreateRequest,
    session: Session = Depends(get_db),
    database_clock: DatabaseClockReader = Depends(get_database_clock_reader),
    current_user: User = Depends(get_current_user),
) -> dict[str, object]:
    booking, event = book_tickets(
        session,
        user_id=current_user.id,
        event_id=event_id,
        tickets=payload.tickets,
        database_clock=database_clock,
    )
    return booking_summary(booking, event)


@router.get(
    "/search",
    response_model=EventPageResponse,
    operation_id="search_events",
    responses=error_responses(401, 422, 500),
)
def search_events(
    filters: Annotated[EventSearchQuery, Query()],
    session: Session = Depends(get_db),
    database_clock: DatabaseClockReader = Depends(get_database_clock_reader),
    _current_user: User = Depends(get_current_user),
) -> dict[str, object]:
    return list_events(
        session,
        page=filters.page,
        page_size=filters.page_size,
        database_clock=database_clock,
        query=filters,
    )


@router.post(
    "",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_event",
    description="Requires the authenticated user's current database role to be administrator.",
    responses=error_responses(401, 403, 409, 422, 500),
)
def create(
    payload: EventCreateRequest,
    session: Session = Depends(get_db),
    _admin_user: User = Depends(require_admin),
) -> EventResponse:
    return EventResponse.model_validate(create_event(session, payload))


@router.get(
    "",
    response_model=EventPageResponse,
    operation_id="list_events",
    responses=error_responses(401, 422, 500),
)
def list_upcoming(
    session: Session = Depends(get_db),
    database_clock: DatabaseClockReader = Depends(get_database_clock_reader),
    _current_user: User = Depends(get_current_user),
    page: int = Query(default=1, ge=1, le=1_000_000),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, object]:
    return list_events(session, page=page, page_size=page_size, database_clock=database_clock)


@router.post(
    "/{event_id}/add-seats",
    response_model=EventResponse,
    operation_id="add_event_seats",
    description="Requires the authenticated user's current database role to be administrator.",
    responses=error_responses(401, 403, 404, 409, 422, 500),
)
def add_seats(
    event_id: UUID,
    payload: AddSeatsRequest,
    session: Session = Depends(get_db),
    database_clock: DatabaseClockReader = Depends(get_database_clock_reader),
    _admin_user: User = Depends(require_admin),
) -> EventResponse:
    event = add_event_seats(session, event_id, payload.seats, database_clock=database_clock)
    return EventResponse.model_validate(event)


@router.put(
    "/{event_id}",
    response_model=EventResponse,
    operation_id="replace_event",
    description="Requires the authenticated user's current database role to be administrator.",
    responses=error_responses(401, 403, 404, 409, 422, 500),
)
def update(
    event_id: UUID,
    payload: EventUpdateRequest,
    session: Session = Depends(get_db),
    _admin_user: User = Depends(require_admin),
) -> EventResponse:
    return EventResponse.model_validate(update_event(session, event_id, payload))


@router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="soft_delete_event",
    description="Requires the authenticated user's current database role to be administrator.",
    responses=error_responses(401, 403, 404, 422, 500),
)
def delete(
    event_id: UUID,
    session: Session = Depends(get_db),
    _admin_user: User = Depends(require_admin),
) -> Response:
    soft_delete_event(session, event_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
