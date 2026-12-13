import os
import secrets

import pytest
from sqlalchemy import text


@pytest.fixture
def jwt_environment(monkeypatch):
    defaults = {
        "JWT_SECRET": "local-test-only-signing-key-never-use-in-production-2026",
        "JWT_ISSUER": "incubyte-test-issuer",
        "JWT_AUDIENCE": "incubyte-test-audience",
    }
    configured = {}
    for name, fallback in defaults.items():
        value = os.environ.get(name) or fallback
        monkeypatch.setenv(name, value)
        configured[name] = value
    yield configured


@pytest.fixture
def registered_account(client, registration_email, jwt_environment):
    password = "secure-password-12"
    response = client.post(
        "/api/auth/register",
        json={"name": "Ada Lovelace", "email": registration_email, "password": password},
    )
    assert response.status_code == 201
    return {
        "id": response.json()["id"],
        "name": "Ada Lovelace",
        "email": registration_email,
        "password": password,
        "role": "user",
    }


def test_auth_05_valid_login_issues_30_minute_jwt_without_changing_user(
    client, test_engine, registered_account, jwt_environment
):
    with test_engine.connect() as connection:
        before = dict(
            connection.execute(
                text(
                    "SELECT id, name, email, password_hash, role, created_at, updated_at "
                    "FROM users WHERE email = :email"
                ),
                {"email": registered_account["email"]},
            )
            .mappings()
            .one()
        )

    response = client.post(
        "/api/auth/login",
        json={
            "email": registered_account["email"],
            "password": registered_account["password"],
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"access_token", "token_type", "expires_in", "user"}
    assert payload["access_token"]
    import jwt

    assert payload["token_type"] == "bearer"
    assert payload["expires_in"] == 1800
    assert payload["user"] == {
        "id": registered_account["id"],
        "name": registered_account["name"],
        "email": registered_account["email"],
        "role": "user",
    }
    assert set(payload["user"]) == {"id", "name", "email", "role"}
    assert "password" not in payload
    assert "password_hash" not in payload
    assert "refresh_token" not in payload

    token = payload["access_token"]
    assert jwt.get_unverified_header(token)["alg"] == "HS256"
    claims = jwt.decode(
        token,
        jwt_environment["JWT_SECRET"],
        algorithms=["HS256"],
        issuer=jwt_environment["JWT_ISSUER"],
        audience=jwt_environment["JWT_AUDIENCE"],
    )
    assert set(claims) == {"sub", "iss", "aud", "iat", "exp"}
    assert claims["sub"] == registered_account["id"]
    assert claims["iss"] == jwt_environment["JWT_ISSUER"]
    assert claims["aud"] == jwt_environment["JWT_AUDIENCE"]
    assert isinstance(claims["iat"], int)
    assert isinstance(claims["exp"], int)
    assert claims["exp"] - claims["iat"] == 1800
    assert "role" not in claims

    with test_engine.connect() as connection:
        after = dict(
            connection.execute(
                text(
                    "SELECT id, name, email, password_hash, role, created_at, updated_at "
                    "FROM users WHERE email = :email"
                ),
                {"email": registered_account["email"]},
            )
            .mappings()
            .one()
        )
        count = connection.scalar(
            text("SELECT count(*) FROM users WHERE email = :email"),
            {"email": registered_account["email"]},
        )
    assert after == before
    assert count == 1


def test_auth_05_login_accepts_generated_hex_jwt_secret_with_hs256(
    client, registered_account, jwt_environment, monkeypatch
):
    import jwt

    # Fix token_bytes for a deterministic token_hex vector.
    generated_bytes = bytes((index * 73 + 41) % 256 for index in range(32))
    monkeypatch.setattr(secrets, "token_bytes", lambda length: generated_bytes[:length])
    generated_secret = secrets.token_hex(32)
    monkeypatch.setenv("JWT_SECRET", generated_secret)

    response = client.post(
        "/api/auth/login",
        json={
            "email": registered_account["email"],
            "password": registered_account["password"],
        },
    )

    assert response.status_code == 200
    token = response.json()["access_token"]
    assert jwt.get_unverified_header(token)["alg"] == "HS256"
    claims = jwt.decode(
        token,
        generated_secret,
        algorithms=["HS256"],
        issuer=jwt_environment["JWT_ISSUER"],
        audience=jwt_environment["JWT_AUDIENCE"],
    )
    assert claims["sub"] == registered_account["id"]


def test_auth_05_login_signs_with_exact_configured_jwt_secret(
    client, registered_account, jwt_environment, monkeypatch
):
    import jwt

    configured_secret = "mQ4$N8x!sR2@vT6#kP9%zA3&cD5*jH7f"
    monkeypatch.setenv("JWT_SECRET", configured_secret)
    response = client.post(
        "/api/auth/login",
        json={
            "email": registered_account["email"],
            "password": registered_account["password"],
        },
    )

    assert response.status_code == 200
    token = response.json()["access_token"]
    claims = jwt.decode(
        token,
        configured_secret,
        algorithms=["HS256"],
        issuer=jwt_environment["JWT_ISSUER"],
        audience=jwt_environment["JWT_AUDIENCE"],
    )
    assert claims["sub"] == registered_account["id"]
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(
            token,
            configured_secret.casefold(),
            algorithms=["HS256"],
            issuer=jwt_environment["JWT_ISSUER"],
            audience=jwt_environment["JWT_AUDIENCE"],
        )


def test_auth_05_login_does_not_reject_a_key_only_for_containing_secret(
    client, registered_account, jwt_environment, monkeypatch
):
    key = "secret-K7p!2vQ9-xR4m-L8z#5N2cD6a"
    monkeypatch.setenv("JWT_SECRET", key)
    response = client.post(
        "/api/auth/login",
        json={
            "email": registered_account["email"],
            "password": registered_account["password"],
        },
    )

    assert response.status_code == 200


def test_auth_05_login_counts_utf8_bytes_for_unicode_secret(
    client, registered_account, jwt_environment, monkeypatch
):
    import jwt

    configured_secret = "éñüøÿçßðäôîúãþłś"
    assert len(configured_secret) == 16
    assert len(configured_secret.encode("utf-8")) == 32
    monkeypatch.setenv("JWT_SECRET", configured_secret)
    response = client.post(
        "/api/auth/login",
        json={
            "email": registered_account["email"],
            "password": registered_account["password"],
        },
    )

    assert response.status_code == 200
    claims = jwt.decode(
        response.json()["access_token"],
        configured_secret,
        algorithms=["HS256"],
        issuer=jwt_environment["JWT_ISSUER"],
        audience=jwt_environment["JWT_AUDIENCE"],
    )
    assert claims["sub"] == registered_account["id"]


def test_auth_06_wrong_password_returns_generic_401_and_runs_one_argon2_verification(
    client, registered_account, jwt_environment, monkeypatch
):
    from argon2 import PasswordHasher

    actual_verify = PasswordHasher.verify
    attempted_hashes = []

    def record_verification(hasher, encoded_hash, password):
        attempted_hashes.append(encoded_hash)
        return actual_verify(hasher, encoded_hash, password)

    monkeypatch.setattr(PasswordHasher, "verify", record_verification)
    response = client.post(
        "/api/auth/login",
        json={
            "email": registered_account["email"],
            "password": "wrong-password-value",
        },
    )

    assert response.status_code == 401
    assert response.json() == {
        "error": {
            "code": "AUTHENTICATION_FAILED",
            "message": "Invalid email or password.",
        }
    }
    assert "access_token" not in response.json()
    one_normal_verification = len(attempted_hashes) == 1 and attempted_hashes[0].startswith(
        "$argon2id$"
    )
    assert one_normal_verification


def test_auth_06_unknown_email_matches_wrong_password_and_creates_no_account(
    client, test_engine, registered_account, jwt_environment
):
    wrong_password = client.post(
        "/api/auth/login",
        json={
            "email": registered_account["email"],
            "password": "wrong-password-value",
        },
    )
    unknown_email = registered_account["email"].replace("registration", "unknown")
    unknown_account = client.post(
        "/api/auth/login",
        json={"email": unknown_email, "password": registered_account["password"]},
    )

    assert wrong_password.status_code == 401
    assert unknown_account.status_code == 401
    assert unknown_account.json() == wrong_password.json()
    assert "access_token" not in unknown_account.json()
    with test_engine.connect() as connection:
        count = connection.scalar(
            text("SELECT count(*) FROM users WHERE email = :email"),
            {"email": unknown_email},
        )
    assert count == 0


def test_auth_06_unknown_email_performs_dummy_argon2id_verification(
    client, registration_email, jwt_environment, monkeypatch
):
    from app.core import password as password_security
    from argon2 import PasswordHasher

    actual_verify = PasswordHasher.verify
    verified_hashes = []

    def record_verification(hasher, encoded_hash, password):
        verified_hashes.append(encoded_hash)
        return actual_verify(hasher, encoded_hash, password)

    monkeypatch.setattr(PasswordHasher, "verify", record_verification)
    response = client.post(
        "/api/auth/login",
        json={"email": registration_email, "password": "wrong-password-value"},
    )

    assert response.status_code == 401
    dummy_verification_was_used = (
        len(verified_hashes) == 1 and verified_hashes[0] == password_security._dummy_password_hash
    )
    assert dummy_verification_was_used


@pytest.mark.parametrize(
    "malformed_hash",
    [
        pytest.param("malformed-hash-must-not-leak", id="plain-text"),
        pytest.param("$argon2id$v=999$m=65536,t=3,p=4$c2FsdA$YWJjZA", id="invalid-version"),
        pytest.param("$argon2id$v=19$m=0,t=3,p=4$c2FsdA$YWJjZA", id="invalid-parameters"),
        pytest.param("$argon2id$v=19$m=65536,t=3,p=4$%%%$YWJjZA", id="invalid-salt-encoding"),
        pytest.param("$argon2id$v=19$m=65536,t=3,p=4$c2FsdA$YQ", id="invalid-digest-encoding"),
        pytest.param(
            "$argon2id$v=19$m=zero,t=3,p=4$c2FsdA$YWJjZA",
            id="malformed-parameter-encoding",
        ),
    ],
)
def test_auth_06_malformed_stored_hash_returns_generic_401_and_verifies_dummy_hash(
    client, test_engine, registered_account, jwt_environment, caplog, monkeypatch, malformed_hash
):
    from app.core import password as password_security
    from argon2 import PasswordHasher

    dummy_hash = password_security._dummy_password_hash
    actual_verify = PasswordHasher.verify
    verified_hashes = []

    def record_argon2_verification(hasher, encoded_hash, password):
        verified_hashes.append(encoded_hash)
        return actual_verify(hasher, encoded_hash, password)

    monkeypatch.setattr(PasswordHasher, "verify", record_argon2_verification)
    with test_engine.begin() as connection:
        connection.execute(
            text("UPDATE users SET password_hash = :hash WHERE email = :email"),
            {"hash": malformed_hash, "email": registered_account["email"]},
        )

    response = client.post(
        "/api/auth/login",
        json={
            "email": registered_account["email"],
            "password": registered_account["password"],
        },
    )

    assert response.status_code == 401
    assert response.json() == {
        "error": {
            "code": "AUTHENTICATION_FAILED",
            "message": "Invalid email or password.",
        }
    }
    expected_verifications_used = (
        len(verified_hashes) == 2
        and verified_hashes[0] == malformed_hash
        and verified_hashes[1] == dummy_hash
    )
    assert expected_verifications_used
    response_has_no_malformed_hash = malformed_hash not in response.text
    logs_have_no_malformed_hash = malformed_hash not in caplog.text
    response_has_no_dummy_hash = dummy_hash not in response.text
    logs_have_no_dummy_hash = dummy_hash not in caplog.text
    response_has_no_password = registered_account["password"] not in response.text
    logs_have_no_password = registered_account["password"] not in caplog.text
    assert response_has_no_malformed_hash
    assert logs_have_no_malformed_hash
    assert response_has_no_dummy_hash
    assert logs_have_no_dummy_hash
    assert response_has_no_password
    assert logs_have_no_password
    assert "access_token" not in response.json()


def test_auth_06_dummy_verification_result_never_authenticates(monkeypatch):
    from app.core import password as password_security
    from argon2 import PasswordHasher
    from argon2.exceptions import InvalidHashError

    dummy_hash = password_security._dummy_password_hash
    attempted_hashes = []

    def matching_dummy_verification(_hasher, encoded_hash, password):
        attempted_hashes.append(encoded_hash)
        if encoded_hash == "malformed-hash":
            raise InvalidHashError
        return True

    monkeypatch.setattr(PasswordHasher, "verify", matching_dummy_verification)
    result = password_security.verify_password("malformed-hash", "test-only-password")

    assert result is False
    both_verifications_were_attempted = attempted_hashes == ["malformed-hash", dummy_hash]
    assert both_verifications_were_attempted


def test_auth_06_unexpected_verifier_error_fails_closed_without_leaking_details(
    client, registered_account, jwt_environment, caplog, monkeypatch
):
    from argon2 import PasswordHasher

    internal_detail = "private-hash-verifier-detail"

    def fail_verification(_hasher, _encoded_hash, _password):
        raise RuntimeError(internal_detail)

    monkeypatch.setattr(PasswordHasher, "verify", fail_verification)
    response = client.post(
        "/api/auth/login",
        json={
            "email": registered_account["email"],
            "password": registered_account["password"],
        },
    )

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected server error occurred.",
        }
    }
    internal_detail_was_not_leaked = (
        internal_detail not in response.text and internal_detail not in caplog.text
    )
    assert internal_detail_was_not_leaked
    assert "access_token" not in response.json()


