"""EPUB uploads: from an uploaded file to a draft, and from a checked draft to a book.

    upload ──► read it (epub.py) ──► a draft ──► corrected by hand ──► published
                                       │          (year, genre,           │
                                       │           which chapters)        ▼
                                       └── the file in uploads/epubs/   a new book, or new
                                                                         text for an old one

Shared by the uploader's endpoints (routers/uploads.py), the admin's
(routers/upload_review.py) and the admin command (admin.py). Like covers.py, these
functions answer with an HTTPException when something can't be done.
"""

import io
import re
import secrets
import unicodedata
import zlib
from datetime import date
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import cast, delete, func, literal, select
from sqlalchemy.dialects.postgresql import JSONPATH
from sqlalchemy.orm import Session

from backend.applications import brief
from backend.config import settings
from backend.covers import delete_cover, make_cover, save_cover
from backend.epub import EpubError, read_epub
from backend.models import Book, Chapter, EpubUpload, Genre, User
from backend.schemas import (
    RequestedBook,
    UploadBrief,
    UploadChapter,
    UploadDetails,
    UploadRead,
)

# The biggest EPUB we accept. Most are under 2 MB; illustrated ones can be 20.
MAX_BYTES = 25 * 1024 * 1024

# What each status allows. Uploaders change their own drafts, and rejected uploads to
# send again. Admins may also correct one that's waiting for them.
UPLOADER_CAN_EDIT = {"draft", "rejected"}
ADMIN_CAN_EDIT = {"draft", "submitted", "rejected"}

# The colours of the 12 drawn covers: a new book gets one of these pairs.
COVER_COLOURS = [
    ("#745b48", "#f0e4cc"),
    ("#e9d99d", "#3c4c3b"),
    ("#d8e5a9", "#264d3c"),
    ("#8b9a6c", "#fff2cf"),
    ("#4b5550", "#e5e3c7"),
    ("#92717d", "#fff0db"),
    ("#d5b7ad", "#59382f"),
    ("#486977", "#ede8cf"),
    ("#ad533c", "#fff1d6"),
    ("#4b4a62", "#eae1d9"),
    ("#233d49", "#ebd292"),
    ("#3d6046", "#f0e9bd"),
]

# Words in an EPUB's subjects that suggest each genre, checked in this order.
GENRE_HINTS = [
    ("childrens-fiction", ("children", "juvenile", "nursery")),
    ("mystery", ("detective", "mystery", "crime", "murder")),
    ("horror", ("horror", "ghost", "gothic", "monster", "vampire", "supernatural")),
    ("romance", ("love stories", "romance", "courtship")),
    ("essays", ("essays",)),
    ("literary-fiction", ("fiction", "novel")),
]

# "published in 1924", "first appeared in 1851": a year in the description to suggest.
YEAR_IN_TEXT = re.compile(
    r"\b(?:published|written|appeared|serialized|serialised|released)\b[^.]{0,60}?\b(1\d{3})\b",
    re.IGNORECASE,
)


def epubs_dir() -> Path:
    """The folder that keeps the uploaded EPUB files: uploads/epubs/."""
    return settings.uploads_dir / "epubs"


def read_upload(file) -> bytes:
    """All of an uploaded EPUB, or 413 if it's bigger than MAX_BYTES."""
    data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="That EPUB is bigger than 25 MB.")
    return data


# ---- Who may do what ----


def may_add_text_to(user: User, book: Book) -> bool:
    """Admins may add text to any book; a publisher only to the books they publish."""
    return user.is_admin or (user.role == "publisher" and book.publisher_id == user.id)


def find_book_for(session: Session, user: User, book_id: str) -> Book:
    """The existing book an upload is for. 422 if there's none, 403 if it isn't theirs."""
    book = session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=422, detail=f"No book has the id {book_id}.")
    if not may_add_text_to(user, book):
        raise HTTPException(status_code=403, detail=f"You don’t publish {book.title}.")
    return book


def find_upload(session: Session, user: User, upload_id: int) -> EpubUpload:
    """An upload its uploader or an admin may see. 404 for anyone else, as if it didn't exist."""
    upload = session.get(EpubUpload, upload_id)
    if upload is None or (upload.uploader_id != user.id and not user.is_admin):
        raise HTTPException(status_code=404, detail="Upload not found")
    return upload


