# Requirements Specification — Event Ticket Booking System

**Version:** 1.0 (accepted baseline)  
**Date:** 10 December 2026  
**Status:** Accepted planning baseline; application implementation has not started. Decisions D-01 through D-19 are closed in `decision-log.md`.

## 1. Purpose

Build a full-stack, database-backed Event Ticket Booking System as a fresh assessment submission for Incubyte's Software Craftsperson Apprenticeship. The system must let users discover upcoming events, search and filter them, reserve a quantity of tickets, inspect their bookings and cancel eligible bookings. Administrators must manage events and add ticket capacity.

The implementation is evaluated not only by feature completeness, but by the quality of the **HOW**: test-first development, correctness, maintainability, clear Git history, thoughtful AI use and evidence of a working application.

## 2. Source-derived constraints

### 2.1 Assessment PDF

| Source location | Requirement / constraint |
|---|---|
| p. 1 | Backend must use Node.js/TypeScript with Express/NestJS, Python with Django/FastAPI, or Ruby with Rails. |
| p. 1 | A persistent database is required; an in-memory database alone is insufficient. |
| p. 1 | Registration and login are required; token-based authentication must secure protected endpoints. |
| p. 1 | Required auth, event and booking routes are listed in §7. |
| pp. 1–2 | Events have a unique ID, unique event code, name, venue, category, date/time, ticket price and available-seat count. |
| p. 2 | Event codes are unique on both creation and update. |
| p. 2 | Ticket quantity is a whole number of at least one and cannot exceed availability; invalid attempts must not change inventory. |
| p. 2 | Past events cannot be booked. |
| p. 2 | Each successful booking records user, event, ticket count, total price at booking-time price, booking timestamp and `confirmed`/`cancelled` status. |
| p. 2 | Only the booking owner may cancel, only before event start; cancellation returns inventory and cannot happen twice. |
| p. 2 | Frontend must be an SPA using HTML5, CSS3, Tailwind and React. |
| p. 2 | UI includes registration/login, upcoming-event dashboard, search/filter, quantity selection, disabled booking action when sold out or started, My Bookings and admin event/seat forms. |
| p. 2 | TDD must be visible as Red-Green-Refactor in commit history, especially for backend logic. |
| pp. 2–3 | Clean, readable, maintainable, documented code and SOLID/best-practice thinking are expected. |
| p. 3 | Commit frequently with descriptive messages. Every AI-assisted commit needs an AI co-author trailer after two blank lines. |
| p. 3 | README must contain a detailed section exactly titled **My AI Usage**, naming tools, explaining use and reflecting on impact. |
| pp. 3–4 | Preserve every AI chat session under a root-level `prompts/` folder, in original export format or a complete copy if export is unavailable. Do not summarize, edit or convert the history. The PDF allows redaction of credentials, personal information and local file paths. |
| pp. 3–4 | Deliver public GitHub repository or verified Git bundle, comprehensive README, setup instructions, screenshots and test report. Live deployment is optional. |
| p. 4 | Start a new repository; its first commit must be after receipt of this assessment. Do not reuse/adapt an earlier Incubyte assessment. Do not copy code from other developers/repositories. |

### 2.2 Job description and FAQ context

The job description emphasizes TDD, clean code, AI-assisted development with testing discipline, frequent small releases, pair programming, peer review, product-team collaboration, end-to-end ownership and continuous learning. Its stated values are quality with pragmatism, extreme ownership, proactive collaboration, pursuit of mastery, effective feedback and client success.

The FAQ says the submission is reviewed closely by developers; a live deployment and CI/CD are helpful, while code dumping/copy-pasting is discouraged. It describes the craft round as an evaluation of thought process, requirement questions and care in the work. It also says the technical interview is tailored to the candidate's resume/projects and expected fundamentals; there is no dedicated DSA round by default.

These are role and evaluation context, not extra functional requirements for the booking application.

## 3. Accepted technology baseline

The assessment permits Python with FastAPI. The accepted implementation stack is:

