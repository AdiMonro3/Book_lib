from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.config import settings
from backend.db import SessionDep
from backend.models import User
from backend.schemas import ErrorMessage, LogIn, SignUp, UserRead
from backend.security import (
    COOKIE_NAME,
    DUMMY_HASH,
    SESSION_LENGTH,
    CurrentUser,
    create_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

# One message for both mistakes, so login never reveals which emails have accounts.
WRONG_LOGIN = "Wrong email or password."


def to_user_read(user: User) -> UserRead:
    """The account as the API shows it: no password hash."""
    return UserRead(
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
        is_admin=user.is_admin,
    )


def set_session_cookie(response: Response, user: User) -> None:
    """Log the browser in: send it a cookie holding a fresh token for this user."""
    response.set_cookie(
        COOKIE_NAME,
        create_token(user.id),
        max_age=int(SESSION_LENGTH.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )


@router.post(
    "/register",
    status_code=201,
    responses={409: {"model": ErrorMessage, "description": "The email is taken"}},
)
def register(sign_up: SignUp, response: Response, session: SessionDep) -> UserRead:
    """Create an account and log in. The password is saved only as an Argon2 hash."""

    user = User(
        name=sign_up.name,
        email=sign_up.email,
        password_hash=hash_password(sign_up.password),
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        # The unique rule on email said no: someone already has this address.
        session.rollback()
        raise HTTPException(
            status_code=409, detail="An account with this email already exists."
        ) from None

    set_session_cookie(response, user)
    return to_user_read(user)


@router.post(
    "/login",
    responses={401: {"model": ErrorMessage, "description": "Wrong email or password"}},
)
def login(log_in: LogIn, response: Response, session: SessionDep) -> UserRead:
    """Log in with email and password. The browser gets a cookie that lasts 7 days."""

    user = session.scalar(select(User).where(User.email == log_in.email))
    if user is None:
        # No such account. Check the password anyway, against a hash nobody has,
        # so this answer takes as long as a wrong password and gives nothing away.
        verify_password(log_in.password, DUMMY_HASH)
        raise HTTPException(status_code=401, detail=WRONG_LOGIN)
    if not verify_password(log_in.password, user.password_hash):
        raise HTTPException(status_code=401, detail=WRONG_LOGIN)

    set_session_cookie(response, user)
    return to_user_read(user)


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    """Log out: tell the browser to delete the session cookie."""
    response.delete_cookie(
        COOKIE_NAME, httponly=True, samesite="lax", secure=settings.cookie_secure
    )


@router.get(
    "/me",
    responses={401: {"model": ErrorMessage, "description": "Nobody is logged in"}},
)
def me(user: CurrentUser) -> UserRead:
    """The account that's logged in. The page asks this, because it can't read the cookie."""
    return to_user_read(user)
