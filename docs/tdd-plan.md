# TDD and Delivery Plan

**Version:** 1.0 (accepted baseline)  
**Status:** Accepted execution plan; no application implementation has begun. Repository and environment setup must be completed before the first application TDD task.

## 1. Operating principles

1. Work from the accepted requirements and acceptance-test IDs, not from assumptions made while coding.
2. Write a failing test before production behavior is added or changed.
3. Demonstrate Red → Green → Refactor in small increments, especially for backend business logic.
4. Keep transactions, validation and authorization testable without requiring the React UI.
5. Use PostgreSQL for persistence integration and concurrency tests; mocks are not proof of database locking.
6. Refactor only while tests remain green; do not mix unrelated features into one commit.
7. Prefer a small complete system over optional features that threaten core quality.
8. Never claim a test, deployment or review passed without retained evidence.

## 2. Accepted stack and test tools

| Area | Tool | Purpose |
|---|---|---|
| Backend | FastAPI + Python | REST API and dependency injection |
| Data layer | SQLAlchemy + Alembic | Transactions, ORM and versioned schema |
| Database | PostgreSQL | Persistent storage, constraints and row locks |
| Backend tests | pytest + HTTPX | Unit/service/API/integration tests |
| Frontend | React + TypeScript + Vite + Tailwind | Required SPA and responsive UI |
| Frontend tests | Vitest + React Testing Library | User-visible component behavior |
| Browser tests | Playwright | Critical end-to-end flows |
| Quality | Ruff, formatter, type checker, ESLint | Style and static checks (exact tools/versions to be pinned at bootstrap) |
| CI | GitHub Actions | Repeatable clean-checkout verification |
| Local environment | Docker Compose | PostgreSQL and app dependencies |

## 3. Red-Green-Refactor cycle

For each acceptance behavior:

### RED

- Select one matrix ID or a very small coherent group of IDs.
- Add the smallest test that expresses the expected behavior.
- Run the test and capture the failing result.
- Confirm it fails for the intended reason, not due to a broken environment or unrelated import error.

### GREEN

- Implement the smallest production change that makes the test pass.
- Do not pre-implement unrelated requirements.
- Run the focused test and relevant existing tests.

### REFACTOR

- Improve names, boundaries, duplication or structure without changing behavior.
- Run the focused and regression tests again.
- Record why the refactor improves clarity or maintainability.

If the test passes before any implementation, inspect whether the test is meaningful; do not claim a Red step that never occurred. If a refactor is not warranted, record that the code was reviewed and no refactor was needed rather than fabricating a refactor commit.

## 4. Planned implementation sequence

This sequence is a roadmap. All software decisions are accepted in `decision-log.md`, but application implementation must still wait until the owner creates the fresh repository and validates the development environment.

### Phase 0 — Specification freeze and repository setup

- Keep this accepted foundation pack as the specification baseline.
- Create a brand-new assessment-specific repository; do not clone/copy an earlier assessment project.
- Make the first commit after the assessment was received.
- Add `docs/`, `.gitignore`, minimal README outline, `prompts/` process and CI skeleton.
- Pin tool/runtime versions and document local prerequisites.
- Verify Python/Node/package-manager/Docker availability and versions; verify Docker can start PostgreSQL and that a local client can connect.
- Apply a disposable database migration smoke test only after a schema implementation exists; before then verify database service connectivity and credentials handling.
- Ensure secrets, `.env` files and credentials are ignored.
- Do not create application modules or implement business behavior in Phase 0.

**Exit gate:** fresh repository identity/history verified, docs committed after receipt of the assessment, prompt archives configured, required local tools available, PostgreSQL service connectivity demonstrated, and CI skeleton green. Only then begin Phase 1.

The owner intends to use Codex as the primary coding agent, ChatGPT for planning and independent verification, and Claude/Kimi/Grok for independent read-only reviews after feature completion. See `ai-collaboration-plan.md`.

### Phase 1 — Database foundation and authentication

