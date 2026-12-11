# Acceptance-Test Matrix

**Version:** 1.0 (accepted baseline)  
**Purpose:** Define observable behavior before implementation. This accepted baseline contains 116 cases across authentication, events, booking, cancellation, inventory, UI and delivery. Test IDs should be retained in test names or test documentation so results can be traced back to this matrix.

## 1. Test conventions

- “Expected” is the acceptance oracle; do not weaken it merely to make an implementation pass.
- API status codes follow the accepted contract in `requirements-specification.md`; any change requires an explicit update to the decision log and affected tests.
- Inventory assertions inspect persisted PostgreSQL state, not only the HTTP response.
- All transaction/concurrency tests use PostgreSQL and at least two independent DB sessions/connections.
- All policy-dependent expected results below are fixed by accepted decisions in `decision-log.md`; do not replace them with implementation-dependent behavior.
- Use an injected/frozen clock for exact event-start boundary tests; the production implementation compares against PostgreSQL time.

## 2. Authentication and authorization

| ID | Scenario / action | Expected result | Test level |
|---|---|---|---|
| AUTH-01 | Register with valid name, email and password | `201`; user persisted; password is hashed; role defaults to `user` | API + DB |
| AUTH-02 | Register an email already registered | `409`; no second user created | API + DB |
| AUTH-03 | Register duplicate email with different case/outer whitespace | Same identity is detected under the agreed normalization rule | API + DB |
| AUTH-04 | Attempt to include `role: admin` in public registration | `422`; no account is created and no public role escalation is possible | API + DB |
| AUTH-05 | Login with valid credentials | `200`; response includes JWT `access_token`, `token_type: bearer`, `expires_in: 1800` and safe user summary; no password/hash or refresh token | API |
| AUTH-06 | Login with wrong password or unknown email | Generic authentication failure; no token; no account enumeration detail | API |
| AUTH-07 | Call any protected route without token, including event list/search | `401`; no data mutation | API |
| AUTH-08 | Call protected route with malformed, tampered, wrong-issuer/audience or expired token | `401`; no data mutation | API |
| AUTH-09 | Normal user calls create/update/delete event or add-seats | `403`; event/inventory unchanged | API + DB |
| AUTH-10 | Admin calls an admin-only event operation | Operation succeeds when input is valid | API + DB |
| AUTH-11 | User role is demoted after token issuance, then uses old token | Request is denied as non-admin if role is resolved from current DB state | API + DB |
| AUTH-12 | Cancel a booking owned by a different account, including an admin account | `404`; no booking or inventory change | API + DB |
| AUTH-13 | Run the controlled `create-admin` CLI command with valid unique credentials | Admin account is created with Argon2id hash and `admin` role; command prompts for password rather than accepting it in shell history | CLI + DB |
| AUTH-14 | Run `create-admin` for an email already present | Command fails safely; existing account role and data are unchanged | CLI + DB |
| AUTH-15 | Call `GET /api/auth/me` with a valid token after a same-tab reload | `200`; returns current user profile and role from database; no password/hash | API + E2E |
| AUTH-16 | Use a correctly signed token whose expiry is in the past (test fixture; do not wait 30 minutes) | Protected request returns `401`; session is cleared and user must log in again; no refresh request occurs | API + E2E |
| AUTH-17 | Inspect browser storage after login, reload and logout | Token is in `sessionStorage` only; same-tab reload restores session via `/auth/me`; logout removes it; it is not written to `localStorage` or cookies | E2E |
| AUTH-18 | Call event listing and search anonymously | Both return `401`; after login both are accessible | API + E2E |
| AUTH-19 | Register with a password shorter than 12 characters | `422`; no user is created; a 12-character password meets the minimum-length rule | API + DB |
| AUTH-20 | Two different users have bookings, then each calls `GET /api/bookings/me` | Each response contains only the authenticated user's bookings; no other user's booking data is disclosed | API + DB |

## 3. Event creation, updates, listing and search

