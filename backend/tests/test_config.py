"""Settings read from .env (config.py)."""

import pytest

from backend.config import Settings

SECRET = "x" * 32


@pytest.mark.parametrize(
    ("given", "used"),
    [
        # As Neon (and most hosts) give it: the driver is added.
        (
            "postgresql://shelf:pw@ep-cool-name.eu-central-1.aws.neon.tech/neondb?sslmode=require",
            "postgresql+psycopg://shelf:pw@ep-cool-name.eu-central-1.aws.neon.tech/neondb?sslmode=require",
        ),
        ("postgres://me@localhost/shelf", "postgresql+psycopg://me@localhost/shelf"),
        # Already right: left alone.
        (
            "postgresql+psycopg://me@localhost:5432/shelf",
            "postgresql+psycopg://me@localhost:5432/shelf",
        ),
    ],
)
def test_database_urls_work_as_hosts_give_them(given, used):
    assert Settings(db_url=given, jwt_secret=SECRET).db_url == used
