import getpass

import pytest
from app.core.config import get_settings
from app.models.user import User
from sqlalchemy import select
from sqlalchemy.orm import Session


@pytest.fixture
def cli_test_database(monkeypatch, test_database_url):
    get_settings.cache_clear()
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    yield
    get_settings.cache_clear()


def _set_cli_prompts(monkeypatch, *, name: str, email: str, password: str, confirmation=None):
    answers = iter((name, email))
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))
    password_answers = iter((password, confirmation if confirmation is not None else password))
    monkeypatch.setattr(getpass, "getpass", lambda _prompt: next(password_answers))


def test_auth_13_create_admin_cli_creates_argon2_admin_interactively(
    monkeypatch, capsys, registration_email, cli_test_database, test_engine
):
    from app.cli import main

    password = "a-test-admin-password-with-12-chars"
    email = registration_email
    _set_cli_prompts(
        monkeypatch,
        name="CLI Admin",
        email=email,
        password=password,
    )

    result = main(["create-admin"])

    output = capsys.readouterr()
    assert result == 0
    assert "created" in output.out.casefold()
    assert password not in output.out
    assert password not in output.err
    with Session(test_engine) as session:
        user = session.scalar(select(User).where(User.email == email))
        assert user is not None
        assert user.role == "admin"
        assert user.password_hash.startswith("$argon2id$")


def test_auth_14_create_admin_cli_refuses_existing_email_without_escalation(
    monkeypatch, capsys, registration_email, cli_test_database, test_engine
):
    from app.cli import main

    with Session(test_engine) as session:
        existing = User(
            name="Existing Normal User",
            email=registration_email,
            password_hash="$argon2id$existing-test-hash",
            role="user",
        )
        session.add(existing)
        session.commit()
        existing_id = existing.id

    _set_cli_prompts(
        monkeypatch,
        name="Attempted Escalation",
        email=registration_email,
        password="a-test-admin-password-with-12-chars",
    )

    result = main(["create-admin"])

    output = capsys.readouterr()
    assert result != 0
    assert "already exists" in output.err.casefold()
    with Session(test_engine) as session:
        existing = session.get(User, existing_id)
        assert existing is not None
        assert existing.role == "user"
        assert existing.name == "Existing Normal User"


def test_create_admin_cli_rejects_mismatched_password_confirmation(
    monkeypatch, capsys, registration_email, cli_test_database, test_engine
):
    from app.cli import main

    _set_cli_prompts(
        monkeypatch,
        name="CLI Admin",
        email=registration_email,
        password="a-test-admin-password-with-12-chars",
        confirmation="a-different-admin-password-with-12-chars",
    )

    result = main(["create-admin"])

    output = capsys.readouterr()
    assert result != 0
    assert "passwords did not match" in output.err.casefold()
    with Session(test_engine) as session:
        assert session.scalar(select(User).where(User.email == registration_email)) is None


@pytest.mark.parametrize(
    ("name", "email", "password"),
    [
        pytest.param(
            "   ", "cli-invalid-name@example.com", "a-valid-password-123", id="blank-name"
        ),
        pytest.param("Valid Name", "not-an-email", "a-valid-password-123", id="invalid-email"),
        pytest.param("Valid Name", "cli-short-password@example.com", "short", id="short-password"),
    ],
)
def test_create_admin_cli_rejects_invalid_profile_without_creating_account(
    monkeypatch, capsys, test_engine, cli_test_database, name, email, password
):
    from app.cli import main

    _set_cli_prompts(monkeypatch, name=name, email=email, password=password)

    result = main(["create-admin"])

    output = capsys.readouterr()
    assert result == 2
    assert "at least 12 characters" in output.err
    with Session(test_engine) as session:
        assert session.scalar(select(User).where(User.email == email)) is None
