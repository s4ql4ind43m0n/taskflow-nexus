"""Who may do what: admin vs the owning member vs another member."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def world(client: TestClient, make_member) -> dict:
    """Mia and Noah each own a project with one task."""
    mia, mia_client = make_member("Mia", "mia@example.com")
    noah, noah_client = make_member("Noah", "noah@example.com")
    mia_project = mia_client.post("/projects", json={"title": "Mia's project"}).json()
    noah_project = noah_client.post("/projects", json={"title": "Noah's project"}).json()
    mia_task = mia_client.post("/tasks", json={"title": "Mia's task", "project_id": mia_project["id"]}).json()
    noah_task = noah_client.post("/tasks", json={"title": "Noah's task", "project_id": noah_project["id"]}).json()
    return {
        "mia": mia, "noah": noah, "mia_client": mia_client, "noah_client": noah_client,
        "mia_project": mia_project, "noah_project": noah_project, "mia_task": mia_task, "noah_task": noah_task,
    }


def test_member_project_defaults_to_self(world: dict) -> None:
    assert world["mia_project"]["user_id"] == world["mia"]["id"]
    assert world["mia_task"]["project_id"] == world["mia_project"]["id"]


def test_member_lists_only_own_projects_and_tasks(world: dict, client: TestClient) -> None:
    mia_client = world["mia_client"]
    projects = mia_client.get("/projects").json()
    assert projects["total"] == 1
    assert [p["id"] for p in projects["items"]] == [world["mia_project"]["id"]]
    # Filtering by someone else's id gives nothing rather than their data.
    assert mia_client.get("/projects", params={"user_id": world["noah"]["id"]}).json()["total"] == 0
    tasks = mia_client.get("/tasks").json()
    assert [t["id"] for t in tasks["items"]] == [world["mia_task"]["id"]]
    assert mia_client.get("/tasks", params={"project_id": world["noah_project"]["id"]}).json()["total"] == 0
    # The admin sees both.
    assert client.get("/projects").json()["total"] == 2
    assert client.get("/tasks").json()["total"] == 2


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/projects/{noah_project}", None),
        ("put", "/projects/{noah_project}", {"title": "Mine now"}),
        ("delete", "/projects/{noah_project}", None),
        ("get", "/tasks/{noah_task}", None),
        ("get", "/tasks/{noah_task}/events", None),
        ("put", "/tasks/{noah_task}", {"title": "Mine now"}),
        ("patch", "/tasks/{noah_task}/status", {"status": "DONE"}),
        ("patch", "/tasks/{noah_task}/priority", {"priority": "LOW"}),
        ("delete", "/tasks/{noah_task}", None),
        ("post", "/tasks", {"title": "Sneaky", "project_id": "{noah_project}"}),
    ],
)
def test_other_members_records_look_missing(world: dict, method: str, path: str, body: dict | None) -> None:
    ids = {"noah_project": world["noah_project"]["id"], "noah_task": world["noah_task"]["id"]}
    if body and body.get("project_id") == "{noah_project}":
        body = {**body, "project_id": ids["noah_project"]}
    response = world["mia_client"].request(method, path.format(**ids), json=body)
    assert response.status_code == 404
    # Nothing changed for Noah.
    noah_client = world["noah_client"]
    assert noah_client.get(f"/projects/{ids['noah_project']}").json()["title"] == "Noah's project"
    task = noah_client.get(f"/tasks/{ids['noah_task']}").json()
    assert (task["title"], task["status"], task["priority"]) == ("Noah's task", "TODO", "MEDIUM")


def test_member_cannot_move_a_task_into_another_members_project(world: dict) -> None:
    response = world["mia_client"].put(
        f"/tasks/{world['mia_task']['id']}", json={"project_id": world["noah_project"]["id"]}
    )
    assert response.status_code == 404


def test_member_cannot_hand_projects_to_someone_else(world: dict) -> None:
    mia_client, noah_id = world["mia_client"], world["noah"]["id"]
    response = mia_client.post("/projects", json={"title": "Gift", "user_id": noah_id})
    assert response.status_code == 403
    assert response.json()["detail"] == "Members can only own their own projects."
    response = mia_client.put(f"/projects/{world['mia_project']['id']}", json={"user_id": noah_id})
    assert response.status_code == 403
    # Naming yourself is fine.
    assert mia_client.post("/projects", json={"title": "Mine", "user_id": world["mia"]["id"]}).status_code == 201


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/users", None),
        ("post", "/users", {"name": "X", "email": "x@example.com", "password": "long-enough-pw"}),
        ("get", "/users/1", None),
        ("put", "/users/1", {"name": "X"}),
        ("delete", "/users/1", None),
    ],
)
def test_only_admins_manage_users(world: dict, method: str, path: str, body: dict | None) -> None:
    response = world["mia_client"].request(method, path, json=body)
    assert response.status_code == 403
    assert response.json()["detail"] == "Admin role required."


def test_member_can_change_own_task(world: dict) -> None:
    mia_client, task_id = world["mia_client"], world["mia_task"]["id"]
    assert mia_client.patch(f"/tasks/{task_id}/status", json={"status": "DONE"}).json()["status"] == "DONE"
    assert mia_client.delete(f"/tasks/{task_id}").status_code == 204


def test_admin_can_change_any_record(world: dict, client: TestClient) -> None:
    task_id = world["noah_task"]["id"]
    assert client.patch(f"/tasks/{task_id}/priority", json={"priority": "HIGH"}).status_code == 200
    moved = client.put(f"/projects/{world['noah_project']['id']}", json={"user_id": world["mia"]["id"]})
    assert moved.status_code == 200
    # Ownership moved, so access moves with it.
    assert world["mia_client"].get(f"/tasks/{task_id}").status_code == 200
    assert world["noah_client"].get(f"/tasks/{task_id}").status_code == 404


def test_admin_cannot_delete_or_demote_themselves(client: TestClient, admin_user) -> None:
    assert client.delete(f"/users/{admin_user.id}").status_code == 409
    assert client.put(f"/users/{admin_user.id}", json={"role": "member"}).status_code == 409
    assert client.put(f"/users/{admin_user.id}", json={"name": "Still Admin"}).status_code == 200


def test_admin_can_promote_a_member(client: TestClient, world: dict) -> None:
    response = client.put(f"/users/{world['mia']['id']}", json={"role": "admin"})
    assert response.json()["role"] == "admin"
    # Roles are read from the database on every request, so the existing token now has admin rights.
    assert world["mia_client"].get("/users").status_code == 200
