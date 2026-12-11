# Decision Log — Accepted Baseline Decisions

**Version:** 1.0  
**Decision date:** 10 December 2026  
**Status:** Accepted by the repository owner for the initial assessment version.  
**Scope:** These decisions close the product/technical ambiguities needed to write deterministic acceptance tests. They do not add requirements attributed to Incubyte.

## 1. Accepted decisions

| ID | Status | Accepted decision | Rationale / resulting contract |
|---|---|---|---|
| D-01 | **Accepted** | Event listing and search require authentication. | The assessment labels the Events group “Protected”. `GET /api/events` and `GET /api/events/search` return `401` without a valid bearer token. Registration and login remain public. |
| D-02 | **Accepted** | Administrators are created through a controlled CLI command only. | Public registration always creates `user`; it rejects an unexpected `role` field. A documented `create-admin` CLI prompts securely for credentials, hashes the password and creates an admin. There is no public admin-registration endpoint or seeded production password. The command fails safely if the email already exists. |
| D-03 | **Accepted** | The application uses INR only. | Money uses fixed-precision decimal values (`NUMERIC(12,2)`); API monetary values are decimal strings and identify `currency_code: "INR"`; UI formatting uses `en-IN` / `INR`. Multi-currency is out of scope. |
| D-04 | **Accepted** | All date/time inputs require an ISO-8601 timestamp with an explicit UTC offset; store instants as PostgreSQL `timestamptz`; display in `Asia/Kolkata`. | API responses use timezone-aware RFC 3339 timestamps (normalized to UTC is acceptable); comparisons use database time. Search boundaries are evaluated as instants. No naive local timestamps are accepted. |
| D-05 | **Accepted** | Event deletion is soft deletion. | `DELETE` sets `deleted_at` and returns `204`. Deleted events are omitted from list/search, cannot be booked, updated or receive added seats, and remain in the database so booking history and foreign keys remain valid. An owner may still cancel an existing confirmed booking before the event start. Event codes remain unique even after soft deletion. |
| D-06 | **Accepted** | Event start time cannot change once any booking record exists for that event. | “Any booking” includes confirmed and cancelled bookings. A request that changes `starts_at` returns `409 EVENT_START_TIME_LOCKED`; leaving it unchanged is allowed. If no booking exists, the admin may change it, including to a past date. Other editable fields and price may still change; old booking price snapshots remain unchanged. |
| D-07 | **Accepted** | Event categories are normalized free-form text, not a closed enum. | Trim surrounding whitespace, require a non-empty value, and compare case-insensitively for search. Common examples are concert, conference, sports and theatre; other categories are allowed. |
| D-08 | **Accepted** | JWT access tokens expire after 30 minutes, are stored in browser `sessionStorage`, and no refresh token is implemented in v1. | Login returns `access_token`, `token_type: "bearer"`, and `expires_in: 1800`. The SPA sends `Authorization: Bearer`. It stores the access token only in `sessionStorage`, clears it on logout or `401`, and returns the user to login after expiry. A same-tab reload can restore the session; the token is scoped to the browser tab session rather than persistent storage. There is no silent refresh or persistent `localStorage` token. |
| D-09 | **Accepted** | Adding seats after an event has started is rejected. | `POST /api/events/{event_id}/add-seats` returns `409 EVENT_ALREADY_STARTED` when `starts_at <= database time`; no inventory values change. |
| D-10 | **Accepted** | An admin may also act as a customer and book tickets. | Admin role grants event-management operations but does not remove customer capabilities or grant cancellation rights over other users. Admins can cancel only bookings they own and only before event start. |
| D-11 | **Accepted** | Use Argon2id; require passwords of at least 12 characters; validate JWT signature, fixed allowed algorithm, expiry, issuer and audience. Do not include rate limiting in the required v1 baseline. | The initial assessment scope prioritizes correctly tested authentication and authorization over adding a rate-limiting dependency. Rate limiting may be reconsidered only as a separately scoped enhancement with deterministic tests. JWT claims include `sub`, `iss`, `aud`, `iat`, and `exp`; the role is resolved from the current database record rather than trusted from a stale token claim. |
| D-12 | **Accepted** | Booking POSTs are not idempotent in v1; no idempotency-key mechanism is included. | Each separately accepted `POST /api/events/{event_id}/book` creates a separate booking when inventory permits. The UI prevents repeated clicks while one request is in flight, but a client/network retry after an accepted request can create another booking. This limitation is documented; payment/retry orchestration is out of scope. |
| D-13 | **Accepted** | Keep the required `PUT /api/events/{event_id}` and define it as full replacement of the editable event fields. | `event_code`, `name`, `venue`, `category`, `starts_at`, and `ticket_price` are all required. Missing fields or attempts to pass capacity/deletion fields return `422`. Inventory changes only through add-seats. |
| D-14 | **Accepted** | A caller who tries to cancel another user's booking receives `404`. | This avoids confirming that another user's booking ID exists. No booking or inventory state changes. |
| D-15 | **Accepted** | Event codes are trimmed and normalized to uppercase before persistence. | Uniqueness is case-insensitive in effect and applies across active and soft-deleted events. A duplicate on create or update returns `409`. |
| D-16 | **Accepted** | Store both `total_seats` and `available_seats`. | Creation requires positive `total_seats` and initializes both values equally; booking decreases availability only; cancellation increases availability only; adding `n` seats increases both by `n`. Maintain `0 <= available_seats <= total_seats`. No seat-reduction endpoint exists. |
| D-17 | **Accepted** | Search semantics are deterministic. | Name/venue are case-insensitive partial matches; category is case-insensitive exact match; `start_from` is inclusive; `start_to` is exclusive; price min/max are inclusive; filters combine with AND. Results sort by `starts_at ASC, id ASC` and use bounded pagination. |
| D-18 | **Accepted planning assumption — HR confirmation recommended** | Use Ahmedabad as the planning assumption for the one-month onsite bootcamp. | The FAQ gives Ahmedabad explicitly, while the job description says Pune/Ahmedabad. Confirm with HR before travel/accommodation arrangements. This is an employment logistics item and does not affect the software specification. |
| D-19 | **Accepted** | Admins may create or update events with past start times if no booking history prevents the update. | The assessment prohibits booking past events; it does not prohibit maintaining past-dated event records. Past-dated events are excluded from upcoming discovery and cannot be booked. The UI/admin forms may issue a clear warning but do not reject a past date solely because it is past. |

