"""Generate a reproducible, synthetic demo dataset straight into the database.

    python scripts/generate_demo_data.py                 # DATABASE_URL or sqlite:///./taskflow.db
    python scripts/generate_demo_data.py --reset         # wipe existing rows first
    python scripts/generate_demo_data.py --seed 7 --tasks 3000 --anchor 2026-11-27

What it does:
1. applies the Alembic migrations (skip with --skip-migrations);
2. builds the dataset in memory from a seeded random generator, relative to a
   fixed anchor date, so the same seed and anchor always give the same rows;
3. bulk-inserts users, projects, tasks and task_events with SQLAlchemy, then
   prints row counts and a SHA-256 fingerprint of the loaded data.

Everything is fictional: names are made up and every email uses the reserved
example.com domain. The two passwords below are local demo credentials for
these fake accounts only.

Each task is simulated as a lifecycle: created -> (priority / due-date changes)
-> IN_PROGRESS -> DONE, with some tasks never started, some stuck in progress,
a few reopened and a few soft-deleted. Every step is a task_events row, and the
final task columns (status, priority, due_date, completed_at, updated_at,
is_deleted) are derived by replaying those events, so the two always agree.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from sqlalchemy import Engine, create_engine, delete, func, insert, select, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app import models  # noqa: E402
from app.security import hash_password  # noqa: E402

DEFAULT_SEED = 20261127
DEFAULT_ANCHOR = date(2026, 11, 27)
DEFAULT_MEMBERS = 24
DEFAULT_PROJECTS = 40
DEFAULT_TASKS = 2400
HISTORY_DAYS = 182  # about six months before the anchor

# Local demo credentials for the fictional accounts created here. Not secrets.
DEMO_ADMIN_EMAIL = "admin@example.com"
DEMO_ADMIN_PASSWORD = "demo-admin-2026"
DEMO_MEMBER_EMAIL = "alex.rivera@example.com"
DEMO_MEMBER_PASSWORD = "demo-member-2026"

FIRST_NAMES = [
    "Jordan", "Sam", "Taylor", "Casey", "Riley", "Morgan", "Jamie", "Avery", "Quinn", "Rowan",
    "Elliot", "Harper", "Noor", "Imran", "Leila", "Mateo", "Sofia", "Kenji", "Amara", "Tomas",
    "Priya", "Olu", "Freya", "Hassan", "Ines", "Lukas", "Zara", "Diego", "Mei", "Ravi",
]
LAST_NAMES = [
    "Lee", "Patel", "Kim", "Okafor", "Novak", "Santos", "Haddad", "Fischer", "Moreau", "Tanaka",
    "Mensah", "Larsen", "Costa", "Ahmed", "Walsh", "Ivanova", "Reyes", "Byrne", "Nakamura", "Silva",
    "Kowalski", "Dubois", "Rahman", "Lindqvist", "Ferreira", "Osei", "Brennan", "Yilmaz",
]
PROJECT_TITLES = [
    "Website relaunch", "Data warehouse migration", "Mobile app beta", "Customer onboarding revamp",
    "Quarterly KPI pack", "Billing system upgrade", "Support knowledge base", "Security audit follow-up",
    "Churn analysis", "Partner portal", "Design system v2", "Search relevance tuning",
    "Accessibility review", "Payments reconciliation", "Marketing attribution model", "Internal wiki cleanup",
    "Inventory forecasting", "Hiring pipeline tracker", "API rate limiting", "Email deliverability",
    "Event tracking plan", "Pricing page experiment", "Release automation", "Cost dashboard",
    "Mobile push notifications", "Data retention policy", "SSO rollout", "Localization (FR, DE)",
    "Customer health score", "Incident runbooks", "Warehouse dbt models", "Office move logistics",
    "Feature flag service", "Annual planning", "Vendor contract review", "Content calendar Q1",
    "Recommendation widget", "Log pipeline upgrade", "Sales CRM cleanup", "Onboarding analytics",
]
TASK_VERBS = [
    "Draft", "Review", "Fix", "Implement", "Document", "Test", "Migrate", "Refactor", "Analyse",
    "Prepare", "Design", "Automate", "Validate", "Update", "Benchmark",
]
TASK_OBJECTS = [
    "onboarding emails", "billing webhook", "release checklist", "dashboard filters", "login flow",
    "data-quality checks", "nightly load job", "pricing copy", "error budget report", "access roles",
    "search index", "CSV export", "retention cohort query", "API pagination", "invoice template",
    "mobile settings screen", "support macros", "SLA definitions", "feature flag rules", "ETL mappings",
    "accessibility issues", "test fixtures", "monitoring alerts", "user interviews", "sprint report",
]
PRIORITY_WEIGHTS = {"HIGH": 0.22, "MEDIUM": 0.50, "LOW": 0.28}
# Median working time (days) once a task is started, by priority.
WORK_MEDIAN_DAYS = {"HIGH": 2.0, "MEDIUM": 4.0, "LOW": 6.5}
# Mean wait (days) between creation and starting, by priority.
START_MEAN_DAYS = {"HIGH": 0.7, "MEDIUM": 2.5, "LOW": 5.0}


@dataclass
class Event:
    at: datetime
    type: str
    actor: int
    old: str | None = None
    new: str | None = None


@dataclass
class Dataset:
    users: list[dict[str, Any]] = field(default_factory=list)
    projects: list[dict[str, Any]] = field(default_factory=list)
    tasks: list[dict[str, Any]] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)


def _at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=timezone.utc)


def _weighted(rng: random.Random, weights: dict[str, float]) -> str:
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def _work_hours(rng: random.Random, start: datetime, days: float) -> datetime:
    """start + days, nudged into working hours (08:00-18:59 UTC), seconds dropped."""
    end = start + timedelta(days=days)
    end = end.replace(hour=8 + rng.randrange(11), minute=rng.randrange(60), second=0, microsecond=0)
    return max(end, start + timedelta(minutes=30))


def build_dataset(
    seed: int = DEFAULT_SEED,
    anchor: date = DEFAULT_ANCHOR,
    members: int = DEFAULT_MEMBERS,
    projects: int = DEFAULT_PROJECTS,
    tasks: int = DEFAULT_TASKS,
) -> Dataset:
    rng = random.Random(seed)
    anchor_end = _at(anchor, 18)
    history_start = anchor - timedelta(days=HISTORY_DAYS)
    data = Dataset()

    # Users: one admin, a fixed first member (the demo login) and random names.
    data.users.append(
        {"id": 1, "name": "Demo Admin", "email": DEMO_ADMIN_EMAIL, "role": "admin",
         "created_at": _at(history_start - timedelta(days=30), 9)}
    )
    names = {("Alex", "Rivera")}
    people = [("Alex", "Rivera")]
    while len(people) < members:
        pair = (rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES))
        if pair not in names:
            names.add(pair)
            people.append(pair)
    for i, (first, last) in enumerate(people, start=2):
        joined = history_start - timedelta(days=rng.randrange(0, 30))
        data.users.append(
            {"id": i, "name": f"{first} {last}", "email": f"{first.lower()}.{last.lower()}@example.com",
             "role": "member", "created_at": _at(joined, 9 + rng.randrange(8), rng.randrange(60))}
        )
    member_ids = [u["id"] for u in data.users if u["role"] == "member"]

    # Projects: every member owns at least one, Alex owns three, the admin two.
    owners = list(member_ids) + [2, 2, 1, 1]
    while len(owners) < projects:
        owners.append(rng.choice(member_ids))
    owners = owners[:projects]
    rng.shuffle(owners)
    titles = list(PROJECT_TITLES)
    rng.shuffle(titles)
    project_weight: dict[int, float] = {}
    project_start: dict[int, date] = {}
    for pid in range(1, projects + 1):
        # Most projects existed for the whole window; a quarter started later.
        offset = rng.randrange(0, 20) if rng.random() < 0.75 else rng.randrange(30, 140)
        started = history_start + timedelta(days=offset)
        project_start[pid] = started
        project_weight[pid] = rng.lognormvariate(0, 0.5)
        title = titles[(pid - 1) % len(titles)]
        if pid > len(titles):
            title = f"{title} (phase {pid // len(titles) + 1})"
        data.projects.append(
            {"id": pid, "title": title, "description": f"Synthetic demo project #{pid}.",
             "user_id": owners[pid - 1], "created_at": _at(started, 10)}
        )
    owner_of = {p["id"]: p["user_id"] for p in data.projects}
    pids = list(project_weight)
    weights = [project_weight[p] for p in pids]

    event_id = 0
    for tid in range(1, tasks + 1):
        pid = rng.choices(pids, weights=weights)[0]
        owner = owner_of[pid]
        first_day = max(project_start[pid], history_start)
        span = (anchor - first_day).days
        # Volume grows over time and is lower at weekends.
        while True:
            day = first_day + timedelta(days=int(span * math.sqrt(rng.random())))
            if day.weekday() < 5 or rng.random() < 0.25:
                break
        created = _at(day, 8 + rng.randrange(10), rng.randrange(60))
        if created > anchor_end:
            created = anchor_end - timedelta(hours=1 + rng.randrange(6))
        priority = _weighted(rng, PRIORITY_WEIGHTS)
        status = "TODO"
        due: date | None = None
        if rng.random() < 0.85:
            horizon = (2, 12) if priority == "HIGH" else (4, 35)
            due = created.date() + timedelta(days=rng.randint(*horizon))
        actor = owner if rng.random() < 0.9 else 1

        events = [Event(created, "created", actor, None, "TODO")]
        start_at = created + timedelta(days=rng.expovariate(1 / START_MEAN_DAYS[priority]))
        start_at = _work_hours(rng, created, (start_at - created).total_seconds() / 86400)
        never_started = rng.random() < 0.035
        stuck = rng.random() < 0.035
        work = rng.lognormvariate(math.log(WORK_MEDIAN_DAYS[priority]), 0.7)
        done_at = _work_hours(rng, start_at, work)

        if rng.random() < 0.12:  # priority re-triaged once
            new_priority = rng.choice([p for p in PRIORITY_WEIGHTS if p != priority])
            at = created + (start_at - created) * rng.random()
            events.append(Event(at.replace(microsecond=0), "priority_changed", owner, priority, new_priority))
        if due is not None and rng.random() < 0.08:  # deadline pushed back
            new_due = due + timedelta(days=rng.choice([3, 7, 14]))
            at = created + (start_at - created) * rng.random()
            events.append(Event(at.replace(microsecond=0), "due_date_changed", owner, due.isoformat(), new_due.isoformat()))
        if not never_started:
            who = owner if rng.random() < 0.85 else 1
            events.append(Event(start_at, "status_changed", who, "TODO", "IN_PROGRESS"))
            if not stuck:
                events.append(Event(done_at, "status_changed", who, "IN_PROGRESS", "DONE"))
                if rng.random() < 0.04:  # reopened after review, then finished again
                    reopen = _work_hours(rng, done_at, rng.uniform(0.5, 3))
                    redone = _work_hours(rng, reopen, rng.uniform(0.5, 4))
                    events.append(Event(reopen, "status_changed", owner, "DONE", "IN_PROGRESS"))
                    events.append(Event(redone, "status_changed", owner, "IN_PROGRESS", "DONE"))

        cutoff = anchor_end
        if rng.random() < 0.03:  # soft-deleted at some point before the anchor
            deleted_at = created + (anchor_end - created) * rng.uniform(0.05, 0.6)
            deleted_at = deleted_at.replace(microsecond=0)
            cutoff = deleted_at
            events = [e for e in events if e.at < deleted_at]
            events.append(Event(deleted_at, "deleted", owner))
        events = sorted((e for e in events if e.at <= cutoff), key=lambda e: (e.at, e.type != "created"))

        # Replay the history to get the task's final state.
        completed_at = None
        deleted = False
        for e in events:
            if e.type == "status_changed":
                status = e.new or status
                completed_at = e.at if status == "DONE" else None
            elif e.type == "priority_changed":
                priority = e.new or priority
            elif e.type == "due_date_changed":
                due = date.fromisoformat(e.new) if e.new else None
            elif e.type == "deleted":
                deleted = True

        verb, obj = rng.choice(TASK_VERBS), rng.choice(TASK_OBJECTS)
        data.tasks.append(
            {"id": tid, "title": f"{verb} {obj}",
             "description": None if rng.random() < 0.4 else f"{verb} the {obj} for {data.projects[pid - 1]['title']}.",
             "status": status, "priority": priority, "due_date": due, "is_deleted": deleted,
             "project_id": pid, "created_at": created, "updated_at": events[-1].at, "completed_at": completed_at}
        )
        for e in events:
            event_id += 1
            data.events.append(
                {"id": event_id, "task_id": tid, "actor_id": e.actor, "event_type": e.type,
                 "old_value": e.old, "new_value": e.new, "occurred_at": e.at}
            )
    return data


# --- loading ---------------------------------------------------------------------------


def apply_migrations(database_url: str) -> None:
    from alembic import command
    from alembic.config import Config

    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(REPO_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")


def load_dataset(session: Session, data: Dataset, reset: bool = False) -> None:
    existing = session.scalar(select(func.count()).select_from(models.User)) or 0
    if existing and not reset:
        raise SystemExit(f"The database already has {existing} users; rerun with --reset to replace all data.")
    if reset:
        for model in (models.TaskEvent, models.Task, models.Project, models.User):
            session.execute(delete(model))

    hashes = {"admin": hash_password(DEMO_ADMIN_PASSWORD), "member": hash_password(DEMO_MEMBER_PASSWORD)}
    users = [{**u, "password_hash": hashes[u["role"]]} for u in data.users]
    session.execute(insert(models.User), users)
    session.execute(insert(models.Project), data.projects)
    session.execute(insert(models.Task), data.tasks)
    for start in range(0, len(data.events), 5000):
        session.execute(insert(models.TaskEvent), data.events[start : start + 5000])

    # Explicit ids do not advance PostgreSQL sequences; move them past the data.
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        for table in ("users", "projects", "tasks", "task_events"):
            session.execute(
                text(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), (SELECT MAX(id) FROM {table}))")
            )
    session.commit()


def _canonical(value: Any) -> Any:
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value.replace(microsecond=0).isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool):
        return int(value)
    return value


def fingerprint(session: Session) -> str:
    """SHA-256 over every loaded row (password hashes excluded: they are salted)."""
    digest = hashlib.sha256()
    tables = [
        (models.User, ["id", "name", "email", "role", "created_at"]),
        (models.Project, ["id", "title", "description", "user_id", "created_at"]),
        (models.Task, ["id", "title", "description", "status", "priority", "due_date", "is_deleted",
                       "project_id", "created_at", "updated_at", "completed_at"]),
        (models.TaskEvent, ["id", "task_id", "actor_id", "event_type", "old_value", "new_value", "occurred_at"]),
    ]
    for model, columns in tables:
        rows = session.execute(select(*(getattr(model, c) for c in columns)).order_by(model.id))
        for row in rows:
            digest.update(json.dumps([_canonical(v) for v in row]).encode())
    return digest.hexdigest()


def summarise(session: Session, anchor: date) -> dict[str, Any]:
    task = models.Task
    live = task.is_deleted.is_(False)
    by_status = dict(session.execute(select(task.status, func.count()).where(live).group_by(task.status)).all())
    overdue = session.scalar(
        select(func.count()).where(live, task.status != "DONE", task.due_date.is_not(None), task.due_date < anchor)
    )
    return {
        "users": session.scalar(select(func.count()).select_from(models.User)),
        "projects": session.scalar(select(func.count()).select_from(models.Project)),
        "tasks": session.scalar(select(func.count()).select_from(task)),
        "deleted_tasks": session.scalar(select(func.count()).where(task.is_deleted.is_(True))),
        "task_events": session.scalar(select(func.count()).select_from(models.TaskEvent)),
        "by_status": {k: by_status.get(k, 0) for k in ("TODO", "IN_PROGRESS", "DONE")},
        "overdue_at_anchor": overdue,
        "fingerprint": fingerprint(session),
    }


def generate(engine: Engine, seed: int, anchor: date, members: int, projects: int, tasks: int, reset: bool) -> dict[str, Any]:
    data = build_dataset(seed=seed, anchor=anchor, members=members, projects=projects, tasks=tasks)
    with Session(engine) as session:
        load_dataset(session, data, reset=reset)
        return summarise(session, anchor)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL", "sqlite:///./taskflow.db"))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--anchor", type=date.fromisoformat, default=DEFAULT_ANCHOR,
                        help="Last day of the generated history (YYYY-MM-DD).")
    parser.add_argument("--members", type=int, default=DEFAULT_MEMBERS)
    parser.add_argument("--projects", type=int, default=DEFAULT_PROJECTS)
    parser.add_argument("--tasks", type=int, default=DEFAULT_TASKS)
    parser.add_argument("--reset", action="store_true", help="Delete all existing rows first.")
    parser.add_argument("--skip-migrations", action="store_true")
    args = parser.parse_args(argv)
    if args.members < 1 or args.projects < 4 or args.tasks < 1:
        parser.error("need at least 1 member, 4 projects and 1 task")

    if not args.skip_migrations:
        apply_migrations(args.database_url)
    engine = create_engine(args.database_url)
    summary = generate(engine, args.seed, args.anchor, args.members, args.projects, args.tasks, args.reset)
    engine.dispose()
    print(json.dumps({"seed": args.seed, "anchor": args.anchor.isoformat(), **summary}, indent=2))
    print(f"Demo logins (local only): {DEMO_ADMIN_EMAIL} / {DEMO_ADMIN_PASSWORD}, "
          f"{DEMO_MEMBER_EMAIL} / {DEMO_MEMBER_PASSWORD}")


if __name__ == "__main__":
    main()
