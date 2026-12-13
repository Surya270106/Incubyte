from uuid import uuid4

from app.core.email import normalize_email
from app.core.errors import RegistrationConflict
from app.core.password import hash_password
from app.models.user import User
from app.schemas.auth import RegistrationRequest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


def register_user(session: Session, request: RegistrationRequest) -> User:
    user = User(
        id=uuid4(),
        name=request.name,
        email=normalize_email(str(request.email)),
        password_hash=hash_password(request.password),
        role="user",
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exception:
        session.rollback()
        diagnostic = getattr(exception.orig, "diag", None)
        if getattr(diagnostic, "constraint_name", None) == "uq_users_email":
            raise RegistrationConflict from exception
        raise
    session.refresh(user)
    return user
