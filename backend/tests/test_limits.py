"""Limits for the open internet (limits.py): wrong passwords, request sizes, safety headers."""

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from backend.config import settings
from backend.limits import AttemptLimiter, RequestSizeLimit, client_ip
from backend.main import app

LOGIN = "/api/auth/login"
PASSWORD = "correct horse"


def join(email: str) -> None:
    response = TestClient(app).post(
        "/api/auth/register",
        json={"name": "Limited", "email": email, "password": PASSWORD},
    )
    assert response.status_code == 201


def log_in(browser: TestClient, email: str, password: str):
    return browser.post(LOGIN, json={"email": email, "password": password})


class FakeClock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_the_limiter_counts_inside_a_sliding_window():
    clock = FakeClock()
    limiter = AttemptLimiter(limit=3, window=60, clock=clock)
    for _ in range(3):
        assert limiter.seconds_to_wait("a") == 0
        limiter.failed("a")
        clock.now += 10
    # 3 attempts at 1000, 1010 and 1020; it's 1030: wait until the first is 60 s old.
    assert limiter.seconds_to_wait("a") == 30
    # Other keys have their own counts.
    assert limiter.seconds_to_wait("b") == 0
    clock.now = 1060
    assert limiter.seconds_to_wait("a") == 0
    limiter.forget("a")
    assert limiter.attempts == {}


def test_five_wrong_passwords_then_wait(db_session):
    join("guessed@example.com")
    browser = TestClient(app)
    for _ in range(5):
        assert log_in(browser, "guessed@example.com", "wrong").status_code == 401

    # Now even the right password waits: otherwise the 6th guess could still be tried.
    response = log_in(browser, "guessed@example.com", PASSWORD)
    assert response.status_code == 429
    assert response.json()["detail"] == (
        "Too many wrong passwords. Wait 15 minutes and try again."
    )
    assert 0 < int(response.headers["retry-after"]) <= 15 * 60

    # Another account from the same address is still fine.
    join("other@example.com")
    assert log_in(browser, "other@example.com", PASSWORD).status_code == 200


def test_the_right_password_starts_the_count_again(db_session):
    join("forgetful@example.com")
    browser = TestClient(app)
    for _ in range(4):
        log_in(browser, "forgetful@example.com", "wrong")
    assert log_in(browser, "forgetful@example.com", PASSWORD).status_code == 200
    for _ in range(4):
        assert log_in(browser, "forgetful@example.com", "wrong").status_code == 401


def test_accounts_that_dont_exist_count_too(db_session):
    browser = TestClient(app)
    for _ in range(5):
        assert log_in(browser, "nobody@example.com", "wrong").status_code == 401
    assert log_in(browser, "nobody@example.com", "wrong").status_code == 429


def test_fifty_wrong_passwords_from_one_address_stop_every_account(db_session):
    browser = TestClient(app)
    for number in range(50):
        log_in(browser, f"spray{number}@example.com", "wrong")
    assert log_in(browser, "spray-new@example.com", "wrong").status_code == 429


@pytest.fixture
def behind_one_proxy():
    settings.trusted_proxies = 1
    yield
    settings.trusted_proxies = 0


def request_with(forwarded: str | None) -> Request:
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded else []
    return Request({"type": "http", "headers": headers, "client": ("10.0.0.1", 5000)})


def test_without_proxies_the_address_is_who_connected():
    assert client_ip(request_with("203.0.113.9")) == "10.0.0.1"


def test_behind_a_proxy_the_address_is_the_one_it_added(behind_one_proxy):
    assert client_ip(request_with("203.0.113.9")) == "203.0.113.9"
    # The visitor typed the first address themselves: only the proxy's last one counts.
    assert client_ip(request_with("1.2.3.4, 203.0.113.9")) == "203.0.113.9"
    # No header at all: fall back to whoever connected.
    assert client_ip(request_with(None)) == "10.0.0.1"


def small_app() -> TestClient:
    """An app that takes at most 10 bytes, to test the size limit without 26 MB."""
    tiny = FastAPI()

    @tiny.post("/echo")
    async def echo(request: Request) -> dict:
        return {"size": len(await request.body())}

    tiny.add_middleware(RequestSizeLimit, max_bytes=10)
    return TestClient(tiny)


def test_requests_over_the_size_limit_are_refused_unread():
    client = small_app()
    assert client.post("/echo", content=b"x" * 10).json() == {"size": 10}
    response = client.post("/echo", content=b"x" * 11)
    assert response.status_code == 413
    assert response.json() == {"detail": "That's too big to send: the most is 25 MB."}


def test_the_real_app_refuses_a_huge_upload_before_reading_it():
    response = TestClient(app).post(
        "/api/uploads", headers={"content-length": str(30 * 1024 * 1024)}
    )
    assert response.status_code == 413


def test_every_answer_has_the_safety_headers():
    response = TestClient(app).get("/api/genres")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
