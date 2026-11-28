"""Every task change writes a task_events row, and completed_at follows the status."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models


def _events(client: TestClient, task_id: int) -> list[tuple]:
    return [
        (e["event_type"], e["old_value"], e["new_value"]) for e in client.get(f"/tasks/{task_id}/events").json()
    ]


def test_create_writes_a_created_event(client: TestClient, task: dict, admin_user) -> None:
    events = client.get(f"/tasks/{task['id']}/events").json()
    assert len(events) == 1
    assert events[0]["event_type"] == "created"
    assert events[0]["new_value"] == "TODO"
    assert events[0]["actor_id"] == admin_user.id
    assert task["updated_at"] is not None
    assert task["completed_at"] is None


def test_status_and_priority_changes_are_recorded(client: TestClient, task: dict) -> None:
    task_id = task["id"]
    client.patch(f"/tasks/{task_id}/status", json={"status": "IN_PROGRESS"})
    done = client.patch(f"/tasks/{task_id}/status", json={"status": "DONE"}).json()
    assert done["completed_at"] is not None
    client.patch(f"/tasks/{task_id}/priority", json={"priority": "HIGH"})
    client.patch(f"/tasks/{task_id}/priority", json={"priority": "HIGH"})  # no change, no event
    reopened = client.patch(f"/tasks/{task_id}/status", json={"status": "TODO"}).json()
    assert reopened["completed_at"] is None

    assert _events(client, task_id) == [
        ("created", None, "TODO"),
        ("status_changed", "TODO", "IN_PROGRESS"),
        ("status_changed", "IN_PROGRESS", "DONE"),
        ("priority_changed", "MEDIUM", "HIGH"),
        ("status_changed", "DONE", "TODO"),
    ]


def test_put_records_each_tracked_field(client: TestClient, user: dict, task: dict) -> None:
    other = client.post("/projects", json={"title": "Other", "user_id": user["id"]}).json()
    body = client.put(
        f"/tasks/{task['id']}",
        json={"title": "Renamed", "description": "More", "due_date": "2026-12-31",
              "project_id": other["id"], "status": "DONE"},
    ).json()
    assert body["completed_at"] is not None
    assert body["updated_at"] >= task["updated_at"]
    assert sorted(_events(client, task["id"])[1:]) == sorted([
        ("details_updated", None, "title,description"),
        ("due_date_changed", None, "2026-12-31"),
        ("project_changed", str(task["project_id"]), str(other["id"])),
        ("status_changed", "TODO", "DONE"),
    ])


def test_task_created_as_done_is_completed_immediately(client: TestClient, project: dict) -> None:
    body = client.post("/tasks", json={"title": "Already done", "status": "DONE", "project_id": project["id"]}).json()
    assert body["completed_at"] is not None


def test_soft_delete_records_an_event(client: TestClient, task: dict, db_session: Session) -> None:
    client.delete(f"/tasks/{task['id']}")
    types = db_session.scalars(
        select(models.TaskEvent.event_type).where(models.TaskEvent.task_id == task["id"]).order_by(models.TaskEvent.id)
    ).all()
    assert types == ["created", "deleted"]


def test_member_actions_are_attributed_to_the_member(make_member) -> None:
    member, member_client = make_member()
    project = member_client.post("/projects", json={"title": "Mine"}).json()
    task = member_client.post("/tasks", json={"title": "Mine", "project_id": project["id"]}).json()
    member_client.patch(f"/tasks/{task['id']}/status", json={"status": "DONE"})
    actors = {e["actor_id"] for e in member_client.get(f"/tasks/{task['id']}/events").json()}
    assert actors == {member["id"]}


def test_hard_deletes_remove_history(client: TestClient, user: dict, project: dict, task: dict, db_session: Session) -> None:
    client.patch(f"/tasks/{task['id']}/status", json={"status": "DONE"})
    assert client.delete(f"/projects/{project['id']}").status_code == 204
    assert db_session.scalars(select(models.TaskEvent)).all() == []


def test_deleting_a_user_keeps_history_they_wrote_on_others_tasks(
    client: TestClient, make_member, admin_user, db_session: Session
) -> None:
    admin_project = client.post("/projects", json={"title": "Admin's"}).json()
    admin_task = client.post("/tasks", json={"title": "Admin's", "project_id": admin_project["id"]}).json()
    # Promote a member so they can edit the admin's task, then delete them.
    member, member_client = make_member()
    client.put(f"/users/{member['id']}", json={"role": "admin"})
    member_client.patch(f"/tasks/{admin_task['id']}/status", json={"status": "IN_PROGRESS"})
    assert client.delete(f"/users/{member['id']}").status_code == 204
    events = client.get(f"/tasks/{admin_task['id']}/events").json()
    assert [(e["event_type"], e["actor_id"]) for e in events] == [("created", admin_user.id), ("status_changed", None)]
