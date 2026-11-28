from fastapi.testclient import TestClient


def test_root_returns_welcome_message(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to Task Manager API"}


def test_openapi_lists_all_resource_routes(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths) == {
        "/",
        "/users",
        "/users/{user_id}",
        "/projects",
        "/projects/{project_id}",
        "/tasks",
        "/tasks/{task_id}",
        "/tasks/{task_id}/status",
        "/tasks/{task_id}/priority",
        "/tasks/{task_id}/events",
        "/auth/login",
        "/auth/me",
        "/auth/register",
        "/reports/admin/summary",
        "/reports/admin/trend",
        "/reports/admin/workload",
        "/reports/admin/projects",
        "/reports/admin/status-distribution",
        "/reports/admin/overdue",
        "/reports/me/summary",
        "/reports/me/breakdown",
        "/reports/me/trend",
        "/reports/me/upcoming",
        "/reports/me/overdue",
    }
    operations = sum(len(methods) for path, methods in paths.items() if path != "/")
    assert operations == 32


def test_cors_allows_the_vite_dev_origin(client: TestClient) -> None:
    response = client.options(
        "/users",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_rejects_unknown_origin(client: TestClient) -> None:
    response = client.options(
        "/users",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in response.headers