- **Backend:** Python + FastAPI.
- **Persistence:** PostgreSQL; SQLAlchemy 2.x; Alembic migrations.
- **Authentication:** 30-minute JWT access token; Argon2id password hashing; bearer-token transport; browser token storage in `sessionStorage`; no refresh token in v1.
- **Frontend:** React + TypeScript + Vite; HTML5; CSS3; Tailwind CSS.
- **Backend tests:** pytest and HTTPX; use a real PostgreSQL test database for transaction/locking integration tests.
- **Frontend tests:** Vitest + React Testing Library.
- **Browser-level tests:** Playwright for critical end-to-end journeys.
- **Quality/CI:** linting, type checks, backend/frontend tests and production builds in GitHub Actions; Docker Compose for reproducible local dependencies.

This stack is the accepted implementation baseline based on the permitted choices and the candidate's existing Python/React experience. It is not a stack mandated by Incubyte. Supporting policy choices are frozen in `decision-log.md`.

## 4. Actors and permissions

| Actor | Capabilities |
|---|---|
| Anonymous visitor | Register and log in only. Event listing, event search and all booking operations require authentication. |
| Authenticated user | View/search upcoming events, book tickets, view their own bookings and cancel their own eligible bookings. |
| Administrator | All authenticated-user capabilities plus create, update and soft-delete events and add seats. Admins may book as customers but may cancel only their own bookings. Admins are provisioned only through the controlled CLI command. |

**Authorization principle:** deny by default. A client-supplied role is never trusted. The server derives the current role from the authenticated account. An administrator may cancel only a booking they own; there is no admin override for another user's booking.

## 5. In-scope functionality

### 5.1 Authentication

- Register a user with name, email and password.
- Normalize email consistently and enforce uniqueness.
- Hash passwords; never store or return plaintext passwords.
- Log in with email/password and return a signed token on success.
- Require a signed JWT access token on every protected route, including event listing and search.
- Access-token lifetime is 30 minutes (`expires_in: 1800`); no refresh token is issued in v1.
- The SPA stores the access token only in `sessionStorage`, sends it as a Bearer token and clears it on logout or `401`; after expiry the user signs in again.
- Provide protected `GET /api/auth/me` so the SPA can restore the current user and current role after a same-tab reload.
- Resolve the current user and role from the database on protected requests; do not trust a client-supplied role or stale role claim.
- Distinguish unauthenticated requests (`401`) from authenticated but unauthorized requests (`403`).
- Public registration always creates a normal user and rejects a `role` field. Admin creation uses the controlled CLI command only.

### 5.2 Event discovery and search

- Return upcoming events.
- Search/filter by event name, venue, category, start-date/time range and ticket-price range.
- Return enough information for the UI to display event details, price and remaining availability.
- Event listing and search are authenticated.
- Include sold-out upcoming events in discovery; their booking action is disabled.
- Exclude past and soft-deleted events from normal discovery.
- Accept timezone-aware ISO-8601 timestamps with explicit offsets; display event times in `Asia/Kolkata`.

Accepted filter semantics:

- `name` and `venue`: case-insensitive partial match.
- `category`: trimmed, case-insensitive exact match (categories are free-form text, not a closed enum).
- `start_from`: inclusive lower timestamp.
- `start_to`: exclusive upper timestamp.
- `min_price` and `max_price`: inclusive bounds.
- Multiple supplied filters are ANDed.
- List/search results are paginated to keep responses bounded and sorted by `starts_at ASC, id ASC`.

### 5.3 Event administration

- Admin creates an event with event code, name, venue, category, start time, ticket price and initial capacity.
- Event code must be unique on create and update.
- Admin updates event details.
- Admin soft-deletes an event; booking history and event references remain intact.
- Admin adds a positive whole number of seats to an event only before it starts.
- Admin may create or maintain past-dated event records; they are not discoverable as upcoming and cannot be booked.

Accepted inventory rule: initial creation sets `total_seats` and `available_seats` to the same value. Adding `n` seats increases both values by `n`, preserving the number of already-allocated tickets. Capacity is not edited through the general event update route; it is changed only through the add-seats route. There is no seat-reduction endpoint in the assessment.

### 5.4 Booking