| ID | Scenario / action | Expected result | Test level |
|---|---|---|---|
| EVT-01 | Admin creates valid event with positive capacity | `201`; event fields persisted; initial `total_seats = available_seats` | API + DB |
| EVT-02 | Anonymous caller or normal user creates event | Anonymous receives `401`; normal user receives `403`; no event is created | API + DB |
| EVT-03 | Create another event with the same event code | `409`; existing event unchanged; no duplicate | API + DB |
| EVT-04 | Create code differing only by case/outer whitespace | Duplicate detection follows the agreed normalized-code policy | API + DB |
| EVT-05 | Update event code to a code already used by another event | `409`; original event retains its former values | API + DB |
| EVT-06 | Update an event without changing its own event code | Allowed; uniqueness check does not conflict with itself | API + DB |
| EVT-07 | List upcoming events | Only events with `starts_at` later than authoritative current time and not deleted are returned | API + DB |
| EVT-08 | List events when one upcoming event is sold out | Sold-out event remains visible; availability is zero | API + DB |
| EVT-09 | Search by partial event name | Matching events returned case-insensitively | API + DB |
| EVT-10 | Search by partial venue | Matching venues returned case-insensitively | API + DB |
| EVT-11 | Search by category | Only matching category returned under agreed category matching | API + DB |
| EVT-12 | Search with `start_from` lower boundary | Event exactly at inclusive lower boundary is included | API + DB |
| EVT-13 | Search with `start_to` upper boundary | Event exactly at exclusive upper boundary is excluded | API + DB |
| EVT-14 | Search with minimum and maximum price | Both boundaries are inclusive; out-of-range prices excluded | API + DB |
| EVT-15 | Search with several filters simultaneously | All filters are ANDed; only events matching every supplied filter appear | API + DB |
| EVT-16 | Search with invalid date or price range | `422`; no accidental broad/unfiltered result | API |
| EVT-17 | List/search across multiple pages | No duplicate or missing events between stable pages; page size is bounded | API + DB |
| EVT-18 | Admin updates price after a booking exists | Event's current price changes; existing booking total/snapshot does not | API + DB |
| EVT-19 | Create an event with zero/negative capacity or an invalid price, or include capacity fields in PUT | `422`; no event is created or existing event changed | API + DB |
| EVT-20 | Admin removes an event with booking history | First DELETE returns `204` and sets `deleted_at`; repeated DELETE returns `404`; event disappears from discovery/search; booking, update and add-seats treat it as `404`; booking history/FKs remain intact | API + DB |
| EVT-21 | Change `starts_at` after a confirmed booking exists | `409 EVENT_START_TIME_LOCKED`; event start time and all other event values remain unchanged | API + DB |
| EVT-22 | Change `starts_at` after only cancelled booking history exists | `409 EVENT_START_TIME_LOCKED`; any booking record locks the start time | API + DB |
| EVT-23 | Change `starts_at` before any booking exists, including to a past instant | Allowed when the full PUT body is valid; past-dated event is excluded from upcoming discovery | API + DB |
| EVT-24 | Send PUT with one or more required editable fields omitted, or include inventory/deletion fields | `422`; event remains unchanged; PUT is full replacement of the six documented editable fields | API + DB |
| EVT-25 | Create a new event using the code of a soft-deleted event | `409`; event codes remain unique across active and archived rows | API + DB |
| EVT-26 | Create/update event with a naive timestamp lacking UTC offset | `422`; no event mutation | API + DB |
| EVT-27 | Read event price from API and UI | API uses decimal string and `currency_code: INR`; UI formats as Indian rupees with two decimal places | API + UI |
| EVT-28 | Create an event with a non-empty custom category containing surrounding whitespace | Category is trimmed and stored; case-insensitive exact category search finds it; categories outside the PDF examples are accepted | API + DB |
| EVT-29 | Delete an event and then attempt to reuse its event code with different casing/whitespace | `409`; normalized event code remains reserved by the soft-deleted row | API + DB |
| EVT-30 | Race an admin start-time update to a past instant against a booking request for an event with no prior bookings | Event-row lock serializes both operations: either update wins and booking returns `409 EVENT_ALREADY_STARTED`, or booking wins and update returns `409 EVENT_START_TIME_LOCKED`; no booking is confirmed for a past-start event and no accepted start-time change occurs after a booking exists | PostgreSQL concurrency |
| EVT-31 | Race soft deletion against a booking request | Event-row lock serializes both operations: booking may complete before deletion, or deletion may complete and booking returns `404`; no booking is created after deletion commits and any earlier booking history remains intact | PostgreSQL concurrency |

## 4. Booking and inventory

