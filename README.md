# Incubyte Event Ticket Booking System

This repository is the assessment submission for the Incubyte Software Craftsperson Apprenticeship. The accepted Foundation Pack v1.0 is in [docs/](docs/).

**Current status:** Phase 1A registration is implemented: PostgreSQL-backed user registration with Argon2id password hashing. Login, tokens, protected routes, events, bookings and the frontend remain for later phases.

## Accepted stack

- Backend: Python 3.12, FastAPI, SQLAlchemy 2.x, Alembic and PostgreSQL 16
- Frontend: React, TypeScript, Vite and Tailwind CSS
- Tests: pytest, HTTPX and PostgreSQL integration tests
- Delivery: Docker Compose and GitHub Actions

See docs/architecture.md, docs/acceptance-test-matrix.md and docs/tdd-plan.md for the accepted architecture, behavior checklist and implementation sequence.

## Registration API

POST /api/auth/register accepts a JSON body with name, email and password.

Successful registration returns 201 with only the user id, name, normalized email and role. The role is always user. Passwords must be at least 12 characters and are stored as Argon2id hashes with fresh salts. Email normalization trims surrounding whitespace and case-folds the entire address before persistence.

Validation failures return 422 with the VALIDATION_ERROR envelope. Duplicate normalized emails return 409 with EMAIL_ALREADY_REGISTERED. Unexpected server failures return a safe 500 error envelope without SQL, password or hash details.

## Repository layout

- backend/app/ — API, core configuration, schemas, models, services and database setup
- backend/migrations/ — Alembic schema revisions
- backend/tests/unit/ and backend/tests/integration/ — backend tests
- frontend/ — React application and frontend test support
- tests/e2e/ — browser-level acceptance flows
- infrastructure/ — local PostgreSQL Compose service
- scripts/ — project helper scripts
- prompts/ — complete AI-session history, organized by tool

## Local setup

Copy .env.example to .env, replace the placeholders and use a URL-encoded password in DATABASE_URL and TEST_DATABASE_URL if it contains reserved URL characters. Load the values into the current PowerShell session and start PostgreSQL:

    Copy-Item .env.example .env
    Get-Content .env | ForEach-Object {
        if ($_ -match '^\s*([^#\s][^=]*)=(.*)$') {
            [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], "Process")
        }
    }
    docker compose --env-file .env -f infrastructure/docker-compose.yml up -d postgres

Create the dedicated test database once. This command connects to the existing Compose PostgreSQL service and does not touch the development database:

    docker compose --env-file .env -f infrastructure/docker-compose.yml exec -T postgres psql -U incubyte -d incubyte -c "CREATE DATABASE incubyte_test;"

Create the Python environment and install the pinned backend dependencies:

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt

Apply the development schema using DATABASE_URL. Then apply the migration to the dedicated test database and run the real PostgreSQL integration tests:

    $env:ALEMBIC_DATABASE_TARGET = "development"
    .\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
    $env:ALEMBIC_DATABASE_TARGET = "test"
    .\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
    .\.venv\Scripts\python.exe -m pytest

The test fixture requires TEST_DATABASE_URL and refuses to fall back to DATABASE_URL. It checks that the selected database is named incubyte_test before running migrations or tests. It only removes rows created by each test.

Start the local API with:

    .\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload

## Local quality checks

Run the backend lint, formatter check and type checker from the repository root:

    .\.venv\Scripts\ruff.exe check
    .\.venv\Scripts\ruff.exe format --check
    .\.venv\Scripts\mypy.exe

## Verification

The Foundation CI job continues to check the accepted documents and scaffold. A separate backend job starts PostgreSQL 16, installs pinned dependencies, applies Alembic migrations and runs the integration suite. No frontend job is included yet.

## My AI Usage

Codex is the primary coding assistant for repository and application work. ChatGPT supports planning and independent specification review. Claude, Kimi and Grok are reserved for read-only final reviews after feature completion. For Phase 1A, Codex helped write tests first, implement the registration slice and verify it against PostgreSQL. The owner remains responsible for checking the decisions, evidence and final code. Preserve every session actually used under the corresponding prompts/ directory in its original export or complete-copy form; do not treat placeholder files as archived conversations.