def test_auth_05_login_normalizes_email_like_registration(
    client, registered_account, jwt_environment
):
    response = client.post(
        "/api/auth/login",
        json={
            "email": f"  {registered_account['email'].upper()}  ",
            "password": registered_account["password"],
        },
    )

    assert response.status_code == 200
    assert response.json()["user"]["id"] == registered_account["id"]


@pytest.mark.parametrize(
    "weak_secret",
    [
        pytest.param("\u200b".join("012345678901"), id="zero-width-space-digit-sequence"),
        pytest.param("\u200b".join("your_secret_here"), id="zero-width-space-placeholder"),
        pytest.param("\u200c".join("zyxwvutsrqpon"), id="zero-width-non-joiner-sequence"),
        pytest.param(
            "\u200d".join("your_secret_here") + "-with-enough-length-12345",
            id="zero-width-joiner-placeholder",
        ),
        pytest.param("\ufeff".join("012345678901"), id="zero-width-no-break-space-sequence"),
        pytest.param(
            "0\u200b1\u200c2\u200d3\ufeff4\u200b5\u200c6\u200d7\ufeff8\u200b9\u200c0\u200d1",
            id="mixed-format-character-sequence",
        ),
    ],
)
def test_auth_05_token_issuance_rejects_weak_secret_hidden_by_format_characters(
    monkeypatch, weak_secret
):
    from uuid import uuid4

    from app.core.tokens import create_access_token

    monkeypatch.setenv("JWT_SECRET", weak_secret)
    monkeypatch.setenv("JWT_ISSUER", "incubyte-test-issuer")
    monkeypatch.setenv("JWT_AUDIENCE", "incubyte-test-audience")

    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        create_access_token(uuid4())


