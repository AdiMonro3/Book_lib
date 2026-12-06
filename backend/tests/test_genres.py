from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_genres_come_in_sidebar_order():
    response = client.get("/api/genres")
    slugs = [genre["slug"] for genre in response.json()]
    assert response.status_code == 200
    assert slugs == [
        "literary-fiction",
        "romance",
        "childrens-fiction",
        "mystery",
        "essays",
        "horror",
    ]


def test_each_genre_has_a_slug_and_a_label():
    assert client.get("/api/genres").json()[1] == {
        "slug": "romance",
        "label": "Romance",
    }
