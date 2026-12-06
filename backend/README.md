# Shelf API

The backend for **Shelf**, a website for browsing classic books. It's a FastAPI app that serves the book catalog from PostgreSQL. It can search, filter by genre and year, and sort, and it gives the per-genre counts that the library sidebar shows. It also handles accounts (sign-up, login with a secure cookie, and logout) and each reader's bookshelf of saved books, which they can sort into shelves they name themselves.

## What you need

- Python 3.13 and [uv](https://docs.astral.sh/uv/)
- PostgreSQL 15 or newer, running on `localhost:5432`

## Set up

Run everything from the `backend/` folder.

1. Install the dependencies:

   ```sh
   uv sync
   ```

2. Create the database, plus a second one for the tests:

   ```sh
   createdb shelf
   createdb shelf_test
   ```

3. Copy the example settings:

   ```sh
   cp .env.example .env
   ```

   Open `.env`, put your PostgreSQL username in `DB_URL`, and paste a random secret after `JWT_SECRET=`. Make one with:

   ```sh
   uv run python -c "import secrets; print(secrets.token_hex(32))"
   ```

4. Create the tables, then load the books:

   ```sh
   uv run alembic upgrade head
   uv run python -m backend.seed
   ```

   The seed prints `Seeded 6 genres and 12 books.` Both commands are safe to run again.

## Run it

```sh
uv run fastapi dev src/backend/main.py
```

Then open:

- http://localhost:8000/api/books for the API
- http://localhost:8000/docs for interactive docs, where you can try every endpoint

To run it together with the website, see the [README one folder up](../README.md).

## Endpoints

| Method | Path | Returns |
|---|---|---|
| GET | `/api/health` | `{"status": "ok", "database": "ok"}`, or 503 if PostgreSQL can't be reached |
| GET | `/api/genres` | The 6 genres, in sidebar order |
| GET | `/api/books` | The matching books, plus `total` and `genreCounts` |
| GET | `/api/books/{book_id}` | One book, or 404 |
| POST | `/api/auth/register` | Creates an account and logs you in: 201 with `id`, `name` and `email`, 409 if the email is taken, 422 if a field is invalid |
| POST | `/api/auth/login` | Logs you in: 200 with the account, or 401 `Wrong email or password.` |
| POST | `/api/auth/logout` | Logs you out: 204 |
| GET | `/api/auth/me` | The logged-in account, or 401 `Not logged in.` |
| GET | `/api/me/shelf` | Your saved books, the newest first |
| PUT | `/api/me/shelf/{book_id}` | Saves a book to your shelf: 204, or 404 for an unknown book. Saving it again changes nothing |
| DELETE | `/api/me/shelf/{book_id}` | Takes a book off your bookshelf, and off every shelf it was on: 204, even if it wasn't there |
| GET | `/api/me/shelves` | Your own shelves, alphabetically, each with `id`, `name` and `bookIds` |
| POST | `/api/me/shelves` | Makes a shelf from `{"name": "Favourites"}` (1–40 characters): 201, or 409 if you already have one with that name, ignoring capitals |
| PATCH | `/api/me/shelves/{shelf_id}` | Renames a shelf: 200, or 409 if the name is taken |
| DELETE | `/api/me/shelves/{shelf_id}` | Deletes a shelf: 204. Its books stay on your bookshelf |
| PUT | `/api/me/shelves/{shelf_id}/books/{book_id}` | Puts a book on a shelf, and saves it to your bookshelf if it wasn't: 204 |
| DELETE | `/api/me/shelves/{shelf_id}/books/{book_id}` | Takes a book off a shelf. It stays on your bookshelf: 204 |

`/api/books` takes these query parameters, all optional:

| Parameter | Example | Meaning |
|---|---|---|
| `q` | `austen` | Search titles, authors and genre names, ignoring capitals |
| `genres` | `romance,mystery` | Only these genres |
| `from`, `to` | `1900`, `1949` | Year range, both included |
| `sort` | `year-desc` | `title-asc` (default), `title-desc`, `author-asc`, `year-asc` or `year-desc` |

For example, `/api/books?genres=romance&to=1899&sort=year-asc` gives the romance novels from before 1900, oldest first.

`/api/auth/register` takes a JSON body: `{"name": "Ada Lovelace", "email": "ada@example.com", "password": "at least 8 characters"}`. Emails are saved in lowercase, and passwords only as Argon2 hashes.

`/api/auth/login` takes `{"email": "...", "password": "..."}`. Register and login both answer with a `shelf_session` cookie that keeps you logged in for 7 days. It holds a signed token (a JWT) and is `HttpOnly`, so the page's JavaScript can't read it. When the site is deployed on https, set `COOKIE_SECURE=true` in `.env`. The page can't read the cookie, so it asks `GET /api/auth/me` who's logged in.

The `/api/me/shelf` endpoints need a login (401 without one) and always work on the shelf of whoever is logged in. There's no user id in the URL, so nobody can see or change someone else's shelf.

The `/api/me/shelves` endpoints manage shelves you name yourself, like "Favourites". Each one is a section of your bookshelf: a book can be on several, and every book on one is also a saved book. PostgreSQL enforces that itself, through `shelf_book`'s foreign keys. Someone else's shelf id gets the same 404 as one that doesn't exist.

## Endpoints that need a login

Add a `CurrentUser` parameter. FastAPI then answers 401 to anyone who isn't logged in, and hands your function the logged-in `User`. `routers/shelf.py` is a full example:

```python
from backend.security import CurrentUser


@router.get("/greeting")
def greeting(user: CurrentUser) -> dict:
    """Say hello to whoever is logged in."""
    return {"message": f"Hello, {user.name}!"}
```

## Test and lint

```sh
uv run pytest
uv run ruff check
uv run ruff format
```

The tests use the `shelf_test` database. On every run they empty it, build the tables by running every migration, and load the data, so they never touch your `shelf` data.

## Changing the tables

Tables are only ever changed through Alembic migrations, never by hand:

1. Change the model in `src/backend/models.py`.
2. Let Alembic write the migration, then read the new file in `migrations/versions/`:

   ```sh
   uv run alembic revision --autogenerate -m "describe the change"
   ```

3. Apply it to your database:

   ```sh
   uv run alembic upgrade head
   ```

To undo the last migration, run `uv run alembic downgrade -1`. `uv run pytest` fails if `models.py` and the migrations disagree.

## Project layout

```
alembic.ini        Alembic's settings
migrations/        env.py, and versions/ with one file per table change
data/              genres.json and books.json, the data that seed.py loads
src/backend/
  main.py          creates the app and plugs in the routers
  routers/         the endpoints, one file per group
  catalog.py       the SQL for searching, filtering, sorting and counting
  schemas.py       the JSON shapes the API takes in and sends back
  security.py      password hashing and login tokens
  models.py        the database tables
  db.py            the database connection
  config.py        reads the settings from .env
  seed.py          loads data/ into the tables
tests/             the pytest tests
```