def check_can_edit(user: User, upload: EpubUpload) -> None:
    """409 unless this user may change this upload now."""
    if upload.uploader_id == user.id and upload.status in UPLOADER_CAN_EDIT:
        return
    if user.is_admin and upload.status in ADMIN_CAN_EDIT:
        return
    if upload.status == "published":
        detail = "This upload is published, so it can’t be changed."
    elif upload.status == "submitted":
        detail = "This upload is waiting for review, so it can’t be changed."
    else:
        detail = "Only its uploader can change this upload."
    raise HTTPException(status_code=409, detail=detail)


# ---- Suggestions ----


def suggest_genre(subjects: list[str]) -> str | None:
    words = " ".join(subjects).lower()
    for slug, hints in GENRE_HINTS:
        if any(hint in words for hint in hints):
            return slug
    return None


def suggest_year(description: str | None) -> int | None:
    match = YEAR_IN_TEXT.search(description or "")
    year = int(match[1]) if match else None
    return year if year and year <= date.today().year else None


def same_title(title: str) -> str:
    """A title reduced to its letters and digits, so "Moby Dick" matches "Moby-Dick"."""
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKD", title).casefold())


def suggested_book(session: Session, upload: EpubUpload) -> Book | None:
    """A book already on Shelf with this upload's title, that its uploader may add text to."""
    title = upload.details.get("title")
    if upload.book_id is not None or not title or upload.status == "published":
        return None
    uploader = session.get(User, upload.uploader_id)
    for book in session.scalars(select(Book)):
        if same_title(book.title) == same_title(title) and may_add_text_to(
            uploader, book
        ):
            return book
    return None


# ---- From a file to a draft ----


def create_upload(
    session: Session,
    user: User,
    data: bytes,
    original_name: str,
    book: Book | None = None,
) -> EpubUpload:
    """Read an uploaded EPUB and save it as a draft, with the file and its cover.

    `book`: the existing book it's the text of (already checked with find_book_for),
    or None for a new book. Answers 422 if the EPUB can't be read.
    """
    try:
        ebook = read_epub(io.BytesIO(data))
    except EpubError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    except (ValueError, OSError, RecursionError, EOFError):
        # Something in the zip we didn't foresee. Never a 500: the file is the problem.
        raise HTTPException(
            status_code=422, detail="That EPUB is damaged in a way we can’t read."
        ) from None

    details = ebook.details
    warnings = list(ebook.warnings)
    year = suggest_year(details.description)
    ebook_year = (details.date or "")[:4]
    if year:
        warnings.append(
            f"The year ({year}) comes from the EPUB’s description: check it."
            + (
                f" The EPUB’s own date ({ebook_year}) is when the ebook was made."
                if ebook_year
                else ""
            )
        )

    # The EPUB's cover, made into a Shelf cover now, so the review page can show it.
    cover_url = None
    if ebook.cover:
        try:
            cover_url = save_cover("upload", make_cover(ebook.cover))
        except HTTPException:
            warnings.append(
                "The EPUB’s cover image couldn’t be used, so Shelf will draw one."
            )
    else:
        warnings.append("The EPUB has no cover image, so Shelf will draw one.")

    upload = EpubUpload(
        uploader_id=user.id,
        file_name=f"{secrets.token_hex(16)}.epub",
        original_name=Path(original_name or "book.epub").name[:200],
        book_id=book.id if book else None,
        details={
            "title": details.title or None,
            "author": " and ".join(details.authors) or None,
            "year": year,
            "genre": book.genre_slug if book else suggest_genre(details.subjects),
            "description": details.description,
            "language": details.language,
            # A new book uses the EPUB's cover; an existing one keeps its own unless asked.
            "use_cover": cover_url is not None and book is None,
            "identifier": details.identifier,
            "subjects": details.subjects,
            "ebook_date": details.date,
        },
        chapters=[
            {
                "label": chapter.label,
                "title": chapter.title,
                "part": chapter.part,
                "html": chapter.html,
                "words": chapter.words,
                "include": chapter.include,
            }
            for chapter in ebook.chapters
        ],
        warnings=warnings,
        cover_url=cover_url,
    )

    path = epubs_dir() / upload.file_name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    session.add(upload)
    try:
        session.commit()
    except Exception:
        # Not saved, so nothing points at the files: delete them again.
        path.unlink(missing_ok=True)
        delete_cover(cover_url)
        raise
    return upload


