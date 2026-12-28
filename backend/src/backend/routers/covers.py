from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Response

from backend.covers import FILE_NAME
from backend.db import SessionDep
from backend.files import find_file
from backend.schemas import ErrorMessage

router = APIRouter(prefix="/api/covers", tags=["covers"])

# A cover's file never changes: a new upload gets a new name. So browsers may keep
# it for a year without asking again.
KEEP_FOR_A_YEAR = "public, max-age=31536000, immutable"


@router.get(
    "/{filename}",
    response_class=Response,
    responses={
        200: {"content": {"image/webp": {}}, "description": "The cover image"},
        404: {"model": ErrorMessage, "description": "No cover has this name"},
    },
)
def get_cover(
    filename: Annotated[
        str,
        Path(
            description="The file name from a book's `coverUrl`.",
            openapi_examples={
                "moby": {"summary": "A cover", "value": "moby-dick-1a2b3c4d.webp"}
            },
        ),
    ],
    session: SessionDep,
) -> Response:
    """An uploaded cover image. Each book's `coverUrl` points here."""
    # Only names our covers have, so no other kind of stored file (like an EPUB) is served.
    file = find_file(session, filename) if FILE_NAME.fullmatch(filename) else None
    if file is None:
        raise HTTPException(status_code=404, detail="Cover not found")
    return Response(
        file.data,
        media_type=file.media_type,
        headers={"Cache-Control": KEEP_FOR_A_YEAR},
    )
