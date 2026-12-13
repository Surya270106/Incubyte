from collections.abc import Mapping

from sqlalchemy.engine import make_url

_GUARDED_TARGET_DATABASES = {
    "test": "incubyte_test",
    "migration-smoke": "incubyte_migration_smoke",
}


def expected_database_name(target: str) -> str | None:
    return _GUARDED_TARGET_DATABASES.get(target)


def resolve_database_url(target: str, environ: Mapping[str, str]) -> str:
    """Select an explicit Alembic URL and guard isolated targets by database name."""
    variables = {
        "development": "DATABASE_URL",
        "test": "TEST_DATABASE_URL",
        "migration-smoke": "MIGRATION_SMOKE_DATABASE_URL",
    }
    variable = variables.get(target)
    if variable is None:
        raise RuntimeError(
            "ALEMBIC_DATABASE_TARGET must be 'development', 'test', or 'migration-smoke'."
        )

    value = environ.get(variable)
    if not value:
        raise RuntimeError(f"{variable} is required for {target}-target migrations.")
    if target == "development":
        return value

    url = make_url(value)
    expected_name = _GUARDED_TARGET_DATABASES[target]
    if url.get_backend_name() != "postgresql" or url.database != expected_name:
        raise RuntimeError(
            f"Refusing {target}-target migrations outside the {expected_name} PostgreSQL database."
        )
    return value
