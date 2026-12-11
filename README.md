# Incubyte Event Ticket Booking System

This repository is the fresh assessment submission for the Incubyte Software Craftsperson Apprenticeship. The accepted Foundation Pack v1.0 is in [docs/](docs/).

**Current status:** repository scaffolding only. Application behavior and dependencies have not been added.

## Accepted stack

- Backend: Python, FastAPI, SQLAlchemy 2.x, Alembic, PostgreSQL
- Frontend: React, TypeScript, Vite, Tailwind CSS
- Tests: pytest, HTTPX, Vitest, React Testing Library, Playwright
- Delivery: Docker Compose and GitHub Actions

See docs/architecture.md and docs/tdd-plan.md for the approved structure and sequence. The acceptance matrix is the behavior checklist; the decision log is the source for settled design choices.

## Repository layout

- backend/ — API package, migrations and backend test areas
- frontend/ — React application and frontend test support
- tests/e2e/ — browser-level acceptance flows
- infrastructure/ — local PostgreSQL Compose service
- scripts/ — project helper scripts
- prompts/ — complete AI-session history, organized by tool

## Local configuration

Copy .env.example to .env and replace the placeholder values before starting local services. Start PostgreSQL with:

    docker compose --env-file .env -f infrastructure/docker-compose.yml up -d postgres

This scaffold does not install application dependencies or implement migrations. Follow the phase gates in docs/tdd-plan.md before beginning application work.

## Verification

The initial CI workflow checks the foundation files and committed whitespace. Application test, lint, type-check and build jobs will be added as those project files are introduced.

## My AI Usage

Codex is the primary coding assistant for repository and application work. ChatGPT supports planning and independent specification review. Claude, Kimi and Grok are reserved for read-only final reviews after feature completion. Using AI for planning and scaffold generation has helped translate the frozen baseline into a reviewable starting point without beginning application behavior. The owner remains responsible for checking the decisions, evidence and final code. Preserve every session actually used under the corresponding prompts/ directory in its original export or complete-copy form; do not treat placeholder files as archived conversations.
