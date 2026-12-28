"""Publishers and covers: who may upload one, what happens to the image, and where it's kept."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.admin import give_book, make_publisher, make_reader
from backend.covers import MAX_BYTES, save_cover
from backend.main import app
from backend.models import Book, StoredFile, User
from backend.seed import seed

# Every test here changes covers or publishers, so each one puts the books back afterwards.
pytestmark = pytest.mark.usefixtures("books_back_as_they_were")

NOT_AN_IMAGE = {"detail": "That file isn’t a JPEG, PNG or WebP image we can open."}

RED, GREEN, BLUE, WHITE = (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255)


def join(email: str) -> TestClient:
    """A fresh browser that has just joined, so it holds its own login cookie."""
    browser = TestClient(app)
    response = browser.post(
        "/api/auth/register",
        json={"name": "Test Publisher", "email": email, "password": "correct horse"},
    )
    assert response.status_code == 201
    return browser


def publisher_of(db_session, email: str, *book_ids: str) -> TestClient:
    """A logged-in publisher of these books, set up with the admin commands."""
    browser = join(email)
    make_publisher(db_session, email)
    for book_id in book_ids:
        give_book(db_session, book_id, email)
    return browser


def to_bytes(picture: Image.Image, fmt: str = "PNG", **options) -> bytes:
    """An image file, made in memory instead of on disk."""
    output = io.BytesIO()
    picture.save(output, fmt, **options)
    return output.getvalue()


def image(fmt: str = "PNG", size=(600, 800), color="tomato", mode="RGB") -> bytes:
    """A one-colour image file."""
    return to_bytes(Image.new(mode, size, color), fmt)


def upload(browser: TestClient, book_id: str, data: bytes):
    return browser.put(
        f"/api/publisher/books/{book_id}/cover",
        files={"file": ("cover.png", data, "image/png")},
    )


def uploaded_cover(browser: TestClient, book_id: str, data: bytes) -> Image.Image:
    """Upload an image, then download the cover the API made from it."""
    response = upload(browser, book_id, data)
    assert response.status_code == 200
    download = browser.get(response.json()["coverUrl"])
    assert download.status_code == 200
    return Image.open(io.BytesIO(download.content))


def looks_like(pixel, colour) -> bool:
    """WebP changes colours very slightly, so compare them roughly."""
    return all(abs(a - b) < 40 for a, b in zip(pixel, colour, strict=True))


def test_logged_out_visitors_get_401():
    browser = TestClient(app)
    assert browser.get("/api/publisher/books").status_code == 401
    assert upload(browser, "moby-dick", image()).status_code == 401


def test_readers_get_403():
    reader = join("just.a.reader@example.com")
    response = reader.get("/api/publisher/books")
    assert response.status_code == 403
    assert response.json() == {"detail": "Only publishers can do this."}
    assert upload(reader, "moby-dick", image()).status_code == 403
    assert reader.delete("/api/publisher/books/moby-dick/cover").status_code == 403


def test_the_account_says_whether_it_is_a_publisher(db_session):
    browser = join("becoming@example.com")
    assert browser.get("/api/auth/me").json()["role"] == "reader"

    make_publisher(db_session, "becoming@example.com")
    assert browser.get("/api/auth/me").json()["role"] == "publisher"


def test_a_publisher_sees_only_their_own_books_alphabetically(db_session):
    browser = publisher_of(
        db_session, "penguin@example.com", "moby-dick", "frankenstein", "jane-eyre"
    )
    publisher_of(db_session, "other.house@example.com", "little-women")

    response = browser.get("/api/publisher/books")
    assert response.status_code == 200
    assert [book["id"] for book in response.json()] == [
        "frankenstein",
        "jane-eyre",
        "moby-dick",
    ]


def test_a_new_publisher_has_no_books_yet(db_session):
    browser = publisher_of(db_session, "new.house@example.com")
    assert browser.get("/api/publisher/books").json() == []


def test_uploading_a_cover(db_session):
    browser = publisher_of(db_session, "uploader@example.com", "moby-dick")

    response = upload(browser, "moby-dick", image())
    assert response.status_code == 200
    url = response.json()["coverUrl"]
    assert url.startswith("/api/covers/moby-dick-")
    assert url.endswith(".webp")

    # The whole catalog shows it now, to everyone: the book's page and the library.
    visitor = TestClient(app)
    assert visitor.get("/api/books/moby-dick").json()["coverUrl"] == url
    library = visitor.get("/api/books").json()["books"]
    assert {book["id"]: book["coverUrl"] for book in library}["moby-dick"] == url

    # Anyone can download it, and browsers may keep it, because it never changes.
    download = visitor.get(url)
    assert download.status_code == 200
    assert download.headers["content-type"] == "image/webp"
    assert "immutable" in download.headers["cache-control"]
    cover = Image.open(io.BytesIO(download.content))
    assert cover.format == "WEBP"
    assert cover.size == (390, 490)


def test_covers_are_kept_in_the_database(db_session):
    browser = publisher_of(db_session, "kept@example.com", "moby-dick")
    url = upload(browser, "moby-dick", image()).json()["coverUrl"]

    # One row in stored_file, named like the URL, holding exactly what's served.
    stored = db_session.get(StoredFile, url.removeprefix("/api/covers/"))
    assert stored.media_type == "image/webp"
    assert stored.data == browser.get(url).content


def test_a_cover_is_only_kept_once_it_is_committed(db_session):
    url = save_cover(db_session, "moby-dick", b"pretend this is a picture")
    # Something went wrong before the commit, so everything since the last one is undone.
    db_session.rollback()
    assert TestClient(app).get(url).status_code == 404


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_jpeg_png_and_webp_are_all_accepted(db_session, fmt):
    browser = publisher_of(db_session, f"{fmt.lower()}.house@example.com", "jane-eyre")
    assert uploaded_cover(browser, "jane-eyre", image(fmt)).size == (390, 490)


def test_a_wide_image_is_cropped_from_the_middle_not_squashed(db_session):
    browser = publisher_of(db_session, "wide@example.com", "frankenstein")
    # Red, green and blue stripes side by side. The cover's shape fits inside the green one.
    stripes = Image.new("RGB", (1500, 500), RED)
    stripes.paste(GREEN, (500, 0, 1000, 500))
    stripes.paste(BLUE, (1000, 0, 1500, 500))

    cover = uploaded_cover(browser, "frankenstein", to_bytes(stripes))
    for corner in [(2, 2), (387, 2), (2, 487), (387, 487)]:
        assert looks_like(cover.getpixel(corner), GREEN)


def test_a_sideways_phone_photo_is_turned_upright(db_session):
    browser = publisher_of(db_session, "phone@example.com", "little-women")
    # Saved sideways, red on the left and blue on the right, with a note (EXIF
    # orientation 6) saying "turn me 90° clockwise". Upright, red is on top.
    sideways = Image.new("RGB", (980, 780), RED)
    sideways.paste(BLUE, (490, 0, 980, 780))
    exif = Image.Exif()
    exif[0x0112] = 6

    cover = uploaded_cover(
        browser, "little-women", to_bytes(sideways, "JPEG", exif=exif)
    )
    assert looks_like(cover.getpixel((300, 20)), RED)
    assert looks_like(cover.getpixel((100, 470)), BLUE)


def test_transparent_parts_become_white(db_session):
    browser = publisher_of(db_session, "see.through@example.com", "the-secret-garden")
    clear = image("PNG", mode="RGBA", color=(0, 0, 0, 0))

    cover = uploaded_cover(browser, "the-secret-garden", clear)
    assert looks_like(cover.getpixel((10, 10)), WHITE)


def test_uploading_again_replaces_the_old_cover(db_session):
    browser = publisher_of(db_session, "second.go@example.com", "moby-dick")
    first = upload(browser, "moby-dick", image(color="red")).json()["coverUrl"]
    second = upload(browser, "moby-dick", image(color="blue")).json()["coverUrl"]

    # A new name, so browsers that kept the first cover fetch the new one.
    assert second != first
    assert browser.get(second).status_code == 200
    # The old one is deleted.
    assert browser.get(first).status_code == 404
    assert db_session.get(StoredFile, first.removeprefix("/api/covers/")) is None


def test_removing_a_cover_brings_back_the_drawn_one(db_session):
    browser = publisher_of(db_session, "changed.mind@example.com", "jane-eyre")
    url = upload(browser, "jane-eyre", image()).json()["coverUrl"]

    response = browser.delete("/api/publisher/books/jane-eyre/cover")
    assert response.status_code == 200
    assert response.json()["coverUrl"] is None
    assert browser.get("/api/books/jane-eyre").json()["coverUrl"] is None
    # The image is gone too.
    assert browser.get(url).status_code == 404
    assert db_session.get(StoredFile, url.removeprefix("/api/covers/")) is None


@pytest.mark.parametrize(
    ("kind", "data"),
    [
        ("text", b"Call me Ishmael."),
        ("gif", image("GIF")),
        # Random noise doesn't compress, so 200 bytes is only the start of the picture.
        ("cut-off png", to_bytes(Image.effect_noise((300, 300), 64))[:200]),
    ],
)
def test_files_that_are_not_jpeg_png_or_webp_are_refused(db_session, kind, data):
    email = f"{kind.replace(' ', '.')}@example.com"
    browser = publisher_of(db_session, email, "frankenstein")

    response = upload(browser, "frankenstein", data)
    assert response.status_code == 415
    assert response.json() == NOT_AN_IMAGE
    # Nothing changed.
    assert browser.get("/api/books/frankenstein").json()["coverUrl"] is None


def test_a_file_over_5_mb_is_refused(db_session):
    browser = publisher_of(db_session, "big.file@example.com", "frankenstein")
    response = upload(browser, "frankenstein", b"x" * (MAX_BYTES + 1))
    assert response.status_code == 413
    assert response.json() == {"detail": "That image is bigger than 5 MB."}


def test_a_picture_over_50_megapixels_is_refused(db_session):
    browser = publisher_of(db_session, "huge@example.com", "frankenstein")
    # 8000 × 8000 black-and-white pixels: a tiny file, but 64 megapixels to open.
    data = image("PNG", size=(8000, 8000), mode="1", color=0)
    assert len(data) < MAX_BYTES

    response = upload(browser, "frankenstein", data)
    assert response.status_code == 413
    assert response.json() == {"detail": "That image has more than 50 megapixels."}


def test_only_the_books_own_publisher_may_change_its_cover(db_session):
    publisher_of(db_session, "owner@example.com", "moby-dick")
    rival = publisher_of(db_session, "rival@example.com", "jane-eyre")

    response = upload(rival, "moby-dick", image())
    assert response.status_code == 403
    assert response.json() == {"detail": "You don’t publish this book."}
    assert rival.delete("/api/publisher/books/moby-dick/cover").status_code == 403


def test_an_unknown_book_is_a_404(db_session):
    browser = publisher_of(db_session, "no.book@example.com")
    response = upload(browser, "no-such-book", image())
    assert response.status_code == 404
    assert response.json() == {"detail": "Book not found"}


def test_a_publisher_made_a_reader_again_can_no_longer_upload(db_session):
    browser = publisher_of(db_session, "demoted@example.com", "little-women")

    message = make_reader(db_session, "demoted@example.com")
    assert message == (
        "demoted@example.com is now a reader. 1 book no longer has a publisher."
    )
    assert upload(browser, "little-women", image()).status_code == 403
    assert db_session.get(Book, "little-women").publisher_id is None


@pytest.mark.parametrize(
    "name", ["moby-dick-12345678.webp", ".env", "..%2F.env", "moby-dick.webp"]
)
def test_cover_urls_reach_only_cover_files(name):
    response = TestClient(app).get(f"/api/covers/{name}")
    assert response.status_code == 404


def test_deleting_a_publishers_account_keeps_their_books(db_session):
    publisher_of(db_session, "leaving@example.com", "moby-dick")
    publisher = db_session.scalar(
        select(User).where(User.email == "leaving@example.com")
    )
    db_session.delete(publisher)
    db_session.commit()

    book = db_session.get(Book, "moby-dick")
    assert book is not None
    assert book.publisher_id is None


def test_the_database_refuses_an_unknown_role(db_session):
    db_session.add(
        User(name="Nobody", email="admin@example.com", password_hash="x", role="admin")
    )
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_seeding_again_keeps_covers_and_publishers(db_session):
    browser = publisher_of(db_session, "seed.check@example.com", "frankenstein")
    url = upload(browser, "frankenstein", image()).json()["coverUrl"]

    seed(db_session.get_bind())

    book = db_session.get(Book, "frankenstein")
    assert book.cover_url == url
    assert book.publisher_id is not None
