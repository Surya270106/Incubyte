import pytest
from app.db.migration_targets import resolve_database_url


def test_test_target_uses_only_guarded_test_database_url():
    environ = {
        "TEST_DATABASE_URL": "postgresql+psycopg://test-user@localhost/incubyte_test",
        "DATABASE_URL": "postgresql+psycopg://dev-user@localhost/incubyte",
    }

    assert resolve_database_url("test", environ) == environ["TEST_DATABASE_URL"]


def test_migration_smoke_target_uses_only_disposable_database_url():
    environ = {
        "MIGRATION_SMOKE_DATABASE_URL": (
            "postgresql+psycopg://ci-user@localhost/incubyte_migration_smoke"
        ),
        "DATABASE_URL": "postgresql+psycopg://dev-user@localhost/incubyte",
        "TEST_DATABASE_URL": "postgresql+psycopg://test-user@localhost/incubyte_test",
    }

    assert (
        resolve_database_url("migration-smoke", environ) == environ["MIGRATION_SMOKE_DATABASE_URL"]
    )


@pytest.mark.parametrize(
    ("target", "variable", "value"),
    [
        ("test", "TEST_DATABASE_URL", "postgresql+psycopg://u@localhost/incubyte"),
        (
            "migration-smoke",
            "MIGRATION_SMOKE_DATABASE_URL",
            "postgresql+psycopg://u@localhost/incubyte_test",
        ),
        (
            "migration-smoke",
            "MIGRATION_SMOKE_DATABASE_URL",
            "sqlite:///incubyte_migration_smoke",
        ),
    ],
)
def test_guarded_targets_reject_wrong_database_or_backend(target, variable, value):
    with pytest.raises(RuntimeError, match="Refusing"):
        resolve_database_url(target, {variable: value})


@pytest.mark.parametrize(
    ("target", "variable"),
    [("test", "TEST_DATABASE_URL"), ("migration-smoke", "MIGRATION_SMOKE_DATABASE_URL")],
)
def test_guarded_targets_require_their_own_url(target, variable):
    with pytest.raises(RuntimeError, match=variable):
        resolve_database_url(target, {})


def test_unknown_target_is_rejected():
    with pytest.raises(RuntimeError, match="ALEMBIC_DATABASE_TARGET"):
        resolve_database_url("production", {})
