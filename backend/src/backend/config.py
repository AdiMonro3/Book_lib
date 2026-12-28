from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # extra="ignore": skip any other lines in .env (like the password) instead of refusing to start.
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # Read from the DB_URL line in .env.
    db_url: str

    @field_validator("db_url")
    @classmethod
    def use_psycopg(cls, url: str) -> str:
        """Hosts like Neon give URLs that start postgresql:// (or postgres://).
        SQLAlchemy also needs to know which driver to use: postgresql+psycopg://."""
        for start in ("postgresql://", "postgres://"):
            if url.startswith(start):
                return "postgresql+psycopg://" + url.removeprefix(start)
        return url

    # Signs the login tokens: anyone who knows it could log in as anyone.
    # 32+ characters, because PyJWT warns that shorter keys are too easy to guess.
    jwt_secret: str = Field(min_length=32)

    # Only send the login cookie over https. False on your Mac (plain http);
    # set COOKIE_SECURE=true in .env once the site is deployed with https.
    cookie_secure: bool = False

    # The built website (frontend/book_lib/dist). When it's set, the API serves the
    # website too, at the same address. Left out on your Mac, where Vite serves it.
    site_dir: Path | None = None

    # How many proxies in front of the API add the address they saw to X-Forwarded-For.
    # 0 on your Mac (there are none); 1 on Cloud Run. The login limit uses it to find
    # the visitor's real IP address (limits.py).
    trusted_proxies: int = 0

    # The key for Claude's API, from the ANTHROPIC_API_KEY line in .env.
    # SecretStr: if settings are ever printed or logged, the key shows as '**********'.
    # None when there's no such line: the reading companion is then switched off.
    anthropic_api_key: SecretStr | None = None

    # Which Claude model the reading companion uses. Set AI_MODEL in .env to change it.
    ai_model: str = "claude-opus-5-5"

    # How many answers and recaps each reader may ask for in 24 hours. Each one costs money.
    ai_daily_limit: int = 30

    # Where the small "meaning" model (for searching by meaning) is kept once downloaded.
    ai_models_dir: Path = BACKEND_DIR / "models"


settings = Settings()
