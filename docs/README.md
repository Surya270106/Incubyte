# Incubyte Event Ticket Booking Assessment — Foundation Pack

**Status:** Accepted foundation baseline v1.0 — planning only  
**Prepared:** 10 December 2026  
**Implementation status:** Not started

This folder is the accepted specification baseline for the Incubyte assessment. Source requirements are distinguished from implementation decisions. Decisions D-01 through D-19 are closed for the initial version; the only remaining external clarification is the onsite-training location with HR, which does not affect the application.

## Documents

| Document | Purpose |
|---|---|
| [Requirements specification](requirements-specification.md) | Scope, actors, functional requirements, API contract, UI requirements, constraints and source traceability. |
| [Architecture and data model](architecture.md) | Accepted application structure, database entities and invariants, API boundaries, security, concurrency and transaction behavior. |
| [Acceptance-test matrix](acceptance-test-matrix.md) | Observable acceptance criteria for normal, edge, failure, concurrency and UI cases. |
| [TDD and delivery plan](tdd-plan.md) | Red-Green-Refactor workflow, test layers, implementation sequence, Git evidence, CI and submission checklist. |
| [Decision log](decision-log.md) | Accepted product and technical decisions, rationale and change-control rule. |
| [AI collaboration plan](ai-collaboration-plan.md) | Division of work between Codex, ChatGPT and final independent reviewers; required prompt-history and co-author evidence. |
| [Final assessment review](final-assessment-review.md) | Final traceability audit against the assessment PDF, matrix counts, accepted trade-offs and readiness gate. |

## Source documents reviewed

1. **Incubyte “TDD Kata: Event Ticket Booking System” assessment PDF**, all four pages. In particular: backend and endpoint requirements (pp. 1–2); business rules and frontend requirements (p. 2); TDD, clean-code, Git, AI-use and deliverables (pp. 2–3); prompt-history requirements, fresh-repository rule and submission options (p. 4).
2. **Incubyte Hiring Team assessment email**, including the 13 December 2026, 10:00 PM IST deadline and the links to the job description, FAQ, assessment and submission form.
3. **Software Craftsperson Apprentice Job Description**, including the six-month full-time internship, TDD, clean code, AI-augmented craft, frequent releases, pairing, peer review and full-stack ownership expectations.
4. **Incubyte Pre-placement Talk FAQ**, including the stated assessment-review criteria, value of a live deployment and CI/CD, craft-round emphasis, and interview process information.

The email, job description and FAQ were supplied as text in the conversation. Their contents are treated as source material, but only the assessment PDF was available as an attached file to inspect page by page.

## Reading convention

- **Assessment requirement** means it is stated directly in the assessment PDF.
- **Role/context expectation** means it is stated in the job description or FAQ and informs how the work should be approached.
- **Accepted design decision** means an engineering choice accepted for this implementation; it is not represented as a requirement imposed by Incubyte.
- **External clarification** means an item outside the software specification that may still need confirmation (currently only the bootcamp location with HR).

## Accepted baseline decisions

The owner has accepted the documented defaults: protected event discovery; CLI-only admin provisioning; INR; soft deletion; event start-time immutability after any booking record; a 30-minute JWT access token in browser `sessionStorage` with no refresh token; and the other defaults recorded in `decision-log.md`. The requirements, API, architecture and acceptance tests have been reconciled to those decisions.

## Gate before implementation

The foundation is ready for the next setup stage, not yet for application implementation. The owner will first:

1. create a brand-new assessment repository (not a fork/copy/adaptation of an earlier project);
2. add this `docs/` folder and establish the required root-level `prompts/` archive process;
3. validate the local development environment, PostgreSQL and required toolchain; and
4. confirm the repository and environment are clean and reproducible.

Only after those setup checks pass should the first application TDD task begin. This pack contains planning documentation only and no application source code.
