from typing import Annotated
from uuid import UUID

from app.core.errors import AuthenticationFailed, AuthorizationDenied
from app.core.tokens import InvalidAccessToken, decode_access_token
from app.db.clock import DatabaseClockReader, read_postgres_clock
from app.db.session import get_db
from app.models.user import User
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

_bearer_scheme = HTTPBearer(auto_error=False)


def get_database_clock_reader() -> DatabaseClockReader:
    return read_postgres_clock


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    session: Annotated[Session, Depends(get_db)],
) -> User:
    if credentials is None or credentials.scheme.casefold() != "bearer":
        raise AuthenticationFailed

    try:
        claims = decode_access_token(credentials.credentials)
        user_id = UUID(claims["sub"])
    except (InvalidAccessToken, KeyError, TypeError, ValueError):
        raise AuthenticationFailed from None

    user = session.get(User, user_id)
    if user is None:
        raise AuthenticationFailed
    return user


def require_admin(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    if current_user.role != "admin":
        raise AuthorizationDenied
    return current_user
