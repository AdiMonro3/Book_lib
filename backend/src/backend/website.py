"""The built website (`npm run build`), served by the API at the same address.

On your Mac, Vite serves the website and passes /api on to the API. Online there's one
server, so the API serves both: the files the build made, and index.html for every page
address (/library, /books/moby-dick/read/3, ...), where React Router shows the page.
"""

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

# Files in assets/ have a fingerprint in their names (index-4f3a9c1b.js) that changes
# whenever what's inside does, so browsers may keep them for a year.
KEEP_FOR_A_YEAR = "public, max-age=31536000, immutable"

# Everything else, index.html above all, is checked again on every visit, so a new
# version of the site shows at once.
CHECK_EVERY_TIME = "no-cache"


def website_router(folder: Path) -> APIRouter:
    """The website in `folder` (with index.html in it), as a router to add after the API's."""
    root = folder.resolve()
    router = APIRouter()

    # HEAD too: some uptime checkers ask with HEAD (the headers without the file).
    @router.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def website(path: str) -> FileResponse:
        # An /api address no endpoint answered: a JSON 404, not a web page.
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")

        # A file the build made, like /favicon.svg or /assets/index-4f3a9c1b.js.
        # resolve() follows any "..", and is_relative_to() refuses what's outside root.
        file = (root / path).resolve()
        if path and file.is_file() and file.is_relative_to(root):
            cache = KEEP_FOR_A_YEAR if path.startswith("assets/") else CHECK_EVERY_TIME
            return FileResponse(file, headers={"Cache-Control": cache})

        # A fingerprinted file that isn't there (from an older version) is a real 404.
        if path.startswith("assets/"):
            raise HTTPException(status_code=404, detail="Not Found")

        # Any other address is a page of the site: index.html, and React does the rest.
        return FileResponse(
            root / "index.html", headers={"Cache-Control": CHECK_EVERY_TIME}
        )

    return router