def discard(session: Session, upload: EpubUpload) -> None:
    """Delete a draft or rejected upload, with its file and cover."""
    file = epubs_dir() / Path(upload.file_name).name
    cover_url = upload.cover_url
    session.delete(upload)
    session.commit()
    file.unlink(missing_ok=True)
    delete_cover(cover_url)


# ---- Checking it's ready ----


def problems(session: Session, upload: EpubUpload) -> list[str]:
    """What must be fixed before this upload can be submitted or published."""
    found = []
    details = upload.details
    if upload.book_id is None:
        if not details.get("title"):
            found.append("Fill in the title.")
        if not details.get("author"):
            found.append("Fill in the author.")
        year = details.get("year")
        if year is None:
            found.append("Fill in the year the book was first published.")
        elif not 1000 <= year <= date.today().year:
            found.append(f"The year should be between 1000 and {date.today().year}.")
        if not details.get("genre") or session.get(Genre, details["genre"]) is None:
            found.append("Choose a genre.")
    elif upload.status != "published":
        book = session.get(Book, upload.book_id)
        uploader = session.get(User, upload.uploader_id)
        if book is None:
            found.append("The book it’s for was deleted: make it a new book instead.")
        elif not may_add_text_to(uploader, book):
            found.append(f"Its uploader no longer publishes {book.title}.")
    if not any(chapter["include"] for chapter in upload.chapters):
        found.append("Tick at least one chapter.")
    return found


def check_ready(session: Session, upload: EpubUpload, doing: str) -> None:
    """422 listing the problems, if there are any. `doing` is like "sent for review"."""
    found = problems(session, upload)
    if found:
        raise HTTPException(
            status_code=422,
            detail=f"It can’t be {doing} yet. " + " ".join(found),
        )


# ---- From a draft to a book ----


def slugify(title: str) -> str:
    """ "A Room of One’s Own" → "a-room-of-ones-own", like the other books' ids."""
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    plain = re.sub(r"['’]", "", plain.lower())
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:80].strip("-") or "book"


def new_book_id(session: Session, title: str) -> str:
    """An id for a new book, from its title: moby-dick, or moby-dick-2 if that's taken."""
    base = slugify(title)
    candidate, number = base, 2
    while session.get(Book, candidate) is not None:
        candidate, number = f"{base}-{number}", number + 1
    return candidate


def cover_lines(title: str) -> list[str]:
    """The title in capitals, in lines of up to 11 letters, for a drawn cover. At most 4."""
    lines: list[str] = []
    for word in title.upper().split():
        if lines and len(lines[-1]) + 1 + len(word) <= 11:
            lines[-1] += " " + word
        else:
            lines.append(word)
    if len(lines) > 4:
        lines = lines[:3] + [lines[3] + "…"]
    return lines


def title_size(lines: list[str]) -> float:
    """How big a drawn cover's title can be, so its longest line still fits."""
    longest = max(len(line) for line in lines)
    size = 25 if longest <= 9 else 20 if longest <= 11 else 18 if longest <= 12 else 15
    return min(size, 20) if len(lines) >= 4 else size