## 2. Cross-cutting implementation rules

1. **One authoritative clock:** booking, cancellation, upcoming-event filtering and add-seats eligibility compare against PostgreSQL time. The exact boundary `starts_at <= clock_timestamp()` is treated as already started.
2. **Soft-delete visibility:** a deleted event is not discoverable and cannot accept bookings, updates or seat additions. Its booking records remain readable through the owner's booking history and eligible for pre-start cancellation.
3. **Booking history locks rescheduling:** the event row is locked for booking and for a start-time-changing update. The update checks for any booking row while holding that lock, preventing a booking/update race from bypassing D-06.
4. **Current authorization:** every protected request validates the token and resolves the current user and role from the database. The frontend role is only a presentation hint; the API is authoritative.
5. **Token limitations:** logout clears the browser's session storage but does not revoke a previously copied stateless JWT. Such a token can remain valid until its 30-minute expiry. The initial version has no refresh or revocation-list mechanism.
6. **Money:** use decimal arithmetic end-to-end; never calculate money with binary floating point. Ticket-price snapshots and totals are returned as decimal strings with `currency_code: "INR"`.
7. **No exactly-once guarantee for booking requests:** inventory is concurrency-safe, but clients must not automatically retry a booking POST without user confirmation.

## 3. API support details settled by these decisions

- Required routes remain as stated in the assessment. Add `GET /api/auth/me` as a small protected support endpoint so a same-tab reload can rehydrate the current user/role from the server while the access token remains in `sessionStorage`.
- Login response: `access_token`, `token_type: "bearer"`, `expires_in: 1800`, and a safe user summary. Do not return password hashes.
- JWT must be signed with a fixed configured algorithm and secret/key, and validate signature, `exp`, `iss`, and `aud`. Never accept an algorithm selected by the token.
- Event `PUT` is full replacement for the six fields listed in D-13. It does not change `total_seats`, `available_seats`, or `deleted_at`.
- `DELETE` is soft deletion; first successful deletion returns `204`. A deleted event is thereafter treated as not found (`404`) by discovery, booking, update and add-seats routes.
- The CLI admin command is an operator tool, not an HTTP API. It reads credentials interactively (not as a command-line password argument), applies the same password policy/hash, and refuses an email already present rather than silently changing its role.

## 4. Change control

All decisions D-01 through D-19 are closed for the initial specification baseline. A later change must update this log and every affected requirement, architecture section, API contract and acceptance test before implementation. No implementation task may silently override an accepted decision.

The only non-software follow-up is D-18 HR confirmation; it does not block repository setup or application development.
