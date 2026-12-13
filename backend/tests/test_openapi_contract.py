from app.api.dependencies import get_database_clock_reader
from app.db.session import get_db
from app.main import app
from fastapi.testclient import TestClient

EXPECTED_OPERATIONS = {
    ("/api/auth/register", "post"): "register",
    ("/api/auth/login", "post"): "login",
    ("/api/auth/me", "get"): "get_current_user",
    ("/api/events", "get"): "list_events",
    ("/api/events/search", "get"): "search_events",
    ("/api/events", "post"): "create_event",
    ("/api/events/{event_id}", "put"): "replace_event",
    ("/api/events/{event_id}", "delete"): "soft_delete_event",
    ("/api/events/{event_id}/add-seats", "post"): "add_event_seats",
    ("/api/events/{event_id}/book", "post"): "book_event",
    ("/api/bookings/me", "get"): "list_my_bookings",
    ("/api/bookings/{booking_id}/cancel", "post"): "cancel_booking",
}

EXPECTED_ERROR_CODES = {
    ("/api/auth/register", "post"): {"409", "422", "500"},
    ("/api/auth/login", "post"): {"401", "422", "500"},
    ("/api/auth/me", "get"): {"401", "500"},
    ("/api/events", "get"): {"401", "422", "500"},
    ("/api/events/search", "get"): {"401", "422", "500"},
    ("/api/events", "post"): {"401", "403", "409", "422", "500"},
    ("/api/events/{event_id}", "put"): {"401", "403", "404", "409", "422", "500"},
    ("/api/events/{event_id}", "delete"): {"401", "403", "404", "422", "500"},
    ("/api/events/{event_id}/add-seats", "post"): {
        "401",
        "403",
        "404",
        "409",
        "422",
        "500",
    },
    ("/api/events/{event_id}/book", "post"): {"401", "404", "409", "422", "500"},
    ("/api/bookings/me", "get"): {"401", "422", "500"},
    ("/api/bookings/{booking_id}/cancel", "post"): {
        "401",
        "404",
        "409",
        "422",
        "500",
    },
}

PUBLIC_OPERATIONS = {
    ("/api/auth/register", "post"),
    ("/api/auth/login", "post"),
}

ADMIN_OPERATIONS = {
    ("/api/events", "post"),
    ("/api/events/{event_id}", "put"),
    ("/api/events/{event_id}", "delete"),
    ("/api/events/{event_id}/add-seats", "post"),
}


def test_openapi_contains_all_routes_with_unique_stable_operation_ids():
    schema = app.openapi()
    actual_operations = {
        (path, method): operation["operationId"]
        for path, path_item in schema["paths"].items()
        for method, operation in path_item.items()
        if method in {"get", "post", "put", "delete"}
    }

    assert schema["openapi"].startswith("3.")
    assert actual_operations == EXPECTED_OPERATIONS
    operation_ids = list(actual_operations.values())
    assert len(operation_ids) == len(set(operation_ids))


def test_openapi_describes_public_protected_and_admin_operations():
    schema = app.openapi()
    operations = {
        (path, method): operation
        for path, path_item in schema["paths"].items()
        for method, operation in path_item.items()
        if method in {"get", "post", "put", "delete"}
    }

    assert schema["components"]["securitySchemes"]["HTTPBearer"] == {
        "type": "http",
        "scheme": "bearer",
    }
    for key, operation in operations.items():
        if key in PUBLIC_OPERATIONS:
            assert "security" not in operation
        else:
            assert operation["security"] == [{"HTTPBearer": []}]
    for key in ADMIN_OPERATIONS:
        assert "administrator" in operations[key]["description"].casefold()
        assert "database" in operations[key]["description"].casefold()


def test_openapi_documents_runtime_error_envelopes_and_actual_validation_error():
    schema = app.openapi()
    for key, expected_statuses in EXPECTED_ERROR_CODES.items():
        path, method = key
        responses = schema["paths"][path][method]["responses"]
        for status_code in expected_statuses:
            response_schema = responses[status_code]["content"]["application/json"]["schema"]
            assert response_schema["$ref"].endswith("/ErrorEnvelope")

    def override_get_db():
        yield None

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides.pop(get_database_clock_reader, None)
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post("/api/auth/register", json={})
    app.dependency_overrides.clear()

    assert response.status_code == 422
    assert set(response.json()) == {"error"}
    assert set(response.json()["error"]) == {"code", "message"}
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_openapi_uses_decimal_strings_for_event_and_booking_money():
    schemas = app.openapi()["components"]["schemas"]

    assert {
        "RegistrationRequest",
        "LoginRequest",
        "LoginResponse",
        "UserSummary",
        "EventCreateRequest",
        "EventUpdateRequest",
        "EventResponse",
        "EventPageResponse",
        "BookingCreateRequest",
        "BookingResponse",
        "BookingPageResponse",
    } <= set(schemas)
    assert schemas["EventCreateRequest"]["properties"]["ticket_price"]["type"] == "string"
    assert schemas["EventUpdateRequest"]["properties"]["ticket_price"]["type"] == "string"
    assert schemas["EventResponse"]["properties"]["ticket_price"]["type"] == "string"
    booking = schemas["BookingResponse"]["properties"]
    assert booking["ticket_price_at_booking"]["type"] == "string"
    assert booking["total_price"]["type"] == "string"
    assert schemas["BookingCreateRequest"]["properties"]["tickets"]["type"] == "integer"
    assert schemas["EventResponse"]["properties"]["starts_at"]["format"] == "date-time"
    assert schemas["BookingResponse"]["properties"]["booked_at"]["format"] == "date-time"


def test_openapi_includes_pagination_and_search_parameters():
    operations = app.openapi()["paths"]
    list_params = {
        parameter["name"]: parameter for parameter in operations["/api/events"]["get"]["parameters"]
    }
    search_params = {
        parameter["name"]: parameter
        for parameter in operations["/api/events/search"]["get"]["parameters"]
    }

    assert {"page", "page_size"} <= set(list_params)
    assert {"name", "venue", "category", "start_from", "start_to", "min_price", "max_price"} <= set(
        search_params
    )
    assert list_params["page_size"]["schema"]["maximum"] == 100
    assert search_params["min_price"]["schema"]["type"] == "string"
    assert search_params["max_price"]["schema"]["type"] == "string"
