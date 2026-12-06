"""Shelves you name yourself, like "Favourites": sections of your bookshelf."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from backend.main import app
from backend.models import Shelf, ShelfBook, ShelfItem, User


def logged_in_reader(email: str) -> TestClient:
    """A fresh browser that has just joined, so it holds its own login cookie."""
    browser = TestClient(app)
    response = browser.post(
        "/api/auth/register",
        json={
            "name": "Shelf Maker",
            "email": email,
            "password": "correct horse battery",
        },
    )
    assert response.status_code == 201
    return browser


def make_shelf(browser: TestClient, name: str) -> int:
    """Create a shelf and return its id."""
    response = browser.post("/api/me/shelves", json={"name": name})
    assert response.status_code == 201
    return response.json()["id"]


def shelves(browser: TestClient) -> dict[str, list[str]]:
    """{shelf name: [book ids]}, in the order the API lists the shelves."""
    response = browser.get("/api/me/shelves")
    assert response.status_code == 200
    return {shelf["name"]: shelf["bookIds"] for shelf in response.json()}


def saved_ids(browser: TestClient) -> list[str]:
    """The ids of the books on this browser's bookshelf."""
    return [book["id"] for book in browser.get("/api/me/shelf").json()]


def test_shelves_need_a_login():
    stranger = TestClient(app)
    responses = [
        stranger.get("/api/me/shelves"),
        stranger.post("/api/me/shelves", json={"name": "Favourites"}),
        stranger.patch("/api/me/shelves/1", json={"name": "Favourites"}),
        stranger.delete("/api/me/shelves/1"),
        stranger.put("/api/me/shelves/1/books/moby-dick"),
        stranger.delete("/api/me/shelves/1/books/moby-dick"),
    ]
    for response in responses:
        assert response.status_code == 401


def test_creating_a_shelf():
    browser = logged_in_reader("maker1@example.com")
    response = browser.post("/api/me/shelves", json={"name": "  Favourites  "})
    assert response.status_code == 201

    # The spaces around the name are trimmed.
    shelf = response.json()
    assert shelf == {"id": shelf["id"], "name": "Favourites", "bookIds": []}
    assert browser.get("/api/me/shelves").json() == [shelf]


def test_shelves_come_in_alphabetical_order():
    browser = logged_in_reader("maker2@example.com")
    for name in ["To read", "favourites", "Autumn"]:
        make_shelf(browser, name)
    # Capitals don't change the order, just like the library's title sort.
    assert list(shelves(browser)) == ["Autumn", "favourites", "To read"]


@pytest.mark.parametrize(
    "name",
    [
        pytest.param("", id="empty"),
        pytest.param("   ", id="only spaces"),
        pytest.param("x" * 41, id="longer than 40 characters"),
    ],
)
def test_bad_shelf_names_are_rejected(name):
    browser = logged_in_reader(f"maker-bad-{len(name)}@example.com")
    assert browser.post("/api/me/shelves", json={"name": name}).status_code == 422


def test_shelf_names_are_unique_per_reader_ignoring_capitals():
    ada = logged_in_reader("maker3@example.com")
    make_shelf(ada, "Fiction")

    response = ada.post("/api/me/shelves", json={"name": "fiction"})
    assert response.status_code == 409
    assert response.json() == {"detail": "You already have a shelf called “fiction”."}

    # Someone else can have a "Fiction" shelf of their own.
    mary = logged_in_reader("maker4@example.com")
    assert mary.post("/api/me/shelves", json={"name": "Fiction"}).status_code == 201


def test_putting_a_book_on_a_shelf_saves_it_too():
    browser = logged_in_reader("maker5@example.com")
    horror = make_shelf(browser, "Horror")

    response = browser.put(f"/api/me/shelves/{horror}/books/frankenstein")
    assert response.status_code == 204
    assert shelves(browser) == {"Horror": ["frankenstein"]}
    assert saved_ids(browser) == ["frankenstein"]


def test_a_book_can_be_on_several_shelves():
    browser = logged_in_reader("maker6@example.com")
    for name in ["Favourites", "Sea stories"]:
        shelf_id = make_shelf(browser, name)
        browser.put(f"/api/me/shelves/{shelf_id}/books/moby-dick")

    assert shelves(browser) == {
        "Favourites": ["moby-dick"],
        "Sea stories": ["moby-dick"],
    }
    # Still one book on the bookshelf, in two of its sections.
    assert saved_ids(browser) == ["moby-dick"]


def test_putting_a_book_on_a_shelf_twice_keeps_it_once():
    browser = logged_in_reader("maker7@example.com")
    shelf_id = make_shelf(browser, "Favourites")
    for _ in range(2):
        assert (
            browser.put(f"/api/me/shelves/{shelf_id}/books/jane-eyre").status_code
            == 204
        )
    assert shelves(browser) == {"Favourites": ["jane-eyre"]}


