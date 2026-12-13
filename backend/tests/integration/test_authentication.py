from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
import pytest
from app.core.password import hash_password
from app.core.tokens import JWT_ALGORITHM, create_access_token
from app.models.user import User
from sqlalchemy import text
from sqlalchemy.orm import Session


@pytest.fixture
def jwt_environment(monkeypatch):
    values = {
        "JWT_SECRET": uuid4().hex + uuid4().hex,
        "JWT_ISSUER": "incubyte-test-issuer",
        "JWT_AUDIENCE": "incubyte-test-audience",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return values


@pytest.fixture
def auth_user_factory(test_engine, registration_email):
    base = registration_email.rsplit("@", maxsplit=1)[0]

    def create_user(role: str = "user", suffix: str = "") -> tuple[UUID, str]:
        email = f"{base}{suffix}@example.com"
        with Session(test_engine) as session:
            user = User(
                name="Authentication Test User",
                email=email,
                password_hash=hash_password("test-only-password-long-enough"),
                role=role,
            )
            session.add(user)
            session.commit()
            session.refresh(user)
            return user.id, user.email

    return create_user


def _signed_token(subject: UUID, settings: dict[str, str], **overrides: object) -> str:
    now = datetime.now(UTC)
    claims: dict[str, object] = {
        "sub": str(subject),
        "iss": settings["JWT_ISSUER"],
        "aud": settings["JWT_AUDIENCE"],
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=5)).timestamp()),
    }
    claims.update(overrides)
    return jwt.encode(claims, settings["JWT_SECRET"], algorithm=JWT_ALGORITHM)


def _token_without_claim(subject: UUID, settings: dict[str, str], omitted: str) -> str:
    now = datetime.now(UTC)
    claims: dict[str, object] = {
        "sub": str(subject),
        "iss": settings["JWT_ISSUER"],
        "aud": settings["JWT_AUDIENCE"],
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=5)).timestamp()),
    }
    claims.pop(omitted)
    return jwt.encode(claims, settings["JWT_SECRET"], algorithm=JWT_ALGORITHM)


def test_auth_07_me_requires_bearer_authentication(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_FAILED"


@pytest.mark.parametrize(
    "token_kind",
    [
        "malformed",
        "altered-signature",
        "wrong-issuer",
        "wrong-audience",
        "expired",
        "unsupported-algorithm",
        "missing-subject",
        "missing-issuer",
        "missing-audience",
        "missing-issued-at",
        "missing-expiry",
    ],
)
def test_auth_08_invalid_or_incomplete_jwt_returns_generic_401(
    client, auth_user_factory, jwt_environment, token_kind
):
    user_id, _ = auth_user_factory()
    token = _signed_token(user_id, jwt_environment)

    if token_kind == "malformed":
        token = "not.a.jwt"
    elif token_kind == "altered-signature":
        header, payload, signature = token.split(".")
        signature = ("A" if signature[0] != "A" else "B") + signature[1:]
        token = f"{header}.{payload}.{signature}"
    elif token_kind == "wrong-issuer":
        token = _signed_token(user_id, jwt_environment, iss="incorrect-issuer")
    elif token_kind == "wrong-audience":
        token = _signed_token(user_id, jwt_environment, aud="incorrect-audience")
    elif token_kind == "expired":
        now = datetime.now(UTC)
        token = _signed_token(
            user_id,
            jwt_environment,
            iat=int((now - timedelta(minutes=10)).timestamp()),
            exp=int((now - timedelta(minutes=5)).timestamp()),
        )
    elif token_kind == "unsupported-algorithm":
        now = datetime.now(UTC)
        token = jwt.encode(
            {
                "sub": str(user_id),
                "iss": jwt_environment["JWT_ISSUER"],
                "aud": jwt_environment["JWT_AUDIENCE"],
                "iat": int(now.timestamp()),
                "exp": int((now + timedelta(minutes=5)).timestamp()),
            },
            jwt_environment["JWT_SECRET"],
            algorithm="HS384",
        )
    elif token_kind == "missing-subject":
        token = _token_without_claim(user_id, jwt_environment, "sub")
    elif token_kind == "missing-issuer":
        token = _token_without_claim(user_id, jwt_environment, "iss")
    elif token_kind == "missing-audience":
        token = _token_without_claim(user_id, jwt_environment, "aud")
    elif token_kind == "missing-issued-at":
        token = _token_without_claim(user_id, jwt_environment, "iat")
    elif token_kind == "missing-expiry":
        token = _token_without_claim(user_id, jwt_environment, "exp")

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_FAILED"


def test_auth_08_unknown_subject_returns_401(client, jwt_environment):
    token = create_access_token(uuid4())

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_FAILED"


def test_auth_08_deleted_database_user_cannot_use_previously_issued_token(
    client, auth_user_factory, jwt_environment, test_engine
):
    user_id, _ = auth_user_factory()
    token = create_access_token(user_id)
    with test_engine.begin() as connection:
        connection.execute(text("DELETE FROM users WHERE id = :id"), {"id": user_id})

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json() == {
        "error": {"code": "AUTHENTICATION_FAILED", "message": "Invalid email or password."}
    }


def test_auth_15_me_returns_safe_current_profile_and_database_role(
    client, auth_user_factory, jwt_environment
):
    user_id, email = auth_user_factory()
    token = create_access_token(user_id)

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json() == {
        "id": str(user_id),
        "name": "Authentication Test User",
        "email": email,
        "role": "user",
    }
    assert "password" not in response.json()
    assert "password_hash" not in response.json()


def test_auth_11_me_reads_role_from_database_not_token_claim(
    client, auth_user_factory, jwt_environment, test_engine
):
    user_id, _ = auth_user_factory()
    token = _signed_token(user_id, jwt_environment, role="admin")

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["role"] == "user"


def test_auth_11_admin_guard_rejects_demoted_user_with_existing_token(
    auth_user_factory, jwt_environment, test_engine
):
    from app.api.dependencies import get_current_user, require_admin
    from app.core.errors import AuthorizationDenied
    from fastapi.security import HTTPAuthorizationCredentials

    user_id, _ = auth_user_factory(role="admin")
    token = create_access_token(user_id)
    with Session(test_engine) as session:
        user = session.get(User, user_id)
        assert user is not None
        user.role = "user"
        session.commit()

    with Session(test_engine) as session:
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        user = get_current_user(credentials, session)
        with pytest.raises(AuthorizationDenied):
            require_admin(user)


def test_auth_09_admin_guard_returns_403_for_normal_user(
    auth_user_factory, jwt_environment, test_engine
):
    from app.api.dependencies import require_admin
    from app.core.errors import AuthorizationDenied
    from app.db.session import get_db
    from app.main import authorization_denied_handler
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient

    user_id, _ = auth_user_factory(role="user")
    token = create_access_token(user_id)
    test_app = FastAPI()
    test_app.add_exception_handler(AuthorizationDenied, authorization_denied_handler)

    def override_get_db():
        with Session(test_engine) as session:
            yield session

    @test_app.get("/admin-only")
    def admin_only(user: User = Depends(require_admin)):
        return {"id": str(user.id)}

    test_app.dependency_overrides[get_db] = override_get_db
    with TestClient(test_app) as test_client:
        response = test_client.get("/admin-only", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_auth_10_admin_guard_allows_current_database_admin(auth_user_factory, test_engine):
    from app.api.dependencies import require_admin

    user_id, _ = auth_user_factory(role="admin")
    with Session(test_engine) as session:
        user = session.get(User, user_id)
        assert user is not None
        assert require_admin(user).role == "admin"
