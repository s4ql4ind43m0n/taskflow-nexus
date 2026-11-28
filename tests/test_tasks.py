import pytest
from fastapi.testclient import TestClient


def test_create_task_applies_defaults(client: TestClient, project: dict) -> None:
    response = client.post("/tasks", json={"title": "Draft ERD", "project_id": project["id"]})
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "TODO"
    assert body["priority"] == "MEDIUM"
    assert body["is_deleted"] is False
    assert body["due_date"] is None


def test_create_task_with_explicit_fields(client: TestClient, project: dict) -> None:
    payload = {
        "title": "Ship v1",
        "description": "Release checklist",
        "status": "IN_PROGRESS",
        "priority": "HIGH",
        "due_date": "2026-12-31",
        "project_id": project["id"],
    }
    body = client.post("/tasks", json=payload).json()
    for key, value in payload.items():
        assert body[key] == value


def test_create_task_for_missing_project_returns_404(client: TestClient) -> None:
    response = client.post("/tasks", json={"title": "Orphan", "project_id": 999})
    assert response.status_code == 404
    assert response.json()["detail"] == "Project not found."


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "", "project_id": 1},
        {"title": "Bad status", "project_id": 1, "status": "BLOCKED"},
        {"title": "Bad priority", "project_id": 1, "priority": "URGENT"},
        {"title": "No project"},
    ],
)
def test_create_task_validation_errors(client: TestClient, project: dict, payload: dict) -> None:
    assert client.post("/tasks", json=payload).status_code == 422


def _make_tasks(client: TestClient, project_id: int) -> None:
    specs = [
        ("a", "TODO", "LOW"),
        ("b", "TODO", "HIGH"),
        ("c", "IN_PROGRESS", "HIGH"),
        ("d", "DONE", "MEDIUM"),
    ]
    for title, status, priority in specs:
        client.post(
            "/tasks",
            json={"title": title, "status": status, "priority": priority, "project_id": project_id},
        )


def test_list_tasks_filters_by_status_priority_and_project(
    client: TestClient, user: dict, project: dict
) -> None:
    _make_tasks(client, project["id"])
    other_project = client.post("/projects", json={"title": "Other", "user_id": user["id"]}).json()
    client.post("/tasks", json={"title": "e", "priority": "HIGH", "project_id": other_project["id"]})

    def titles(**params: object) -> list[str]:
        return [t["title"] for t in client.get("/tasks", params=params).json()["items"]]

    assert titles() == ["a", "b", "c", "d", "e"]
    assert titles(status="TODO") == ["a", "b", "e"]
    assert titles(priority="HIGH") == ["b", "c", "e"]
    assert titles(status="TODO", priority="HIGH") == ["b", "e"]
    assert titles(project_id=project["id"], priority="HIGH") == ["b", "c"]
    assert client.get("/tasks", params={"status": "TODO"}).json()["total"] == 3


def test_list_tasks_rejects_unknown_filter_values(client: TestClient) -> None:
    assert client.get("/tasks", params={"status": "BLOCKED"}).status_code == 422
    assert client.get("/tasks", params={"project_id": 0}).status_code == 422


def test_update_task_partial(client: TestClient, task: dict) -> None:
    response = client.put(f"/tasks/{task['id']}", json={"description": "Add indexes"})
    assert response.status_code == 200
    body = response.json()
    assert body["description"] == "Add indexes"
    assert body["title"] == task["title"]
    assert body["status"] == task["status"]


def test_update_task_moves_it_to_another_project(
    client: TestClient, user: dict, task: dict
) -> None:
    other = client.post("/projects", json={"title": "Other", "user_id": user["id"]}).json()
    response = client.put(f"/tasks/{task['id']}", json={"project_id": other["id"]})
    assert response.status_code == 200
    assert response.json()["project_id"] == other["id"]


def test_update_task_to_missing_project_returns_404(client: TestClient, task: dict) -> None:
    assert client.put(f"/tasks/{task['id']}", json={"project_id": 999}).status_code == 404


def test_patch_task_status(client: TestClient, task: dict) -> None:
    response = client.patch(f"/tasks/{task['id']}/status", json={"status": "DONE"})
    assert response.status_code == 200
    assert response.json()["status"] == "DONE"
    assert response.json()["priority"] == task["priority"]


def test_patch_task_priority(client: TestClient, task: dict) -> None:
    response = client.patch(f"/tasks/{task['id']}/priority", json={"priority": "HIGH"})
    assert response.status_code == 200
    assert response.json()["priority"] == "HIGH"
    assert response.json()["status"] == task["status"]


def test_patch_rejects_invalid_enum(client: TestClient, task: dict) -> None:
    assert client.patch(f"/tasks/{task['id']}/status", json={"status": "LATER"}).status_code == 422
    assert client.patch(f"/tasks/{task['id']}/priority", json={}).status_code == 422


def test_soft_delete_hides_task_everywhere(client: TestClient, task: dict, db_session) -> None:
    assert client.delete(f"/tasks/{task['id']}").status_code == 204

    assert client.get(f"/tasks/{task['id']}").status_code == 404
    assert client.get("/tasks").json() == {"items": [], "total": 0, "skip": 0, "limit": 20}
    assert client.put(f"/tasks/{task['id']}", json={"title": "x"}).status_code == 404
    assert client.patch(f"/tasks/{task['id']}/status", json={"status": "DONE"}).status_code == 404
    assert client.delete(f"/tasks/{task['id']}").status_code == 404

    # The row is kept and only flagged, which is what "soft delete" means here.
    from app import models

    row = db_session.get(models.Task, task["id"])
    assert row is not None
    assert row.is_deleted is True


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/tasks/999", None),
        ("put", "/tasks/999", {"title": "x"}),
        ("patch", "/tasks/999/status", {"status": "DONE"}),
        ("patch", "/tasks/999/priority", {"priority": "LOW"}),
        ("delete", "/tasks/999", None),
    ],
)
def test_missing_task_returns_404(client: TestClient, method: str, path: str, body) -> None:
    response = client.request(method, path, json=body)
    assert response.status_code == 404
    assert response.json()["detail"] == "Task not found."
