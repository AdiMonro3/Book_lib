from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import defer

from backend.db import SessionDep
from backend.models import EpubUpload
from backend.routers.uploads import UploadId
from backend.schemas import ErrorMessage, RejectIn, UploadBrief, UploadRead
from backend.security import CurrentAdmin
from backend.uploads import TICKED_CHAPTERS, publish, to_upload_brief, to_upload_read

# For admins (CurrentAdmin): the uploads waiting for review. Publish them, or reject them
# with a reason the uploader sees.
router = APIRouter(
    prefix="/api/admin/uploads",
    tags=["admin"],
    responses={
        401: {"model": ErrorMessage, "description": "Nobody is logged in"},
        403: {"model": ErrorMessage, "description": "Not an admin"},
    },
)

# How many decided uploads the list shows, after the waiting ones.
RECENT = 30


def find_upload(session: SessionDep, upload_id: int) -> EpubUpload:
    upload = session.get(EpubUpload, upload_id)
    if upload is None:
        raise HTTPException(status_code=404, detail="Upload not found")
    return upload


@router.get("")
def list_uploads(admin: CurrentAdmin, session: SessionDep) -> list[UploadBrief]:
    """The uploads waiting for review (oldest first), then the recently decided ones."""
    query = select(EpubUpload, TICKED_CHAPTERS).options(defer(EpubUpload.chapters))
    waiting = session.execute(
        query.where(EpubUpload.status == "submitted").order_by(
            EpubUpload.submitted_at, EpubUpload.id
        )
    ).all()
    decided = session.execute(
        query.where(EpubUpload.status.in_(["published", "rejected"]))
        .order_by(EpubUpload.decided_at.desc(), EpubUpload.id.desc())
        .limit(RECENT)
    ).all()
    return [
        to_upload_brief(session, upload, count)
        for upload, count in [*waiting, *decided]
    ]


@router.post(
    "/{upload_id}/publish",
    responses={
        404: {"model": ErrorMessage, "description": "No upload has this id"},
        409: {"model": ErrorMessage, "description": "Not waiting for review"},
        422: {"model": ErrorMessage, "description": "Something must be fixed first"},
    },
)
def publish_upload(
    upload_id: UploadId, admin: CurrentAdmin, session: SessionDep
) -> UploadRead:
    """Publish an upload: a new book appears in the library, or an existing book gets this
    text. An admin may also publish their own drafts without sending them for review."""
    upload = find_upload(session, upload_id)
    own_draft = upload.uploader_id == admin.id and upload.status in {
        "draft",
        "rejected",
    }
    if upload.status != "submitted" and not own_draft:
        raise HTTPException(
            status_code=409,
            detail=f"Only uploads waiting for review can be published. This one is {upload.status}.",
        )
    publish(session, upload, admin)
    return to_upload_read(session, upload)


@router.post(
    "/{upload_id}/reject",
    responses={
        404: {"model": ErrorMessage, "description": "No upload has this id"},
        409: {"model": ErrorMessage, "description": "Not waiting for review"},
    },
)
def reject_upload(
    upload_id: UploadId, reject_in: RejectIn, admin: CurrentAdmin, session: SessionDep
) -> UploadRead:
    """Reject an upload, with a reason its uploader sees. They can fix it and send it again."""
    upload = find_upload(session, upload_id)
    if upload.status != "submitted":
        raise HTTPException(
            status_code=409,
            detail=f"Only uploads waiting for review can be rejected. This one is {upload.status}.",
        )
    upload.status = "rejected"
    upload.reason = reject_in.reason
    upload.decided_at = func.now()
    upload.decided_by_id = admin.id
    session.commit()
    return to_upload_read(session, upload)
