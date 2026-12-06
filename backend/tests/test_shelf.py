"""The bookshelf: which books each reader has saved."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.main import app
from backend.models import ShelfItem, User


def make_reader(db_session, email: str) -> User:
    """Save an account straight into shelf_test. Its password doesn't matter here."""
    user = User(name="Test Reader", email=email, password_hash="not a real hash")
    db_session.add(user)
    db_session.commit()
    return user


def test_saving_a_book_fills_in_the_date(db_session):
    reader = make_reader(db_session, "reader1@example.com")
    db_session.add(ShelfItem(user_id=reader.id, book_id="moby-dick"))
    db_session.commit()

    # The primary key has two parts, so session.get takes both: (user_id, book_id).
    item = db_session.get(ShelfItem, (reader.id, "moby-dick"))
    assert item.added_at is not None


def test_a_book_is_on_a_shelf_only_once(db_session):
    reader = make_reader(db_session, "reader2@example.com")
    db_session.add(ShelfItem(user_id=reader.id, book_id="jane-eyre"))
    db_session.commit()

    db_session.add(ShelfItem(user_id=reader.id, book_id="jane-eyre"))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_only_real_books_can_be_saved(db_session):
    reader = make_reader(db_session, "reader3@example.com")
    db_session.add(ShelfItem(user_id=reader.id, book_id="no-such-book"))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_deleting_an_account_empties_its_shelf(db_session):
    reader = make_reader(db_session, "reader4@example.com")
    reader_id = reader.id
    db_session.add(ShelfItem(user_id=reader_id, book_id="frankenstein"))
    db_session.add(ShelfItem(user_id=reader_id, book_id="little-women"))
    db_session.commit()

    db_session.delete(reader)
    db_session.commit()

    left = db_session.scalars(select(ShelfItem).where(ShelfItem.user_id == reader_id))
    assert list(left) == []


# ---------------------------------------------------------------------------
# The endpoints: /api/me/shelf
# ---------------------------------------------------------------------------


def logged_in_reader(email: str) -> TestClient:
    """A fresh browser that has just joined, so it holds its own login cookie."""
    browser = TestClient(app)
    response = browser.post(
        "/api/auth/register",
        json={
            "name": "Shelf Reader",
            "email": email,
            "password": "correct horse battery",
        },
    )
    assert response.status_code == 201
    return browser


def shelf_ids(browser: TestClient) -> list[str]:
    """The ids of the books on this browser's shelf, in the order the API sends them."""
    response = browser.get("/api/me/shelf")
    assert response.status_code == 200
    return [book["id"] for book in response.json()]


def test_the_shelf_needs_a_login():
    stranger = TestClient(app)
    responses = [
        stranger.get("/api/me/shelf"),
        stranger.put("/api/me/shelf/moby-dick"),
        stranger.delete("/api/me/shelf/moby-dick"),
    ]
    for response in responses:
        assert response.status_code == 401
        assert response.json() == {"detail": "Not logged in."}


def test_a_new_shelf_is_empty():
    assert shelf_ids(logged_in_reader("shelf1@example.com")) == []


def test_a_saved_book_is_on_the_shelf():
    browser = logged_in_reader("shelf2@example.com")
    response = browser.put("/api/me/shelf/moby-dick")
    assert response.status_code == 204
    assert response.content == b""

    # The whole book, in exactly the shape GET /api/books/{book_id} sends.
    assert browser.get("/api/me/shelf").json() == [
        browser.get("/api/books/moby-dick").json()
    ]


def test_the_newest_book_comes_first():
    browser = logged_in_reader("shelf3@example.com")
    for book_id in ["frankenstein", "little-women", "jane-eyre"]:
        browser.put(f"/api/me/shelf/{book_id}")
    assert shelf_ids(browser) == ["jane-eyre", "little-women", "frankenstein"]


def test_saving_a_book_twice_keeps_it_once():
    browser = logged_in_reader("shelf4@example.com")
    assert browser.put("/api/me/shelf/jane-eyre").status_code == 204
    assert browser.put("/api/me/shelf/jane-eyre").status_code == 204
    assert shelf_ids(browser) == ["jane-eyre"]


def test_only_real_books_can_be_saved_through_the_api():
    browser = logged_in_reader("shelf5@example.com")
    response = browser.put("/api/me/shelf/no-such-book")
    assert response.status_code == 404
    assert response.json() == {"detail": "Book not found"}
    assert shelf_ids(browser) == []


def test_removing_a_book():
    browser = logged_in_reader("shelf6@example.com")
    browser.put("/api/me/shelf/frankenstein")
    browser.put("/api/me/shelf/moby-dick")

    response = browser.delete("/api/me/shelf/frankenstein")
    assert response.status_code == 204
    assert shelf_ids(browser) == ["moby-dick"]


def test_removing_a_book_that_is_not_there_is_fine():
    browser = logged_in_reader("shelf7@example.com")
    assert browser.delete("/api/me/shelf/moby-dick").status_code == 204
    assert browser.delete("/api/me/shelf/no-such-book").status_code == 204


def test_each_reader_has_their_own_shelf():
    ada = logged_in_reader("shelf8@example.com")
    mary = logged_in_reader("shelf9@example.com")
    ada.put("/api/me/shelf/moby-dick")
    mary.put("/api/me/shelf/frankenstein")

    assert shelf_ids(ada) == ["moby-dick"]
    assert shelf_ids(mary) == ["frankenstein"]

    # Mary removing Moby-Dick only touches her own shelf, where it never was.
    assert mary.delete("/api/me/shelf/moby-dick").status_code == 204
    assert shelf_ids(ada) == ["moby-dick"]
