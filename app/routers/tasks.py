"""Tasks. Members see and change only tasks in projects they own; admins see all."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app import crud, schemas
from app.deps import CurrentUser, DBSession, raise_http_error

router = APIRouter(prefix="/tasks", tags=["Tasks"])

PaginationSkip = Annotated[int, Query(ge=0, description="Number of records to skip.")]
PaginationLimit = Annotated[
    int,
    Query(ge=1, le=100, description="Maximum number of records to return."),
]


@router.post("", response_model=schemas.TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(task_in: schemas.TaskCreate, db: DBSession, user: CurrentUser) -> schemas.TaskRead:
    try:
        return crud.create_task(db, task_in, user)
    except crud.CRUDException as exc:
        raise_http_error(exc)


@router.get("", response_model=schemas.TaskListResponse)
def list_tasks(
    db: DBSession,
    user: CurrentUser,
    skip: PaginationSkip = 0,
    limit: PaginationLimit = 20,
    status_filter: Annotated[schemas.TaskStatus | None, Query(alias="status")] = None,
    priority_filter: Annotated[
        schemas.TaskPriority | None,
        Query(alias="priority"),
    ] = None,
    project_id: Annotated[int | None, Query(gt=0)] = None,
) -> schemas.TaskListResponse:
    tasks, total = crud.get_tasks(
        db,
        user,
        skip=skip,
        limit=limit,
        status=status_filter,
        priority=priority_filter,
        project_id=project_id,
    )
    return schemas.TaskListResponse(items=tasks, total=total, skip=skip, limit=limit)


@router.get("/{task_id}", response_model=schemas.TaskRead)
def get_task(task_id: int, db: DBSession, user: CurrentUser) -> schemas.TaskRead:
    try:
        return crud.get_task(db, task_id, user)
    except crud.CRUDException as exc:
        raise_http_error(exc)


@router.get("/{task_id}/events", response_model=list[schemas.TaskEventRead])
def list_task_events(task_id: int, db: DBSession, user: CurrentUser) -> list[schemas.TaskEventRead]:
    """The task's change history, oldest first."""
    try:
        return crud.get_task_events(db, task_id, user)
    except crud.CRUDException as exc:
        raise_http_error(exc)


@router.put("/{task_id}", response_model=schemas.TaskRead)
def update_task(
    task_id: int,
    task_in: schemas.TaskUpdate,
    db: DBSession,
    user: CurrentUser,
) -> schemas.TaskRead:
    try:
        return crud.update_task(db, task_id, task_in, user)
    except crud.CRUDException as exc:
        raise_http_error(exc)


@router.patch("/{task_id}/status", response_model=schemas.TaskRead)
def update_task_status(
    task_id: int,
    status_in: schemas.TaskStatusUpdate,
    db: DBSession,
    user: CurrentUser,
) -> schemas.TaskRead:
    try:
        return crud.update_task_status(db, task_id, status_in, user)
    except crud.CRUDException as exc:
        raise_http_error(exc)


@router.patch("/{task_id}/priority", response_model=schemas.TaskRead)
def update_task_priority(
    task_id: int,
    priority_in: schemas.TaskPriorityUpdate,
    db: DBSession,
    user: CurrentUser,
) -> schemas.TaskRead:
    try:
        return crud.update_task_priority(db, task_id, priority_in, user)
    except crud.CRUDException as exc:
        raise_http_error(exc)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, db: DBSession, user: CurrentUser) -> Response:
    try:
        crud.delete_task(db, task_id, user)
    except crud.CRUDException as exc:
        raise_http_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
