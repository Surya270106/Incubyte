# Final Assessment Alignment Review

**Version:** 1.0  
**Review date:** 10 December 2026  
**Result:** Aligned with the supplied Incubyte assessment for specification and planning.  
**Implementation status:** Not started.

## 1. Source reviewed

The full four-page `TDD Kata: Event Ticket Booking System` PDF was reviewed, including the rendered page images and extracted text. The hiring email, Software Craftsperson Apprentice Job Description, Pre-placement Talk FAQ and assessment-form fields were also reviewed from the text supplied in the conversation.

## 2. Assessment traceability

| Assessment source | Explicit expectation | Foundation coverage | Review result |
|---|---|---|---|
| PDF p. 1 | Select an allowed backend framework and use a persistent database | FastAPI + PostgreSQL + SQLAlchemy/Alembic in requirements and architecture | Covered; permitted stack and non-memory database |
| PDF p. 1 | Register/login and token-based authentication | Auth API, Argon2id, 30-minute JWT, Bearer authorization, `/api/auth/me`, sessionStorage | Covered; `/api/auth/me` is an additional support route |
| PDF pp. 1–2 | Required event and booking endpoints | All required routes listed in requirements §7 with role/access and success status | Covered; no required route omitted |
| PDF pp. 1–2 | Unique event code, quantity validation, no past booking, booking record and cancellation rules | Requirements business rules, schema constraints, transaction sequences and EVT/BOOK/CAN/INV tests | Covered; exact boundaries and failure atomicity are explicit |
| PDF p. 2 | React SPA using HTML5, CSS3, Tailwind and React | Accepted frontend stack, screen/function requirements and UI test cases | Covered |
| PDF p. 2 | Registration/login, upcoming events, search, booking quantity, My Bookings, admin UI | Requirements §5.6 and UI-01 through UI-18 | Covered |
| PDF p. 2 | Red-Green-Refactor and high meaningful test coverage | TDD plan plus 116-case acceptance matrix with PostgreSQL concurrency tests | Covered as a plan; actual proof must come from later commits and test runs |
| PDF pp. 2–3 | Clean code, maintainability and descriptive Git commits | Architecture boundaries, small-task workflow, commit strategy and definition of done | Covered as engineering guidance |
| PDF p. 3 | AI co-author trailer on every AI-assisted commit | TDD plan and AI collaboration plan require verified trailers with the prescribed spacing | Covered; actual commit audit remains a delivery task |
| PDF p. 3 | README section titled `My AI Usage` | README and final delivery checklist require the exact heading and honest tool/process reflection | Covered; final README content is a delivery task |
| PDF pp. 3–4 | Original AI chat histories in root `prompts/`, with no summaries/conversions | AI collaboration plan defines per-tool folders and preservation rules | Covered; actual exports must be collected during work |
| PDF pp. 3–4 | Public repository or verified bundle, README/setup/screenshots/test report; deployment optional | TDD delivery checklist and DEL-01 through DEL-08 | Covered; evidence cannot exist until implementation |
| PDF p. 4 | Fresh repository, first commit after assessment receipt, no reuse/copying | README gate, TDD Phase 0 and DEL-03 | Covered; repository creation/history verification is next setup work |

## 3. Accepted implementation decisions that go beyond the PDF

These are explicit product/engineering decisions, not claims about what Incubyte mandates:

- Authenticated event discovery follows the PDF's “Events (Protected)” grouping.
- The application uses INR as a single currency.
- Admin provisioning is CLI-only.
- Event deletion is soft deletion to preserve booking history.
- Event start time is immutable after any booking record, including a cancelled booking.
- Access tokens expire after 30 minutes and live in `sessionStorage`; no refresh token is included in v1.
- Event inputs require explicit UTC offsets and display in `Asia/Kolkata`.
- Categories remain free-form; event codes normalize to uppercase.
- Adding seats after event start is rejected.
- Booking POST is non-idempotent in v1; duplicate in-flight UI clicks are blocked, but a completed request retry can create another booking.
- `PUT` is full replacement of six editable fields.
- Non-owners receive `404` when attempting to cancel another user's booking.
- Past-dated events may be maintained by admins but cannot be discovered as upcoming or booked.

Each decision is recorded in `decision-log.md` and propagated to the requirements, architecture and acceptance tests where applicable.

## 4. Acceptance matrix audit

The matrix contains **116 unique acceptance cases**:

| Area | Cases | Coverage emphasis |
|---|---:|---|
| Authentication and authorization | 20 | Registration, password rules, token expiry/storage, admin CLI, roles and protected routes |
| Events | 31 | CRUD, uniqueness, soft deletion, full PUT, time/currency/category and filtering |
| Booking | 20 | Normal and invalid booking, time checks, rollback, concurrent allocation and admin-as-customer |
| Cancellation | 10 | Ownership, state, time boundary, double cancellation and archived-event behavior |
| Inventory | 9 | Add seats, invalid values, started/deleted events and booking/add-seats race |
| Frontend | 18 | Authenticated user flows, admin access, storage, errors, accessibility and responsive layout |
| Delivery/process | 8 | TDD evidence, CI, fresh repository, AI history, README, submission and optional deployment |
| **Total** | **116** | **Normal, edge, failure, concurrency, UI and process acceptance** |

High-risk release gates are the one-seat booking race, double-cancellation race, transaction rollback, booking/add-seats race, booking/start-time-update race, soft-delete/booking race and cancellation/rebooking race. All concurrency claims require actual PostgreSQL tests using independent connections.

## 5. Remaining non-blocking notes and accepted trade-offs

1. **Bootcamp location:** FAQ answer 7 says Ahmedabad while the job description says Pune/Ahmedabad. Ahmedabad is the accepted planning assumption; confirm with HR before making travel arrangements. This does not affect the application.
2. **Session storage:** same-origin JavaScript can read `sessionStorage`; this is a conscious choice requested for v1, with XSS mitigation and the 30-minute expiry documented. It is not equivalent to an HttpOnly cookie.
3. **Logout/revocation:** logout clears browser state but does not revoke a copied stateless token before its expiry. There is no token denylist or refresh endpoint in v1.
4. **Booking retry:** no idempotency key is supported. The UI prevents concurrent duplicate clicks, but a retry after a completed request can create an additional booking if seats remain.
5. **Rate limiting:** not part of the required v1 baseline; it may be separately considered only with a testable design and without diluting the core acceptance work.
6. **Deployment:** optional per the PDF. A real deployment is a bonus, not a substitute for TDD, database-backed tests or correct business rules.

No software/product decision remains open for the initial baseline.

## 6. Final readiness decision

**Ready for fresh repository setup and development-environment validation. Not yet ready for application implementation until that setup gate passes.**

Next setup actions are deliberately limited to creating a new assessment repository, placing this `docs/` directory at its root, configuring root-level `prompts/` archives, verifying local tool versions and PostgreSQL connectivity, and confirming clean repository hygiene. Do not add application modules or begin business-logic implementation during this setup stage.
