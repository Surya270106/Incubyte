import pytest
from app.api.dependencies import get_database_clock_reader
from app.db.session import get_db
from app.main import app, create_app
from fastapi.testclient import TestClient

ALLOWED_ORIGIN = "https://frontend.example.test"
DENIED_ORIGIN = "https://unlisted.example.test"


@pytest.fixture
def cors_client():
    def override_get_db():
        yield None

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides.pop(get_database_clock_reader, None)
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_cors_returns_the_exact_allowlisted_origin(cors_client):
    response = cors_client.get("/api/auth/me", headers={"Origin": ALLOWED_ORIGIN})

    assert response.status_code == 401
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert response.headers["vary"] == "Origin"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_cors_does_not_authorize_an_unconfigured_origin(cors_client):
    response = cors_client.get("/api/auth/me", headers={"Origin": DENIED_ORIGIN})

    assert response.status_code == 401
    assert "access-control-allow-origin" not in response.headers


def test_cors_preflight_allows_api_method_and_bearer_headers(cors_client):
    response = cors_client.options(
        "/api/events",
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type,accept",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert "POST" in response.headers["access-control-allow-methods"]
    allowed_headers = response.headers["access-control-allow-headers"].casefold()
    assert {"authorization", "content-type", "accept"} <= set(allowed_headers.split(", "))
    assert response.headers.get("access-control-allow-credentials") != "true"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_cors_rejects_unlisted_methods(cors_client):
    response = cors_client.options(
        "/api/events",
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "PATCH",
        },
    )

    assert response.status_code == 400


@pytest.mark.parametrize(
    "configured_origins",
    [
        None,
        "",
        "*",
        "https://*.example.test",
        "http://frontend.example.test",
        "https://bad.test/path",
        "https://bad.test?",
        "https://bad.test#",
        "https://bad.test:",
    ],
)
def test_production_app_rejects_missing_wildcard_or_malformed_origins(
    monkeypatch, configured_origins
):
    monkeypatch.setenv("APP_ENV", "production")
    if configured_origins is None:
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
    else:
        monkeypatch.setenv("CORS_ORIGINS", configured_origins)

    with pytest.raises(RuntimeError, match="CORS_ORIGINS|Production CORS origins"):
        create_app()


def test_development_app_rejects_non_loopback_origins(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("CORS_ORIGINS", "https://unlisted.example.test")

    with pytest.raises(RuntimeError, match="localhost or loopback"):
        create_app()
