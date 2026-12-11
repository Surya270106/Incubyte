from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import RegistrationRequest, UserSummary
from app.services.registration import register_user
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

router = APIRouter()


@router.post("/register", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
def register(payload: RegistrationRequest, session: Session = Depends(get_db)) -> User:
    return register_user(session, payload)
