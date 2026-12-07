from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Genre(Base):
    __tablename__ = "genre"

    slug: Mapped[str] = mapped_column(primary_key=True)
    label: Mapped[str]
    position: Mapped[int]


class Book(Base):
    __tablename__ = "book"

    id: Mapped[str] = mapped_column(primary_key=True)
    title: Mapped[str]
    author: Mapped[str]
    genre_slug: Mapped[str] = mapped_column(ForeignKey("genre.slug"), index=True)
    year: Mapped[int] = mapped_column(index=True)

    cover_bg: Mapped[str]
    cover_ink: Mapped[str]
    cover_lines: Mapped[list[str]] = mapped_column(ARRAY(String))
    cover_title_size: Mapped[float]

    # The cover image its publisher uploaded, like "/api/covers/moby-dick-1a2b3c4d.webp".
    # Empty (None) until then, and the site draws a cover from the cover_... columns instead.
    cover_url: Mapped[str | None]

    # The publisher account allowed to change this book's cover. Empty for most books.
    # ondelete="SET NULL": if that account is deleted, the book stays, with no publisher.
    publisher_id: Mapped[int | None] = mapped_column(
        ForeignKey("user_account.id", ondelete="SET NULL"), index=True
    )

    # From the EPUB its text came from: a few sentences about the book, and its language
    # (like "en-GB"). Empty until an EPUB's text is published.
    description: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str | None]

    # How many chapters can be read, and all their words together (for "8% of the book").
    # 0 until an EPUB's text is published: then the site says "Not available to read yet".
    chapter_count: Mapped[int] = mapped_column(server_default="0")
    word_count: Mapped[int] = mapped_column(server_default="0")

    # Filled in by PostgreSQL itself when the row is first saved.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class User(Base):
    # "user" is a reserved word in PostgreSQL, so the table gets a longer name.
    __tablename__ = "user_account"
    __table_args__ = (
        # PostgreSQL refuses any other role, so a typo can't create a third kind of account.
        CheckConstraint("role IN ('reader', 'publisher')", name="ck_user_account_role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    # Saved in lowercase (schemas.py does that), so each address is one account.
    email: Mapped[str] = mapped_column(unique=True)
    # Never the password itself: only its Argon2 hash.
    password_hash: Mapped[str]

    # "reader" for everyone who joins. Only the admin command (admin.py) can make an
    # account a "publisher", who may upload covers for the books given to them.
    role: Mapped[str] = mapped_column(server_default="reader")

    # Admins review the applications to become a publisher, on the website's /admin page.
    # Separate from role, so an admin can be a reader or a publisher too. Only the admin
    # command (admin.py) can make someone an admin.
    is_admin: Mapped[bool] = mapped_column(server_default=false())

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ShelfItem(Base):
    """One book on one reader's bookshelf. Each row links a user to a book."""

    __tablename__ = "shelf_item"

    # The two ids together are the primary key, so a book is on your shelf at most once.
    # ondelete="CASCADE": if the account or the book is deleted, PostgreSQL deletes this row too.
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user_account.id", ondelete="CASCADE"), primary_key=True
    )
    book_id: Mapped[str] = mapped_column(
        ForeignKey("book.id", ondelete="CASCADE"), primary_key=True, index=True
    )

    # When the book was saved, so the shelf can show the newest first.
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Shelf(Base):
    """A shelf a reader makes and names, like "Favourites": a section of their bookshelf."""

    __tablename__ = "shelf"
    __table_args__ = (
        # One reader can't have two shelves with the same name. (The API also stops
        # "fiction" when there's already a "Fiction".)
        UniqueConstraint("user_id", "name"),
        # Always true, because id alone is unique. It's written down because
        # ShelfBook's foreign key points at this pair, and PostgreSQL requires it.
        UniqueConstraint("id", "user_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user_account.id", ondelete="CASCADE")
    )
    name: Mapped[str]

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ShelfBook(Base):
    """One saved book, placed on one of its reader's own shelves."""

    __tablename__ = "shelf_book"
    __table_args__ = (
        # The shelf must be this reader's own. Delete the shelf, and its rows go too.
        ForeignKeyConstraint(
            ["shelf_id", "user_id"], ["shelf.id", "shelf.user_id"], ondelete="CASCADE"
        ),
        # The book must be one this reader saved (a row in shelf_item). Take it off the
        # bookshelf, and PostgreSQL takes it off every shelf too.
        ForeignKeyConstraint(
            ["user_id", "book_id"],
            ["shelf_item.user_id", "shelf_item.book_id"],
            ondelete="CASCADE",
        ),
        # For that second cascade: "every shelf this reader put this book on".
        Index("ix_shelf_book_user_id_book_id", "user_id", "book_id"),
    )

    # A book is on a given shelf at most once.
    shelf_id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int]