def _interleave_default_ignorables(value: str, ignorables: tuple[str, ...]) -> str:
    return (
        "".join(
            character + ignorables[index % len(ignorables)]
            for index, character in enumerate(value[:-1])
        )
        + value[-1]
    )


_REPEATED_CYCLE = "Ab3$xY7_qP9" * 3


@pytest.mark.parametrize(
    "weak_secret",
    [
        pytest.param("\u034f".join("012345678901"), id="u034f-digit-sequence"),
        pytest.param("\ufe0f".join("012345678901"), id="u-fe0f-digit-sequence"),
        pytest.param("\u180b".join("012345678901"), id="u180b-digit-sequence"),
        pytest.param("\u115f".join("012345678901"), id="u115f-digit-sequence"),
    ],
)
def test_auth_05_token_creation_rejects_default_ignorable_digit_sequences(monkeypatch, weak_secret):
    from uuid import uuid4

    from app.core.tokens import create_access_token

    monkeypatch.setenv("JWT_SECRET", weak_secret)
    monkeypatch.setenv("JWT_ISSUER", "incubyte-test-issuer")
    monkeypatch.setenv("JWT_AUDIENCE", "incubyte-test-audience")

    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        create_access_token(uuid4())


@pytest.mark.parametrize(
    "weak_secret",
    [
        pytest.param(
            _interleave_default_ignorables("your_secret_here", ("\u034f",)),
            id="hidden-your-secret-here",
        ),
        pytest.param(
            _interleave_default_ignorables("change_me", ("\ufe0f", "\u034f"))
            + "_test-only-random-suffix-2026",
            id="hidden-change-me",
        ),
    ],
)
def test_auth_05_token_creation_rejects_default_ignorable_placeholders(monkeypatch, weak_secret):
    from uuid import uuid4

    from app.core.tokens import create_access_token

    monkeypatch.setenv("JWT_SECRET", weak_secret)
    monkeypatch.setenv("JWT_ISSUER", "incubyte-test-issuer")
    monkeypatch.setenv("JWT_AUDIENCE", "incubyte-test-audience")

    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        create_access_token(uuid4())


