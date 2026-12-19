from fastapi.testclient import TestClient

from backend.main import app
from backend.seed import load_json

client = TestClient(app)


def book_ids(params: dict) -> list[str]:
    """Return the IDs of the books returned by /api/books with these query params."""
    response = client.get("/api/books", params=params)
    assert response.status_code == 200

    data = response.json()
    books = data["books"]
    list_book_ids = []
    for book in books:
        list_book_ids.append(book["id"])

    return list_book_ids


def test_no_filters_returns_all_12_books_with_counts():
    response = client.get("/api/books")
    data = response.json()
    assert response.status_code == 200
    assert len(data["books"]) == 12
    assert data["total"] == 12
    assert data["genreCounts"] == {
        "literary-fiction": 4,
        "romance": 2,
        "childrens-fiction": 3,
        "mystery": 1,
        "essays": 1,
        "horror": 1,
    }


def test_search_austen_finds_pride_and_prejudice():
    assert book_ids({"q": "austen"}) == ["pride-and-prejudice"]


def test_search_ignores_capitals_and_spaces():
    assert book_ids({"q": "  AUSTEN  "}) == ["pride-and-prejudice"]


def test_search_matches_genre_names():
    assert len(book_ids({"q": "fiction"})) == 7


def test_romance_genre_finds_two_books():
    assert book_ids({"genres": "romance"}) == ["jane-eyre", "pride-and-prejudice"]


def test_romance_before_1900_still_finds_two_books():
    assert book_ids({"genres": "romance", "to": 1899}) == [
        "jane-eyre",
        "pride-and-prejudice",
    ]


def test_years_1900_to_1949_finds_five_books():
    assert len(book_ids({"from": 1900, "to": 1949})) == 5


def test_reversed_year_range_is_swapped():
    assert book_ids({"from": 1930, "to": 1900}) == book_ids({"from": 1900, "to": 1930})


def test_sort_newest_first():
    assert book_ids({"sort": "year-desc"})[0] == "a-room-of-ones-own"


def test_default_sort_is_title_a_to_z():
    ids = book_ids({})
    assert ids[0] == "a-portrait-of-the-artist-as-a-young-man"
    assert ids[-1] == "the-secret-garden"


def test_poetry_finds_nothing():
    assert book_ids({"q": "poetry"}) == []


def test_genre_counts_ignore_the_genre_filter():
    data = client.get("/api/books", params={"genres": "romance"}).json()
    assert data["genreCounts"]["literary-fiction"] == 4


def test_bad_sort_is_rejected():
    assert client.get("/api/books", params={"sort": "banana"}).status_code == 422


def test_bad_year_is_rejected():
    assert client.get("/api/books", params={"from": "abc"}).status_code == 422


def test_get_one_book_uses_camel_case():
    response = client.get("/api/books/moby-dick")
    book = response.json()
    assert response.status_code == 200
    assert book["coverUrl"] is None
    assert book["cover"]["titleSize"] == 25


def test_missing_book_is_404():
    response = client.get("/api/books/nope")
    assert response.status_code == 404
    assert response.json() == {"detail": "Book not found"}


def test_every_book_matches_books_json():
    """The database gives back exactly what books.json holds, plus coverUrl, the default
    titleSize, no text to read yet (description and chapterCount), and no companion."""
    api_books = {book["id"]: book for book in client.get("/api/books").json()["books"]}
    for book in load_json("books.json"):
        expected_cover = {
            **book["cover"],
            "titleSize": book["cover"].get("titleSize", 25),
        }
        assert api_books[book["id"]] == {
            **book,
            "coverUrl": None,
            "cover": expected_cover,
            "description": None,
            "chapterCount": 0,
            "aiReady": False,
        }
