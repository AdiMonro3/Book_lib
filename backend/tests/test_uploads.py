"""Books from EPUBs: upload, check and correct, send for review, publish or reject."""

import io

import pytest
from epub_maker import METADATA, chapter, make_book, page, tiny_book
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from backend import uploads
from backend.admin import (
    AdminError,
    give_book,
    make_admin,
    make_publisher,
    publish_epub,
)
from backend.main import app
from backend.models import Book, Chapter, EpubUpload, StoredFile

# Publishing adds books and chapters, so each test puts the library back afterwards.
pytestmark = pytest.mark.usefixtures("books_back_as_they_were")

UPLOADS = "/api/uploads"
REVIEW = "/api/admin/uploads"


def join(email: str, name: str = "Test Account") -> TestClient:
    """A fresh browser that has just joined, so it holds its own login cookie."""
    browser = TestClient(app)
    response = browser.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "correct horse"},
    )
    assert response.status_code == 201
    return browser


def publisher(db_session, email: str, *book_ids: str) -> TestClient:
    browser = join(email, name="Test Publisher")
    make_publisher(db_session, email)
    for book_id in book_ids:
        give_book(db_session, book_id, email)
    return browser


def admin(db_session, email: str) -> TestClient:
    browser = join(email, name="Test Admin")
    make_admin(db_session, email)
    return browser


def cover_image() -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (600, 800), "seagreen").save(output, "PNG")
    return output.getvalue()


def upload(
    browser: TestClient, data: bytes, book_id: str | None = None, name="book.epub"
):
    form = {"bookId": book_id} if book_id else {}
    return browser.post(
        UPLOADS, files={"file": (name, data, "application/epub+zip")}, data=form
    )


def draft(
    browser: TestClient, data: bytes | None = None, book_id: str | None = None
) -> dict:
    response = upload(browser, data or tiny_book(), book_id)
    assert response.status_code == 201, response.text
    return response.json()


def ready(browser: TestClient, upload_id: int, **details) -> dict:
    """Fill in what a new book needs: the year and the genre."""
    fields = {"year": 1924, "genre": "childrens-fiction"} | details
    response = browser.patch(f"{UPLOADS}/{upload_id}", json={"details": fields})
    assert response.status_code == 200, response.text
    return response.json()


# ---- Who may upload ----


def test_logged_out_visitors_and_readers_cannot_upload():
    assert upload(TestClient(app), tiny_book()).status_code == 401
    reader = join("reader.uploads@example.com")
    response = upload(reader, tiny_book())
    assert response.status_code == 403
    assert response.json() == {"detail": "Only publishers and admins can upload books."}
    assert reader.get(UPLOADS).status_code == 403


def test_files_that_are_not_epubs(db_session):
    browser = publisher(db_session, "house.notepub@example.com")
    response = upload(browser, b"Call me Ishmael.")
    assert response.status_code == 422
    assert response.json() == {
        "detail": "That file isn’t an EPUB: it isn’t even a zip file."
    }


def test_epubs_over_the_limit(db_session, monkeypatch):
    monkeypatch.setattr(uploads, "MAX_BYTES", 1_000)
    browser = publisher(db_session, "house.big@example.com")
    response = upload(browser, tiny_book())
    assert response.status_code == 413
    assert response.json() == {"detail": "That EPUB is bigger than 25 MB."}


# ---- The draft ----


