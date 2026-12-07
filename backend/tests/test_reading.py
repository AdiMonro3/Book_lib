"""Reading: a book's contents and chapters, your place in each book, and bookmarks."""

import pytest
from epub_maker import chapter, make_book, tiny_book
from fastapi.testclient import TestClient

from backend.admin import make_admin, publish_epub
from backend.main import app
from backend.reading import excerpt, paragraph_texts

# Publishing adds chapters, so each test puts the library back afterwards.
pytestmark = pytest.mark.usefixtures("books_back_as_they_were")

ALICE = "alices-adventures-in-wonderland"
READING = "/api/me/reading"
BOOKMARKS = "/api/me/bookmarks"

visitor = TestClient(app)


def join(email: str) -> TestClient:
    browser = TestClient(app)
    response = browser.post(
        "/api/auth/register",
        json={"name": "Test Reader", "email": email, "password": "correct horse"},
    )
    assert response.status_code == 201
    return browser


def give_text(db_session, tmp_path, book_id: str, data: bytes) -> None:
    """Publish this EPUB as the text of an existing book, with the admin command."""
    # One admin per test (tmp_path is the test's own folder), made the first time.
    email = f"admin.{tmp_path.name.lower()}@example.com"
    response = TestClient(app).post(
        "/api/auth/register",
        json={"name": "Test Admin", "email": email, "password": "correct horse"},
    )
    assert response.status_code in {201, 409}
    make_admin(db_session, email)
    path = tmp_path / f"{book_id}.epub"
    path.write_bytes(data)
    publish_epub(db_session, str(path), email, book_id=book_id)


@pytest.fixture
def alice(db_session, tmp_path):
    """Alice can be read: 3 chapters of 27 words each."""
    give_text(db_session, tmp_path, ALICE, tiny_book(chapters=3))


# ---- Contents and chapters ----


def test_a_book_without_text():
    response = visitor.get("/api/books/moby-dick/chapters")
    assert response.status_code == 200
    assert response.json()["chapters"] == []
    assert response.json()["book"]["chapterCount"] == 0
    assert visitor.get("/api/books/moby-dick/chapters/1").status_code == 404
    assert visitor.get("/api/books/nope/chapters").status_code == 404


@pytest.mark.usefixtures("alice")
def test_the_contents():
    # Not cached: a book that was just published, or given a new text, shows it at once.
    response = visitor.get(f"/api/books/{ALICE}/chapters")
    assert "cache-control" not in response.headers
    contents = response.json()
    assert contents["book"]["title"] == "Alice’s Adventures in Wonderland"
    assert contents["totalWords"] == 81
    assert contents["chapters"][0] == {
        "position": 1,
        "label": "Chapter I",
        "title": "The I Chapter",
        "part": None,
        "words": 27,
    }
    assert [c["position"] for c in contents["chapters"]] == [1, 2, 3]


@pytest.mark.usefixtures("alice")
def test_one_chapter():
    response = visitor.get(f"/api/books/{ALICE}/chapters/2")
    assert response.status_code == 200
    text = response.json()
    assert text["label"] == "Chapter II"
    assert text["html"].startswith("<p>This is chapter 2.")
    # How far into the book it starts, for "33% of the book".
    assert (text["wordsBefore"], text["totalWords"], text["chapterCount"]) == (
        27,
        81,
        3,
    )
    assert visitor.get(f"/api/books/{ALICE}/chapters/4").status_code == 404
    assert visitor.get(f"/api/books/{ALICE}/chapters/0").status_code == 422


# ---- Your place ----


def test_places_need_a_login():
    assert visitor.get(READING).status_code == 401
    assert (
        visitor.put(
            f"{READING}/{ALICE}", json={"chapter": 1, "paragraph": 0}
        ).status_code
        == 401
    )


@pytest.mark.usefixtures("alice")
def test_saving_and_coming_back_to_your_place():
    reader = join("reader.place@example.com")
    assert reader.get(f"{READING}/{ALICE}").json() is None

    saved = reader.put(f"{READING}/{ALICE}", json={"chapter": 2, "paragraph": 1})
    assert saved.status_code == 200
    assert saved.json()["chapter"] == 2
    # Saving again moves the place: there's one per book.
    reader.put(f"{READING}/{ALICE}", json={"chapter": 3, "paragraph": 2})
    place = reader.get(f"{READING}/{ALICE}").json()
    assert (place["chapter"], place["paragraph"]) == (3, 2)

    started = reader.get(READING).json()
    assert len(started) == 1
    assert started[0]["book"]["id"] == ALICE
    assert started[0]["chapterName"] == "The III Chapter"
    # Chapter 3 starts after 54 of the 81 words.
    assert started[0]["percent"] == 67

    # Someone else's places are their own.
    assert join("reader.other@example.com").get(READING).json() == []

    assert reader.delete(f"{READING}/{ALICE}").status_code == 204
    assert reader.get(READING).json() == []


