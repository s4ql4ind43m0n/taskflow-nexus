"""Report endpoints against a small hand-built dataset with known answers.

Report date: Thursday 2026-03-12. ISO weeks start on Monday.

Mia (member) owns P1 and the empty P3; Noah (member) owns P2.

| task | project | created          | status      | completed        | due        | priority | notes            |
| ---- | ------- | ---------------- | ----------- | ---------------- | ---------- | -------- | ---------------- |
| t1   | P1      | 2026-03-02 09:00 | DONE        | 2026-03-04 09:00 | 2026-03-05 | HIGH     | cycle 2 days     |
| t2   | P1      | 2026-03-03 10:00 | DONE        | 2026-03-09 10:00 | 2026-03-10 | MEDIUM   | cycle 6 days     |
| t3   | P1      | 2026-02-23 08:00 | IN_PROGRESS |                  | 2026-03-10 | HIGH     | overdue 2 days   |
| t4   | P1      | 2026-03-10 12:00 | TODO        |                  | 2026-03-15 | LOW      | due in 3 days    |
| t5   | P1      | 2026-03-11 15:00 | TODO        |                  |            | MEDIUM   |                  |
| t6   | P1      | 2026-03-02 11:00 | TODO        |                  | 2026-03-01 | HIGH     | soft-deleted     |
| t7   | P2      | 2026-01-05 09:00 | DONE        | 2026-01-15 09:00 |            | LOW      | cycle 10 days    |
| t8   | P2      | 2026-03-09 09:00 | DONE        | 2026-03-12 21:00 |            | HIGH     | cycle 3.5 days   |
| t9   | P2      | 2026-03-01 18:00 | TODO        |                  | 2026-03-11 | MEDIUM   | Sunday; overdue 1 |
| t10  | P2      | 2026-02-02 09:00 | DONE        | (none: legacy)   |            | MEDIUM   | no cycle time    |
"""

from collections.abc import Callable
from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import models
from app.security import hash_password
from tests.conftest import MEMBER_PASSWORD, login

AS_OF = "2026-03-12"


def _ts(value: str) -> datetime:
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)


@pytest.fixture()
def dataset(db_session: Session, admin_user: models.User) -> dict[str, int]:
    hashed = hash_password(MEMBER_PASSWORD)
    mia = models.User(name="Mia", email="mia@example.com", role="member", password_hash=hashed)
    noah = models.User(name="Noah", email="noah@example.com", role="member", password_hash=hashed)
    db_session.add_all([mia, noah])
    db_session.flush()
    p1 = models.Project(title="P1", user_id=mia.id)
    p2 = models.Project(title="P2", user_id=noah.id)
    p3 = models.Project(title="P3", user_id=mia.id)
    db_session.add_all([p1, p2, p3])
    db_session.flush()

    rows = [
        ("t1", p1, "2026-03-02 09:00", "DONE", "2026-03-04 09:00", "2026-03-05", "HIGH", False),
        ("t2", p1, "2026-03-03 10:00", "DONE", "2026-03-09 10:00", "2026-03-10", "MEDIUM", False),
        ("t3", p1, "2026-02-23 08:00", "IN_PROGRESS", None, "2026-03-10", "HIGH", False),
        ("t4", p1, "2026-03-10 12:00", "TODO", None, "2026-03-15", "LOW", False),
        ("t5", p1, "2026-03-11 15:00", "TODO", None, None, "MEDIUM", False),
        ("t6", p1, "2026-03-02 11:00", "TODO", None, "2026-03-01", "HIGH", True),
        ("t7", p2, "2026-01-05 09:00", "DONE", "2026-01-15 09:00", None, "LOW", False),
        ("t8", p2, "2026-03-09 09:00", "DONE", "2026-03-12 21:00", None, "HIGH", False),
        ("t9", p2, "2026-03-01 18:00", "TODO", None, "2026-03-11", "MEDIUM", False),
        ("t10", p2, "2026-02-02 09:00", "DONE", None, None, "MEDIUM", False),
    ]
    ids = {"mia": mia.id, "noah": noah.id, "p1": p1.id, "p2": p2.id, "p3": p3.id}
    for title, project, created, status, completed, due, priority, deleted in rows:
        task = models.Task(
            title=title,
            project_id=project.id,
            status=status,
            priority=priority,
            created_at=_ts(created),
            updated_at=_ts(created),
            completed_at=_ts(completed) if completed else None,
            due_date=date.fromisoformat(due) if due else None,
            is_deleted=deleted,
        )
        db_session.add(task)
        db_session.flush()
        ids[title] = task.id
    db_session.commit()
    return ids


@pytest.fixture()
def as_member(anon_client: TestClient) -> Callable[[str], dict[str, str]]:
    return lambda email: login(anon_client, email, MEMBER_PASSWORD)


def test_admin_summary(client: TestClient, dataset: dict) -> None:
    body = client.get("/reports/admin/summary", params={"as_of": AS_OF}).json()
    assert body == {
        "as_of": AS_OF,
        "users": 3,
        "projects": 3,
        "tasks": 9,
        "open_tasks": 4,
        "in_progress_tasks": 1,
        "done_tasks": 5,
        "overdue_tasks": 2,
        "completion_rate": 0.5556,
        "median_cycle_time_days": 4.75,
        "completed_last_30_days": 3,
    }