def test_an_upload_becomes_a_draft(db_session):
    browser = publisher(db_session, "house.draft@example.com")
    description = "&lt;p&gt;Poems for children, published in 1924.&lt;/p&gt;"
    metadata = (
        METADATA
        + f"<dc:subject>Children's poetry</dc:subject><dc:description>{description}</dc:description>"
    )
    pages = {
        f"chapter-{n}.xhtml": chapter(numeral, f"Poem {n}", f"Line {n}.")
        for n, numeral in [(1, "I"), (2, "II")]
    }
    data = make_book(
        pages,
        [("text/chapter-1.xhtml", "I: Poem 1"), ("text/chapter-2.xhtml", "II: Poem 2")],
        metadata,
        cover_image(),
    )

    created = draft(browser, data)
    assert created["status"] == "draft"
    assert created["book"] is None
    assert created["details"] == {
        "title": "A Tiny Book",
        "author": "Ann Author",
        # Found in the description, and the genre from the subjects: suggestions to check.
        "year": 1924,
        "genre": "childrens-fiction",
        "description": "Poems for children, published in 1924.",
        "language": "en-GB",
        "useCover": True,
        "identifier": "https://example.com/ebooks/tiny-book",
        "subjects": ["Children's poetry"],
        "ebookDate": "2026-01-01T00:00:00Z",
    }
    # The chapters' text isn't in the list: it's previewed one at a time.
    assert created["chapters"] == [
        {
            "position": 1,
            "label": "Chapter I",
            "title": "Poem 1",
            "part": None,
            "words": 2,
            "include": True,
        },
        {
            "position": 2,
            "label": "Chapter II",
            "title": "Poem 2",
            "part": None,
            "words": 2,
            "include": True,
        },
    ]
    assert created["warnings"] == [
        (
            "The year (1924) comes from the EPUB’s description: check it."
            " The EPUB’s own date (2026) is when the ebook was made."
        )
    ]
    assert created["problems"] == []
    assert created["uploader"]["email"] == "house.draft@example.com"

    # The cover is already a Shelf cover, and the EPUB itself is kept, in the database.
    cover = browser.get(created["coverUrl"])
    assert cover.status_code == 200
    assert Image.open(io.BytesIO(cover.content)).size == (390, 490)
    saved = db_session.get(EpubUpload, created["id"])
    kept = db_session.get(StoredFile, saved.file_name)
    assert (kept.data, kept.media_type) == (data, "application/epub+zip")
    assert saved.original_name == "book.epub"

    preview = browser.get(f"{UPLOADS}/{created['id']}/chapters/2")
    assert preview.json()["html"] == "<p>Line 2.</p>"
    assert browser.get(f"{UPLOADS}/{created['id']}/chapters/3").status_code == 404

    listed = browser.get(UPLOADS).json()
    assert [(item["id"], item["title"], item["chapterCount"]) for item in listed] == [
        (created["id"], "A Tiny Book", 2)
    ]


def test_what_a_new_book_still_needs(db_session):
    browser = publisher(db_session, "house.needs@example.com")
    created = draft(browser)
    # Nothing in this EPUB says when it was first published, or its genre.
    assert created["details"]["year"] is None
    assert created["problems"] == [
        "Fill in the year the book was first published.",
        "Choose a genre.",
    ]
    assert "The EPUB has no cover image, so Shelf will draw one." in created["warnings"]


def test_only_its_uploader_and_admins_can_see_it(db_session):
    owner = publisher(db_session, "house.owner@example.com")
    created = draft(owner)
    other = publisher(db_session, "house.other@example.com")
    assert other.get(f"{UPLOADS}/{created['id']}").status_code == 404
    assert other.get(f"{UPLOADS}/{created['id']}/chapters/1").status_code == 404
    assert other.get(UPLOADS).json() == []
    assert (
        admin(db_session, "admin.sees@example.com")
        .get(f"{UPLOADS}/{created['id']}")
        .status_code
        == 200
    )


# ---- Correcting it ----


def test_correcting_the_details_and_chapters(db_session):
    browser = publisher(db_session, "house.correct@example.com")
    created = draft(browser)
    response = browser.patch(
        f"{UPLOADS}/{created['id']}",
        json={
            "details": {
                "title": "  The Tiny Book ",
                "year": 1899,
                "genre": "mystery",
                "description": "",
            },
            "chapters": [
                {"include": False},
                {"include": True, "title": "A Better Title"},
                {"include": True, "title": ""},
            ],
        },
    )
    assert response.status_code == 200
    changed = response.json()
    assert changed["details"]["title"] == "The Tiny Book"
    assert changed["details"]["year"] == 1899
    assert changed["details"]["genre"] == "mystery"
    # An empty box means "none".
    assert changed["details"]["description"] is None
    # Fields that weren't sent stay as they were.
    assert changed["details"]["author"] == "Ann Author"
    assert [(c["include"], c["label"], c["title"]) for c in changed["chapters"]] == [
        (False, "Chapter I", "The I Chapter"),
        (True, "Chapter II", "A Better Title"),
        # It has a label, so it may lose its title.
        (True, "Chapter III", None),
    ]
    assert changed["problems"] == []


def test_corrections_that_are_refused(db_session):
    browser = publisher(db_session, "house.refused@example.com")
    created = draft(browser)
    path = f"{UPLOADS}/{created['id']}"
    response = browser.patch(path, json={"details": {"genre": "poetry"}})
    assert response.status_code == 422
    assert response.json() == {"detail": "No genre has the slug poetry."}
    response = browser.patch(path, json={"chapters": [{"include": True}]})
    assert response.status_code == 422
    assert response.json() == {"detail": "Send one entry for each of the 3 chapters."}
    response = browser.patch(path, json={"chapters": [{"include": False}] * 3})
    assert "Tick at least one chapter." in response.json()["problems"]


