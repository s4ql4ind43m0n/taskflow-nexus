"""Alembic migrations: they apply, reverse, and match the SQLAlchemy models."""

from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine, inspect

from app.database import Base
from tests.conftest import alembic_config

APP_TABLES = {"users", "projects", "tasks"}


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


def test_create_all_database_can_be_adopted_with_stamp(tmp_path: Path) -> None:
    """A database built by the old create_all start-up matches revision 0001."""
    url = f"sqlite:///{tmp_path / 'legacy.db'}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)

    command.stamp(alembic_config(url), "head")

    assert _drift(engine) == []
    engine.dispose()


def test_postgres_offline_sql_creates_all_tables(capsys: pytest.CaptureFixture[str]) -> None:
    """Render the PostgreSQL DDL without a server (`alembic upgrade head --sql`)."""
    command.upgrade(alembic_config("postgresql+psycopg://user@localhost/db"), "head", sql=True)
    ddl = capsys.readouterr().out
    for table in APP_TABLES:
        assert f"CREATE TABLE {table}" in ddl
    assert "CREATE UNIQUE INDEX ix_users_email" in ddl
    assert "DEFAULT now()" in ddl


def test_postgres_schema_matches_models(postgres_engine: Engine | None) -> None:
    if postgres_engine is None:
        pytest.skip("set TEST_DATABASE_URL to a PostgreSQL database to run this test")
    assert _drift(postgres_engine) == []
