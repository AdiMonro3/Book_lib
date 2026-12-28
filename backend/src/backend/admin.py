"""Admin commands: make an account a publisher, and give publishers their books.

There's no admin account on the website: whoever can run these commands on the
server (with the database password in .env) is the admin. Run them from backend/:

    uv run python -m backend.admin make-admin you@example.com
    uv run python -m backend.admin make-publisher ada@example.com
    uv run python -m backend.admin give-book moby-dick ada@example.com
    uv run python -m backend.admin take-book moby-dick
    uv run python -m backend.admin make-reader ada@example.com
    uv run python -m backend.admin list
    uv run python -m backend.admin publish-epub data/epubs/moby-dick.epub you@example.com --book moby-dick
    uv run python -m backend.admin publish-epub book.epub you@example.com --year 1924 --genre childrens-fiction
    uv run python -m backend.admin import-files

Readers normally become publishers by applying on the website, and an admin approves
them on the /admin page. make-publisher and give-book do the same by hand.

publish-epub does what uploading an EPUB on the website and publishing it does, in one go.

import-files copies covers and EPUBs from the old backend/uploads/ folder into the
database, where Shelf keeps them now. Run it once; running it again changes nothing.
"""

import argparse
import sys
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session

from backend import db
from backend.catalog import ALPHABETICAL
from backend.config import BACKEND_DIR
from backend.files import save_file
from backend.models import Book, StoredFile, User
from backend.uploads import (
    EPUB_TYPE,
    MAX_BYTES,
    create_upload,
    find_book_for,
    problems,
    publish,
)

# Where Shelf kept uploaded files before they moved into the database (stored_file).
OLD_UPLOADS = BACKEND_DIR / "uploads"

# The old folder's two parts: which files each held, and what kind they are.
OLD_FOLDERS = {"covers": ("*.webp", "image/webp"), "epubs": ("*.epub", EPUB_TYPE)}


class AdminError(Exception):
    """Something the admin asked for can't be done. The message says why."""


def find_account(session: Session, email: str) -> User:
    user = session.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        raise AdminError(f"No account has the email {email}.")
    return user


def find_book(session: Session, book_id: str) -> Book:
    book = session.get(Book, book_id)
    if book is None:
        raise AdminError(f"No book has the id {book_id}.")
    return book


def make_admin(session: Session, email: str) -> str:
    """Let this account review applications on the website's /admin page."""
    user = find_account(session, email)
    if user.is_admin:
        return f"{user.email} is already an admin."
    user.is_admin = True
    session.commit()
    return f"{user.email} is now an admin. They review applications at /admin."


def remove_admin(session: Session, email: str) -> str:
    """Stop this account being an admin. It stays a reader or publisher as before."""
    user = find_account(session, email)
    if not user.is_admin:
        return f"{user.email} isn't an admin."
    user.is_admin = False
    session.commit()
    return f"{user.email} is no longer an admin."


def make_publisher(session: Session, email: str) -> str:
    """Let this account upload covers. It still needs books: see give_book."""
    user = find_account(session, email)
    if user.role == "publisher":
        return f"{user.email} is already a publisher."
    user.role = "publisher"
    session.commit()
    return f"{user.email} is now a publisher. Give them books with give-book."


def make_reader(session: Session, email: str) -> str:
    """Make a publisher an ordinary reader again. Their books lose their publisher."""
    user = find_account(session, email)
    if user.role == "reader":
        return f"{user.email} is already a reader."
    user.role = "reader"
    # Their books stay as they are, covers included; only the publisher is removed.
    taken = session.execute(
        update(Book).where(Book.publisher_id == user.id).values(publisher_id=None)
    ).rowcount
    session.commit()
    books = "1 book no longer has" if taken == 1 else f"{taken} books no longer have"
    return f"{user.email} is now a reader. {books} a publisher."


def give_book(session: Session, book_id: str, email: str) -> str:
    """Make this publisher the one who may change this book's cover."""
    book = find_book(session, book_id)
    user = find_account(session, email)
    if user.role != "publisher":
        raise AdminError(
            f"{user.email} isn't a publisher. First run: make-publisher {user.email}"
        )
    if book.publisher_id == user.id:
        return f"{user.email} already publishes {book.title}."

    # A book has one publisher, so giving it to someone takes it from anyone else.
    previous = session.get(User, book.publisher_id) if book.publisher_id else None
    book.publisher_id = user.id
    session.commit()
    moved = f" (it was {previous.email}’s)" if previous else ""
    return f"{user.email} now publishes {book.title}{moved}."


def take_book(session: Session, book_id: str) -> str:
    """Take a book away from its publisher. Its cover stays."""
    book = find_book(session, book_id)
    if book.publisher_id is None:
        return f"{book.title} has no publisher."
    book.publisher_id = None
    session.commit()
    return f"{book.title} no longer has a publisher."


def list_publishers(session: Session) -> str:
    """The admins, then every publisher with the books they publish."""
    admins = session.scalars(
        select(User.email).where(User.is_admin).order_by(User.email)
    ).all()
    lines = [f"Admins: {', '.join(admins) if admins else 'none yet'}"]

    publishers = session.scalars(
        select(User).where(User.role == "publisher").order_by(User.email)
    ).all()
    if not publishers:
        lines.append("There are no publishers yet.")
        return "\n".join(lines)

    for publisher in publishers:
        books = session.scalars(
            select(Book)
            .where(Book.publisher_id == publisher.id)
            .order_by(Book.title.collate(ALPHABETICAL))
        ).all()
        lines.append(f"{publisher.email} ({publisher.name})")
        lines.extend(f"  - {book.id}: {book.title}" for book in books)
        if not books:
            lines.append("  (no books yet)")
    return "\n".join(lines)


