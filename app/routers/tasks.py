from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db

router = APIRouter(prefix="/tasks", tags=["Tasks"])

DBSession = Annotated[Session, Depends(get_db)]
PaginationSkip = Annotated[int, Query(ge=0, description="Number of records to skip.")]
PaginationLimit = Annotated[
    int,
    Query(ge=1, le=100, description="Maximum number of records to return."),
]


def _raise_http_error(exc: crud.CRUDException) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("", response_model=schemas.TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(task_in: schemas.TaskCreate, db: DBSession) -> schemas.TaskRead:
    try:
        return crud.create_task(db, task_in)
    except crud.CRUDException as exc:
        _raise_http_error(exc)


@router.get("", response_model=schemas.TaskListResponse)
def list_tasks(
    db: DBSession,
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
        skip=skip,
        limit=limit,
        status=status_filter,
        priority=priority_filter,
        project_id=project_id,
    )
    return schemas.TaskListResponse(items=tasks, total=total, skip=skip, limit=limit)


@router.get("/{task_id}", response_model=schemas.TaskRead)
def get_task(task_id: int, db: DBSession) -> schemas.TaskRead:
    try:
        return crud.get_task(db, task_id)
    except crud.CRUDException as exc:
        _raise_http_error(exc)


@router.put("/{task_id}", response_model=schemas.TaskRead)
def update_task(
    task_id: int,
    task_in: schemas.TaskUpdate,
    db: DBSession,
) -> schemas.TaskRead:
    try:
        return crud.update_task(db, task_id, task_in)
    except crud.CRUDException as exc:
        _raise_http_error(exc)


@router.patch("/{task_id}/status", response_model=schemas.TaskRead)
def update_task_status(
    task_id: int,
    status_in: schemas.TaskStatusUpdate,
    db: DBSession,
) -> schemas.TaskRead:
    try:
        return crud.update_task_status(db, task_id, status_in)
    except crud.CRUDException as exc:
        _raise_http_error(exc)


@router.patch("/{task_id}/priority", response_model=schemas.TaskRead)
def update_task_priority(
    task_id: int,
    priority_in: schemas.TaskPriorityUpdate,
    db: DBSession,
) -> schemas.TaskRead:
    try:
        return crud.update_task_priority(db, task_id, priority_in)
    except crud.CRUDException as exc:
        _raise_http_error(exc)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, db: DBSession) -> Response:
    try:
        crud.delete_task(db, task_id)
    except crud.CRUDException as exc:
        _raise_http_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
