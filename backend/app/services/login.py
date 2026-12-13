from app.core import password as password_security
from app.core.email import normalize_email
from app.core.errors import AuthenticationFailed
from app.core.tokens import create_access_token
from app.models.user import User
from app.schemas.auth import LoginRequest
from sqlalchemy import select
from sqlalchemy.orm import Session


def authenticate_user(session: Session, request: LoginRequest) -> tuple[User, str]:
    normalized_email = normalize_email(str(request.email))
    user = session.scalar(select(User).where(User.email == normalized_email))
    if user is None:
        password_security.perform_dummy_password_verification(request.password)
        raise AuthenticationFailed

    if not password_security.verify_password(user.password_hash, request.password):
        raise AuthenticationFailed

    token = create_access_token(user.id)
    return user, token
