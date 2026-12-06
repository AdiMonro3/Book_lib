from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.config import settings
from backend.main import app
from backend.models import User
from backend.security import read_token, verify_password

client = TestClient(app)


def register(name: str, email: str, password: str = "correct horse battery"):
    """Send the sign-up form to the API, the way the Join page will."""
    return client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )


def log_in(email: str, password: str):
    """Send the login form to the API, the way the Log in page will."""
    return client.post("/api/auth/login", json={"email": email, "password": password})


def me_with_cookie(token: str):
    """Ask /me from a fresh browser that holds only this session cookie."""
    browser = TestClient(app, cookies={"shelf_session": token})
    return browser.get("/api/auth/me")


def token_for(
    user_id: int,
    expires_in: timedelta = timedelta(hours=1),
    secret: str = settings.jwt_secret,
) -> str:
    """Make a session token by hand, like create_token does, with any expiry or key."""
    claims = {"sub": str(user_id), "exp": datetime.now(UTC) + expires_in}
    return jwt.encode(claims, secret, algorithm="HS256")


def test_register_creates_an_account():
    response = register("Ada Lovelace", "ada@example.com")
    data = response.json()
    assert response.status_code == 201
    assert data["name"] == "Ada Lovelace"
    assert data["email"] == "ada@example.com"
    # Everyone who joins is a reader. Only the admin command makes publishers.
    assert data["role"] == "reader"
    assert data["isAdmin"] is False
    # Only these keys: no password, and no hash either.
    assert sorted(data) == ["email", "id", "isAdmin", "name", "role"]


def test_the_password_is_saved_only_as_a_hash(db_session):
    register("Mary Shelley", "mary@example.com", password="frankenstein1818")

    query = select(User).where(User.email == "mary@example.com")
    user = db_session.scalars(query).one()
    assert user.password_hash != "frankenstein1818"
    assert user.password_hash.startswith("$argon2id$")
    assert verify_password("frankenstein1818", user.password_hash)
    assert not verify_password("frankenstein1819", user.password_hash)


def test_the_email_is_saved_in_lowercase():
    response = register("Jane Austen", "Jane.Austen@Example.COM")
    assert response.json()["email"] == "jane.austen@example.com"


def test_the_same_email_twice_is_a_conflict():
    assert register("Emily Bronte", "emily@example.com").status_code == 201

    # Different capitals, same address: it's still taken.
    response = register("Someone Else", "EMILY@example.com")
    assert response.status_code == 409
    assert response.json() == {"detail": "An account with this email already exists."}


@pytest.mark.parametrize(
    ("name", "email", "password"),
    [
        pytest.param("Ada", "a1@example.com", "short", id="password too short"),
        pytest.param("Ada", "not-an-email", "long enough", id="not an email"),
        pytest.param("   ", "a2@example.com", "long enough", id="name is only spaces"),
    ],
)
def test_bad_sign_ups_are_rejected(name, email, password):
    assert register(name, email, password).status_code == 422


def test_register_also_logs_you_in():
    response = register("Louisa May Alcott", "louisa@example.com")
    token = response.cookies["shelf_session"]
    assert read_token(token) == response.json()["id"]


def test_log_in_with_the_right_password():
    signed_up = register("George Eliot", "george@example.com", password="middlemarch")
    user_id = signed_up.json()["id"]

    # Any capitals work, because emails are lowercased on the way in.
    response = log_in("George@Example.com", "middlemarch")
    assert response.status_code == 200
    assert response.json()["id"] == user_id
    assert read_token(response.cookies["shelf_session"]) == user_id


def test_the_session_cookie_is_locked_down():
    register("Edith Wharton", "edith@example.com", password="age of innocence")
    cookie = log_in("edith@example.com", "age of innocence").headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Max-Age=604800" in cookie
    assert "Path=/" in cookie


def test_wrong_password_and_unknown_email_get_the_same_answer():
    register("Bram Stoker", "bram@example.com", password="dracula1897")
    wrong_password = log_in("bram@example.com", "dracula1898")
    unknown_email = log_in("nobody@example.com", "dracula1897")

    for response in [wrong_password, unknown_email]:
        assert response.status_code == 401
        assert response.json() == {"detail": "Wrong email or password."}
        assert "shelf_session" not in response.cookies


def test_log_out_deletes_the_cookie():
    register("Oscar Wilde", "oscar@example.com")
    assert "shelf_session" in client.cookies

    response = client.post("/api/auth/logout")
    assert response.status_code == 204
    assert "shelf_session" not in client.cookies


def test_me_shows_who_is_logged_in():
    register("Charlotte Bronte", "charlotte@example.com")

    # The same client, so it sends the cookie that register just set.
    response = client.get("/api/auth/me")
    assert response.status_code == 200
    assert response.json()["name"] == "Charlotte Bronte"
    assert response.json()["email"] == "charlotte@example.com"


def test_me_without_a_valid_cookie_is_401():
    no_cookie = TestClient(app).get("/api/auth/me")
    garbage = me_with_cookie("not-a-token")

    for response in [no_cookie, garbage]:
        assert response.status_code == 401
        assert response.json() == {"detail": "Not logged in."}


def test_me_after_logging_out_is_401():
    register("Anne Bronte", "anne@example.com")
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401


def test_me_rejects_a_token_signed_with_another_key():
    user_id = register("Wilkie Collins", "wilkie@example.com").json()["id"]

    # First prove a hand-made token works, so the 401 below is really about the key.
    assert me_with_cookie(token_for(user_id)).status_code == 200
    assert me_with_cookie(token_for(user_id, secret="x" * 32)).status_code == 401


def test_me_rejects_an_expired_token():
    user_id = register("Ann Radcliffe", "ann@example.com").json()["id"]
    expired = token_for(user_id, expires_in=timedelta(seconds=-1))
    assert me_with_cookie(expired).status_code == 401


def test_me_rejects_a_token_for_a_deleted_account(db_session):
    response = register("Elizabeth Gaskell", "elizabeth@example.com")
    token = response.cookies["shelf_session"]

    db_session.delete(db_session.get(User, response.json()["id"]))
    db_session.commit()
    assert me_with_cookie(token).status_code == 401
