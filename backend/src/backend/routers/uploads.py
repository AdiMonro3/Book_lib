from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Path, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import defer

from backend.db import SessionDep
from backend.models import EpubUpload, Genre, User
from backend.schemas import (
    ErrorMessage,
    UploadBrief,
    UploadChapterText,
    UploadPatch,
    UploadRead,
)
from backend.security import CurrentUploader, CurrentUser
from backend.uploads import (
    TICKED_CHAPTERS,
    check_can_edit,
    check_ready,
    create_upload,
    discard,
    find_book_for,
    find_upload,
    read_upload,
    to_upload_brief,
    to_upload_read,
)

# Publishers and admins upload EPUBs here, and check what was read from them. A publisher
# then sends theirs for review; an admin publishes it (routers/upload_review.py).
router = APIRouter(
    prefix="/api/uploads",
    tags=["uploads"],
    responses={
        401: {"model": ErrorMessage, "description": "Nobody is logged in"},
        403: {"model": ErrorMessage, "description": "Not allowed to do this"},
    },
)

UploadId = Annotated[
    int,
    Path(
        description="The upload's id, from the list.",
        openapi_examples={"first": {"summary": "An upload", "value": 1}},
    ),
]

NOT_FOUND = {
    404: {"model": ErrorMessage, "description": "No upload of yours has this id"}
}


@router.post(
    "",
    status_code=201,
    responses={
        413: {"model": ErrorMessage, "description": "Over 25 MB"},
        422: {
            "model": ErrorMessage,
            "description": "Not an EPUB we can read, or no such book",
        },
    },
)
def upload_epub(
    file: Annotated[UploadFile, File(description="An EPUB file, up to 25 MB.")],
    user: CurrentUploader,
    session: SessionDep,
    book_id: Annotated[
        str | None,
        Form(
            alias="bookId",
            description="The existing book this is the text of. Leave it out for a new book.",
        ),
    ] = None,
) -> UploadRead:
    """Upload an EPUB. It's read straight away and saved as a draft to check.

    Read from it: the title, author, language, description, cover and chapters. Check
    the rest by hand on the review page: an EPUB's date is when the ebook was made,
    not when the book was first published.
    """
    book = find_book_for(session, user, book_id) if book_id else None
    data = read_upload(file.file)
    upload = create_upload(session, user, data, file.filename or "book.epub", book)
    return to_upload_read(session, upload)


@router.get("")
def list_uploads(user: CurrentUploader, session: SessionDep) -> list[UploadBrief]:
    """Your uploads, the newest first, with how each is going."""
    rows = session.execute(
        select(EpubUpload, TICKED_CHAPTERS)
        .options(defer(EpubUpload.chapters))
        .where(EpubUpload.uploader_id == user.id)
        .order_by(EpubUpload.created_at.desc(), EpubUpload.id.desc())
    )
    return [to_upload_brief(session, upload, count) for upload, count in rows]


@router.get("/{upload_id}", responses=NOT_FOUND)
def get_upload(
    upload_id: UploadId, user: CurrentUser, session: SessionDep
) -> UploadRead:
    """One of your uploads (admins: anyone's), with its details, chapters and warnings.

    `problems` lists what must be fixed before it can be sent or published."""
    return to_upload_read(session, find_upload(session, user, upload_id))


@router.get("/{upload_id}/chapters/{position}", responses=NOT_FOUND)
def preview_chapter(
    upload_id: UploadId,
    position: Annotated[
        int, Path(ge=1, description="Which chapter found: 1 is the first.")
    ],
    user: CurrentUser,
    session: SessionDep,
) -> UploadChapterText:
    """One chapter found in the upload, with its text, to check it reads well."""
    upload = find_upload(session, user, upload_id)
    if position > len(upload.chapters):
        raise HTTPException(status_code=404, detail="Chapter not found")
    chapter = upload.chapters[position - 1]
    return UploadChapterText(
        position=position,
        label=chapter["label"],
        title=chapter["title"],
        part=chapter["part"],
        words=chapter["words"],
        include=chapter["include"],
        html=chapter["html"],
    )


