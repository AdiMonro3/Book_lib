from fastapi import APIRouter, HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert

from backend.catalog import to_book_read
from backend.db import SessionDep
from backend.models import Book, Chapter, ReadingProgress
from backend.reading import chapter_name
from backend.routers.books import BookId, find_book
from backend.schemas import ContinueReading, ErrorMessage, PlaceIn, ReadingPlace
from backend.security import CurrentUser

# Your place in each book, so the reading room opens where you stopped, on any device.
# (Logged out, the reading room keeps it in the browser instead.)
router = APIRouter(
    prefix="/api/me/reading",
    tags=["reading"],
    responses={401: {"model": ErrorMessage, "description": "Nobody is logged in"}},
)

# How many books "Continue reading" lists.
MOST = 20


def to_place(progress: ReadingProgress) -> ReadingPlace:
    return ReadingPlace(
        book_id=progress.book_id,
        chapter=progress.chapter,
        paragraph=progress.paragraph,
        updated_at=progress.updated_at,
    )


@router.get("")
def continue_reading(user: CurrentUser, session: SessionDep) -> list[ContinueReading]:
    """The books you've started, the most recently read first."""
    rows = session.execute(
        select(ReadingProgress, Book)
        .join(Book)
        .where(ReadingProgress.user_id == user.id, Book.chapter_count > 0)
        .order_by(ReadingProgress.updated_at.desc())
        .limit(MOST)
    )
    books = []
    for progress, book in rows:
        # The book's text may have been replaced by a shorter one since.
        position = min(progress.chapter, book.chapter_count)
        chapter = session.get(Chapter, (book.id, position))
        percent = (
            round(100 * chapter.words_before / book.word_count)
            if book.word_count
            else 0
        )
        books.append(
            ContinueReading(
                book=to_book_read(book),
                chapter=position,
                paragraph=progress.paragraph if position == progress.chapter else 0,
                chapter_name=chapter_name(chapter),
                percent=percent,
                updated_at=progress.updated_at,
            )
        )
    return books


@router.get(
    "/{book_id}",
    responses={404: {"model": ErrorMessage, "description": "No book has this id"}},
)
def my_place(
    book_id: BookId, user: CurrentUser, session: SessionDep
) -> ReadingPlace | None:
    """Where you stopped in this book, or `null` if you haven't started it."""
    book = find_book(session, book_id)
    progress = session.get(ReadingProgress, (user.id, book.id))
    if progress is None or book.chapter_count == 0:
        return None
    if progress.chapter > book.chapter_count:
        progress.chapter, progress.paragraph = book.chapter_count, 0
    return to_place(progress)


@router.put(
    "/{book_id}",
    responses={
        404: {"model": ErrorMessage, "description": "No book has this id"},
        409: {"model": ErrorMessage, "description": "The book can't be read yet"},
        422: {"model": ErrorMessage, "description": "No such chapter"},
    },
)
def save_place(
    book_id: BookId, place: PlaceIn, user: CurrentUser, session: SessionDep
) -> ReadingPlace:
    """Save where you are in this book. The reading room sends it as you read."""
    book = find_book(session, book_id)
    if book.chapter_count == 0:
        raise HTTPException(status_code=409, detail="This book can’t be read yet.")
    if place.chapter > book.chapter_count:
        raise HTTPException(
            status_code=422, detail=f"This book has {book.chapter_count} chapters."
        )
    # Insert, or update the row that's already there: one statement, so two tabs saving
    # at the same moment can't clash.
    statement = insert(ReadingProgress).values(
        user_id=user.id,
        book_id=book.id,
        chapter=place.chapter,
        paragraph=place.paragraph,
    )
    statement = statement.on_conflict_do_update(
        index_elements=[ReadingProgress.user_id, ReadingProgress.book_id],
        set_={
            "chapter": statement.excluded.chapter,
            "paragraph": statement.excluded.paragraph,
            "updated_at": func.now(),
        },
    )
    session.execute(statement)
    session.commit()
    return to_place(session.get(ReadingProgress, (user.id, book.id)))


@router.delete("/{book_id}", status_code=204)
def forget_place(book_id: BookId, user: CurrentUser, session: SessionDep) -> None:
    """Forget where you were in this book: it leaves "Continue reading"."""
    session.execute(
        delete(ReadingProgress).where(
            ReadingProgress.user_id == user.id, ReadingProgress.book_id == book_id
        )
    )
    session.commit()
