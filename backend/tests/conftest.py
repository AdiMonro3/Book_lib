"""Shared test setup. pytest runs this file automatically, before any test file.

Every test talks to the shelf_test database, never to your real shelf database.
"""

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from backend.config import BACKEND_DIR, settings
from backend.db import get_session
from backend.main import app
from backend.seed import seed

# Your normal DB_URL with only the database name changed: .../shelf → .../shelf_test
TEST_DB_URL = make_url(settings.db_url).set(database="shelf_test")
test_engine = create_engine(TEST_DB_URL)


def get_test_session():
    with Session(test_engine) as session:
        yield session


# Whenever an endpoint asks for get_session, FastAPI calls get_test_session instead.
app.dependency_overrides[get_session] = get_test_session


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


@pytest.fixture
def db_session():
    """A session on shelf_test, for tests that look at the saved rows themselves."""
    with Session(test_engine) as session:
        yield session