class PublisherApplication(Base):
    """A reader asking to become a publisher of some books. An admin approves or rejects it."""

    __tablename__ = "publisher_application"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_publisher_application_status",
        ),
        # At most one application per reader waits for review at a time. A partial
        # index: it only counts the rows where status is 'pending', so the old
        # approved and rejected ones don't get in the way of applying again.
        Index(
            "uq_publisher_application_one_pending",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Whose application it is. Delete the account, and its applications go too.
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user_account.id", ondelete="CASCADE"), index=True
    )

    # What the applicant wrote: their publishing house, a website, and how to check them.
    house_name: Mapped[str]
    website: Mapped[str | None]
    message: Mapped[str]

    # "pending" until an admin decides: then "approved" or "rejected".
    status: Mapped[str] = mapped_column(server_default="pending")
    # Why it was rejected, shown to the applicant. Empty otherwise.
    reason: Mapped[str | None]

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    # When and by which admin it was decided. Empty while it's pending.
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("user_account.id", ondelete="SET NULL")
    )


class ApplicationBook(Base):
    """One book that an application asks for."""

    __tablename__ = "application_book"

    application_id: Mapped[int] = mapped_column(
        ForeignKey("publisher_application.id", ondelete="CASCADE"), primary_key=True
    )
    book_id: Mapped[str] = mapped_column(
        ForeignKey("book.id", ondelete="CASCADE"), primary_key=True
    )


class Chapter(Base):
    """One chapter of a book's text, as the reading room shows it."""

    __tablename__ = "chapter"

    # Delete the book, and its chapters go too.
    book_id: Mapped[str] = mapped_column(
        ForeignKey("book.id", ondelete="CASCADE"), primary_key=True
    )
    # 1 for the first chapter, 2 for the next...: its place in the book, and its address.
    position: Mapped[int] = mapped_column(primary_key=True)

    # "Chapter I", and "Down the Rabbit-Hole". Either may be empty, not both.
    label: Mapped[str | None]
    title: Mapped[str | None]
    # The part of the book it's in, like "Part I". Empty for most books.
    part: Mapped[str | None]

    # The text, as safe HTML: only plain tags like <p> and <em>, with no attributes.
    # epub_text.py makes it so; the reading room shows it as it is.
    html: Mapped[str] = mapped_column(Text)
    word_count: Mapped[int]
    # The words in all the chapters before this one, for "8% of the book".
    words_before: Mapped[int]


class EpubUpload(Base):
    """An EPUB a publisher or admin uploaded: a draft they check, until an admin publishes it."""

    __tablename__ = "epub_upload"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'submitted', 'published', 'rejected')",
            name="ck_epub_upload_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Who uploaded it. Delete the account, and its uploads go too.
    uploader_id: Mapped[int] = mapped_column(
        ForeignKey("user_account.id", ondelete="CASCADE"), index=True
    )

    # The file as it was uploaded, kept in uploads/epubs/ under a name we chose, so it can
    # be read again if the importer improves. original_name is what it was called.
    file_name: Mapped[str]
    original_name: Mapped[str]

    # "draft" while the uploader checks it. A publisher sends it for review ("submitted");
    # an admin publishes it or rejects it (with a reason). Rejected ones can be sent again.
    status: Mapped[str] = mapped_column(server_default="draft")

    # The book whose text it is: an existing book, or (until it's published) None for a
    # new one. Once published, always the book it went into.
    book_id: Mapped[str | None] = mapped_column(
        ForeignKey("book.id", ondelete="SET NULL"), index=True
    )

    # What was read from the EPUB, as corrected by hand: title, author, year, genre,
    # description, language, use_cover, and (read-only) identifier, subjects, ebook_date.
    details: Mapped[dict] = mapped_column(JSONB)
    # Every chapter found: label, title, part, html, words, include (ticked or not).
    chapters: Mapped[list] = mapped_column(JSONB)
    # Things the person checking it should know, like "41 pictures were left out".
    warnings: Mapped[list] = mapped_column(JSONB)
    # The EPUB's cover, already made into a Shelf cover (see covers.py), or None.
    cover_url: Mapped[str | None]

    # Why an admin rejected it, for the uploader. Empty otherwise.
    reason: Mapped[str | None]

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When and by which admin it was published or rejected.
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("user_account.id", ondelete="SET NULL")
    )


class ReadingProgress(Base):
    """Where a reader stopped in a book: a chapter, and a paragraph in it."""

    __tablename__ = "reading_progress"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("user_account.id", ondelete="CASCADE"), primary_key=True
    )
    book_id: Mapped[str] = mapped_column(
        ForeignKey("book.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    # Not linked to the chapter table: if the book's text is replaced, the place stays,
    # and the API keeps it inside the new chapters.
    chapter: Mapped[int]
    # Which paragraph is at the top of the screen: 0 is the first.
    paragraph: Mapped[int]

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Bookmark(Base):
    """A paragraph a reader saved, to come back to."""

    __tablename__ = "bookmark"
    __table_args__ = (
        # One bookmark per paragraph: saving it again changes nothing.
        UniqueConstraint("user_id", "book_id", "chapter", "paragraph"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user_account.id", ondelete="CASCADE")
    )
    book_id: Mapped[str] = mapped_column(
        ForeignKey("book.id", ondelete="CASCADE"), index=True
    )
    chapter: Mapped[int]
    paragraph: Mapped[int]
    # The start of the paragraph, so a list of bookmarks can show what each one is.
    excerpt: Mapped[str]

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