- An authenticated account books a positive whole-number quantity for an event.
- The server is authoritative for event existence, start time, current availability and current ticket price.
- A successful booking decrements available inventory and creates a `confirmed` booking atomically.
- Persist the ticket price snapshot and total amount calculated by the server; do not trust a client-supplied price or total.
- Reject an event that has started or passed.
- Reject an invalid quantity or insufficient inventory without changing inventory.

### 5.5 Booking history and cancellation

- A user can view their bookings, including both confirmed and cancelled records.
- A user can cancel only their own confirmed booking and only while the event has not started. The same rule applies to administrators booking as customers.
- Cancellation marks the booking `cancelled` and restores exactly the number of tickets originally reserved.
- A cancelled booking cannot be cancelled again.
- Cancellation and inventory restoration are one database transaction. An existing booking remains cancellable before the event starts even if the event has since been soft-deleted.

### 5.6 Frontend

- Registration and login forms.
- Upcoming-event dashboard/homepage.
- Event search and filters.
- Ticket quantity selection and booking action.
- Disable booking action when sold out or event has started; backend still revalidates every booking.
- Keep the access token in `sessionStorage` only; restore the current profile through `/api/auth/me`; clear the token and return to login after a `401` or explicit logout. No refresh flow is implemented.
- My Bookings list with status and eligible cancellation action.
- Admin forms for create, update, delete and add-seats operations.
- Responsive, accessible, visually polished SPA with clear loading, empty, success and error states.

## 6. Out of scope for the assessment baseline

Unless the core implementation is complete and verified, do not add:

- Payment processing, refunds, tax calculation or invoices.
- Email/SMS/OTP verification or notifications.
- Seat maps, seat-level assignment, waitlists or queueing.
- WebSockets/live seat updates.
- Redis/distributed locks or microservices.
- Recommendation/AI features.
- Complex analytics, promotions or multi-currency checkout.

These are not required by the assessment and would increase delivery risk. A future enhancement must not compromise the required test and documentation evidence.

## 7. REST API contract

All routes use the `/api` prefix. `{event_id}` and `{booking_id}` are UUID path parameters in the accepted design. Protected routes use `Authorization: Bearer <access-token>`. The SPA stores the 30-minute access token in `sessionStorage`; no cookies or refresh tokens are used in v1.

| Method and route | Auth | Purpose | Success |
|---|---|---|---|
| `POST /api/auth/register` | Public | Create normal user | `201 Created` |
| `POST /api/auth/login` | Public | Authenticate and issue a 30-minute access token | `200 OK` |
| `GET /api/auth/me` | Authenticated | Return the current user profile and database-backed role for session rehydration | `200 OK` |
| `GET /api/events` | Authenticated | List upcoming events | `200 OK` |
| `GET /api/events/search` | Authenticated | Search/filter upcoming events | `200 OK` |
| `POST /api/events` | Admin | Create event | `201 Created` |
| `PUT /api/events/{event_id}` | Admin | Update event details | `200 OK` |
| `DELETE /api/events/{event_id}` | Admin | Soft-delete event; preserve history | `204 No Content` |
| `POST /api/events/{event_id}/book` | Authenticated | Book a quantity of tickets | `201 Created` |
| `POST /api/events/{event_id}/add-seats` | Admin | Increase event capacity | `200 OK` |
| `GET /api/bookings/me` | Authenticated | List current user's bookings | `200 OK` |
| `POST /api/bookings/{booking_id}/cancel` | Booking owner | Cancel an eligible booking | `200 OK` |

The assessment lists the required routes on pp. 1–2 and labels the Events group “Protected”. Therefore both listing and search require authentication (D-01). `GET /api/auth/me` is an additional support endpoint for safe SPA session restoration; it does not replace any required route.

### 7.1 Request contracts

**Register**

```json
{
  "name": "Ada Lovelace",
  "email": "ada@example.com",
  "password": "<user-supplied-secret>"
}
```

The public request does not accept a `role` field; an extra `role` field returns `422`. A CLI-only operator command creates admin accounts.

**Login**

```json
{
  "email": "ada@example.com",
  "password": "<user-supplied-secret>"
}
```

Successful login returns a 30-minute bearer access token. Example response shape (token value abbreviated):

```json
{
  "access_token": "<signed-jwt>",
  "token_type": "bearer",
  "expires_in": 1800,
  "user": { "id": "<uuid>", "name": "Ada Lovelace", "email": "ada@example.com", "role": "user" }
}
```

