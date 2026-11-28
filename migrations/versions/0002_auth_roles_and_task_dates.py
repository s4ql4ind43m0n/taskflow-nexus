"""Auth and task timestamps: users.password_hash and role; tasks.due_date as a
real DATE, tasks.updated_at and tasks.completed_at; indexes on foreign keys.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-28

Data conversion:
* tasks.due_date was free text. Values that start with an ISO date
  (YYYY-MM-DD) keep that date; anything else becomes NULL.
* tasks.updated_at is back-filled with created_at.
* tasks.completed_at stays NULL for tasks that were already DONE, because the
  completion time was never recorded. Such tasks count as DONE in every report
  but are left out of cycle-time and "completed in the last N days" figures.
* existing users get role 'member' and no password (they cannot log in until
  an admin sets one, or scripts/create_admin.py is used).

SQLite runs the column changes in batch mode (table rebuild).
"""

from collections.abc import Sequence
from datetime import date

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

tasks = sa.table(
    "tasks",
    sa.column("id", sa.Integer),
    sa.column("due_date", sa.String),
    sa.column("due_date_new", sa.Date),
    sa.column("created_at", sa.DateTime(timezone=True)),
    sa.column("updated_at", sa.DateTime(timezone=True)),
)


def parse_due_date(value: str | None) -> date | None:
    """'2026-12-31' or '2026-12-31T10:00' -> date(2026, 12, 31); anything else -> None."""
    if not value:
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("password_hash", sa.String(), nullable=True))
        batch.add_column(sa.Column("role", sa.String(), server_default="member", nullable=False))

    with op.batch_alter_table("tasks") as batch:
        batch.add_column(sa.Column("due_date_new", sa.Date(), nullable=True))
        batch.add_column(
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True)
        )
        batch.add_column(sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))

    op.execute(tasks.update().values(updated_at=tasks.c.created_at))
    if op.get_context().as_sql:
        # Offline SQL (`alembic upgrade head --sql`) cannot run Python per row;
        # this PostgreSQL statement converts values that start with YYYY-MM-DD.
        op.execute(
            "UPDATE tasks SET due_date_new = CAST(substr(due_date, 1, 10) AS DATE) "
            "WHERE due_date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}'"
        )
    else:
        bind = op.get_bind()
        rows = bind.execute(sa.select(tasks.c.id, tasks.c.due_date).where(tasks.c.due_date.is_not(None))).all()
        for task_id, raw in rows:
            parsed = parse_due_date(raw)
            if parsed is not None:
                bind.execute(tasks.update().where(tasks.c.id == task_id).values(due_date_new=parsed))

    with op.batch_alter_table("tasks") as batch:
        batch.drop_column("due_date")
        batch.alter_column("due_date_new", new_column_name="due_date")

    op.create_index(op.f("ix_projects_user_id"), "projects", ["user_id"], unique=False)
    op.create_index(op.f("ix_tasks_project_id"), "tasks", ["project_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_tasks_project_id"), table_name="tasks")
    op.drop_index(op.f("ix_projects_user_id"), table_name="projects")

    with op.batch_alter_table("tasks") as batch:
        batch.add_column(sa.Column("due_date_old", sa.String(), nullable=True))

    # A DATE cast to text is YYYY-MM-DD on both SQLite and PostgreSQL.
    op.execute("UPDATE tasks SET due_date_old = CAST(due_date AS VARCHAR) WHERE due_date IS NOT NULL")

    with op.batch_alter_table("tasks") as batch:
        batch.drop_column("due_date")
        batch.alter_column("due_date_old", new_column_name="due_date")
        batch.drop_column("completed_at")
        batch.drop_column("updated_at")

    with op.batch_alter_table("users") as batch:
        batch.drop_column("role")
        batch.drop_column("password_hash")