def test_a_publisher_adds_text_only_to_their_own_books(db_session):
    browser = publisher(db_session, "house.own@example.com", "moby-dick")
    response = upload(browser, tiny_book(), book_id="frankenstein")
    assert response.status_code == 403
    assert response.json() == {"detail": "You don’t publish Frankenstein."}
    assert upload(browser, tiny_book(), book_id="no-such-book").status_code == 422

    created = draft(browser, book_id="moby-dick")
    assert created["book"] == {
        "id": "moby-dick",
        "title": "Moby-Dick",
        "author": "Herman Melville",
    }
    # An existing book keeps its own title, year and genre: nothing more is needed.
    assert created["problems"] == []
    assert created["details"]["genre"] == "literary-fiction"

    path = f"{UPLOADS}/{created['id']}"
    assert browser.patch(path, json={"bookId": "frankenstein"}).status_code == 403
    response = browser.patch(path, json={"bookId": None})
    assert response.json()["book"] is None


def test_a_book_with_the_same_title_is_suggested(db_session):
    own = publisher(db_session, "house.suggest@example.com", "moby-dick")
    assert draft(own, tiny_book("Moby Dick"))["suggestedBook"]["id"] == "moby-dick"
    # Someone who doesn't publish Moby-Dick isn't offered it.
    other = publisher(db_session, "house.nosuggest@example.com")
    assert draft(other, tiny_book("Moby Dick"))["suggestedBook"] is None


# ---- Review ----


def test_send_reject_correct_and_publish(db_session):
    house = publisher(db_session, "house.flow@example.com")
    boss = admin(db_session, "admin.flow@example.com")
    created = draft(house, tiny_book("When We Were Very Young", cover=cover_image()))
    path = f"{UPLOADS}/{created['id']}"

    # Not ready yet.
    response = house.post(f"{path}/submit")
    assert response.status_code == 422
    assert response.json() == {
        "detail": "It can’t be sent for review yet. Fill in the year the book was first published. Choose a genre."
    }
    ready(house, created["id"])
    submitted = house.post(f"{path}/submit").json()
    assert submitted["status"] == "submitted"
    assert submitted["submittedAt"] is not None

    # Waiting: the publisher can't change it, or send it twice. An admin may correct it.
    assert house.patch(path, json={"details": {"year": 1925}}).status_code == 409
    assert house.post(f"{path}/submit").status_code == 409
    assert house.delete(path).status_code == 409
    assert boss.patch(path, json={"details": {"year": 1924}}).status_code == 200

    # Only admins see the queue.
    assert house.get(REVIEW).status_code == 403
    queue = boss.get(REVIEW).json()
    assert [(item["id"], item["status"]) for item in queue] == [
        (created["id"], "submitted")
    ]

    response = boss.post(f"{REVIEW}/{created['id']}/reject", json={"reason": "  "})
    assert response.status_code == 422
    rejected = boss.post(
        f"{REVIEW}/{created['id']}/reject", json={"reason": "The year is wrong."}
    ).json()
    assert rejected["status"] == "rejected"
    assert rejected["reason"] == "The year is wrong."
    assert rejected["decidedBy"]["email"] == "admin.flow@example.com"
    assert boss.post(f"{REVIEW}/{created['id']}/publish").status_code == 409

    # The publisher corrects it and sends it again; the reason goes.
    ready(house, created["id"], year=1924)
    again = house.post(f"{path}/submit").json()
    assert again["status"] == "submitted"
    assert again["reason"] is None

    published = boss.post(f"{REVIEW}/{created['id']}/publish").json()
    assert published["status"] == "published"
    assert published["book"]["id"] == "when-we-were-very-young"

    # A new book, in the library, published by its uploader, with the EPUB's cover.
    book = house.get("/api/books/when-we-were-very-young").json()
    assert book["year"] == 1924
    assert book["genre"] == "childrens-fiction"
    assert book["chapterCount"] == 3
    assert book["coverUrl"] == created["coverUrl"]
    assert book["cover"]["lines"] == ["WHEN WE", "WERE VERY", "YOUNG"]
    assert house.get("/api/books").json()["total"] == 13
    assert [b["id"] for b in house.get("/api/publisher/books").json()] == [
        "when-we-were-very-young"
    ]

    # Published: nothing more can change.
    assert house.patch(path, json={"details": {"year": 1925}}).status_code == 409
    assert boss.patch(path, json={"details": {"year": 1925}}).status_code == 409
    assert house.delete(path).status_code == 409