@pytest.mark.parametrize(
    "weak_secret",
    [
        pytest.param(
            _REPEATED_CYCLE[:5] + "\u034f" + _REPEATED_CYCLE[5:],
            id="cycle-with-u034f",
        ),
        pytest.param(
            _REPEATED_CYCLE[:5] + "\ufe0f" + _REPEATED_CYCLE[5:],
            id="cycle-with-u-fe0f",
        ),
        pytest.param(
            _interleave_default_ignorables(_REPEATED_CYCLE, ("\u034f", "\ufe0f")),
            id="cycle-with-alternating-u034f-u-fe0f",
        ),
        pytest.param(
            _interleave_default_ignorables(
                _REPEATED_CYCLE, ("\u034f", "\ufe0f", "\u180b", "\u115f")
            ),
            id="cycle-with-multiple-default-ignorables",
        ),
    ],
)
def test_auth_05_token_creation_rejects_default_ignorables_inside_repeated_cycles(
    monkeypatch, weak_secret
):
    from uuid import uuid4

    from app.core.tokens import create_access_token

    monkeypatch.setenv("JWT_SECRET", weak_secret)
    monkeypatch.setenv("JWT_ISSUER", "incubyte-test-issuer")
    monkeypatch.setenv("JWT_AUDIENCE", "incubyte-test-audience")

    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        create_access_token(uuid4())


