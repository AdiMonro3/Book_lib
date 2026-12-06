from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile
from sqlalchemy import select

from backend.catalog import ALPHABETICAL, to_book_read
from backend.covers import delete_cover, make_cover, read_upload, save_cover
from backend.db import SessionDep
from backend.models import Book, User
from backend.routers.shelf import BookId
from backend.schemas import BookRead, ErrorMessage
from backend.security import CurrentPublisher

# For publisher accounts only (CurrentPublisher): 401 if nobody is logged in, 403 for readers.
# An account becomes a publisher, and is given its books, with the admin command (admin.py).
router = APIRouter(
    prefix="/api/publisher/books",
    tags=["publisher"],
    responses={
        401: {"model": ErrorMessage, "description": "Nobody is logged in"},
        403: {
            "model": ErrorMessage,
            "description": "Not a publisher, or not this book's publisher",
        },
    },
)


def find_own_book(session: SessionDep, publisher: User, book_id: str) -> Book:
    """The book, if this publisher publishes it. 404 if there's no such book, 403 if it isn't theirs."""
    book = session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    if book.publisher_id != publisher.id:
        raise HTTPException(status_code=403, detail="You don’t publish this book.")
    return book


@router.get("")
def list_published_books(
    publisher: CurrentPublisher, session: SessionDep
) -> list[BookRead]:
    """The books you publish, alphabetically: the ones you may upload covers for."""
    statement = (
        select(Book)
        .where(Book.publisher_id == publisher.id)
        .order_by(Book.title.collate(ALPHABETICAL), Book.id)
    )
    return [to_book_read(book) for book in session.scalars(statement)]


@router.put(
    "/{book_id}/cover",
    responses={
        404: {"model": ErrorMessage, "description": "No book has this id"},
        413: {"model": ErrorMessage, "description": "Over 5 MB, or over 50 megapixels"},
        415: {"model": ErrorMessage, "description": "Not a JPEG, PNG or WebP image"},
    },
)
def upload_cover(
    book_id: BookId,
    file: Annotated[
        UploadFile, File(description="A JPEG, PNG or WebP image, up to 5 MB.")
    ],
    publisher: CurrentPublisher,
    session: SessionDep,
) -> BookRead:
    """Upload a new cover for one of your books. It replaces the drawn cover everywhere.

    The image is cropped from the middle to the cover's shape and saved at 390 × 490
    pixels as WebP. Uploading again replaces the old cover.
    """
    book = find_own_book(session, publisher, book_id)

    # Check and convert the image first: if it's no good, nothing has changed.
    cover = make_cover(read_upload(file.file))

    old_url = book.cover_url
    new_url = save_cover(book.id, cover)
    book.cover_url = new_url
    try:
        session.commit()
    except Exception:
        # The database didn't save the new URL, so nothing points at the new file.
        delete_cover(new_url)
        raise

    # Saved: the old file isn't needed any more.
    delete_cover(old_url)
    return to_book_read(book)


@router.delete(
    "/{book_id}/cover",
    responses={404: {"model": ErrorMessage, "description": "No book has this id"}},
)
def remove_cover(
    book_id: BookId, publisher: CurrentPublisher, session: SessionDep
) -> BookRead:
    """Remove your book's uploaded cover, so the site draws one again."""
    book = find_own_book(session, publisher, book_id)

    old_url = book.cover_url
    book.cover_url = None
    session.commit()

    delete_cover(old_url)
    return to_book_read(book)
