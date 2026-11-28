from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


def utcnow() -> datetime:
    """Timestamps are written in UTC by the application (the server default is a fallback)."""
    return datetime.now(timezone.utc)


ROLE_ADMIN = "admin"
ROLE_MEMBER = "member"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    # Null for accounts created before revision 0002: they cannot log in until
    # an admin sets a password.
    password_hash = Column(String, nullable=True)
    role = Column(String, nullable=False, default=ROLE_MEMBER, server_default=ROLE_MEMBER)
    created_at = Column(DateTime(timezone=True), default=utcnow, server_default=func.now())

    projects = relationship("Project", back_populates="owner")

    @property
    def is_admin(self) -> bool:
        return self.role == ROLE_ADMIN


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(String, nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, server_default=func.now())

    owner = relationship("User", back_populates="projects")
    tasks = relationship("Task", back_populates="project")


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(String, nullable=True)
    status = Column(String, default="TODO")
    priority = Column(String, default="MEDIUM")
    due_date = Column(Date, nullable=True)
    is_deleted = Column(Boolean, default=False)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), default=utcnow, server_default=func.now())
    # Set when the status becomes DONE, cleared if the task is reopened.
    completed_at = Column(DateTime(timezone=True), nullable=True)

    project = relationship("Project", back_populates="tasks")
    events = relationship("TaskEvent", back_populates="task", order_by="TaskEvent.id")


class TaskEvent(Base):
    """Append-only history of task changes, written by the service layer."""

    __tablename__ = "task_events"

    id = Column(Integer, primary_key=True)
    task_id = Column(
        Integer, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    event_type = Column(String(32), nullable=False)
    old_value = Column(String, nullable=True)
    new_value = Column(String, nullable=True)
    occurred_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    task = relationship("Task", back_populates="events")
