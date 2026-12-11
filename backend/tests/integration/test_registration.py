import pytest
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import text


def test_auth_01_registers_valid_user_with_argon2id_and_safe_summary(
    client, test_engine, registration_email
):
    password = "secure-password-12"
    response = client.post(
        "/api/auth/register",
        json={"name": "Ada Lovelace", "email": registration_email, "password": password},
    )

    assert response.status_code == 201
    payload = response.json()
    assert set(payload) == {"id", "name", "email", "role"}
    assert payload["name"] == "Ada Lovelace"
    assert payload["email"] == registration_email
    assert payload["role"] == "user"

    with test_engine.connect() as connection:
        row = (
            connection.execute(
                text("SELECT id, name, email, password_hash, role FROM users WHERE email = :email"),
                {"email": registration_email},
            )
            .mappings()
            .one()
        )

    assert str(row["id"]) == payload["id"]
    assert row["role"] == "user"
    assert row["password_hash"].startswith("$argon2id$")
    PasswordHasher().verify(row["password_hash"], password)
    try:
        PasswordHasher().verify(row["password_hash"], "not-the-original-password")
    except VerifyMismatchError:
        pass
    else:
        raise AssertionError("The stored password hash unexpectedly verified a different password.")
    assert "password" not in payload
    assert "password_hash" not in payload


def test_auth_02_duplicate_email_returns_conflict_without_second_user(
    client, test_engine, registration_email
):
    registration = {
        "name": "Ada Lovelace",
        "email": registration_email,
        "password": "secure-password-12",
    }
    first = client.post("/api/auth/register", json=registration)
    duplicate = client.post("/api/auth/register", json=registration)

    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert duplicate.json() == {
        "error": {
            "code": "EMAIL_ALREADY_REGISTERED",
            "message": "An account with this email address already exists.",
        }
    }
    with test_engine.connect() as connection:
        count = connection.scalar(
            text("SELECT count(*) FROM users WHERE email = :email"),
            {"email": registration_email},
        )
    assert count == 1


def test_auth_03_normalizes_email_before_storage_and_response(
    client, test_engine, registration_email
):
    submitted_email = f"  {registration_email.replace('registration', 'REGISTRATION')}  "

    response = client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": submitted_email,
            "password": "secure-password-12",
        },
    )

    assert response.status_code == 201
    normalized_email = submitted_email.strip().casefold()
    assert response.json()["email"] == normalized_email
    with test_engine.connect() as connection:
        stored_email = connection.scalar(
            text("SELECT email FROM users WHERE email = :email"),
            {"email": normalized_email},
        )
    assert stored_email == normalized_email


def test_auth_03_case_and_whitespace_variants_are_same_identity(
    client, test_engine, registration_email
):
    first = client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": registration_email,
            "password": "secure-password-12",
        },
    )
    duplicate = client.post(
        "/api/auth/register",
        json={
            "name": "Another Ada",
            "email": f"  {registration_email.upper()}  ",
            "password": "secure-password-13",
        },
    )

    assert first.status_code == 201
    assert duplicate.status_code == 409
    with test_engine.connect() as connection:
        count = connection.scalar(
            text("SELECT count(*) FROM users WHERE lower(email) = lower(:email)"),
            {"email": registration_email},
        )
    assert count == 1


def test_auth_19_enforces_twelve_character_password_minimum(
    client, test_engine, registration_email
):
    invalid = client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": registration_email,
            "password": "short",
        },
    )
    assert invalid.status_code == 422
    assert invalid.json() == {
        "error": {"code": "VALIDATION_ERROR", "message": "Request validation failed."}
    }
    with test_engine.connect() as connection:
        count = connection.scalar(
            text("SELECT count(*) FROM users WHERE email = :email"),
            {"email": registration_email},
        )
    assert count == 0

    boundary = client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": registration_email,
            "password": "secure-pass1",
        },
    )
    assert boundary.status_code == 201
    with test_engine.connect() as connection:
        password_hash = connection.scalar(
            text("SELECT password_hash FROM users WHERE email = :email"),
            {"email": registration_email},
        )
    PasswordHasher().verify(password_hash, "secure-pass1")


def test_auth_04_rejects_public_role_override(client, test_engine, registration_email):
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": registration_email,
            "password": "secure-password-12",
            "role": "admin",
        },
    )

    assert response.status_code == 422
    assert response.json() == {
        "error": {"code": "VALIDATION_ERROR", "message": "Request validation failed."}
    }
    with test_engine.connect() as connection:
        count = connection.scalar(
            text("SELECT count(*) FROM users WHERE email = :email"),
            {"email": registration_email},
        )
    assert count == 0