- Write tests for user registration, duplicate normalized email, password hashing and login.
- Add user model/migration and uniqueness constraints.
- Implement Argon2id password hashing, 30-minute JWT issuance/validation and `GET /api/auth/me`.
- Test `sessionStorage` session restoration, expiry handling and no-refresh behavior.
- Implement the controlled interactive `create-admin` CLI command; verify it cannot silently elevate an existing account.

**Exit gate:** AUTH-01 through AUTH-20 pass; migrations apply cleanly on a fresh PostgreSQL database; CLI provisioning is verified; no public role-escalation path exists; same-tab token restoration and expiry handling are verified.

### Phase 2 — Events and administration

- Write tests for event schema, uniqueness, create/update, list/search and filters.
- Add event model/migration and database constraints.
- Implement authenticated event listing/search, admin-only create/update/soft-delete, full-replacement PUT semantics and admin seat management.
- Test INR decimal serialization, explicit-offset timestamps, `Asia/Kolkata` display, archived event-code uniqueness and start-time immutability after any booking.

**Exit gate:** EVT-01 through EVT-31 and INV-01 through INV-09 pass; all admin boundaries, soft-delete behavior, full PUT semantics, timestamp rules, INR serialization and event-state concurrency races are tested.

### Phase 3 — Transactional booking

- Start with invalid quantity, no-past-event, insufficient-inventory and price-snapshot tests.
- Implement booking transaction with event-row lock, database-time check, soft-delete check, inventory decrement and booking insert. Admin accounts use the same customer booking rules. Booking POST is explicitly non-idempotent in v1; prevent repeat clicks in the UI while in flight.
- Add rollback test.
- Add true concurrent PostgreSQL test using independent connections.

**Exit gate:** BOOK-01 through BOOK-20 pass, including final-seat race, rollback, admin-as-customer and documented non-idempotent POST behavior.

### Phase 4 — Cancellation

- Write tests for owner authorization, state transition, event-start boundary and exact quantity restoration.
- Implement booking/event locking, current-owner check, single state transition and atomic inventory restoration, including for a soft-deleted event while the event is still before start.
- Add simultaneous double-cancel test.

**Exit gate:** CAN-01 through CAN-10 pass; cancellation cannot restore inventory twice, including under cancellation/rebooking concurrency.

### Phase 5 — React application

- Create authenticated app shell and route boundaries; event discovery is protected. Store the token in `sessionStorage` only and rehydrate via `/api/auth/me`.
- Write component tests for authentication forms, event list/search, booking UI and My Bookings.
- Implement admin screens and loading/error/empty states.
- Add accessibility and responsive checks.

**Exit gate:** UI-01 through UI-18 pass; protected discovery, session storage, expiry behavior, INR formatting and all important error responses are verified.

### Phase 6 — End-to-end verification and delivery

- Add Playwright journeys for user booking/cancellation and admin event management.
- Run full PostgreSQL migration and test suite from a clean environment.
- Run linters, formatters, type checks and production builds.
- Generate test/coverage reports from actual CI runs.
- Capture authentic screenshots.
- Complete README, **My AI Usage**, architecture overview, setup instructions, limitations and submission links.
- Audit every AI session and co-author trailer.
- Deploy only if core quality is stable; deployment is optional.

**Exit gate:** all required acceptance cases pass, report and README match the repository, prompt archives are complete, and the submission method is verified.

## 5. Commit strategy

Use small, descriptive commits that narrate the development journey. Examples (illustrative only):

```text
 docs: define event booking assessment specification
 test: specify duplicate email registration behavior
 feat: persist registered users securely
 refactor: isolate credential verification
 test: specify event code uniqueness
 feat: enforce unique event codes
 test: cover booking inventory limits
 feat: reserve tickets transactionally
 test: reproduce concurrent final-seat booking
 fix: serialize bookings with event row locking
```

The examples do not claim that these commits already exist. Use `test`, `feat`, `fix`, `refactor`, `docs` prefixes consistently. Avoid one giant “build app” commit.

### AI co-author requirement

