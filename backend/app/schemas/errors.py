from typing import Any

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


def error_responses(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    descriptions = {
        401: "Authentication is required or the credentials are invalid.",
        403: "The authenticated user is not authorized for this operation.",
        404: "The requested resource is unavailable.",
        409: "The requested operation conflicts with the current state.",
        422: "Request validation or a supported-value limit failed.",
        500: "An unexpected server error occurred.",
    }
    return {
        status_code: {
            "model": ErrorEnvelope,
            "description": descriptions[status_code],
        }
        for status_code in status_codes
    }
