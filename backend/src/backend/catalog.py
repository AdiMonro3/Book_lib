"""Searching, filtering, sorting and counting books, as SQL queries.

The same rules as the frontend's src/lib/catalog.js, but now PostgreSQL does the work.
"""

from enum import StrEnum

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from backend.models import Book, Genre
from backend.schemas import BookRead, CoverStyle


class SortOption(StrEnum):
    TITLE_ASC = "title-asc"
    TITLE_DESC = "title-desc"
    AUTHOR_ASC = "author-asc"
    YEAR_ASC = "year-asc"
    YEAR_DESC = "year-desc"


# ICU's alphabetical rules, the same ones the browser's localeCompare uses.
ALPHABETICAL = "und-x-icu"

# What to ORDER BY for each option. Book.id comes last to break ties, so the order never changes.
SORT_ORDER = {
    SortOption.TITLE_ASC: [Book.title.collate(ALPHABETICAL), Book.id],
    SortOption.TITLE_DESC: [Book.title.collate(ALPHABETICAL).desc(), Book.id],
    SortOption.AUTHOR_ASC: [Book.author.collate(ALPHABETICAL), Book.id],
    SortOption.YEAR_ASC: [Book.year, Book.id],
    SortOption.YEAR_DESC: [Book.year.desc(), Book.id],
}


def search_conditions(
    query: str, year_from: int | None, year_to: int | None
) -> list[ColumnElement[bool]]:
    """The WHERE rules for the search box and the year range: every filter except genres."""
    conditions = []
    if query:
        conditions.append(
            or_(
                Book.title.icontains(query, autoescape=True),
                Book.author.icontains(query, autoescape=True),
                Genre.label.icontains(query, autoescape=True),
            )
        )
    if year_from is not None:
        conditions.append(Book.year >= year_from)
    if year_to is not None:
        conditions.append(Book.year <= year_to)
    return conditions


def find_books(
    session: Session,
    query: str,
    genres: list[str],
    year_from: int | None,
    year_to: int | None,
    sort: SortOption,
) -> list[Book]:
    """The books for the grid: every filter applied, then sorted."""
    statement = (
        select(Book).join(Genre).where(*search_conditions(query, year_from, year_to))
    )
    if genres:
        statement = statement.where(Book.genre_slug.in_(genres))
    statement = statement.order_by(*SORT_ORDER[sort])
    return list(session.scalars(statement))


def count_by_genre(
    session: Session, query: str, year_from: int | None, year_to: int | None
) -> dict[str, int]:
    """{"literary-fiction": 4, "romance": 2, ...} for the sidebar: every filter EXCEPT genres."""
    statement = (
        select(Book.genre_slug, func.count())
        .join(Genre)
        .where(*search_conditions(query, year_from, year_to))
        .group_by(Book.genre_slug)
    )
    return {slug: count for slug, count in session.execute(statement)}


def count_all_books(session: Session) -> int:
    """How many books the whole catalog has, for "Showing 3 of 12"."""
    return session.scalar(select(func.count()).select_from(Book))


def to_book_read(book: Book) -> BookRead:
    """A row from the book table → the JSON shape the frontend expects, with a nested "cover"."""
    return BookRead(
        id=book.id,
        title=book.title,
        author=book.author,
        genre=book.genre_slug,
        year=book.year,
        cover_url=book.cover_url,
        cover=CoverStyle(
            bg=book.cover_bg,
            ink=book.cover_ink,
            lines=book.cover_lines,
            title_size=book.cover_title_size,
        ),
        description=book.description,
        chapter_count=book.chapter_count,
        ai_ready=book.ai_status == "ready",
    )
