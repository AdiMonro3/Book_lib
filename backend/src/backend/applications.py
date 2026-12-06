"""Applications to become a publisher: shared by the applicant's and the admin's endpoints."""

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.catalog import ALPHABETICAL
from backend.models import ApplicationBook, Book, PublisherApplication, User
from backend.schemas import (
    AccountBrief,
    ApplicationRead,
    ApplicationReview,
    RequestedBook,
    ReviewBook,
)


def pending_application(session: Session, user: User) -> PublisherApplication | None:
    """This reader's application that's waiting for review, if there is one."""
    return session.scalar(
        select(PublisherApplication).where(
            PublisherApplication.user_id == user.id,
            PublisherApplication.status == "pending",
        )
    )


def requested_books(
    session: Session, application_ids: list[int]
) -> dict[int, list[tuple[Book, User | None]]]:
    """For each application: the books it asks for, alphabetically, each with its
    current publisher (None if it has none). One query for all the applications."""
    statement = (
        select(ApplicationBook.application_id, Book, User)
        .join(Book, ApplicationBook.book_id == Book.id)
        .outerjoin(User, Book.publisher_id == User.id)
        .where(ApplicationBook.application_id.in_(application_ids))
        .order_by(Book.title.collate(ALPHABETICAL), Book.id)
    )
    books = defaultdict(list)
    for application_id, book, publisher in session.execute(statement):
        books[application_id].append((book, publisher))
    return books


def brief(user: User | None) -> AccountBrief | None:
    return AccountBrief(id=user.id, name=user.name, email=user.email) if user else None


def to_application_read(
    application: PublisherApplication, books: list[tuple[Book, User | None]]
) -> ApplicationRead:
    """The application as its applicant sees it (without who else publishes what)."""
    return ApplicationRead(
        id=application.id,
        house_name=application.house_name,
        website=application.website,
        message=application.message,
        books=[
            RequestedBook(id=book.id, title=book.title, author=book.author)
            for book, _ in books
        ],
        status=application.status,
        reason=application.reason,
        created_at=application.created_at,
        decided_at=application.decided_at,
    )


def to_review(
    session: Session,
    application: PublisherApplication,
    books: list[tuple[Book, User | None]],
) -> ApplicationReview:
    """The application as an admin sees it: who applied, and who publishes each book now."""
    decided_by = (
        session.get(User, application.decided_by_id)
        if application.decided_by_id
        else None
    )
    return ApplicationReview(
        id=application.id,
        applicant=brief(session.get(User, application.user_id)),
        house_name=application.house_name,
        website=application.website,
        message=application.message,
        books=[
            ReviewBook(
                id=book.id,
                title=book.title,
                author=book.author,
                publisher=brief(publisher),
            )
            for book, publisher in books
        ],
        status=application.status,
        reason=application.reason,
        created_at=application.created_at,
        decided_at=application.decided_at,
        decided_by=brief(decided_by),
    )
