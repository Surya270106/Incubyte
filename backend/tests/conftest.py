import os
from uuid import uuid4

import pytest

os.environ["APP_ENV"] = "test"
os.environ["CORS_ORIGINS"] = "https://frontend.example.test"

from app.api.dependencies import get_database_clock_reader
from app.db.session import get_db
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker


@pytest.fixture(scope="session")
def test_database_url() -> str:
    value = os.environ.get("TEST_DATABASE_URL")
    if not value:
        pytest.fail("TEST_DATABASE_URL is required; tests never use DATABASE_URL as a fallback.")
    url = make_url(value)
    if url.get_backend_name() != "postgresql" or url.database != "incubyte_test":
        pytest.fail(
            "TEST_DATABASE_URL must target the dedicated incubyte_test PostgreSQL database."
        )
    return value


@pytest.fixture(scope="session")
def test_engine(test_database_url):
    engine = create_engine(test_database_url, pool_pre_ping=True)
    with engine.connect() as connection:
        current_database = connection.scalar(text("SELECT current_database()"))
    if current_database != "incubyte_test":
        engine.dispose()
        pytest.fail("Refusing to run tests outside the dedicated incubyte_test database.")

    from alembic import command
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    alembic_config = Config("backend/alembic.ini")
    if ScriptDirectory.from_config(alembic_config).get_heads():
        previous_target = os.environ.get("ALEMBIC_DATABASE_TARGET")
        os.environ["ALEMBIC_DATABASE_TARGET"] = "test"
        try:
            command.upgrade(alembic_config, "head")
        finally:
            if previous_target is None:
                os.environ.pop("ALEMBIC_DATABASE_TARGET", None)
            else:
                os.environ["ALEMBIC_DATABASE_TARGET"] = previous_target

    yield engine
    engine.dispose()


@pytest.fixture
def client(test_engine):
    factory = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def freeze_database_clock(client):
    def freeze_at(database_now):
        calls = []

        def read_frozen_clock(_session):
            calls.append(database_now)
            return database_now

        app.dependency_overrides[get_database_clock_reader] = lambda: read_frozen_clock
        return calls

    return freeze_at


@pytest.fixture
def registration_email(test_engine):
    value = f"registration-{uuid4().hex}@example.com"
    yield value
    if inspect(test_engine).has_table("users"):
        local_part = value.split("@", maxsplit=1)[0]
        with test_engine.begin() as connection:
            connection.execute(
                text("DELETE FROM users WHERE lower(email) LIKE lower(:prefix)"),
                {"prefix": f"{local_part}%"},
            )
