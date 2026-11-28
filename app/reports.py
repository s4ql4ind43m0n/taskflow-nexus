"""Report queries for the admin and personal dashboards.

All metrics are computed from the tasks, projects and users tables (plus
completed_at, which the service layer keeps in step with task_events). Every
query runs on SQLite and PostgreSQL: the two expressions that differ between
the dialects (the Monday of a timestamp's ISO week, and a timestamp as epoch
seconds) are small custom constructs compiled per dialect below.

Definitions (also in README and docs/analytics.md). "Tasks" always means
non-deleted tasks; `as_of` is the report date (default: today in UTC).

* open task: status TODO or IN_PROGRESS.
* overdue task: open, has a due_date, and due_date < as_of.
* completion rate: DONE tasks / all tasks.
* cycle time: completed_at - created_at of a DONE task; the median is taken
  over all DONE tasks with a completed_at.
* completed in the last 30 days: as_of - 30 days <= completed_at < as_of + 1 day.
* weekly trend: tasks created and tasks completed per ISO week (Monday start,
  UTC) for the `weeks` weeks up to and including the week of as_of.
* a user's tasks: tasks in projects that user owns.
"""

from __future__ import annotations

import statistics
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import ColumnElement, Date, Float, and_, case, func, select
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.sql.expression import FunctionElement

from app import models, schemas

Task = models.Task
Project = models.Project
User = models.User

STATUSES = ("TODO", "IN_PROGRESS", "DONE")
PRIORITIES = ("HIGH", "MEDIUM", "LOW")


# --- dialect-specific SQL expressions -----------------------------------------------


class week_start(FunctionElement):
    """Monday (UTC) of the ISO week containing a timestamp, as a date."""

    type = Date()
    inherit_cache = True


@compiles(week_start, "postgresql")
def _week_start_pg(element, compiler, **kw):  # type: ignore[no-untyped-def]
    (arg,) = list(element.clauses)
    return f"CAST(date_trunc('week', timezone('UTC', {compiler.process(arg, **kw)})) AS DATE)"


@compiles(week_start, "sqlite")
def _week_start_sqlite(element, compiler, **kw):  # type: ignore[no-untyped-def]
    (arg,) = list(element.clauses)
    # Go back six days, then forward to the next Monday: the Monday on or before.
    return f"date({compiler.process(arg, **kw)}, '-6 days', 'weekday 1')"


class epoch_seconds(FunctionElement):
    """A timestamp as seconds since 1970-01-01 UTC."""

    type = Float()
    inherit_cache = True


@compiles(epoch_seconds, "postgresql")
def _epoch_pg(element, compiler, **kw):  # type: ignore[no-untyped-def]
    (arg,) = list(element.clauses)
    return f"EXTRACT(EPOCH FROM {compiler.process(arg, **kw)})"


@compiles(epoch_seconds, "sqlite")
def _epoch_sqlite(element, compiler, **kw):  # type: ignore[no-untyped-def]
    (arg,) = list(element.clauses)
    return f"((julianday({compiler.process(arg, **kw)}) - 2440587.5) * 86400.0)"


# --- helpers ----------------------------------------------------------------------------


def today_utc() -> date:
    return datetime.now(timezone.utc).date()


def _day_start(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=timezone.utc)


def _as_date(value: object) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _base(owner_id: int | None) -> list[ColumnElement[bool]]:
    """Filters shared by every task query: not deleted, optionally one owner's projects."""
    conditions: list[ColumnElement[bool]] = [Task.is_deleted.is_(False)]
    if owner_id is not None:
        conditions.append(Task.project_id.in_(select(Project.id).where(Project.user_id == owner_id)))
    return conditions


def _is_open() -> ColumnElement[bool]:
    return Task.status != "DONE"


def _is_overdue(as_of: date) -> ColumnElement[bool]:
    return and_(_is_open(), Task.due_date.is_not(None), Task.due_date < as_of)


def _completed_in_window(as_of: date, days: int) -> ColumnElement[bool]:
    return and_(
        Task.completed_at.is_not(None),
        Task.completed_at >= _day_start(as_of - timedelta(days=days)),
        Task.completed_at < _day_start(as_of + timedelta(days=1)),
    )


def _count_if(condition: ColumnElement[bool]):  # type: ignore[no-untyped-def]
    return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)


