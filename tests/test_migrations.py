"""Alembic migrations: they apply, reverse, and match the SQLAlchemy models."""

from datetime import date
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine, inspect, text

from app.database import Base
from tests.conftest import TEST_DATABASE_URL, alembic_config

APP_TABLES = {"users", "projects", "tasks", "task_events"}


def _drift(engine: Engine) -> list:
    with engine.connect() as connection:
        return compare_metadata(MigrationContext.configure(connection), Base.metadata)


def test_migrations_have_a_single_head() -> None:
    script = ScriptDirectory.from_config(alembic_config("sqlite://"))
    assert len(script.get_heads()) == 1


def test_sqlite_upgrade_matches_models_and_downgrade_reverses(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'migrations.db'}"
    config = alembic_config(url)
    engine = create_engine(url)

    command.upgrade(config, "head")
    assert APP_TABLES <= set(inspect(engine).get_table_names())
    assert _drift(engine) == []

    command.downgrade(config, "base")
    assert not APP_TABLES & set(inspect(engine).get_table_names())

    command.upgrade(config, "head")
    assert _drift(engine) == []
    engine.dispose()


def test_create_all_database_matches_head(tmp_path: Path) -> None:
    """The models' create_all schema (used by the SQLite tests) equals the migrated one."""
    url = f"sqlite:///{tmp_path / 'models.db'}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)

    command.stamp(alembic_config(url), "head")

    assert _drift(engine) == []
    engine.dispose()


def _upgrade_legacy_data(engine: Engine, url: str) -> None:
    """Load rows the way a 0001-era database held them, then upgrade to head."""
    config = alembic_config(url)
    command.downgrade(config, "base")
    command.upgrade(config, "0001")
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO users (id, name, email) VALUES (1, 'Old User', 'old@example.com')"))
        connection.execute(text("INSERT INTO projects (id, title, user_id) VALUES (1, 'Old project', 1)"))
        rows = [
            (1, "2026-12-31", "DONE"),
            (2, "2026-12-01T10:30:00", "TODO"),
            (3, "next Tuesday", "IN_PROGRESS"),
            (4, None, "TODO"),
            (5, "2026-02-30", "TODO"),
            (6, "", "TODO"),
        ]
        for task_id, due, status in rows:
            connection.execute(
                text(
                    "INSERT INTO tasks (id, title, status, priority, due_date, is_deleted, project_id, created_at) "
                    "VALUES (:id, 'Old task', :status, 'MEDIUM', :due, false, 1, '2026-06-01 12:00:00')"
                ),
                {"id": task_id, "status": status, "due": due},
            )
    command.upgrade(config, "head")


def _check_legacy_data(engine: Engine) -> None:
    with engine.connect() as connection:
        tasks = connection.execute(
            text("SELECT id, due_date, completed_at, updated_at, created_at FROM tasks ORDER BY id")
        ).all()
        users = connection.execute(text("SELECT role, password_hash FROM users")).all()
        events = connection.execute(
            text("SELECT task_id, actor_id, event_type, new_value, occurred_at FROM task_events ORDER BY task_id")
        ).all()
    due = [str(row.due_date) if row.due_date else None for row in tasks]
    assert due == ["2026-12-31", "2026-12-01", None, None, None, None]
    assert all(row.completed_at is None for row in tasks)  # never recorded before 0002
    assert all(row.updated_at == row.created_at for row in tasks)
    assert users == [("member", None)]
    assert [(e.task_id, e.actor_id, e.event_type) for e in events] == [(i, 1, "created") for i in range(1, 7)]
    assert events[0].new_value == "DONE"
    assert events[0].occurred_at == tasks[0].created_at


def test_sqlite_upgrade_converts_0001_data(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'legacy.db'}"
    engine = create_engine(url)
    _upgrade_legacy_data(engine, url)
    _check_legacy_data(engine)
    assert _drift(engine) == []

    # And back down: due dates return to ISO text.
    command.downgrade(alembic_config(url), "0001")
    with engine.connect() as connection:
        due = connection.execute(text("SELECT due_date FROM tasks ORDER BY id")).scalars().all()
    assert due == ["2026-12-31", "2026-12-01", None, None, None, None]
    engine.dispose()


def test_postgres_upgrade_converts_0001_data(postgres_engine: Engine | None) -> None:
    if postgres_engine is None:
        pytest.skip("set TEST_DATABASE_URL to a PostgreSQL database to run this test")
    url = TEST_DATABASE_URL or ""
    try:
        _upgrade_legacy_data(postgres_engine, url)
        _check_legacy_data(postgres_engine)
        assert _drift(postgres_engine) == []
        command.downgrade(alembic_config(url), "0001")
        with postgres_engine.connect() as connection:
            due = connection.execute(text("SELECT due_date FROM tasks ORDER BY id")).scalars().all()
        assert due == ["2026-12-31", "2026-12-01", None, None, None, None]
    finally:
        # Leave the session's database at head and empty for the other tests.
        config = alembic_config(url)
        command.downgrade(config, "base")
        command.upgrade(config, "head")


def test_due_date_parser() -> None:
    from importlib import import_module

    module = import_module("migrations.versions.0002_auth_roles_and_task_dates")
    assert module.parse_due_date("2026-01-31") == date(2026, 1, 31)
    assert module.parse_due_date(" 2026-01-31T08:00:00Z") == date(2026, 1, 31)
    assert module.parse_due_date("31/01/2026") is None
    assert module.parse_due_date(None) is None


def test_postgres_offline_sql_creates_all_tables(capsys: pytest.CaptureFixture[str]) -> None:
    """Render the PostgreSQL DDL without a server (`alembic upgrade head --sql`)."""
    command.upgrade(alembic_config("postgresql+psycopg://user@localhost/db"), "head", sql=True)
    ddl = capsys.readouterr().out
    for table in APP_TABLES:
        assert f"CREATE TABLE {table}" in ddl
    assert "CREATE UNIQUE INDEX ix_users_email" in ddl
    assert "DEFAULT now()" in ddl
    assert "ALTER TABLE tasks ADD COLUMN due_date_new DATE" in ddl
    assert "ON DELETE CASCADE" in ddl


def test_postgres_schema_matches_models(postgres_engine: Engine | None) -> None:
    if postgres_engine is None:
        pytest.skip("set TEST_DATABASE_URL to a PostgreSQL database to run this test")
    assert _drift(postgres_engine) == []
