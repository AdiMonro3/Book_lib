from fastapi import APIRouter
from sqlalchemy import select

from backend.db import SessionDep
from backend.models import Genre
from backend.schemas import GenreRead

router = APIRouter(prefix="/api/genres", tags=["genres"])


@router.get("")
def list_genres(session: SessionDep) -> list[GenreRead]:
    """Every genre, in the order the library sidebar shows them."""

    genres = session.scalars(select(Genre).order_by(Genre.position))
    return [GenreRead(slug=genre.slug, label=genre.label) for genre in genres]
