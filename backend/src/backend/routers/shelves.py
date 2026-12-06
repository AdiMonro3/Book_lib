from collections import defaultdict
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.catalog import ALPHABETICAL
from backend.db import SessionDep
from backend.models import Book, Shelf, ShelfBook, ShelfItem, User
from backend.routers.shelf import BookId
from backend.schemas import ErrorMessage, ShelfIn, ShelfRead
from backend.security import CurrentUser

# Shelves you name yourself, like "Favourites". Each one is a section of your bookshelf:
# every book on it is also one of your saved books (/api/me/shelf).
router = APIRouter(
    prefix="/api/me/shelves",
    tags=["shelves"],
    responses={401: {"model": ErrorMessage, "description": "Nobody is logged in"}},
)

ShelfId = Annotated[int, Path(description="The shelf's id, from GET /api/me/shelves.")]

NOT_FOUND = {
    404: {"model": ErrorMessage, "description": "You have no shelf with this id"}
}
TAKEN = {
    409: {
        "model": ErrorMessage,
        "description": "You already have a shelf with this name",
    }
}


def find_own_shelf(session: Session, user: User, shelf_id: int) -> Shelf:
    """Your shelf with this id. Someone else's gets the same 404 as a missing one."""
    shelf = session.get(Shelf, shelf_id)
    if shelf is None or shelf.user_id != user.id:
        raise HTTPException(status_code=404, detail="Shelf not found")
    return shelf


def check_name_is_free(
    session: Session, user: User, name: str, except_id: int | None = None
) -> None:
    """409 if you already have a shelf with this name, ignoring capitals."""
    statement = select(Shelf.id).where(
        Shelf.user_id == user.id, func.lower(Shelf.name) == name.lower()
    )
    if except_id is not None:
        statement = statement.where(Shelf.id != except_id)
    if session.scalar(statement) is not None:
        raise HTTPException(
            status_code=409, detail=f"You already have a shelf called “{name}”."
        )


def commit_name(session: Session, name: str) -> None:
    """Save a new or changed name. If two requests raced past the check above, the
    unique rule on (user_id, name) refuses the second, and it gets the same 409."""
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409, detail=f"You already have a shelf called “{name}”."
        ) from None


def book_ids_on(session: Session, shelf_id: int) -> list[str]:
    statement = (
        select(ShelfBook.book_id)
        .where(ShelfBook.shelf_id == shelf_id)
        .order_by(ShelfBook.book_id)
    )
    return list(session.scalars(statement))


@router.get("")
def list_shelves(user: CurrentUser, session: SessionDep) -> list[ShelfRead]:
    """Your shelves in alphabetical order, each with the ids of the books on it."""
    shelves = session.scalars(
        select(Shelf)
        .where(Shelf.user_id == user.id)
        .order_by(Shelf.name.collate(ALPHABETICAL), Shelf.id)
    )

    # Every placement of this reader's in one query, then sorted into their shelves.
    placements = session.execute(
        select(ShelfBook.shelf_id, ShelfBook.book_id)
        .where(ShelfBook.user_id == user.id)
        .order_by(ShelfBook.book_id)
    )
    book_ids = defaultdict(list)
    for shelf_id, book_id in placements:
        book_ids[shelf_id].append(book_id)

    return [
        ShelfRead(id=shelf.id, name=shelf.name, book_ids=book_ids[shelf.id])
        for shelf in shelves
    ]


@router.post("", status_code=201, responses=TAKEN)
def create_shelf(
    shelf_in: ShelfIn, user: CurrentUser, session: SessionDep
) -> ShelfRead:
    """Make a new, empty shelf with a name of your choice, like "Favourites"."""
    check_name_is_free(session, user, shelf_in.name)
    shelf = Shelf(user_id=user.id, name=shelf_in.name)
    session.add(shelf)
    commit_name(session, shelf_in.name)
    return ShelfRead(id=shelf.id, name=shelf.name, book_ids=[])


@router.patch("/{shelf_id}", responses={**NOT_FOUND, **TAKEN})
def rename_shelf(
    shelf_id: ShelfId, shelf_in: ShelfIn, user: CurrentUser, session: SessionDep
) -> ShelfRead:
    """Give one of your shelves a new name."""
    shelf = find_own_shelf(session, user, shelf_id)
    check_name_is_free(session, user, shelf_in.name, except_id=shelf.id)
    shelf.name = shelf_in.name
    commit_name(session, shelf_in.name)
    return ShelfRead(
        id=shelf.id, name=shelf.name, book_ids=book_ids_on(session, shelf.id)
    )


@router.delete("/{shelf_id}", status_code=204, responses=NOT_FOUND)
def delete_shelf(shelf_id: ShelfId, user: CurrentUser, session: SessionDep) -> None:
    """Delete one of your shelves. Its books stay on your bookshelf."""
    session.delete(find_own_shelf(session, user, shelf_id))
    session.commit()


@router.put(
    "/{shelf_id}/books/{book_id}",
    status_code=204,
    responses={404: {"model": ErrorMessage, "description": "No such shelf, or book"}},
)
def add_to_shelf(
    shelf_id: ShelfId, book_id: BookId, user: CurrentUser, session: SessionDep
) -> None:
    """Put a book on one of your shelves. It's saved to your bookshelf too, if it
    wasn't already. Putting it on the same shelf twice changes nothing."""
    find_own_shelf(session, user, shelf_id)
    if session.get(Book, book_id) is None:
        raise HTTPException(status_code=404, detail="Book not found")

    # A shelf is a section of your bookshelf, so save the book first. Both inserts
    # skip quietly if the row is already there.
    session.execute(
        insert(ShelfItem)
        .values(user_id=user.id, book_id=book_id)
        .on_conflict_do_nothing()
    )
    session.execute(
        insert(ShelfBook)
        .values(shelf_id=shelf_id, user_id=user.id, book_id=book_id)
        .on_conflict_do_nothing()
    )
    session.commit()


@router.delete("/{shelf_id}/books/{book_id}", status_code=204, responses=NOT_FOUND)
def remove_from_shelf(
    shelf_id: ShelfId, book_id: BookId, user: CurrentUser, session: SessionDep
) -> None:
    """Take a book off one of your shelves. It stays on your bookshelf."""
    find_own_shelf(session, user, shelf_id)
    session.execute(
        delete(ShelfBook).where(
            ShelfBook.shelf_id == shelf_id, ShelfBook.book_id == book_id
        )
    )
    session.commit()
