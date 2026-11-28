from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app import crud, schemas
from app.deps import CurrentUser, DBSession, raise_http_error
from app.security import JWT_EXPIRE_MINUTES, create_access_token

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=schemas.Token)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: DBSession,
) -> schemas.Token:
    """OAuth2 password flow: send `username` (the email) and `password` as form fields."""
    try:
        user = crud.authenticate(db, form.username, form.password)
    except crud.AuthenticationError as exc:
        raise HTTPException(
            status_code=exc.status_code, detail=exc.detail, headers={"WWW-Authenticate": "Bearer"}
        ) from exc
    return schemas.Token(
        access_token=create_access_token(user.id, user.role),
        expires_in=JWT_EXPIRE_MINUTES * 60,
    )


@router.get("/me", response_model=schemas.UserRead)
def me(user: CurrentUser) -> schemas.UserRead:
    return user


@router.post("/register", response_model=schemas.UserRead, status_code=status.HTTP_201_CREATED)
def register(data: schemas.RegisterRequest, db: DBSession) -> schemas.UserRead:
    """Self-service sign-up. Always creates a member account."""
    try:
        return crud.register_member(db, data)
    except crud.CRUDException as exc:
        raise_http_error(exc)
