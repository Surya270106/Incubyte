# Frontend Integration Readiness

This note records the current backend contract and decisions for the later visual frontend phase. The repository has no frontend package manifest, lockfile, or Vite configuration yet, and no visual design has been supplied. The API OpenAPI document remains the contract source of truth at `/openapi.json`.

## Verified backend contract

All successful API responses use the schemas documented by FastAPI OpenAPI. Errors use `{ "error": { "code": string, "message": string } }`. Authenticated routes use `Authorization: Bearer <token>`. Event administration checks the user's current database role; roles are not carried in JWT claims.

| Method and path | Access | Request and success response | Main errors |
| --- | --- | --- | --- |
| `POST /api/auth/register` | Public | `RegistrationRequest` → `UserSummary` (201) | 409, 422, 500 |
| `POST /api/auth/login` | Public | `LoginRequest` → bearer token, 1800-second expiry, `UserSummary` | 401, 422, 500 |
| `GET /api/auth/me` | Bearer | `UserSummary` | 401, 500 |
| `GET /api/events` | Bearer | `EventPageResponse`; `page` (default 1), `page_size` (default 20, max 100) | 401, 422, 500 |
| `GET /api/events/search` | Bearer | `EventPageResponse`; optional `name`, `venue`, `category`, `start_from`, `start_to`, `min_price`, `max_price`, plus pagination | 401, 422, 500 |
| `POST /api/events` | Admin | Six editable event fields plus positive `total_seats` → `EventResponse` (201) | 401, 403, 409, 422, 500 |
| `PUT /api/events/{event_id}` | Admin | Full replacement of `event_code`, `name`, `venue`, `category`, `starts_at`, `ticket_price` → `EventResponse` | 401, 403, 404, 409, 422, 500 |
| `DELETE /api/events/{event_id}` | Admin | No body → 204; event is soft-deleted | 401, 403, 404, 500 |
| `POST /api/events/{event_id}/add-seats` | Admin | Positive integer `seats` → `EventResponse` | 401, 403, 404, 409, 422, 500 |
| `POST /api/events/{event_id}/book` | Bearer | Positive integer `tickets` → `BookingResponse` (201) | 401, 404, 409, 422, 500 |
| `GET /api/bookings/me` | Bearer | Owner-scoped, paginated `BookingPageResponse` | 401, 422, 500 |
| `POST /api/bookings/{booking_id}/cancel` | Bearer, owner only | `BookingResponse`; cancellation restores the booking's ticket quantity | 401, 404, 409, 500 |

Event lists include active future events, ordered by `starts_at` then ID. Search uses case-insensitive substring matching for name and venue, case-insensitive exact category matching, inclusive `start_from` and price bounds, and exclusive `start_to`. Timestamps require explicit ISO-8601 offsets. Monetary input and output use decimal strings in INR. Event creation is transactional; booking and cancellation use PostgreSQL row locks, and booking prices are snapshots. Booking is non-idempotent. Cancellation by a non-owner returns 404, and cancellation is rejected once the event starts.

## TypeScript client generation

When frontend integration begins, generate `@hey-api/openapi-ts` output from the running backend's `/openapi.json`. Pin an exact generator version, check in generated output under a clearly named generated directory, never hand-edit it, and add a reproducible generation/staleness check. FastAPI documents this client-generation approach ([FastAPI client generation](https://fastapi.tiangolo.com/advanced/generate-clients/)); Hey API currently describes the package as being in initial development and recommends exact version pinning ([Hey API setup](https://heyapi.dev/docs/openapi/typescript/get-started)).

## Server state

Use TanStack Query for event lists/search, current user, booking history, and administrator operations unless the supplied UI demonstrates a separate client-state need. There is no event-detail endpoint today; add a server query only if that API capability is introduced. Query keys should include all filter and pagination values. After booking, cancellation, seat additions, or event create/update/delete, invalidate affected event and booking queries. Do not optimistically change inventory or claim a booking succeeded; use the API's committed result ([query keys](https://tanstack.com/query/latest/docs/framework/react/guides/query-keys), [invalidation](https://tanstack.com/query/latest/docs/framework/react/guides/query-invalidation)).

## API and authentication boundary

Keep one API client boundary responsible for the public base URL, bearer attachment, consistent 401 expiry handling, and mapping the error envelope. Distinguish 403, 404, 409, and 422 from unexpected server/network failures. Do not automatically retry booking POST requests. Disable duplicate submission while a booking request is in flight; this is a UI safeguard and does not change the server's non-idempotent contract.

D-08 remains in force: the 30-minute JWT is held in `sessionStorage`, with no refresh-token flow. JavaScript running in the origin can read that token, which OWASP identifies as a risk for browser storage ([OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)). Mitigate XSS: avoid raw HTML injection for API content, avoid unnecessary third-party scripts, never put tokens in URLs or logs/analytics, and clear the token on logout. Apply an appropriate CSP at the frontend/deployment layer when the UI is built.

## Environment variable safety

The future Vite app may have a public `VITE_API_BASE_URL`. Vite exposes `VITE_` variables in the client bundle, so they must never contain signing keys, database credentials, passwords, private API keys, or server-only settings ([Vite environment variables](https://vite.dev/guide/env-and-mode)). No API base URL or frontend origin is assumed before the actual dev-server and deployment configuration exist.

## Dates and currency

Keep monetary values as decimal strings for API requests and calculations; do not use JavaScript floating-point arithmetic for prices. Display INR with `Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" })`, while retaining the original decimal string. The backend's booked price is authoritative. Backend timestamps include offsets; parse them as instants and display in `Asia/Kolkata`. Do not silently interpret naive timestamps as UTC or local time. Convert user-entered local date/time explicitly before sending it.

## Accessibility

Use semantic HTML, labels associated with their inputs, accessible button names, keyboard navigation, visible focus, managed focus after dialogs/errors, clear validation messages, accessible success/error announcements, and sufficient contrast. Placeholder text must not be the only label ([W3C form labels](https://www.w3.org/WAI/tutorials/forms/labels/)).

## Browser testing

Once the visual design exists, add Playwright end-to-end tests against the real API and a dedicated test database. Isolate users and sessions, keep each test independent, use role/label locators, and cover customer and administrator flows plus the applicable Foundation Pack acceptance IDs. Avoid brittle CSS selectors and cross-test setup dependencies ([Playwright best practices](https://playwright.dev/docs/best-practices)).

## Deployment boundary

The API sends `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store` for API responses. TLS termination, HSTS, and frontend CSP belong at the deployment/frontend layer, whose proxy and hosting arrangement has not yet been selected.