def test_admin_trend_buckets_by_iso_week(client: TestClient, dataset: dict) -> None:
    body = client.get("/reports/admin/trend", params={"as_of": AS_OF, "weeks": 3}).json()
    assert body["points"] == [
        {"week_start": "2026-02-23", "created": 2, "completed": 0},  # t3, t9 (a Sunday)
        {"week_start": "2026-03-02", "created": 2, "completed": 1},  # t1, t2 / t1
        {"week_start": "2026-03-09", "created": 3, "completed": 2},  # t4, t5, t8 / t2, t8
    ]


def test_admin_workload(client: TestClient, dataset: dict) -> None:
    rows = client.get("/reports/admin/workload", params={"as_of": AS_OF}).json()
    summary = [
        (r["name"], r["projects"], r["open_tasks"], r["overdue_tasks"], r["done_last_30_days"]) for r in rows
    ]
    assert summary == [("Mia", 2, 3, 1, 2), ("Noah", 1, 1, 1, 1), ("Ada Admin", 0, 0, 0, 0)]


def test_admin_project_progress(client: TestClient, dataset: dict) -> None:
    rows = client.get("/reports/admin/projects", params={"as_of": AS_OF}).json()
    summary = [(r["title"], r["total"], r["todo"], r["in_progress"], r["done"], r["overdue"], r["progress"]) for r in rows]
    assert summary == [
        ("P1", 5, 2, 1, 2, 1, 0.4),
        ("P2", 4, 1, 0, 3, 1, 0.75),
        ("P3", 0, 0, 0, 0, 0, 0.0),
    ]


def test_admin_status_distribution(client: TestClient, dataset: dict) -> None:
    body = client.get("/reports/admin/status-distribution", params={"as_of": AS_OF}).json()
    assert body["by_status"] == [
        {"key": "TODO", "count": 3},
        {"key": "IN_PROGRESS", "count": 1},
        {"key": "DONE", "count": 5},
    ]
    assert body["by_priority"] == [
        {"key": "HIGH", "count": 3},
        {"key": "MEDIUM", "count": 4},
        {"key": "LOW", "count": 2},
    ]


def test_admin_overdue_list(client: TestClient, dataset: dict) -> None:
    body = client.get("/reports/admin/overdue", params={"as_of": AS_OF}).json()
    assert body["total"] == 2
    assert [(i["title"], i["days_overdue"], i["owner_name"]) for i in body["items"]] == [
        ("t3", 2, "Mia"),
        ("t9", 1, "Noah"),
    ]
    assert len(client.get("/reports/admin/overdue", params={"as_of": AS_OF, "limit": 1}).json()["items"]) == 1


def test_personal_reports_cover_only_own_projects(
    client: TestClient, dataset: dict, as_member: Callable[[str], dict[str, str]]
) -> None:
    mia = as_member("mia@example.com")
    params = {"as_of": AS_OF}
    assert client.get("/reports/me/summary", params=params, headers=mia).json() == {
        "as_of": AS_OF,
        "projects": 2,
        "tasks": 5,
        "open_tasks": 3,
        "in_progress_tasks": 1,
        "done_tasks": 2,
        "overdue_tasks": 1,
        "due_next_7_days": 1,
        "completion_rate": 0.4,
        "median_cycle_time_days": 4.0,
        "completed_last_30_days": 2,
    }
    breakdown = client.get("/reports/me/breakdown", params=params, headers=mia).json()
    assert [b["count"] for b in breakdown["by_status"]] == [2, 1, 2]
    assert [b["count"] for b in breakdown["by_priority"]] == [2, 2, 1]

    trend = client.get("/reports/me/trend", params={**params, "weeks": 3}, headers=mia).json()
    assert [(p["created"], p["completed"]) for p in trend["points"]] == [(1, 0), (2, 1), (2, 1)]

    upcoming = client.get("/reports/me/upcoming", params=params, headers=mia).json()
    assert [(i["title"], i["days_until_due"]) for i in upcoming["items"]] == [("t4", 3)]
    overdue = client.get("/reports/me/overdue", params=params, headers=mia).json()
    assert [i["title"] for i in overdue["items"]] == ["t3"]

    noah = as_member("noah@example.com")
    noah_summary = client.get("/reports/me/summary", params=params, headers=noah).json()
    assert (noah_summary["tasks"], noah_summary["done_tasks"], noah_summary["median_cycle_time_days"]) == (4, 3, 6.75)


def test_admin_reports_require_admin_role(
    anon_client: TestClient, dataset: dict, as_member: Callable[[str], dict[str, str]]
) -> None:
    mia = as_member("mia@example.com")
    for path in ("summary", "trend", "workload", "projects", "status-distribution", "overdue"):
        assert anon_client.get(f"/reports/admin/{path}").status_code == 401
        assert anon_client.get(f"/reports/admin/{path}", headers=mia).status_code == 403
    assert anon_client.get("/reports/me/summary").status_code == 401


def test_reports_default_to_today_and_validate_parameters(client: TestClient) -> None:
    body = client.get("/reports/admin/summary").json()
    assert body["as_of"] == datetime.now(timezone.utc).date().isoformat()
    assert body["tasks"] == 0 and body["completion_rate"] == 0.0 and body["median_cycle_time_days"] is None
    assert len(client.get("/reports/me/trend").json()["points"]) == 12
    assert client.get("/reports/admin/trend", params={"weeks": 0}).status_code == 422
    assert client.get("/reports/admin/summary", params={"as_of": "yesterday"}).status_code == 422
