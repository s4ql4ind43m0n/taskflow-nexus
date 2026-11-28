from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import models
from app.security import JWT_ALGORITHM, create_access_token
from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD, MEMBER_PASSWORD, login


def test_login_returns_a_bearer_token(anon_client: TestClient, admin_user: models.User) -> None:
    response = anon_client.post("/auth/login", data={"username": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 3600
    claims = jwt.decode(body["access_token"], options={"verify_signature": False})
    assert claims["sub"] == str(admin_user.id)
    assert claims["role"] == "admin"


def test_login_email_is_case_insensitive(anon_client: TestClient, admin_user: models.User) -> None:
    response = anon_client.post("/auth/login", data={"username": ADMIN_EMAIL.upper(), "password": ADMIN_PASSWORD})
    assert response.status_code == 200


@pytest.mark.parametrize(
    ("username", "password"),
    [(ADMIN_EMAIL, "wrong-password"), ("nobody@example.com", ADMIN_PASSWORD), (ADMIN_EMAIL, "")],
)
def test_login_rejects_bad_credentials(
    anon_client: TestClient, admin_user: models.User, username: str, password: str
) -> None:
    response = anon_client.post("/auth/login", data={"username": username, "password": password})
    assert response.status_code in (401, 422)
    if response.status_code == 401:
        assert response.json()["detail"] == "Incorrect email or password."
        assert response.headers["www-authenticate"] == "Bearer"


def test_user_without_password_cannot_log_in(anon_client: TestClient, db_session: Session) -> None:
    db_session.add(models.User(name="Legacy", email="legacy@example.com"))
    db_session.commit()
    response = anon_client.post("/auth/login", data={"username": "legacy@example.com", "password": "anything-at-all"})
    assert response.status_code == 401


def test_me_returns_the_signed_in_user(client: TestClient, admin_user: models.User) -> None:
    body = client.get("/auth/me").json()
    assert body["id"] == admin_user.id
    assert body["email"] == ADMIN_EMAIL
    assert body["role"] == "admin"
    assert "password_hash" not in body


@pytest.mark.parametrize(
    ("method", "path"),
    [("get", "/auth/me"), ("get", "/users"), ("get", "/projects"), ("post", "/projects"),
     ("get", "/tasks"), ("get", "/tasks/1"), ("patch", "/tasks/1/status"), ("delete", "/tasks/1"),
     ("get", "/reports/me/summary")],
)
def test_endpoints_require_a_token(anon_client: TestClient, method: str, path: str) -> None:
    response = anon_client.request(method, path, json={})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_root_and_docs_stay_public(anon_client: TestClient) -> None:
    assert anon_client.get("/").status_code == 200
    assert anon_client.get("/openapi.json").status_code == 200


def test_expired_token_is_rejected(anon_client: TestClient, admin_user: models.User) -> None:
    token = create_access_token(
        admin_user.id, "admin", expires_delta=timedelta(minutes=5), now=datetime.now(timezone.utc) - timedelta(hours=1)
    )
    response = anon_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


@pytest.mark.parametrize(
    "token",
    [
        "not-a-jwt",
        jwt.encode({"sub": "1", "exp": 4102444800}, "some-other-secret-that-is-long-enough-123", algorithm=JWT_ALGORITHM),
        jwt.encode({"sub": "1", "exp": 4102444800}, "", algorithm="none"),
        "",
    ],
)
def test_invalid_tokens_are_rejected(anon_client: TestClient, admin_user: models.User, token: str) -> None:
    assert anon_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_token_without_subject_or_for_deleted_user_is_rejected(anon_client: TestClient, admin_user: models.User) -> None:
    import app.security as security

    no_sub = jwt.encode({"exp": 4102444800}, security.JWT_SECRET, algorithm=JWT_ALGORITHM)
    assert anon_client.get("/auth/me", headers={"Authorization": f"Bearer {no_sub}"}).status_code == 401
    ghost = create_access_token(999, "admin")
    assert anon_client.get("/auth/me", headers={"Authorization": f"Bearer {ghost}"}).status_code == 401


def test_register_creates_a_member_who_can_log_in(anon_client: TestClient) -> None:
    payload = {"name": "New Person", "email": "new@example.com", "password": MEMBER_PASSWORD, "role": "admin"}
    response = anon_client.post("/auth/register", json=payload)
    assert response.status_code == 201
    assert response.json()["role"] == "member"  # the role field is ignored
    headers = login(anon_client, "new@example.com", MEMBER_PASSWORD)
    assert anon_client.get("/auth/me", headers=headers).json()["email"] == "new@example.com"
    assert anon_client.post("/auth/register", json=payload).status_code == 409


def test_register_validates_input(anon_client: TestClient) -> None:
    assert anon_client.post("/auth/register", json={"name": "X", "email": "bad", "password": MEMBER_PASSWORD}).status_code == 422
    assert anon_client.post("/auth/register", json={"name": "X", "email": "x@example.com", "password": "short"}).status_code == 422


def test_admin_can_reset_a_password(client: TestClient, anon_client: TestClient, make_member) -> None:
    member, _ = make_member()
    assert client.put(f"/users/{member['id']}", json={"password": "a-brand-new-password"}).status_code == 200
    response = anon_client.post("/auth/login", data={"username": member["email"], "password": MEMBER_PASSWORD})
    assert response.status_code == 401
    login(anon_client, member["email"], "a-brand-new-password")