def publish_epub(
    session: Session,
    path: str,
    email: str,
    book_id: str | None = None,
    year: int | None = None,
    genre: str | None = None,
) -> str:
    """Upload an EPUB as this admin and publish it straight away: a new book, or (with
    book_id) the text of an existing one. Like uploading it on the website and publishing."""
    admin = find_account(session, email)
    if not admin.is_admin:
        raise AdminError(
            f"{admin.email} isn't an admin. First run: make-admin {admin.email}"
        )
    file = Path(path)
    if not file.is_file():
        raise AdminError(f"There's no file at {path}.")
    if file.stat().st_size > MAX_BYTES:
        raise AdminError("That EPUB is bigger than 25 MB.")

    try:
        book = find_book_for(session, admin, book_id) if book_id else None
        upload = create_upload(session, admin, file.read_bytes(), file.name, book)
        changes = {
            key: value for key, value in [("year", year), ("genre", genre)] if value
        }
        if changes:
            upload.details = {**upload.details, **changes}
            session.commit()
        missing = problems(session, upload)
        if missing:
            raise AdminError(
                f"Saved as draft {upload.id}, but it can't be published yet. "
                + " ".join(missing)
                + f" Finish it at /uploads/{upload.id}, or run this again with --year and --genre."
            )
        book = publish(session, upload, admin)
    except HTTPException as error:
        raise AdminError(error.detail) from None

    chapters = (
        "1 chapter" if book.chapter_count == 1 else f"{book.chapter_count} chapters"
    )
    return f"Published {book.title}: {chapters}, {book.word_count:,} words. Read it at /books/{book.id}/read"


def files(count: int) -> str:
    """1 → "1 file", 3 → "3 files"."""
    return f"{count} file" if count == 1 else f"{count} files"


def import_files(session: Session, folder: Path = OLD_UPLOADS) -> str:
    """Copy the covers and EPUBs in the old uploads folder into the database.

    Files already there are skipped, so it's safe to run again. The folder is left
    as it is: delete it yourself once you've checked the covers show.
    """
    stored = set(session.scalars(select(StoredFile.name)))
    copied = skipped = 0
    for part, (pattern, media_type) in OLD_FOLDERS.items():
        for path in sorted((folder / part).glob(pattern)):
            if path.name in stored:
                skipped += 1
            else:
                save_file(session, path.name, path.read_bytes(), media_type)
                copied += 1
    session.commit()

    if copied == skipped == 0:
        return f"There are no covers or EPUBs in {folder}."
    return (
        f"Copied {files(copied)} into the database ({files(skipped)} already there)."
        f" Once the covers show on the site, you can delete {folder}."
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m backend.admin",
        description="Make accounts publishers, and give publishers their books.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    command = commands.add_parser(
        "make-admin", help="let an account review applications"
    )
    command.add_argument("email")

    command = commands.add_parser("remove-admin", help="stop an account being an admin")
    command.add_argument("email")

    command = commands.add_parser("make-publisher", help="let an account upload covers")
    command.add_argument("email")

    command = commands.add_parser("make-reader", help="make a publisher a reader again")
    command.add_argument("email")

    command = commands.add_parser("give-book", help="give a book to a publisher")
    command.add_argument("book_id", help="like moby-dick")
    command.add_argument("email")

    command = commands.add_parser("take-book", help="take a book from its publisher")
    command.add_argument("book_id", help="like moby-dick")

    commands.add_parser("list", help="list the publishers and their books")

    command = commands.add_parser(
        "publish-epub", help="upload an EPUB and publish it straight away"
    )
    command.add_argument("path", help="the .epub file")
    command.add_argument("email", help="the admin it's published by")
    command.add_argument(
        "--book", help="the existing book it's the text of, like moby-dick"
    )
    command.add_argument("--year", type=int, help="the year it was first published")
    command.add_argument("--genre", help="a genre slug, like childrens-fiction")

    command = commands.add_parser(
        "import-files", help="copy the old uploads folder into the database"
    )
    command.add_argument(
        "folder",
        nargs="?",
        type=Path,
        default=OLD_UPLOADS,
        help="the old uploads folder (normally backend/uploads)",
    )
    return parser


def main(argv: list[str] | None = None, engine: Engine = db.engine) -> int:
    """Run one command. Returns the exit code: 0 if it worked, 1 if it didn't."""
    args = build_parser().parse_args(argv)
    with Session(engine) as session:
        try:
            if args.command == "make-admin":
                message = make_admin(session, args.email)
            elif args.command == "remove-admin":
                message = remove_admin(session, args.email)
            elif args.command == "make-publisher":
                message = make_publisher(session, args.email)
            elif args.command == "make-reader":
                message = make_reader(session, args.email)
            elif args.command == "give-book":
                message = give_book(session, args.book_id, args.email)
            elif args.command == "take-book":
                message = take_book(session, args.book_id)
            elif args.command == "publish-epub":
                message = publish_epub(
                    session, args.path, args.email, args.book, args.year, args.genre
                )
            elif args.command == "import-files":
                message = import_files(session, args.folder)
            else:
                message = list_publishers(session)
        except AdminError as error:
            print(error, file=sys.stderr)
            return 1
    print(message)
    return 0


if __name__ == "__main__":
    sys.exit(main())