There is no refresh token. `GET /api/auth/me` returns the current safe user summary and database-backed role for a restored same-tab session. Neither endpoint returns a password or password hash.

**Create event**

```json
{
  "event_code": "CONF-2027-01",
  "name": "Engineering Conference",
  "venue": "Main Hall",
  "category": "conference",
  "starts_at": "2027-02-14T09:00:00+05:30",
  "ticket_price": "1200.00",
  "total_seats": 250
}
```

`ticket_price` is represented as a decimal string in JSON to avoid binary floating-point ambiguity. The API validates a non-negative amount with at most two decimal places. The application currency is fixed to INR; event and booking responses include `currency_code: "INR"` and monetary values as decimal strings.

**Update event**

The accepted `PUT` body is a full replacement of all six editable fields (`event_code`, `name`, `venue`, `category`, `starts_at`, `ticket_price`); all six are required. Missing fields return `422`. It does not accept `available_seats`, `total_seats` or `deleted_at`; capacity changes use the dedicated add-seats operation. If any booking record exists (confirmed or cancelled), `starts_at` must equal its persisted value or the request returns `409 EVENT_START_TIME_LOCKED`.

**Book tickets**

```json
{ "tickets": 2 }
```

**Add seats**

```json
{ "seats": 50 }
```

All quantities must be strict positive JSON integers; reject `0`, negative numbers, decimal values, strings and booleans. A successful booking response includes the booking ID, user/event references, ticket quantity, `ticket_price_at_booking`, `total_price`, booking timestamp, status and `currency_code: "INR"`. Event responses include `available_seats`, `total_seats`, `ticket_price` and `currency_code: "INR"`; all monetary amounts are JSON decimal strings.

### 7.2 Search query

`GET /api/events/search?name=engineering&venue=main&category=conference&start_from=2027-01-01T00:00:00Z&start_to=2027-03-01T00:00:00Z&min_price=0&max_price=2000&page=1&page_size=20`

All filters are optional. Date/time query values must include an explicit UTC offset. Invalid ranges (for example, `start_from >= start_to` or `min_price > max_price`) return `422` rather than silently swapping bounds. Both endpoints return only upcoming, non-deleted events.

### 7.3 Error contract

Use a consistent JSON error envelope and stable machine-readable codes, for example:

```json
{
  "error": {
    "code": "INSUFFICIENT_SEATS",
    "message": "The requested number of tickets is not available."
  }
}
```

Accepted HTTP mapping:

