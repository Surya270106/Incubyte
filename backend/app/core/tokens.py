import unicodedata
from datetime import UTC, datetime
from typing import Any, Final
from uuid import UUID

import jwt
import regex  # type: ignore[import-untyped]  # regex has no upstream stubs
from app.core.config import get_jwt_settings

JWT_ALGORITHM: Final[str] = "HS256"
ACCESS_TOKEN_LIFETIME_SECONDS: Final[int] = 1800
_PLACEHOLDER_MARKERS = ("replace", "change-me", "your-", "placeholder", "example")
_NORMALIZED_PLACEHOLDER_MARKERS = (
    "replace",
    "changeme",
    "yoursecrethere",
    "placeholder",
    "example",
)
_MIN_SEQUENCE_LENGTH: Final[int] = 12
_SEQUENTIAL_ALPHABETS: Final[tuple[str, ...]] = (
    "0123456789",
    "abcdefghijklmnopqrstuvwxyz",
    "0123456789abcdef",
    "αβγδεζηθικλμνξοπρστυφχψω",
)
_COMMON_SEPARATOR_SYMBOLS = frozenset("$+=~|^")
_DEFAULT_IGNORABLE_PATTERN = regex.compile(r"\p{Default_Ignorable_Code_Point}")


class InvalidAccessToken(ValueError):
    """Raised when a bearer token is not valid for this API."""


def _normalize_secret_for_analysis(secret: str) -> tuple[str, str]:
    """Build an analysis-only form for weak-secret pattern checks.

    Apply NFKC normalization and Unicode case-folding, then remove characters
    matching the ``Default_Ignorable_Code_Point`` property through the pinned
    ``regex`` dependency. The analysis form also removes the existing
    whitespace, punctuation, and separator characters before sequence,
    repetition, and placeholder checks. The original secret remains unchanged
    for UTF-8 byte-length validation and JWT signing.

    Unicode data sources are distinct: ``regex==2026.12.10`` uses Unicode
    18.0.0 for property matching, while Python 3.12 uses Unicode Character
    Database 15.0.0 for built-in normalization and case-folding. Review and
    rerun weak-secret regression tests when Python or ``regex`` is upgraded.
    """
    normalized = unicodedata.normalize("NFKC", secret).casefold()
    analysis = "".join(
        character
        for character in normalized
        if not _DEFAULT_IGNORABLE_PATTERN.fullmatch(character)
        and not character.isspace()
        and not unicodedata.category(character).startswith("P")
        and character not in _COMMON_SEPARATOR_SYMBOLS
    )
    return normalized, analysis


def _has_repeated_cycle(value: str) -> bool:
    """Detect repeated periods in O(n) time and space using prefix lengths."""
    if len(value) < 2:
        return False

    prefix_lengths = [0] * len(value)
    prefix_length = 0
    for index in range(1, len(value)):
        while prefix_length and value[index] != value[prefix_length]:
            prefix_length = prefix_lengths[prefix_length - 1]
        if value[index] == value[prefix_length]:
            prefix_length += 1
        prefix_lengths[index] = prefix_length

    period = len(value) - prefix_lengths[-1]
    return period < len(value) and len(value) // period >= 2


def _has_sequential_pattern(value: str) -> bool:
    for alphabet in _SEQUENTIAL_ALPHABETS:
        positions = {character: index for index, character in enumerate(alphabet)}
        for direction in (-1, 1):
            sequence_length = 1
            for previous, current in zip(value, value[1:]):
                previous_position = positions.get(previous)
                current_position = positions.get(current)
                if (
                    previous_position is not None
                    and current_position is not None
                    and current_position == (previous_position + direction) % len(alphabet)
                ):
                    sequence_length += 1
                else:
                    sequence_length = 1
                if sequence_length >= _MIN_SEQUENCE_LENGTH:
                    return True
    return False


def _has_obvious_low_complexity_pattern(secret: str) -> bool:
    """Reject visible patterns only; adequate entropy still requires a CSPRNG."""
    normalized, analysis = _normalize_secret_for_analysis(secret)
    if normalized and len(set(normalized)) == 1:
        return True
    if analysis and len(set(analysis)) == 1:
        return True

    if any(marker in normalized for marker in _PLACEHOLDER_MARKERS) or any(
        marker in analysis for marker in _NORMALIZED_PLACEHOLDER_MARKERS
    ):
        return True

    return any(
        _has_sequential_pattern(candidate) or _has_repeated_cycle(candidate)
        for candidate in (normalized, analysis)
    )


def _validate_secret(secret: str | None) -> str:
    if (
        secret is None
        or secret != secret.strip()
        or len(secret.encode("utf-8")) < 32
        or any(marker in secret.casefold() for marker in _PLACEHOLDER_MARKERS)
        or _has_obvious_low_complexity_pattern(secret)
    ):
        raise RuntimeError(
            "JWT_SECRET must be a non-placeholder key of at least 32 bytes without "
            "obvious low-complexity patterns."
        )
    return secret


def create_access_token(subject: UUID, *, now: datetime | None = None) -> str:
    settings = get_jwt_settings()
    secret = settings.secret
    if (
        secret is None
        or secret != secret.strip()
        or len(secret.encode("utf-8")) < 32
        or any(marker in secret.casefold() for marker in _PLACEHOLDER_MARKERS)
        or _has_obvious_low_complexity_pattern(secret)
    ):
        raise RuntimeError(
            "JWT_SECRET must be a non-placeholder key of at least 32 bytes without "
            "obvious low-complexity patterns."
        )

    issuer = settings.issuer
    if issuer is None or not issuer.strip():
        raise RuntimeError("JWT_ISSUER must be configured.")
    audience = settings.audience
    if audience is None or not audience.strip():
        raise RuntimeError("JWT_AUDIENCE must be configured.")

    issued_at = now if now is not None else datetime.now(UTC)
    if issued_at.tzinfo is None or issued_at.utcoffset() is None:
        raise ValueError("Token issued-at time must be timezone-aware.")
    issued_at = issued_at.astimezone(UTC)
    issued_timestamp = int(issued_at.timestamp())

    payload = {
        "sub": str(subject),
        "iss": issuer.strip(),
        "aud": audience.strip(),
        "iat": issued_timestamp,
        "exp": issued_timestamp + ACCESS_TOKEN_LIFETIME_SECONDS,
    }
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Validate and decode an API access token using the fixed HS256 policy."""
    settings = get_jwt_settings()
    try:
        secret = _validate_secret(settings.secret)
    except RuntimeError as error:
        raise InvalidAccessToken from error

    issuer = settings.issuer
    audience = settings.audience
    if issuer is None or not issuer.strip() or audience is None or not audience.strip():
        raise InvalidAccessToken

    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],
            issuer=issuer.strip(),
            audience=audience.strip(),
            options={"require": ["sub", "iss", "aud", "iat", "exp"]},
        )
    except jwt.PyJWTError as error:
        raise InvalidAccessToken from error

    if not isinstance(claims.get("sub"), str):
        raise InvalidAccessToken
    return claims