def _task_counts(db: Session, as_of: date, owner_id: int | None) -> dict[str, int]:
    row = db.execute(
        select(
            func.count(Task.id),
            _count_if(_is_open()),
            _count_if(Task.status == "IN_PROGRESS"),
            _count_if(Task.status == "DONE"),
            _count_if(_is_overdue(as_of)),
            _count_if(_completed_in_window(as_of, 30)),
        ).where(*_base(owner_id))
    ).one()
    keys = ("tasks", "open_tasks", "in_progress_tasks", "done_tasks", "overdue_tasks", "completed_last_30_days")
    return {key: int(value or 0) for key, value in zip(keys, row, strict=True)}


def _median_cycle_days(db: Session, owner_id: int | None) -> float | None:
    durations = db.scalars(
        select(epoch_seconds(Task.completed_at) - epoch_seconds(Task.created_at)).where(
            *_base(owner_id), Task.status == "DONE", Task.completed_at.is_not(None)
        )
    ).all()
    if not durations:
        return None
    return round(statistics.median(float(d) for d in durations) / 86400.0, 2)


def _rate(part: int, whole: int) -> float:
    return round(part / whole, 4) if whole else 0.0


# --- summaries -----------------------------------------------------------------------------


def org_summary(db: Session, as_of: date) -> schemas.OrgSummary:
    counts = _task_counts(db, as_of, owner_id=None)
    return schemas.OrgSummary(
        as_of=as_of,
        users=db.scalar(select(func.count(User.id))) or 0,
        projects=db.scalar(select(func.count(Project.id))) or 0,
        completion_rate=_rate(counts["done_tasks"], counts["tasks"]),
        median_cycle_time_days=_median_cycle_days(db, owner_id=None),
        **counts,
    )


def personal_summary(db: Session, user: models.User, as_of: date) -> schemas.PersonalSummary:
    counts = _task_counts(db, as_of, owner_id=user.id)
    due_soon = db.scalar(
        select(func.count(Task.id)).where(*_base(user.id), *_due_within(as_of, 7))
    )
    return schemas.PersonalSummary(
        as_of=as_of,
        projects=db.scalar(select(func.count(Project.id)).where(Project.user_id == user.id)) or 0,
        due_next_7_days=due_soon or 0,
        completion_rate=_rate(counts["done_tasks"], counts["tasks"]),
        median_cycle_time_days=_median_cycle_days(db, owner_id=user.id),
        **counts,
    )


# --- trend ------------------------------------------------------------------------------------


def weekly_trend(db: Session, as_of: date, weeks: int, owner_id: int | None = None) -> schemas.TrendResponse:
    last_monday = as_of - timedelta(days=as_of.weekday())
    first_monday = last_monday - timedelta(weeks=weeks - 1)
    start, end = _day_start(first_monday), _day_start(last_monday + timedelta(days=7))

    def per_week(column) -> dict[date, int]:  # type: ignore[no-untyped-def]
        bucket = week_start(column)
        rows = db.execute(
            select(bucket, func.count(Task.id))
            .where(*_base(owner_id), column.is_not(None), column >= start, column < end)
            .group_by(bucket)
        ).all()
        return {_as_date(week): int(count) for week, count in rows}

    created = per_week(Task.created_at)
    completed = per_week(Task.completed_at)
    points = []
    for i in range(weeks):
        monday = first_monday + timedelta(weeks=i)
        points.append(
            schemas.WeeklyPoint(week_start=monday, created=created.get(monday, 0), completed=completed.get(monday, 0))
        )
    return schemas.TrendResponse(as_of=as_of, weeks=weeks, points=points)


# --- admin tables ---------------------------------------------------------------------------