def test_unexpected_registration_failure_returns_safe_error_envelope(
    client, registration_email, monkeypatch, caplog
):
    secret_detail = "private-sql-and-password-hash-detail"

    def fail_registration(*args, **kwargs):
        raise RuntimeError(secret_detail)

    from app.api.routes import auth

    monkeypatch.setattr(auth, "register_user", fail_registration)
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": registration_email,
            "password": "secure-password-12",
        },
    )

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected server error occurred.",
        }
    }
    assert secret_detail not in response.text
    assert secret_detail not in caplog.text


def test_auth_01_same_password_generates_independent_argon2id_hashes(
    client, test_engine, registration_email
):
    second_email = registration_email.replace("@", "+second@")
    password = "secure-password-12"
    for email in (registration_email, second_email):
        response = client.post(
            "/api/auth/register",
            json={"name": "Ada Lovelace", "email": email, "password": password},
        )
        assert response.status_code == 201

    with test_engine.connect() as connection:
        hashes = (
            connection.execute(
                text(
                    "SELECT password_hash FROM users "
                    "WHERE email IN (:first_email, :second_email) ORDER BY email"
                ),
                {"first_email": registration_email, "second_email": second_email},
            )
            .scalars()
            .all()
        )
    assert len(hashes) == 2
    assert hashes[0] != hashes[1]
    assert all(value.startswith("$argon2id$") for value in hashes)
    for value in hashes:
        PasswordHasher().verify(value, password)


@pytest.mark.parametrize(
    "name",
    ["   ", "\t\t", "\n\n"],
    ids=["spaces", "tabs", "newlines"],
)
def test_registration_rejects_whitespace_only_names(client, test_engine, registration_email, name):
    response = client.post(
        "/api/auth/register",
        json={
            "name": name,
            "email": registration_email,
            "password": "secure-password-12",
        },
    )

    assert response.status_code == 422
    assert response.json() == {
        "error": {"code": "VALIDATION_ERROR", "message": "Request validation failed."}
    }
    from sqlalchemy import text

    with test_engine.connect() as connection:
        count = connection.scalar(
            text("SELECT count(*) FROM users WHERE email = :email"),
            {"email": registration_email},
        )
    assert count == 0


def test_postgres_name_constraint_rejects_whitespace_without_api_validation(
    test_engine, registration_email
):
    from uuid import uuid4

    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError) as error:
        with test_engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users (id, name, email, password_hash, role) "
                    "VALUES (:id, :name, :email, :password_hash, :role)"
                ),
                {
                    "id": uuid4(),
                    "name": "\t\n",
                    "email": registration_email,
                    "password_hash": "test-only-not-a-real-hash",
                    "role": "user",
                },
            )

    assert error.value.orig.diag.constraint_name == "ck_users_name_nonempty"


def test_duplicate_conflict_rolls_back_and_same_session_stays_usable(
    test_engine, registration_email
):
    from app.core.errors import RegistrationConflict
    from app.models.user import User
    from app.schemas.auth import RegistrationRequest
    from app.services.registration import register_user
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    request = RegistrationRequest(
        name="Ada Lovelace",
        email=registration_email,
        password="secure-password-12",
    )
    with Session(test_engine) as session:
        original = register_user(session, request)
        with pytest.raises(RegistrationConflict):
            register_user(session, request)

        existing = session.scalar(select(User).where(User.email == registration_email))
        assert existing is not None
        assert existing.id == original.id


def test_non_email_integrity_violation_returns_safe_server_error(
    client, test_engine, registration_email, monkeypatch
):
    from uuid import UUID

    from app.services import registration as registration_service
    from sqlalchemy import text

    first = client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": registration_email,
            "password": "secure-password-12",
        },
    )
    assert first.status_code == 201

    existing_id = UUID(first.json()["id"])
    second_email = registration_email.replace("@", "+second@")
    monkeypatch.setattr(registration_service, "uuid4", lambda: existing_id)
    second = client.post(
        "/api/auth/register",
        json={
            "name": "Another Ada",
            "email": second_email,
            "password": "secure-password-12",
        },
    )

    assert second.status_code == 500
    assert second.json() == {
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected server error occurred.",
        }
    }
    with test_engine.connect() as connection:
        count = connection.scalar(
            text("SELECT count(*) FROM users WHERE lower(email) LIKE lower(:prefix)"),
            {"prefix": registration_email.split("@", maxsplit=1)[0] + "%"},
        )
    assert count == 1
