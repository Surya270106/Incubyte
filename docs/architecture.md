# Architecture and Data Model

**Version:** 1.0 (accepted baseline)  
**Status:** Accepted architecture baseline; application implementation has not started.

## 1. Architecture goals

- Deliver a single coherent product, not a distributed-systems exercise.
- Keep business rules in testable application/service logic, not scattered through HTTP handlers or React components.
- Use PostgreSQL constraints and transactions as the final authority for inventory and booking consistency.
- Keep the implementation understandable enough to discuss in a craft interview.
- Avoid infrastructure and abstractions that do not support a stated requirement.

## 2. System context

```mermaid
flowchart TD
    Browser[React SPA<br/>React + TypeScript + Tailwind] -->|HTTPS / JSON| API[FastAPI REST API]
    API --> Auth[Authentication and authorization]
    API --> Services[Event and booking services]
    Services --> ORM[SQLAlchemy data access]
    ORM --> PG[(PostgreSQL)]
    CI[GitHub Actions] --> Tests[Unit, integration and UI tests]
    Tests --> PG
```

The frontend and API may be deployed separately, but they remain one application with one backend authority and one PostgreSQL database. The API must not trust frontend state for identity, role, price, availability or event timing.

## 3. Backend organization

Accepted package boundaries:

```text
backend/
  app/
    api/routes/          # HTTP routing, authentication dependencies, status mapping
    core/                # configuration, token/password security, shared errors
    schemas/             # request/response validation contracts
    models/              # SQLAlchemy persistence models
    services/            # use cases and business rules
    repositories/        # persistence queries only where they improve clarity
    db/                  # engine, sessions, metadata and transaction setup
    main.py              # app construction and router registration
  migrations/            # Alembic revisions
  tests/
    unit/
    integration/
    conftest.py
```

The architecture is a modular monolith. Do not create microservices. A route should parse/validate an HTTP request, call a service/use case, and map the result to a response. Services own business decisions and transaction boundaries. SQLAlchemy models and PostgreSQL constraints represent persistent invariants. Avoid a generic repository abstraction unless it demonstrably improves the code.

## 4. Frontend organization

Accepted structure:

```text
frontend/src/
  app/                   # router, app providers and route guards
  features/
    auth/
    events/
    bookings/
    admin-events/
  components/            # shared, genuinely reusable UI
  lib/                   # typed API client and small utilities
  test/                  # test setup and helpers
```

Frontend responsibilities:

- Render screens and collect user input.
- Call the REST API through one typed client.
- Present backend validation and conflict responses accessibly.
- Disable actions when the currently known state clearly makes them unavailable.
- Refresh/reconcile state after successful mutations.

Frontend must not calculate authoritative totals or decide whether a booking is allowed. The backend calculates price and checks inventory/time/ownership/role again.

## 5. Database model

Use PostgreSQL with UUID primary keys, timezone-aware timestamps and fixed-precision decimal money values. The application currency is fixed to INR (`currency_code: "INR"` in event/booking API responses); monetary database columns use `NUMERIC(12,2)` and API money values are decimal strings. The currency code is a single application configuration constant, not a per-event selectable value. Incoming event/search timestamps must be ISO-8601 with an explicit UTC offset, are stored as `timestamptz`, and are displayed in `Asia/Kolkata`.

### 5.1 `users`

| Column | Type / rule | Purpose |
|---|---|---|
| `id` | UUID PK | Stable user identity |
| `name` | non-empty text | Display name |
| `email` | normalized text, unique, not null | Login identity |
| `password_hash` | text, not null | Argon2id hash; never plaintext |
| `role` | constrained text: `user` or `admin` | Server-side authorization |
| `created_at` | timestamptz, not null | Audit timestamp |
| `updated_at` | timestamptz, not null | Update timestamp |

Public registration always sets `role = 'user'` and rejects an unexpected `role` field. Admin accounts are created only by the controlled `create-admin` CLI command. The command requires trusted shell/database access, prompts for the password interactively (never as a command-line argument), applies the same password policy and Argon2id hash, and refuses an email already present rather than silently elevating it.

### 5.2 `events`

