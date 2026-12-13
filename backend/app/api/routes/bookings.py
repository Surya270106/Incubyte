from typing import Annotated
from uuid import UUID

from app.api.dependencies import get_current_user, get_database_clock_reader
from app.db.clock import DatabaseClockReader
from app.db.session import get_db
from app.models.user import User
from app.schemas.booking import BookingPageResponse, BookingResponse
from app.schemas.errors import error_responses
from app.services.bookings import (
    BookingPage,
    booking_summary,
    cancel_booking,
    list_user_bookings,
)
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

router = APIRouter()


@router.get(
    "/me",
    response_model=BookingPageResponse,
    operation_id="list_my_bookings",
    responses=error_responses(401, 422, 500),
)
def my_bookings(
    session: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> BookingPage:
    return list_user_bookings(session, user_id=current_user.id, page=page, page_size=page_size)


@router.post(
    "/{booking_id}/cancel",
    response_model=BookingResponse,
    operation_id="cancel_booking",
    responses=error_responses(401, 404, 409, 422, 500),
)
def cancel(
    booking_id: UUID,
    session: Session = Depends(get_db),
    database_clock: DatabaseClockReader = Depends(get_database_clock_reader),
    current_user: User = Depends(get_current_user),
) -> dict[str, object]:
    booking, event = cancel_booking(
        session,
        user_id=current_user.id,
        booking_id=booking_id,
        database_clock=database_clock,
    )
    return booking_summary(booking, event)