def test_an_unknown_book_or_shelf_is_404():
    browser = logged_in_reader("maker8@example.com")
    shelf_id = make_shelf(browser, "Favourites")

    no_book = browser.put(f"/api/me/shelves/{shelf_id}/books/no-such-book")
    assert no_book.status_code == 404
    assert no_book.json() == {"detail": "Book not found"}

    no_shelf = browser.put("/api/me/shelves/999999/books/moby-dick")
    assert no_shelf.status_code == 404
    assert no_shelf.json() == {"detail": "Shelf not found"}
    assert saved_ids(browser) == []


def test_taking_a_book_off_a_shelf_keeps_it_saved():
    browser = logged_in_reader("maker9@example.com")
    shelf_id = make_shelf(browser, "Favourites")
    browser.put(f"/api/me/shelves/{shelf_id}/books/little-women")

    response = browser.delete(f"/api/me/shelves/{shelf_id}/books/little-women")
    assert response.status_code == 204
    assert shelves(browser) == {"Favourites": []}
    assert saved_ids(browser) == ["little-women"]


def test_removing_a_book_from_the_bookshelf_takes_it_off_every_shelf():
    browser = logged_in_reader("maker10@example.com")
    for name in ["Favourites", "Sea stories"]:
        shelf_id = make_shelf(browser, name)
        browser.put(f"/api/me/shelves/{shelf_id}/books/moby-dick")

    browser.delete("/api/me/shelf/moby-dick")
    assert shelves(browser) == {"Favourites": [], "Sea stories": []}


def test_renaming_a_shelf():
    browser = logged_in_reader("maker11@example.com")
    shelf_id = make_shelf(browser, "Scary")
    make_shelf(browser, "Favourites")
    browser.put(f"/api/me/shelves/{shelf_id}/books/frankenstein")

    response = browser.patch(f"/api/me/shelves/{shelf_id}", json={"name": "Horror"})
    assert response.status_code == 200
    assert response.json() == {
        "id": shelf_id,
        "name": "Horror",
        "bookIds": ["frankenstein"],
    }

    # Another shelf's name is taken, but changing only the capitals of its own is fine.
    taken = browser.patch(f"/api/me/shelves/{shelf_id}", json={"name": "favourites"})
    assert taken.status_code == 409
    same = browser.patch(f"/api/me/shelves/{shelf_id}", json={"name": "HORROR"})
    assert same.status_code == 200
    assert list(shelves(browser)) == ["Favourites", "HORROR"]


def test_deleting_a_shelf_keeps_its_books_saved():
    browser = logged_in_reader("maker12@example.com")
    shelf_id = make_shelf(browser, "Favourites")
    browser.put(f"/api/me/shelves/{shelf_id}/books/the-great-gatsby")

    assert browser.delete(f"/api/me/shelves/{shelf_id}").status_code == 204
    assert shelves(browser) == {}
    assert saved_ids(browser) == ["the-great-gatsby"]
    assert browser.delete(f"/api/me/shelves/{shelf_id}").status_code == 404


def test_other_readers_shelves_are_off_limits():
    ada = logged_in_reader("maker13@example.com")
    shelf_id = make_shelf(ada, "Favourites")
    ada.put(f"/api/me/shelves/{shelf_id}/books/moby-dick")

    mary = logged_in_reader("maker14@example.com")
    responses = [
        mary.patch(f"/api/me/shelves/{shelf_id}", json={"name": "Mine now"}),
        mary.delete(f"/api/me/shelves/{shelf_id}"),
        mary.put(f"/api/me/shelves/{shelf_id}/books/jane-eyre"),
        mary.delete(f"/api/me/shelves/{shelf_id}/books/moby-dick"),
    ]
    # The same answer as a shelf that doesn't exist, so ids give nothing away.
    for response in responses:
        assert response.status_code == 404
        assert response.json() == {"detail": "Shelf not found"}
    assert shelves(ada) == {"Favourites": ["moby-dick"]}
    assert shelves(mary) == {}


# ---------------------------------------------------------------------------
# The rules PostgreSQL itself enforces, even if an endpoint had a bug
# ---------------------------------------------------------------------------


def make_reader(db_session, email: str) -> User:
    user = User(name="Test Reader", email=email, password_hash="not a real hash")
    db_session.add(user)
    db_session.commit()
    return user


def test_the_database_refuses_a_book_that_is_not_saved(db_session):
    reader = make_reader(db_session, "maker-db1@example.com")
    shelf = Shelf(user_id=reader.id, name="Favourites")
    db_session.add(shelf)
    db_session.commit()

    db_session.add(ShelfBook(shelf_id=shelf.id, user_id=reader.id, book_id="moby-dick"))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_the_database_refuses_someone_elses_shelf(db_session):
    ada = make_reader(db_session, "maker-db2@example.com")
    mary = make_reader(db_session, "maker-db3@example.com")
    adas_shelf = Shelf(user_id=ada.id, name="Favourites")
    db_session.add_all([adas_shelf, ShelfItem(user_id=mary.id, book_id="moby-dick")])
    db_session.commit()

    # Mary's saved book, on Ada's shelf.
    db_session.add(
        ShelfBook(shelf_id=adas_shelf.id, user_id=mary.id, book_id="moby-dick")
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
