"""Assert the isolated CI database is empty or migrated to the expected schema."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.db.migration_targets import resolve_database_url  # noqa: E402

EXPECTED_REVISION = "0003_create_bookings"
EXPECTED_TABLES = {"alembic_version", "users", "events", "bookings"}
EXPECTED_CHECKS = {
    "users": {"ck_users_name_nonempty", "ck_users_role"},
    "events": {
        "ck_events_name_nonempty",
        "ck_events_venue_nonempty",
        "ck_events_category_nonempty",
        "ck_events_ticket_price_nonnegative",
        "ck_events_total_seats_positive",
        "ck_events_available_seats_nonnegative",
        "ck_events_available_seats_lte_total",
    },
    "bookings": {
        "ck_bookings_tickets_positive",
        "ck_bookings_ticket_price_nonnegative",
        "ck_bookings_total_price_nonnegative",
        "ck_bookings_status_valid",
    },
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def _user_tables(connection) -> set[tuple[str, str]]:
    rows = connection.execute(
        text(
            "SELECT table_schema, table_name FROM information_schema.tables "
            "WHERE table_schema NOT IN ('pg_catalog', 'information_schema')"
        )
    ).all()
    return {(schema, table) for schema, table in rows}


def verify_empty(connection) -> None:
    tables = _user_tables(connection)
    require(not tables, f"Expected a clean database schema, found tables: {sorted(tables)}")
    print("PASS: migration smoke database has no application tables.")


def verify_migrated(connection, inspector) -> None:
    tables = _user_tables(connection)
    expected_tables = {("public", table) for table in EXPECTED_TABLES}
    require(tables == expected_tables, f"Unexpected migrated tables: {sorted(tables)}")

    config = Config(str(ROOT / "backend" / "alembic.ini"))
    script = ScriptDirectory.from_config(config)
    require(script.get_heads() == [EXPECTED_REVISION], "Expected exactly one Alembic head.")
    chain: list[str] = []
    revision = script.get_revision(EXPECTED_REVISION)
    while revision is not None:
        chain.append(revision.revision)
        revision = script.get_revision(revision.down_revision) if revision.down_revision else None
    require(
        chain == ["0003_create_bookings", "0002_create_events", "0001_create_users"],
        f"Unexpected migration chain: {chain}",
    )

    applied = connection.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
    require(applied == [EXPECTED_REVISION], f"Unexpected Alembic revision rows: {applied}")

    for table, expected_names in EXPECTED_CHECKS.items():
        actual_names = {item["name"] for item in inspector.get_check_constraints(table)}
        require(
            expected_names <= actual_names,
            f"Missing {table} check constraints: {sorted(expected_names - actual_names)}",
        )
        require(
            bool(inspector.get_pk_constraint(table).get("constrained_columns")),
            f"{table} has no primary key.",
        )

    expected_uniques = {"users": "uq_users_email", "events": "uq_events_event_code"}
    for table, name in expected_uniques.items():
        actual_names = {item["name"] for item in inspector.get_unique_constraints(table)}
        require(name in actual_names, f"Missing unique constraint {name}.")

    booking_foreign_keys = inspector.get_foreign_keys("bookings")
    expected_foreign_keys = {("user_id", "users"), ("event_id", "events")}
    actual_foreign_keys = {
        (item["constrained_columns"][0], item["referred_table"])
        for item in booking_foreign_keys
        if item["options"].get("ondelete", "").upper() == "RESTRICT"
    }
    require(
        expected_foreign_keys <= actual_foreign_keys,
        "Booking foreign keys must reference users and events with RESTRICT.",
    )

    booking_indexes = {item["name"] for item in inspector.get_indexes("bookings")}
    require(
        {"ix_bookings_user_booked_at_id", "ix_bookings_event_id"} <= booking_indexes,
        "Missing expected booking indexes.",
    )
    print(
        f"PASS: migration smoke database is at {EXPECTED_REVISION} with required schema constraints."
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("empty", "migrated"))
    stage = parser.parse_args().stage

    url = resolve_database_url("migration-smoke", os.environ)
    parsed_url = make_url(url)
    require(
        parsed_url.database == "incubyte_migration_smoke",
        "Refusing to verify a database outside incubyte_migration_smoke.",
    )
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            actual_database = connection.scalar(text("SELECT current_database()"))
            require(
                actual_database == "incubyte_migration_smoke",
                "Connected database is not incubyte_migration_smoke.",
            )
            inspector = inspect(connection)
            if stage == "empty":
                verify_empty(connection)
            else:
                verify_migrated(connection, inspector)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
