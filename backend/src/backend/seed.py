"""Load data/genres.json and data/books.json into PostgreSQL.

The tables must exist first, so run the migrations before this:  uv run alembic upgrade head
Then run it from the backend/ folder:  uv run python -m backend.seed
It's safe to run again: rows that already exist are updated, not copied.
"""

import json
from pathlib import Path

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from backend import db
from backend.models import Book, Genre

# seed.py lives in backend/src/backend/, so parents[2] is the backend/ folder.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def load_json(name: str) -> list[dict]:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def seed(engine: Engine) -> None:
    with Session(engine) as session:
        # 1. Genres first, because every book points at a genre.
        for position, genre in enumerate(load_json("genres.json")):
            session.merge(
                Genre(slug=genre["slug"], label=genre["label"], position=position)
            )

        # 2. Books. The JSON's nested "cover" becomes flat cover_... columns.
        for book in load_json("books.json"):
            cover = book["cover"]
            session.merge(
                Book(
                    id=book["id"],
                    title=book["title"],
                    author=book["author"],
                    genre_slug=book["genre"],
                    year=book["year"],
                    cover_bg=cover["bg"],
                    cover_ink=cover["ink"],
                    cover_lines=cover["lines"],
                    cover_title_size=cover.get("titleSize", 25),
                )
            )

        # 3. Save everything at once. If anything above failed, nothing is saved.
        session.commit()

        genre_count = session.scalar(select(func.count()).select_from(Genre))
        book_count = session.scalar(select(func.count()).select_from(Book))

    print(f"Seeded {genre_count} genres and {book_count} books.")


if __name__ == "__main__":
    seed(db.engine)
