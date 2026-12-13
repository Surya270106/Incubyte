"""Administrative commands for controlled local account provisioning."""

import argparse
import getpass
import sys
from collections.abc import Sequence

from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import RegistrationConflict
from app.models.user import User
from app.schemas.auth import RegistrationRequest
from app.services.admin_provisioning import create_admin_user


def _create_admin() -> int:
    name = input("Full name: ")
    email = input("Email: ")
    password = getpass.getpass("Password: ")
    confirmation = getpass.getpass("Confirm password: ")

    if password != confirmation:
        print("Passwords did not match.", file=sys.stderr)
        return 2

    try:
        request = RegistrationRequest(name=name, email=email, password=password)
    except ValidationError:
        print(
            "Enter a valid name and email, and a password of at least 12 characters.",
            file=sys.stderr,
        )
        return 2

    engine = None
    try:
        engine = create_engine(get_settings().database_url, pool_pre_ping=True)
        with Session(engine, autoflush=False, expire_on_commit=False) as session:
            user: User = create_admin_user(session, request)
        print(f"Admin account created for {user.email}.")
        return 0
    except RegistrationConflict:
        print("An account with this email address already exists.", file=sys.stderr)
        return 1
    except Exception:
        print("Admin account could not be created due to an unexpected error.", file=sys.stderr)
        return 1
    finally:
        if engine is not None:
            engine.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="incubyte")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("create-admin", help="interactively provision an administrator")
    arguments = parser.parse_args(argv)

    if arguments.command == "create-admin":
        return _create_admin()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
