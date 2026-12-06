"""Alembic runs this file for every command: it connects to the database and runs migrations."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from backend.config import settings
from backend.models import Base

config = context.config

# Use the [loggers] settings at the bottom of alembic.ini.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# The tables as models.py describes them. --autogenerate compares the database to this.
target_metadata = Base.metadata

# The tests hand in their own database. Everyone else gets DB_URL from .env.
db_url = config.attributes.get("db_url", settings.db_url)


def run_migrations_offline() -> None:
    """--sql mode: print the SQL instead of running it."""
    context.configure(url=db_url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Normal mode: connect to the database and run the migrations."""
    engine = create_engine(db_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