def publish(session: Session, upload: EpubUpload, admin: User) -> Book:
    """Put the upload's ticked chapters on Shelf, all at once (one transaction).

    A new book is created, with an id from its title. An existing book keeps its title,
    author, year and genre, and its chapters are replaced.
    """
    check_ready(session, upload, "published")
    details = upload.details
    uploader = session.get(User, upload.uploader_id)

    if upload.book_id is None:
        book_id = new_book_id(session, details["title"])
        lines = cover_lines(details["title"])
        bg, ink = COVER_COLOURS[zlib.crc32(book_id.encode()) % len(COVER_COLOURS)]
        book = Book(
            id=book_id,
            title=details["title"],
            author=details["author"],
            genre_slug=details["genre"],
            year=details["year"],
            cover_bg=bg,
            cover_ink=ink,
            cover_lines=lines,
            cover_title_size=title_size(lines),
            # A publisher publishes the books they upload. An admin's new book has no
            # publisher until one is given (admin.py give-book).
            publisher_id=uploader.id if uploader.role == "publisher" else None,
        )
        session.add(book)
        session.flush()
    else:
        book = session.get(Book, upload.book_id)

    # Replace any chapters the book had with the ticked ones, numbered from 1.
    session.execute(delete(Chapter).where(Chapter.book_id == book.id))
    words_before = 0
    included = [chapter for chapter in upload.chapters if chapter["include"]]
    for position, chapter in enumerate(included, 1):
        session.add(
            Chapter(
                book_id=book.id,
                position=position,
                label=chapter["label"],
                title=chapter["title"],
                part=chapter["part"],
                html=chapter["html"],
                word_count=chapter["words"],
                words_before=words_before,
            )
        )
        words_before += chapter["words"]
    book.chapter_count = len(included)
    book.word_count = words_before
    # The companion's passages, summaries and lore went with the old chapters: it has to be
    # prepared again for the new text.
    book.ai_status = "none"
    book.ai_prepared_at = None
    book.description = details.get("description") or book.description
    book.language = details.get("language") or book.language

    # The cover: the EPUB's, if it's wanted. Otherwise its file isn't needed any more.
    old_cover = None
    unused_cover = None
    if details.get("use_cover") and upload.cover_url:
        old_cover, book.cover_url = book.cover_url, upload.cover_url
    else:
        unused_cover, upload.cover_url = upload.cover_url, None

    upload.status = "published"
    upload.book_id = book.id
    upload.reason = None
    upload.decided_at = func.now()
    upload.decided_by_id = admin.id
    session.commit()

    for url in (old_cover, unused_cover):
        if url and url != book.cover_url:
            delete_cover(url)
    return book


# ---- As the API shows them ----


def requested(book: Book | None) -> RequestedBook | None:
    return (
        RequestedBook(id=book.id, title=book.title, author=book.author)
        if book
        else None
    )


def to_upload_read(session: Session, upload: EpubUpload) -> UploadRead:
    details = upload.details
    return UploadRead(
        id=upload.id,
        status=upload.status,
        original_name=upload.original_name,
        uploader=brief(session.get(User, upload.uploader_id)),
        book=requested(session.get(Book, upload.book_id) if upload.book_id else None),
        details=UploadDetails(
            title=details.get("title"),
            author=details.get("author"),
            year=details.get("year"),
            genre=details.get("genre"),
            description=details.get("description"),
            language=details.get("language"),
            use_cover=bool(details.get("use_cover")),
            identifier=details.get("identifier"),
            subjects=details.get("subjects") or [],
            ebook_date=details.get("ebook_date"),
        ),
        chapters=[
            UploadChapter(
                position=position,
                label=chapter["label"],
                title=chapter["title"],
                part=chapter["part"],
                words=chapter["words"],
                include=chapter["include"],
            )
            for position, chapter in enumerate(upload.chapters, 1)
        ],
        warnings=upload.warnings,
        cover_url=upload.cover_url,
        problems=problems(session, upload),
        suggested_book=requested(suggested_book(session, upload)),
        reason=upload.reason,
        created_at=upload.created_at,
        submitted_at=upload.submitted_at,
        decided_at=upload.decided_at,
        decided_by=brief(session.get(User, upload.decided_by_id))
        if upload.decided_by_id
        else None,
    )


def to_upload_brief(
    session: Session, upload: EpubUpload, chapter_count: int
) -> UploadBrief:
    return UploadBrief(
        id=upload.id,
        status=upload.status,
        title=upload.details.get("title"),
        author=upload.details.get("author"),
        original_name=upload.original_name,
        uploader=brief(session.get(User, upload.uploader_id)),
        book=requested(session.get(Book, upload.book_id) if upload.book_id else None),
        chapter_count=chapter_count,
        cover_url=upload.cover_url,
        reason=upload.reason,
        created_at=upload.created_at,
        submitted_at=upload.submitted_at,
        decided_at=upload.decided_at,
    )


# How many chapters are ticked, counted by PostgreSQL, so lists don't load every chapter's text.
TICKED_CHAPTERS = func.jsonb_array_length(
    func.jsonb_path_query_array(
        EpubUpload.chapters, cast(literal("$[*] ? (@.include == true)"), JSONPATH)
    )
)