| Status | Meaning |
|---|---|
| `401` | Missing, invalid or expired authentication token. |
| `403` | Authenticated account lacks the required role. |
| `404` | Resource not found, soft-deleted event, or booking not owned by the caller (to avoid revealing another user's booking). |
| `409` | Business-state conflict: duplicate event code, insufficient inventory, event already started, already-cancelled booking, start-time change after booking history (`EVENT_START_TIME_LOCKED`), or another disallowed state change. |
| `422` | Request body or query parameter fails schema/field validation. |
| `500` | Unexpected server failure; do not expose stack traces, credentials or internal details. |

Exact status-code conventions are implementation decisions, not specified by Incubyte. They are accepted for this baseline and must be tested consistently. Use `404` for an already soft-deleted event on update/booking/add-seats and for another user's booking on cancellation. The first successful soft-delete returns `204`.

## 8. Business rules and invariants

1. **Unique identity:** each event has an immutable primary ID; event code is unique. The accepted normalization trims whitespace and stores uppercase codes; uniqueness applies to active and soft-deleted records.
2. **Capacity bounds:** `total_seats > 0` and `0 <= available_seats <= total_seats`; event creation requires positive total capacity.
3. **Booked quantity:** booking quantity is a whole integer `>= 1`.
4. **No overselling:** successful confirmed bookings can never consume more seats than available.
5. **No past booking:** booking is rejected when `starts_at <= PostgreSQL clock time`; the equality boundary is not bookable. All event-time inputs must include an explicit UTC offset; display uses `Asia/Kolkata`.
6. **Booking price:** `total_price = ticket_price_at_booking * tickets`; price and total are server-calculated and persisted.
7. **Inventory atomicity:** booking row creation and inventory decrement commit or roll back together.
8. **Cancellation ownership:** only the booking owner may cancel.
9. **Cancellation timing:** cancellation is rejected when `starts_at <= authoritative_database_time`.
10. **Single cancellation:** only a `confirmed` booking can transition to `cancelled`; the transition and inventory restoration happen once in one transaction.
11. **Inventory restoration:** cancellation adds exactly the booking's `tickets` to `available_seats`, never more than `total_seats`.
12. **Admin boundary:** only an admin can create/update/soft-delete events or add seats. Public registration cannot create admins; an operator-only CLI creates them. An admin can book as a customer but cannot cancel another user's booking.
13. **History preservation:** soft deletion sets `deleted_at`; it never removes the event row or booking history. Deleted events cannot be discovered/booked/updated or receive added seats, but owners may cancel their existing eligible bookings before start.
14. **Historical price:** subsequent event-price edits do not alter prior booking totals.
15. **Server authority:** frontend disabled states improve UX but do not replace backend validation.
16. **Event start-time immutability:** once any booking row exists, including cancelled bookings, an event start-time change is rejected. The update and booking flows serialize on the event row.
17. **Seat additions:** adding seats is rejected after event start; successful additions increase total and available seats equally.
18. **INR money:** all prices and totals use decimal arithmetic and the single `INR` currency; no multi-currency support.
19. **JWT session:** access token lifetime is 30 minutes; the browser stores it in `sessionStorage`, no refresh token is issued, and expiry requires a new login. Logout clears local browser state but does not revoke a copied stateless token before expiry.

## 9. Non-functional acceptance expectations

- **Correctness:** all business rules above are enforced in backend services and at database level where possible.
- **Security:** password hashing, signed/expiring tokens, server-side role checks, input validation, safe error responses and secret-free repository history.
- **Consistency:** PostgreSQL transactions/constraints protect inventory and booking history.
- **Maintainability:** clear route/service/model/schema boundaries, readable naming, small cohesive functions and meaningful documentation.
- **Testability:** deterministic unit tests plus integration tests against PostgreSQL; concurrency tests must use actual concurrent database connections.
- **Usability:** responsive SPA with accessible controls and complete loading/empty/error/success feedback.
- **Reproducibility:** documented local setup, migrations, test commands and CI results.

## 10. Submission and interview evidence

Required by the assessment:

- A fresh public GitHub repository or a verified Git bundle.
- A comprehensive README with project explanation, local backend/frontend setup, screenshots and **My AI Usage**.
- A test report showing actual test results.
- A root-level `prompts/` folder containing every AI session exactly as exported/saved or a complete copy where no export exists.
- AI co-author trailer on every AI-assisted commit, following the two-blank-line convention in the assessment.
- First repository commit after receipt of the assessment.

Optional but beneficial: deployed live application and CI/CD pipeline. The FAQ calls deployment and CI/CD helpful, not mandatory.

## 11. Traceability summary

| Assessment item | Covered in this pack |
|---|---|
| Backend technology and persistent DB | §§3, 7; architecture.md |
| Auth and JWT | §§5.1, 7; architecture.md; tests AUTH-* |
| Event CRUD/search/add seats | §§5.2–5.3, 7; tests EVT-* and INV-* |
| Booking/cancellation rules | §§5.4–5.5, 8; architecture.md; tests BOOK-* and CAN-* |
| React/Tailwind SPA functionality | §5.6; tests UI-* |
| TDD and commit history | tdd-plan.md |
| AI co-author and prompt archive | ai-collaboration-plan.md and tdd-plan.md |
| README, screenshots, test report, deployment | §10; tdd-plan.md |
| Fresh repository and no copied code | §10; ai-collaboration-plan.md |

## 12. Specification freeze

There are no unresolved software/product decisions blocking repository setup or implementation. Decisions D-01 through D-19 are accepted in `decision-log.md`. The only remaining clarification is the onsite-training location with HR (D-18), which is unrelated to the software. Any change to an accepted decision must be recorded and propagated to this specification, `architecture.md` and the acceptance matrix before the affected code is changed.
