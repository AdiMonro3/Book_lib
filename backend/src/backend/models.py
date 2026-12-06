from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import ARRAY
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

    # An uploaded cover image. Empty for now; publishers will set it later.
    cover_url: Mapped[str | None]

    # Filled in by PostgreSQL itself when the row is first saved.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class User(Base):
    # "user" is a reserved word in PostgreSQL, so the table gets a longer name.
    __tablename__ = "user_account"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    # Saved in lowercase (schemas.py does that), so each address is one account.
    email: Mapped[str] = mapped_column(unique=True)
    # Never the password itself: only its Argon2 hash.
    password_hash: Mapped[str]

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
