from fastapi.testclient import TestClient

from tests.conftest import MEMBER_PASSWORD as PASSWORD


def test_create_project_for_existing_user(client: TestClient, user: dict) -> None:
    response = client.post("/projects", json={"title": "Data model", "user_id": user["id"]})
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Data model"
    assert body["description"] is None
    assert body["user_id"] == user["id"]


def test_create_project_for_missing_user_returns_404(client: TestClient) -> None:
    response = client.post("/projects", json={"title": "Orphan", "user_id": 999})
    assert response.status_code == 404
    assert response.json()["detail"] == "User not found."


def test_create_project_validates_input(client: TestClient, user: dict) -> None:
    assert client.post("/projects", json={"title": "", "user_id": user["id"]}).status_code == 422
    assert client.post("/projects", json={"title": "Zero", "user_id": 0}).status_code == 422
    too_long = "x" * 2001
    assert (
        client.post(
            "/projects", json={"title": "Long", "description": too_long, "user_id": user["id"]}
        ).status_code
        == 422
    )


def test_list_projects_filters_by_user(client: TestClient, user: dict) -> None:
    other = client.post("/users", json={"name": "Other", "email": "other@example.com", "password": PASSWORD}).json()
    client.post("/projects", json={"title": "Mine 1", "user_id": user["id"]})
    client.post("/projects", json={"title": "Mine 2", "user_id": user["id"]})
    client.post("/projects", json={"title": "Theirs", "user_id": other["id"]})

    everything = client.get("/projects").json()
    assert everything["total"] == 3

    mine = client.get("/projects", params={"user_id": user["id"]}).json()
    assert mine["total"] == 2
    assert {p["title"] for p in mine["items"]} == {"Mine 1", "Mine 2"}


def test_get_project_and_missing_project(client: TestClient, project: dict) -> None:
    assert client.get(f"/projects/{project['id']}").json() == project
    assert client.get("/projects/999").status_code == 404


def test_update_project_fields(client: TestClient, project: dict) -> None:
    response = client.put(
        f"/projects/{project['id']}", json={"title": "Renamed", "description": "New scope"}
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Renamed"
    assert response.json()["description"] == "New scope"


def test_reassign_project_to_another_user(client: TestClient, project: dict) -> None:
    other = client.post("/users", json={"name": "Other", "email": "other@example.com", "password": PASSWORD}).json()
    response = client.put(f"/projects/{project['id']}", json={"user_id": other["id"]})
    assert response.status_code == 200
    assert response.json()["user_id"] == other["id"]


def test_reassign_project_to_missing_user_returns_404(client: TestClient, project: dict) -> None:
    response = client.put(f"/projects/{project['id']}", json={"user_id": 999})
    assert response.status_code == 404
    assert response.json()["detail"] == "User not found."


def test_delete_project_removes_its_tasks(client: TestClient, project: dict, task: dict) -> None:
    assert client.delete(f"/projects/{project['id']}").status_code == 204
    assert client.get(f"/projects/{project['id']}").status_code == 404
    assert client.get(f"/tasks/{task['id']}").status_code == 404


def test_delete_missing_project_returns_404(client: TestClient) -> None:
    assert client.delete("/projects/999").status_code == 404