@router.patch(
    "/{upload_id}",
    responses={
        **NOT_FOUND,
        409: {"model": ErrorMessage, "description": "It can't be changed now"},
        422: {"model": ErrorMessage, "description": "A field is invalid"},
    },
)
def update_upload(
    upload_id: UploadId, patch: UploadPatch, user: CurrentUser, session: SessionDep
) -> UploadRead:
    """Correct the details, choose the book it's for, and tick or rename chapters.

    Only what's sent changes. Its uploader can change it while it's a draft or rejected;
    an admin also while it's waiting for review."""
    upload = find_upload(session, user, upload_id)
    check_can_edit(user, upload)
    uploader = session.get(User, upload.uploader_id)
    details = dict(upload.details)

    if "book_id" in patch.model_fields_set and patch.book_id != upload.book_id:
        book = (
            find_book_for(session, uploader, patch.book_id) if patch.book_id else None
        )
        upload.book_id = book.id if book else None
        # A new book uses the EPUB's cover at first; an existing one keeps its own.
        details["use_cover"] = book is None and upload.cover_url is not None
        if book is not None:
            details["genre"] = book.genre_slug

    if patch.details is not None:
        changes = patch.details.model_dump(exclude_unset=True)
        genre = changes.get("genre")
        if genre is not None and session.get(Genre, genre) is None:
            raise HTTPException(
                status_code=422, detail=f"No genre has the slug {genre}."
            )
        if "use_cover" in changes:
            changes["use_cover"] = (
                bool(changes["use_cover"]) and upload.cover_url is not None
            )
        details |= changes

    if patch.chapters is not None:
        if len(patch.chapters) != len(upload.chapters):
            raise HTTPException(
                status_code=422,
                detail=f"Send one entry for each of the {len(upload.chapters)} chapters.",
            )
        chapters = []
        for old, change in zip(upload.chapters, patch.chapters, strict=True):
            title = change.title if "title" in change.model_fields_set else old["title"]
            # A chapter needs a name: an empty title is only allowed if it has a label.
            if not title and not old["label"]:
                title = old["title"]
            chapters.append({**old, "include": change.include, "title": title})
        # A new list, so SQLAlchemy sees the change and saves it.
        upload.chapters = chapters

    upload.details = details
    session.commit()
    return to_upload_read(session, upload)


@router.post(
    "/{upload_id}/submit",
    responses={
        **NOT_FOUND,
        409: {"model": ErrorMessage, "description": "Already waiting, or published"},
        422: {"model": ErrorMessage, "description": "Something must be fixed first"},
    },
)
def submit(upload_id: UploadId, user: CurrentUser, session: SessionDep) -> UploadRead:
    """Send your upload to the admins for review. They publish it or say what to change."""
    upload = find_upload(session, user, upload_id)
    if upload.uploader_id != user.id:
        raise HTTPException(
            status_code=403, detail="Only its uploader can send it for review."
        )
    if upload.status == "submitted":
        raise HTTPException(status_code=409, detail="It’s already waiting for review.")
    if upload.status == "published":
        raise HTTPException(status_code=409, detail="It’s already published.")
    check_ready(session, upload, "sent for review")
    upload.status = "submitted"
    upload.submitted_at = func.now()
    upload.reason = None
    upload.decided_at = None
    upload.decided_by_id = None
    session.commit()
    return to_upload_read(session, upload)


@router.delete(
    "/{upload_id}",
    status_code=204,
    responses={
        **NOT_FOUND,
        409: {"model": ErrorMessage, "description": "Waiting for review, or published"},
    },
)
def discard_upload(upload_id: UploadId, user: CurrentUser, session: SessionDep) -> None:
    """Discard your draft or rejected upload, and the file you uploaded."""
    upload = find_upload(session, user, upload_id)
    if upload.uploader_id != user.id:
        raise HTTPException(status_code=403, detail="Only its uploader can discard it.")
    if upload.status not in {"draft", "rejected"}:
        raise HTTPException(
            status_code=409,
            detail="Only drafts and rejected uploads can be discarded.",
        )
    discard(session, upload)
