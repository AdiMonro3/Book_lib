from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, Response
from sqlalchemy import delete, select

from backend.db import SessionDep
from backend.models import Bookmark, Chapter
from backend.reading import chapter_name, excerpt, paragraph_texts
from backend.routers.books import find_book
from backend.schemas import BookmarkIn, BookmarkRead, ErrorMessage
from backend.security import CurrentUser

# Paragraphs you saved, to come back to. Only yours: who you are comes from the login cookie.
router = APIRouter(
    prefix="/api/me/bookmarks",
    tags=["reading"],
    responses={401: {"model": ErrorMessage, "description": "Nobody is logged in"}},
)


def to_read(bookmark: Bookmark, chapter: Chapter | None) -> BookmarkRead:
    return BookmarkRead(
        id=bookmark.id,
        book_id=bookmark.book_id,
        chapter=bookmark.chapter,
        paragraph=bookmark.paragraph,
        excerpt=bookmark.excerpt,
        chapter_name=chapter_name(chapter)
        if chapter
        else f"Chapter {bookmark.chapter}",
        created_at=bookmark.created_at,
    )


@router.get("")
def list_bookmarks(
    user: CurrentUser,
    session: SessionDep,
    book: Annotated[
        str | None,
        Query(
            description="Only this book's bookmarks, in reading order, e.g. `moby-dick`."
        ),
    ] = None,
) -> list[BookmarkRead]:
    """Your bookmarks: the newest first, or one book's in reading order."""
    statement = select(Bookmark, Chapter).outerjoin(
        Chapter,
        (Chapter.book_id == Bookmark.book_id) & (Chapter.position == Bookmark.chapter),
    )
    statement = statement.where(Bookmark.user_id == user.id)
    if book:
        statement = statement.where(Bookmark.book_id == book).order_by(
            Bookmark.chapter, Bookmark.paragraph
        )
    else:
        statement = statement.order_by(Bookmark.created_at.desc(), Bookmark.id.desc())
    return [
        to_read(bookmark, chapter) for bookmark, chapter in session.execute(statement)
    ]


@router.post(
    "",
    status_code=201,
    responses={
        200: {"model": BookmarkRead, "description": "It was already bookmarked"},
        404: {"model": ErrorMessage, "description": "No such book or chapter"},
        422: {"model": ErrorMessage, "description": "No such paragraph"},
    },
)
def add_bookmark(
    bookmark_in: BookmarkIn, user: CurrentUser, session: SessionDep, response: Response
) -> BookmarkRead:
    """Bookmark a paragraph. Bookmarking it again gives back the same bookmark (200)."""
    book = find_book(session, bookmark_in.book_id)
    chapter = session.get(Chapter, (book.id, bookmark_in.chapter))
    if chapter is None:
        raise HTTPException(status_code=404, detail="Chapter not found")

    existing = session.scalar(
        select(Bookmark).where(
            Bookmark.user_id == user.id,
            Bookmark.book_id == book.id,
            Bookmark.chapter == chapter.position,
            Bookmark.paragraph == bookmark_in.paragraph,
        )
    )
    if existing is not None:
        response.status_code = 200
        return to_read(existing, chapter)

    paragraphs = paragraph_texts(chapter.html)
    if bookmark_in.paragraph >= len(paragraphs):
        raise HTTPException(
            status_code=422,
            detail=f"That chapter has {len(paragraphs)} paragraphs.",
        )
    bookmark = Bookmark(
        user_id=user.id,
        book_id=book.id,
        chapter=chapter.position,
        paragraph=bookmark_in.paragraph,
        excerpt=excerpt(paragraphs[bookmark_in.paragraph]),
    )
    session.add(bookmark)
    session.commit()
    return to_read(bookmark, chapter)


@router.delete(
    "/{bookmark_id}",
    status_code=204,
    responses={
        404: {"model": ErrorMessage, "description": "No bookmark of yours has this id"}
    },
)
def remove_bookmark(
    bookmark_id: Annotated[int, Path(description="The bookmark's id, from the list.")],
    user: CurrentUser,
    session: SessionDep,
) -> None:
    """Remove one of your bookmarks."""
    deleted = session.execute(
        delete(Bookmark).where(Bookmark.id == bookmark_id, Bookmark.user_id == user.id)
    ).rowcount
    if not deleted:
        raise HTTPException(status_code=404, detail="Bookmark not found")
    session.commit()
