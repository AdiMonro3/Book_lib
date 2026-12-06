# Plan: Shelf backend, v1 = Books catalog API (FastAPI + PostgreSQL), taught as lessons

## Context
The frontend (`frontend/book_lib`) is done, but it reads a hard-coded list (`src/data/books.js`) and does all searching, filtering and sorting in the browser (`src/lib/catalog.js`). The user now wants a real backend so the books come from a database. Later it will also handle accounts, publisher cover uploads and a bookshelf.

The user is a beginner and chose to **learn by typing it themselves**, in lessons like the frontend's Lessons 1–10: I explain every line, they type it, and I review it. They chose **PostgreSQL**, and a first version that covers only the **Books catalog API**.

What already exists:
- `backend/` is a uv project on Python 3.13 with `fastapi[standard]` 0.165, `pydantic-settings` and `uvicorn` installed. `src/backend/__init__.py` only prints "Hello from backend!".
- PostgreSQL 15 (Homebrew) is installed and **running on `localhost:5432`**. Docker/OrbStack is also available but not needed.
- `backend/.venv` is already ignored by git, through uv's own `.venv/.gitignore`.

**Outcome of v1:** `GET /api/books` returns the same 12 books, in exactly the same JSON shape as `books.js`, from PostgreSQL. It supports the library page's search, genre, year and sort options and returns the sidebar's genre counts. It's covered by pytest tests ported from the frontend's verification table.

## Decisions
| Topic | Choice | Why |
|---|---|---|
| Teaching | One lesson per step. The user types; I explain and review | The user's choice. Same format as frontend Lessons 1–10 |
| Framework | FastAPI (already installed) | Automatic `/docs`, validation, type hints |
| Database | PostgreSQL 15 local, database `shelf` (plus `shelf_test` for tests) | The user's choice; it's already running |
| ORM / driver | **SQLAlchemy 2** (`DeclarativeBase`, `Mapped`) + `psycopg[binary]` (psycopg 3) | Switched from SQLModel during B5. Shelf keeps separate API schemas anyway, and it needs PostgreSQL-only features (ARRAY, collation, upsert), so plain SQLAlchemy means one library, one set of docs, and the industry standard |
| Schema creation | v1: `Base.metadata.create_all()` in the seed. **From A1: Alembic migrations** (`uv run alembic upgrade head`); the seed only loads data | `create_all` can create missing tables but never changes existing ones, and accounts start changing tables |
| Config | `pydantic-settings` + `.env` (`DB_URL`; other lines are ignored with `extra="ignore"`) | Already installed. Keeps secrets out of the code |
| Tests / lint | `pytest` + FastAPI `TestClient`, and `ruff` (dev dependencies) | Port the frontend's test table so both sides agree |
| Year presets | Stay a frontend idea. The API only takes `from` / `to` | The frontend's `getYearRange()` (`src/lib/catalog.js`) already converts presets |
| JSON style | camelCase (`coverUrl`, `titleSize`) via a Pydantic alias generator | The frontend keeps working with no changes to its components |
| Future: covers | An admin promotes accounts to publisher; publishers upload covers only for their own books | The user's choice (applies in a later phase, not v1) |

