from __future__ import annotations

from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app import models, schemas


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


def _normalize_task_fields(data: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(data)
    if "status" in normalized and normalized["status"] is not None:
        normalized["status"] = normalized["status"].value
    if "priority" in normalized and normalized["priority"] is not None:
        normalized["priority"] = normalized["priority"].value
    return normalized


def _get_user_or_404(db: Session, user_id: int) -> models.User:
    user = db.get(models.User, user_id)
    if user is None:
        raise NotFoundError("User not found.")
    return user


def _get_project_or_404(db: Session, project_id: int) -> models.Project:
    project = db.get(models.Project, project_id)
    if project is None:
        raise NotFoundError("Project not found.")
    return project


def _get_task_or_404(db: Session, task_id: int) -> models.Task:
    task = db.get(models.Task, task_id)
    if task is None or task.is_deleted:
        raise NotFoundError("Task not found.")
    return task


def create_user(db: Session, user_in: schemas.UserCreate) -> models.User:
    existing_user = db.scalar(
        select(models.User).where(models.User.email == user_in.email)
    )
    if existing_user is not None:
        raise ConflictError("A user with this email already exists.")

    user = models.User(**user_in.model_dump())
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_users(db: Session, skip: int = 0, limit: int = 20) -> tuple[list[models.User], int]:
    users = list(
        db.scalars(select(models.User).offset(skip).limit(limit).order_by(models.User.id))
    )
    total = db.scalar(select(func.count()).select_from(models.User)) or 0
    return users, total


def get_user(db: Session, user_id: int) -> models.User:
    return _get_user_or_404(db, user_id)


def update_user(db: Session, user_id: int, user_in: schemas.UserUpdate) -> models.User:
    user = _get_user_or_404(db, user_id)
    update_data = user_in.model_dump(exclude_unset=True)

    new_email = update_data.get("email")
    if new_email and new_email != user.email:
        existing_user = db.scalar(
            select(models.User).where(models.User.email == new_email)
        )
        if existing_user is not None and existing_user.id != user_id:
            raise ConflictError("A user with this email already exists.")

    for field, value in update_data.items():
        setattr(user, field, value)

    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user_id: int) -> None:
    _get_user_or_404(db, user_id)
    project_ids = list(
        db.scalars(select(models.Project.id).where(models.Project.user_id == user_id))
    )

    if project_ids:
        db.execute(delete(models.Task).where(models.Task.project_id.in_(project_ids)))
    db.execute(delete(models.Project).where(models.Project.user_id == user_id))
    db.execute(delete(models.User).where(models.User.id == user_id))
    db.commit()


def create_project(db: Session, project_in: schemas.ProjectCreate) -> models.Project:
    _get_user_or_404(db, project_in.user_id)

    project = models.Project(**project_in.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def get_projects(
    db: Session,
    skip: int = 0,
    limit: int = 20,
    user_id: int | None = None,
) -> tuple[list[models.Project], int]:
    query = select(models.Project)
    count_query = select(func.count()).select_from(models.Project)

    if user_id is not None:
        query = query.where(models.Project.user_id == user_id)
        count_query = count_query.where(models.Project.user_id == user_id)

    projects = list(
        db.scalars(query.order_by(models.Project.id).offset(skip).limit(limit))
    )
    total = db.scalar(count_query) or 0
    return projects, total


def get_project(db: Session, project_id: int) -> models.Project:
    return _get_project_or_404(db, project_id)


def update_project(
    db: Session,
    project_id: int,
    project_in: schemas.ProjectUpdate,
) -> models.Project:
    project = _get_project_or_404(db, project_id)
    update_data = project_in.model_dump(exclude_unset=True)

    new_user_id = update_data.get("user_id")
    if new_user_id is not None:
        _get_user_or_404(db, new_user_id)

    for field, value in update_data.items():
        setattr(project, field, value)

    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project_id: int) -> None:
    _get_project_or_404(db, project_id)
    db.execute(delete(models.Task).where(models.Task.project_id == project_id))
    db.execute(delete(models.Project).where(models.Project.id == project_id))
    db.commit()


def create_task(db: Session, task_in: schemas.TaskCreate) -> models.Task:
    _get_project_or_404(db, task_in.project_id)

    task_data = _normalize_task_fields(task_in.model_dump())
    task = models.Task(**task_data)
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def get_tasks(
    db: Session,
    skip: int = 0,
    limit: int = 20,
    status: schemas.TaskStatus | None = None,
    priority: schemas.TaskPriority | None = None,
    project_id: int | None = None,
) -> tuple[list[models.Task], int]:
    query = select(models.Task).where(models.Task.is_deleted.is_(False))
    count_query = select(func.count()).select_from(models.Task).where(
        models.Task.is_deleted.is_(False)
    )

    if status is not None:
        query = query.where(models.Task.status == status.value)
        count_query = count_query.where(models.Task.status == status.value)
    if priority is not None:
        query = query.where(models.Task.priority == priority.value)
        count_query = count_query.where(models.Task.priority == priority.value)
    if project_id is not None:
        query = query.where(models.Task.project_id == project_id)
        count_query = count_query.where(models.Task.project_id == project_id)

    tasks = list(db.scalars(query.order_by(models.Task.id).offset(skip).limit(limit)))
    total = db.scalar(count_query) or 0
    return tasks, total


def get_task(db: Session, task_id: int) -> models.Task:
    return _get_task_or_404(db, task_id)


def update_task(db: Session, task_id: int, task_in: schemas.TaskUpdate) -> models.Task:
    task = _get_task_or_404(db, task_id)
    update_data = _normalize_task_fields(task_in.model_dump(exclude_unset=True))

    new_project_id = update_data.get("project_id")
    if new_project_id is not None:
        _get_project_or_404(db, new_project_id)

    for field, value in update_data.items():
        setattr(task, field, value)

    db.commit()
    db.refresh(task)
    return task


def update_task_status(
    db: Session,
    task_id: int,
    status_in: schemas.TaskStatusUpdate,
) -> models.Task:
    task = _get_task_or_404(db, task_id)
    task.status = status_in.status.value
    db.commit()
    db.refresh(task)
    return task


def update_task_priority(
    db: Session,
    task_id: int,
    priority_in: schemas.TaskPriorityUpdate,
) -> models.Task:
    task = _get_task_or_404(db, task_id)
    task.priority = priority_in.priority.value
    db.commit()
    db.refresh(task)
    return task


def delete_task(db: Session, task_id: int) -> None:
    task = _get_task_or_404(db, task_id)
    # Soft delete tasks so list endpoints can hide removed work by default.
    task.is_deleted = True
    db.commit()
