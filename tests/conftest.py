"""Shared fixtures for the API tests.

Two database modes:

* Default: each test gets a fresh in-memory SQLite database, created from the
  models with `create_all` and shared through a single connection (StaticPool).
* PostgreSQL: set TEST_DATABASE_URL (for example
  `postgresql+psycopg://taskflow:taskflow@localhost:5432/taskflow_test`).
  The schema is built once per session by the Alembic migrations, so the tests
  also prove the migrations work on PostgreSQL; every table is truncated after
  each test.

In both modes the `get_db` dependency is overridden, so the tests never touch
the database the API would use (DATABASE_URL / taskflow.db).

Authentication: `client` is signed in as an admin (created directly in the
database); `anon_client` sends no token; `make_member` creates a member
through the API and returns a client signed in as that member.
"""

import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ.setdefault("JWT_SECRET", "test-suite-secret-not-for-production-use-0123456789")

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import models
from app.database import Base, get_db
from app.main import app
from app.security import hash_password

ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "admin-test-password"
MEMBER_PASSWORD = "member-test-password"

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
REPO_ROOT = Path(__file__).resolve().parent.parent


def alembic_config(url: str) -> Config:
    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(REPO_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logger"] = False
    return config


@pytest.fixture(scope="session")
def postgres_engine() -> Iterator[Engine | None]:
    if not TEST_DATABASE_URL:
        yield None
        return
    # The fixture drops and recreates every table, so refuse anything that is
    # not obviously a throwaway test database.
    database = make_url(TEST_DATABASE_URL).database or ""
    if not database.endswith("_test"):
        pytest.exit(f"TEST_DATABASE_URL must name a database ending in '_test' (got {database!r})", returncode=2)
    engine = create_engine(TEST_DATABASE_URL)
    config = alembic_config(TEST_DATABASE_URL)
    command.downgrade(config, "base")  # start clean if a previous run was interrupted
    command.upgrade(config, "head")
    yield engine
    command.downgrade(config, "base")
    engine.dispose()


@pytest.fixture()
def db_session(postgres_engine: Engine | None) -> Iterator[Session]:
    if postgres_engine is not None:
        session = sessionmaker(bind=postgres_engine, autocommit=False, autoflush=False)()
        try:
            yield session
        finally:
            session.close()
            with postgres_engine.begin() as connection:
                connection.execute(text("TRUNCATE task_events, tasks, projects, users RESTART IDENTITY CASCADE"))
        return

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


def login(client: TestClient, email: str, password: str) -> dict[str, str]:
    response = client.post("/auth/login", data={"username": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def admin_user(db_session: Session) -> models.User:
    user = models.User(
        name="Ada Admin", email=ADMIN_EMAIL, role="admin", password_hash=hash_password(ADMIN_PASSWORD)
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def anon_client(db_session: Session) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def client(anon_client: TestClient, admin_user: models.User) -> TestClient:
    """A client signed in as the admin."""
    anon_client.headers.update(login(anon_client, ADMIN_EMAIL, ADMIN_PASSWORD))
    return anon_client


@pytest.fixture()
def make_member(client: TestClient) -> Iterator[Callable[..., tuple[dict, TestClient]]]:
    """Create a member through the admin API; return (user, client signed in as them)."""
    clients: list[TestClient] = []

    def factory(name: str = "Mia Member", email: str = "mia@example.com") -> tuple[dict, TestClient]:
        response = client.post(
            "/users", json={"name": name, "email": email, "password": MEMBER_PASSWORD}
        )
        assert response.status_code == 201, response.text
        member_client = TestClient(app)
        member_client.headers.update(login(member_client, email, MEMBER_PASSWORD))
        clients.append(member_client)
        return response.json(), member_client

    yield factory
    for member_client in clients:
        member_client.close()


@pytest.fixture()
def user(client: TestClient) -> dict:
    response = client.post(
        "/users",
        json={"name": "Ada Lovelace", "email": "ada@example.com", "password": MEMBER_PASSWORD},
    )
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