| Column | Type / rule | Purpose |
|---|---|---|
| `id` | UUID PK | Event identity |
| `event_code` | normalized text, unique, not null | Human-facing unique code |
| `name` | non-empty text, not null | Event name |
| `venue` | non-empty text, not null | Venue |
| `category` | non-empty text, not null | Category; examples include concert, conference, sports and theatre |
| `starts_at` | timestamptz, not null | Start instant |
| `ticket_price` | NUMERIC(12,2), check `>= 0` | Current price for new bookings |
| `total_seats` | integer, check `> 0` | Total released capacity |
| `available_seats` | integer, check `>= 0` and `<= total_seats` | Remaining capacity |
| `created_at` | timestamptz, not null | Audit timestamp |
| `updated_at` | timestamptz, not null | Update timestamp |
| `deleted_at` | nullable timestamptz | Accepted soft-delete marker; non-null means archived/hidden |

The assessment explicitly asks for available seats and an add-seats endpoint. `total_seats` is an accepted additional design field that makes the invariant and capacity additions auditable. On creation, set total and available seats to the initial capacity. Adding seats increases both values equally. Booking decreases available seats only. Cancellation increases available seats only.

### 5.3 `bookings`

| Column | Type / rule | Purpose |
|---|---|---|
| `id` | UUID PK | Booking identity |
| `user_id` | FK to users, not null, delete restricted | Booking owner |
| `event_id` | FK to events, not null, delete restricted | Booked event |
| `tickets` | integer, check `>= 1` | Reserved quantity |
| `ticket_price_at_booking` | NUMERIC(12,2), check `>= 0` | Price snapshot per ticket |
| `total_price` | NUMERIC(12,2), check `>= 0` | Persisted booking total |
| `booked_at` | timestamptz, not null | Booking time |
| `status` | constrained text: `confirmed` or `cancelled` | Booking state |

`total_price` must equal `tickets * ticket_price_at_booking` at creation. The snapshot ensures a later event-price edit does not rewrite an existing booking's financial history.

### 5.4 Relationships

```mermaid
erDiagram
    USERS ||--o{ BOOKINGS : makes
    EVENTS ||--o{ BOOKINGS : receives
    USERS {
      uuid id PK
      string email UK
      string password_hash
      string role
    }
    EVENTS {
      uuid id PK
      string event_code UK
      datetime starts_at
      decimal ticket_price
      int total_seats
      int available_seats
      datetime deleted_at
    }
    BOOKINGS {
      uuid id PK
      uuid user_id FK
      uuid event_id FK
      int tickets
      decimal ticket_price_at_booking
      decimal total_price
      string status
      datetime booked_at
    }
```

Add database constraints for email/event-code uniqueness, valid roles/statuses, positive booking quantities, non-negative money, and capacity bounds. Use restrictive foreign keys so a user or event with booking history cannot be physically deleted accidentally. Events use the accepted soft-delete policy: normal event queries filter out `deleted_at IS NOT NULL` while bookings continue to reference the event.

## 6. Authentication and authorization design

### 6.1 Registration

1. Validate required fields and password policy.
2. Normalize email using one documented rule (trim and case-normalize).
3. Hash password with Argon2id and a fresh salt.
4. Insert user with role `user`.
5. Rely on a database unique constraint as the final duplicate-email guard; map a conflict to a safe 409 response.

Do not log passwords, tokens or password hashes. Never accept a role from public registration.

### 6.2 Login and token validation

1. Normalize email and look up account.
2. Verify the submitted password against the Argon2id hash. Passwords must be at least 12 characters; no arbitrary complexity composition rule is imposed.
3. Return a signed JWT access token with a 30-minute lifetime. Login response includes `access_token`, `token_type: "bearer"`, `expires_in: 1800`, and a safe user summary. No refresh token is returned.
4. JWT validation uses a fixed configured algorithm and key, and validates signature, expiry, issuer and audience. Expected claims include `sub`, `iss`, `aud`, `iat` and `exp`. The API must not accept an algorithm chosen by the token.
5. For protected requests, validate the token and load the current account by `sub`; resolve the current role from the database rather than trusting a role claim. Role changes therefore take effect on the next request.
6. `GET /api/auth/me` returns the current safe user profile and current role. The SPA calls it after restoring a token from the same tab's session storage.
7. Use a configured secret/key from environment/secret storage; never commit secrets. Never log passwords, hashes or bearer tokens.

### 6.3 Browser session handling

- The SPA stores only the access token in `sessionStorage`; it does not use `localStorage`, cookies or refresh tokens in v1.
- A same-tab reload can restore the session because `sessionStorage` survives reload. Storage is scoped to the browser tab session; browser-specific tab duplication/session-restore behavior is not used as an application contract.
- Send the token only through `Authorization: Bearer ...` over HTTPS. On explicit logout or a `401` response, remove the token and route the user to login. On expiry, the user must authenticate again.
- Logout is client-side token removal; there is no server-side revocation list. A copied token can remain usable until its 30-minute expiry.
- Because `sessionStorage` is readable by same-origin JavaScript, avoid unsafe HTML injection, use normal React text rendering and apply a restrictive Content Security Policy where deployment permits. This is a conscious, documented assessment-scope trade-off, not an XSS-proof storage mechanism.

