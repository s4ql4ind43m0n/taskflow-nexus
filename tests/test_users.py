from fastapi.testclient import TestClient

from tests.conftest import MEMBER_PASSWORD as PASSWORD


def test_create_user_returns_201_and_body(client: TestClient) -> None:
    response = client.post("/users", json={"name": "Grace Hopper", "email": "grace@example.com", "password": PASSWORD})
    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["name"] == "Grace Hopper"
    assert body["email"] == "grace@example.com"
    assert body["created_at"] is not None
    assert body["role"] == "member"
    assert "password" not in body and "password_hash" not in body


def test_duplicate_email_is_rejected_with_409(client: TestClient, user: dict) -> None:
    response = client.post("/users", json={"name": "Someone Else", "email": user["email"], "password": PASSWORD})
    assert response.status_code == 409
    assert response.json()["detail"] == "A user with this email already exists."


def test_create_user_validates_field_lengths(client: TestClient) -> None:
    assert client.post("/users", json={"name": "", "email": "a@b.co", "password": PASSWORD}).status_code == 422
    assert client.post("/users", json={"name": "Ok", "email": "ab", "password": PASSWORD}).status_code == 422
    assert client.post("/users", json={"name": "Missing email"}).status_code == 422
    assert client.post("/users", json={"name": "No at", "email": "not-an-email", "password": PASSWORD}).status_code == 422
    short = {"name": "Short", "email": "short@example.com", "password": "short"}
    assert client.post("/users", json=short).status_code == 422
    assert client.post("/users", json={"name": "No password", "email": "np@example.com"}).status_code == 422


def test_email_is_stored_in_lower_case_and_unique_case_insensitively(client: TestClient) -> None:
    body = client.post("/users", json={"name": "Case", "email": "Case.User@Example.COM", "password": PASSWORD}).json()
    assert body["email"] == "case.user@example.com"
    again = {"name": "Case 2", "email": "CASE.USER@example.com", "password": PASSWORD}
    assert client.post("/users", json=again).status_code == 409


def test_list_users_paginates_and_reports_total(client: TestClient) -> None:
    for i in range(5):
        client.post(
            "/users", json={"name": f"User {i}", "email": f"user{i}@example.com", "password": PASSWORD}
        )

    # The signed-in admin is user 1, so skip=2 starts at the second created user.
    page = client.get("/users", params={"skip": 2, "limit": 2}).json()
    assert page["total"] == 6
    assert page["skip"] == 2
    assert page["limit"] == 2
    assert [u["email"] for u in page["items"]] == ["user1@example.com", "user2@example.com"]


def test_list_users_rejects_out_of_range_pagination(client: TestClient) -> None:
    assert client.get("/users", params={"limit": 0}).status_code == 422
    assert client.get("/users", params={"limit": 101}).status_code == 422
    assert client.get("/users", params={"skip": -1}).status_code == 422


def test_get_user_by_id(client: TestClient, user: dict) -> None:
    response = client.get(f"/users/{user['id']}")
    assert response.status_code == 200
    assert response.json() == user


def test_get_missing_user_returns_404(client: TestClient) -> None:
    response = client.get("/users/999")
    assert response.status_code == 404
    assert response.json()["detail"] == "User not found."


def test_update_user_changes_only_sent_fields(client: TestClient, user: dict) -> None:
    response = client.put(f"/users/{user['id']}", json={"name": "Ada King"})
    assert response.status_code == 200
    assert response.json()["name"] == "Ada King"
    assert response.json()["email"] == user["email"]


def test_update_user_to_taken_email_returns_409(client: TestClient, user: dict) -> None:
    other = client.post("/users", json={"name": "Other", "email": "other@example.com", "password": PASSWORD}).json()
    response = client.put(f"/users/{other['id']}", json={"email": user["email"]})
    assert response.status_code == 409


def test_update_user_keeping_own_email_is_allowed(client: TestClient, user: dict) -> None:
    response = client.put(f"/users/{user['id']}", json={"email": user["email"], "name": "Ada"})
    assert response.status_code == 200


def test_update_missing_user_returns_404(client: TestClient) -> None:
    assert client.put("/users/999", json={"name": "Nobody"}).status_code == 404


def test_delete_user_removes_their_projects_and_tasks(
    client: TestClient, user: dict, project: dict, task: dict
) -> None:
    response = client.delete(f"/users/{user['id']}")
    assert response.status_code == 204
    assert response.content == b""

    assert client.get(f"/users/{user['id']}").status_code == 404
    assert client.get(f"/projects/{project['id']}").status_code == 404
    assert client.get(f"/tasks/{task['id']}").status_code == 404
    assert client.get("/tasks").json()["total"] == 0


def test_delete_missing_user_returns_404(client: TestClient) -> None:
    assert client.delete("/users/999").status_code == 404
