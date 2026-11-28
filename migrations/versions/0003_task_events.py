"""task_events: append-only history of task changes.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-28

Existing tasks get one back-filled 'created' event (actor: the project owner,
occurred_at: the task's created_at, new_value: its current status), so every
task has at least its creation in the history. Earlier changes were never
recorded and cannot be reconstructed.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "task_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("old_value", sa.String(), nullable=True),
        sa.Column("new_value", sa.String(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_task_events_task_id"), "task_events", ["task_id"], unique=False)
    op.create_index(op.f("ix_task_events_occurred_at"), "task_events", ["occurred_at"], unique=False)

    op.execute(
        """
        INSERT INTO task_events (task_id, actor_id, event_type, old_value, new_value, occurred_at)
        SELECT t.id, p.user_id, 'created', NULL, t.status, COALESCE(t.created_at, CURRENT_TIMESTAMP)
        FROM tasks t JOIN projects p ON p.id = t.project_id
        ORDER BY t.id
        """
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_task_events_occurred_at"), table_name="task_events")
    op.drop_index(op.f("ix_task_events_task_id"), table_name="task_events")
    op.drop_table("task_events")
