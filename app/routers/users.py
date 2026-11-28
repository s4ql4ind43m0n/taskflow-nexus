"""User management. Every endpoint here requires the admin role."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app import crud, schemas
from app.deps import AdminUser, DBSession, raise_http_error

router = APIRouter(prefix="/users", tags=["Users"])

PaginationSkip = Annotated[int, Query(ge=0, description="Number of records to skip.")]
PaginationLimit = Annotated[
    int,
    Query(ge=1, le=100, description="Maximum number of records to return."),
]


@router.post("", response_model=schemas.UserRead, status_code=status.HTTP_201_CREATED)
def create_user(user_in: schemas.UserCreate, db: DBSession, admin: AdminUser) -> schemas.UserRead:
    try:
        return crud.create_user(db, user_in)
    except crud.CRUDException as exc:
        raise_http_error(exc)


@router.get("", response_model=schemas.UserListResponse)
def list_users(
    db: DBSession,
    admin: AdminUser,
    skip: PaginationSkip = 0,
    limit: PaginationLimit = 20,
) -> schemas.UserListResponse:
    users, total = crud.get_users(db, skip=skip, limit=limit)
    return schemas.UserListResponse(items=users, total=total, skip=skip, limit=limit)


@router.get("/{user_id}", response_model=schemas.UserRead)
def get_user(user_id: int, db: DBSession, admin: AdminUser) -> schemas.UserRead:
    try:
        return crud.get_user(db, user_id)
    except crud.CRUDException as exc:
        raise_http_error(exc)


@router.put("/{user_id}", response_model=schemas.UserRead)
def update_user(
    user_id: int,
    user_in: schemas.UserUpdate,
    db: DBSession,
    admin: AdminUser,
) -> schemas.UserRead:
    try:
        return crud.update_user(db, user_id, user_in, admin)
    except crud.CRUDException as exc:
        raise_http_error(exc)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, db: DBSession, admin: AdminUser) -> Response:
    try:
        crud.delete_user(db, user_id, admin)
    except crud.CRUDException as exc:
        raise_http_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
