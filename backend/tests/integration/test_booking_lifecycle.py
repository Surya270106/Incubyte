from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from app.core.password import hash_password
from app.core.tokens import create_access_token
from app.models.booking import Booking
from app.models.event import Event
from app.models.user import User
from sqlalchemy import CheckConstraint, func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


@pytest.fixture
def booking_jwt_environment(monkeypatch):
    values = {
        "JWT_SECRET": uuid4().hex + uuid4().hex,
        "JWT_ISSUER": "incubyte-booking-test-issuer",
        "JWT_AUDIENCE": "incubyte-booking-test-audience",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return values


def _table_ids(connection, table_name: str) -> set[UUID]:
    if not inspect(connection).has_table(table_name):
        return set()
    return set(connection.scalars(text(f'SELECT id FROM "{table_name}"')))


@pytest.fixture(autouse=True)
def clean_booking_test_records(test_engine):
    with test_engine.connect() as connection:
        original_bookings = _table_ids(connection, "bookings")
        original_events = _table_ids(connection, "events")
        original_users = _table_ids(connection, "users")
    yield
    with test_engine.connect() as connection:
        new_bookings = _table_ids(connection, "bookings") - original_bookings
        new_events = _table_ids(connection, "events") - original_events
        new_users = _table_ids(connection, "users") - original_users
    with test_engine.begin() as connection:
        if new_bookings:
            connection.execute(
                text("DELETE FROM bookings WHERE id = ANY(:ids)"), {"ids": list(new_bookings)}
            )
        if new_events:
            connection.execute(
                text("DELETE FROM events WHERE id = ANY(:ids)"), {"ids": list(new_events)}
            )
        if new_users:
            connection.execute(
                text("DELETE FROM users WHERE id = ANY(:ids)"), {"ids": list(new_users)}
            )


@pytest.fixture
def booking_user_factory(test_engine, booking_jwt_environment):
    def create_user(role: str = "user") -> tuple[UUID, str]:
        with Session(test_engine) as session:
            user = User(
                name="Booking Test User",
                email=f"booking-{uuid4().hex}@example.com",
                password_hash=hash_password("booking-test-password-long-enough"),
                role=role,
            )
            session.add(user)
            session.commit()
            session.refresh(user)
            return user.id, create_access_token(user.id)

    return create_user


@pytest.fixture
def booking_event_factory(test_engine):
    def create_event(**overrides) -> Event:
        values = {
            "id": uuid4(),
            "event_code": f"BOOK-{uuid4().hex.upper()}",
            "name": "Transactional Booking Event",
            "venue": "Database Hall",
            "category": "concurrency test",
            "starts_at": datetime(2099, 2, 14, 9, 0, tzinfo=UTC),
            "ticket_price": Decimal("42.50"),
            "total_seats": 20,
            "available_seats": 20,
            "deleted_at": None,
        }
        values.update(overrides)
        with Session(test_engine) as session:
            event = Event(**values)
            session.add(event)
            session.commit()
            session.refresh(event)
            return event

    return create_event


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _now(test_engine) -> datetime:
    with test_engine.connect() as connection:
        value = connection.scalar(select(func.clock_timestamp()))
    assert value is not None
    return value


def _event(test_engine, event_id: UUID) -> Event | None:
    with Session(test_engine) as session:
        return session.get(Event, event_id)


def _event_state(event: Event) -> tuple[object, ...]:
    return (
        event.event_code,
        event.name,
        event.venue,
        event.category,
        event.starts_at,
        event.ticket_price,
        event.total_seats,
        event.available_seats,
        event.deleted_at,
    )


def _booking_count(
    test_engine, *, event_id: UUID | None = None, user_id: UUID | None = None
) -> int:
    conditions = []
    parameters: dict[str, UUID] = {}
    if event_id is not None:
        conditions.append("event_id = :event_id")
        parameters["event_id"] = event_id
    if user_id is not None:
        conditions.append("user_id = :user_id")
        parameters["user_id"] = user_id
    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    with test_engine.connect() as connection:
        return connection.scalar(text(f"SELECT count(*) FROM bookings {where_clause}"), parameters)


def _booking_row(test_engine, booking_id: UUID):
    with test_engine.connect() as connection:
        return (
            connection.execute(
                text(
                    "SELECT id, user_id, event_id, tickets, ticket_price_at_booking, total_price, "
                    "booked_at, status FROM bookings WHERE id = :id"
                ),
                {"id": booking_id},
            )
            .mappings()
            .one_or_none()
        )


def _book(client, event_id: UUID, token: str, tickets: object = 1):
    return client.post(
        f"/api/events/{event_id}/book", headers=_headers(token), json={"tickets": tickets}
    )


def _concurrent_calls(calls):
    barrier = Barrier(len(calls))

    def run(call):
        barrier.wait(timeout=20)
        return call()

    with ThreadPoolExecutor(max_workers=len(calls)) as executor:
        return list(executor.map(run, calls))


def test_booking_migration_schema_and_restrictive_foreign_keys(test_engine):
    assert inspect(test_engine).has_table("bookings"), "Booking migration is missing."
    with test_engine.connect() as connection:
        columns = connection.execute(
            text(
                "SELECT column_name, data_type, is_nullable, numeric_precision, numeric_scale, "
                "column_default "
                "FROM information_schema.columns WHERE table_schema = current_schema() "
                "AND table_name = 'bookings'"
            )
        ).mappings()
        actual = {row["column_name"]: row for row in columns}
        foreign_keys = connection.execute(
            text(
                "SELECT conname, confdeltype FROM pg_constraint "
                "WHERE conrelid = 'bookings'::regclass AND contype = 'f'"
            )
        ).all()
        checks = connection.execute(
            text(
                "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
                "WHERE conrelid = 'bookings'::regclass AND contype = 'c'"
            )
        ).all()

    assert set(Booking.__table__.columns.keys()) == set(actual)
    for name, model_column in Booking.__table__.columns.items():
        assert (actual[name]["is_nullable"] == "YES") is model_column.nullable
    assert all(row["is_nullable"] == "NO" for row in actual.values())
    assert set(actual) == {
        "id",
        "user_id",
        "event_id",
        "tickets",
        "ticket_price_at_booking",
        "total_price",
        "booked_at",
        "status",
    }
    assert actual["id"]["data_type"] == "uuid"
    assert actual["tickets"]["data_type"] == "integer"
    assert actual["booked_at"]["data_type"] == "timestamp with time zone"
    assert actual["booked_at"]["column_default"] is not None
    assert "confirmed" in actual["status"]["column_default"]
    for name in ("ticket_price_at_booking", "total_price"):
        assert actual[name]["data_type"] == "numeric"
        assert actual[name]["numeric_precision"] == 12
        assert actual[name]["numeric_scale"] == 2
    assert len(foreign_keys) == 2
    assert all(delete_action == "r" for _, delete_action in foreign_keys)
    assert all(
        foreign_key.ondelete == "RESTRICT"
        for foreign_key in Booking.__table__.foreign_key_constraints
    )
    database_checks = {name: definition for name, definition in checks}
    model_checks = {
        constraint.name
        for constraint in Booking.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert set(database_checks) == model_checks
    assert any("tickets > 0" in check for check in database_checks.values())
    assert any("confirmed" in check and "cancelled" in check for check in database_checks.values())
    assert any("ticket_price_at_booking >=" in check for check in database_checks.values())
    assert any("total_price >=" in check for check in database_checks.values())


def test_parallel_test_sessions_use_independent_postgresql_connections(test_engine):
    ready = Barrier(2)

    def connection_pid() -> int:
        with Session(test_engine) as session:
            pid = session.scalar(select(func.pg_backend_pid()))
            assert pid is not None
            ready.wait(timeout=10)
            session.scalar(select(func.pg_sleep(0.05)))
            return pid

    with ThreadPoolExecutor(max_workers=2) as executor:
        backend_pids = list(executor.map(lambda _index: connection_pid(), range(2)))

    assert len(set(backend_pids)) == 2


def test_booking_foreign_keys_restrict_user_and_event_deletion(
    client, booking_user_factory, booking_event_factory, test_engine
):
    user_id, token = booking_user_factory()
    event = booking_event_factory()
    booking = _book(client, event.id, token).json()

    with pytest.raises(IntegrityError) as event_error:
        with test_engine.begin() as connection:
            connection.execute(text("DELETE FROM events WHERE id = :id"), {"id": event.id})
    with pytest.raises(IntegrityError) as user_error:
        with test_engine.begin() as connection:
            connection.execute(text("DELETE FROM users WHERE id = :id"), {"id": user_id})

    assert event_error.value.orig.diag.constraint_name == "bookings_event_id_fkey"
    assert user_error.value.orig.diag.constraint_name == "bookings_user_id_fkey"
    assert _booking_row(test_engine, UUID(booking["id"])) is not None
    assert _event(test_engine, event.id) is not None


@pytest.mark.parametrize(
    ("field", "value", "constraint_name"),
    [
        pytest.param("tickets", 0, "ck_bookings_tickets_positive", id="zero-tickets"),
        pytest.param("status", "pending", "ck_bookings_status_valid", id="invalid-status"),
        pytest.param(
            "ticket_price_at_booking",
            Decimal("-0.01"),
            "ck_bookings_ticket_price_nonnegative",
            id="negative-snapshot",
        ),
        pytest.param(
            "total_price",
            Decimal("-0.01"),
            "ck_bookings_total_price_nonnegative",
            id="negative-total",
        ),
    ],
)
def test_booking_database_constraints_reject_invalid_values(
    test_engine, booking_user_factory, booking_event_factory, field, value, constraint_name
):
    user_id, _ = booking_user_factory()
    event = booking_event_factory()
    values: dict[str, object] = {
        "id": uuid4(),
        "user_id": user_id,
        "event_id": event.id,
        "tickets": 1,
        "ticket_price_at_booking": Decimal("42.50"),
        "total_price": Decimal("42.50"),
        "status": "confirmed",
    }
    values[field] = value

    with pytest.raises(IntegrityError) as error:
        with test_engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO bookings "
                    "(id, user_id, event_id, tickets, ticket_price_at_booking, total_price, status) "
                    "VALUES (:id, :user_id, :event_id, :tickets, :ticket_price_at_booking, "
                    ":total_price, :status)"
                ),
                values,
            )

    assert error.value.orig.diag.constraint_name == constraint_name