@pytest.mark.usefixtures("alice")
def test_places_that_are_refused():
    reader = join("reader.refused@example.com")
    response = reader.put(f"{READING}/{ALICE}", json={"chapter": 4, "paragraph": 0})
    assert response.status_code == 422
    assert response.json() == {"detail": "This book has 3 chapters."}
    response = reader.put(f"{READING}/moby-dick", json={"chapter": 1, "paragraph": 0})
    assert response.status_code == 409
    assert (
        reader.put(
            f"{READING}/{ALICE}", json={"chapter": 0, "paragraph": 0}
        ).status_code
        == 422
    )
    assert (
        reader.put(f"{READING}/nope", json={"chapter": 1, "paragraph": 0}).status_code
        == 404
    )


def test_a_place_inside_a_shorter_new_text(db_session, tmp_path, alice):
    reader = join("reader.shorter@example.com")
    reader.put(f"{READING}/{ALICE}", json={"chapter": 3, "paragraph": 2})
    # The text is replaced by one with only 2 chapters: the place moves to the last one.
    give_text(db_session, tmp_path, ALICE, tiny_book(chapters=2))
    place = reader.get(f"{READING}/{ALICE}").json()
    assert (place["chapter"], place["paragraph"]) == (2, 0)
    assert reader.get(READING).json()[0]["chapter"] == 2


# ---- Bookmarks ----


@pytest.mark.usefixtures("alice")
def test_bookmarks():
    reader = join("reader.bookmarks@example.com")
    assert (
        visitor.post(
            BOOKMARKS, json={"bookId": ALICE, "chapter": 1, "paragraph": 0}
        ).status_code
        == 401
    )

    added = reader.post(BOOKMARKS, json={"bookId": ALICE, "chapter": 2, "paragraph": 1})
    assert added.status_code == 201
    bookmark = added.json()
    assert (
        bookmark["excerpt"] == "A second paragraph, so there is something to bookmark."
    )
    assert bookmark["chapterName"] == "The II Chapter"

    # Bookmarking the same paragraph again gives back the same bookmark.
    again = reader.post(BOOKMARKS, json={"bookId": ALICE, "chapter": 2, "paragraph": 1})
    assert again.status_code == 200
    assert again.json()["id"] == bookmark["id"]

    reader.post(BOOKMARKS, json={"bookId": ALICE, "chapter": 1, "paragraph": 2})
    in_order = reader.get(BOOKMARKS, params={"book": ALICE}).json()
    assert [(b["chapter"], b["paragraph"]) for b in in_order] == [(1, 2), (2, 1)]
    newest_first = reader.get(BOOKMARKS).json()
    assert [(b["chapter"], b["paragraph"]) for b in newest_first] == [(1, 2), (2, 1)]

    other = join("reader.notyours@example.com")
    assert other.get(BOOKMARKS).json() == []
    assert other.delete(f"{BOOKMARKS}/{bookmark['id']}").status_code == 404
    assert reader.delete(f"{BOOKMARKS}/{bookmark['id']}").status_code == 204
    assert len(reader.get(BOOKMARKS).json()) == 1


@pytest.mark.usefixtures("alice")
def test_bookmarks_that_are_refused():
    reader = join("reader.badmark@example.com")
    response = reader.post(
        BOOKMARKS, json={"bookId": ALICE, "chapter": 1, "paragraph": 3}
    )
    assert response.status_code == 422
    assert response.json() == {"detail": "That chapter has 3 paragraphs."}
    assert (
        reader.post(
            BOOKMARKS, json={"bookId": ALICE, "chapter": 9, "paragraph": 0}
        ).status_code
        == 404
    )
    assert (
        reader.post(
            BOOKMARKS, json={"bookId": "nope", "chapter": 1, "paragraph": 0}
        ).status_code
        == 404
    )


def test_a_quotes_paragraphs_count_one_by_one(db_session, tmp_path):
    letter = chapter("I", "A Letter", "Before the letter.")
    letter = letter.replace(
        "<p>Before the letter.</p>",
        "<p>Before the letter.</p><blockquote><p>Dear Sir,</p><p>I write.</p></blockquote><p>After.</p>",
    )
    give_text(db_session, tmp_path, "frankenstein", make_book({"one.xhtml": letter}))
    reader = join("reader.letter@example.com")
    response = reader.post(
        BOOKMARKS, json={"bookId": "frankenstein", "chapter": 1, "paragraph": 2}
    )
    assert response.json()["excerpt"] == "I write."


def test_paragraphs_and_excerpts():
    html = (
        "<p>One.</p><blockquote><p>Two.</p><p>Three.</p></blockquote><hr><h2>Four</h2>"
    )
    assert paragraph_texts(html) == ["One.", "Two.", "Three.", "", "Four"]
    long = "word " * 100
    cut = excerpt(long.strip())
    assert len(cut) <= 160
    assert cut.endswith("word…")
