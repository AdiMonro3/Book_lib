from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from sqlalchemy import func, select, update

from backend.applications import requested_books, to_review
from backend.db import SessionDep
from backend.models import ApplicationBook, Book, PublisherApplication, User
from backend.schemas import ApplicationReview, ErrorMessage, RejectIn
from backend.security import CurrentAdmin

# For admins (CurrentAdmin): review the applications to become a publisher.
router = APIRouter(
    prefix="/api/admin/applications",
    tags=["admin"],
    responses={
        401: {"model": ErrorMessage, "description": "Nobody is logged in"},
        403: {"model": ErrorMessage, "description": "Not an admin"},
    },
)

ApplicationId = Annotated[
    int,
    Path(
        description="The application's id, from the list.",
        openapi_examples={"first": {"summary": "An application", "value": 1}},
    ),
]

DECIDE_RESPONSES = {
    404: {"model": ErrorMessage, "description": "No application has this id"},
    409: {"model": ErrorMessage, "description": "It was already decided"},
}


def find_pending(session: SessionDep, application_id: int) -> PublisherApplication:
    """The application, if it's still waiting. 404 if there's none, 409 if it was decided."""
    application = session.get(PublisherApplication, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found")
    if application.status != "pending":
        raise HTTPException(
            status_code=409,
            detail=f"This application was already {application.status}.",
        )
    return application


def review_of(
    session: SessionDep, application: PublisherApplication
) -> ApplicationReview:
    books = requested_books(session, [application.id])
    return to_review(session, application, books[application.id])


@router.get("")
def list_applications(
    admin: CurrentAdmin, session: SessionDep
) -> list[ApplicationReview]:
    """Every application: the waiting ones first (oldest first), then the decided ones
    (most recent first)."""
    waiting = session.scalars(
        select(PublisherApplication)
        .where(PublisherApplication.status == "pending")
        .order_by(PublisherApplication.created_at, PublisherApplication.id)
    ).all()
    decided = session.scalars(
        select(PublisherApplication)
        .where(PublisherApplication.status != "pending")
        .order_by(
            PublisherApplication.decided_at.desc(), PublisherApplication.id.desc()
        )
    ).all()
    applications = [*waiting, *decided]
    books = requested_books(session, [application.id for application in applications])
    return [
        to_review(session, application, books[application.id])
        for application in applications
    ]


@router.post("/{application_id}/approve", responses=DECIDE_RESPONSES)
def approve(
    application_id: ApplicationId, admin: CurrentAdmin, session: SessionDep
) -> ApplicationReview:
    """Approve: the applicant becomes a publisher, and gets every book they asked for
    that still has no publisher. (A book given to someone else meanwhile is skipped.)"""
    application = find_pending(session, application_id)

    applicant = session.get(User, application.user_id)
    applicant.role = "publisher"

    book_ids = select(ApplicationBook.book_id).where(
        ApplicationBook.application_id == application.id
    )
    session.execute(
        update(Book)
        .where(Book.id.in_(book_ids), Book.publisher_id.is_(None))
        .values(publisher_id=applicant.id)
    )

    application.status = "approved"
    application.decided_at = func.now()
    application.decided_by_id = admin.id
    session.commit()
    return review_of(session, application)


@router.post("/{application_id}/reject", responses=DECIDE_RESPONSES)
def reject(
    application_id: ApplicationId,
    reject_in: RejectIn,
    admin: CurrentAdmin,
    session: SessionDep,
) -> ApplicationReview:
    """Reject, with a reason the applicant will see. They may apply again."""
    application = find_pending(session, application_id)
    application.status = "rejected"
    application.reason = reject_in.reason
    application.decided_at = func.now()
    application.decided_by_id = admin.id
    session.commit()
    return review_of(session, application)
