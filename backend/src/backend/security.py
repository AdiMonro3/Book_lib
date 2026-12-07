"""Passwords, login tokens, and finding out who's logged in."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Cookie, Depends, HTTPException
from pwdlib import PasswordHash

from backend.config import settings
from backend.db import SessionDep
from backend.models import User

# Argon2, with the settings pwdlib recommends today.
password_hash = PasswordHash.recommended()

# How long a login lasts before you have to log in again.
SESSION_LENGTH = timedelta(days=7)

# The browser keeps the login token in a cookie with this name.
COOKIE_NAME = "shelf_session"

NOT_LOGGED_IN = "Not logged in."


def hash_password(password: str) -> str:
    """Return an Argon2 hash of the password. It's different every time, because of the salt."""
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    """True if this password is the one that was hashed."""
    return password_hash.verify(password, hashed)


# The hash of a password no account has. Login checks against it when the email is
# unknown, so a wrong email takes as long as a wrong password.
DUMMY_HASH = hash_password("no account has this password")


def create_token(user_id: int) -> str:
    """A signed token that says "this is user <user_id>". It expires after SESSION_LENGTH."""
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "iat": now, "exp": now + SESSION_LENGTH}
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


def read_token(token: str) -> int | None:
    """The user id inside a token, or None if it was changed, forged or has expired."""
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
    except jwt.InvalidTokenError:
        return None
    return int(claims["sub"])


# The session cookie's value, or None if the browser didn't send one.
SessionCookie = Annotated[
    str | None,
    Cookie(alias=COOKIE_NAME, description="The login token from login or register."),
]


def get_current_user(session: SessionDep, token: SessionCookie = None) -> User:
    """The logged-in user, found from the session cookie. Answers 401 if there isn't one."""

    # No cookie at all, or a token that was changed, forged or has expired.
    user_id = read_token(token) if token else None
    if user_id is None:
        raise HTTPException(status_code=401, detail=NOT_LOGGED_IN)

    # The token is genuine, but the account may have been deleted since.
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail=NOT_LOGGED_IN)
    return user


# Add a `user: CurrentUser` parameter to any endpoint, and only logged-in people get in.
CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_publisher(user: CurrentUser) -> User:
    """The logged-in user, if they're a publisher. Answers 403 for everyone else."""
    if user.role != "publisher":
        raise HTTPException(status_code=403, detail="Only publishers can do this.")
    return user


# Like CurrentUser, but only publishers get in: 401 if nobody is logged in, 403 for readers.
CurrentPublisher = Annotated[User, Depends(get_current_publisher)]


def get_current_admin(user: CurrentUser) -> User:
    """The logged-in user, if they're an admin. Answers 403 for everyone else."""
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Only admins can do this.")
    return user


# Like CurrentUser, but only admins get in: 401 if nobody is logged in, 403 for the rest.
CurrentAdmin = Annotated[User, Depends(get_current_admin)]


def get_current_uploader(user: CurrentUser) -> User:
    """The logged-in user, if they may upload books: publishers and admins. 403 for the rest."""
    if user.role != "publisher" and not user.is_admin:
        raise HTTPException(
            status_code=403, detail="Only publishers and admins can upload books."
        )
    return user


# Like CurrentUser, but only publishers and admins get in.
CurrentUploader = Annotated[User, Depends(get_current_uploader)]
