import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_password_hasher = PasswordHasher()
_dummy_password_hash = _password_hasher.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def perform_dummy_password_verification(password: str) -> None:
    try:
        _password_hasher.verify(_dummy_password_hash, password)
    except VerifyMismatchError:
        return
    except (InvalidHashError, VerificationError) as error:
        raise RuntimeError("Dummy Argon2 password verification failed.") from error


def verify_password(encoded_hash: str, password: str) -> bool:
    try:
        return _password_hasher.verify(encoded_hash, password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        perform_dummy_password_verification(password)
        return False
