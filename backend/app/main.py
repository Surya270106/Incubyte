import logging
import os
from typing import Any, cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from app.api.routes.auth import router as auth_router
from app.api.routes.bookings import router as bookings_router
from app.api.routes.events import router as events_router
from app.core.config import parse_cors_origins
from app.core.errors import (
    AuthenticationFailed,
    AuthorizationDenied,
    BookingAlreadyCancelled,
    BookingAmountExceeded,
    BookingNotFound,
    EventAlreadyStarted,
    EventCapacityExceeded,
    EventCodeConflict,
    EventNotFound,
    EventStartTimeLocked,
    InsufficientSeats,
    RegistrationConflict,
)

logger = logging.getLogger(__name__)


async def validation_error_handler(
    _request: Request, _exception: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed.",
            }
        },
    )


async def registration_conflict_handler(
    _request: Request, _exception: RegistrationConflict
) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={
            "error": {
                "code": "EMAIL_ALREADY_REGISTERED",
                "message": "An account with this email address already exists.",
            }
        },
    )


async def authentication_failed_handler(
    _request: Request, _exception: AuthenticationFailed
) -> JSONResponse:
    return JSONResponse(
        status_code=401,
        content={
            "error": {
                "code": "AUTHENTICATION_FAILED",
                "message": "Invalid email or password.",
            }
        },
    )


async def authorization_denied_handler(
    _request: Request, _exception: AuthorizationDenied
) -> JSONResponse:
    return JSONResponse(
        status_code=403,
        content={
            "error": {
                "code": "FORBIDDEN",
                "message": "You do not have permission to perform this action.",
            }
        },
    )


async def event_not_found_handler(_request: Request, _exception: EventNotFound) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={"error": {"code": "EVENT_NOT_FOUND", "message": "Event not found."}},
    )


async def booking_not_found_handler(_request: Request, _exception: BookingNotFound) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={"error": {"code": "BOOKING_NOT_FOUND", "message": "Booking not found."}},
    )


async def event_code_conflict_handler(
    _request: Request, _exception: EventCodeConflict
) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={
            "error": {
                "code": "EVENT_CODE_ALREADY_EXISTS",
                "message": "An event with this code already exists.",
            }
        },
    )


async def event_already_started_handler(
    _request: Request, _exception: EventAlreadyStarted
) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={
            "error": {
                "code": "EVENT_ALREADY_STARTED",
                "message": "The event has already started.",
            }
        },
    )


async def insufficient_seats_handler(
    _request: Request, _exception: InsufficientSeats
) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={
            "error": {
                "code": "INSUFFICIENT_SEATS",
                "message": "There are not enough tickets available.",
            }
        },
    )


async def booking_already_cancelled_handler(
    _request: Request, _exception: BookingAlreadyCancelled
) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={
            "error": {
                "code": "BOOKING_ALREADY_CANCELLED",
                "message": "This booking has already been cancelled.",
            }
        },
    )


async def event_start_time_locked_handler(
    _request: Request, _exception: EventStartTimeLocked
) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={
            "error": {
                "code": "EVENT_START_TIME_LOCKED",
                "message": "An event's start time cannot change after booking history exists.",
            }
        },
    )


async def booking_amount_exceeded_handler(
    _request: Request, _exception: BookingAmountExceeded
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "The booking total exceeds the supported amount.",
            }
        },
    )


async def event_capacity_exceeded_handler(
    _request: Request, _exception: EventCapacityExceeded
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "The requested capacity exceeds the supported limit.",
            }
        },
    )


EXCEPTION_HANDLERS = {
    RequestValidationError: validation_error_handler,
    RegistrationConflict: registration_conflict_handler,
    AuthenticationFailed: authentication_failed_handler,
    AuthorizationDenied: authorization_denied_handler,
    EventNotFound: event_not_found_handler,
    BookingNotFound: booking_not_found_handler,
    EventCodeConflict: event_code_conflict_handler,
    EventAlreadyStarted: event_already_started_handler,
    InsufficientSeats: insufficient_seats_handler,
    BookingAlreadyCancelled: booking_already_cancelled_handler,
    EventStartTimeLocked: event_start_time_locked_handler,
    BookingAmountExceeded: booking_amount_exceeded_handler,
    EventCapacityExceeded: event_capacity_exceeded_handler,
}


def create_app() -> FastAPI:
    app = FastAPI(
        title="Incubyte Ticket Booking API",
        exception_handlers=cast(Any, EXCEPTION_HANDLERS),
    )
    app.include_router(auth_router, prefix="/api/auth", tags=["authentication"])
    app.include_router(events_router, prefix="/api/events", tags=["events"])
    app.include_router(bookings_router, prefix="/api/bookings", tags=["bookings"])

    origins = parse_cors_origins(
        app_env=os.environ.get("APP_ENV", "development"),
        configured_origins=os.environ.get("CORS_ORIGINS"),
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
        allow_credentials=False,
    )

    @app.middleware("http")
    async def safe_unhandled_errors(
        request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        try:
            return await call_next(request)
        except Exception as exception:
            logger.error(
                "Unhandled request failure type=%s path=%s",
                type(exception).__name__,
                request.url.path,
            )
            return JSONResponse(
                status_code=500,
                content={
                    "error": {
                        "code": "INTERNAL_SERVER_ERROR",
                        "message": "An unexpected server error occurred.",
                    }
                },
            )

    @app.middleware("http")
    async def integration_security_headers(
        request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    return app


app = create_app()
