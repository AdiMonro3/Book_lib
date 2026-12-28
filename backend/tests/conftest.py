"""Shared test setup. pytest runs this file automatically, before any test file.

Every test talks to the shelf_test database, never to your real shelf database.
"""

import pytest
from alembic import command
from alembic.config import Config
from fakes import WordEmbeddings
from sqlalchemy import create_engine, delete, make_url, text, update
from sqlalchemy.orm import Session

from backend.ai.embeddings import get_embeddings
from backend.config import BACKEND_DIR, settings
from backend.db import get_session
from backend.limits import ACCOUNT_TRIES, ADDRESS_TRIES
from backend.main import app
from backend.models import Book, EpubUpload
from backend.seed import load_json, seed

# Your normal DB_URL with only the database name changed: .../shelf → .../shelf_test
TEST_DB_URL = make_url(settings.db_url).set(database="shelf_test")
test_engine = create_engine(TEST_DB_URL)


def get_test_session():
    with Session(test_engine) as session:
        yield session


# Whenever an endpoint asks for get_session, FastAPI calls get_test_session instead.
app.dependency_overrides[get_session] = get_test_session
# And the reading companion's meaning model is a quick stand-in (tests/fakes.py).
app.dependency_overrides[get_embeddings] = WordEmbeddings


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    """Alembic's settings from alembic.ini, pointed at shelf_test instead of shelf."""
    config = Config(BACKEND_DIR / "alembic.ini")
    config.attributes["db_url"] = TEST_DB_URL
    return config


@pytest.fixture(scope="session", autouse=True)
def fresh_test_database(alembic_config):
    """Once per test run: empty shelf_test completely, run every migration, load the data."""
    with test_engine.begin() as connection:
        # Deletes every table in shelf_test (and only there), whatever state it was in.
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config, "head")
    seed(test_engine)


@pytest.fixture(autouse=True)
def login_limits_start_empty():
    """Every test starts with no wrong passwords counted, wherever the last test left them."""
    ACCOUNT_TRIES.reset()
    ADDRESS_TRIES.reset()


@pytest.fixture
def db_session():
    """A session on shelf_test, for tests that look at the saved rows themselves."""
    with Session(test_engine) as session:
        yield session


# The 12 books in books.json. Tests that publish an EPUB as a new book add others.
SEEDED_BOOKS = [book["id"] for book in load_json("books.json")]


@pytest.fixture
def books_back_as_they_were(db_session):
    """After the test, the library is as books.json has it again: 12 books, with drawn
    covers, no publisher, no text to read and no reading companion, and nobody's uploads.

    The books are shared by every test, and test_books.py expects them as books.json has them.
    """
    yield
    # A test that hit a database error leaves the session needing a rollback first.
    db_session.rollback()
    db_session.execute(delete(EpubUpload))
    # New books go, and with them (ON DELETE CASCADE) their chapters, places and bookmarks.
    db_session.execute(delete(Book).where(Book.id.not_in(SEEDED_BOOKS)))
    db_session.execute(text("DELETE FROM chapter"))
    db_session.execute(text("DELETE FROM reading_progress"))
    db_session.execute(text("DELETE FROM bookmark"))
    db_session.execute(text("DELETE FROM ai_request"))
    db_session.execute(
        update(Book).values(
            cover_url=None,
            publisher_id=None,
            description=None,
            language=None,
            chapter_count=0,
            word_count=0,
            ai_status="none",
            ai_prepared_at=None,
        )
    )
    db_session.commit()
