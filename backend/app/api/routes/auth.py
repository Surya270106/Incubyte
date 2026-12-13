from app.api.dependencies import get_current_user
from app.core.tokens import ACCESS_TOKEN_LIFETIME_SECONDS
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, LoginResponse, RegistrationRequest, UserSummary
from app.schemas.errors import error_responses
from app.services.login import authenticate_user
from app.services.registration import register_user
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

router = APIRouter()


@router.post(
    "/register",
    response_model=UserSummary,
    status_code=status.HTTP_201_CREATED,
    operation_id="register",
    responses=error_responses(409, 422, 500),
)
def register(payload: RegistrationRequest, session: Session = Depends(get_db)) -> User:
    return register_user(session, payload)


@router.post(
    "/login",
    response_model=LoginResponse,
    operation_id="login",
    responses=error_responses(401, 422, 500),
)
def login(payload: LoginRequest, session: Session = Depends(get_db)) -> LoginResponse:
    user, access_token = authenticate_user(session, payload)
    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=ACCESS_TOKEN_LIFETIME_SECONDS,
        user=UserSummary.model_validate(user),
    )


@router.get(
    "/me",
    response_model=UserSummary,
    operation_id="get_current_user",
    responses=error_responses(401, 500),
)
def get_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user
