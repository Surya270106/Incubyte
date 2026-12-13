# Incubyte Event Ticket Booking System

A full-stack event booking application built around one deceptively hard rule: ticket inventory must remain correct when customers book at the same time.

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL 16](https://img.shields.io/badge/Database-PostgreSQL%2016-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React 19](https://img.shields.io/badge/UI-React%2019-61DAFB?logo=react&logoColor=111111)](https://react.dev/)
[![TypeScript 5.9](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

**Repository:** [github.com/Surya270106/Incubyte](https://github.com/Surya270106/Incubyte)

**Local application:** [localhost:5173](http://localhost:5173)

**API documentation:** [localhost:8000/docs](http://localhost:8000/docs)

## Table of contents

- [Overview](#overview)
- [Capabilities](#capabilities)
- [Technology stack](#technology-stack)
- [Architecture](#architecture)
- [Backend request flow](#backend-request-flow)
- [Frontend design](#frontend-design)
- [Authentication and session lifecycle](#authentication-and-session-lifecycle)
- [Customer journey](#customer-journey)
- [Booking transaction and concurrency](#booking-transaction-and-concurrency)
- [Cancellation transaction](#cancellation-transaction)
- [Administrator workflow](#administrator-workflow)
- [Data model](#data-model)
- [API reference](#api-reference)
- [Security and data integrity](#security-and-data-integrity)
- [Errors and user feedback](#errors-and-user-feedback)
- [Testing and quality](#testing-and-quality)
- [Local development](#local-development)
- [Configuration reference](#configuration-reference)
- [Repository structure](#repository-structure)
- [Continuous integration](#continuous-integration)
- [Engineering decisions and trade-offs](#engineering-decisions-and-trade-offs)
- [Limitations and scope](#limitations-and-scope)
- [Possible next steps](#possible-next-steps)
- [Screenshots](#screenshots)
- [My AI Usage](#my-ai-usage)
- [Project status](#project-status)

## Overview

Incubyte Events lets customers create an account, discover upcoming events, reserve tickets, review their booking history and cancel eligible bookings. Administrators manage the event catalogue and ticket capacity through a role-protected interface.

A ticket reservation changes two related pieces of data: the event’s available inventory and the customer’s booking record. If either write succeeds without the other, inventory becomes inaccurate. If concurrent requests read the same last seat before either writes, both customers may be told they have booked it. This application makes PostgreSQL the authority for time and inventory, and uses a row lock and one database transaction to keep those changes together.

The product is a React single-page application backed by a FastAPI API and a PostgreSQL database. The backend owns validation, current-user resolution, authorization, price calculation and state transitions. The frontend presents those capabilities; its role checks and availability displays are convenience only.

| Area | Implemented capabilities |
| --- | --- |
| Customer | Register, sign in, search and filter events, view event details from discovery, reserve a quantity of tickets, review booking history and cancel an eligible booking |
| Administrator | Create and edit events, add seats, and soft-archive events; administrators can also book and cancel their own bookings as customers |
| Backend | Argon2id password hashes, fixed-policy HS256 access tokens, database-backed roles, PostgreSQL constraints, row-locked booking transactions, price snapshots and guarded migrations |
| Quality | PostgreSQL integration tests, concurrent booking and cancellation tests, frontend unit tests, Playwright journeys, generated API contract checks, lint, type checking and CI |

There is no payment gateway. “Reserve” creates a booking record and allocates inventory; it does not charge money.

## Capabilities

### Authentication and sessions

- Registration accepts a name, email and password. The backend trims the name, normalizes the email by trimming and case-folding it, and always assigns the role `user`.
- Registration rejects unexpected request fields. A caller cannot submit an administrator role.
- Passwords are stored as Argon2id hashes. Unknown-email login attempts perform a dummy password verification so they follow a comparable password-hashing path.
- Login returns a bearer access token with a 30-minute lifetime and a safe user summary. Tokens use HS256 with a configured secret, issuer and audience. The algorithm is fixed by the server.
- The browser stores the access token in tab-scoped `sessionStorage`. On a same-tab reload, the application validates the token through `GET /api/auth/me` and restores the current user from the database.
- A rejected or expired token is cleared and the user is returned to sign-in. Logout clears the token and cached application data.
- Every protected API request resolves the current user and role from PostgreSQL. A role in the browser or token is not authoritative.

### Event discovery

- Authenticated customers see active events whose start time is later than PostgreSQL’s current time.
- Sold-out events remain visible and are marked unavailable for booking.
- Search combines name and venue case-insensitive partial matches, category case-insensitive exact matching, start-time bounds and inclusive price bounds.
- Results sort by start time and event UUID, and use bounded pages of up to 100 events.
- Event details are opened from the discovery results. The API does not currently expose a separate event-by-ID read endpoint, so a direct detail URL or a browser refresh cannot rehydrate the event without discovery state or cached data.
- The interface includes loading, retry, empty-result, sold-out and booking-conflict states.

### Event administration

- A trusted operator creates an administrator through the interactive `create-admin` command. Passwords are entered with a hidden prompt and are not passed as command-line arguments.
- Administrators can create events, replace the editable event fields, add ticket capacity and soft-archive events.
- Event codes are trimmed, uppercased and unique across active and archived events. The database keeps an archived event’s code reserved.
- Initial capacity must be a positive integer. Adding seats increases both total and available capacity by the requested amount and cannot exceed PostgreSQL’s integer limit.
- Capacity cannot be reduced through the API. Adding seats is rejected once the event has started.
- If any booking history exists, including cancelled bookings, the event’s start time cannot be changed.
- Archiving hides an event from discovery and prevents new bookings. Existing booking history is retained.

### Booking

- Customers select a positive whole-number quantity. The server reads the current ticket price and computes the total; clients cannot supply a price or booking total.
- Booking checks that the event is active, has not started according to PostgreSQL time, has enough seats and fits the supported `NUMERIC(12,2)` total.
- A successful booking stores the ticket quantity, per-ticket price snapshot, total price, timestamp and `confirmed` status.
- Booking history is scoped to the authenticated customer and includes confirmed and cancelled records.
- A customer may cancel their own confirmed booking before event start. The event inventory is restored in the same transaction as the status change.
- A completed booking POST is not idempotent. The interface prevents duplicate clicks while a request is in flight and gives an “check My bookings” recovery path when the result is ambiguous; it does not automatically replay the request.

## Technology stack

Versions below come from the repository’s pinned dependency files and runtime configuration.

| Layer | Technology | Responsibility |
| --- | --- | --- |
| Frontend | React 19, TypeScript 5.9, Vite 8, Tailwind CSS 4 | Responsive single-page application and typed API client |
| UI behavior | React Router 7, TanStack Query 5, Motion, GSAP, ScrollTrigger, Lenis | Routing, server-state cache, transitions and optional desktop scrolling effects |
| Backend | Python 3.12, FastAPI 0.166, Pydantic 2, SQLAlchemy 2 | HTTP API, request validation, application services and persistence |
| Database | PostgreSQL 16, psycopg 3 | Durable records, constraints, locks and transaction boundaries |
| Authentication | Argon2id via argon2-cffi; PyJWT with fixed HS256 | Password verification and signed access tokens |
| Schema evolution | Alembic 1.20 | Ordered, reviewable PostgreSQL migrations |
| Tests | pytest, FastAPI TestClient/HTTPX, Vitest, Testing Library, Playwright | Unit, API, PostgreSQL integration and browser workflow coverage |
| Quality and CI | Ruff, Mypy, ESLint, Prettier, TypeScript, GitHub Actions | Static checks, generated contract validation and repeatable CI |
| Local infrastructure | Docker Desktop, Docker Compose | Local PostgreSQL service |

The API and frontend are separate deployable processes during local development, but the backend itself is a modular monolith: routers, services, schemas and database models run in one FastAPI application. There are no microservices, queues, cache servers or external payment services.

## Architecture

The browser renders the React application. It calls the FastAPI REST API with JSON requests and, where required, a bearer token. FastAPI validates input, resolves the current database user, invokes the relevant service and uses a SQLAlchemy session to read or change PostgreSQL state.

~~~mermaid
flowchart LR
    Person["Customer or administrator"]
    Browser["Browser"]
    React["React application"]
    API["FastAPI REST API"]
    Auth["Authentication and role dependencies"]
    Routes["API routers"]
    Services["Application services"]
    ORM["SQLAlchemy session and models"]
    DB[("PostgreSQL 16")]
    CLI["create-admin CLI"]
    Alembic["Alembic migrations"]

    Person --> Browser
    Browser --> React
    React -->|"JSON and bearer token"| API
    API --> Auth
    Auth --> Routes
    Routes --> Services
    Services --> ORM
    ORM --> DB
    DB --> ORM
    ORM --> Services
    Services --> API
    API --> React
    CLI --> Services
    CLI --> ORM
    Alembic --> DB
~~~

The main boundaries are:

- **Frontend:** forms, routes, display formatting, transient feedback and a query cache. It does not decide whether a user is an administrator or whether a seat is truly available.
- **API routes:** bind HTTP methods and paths to Pydantic schemas, dependencies and response models.
- **Dependencies:** parse bearer credentials, validate JWT claims, resolve the user by UUID and enforce the current database role where an administrator is required.
- **Services:** implement event changes, booking allocation, cancellation, login, registration and controlled administrator provisioning.
- **SQLAlchemy and PostgreSQL:** persist domain records, enforce schema constraints and coordinate concurrent state changes.
- **Alembic:** creates the users, events and bookings schema through three ordered revisions.

### Backend request flow

CORS and response middleware wrap requests. FastAPI validates route parameters and Pydantic request bodies before entering a service. Protected routes resolve authentication; administrator routes then check the user’s current database role.

~~~mermaid
flowchart TD
    Request["HTTP request"]
    Middleware["CORS and response middleware"]
    Route["FastAPI route"]
    Validate["Validate path, query and body"]
    Public{"Public route?"}
    Bearer["Parse bearer token and validate HS256 claims"]
    User["Resolve subject to current database user"]
    Admin{"Administrator required?"}
    Service["Run application service"]
    Transaction["SQLAlchemy transaction"]
    DB[("PostgreSQL")]
    Response["Typed success response"]
    Error["Safe error envelope"]

    Request --> Middleware --> Route --> Validate
    Validate -->|"Invalid"| Error
    Validate --> Public
    Public -->|"Yes"| Service
    Public -->|"No"| Bearer
    Bearer -->|"Invalid or expired"| Error
    Bearer -->|"Valid"| User
    User -->|"Missing account"| Error
    User --> Admin
    Admin -->|"Yes"| AdminCheck{"Current role is admin?"}
    AdminCheck -->|"No"| Error
    AdminCheck -->|"Yes"| Service
    Admin -->|"No"| Service
    Service --> Transaction --> DB
    DB --> Transaction --> Service
    Service --> Response
~~~

### Frontend design

The frontend starts from `src/main.tsx` in React Strict Mode. `AppProviders` creates the TanStack Query client, authentication context, toast provider and scroll-motion provider. React Router provides the sign-in/register routes and authenticated application layout.

The authentication context holds the current user and session status. Protected navigation waits for `GET /api/auth/me` when a token exists. The admin route uses the user role for presentation, while the API repeats the authorization check on every protected operation.

The API client is generated from the checked-in FastAPI OpenAPI document using Hey API. A small adapter centralizes bearer-token attachment, API error normalization, unauthorized-session clearing and handling of empty `204` responses. Query invalidation refreshes event availability and booking history after a successful booking, cancellation or admin change.

The interface follows system light/dark preference through CSS media queries. It uses responsive layouts, visible focus styles, a skip link, labelled controls, status announcements and native modal dialogs. Motion respects reduced-motion preference; Lenis/GSAP is loaded only for a fine-pointer desktop when reduced motion is not requested. Touch and narrow-screen users retain native scrolling.

## Authentication and session lifecycle

A JWT contains the user subject, issuer, audience, issued-at time and expiry. It does not contain a role. On each protected request, the API checks the token signature and registered claims, parses the subject as a UUID and loads that account. The database role can therefore be changed or the account removed without waiting for a stale role claim to expire.

~~~mermaid
flowchart TD
    Start["Open application"]
    TokenPresent{"Token in this tab's sessionStorage?"}
    Anonymous["Show sign-in or registration"]
    Credentials["Submit email and password"]
    Login["POST /api/auth/login"]
    Verify{"Credentials valid?"}
    Issue["Issue signed HS256 token with 30-minute expiry"]
    Store["Store token in sessionStorage"]
    Restore["GET /api/auth/me"]
    Request["Protected request with bearer token"]
    Validate["Validate signature, expiry, issuer and audience"]
    Resolve["Load current user and role from PostgreSQL"]
    Allowed{"Token and account valid?"}
    App["Show authenticated application"]
    Clear["Clear token and return to sign-in"]
    Logout["User signs out"]

    Start --> TokenPresent
    TokenPresent -->|"No"| Anonymous
    TokenPresent -->|"Yes"| Restore
    Anonymous --> Credentials --> Login --> Verify
    Verify -->|"No"| Anonymous
    Verify -->|"Yes"| Issue --> Store --> App
    Restore --> Allowed
    App --> Request --> Validate
    Validate --> Resolve --> Allowed
    Allowed -->|"Yes"| App
    Allowed -->|"No"| Clear
    App --> Logout --> Clear
~~~

Session storage is intentionally tab-scoped, not a long-lived browser store. It remains readable by same-origin JavaScript, so the design still depends on preventing script injection. Logout clears the browser token but does not revoke a copied stateless token before its expiry.

## Customer journey

The normal journey starts with registration or login. Discovery and search are authenticated, and booking eligibility is always rechecked by the API at submission time.

~~~mermaid
flowchart TD
    Customer["Customer"]
    Auth["Register or sign in"]
    Discover["Open upcoming event discovery"]
    Search["Search or filter events"]
    Select["Open an event from results"]
    Availability{"Seats available and event not started?"}
    Quantity["Choose ticket quantity"]
    Submit["Submit booking request"]
    ServerCheck{"Server confirms event, time and inventory?"}
    Confirm["Show booking confirmation"]
    History["Open My bookings"]
    Cancel["Request cancellation"]
    CancelCheck{"Owner, confirmed booking and before start?"}
    Restored["Mark cancelled and restore seats"]
    Retry["Refresh or review booking history"]
    Done["Continue browsing"]

    Customer --> Auth --> Discover
    Discover --> Search --> Select --> Availability
    Availability -->|"No"| Discover
    Availability -->|"Yes"| Quantity --> Submit --> ServerCheck
    ServerCheck -->|"No"| Retry --> Discover
    ServerCheck -->|"Yes"| Confirm --> History
    History --> Cancel --> CancelCheck
    CancelCheck -->|"No"| History
    CancelCheck -->|"Yes"| Restored --> Done
~~~

The detail page receives event data from discovery route state or the query cache because the backend contract has no event-by-ID read endpoint. The booking endpoint remains authoritative even when the detail page’s availability display has become stale.

## Booking transaction and concurrency

A read followed later by an uncoordinated write is unsafe: two requests can both observe one available seat. The service instead selects the active event row with `SELECT ... FOR UPDATE`. Competing bookings for that event wait for the row lock, then each checks the newly committed availability.

Inside the same SQLAlchemy transaction, the service reads PostgreSQL `clock_timestamp()`, checks the start boundary and inventory, computes the total with `Decimal`, decrements availability and inserts the booking with its price snapshot. It commits both writes together. Any exception rolls the transaction back.

~~~mermaid
flowchart TD
    Request["POST booking with event ID and ticket count"]
    Begin["Begin database transaction"]
    Lock["Select active event row FOR UPDATE"]
    Exists{"Active event exists?"}
    Clock["Read PostgreSQL clock_timestamp()"]
    Started{"starts_at is later than database time?"}
    Seats{"Available seats cover quantity?"}
    Amount{"Total fits NUMERIC(12,2)?"}
    Decrement["Decrease available_seats"]
    Insert["Insert confirmed booking with ticket-price snapshot"]
    Commit["Commit inventory and booking together"]
    Success["Return booking response"]
    Reject["Raise controlled not-found, started, inventory or amount error"]
    Rollback["Roll back transaction"]

    Request --> Begin --> Lock --> Exists
    Exists -->|"No"| Reject
    Exists -->|"Yes"| Clock --> Started
    Started -->|"No"| Reject
    Started -->|"Yes"| Seats
    Seats -->|"No"| Reject
    Seats -->|"Yes"| Amount
    Amount -->|"No"| Reject
    Amount -->|"Yes"| Decrement --> Insert --> Commit --> Success
    Reject --> Rollback
    Insert -->|"Database failure"| Rollback
~~~

The database event-row lock serializes booking and other capacity-changing operations for the same event. PostgreSQL integration tests send independent concurrent requests, including ten requests for one seat, and assert that only one booking wins. The implementation does not claim a global serializable isolation level.

## Cancellation transaction

Cancellation first selects a booking scoped to both booking UUID and current user UUID, then locks the referenced event. It checks the stored booking status and PostgreSQL event-start boundary before changing the booking status and restoring the exact quantity.

~~~mermaid
flowchart TD
    Request["POST cancellation with booking ID"]
    Begin["Begin database transaction"]
    Owned["Select booking by ID and current user FOR UPDATE"]
    Found{"Owned booking exists?"}
    Event["Lock referenced event row FOR UPDATE"]
    Confirmed{"Booking status is confirmed?"}
    Clock["Read PostgreSQL clock_timestamp()"]
    BeforeStart{"Event starts after database time?"}
    Update["Set status cancelled and restore booked ticket count"]
    Commit["Commit both state changes"]
    Success["Return cancelled booking"]
    Reject["Return not-found, already-cancelled or started error"]
    Rollback["Roll back; leave status and inventory unchanged"]

    Request --> Begin --> Owned --> Found
    Found -->|"No"| Reject
    Found -->|"Yes"| Event --> Confirmed
    Confirmed -->|"No"| Reject
    Confirmed -->|"Yes"| Clock --> BeforeStart
    BeforeStart -->|"No"| Reject
    BeforeStart -->|"Yes"| Update --> Commit --> Success
    Reject --> Rollback
~~~

The booking row lock means two cancellation requests cannot both restore seats. Non-owners, including administrators, receive `404` for another user’s booking. A soft-archived event can still be reached by its existing booking record for eligible cancellation.

## Administrator workflow

Public registration never creates administrators. The command-line tool is the only implemented provisioning path. It prompts for name, email, password and confirmation, hashes the password with the same Argon2id helper, and refuses to silently promote an existing account.

~~~mermaid
flowchart TD
    Operator["Trusted operator with configured database access"]
    CLI["Run create-admin CLI"]
    Prompt["Prompt for name, email, password and confirmation"]
    Match{"Inputs valid and passwords match?"}
    Existing{"Email already exists?"}
    Hash["Hash password and insert role admin"]
    Admin["Administrator signs in"]
    Create["Create event"]
    Edit["Replace editable event fields"]
    Add["Add positive seat capacity"]
    Archive["Soft-archive event"]
    Discovery["Customers see active future events only"]
    KeepHistory["Existing bookings remain attached to archived event"]

    Operator --> CLI --> Prompt --> Match
    Match -->|"No"| CLI
    Match -->|"Yes"| Existing
    Existing -->|"Yes"| CLI
    Existing -->|"No"| Hash --> Admin
    Admin --> Create
    Admin --> Edit
    Admin --> Add
    Admin --> Archive
    Create --> Discovery
    Archive --> Discovery
    Archive --> KeepHistory
~~~

The administrator list itself shows upcoming active events. There is no restoration endpoint for archived events and no seat-reduction operation.

## Data model

All identifiers are PostgreSQL UUIDs. Event and booking timestamps use timezone-aware PostgreSQL columns. Event input timestamps must include an ISO-8601 UTC offset; the interface displays event and booking times in `Asia/Kolkata`. Currency is fixed to INR and API money values are serialized as decimal strings.

~~~mermaid
erDiagram
    USERS ||--o{ BOOKINGS : creates
    EVENTS ||--o{ BOOKINGS : receives

    USERS {
        uuid id PK
        text name
        text email UK
        text password_hash
        string role
        timestamptz created_at
        timestamptz updated_at
    }

    EVENTS {
        uuid id PK
        text event_code UK
        text name
        text venue
        text category
        timestamptz starts_at
        numeric ticket_price
        integer total_seats
        integer available_seats
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    BOOKINGS {
        uuid id PK
        uuid user_id FK
        uuid event_id FK
        integer tickets
        numeric ticket_price_at_booking
        numeric total_price
        timestamptz booked_at
        string status
    }
~~~

### Schema invariants

| Table | Important constraints and indexes |
| --- | --- |
| users | Primary key; unique email; role limited to `user` or `admin`; name must contain a non-whitespace character |
| events | Primary key; unique event code across active and archived rows; non-empty name, venue and category; non-negative `NUMERIC(12,2)` ticket price; positive total capacity; available capacity between zero and total capacity |
| bookings | Primary key; `RESTRICT` foreign keys to users and events; positive ticket quantity; non-negative price snapshot and total; status limited to `confirmed` or `cancelled`; indexes on `(user_id, booked_at, id)` and `event_id` |

`total_seats` and `available_seats` make the capacity invariant explicit. Booking changes only available seats; cancellation restores them; adding capacity increments both. The booking snapshot records the price at the time of purchase, so an administrator’s later price change does not rewrite historical booking amounts. The API computes `total_price = tickets × ticket_price_at_booking`; the numeric columns preserve fixed precision.

Event and user email normalization occurs in the application write paths. The database uniqueness constraints are exact-value uniqueness constraints; they are not functional lower-case indexes. Direct database writes that bypass the API should apply the same normalization policy.

Alembic history is linear: `0001_create_users` → `0002_create_events` → `0003_create_bookings`. The current head is `0003_create_bookings`.

## API reference

All paths below are prefixed by `/api`. FastAPI’s local interactive documentation is at http://localhost:8000/docs and the machine-readable schema is at http://localhost:8000/openapi.json.

| Group | Method and route | Purpose | Access |
| --- | --- | --- | --- |
| Authentication | `POST /auth/register` | Create a normal user | Public |
| Authentication | `POST /auth/login` | Authenticate and issue an access token | Public |
| Current user | `GET /auth/me` | Resolve the current profile and database role | Bearer token |
| Event discovery | `GET /events` | List upcoming active events | Bearer token |
| Event discovery | `GET /events/search` | Search and filter upcoming active events | Bearer token |
| Event administration | `POST /events` | Create an event | Administrator |
| Event administration | `PUT /events/{event_id}` | Replace all six editable fields | Administrator |
| Event administration | `POST /events/{event_id}/add-seats` | Increase total and available capacity | Administrator |
| Event administration | `DELETE /events/{event_id}` | Soft-archive an event; returns `204` | Administrator |
| Booking | `POST /events/{event_id}/book` | Reserve a positive ticket quantity | Bearer token |
| Booking | `GET /bookings/me` | List the current user’s bookings | Bearer token |
| Cancellation | `POST /bookings/{booking_id}/cancel` | Cancel an eligible owned booking | Bearer token |

### Request and response conventions

- Registration body: `name`, `email`, and `password`; password length is at least 12 characters. Unknown fields are rejected.
- Login body: `email` and `password`. Invalid email/password combinations use the same generic `401` response.
- Event create body: `event_code`, `name`, `venue`, `category`, `starts_at`, `ticket_price` as a decimal string, and positive integer `total_seats`.
- Full event replacement requires the six editable fields `event_code`, `name`, `venue`, `category`, `starts_at`, and `ticket_price`. Capacity and deletion state are not replaceable fields.
- Booking body contains `tickets` only. Client-supplied price or total is rejected.
- Search accepts `name`, `venue`, `category`, `start_from`, `start_to`, `min_price`, `max_price`, `page`, and `page_size`. Name and venue are escaped case-insensitive substrings; category is case-insensitive exact match; `start_from` is inclusive, `start_to` exclusive, and price bounds are inclusive. Combined filters use AND.
- Event and booking pages default to 20 results. Page size must be from 1 to 100; page number is bounded.
- Timestamps must contain an explicit UTC offset. Money uses `NUMERIC(12,2)` in storage and decimal strings in API JSON. Currency is `INR`.
- Error responses use an envelope with `error.code` and a safe, user-facing `error.message`.

## Security and data integrity

| Risk | Implemented control | Enforcement point |
| --- | --- | --- |
| Password disclosure | Argon2id password hashes; password hashes are omitted from response schemas | Registration/login service and response models |
| Weak token configuration | Require a configured secret with minimum byte length and reject common low-complexity patterns; require issuer and audience | JWT issuance and validation |
| Token substitution | Fixed HS256 verification plus required `sub`, `iss`, `aud`, `iat`, and `exp` claims | Authentication dependency |
| Stale role in a token | JWT carries no role; the current role is loaded from PostgreSQL on every protected request | Authentication dependency |
| Public privilege escalation | Public registration forbids extra fields and sets `role=user` itself | Request schema and registration service |
| Duplicate identity or event code | Unique database constraints plus normalized API writes | PostgreSQL and services |
| Invalid capacity or money | Checks in request schemas and named PostgreSQL constraints | Pydantic and database |
| Ticket overselling | Lock the event row before reading and decrementing inventory | Booking transaction |
| Partial booking or cancellation | Inventory and booking state commit or roll back together | SQLAlchemy transaction |
| Cross-user booking access | Owner-scoped history and cancellation queries | Booking service |
| Secret leakage in errors | Generic error envelope for unexpected failures; no SQL or hash details returned | FastAPI middleware |

CORS requires exact configured origins. Wildcards and origins with paths, queries or fragments are rejected; development origins must be loopback hosts and production origins must use HTTPS. The API allows only the implemented HTTP methods and headers and disables cookie credentials. API responses carry `Cache-Control: no-store`, `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`.

These controls do not constitute an independent security audit or a production certification.

## Errors and user feedback

Expected failures have stable status codes and error codes:

| Condition | HTTP | Error code |
| --- | ---: | --- |
| Invalid credentials or missing/invalid bearer token | 401 | `AUTHENTICATION_FAILED` |
| User lacks the required admin role | 403 | `FORBIDDEN` |
| Duplicate normalized email | 409 | `EMAIL_ALREADY_REGISTERED` |
| Event is missing or archived | 404 | `EVENT_NOT_FOUND` |
| Booking is not owned by the current user or does not exist | 404 | `BOOKING_NOT_FOUND` |
| Duplicate event code | 409 | `EVENT_CODE_ALREADY_EXISTS` |
| Event has started | 409 | `EVENT_ALREADY_STARTED` |
| Insufficient inventory | 409 | `INSUFFICIENT_SEATS` |
| Booking is already cancelled | 409 | `BOOKING_ALREADY_CANCELLED` |
| Booking history locks event rescheduling | 409 | `EVENT_START_TIME_LOCKED` |
| Invalid request or supported numeric limit | 422 | `VALIDATION_ERROR` |
| Unexpected internal failure | 500 | `INTERNAL_SERVER_ERROR` |

The frontend maps known errors to specific explanations, shows form errors close to the affected interaction, offers retries for failed reads and uses live-region toasts for completed actions. An ambiguous booking response is treated cautiously: the interface asks the customer to check booking history before retrying.

## Testing and quality

### Backend

The backend suite combines schema, API, authentication, event persistence, booking lifecycle, migration-target and OpenAPI tests. PostgreSQL is used for database integration behavior, including named constraints, rollback and concurrency using independent connections.

Run from the repository root after configuring a separate database named `incubyte_test` in `TEST_DATABASE_URL`:

~~~powershell
$env:ALEMBIC_DATABASE_TARGET = "test"
$env:TEST_DATABASE_URL = "postgresql+psycopg://incubyte:<url-encoded-password>@localhost:5432/incubyte_test"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check
.\.venv\Scripts\ruff.exe format --check
.\.venv\Scripts\mypy.exe
.\.venv\Scripts\python.exe -m pip check
~~~

Tests refuse to fall back to `DATABASE_URL` and check the target database name. Use a disposable test database; the suite creates test records and upgrades its schema. Do not point it at the development database or another persistent database.

### Frontend

From the frontend directory:

~~~powershell
npm ci
npm run format:check
npm run lint
npm run typecheck
npm run api:check
npm test
npm run build
npm audit --audit-level=high
~~~

Vitest and Testing Library cover component behavior, forms, API error handling, date and money formatting, query behavior and accessibility-related interactions. The generated client check regenerates into a temporary directory and compares it to the checked-in client and OpenAPI schema.

### Browser end-to-end and visual review

The Playwright configuration deliberately refuses to run unless `DATABASE_URL` names the isolated `incubyte_e2e` PostgreSQL database. CI provides a fresh PostgreSQL service, migrates it, provisions a test administrator and runs eight Chromium journeys. The journeys cover administrator event management, registration/login, session restoration and expiry, event search, booking, cancellation, ownership, ambiguous booking recovery and start-time locking.

Run only against a fresh, disposable E2E database. Start from the repository root with Python’s virtual environment activated and the E2E-only environment configured, then run from frontend:

~~~powershell
$env:APP_ENV = "development"
$env:ALEMBIC_DATABASE_TARGET = "development"
$env:DATABASE_URL = "postgresql+psycopg://incubyte:<url-encoded-password>@localhost:5432/incubyte_e2e"
$env:CORS_ORIGINS = "http://localhost:5173"
$env:JWT_SECRET = "<random secret of at least 32 bytes>"
$env:JWT_ISSUER = "incubyte-e2e"
$env:JWT_AUDIENCE = "incubyte-e2e-client"
$env:E2E_ADMIN_NAME = "E2E Administrator"
$env:E2E_ADMIN_EMAIL = "e2e-admin@example.com"
$env:E2E_ADMIN_PASSWORD = "<test-only password>"
$env:VITE_API_BASE_URL = "http://localhost:8000"

python -m alembic -c backend/alembic.ini upgrade head
python scripts/seed_e2e_admin.py
Set-Location frontend
npm run e2e
~~~

The E2E setup creates events and a test administrator in that disposable database. It does not seed or provision the normal development database. The Playwright suite uses Chromium; Firefox and WebKit are not configured. The visual review checks 390 px, 768 px and 1440 px layouts, light and dark color schemes, reduced motion, touch pointers, horizontal overflow and visible application states.

### Verified release checks

The current release verification ran the following checks against this working source:

| Check | Result |
| --- | --- |
| PostgreSQL backend suite | 263 passed |
| Ruff lint and format check | Passed |
| Mypy | Passed for 28 application source files |
| pip check | No broken requirements |
| Clean Alembic migration smoke | Fresh isolated database reached `0003_create_bookings`; schema verification and `alembic check` passed |
| Frontend dependency restore | `npm ci` completed from the lockfile |
| npm audit | Zero vulnerabilities |
| Frontend formatting, ESLint and TypeScript | Passed |
| Generated OpenAPI contract | Matched FastAPI schema |
| Vitest | 31 tests passed across 11 files |
| Production build | Passed |
| Chromium browser authentication smoke | 1 passed against isolated PostgreSQL: registration, login, same-tab session restoration and logout; the admin-backed suite was not rerun during this release pass |

Local results do not mean the GitHub Actions workflow has completed. The workflow runs on pushes and pull requests targeting `main`; verify its hosted result separately. No coverage percentage, load benchmark, Firefox/WebKit run or screen-reader audit is claimed.

## Local development

### Prerequisites

- Windows 10/11 with WSL 2 and Docker Desktop using the Linux container engine.
- Python 3.12.
- Node.js 22 or newer and npm; CI currently uses Node.js 24.
- Git and Docker Compose v2.
- PostgreSQL 16 is run locally through Docker Compose.

### Configure PostgreSQL and the backend

From PowerShell at the repository root:

~~~powershell
Copy-Item .env.example .env
notepad .env
~~~

Replace the example PostgreSQL password, database URL and JWT secret with local values. Generate a high-entropy signing secret with:

~~~powershell
python -c "import secrets; print(secrets.token_hex(32))"
~~~

The database URL must use a URL-encoded password if it contains reserved URL characters. Keep `.env` private; it is ignored by Git. `.env.example` contains placeholders only.

Start PostgreSQL:

~~~powershell
docker compose --env-file .env -f infrastructure/docker-compose.yml up -d --wait
~~~

The Compose service creates a persistent local Docker volume for the development database. It does not create sample events or an administrator.

Create and activate a Python environment, install pinned development dependencies, then load the local environment variables into the current shell:

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
Get-Content .env | ForEach-Object {
    if ($_ -match '^([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], "Process")
    }
}
$env:PYTHONPATH = "backend"
$env:ALEMBIC_DATABASE_TARGET = "development"
~~~

Apply the schema and start the API:

~~~powershell
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --reload --port 8000
~~~

The API root is at http://localhost:8000, OpenAPI JSON at http://localhost:8000/openapi.json and Swagger UI at http://localhost:8000/docs.

### Start the frontend

In a second PowerShell window, from the repository root:

~~~powershell
Set-Location frontend
Copy-Item .env.example .env.local
npm ci
npm run dev
~~~

Vite reads `frontend/.env.local`; `VITE_API_BASE_URL` defaults to `http://localhost:8000`. Open http://localhost:5173.

### Create the first administrator and event

A fresh database has no administrator or event catalogue. Create an administrator only from a trusted local shell, after loading the root `.env` variables as above:

~~~powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m app.cli create-admin
~~~

The command prompts for the account details and hides both password entries. Sign in through the frontend, open Manage events and create an event. Customers then need to register and sign in to discover it.

### Troubleshooting

- **CORS error:** set `CORS_ORIGINS` to the exact frontend origin, usually `http://localhost:5173`, then restart the API.
- **“We could not reach the service”:** start the API and frontend, confirm the API is reachable at `VITE_API_BASE_URL` (default `http://localhost:8000`), and allow the exact frontend origin in `CORS_ORIGINS`.
- **API cannot connect to PostgreSQL:** check Docker Desktop is running, Compose health, the database URL and that `DATABASE_URL` was loaded into the API process.
- **Login or registration returns a server error:** ensure the development database was migrated with `alembic upgrade head` and that the API points at the same database.
- **Login reports invalid server token configuration:** replace the example `JWT_SECRET` with a generated secret and configure both `JWT_ISSUER` and `JWT_AUDIENCE`.
- **No events appear:** a fresh database is intentionally empty. Use the `create-admin` command and create an event through the admin interface.

CI and browser-test databases are disposable; there is no persistent production database or deployed application.

## Configuration reference

The root `.env.example` is the source of the backend and Compose settings. The frontend has a separate `frontend/.env.example`.

| Variable | Purpose | Required | Example or safe form |
| --- | --- | --- | --- |
| `APP_ENV` | CORS environment policy | Yes | `development` |
| `ALEMBIC_DATABASE_TARGET` | Explicit migration target | Yes for migration commands | `development`, `test` or `migration-smoke` |
| `CORS_ORIGINS` | Exact browser origins allowed by the API | Yes | `http://localhost:5173` |
| `POSTGRES_VERSION` | Compose PostgreSQL image tag | Yes | `16-alpine` |
| `POSTGRES_DB` | Database created by the Compose initialization | Yes | `incubyte` |
| `POSTGRES_USER` | Local PostgreSQL role | Yes | `incubyte` |
| `POSTGRES_PASSWORD` | Local PostgreSQL password | Yes | Replace the placeholder locally |
| `POSTGRES_PORT` | Host port mapped to PostgreSQL | No | `5432` |
| `DATABASE_URL` | Development API and development migration connection | Yes | `postgresql+psycopg://.../incubyte` |
| `JWT_SECRET` | HS256 signing and verification key | Yes for login/token validation | Generate at least 32 random bytes |
| `JWT_ISSUER` | Required JWT issuer claim | Yes for token operations | `incubyte-ticket-booking-api` |
| `JWT_AUDIENCE` | Required JWT audience claim | Yes for token operations | `incubyte-ticket-booking-client` |
| `TEST_DATABASE_URL` | Dedicated backend integration-test database | Yes for backend tests | Must target PostgreSQL database `incubyte_test` |
| `VITE_API_BASE_URL` | Browser-visible API origin | No | `http://localhost:8000` |

`MIGRATION_SMOKE_DATABASE_URL` is used by the clean-migration CI job and must target a fresh `incubyte_migration_smoke` database. E2E job-only values such as `E2E_ADMIN_EMAIL` and `E2E_ADMIN_PASSWORD` belong only to a disposable E2E process environment; they are not required by the normal application.

## Repository structure

~~~text
.
├── backend/
│   ├── app/
│   │   ├── api/                  Routes and authentication dependencies
│   │   ├── core/                 Configuration, errors, password and JWT helpers
│   │   ├── db/                   SQLAlchemy base, session, clock and migration targets
│   │   ├── models/               User, event and booking tables
│   │   ├── schemas/              Pydantic request and response models
│   │   └── services/             Authentication, events and booking operations
│   ├── migrations/               Alembic environment and three schema revisions
│   └── tests/                    PostgreSQL integration and API contract tests
├── docs/
│   ├── design-reference/         Supplied visual reference
│   ├── implementation/           Frontend design and integration notes
│   ├── requirements-specification.md
│   ├── architecture.md
│   ├── acceptance-test-matrix.md
│   ├── tdd-plan.md
│   ├── decision-log.md
│   ├── ai-collaboration-plan.md
│   └── final-assessment-review.md
├── frontend/
│   ├── e2e/                      Playwright journeys and visual review
│   └── src/
│       ├── app/                  Bootstrap, providers and session context
│       ├── components/           Layout, dialogs, feedback, motion and shared UI
│       ├── features/             Auth, discovery, bookings and admin event screens
│       ├── lib/api/generated/    Generated OpenAPI client and schemas
│       └── styles/               Responsive theme and component styles
├── infrastructure/               Docker Compose PostgreSQL service
├── prompts/                      AI conversation archives, when supplied
├── scripts/                      OpenAPI export, isolated E2E setup and migration checks
├── .github/workflows/ci.yml      GitHub Actions verification jobs
├── .env.example                  Safe local configuration template
├── pyproject.toml                Ruff and Mypy configuration
└── README.md                     Project, architecture and setup documentation
~~~

Virtual environments, `node_modules`, local environment files, databases, caches and build/test outputs are local artifacts and are excluded from the source release.

## Continuous integration

The workflow in `.github/workflows/ci.yml` runs on pushes to `main` and pull requests targeting `main`. The jobs use fresh PostgreSQL services for backend integration, clean-migration and end-to-end work. The foundation job checks accepted documents and scaffold paths. The frontend job installs from the npm lockfile, audits dependencies, checks formatting/lint/types/OpenAPI, runs unit tests and builds the production bundle.

~~~mermaid
flowchart TD
    Trigger["Push to main or pull request targeting main"]
    Foundation["Foundation files and committed whitespace"]
    Backend["PostgreSQL backend: Ruff, Mypy, migrations and pytest"]
    Migration["Fresh migration database: empty check, upgrade, constraints and Alembic check"]
    Frontend["npm ci, npm audit, format, lint, TypeScript, API check, Vitest and build"]
    Browser["Fresh incubyte_e2e database, test admin and Playwright journeys"]
    Complete["CI jobs complete"]

    Trigger --> Foundation
    Trigger --> Backend
    Trigger --> Migration
    Trigger --> Frontend
    Trigger --> Browser
    Foundation --> Complete
    Backend --> Complete
    Migration --> Complete
    Frontend --> Complete
    Browser --> Complete
~~~

CI verifies source quality; it does not deploy the application.

## Engineering decisions and trade-offs

| Decision | Benefit | Trade-off |
| --- | --- | --- |
| Modular monolith with separate React client | Clear API, service and persistence boundaries without operational overhead | Backend layers share one process and release |
| PostgreSQL is the system of record | Transactions, constraints, timezone-aware timestamps and row locks support inventory invariants | Local setup needs PostgreSQL rather than an in-memory substitute |
| Database-backed role checks | Existing tokens immediately reflect role changes and account removal | Protected requests perform a database lookup |
| Controlled CLI administrator creation | Public registration cannot grant privilege; password is hidden from shell history | Initial admin provisioning requires trusted shell/database access |
| 30-minute HS256 token in sessionStorage | Simple bearer flow with tab-scoped persistence and short expiry | Same-origin script can read the token; logout cannot revoke a copied token early |
| PostgreSQL clock_timestamp for event boundaries | The API host clock cannot disagree with the authoritative booking clock | Tests need a clock dependency override for deterministic exact-boundary checks |
| NUMERIC(12,2) and decimal-string API values | Avoids binary floating-point money drift | Currency is fixed to INR and large totals are rejected |
| Soft archive and restrictive booking foreign keys | Booking history remains attached to an event | Archived event codes remain reserved and events cannot be restored through the UI |
| Ticket-price snapshot on each booking | Historical totals survive later event price changes | Stores the price twice: current event price and booking-time price |
| Unique, owner-scoped booking requests without idempotency keys | Keeps the v1 API small while protecting inventory | Retrying a completed booking POST can create a second booking if seats remain |
| PostgreSQL integration and concurrency tests | Exercises real constraints, transactions and locks | Requires an isolated PostgreSQL test service |

The accepted planning decisions are recorded in [docs/decision-log.md](docs/decision-log.md). The eight Foundation Pack documents are retained as planning and acceptance records; their historical planning wording is not the status of the application source described here.

## Limitations and scope

- There is no payment gateway, checkout processor, refund flow or real-money charge.
- There is no live deployment or production database.
- A fresh database contains no events and no admin account; both are created deliberately.
- There is no refresh-token or token-revocation-list endpoint. A copied token can remain valid until its 30-minute expiry.
- The frontend token is stored in `sessionStorage`, not an HttpOnly cookie.
- Booking requests have no idempotency key.
- The API has no event-by-ID read endpoint. The frontend detail page needs event data from discovery state or cache, so direct links and reloads do not independently fetch event details.
- Event search has no dedicated database indexes beyond the event-code unique constraint; no performance benchmark is claimed.
- There are no assigned seats, seat maps, waitlists, refunds, email notifications, rate limiting or analytics service.
- The test setup uses isolated disposable PostgreSQL databases. It is not a persistent production environment.
- No Firefox, WebKit, screen-reader, production-load or independent security-audit result is claimed.

## Possible next steps

The following are not implemented:

- Add an authenticated event-by-ID endpoint so event details can be reloaded or shared as direct links.
- Add idempotency support for booking requests and safe recovery after a client retry.
- Add an explicit token-revocation strategy or move to secure HttpOnly cookies with a corresponding CSRF design.
- Add operational deployment, managed PostgreSQL, backups, monitoring and rate limiting if the product moves beyond assessment scope.
- Add a payment provider only with a separately designed payment and refund lifecycle.

## Screenshots

These unaltered Playwright captures show the running application with synthetic test events and accounts.

**Event discovery - desktop**

![Event discovery page at the desktop viewport](docs/screenshots/discovery-1440-light.png)

**Event details and ticket selection - desktop**

![Event details and ticket selection page at the desktop viewport](docs/screenshots/event-detail-1440-light.png)

**Customer bookings - desktop**

![Customer bookings with booking status at the desktop viewport](docs/screenshots/bookings-desktop-light.png)

**Event management - desktop**

![Administrator event management page at the desktop viewport](docs/screenshots/admin-list-1440-light.png)

**Event discovery - mobile**

![Event discovery page at the mobile viewport](docs/screenshots/discovery-390-light.png)

## My AI Usage

Codex was used as the primary coding assistant for application implementation, test authoring, debugging, repository review and this documentation. The repository owner supplied the phase instructions and remains responsible for accepting product decisions, checking results and understanding the submitted code.

ChatGPT was used during planning and requirements review. One original assessment conversation is identified by a user-supplied share link in [prompts/chatgpt/SHARED_SESSIONS.md](prompts/chatgpt/SHARED_SESSIONS.md). The user reviewed that conversation, confirmed it contains no sensitive information and approved publishing this exact link; no conversation contents were retrieved or copied into the repository. The assessment-wide conversation inventory is incomplete. A [tool-by-tool session inventory](prompts/AI_SESSION_INVENTORY.md) records the evidence and gaps. Raw local Codex session logs exist but are not included because they contain internal reasoning records, tool traces and credential-shaped matches that require safe review before any public archive. The accepted collaboration plan also names Claude, Kimi and Grok as possible independent reviewers, but no records establish that those reviews occurred.

The assessment asks for original AI session exports or share links under the root `prompts` directory. The ChatGPT inventory remains incomplete, and no full conversation exports are currently archived. The raw Codex session records have not been published. Do not interpret the shared-link inventory or local raw logs as a complete, release-safe archive; all assessment-related sessions still need to be accounted for before the assessment package can be considered fully complete.

AI suggestions were treated as work to inspect and verify, not as proof. The final reported tests are tied to commands run against this working source; a local run is not the same as a hosted GitHub Actions result.

## Project status

The application source, migrations, automated tests and CI workflow are implemented. The project is intended to run locally and in CI; it is not deployed. PostgreSQL migration head is `0003_create_bookings`.

The submitted screenshots are from an existing Playwright visual-review run against an isolated E2E database. They are automated captures; no manual administrator or customer walkthrough is claimed. The prior release report recorded eight Playwright browser journeys passing, but those journeys were not rerun during this documentation-only remediation. The temporary verification database is isolated and disposable; it has no preloaded events or administrator.

The original application history does not visibly demonstrate a test-first Red-Green-Refactor sequence. Passing test results establish outcomes, not the order in which tests and implementation were written. No historical TDD sequence was reconstructed, and no defect was identified that justified adding a new example.

There is no license file in this repository; no license is asserted.
