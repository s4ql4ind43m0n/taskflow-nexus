from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db

router = APIRouter(prefix="/projects", tags=["Projects"])

DBSession = Annotated[Session, Depends(get_db)]
PaginationSkip = Annotated[int, Query(ge=0, description="Number of records to skip.")]
PaginationLimit = Annotated[
    int,
    Query(ge=1, le=100, description="Maximum number of records to return."),
]


def _raise_http_error(exc: crud.CRUDException) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("", response_model=schemas.ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    project_in: schemas.ProjectCreate,
    db: DBSession,
) -> schemas.ProjectRead:
    try:
        return crud.create_project(db, project_in)
    except crud.CRUDException as exc:
        _raise_http_error(exc)


@router.get("", response_model=schemas.ProjectListResponse)
def list_projects(
    db: DBSession,
    skip: PaginationSkip = 0,
    limit: PaginationLimit = 20,
    user_id: Annotated[int | None, Query(gt=0)] = None,
) -> schemas.ProjectListResponse:
    projects, total = crud.get_projects(db, skip=skip, limit=limit, user_id=user_id)
    return schemas.ProjectListResponse(
        items=projects,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{project_id}", response_model=schemas.ProjectRead)
def get_project(project_id: int, db: DBSession) -> schemas.ProjectRead:
    try:
        return crud.get_project(db, project_id)
    except crud.CRUDException as exc:
        _raise_http_error(exc)


@router.put("/{project_id}", response_model=schemas.ProjectRead)
def update_project(
    project_id: int,
    project_in: schemas.ProjectUpdate,
    db: DBSession,
) -> schemas.ProjectRead:
    try:
        return crud.update_project(db, project_id, project_in)
    except crud.CRUDException as exc:
        _raise_http_error(exc)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: DBSession) -> Response:
    try:
        crud.delete_project(db, project_id)
    except crud.CRUDException as exc:
        _raise_http_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
