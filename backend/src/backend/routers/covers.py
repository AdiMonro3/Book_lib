from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from fastapi.responses import FileResponse

from backend.covers import FILE_NAME, covers_dir
from backend.schemas import ErrorMessage

router = APIRouter(prefix="/api/covers", tags=["covers"])

# A cover's file never changes: a new upload gets a new name. So browsers may keep
# it for a year without asking again.
KEEP_FOR_A_YEAR = "public, max-age=31536000, immutable"


@router.get(
    "/{filename}",
    response_class=FileResponse,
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
) -> FileResponse:
    """An uploaded cover image. Each book's `coverUrl` points here."""
    # Only names our own uploads have, so "../.env" or "x/y" can never reach a file.
    path = covers_dir() / filename
    if not FILE_NAME.fullmatch(filename) or not path.is_file():
        raise HTTPException(status_code=404, detail="Cover not found")
    return FileResponse(
        path, media_type="image/webp", headers={"Cache-Control": KEEP_FOR_A_YEAR}
    )