| ID | Scenario / action | Expected result | Test level |
|---|---|---|---|
| BOOK-01 | Authenticated user books one available ticket | `201`; confirmed booking created; availability decreases by one | API + DB |
| BOOK-02 | User books multiple available tickets | `201`; availability decreases by exact quantity | API + DB |
| BOOK-03 | Submit `tickets = 0` | `422`; no booking; inventory unchanged | API + DB |
| BOOK-04 | Submit negative ticket quantity | `422`; no booking; inventory unchanged | API + DB |
| BOOK-05 | Submit a fractional quantity | `422`; no booking; inventory unchanged | API + DB |
| BOOK-06 | Submit string/boolean instead of strict integer | `422`; no booking; inventory unchanged | API + DB |
| BOOK-07 | Request more tickets than available | `409`; no booking; inventory unchanged | API + DB |
| BOOK-08 | Book an event with zero available seats | `409`; no booking; inventory remains zero | API + DB |
| BOOK-09 | Book a non-existent or soft-deleted event | `404`; no booking or inventory mutation | API + DB |
| BOOK-10 | Book an event whose start time is in the past | `409`; no booking or inventory mutation | API + DB |
| BOOK-11 | Book an event whose start time equals the authoritative current time | `409 EVENT_ALREADY_STARTED`; exact-start boundary is not bookable | API + DB |
| BOOK-12 | Book without valid authentication | `401`; no booking or inventory mutation | API + DB |
| BOOK-13 | Client submits altered ticket price or total in request | Server ignores/rejects client pricing; persisted amount uses current DB price | API + DB |
| BOOK-14 | Change event price after booking | Existing `ticket_price_at_booking` and `total_price` remain unchanged | API + DB |
| BOOK-15 | Force booking insert failure after tentative inventory decrement | Whole transaction rolls back; no booking and original availability restored | PostgreSQL integration |
| BOOK-16 | Ten simultaneous one-ticket requests against one available seat | Exactly one success; nine conflicts; one confirmed ticket; availability zero | PostgreSQL concurrency |
| BOOK-17 | M simultaneous one-ticket requests against N seats, where M > N | Exactly N successes; no more than N confirmed tickets; availability zero | PostgreSQL concurrency |
| BOOK-18 | Simultaneous booking requests against an event with sufficient inventory | All valid requests succeed up to capacity; final available count equals initial minus sold tickets | PostgreSQL concurrency |
| BOOK-19 | Admin books tickets as a customer | Booking succeeds under the same inventory/price rules and is owned by the admin account | API + DB |
| BOOK-20 | Submit two separate booking POSTs with sufficient inventory after the first request completed | Two distinct bookings are created; v1 has no idempotency-key semantics. The UI must prevent repeat clicks only while a request is in flight | API + DB + E2E |

## 5. Cancellation

| ID | Scenario / action | Expected result | Test level |
|---|---|---|---|
| CAN-01 | Owner cancels a confirmed booking before event start | `200`; status becomes `cancelled`; exact ticket quantity restored | API + DB |
| CAN-02 | Different user or admin who is not the booking owner attempts cancellation | `404`; status and inventory unchanged | API + DB |
| CAN-03 | Owner cancels same booking a second time | `409`; no additional inventory restored | API + DB |
| CAN-04 | Owner cancels after event start | `409`; status remains confirmed; inventory unchanged | API + DB |
| CAN-05 | Owner cancels exactly at event start | Rejected; status remains confirmed; inventory unchanged | API + DB |
| CAN-06 | Anonymous caller attempts cancellation | `401`; no mutation | API + DB |
| CAN-07 | Two cancellation requests race for the same booking | At most one succeeds; one state transition; inventory restored exactly once | PostgreSQL concurrency |
| CAN-08 | Cancel a multi-ticket booking | Availability increases by exactly the booking quantity, not by one | API + DB |
| CAN-09 | Cancel after event price has changed | Cancellation restores quantity only; booking's historical total stays unchanged | API + DB |
| CAN-10 | Cancel an existing booking whose event is soft-deleted, while still before event start | Owner can cancel; booking remains in history; inventory is restored exactly once on the archived event row | API + DB |

## 6. Add-seats and cross-operation inventory safety

| ID | Scenario / action | Expected result | Test level |
|---|---|---|---|
| INV-01 | Admin adds a positive number of seats | `total_seats` and `available_seats` each increase by that number | API + DB |
| INV-02 | Add seats while some tickets are already booked | Booked quantity is unchanged; capacity and availability rise equally | API + DB |
| INV-03 | Normal user adds seats | `403`; both capacity fields unchanged | API + DB |
| INV-04 | Add zero, negative, fractional, string or boolean seats | `422`; inventory unchanged | API + DB |
| INV-05 | Add seats to a missing or soft-deleted event | `404`; no mutation | API + DB |
| INV-06 | Booking and add-seats execute concurrently for the same event | Row-level serialization prevents lost updates; `0 <= available_seats <= total_seats` remains true | PostgreSQL concurrency |
| INV-07 | Add seats at or after event start | `409 EVENT_ALREADY_STARTED`; total and available inventory remain unchanged | API + DB |
| INV-08 | Attempt any update that would make availability negative or exceed total capacity | Database constraint rejects it; transaction rolls back | PostgreSQL integration |
| INV-09 | Race cancellation of the last confirmed booking against a new booking for the same event | Event-row serialization produces a valid serial outcome: the new booking either sees no seat and conflicts, or succeeds after cancellation restores it; availability never becomes negative or exceeds total capacity | PostgreSQL concurrency |

## 7. Frontend acceptance

