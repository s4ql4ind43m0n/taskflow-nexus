"""scripts/generate_demo_data.py: deterministic, consistent, loads on both databases."""

from collections import Counter
from datetime import date

from sqlalchemy.orm import Session

from scripts.generate_demo_data import (
    DEMO_ADMIN_EMAIL,
    DEMO_ADMIN_PASSWORD,
    DEMO_MEMBER_EMAIL,
    DEMO_MEMBER_PASSWORD,
    build_dataset,
    load_dataset,
    summarise,
)
from tests.conftest import login

ANCHOR = date(2026, 11, 27)
# A smaller dataset keeps the test fast; the default size is checked below without a database.
SMALL = {"seed": 7, "anchor": ANCHOR, "members": 6, "projects": 8, "tasks": 300}


def test_same_seed_gives_identical_data_and_another_seed_does_not() -> None:
    assert build_dataset(**SMALL) == build_dataset(**SMALL)
    assert build_dataset(**{**SMALL, "seed": 8}) != build_dataset(**SMALL)


def test_default_dataset_shape() -> None:
    data = build_dataset()
    assert len(data.users) == 25
    assert Counter(u["role"] for u in data.users) == {"member": 24, "admin": 1}
    assert len(data.projects) == 40
    assert len(data.tasks) == 2400
    assert all(u["email"].endswith("@example.com") for u in data.users)
    assert {u["email"] for u in data.users} >= {DEMO_ADMIN_EMAIL, DEMO_MEMBER_EMAIL}
    created = [t["created_at"].date() for t in data.tasks]
    assert min(created) >= date(2026, 5, 29) and max(created) <= ANCHOR


def test_task_columns_agree_with_the_event_history() -> None:
    data = build_dataset(**SMALL)
    events_by_task: dict[int, list[dict]] = {}
    for event in data.events:
        events_by_task.setdefault(event["task_id"], []).append(event)
    for task in data.tasks:
        events = events_by_task[task["id"]]
        assert events[0]["event_type"] == "created"
        assert [e["occurred_at"] for e in events] == sorted(e["occurred_at"] for e in events)
        status_changes = [e for e in events if e["event_type"] == "status_changed"]
        assert task["status"] == (status_changes[-1]["new_value"] if status_changes else "TODO")
        assert (task["completed_at"] is not None) == (task["status"] == "DONE")
        if task["completed_at"]:
            assert task["completed_at"] == status_changes[-1]["occurred_at"] > task["created_at"]
        assert task["is_deleted"] == (events[-1]["event_type"] == "deleted")
        assert task["updated_at"] == events[-1]["occurred_at"]


def test_generator_loads_and_the_demo_logins_work(db_session: Session, anon_client) -> None:
    load_dataset(db_session, build_dataset(**SMALL))
    summary = summarise(db_session, ANCHOR)
    assert (summary["users"], summary["projects"], summary["tasks"]) == (7, 8, 300)
    assert sum(summary["by_status"].values()) + summary["deleted_tasks"] == 300
    # Same fingerprint on SQLite and PostgreSQL (CI runs this file on both).
    assert summary["fingerprint"] == EXPECTED_SMALL_FINGERPRINT

    admin = login(anon_client, DEMO_ADMIN_EMAIL, DEMO_ADMIN_PASSWORD)
    report = anon_client.get("/reports/admin/summary", params={"as_of": ANCHOR.isoformat()}, headers=admin).json()
    assert report["tasks"] == 300 - summary["deleted_tasks"]
    assert report["done_tasks"] == summary["by_status"]["DONE"]
    assert report["overdue_tasks"] == summary["overdue_at_anchor"]

    member = login(anon_client, DEMO_MEMBER_EMAIL, DEMO_MEMBER_PASSWORD)
    assert anon_client.get("/auth/me", headers=member).json()["role"] == "member"
    # Ids continue after the loaded rows (PostgreSQL sequences were moved on).
    created = anon_client.post("/projects", json={"title": "After the load"}, headers=member)
    assert created.status_code == 201 and created.json()["id"] == 9


EXPECTED_SMALL_FINGERPRINT = "b92a43739d4b7850ab0c2dcc73ec06c2417cb118fd6cf589227d4f274cb32f40"