def workload(db: Session, as_of: date) -> list[schemas.WorkloadRow]:
    task_stats = (
        select(
            Project.user_id.label("user_id"),
            _count_if(_is_open()).label("open_tasks"),
            _count_if(_is_overdue(as_of)).label("overdue_tasks"),
            _count_if(_completed_in_window(as_of, 30)).label("done_last_30_days"),
        )
        .join(Project, Project.id == Task.project_id)
        .where(Task.is_deleted.is_(False))
        .group_by(Project.user_id)
        .subquery()
    )
    project_counts = (
        select(Project.user_id.label("user_id"), func.count(Project.id).label("projects"))
        .group_by(Project.user_id)
        .subquery()
    )
    rows = db.execute(
        select(
            User.id,
            User.name,
            User.email,
            User.role,
            func.coalesce(project_counts.c.projects, 0),
            func.coalesce(task_stats.c.open_tasks, 0),
            func.coalesce(task_stats.c.overdue_tasks, 0),
            func.coalesce(task_stats.c.done_last_30_days, 0),
        )
        .outerjoin(project_counts, project_counts.c.user_id == User.id)
        .outerjoin(task_stats, task_stats.c.user_id == User.id)
        .order_by(func.coalesce(task_stats.c.open_tasks, 0).desc(), User.id)
    ).all()
    return [
        schemas.WorkloadRow(
            user_id=r[0], name=r[1], email=r[2], role=r[3], projects=int(r[4]),
            open_tasks=int(r[5]), overdue_tasks=int(r[6]), done_last_30_days=int(r[7]),
        )
        for r in rows
    ]


def project_progress(db: Session, as_of: date) -> list[schemas.ProjectProgressRow]:
    rows = db.execute(
        select(
            Project.id,
            Project.title,
            User.id,
            User.name,
            func.count(Task.id),
            _count_if(Task.status == "TODO"),
            _count_if(Task.status == "IN_PROGRESS"),
            _count_if(Task.status == "DONE"),
            _count_if(_is_overdue(as_of)),
        )
        .join(User, User.id == Project.user_id)
        .outerjoin(Task, and_(Task.project_id == Project.id, Task.is_deleted.is_(False)))
        .group_by(Project.id, Project.title, User.id, User.name)
        .order_by(Project.id)
    ).all()
    return [
        schemas.ProjectProgressRow(
            project_id=r[0], title=r[1], owner_id=r[2], owner_name=r[3], total=int(r[4]),
            todo=int(r[5]), in_progress=int(r[6]), done=int(r[7]), overdue=int(r[8]),
            progress=_rate(int(r[7]), int(r[4])),
        )
        for r in rows
    ]


def breakdown(db: Session, as_of: date, owner_id: int | None = None) -> schemas.Breakdown:
    def counts(column, keys: Iterable[str]) -> list[schemas.CountByKey]:  # type: ignore[no-untyped-def]
        found = dict(db.execute(select(column, func.count(Task.id)).where(*_base(owner_id)).group_by(column)).all())
        return [schemas.CountByKey(key=k, count=int(found.get(k, 0))) for k in keys]

    return schemas.Breakdown(
        as_of=as_of, by_status=counts(Task.status, STATUSES), by_priority=counts(Task.priority, PRIORITIES)
    )


# --- task lists ----------------------------------------------------------------------------------


def _due_within(as_of: date, days: int) -> list[ColumnElement[bool]]:
    return [_is_open(), Task.due_date >= as_of, Task.due_date <= as_of + timedelta(days=days)]


def _task_list(
    db: Session, as_of: date, conditions: list[ColumnElement[bool]], order, limit: int  # type: ignore[no-untyped-def]
) -> schemas.TaskListReport:
    base = (
        select(Task, Project.title, User.id, User.name)
        .join(Project, Project.id == Task.project_id)
        .join(User, User.id == Project.user_id)
        .where(*conditions)
    )
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    items = []
    for task, project_title, owner_id, owner_name in db.execute(base.order_by(*order).limit(limit)).all():
        due = task.due_date
        items.append(
            schemas.TaskListItem(
                id=task.id, title=task.title, status=task.status, priority=task.priority, due_date=due,
                project_id=task.project_id, project_title=project_title, owner_id=owner_id, owner_name=owner_name,
                days_overdue=(as_of - due).days if due and due < as_of else None,
                days_until_due=(due - as_of).days if due and due >= as_of else None,
            )
        )
    return schemas.TaskListReport(as_of=as_of, total=total, items=items)


def overdue_tasks(db: Session, as_of: date, limit: int, owner_id: int | None = None) -> schemas.TaskListReport:
    return _task_list(db, as_of, [*_base(owner_id), _is_overdue(as_of)], (Task.due_date.asc(), Task.id), limit)


def upcoming_tasks(
    db: Session, as_of: date, days: int, limit: int, owner_id: int | None = None
) -> schemas.TaskListReport:
    return _task_list(db, as_of, [*_base(owner_id), *_due_within(as_of, days)], (Task.due_date.asc(), Task.id), limit)