## API contract (v1)
| Method + path | Query / params | Returns |
|---|---|---|
| `GET /api/health` | — | `{"status": "ok", "database": "ok"}` |
| `GET /api/genres` | — | `[{"slug": "literary-fiction", "label": "Literary fiction"}, …]` in sidebar order |
| `GET /api/books` | `q` (title / author / genre label, case-insensitive), `genres=romance,mystery`, `from`, `to` (inclusive; swapped if reversed, like the frontend's `setYearRange`), `sort` = `title-asc` (default) · `title-desc` · `author-asc` · `year-asc` · `year-desc` | `{"books": [Book…], "total": 12, "genreCounts": {"romance": 2, …}}` |
| `GET /api/books/{book_id}` | `book_id` = slug, e.g. `moby-dick` | One `Book`, or **404** `{"detail": "Book not found"}` |

- **Book JSON** is identical to `books.js`: `{id, title, author, genre, year, coverUrl, cover: {bg, ink, lines, titleSize}}`.
- `genreCounts` applies every filter **except** `genres`, matching what `LibraryPage.jsx` computes (`booksForCounts`).
- `total` is the size of the whole catalog, used for "Showing n of 12".
- Bad input (non-number years, unknown `sort`) gets FastAPI's automatic **422**. Unknown genre slugs simply match nothing, as in the frontend.
- **Title sorting** uses `COLLATE "und-x-icu"` (ICU's base rules, which the browser's `localeCompare` also follows), so "A Portrait…" comes before "Alice's…". If the ICU collation isn't available, fall back to `"C"`. Ties are broken by `id` so the order is stable.

## Data model (`models.py`)
- **Genre**: `slug` (primary key, text), `label`, `position` (int, for sidebar order).
- **Book**: `id` (primary key, slug text), `title`, `author`, `genre_slug` (foreign key → `genre.slug`), `year` (int), `cover_bg`, `cover_ink`, `cover_lines` (Postgres `ARRAY(String)`), `cover_title_size` (float, required; the seed fills in 25 when the JSON leaves it out), `cover_url` (text, nullable; set by publishers later, and re-seeding never overwrites it), `created_at` (filled by PostgreSQL with `now()`). Indexed: `genre_slug` and `year`, the columns we filter on. `title` and `author` aren't indexed, because `ILIKE '%…%'` searches can't use a normal index.
- **Seeding** uses `session.merge()` (upsert by primary key). It only sets the columns it's given, so re-running it fixes edited data without wiping uploaded covers.

## File layout (all new files are typed by the user during the lessons)
```
backend/
├── .gitignore            .env, __pycache__/, .pytest_cache/, .ruff_cache/
├── .env.example          DB_URL=postgresql+psycopg://<mac-username>@localhost:5432/shelf
├── pyproject.toml        + sqlalchemy, psycopg[binary]; dev: pytest, ruff (added with `uv add`)
├── README.md             how to run, seed and test
├── alembic.ini           Alembic settings (A1): migrations folder, file names, ruff hooks, logging
├── migrations/           env.py + versions/ (one file per table change, A1+)
├── data/
│   ├── genres.json       6 genres in sidebar order   ┐ exported once from
│   └── books.json        12 books                     ┘ frontend/book_lib/src/data/books.js
├── src/backend/
│   ├── main.py           app = FastAPI(title, description, openapi_tags) + include_router × 3 (B8)
│   ├── config.py         Settings(BaseSettings): db_url
│   ├── db.py             engine, get_session() dependency
│   ├── models.py         Base, Genre, Book (SQLAlchemy Mapped classes)
│   ├── schemas.py        CoverStyle, BookRead, BookList, GenreRead, HealthStatus, ErrorMessage (camelCase output)
│   ├── catalog.py        query building: filters, sort, genre counts (Python port of src/lib/catalog.js)
│   ├── seed.py           `uv run python -m backend.seed`: create tables + upsert data/*.json (safe to re-run)
│   └── routers/          health.py, genres.py, books.py (B8: endpoints moved out of main.py with APIRouter)
└── tests/
    ├── conftest.py       test engine = DB_URL with the database swapped to shelf_test (make_url); overrides get_session; drops + re-seeds once per run
    ├── test_books.py     frontend PLAN.md §13 cases + 404 + 422 + JSON-shape parity
    ├── test_genres.py, test_health.py
    └── test_docs.py      /openapi.json: all 4 endpoints listed; every endpoint and parameter has a description
```

## Reuse from the frontend
- **Seed data:** export `BOOKS` and `GENRES` from `frontend/book_lib/src/data/books.js` to JSON with one `node -e "import(...)"` command, instead of retyping 12 books.
- **Filter and sort rules:** `frontend/book_lib/src/lib/catalog.js` (`filterBooks`, `sortBooks`, `countByGenre`, `SORT_OPTIONS`) is the spec that `catalog.py` re-implements in SQL.
- **Test cases:** `frontend/PLAN.md` §13 "Library interaction tests" (austen → 1, romance → 2, romance + to 1899 → 2, 1900–1949 → 5, sort year-desc → *A Room of One's Own* first, poetry → 0, and so on) become pytest cases.

## Lesson roadmap (v1)
Each lesson has the same parts as the frontend lessons: *what we're building → new ideas → code to type → line-by-line explanation → run it → experiments → check your understanding.* From B8 on, every lesson opens with a **Problem statement**: what's wrong or missing right now, why it matters, and a checklist of what must be true when the lesson is done. After each lesson I review the user's code (and run `ruff` / `pytest` once they exist).

| # | Lesson | The user builds | New ideas |
|---|---|---|---|
| B1 | What a backend is + first endpoint | `.gitignore`, `main.py` with `GET /api/health`; run `uv run fastapi dev src/backend/main.py`, open `/docs` | Client/server, HTTP, JSON, Python functions, decorators, type hints |
| B2 | Serving books from a JSON file (no database yet) | Export `data/*.json`; `GET /api/books`, `GET /api/books/{book_id}` (404 with `HTTPException`) | Path params, lists/dicts, reading files, status codes |
| B3 | Pydantic schemas | `schemas.py` (CoverStyle, BookRead with camelCase aliases), `response_model` | Classes, `Optional`, validation, aliases |
| B4 | Search, filter, sort in Python + first tests | `q / genres / from / to / sort` on the JSON list, `genreCounts`; `uv add --dev pytest ruff`; port the §13 tests | `Query(alias="from")`, `Enum`, list comprehensions, `sorted(key=)`, pytest, `TestClient` |
| B5 | PostgreSQL + config | `createdb shelf` / `shelf_test`, `psql` basics, `.env`, `config.py`, `uv add sqlalchemy "psycopg[binary]"`, `db.py`; health checks the DB with `SELECT 1` (503 if unreachable) | Databases, tables, connection URLs, environment variables, dependencies (`Depends`), `try`/`except` |
| B6 | Tables + seed data | `models.py` (`DeclarativeBase`, Genre, Book with `Mapped`/`mapped_column`, ARRAY column), `seed.py`; look at the data in `psql` | Rows and columns, primary/foreign keys, indexes, upsert |
| B7 | Endpoints read from PostgreSQL | `catalog.py` (`select / join / where / icontains (ILIKE) / order_by + collate / group_by`), `main.py` switches from JSON to the DB, `GET /api/genres` + `GenreRead`, `seed(engine)`; `tests/conftest.py` runs tests against `shelf_test`; a parity test against `books.json` | SQL through SQLAlchemy, joins, collations, pytest fixtures, `dependency_overrides`, test databases |
| B8 | Polish + README | Split `main.py` into `routers/` (`APIRouter`), endpoint descriptions and examples in `/docs`, `ruff check`/`format`, README, `.env.example` | Routers, API docs, clean code, making a project runnable by others |

## Phase 2: Accounts (lessons A1–A4)
Goal: people can create an account, log in, stay logged in and log out. This matches `AuthPage.jsx`: sign-up takes name, email and password (8+ characters); login takes email and password.

| Topic | Choice | Why |
|---|---|---|
| Migrations | Alembic, `migrations/` + `alembic.ini`. `env.py` reads `settings.db_url` and `Base.metadata`. Tests pass their own URL through `config.attributes["db_url"]`. New migration files are cleaned up by `ruff check --fix` and `ruff format` (post-write hooks) and named with the date first | Every table change becomes a reviewed, reversible file in git |
| Test database | `conftest.py` empties `shelf_test` (`DROP SCHEMA public CASCADE`), runs `alembic upgrade head`, then seeds. `test_migrations.py` runs `alembic check` | Tests use the same tables as production, they recover from any leftover state, and a forgotten migration fails a test |
| User table | `User` class, table `user_account` (`user` is a reserved word in PostgreSQL). Columns: `id` (int, auto), `name`, `email` (unique, stored lowercase), `password_hash`, `created_at` | Same naming as the SQLAlchemy tutorial. Lowercase email means `Ada@x.com` and `ada@x.com` are one account |
| Passwords | `pwdlib[argon2]` (`PasswordHash.recommended()`). Never stored or returned in plain text. 8–128 characters on sign-up; no length rule at login | Argon2 is the current recommendation. 8+ matches `AuthPage.jsx` |
| Sessions | A JWT (PyJWT, HS256, `sub` = user id, expires after 7 days) in an **httpOnly, SameSite=Lax** cookie called `shelf_session`. `JWT_SECRET` and `COOKIE_SECURE` (false locally, true when deployed) live in `.env` | JavaScript can't read an httpOnly cookie, so a script on the page can't steal it. Lax blocks cross-site POSTs |
| Errors | Sign-up with a taken email → **409**. Bad login → **401** "Wrong email or password", with the same message whether the email or the password was wrong, and a hash check even when the email is unknown (so timing gives nothing away). Not logged in → **401** | Don't reveal which emails have accounts |
| Sign-up logs you in | `register` sets the same cookie as `login` | That's what people expect after "Create free account" |

| # | Lesson | The user builds | New ideas |
|---|---|---|---|
| A1 | Migrations with Alembic | `uv add alembic`, `alembic init migrations`, `env.py` + `alembic.ini` setup, first migration (genre + book) autogenerated on an empty `shelf`, `alembic upgrade head`; `seed.py` stops calling `create_all`; `conftest.py` runs migrations; `test_migrations.py`; README | Migrations, revisions, upgrade/downgrade, autogenerate, `alembic_version`, pytest fixtures as arguments |
| A2 | Users and sign-up | `uv add "pwdlib[argon2]"`, `User` model + migration, `security.py` (hash/verify), `SignUp` / `UserRead` schemas (`EmailStr`, `Field(min_length=8)`), `routers/auth.py` `POST /api/auth/register` (201, 409); `test_auth.py`; `test_docs` lists the new path | Hashing vs encryption, salts, unique constraints, `IntegrityError`, status 201/409, `EmailStr` |
| A3 | Logging in and out | `uv add pyjwt`, `JWT_SECRET` / `COOKIE_SECURE` settings, token helpers in `security.py`, `POST /api/auth/login` (sets the cookie), `POST /api/auth/logout` (204, clears it); register logs you in too | JWTs (header, payload, signature), expiry, cookies (`httponly`, `samesite`, `secure`, `max_age`), why one error message for both mistakes |
| A4 | Who's logged in? | `get_current_user` dependency reading the cookie, `CurrentUser` type, `GET /api/auth/me`; tests for no cookie / tampered / expired tokens; README + `/docs` | Dependencies that depend on dependencies, 401 vs 403, testing with cookies |

## Phase 3: Connect the frontend (lessons C1–C4)
Goal: the website in `frontend/book_lib` gets its books from the API instead of its own copy of the catalog, and the Log in and Join pages really create accounts and log people in.

**Status: done (2026-12-06).** The user typed C1 and C2; C3 and C4 were put into the project on request. Running both servers is described in the root `README.md`.

| Topic | Choice | Why |
|---|---|---|
| Two servers while developing | Vite (`npm run dev`, port 5173) serves the React app; FastAPI (`uv run fastapi dev`, port 8000) serves the data. `server.proxy` in `vite.config.js` passes every `/api/...` request on to port 8000 | The browser only ever talks to `localhost:5173`, so there's no CORS to set up, and the `SameSite=Lax` login cookie is sent with every request |
| Fetching | `useEffect` + `fetch` in one custom hook, `useApi(path)` → `{ data, error, isLoading }`. Each request has an `AbortController`, and the effect's cleanup cancels it. `useBooks(filters)` is `useApi` with the filters turned into a query string | The React basics, with no extra library. Cancelling means a slow old answer can never replace a newer one. One hook means one place to get loading and errors right |
| Loading and errors | Before the first answer: an "Opening the library…" box. While newer results load: the old ones stay, faded (`aria-busy`). If the API can't be reached: a message and a Try again button | No jumping numbers or zeros that look real, and a stopped server never means a blank page |
| Filters | Still in the URL (`useLibraryFilters` doesn't change). A year preset becomes `from`/`to` before the request | Links, bookmarks and the Back button keep working. Presets stay a frontend idea, as decided for v1 |
| Who's logged in | A React context (`AuthProvider`) asks `GET /api/auth/me` once when the site opens and holds the user; log in, sign up and log out update it | Any component (navbar, pages) can see the user without passing props down every level. The cookie is httpOnly, so `/me` is the only way the page can know |
| Form errors | Show the API's own `detail` message (409 "An account with this email already exists.", 401 "Wrong email or password.") | The server is the one that knows what went wrong |
| Genres | Asked for with `useApi('/api/genres')` by the page that needs them (LibraryPage, PopularBooks) and passed down as a `genres` prop to `GenreFilter` and `BookCard`. The page waits for both books and genres | One request per page instead of one per card. Only one level of passing (FilterSidebar, BookGrid), so a context isn't worth it yet |
| Home page books | `PopularBooks` fetches `/api/books` and picks `POPULAR_IDS` (kept in `data/books.js`, an editorial choice), skipping any id the catalog no longer has. Grey placeholder cards the same height as real ones until they arrive; a message if the API can't be reached | No backend change for 12 books. A real "popular" endpoint can replace it once the catalog grows |

| # | Lesson | The user builds | New ideas |
|---|---|---|---|
| C1 | The library asks the API | `server.proxy` in `vite.config.js`; `hooks/useBooks.js`; `components/library/LibraryStatus.jsx`; `LibraryPage` shows the API's `books`, `total` and `genreCounts`; `LibraryIntro` waits for the total; `catalog.js` drops `filterBooks`, `sortBooks` and `countByGenre` | Origins, CORS and proxies; `fetch`, promises, `async`/`await`; `URLSearchParams`; `useEffect`, dependencies and cleanup; `AbortController`; StrictMode's double effect; loading and error states |
| C2 | Signing up and logging in for real | `lib/api.js` (`postJson`, and an `ApiError` that carries the server's `detail` and the status); `AuthPage.handleSubmit` posts to `/api/auth/register` or `/api/auth/login`, disables the button while it waits, shows the server's error, and goes to the library when it works | POST with a JSON body, `Content-Type`, status codes in the browser, `try`/`catch`/`finally`, `useNavigate`, a cookie set through the proxy |
| C3 | The site knows who's logged in | `auth/AuthContext.js` (`createContext` + `useAuth()`) and `auth/AuthProvider.jsx` (holds `user`, asks `/api/auth/me` on start, `logOut`); the Navbar shows the name and Log out instead of Log in / Join; AuthPage updates the context and sends logged-in people away from `/login` and `/join` | Context and providers, lifting state up, 401 meaning "nobody is logged in" rather than an error |
| C4 | One source of truth | `hooks/useApi.js` (the fetch logic from `useBooks`, which becomes one line); the genre list (sidebar and book cards) from `/api/genres`, passed down as props; the home page's popular books from `/api/books`, with placeholder cards and an error message; `BOOKS` and `GENRES` leave `data/books.js`, which keeps only the home page's hand-picked content and the year presets (the `Book` typedef moves to `useBooks.js`); root `README.md`: running both servers | Reusing hooks, renaming while destructuring (`data: genres`), removing duplicated data, `filter(Boolean)`, placeholders that hold the layout |

## Phase 4: Bookshelf (lessons S1–S5)
Goal: a logged-in reader can save books to "My bookshelf", see them all on one page, and remove them. Every book gets its own page, which is where the Save button lives. Before this phase, the navbar's "My bookshelf", the footer's "Saved books" and "Reading history", and every book card led to "Coming soon".

**Status: done (2026-12-07).** S1 was taught; on request, S1–S5 were then put into the project together. 55 backend tests.

| Topic | Choice | Why |
|---|---|---|
| Shelf table | `ShelfItem`, table `shelf_item`: `user_id` (FK → `user_account.id`) and `book_id` (FK → `book.id`) together are the primary key; `added_at` (server default `now()`). Both foreign keys are `ON DELETE CASCADE`; `book_id` has its own index | A join table is the usual way to link many readers to many books. The two-part key lets PostgreSQL itself refuse a book saved twice. Deleting an account or a book never leaves rows pointing at nothing. The primary key's index starts with `user_id`, so "Ada's shelf" is fast; PostgreSQL doesn't index foreign keys by itself, so `book_id` gets one for cascading deletes |
| Endpoints | `GET /api/me/shelf` → the saved books (`list[BookRead]`), newest first. `PUT /api/me/shelf/{book_id}` → 204, saves it; 404 for an unknown book. `DELETE /api/me/shelf/{book_id}` → 204. All three need a login (`CurrentUser`, 401 otherwise) | "me": the reader comes from the cookie, never from the URL, so nobody can read or change someone else's shelf. PUT and DELETE are idempotent: saving twice or removing twice changes nothing and isn't an error. (The first plan said POST; PUT fits "put this book on my shelf", and one URL serves both saving and removing) |
| Saving twice | `INSERT … ON CONFLICT DO NOTHING` (`sqlalchemy.dialects.postgresql.insert`) | One statement, and safe even when two clicks arrive at once |
| A page for each book | `/books/:bookId` (`useParams`), from `GET /api/books/{book_id}`: a big cover, title, author, genre, year and the Save button. Book cards and the home page's "Start reading" link here instead of `/read/:id`. A 404 shows "We couldn't find that book" | The Save button needs a home, and the API already serves one book. `/read/:id` stays free for reading a book's text, if that ever comes |
| Errors with a status | `getJson(path, signal)` in `api.js` throws an `ApiError` (with `status` and the API's `detail`), like `postJson` does. `useApi` and `ShelfProvider` both use it | The book page can tell "no such book" (404) from "the API is down" |
| Shelf state | A `ShelfProvider` context inside `AuthProvider`. It loads `/api/me/shelf` when someone logs in and forgets it when they log out; `save(book)` and `remove(bookId)` call the API, then update the list | The book page and the bookshelf page show the same shelf without asking again. A 401 there means the login has expired, so it sets `user` to null: the first real use of `ApiError.status` |
| Logged out | The book page says "Log in to save this book"; the bookshelf page invites you to log in or join. Logging in from there brings you back (`<Link state={{ from }}>`, read by AuthPage) | Nobody loses their place |
| Sending | `api.js` gets `sendJson(method, path, body)`; `postJson` becomes a one-line wrapper around it | PUT and DELETE need the same error handling as POST |

| # | Lesson | The user builds | New ideas |
|---|---|---|---|
| S1 | The shelf table | `ShelfItem` model and its autogenerated migration; `\d shelf_item`, inserts and a join in psql; `tests/test_shelf.py` (the date is filled in, a book only once, only real books, deleting an account empties its shelf) | Many-to-many and join tables, composite primary keys, `ON DELETE CASCADE`, indexes on foreign keys, transactions (`BEGIN` / `ROLLBACK`) |
| S2 | The shelf endpoints | `routers/shelf.py` (GET, PUT, DELETE), `ON CONFLICT DO NOTHING`, a join ordered by `added_at`; tests (401s, save, list and remove, twice is fine, 404, two readers' shelves stay apart, newest first); test_docs, main.py tags, README | PUT vs POST, idempotency, 204, joins in SQLAlchemy, "me" endpoints and why the user id never comes from the URL |
| S3 | A page for every book | `pages/BookPage.jsx` at `/books/:bookId`; `getJson` in api.js, so `useApi` throws `ApiError`; the not-found state; `BookCover` takes a `className` for its size (220px on phones, 300px from 640px); `LibraryStatus` takes a `loadingText`; BookCard and ClassicsShelf link to it | Route parameters and `useParams`, a 404 in the browser, reusing `BookCover` at a bigger size |
| S4 | Saving books | `sendJson` in api.js; `shelf/ShelfContext.js` and `shelf/ShelfProvider.jsx` (the answer is kept with the `userId` it belongs to, so a new reader never sees the last one's shelf); `components/books/SaveButton.jsx`; "Log in to save this book" with a way back (AuthPage goes to `location.state.from`, and the Log in ⇄ Join switch keeps it) | A context that depends on another context, keeping state per user, updating a list without asking again, `location.state` |
| S5 | My bookshelf | `pages/BookshelfPage.jsx` at `/bookshelf`: the saved books, newest first, with Remove under each; an empty state; the logged-out invitation; README and PLAN | Putting it together: empty, loading and logged-out states |

## Phase 5: Your own shelves (built on request, 2026-12-07)
Goal: like playlists in a music app, a reader makes shelves and names them ("Fiction", "Psychological", anything) and sorts their books into them. The user chose: shelves are **sections of the bookshelf** (every book on one is a saved book), a book can be on **several** shelves, and I build it rather than teach it.

| Topic | Choice | Why |
|---|---|---|
| Tables | `shelf` (`id`, `user_id`, `name`, `created_at`; unique `(user_id, name)`) and `shelf_book` (`shelf_id`, `book_id`, `user_id`; primary key `(shelf_id, book_id)`). Two composite foreign keys: `(shelf_id, user_id)` → `shelf(id, user_id)` and `(user_id, book_id)` → `shelf_item`, both `ON DELETE CASCADE`. Migration `e2ba01b33ea6` | PostgreSQL itself guarantees that a placed book is one of that reader's saved books, on that reader's own shelf. Removing a book from the bookshelf takes it off every shelf, and deleting a shelf or account cleans up, with no extra code |
| Names | 1–40 characters after trimming; unique per reader, ignoring capitals (checked by the API; the unique rule catches a race) | "fiction" next to "Fiction" would be confusing |
| Endpoints | `GET/POST /api/me/shelves`, `PATCH/DELETE /api/me/shelves/{shelf_id}`, `PUT/DELETE /api/me/shelves/{shelf_id}/books/{book_id}`. Shelves come alphabetically (ICU, like titles) with their `bookIds`. PUT also saves the book. Someone else's shelf is a 404 | One request gives the page everything; it already has the saved books, so it filters them by `bookIds` |
| Book page | "Save to my bookshelf" (like a heart) and "Add to a shelf" (like "Add to playlist"). Once saved, a line says which shelves it's on ("On your shelves: Autumn and Fiction.") | The user asked for a separate page instead of the first version's chips |
| Add to a shelf page | `/books/:bookId/shelves` (`pages/AddToShelfPage.jsx`): a small cover and the title; all your shelves with the same instant search as the sidebar (`ShelfSearch`, `lib/shelves.js`); an **Add** button on the right of each that puts the book on that shelf only, then shows "✓ Added" with Remove, so you can add it to more; "+ New shelf" and "+ Make a shelf called …" create a shelf with the book already on it; Done goes back to the book. Logged out: log in, then come back here | Like "Add to playlist" in a music app, as the user described |
| Bookshelf page | A sidebar like the library's (`components/bookshelf/ShelfSidebar.jsx`): "Your shelves", a search box that narrows the list with every letter (ignoring capitals, matching anywhere in the name; Enter opens the first match, Escape clears; if nothing matches, "+ Make a shelf called …"), then All books and each shelf with its count, then "+ New shelf". Under 1024px it folds into a "Shelves: <name>" button. The open shelf is in the URL (`?shelf=3`), so reload and Back work; an unknown id shows All. A shelf has Rename and Delete shelf (with a confirmation). Cards say "Remove from bookshelf" on All and "Take off <shelf>" on a shelf | The user asked for a sidebar with an instant search (the first version had tabs). The two removals do different things, so they're named differently |
| State | `ShelfProvider` loads `/api/me/shelf` and `/api/me/shelves` together and updates its copy after each change | Same pattern as Phase 4 |

## Phase 6: Publisher covers (built on request, 2026-12-07)
Goal: a publisher uploads a real cover for each book they publish, and the whole site shows it instead of the drawn one. The user chose that I build it rather than teach it.

| Topic | Choice | Why |
|---|---|---|
| Roles | `user_account.role`: `reader` (the default for everyone who joins) or `publisher`, with a CHECK constraint. `UserRead` (and so `/api/auth/me`) includes `role` | The page needs to know whether to show the Publisher link. PostgreSQL refuses any other value |
| Who's the admin | At first, whoever can run `uv run python -m backend.admin …` on the server. Commands: `make-publisher`, `make-reader` (also takes their books back), `give-book`, `take-book`, `list`. Later the same day, readers got a way to apply and admins a page to review them: see "Becoming a publisher" below | The plan said "an admin promotes accounts". The commands still work for doing things by hand |
| Which books | `book.publisher_id` → `user_account.id`, `ON DELETE SET NULL`. One publisher per book; `give-book` moves a book from anyone else. Migration `3c4c9cc70b46` (the foreign key is named by hand, so downgrade works, and the CHECK is added by hand, since autogenerate doesn't see it) | A publisher changes only their own books' covers. Deleting a publisher's account keeps the books |
| Endpoints | `GET /api/publisher/books` (yours, alphabetically), `PUT` and `DELETE /api/publisher/books/{book_id}/cover`. `CurrentPublisher` in security.py answers 401 or 403; someone else's book is 403 "You don’t publish this book." Both changes return the updated `BookRead` | The page shows the new cover straight from the answer |
| The image | `covers.py`: at most 5 MB (413) and 50 megapixels, checked before decoding (413); JPEG, PNG or WebP by its real content, not its name (415); JPEGs decoded small with `draft`; turned upright from EXIF; transparency becomes white; cropped from the middle with `ImageOps.fit` to 390 × 490 (twice 195 × 245); saved as WebP. A 12-megapixel photo takes about 0.2 s | Phones save photos sideways and huge. Cropping keeps the shape without squashing. A small file can still be a huge picture, so the pixel check comes first |
| Files | Saved in `uploads/covers/` (git ignores it; `UPLOADS_DIR` in .env moves it) as `<book id>-<8 random hex>.webp`. `GET /api/covers/{filename}` serves them with `Cache-Control: immutable` for a year; only names of that shape are served. A new upload deletes the old file, after the database has the new URL | Under `/api`, so the Vite proxy (and later one deploy rule) covers it. A new name per upload means browsers never show a cached old cover |
| Publisher page | `/publisher` (`pages/PublisherPage.jsx`, `components/publisher/CoverEditor.jsx`), linked in the navbar for publishers only. Each book: its cover, then Upload a cover / Change cover, Remove cover (with a confirmation) and View book page. Choosing a file checks the type and size at once, then shows a preview cropped the way the API will (`object-cover`) with Save cover and Cancel; a file the browser can't open is refused before sending. Logged out: log in, then come back; a reader: "This page is for publishers." | Seeing the crop before saving avoids surprises. The API still checks everything |
| Elsewhere | `sendForm` in api.js (no Content-Type, so the browser adds the multipart boundary). `ShelfProvider.refreshBook` shows a new cover on the bookshelf without a reload. `BookCover` remembers which URL failed rather than true/false, so a new cover gets its own chance | The rest of the site already showed `coverUrl` when set |
| Tests | `test_publisher.py` (29) and `test_admin.py` (10): roles, 401/403/404/413/415, cropping, EXIF, transparency, replacing and removing files, URL safety, cascades, seeding again keeps covers. Each resets the books afterwards (`books_back_as_they_were` in conftest), and uploads go to a temporary folder. 112 tests in all | test_books.py expects the books exactly as books.json has them |

### Becoming a publisher (added on request, 2026-12-07)
The user asked for a real process instead of only the admin command. They chose an admin page on the website, and that applicants pick their books.

| Topic | Choice | Why |
|---|---|---|
| The process | A reader applies on `/publisher` (also "For publishers" in the footer) → an admin approves or rejects on `/admin` → the applicant sees the result on `/publisher` | Everything happens on the website; nobody has to email anyone |
| Admins | `user_account.is_admin` (default false), separate from `role`, so an admin can also be a reader or publisher. `CurrentAdmin` answers 403 to everyone else. Only the command makes admins: `make-admin`, `remove-admin`. `UserRead` includes `isAdmin` | Nobody can make themselves an admin from the website |
| Tables | `publisher_application` (house name, website, message, `status` pending/approved/rejected with a CHECK, `reason`, `decided_at`, `decided_by_id` SET NULL; deleted with the account) and `application_book` (application, book). A partial unique index allows one *pending* application per reader. Migration `739df7adbb96` (autogenerated, no edits) | PostgreSQL itself stops a second waiting application, even if two arrive at once |
| Applying | `GET/POST/DELETE /api/me/publisher-application` and `GET …/books` (every book with `available`). Website optional, http(s) only (the page adds `https://` if it's missing); at least one book; a taken book is 409; publishers and readers with one waiting get 409 | The form only offers books that are free |
| Reviewing | `GET /api/admin/applications` (waiting first, oldest first; then decided, newest first) with the applicant and each book's current publisher. `POST …/{id}/approve` makes them a publisher and gives them the requested books that are still free (one UPDATE with `publisher_id IS NULL`, so a book taken meanwhile is skipped). `POST …/{id}/reject` needs a reason. Deciding twice is 409 | The admin sees conflicts before approving, and approving can't take a book from another publisher |
| Pages | `/publisher` for a reader: three steps, then the form (`ApplicationForm`), the waiting card with Withdraw, or the rejection reason above the form filled in again (`BecomePublisher`). `/admin` (`AdminPage`, `ApplicationCard`): waiting cards with Approve (confirm) and Reject (reason), then the decided ones. Navbar: "Admin" for admins, and the links sit closer when there are more than three | Mirrors the decision the admin makes; the applicant always knows where they stand |
| Approved while the site is open | `AuthProvider.refreshUser()`; `/publisher` calls it on every visit, so an approved reader gets the upload page and the Publisher link without logging in again | The site only asked who's logged in when it opened |
| Tests | `test_applications.py` (25) and 1 more in `test_admin.py`: 138 tests in all | |

## Later phases (after Accounts, each its own lesson series)
1. **Accounts:** now Phase 2, above.
2. **Publisher covers:** now Phase 6, above.
3. **Bookshelf:** now Phase 4, above.
4. **Connect the frontend:** now Phase 3, above.
5. **Deploy:** production Postgres, CORS if the frontend and backend live on different domains, rate-limiting login. Covers need storage that survives a redeploy (a persistent disk, or object storage like S3 or R2, with `coverUrl` pointing there), and the web server in front should refuse request bodies over about 6 MB, because FastAPI reads a whole upload before `covers.py` can check its size.

## Verification (end of v1)
- `cd backend && uv run fastapi dev src/backend/main.py`, then `curl localhost:8000/api/health` → `{"status":"ok","database":"ok"}`. `/docs` lists all 4 endpoints.
- `curl` checks:
  - `/api/books?q=austen` → 1 book
  - `?genres=romance&to=1899` → 2
  - `?from=1900&to=1930` → 5 (and `?from=1930&to=1900` → the same 5)
  - `?sort=year-desc` → first is `a-room-of-ones-own`
  - `?sort=title-asc` → first `a-portrait…`, last `the-secret-garden`
  - `?q=poetry` → 0
  - `/api/books/moby-dick` → camelCase JSON
  - `/api/books/nope` → 404
  - `?from=abc` → 422
- **JSON parity:** a script compares every book from `/api/books` with `BOOKS` in `books.js`. They must be identical apart from `coverUrl: null` and `titleSize` always being present (default 25). The API sends the default explicitly, because the frontend's `titleSize = 25` default only applies when the value is missing, not when it's `null`.
- `uv run pytest` all green; `uv run ruff check` clean.
- `uv run python -m backend.seed` run twice leaves exactly 12 books and 6 genres (safe to re-run).

## First steps after approval
1. Save this plan as `backend/PLAN.md` (the user likes having the plan in the project folder).
2. Update the memory note: the frontend walkthrough is paused, and the backend lessons have started.
3. Teach **Lesson B1**.
