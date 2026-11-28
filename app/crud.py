"""Service layer: queries, authorisation rules and domain errors.

Every function that touches projects or tasks takes the acting user. Admins
can see and change everything; members only their own projects and the tasks
inside them. Records a member is not allowed to see are reported as missing
(404) so their existence is not leaked; trying to hand a record to another
user is refused with 403.

Every task change also appends a row to task_events (see record_task_event).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Select, delete, func, select, update
from sqlalchemy.orm import Session

from app import models, schemas
from app.models import utcnow
from app.security import hash_password, verify_password


class CRUDException(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


class NotFoundError(CRUDException):
    def __init__(self, detail: str) -> None:
        super().__init__(status_code=404, detail=detail)


class ConflictError(CRUDException):
    def __init__(self, detail: str) -> None:
        super().__init__(status_code=409, detail=detail)


class ForbiddenError(CRUDException):
    def __init__(self, detail: str) -> None:
        super().__init__(status_code=403, detail=detail)


class AuthenticationError(CRUDException):
    def __init__(self, detail: str = "Incorrect email or password.") -> None:
        super().__init__(status_code=401, detail=detail)


# --- helpers -----------------------------------------------------------------


def _enum_value(value: Any) -> Any:
    return value.value if hasattr(value, "value") else value


def _normalize_task_fields(data: dict[str, Any]) -> dict[str, Any]:
    return {key: _enum_value(value) for key, value in data.items()}


def _get_user_or_404(db: Session, user_id: int) -> models.User:
    user = db.get(models.User, user_id)
    if user is None:
        raise NotFoundError("User not found.")
    return user


def _get_project_or_404(db: Session, project_id: int, actor: models.User) -> models.Project:
    project = db.get(models.Project, project_id)
    if project is None or (not actor.is_admin and project.user_id != actor.id):
        raise NotFoundError("Project not found.")
    return project


def _get_task_or_404(db: Session, task_id: int, actor: models.User) -> models.Task:
    task = db.get(models.Task, task_id)
    if task is None or task.is_deleted:
        raise NotFoundError("Task not found.")
    if not actor.is_admin and task.project.user_id != actor.id:
        raise NotFoundError("Task not found.")
    return task


def _email_taken(db: Session, email: str, exclude_user_id: int | None = None) -> bool:
    query = select(models.User.id).where(func.lower(models.User.email) == email.lower())
    if exclude_user_id is not None:
        query = query.where(models.User.id != exclude_user_id)
    return db.scalar(query) is not None


def _str(value: Any) -> str | None:
    if value is None:
        return None
    value = _enum_value(value)
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def record_task_event(
    db: Session,
    task: models.Task,
    actor: models.User | None,
    event_type: str,
    old_value: Any = None,
    new_value: Any = None,
    occurred_at: datetime | None = None,
) -> models.TaskEvent:
    event = models.TaskEvent(
        task=task,
        actor_id=actor.id if actor is not None else None,
        event_type=event_type,
        old_value=_str(old_value),
        new_value=_str(new_value),
        occurred_at=occurred_at or utcnow(),
    )
    db.add(event)
    return event


def _apply_status(task: models.Task, new_status: str, now: datetime) -> None:
    """Keep completed_at consistent with the status."""
    if new_status == "DONE" and task.status != "DONE":
        task.completed_at = now
    elif new_status != "DONE":
        task.completed_at = None
    task.status = new_status


# --- auth ----------------------------------------------------------------------


def authenticate(db: Session, email: str, password: str) -> models.User:
    user = db.scalar(select(models.User).where(func.lower(models.User.email) == email.lower()))
    password_ok = verify_password(password, user.password_hash if user else None)
    if user is None or not password_ok:
        raise AuthenticationError()
    return user


def register_member(db: Session, data: schemas.RegisterRequest) -> models.User:
    return create_user(
        db,
        schemas.UserCreate(name=data.name, email=data.email, password=data.password, role=schemas.Role.MEMBER),
    )


# --- users (admin only; enforced by the router) --------------------------------------


def create_user(db: Session, user_in: schemas.UserCreate) -> models.User:
    if _email_taken(db, user_in.email):
        raise ConflictError("A user with this email already exists.")

    user = models.User(
        name=user_in.name,
        email=user_in.email,
        role=user_in.role.value,
        password_hash=hash_password(user_in.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_users(db: Session, skip: int = 0, limit: int = 20) -> tuple[list[models.User], int]:
    users = list(db.scalars(select(models.User).offset(skip).limit(limit).order_by(models.User.id)))
    total = db.scalar(select(func.count()).select_from(models.User)) or 0
    return users, total


def get_user(db: Session, user_id: int) -> models.User:
    return _get_user_or_404(db, user_id)


def update_user(
    db: Session, user_id: int, user_in: schemas.UserUpdate, actor: models.User
) -> models.User:
    user = _get_user_or_404(db, user_id)
    update_data = user_in.model_dump(exclude_unset=True)

    new_email = update_data.get("email")
    if new_email and new_email != user.email and _email_taken(db, new_email, exclude_user_id=user_id):
        raise ConflictError("A user with this email already exists.")
    if user.id == actor.id and update_data.get("role") not in (None, schemas.Role.ADMIN):
        raise ConflictError("You cannot remove your own admin role.")

    password = update_data.pop("password", None)
    if password:
        user.password_hash = hash_password(password)
    for field, value in update_data.items():
        if value is not None:
            setattr(user, field, _enum_value(value))

    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user_id: int, actor: models.User) -> None:
    _get_user_or_404(db, user_id)
    if user_id == actor.id:
        raise ConflictError("You cannot delete your own account.")
    project_ids = select(models.Project.id).where(models.Project.user_id == user_id)
    task_ids = select(models.Task.id).where(models.Task.project_id.in_(project_ids))

    # Explicit deletes so SQLite (no foreign-key enforcement by default) and
    # PostgreSQL end in the same state.
    db.execute(delete(models.TaskEvent).where(models.TaskEvent.task_id.in_(task_ids)))
    db.execute(
        update(models.TaskEvent).where(models.TaskEvent.actor_id == user_id).values(actor_id=None)
    )
    db.execute(delete(models.Task).where(models.Task.project_id.in_(project_ids)))
    db.execute(delete(models.Project).where(models.Project.user_id == user_id))
    db.execute(delete(models.User).where(models.User.id == user_id))
    db.commit()


# --- projects --------------------------------------------------------------------


def _resolve_owner(db: Session, requested: int | None, actor: models.User) -> int:
    if requested is None or requested == actor.id:
        return actor.id
    if not actor.is_admin:
        raise ForbiddenError("Members can only own their own projects.")
    return _get_user_or_404(db, requested).id


def create_project(
    db: Session, project_in: schemas.ProjectCreate, actor: models.User
) -> models.Project:
    owner_id = _resolve_owner(db, project_in.user_id, actor)
    project = models.Project(
        title=project_in.title, description=project_in.description, user_id=owner_id
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def get_projects(
    db: Session,
    actor: models.User,
    skip: int = 0,
    limit: int = 20,
    user_id: int | None = None,
) -> tuple[list[models.Project], int]:
    query = select(models.Project)
    if not actor.is_admin:
        query = query.where(models.Project.user_id == actor.id)
    if user_id is not None:
        query = query.where(models.Project.user_id == user_id)

    projects = list(db.scalars(query.order_by(models.Project.id).offset(skip).limit(limit)))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    return projects, total


def get_project(db: Session, project_id: int, actor: models.User) -> models.Project:
    return _get_project_or_404(db, project_id, actor)


def update_project(
    db: Session,
    project_id: int,
    project_in: schemas.ProjectUpdate,
    actor: models.User,
) -> models.Project:
    project = _get_project_or_404(db, project_id, actor)
    update_data = project_in.model_dump(exclude_unset=True)

    if "user_id" in update_data and update_data["user_id"] is not None:
        update_data["user_id"] = _resolve_owner(db, update_data["user_id"], actor)

    for field, value in update_data.items():
        setattr(project, field, value)

    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project_id: int, actor: models.User) -> None:
    _get_project_or_404(db, project_id, actor)
    task_ids = select(models.Task.id).where(models.Task.project_id == project_id)
    db.execute(delete(models.TaskEvent).where(models.TaskEvent.task_id.in_(task_ids)))
    db.execute(delete(models.Task).where(models.Task.project_id == project_id))
    db.execute(delete(models.Project).where(models.Project.id == project_id))
    db.commit()


# --- tasks ------------------------------------------------------------------------


def visible_tasks(actor: models.User) -> Select:
    """Non-deleted tasks the actor may see."""
    query = select(models.Task).where(models.Task.is_deleted.is_(False))
    if not actor.is_admin:
        query = query.join(models.Project).where(models.Project.user_id == actor.id)
    return query


def create_task(db: Session, task_in: schemas.TaskCreate, actor: models.User) -> models.Task:
    _get_project_or_404(db, task_in.project_id, actor)

    data = _normalize_task_fields(task_in.model_dump())
    now = utcnow()
    task = models.Task(**data, created_at=now, updated_at=now)
    if task.status == "DONE":
        task.completed_at = now
    db.add(task)
    record_task_event(db, task, actor, "created", new_value=task.status, occurred_at=now)
    db.commit()
    db.refresh(task)
    return task


def get_tasks(
    db: Session,
    actor: models.User,
    skip: int = 0,
    limit: int = 20,
    status: schemas.TaskStatus | None = None,
    priority: schemas.TaskPriority | None = None,
    project_id: int | None = None,
) -> tuple[list[models.Task], int]:
    query = visible_tasks(actor)
    if status is not None:
        query = query.where(models.Task.status == status.value)
    if priority is not None:
        query = query.where(models.Task.priority == priority.value)
    if project_id is not None:
        query = query.where(models.Task.project_id == project_id)

    tasks = list(db.scalars(query.order_by(models.Task.id).offset(skip).limit(limit)))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    return tasks, total


def get_task(db: Session, task_id: int, actor: models.User) -> models.Task:
    return _get_task_or_404(db, task_id, actor)


def get_task_events(db: Session, task_id: int, actor: models.User) -> list[models.TaskEvent]:
    task = _get_task_or_404(db, task_id, actor)
    return list(task.events)


# Field name -> event type for changes recorded with old and new values.
_TRACKED_FIELDS = {
    "status": "status_changed",
    "priority": "priority_changed",
    "due_date": "due_date_changed",
    "project_id": "project_changed",
}


def update_task(
    db: Session, task_id: int, task_in: schemas.TaskUpdate, actor: models.User
) -> models.Task:
    task = _get_task_or_404(db, task_id, actor)
    update_data = _normalize_task_fields(task_in.model_dump(exclude_unset=True))

    new_project_id = update_data.get("project_id")
    if new_project_id is not None:
        _get_project_or_404(db, new_project_id, actor)

    now = utcnow()
    changed = False
    changed_details: list[str] = []
    for field, value in update_data.items():
        if field in ("status", "priority", "project_id", "title") and value is None:
            continue  # these columns cannot be cleared
        old = getattr(task, field)
        if old == value:
            continue
        changed = True
        if field in _TRACKED_FIELDS:
            record_task_event(db, task, actor, _TRACKED_FIELDS[field], old, value, occurred_at=now)
        else:
            changed_details.append(field)
        if field == "status":
            _apply_status(task, value, now)
        else:
            setattr(task, field, value)
    if changed_details:
        record_task_event(
            db, task, actor, "details_updated", new_value=",".join(changed_details), occurred_at=now
        )
    if changed:
        task.updated_at = now

    db.commit()
    db.refresh(task)
    return task


def update_task_status(
    db: Session, task_id: int, status_in: schemas.TaskStatusUpdate, actor: models.User
) -> models.Task:
    return update_task(db, task_id, schemas.TaskUpdate(status=status_in.status), actor)


def update_task_priority(
    db: Session, task_id: int, priority_in: schemas.TaskPriorityUpdate, actor: models.User
) -> models.Task:
    return update_task(db, task_id, schemas.TaskUpdate(priority=priority_in.priority), actor)


def delete_task(db: Session, task_id: int, actor: models.User) -> None:
    task = _get_task_or_404(db, task_id, actor)
    # Soft delete tasks so list endpoints can hide removed work by default.
    now = utcnow()
    task.is_deleted = True
    task.updated_at = now
    record_task_event(db, task, actor, "deleted", occurred_at=now)
    db.commit()
