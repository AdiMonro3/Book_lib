"""Becoming a publisher: a reader applies, an admin approves or rejects."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.admin import give_book, make_admin, make_publisher
from backend.main import app
from backend.models import Book, PublisherApplication, User

# Approving gives books to publishers, so each test puts the books back afterwards.
pytestmark = pytest.mark.usefixtures("books_back_as_they_were")

MINE = "/api/me/publisher-application"
REVIEW = "/api/admin/applications"
ALREADY_WAITING = {"detail": "You already have an application waiting for review."}


def join(email: str, name: str = "Test Reader") -> TestClient:
    """A fresh browser that has just joined, so it holds its own login cookie."""
    browser = TestClient(app)
    response = browser.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "correct horse"},
    )
    assert response.status_code == 201
    return browser


def admin(db_session, email: str) -> TestClient:
    """A logged-in admin, made with the admin command."""
    browser = join(email, name="Test Admin")
    make_admin(db_session, email)
    return browser


def publisher_of(db_session, email: str, *book_ids: str) -> None:
    """Someone else who already publishes these books."""
    join(email, name="Other House")
    make_publisher(db_session, email)
    for book_id in book_ids:
        give_book(db_session, book_id, email)


def apply(browser: TestClient, **changes):
    """Send the application form: a complete one, with any fields changed."""
    form = {
        "houseName": "Penguin Classics",
        "website": "https://penguin.example",
        "message": "We have published Moby-Dick since 1972. Call our office to check.",
        "bookIds": ["moby-dick"],
    }
    return browser.post(MINE, json=form | changes)


def my_id(browser: TestClient) -> int:
    return browser.get("/api/auth/me").json()["id"]


def test_logged_out_visitors_get_401():
    visitor = TestClient(app)
    assert visitor.get(MINE).status_code == 401
    assert visitor.get(f"{MINE}/books").status_code == 401
    assert apply(visitor).status_code == 401
    assert visitor.delete(MINE).status_code == 401
    assert visitor.get(REVIEW).status_code == 401


def test_before_applying_there_is_no_application():
    reader = join("apl.never@example.com")
    response = reader.get(MINE)
    assert response.status_code == 200
    assert response.json() is None


def test_applying():
    reader = join("apl.first@example.com")

    response = apply(reader, bookIds=["moby-dick", "frankenstein"])
    assert response.status_code == 201
    application = response.json()
    assert application["houseName"] == "Penguin Classics"
    assert application["website"] == "https://penguin.example/"
    assert application["status"] == "pending"
    assert application["reason"] is None
    assert application["decidedAt"] is None
    # Alphabetically, whatever order they were ticked in.
    assert application["books"] == [
        {"id": "frankenstein", "title": "Frankenstein", "author": "Mary Shelley"},
        {"id": "moby-dick", "title": "Moby-Dick", "author": "Herman Melville"},
    ]

    # Still a reader until an admin approves.
    assert reader.get(MINE).json() == application
    assert reader.get("/api/auth/me").json()["role"] == "reader"


def test_an_empty_website_means_no_website():
    reader = join("apl.nosite@example.com")
    assert apply(reader, website="").json()["website"] is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("houseName", "   "),
        ("message", ""),
        ("bookIds", []),
        ("website", "penguin.example"),
        ("website", "ftp://penguin.example"),
    ],
)
def test_the_form_must_be_filled_in_properly(field, value):
    reader = join(f"apl.form.{field}.{len(str(value))}@example.com")
    assert apply(reader, **{field: value}).status_code == 422


def test_unknown_books_are_refused():
    reader = join("apl.unknown@example.com")
    response = apply(reader, bookIds=["no-such-book"])
    assert response.status_code == 422
    assert response.json() == {"detail": "No book has the id no-such-book."}


def test_a_book_that_already_has_a_publisher_cannot_be_asked_for(db_session):
    publisher_of(db_session, "apl.taken.owner@example.com", "moby-dick")
    reader = join("apl.taken@example.com")

    choices = {
        book["id"]: book["available"] for book in reader.get(f"{MINE}/books").json()
    }
    assert choices["moby-dick"] is False
    assert choices["jane-eyre"] is True
    assert len(choices) == 12

    response = apply(reader, bookIds=["jane-eyre", "moby-dick"])
    assert response.status_code == 409
    assert response.json() == {"detail": "Moby-Dick already has a publisher."}


def test_the_same_book_ticked_twice_counts_once():
    reader = join("apl.twice@example.com")
    response = apply(reader, bookIds=["jane-eyre", "jane-eyre"])
    assert [book["id"] for book in response.json()["books"]] == ["jane-eyre"]


def test_one_application_waits_at_a_time():
    reader = join("apl.again@example.com")
    assert apply(reader).status_code == 201
    response = apply(reader, houseName="Another House")
    assert response.status_code == 409
    assert response.json() == ALREADY_WAITING


def test_publishers_cannot_apply(db_session):
    reader = join("apl.already@example.com")
    make_publisher(db_session, "apl.already@example.com")
    response = apply(reader)
    assert response.status_code == 409
    assert response.json() == {"detail": "You’re already a publisher."}


def test_withdrawing():
    reader = join("apl.withdraw@example.com")
    apply(reader)

    assert reader.delete(MINE).status_code == 204
    assert reader.get(MINE).json() is None
    # Nothing left to withdraw.
    response = reader.delete(MINE)
    assert response.status_code == 404
    assert response.json() == {"detail": "You have no application waiting."}
    # And they may apply again.
    assert apply(reader).status_code == 201


def test_only_admins_can_review(db_session):
    reader = join("apl.nosy.reader@example.com")
    publisher = join("apl.nosy.publisher@example.com")
    make_publisher(db_session, "apl.nosy.publisher@example.com")

    for browser in [reader, publisher]:
        response = browser.get(REVIEW)
        assert response.status_code == 403
        assert response.json() == {"detail": "Only admins can do this."}
        assert browser.post(f"{REVIEW}/1/approve").status_code == 403
        assert (
            browser.post(f"{REVIEW}/1/reject", json={"reason": "No"}).status_code == 403
        )


def test_the_admin_sees_who_applied_with_waiting_ones_first(db_session):
    reviewer = admin(db_session, "apl.list.admin@example.com")
    first = join("apl.list.first@example.com", name="First Applicant")
    apply(first, houseName="First House", bookIds=["little-women"])
    second = join("apl.list.second@example.com", name="Second Applicant")
    apply(second, houseName="Second House")
    third = join("apl.list.third@example.com", name="Third Applicant")
    third_id = apply(third, houseName="Third House").json()["id"]
    reviewer.post(f"{REVIEW}/{third_id}/reject", json={"reason": "Not a publisher."})

    response = reviewer.get(REVIEW)
    assert response.status_code == 200
    # Only this test's applications: other tests' are in the list too.
    ours = [
        application
        for application in response.json()
        if application["applicant"]["email"].startswith("apl.list.")
    ]
    assert [application["houseName"] for application in ours] == [
        "First House",
        "Second House",
        "Third House",
    ]
    assert ours[0]["applicant"] == {
        "id": my_id(first),
        "name": "First Applicant",
        "email": "apl.list.first@example.com",
    }
    assert ours[0]["books"] == [
        {
            "id": "little-women",
            "title": "Little Women",
            "author": "Louisa May Alcott",
            "publisher": None,
        }
    ]
    assert ours[2]["status"] == "rejected"
    assert ours[2]["decidedBy"]["email"] == "apl.list.admin@example.com"


def test_approving(db_session):
    reviewer = admin(db_session, "apl.yes.admin@example.com")
    applicant = join("apl.yes@example.com", name="Herman Melville")
    application_id = apply(
        applicant, bookIds=["moby-dick", "the-secret-garden"]
    ).json()["id"]

    response = reviewer.post(f"{REVIEW}/{application_id}/approve")
    assert response.status_code == 200
    review = response.json()
    assert review["status"] == "approved"
    assert review["decidedAt"] is not None
    assert review["decidedBy"]["email"] == "apl.yes.admin@example.com"
    # Both books are theirs now.
    assert {book["publisher"]["email"] for book in review["books"]} == {
        "apl.yes@example.com"
    }

    # The applicant is a publisher, with those books, and sees the result.
    assert applicant.get("/api/auth/me").json()["role"] == "publisher"
    books = applicant.get("/api/publisher/books").json()
    assert [book["id"] for book in books] == ["moby-dick", "the-secret-garden"]
    assert applicant.get(MINE).json()["status"] == "approved"


def test_approving_skips_a_book_given_to_someone_else_meanwhile(db_session):
    reviewer = admin(db_session, "apl.skip.admin@example.com")
    applicant = join("apl.skip@example.com")
    application_id = apply(applicant, bookIds=["frankenstein", "little-women"]).json()[
        "id"
    ]
    # Before the admin gets to it, Little Women goes to another publisher.
    publisher_of(db_session, "apl.skip.owner@example.com", "little-women")

    review = reviewer.post(f"{REVIEW}/{application_id}/approve").json()
    publishers = {book["id"]: book["publisher"]["email"] for book in review["books"]}
    assert publishers == {
        "frankenstein": "apl.skip@example.com",
        "little-women": "apl.skip.owner@example.com",
    }
    assert [book["id"] for book in applicant.get("/api/publisher/books").json()] == [
        "frankenstein"
    ]


def test_rejecting_needs_a_reason_and_they_may_apply_again(db_session):
    reviewer = admin(db_session, "apl.no.admin@example.com")
    applicant = join("apl.no@example.com")
    application_id = apply(applicant).json()["id"]

    assert (
        reviewer.post(
            f"{REVIEW}/{application_id}/reject", json={"reason": "  "}
        ).status_code
        == 422
    )
    response = reviewer.post(
        f"{REVIEW}/{application_id}/reject",
        json={"reason": "We couldn’t reach your office. Please add a website."},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"

    # The applicant sees why, and is still a reader.
    mine = applicant.get(MINE).json()
    assert mine["status"] == "rejected"
    assert mine["reason"] == "We couldn’t reach your office. Please add a website."
    assert applicant.get("/api/auth/me").json()["role"] == "reader"

    # They apply again: now the new one is the latest.
    assert apply(applicant, houseName="Penguin Books").status_code == 201
    mine = applicant.get(MINE).json()
    assert mine["status"] == "pending"
    assert mine["houseName"] == "Penguin Books"


def test_a_decided_application_cannot_be_decided_again(db_session):
    reviewer = admin(db_session, "apl.done.admin@example.com")
    applicant = join("apl.done@example.com")
    application_id = apply(applicant, bookIds=["jane-eyre"]).json()["id"]
    reviewer.post(f"{REVIEW}/{application_id}/approve")

    response = reviewer.post(f"{REVIEW}/{application_id}/approve")
    assert response.status_code == 409
    assert response.json() == {"detail": "This application was already approved."}
    response = reviewer.post(f"{REVIEW}/{application_id}/reject", json={"reason": "No"})
    assert response.status_code == 409


def test_an_unknown_application_is_a_404(db_session):
    reviewer = admin(db_session, "apl.lost.admin@example.com")
    response = reviewer.post(f"{REVIEW}/999999/approve")
    assert response.status_code == 404
    assert response.json() == {"detail": "Application not found"}


def test_the_database_allows_one_waiting_application_per_reader(db_session):
    join("apl.db.pending@example.com")
    user = db_session.scalar(
        select(User).where(User.email == "apl.db.pending@example.com")
    )
    for house in ["One", "Two"]:
        db_session.add(
            PublisherApplication(user_id=user.id, house_name=house, message="m")
        )
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_the_database_refuses_an_unknown_status(db_session):
    join("apl.db.status@example.com")
    user = db_session.scalar(
        select(User).where(User.email == "apl.db.status@example.com")
    )
    db_session.add(
        PublisherApplication(
            user_id=user.id, house_name="H", message="m", status="maybe"
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_deleting_an_account_deletes_its_applications(db_session):
    applicant = join("apl.db.leaving@example.com")
    application_id = apply(applicant).json()["id"]
    user = db_session.scalar(
        select(User).where(User.email == "apl.db.leaving@example.com")
    )

    db_session.delete(user)
    db_session.commit()
    assert db_session.get(PublisherApplication, application_id) is None
    # The book it asked for is still in the catalog.
    assert db_session.get(Book, "moby-dick") is not None
