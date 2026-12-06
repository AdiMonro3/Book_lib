"""The admin command: making accounts publishers and giving them books."""

import pytest

from backend.admin import (
    AdminError,
    give_book,
    list_publishers,
    main,
    make_admin,
    make_publisher,
    make_reader,
    remove_admin,
    take_book,
)
from backend.models import Book, User

# These tests give books to publishers, so each one puts the books back afterwards.
pytestmark = pytest.mark.usefixtures("books_back_as_they_were")


def make_account(db_session, email: str, name: str = "Test Account") -> User:
    """Save an account straight into shelf_test. Its password doesn't matter here."""
    user = User(name=name, email=email, password_hash="not a real hash")
    db_session.add(user)
    db_session.commit()
    return user


def test_make_publisher(db_session):
    user = make_account(db_session, "house@admin.test")
    assert user.role == "reader"

    message = make_publisher(db_session, "house@admin.test")
    assert (
        message
        == "house@admin.test is now a publisher. Give them books with give-book."
    )
    assert user.role == "publisher"

    # Again: nothing changes.
    assert make_publisher(db_session, "house@admin.test") == (
        "house@admin.test is already a publisher."
    )


def test_emails_are_found_whatever_their_capitals_and_spaces(db_session):
    user = make_account(db_session, "capitals@admin.test")
    make_publisher(db_session, "  Capitals@Admin.TEST ")
    assert user.role == "publisher"


def test_give_book(db_session):
    user = make_account(db_session, "giver@admin.test")
    make_publisher(db_session, "giver@admin.test")

    message = give_book(db_session, "moby-dick", "giver@admin.test")
    assert message == "giver@admin.test now publishes Moby-Dick."
    assert db_session.get(Book, "moby-dick").publisher_id == user.id

    assert give_book(db_session, "moby-dick", "giver@admin.test") == (
        "giver@admin.test already publishes Moby-Dick."
    )


def test_a_book_has_one_publisher_so_giving_it_again_moves_it(db_session):
    make_account(db_session, "first@admin.test")
    second = make_account(db_session, "second@admin.test")
    make_publisher(db_session, "first@admin.test")
    make_publisher(db_session, "second@admin.test")
    give_book(db_session, "jane-eyre", "first@admin.test")

    message = give_book(db_session, "jane-eyre", "second@admin.test")
    assert (
        message
        == "second@admin.test now publishes Jane Eyre (it was first@admin.test’s)."
    )
    assert db_session.get(Book, "jane-eyre").publisher_id == second.id


def test_only_publishers_can_be_given_books(db_session):
    make_account(db_session, "still.reader@admin.test")
    with pytest.raises(
        AdminError, match="isn't a publisher. First run: make-publisher"
    ):
        give_book(db_session, "moby-dick", "still.reader@admin.test")


def test_unknown_emails_and_books_are_errors(db_session):
    make_account(db_session, "known@admin.test")
    make_publisher(db_session, "known@admin.test")

    with pytest.raises(AdminError, match="No account has the email nobody@admin.test"):
        make_publisher(db_session, "nobody@admin.test")
    with pytest.raises(AdminError, match="No book has the id no-such-book"):
        give_book(db_session, "no-such-book", "known@admin.test")


def test_take_book(db_session):
    make_account(db_session, "taker@admin.test")
    make_publisher(db_session, "taker@admin.test")
    give_book(db_session, "frankenstein", "taker@admin.test")

    assert (
        take_book(db_session, "frankenstein")
        == "Frankenstein no longer has a publisher."
    )
    assert db_session.get(Book, "frankenstein").publisher_id is None
    assert take_book(db_session, "frankenstein") == "Frankenstein has no publisher."


def test_make_reader_takes_their_books_back(db_session):
    make_account(db_session, "back.to.reading@admin.test")
    make_publisher(db_session, "back.to.reading@admin.test")
    give_book(db_session, "little-women", "back.to.reading@admin.test")
    give_book(db_session, "the-great-gatsby", "back.to.reading@admin.test")

    message = make_reader(db_session, "back.to.reading@admin.test")
    assert message == (
        "back.to.reading@admin.test is now a reader. 2 books no longer have a publisher."
    )
    assert db_session.get(Book, "little-women").publisher_id is None
    assert make_reader(db_session, "back.to.reading@admin.test") == (
        "back.to.reading@admin.test is already a reader."
    )


def test_make_admin_and_remove_admin(db_session):
    user = make_account(db_session, "reviewer@admin.test")
    assert user.is_admin is False

    assert make_admin(db_session, "reviewer@admin.test") == (
        "reviewer@admin.test is now an admin. They review applications at /admin."
    )
    assert user.is_admin is True
    assert make_admin(db_session, "reviewer@admin.test") == (
        "reviewer@admin.test is already an admin."
    )
    # Being an admin doesn't change what else they are.
    assert user.role == "reader"

    assert remove_admin(db_session, "reviewer@admin.test") == (
        "reviewer@admin.test is no longer an admin."
    )
    assert user.is_admin is False
    assert remove_admin(db_session, "reviewer@admin.test") == (
        "reviewer@admin.test isn't an admin."
    )


def test_list_publishers(db_session):
    make_account(db_session, "a.list@admin.test", name="Alpha House")
    make_account(db_session, "b.list@admin.test", name="Beta Books")
    make_publisher(db_session, "a.list@admin.test")
    make_publisher(db_session, "b.list@admin.test")
    give_book(db_session, "moby-dick", "a.list@admin.test")
    give_book(db_session, "frankenstein", "a.list@admin.test")

    make_account(db_session, "c.list@admin.test")
    make_admin(db_session, "c.list@admin.test")

    listing = list_publishers(db_session)
    assert listing.startswith("Admins: ")
    assert "c.list@admin.test" in listing.splitlines()[0]
    assert (
        "a.list@admin.test (Alpha House)\n  - frankenstein: Frankenstein\n  - moby-dick: Moby-Dick"
        in listing
    )
    assert "b.list@admin.test (Beta Books)\n  (no books yet)" in listing


def test_running_the_command(db_session, capsys):
    make_account(db_session, "command@admin.test")
    engine = db_session.get_bind()

    assert main(["make-publisher", "command@admin.test"], engine=engine) == 0
    assert "command@admin.test is now a publisher" in capsys.readouterr().out

    assert (
        main(["give-book", "pride-and-prejudice", "command@admin.test"], engine=engine)
        == 0
    )
    assert "now publishes Pride and Prejudice" in capsys.readouterr().out

    # A mistake: the message goes to stderr, and the exit code is 1.
    assert main(["give-book", "no-such-book", "command@admin.test"], engine=engine) == 1
    assert "No book has the id no-such-book" in capsys.readouterr().err
