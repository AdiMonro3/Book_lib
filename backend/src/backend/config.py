from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # extra="ignore": skip any other lines in .env (like the password) instead of refusing to start.
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # Read from the DB_URL line in .env.
    db_url: str

    # Signs the login tokens: anyone who knows it could log in as anyone.
    # 32+ characters, because PyJWT warns that shorter keys are too easy to guess.
    jwt_secret: str = Field(min_length=32)

    # Only send the login cookie over https. False on your Mac (plain http);
    # set COOKIE_SECURE=true in .env once the site is deployed with https.
    cookie_secure: bool = False

    # Where uploaded files (the covers) are kept: backend/uploads/, which git ignores.
    # Set UPLOADS_DIR in .env to keep them somewhere else.
    uploads_dir: Path = BACKEND_DIR / "uploads"


settings = Settings()