No rate-limiting middleware is part of the required v1 baseline; it may be considered later as a separately tested enhancement.

### 6.4 Authorization matrix

| Operation | Anonymous | User | Admin |
|---|---:|---:|---:|
| Register / login | Allow | Allow | Allow |
| List/search events | Deny | Allow | Allow |
| Create/update/delete event | Deny | Deny | Allow |
| Add seats | Deny | Deny | Allow |
| Book tickets | Deny | Allow | Allow as an authenticated account |
| View `/bookings/me` | Deny | Own bookings | Own bookings |
| Cancel booking | Deny | Own eligible booking only | Own eligible booking only |

Event listing/search is protected by the explicit “Protected” label. An admin is also a customer for booking purposes, but can cancel only their own bookings.

## 7. Booking transaction and concurrency control

### 7.1 Required safety properties

- No overselling under simultaneous requests.
- A booking is never inserted without its inventory decrement.
- Inventory is never decremented for a rejected request.
- Price and ticket count are captured from server/database state.
- The database clock, not a browser clock, decides whether the event has started.

### 7.2 Booking transaction

Use a short PostgreSQL transaction and lock the event row before making the availability decision.

```mermaid
sequenceDiagram
    participant A as Client A
    participant API as Booking service
    participant DB as PostgreSQL
    participant B as Client B
    A->>API: POST /events/{id}/book {tickets: 1}
    API->>DB: BEGIN
    API->>DB: SELECT event FOR UPDATE
    DB-->>API: Locked row, current price and inventory
    API->>DB: Check starts_at and available_seats
    API->>DB: Decrement available_seats
    API->>DB: INSERT confirmed booking with price snapshot
    API->>DB: COMMIT
    DB-->>API: Commit successful
    API-->>A: 201 booking
    B->>API: Concurrent booking request
    API->>DB: BEGIN; SELECT same event FOR UPDATE
    Note over B,DB: Waits until A releases the row lock
    DB-->>API: Updated inventory after A commits
    API->>DB: Re-check requested quantity
    API-->>B: 409 if seats are no longer available
```

Detailed sequence:

1. Validate request shape before opening the transaction (strict positive integer).
2. Begin transaction.
3. Select the event row `FOR UPDATE` by ID, excluding deleted events.
4. After obtaining the lock, compare `starts_at` to a fresh authoritative database time using `clock_timestamp()`, not a browser timestamp or a transaction-start timestamp that may be stale after a lock wait.
5. Compare requested tickets with the locked row's current `available_seats`.
6. If not enough seats or event has started, abort without changing inventory.
7. Calculate the price snapshot and total on the server using fixed-precision decimal arithmetic.
8. Decrement available seats and insert the confirmed booking.
9. Commit once; any exception rolls back both operations.

PostgreSQL row locks serialize competing transactions that lock the same event row. Database checks (`available_seats >= 0` and `available_seats <= total_seats`) remain a final safety net. Do not implement “read availability, then later update” without a lock or atomic conditional update.

### 7.3 Concurrent booking acceptance oracle

Seed an event with one available seat. Start at least ten independent booking attempts using separate database sessions/connections at the same time. Expected: exactly one request succeeds, nine fail with the documented conflict response, exactly one confirmed ticket exists, and `available_seats = 0`. Repeat with capacity `N` and `M > N` single-ticket attempts: exactly `N` succeed and final availability is zero. Use PostgreSQL, not an in-memory fake or SQLite substitute, for this test.

## 8. Inventory additions

`POST /api/events/{event_id}/add-seats` is admin-only. Inside a transaction, lock the event row, reject a deleted/missing event, reject `starts_at <= database time` with `409 EVENT_ALREADY_STARTED`, and validate the requested positive integer. Apply:

- `total_seats = total_seats + seats`
- `available_seats = available_seats + seats`

This preserves existing booked quantity. Example: an event with total 100 and available 60 has 40 allocated tickets. Adding 50 must produce total 150 and available 110, still 40 allocated. A concurrent add-seats operation and booking operation must serialize on the same event row; neither may overwrite the other's update.

Capacity additions after an event has started are rejected under accepted decision D-09. The exact start-time boundary is treated as started.

