import os

import app.models.booking  # noqa: F401
import app.models.event  # noqa: F401
import app.models.user  # noqa: F401
from alembic import context
from app.db.base import Base
from app.db.migration_targets import expected_database_name, resolve_database_url
from sqlalchemy import engine_from_config, pool

config = context.config


def database_url() -> str:
    target = os.environ.get("ALEMBIC_DATABASE_TARGET", "development")
    return resolve_database_url(target, os.environ)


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
        expected_database = expected_database_name(target)
        if expected_database is not None:
            actual_database = connection.exec_driver_sql("SELECT current_database()").scalar_one()
            if actual_database != expected_database:
                raise RuntimeError(
                    f"Refusing {target}-target migrations outside the {expected_database} database."
                )
            connection.commit()
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