@pytest.mark.parametrize(
    "valid_secret",
    [
        pytest.param("\u0338".join("012345678901"), id="visible-combining-overlay"),
        pytest.param("K4$zP9!vR2#xQ7m_ΩλЖéñ5&nT6*cD8", id="non-ascii-letters"),
    ],
)
def test_auth_05_token_creation_accepts_meaningful_unicode(monkeypatch, valid_secret):
    from uuid import uuid4

    from app.core.tokens import create_access_token

    monkeypatch.setenv("JWT_SECRET", valid_secret)
    monkeypatch.setenv("JWT_ISSUER", "incubyte-test-issuer")
    monkeypatch.setenv("JWT_AUDIENCE", "incubyte-test-audience")

    assert create_access_token(uuid4())


@pytest.mark.parametrize(
    ("setting", "value"),
    [
        ("JWT_SECRET", None),
        ("JWT_SECRET", ""),
        ("JWT_SECRET", "   "),
        ("JWT_SECRET", "short"),
        ("JWT_SECRET", "x" * 31),
        ("JWT_SECRET", "K4$zP9!vR2#xQ7m" + "éñüøÿçßð"),
        ("JWT_SECRET", "x" * 32),
        ("JWT_SECRET", "9876543210" * 4),
        ("JWT_SECRET", "abcdefghijklmnopqrstuvwxyzabcdef"),
        ("JWT_SECRET", "zyxwvutsrqponmlkjihgfedcbazyxwvu"),
        ("JWT_SECRET", "aBcDeFgHiJkLmNoPqRsTuVwXyZaBcDeF"),
        ("JWT_SECRET", " ".join("abcdefghijklmnopqrstuvwxyzabcdef")),
        ("JWT_SECRET", "_".join("abcdefghijklmnopqrstuvwxyzabcdef")),
        ("JWT_SECRET", "-".join("abcdefghijklmnopqrstuvwxyzabcdef")),
        ("JWT_SECRET", ".".join("abcdefghijklmnopqrstuvwxyzabcdef")),
        ("JWT_SECRET", "01234567890123456789012345678901"),
        ("JWT_SECRET", "１２３４５６７８９０" * 4),
        ("JWT_SECRET", "aB3xY7qZp" * 4),
        ("JWT_SECRET", "aB3$xY7_qZp-" * 4),
        ("JWT_SECRET", "αβγδεζηθικλμνξοπρστυφχψωαβγδεζηθ"),
        (
            "JWT_SECRET",
            "YOUR_SECRET_HERE_with_a_sufficiently_long_random_value_12345",
        ),
        (
            "JWT_SECRET",
            "YOUR-SECRET-HERE_with_a_sufficiently_long_random_value_12345",
        ),
        (
            "JWT_SECRET",
            "your secret here with a sufficiently long random value 12345",
        ),
        (
            "JWT_SECRET",
            "change.me.with.a.sufficiently.long.random.value.12345",
        ),
        (
            "JWT_SECRET",
            "CHANGE_ME_with_a_sufficiently_long_random_value_12345",
        ),
        ("JWT_SECRET", "change-me-please-generate-a-random-key-123"),
        ("JWT_SECRET", "your-placeholder-secret-with-a-long-random-suffix"),
        ("JWT_SECRET", "placeholder-value-with-a-long-random-suffix-123"),
        ("JWT_SECRET", "example-value-with-a-long-random-suffix-123456"),
        ("JWT_SECRET", "Ab1!" * 8),
        ("JWT_SECRET", "Ab1!XY7?" * 4),
        ("JWT_SECRET", "replace-with-a-random-secret-long-enough-for-hs256"),
        ("JWT_ISSUER", None),
        ("JWT_ISSUER", "   "),
        ("JWT_AUDIENCE", None),
        ("JWT_AUDIENCE", "   "),
    ],
    ids=[
        "missing-secret",
        "empty-secret",
        "blank-secret",
        "short-secret",
        "31-byte-secret",
        "31-byte-unicode-secret",
        "32-byte-repeated-character-secret",
        "descending-digit-sequence-secret",
        "ascending-sequence-secret",
        "descending-sequence-secret",
        "alternating-case-sequence-secret",
        "space-separated-sequence-secret",
        "underscore-separated-sequence-secret",
        "hyphen-separated-sequence-secret",
        "punctuation-separated-sequence-secret",
        "ascending-cyclic-digit-sequence-secret",
        "fullwidth-digit-sequence-secret",
        "nine-character-repeated-cycle-secret",
        "separated-repeated-cycle-secret",
        "greek-ascending-sequence-secret",
        "uppercase-underscore-placeholder-secret",
        "uppercase-hyphen-placeholder-secret",
        "space-separated-placeholder-secret",
        "punctuation-separated-placeholder-secret",
        "uppercase-change-me-placeholder-secret",
        "existing-change-me-placeholder",
        "existing-your-placeholder",
        "existing-placeholder-marker",
        "existing-example-marker",
        "repeated-short-pattern-secret",
        "repeated-medium-short-pattern-secret",
        "placeholder-secret",
        "missing-issuer",
        "blank-issuer",
        "missing-audience",
        "blank-audience",
    ],
)
def test_auth_05_login_refuses_invalid_jwt_configuration_without_leaking_it(
    client, registered_account, jwt_environment, monkeypatch, setting, value
):
    if value is None:
        monkeypatch.delenv(setting, raising=False)
    else:
        monkeypatch.setenv(setting, value)

    response = client.post(
        "/api/auth/login",
        json={
            "email": registered_account["email"],
            "password": registered_account["password"],
        },
    )

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected server error occurred.",
        }
    }
    assert "access_token" not in response.json()
    assert setting not in response.text
    if value:
        assert value not in response.text


def test_auth_05_login_does_not_apply_registration_password_minimum(
    client, test_engine, registration_email, jwt_environment
):
    from uuid import uuid4

    from argon2 import PasswordHasher

    user_id = uuid4()
    password = "short"
    encoded_hash = PasswordHasher().hash(password)
    with test_engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (id, name, email, password_hash, role) "
                "VALUES (:id, :name, :email, :password_hash, 'user')"
            ),
            {
                "id": user_id,
                "name": "Legacy User",
                "email": registration_email,
                "password_hash": encoded_hash,
            },
        )

    response = client.post(
        "/api/auth/login",
        json={"email": registration_email, "password": password},
    )

    assert response.status_code == 200
    assert response.json()["user"]["id"] == str(user_id)


def test_registration_remains_available_without_jwt_configuration(
    client, registration_email, monkeypatch
):
    for setting in ("JWT_SECRET", "JWT_ISSUER", "JWT_AUDIENCE"):
        monkeypatch.delenv(setting, raising=False)

    response = client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": registration_email,
            "password": "secure-password-12",
        },
    )

    assert response.status_code == 201
