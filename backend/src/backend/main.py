from fastapi import FastAPI

from backend.routers import auth, books, genres, health, shelf, shelves

DESCRIPTION = """
The API behind the **Shelf** website: search, filter and sort classic books,
create an account to log in, save books to your own bookshelf, and sort them
into shelves you name yourself.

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