def test_book_01_book_02_persists_decimal_snapshot_and_decrements_inventory(
    client, booking_user_factory, booking_event_factory, test_engine
):
    user_id, token = booking_user_factory()
    event = booking_event_factory(ticket_price=Decimal("13.25"), total_seats=8, available_seats=8)

    response = _book(client, event.id, token, tickets=3)

    assert response.status_code == 201
    result = response.json()
    assert result["user_id"] == str(user_id)
    assert result["event_id"] == str(event.id)
    assert result["tickets"] == 3
    assert result["ticket_price_at_booking"] == "13.25"
    assert result["total_price"] == "39.75"
    assert result["currency_code"] == "INR"
    assert result["status"] == "confirmed"
    assert result["event"]["event_code"] == event.event_code
    assert result["booked_at"]
    persisted = _booking_row(test_engine, UUID(result["id"]))
    assert persisted is not None
    assert persisted["ticket_price_at_booking"] == Decimal("13.25")
    assert persisted["total_price"] == Decimal("39.75")
    assert persisted["status"] == "confirmed"
    updated_event = _event(test_engine, event.id)
    assert updated_event is not None and updated_event.available_seats == 5


@pytest.mark.parametrize(
    "tickets",
    [
        pytest.param(0, id="zero"),
        pytest.param(-1, id="negative"),
        pytest.param(1.5, id="fractional"),
        pytest.param("2", id="string"),
        pytest.param(True, id="boolean"),
    ],
)
def test_book_03_through_06_rejects_non_positive_or_non_integer_tickets(
    client, booking_user_factory, booking_event_factory, test_engine, tickets
):
    _, token = booking_user_factory()
    event = booking_event_factory(total_seats=5, available_seats=5)

    response = _book(client, event.id, token, tickets=tickets)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert _booking_count(test_engine, event_id=event.id) == 0
    persisted = _event(test_engine, event.id)
    assert persisted is not None and persisted.available_seats == 5