## 9. Cancellation transaction and concurrency control

### 9.1 Cancellation sequence

```mermaid
sequenceDiagram
    participant U as Booking owner
    participant API as Cancellation service
    participant DB as PostgreSQL
    U->>API: POST /bookings/{id}/cancel
    API->>DB: BEGIN
    API->>DB: SELECT booking FOR UPDATE
    DB-->>API: Booking owner, event ID, quantity and status
    API->>API: Verify caller owns booking
    API->>DB: SELECT event FOR UPDATE
    DB-->>API: Current event start time and availability
    API->>API: Verify status=confirmed and event not started
    API->>DB: Set booking status=cancelled
    API->>DB: Restore exactly booking.tickets seats
    API->>DB: COMMIT
    API-->>U: 200 cancelled booking
```

1. Begin transaction and lock the booking row `FOR UPDATE`.
2. Verify caller ownership. The API returns `404` for a booking belonging to someone else to avoid confirming that the identifier exists; no mutation is performed.
3. Lock the associated event row and read its current start time.
4. After acquiring both locks, compare the event start against a fresh database clock value. Reject if status is not `confirmed` or if `starts_at <= clock_timestamp()`.
5. Change status to `cancelled` and increment available seats by the booking's stored ticket count.
6. Commit both changes atomically.

A second simultaneous cancellation waits on the booking lock, then sees `cancelled` and returns `409` without restoring seats again. The event capacity constraint is checked on every update. Booking cancellation is not an admin override under the literal assessment rule: only the booking owner may cancel.

## 10. Event update and delete semantics

- `PUT /api/events/{event_id}` is a full replacement of the six editable fields: `event_code`, `name`, `venue`, `category`, `starts_at`, and `ticket_price`. All six are required. Inventory and deletion fields are rejected/unsupported on this route.
- Event code is trimmed and uppercased before persistence. Its unique constraint applies across active and soft-deleted rows, so an archived code cannot be reused.
- Price changes affect only future bookings; historical price snapshots and booking totals remain unchanged.
- If any booking row exists for the event (confirmed or cancelled), changing `starts_at` returns `409 EVENT_START_TIME_LOCKED`. Leaving the existing timestamp unchanged is allowed. Other descriptive and price fields may still be updated. If no booking exists, admins may change the start time, including to a past instant.
- To close the booking/update race, an update that may change `starts_at` locks the event row before checking for any booking row. Booking creation takes the same event-row lock before inserting its booking. Whichever transaction obtains the event lock first determines the serialized order: either the time update commits before booking validation, or the booking exists before the update's check.
- `DELETE` is soft deletion: set `deleted_at` and return `204` on the first successful call; repeated operations against an already deleted event return `404`. Do not physically delete the event or booking history. A deleted event is hidden from listing/search, cannot be booked, updated or receive seats, and behaves as `404` on those operations. Existing booking records remain readable. Owners may still cancel their confirmed booking before event start, even if the event is soft-deleted.
- Soft deletion and booking creation both lock the event row so a booking cannot race through after the delete commits. Event codes remain reserved by soft-deleted rows.
- Admin create/update may retain past-dated records. The assessment prohibits booking events whose start has passed, not creating historical event records. Past-dated events are excluded from upcoming discovery; booking/cancellation/add-seats time checks remain authoritative.

## 11. Error handling and observability

- Return stable error codes and safe messages for expected validation and business conflicts.
- Do not return SQL errors, stack traces, hashes, secrets or token contents to clients.
- Log request correlation ID, route, outcome and safe resource IDs where useful; never log passwords, Authorization headers or raw credentials.
- Distinguish expected 4xx responses from unexpected 5xx failures.
- A failed transaction must be observable in test output and leave database state unchanged.

## 12. Test environments

- Unit tests may use focused fakes for pure service policy where appropriate.
- API and persistence integration tests must run against PostgreSQL migrations.
- Concurrency tests must use distinct DB sessions/connections and coordinate simultaneous starts.
- Frontend component tests use a mocked API boundary; at least one Playwright suite exercises real browser-to-API flows against a test deployment/compose stack.
- CI should start a disposable PostgreSQL service, apply migrations, run tests and build frontend/backend artifacts.

## 13. Deliberate non-architecture

Do not add Redis locks, distributed coordination, microservices, event buses, payment providers, WebSockets or a message queue for this assessment baseline. PostgreSQL is the authority for the required inventory consistency. Add infrastructure only if evidence shows a required behavior cannot be met with the simple design.
