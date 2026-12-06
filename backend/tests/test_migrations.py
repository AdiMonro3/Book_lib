from alembic import command


def test_migrations_match_the_models(alembic_config):
    """Fails if models.py changed but nobody made a migration for it."""
    command.check(alembic_config)
