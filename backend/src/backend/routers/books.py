from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query

from backend.catalog import (
    SortOption,
    count_all_books,
    count_by_genre,
    find_books,
    to_book_read,
)
from backend.db import SessionDep
from backend.models import Book
from backend.schemas import BookList, BookRead, ErrorMessage

router = APIRouter(prefix="/api/books", tags=["books"])


@router.get("")
def list_books(
    session: SessionDep,
    q: Annotated[
        str, Query(description="Search titles, authors and genres, e.g. `austen`.")
    ] = "",
    genres: Annotated[
        str, Query(description="Genre slugs, comma-separated, e.g. `romance,mystery`.")
    ] = "",
    year_from: Annotated[
        int | None, Query(alias="from", description="Earliest year, e.g. `1900`.")
    ] = None,
    year_to: Annotated[
        int | None, Query(alias="to", description="Latest year, e.g. `1949`.")
    ] = None,
    sort: Annotated[
        SortOption, Query(description="The order of the books.")
    ] = SortOption.TITLE_ASC,
) -> BookList:
    """Search, filter and sort the catalog: everything the library page needs.

    - `from` and `to` are both included. If `from` is bigger, the two are swapped.
    - `total` is the size of the whole catalog, for "Showing 3 of 12".
    - `genreCounts` uses every filter **except** `genres`, for the sidebar numbers.
    """
    query = q.strip()
    genre_slugs = [slug for slug in genres.split(",") if slug]

    # Typed the wrong way round (from 1950 to 1900)? Swap them, like the frontend does.
    if year_from is not None and year_to is not None and year_from > year_to:
        year_from, year_to = year_to, year_from

    books = find_books(session, query, genre_slugs, year_from, year_to, sort)

    return BookList(
        books=[to_book_read(book) for book in books],
        total=count_all_books(session),
        genre_counts=count_by_genre(session, query, year_from, year_to),
    )


@router.get(
    "/{book_id}",
    responses={404: {"model": ErrorMessage, "description": "No book has this id"}},
)
def get_book(
    book_id: Annotated[
        str,
        Path(
            description="The book's slug: its title in lowercase, with dashes.",
            openapi_examples={"moby": {"summary": "Moby-Dick", "value": "moby-dick"}},
        ),
    ],
    session: SessionDep,
) -> BookRead:
    """One book, by its id."""
    book = session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    return to_book_read(book)
