"""Create the administrator account for a fresh, isolated Playwright database."""

import os

from app.schemas.auth import RegistrationRequest
from app.services.admin_provisioning import create_admin_user
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session


def main() -> None:
    database_url = os.environ.get("DATABASE_URL", "")
    if not database_url or make_url(database_url).database != "incubyte_e2e":
        raise SystemExit("Refusing to seed outside the isolated incubyte_e2e database.")

    name = os.environ.get("E2E_ADMIN_NAME", "").strip()
    email = os.environ.get("E2E_ADMIN_EMAIL", "").strip()
    password = os.environ.get("E2E_ADMIN_PASSWORD", "")
    request = RegistrationRequest(name=name, email=email, password=password)
    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with Session(engine, autoflush=False, expire_on_commit=False) as session:
            create_admin_user(session, request)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
