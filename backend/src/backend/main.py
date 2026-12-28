from fastapi import FastAPI

from backend.config import settings
from backend.limits import RequestSizeLimit, SafetyHeaders
from backend.routers import (
    applications,
    auth,
    bookmarks,
    books,
    companion,
    covers,
    genres,
    health,
    lore,
    publisher,
    reading,
    review,
    shelf,
    shelves,
    upload_review,
    uploads,
)
from backend.website import website_router

DESCRIPTION = """
The API behind the **Shelf** website: search, filter and sort classic books,
create an account to log in, save books to your own bookshelf, and sort them
into shelves you name yourself. Readers can apply to become publishers; once an
admin approves them, publishers can upload covers for their books, and EPUBs that
bring a book's whole text. Anyone can read a book whose text is published, and logged-in
readers keep their place and bookmarks on every device. Once a book is prepared for it,
the reading companion answers questions and recaps the story, using only what the reader
has read so far, and shows a map of the people and places they've met.

All data lives in PostgreSQL. JSON keys are camelCase (`coverUrl`, `genreCounts`),
so the frontend can use them as they are.

Logging in sets an httpOnly cookie, `shelf_session`, which the browser sends with
every request. Endpoints that need a login answer **401** without it.
"""

TAGS = [
    {"name": "health", "description": "Is the API up, and can it reach the database?"},
    {"name": "genres", "description": "The genre list for the library sidebar."},
    {"name": "books", "description": "Search the catalog, or fetch one book."},
    {"name": "auth", "description": "Sign up, log in and out, see who's logged in."},
    {"name": "shelf", "description": "Your bookshelf: list, save and remove books."},
    {
        "name": "shelves",
        "description": 'Shelves you name yourself, like "Favourites": sections of your bookshelf.',
    },
    {
        "name": "publisher",
        "description": "For publisher accounts: the books you publish, and their covers.",
    },
    {"name": "covers", "description": "The cover images publishers uploaded."},
    {
        "name": "applications",
        "description": "Apply to become a publisher, and see how it's going.",
    },
    {
        "name": "uploads",
        "description": "For publishers and admins: upload an EPUB, check it, send it for review.",
    },
    {
        "name": "admin",
        "description": "For admins: approve or reject applications, publish or reject uploads.",
    },
    {"name": "reading", "description": "Your place in each book, and your bookmarks."},
    {
        "name": "companion",
        "description": 'The reading companion: ask the book, or "Where was I?". '
        "Answers use only what you've read, and stream back as server-sent events.",
    },
    {
        "name": "lore",
        "description": "The lore map: the people, places and groups you've met so far.",
    },
]

app = FastAPI(
    title="Shelf API",
    version="0.1.0",
    description=DESCRIPTION,
    openapi_tags=TAGS,
)

app.include_router(health.router)
app.include_router(genres.router)
app.include_router(books.router)
app.include_router(auth.router)
app.include_router(shelf.router)
app.include_router(shelves.router)
app.include_router(publisher.router)
app.include_router(covers.router)
app.include_router(applications.router)
app.include_router(review.router)
app.include_router(uploads.router)
app.include_router(upload_review.router)
app.include_router(reading.router)
app.include_router(bookmarks.router)
app.include_router(companion.router)
app.include_router(lore.router)

# Every request passes through these first: too-big ones are refused before they're
# read, and every answer gets the safety headers.
app.add_middleware(RequestSizeLimit)
app.add_middleware(SafetyHeaders)

# Online, the API serves the website too (website.py). It's added last, so every
# /api address above is matched first.
if settings.site_dir:
    app.include_router(website_router(settings.site_dir))
