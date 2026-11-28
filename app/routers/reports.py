"""Report endpoints for the dashboards.

/reports/admin/* require the admin role and cover the whole organisation.
/reports/me/* are available to every signed-in user and cover only the tasks
in projects the caller owns. Metric definitions are in app/reports.py.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app import reports, schemas
from app.deps import AdminUser, CurrentUser, DBSession

router = APIRouter(prefix="/reports", tags=["Reports"])

AsOf = Annotated[
    date | None,
    Query(description="Report date (YYYY-MM-DD). Defaults to today in UTC."),
]
Weeks = Annotated[int, Query(ge=1, le=52, description="Number of ISO weeks, ending with the week of as_of.")]
Limit = Annotated[int, Query(ge=1, le=100)]


def _day(as_of: date | None) -> date:
    return as_of or reports.today_utc()


@router.get("/admin/summary", response_model=schemas.OrgSummary)
def admin_summary(db: DBSession, admin: AdminUser, as_of: AsOf = None) -> schemas.OrgSummary:
    return reports.org_summary(db, _day(as_of))


@router.get("/admin/trend", response_model=schemas.TrendResponse)
def admin_trend(db: DBSession, admin: AdminUser, as_of: AsOf = None, weeks: Weeks = 12) -> schemas.TrendResponse:
    return reports.weekly_trend(db, _day(as_of), weeks)


@router.get("/admin/workload", response_model=list[schemas.WorkloadRow])
def admin_workload(db: DBSession, admin: AdminUser, as_of: AsOf = None) -> list[schemas.WorkloadRow]:
    return reports.workload(db, _day(as_of))


@router.get("/admin/projects", response_model=list[schemas.ProjectProgressRow])
def admin_projects(db: DBSession, admin: AdminUser, as_of: AsOf = None) -> list[schemas.ProjectProgressRow]:
    return reports.project_progress(db, _day(as_of))


@router.get("/admin/status-distribution", response_model=schemas.Breakdown)
def admin_status_distribution(db: DBSession, admin: AdminUser, as_of: AsOf = None) -> schemas.Breakdown:
    return reports.breakdown(db, _day(as_of))


@router.get("/admin/overdue", response_model=schemas.TaskListReport)
def admin_overdue(db: DBSession, admin: AdminUser, as_of: AsOf = None, limit: Limit = 20) -> schemas.TaskListReport:
    return reports.overdue_tasks(db, _day(as_of), limit)


@router.get("/me/summary", response_model=schemas.PersonalSummary)
def my_summary(db: DBSession, user: CurrentUser, as_of: AsOf = None) -> schemas.PersonalSummary:
    return reports.personal_summary(db, user, _day(as_of))


@router.get("/me/breakdown", response_model=schemas.Breakdown)
def my_breakdown(db: DBSession, user: CurrentUser, as_of: AsOf = None) -> schemas.Breakdown:
    return reports.breakdown(db, _day(as_of), owner_id=user.id)


@router.get("/me/trend", response_model=schemas.TrendResponse)
def my_trend(db: DBSession, user: CurrentUser, as_of: AsOf = None, weeks: Weeks = 12) -> schemas.TrendResponse:
    return reports.weekly_trend(db, _day(as_of), weeks, owner_id=user.id)


@router.get("/me/upcoming", response_model=schemas.TaskListReport)
def my_upcoming(
    db: DBSession,
    user: CurrentUser,
    as_of: AsOf = None,
    days: Annotated[int, Query(ge=1, le=90)] = 7,
    limit: Limit = 20,
) -> schemas.TaskListReport:
    return reports.upcoming_tasks(db, _day(as_of), days, limit, owner_id=user.id)


@router.get("/me/overdue", response_model=schemas.TaskListReport)
def my_overdue(db: DBSession, user: CurrentUser, as_of: AsOf = None, limit: Limit = 20) -> schemas.TaskListReport:
    return reports.overdue_tasks(db, _day(as_of), limit, owner_id=user.id)
