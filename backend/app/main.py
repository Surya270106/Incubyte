import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from app.api.routes.auth import router as auth_router
from app.core.errors import RegistrationConflict

logger = logging.getLogger(__name__)

app = FastAPI(title="Incubyte Ticket Booking API")
app.include_router(auth_router, prefix="/api/auth", tags=["authentication"])


@app.exception_handler(RequestValidationError)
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


@app.exception_handler(RegistrationConflict)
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


@app.middleware("http")
async def safe_unhandled_errors(request: Request, call_next: RequestResponseEndpoint) -> Response:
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
