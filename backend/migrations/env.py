import os

import app.models.user  # noqa: F401
from alembic import context
from app.db.base import Base
from sqlalchemy import engine_from_config, pool
from sqlalchemy.engine import make_url

config = context.config


def database_url() -> str:
    target = os.environ.get("ALEMBIC_DATABASE_TARGET", "development")
    if target == "test":
        value = os.environ.get("TEST_DATABASE_URL")
        if not value:
            raise RuntimeError("TEST_DATABASE_URL is required for test-target migrations.")
        url = make_url(value)
        if url.get_backend_name() != "postgresql" or url.database != "incubyte_test":
            raise RuntimeError(
                "Refusing test-target migrations outside the incubyte_test PostgreSQL database."
            )
        return value
    if target != "development":
        raise RuntimeError("ALEMBIC_DATABASE_TARGET must be 'development' or 'test'.")
    value = os.environ.get("DATABASE_URL")
    if not value:
        raise RuntimeError("DATABASE_URL is required for development-target migrations.")
    return value


target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    target = os.environ.get("ALEMBIC_DATABASE_TARGET", "development")
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = database_url()
    connectable = engine_from_config(configuration, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        if target == "test":
            actual_database = connection.exec_driver_sql("SELECT current_database()").scalar_one()
            if actual_database != "incubyte_test":
                raise RuntimeError(
                    "Refusing test-target migrations outside the incubyte_test database."
                )
            connection.commit()
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
