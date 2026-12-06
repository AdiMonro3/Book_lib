# Shelf API

The backend for **Shelf**, a website for browsing classic books. It's a FastAPI app that serves the book catalog from PostgreSQL. It can search, filter by genre and year, and sort, and it gives the per-genre counts that the library sidebar shows. It also handles accounts (sign-up, login with a secure cookie, and logout) and each reader's bookshelf of saved books, which they can sort into shelves they name themselves. Readers can apply to become publishers; once an admin approves them, they can upload a real cover for each book they publish.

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
| POST | `/api/auth/register` | Creates an account and logs you in: 201 with `id`, `name`, `email`, `role` (`"reader"`) and `isAdmin`, 409 if the email is taken, 422 if a field is invalid |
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
| GET | `/api/publisher/books` | Publishers only: the books you publish, alphabetically. 403 for readers |
| PUT | `/api/publisher/books/{book_id}/cover` | Uploads a cover for one of your books, as a form with a `file` field: 200 with the book and its new `coverUrl`. 403 if it isn't your book, 413 if it's over 5 MB or 50 megapixels, 415 if it isn't a JPEG, PNG or WebP image |
| DELETE | `/api/publisher/books/{book_id}/cover` | Removes your book's cover, so the site draws one again: 200 with `coverUrl: null` |
| GET | `/api/covers/{filename}` | An uploaded cover (WebP), the file a book's `coverUrl` points to, or 404 |
| GET | `/api/me/publisher-application` | Your latest application to become a publisher, with its `status` (`pending`, `approved` or `rejected` with a `reason`), or `null` |
| GET | `/api/me/publisher-application/books` | Every book for the application form, with `available` false if it already has a publisher |
| POST | `/api/me/publisher-application` | Applies, from `{"houseName", "website", "message", "bookIds"}`: 201. 409 if you're already a publisher, already have one waiting, or a book is taken |
| DELETE | `/api/me/publisher-application` | Withdraws your waiting application: 204, or 404 if none is waiting |
| GET | `/api/admin/applications` | Admins only: every application, the waiting ones first, with who applied and who publishes each book now |
| POST | `/api/admin/applications/{application_id}/approve` | Admins only: the applicant becomes a publisher of the books still free. 409 if it was already decided |
| POST | `/api/admin/applications/{application_id}/reject` | Admins only: rejects it with `{"reason": "..."}`, which the applicant sees |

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

## Becoming a publisher

Every account starts as a reader. Readers become publishers like this:

1. **Apply.** A logged-in reader opens the website's Publisher page (`/publisher`, also "For publishers" in the footer). They fill in their publishing house, a website if they have one, how to check they're real, and tick the books they publish. Books that already have a publisher can't be ticked. They can withdraw it while it waits, and have one waiting at a time.
2. **Review.** An admin opens `/admin`, which lists the waiting applications. **Approve** makes the account a publisher and gives it every book it asked for that still has no publisher. **Reject** needs a reason.
3. **Result.** The applicant sees it on `/publisher`: the cover upload page once approved, or the reason (and their application, ready to change and send again) if rejected.

There's no way to become an admin on the website. Make yourself the first one from `backend/`, with your own email:

```sh
uv run python -m backend.admin make-admin you@example.com
```

Then log in to the website and open http://localhost:5173/admin.

### Admin commands

The same commands can also do things by hand, without an application:

| Command | What it does |
|---|---|
| `make-admin you@example.com` | Lets the account review applications at `/admin` |
| `remove-admin you@example.com` | Stops the account being an admin |
| `make-publisher ada@example.com` | Makes the account a publisher, with no books yet |
| `give-book moby-dick ada@example.com` | Gives a book to a publisher. A book has one publisher, so this moves it from anyone else |
| `take-book moby-dick` | The book no longer has a publisher. Its cover stays |
| `make-reader ada@example.com` | Makes the account a reader again, and takes its books back |
| `list` | The admins, then every publisher with their books |

Each one runs as `uv run python -m backend.admin <command>` from `backend/`.

### Covers

Publishers upload covers on the Publisher page, which calls `PUT /api/publisher/books/{book_id}/cover`. The API checks the image (JPEG, PNG or WebP, by what's really in the file), turns phone photos upright, crops the middle to the cover's shape, and saves it as a 390 × 490 WebP in `uploads/covers/`. Git ignores that folder, so the covers live only on this computer. Set `UPLOADS_DIR` in `.env` to keep them somewhere else. Every upload gets a new file name, so browsers may keep a cover for a year without asking again.

## Endpoints that need a login

Add a `CurrentUser` parameter. FastAPI then answers 401 to anyone who isn't logged in, and hands your function the logged-in `User`. `routers/shelf.py` is a full example:

```python
from backend.security import CurrentUser


@router.get("/greeting")
def greeting(user: CurrentUser) -> dict:
    """Say hello to whoever is logged in."""
    return {"message": f"Hello, {user.name}!"}
```

For publishers only, use `CurrentPublisher` instead: it also answers 403 to readers. `routers/publisher.py` uses it. For admins only, use `CurrentAdmin`, as `routers/review.py` does.

## Test and lint

```sh
uv run pytest
uv run ruff check
uv run ruff format
```

The tests use the `shelf_test` database. On every run they empty it, build the tables by running every migration, and load the data, so they never touch your `shelf` data. Covers uploaded by the tests go to a temporary folder, never to `uploads/`.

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
uploads/covers/    the covers publishers uploaded (not in git)
src/backend/
  main.py          creates the app and plugs in the routers
  routers/         the endpoints, one file per group
  catalog.py       the SQL for searching, filtering, sorting and counting
  covers.py        checks, crops and saves uploaded cover images
  applications.py  applications to become a publisher, shared by two routers
  admin.py         the admin commands: admins, publishers and their books
  schemas.py       the JSON shapes the API takes in and sends back
  security.py      password hashing, login tokens, CurrentUser, CurrentPublisher, CurrentAdmin
  models.py        the database tables
  db.py            the database connection
  config.py        reads the settings from .env
  seed.py          loads data/ into the tables
tests/             the pytest tests
```
