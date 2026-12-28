"""The API serving the built website (website.py), as it does once deployed."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.main import app as shelf
from backend.website import website_router


@pytest.fixture
def site(tmp_path) -> TestClient:
    """A tiny built website, served after one API endpoint, like the real app does."""
    built = tmp_path / "dist"
    (built / "assets").mkdir(parents=True)
    (built / "index.html").write_text("<!doctype html><title>Shelf</title>")
    (built / "assets" / "index-4f3a9c1b.js").write_text("console.log('Shelf')")
    (built / "favicon.svg").write_text("<svg></svg>")
    # Next to the website, not in it: must never be served.
    (tmp_path / "secret.txt").write_text("JWT_SECRET=keep-me-safe")

    app = FastAPI()

    @app.get("/api/hello")
    def hello() -> dict:
        return {"hello": "from the API"}

    app.include_router(website_router(built))
    return TestClient(app)


@pytest.mark.parametrize(
    "address", ["/", "/library", "/books/moby-dick/read/3", "/bookshelf?shelf=2"]
)
def test_every_page_address_gets_index_html(site, address):
    response = site.get(address)
    assert response.status_code == 200
    assert "<title>Shelf</title>" in response.text
    # Never kept by the browser without asking, so a new version shows at once.
    assert response.headers["cache-control"] == "no-cache"


def test_head_requests_get_the_headers_only(site):
    response = site.head("/library")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"
    assert response.content == b""


def test_fingerprinted_files_are_kept_for_a_year(site):
    response = site.get("/assets/index-4f3a9c1b.js")
    assert response.text == "console.log('Shelf')"
    assert "javascript" in response.headers["content-type"]
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"


def test_other_files_are_served_but_checked_every_time(site):
    response = site.get("/favicon.svg")
    assert response.headers["content-type"] == "image/svg+xml"
    assert response.headers["cache-control"] == "no-cache"


def test_a_missing_fingerprinted_file_is_a_404_not_a_page(site):
    assert site.get("/assets/index-00000000.js").status_code == 404


def test_the_api_comes_first(site):
    assert site.get("/api/hello").json() == {"hello": "from the API"}
    # An /api address nobody answers is a JSON 404, not the website.
    response = site.get("/api/no-such-thing")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


@pytest.mark.parametrize("address", ["/../secret.txt", "/%2e%2e/secret.txt"])
def test_nothing_outside_the_website_folder_is_served(site, address):
    assert "keep-me-safe" not in site.get(address).text


def test_without_site_dir_the_api_serves_no_website():
    # On your Mac (no SITE_DIR), pages come from Vite, so the API doesn't know them.
    assert TestClient(shelf).get("/library").status_code == 404
