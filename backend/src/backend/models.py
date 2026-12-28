from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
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
    __table_args__ = (
        CheckConstraint(
            "ai_status IN ('none', 'preparing', 'ready', 'failed')",
            name="ck_book_ai_status",
        ),
    )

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

    # The reading companion: "none" until an admin prepares the book (python -m backend.ai
    # prepare), "preparing" while that runs, then "ready", or "failed" if it went wrong.
    # Publishing a new text puts it back to "none".
    ai_status: Mapped[str] = mapped_column(server_default="none")
    ai_prepared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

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

    # The file as it was uploaded, kept in stored_file under a name we chose, so it can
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


class StoredFile(Base):
    """An uploaded file, a cover or an EPUB, kept in the database.

    Once Shelf is online, the server's own disk is wiped whenever it restarts, so a
    file saved there would vanish. Kept here, it lasts as long as the rows that use it.
    """

    __tablename__ = "stored_file"

    # The file's name, like moby-dick-1a2b3c4d.webp. Shelf makes the names up itself,
    # so they're never something an uploader typed.
    name: Mapped[str] = mapped_column(primary_key=True)
    # What kind of file it is, like image/webp. Sent as Content-Type when it's served.
    media_type: Mapped[str]
    # The file itself, byte for byte. Postgres keeps it in a bytea column.
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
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