def test_publishing_replaces_an_existing_books_text(db_session):
    boss = admin(db_session, "admin.replace@example.com")
    first = draft(boss, tiny_book(chapters=3), book_id="moby-dick")
    boss.post(f"{REVIEW}/{first['id']}/publish")
    assert (
        db_session.scalar(select(Book.chapter_count).where(Book.id == "moby-dick")) == 3
    )

    second = draft(boss, tiny_book(chapters=2), book_id="moby-dick")
    response = boss.post(f"{REVIEW}/{second['id']}/publish")
    assert response.status_code == 200

    book = boss.get("/api/books/moby-dick").json()
    # Still Moby-Dick: only the text changed.
    assert (book["title"], book["year"], book["chapterCount"]) == ("Moby-Dick", 1851, 2)
    # It kept its drawn cover: an existing book only takes the EPUB's cover if asked.
    assert book["coverUrl"] is None
    positions = db_session.scalars(
        select(Chapter.position)
        .where(Chapter.book_id == "moby-dick")
        .order_by(Chapter.position)
    ).all()
    assert positions == [1, 2]


def test_an_admin_publishes_their_own_draft_but_not_someone_elses(db_session):
    boss = admin(db_session, "admin.own@example.com")
    house = publisher(db_session, "house.notsent@example.com")
    theirs = draft(house)
    response = boss.post(f"{REVIEW}/{theirs['id']}/publish")
    assert response.status_code == 409
    assert response.json() == {
        "detail": "Only uploads waiting for review can be published. This one is draft."
    }

    mine = draft(boss, tiny_book("Moby Dick"))
    ready(boss, mine["id"], genre="literary-fiction", year=1851)
    published = boss.post(f"{REVIEW}/{mine['id']}/publish").json()
    # moby-dick is taken, so the new book gets the next free id. An admin's book has no publisher.
    assert published["book"]["id"] == "moby-dick-2"
    assert db_session.get(Book, "moby-dick-2").publisher_id is None


def test_discarding_a_draft_deletes_its_files(db_session):
    house = publisher(db_session, "house.discard@example.com")
    created = draft(house, tiny_book(cover=cover_image()))
    saved = db_session.get(EpubUpload, created["id"])
    names = [saved.file_name, created["coverUrl"].rsplit("/", 1)[1]]
    assert all(db_session.get(StoredFile, name) for name in names)

    assert (
        publisher(db_session, "house.notmine@example.com")
        .delete(f"{UPLOADS}/{created['id']}")
        .status_code
        == 404
    )
    assert house.delete(f"{UPLOADS}/{created['id']}").status_code == 204
    db_session.expire_all()
    assert not any(db_session.get(StoredFile, name) for name in names)
    assert house.get(f"{UPLOADS}/{created['id']}").status_code == 404


def test_new_book_covers_fit():
    assert uploads.cover_lines("A Portrait of the Artist as a Young Man") == [
        "A PORTRAIT",
        "OF THE",
        "ARTIST AS A",
        "YOUNG MAN",
    ]
    assert uploads.title_size(["FRANKENSTEIN"]) == 18
    assert uploads.title_size(["JANE", "EYRE"]) == 25
    assert uploads.slugify("A Room of One’s Own") == "a-room-of-ones-own"
    assert uploads.slugify("Les Misérables") == "les-miserables"
    assert uploads.slugify("???") == "book"


# ---- The admin command ----


def test_the_publish_epub_command(db_session, tmp_path):
    join("admin.command@example.com")
    path = tmp_path / "tiny.epub"
    path.write_bytes(tiny_book("A Command Book"))

    with pytest.raises(AdminError, match="isn't an admin"):
        publish_epub(db_session, str(path), "admin.command@example.com")
    make_admin(db_session, "admin.command@example.com")

    # Without a year and genre, it stops with a draft to finish.
    with pytest.raises(
        AdminError, match=r"Saved as draft \d+, but it can't be published yet"
    ):
        publish_epub(db_session, str(path), "admin.command@example.com")

    message = publish_epub(
        db_session, str(path), "admin.command@example.com", year=1900, genre="essays"
    )
    assert message == (
        "Published A Command Book: 3 chapters, 81 words. Read it at /books/a-command-book/read"
    )
    message = publish_epub(
        db_session, str(path), "admin.command@example.com", book_id="little-women"
    )
    assert message.startswith("Published Little Women: 3 chapters")
    with pytest.raises(AdminError, match="There's no file at"):
        publish_epub(db_session, "/no/such.epub", "admin.command@example.com")
    with pytest.raises(AdminError, match="isn’t even a zip file"):
        path.write_bytes(b"not a zip")
        publish_epub(db_session, str(path), "admin.command@example.com")


def test_a_damaged_page_is_not_a_server_error(db_session):
    house = publisher(db_session, "house.damaged@example.com")
    # A byte that isn't UTF-8 in a page is replaced, not a crash.
    broken = page("<h2>Chapter I</h2><p>Cafe</p>").encode().replace(b"Cafe", b"Caf\xe9")
    response = upload(house, make_book({"one.xhtml": broken}))
    assert response.status_code == 201
    preview = house.get(f"{UPLOADS}/{response.json()['id']}/chapters/1").json()
    assert preview["html"] == "<p>Caf\ufffd</p>"
