from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

_INSERT_EVENT = text(
    "INSERT INTO events ("
    "id, event_code, name, venue, category, starts_at, ticket_price, "
    "total_seats, available_seats, created_at, updated_at, deleted_at"
    ") VALUES ("
    ":id, :event_code, :name, :venue, :category, :starts_at, :ticket_price, "
    ":total_seats, :available_seats, :created_at, :updated_at, :deleted_at"
    ")"
)


def _event_values(**overrides):
    event_time = datetime(2030, 2, 14, 9, 0, tzinfo=UTC)
    values = {
        "id": uuid4(),
        "event_code": f"CONF-{uuid4().hex.upper()}",
        "name": "Engineering Conference",
        "venue": "Main Hall",
        "category": "Quantum-Poetry+Workshop",
        "starts_at": event_time,
        "ticket_price": Decimal("1200.00"),
        "total_seats": 250,
        "available_seats": 250,
        "created_at": event_time,
        "updated_at": event_time,
        "deleted_at": None,
    }
    values.update(overrides)
    return values


def _assert_event_table_exists(test_engine):
    assert inspect(test_engine).has_table("events"), (
        "Event persistence is missing: PostgreSQL table 'events' does not exist."
    )


def _assert_event_constraint_rejects(test_engine, values, expected_constraint_names):
    _assert_event_table_exists(test_engine)
    with pytest.raises(IntegrityError) as error:
        with test_engine.begin() as connection:
            connection.execute(_INSERT_EVENT, values)

    if isinstance(expected_constraint_names, str):
        expected_constraint_names = {expected_constraint_names}
    assert error.value.orig.diag.constraint_name in expected_constraint_names


def test_event_schema_matches_accepted_postgresql_columns(test_engine):
    _assert_event_table_exists(test_engine)
    expected = {
        "id": ("uuid", "NO"),
        "event_code": ("text", "NO"),
        "name": ("text", "NO"),
        "venue": ("text", "NO"),
        "category": ("text", "NO"),
        "starts_at": ("timestamp with time zone", "NO"),
        "ticket_price": ("numeric", "NO"),
        "total_seats": ("integer", "NO"),
        "available_seats": ("integer", "NO"),
        "created_at": ("timestamp with time zone", "NO"),
        "updated_at": ("timestamp with time zone", "NO"),
        "deleted_at": ("timestamp with time zone", "YES"),
    }
    with test_engine.connect() as connection:
        columns = connection.execute(
            text(
                "SELECT column_name, data_type, is_nullable, numeric_precision, numeric_scale "
                "FROM information_schema.columns "
                "WHERE table_schema = current_schema() AND table_name = 'events'"
            )
        ).mappings()
        actual = {row["column_name"]: row for row in columns}

    assert set(actual) == set(expected)
    for column_name, (data_type, nullable) in expected.items():
        assert actual[column_name]["data_type"] == data_type
        assert actual[column_name]["is_nullable"] == nullable

    assert actual["ticket_price"]["numeric_precision"] == 12
    assert actual["ticket_price"]["numeric_scale"] == 2


def test_event_persistence_round_trips_valid_record_in_postgresql(test_engine):
    _assert_event_table_exists(test_engine)
    from app.models.event import Event

    values = _event_values()
    with Session(test_engine) as session:
        session.add(Event(**values))
        session.flush()
        session.expire_all()
        event = session.scalar(select(Event).where(Event.id == values["id"]))

        assert event is not None
        assert event.id == values["id"]
        assert event.event_code == values["event_code"]
        assert event.name == values["name"]
        assert event.venue == values["venue"]
        assert event.category == values["category"]
        assert event.starts_at == values["starts_at"]
        assert event.starts_at.utcoffset() == values["starts_at"].utcoffset()
        assert event.ticket_price == Decimal("1200.00")
        assert event.total_seats == 250
        assert event.available_seats == 250
        assert event.created_at.tzinfo is not None
        assert event.updated_at.tzinfo is not None
        assert event.deleted_at is None
        session.rollback()