class Passage(Base):
    """A piece of a chapter, about 200 words of whole paragraphs, for the companion to search."""

    __tablename__ = "passage"
    __table_args__ = (
        # Each passage comes from one chapter. When the chapter goes (its book is deleted,
        # or given a new text), its passages go too, so old text is never searched.
        ForeignKeyConstraint(
            ["book_id", "chapter"],
            ["chapter.book_id", "chapter.position"],
            ondelete="CASCADE",
        ),
        # A paragraph is in one passage only, so no two passages start at the same one.
        UniqueConstraint("book_id", "chapter", "first_paragraph"),
        # The index for keyword search: for each word, the passages that use it.
        Index("ix_passage_search", "search", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[str]
    chapter: Mapped[int]
    # The paragraphs it holds, counted from 0 the way the reading room counts them.
    # The companion may use a passage only once the reader has reached its last paragraph.
    first_paragraph: Mapped[int]
    last_paragraph: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    word_count: Mapped[int]
    # The text's words, ready for keyword search: "The rabbits were running" becomes
    # 'rabbit':2 'run':4. PostgreSQL works it out from text by itself, and keeps it up
    # to date. deferred: it's only for PostgreSQL, so it isn't loaded into Python.
    search: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('english', text)", persisted=True),
        deferred=True,
    )
    # What the passage is about, as 384 numbers from a small local model (ai/embeddings.py):
    # passages about similar things get similar numbers. Empty until prepare's "embeddings"
    # step. deferred, like search: only PostgreSQL needs it.
    embedding: Mapped[list[float] | None] = mapped_column(Vector(384), deferred=True)


def chapter_key(*columns: str) -> ForeignKeyConstraint:
    """A link from (book_id, chapter) to the chapter they come from. When the chapter goes
    (its book is deleted, or given a new text), the row goes too, so nothing the companion
    made from an old text stays behind."""
    return ForeignKeyConstraint(
        ["book_id", *columns],
        ["chapter.book_id", "chapter.position"],
        ondelete="CASCADE",
    )


class ChapterSummary(Base):
    """What happens in one chapter, written by Claude from that chapter alone, for recaps."""

    __tablename__ = "chapter_summary"
    __table_args__ = (chapter_key("chapter"),)

    book_id: Mapped[str] = mapped_column(primary_key=True)
    chapter: Mapped[int] = mapped_column(primary_key=True)
    summary: Mapped[str] = mapped_column(Text)
    # The chapter in one short sentence, for chapters long before the reader's place.
    one_line: Mapped[str] = mapped_column(Text)
    # The key events, in order: ["Alice follows the White Rabbit down a hole.", ...]
    events: Mapped[list[str]] = mapped_column(JSONB)
    # The Claude model that wrote it.
    model: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class LoreChapter(Base):
    """A chapter the lore step has read. What it found is in the lore_... tables."""

    __tablename__ = "lore_chapter"
    __table_args__ = (chapter_key("chapter"),)

    book_id: Mapped[str] = mapped_column(primary_key=True)
    chapter: Mapped[int] = mapped_column(primary_key=True)
    # How many people, places, names, facts and links were saved from it.
    saved: Mapped[int]
    # What Claude said but the text didn't back up, and why, so it can be looked at.
    dropped: Mapped[list] = mapped_column(JSONB)
    model: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class LoreEntity(Base):
    """Someone or something in a book's lore map: a person, a place, a group or a thing."""

    __tablename__ = "lore_entity"
    __table_args__ = (
        # Its first mention is in a chapter: when the chapter goes, so does the entity
        # (and with it, its names, facts and links).
        chapter_key("first_chapter"),
        UniqueConstraint("book_id", "key"),
        CheckConstraint(
            "kind IN ('person', 'place', 'group', 'thing')", name="ck_lore_entity_kind"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[str]
    # Its address in the API, like "white-rabbit": made from its first name, so it never
    # gives away a later name.
    key: Mapped[str]
    # What the book calls it when it first appears. Later names are in lore_alias.
    name: Mapped[str]
    kind: Mapped[str]
    # Where it first appears: before that place, the reader hasn't met it.
    first_chapter: Mapped[int]
    first_paragraph: Mapped[int]


class LoreAlias(Base):
    """Another name for an entity ("the Duchess's cat"), from the place it's first used."""

    __tablename__ = "lore_alias"

    id: Mapped[int] = mapped_column(primary_key=True)
    entity_id: Mapped[int] = mapped_column(
        ForeignKey("lore_entity.id", ondelete="CASCADE"), index=True
    )
    alias: Mapped[str]
    chapter: Mapped[int]
    paragraph: Mapped[int]
    # The words from that paragraph that show it.
    quote: Mapped[str] = mapped_column(Text)


class LoreFact(Base):
    """Something the book tells the reader about an entity, at a place in the book."""

    __tablename__ = "lore_fact"

    id: Mapped[int] = mapped_column(primary_key=True)
    entity_id: Mapped[int] = mapped_column(
        ForeignKey("lore_entity.id", ondelete="CASCADE"), index=True
    )
    chapter: Mapped[int]
    paragraph: Mapped[int]
    # One short sentence: "Is always late, and carries a pocket watch."
    text: Mapped[str] = mapped_column(Text)
    quote: Mapped[str] = mapped_column(Text)


class LoreLink(Base):
    """A line on the lore map between two entities: "sister of", "works for"...

    kind "identity" means the book reveals they are the same ("is revealed to be").
    """

    __tablename__ = "lore_link"
    __table_args__ = (
        CheckConstraint("kind IN ('relation', 'identity')", name="ck_lore_link_kind"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[str] = mapped_column(
        ForeignKey("book.id", ondelete="CASCADE"), index=True
    )
    source_id: Mapped[int] = mapped_column(
        ForeignKey("lore_entity.id", ondelete="CASCADE"), index=True
    )
    target_id: Mapped[int] = mapped_column(
        ForeignKey("lore_entity.id", ondelete="CASCADE"), index=True
    )
    # It reads as a sentence, source label target: "Jane" "is the sister of" "Elizabeth".
    label: Mapped[str]
    kind: Mapped[str]
    chapter: Mapped[int]
    paragraph: Mapped[int]
    quote: Mapped[str] = mapped_column(Text)


class AiRecap(Base):
    """A "Where was I?" recap already written for a place in a book, to send again for free."""

    __tablename__ = "ai_recap"
    __table_args__ = (chapter_key("chapter"),)

    book_id: Mapped[str] = mapped_column(primary_key=True)
    chapter: Mapped[int] = mapped_column(primary_key=True)
    paragraph: Mapped[int] = mapped_column(primary_key=True)
    model: Mapped[str] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AiRequest(Base):
    """One call to Claude and the tokens it used: for the daily limit, and to see the costs."""

    __tablename__ = "ai_request"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('ask', 'recap', 'summary', 'lore')", name="ck_ai_request_kind"
        ),
        # The daily limit counts a reader's requests in the last 24 hours.
        Index("ix_ai_request_user_time", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Who asked: empty for the calls `prepare` makes, and if the account is deleted.
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("user_account.id", ondelete="SET NULL")
    )
    book_id: Mapped[str | None] = mapped_column(
        ForeignKey("book.id", ondelete="SET NULL")
    )
    # "ask" and "recap" come from readers; "summary" and "lore" from preparing a book.
    kind: Mapped[str]
    model: Mapped[str]
    # 0 until the answer has finished (an answer that was stopped part way stays 0).
    input_tokens: Mapped[int] = mapped_column(server_default="0")
    output_tokens: Mapped[int] = mapped_column(server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