The assessment requires every AI-assisted commit to include an AI co-author trailer. Follow the precise formatting in the PDF: two empty lines before the trailer at the end of the commit message. Use an accurate, supported AI identity/email for the tool that contributed; do not invent an address. Where more than one AI tool materially contributed to a commit, document the contributions and use the co-author identities supported by the platforms. Verify trailers in `git log` before submission.

## 6. Definition of done for each task

- Acceptance-test ID(s) are linked in the task/commit notes.
- Test was written before behavior and its initial failure was observed where applicable.
- Focused test passes after implementation.
- Relevant regression suite passes.
- Refactor reviewed and re-tested.
- No unrelated changes or debug artifacts remain.
- API/README/docs updated when externally visible behavior changes.
- Codex provides a concise change summary, files changed, tests run, exact results, known gaps and diff/status evidence for ChatGPT review.
- ChatGPT independently checks the result against this specification and asks for fixes before the next feature is started.

## 7. CI gates

At minimum, CI should:

1. Install pinned backend and frontend dependencies from a clean checkout.
2. Start PostgreSQL service and wait for readiness.
3. Apply Alembic migrations to an empty database.
4. Run backend unit and integration tests.
5. Run real PostgreSQL concurrency tests.
6. Run backend lint/type checks.
7. Run frontend tests and lint/type checks.
8. Build the frontend and backend image/artifact.
9. Run selected Playwright journeys where practical.
10. Publish test/coverage output as downloadable CI artifacts or link them from the report.

Do not present mocked external services as production evidence. This project does not need payment or email-provider integrations.

## 8. Required repository documentation and submission checklist

- [ ] Fresh, public assessment repository or complete Git bundle.
- [ ] First commit date is after receiving this assessment.
- [ ] No code copied/adapted from earlier Incubyte assessment repositories or unrelated developers.
- [ ] `README.md` explains the project and architecture.
- [ ] README has exact heading **My AI Usage** and an honest reflection.
- [ ] Local setup instructions cover backend, frontend, PostgreSQL, migrations and environment variables.
- [ ] `.env.example` contains placeholders only; no secrets committed.
- [ ] Actual screenshots are stored under a documented path and embedded in README.
- [ ] Test report contains actual command/CI results and coverage values if measured.
- [ ] Root `prompts/` includes every AI session used, unedited except permitted redactions.
- [ ] AI-assisted commit trailers are present and valid.
- [ ] Public repository access is checked or `git bundle verify` succeeds.
- [ ] Optional deployed app is smoke-tested; no deployment claim without verification.
- [ ] Submission form fields and links are checked before deadline.

### Google Form completion checklist

The supplied assessment form also asks for information beyond the repository deliverables. Prepare and verify these before submitting; do not guess or fabricate personal/academic details:

- [ ] Full name, email address and contact number.
- [ ] Diploma/Bachelor's CGPI (mandatory) and Post Graduation CGPI if applicable.
- [ ] GitHub profile link.
- [ ] Assessment submission link (public repository or Git bundle as requested by the form).
- [ ] Any other relevant assessment link, such as a verified live demo (optional).
- [ ] A reasoned response naming one function/class/file/project the candidate is proud of, why, and what could still improve.
- [ ] A reasoned response to the production-only failure affecting roughly 1 in 20 users with no error messages.
- [ ] A reasoned first-day plan for a task in an unfamiliar language/framework with a three-day deadline.
- [ ] Current resume uploaded in an accepted PDF/document format.

The form submission deadline is **13 December 2026, 10:00 PM IST**. Keep these written responses consistent with the actual implementation and the candidate's own experience; they should be reviewed and personalized before submission.

## 9. Time and scope control

The email states a deadline of **13 December 2026, 10:00 PM IST**. Prioritize in this order:

1. Correct authentication/authorization and data model.
2. Event management and search.
3. Transactional booking and cancellation, including real concurrency tests.
4. Complete core React workflows.
5. CI, reports, README, AI history and submission audit.
6. Visual polish and optional deployment.

If time becomes constrained, reduce optional UI flourish or deployment scope before weakening transaction tests, authorization, source-history requirements or the required deliverables.