def test_book_13_rejects_client_supplied_price_and_total(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, token = booking_user_factory()
    event = booking_event_factory()

    response = client.post(
        f"/api/events/{event.id}/book",
        headers=_headers(token),
        json={"tickets": 1, "ticket_price": "0.01", "total_price": "0.01"},
    )

    assert response.status_code == 422
    assert _booking_count(test_engine, event_id=event.id) == 0
    persisted = _event(test_engine, event.id)
    assert persisted is not None
    assert persisted.ticket_price == Decimal("42.50")
    assert persisted.available_seats == 20


def test_book_07_book_08_insufficient_or_sold_out_returns_conflict_without_mutation(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, token = booking_user_factory()
    one_seat = booking_event_factory(total_seats=1, available_seats=1)
    sold_out = booking_event_factory(total_seats=3, available_seats=0)

    too_many = _book(client, one_seat.id, token, tickets=2)
    none_left = _book(client, sold_out.id, token, tickets=1)

    assert too_many.status_code == none_left.status_code == 409
    assert too_many.json()["error"]["code"] == "INSUFFICIENT_SEATS"
    assert none_left.json()["error"]["code"] == "INSUFFICIENT_SEATS"
    assert _booking_count(test_engine, event_id=one_seat.id) == 0
    assert _booking_count(test_engine, event_id=sold_out.id) == 0
    assert _event(test_engine, one_seat.id).available_seats == 1
    assert _event(test_engine, sold_out.id).available_seats == 0


def test_book_09_missing_or_deleted_event_returns_404(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, token = booking_user_factory()
    deleted = booking_event_factory(deleted_at=_now(test_engine))

    missing = _book(client, uuid4(), token)
    archived = _book(client, deleted.id, token)

    assert missing.status_code == archived.status_code == 404
    assert _booking_count(test_engine, event_id=deleted.id) == 0
    assert _event(test_engine, deleted.id).available_seats == 20


@pytest.mark.parametrize("start_kind", ["past", "exact"])
def test_book_10_book_11_rejects_started_or_exact_start_time(
    client,
    booking_user_factory,
    booking_event_factory,
    test_engine,
    start_kind,
    freeze_database_clock,
):
    _, token = booking_user_factory()
    now = _now(test_engine)
    start = now - timedelta(seconds=1) if start_kind == "past" else now
    event = booking_event_factory(starts_at=start)
    clock_calls = freeze_database_clock(start) if start_kind == "exact" else None

    response = _book(client, event.id, token)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_ALREADY_STARTED"
    assert _booking_count(test_engine, event_id=event.id) == 0
    assert _event(test_engine, event.id).available_seats == 20
    if clock_calls is not None:
        assert clock_calls == [start]


def test_book_12_requires_authentication(client, booking_event_factory, test_engine):
    event = booking_event_factory()

    response = client.post(f"/api/events/{event.id}/book", json={"tickets": 1})

    assert response.status_code == 401
    assert _booking_count(test_engine, event_id=event.id) == 0
    persisted = _event(test_engine, event.id)
    assert persisted is not None and persisted.available_seats == 20


def test_book_19_admin_can_book_as_an_authenticated_customer(
    client, booking_user_factory, booking_event_factory, test_engine
):
    admin_id, token = booking_user_factory("admin")
    event = booking_event_factory(total_seats=3, available_seats=3)

    response = _book(client, event.id, token, tickets=2)

    assert response.status_code == 201
    assert response.json()["user_id"] == str(admin_id)
    assert _event(test_engine, event.id).available_seats == 1


def test_book_20_separate_posts_create_distinct_bookings(
    client, booking_user_factory, booking_event_factory, test_engine
):
    user_id, token = booking_user_factory()
    event = booking_event_factory(total_seats=3, available_seats=3)

    first = _book(client, event.id, token)
    second = _book(client, event.id, token)

    assert first.status_code == second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert _booking_count(test_engine, event_id=event.id, user_id=user_id) == 2
    assert _event(test_engine, event.id).available_seats == 1


def test_book_14_event_price_update_preserves_existing_booking_snapshot(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, token = booking_user_factory()
    _, admin_token = booking_user_factory("admin")
    event = booking_event_factory(ticket_price=Decimal("15.75"))
    booking_response = _book(client, event.id, token, tickets=2)
    booking_id = UUID(booking_response.json()["id"])
    update = client.put(
        f"/api/events/{event.id}",
        headers=_headers(admin_token),
        json={
            "event_code": event.event_code,
            "name": event.name,
            "venue": event.venue,
            "category": event.category,
            "starts_at": event.starts_at.isoformat(),
            "ticket_price": "30.00",
        },
    )

    assert booking_response.status_code == 201
    assert update.status_code == 200
    persisted = _booking_row(test_engine, booking_id)
    assert persisted is not None
    assert persisted["ticket_price_at_booking"] == Decimal("15.75")
    assert persisted["total_price"] == Decimal("31.50")
    assert _event(test_engine, event.id).ticket_price == Decimal("30.00")


def test_book_15_insert_failure_rolls_back_tentative_inventory_decrement(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, token = booking_user_factory()
    event = booking_event_factory(total_seats=4, available_seats=4)
    function_name = f"fail_booking_insert_{uuid4().hex}"
    trigger_name = f"fail_booking_insert_trigger_{uuid4().hex}"
    with test_engine.begin() as connection:
        connection.exec_driver_sql(
            f'CREATE FUNCTION "{function_name}"() RETURNS trigger AS $$ '
            "BEGIN RAISE EXCEPTION 'booking insert intentionally failed'; END; "
            "$$ LANGUAGE plpgsql"
        )
        connection.exec_driver_sql(
            f'CREATE TRIGGER "{trigger_name}" BEFORE INSERT ON bookings '
            f'FOR EACH ROW EXECUTE FUNCTION "{function_name}"()'
        )

    try:
        response = _book(client, event.id, token, tickets=2)
    finally:
        with test_engine.begin() as connection:
            connection.exec_driver_sql(f'DROP TRIGGER IF EXISTS "{trigger_name}" ON bookings')
            connection.exec_driver_sql(f'DROP FUNCTION IF EXISTS "{function_name}"()')

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert _booking_count(test_engine, event_id=event.id) == 0
    assert _event(test_engine, event.id).available_seats == 4


def test_cancel_failure_rolls_back_booking_status_and_inventory(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, token = booking_user_factory()
    event = booking_event_factory(total_seats=5, available_seats=5)
    booking = _book(client, event.id, token, tickets=2).json()
    function_name = f"fail_cancellation_event_update_{uuid4().hex}"
    trigger_name = f"fail_cancellation_event_trigger_{uuid4().hex}"
    with test_engine.begin() as connection:
        connection.exec_driver_sql(
            f'CREATE FUNCTION "{function_name}"() RETURNS trigger AS $$ '
            "BEGIN IF NEW.available_seats > OLD.available_seats THEN "
            "RAISE EXCEPTION 'cancellation restoration intentionally failed'; "
            "END IF; RETURN NEW; END; $$ LANGUAGE plpgsql"
        )
        connection.exec_driver_sql(
            f'CREATE TRIGGER "{trigger_name}" BEFORE UPDATE ON events '
            f'FOR EACH ROW EXECUTE FUNCTION "{function_name}"()'
        )

    try:
        response = client.post(f"/api/bookings/{booking['id']}/cancel", headers=_headers(token))
    finally:
        with test_engine.begin() as connection:
            connection.exec_driver_sql(f'DROP TRIGGER IF EXISTS "{trigger_name}" ON events')
            connection.exec_driver_sql(f'DROP FUNCTION IF EXISTS "{function_name}"()')

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
    persisted_booking = _booking_row(test_engine, UUID(booking["id"]))
    assert persisted_booking is not None and persisted_booking["status"] == "confirmed"
    persisted_event = _event(test_engine, event.id)
    assert persisted_event is not None and persisted_event.available_seats == 3


def test_booking_history_is_owner_scoped_includes_cancelled_and_is_paginated(
    client, booking_user_factory, booking_event_factory, test_engine
):
    owner_id, owner_token = booking_user_factory()
    other_id, other_token = booking_user_factory()
    events = [booking_event_factory() for _ in range(3)]
    created = [_book(client, event.id, owner_token) for event in events[:2]]
    hidden_owner_booking = _book(client, events[2].id, other_token)
    cancel = client.post(
        f"/api/bookings/{created[0].json()['id']}/cancel", headers=_headers(owner_token)
    )
    first_page = client.get(
        "/api/bookings/me", headers=_headers(owner_token), params={"page": 1, "page_size": 1}
    )
    second_page = client.get(
        "/api/bookings/me", headers=_headers(owner_token), params={"page": 2, "page_size": 1}
    )
    all_other = client.get("/api/bookings/me", headers=_headers(other_token))

    assert cancel.status_code == 200
    assert first_page.status_code == second_page.status_code == all_other.status_code == 200
    assert first_page.json()["total"] == second_page.json()["total"] == 2
    booking_ids = {
        first_page.json()["items"][0]["id"],
        second_page.json()["items"][0]["id"],
    }
    assert booking_ids == {item.json()["id"] for item in created}
    history = client.get("/api/bookings/me", headers=_headers(owner_token)).json()
    statuses = {item["id"]: item["status"] for item in history["items"]}
    assert "cancelled" in statuses.values() and "confirmed" in statuses.values()
    assert all(item["user_id"] == str(owner_id) for item in history["items"])
    assert all("ticket_price_at_booking" in item and "event" in item for item in history["items"])
    assert all(item["user_id"] == str(other_id) for item in all_other.json()["items"])
    assert hidden_owner_booking.status_code == 201
    expected_history = sorted(
        (response.json() for response in created),
        key=lambda item: (item["booked_at"], item["id"]),
        reverse=True,
    )
    assert [item["id"] for item in history["items"]] == [item["id"] for item in expected_history]


def test_booking_history_requires_authentication(client):
    response = client.get("/api/bookings/me")
    assert response.status_code == 401


def test_cancel_01_cancel_08_restores_exact_multi_ticket_quantity(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, token = booking_user_factory()
    event = booking_event_factory(total_seats=9, available_seats=9)
    booking = _book(client, event.id, token, tickets=4).json()

    response = client.post(f"/api/bookings/{booking['id']}/cancel", headers=_headers(token))

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["tickets"] == 4
    assert response.json()["ticket_price_at_booking"] == "42.50"
    assert response.json()["total_price"] == "170.00"
    persisted = _booking_row(test_engine, UUID(booking["id"]))
    assert persisted is not None and persisted["status"] == "cancelled"
    assert _event(test_engine, event.id).available_seats == 9


def test_cancel_02_different_user_and_non_owner_admin_get_404(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, owner_token = booking_user_factory()
    _, other_token = booking_user_factory()
    _, admin_token = booking_user_factory("admin")
    event = booking_event_factory(total_seats=5, available_seats=5)
    booking = _book(client, event.id, owner_token, tickets=2).json()

    other = client.post(f"/api/bookings/{booking['id']}/cancel", headers=_headers(other_token))
    admin = client.post(f"/api/bookings/{booking['id']}/cancel", headers=_headers(admin_token))

    assert other.status_code == admin.status_code == 404
    assert other.json()["error"]["code"] == admin.json()["error"]["code"] == "BOOKING_NOT_FOUND"
    persisted = _booking_row(test_engine, UUID(booking["id"]))
    assert persisted is not None and persisted["status"] == "confirmed"
    assert _event(test_engine, event.id).available_seats == 3


def test_cancel_03_second_cancel_returns_conflict_without_double_restore(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, token = booking_user_factory()
    event = booking_event_factory(total_seats=4, available_seats=4)
    booking = _book(client, event.id, token, tickets=2).json()
    first = client.post(f"/api/bookings/{booking['id']}/cancel", headers=_headers(token))
    second = client.post(f"/api/bookings/{booking['id']}/cancel", headers=_headers(token))

    assert first.status_code == 200
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "BOOKING_ALREADY_CANCELLED"
    assert _event(test_engine, event.id).available_seats == 4
    persisted = _booking_row(test_engine, UUID(booking["id"]))
    assert persisted is not None and persisted["status"] == "cancelled"


@pytest.mark.parametrize("start_kind", ["past", "exact"])
def test_cancel_04_cancel_05_rejects_after_or_at_event_start(
    client,
    booking_user_factory,
    booking_event_factory,
    test_engine,
    start_kind,
    freeze_database_clock,
):
    _, token = booking_user_factory()
    event = booking_event_factory(total_seats=2, available_seats=2)
    booking = _book(client, event.id, token).json()
    now = _now(test_engine)
    start = now - timedelta(seconds=1) if start_kind == "past" else now
    with test_engine.begin() as connection:
        connection.execute(
            text("UPDATE events SET starts_at = :start WHERE id = :id"),
            {"start": start, "id": event.id},
        )
    clock_calls = freeze_database_clock(start) if start_kind == "exact" else None

    response = client.post(f"/api/bookings/{booking['id']}/cancel", headers=_headers(token))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_ALREADY_STARTED"
    assert _booking_row(test_engine, UUID(booking["id"]))["status"] == "confirmed"
    assert _event(test_engine, event.id).available_seats == 1
    if clock_calls is not None:
        assert clock_calls == [start]


def test_cancel_06_requires_authentication(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, token = booking_user_factory()
    event = booking_event_factory()
    booking = _book(client, event.id, token).json()
    response = client.post(f"/api/bookings/{booking['id']}/cancel")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_FAILED"
    persisted = _booking_row(test_engine, UUID(booking["id"]))
    assert persisted is not None and persisted["status"] == "confirmed"
    assert _event(test_engine, event.id).available_seats == 19


def test_cancel_09_price_snapshot_survives_price_change_and_cancel(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, token = booking_user_factory()
    event = booking_event_factory(ticket_price=Decimal("6.25"), total_seats=3, available_seats=3)
    booking = _book(client, event.id, token, tickets=2).json()
    with test_engine.begin() as connection:
        connection.execute(
            text("UPDATE events SET ticket_price = 99.99 WHERE id = :id"), {"id": event.id}
        )

    response = client.post(f"/api/bookings/{booking['id']}/cancel", headers=_headers(token))

    assert response.status_code == 200
    assert response.json()["ticket_price_at_booking"] == "6.25"
    assert response.json()["total_price"] == "12.50"
    assert _event(test_engine, event.id).available_seats == 3


def test_cancel_10_owner_can_cancel_booking_after_event_soft_delete(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, owner_token = booking_user_factory()
    _, admin_token = booking_user_factory("admin")
    event = booking_event_factory(total_seats=4, available_seats=4)
    booking = _book(client, event.id, owner_token, tickets=2).json()
    deleted = client.delete(f"/api/events/{event.id}", headers=_headers(admin_token))

    response = client.post(f"/api/bookings/{booking['id']}/cancel", headers=_headers(owner_token))

    assert deleted.status_code == 204
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    persisted = _event(test_engine, event.id)
    assert persisted is not None and persisted.deleted_at is not None
    assert persisted.available_seats == 4
    history = client.get("/api/bookings/me", headers=_headers(owner_token))
    assert history.status_code == 200
    assert [item["id"] for item in history.json()["items"]] == [booking["id"]]


def test_evt_21_start_time_is_locked_by_confirmed_booking(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, token = booking_user_factory()
    _, admin_token = booking_user_factory("admin")
    event = booking_event_factory()
    assert _book(client, event.id, token).status_code == 201
    before = _event(test_engine, event.id)
    assert before is not None
    response = client.put(
        f"/api/events/{event.id}",
        headers=_headers(admin_token),
        json={
            "event_code": event.event_code,
            "name": "Changed with booking",
            "venue": event.venue,
            "category": event.category,
            "starts_at": "2030-01-01T00:00:00Z",
            "ticket_price": "55.00",
        },
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_START_TIME_LOCKED"
    after = _event(test_engine, event.id)
    assert after is not None and _event_state(after) == _event_state(before)


def test_evt_22_start_time_is_locked_by_cancelled_booking_history(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, token = booking_user_factory()
    _, admin_token = booking_user_factory("admin")
    event = booking_event_factory()
    booking = _book(client, event.id, token).json()
    assert (
        client.post(f"/api/bookings/{booking['id']}/cancel", headers=_headers(token)).status_code
        == 200
    )
    before = _event(test_engine, event.id)
    assert before is not None
    response = client.put(
        f"/api/events/{event.id}",
        headers=_headers(admin_token),
        json={
            "event_code": event.event_code,
            "name": event.name,
            "venue": event.venue,
            "category": event.category,
            "starts_at": "2030-01-01T00:00:00Z",
            "ticket_price": "42.50",
        },
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_START_TIME_LOCKED"
    after = _event(test_engine, event.id)
    assert after is not None and _event_state(after) == _event_state(before)


def test_evt_30_update_booking_race_serializes_on_event_row(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, user_token = booking_user_factory()
    _, admin_token = booking_user_factory("admin")
    event = booking_event_factory(total_seats=1, available_seats=1)
    update_body = {
        "event_code": event.event_code,
        "name": event.name,
        "venue": event.venue,
        "category": event.category,
        "starts_at": "2000-01-01T00:00:00Z",
        "ticket_price": "42.50",
    }
    calls = [
        lambda: client.put(
            f"/api/events/{event.id}", headers=_headers(admin_token), json=update_body
        ),
        lambda: _book(client, event.id, user_token),
    ]

    update, booking = _concurrent_calls(calls)

    assert (update.status_code, booking.status_code) in {(200, 409), (409, 201)}
    persisted = _event(test_engine, event.id)
    assert persisted is not None
    if update.status_code == 200:
        assert persisted.starts_at < _now(test_engine)
        assert persisted.available_seats == 1
        assert _booking_count(test_engine, event_id=event.id) == 0
        assert booking.json()["error"]["code"] == "EVENT_ALREADY_STARTED"
    else:
        assert persisted.starts_at > _now(test_engine)
        assert persisted.available_seats == 0
        assert _booking_count(test_engine, event_id=event.id) == 1
        assert update.json()["error"]["code"] == "EVENT_START_TIME_LOCKED"


def test_evt_31_soft_delete_booking_race_serializes_on_event_row(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, user_token = booking_user_factory()
    _, admin_token = booking_user_factory("admin")
    event = booking_event_factory(total_seats=1, available_seats=1)
    calls = [
        lambda: client.delete(f"/api/events/{event.id}", headers=_headers(admin_token)),
        lambda: _book(client, event.id, user_token),
    ]

    deleted, booking = _concurrent_calls(calls)

    assert deleted.status_code == 204
    assert booking.status_code in {201, 404}
    persisted = _event(test_engine, event.id)
    assert persisted is not None and persisted.deleted_at is not None
    if booking.status_code == 201:
        assert _booking_count(test_engine, event_id=event.id) == 1
        assert persisted.available_seats == 0
    else:
        assert _booking_count(test_engine, event_id=event.id) == 0
        assert persisted.available_seats == 1


def test_inv_06_add_seats_and_booking_race_preserves_inventory(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, user_token = booking_user_factory()
    _, admin_token = booking_user_factory("admin")
    event = booking_event_factory(total_seats=1, available_seats=1)
    calls = [
        lambda: client.post(
            f"/api/events/{event.id}/add-seats", headers=_headers(admin_token), json={"seats": 2}
        ),
        lambda: _book(client, event.id, user_token),
    ]

    added, booking = _concurrent_calls(calls)

    assert added.status_code == 200
    assert booking.status_code == 201
    persisted = _event(test_engine, event.id)
    assert persisted is not None
    assert persisted.total_seats == 3
    assert persisted.available_seats == 2
    assert _booking_count(test_engine, event_id=event.id) == 1


def test_book_16_ten_concurrent_requests_for_one_seat_have_one_winner(
    client, booking_user_factory, booking_event_factory, test_engine
):
    users = [booking_user_factory()[1] for _ in range(10)]
    event = booking_event_factory(total_seats=1, available_seats=1)
    responses = _concurrent_calls(
        [lambda token=token: _book(client, event.id, token) for token in users]
    )

    statuses = [response.status_code for response in responses]
    assert statuses.count(201) == 1
    assert statuses.count(409) == 9
    assert _booking_count(test_engine, event_id=event.id) == 1
    persisted = _event(test_engine, event.id)
    assert persisted is not None and persisted.available_seats == 0


def test_book_17_concurrent_requests_never_sell_more_than_capacity(
    client, booking_user_factory, booking_event_factory, test_engine
):
    users = [booking_user_factory()[1] for _ in range(8)]
    event = booking_event_factory(total_seats=3, available_seats=3)
    responses = _concurrent_calls(
        [lambda token=token: _book(client, event.id, token) for token in users]
    )

    assert [response.status_code for response in responses].count(201) == 3
    assert [response.status_code for response in responses].count(409) == 5
    persisted = _event(test_engine, event.id)
    assert persisted is not None and persisted.available_seats == 0
    assert _booking_count(test_engine, event_id=event.id) == 3


def test_book_18_concurrent_requests_with_sufficient_capacity_all_succeed(
    client, booking_user_factory, booking_event_factory, test_engine
):
    users = [booking_user_factory()[1] for _ in range(6)]
    event = booking_event_factory(total_seats=10, available_seats=10)
    responses = _concurrent_calls(
        [lambda token=token: _book(client, event.id, token) for token in users]
    )

    assert all(response.status_code == 201 for response in responses)
    persisted = _event(test_engine, event.id)
    assert persisted is not None and persisted.available_seats == 4
    assert _booking_count(test_engine, event_id=event.id) == 6


def test_can_07_two_concurrent_cancellations_restore_inventory_once(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, token = booking_user_factory()
    event = booking_event_factory(total_seats=5, available_seats=5)
    booking = _book(client, event.id, token, tickets=3).json()
    responses = _concurrent_calls(
        [
            lambda: client.post(f"/api/bookings/{booking['id']}/cancel", headers=_headers(token)),
            lambda: client.post(f"/api/bookings/{booking['id']}/cancel", headers=_headers(token)),
        ]
    )

    assert [response.status_code for response in responses].count(200) == 1
    assert [response.status_code for response in responses].count(409) == 1
    assert _event(test_engine, event.id).available_seats == 5
    assert _booking_row(test_engine, UUID(booking["id"]))["status"] == "cancelled"


def test_inv_09_cancel_last_booking_races_new_booking_without_inventory_corruption(
    client, booking_user_factory, booking_event_factory, test_engine
):
    _, owner_token = booking_user_factory()
    _, new_customer_token = booking_user_factory()
    event = booking_event_factory(total_seats=1, available_seats=1)
    original = _book(client, event.id, owner_token).json()
    responses = _concurrent_calls(
        [
            lambda: client.post(
                f"/api/bookings/{original['id']}/cancel", headers=_headers(owner_token)
            ),
            lambda: _book(client, event.id, new_customer_token),
        ]
    )
    cancel, new_booking = responses

    assert cancel.status_code == 200
    assert new_booking.status_code in {201, 409}
    persisted = _event(test_engine, event.id)
    assert persisted is not None
    assert 0 <= persisted.available_seats <= persisted.total_seats
    original_row = _booking_row(test_engine, UUID(original["id"]))
    assert original_row is not None and original_row["status"] == "cancelled"
    if new_booking.status_code == 201:
        assert persisted.available_seats == 0
        assert _booking_count(test_engine, event_id=event.id) == 2
    else:
        assert persisted.available_seats == 1
        assert _booking_count(test_engine, event_id=event.id) == 1
