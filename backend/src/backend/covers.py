"""Cover images: check an upload, crop it to the cover shape, save it, and delete it again."""

import io
import re
import secrets
from pathlib import Path

from fastapi import HTTPException
from PIL import Image, ImageOps

from backend.config import settings

# Twice the size covers are drawn on the site (195 × 245), so they stay sharp on
# high-density screens such as phones and Retina Macs.
COVER_SIZE = (390, 490)

# The biggest file we accept: 5 MB.
MAX_BYTES = 5 * 1024 * 1024

# The biggest picture we accept: 50 megapixels, about 8000 × 6000. A small file can
# hold a huge picture (a PNG of one colour compresses to almost nothing), and opening
# it takes 4 bytes of memory per pixel, so this check comes before the opening.
MAX_PIXELS = 50_000_000

# Pillow's names for the formats we accept: what the file really is, not what it's called.
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}

# Covers are served by GET /api/covers/{filename} (routers/covers.py).
URL_PREFIX = "/api/covers/"

# A saved cover's file name: the book's id, a dash, 8 random characters (0-9, a-f), ".webp".
FILE_NAME = re.compile(r"[a-z0-9-]+-[0-9a-f]{8}\.webp")

NOT_AN_IMAGE = "That file isn’t a JPEG, PNG or WebP image we can open."
TOO_MANY_PIXELS = "That image has more than 50 megapixels."


def covers_dir() -> Path:
    """The folder that holds the cover files: uploads/covers/."""
    return settings.uploads_dir / "covers"


def read_upload(file) -> bytes:
    """All of an uploaded file, or 413 if it's bigger than MAX_BYTES."""
    # Reading one byte more than allowed is enough to know it's too big.
    data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="That image is bigger than 5 MB.")
    return data


def make_cover(data: bytes) -> bytes:
    """Turn an uploaded image into a cover: 390 × 490 pixels, as WebP.

    The image is cropped from the middle to the cover's shape, so nothing is
    squashed. Answers 415 if it isn't a JPEG, PNG or WebP image, and 413 if it has
    more than MAX_PIXELS pixels.
    """
    try:
        # open() only reads the start of the file (the format and the size)...
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ALLOWED_FORMATS:
                raise HTTPException(status_code=415, detail=NOT_AN_IMAGE)
            if image.width * image.height > MAX_PIXELS:
                raise HTTPException(status_code=413, detail=TOO_MANY_PIXELS)

            # JPEGs only: decode at a smaller size straight away (a half, quarter or
            # eighth), as long as it's still bigger than 1000 × 1000. Faster, less memory.
            image.draft("RGB", (1000, 1000))

            # ...and this reads the rest. A broken or cut-off file fails here.
            image.load()

            # Phones save photos sideways, with a note saying which way is up. Follow it.
            upright = ImageOps.exif_transpose(image)

            # Transparent parts (PNG and WebP can have them) become white, not black.
            with_alpha = upright.convert("RGBA")
            background = Image.new("RGBA", with_alpha.size, "white")
            flat = Image.alpha_composite(background, with_alpha).convert("RGB")

            # Crop the middle to the cover's shape, then shrink it to COVER_SIZE.
            cover = ImageOps.fit(flat, COVER_SIZE, Image.Resampling.LANCZOS)
    except Image.DecompressionBombError:
        # Pillow's own limit, for pictures even bigger than ours (over 179 megapixels).
        raise HTTPException(status_code=413, detail=TOO_MANY_PIXELS) from None
    except (OSError, SyntaxError, ValueError, EOFError):
        # Not an image at all (Pillow's UnidentifiedImageError is an OSError), or a
        # broken one: Pillow reports a cut-off or damaged file with one of these.
        raise HTTPException(status_code=415, detail=NOT_AN_IMAGE) from None

    output = io.BytesIO()
    cover.save(output, "WEBP", quality=85)
    return output.getvalue()


def save_cover(book_id: str, webp: bytes) -> str:
    """Save a cover file and return its URL, like /api/covers/moby-dick-1a2b3c4d.webp.

    Every upload gets a new name, so browsers never show an old cover they remember.
    """
    folder = covers_dir()
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{book_id}-{secrets.token_hex(4)}.webp"
    (folder / name).write_bytes(webp)
    return URL_PREFIX + name


def delete_cover(url: str | None) -> None:
    """Delete the file behind a cover URL, if it's one of ours and still there."""
    if url and url.startswith(URL_PREFIX):
        # Path(...).name keeps only the file name, so a URL can't point outside the folder.
        (covers_dir() / Path(url).name).unlink(missing_ok=True)
