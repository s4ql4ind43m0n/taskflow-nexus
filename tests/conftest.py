"""Shared fixtures: each test gets a fresh in-memory SQLite database.

`app.main` calls `create_all` on the module-level engine at import time, so
DATABASE_URL is pointed at an in-memory database before the import. That keeps
the test run from creating a taskflow.db file in the working directory.
The `get_db` dependency is then overridden with a session bound to a
per-test engine, so tests never share rows.
"""

import os

os.environ["DATABASE_URL"] = "sqlite://"

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def db_session() -> Iterator[Session]:
    # StaticPool keeps a single connection, so every session in the test sees
    # the same in-memory database.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def user(client: TestClient) -> dict:
    response = client.post("/users", json={"name": "Ada Lovelace", "email": "ada@example.com"})
    assert response.status_code == 201
    return response.json()


@pytest.fixture()
def project(client: TestClient, user: dict) -> dict:
    response = client.post(
        "/projects",
        json={"title": "Analytics revamp", "description": "Q1 work", "user_id": user["id"]},
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture()
def task(client: TestClient, project: dict) -> dict:
    response = client.post(
        "/tasks",
        json={"title": "Write schema", "project_id": project["id"]},
    )
    assert response.status_code == 201
    return response.json()
