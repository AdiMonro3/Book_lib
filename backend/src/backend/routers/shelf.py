from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from backend.catalog import to_book_read
from backend.db import SessionDep
from backend.models import Book, ShelfItem
from backend.schemas import BookRead, ErrorMessage
from backend.security import CurrentUser

# "me": whose shelf it is comes from the login cookie (CurrentUser), never from the URL,
# so nobody can read or change someone else's shelf. Every endpoint here needs a login.
router = APIRouter(
    prefix="/api/me/shelf",
    tags=["shelf"],
    responses={401: {"model": ErrorMessage, "description": "Nobody is logged in"}},
)

BookId = Annotated[
    str,
    Path(
        description="The book's slug: its title in lowercase, with dashes.",
        openapi_examples={"moby": {"summary": "Moby-Dick", "value": "moby-dick"}},
    ),
]


@router.get("")
def list_shelf(user: CurrentUser, session: SessionDep) -> list[BookRead]:
    """The books on your shelf, the most recently saved first."""
    statement = (
        select(Book)
        .join(ShelfItem)
        .where(ShelfItem.user_id == user.id)
        .order_by(ShelfItem.added_at.desc(), Book.id)
    )
    return [to_book_read(book) for book in session.scalars(statement)]


@router.put(
    "/{book_id}",
    status_code=204,
    responses={404: {"model": ErrorMessage, "description": "No book has this id"}},
)
def save_book(book_id: BookId, user: CurrentUser, session: SessionDep) -> None:
    """Put a book on your shelf. Saving a book that's already there changes nothing."""
    if session.get(Book, book_id) is None:
        raise HTTPException(status_code=404, detail="Book not found")

    # ON CONFLICT DO NOTHING: if this reader already saved this book, skip it quietly.
    # One statement, so even two clicks at the same moment can't save it twice.
    statement = (
        insert(ShelfItem)
        .values(user_id=user.id, book_id=book_id)
        .on_conflict_do_nothing()
    )
    session.execute(statement)
    session.commit()


@router.delete("/{book_id}", status_code=204)
def remove_book(book_id: BookId, user: CurrentUser, session: SessionDep) -> None:
    """Take a book off your bookshelf, and so off every shelf you put it on.
    Removing a book that isn't there changes nothing."""
    statement = delete(ShelfItem).where(
        ShelfItem.user_id == user.id, ShelfItem.book_id == book_id
    )
    session.execute(statement)
    session.commit()
