from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.applications import (
    pending_application,
    requested_books,
    to_application_read,
)
from backend.catalog import ALPHABETICAL
from backend.db import SessionDep
from backend.models import ApplicationBook, Book, PublisherApplication
from backend.schemas import ApplicationIn, ApplicationRead, BookChoice, ErrorMessage
from backend.security import CurrentUser

# Becoming a publisher, from the applicant's side: apply, see how it's going, withdraw.
# "me": always the logged-in reader's own application. Admins decide on the /api/admin side.
router = APIRouter(
    prefix="/api/me/publisher-application",
    tags=["applications"],
    responses={401: {"model": ErrorMessage, "description": "Nobody is logged in"}},
)

ALREADY_WAITING = "You already have an application waiting for review."


@router.get("")
def my_application(user: CurrentUser, session: SessionDep) -> ApplicationRead | None:
    """Your latest application and how it's going, or `null` if you've never applied.

    `status` is `pending` (waiting for an admin), `approved` or `rejected` (with a `reason`).
    """
    application = session.scalar(
        select(PublisherApplication)
        .where(PublisherApplication.user_id == user.id)
        .order_by(
            PublisherApplication.created_at.desc(), PublisherApplication.id.desc()
        )
    )
    if application is None:
        return None
    books = requested_books(session, [application.id])
    return to_application_read(application, books[application.id])


@router.get("/books")
def books_to_choose_from(user: CurrentUser, session: SessionDep) -> list[BookChoice]:
    """Every book, alphabetically, for the application form.

    `available` is false for a book that already has a publisher: those can't be asked for.
    """
    books = session.scalars(select(Book).order_by(Book.title.collate(ALPHABETICAL)))
    return [
        BookChoice(
            id=book.id,
            title=book.title,
            author=book.author,
            year=book.year,
            available=book.publisher_id is None,
        )
        for book in books
    ]


@router.post(
    "",
    status_code=201,
    responses={
        409: {
            "model": ErrorMessage,
            "description": "Already a publisher, already waiting, or a book is taken",
        },
        422: {"model": ErrorMessage, "description": "A field is missing or invalid"},
    },
)
def apply(
    application_in: ApplicationIn, user: CurrentUser, session: SessionDep
) -> ApplicationRead:
    """Apply to become a publisher of these books. An admin approves or rejects it."""
    if user.role == "publisher":
        raise HTTPException(status_code=409, detail="You’re already a publisher.")
    if pending_application(session, user) is not None:
        raise HTTPException(status_code=409, detail=ALREADY_WAITING)

    # Each book once, in the order they were ticked.
    book_ids = list(dict.fromkeys(application_in.book_ids))
    found = {
        book.id: book
        for book in session.scalars(select(Book).where(Book.id.in_(book_ids)))
    }
    for book_id in book_ids:
        if book_id not in found:
            raise HTTPException(
                status_code=422, detail=f"No book has the id {book_id}."
            )
        if found[book_id].publisher_id is not None:
            raise HTTPException(
                status_code=409,
                detail=f"{found[book_id].title} already has a publisher.",
            )

    application = PublisherApplication(
        user_id=user.id,
        house_name=application_in.house_name,
        website=str(application_in.website) if application_in.website else None,
        message=application_in.message,
    )
    session.add(application)
    # flush() sends the INSERT now, so the application has its id for the rows below.
    session.flush()
    session.add_all(
        ApplicationBook(application_id=application.id, book_id=book_id)
        for book_id in book_ids
    )
    try:
        session.commit()
    except IntegrityError:
        # Two applications sent at the same moment: the database's one-pending rule said no.
        session.rollback()
        raise HTTPException(status_code=409, detail=ALREADY_WAITING) from None

    books = requested_books(session, [application.id])
    return to_application_read(application, books[application.id])


@router.delete(
    "",
    status_code=204,
    responses={
        404: {"model": ErrorMessage, "description": "No application is waiting"}
    },
)
def withdraw(user: CurrentUser, session: SessionDep) -> None:
    """Withdraw your application while it's waiting for review."""
    application = pending_application(session, user)
    if application is None:
        raise HTTPException(status_code=404, detail="You have no application waiting.")
    # Its application_book rows go too (ON DELETE CASCADE).
    session.delete(application)
    session.commit()