def test_evt_03_duplicate_canonical_event_code_is_rejected(test_engine):
    _assert_event_table_exists(test_engine)
    canonical_code = f"CONF-{uuid4().hex.upper()}"
    first = _event_values(event_code=canonical_code)
    duplicate = _event_values(event_code=canonical_code)

    with pytest.raises(IntegrityError) as error:
        with test_engine.begin() as connection:
            connection.execute(_INSERT_EVENT, first)
            connection.execute(_INSERT_EVENT, duplicate)

    assert error.value.orig.diag.constraint_name == "uq_events_event_code"


def test_evt_25_deleted_event_code_remains_reserved(test_engine):
    _assert_event_table_exists(test_engine)
    canonical_code = f"CONF-{uuid4().hex.upper()}"
    deleted_at = datetime(2030, 2, 15, 12, 0, tzinfo=UTC)
    archived = _event_values(event_code=canonical_code, deleted_at=deleted_at)
    active_duplicate = _event_values(event_code=canonical_code)

    with pytest.raises(IntegrityError) as error:
        with test_engine.begin() as connection:
            connection.execute(_INSERT_EVENT, archived)
            connection.execute(_INSERT_EVENT, active_duplicate)

    assert error.value.orig.diag.constraint_name == "uq_events_event_code"


@pytest.mark.parametrize(
    ("total_seats", "available_seats", "expected_constraint_names"),
    [
        pytest.param(0, 0, "ck_events_total_seats_positive", id="zero-total-seats"),
        pytest.param(
            -1,
            0,
            {
                "ck_events_total_seats_positive",
                "ck_events_available_seats_lte_total",
            },
            id="negative-total-seats",
        ),
    ],
)
def test_inv_08_total_capacity_must_be_positive(
    test_engine, total_seats, available_seats, expected_constraint_names
):
    _assert_event_constraint_rejects(
        test_engine,
        _event_values(total_seats=total_seats, available_seats=available_seats),
        expected_constraint_names,
    )


def test_inv_08_available_capacity_cannot_be_negative(test_engine):
    _assert_event_constraint_rejects(
        test_engine,
        _event_values(available_seats=-1),
        "ck_events_available_seats_nonnegative",
    )


def test_inv_08_zero_available_capacity_is_valid(test_engine):
    _assert_event_table_exists(test_engine)
    values = _event_values(available_seats=0)
    with test_engine.begin() as connection:
        connection.execute(_INSERT_EVENT, values)
        available_seats = connection.scalar(
            text("SELECT available_seats FROM events WHERE id = :id"),
            {"id": values["id"]},
        )

        assert available_seats == 0
        connection.execute(text("DELETE FROM events WHERE id = :id"), {"id": values["id"]})


def test_inv_08_available_capacity_cannot_exceed_total_capacity(test_engine):
    _assert_event_constraint_rejects(
        test_engine,
        _event_values(total_seats=10, available_seats=11),
        "ck_events_available_seats_lte_total",
    )


def test_evt_19_ticket_price_cannot_be_negative(test_engine):
    _assert_event_constraint_rejects(
        test_engine,
        _event_values(ticket_price=Decimal("-0.01")),
        "ck_events_ticket_price_nonnegative",
    )


@pytest.mark.parametrize(
    ("column", "value", "constraint_name"),
    [
        pytest.param("name", "", "ck_events_name_nonempty", id="empty-name"),
        pytest.param("name", " \t\n ", "ck_events_name_nonempty", id="blank-name"),
        pytest.param("venue", "", "ck_events_venue_nonempty", id="empty-venue"),
        pytest.param("venue", " \t\n ", "ck_events_venue_nonempty", id="blank-venue"),
        pytest.param("category", "", "ck_events_category_nonempty", id="empty-category"),
        pytest.param("category", " \t\n ", "ck_events_category_nonempty", id="blank-category"),
    ],
)
def test_event_required_text_columns_reject_empty_or_whitespace(
    test_engine, column, value, constraint_name
):
    _assert_event_constraint_rejects(
        test_engine,
        _event_values(**{column: value}),
        constraint_name,
    )
