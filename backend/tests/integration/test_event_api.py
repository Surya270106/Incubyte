from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from app.core.password import hash_password
from app.core.tokens import create_access_token
from app.models.event import Event
from app.models.user import User
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session


@pytest.fixture
def event_jwt_environment(monkeypatch):
    values = {
        "JWT_SECRET": uuid4().hex + uuid4().hex,
        "JWT_ISSUER": "incubyte-event-test-issuer",
        "JWT_AUDIENCE": "incubyte-event-test-audience",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return values


@pytest.fixture
def event_user_factory(test_engine, event_jwt_environment):
    user_ids: list[UUID] = []

    def create_user(role: str = "user") -> tuple[UUID, str]:
        with Session(test_engine) as session:
            user = User(
                name="Event API Test User",
                email=f"event-api-{uuid4().hex}@example.com",
                password_hash=hash_password("event-api-test-password-123"),
                role=role,
            )
            session.add(user)
            session.commit()
            session.refresh(user)
            user_ids.append(user.id)
            return user.id, create_access_token(user.id)

    yield create_user

    if user_ids:
        with test_engine.begin() as connection:
            connection.execute(text("DELETE FROM users WHERE id = ANY(:ids)"), {"ids": user_ids})


@pytest.fixture
def event_factory(test_engine):
    event_ids: list[UUID] = []

    def create_event(**overrides) -> Event:
        event_id = overrides.pop("id", uuid4())
        values = {
            "id": event_id,
            "event_code": f"EVT-{uuid4().hex.upper()}",
            "name": "Event API Fixture",
            "venue": "Integration Hall",
            "category": "custom fixture category",
            "starts_at": datetime(2099, 6, 1, 12, 0, tzinfo=UTC),
            "ticket_price": Decimal("25.00"),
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
            event_ids.append(event.id)
            return event

    yield create_event

    if event_ids:
        with test_engine.begin() as connection:
            connection.execute(text("DELETE FROM events WHERE id = ANY(:ids)"), {"ids": event_ids})


@pytest.fixture(autouse=True)
def clean_event_api_records(test_engine):
    with test_engine.connect() as connection:
        existing_ids = set(connection.scalars(select(Event.id)))
    yield
    with test_engine.connect() as connection:
        current_ids = set(connection.scalars(select(Event.id)))
    new_ids = current_ids - existing_ids
    if new_ids:
        with test_engine.begin() as connection:
            connection.execute(
                text("DELETE FROM events WHERE id = ANY(:ids)"), {"ids": list(new_ids)}
            )


def _event_payload(**overrides):
    values = {
        "event_code": f"CONF-{uuid4().hex.upper()}",
        "name": "Engineering Conference",
        "venue": "Main Hall",
        "category": "conference",
        "starts_at": "2035-02-14T09:00:00+05:30",
        "ticket_price": "1200.00",
        "total_seats": 250,
    }
    values.update(overrides)
    return values


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _database_now(test_engine) -> datetime:
    with test_engine.connect() as connection:
        value = connection.scalar(select(func.clock_timestamp()))
    assert value is not None
    return value


def _read_event(test_engine, event_id: UUID) -> Event | None:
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


def test_evt_01_admin_creates_normalized_event_with_initial_capacity(
    client, event_user_factory, test_engine
):
    _, admin_token = event_user_factory("admin")
    payload = _event_payload(
        event_code="  conf-custom-1  ",
        name="  Custom Engineering Day  ",
        venue="  West Hall  ",
        category="  Quantum-Poetry+Workshop  ",
        ticket_price="0.30",
        total_seats=37,
    )

    response = client.post("/api/events", headers=_headers(admin_token), json=payload)

    assert response.status_code == 201
    result = response.json()
    assert result["event_code"] == "CONF-CUSTOM-1"
    assert result["name"] == "Custom Engineering Day"
    assert result["venue"] == "West Hall"
    assert result["category"] == "Quantum-Poetry+Workshop"
    assert result["ticket_price"] == "0.30"
    assert result["currency_code"] == "INR"
    assert result["total_seats"] == result["available_seats"] == 37
    persisted = _read_event(test_engine, UUID(result["id"]))
    assert persisted is not None
    assert persisted.event_code == "CONF-CUSTOM-1"
    assert persisted.name == "Custom Engineering Day"
    assert persisted.venue == "West Hall"
    assert persisted.category == "Quantum-Poetry+Workshop"
    assert persisted.ticket_price == Decimal("0.30")
    assert persisted.total_seats == persisted.available_seats == 37
    category_search = client.get(
        "/api/events/search",
        headers=_headers(admin_token),
        params={"category": "quantum-poetry+workshop"},
    )
    assert [item["id"] for item in category_search.json()["items"]] == [result["id"]]


def test_evt_19_admin_may_create_past_dated_event(client, event_user_factory):
    _, admin_token = event_user_factory("admin")

    response = client.post(
        "/api/events",
        headers=_headers(admin_token),
        json=_event_payload(starts_at="2001-01-01T00:00:00Z"),
    )

    assert response.status_code == 201


@pytest.mark.parametrize(
    ("overrides", "removed"),
    [
        pytest.param({"name": "   "}, None, id="blank-name"),
        pytest.param({"venue": " \t\n "}, None, id="blank-venue"),
        pytest.param({"category": "   "}, None, id="blank-category"),
        pytest.param({"event_code": "   "}, None, id="blank-code"),
        pytest.param({"starts_at": "2035-02-14T09:00:00"}, None, id="naive-start"),
        pytest.param({"starts_at": "123"}, None, id="non-iso-start"),
        pytest.param({"ticket_price": "-0.01"}, None, id="negative-price"),
        pytest.param({"ticket_price": "1.001"}, None, id="price-over-two-decimals"),
        pytest.param({"ticket_price": 1.25}, None, id="numeric-price-not-string"),
        pytest.param({"ticket_price": "10000000000.00"}, None, id="numeric-overflow"),
        pytest.param({"total_seats": 0}, None, id="zero-capacity"),
        pytest.param({"total_seats": -1}, None, id="negative-capacity"),
        pytest.param({"total_seats": True}, None, id="boolean-capacity"),
        pytest.param({"total_seats": 1.5}, None, id="fractional-capacity"),
        pytest.param({}, "category", id="missing-required-field"),
        pytest.param({"unexpected": "field"}, None, id="extra-field"),
    ],
)
def test_evt_19_and_evt_26_create_rejects_invalid_fields(
    client, event_user_factory, test_engine, overrides, removed
):
    _, admin_token = event_user_factory("admin")
    payload = _event_payload(**overrides)
    if removed:
        payload.pop(removed)

    response = client.post("/api/events", headers=_headers(admin_token), json=payload)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    with Session(test_engine) as session:
        assert (
            session.scalar(select(Event.id).where(Event.event_code == payload["event_code"]))
            is None
        )


def test_evt_02_create_requires_admin_and_does_not_mutate_for_anonymous_or_user(
    client, event_user_factory, event_factory, test_engine
):
    _, user_token = event_user_factory("user")
    event = event_factory()
    code = f"AUTH-{uuid4().hex.upper()}"
    payload = _event_payload(event_code=code)
    update_body = {
        "event_code": event.event_code,
        "name": event.name,
        "venue": event.venue,
        "category": event.category,
        "starts_at": event.starts_at.isoformat(),
        "ticket_price": format(event.ticket_price, ".2f"),
    }

    anonymous = client.post("/api/events", json=payload)
    anonymous_update = client.put(f"/api/events/{event.id}", json=update_body)
    anonymous_delete = client.delete(f"/api/events/{event.id}")
    anonymous_add = client.post(f"/api/events/{event.id}/add-seats", json={"seats": 1})
    normal_user = client.post("/api/events", headers=_headers(user_token), json=payload)

    anonymous_responses = (anonymous, anonymous_update, anonymous_delete, anonymous_add)
    assert [response.status_code for response in anonymous_responses] == [401, 401, 401, 401]
    assert all(
        response.json()["error"]["code"] == "AUTHENTICATION_FAILED"
        for response in anonymous_responses
    )
    assert normal_user.status_code == 403
    with Session(test_engine) as session:
        assert session.scalar(select(Event.id).where(Event.event_code == code)) is None
    persisted = _read_event(test_engine, event.id)
    assert persisted is not None
    assert (persisted.total_seats, persisted.available_seats) == (20, 20)


def test_auth_08_event_api_rejects_invalid_token(client):
    response = client.get("/api/events", headers={"Authorization": "Bearer not.a.valid.token"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_FAILED"


def test_evt_03_evt_04_evt_25_duplicate_code_is_conflict_across_deleted_rows(
    client, event_user_factory, event_factory, test_engine
):
    _, admin_token = event_user_factory("admin")
    code = f"CONF-{uuid4().hex.upper()}"
    archived = event_factory(event_code=code, deleted_at=_database_now(test_engine))

    response = client.post(
        "/api/events",
        headers=_headers(admin_token),
        json=_event_payload(event_code=f"  {code.lower()}  "),
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_CODE_ALREADY_EXISTS"
    assert _read_event(test_engine, archived.id) is not None


def test_evt_05_update_duplicate_code_keeps_original_event_unchanged(
    client, event_user_factory, event_factory, test_engine
):
    _, admin_token = event_user_factory("admin")
    original = event_factory(name="Must stay original")
    other = event_factory()
    body = {
        "event_code": f"  {other.event_code.lower()} ",
        "name": "Replacement Name",
        "venue": "Replacement Venue",
        "category": "Replacement Category",
        "starts_at": "2038-01-01T00:00:00Z",
        "ticket_price": "90.00",
    }

    response = client.put(f"/api/events/{original.id}", headers=_headers(admin_token), json=body)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_CODE_ALREADY_EXISTS"
    unchanged = _read_event(test_engine, original.id)
    assert unchanged is not None
    assert _event_state(unchanged) == _event_state(original)


def test_evt_06_evt_23_full_update_keeps_capacity_and_allows_past_start(
    client, event_user_factory, event_factory, test_engine
):
    _, admin_token = event_user_factory("admin")
    original = event_factory(total_seats=100, available_seats=63)
    body = {
        "event_code": f" {original.event_code.lower()} ",
        "name": "Updated Name",
        "venue": "Updated Venue",
        "category": "  uncommon custom category  ",
        "starts_at": "2001-01-01T00:00:00-05:00",
        "ticket_price": "34.20",
    }

    response = client.put(f"/api/events/{original.id}", headers=_headers(admin_token), json=body)

    assert response.status_code == 200
    result = response.json()
    assert result["event_code"] == original.event_code
    assert result["category"] == "uncommon custom category"
    assert result["ticket_price"] == "34.20"
    persisted = _read_event(test_engine, original.id)
    assert persisted is not None
    assert persisted.total_seats == 100
    assert persisted.available_seats == 63
    assert persisted.starts_at == datetime(2001, 1, 1, 5, tzinfo=UTC)


@pytest.mark.parametrize(
    "field",
    [
        "event_code",
        "name",
        "venue",
        "category",
        "starts_at",
        "ticket_price",
    ],
)
def test_evt_24_put_requires_every_editable_field(
    client, event_user_factory, event_factory, test_engine, field
):
    _, admin_token = event_user_factory("admin")
    event = event_factory()
    body = {
        "event_code": event.event_code,
        "name": event.name,
        "venue": event.venue,
        "category": event.category,
        "starts_at": "2038-01-01T00:00:00Z",
        "ticket_price": "25.00",
    }
    body.pop(field)

    response = client.put(f"/api/events/{event.id}", headers=_headers(admin_token), json=body)

    assert response.status_code == 422
    persisted = _read_event(test_engine, event.id)
    assert persisted is not None
    assert _event_state(persisted) == _event_state(event)


@pytest.mark.parametrize("field", ["total_seats", "available_seats", "deleted_at"])
def test_evt_24_put_rejects_capacity_and_deletion_fields(
    client, event_user_factory, event_factory, test_engine, field
):
    _, admin_token = event_user_factory("admin")
    event = event_factory()
    body = {
        "event_code": event.event_code,
        "name": event.name,
        "venue": event.venue,
        "category": event.category,
        "starts_at": "2038-01-01T00:00:00Z",
        "ticket_price": "25.00",
        field: 1,
    }

    response = client.put(f"/api/events/{event.id}", headers=_headers(admin_token), json=body)

    assert response.status_code == 422
    persisted = _read_event(test_engine, event.id)
    assert persisted is not None
    assert _event_state(persisted) == _event_state(event)


def test_evt_26_put_rejects_naive_timestamp_without_mutating_event(
    client, event_user_factory, event_factory, test_engine
):
    _, admin_token = event_user_factory("admin")
    event = event_factory(name="Original")
    response = client.put(
        f"/api/events/{event.id}",
        headers=_headers(admin_token),
        json={
            "event_code": event.event_code,
            "name": "Changed",
            "venue": event.venue,
            "category": event.category,
            "starts_at": "2038-01-01T00:00:00",
            "ticket_price": "25.00",
        },
    )

    assert response.status_code == 422
    unchanged = _read_event(test_engine, event.id)
    assert unchanged is not None
    assert unchanged.name == "Original"


@pytest.mark.parametrize("price", ["-0.01", "1.001", 1.25])
def test_evt_19_put_rejects_invalid_decimal_price(
    client, event_user_factory, event_factory, test_engine, price
):
    _, admin_token = event_user_factory("admin")
    event = event_factory(name="Original")
    response = client.put(
        f"/api/events/{event.id}",
        headers=_headers(admin_token),
        json={
            "event_code": event.event_code,
            "name": "Changed",
            "venue": event.venue,
            "category": event.category,
            "starts_at": "2038-01-01T00:00:00Z",
            "ticket_price": price,
        },
    )

    assert response.status_code == 422
    unchanged = _read_event(test_engine, event.id)
    assert unchanged is not None
    assert unchanged.name == "Original"
    assert unchanged.ticket_price == Decimal("25.00")


def test_evt_20_soft_delete_is_persistent_repeat_safe_and_hides_event(
    client, event_user_factory, event_factory, test_engine
):
    _, admin_token = event_user_factory("admin")
    event = event_factory()

    deleted = client.delete(f"/api/events/{event.id}", headers=_headers(admin_token))
    repeated = client.delete(f"/api/events/{event.id}", headers=_headers(admin_token))
    updated = client.put(
        f"/api/events/{event.id}",
        headers=_headers(admin_token),
        json={
            "event_code": event.event_code,
            "name": "Changed",
            "venue": event.venue,
            "category": event.category,
            "starts_at": "2038-01-01T00:00:00Z",
            "ticket_price": "25.00",
        },
    )
    added = client.post(
        f"/api/events/{event.id}/add-seats",
        headers=_headers(admin_token),
        json={"seats": 2},
    )

    assert deleted.status_code == 204
    assert deleted.content == b""
    assert repeated.status_code == 404
    assert updated.status_code == 404
    assert added.status_code == 404
    persisted = _read_event(test_engine, event.id)
    assert persisted is not None
    assert persisted.deleted_at is not None
    listed = client.get("/api/events", headers=_headers(admin_token))
    assert str(event.id) not in {item["id"] for item in listed.json()["items"]}
    searched = client.get("/api/events/search", headers=_headers(admin_token))
    assert str(event.id) not in {item["id"] for item in searched.json()["items"]}
    reuse = client.post(
        "/api/events",
        headers=_headers(admin_token),
        json=_event_payload(event_code=f" {event.event_code.lower()} "),
    )
    assert reuse.status_code == 409
    assert reuse.json()["error"]["code"] == "EVENT_CODE_ALREADY_EXISTS"


@pytest.mark.parametrize("method", ["put", "delete"])
def test_evt_20_missing_event_is_not_found(client, event_user_factory, method):
    _, admin_token = event_user_factory("admin")
    url = f"/api/events/{uuid4()}"
    if method == "put":
        response = client.put(
            url,
            headers=_headers(admin_token),
            json={
                "event_code": "MISSING-CODE",
                "name": "Missing Event",
                "venue": "Nowhere",
                "category": "missing",
                "starts_at": "2038-01-01T00:00:00Z",
                "ticket_price": "0.00",
            },
        )
    else:
        response = client.delete(url, headers=_headers(admin_token))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EVENT_NOT_FOUND"


def test_evt_02_admin_routes_enforce_current_database_role(
    client, event_user_factory, event_factory, test_engine
):
    user_id, token = event_user_factory("user")
    event = event_factory(total_seats=30, available_seats=20)
    update_body = {
        "event_code": event.event_code,
        "name": event.name,
        "venue": event.venue,
        "category": event.category,
        "starts_at": "2038-01-01T00:00:00Z",
        "ticket_price": "25.00",
    }

    update = client.put(f"/api/events/{event.id}", headers=_headers(token), json=update_body)
    delete = client.delete(f"/api/events/{event.id}", headers=_headers(token))
    add = client.post(
        f"/api/events/{event.id}/add-seats", headers=_headers(token), json={"seats": 5}
    )
    create = client.post("/api/events", headers=_headers(token), json=_event_payload())

    assert [update.status_code, delete.status_code, add.status_code, create.status_code] == [
        403,
        403,
        403,
        403,
    ]
    unchanged = _read_event(test_engine, event.id)
    assert unchanged is not None
    assert unchanged.name == event.name
    assert (unchanged.total_seats, unchanged.available_seats) == (30, 20)
    with Session(test_engine) as session:
        user = session.get(User, user_id)
        assert user is not None and user.role == "user"


def test_auth_11_event_admin_route_observes_role_demotion(
    client, event_user_factory, event_factory, test_engine
):
    user_id, token = event_user_factory("admin")
    event = event_factory()
    with test_engine.begin() as connection:
        connection.execute(text("UPDATE users SET role = 'user' WHERE id = :id"), {"id": user_id})

    response = client.delete(f"/api/events/{event.id}", headers=_headers(token))

    assert response.status_code == 403
    assert _read_event(test_engine, event.id).deleted_at is None


def test_evt_07_evt_08_listing_is_authenticated_upcoming_and_includes_sold_out(
    client, event_user_factory, event_factory, test_engine, freeze_database_clock
):
    _, token = event_user_factory("user")
    now = _database_now(test_engine)
    upcoming = event_factory(starts_at=now + timedelta(days=1))
    sold_out = event_factory(starts_at=now + timedelta(days=2), total_seats=5, available_seats=0)
    exact_start = event_factory(starts_at=now)
    event_factory(starts_at=now - timedelta(days=1))
    hidden = event_factory(starts_at=now + timedelta(days=3), deleted_at=now)
    clock_calls = freeze_database_clock(now)

    anonymous = client.get("/api/events")
    response = client.get("/api/events", headers=_headers(token))

    assert anonymous.status_code == 401
    assert response.status_code == 200
    returned = {item["id"]: item for item in response.json()["items"]}
    assert set(returned) == {str(upcoming.id), str(sold_out.id)}
    assert returned[str(sold_out.id)]["available_seats"] == 0
    assert str(exact_start.id) not in returned
    assert str(hidden.id) not in returned
    assert clock_calls == [now]


def test_auth_18_list_and_search_both_require_authentication(client):
    assert client.get("/api/events").status_code == 401
    assert client.get("/api/events/search").status_code == 401


def test_evt_17_list_pagination_is_bounded_and_deterministic(
    client, event_user_factory, event_factory
):
    _, token = event_user_factory("user")
    start = datetime(2098, 1, 1, tzinfo=UTC)
    ids = [UUID(int=1001), UUID(int=1002), UUID(int=1003)]
    for event_id in ids:
        event_factory(id=event_id, starts_at=start)

    pages = [
        client.get(
            "/api/events", headers=_headers(token), params={"page": page, "page_size": 1}
        ).json()
        for page in (1, 2, 3)
    ]
    search_pages = [
        client.get(
            "/api/events/search",
            headers=_headers(token),
            params={"page": page, "page_size": 1, "name": "fixture"},
        ).json()
        for page in (1, 2, 3)
    ]
    too_large = client.get("/api/events", headers=_headers(token), params={"page_size": 101})

    returned_ids = [page["items"][0]["id"] for page in pages]
    assert returned_ids == [str(event_id) for event_id in ids]
    assert all(page["total"] == 3 and page["page_size"] == 1 for page in pages)
    assert [page["items"][0]["id"] for page in search_pages] == returned_ids
    assert all(page["total"] == 3 and page["page_size"] == 1 for page in search_pages)
    assert too_large.status_code == 422


def test_evt_09_evt_10_evt_11_search_text_filters_are_case_insensitive(
    client, event_user_factory, event_factory, test_engine
):
    _, token = event_user_factory("user")
    now = _database_now(test_engine)
    match = event_factory(
        name="Advanced ENGINEering Forum",
        venue="Grand Exhibition Hall",
        category="Custom-Quantum Category",
        starts_at=now + timedelta(days=1),
    )
    event_factory(
        name="Engineering Forum",
        venue="Other Venue",
        category="custom-quantum category",
        starts_at=now + timedelta(days=1),
    )

    by_name = client.get("/api/events/search", headers=_headers(token), params={"name": "eNgInEeR"})
    by_venue = client.get(
        "/api/events/search", headers=_headers(token), params={"venue": "EXHIBITION"}
    )
    by_category = client.get(
        "/api/events/search",
        headers=_headers(token),
        params={"category": "  CUSTOM-QUANTUM CATEGORY  "},
    )
    partial_category = client.get(
        "/api/events/search", headers=_headers(token), params={"category": "custom-quantum"}
    )

    assert len(by_name.json()["items"]) == 2
    assert [item["id"] for item in by_venue.json()["items"]] == [str(match.id)]
    assert len(by_category.json()["items"]) == 2
    assert partial_category.json()["items"] == []


def test_evt_12_evt_13_evt_14_evt_15_search_applies_inclusive_exclusive_and_and_filters(
    client, event_user_factory, event_factory, test_engine
):
    _, token = event_user_factory("user")
    now = _database_now(test_engine)
    lower = now + timedelta(days=1)
    upper = now + timedelta(days=3)
    boundary_match = event_factory(
        name="Advanced Engineering",
        venue="Grand Hall",
        category="custom event",
        starts_at=lower,
        ticket_price=Decimal("50.00"),
    )
    upper_excluded = event_factory(
        name="Advanced Engineering",
        venue="Grand Hall",
        category="custom event",
        starts_at=upper,
        ticket_price=Decimal("50.00"),
    )
    event_factory(
        name="Advanced Engineering",
        venue="Grand Hall",
        category="custom event",
        starts_at=lower + timedelta(hours=1),
        ticket_price=Decimal("49.99"),
    )

    response = client.get(
        "/api/events/search",
        headers=_headers(token),
        params={
            "name": "ENGINE",
            "venue": "hall",
            "category": " CUSTOM EVENT ",
            "start_from": lower.isoformat(),
            "start_to": upper.isoformat(),
            "min_price": "50.00",
            "max_price": "50.00",
        },
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [str(boundary_match.id)]
    assert str(upper_excluded.id) not in {item["id"] for item in response.json()["items"]}


@pytest.mark.parametrize(
    "params",
    [
        pytest.param({"start_from": "2030-01-01T00:00:00"}, id="naive-start-from"),
        pytest.param({"start_to": "2030-01-01T00:00:00"}, id="naive-start-to"),
        pytest.param({"start_from": 123}, id="non-iso-start-from"),
        pytest.param(
            {"start_from": "2030-02-01T00:00:00Z", "start_to": "2030-01-01T00:00:00Z"},
            id="reversed-date-range",
        ),
        pytest.param(
            {"start_from": "2030-01-01T00:00:00Z", "start_to": "2030-01-01T00:00:00Z"},
            id="empty-date-range",
        ),
        pytest.param({"min_price": "20.00", "max_price": "10.00"}, id="reversed-price-range"),
        pytest.param({"min_price": "-1.00"}, id="negative-min-price"),
        pytest.param({"max_price": "2.001"}, id="price-with-three-decimals"),
        pytest.param({"page": 0}, id="zero-page"),
    ],
)
def test_evt_16_search_rejects_invalid_range_or_pagination(client, event_user_factory, params):
    _, token = event_user_factory("user")

    response = client.get("/api/events/search", headers=_headers(token), params=params)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_inv_01_inv_02_admin_add_seats_preserves_allocated_quantity(
    client, event_user_factory, event_factory, test_engine
):
    _, admin_token = event_user_factory("admin")
    event = event_factory(total_seats=100, available_seats=60)

    response = client.post(
        f"/api/events/{event.id}/add-seats",
        headers=_headers(admin_token),
        json={"seats": 50},
    )

    assert response.status_code == 200
    assert response.json()["total_seats"] == 150
    assert response.json()["available_seats"] == 110
    persisted = _read_event(test_engine, event.id)
    assert persisted is not None
    assert persisted.total_seats - persisted.available_seats == 40


@pytest.mark.parametrize(
    "seats",
    [
        pytest.param(0, id="zero"),
        pytest.param(-1, id="negative"),
        pytest.param(1.5, id="fractional"),
        pytest.param("2", id="string"),
        pytest.param(True, id="boolean"),
    ],
)
def test_inv_04_add_seats_requires_strict_positive_json_integer(
    client, event_user_factory, event_factory, test_engine, seats
):
    _, admin_token = event_user_factory("admin")
    event = event_factory(total_seats=15, available_seats=9)

    response = client.post(
        f"/api/events/{event.id}/add-seats",
        headers=_headers(admin_token),
        json={"seats": seats},
    )

    assert response.status_code == 422
    persisted = _read_event(test_engine, event.id)
    assert persisted is not None
    assert (persisted.total_seats, persisted.available_seats) == (15, 9)


def test_inv_07_add_seats_rejects_event_at_or_after_database_start_time(
    client, event_user_factory, event_factory, test_engine, freeze_database_clock
):
    _, admin_token = event_user_factory("admin")
    now = _database_now(test_engine)
    event = event_factory(starts_at=now)
    clock_calls = freeze_database_clock(now)

    response = client.post(
        f"/api/events/{event.id}/add-seats",
        headers=_headers(admin_token),
        json={"seats": 3},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_ALREADY_STARTED"
    persisted = _read_event(test_engine, event.id)
    assert persisted is not None
    assert (persisted.total_seats, persisted.available_seats) == (20, 20)
    assert clock_calls == [now]


def test_inv_08_add_seats_cannot_overflow_postgresql_integer(
    client, event_user_factory, event_factory, test_engine
):
    _, admin_token = event_user_factory("admin")
    event = event_factory(total_seats=2_147_483_647, available_seats=2_147_483_647)

    response = client.post(
        f"/api/events/{event.id}/add-seats",
        headers=_headers(admin_token),
        json={"seats": 1},
    )

    assert response.status_code == 422
    persisted = _read_event(test_engine, event.id)
    assert persisted is not None
    assert persisted.total_seats == persisted.available_seats == 2_147_483_647


def test_inv_05_add_seats_missing_or_deleted_event_returns_404(
    client, event_user_factory, event_factory, test_engine
):
    _, admin_token = event_user_factory("admin")
    deleted = event_factory(deleted_at=_database_now(test_engine))

    missing = client.post(
        f"/api/events/{uuid4()}/add-seats",
        headers=_headers(admin_token),
        json={"seats": 1},
    )
    archived = client.post(
        f"/api/events/{deleted.id}/add-seats",
        headers=_headers(admin_token),
        json={"seats": 1},
    )

    assert missing.status_code == archived.status_code == 404
