# TaskFlow Nexus

[![CI](https://github.com/s4ql4ind43m0n/taskflow-nexus/actions/workflows/ci.yml/badge.svg)](https://github.com/s4ql4ind43m0n/taskflow-nexus/actions/workflows/ci.yml)

A full-stack task and project platform with built-in analytics: a **FastAPI** REST API over **SQLAlchemy 2** with **Alembic** migrations, **JWT authentication** with admin and member roles, an append-only **task event history**, and **report endpoints** that feed an admin dashboard and a personal dashboard in a **React 19 + TypeScript** front end (Vite, Tailwind CSS, Recharts). It runs on **SQLite** or **PostgreSQL** (Docker Compose included), and a seeded generator produces a reproducible synthetic dataset of 2,400 tasks to explore.

**Stage:** functional demonstration. It runs locally end to end, has automated tests on both databases and a CI/CD pipeline that publishes the API image to GitHub Container Registry. It is not deployed anywhere.

## Contents

- [Overview](#overview)
- [Features](#features)
- [Screenshots](#screenshots)
- [Architecture](#architecture)
- [Authentication and roles](#authentication-and-roles)
- [Data model](#data-model)
- [Metrics](#metrics)
- [API reference](#api-reference)
- [Getting started](#getting-started)
- [Demo data](#demo-data)
- [Running with PostgreSQL](#running-with-postgresql)
- [Database migrations](#database-migrations)
- [Configuration](#configuration)
- [Testing](#testing)
- [CI/CD](#cicd)
- [Security notes](#security-notes)
- [Project structure](#project-structure)
- [Design decisions](#design-decisions)
- [Known limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Changelog](#changelog)

## Overview

A **user** owns **projects**; each project contains **tasks** with a status (`TODO`, `IN_PROGRESS`, `DONE`), a priority (`LOW`, `MEDIUM`, `HIGH`) and an optional due date. Users sign in and get a token; **admins** see and manage everything, **members** see and change only their own projects and the tasks inside them.

Every change to a task is written to a `task_events` table by the service layer (created, status changed, priority changed, due date changed, moved, edited, deleted), and the task keeps `created_at`, `updated_at` and `completed_at`. That gives the data a history, so the report endpoints can answer questions such as "how many tasks did we finish per week?" or "what is the median time from creation to completion?". The admin dashboard shows them for the whole organisation, the personal dashboard for the signed-in user.

More on the event model, the report SQL and how the data could feed a warehouse: [docs/analytics.md](docs/analytics.md).

## Features

**API (`app/`)**
- 32 endpoints plus a root message ([full table](#api-reference)): auth (3), users (5), projects (5), tasks (8, including the event history) and reports (11).
- `POST /auth/login` (OAuth2 password form) returns an HS256 JWT; Argon2id password hashing via `pwdlib`; `GET /auth/me`; `POST /auth/register` for member self-sign-up.
- Role-based access in the service layer: admin vs member, with 401 for a missing, invalid or expired token, 403 for admin-only endpoints and for handing a project to someone else, and 404 for other members' records (their existence is not revealed).
- Task event history written on every change; `completed_at` follows the status (set on `DONE`, cleared on reopen).
- Report endpoints for the organisation and for the current user, each with an optional `as_of` date so results are reproducible; same results on SQLite and PostgreSQL.
- Validation with Pydantic v2: email format (`email-validator`, stored in lower case), password length (8 to 128), real `date` type for `due_date`, enum values for status, priority and role.
- Offset pagination (`skip`, `limit` 1 to 100) with a `total` count; filters on projects (`user_id`) and tasks (`status`, `priority`, `project_id`).
- Soft delete for tasks; OpenAPI docs at `/docs` and `/redoc` (the **Authorize** button accepts an email and password).

**Data (`scripts/`, `migrations/`)**
- Alembic revisions `0001` to `0003`; `0002` converts the old free-text `due_date` values to dates on both databases.
- `generate_demo_data.py`: deterministic synthetic dataset (25 users, 40 projects, 2,400 tasks, 7,354 events by default) loaded straight through SQLAlchemy, with a SHA-256 fingerprint that is identical on SQLite and PostgreSQL.
- `create_admin.py` to create or promote an admin; `smoke_check.py` for end-to-end checks against a running API.

**Dashboard (`src/`)**
- Login page; the token is kept in memory and `localStorage`, added to every request by an Axios interceptor, and cleared on any 401 (back to the login page with a "session expired" note).
- Role-aware navigation: admins get **Command** (admin dashboard), **My dashboard**, **Users**, **Projects** and **Tasks**; members get **My dashboard**, **Projects** and **Tasks**.
- **Admin dashboard:** KPI cards (open, overdue, completion rate, median cycle time), created-vs-completed weekly area chart (8, 12 or 26 weeks, with a table view), status donut, workload table per user, project progress bars, overdue list.
- **My dashboard:** personal KPIs (open, due in 7 days, overdue, completed in 30 days), completed-per-week chart, status and priority mix, due-soon and overdue lists.
- Users page (admin): create users with an initial password and role, delete users. Projects and Tasks pages work for both roles and only show what the API returns for the caller.

## Screenshots

Captured with headless Chrome from a local run on the default demo dataset ([Demo data](#demo-data)). The dashboards were rendered on 28 November 2026, so their figures are "as of" that day (one day after the dataset's anchor date).

**Login:** the two demo accounts are offered only by the Vite dev server, never in a production build.

![Login page: product summary on the left, email and password form on the right, with buttons that fill in the local demo admin and member accounts](docs/screenshots/login.png)

**Admin dashboard** (admin@example.com): 372 open tasks, 131 overdue, 84% completion, 6.3-day median cycle time; weekly created vs completed; status donut; workload per user; project progress; overdue list.

![Admin dashboard: four KPI cards, an area chart of tasks created and completed per week, a status donut of 2,326 tasks, a workload table per user, project progress bars and a list of overdue tasks](docs/screenshots/admin-dashboard.png)

**My dashboard** (alex.rivera@example.com, a member): personal KPIs, completed per week, status and priority mix, due in the next 7 days and overdue.

![Personal dashboard for Alex Rivera: 47 open tasks, 9 due in 7 days, 18 overdue, 108 completed in 30 days, a weekly completed chart, a status donut with priority bars, and lists of upcoming and overdue tasks](docs/screenshots/my-dashboard.png)

**Tasks** and **Projects** (as admin):

![Tasks page: create-task form, status and priority filters, and task cards with status and priority selectors](docs/screenshots/tasks.png)

![Projects page: create-project form with an owner picker for admins, a filter by user, and project cards](docs/screenshots/projects.png)

## Architecture

```mermaid
flowchart TB
    subgraph Browser["Browser · React 19 + TypeScript, Vite, Tailwind, Recharts"]
        Login["Login page"] --> Auth["AuthContext · token in memory + localStorage"]
        Pages["Admin dashboard · My dashboard · Users · Projects · Tasks"] --> Client["Axios client · Bearer header, 401 → log out"]
        Auth --> Client
    end

    subgraph API["FastAPI application · app/main.py"]
        CORS["CORS middleware · CORS_ORIGINS"] --> Routers["Routers · auth · users · projects · tasks · reports"]
        Routers -- "Depends(get_current_user)" --> Deps["deps.py · JWT check, admin guard"]
        Deps --> Security["security.py · Argon2id, PyJWT HS256"]
        Routers -- "validate in, serialise out" --> Schemas["Pydantic v2 schemas"]
        Routers --> CRUD["Service layer · crud.py · ownership rules, task_events"]
        Routers --> Reports["Report queries · reports.py"]
        CRUD --> Models["SQLAlchemy 2 models"]
        Reports --> Models
    end

    DB[("SQLite or PostgreSQL · DATABASE_URL")]
    Mig["Alembic · 0001 → 0002 → 0003"]
    Gen["scripts/generate_demo_data.py"]
    Mig -. "alembic upgrade head" .-> DB
    Gen -. "bulk insert" .-> DB

    Client -- "JSON over HTTP · VITE_API_BASE_URL" --> CORS
    Models --> DB
```

Request path: a router receives the request; `get_current_user` (in `app/deps.py`) validates the bearer token and loads the user; Pydantic validates the input; the router calls `crud.py` (or `reports.py`) with the session and the acting user. The service layer applies the ownership rules and raises domain errors (`NotFoundError` 404, `ConflictError` 409, `ForbiddenError` 403, `AuthenticationError` 401), which the router maps to HTTP responses. Tables are created and changed only by Alembic migrations.

## Authentication and roles

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser (React)
    participant A as FastAPI
    participant D as Database
    B->>A: POST /auth/login (form: username=email, password)
    A->>D: SELECT user WHERE lower(email) = ?
    A->>A: Argon2id verify (dummy hash if the user is unknown)
    A-->>B: 200 {access_token, token_type: bearer, expires_in: 3600}
    B->>B: keep token in memory + localStorage
    B->>A: GET /reports/me/summary (Authorization: Bearer token)
    A->>A: verify HS256 signature and exp with JWT_SECRET
    A->>D: load user by sub (role is read from the database)
    A->>D: report query scoped to the user's projects
    A-->>B: 200 JSON
    Note over B,A: Missing, invalid or expired token: 401, the client clears it and shows the login page
    Note over B,A: Member calling /reports/admin/* or /users: 403
```

| Action | Admin | Member (owner) | Another member | No token |
| --- | --- | --- | --- | --- |
| List projects / tasks | all | own only | – | 401 |
| Read, update, delete a project or task | ✓ | ✓ | 404 | 401 |
| Create a task in a project | ✓ | ✓ | 404 | 401 |
| Create a project for someone else, or reassign one | ✓ | 403 | 403 | 401 |
| `/users` (any method) | ✓ | 403 | 403 | 401 |
| `/reports/admin/*` | ✓ | 403 | 403 | 401 |
| `/reports/me/*` | own data | own data | own data | 401 |

The token carries `sub` (user id), `role`, `iat` and `exp`; the role is re-read from the database on every request, so promoting or demoting a user takes effect immediately. An admin cannot delete their own account or remove their own admin role (409).

## Data model

Generated from [`app/models.py`](app/models.py); revisions in [`migrations/versions/`](migrations/versions/).

```mermaid
erDiagram
    USERS ||--o{ PROJECTS : "owns (projects.user_id)"
    PROJECTS ||--o{ TASKS : "contains (tasks.project_id)"
    TASKS ||--o{ TASK_EVENTS : "history (task_events.task_id, on delete cascade)"
    USERS |o--o{ TASK_EVENTS : "actor (task_events.actor_id, on delete set null)"

    USERS {
        int id PK
        string name "not null"
        string email UK "lower case, validated"
        string password_hash "Argon2id, null for pre-0002 users"
        string role "admin or member, default member"
        datetime created_at "UTC"
    }
    PROJECTS {
        int id PK
        string title "not null"
        string description "nullable"
        int user_id FK "owner, indexed"
        datetime created_at "UTC"
    }
    TASKS {
        int id PK
        string title "not null"
        string description "nullable"
        string status "TODO, IN_PROGRESS, DONE"
        string priority "LOW, MEDIUM, HIGH"
        date due_date "nullable"
        boolean is_deleted "soft delete"
        int project_id FK "indexed"
        datetime created_at "UTC"
        datetime updated_at "UTC, last change"
        datetime completed_at "UTC, set when DONE"
    }
    TASK_EVENTS {
        int id PK
        int task_id FK "indexed"
        int actor_id FK "nullable"
        string event_type "created, status_changed, ..."
        string old_value "nullable"
        string new_value "nullable"
        datetime occurred_at "UTC, indexed"
    }
```

**Event types** written by `app/crud.py`: `created` (new value: initial status), `status_changed`, `priority_changed`, `due_date_changed`, `project_changed` (old and new values), `details_updated` (new value: the changed fields, for example `title,description`) and `deleted` (soft delete). Changes that do not alter a value write nothing. Deleting a project or user hard-deletes its tasks and their events; events a deleted user wrote on other people's tasks are kept with `actor_id` set to null.

Status, priority and role are stored as strings and constrained by the Pydantic schemas, not by database constraints. All timestamps are written in UTC by the application.

## Metrics

Implemented in [`app/reports.py`](app/reports.py). "Tasks" always means tasks that are not soft-deleted. `as_of` is the report date (query parameter, default today in UTC). "A user's tasks" are the tasks in projects that user owns.

| Metric | Definition | Endpoints |
| --- | --- | --- |
| Open tasks | status `TODO` or `IN_PROGRESS` | summaries, workload, projects |
| Overdue tasks | open, `due_date` set and `due_date < as_of` | summaries, workload, projects, overdue lists |
| Completion rate | `DONE` tasks ÷ all tasks (0 when there are none), 4 decimals | summaries, project progress |
| Median cycle time | median of `completed_at − created_at` in days over `DONE` tasks that have a `completed_at` | summaries |
| Completed in the last 30 days | `as_of − 30 days ≤ completed_at < as_of + 1 day` | summaries, workload |
| Due in the next 7 days | open and `as_of ≤ due_date ≤ as_of + 7 days` | personal summary, `/reports/me/upcoming` (`days` is configurable) |
| Weekly trend | tasks created (by `created_at`) and completed (by `completed_at`) per ISO week (Monday start, UTC) for the `weeks` weeks up to and including the week of `as_of`; empty weeks are 0 | `/reports/*/trend` |
| Project progress | per project: total, `TODO`, `IN_PROGRESS`, `DONE`, overdue, and `DONE ÷ total` | `/reports/admin/projects` |
| Status / priority distribution | task counts per status and per priority | `/reports/admin/status-distribution`, `/reports/me/breakdown` |

Counts are SQL aggregates (`COUNT`, `SUM(CASE …)`, `GROUP BY`). Two expressions differ between the databases and are small SQLAlchemy constructs compiled per dialect: the Monday of a timestamp's week (`date_trunc('week', …)` on PostgreSQL, `date(…, '-6 days', 'weekday 1')` on SQLite) and a timestamp in epoch seconds (`EXTRACT(EPOCH …)` vs `julianday`). The median is taken in Python over the durations the query returns, because SQLite has no percentile function. On the default demo dataset all eleven report endpoints returned byte-identical JSON on SQLite and PostgreSQL.

**Note on pre-0002 data:** tasks that were already `DONE` before revision `0002` have no `completed_at` (it was never recorded). They count as done everywhere but are left out of cycle time and "completed in the last 30 days".

## API reference

Read from [`app/routers/`](app/routers/). **Role:** *public* = no token; *any* = any signed-in user (members are limited to their own records); *admin* = admin role required.

| # | Method | Path | Purpose | Query parameters | Role | Success | Errors |
| --- | --- | --- | --- | --- | --- | --- | --- |
| – | `GET` | `/` | Welcome message | – | public | 200 | – |
| 1 | `POST` | `/auth/login` | OAuth2 password form (`username` = email, `password`) → bearer token | – | public | 200 | 401, 422 |
| 2 | `GET` | `/auth/me` | The signed-in user | – | any | 200 | 401 |
| 3 | `POST` | `/auth/register` | Self-sign-up; always creates a member | – | public | 201 | 409 duplicate email, 422 |
| 4 | `POST` | `/users` | Create a user with password and role | – | admin | 201 | 403, 409, 422 |
| 5 | `GET` | `/users` | List users | `skip`, `limit` | admin | 200 | 403, 422 |
| 6 | `GET` | `/users/{user_id}` | Get one user | – | admin | 200 | 403, 404 |
| 7 | `PUT` | `/users/{user_id}` | Update name, email, password and/or role | – | admin | 200 | 403, 404, 409, 422 |
| 8 | `DELETE` | `/users/{user_id}` | Delete a user, their projects, tasks and those tasks' events | – | admin | 204 | 403, 404, 409 (self) |
| 9 | `POST` | `/projects` | Create a project (owner defaults to the caller) | – | any | 201 | 403 other owner, 404 user, 422 |
| 10 | `GET` | `/projects` | List visible projects | `skip`, `limit`, `user_id` | any | 200 | 422 |
| 11 | `GET` | `/projects/{project_id}` | Get one project | – | any | 200 | 404 |
| 12 | `PUT` | `/projects/{project_id}` | Update title, description or owner | – | any | 200 | 403, 404, 422 |
| 13 | `DELETE` | `/projects/{project_id}` | Delete a project, its tasks and their events | – | any | 204 | 404 |
| 14 | `POST` | `/tasks` | Create a task in a visible project | – | any | 201 | 404 project, 422 |
| 15 | `GET` | `/tasks` | List visible, non-deleted tasks | `skip`, `limit`, `status`, `priority`, `project_id` | any | 200 | 422 |
| 16 | `GET` | `/tasks/{task_id}` | Get one task | – | any | 200 | 404 (also if soft-deleted) |
| 17 | `GET` | `/tasks/{task_id}/events` | The task's event history, oldest first | – | any | 200 | 404 |
| 18 | `PUT` | `/tasks/{task_id}` | Update any field, including moving it to another visible project | – | any | 200 | 404, 422 |
| 19 | `PATCH` | `/tasks/{task_id}/status` | Change status only | – | any | 200 | 404, 422 |
| 20 | `PATCH` | `/tasks/{task_id}/priority` | Change priority only | – | any | 200 | 404, 422 |
| 21 | `DELETE` | `/tasks/{task_id}` | Soft-delete a task | – | any | 204 | 404 |
| 22 | `GET` | `/reports/admin/summary` | Organisation KPIs | `as_of` | admin | 200 | 403, 422 |
| 23 | `GET` | `/reports/admin/trend` | Created vs completed per ISO week | `as_of`, `weeks` (1–52, default 12) | admin | 200 | 403, 422 |
| 24 | `GET` | `/reports/admin/workload` | Per user: projects, open, overdue, done in 30 days | `as_of` | admin | 200 | 403 |
| 25 | `GET` | `/reports/admin/projects` | Per project: status counts, overdue, progress | `as_of` | admin | 200 | 403 |
| 26 | `GET` | `/reports/admin/status-distribution` | Counts by status and by priority | `as_of` | admin | 200 | 403 |
| 27 | `GET` | `/reports/admin/overdue` | Overdue tasks, oldest due date first | `as_of`, `limit` (default 20) | admin | 200 | 403 |
| 28 | `GET` | `/reports/me/summary` | My KPIs, including due in 7 days | `as_of` | any | 200 | 422 |
| 29 | `GET` | `/reports/me/breakdown` | My tasks by status and by priority | `as_of` | any | 200 | 422 |
| 30 | `GET` | `/reports/me/trend` | My created vs completed per week | `as_of`, `weeks` | any | 200 | 422 |
| 31 | `GET` | `/reports/me/upcoming` | My open tasks due within `days` | `as_of`, `days` (1–90, default 7), `limit` | any | 200 | 422 |
| 32 | `GET` | `/reports/me/overdue` | My overdue tasks | `as_of`, `limit` | any | 200 | 422 |

Every endpoint except the public ones answers 401 without a valid token.

Example session against the demo data (output captured from this code):

```bash
TOKEN=$(curl -s -X POST localhost:8000/auth/login \
  -d username=admin@example.com -d password=demo-admin-2026 | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
curl -s -H "Authorization: Bearer $TOKEN" 'localhost:8000/reports/admin/summary?as_of=2026-11-27'
```

```json
{
  "as_of": "2026-11-27",
  "users": 25,
  "projects": 40,
  "tasks": 2326,
  "open_tasks": 372,
  "in_progress_tasks": 242,
  "done_tasks": 1954,
  "overdue_tasks": 129,
  "completion_rate": 0.8401,
  "median_cycle_time_days": 6.25,
  "completed_last_30_days": 731
}
```

Errors use FastAPI's `detail` field, for example `{"detail": "Incorrect email or password."}` (401), `{"detail": "Admin role required."}` (403) or `{"detail": "A user with this email already exists."}` (409).

## Getting started

Requirements: Python 3.12 or newer, Node.js 20 or newer. All commands run from the repository root.

**1. API**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head                               # creates or updates taskflow.db
python scripts/generate_demo_data.py --skip-migrations   # optional demo data, see below
uvicorn app.main:app --reload
```

The API listens on `http://127.0.0.1:8000`; Swagger UI is at `http://127.0.0.1:8000/docs`. Without `JWT_SECRET` set, the API logs a warning and uses a built-in development key ([Security notes](#security-notes)).

To start with an empty database instead of demo data, create the first admin:

```bash
python scripts/create_admin.py --email you@example.org --name "Your Name"   # prompts for a password
```

**2. Dashboard** (second terminal)

```bash
npm install
npm run dev
```

Open `http://127.0.0.1:5173` and sign in. The dashboard expects the API on port 8000 unless `VITE_API_BASE_URL` says otherwise.

## Demo data

[`scripts/generate_demo_data.py`](scripts/generate_demo_data.py) writes a synthetic dataset straight into `DATABASE_URL` through SQLAlchemy (after applying the migrations unless `--skip-migrations` is given):

```bash
python scripts/generate_demo_data.py               # refuses to run if users already exist
python scripts/generate_demo_data.py --reset       # deletes all rows first
python scripts/generate_demo_data.py --seed 7 --tasks 3000 --anchor 2026-11-27
```

**Why synthetic data:** public datasets (for example on Kaggle) need an account and come with their own licences, and none matches this schema with its event history. A seeded generator is reproducible, licence-free, contains no real people, and can be sized as needed.

**What it produces** with the defaults (seed `20261127`, anchor date `2026-11-27`), as measured on SQLite and PostgreSQL:

| | Count |
| --- | --- |
| Users | 25 (1 admin, 24 members; fictional names, all `@example.com`) |
| Projects | 40 (every member owns at least one) |
| Tasks | 2,400 created between 3 June and 26 November 2026 (events run until 27 November), of which 74 soft-deleted |
| Task status (non-deleted) | 130 `TODO`, 242 `IN_PROGRESS`, 1,954 `DONE` |
| Overdue on the anchor date | 129 |
| Task events | 7,354 (2,400 created, 4,406 status changes, 324 priority changes, 150 due-date changes, 74 deletions) |
| Fingerprint (SHA-256 of all rows except password hashes) | `e56ef17c0dc3aafd7953a3dc600194df45202a379bf3c868a2612229fa3b10e4` on both databases |

Each task is simulated as a lifecycle: created → (sometimes re-prioritised or postponed) → started after a wait that depends on priority → finished after a log-normal working time; about 3.5% are never started, 3.5% stall in progress, 4% of finished tasks are reopened and finished again, and 3% are soft-deleted. Task volume grows over the period and is lower at weekends. Events after the anchor date are cut off, and the task columns are derived by replaying the events, so the table and its history always agree. The generator moves PostgreSQL id sequences past the loaded rows, so the API can create new records straight after.

**Demo logins** (local demo credentials for the fictional accounts above; they are defined in the script and are not secrets):

| Role | Email | Password |
| --- | --- | --- |
| Admin | `admin@example.com` | `demo-admin-2026` |
| Member | `alex.rivera@example.com` | `demo-member-2026` |

Every other generated member also uses `demo-member-2026`. Never load this dataset into a database reachable by anyone else.

## Running with PostgreSQL

[`docker-compose.yml`](docker-compose.yml) starts PostgreSQL 17 and the API. The API container applies the migrations before it starts serving.

```bash
docker compose up --build --wait                               # API on 127.0.0.1:8000, Postgres on 127.0.0.1:5432
docker compose exec api python scripts/generate_demo_data.py   # optional demo data
python3 scripts/smoke_check.py                                 # optional end-to-end check of the demo data
npm run dev                                                    # dashboard
docker compose down -v                                         # stop and delete the database volume
```

The Postgres container also creates an empty `taskflow_test` database for the test suite:

```bash
TEST_DATABASE_URL=postgresql+psycopg://taskflow:taskflow@127.0.0.1:5432/taskflow_test pytest
```

Without Docker, point `DATABASE_URL` at any PostgreSQL database (`postgresql+psycopg://user:password@host:5432/dbname`), run `alembic upgrade head`, then start `uvicorn`. The published image can also be pulled instead of built: `docker pull ghcr.io/s4ql4ind43m0n/taskflow-nexus-api:latest` (available once the CD job has run on `main`).

## Database migrations

Schema changes go through [Alembic](https://alembic.sqlalchemy.org/) ([`migrations/`](migrations/)), using the same `DATABASE_URL` as the API.

| Revision | Changes |
| --- | --- |
| `0001` | `users`, `projects`, `tasks` (the original schema) |
| `0002` | `users.password_hash`, `users.role` (default `member`); `tasks.due_date` from text to `DATE`; `tasks.updated_at` (back-filled from `created_at`) and `tasks.completed_at`; indexes on `projects.user_id` and `tasks.project_id` |
| `0003` | `task_events` table with indexes on `task_id` and `occurred_at`; one back-filled `created` event per existing task (actor: the project owner) |

**Upgrading an existing database** (`alembic upgrade head`):

- `due_date` values that start with an ISO date (`2026-12-31`, `2026-12-01T10:30:00`) keep that date; anything else (`next Tuesday`, `2026-02-30`, empty) becomes `NULL`. The downgrade turns dates back into ISO text.
- Existing users become members **without a password** and cannot sign in until an admin sets one (`PUT /users/{id}` with `password`) or you run `scripts/create_admin.py`.
- Tasks already `DONE` get no `completed_at` ([Metrics](#metrics)).
- SQLite runs the column changes in batch mode (table rebuild). `alembic upgrade head --sql` renders the PostgreSQL DDL offline; in that mode the due-date conversion is a single SQL `UPDATE` for values matching `YYYY-MM-DD`.

| Task | Command |
| --- | --- |
| Apply all migrations | `alembic upgrade head` |
| Create a migration after changing `app/models.py` | `alembic revision --autogenerate -m "describe the change"`, then review the file |
| Undo the last migration | `alembic downgrade -1` |
| Show the SQL instead of running it | `alembic upgrade head --sql` |

## Configuration

Copy [`.env.example`](.env.example) to `.env` and adjust. The API reads the process environment and does not load `.env` itself (`set -a; source .env; set +a` first).

| Variable | Read by | Default | Notes |
| --- | --- | --- | --- |
| `DATABASE_URL` | API, Alembic, scripts | `sqlite:///./taskflow.db` | SQLite and PostgreSQL (`postgresql+psycopg://…`) are both tested. A bare in-memory URL (`sqlite://`) does not work for the server. |
| `JWT_SECRET` | API (`app/security.py`) | built-in development key | **Set your own** anywhere except local development, e.g. `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Changing it invalidates existing tokens. |
| `JWT_EXPIRE_MINUTES` | API | `60` | Token lifetime. There are no refresh tokens; the user signs in again. |
| `CORS_ORIGINS` | API (`app/main.py`) | Vite dev server on ports 5173 and 5174, `localhost` and `127.0.0.1` | Comma-separated list of allowed browser origins. |
| `VITE_API_BASE_URL` | Dashboard | `http://127.0.0.1:8000` | Vite loads it from `.env`. |
| `TEST_DATABASE_URL` | Tests | unset (in-memory SQLite) | A PostgreSQL URL whose database name ends in `_test`; its tables are dropped and recreated. |
| `POSTGRES_PASSWORD` | `docker-compose.yml` | `taskflow` | Local development only. |
| `TASKFLOW_ADMIN_PASSWORD` | `scripts/create_admin.py` | unset (prompt) | Lets the script run non-interactively. |

## Testing

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest                                   # API, in-memory SQLite
TEST_DATABASE_URL=postgresql+psycopg://…/taskflow_test pytest   # API, PostgreSQL
npm test                                 # front-end unit tests (Vitest)
```

The pytest suite has 127 tests: on SQLite 125 run and the two PostgreSQL-only migration tests are skipped; with `TEST_DATABASE_URL` all 127 run (the migrations build the schema once, every table is truncated after each test). The `get_db` dependency is overridden, so the suite never touches `taskflow.db`. The `client` fixture is signed in as an admin created directly in the database; `anon_client` sends no token; `make_member` creates members through the API and signs them in.

| File | Covers |
| --- | --- |
| `test_auth.py` | Login (success, case-insensitive email, wrong password, unknown user, account without password), token required on protected routes, expired, forged, `alg: none`, malformed and subject-less tokens, deleted user, `/auth/me`, registration (role cannot be chosen), admin password reset |
| `test_authorization.py` | The access matrix: member sees only own projects and tasks; another member's records answer 404 on all ten routes and are left unchanged; moving a task into someone else's project; 403 for handing projects away and for `/users`; admin can change anything; ownership changes move access; admin cannot delete or demote themselves; promotion takes effect immediately |
| `test_events.py` | `created`, status, priority, due date, project, details and delete events with old and new values; no event when nothing changes; `completed_at` set and cleared; actor attribution; history removed with hard deletes and kept (actor null) when the actor is deleted |
| `test_reports.py` | Every admin and personal report against a hand-built dataset with exact expected numbers (including a Sunday that belongs to the previous ISO week, a soft-deleted task and a legacy `DONE` task without `completed_at`); 401/403; defaults and parameter validation |
| `test_generator.py` | Same seed → identical dataset, different seed → different; default sizes; task columns agree with the replayed events; loading, fingerprint (same value on both databases), demo logins and reports on the loaded data, ids continue after the load |
| `test_migrations.py` | One head; upgrade, downgrade and re-upgrade on SQLite; no drift between migrations and models on SQLite and PostgreSQL; 0001-era rows convert correctly on SQLite and PostgreSQL (and back on downgrade); due-date parser; offline PostgreSQL DDL |
| `test_users.py`, `test_projects.py`, `test_tasks.py`, `test_root.py` | The original CRUD, validation, pagination, filter and soft-delete tests, now authenticated; email format and lower-casing; the 32 routes in the OpenAPI schema; CORS allow and deny |

`src/lib/format.test.ts` covers the dashboard's formatting helpers (4 Vitest tests).

## CI/CD

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every pull request and every push to `main`. Actions are pinned to full commit SHAs; the workflow token is read-only except where noted.

| Job | When | What it does |
| --- | --- | --- |
| API tests (SQLite) | always | `pytest` on Python 3.12 with in-memory SQLite |
| API tests (PostgreSQL 17) | always | `pytest` against a PostgreSQL 17 service container; the migrations build the schema |
| Docker Compose smoke test | always | Builds the image, starts PostgreSQL and the API, checks `alembic_version` is `0003`, runs the demo data generator inside the API container, then [`scripts/smoke_check.py`](scripts/smoke_check.py) logs in as the demo admin and member and asserts the report values for 2026-11-27 (for example 2,326 tasks, 129 overdue, completion rate 0.8401, median cycle time 6.25 days; Alex Rivera: 329 tasks, 18 overdue) and the 401/403 responses |
| Front-end tests, type check and build | always | `npm ci`, `npm test` (Vitest), `npm run build` (`tsc -b && vite build`) on Node.js 22 |
| **Publish API image to GHCR** | push to `main`, after all four jobs pass | Builds the `Dockerfile` with Buildx and pushes `ghcr.io/s4ql4ind43m0n/taskflow-nexus-api:sha-<short sha>` and `:latest`, with OCI labels linking the image to this repository. Uses `GITHUB_TOKEN`; `packages: write` is granted to this job only |
| **Build front end and upload `dist/`** | push to `main`, after all four jobs pass | Production build of the dashboard, uploaded as the workflow artifact `taskflow-web-dist-<sha>` (kept 14 days) |

Nothing is deployed to external infrastructure and no repository secrets are needed. Pull-request runs are cancelled when a newer commit arrives; runs on `main` are not, so a publish that has started finishes.

## Security notes

- **JWT secret.** Tokens are HS256-signed with `JWT_SECRET`. The built-in default exists only so the project runs out of the box locally; the API logs a warning when it is used. Docker Compose sets its own local default and CI uses a throwaway value. Set a long random secret for any shared or deployed environment.
- **Demo credentials.** The passwords in `scripts/generate_demo_data.py` (and on the dev-server login page) belong to fictional `example.com` accounts and exist only for local demos; production builds of the dashboard do not include them.
- **Passwords** are hashed with Argon2id (`pwdlib` recommended parameters). Login checks a dummy hash when the email is unknown so the response time does not reveal which emails exist; the error message is the same either way.
- **Authorisation** is enforced in the service layer on every query, not in the UI. Members get 404 for records they do not own. The role is read from the database per request, so revoking admin rights applies immediately; deleting a user invalidates their tokens.
- **Token storage.** The dashboard keeps the token in `localStorage` so a reload keeps the session. That is readable by any script on the page, so an XSS bug would expose it; an `HttpOnly` cookie with CSRF protection is the stronger option ([Roadmap](#roadmap)). Tokens expire after 60 minutes and there is no server-side revocation list.
- **Self-registration** (`POST /auth/register`) is open and always creates members, who only see their own data. Remove the route if accounts should be created by admins only.
- **CORS** allows only the origins in `CORS_ORIGINS` (default: the local Vite dev server). There is no rate limiting on `/auth/login`.

## Project structure

```text
app/
  main.py            FastAPI app, CORS, router registration
  database.py        Engine and session factory, DATABASE_URL, get_db
  models.py          SQLAlchemy models: User, Project, Task, TaskEvent
  schemas.py         Pydantic request/response models, enums, report shapes
  security.py        Argon2id hashing, JWT creation and validation
  deps.py            get_current_user, require_admin, error mapping
  crud.py            Service layer: ownership rules, task events, domain errors
  reports.py         Report queries and metric definitions
  routers/           auth.py, users.py, projects.py, tasks.py, reports.py
src/
  api/client.ts      Typed Axios client, token handling, 401 interceptor
  auth/              AuthContext (current user, login, logout)
  pages/             Login, AdminDashboard, MyDashboard, Users, Projects, Tasks
  components/        Charts (Recharts), Sidebar, StatCard, TaskCard, Modal, Toast
  lib/               Formatting helpers and their Vitest tests
  types/index.ts     TypeScript types mirroring the API schemas
migrations/          Alembic environment and revisions 0001-0003
scripts/             generate_demo_data.py, create_admin.py, smoke_check.py
tests/               pytest suite and fixtures
docs/                analytics.md, screenshots/
Dockerfile           API image: install, migrate, serve (includes scripts/)
docker-compose.yml   PostgreSQL 17 + API for local development
.github/workflows/   CI and CD
```

## Design decisions

- **Authorisation in the service layer.** Every `crud.py` function takes the acting user and scopes its queries, so a forgotten check in a router cannot leak data, and the rules are tested without HTTP. Routers only decide "signed in" vs "admin".
- **404, not 403, for other members' records.** A member cannot tell whether another member's project id exists. 403 is kept for actions that are understood but not allowed (handing a project to someone else, admin-only endpoints).
- **Stateless JWT, role re-read from the database.** No session table is needed, while role changes and deleted users take effect on the next request.
- **Events written by the application, not by triggers.** The service layer knows the actor and keeps one code path for SQLite and PostgreSQL. The trade-off: rows changed outside the API (for example by the generator or by hand) only have history if the writer adds it, which the generator does.
- **`completed_at` on the task as well as in the events.** Reports read one indexed column instead of replaying history; the events stay available for questions the columns cannot answer (reopen rates, time in status).
- **`as_of` on every report.** Results are reproducible, tests assert exact numbers, and the CI smoke test checks fixed values against a dataset generated for a fixed anchor date.
- **Portable SQL with two dialect-specific constructs** instead of raw SQL per database, so the same report code is tested on both.
- **Deterministic synthetic data with a fingerprint.** Determinism makes the demo, the screenshots and the CI assertions repeatable; the fingerprint proves both databases hold the same data.
- Kept from earlier versions: separate create/update/read schemas with partial updates, narrow `PATCH` endpoints for status and priority, soft delete for tasks, the paginated list envelope, migrations as the only way the schema changes, and the `_test` guard on the test database.

## Known limitations

- Tasks have no assignee; "a user's tasks" means tasks in projects the user owns, and workload is measured that way.
- Deletes are mixed: deleting a task is soft, deleting a project or user hard-deletes its tasks and their history.
- Status, priority and role are not constrained in the database, only by the API schemas.
- No refresh tokens, token revocation, password reset by email, or login rate limiting. The token lives in `localStorage`.
- Report queries scan the task table on every request; fine for thousands of tasks, but a larger installation would want pre-aggregated tables ([docs/analytics.md](docs/analytics.md)).
- The median cycle time is computed in Python over all done tasks in scope; it is not time-windowed.
- The dashboard loads at most 100 records per list, has no paging controls and no edit screens for users or projects (the API supports them). Front-end tests cover the formatting helpers only.
- Docker Compose runs the API and database; the dashboard still runs with `npm run dev` (or from the `dist/` artifact behind any static file server).

## Roadmap

- [x] API tests, CI, configurable database URL (November 2026)
- [x] Alembic migrations and PostgreSQL with Docker Compose (November 2026)
- [x] Authentication with roles, email validation, a real date type, `updated_at` / `completed_at` (November 2026)
- [x] Task event history, report endpoints, admin and personal dashboards (November 2026)
- [x] Deterministic demo data, image publishing to GHCR (November 2026)
- [ ] Task assignees separate from project owners
- [ ] `HttpOnly` cookie sessions or refresh tokens; login rate limiting
- [ ] Database `CHECK` constraints for status, priority and role
- [ ] Edit screens and paging controls; component tests
- [ ] Incremental export of `task_events` for a warehouse ([docs/analytics.md](docs/analytics.md))

## Changelog

- **November 2026** · Authentication and analytics. JWT login with admin and member roles (all resource endpoints now need a token), Argon2id passwords, email validation. Migrations `0002` (roles, passwords, `due_date` as `DATE`, `updated_at`, `completed_at`) and `0003` (`task_events`). Task event history and `GET /tasks/{id}/events`. Eleven report endpoints. Login page, admin dashboard and personal dashboard with Recharts. Deterministic demo data generator replacing `seed_demo_data.py`; `create_admin.py`; `smoke_check.py`. CI smoke test now checks auth and report values; new CD jobs publish the API image to GHCR and the front-end build as an artifact. **Breaking:** API clients must sign in; existing users need a password set; `due_date` is now a date.
- **November 2026** · Added Alembic migrations (revision `0001`), PostgreSQL support through psycopg 3, a Dockerfile and Docker Compose stack, a PostgreSQL test mode, migration tests, and CI jobs for PostgreSQL and Compose.
- **November 2026** · Added screenshots, a demo-data seed script, and the header shows the configured API URL.
- **November 2026** · Added the pytest suite, GitHub Actions CI, the `DATABASE_URL` setting with `.env.example`, and this README.
- **July 2026** · Initial API and dashboard.
