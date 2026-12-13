import os
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Settings:
    database_url: str


def parse_cors_origins(app_env: str, configured_origins: str | None) -> list[str]:
    """Validate the exact browser origins allowed to call the API."""
    if app_env not in {"development", "test", "production"}:
        raise RuntimeError("APP_ENV must be development, test, or production.")
    if configured_origins is None or not configured_origins.strip():
        raise RuntimeError("CORS_ORIGINS must contain at least one explicit origin.")

    raw_origins = configured_origins.split(",")
    if any(not origin.strip() for origin in raw_origins):
        raise RuntimeError("CORS_ORIGINS contains an empty origin.")

    origins: list[str] = []
    for raw_origin in raw_origins:
        origin = raw_origin.strip()
        if "*" in origin:
            raise RuntimeError("CORS_ORIGINS cannot contain wildcard origins.")
        try:
            parsed = urlsplit(origin)
            port = parsed.port
        except ValueError as error:
            raise RuntimeError("CORS_ORIGINS contains a malformed origin.") from error

        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path
            or parsed.query
            or parsed.fragment
            or "?" in origin
            or "#" in origin
            or "\\" in origin
            or any(character.isspace() for character in origin)
            or parsed.netloc.endswith(":")
            or origin.endswith("/")
            or (port is not None and not 1 <= port <= 65535)
        ):
            raise RuntimeError("CORS_ORIGINS must contain exact scheme/host/port origins only.")

        if app_env == "production" and parsed.scheme != "https":
            raise RuntimeError("Production CORS origins must use HTTPS.")
        if app_env == "development" and parsed.hostname.casefold() not in {
            "localhost",
            "127.0.0.1",
            "::1",
        }:
            raise RuntimeError("Development CORS origins must use localhost or loopback hosts.")

        normalized_host = parsed.hostname.casefold()
        if ":" in normalized_host:
            normalized_host = f"[{normalized_host}]"
        default_port = (parsed.scheme == "http" and port == 80) or (
            parsed.scheme == "https" and port == 443
        )
        normalized = f"{parsed.scheme}://{normalized_host}"
        if port is not None and not default_port:
            normalized += f":{port}"
        if normalized in origins:
            raise RuntimeError("CORS_ORIGINS contains a duplicate origin.")
        origins.append(normalized)

    return origins


@lru_cache
def get_settings() -> Settings:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is required to connect the application to PostgreSQL.")
    return Settings(database_url=database_url)


@dataclass(frozen=True)
class JWTSettings:
    secret: str | None
    issuer: str | None
    audience: str | None


def get_jwt_settings() -> JWTSettings:
    """Read token settings only when login needs to issue a token."""
    return JWTSettings(
        secret=os.environ.get("JWT_SECRET"),
        issuer=os.environ.get("JWT_ISSUER"),
        audience=os.environ.get("JWT_AUDIENCE"),
    )