| ID | Scenario / action | Expected result | Test level |
|---|---|---|---|
| UI-01 | Submit valid registration and login forms | Clear success state and authenticated navigation; access token is stored in `sessionStorage` only | Component + E2E |
| UI-02 | Submit invalid credentials | Accessible error; no authenticated state | Component + E2E |
| UI-03 | Load authenticated event dashboard | Upcoming event cards show event, venue, `Asia/Kolkata` date/time, INR price and availability | Component + E2E |
| UI-04 | Search and combine filters | Results correspond to active criteria; empty state appears when no results | Component + E2E |
| UI-05 | Event is sold out | Book action is disabled and state is visibly explained | Component + E2E |
| UI-06 | Event has started | Book action is disabled and state is visibly explained | Component + E2E |
| UI-07 | User selects quantity and books | Loading prevention avoids accidental duplicate clicks; success feedback and availability refresh occur | Component + E2E |
| UI-08 | Backend rejects a booking because inventory changed after page load | UI displays conflict and refreshes/reconciles event availability | Component + E2E |
| UI-09 | My Bookings loads | Current user's confirmed and cancelled bookings are displayed with status | Component + E2E |
| UI-10 | Booking is cancellable | Cancel action is available and confirmation/feedback is clear | Component + E2E |
| UI-11 | Booking is cancelled or event has started | Cancel action is absent/disabled; backend remains authoritative | Component + E2E |
| UI-12 | Normal user navigates to admin screen | Access is denied/redirected and admin API remains protected; admin role is not inferred from editable client state | E2E |
| UI-13 | Admin creates, edits, deletes an event and adds seats | Forms validate; successful mutations refresh visible state | Component + E2E |
| UI-14 | API is slow or fails | Loading, error and retry/empty states do not break layout or duplicate mutations | Component + E2E |
| UI-15 | Use keyboard and narrow viewport | Controls remain operable, labels/errors are accessible and layout remains usable | Accessibility + E2E |
| UI-16 | Reload the authenticated application in the same tab | SPA reads token from `sessionStorage`, calls `/api/auth/me`, and restores the current session/role | E2E |
| UI-17 | Access event discovery without an authenticated session | SPA routes to login or shows an authentication gate; API calls remain protected | E2E |
| UI-18 | Receive `401` due to token expiry while using the SPA | Token is removed from `sessionStorage`; user is informed and redirected to login; no refresh-token flow runs | Component + E2E |

## 8. Delivery, process and evidence

| ID | Scenario / action | Expected result | Evidence |
|---|---|---|---|
| DEL-01 | Implement a representative backend behavior | Git history shows failing test before implementation, passing test after implementation, and a refactor step where applicable | Git log + TDD log |
| DEL-02 | Run CI on a clean checkout | Migrations, backend tests, frontend tests, type/lint checks and builds pass | CI run URL/report |
| DEL-03 | Review repository identity/history | Fresh assessment-specific repository; first commit is after receipt; no copied assessment repository history | GitHub/Git log |
| DEL-04 | Inspect AI-assisted commits | Every AI-assisted commit contains required co-author trailer after two blank lines | Git log |
| DEL-05 | Inspect root `prompts/` | Every AI session used is preserved in original export format or complete copy; no summaries substituted | Directory audit |
| DEL-06 | Inspect README | Includes overview, local setup for both apps, screenshots, test report reference and **My AI Usage** | README review |
| DEL-07 | Verify final repository/bundle | Public repository is accessible or bundle verification succeeds | Submission check |
| DEL-08 | Verify live demo if attempted | Deployed UI/API work with configured persistence; deployment is optional, not a reason to skip core tests | Smoke-test report |

## 9. Required high-risk test runs

These tests are release gates, not merely nice-to-have cases:

1. **Final-seat race:** ten simultaneous attempts to book the one remaining seat; exactly one confirmed booking.
2. **Double-cancel race:** two simultaneous cancel calls on the same multi-ticket booking; exactly one cancellation transition and one inventory restoration.
3. **Atomic rollback:** force booking persistence to fail after inventory mutation is attempted; verify the transaction leaves both booking count and availability unchanged.
4. **Cross-operation race:** execute add-seats and booking concurrently; verify there is no lost update and inventory constraints hold.
5. **Authorization boundary:** prove a normal user cannot invoke admin operations, `/api/bookings/me` exposes only the caller's bookings, and no caller can cancel another user's booking.
6. **Event-state races:** test event start-time update versus booking and soft deletion versus booking using independent PostgreSQL connections.
7. **Cancellation/rebooking race:** race cancellation of the final confirmed tickets against a new booking and assert the inventory invariant.

## 10. Coverage interpretation

The assessment asks for high test coverage but gives no numeric percentage. Prioritize meaningful behavioral coverage of the business rules and failure paths above. Do not optimize for a percentage by adding shallow tests. Report the measured coverage honestly, distinguish unit from integration/E2E coverage, and explain any excluded paths.
