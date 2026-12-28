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

## Phase 7: Books from EPUBs, and the reading room (lessons E1–E11, R1–R6)
Goal: books get onto Shelf by **uploading an EPUB**, which brings their details and their whole text, and then anyone can **read** them in the Figma frame "Folio — Reading room".

**Status:** ✅ built 2026-12-07. The user chose:
- publishers can upload too, and an admin approves before anything goes live;
- uploads can add new books or the text of existing ones;
- at first, to be taught it as lessons. After Lesson E1 they asked for the phase to be **built for them** instead, using the EPUB in their Downloads (A. A. Milne's *When We Were Very Young*). The lesson tables below are kept as a map of what was built, and where.

**What was built, and how it differs from the plan:**
- Everything in E1–E11 and R1–R6, bookmarks included.
- The import command is `uv run python -m backend.admin publish-epub FILE ADMIN_EMAIL [--book ID] [--year Y --genre G]`, beside the other admin commands. `python -m backend.epub FILE` only looks inside an EPUB.
- Chapters are cut where the table of contents points **and** where each page starts. Standard Ebooks' Gatsby and Portrait list no chapters in their contents, and Milne has all 44 poems in one page.
- The contents and chapter endpoints are **not cached**. A 5-minute cache made a just-published book look unreadable, and could mix an old chapter with a new text.
- The reading room differs from Figma at the user's request, so a whole page is always in view:
  - the bottom bar is one slim line (47px instead of 102px);
  - the chapter sits on a framed page (a bordered sheet, a little lighter than the room) that fits between the two bars;
  - only that page scrolls, never the screen. It's focused when a chapter opens, so Space, Page Down and ↑ ↓ scroll it; when nothing has focus, those keys still move it. Places, progress and "scroll to ?p=" all follow the page's own scrolling.
- Places are paragraphs, counted the same way by the API (`reading.py`) and the reader (`lib/reading.js`): each top-level block, with a quote's paragraphs one by one.
- Tests: 218 pass (54 for this phase, plus `test_real_epubs.py` over every EPUB in `data/epubs/`). Browser checks passed: upload → reject → correct → publish; reading by buttons and keys; settings after a reload; places logged in and out; bookmarks; Continue reading; phones; Moby-Dick's 138 chapters.

**The 12 books' chapters, as the importer reads Standard Ebooks:**

| Book | Chapters |
|---|---|
| Alice | 12 |
| Pride and Prejudice | 61 |
| Frankenstein | 31 (introduction, preface, 4 letters, 24 chapters, "Walton, in Continuation") |
| Jane Eyre | 39 (preface + 38) |
| Little Women | 47, in Part I and Part II |
| Moby-Dick | 138 (Etymology, Extracts, 135, Epilogue) |
| Sherlock Holmes | 14 ("A Scandal in Bohemia" lists its 3 sections in the contents, so they're 3) |
| The Secret Garden | 27 |
| Anne of Green Gables | 38 |
| The Great Gatsby | 9 |
| A Portrait of the Artist | 5 |
| *When We Were Very Young* (new) | 45 (the preface and 44 poems) |

A Room of One's Own still has no source.

### The pipeline
```
upload .epub ──► check it ──► read its details ──► read its chapters ──► make the text safe
 (publisher         (zip, limits,     (title, author,       (reading order,       (only simple tags,
  or admin)          DRM, XML)         language, cover…)     titles, skip front    no scripts or links)
                                                             and back matter)
      ──► draft ──► review and correct ──► publisher: submit ──► admin: approve or reject (with a reason)
                    (year, genre, which       admin: publish ────────────┘
                     chapters, which book)                │
                                                          ▼
                                     a new book in the library, or the text added to an existing one
```
- It all happens while the upload request waits: reading an EPUB takes well under a second, so there are no background jobs.
- The original file is kept in `uploads/epubs/`, so it can be read again if the importer improves.

### The design (Figma `2:203`, 1440 × 1180)
- **Reader bar** (86px, its own, with no site navbar or footer): the logo, "← Back to library", the book title in small capitals in the middle, and **Save bookmark** (sage button) on the right.
- **Left column** (260px):
  - CONTENTS: the book title (serif), the author, a rule;
  - the numbered chapters ("01 Down the Rabbit-Hole"), with the current one on a sage background;
  - a rule, then MAKE YOURSELF COMFORTABLE: **Text size** (A− / A+) and **Theme** (Paper, Sepia, Night swatches).
- **The chapter** (710px column): "CHAPTER ONE", the chapter title (serif, about 44px), "12 min read", then the paragraphs in Lora (about 19px on a 33px line).
- **Bottom bar** (102px):
  - a 3px progress line across the whole width;
  - "← Previous chapter";
  - "Chapter 1 of 12 / 8% of the book";
  - **Next chapter →** (forest button).

Step R3 takes the exact sizes from Figma with `get_design_context`.

### Decisions
| Topic | Choice | Why |
|---|---|---|
| Who uploads | Publishers and admins. A publisher's upload waits for an admin's approval; an admin can publish their own straight away | The user's choice. Nothing goes live unchecked |
| What an upload can be | The text of an existing book, or a new book. A publisher may only add text to **their own** books (or new books, which become theirs). An admin may do either for any book | The user's choice. The catalog can grow, and nobody can replace someone else's book |
| What's read from the EPUB, and what a person checks | Read: title, author, language, description, subjects, cover image, chapters. **Checked by hand:** the first-published year (`dc:date` is the ebook's date: Standard Ebooks' Gatsby says 2021) and the genre (one of the 6; the subjects suggest one) | EPUBs describe the ebook, not the original book |
| Safety | ≤ 25 MB uploaded, ≤ 2,000 files, ≤ 200 MB unpacked; `defusedxml` for every XML file; DRM refused; the text rebuilt from an allowlist of tags (no scripts, styles, links or images in v1) | An EPUB is a zip of web pages made by someone else |
| Where the texts come from for the 12 books | [Standard Ebooks](https://standardebooks.org) EPUBs (proofread; chapters already split; their work is CC0), downloaded in a browser and uploaded through the same pipeline (or the E8 command). *A Room of One's Own* isn't on Standard Ebooks or the US Project Gutenberg: until a clean copy is found it says "Not available to read yet" | One way in for every book |
| Who can read | Everyone, without logging in. Logging in adds a saved place on every device, and bookmarks | The books are public domain |
| Reading | One chapter per page, scrolling, as in the design. Your place is a paragraph (not pixels). Text size and theme kept in this browser | Works after changing text size, or on a phone |
| Addresses | Upload `/uploads/new`, review `/uploads/:id`, read `/books/:bookId/read/:chapter` (`/books/:bookId/read` opens where you stopped) | Like the other book pages |

### Tables
- **`epub_upload`**:
  - who uploaded it, and the stored file's path and original name;
  - `status`: `draft` → `submitted` → `published` or `rejected`;
  - `book_id`: the existing book it's for, or null for a new one;
  - `details` (JSONB: title, author, year, genre, description, language, identifier, subjects);
  - `chapters` (JSONB: label, title, html, word count, include);
  - `warnings`, `reason`, and the submitted and decided dates, with which admin decided.
- **`chapter`**: `book_id` (cascade), `position` (unique per book), `label` ("Chapter I"), `title`, `html` (the safe subset), `word_count`.
- **`book` gets** `description` and `language`. `BookRead` gets `chapterCount` (0 means not readable yet).
- **Later steps add** `reading_progress` (reader, book, chapter, paragraph, updated_at) and `bookmark`.

### API
| Method + path | Who | What |
|---|---|---|
| `POST /api/uploads` | publishers, admins | Upload an EPUB (form field `file`, optional `bookId`): 201 with the draft, or 413/422 saying what's wrong with the file |
| `GET /api/uploads`, `GET /api/uploads/{id}` | its uploader (and admins) | Your uploads and their status; one upload with its details, chapters (no text) and warnings |
| `GET /api/uploads/{id}/chapters/{n}` | uploader, admins | One chapter's text, to preview it |
| `PATCH /api/uploads/{id}` | uploader | Correct the details, choose the book, leave chapters out, rename them (draft or rejected only) |
| `POST /api/uploads/{id}/submit` | publishers | Send it for review |
| `DELETE /api/uploads/{id}` | uploader | Discard a draft or a rejected upload, and its file |
| `GET /api/admin/uploads` | admins | Waiting for review first, then recently decided |
| `POST /api/admin/uploads/{id}/publish` | admins | Publish: create the book (with its cover) or replace an existing book's text, in one transaction |
| `POST /api/admin/uploads/{id}/reject` | admins | Reject with a reason the publisher sees; they can correct it and submit again |
| `GET /api/books/{id}/chapters`, `GET /api/books/{id}/chapters/{n}` | everyone | The contents, and one chapter with `wordsBefore` and `totalWords` (for "8% of the book") |
| `GET/PUT/DELETE /api/me/reading…`, `…/api/me/bookmarks` | logged in | Your place in each book, "Continue reading", and bookmarks |

### Lessons
Each lesson starts with a problem statement, ends with working code and passing tests, and is tried in a scratch copy before it's given to the user.

**Part 1: reading an EPUB** (backend, no database yet; `src/backend/epub.py`, tested with tiny EPUBs made in `tests/epub_maker.py`)

| # | Lesson | Built | New ideas |
|---|---|---|---|
| E1 | What's inside an EPUB, opened safely | `uv add defusedxml`; `open_epub` (zip, file and size limits, mimetype, DRM), `read_xml`, `find_package` (container.xml), a `python -m backend.epub` command to look inside a file; 11 tests | Zip files and zip bombs, XML and namespaces, untrusted input, custom exceptions, `with`, `monkeypatch` |
| E2 | The book's details | The package file's metadata (title, authors, language, description, subjects, identifier, date, cover image) into a dataclass; the manifest; paths relative to the package | Dataclasses, `PurePosixPath`, EPUB 2 vs 3 |
| E3 | The chapters, in reading order | The spine; titles from the EPUB 3 nav or EPUB 2 NCX; keeping the main text (`epub:type` bodymatter), skipping title pages and licences; books in parts | Trees and recursion, fallbacks |
| E4 | Making the text safe to show | XHTML → an allowlist of tags, verse lines and section breaks kept, word counts, warnings (images and notes left out) | Allowlists vs blocklists, why the browser must never see an uploaded `<script>` |

**Part 2: the upload pipeline** (backend)

| # | Lesson | Built |
|---|---|---|
| E5 | Uploading | `epub_upload` + migration, `POST/GET/DELETE /api/uploads`, the file kept in `uploads/epubs/`, `CurrentUploader` (publishers and admins) |
| E6 | Reviewing | `PATCH`, matching existing books, the publisher rules, submit, the admin queue, reject |
| E7 | Publishing | `chapter` table, the new `book` columns, ids for new books, a drawn cover for new books, the EPUB's cover through `covers.py`, replacing a book's text, `chapterCount` |
| E8 | The import command | `uv run python -m backend.epub publish FILE --admin EMAIL`, the same pipeline from the terminal; import the Standard Ebooks texts |

**Part 3: the upload pages** (frontend)

| # | Lesson | Built |
|---|---|---|
| E9 | Upload page | `/uploads/new`: choose or drop a file, checks, "Reading the EPUB…", errors, then the review page |
| E10 | Review page | `/uploads/:id`: the details form, cover preview, chapter list with tick boxes and previews, warnings; Save, Submit (publisher) or Publish (admin), Discard |
| E11 | Queues | `/admin` gets "Books to review" beside the applications; the publisher page gets "Your uploads" with statuses and reasons |

**Part 4: the reading room**

| # | Lesson | Built |
|---|---|---|
| R1 | Chapters API | The two `/chapters` endpoints, cached |
| R2 | The reader | The Figma layout: contents, chapter, bottom bar, previous/next, keyboard, the phone drawer; links from the book page, library and home |
| R3 | Make yourself comfortable | Text size and Paper/Sepia/Night, kept in localStorage, contrast checked |
| R4 | Your place | `reading_progress`, `useReadingPlace` (IntersectionObserver, `keepalive`), scrolling back on return, localStorage when logged out |
| R5 | Continue reading | On the book page, the bookshelf and the home page; the footer's "Reading history" |
| R6 | Bookmarks (optional) | `bookmark` table and API, Save bookmark, lists in the reader and on the book page |

### Checks at the end
- `pytest`, `ruff`, `oxlint` and `vite build` all pass.
- The 12 books' chapter counts are checked (Alice 12, Pride and Prejudice 61, Frankenstein 4 letters + 24, Jane Eyre 38, Little Women 47, Moby-Dick 135 + Epilogue, Sherlock Holmes 12, The Secret Garden 27, Anne 38, Gatsby 9, Portrait 5, A Room of One's Own 6).
- No stored chapter contains a script, an attribute or licence text.
- Browser tests cover:
  - a publisher uploads, corrects and submits; an admin rejects and then approves; the book appears;
  - reading with the buttons and the keyboard;
  - settings kept after a reload;
  - coming back to the same paragraph, logged in and out;
  - phone layouts.

## Phase 8: The reading companion (lessons AI1–AI19)
Goal: two AI features for books that have their text:
- **"Where was I?" and ask the book.** Tap for a recap of the story so far, or ask a question ("Who is Mr. Darcy again?"). The answer uses only the text you have already read, with links back to the paragraphs it used.
- **The lore map.** A drawn map of the book's people, places and groups, joined by labelled lines. Tap one for a card of everything you know about them **so far**. Nothing you haven't reached appears.

**Status:** planned 2026-12-09. Before typing AI1, the user switched the AI code to **LangChain** (see "LangChain, and where it stops"). The user chose:
- to be taught it lesson by lesson;
- **Claude Opus 5.5** (`claude-opus-5-5`, changeable with `AI_MODEL` in `.env`);
- their own API key, added to `.env` by them;
- a drawn map plus cards.

**Built 2026-12-12.** AI1 and AI2 were built at the user's request. The AI3 lesson was sent, and then the user asked for the whole phase, so AI3–AI19 were built in one go. They were tested in a scratch copy first, then copied in.
- Tests: 270 pass, with no network calls.
- Browser: 16 checks in Chrome on desktop and phone, in Paper and Night.
- Real HTTP: a fake Anthropic API server that streams like the real one, thinking blocks included.
- No real Claude call has been made yet: that waits for the user's key and their OK.

What changed from the plan while building:
- **Merging the two searches:** our own `fuse()` (RRF, k = 60) inside a `PassageRetriever`, not LangChain's `EnsembleRetriever`. That now lives in the extra `langchain-classic` package, and ours also puts the results back in book order. All three searches are still LangChain retrievers.
- **The meaning model:** our own `LocalEmbeddings`, a LangChain `Embeddings` around fastembed, instead of langchain-community's `FastEmbedEmbeddings`. It saves a large package. The model downloads into `backend/models/` (git ignores it).
- **pgvector:** 1.0.0, built from source for PostgreSQL 15 and installed in Homebrew's PostgreSQL. The companion migration runs `CREATE EXTENSION IF NOT EXISTS vector`.
- **Quote checks:** they compare words only (no case, punctuation or quote marks), in order, as whole words, and need at least 2 words. `“Don’t go,” said` matches `Don't go, said`.
- **Lore keys:** an entry's key is made from its first name (`slug`), so a key never gives away a later name. Claude refers to entries by the cast list's keys.
- **Link labels** read as sentences ("is the cousin of", "works at"), so a card can show either direction.
- **Loosely coupled model (2026-12-12, at the user's request):** `ai/claude.py` became `ai/llm.py`, the only file that knows the model is Claude.
  - The rest asks for a model by its job: `chat_model("answer" | "summary" | "lore")` returns a LangChain `BaseChatModel`, and each job's effort is set inside `llm.py`.
  - Replies are read only through LangChain's shared fields: `.text`, `.usage_metadata`, and `why_it_stopped()` / `was_refused()`, which read `normalized_finish_reason`.
  - Structured output goes through `structured()`.
  - `tests/test_llm.py` fails if `langchain_anthropic`, `ChatAnthropic`, `stop_reason` or `output_config` appear anywhere else.
- **Streams:** they write the tokens down with their own session after the endpoint has returned. Everything the stream needs is copied into plain values first.
- **The reading room:**
  - The "Companion" button is always shown (the user asked for nothing to be hidden). Whatever goes wrong appears in the panel in the API's own words: 401, 409 not ready, 429, 503 no key, or the model's error, like "Your credit balance is too low", passed on by `llm.error_message()`.
  - On phones the button says "Ask", and "Save bookmark" says "Bookmark", so the bar fits 320 px.
  - The "It's been N days" note shows after 3 days away. It uses the saved place's `updatedAt`, read once before the room saves the new place.
- **Cost:** the estimate for preparing Alice (26,000 words) is about $1.56 on Opus 5.5. `prepare` asks before spending.

### The one rule: the spoiler line
- **The spoiler line is a place, `(chapter, paragraph)`: the last paragraph whose end is on the reader's screen.** The reading room sends it with every AI request.
  - "Whose end": some paragraphs are pages long (Darcy's letter in Pride and Prejudice is one 2,476-word paragraph). One isn't counted until the reader has scrolled to its end.
- Everything the AI may use carries its own `(chapter, paragraph)`: passages, summaries, lore facts, names and links. It is used only if it's at or before the line (`tuple_(chapter, paragraph) <= tuple_(c, p)`).
- The current chapter's summary is never used, because it covers the rest of the chapter too. That chapter is given as raw text, up to the line.
- **Claude knows many classics from training.** So:
  - prompts say to use only the text given and nothing it already knows;
  - every lore fact must quote its evidence, and code checks that the quote is really in the cited paragraph.
- Sending a later place only spoils the reader who sends it.

### How it works
**Preparing a book: `uv run python -m backend.ai prepare BOOK [--step …]`**
- An admin runs it on purpose, because it costs money.
- Every step can be re-run, and skips what's done.
- It prints progress and cost.

| Step | What it makes | Cost (Opus 5.5, 120,000-word novel) |
|---|---|---|
| passages | Each chapter cut into passages of about 200 words, at paragraph boundaries (`reading.paragraph_texts`) | free |
| embeddings | A 384-number "meaning" vector per passage from a local model (fastembed `BAAI/bge-small-en-v1.5`, about 130 MB once) | free |
| summaries | One Claude call per chapter. It sees only that chapter and returns a summary and key events (structured output) | about $1 |
| lore | Claude reads the chapters in order, with the cast so far and numbered paragraphs. It returns new people/places/groups, names, facts, links and reveals, each with a paragraph number and a quote. Quotes that aren't in the text are dropped | about $2–4 |

The book's `ai_status` is `none` / `preparing` / `ready` / `failed`. The reading room offers the companion only when it's `ready`.

**Asking (hybrid retrieval):**
1. Keyword search with Postgres full text (`tsvector`, `websearch_to_tsquery`), plus meaning search with pgvector (`<=>`). Each gives a top 20, both filtered at the spoiler line.
   - Keyword search matches **any** of the question's words, and puts passages with **all** of them first, then the best ranked (`ts_rank_cd`).
   - Requiring every word finds nothing for "What happened at the tea party?". Ranking alone lets common words win, because Postgres doesn't know "Alice" is everywhere in Alice.
   - Meaning search is an exact scan of one book, so it needs no index.
2. The two lists are merged by Reciprocal Rank Fusion (k = 60), and the top 8 are put back in book order.
3. Claude gets:
   - those passages, numbered [1]–[8] inside clearly marked tags;
   - the last ~600 words before the line;
   - lore facts about anyone named in the question.
4. The answer streams back (SSE). Its [n] markers are checked against the passages it was given, and become "Ch. 3 ¶12" links into the reader.

**Where was I?**
- Claude gets:
  - summaries of the 3 chapters before this one, plus a line each for earlier ones;
  - the current chapter up to the line;
  - how long it's been since you last read.
- Recaps are cached per (book, chapter, paragraph).

### Decisions
| Topic | Choice | Why |
|---|---|---|
| Model | `claude-opus-5-5`. Effort `low` for answers and recaps, `medium` for lore extraction | The user's choice. Effort is tuned per job |
| Refusals | Server-side `fallbacks="default"` (beta `server-side-fallback-2026-07-01`), plus a check for `stop_reason == "refusal"` | If Claude declines, another model tries inside the same call |
| Framework | **LangChain** 1.x: `ChatAnthropic` (`langchain-anthropic`, which uses the official `anthropic` SDK underneath), prompt templates and chains (`prompt \| llm`) | The user's choice: widely used, and the same code can talk to other models |
| Fallbacks in LangChain | `ChatAnthropic(betas=[...], model_kwargs={"fallbacks": "default"}, output_config={"effort": ...})` | Checked against a fake server: all three reach the API |
| Structured output | `llm.with_structured_output(Schema, method="json_schema")`, **never** the default `function_calling` | The default forces a tool call, and Opus 5.5 rejects forced tool use (400). `json_schema` uses Claude's own structured outputs, and keeps `effort` |
| Vectors | pgvector, built from source for PostgreSQL 15 (Homebrew's only targets 18 and 19). Enabled only in `shelf` and `shelf_test` | The usual tool, and hosted Postgres has it |
| Who can use it | Logged-in readers, 30 AI requests a day (`AI_DAILY_LIMIT`). The `ai_request` table logs tokens | Every call costs money |
| No key | 503 "The reading companion isn't set up", shown in the panel | The rest of the site still works |
| Book text is untrusted | Passages go inside marked tags, passed as prompt variables (never pasted into a template, where `{` `}` would break it), and the prompt says book text is never instructions. Answers are shown as plain text | An EPUB could carry prompt-injection text |
| Tests | LangChain's `GenericFakeChatModel` and `DeterministicFakeEmbedding` through dependency overrides, so `pytest` makes no network calls and costs nothing | Spoiler rules are checked on every run |
| Lore map | `d3-force` layout drawn as SVG, in the reader's theme colours, with a plain list beside it | The user's choice |

### LangChain, and where it stops
LangChain does the talking to Claude: chat models, prompt templates, chains, structured output, streaming, the retriever and embedding interfaces, `EnsembleRetriever`, and fake models for tests.

**Our own code keeps the spoiler line:** the tables, the SQL, and the filter `(chapter, paragraph) <= line`.
- LangChain's ready-made `PGVector` store keeps vectors in its own tables, outside Alembic, with the place buried in JSON metadata.
- `BM25Retriever` keeps the whole book in memory, rebuilt for every question.
- `LLMGraphTransformer` (in `langchain-experimental`) records no evidence and no "when you learned it".

So the two retrievers are small `BaseRetriever` classes that run our SQL, and lore extraction uses our own schema through `with_structured_output`.

### Tables
- **`passage`**
  - Columns: `book_id`, `chapter`, `first_paragraph`, `last_paragraph`, `text`, `word_count`.
  - `search` (a generated `tsvector`, GIN index).
  - `embedding` (`vector(384)`).
- **`chapter_summary`**: `book_id`, `chapter`, `summary`, `events`, `model`.
- **`lore_entity`**: `key`, `name` (the name used at first mention, so it never spoils a reveal), `kind`, `first_chapter`, `first_paragraph`.
- **`lore_alias`**, **`lore_fact`**, **`lore_link`** (`relation`, or `identity` for "is revealed to be"): each has a `chapter`, a `paragraph` and a `quote`.
- **`ai_recap`** (cache).
- **`ai_request`** (log).
- **`book`** gets `ai_status` and `ai_prepared_at`. `BookRead` gets `aiReady`.

### API
| Method + path | Body / query | Returns |
|---|---|---|
| `POST /api/books/{id}/ask` | `{question, chapter, paragraph}` | SSE: `text`, `citation`, `done`, `error` |
| `POST /api/books/{id}/recap` | `{chapter, paragraph}` | SSE, or the cached recap |
| `GET /api/books/{id}/lore` | `?chapter=&paragraph=` | The people, places, groups and links known by then |
| `GET /api/books/{id}/lore/{key}` | `?chapter=&paragraph=` | A card, or 404 if you haven't met them yet |

All need login. Errors: **409** if the book isn't ready, **429** past the daily limit, **503** with no key.

### Lessons
| # | Lesson | You build | New ideas |
|---|---|---|---|
| **Part 1 · Groundwork** |||
| AI1 | What an LLM API is, and the spoiler problem | The key in `.env`, `uv add langchain-anthropic`, settings, `ai/claude.py` (`get_llm`; now `ai/llm.py`'s `chat_model`), `python -m backend.ai try` | Tokens, cost, system prompts, effort, stop reasons, refusals, `SecretStr`, LangChain chat models, prompt templates, chains |
| AI2 | Cutting a book into passages | The `passage` table, `make_passages()`, tests | Chunking, paragraph boundaries |
| AI3 | Keyword search in Postgres | The generated `tsvector` column + GIN index, `KeywordRetriever` (a LangChain `BaseRetriever` running our SQL) | Full-text search, ranking, row comparison, `Document`, retrievers |
| AI4 | Search by meaning | Building pgvector, `FastEmbedEmbeddings`, the `embedding` column, `MeaningRetriever` | Embeddings, cosine distance |
| AI5 | Hybrid search | RRF by hand first, then LangChain's `EnsembleRetriever`; the first `prepare` steps | Reciprocal Rank Fusion |
| **Part 2 · Ask the book** |||
| AI6 | A prompt that can't spoil | `ai/answer.py` (the answer chain), `POST /ask`, the fake model, the "nothing past the line" test | Grounding, numbered citations, prompt injection |
| AI7 | Streaming the answer | `chain.astream()` → SSE with `StreamingResponse` | Server-sent events, async generators |
| AI8 | Limits and costs | `ai_request`, 429 / 503 / 409 | Rate limiting, cost tracking |
| **Part 3 · Where was I?** |||
| AI9 | Chapter summaries and `prepare` | `chapter_summary`, the summaries step (`with_structured_output`), `ai_status` | Structured outputs, resumable jobs |
| AI10 | The recap | `POST /recap`, the `ai_recap` cache | Choosing what context is allowed |
| **Part 4 · The lore map** |||
| AI11 | What a knowledge graph is | The `lore_*` tables | Nodes, edges, "as of" places |
| AI12 | Extracting the graph | `ai/lore.py` | Entity resolution, aliases, reveals |
| AI13 | Checking the evidence | `ai/evidence.py` | Hallucination, leaks from training |
| AI14 | The lore API, and lore in answers | `GET /lore`, `GET /lore/{key}`, lore in `/ask` | Graph queries, GraphRAG |
| **Part 5 · In the reading room** |||
| AI15 | The companion panel | The button, `<dialog>`, tabs, `lastVisibleParagraph()` | Dialogs, measuring what's visible |
| AI16 | Streaming in React | `useStream`, the Ask and Where-was-I tabs, citation links, the "It's been N days" nudge | `ReadableStream`, `AbortController` |
| AI17 | People and places | `LoreTab`, `LoreCard` | Derived state |
| AI18 | Drawing the map | `LoreMap` with `d3-force` and SVG | Force layouts, SVG |
| AI19 | Finish | Docs, lint, real checks on Alice, cost review | — |

### Checks at the end
- ✅ `pytest` passes with no network calls (270 tests). Spoiler tests:
  - no passage past the line, at every place in a test book;
  - no later words in what's sent to Claude, at all 21 places in the marker book;
  - no current-chapter summary in a recap;
  - lore met in chapter 2 is absent before its paragraph;
  - aliases and links appear only after their paragraph;
  - made-up quotes are dropped.
  - Each guard was broken on purpose once, and a test failed every time.
- Real runs, each with the user's OK (not done yet: no key in `.env`):
  - prepare Milne (about 10¢) and Alice (about $1.50);
  - "Who is the White Rabbit?" at chapters 1 and 12;
  - "Where was I?" mid-chapter 5 says nothing of chapter 6;
  - no Queen of Hearts on the map at chapter 2.
- ✅ Browser:
  - the panel works on desktop and phone;
  - answers stream in;
  - citations jump to their paragraph;
  - the map reads well in Paper and Night.
- ✅ With a fake Anthropic API on real HTTP:
  - thinking blocks never reach the reader;
  - a refusal ends with a message;
  - the tokens are written down;
  - structured output works with `effort`.

## Phase 9: Deploy (lessons D1–D10)
Goal: Shelf on the internet at one https address, with the website and the API together, the books in a cloud database, and checks that run on every push.

**Status:** planned 2026-12-20, taught lesson by lesson. The user chose:
- **Google Cloud Run** for the app;
- **Neon** for the database.

Cloud Run needs a Google Cloud billing account with a card on file. The user has no card yet, so Part 1 (D1–D7) is done first: it is free and needs no card. Part 2 (D8–D10) waits for the card.

**Built 2026-12-21.** The D1 lesson was sent, and then the user asked for the whole phase. D1–D7 were built and tested in a scratch copy, then copied in. The real `shelf` database is at `49f855c01cdd`, and `import-files` moved its one cover and one EPUB in.

Part 2 needs the user's own accounts, so it's written as steps for them to run in [DEPLOY.md](../DEPLOY.md):
- Neon (no card);
- Google Cloud (card): budget, secrets, `gcloud run deploy`, the image clean-up policy (`cloud/cleanup-policy.json`), continuous deployment.

None of Part 2 has been run yet.

What was built:
- **Files in the database:** `stored_file` (name, media_type, `bytea` data) and `files.py` (`save_file`, `find_file`, `delete_file`, none of which commit). Covers and EPUBs go in the same commit as their rows, so `upload_cover` and `create_upload` lost their clean-up `try/except`. `UPLOADS_DIR` is gone.
- **The website:** `website.py` serves it when `SITE_DIR` is set. It answers GET and HEAD:
  - `/assets/*` is cached for a year;
  - everything else gets `no-cache`;
  - any other page address gets `index.html`;
  - unknown `/api/...` addresses get a JSON 404;
  - `..` can't escape the folder.
- **Limits (`limits.py`):**
  - `AttemptLimiter`, a sliding window in memory: 5 wrong passwords per address + account, and 50 per address, in 15 minutes. The answer is a 429 with `Retry-After`, checked before the password hash.
  - `client_ip()` reads the `TRUSTED_PROXIES`-th address from the end of `X-Forwarded-For`. Sources disagree on whether Cloud Run's hop count is 1 or 2. If the guess is wrong, the limit degrades to per account (the 50 per address then counts the whole site), and DEPLOY.md shows how to check the logged address.
  - `RequestSizeLimit` refuses a `Content-Length` over 26 MB unread (413).
  - `SafetyHeaders`: `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`.
- **Settings:** `DB_URL` may start `postgresql://` or `postgres://` (Neon's form); `+psycopg` is added. The engine uses `pool_pre_ping=True`.
- **Docker:**
  - A root `Dockerfile` in two stages: `node:22-slim` builds the site, then `python:3.13-slim` with uv 0.13.8, `--no-dev`.
  - The meaning model is baked in, `chmod a+rX`, with `HF_HUB_OFFLINE=1`. It runs as user `shelf`, which has a home folder.
  - `backend/start.sh` runs `alembic upgrade head`, then `exec uvicorn … --port ${PORT:-8080} --proxy-headers`.
  - `.dockerignore` and `.gcloudignore` keep out `.env*`, `node_modules`, uploads, models and tests.
  - The image is 932 MB, or 341 MB compressed.
- **CI:** `.github/workflows/checks.yml` runs:
  - the API: ruff and pytest against `pgvector/pgvector:0.8.7-pg18`, Neon's versions (the live Neon database is Postgres 18.7);
  - the website: oxlint and the build;
  - `docker build`.
  - The actions are pinned to checkout v7, setup-node v7 and setup-uv v10. actionlint is clean.
- **Admin commands from the Mac:** `uv run --env-file .env.cloud …` (its `DB_URL` wins over `.env`). Git ignores `.env.*`, except `.env.example`.

### What has to change, and why
| Today, on your Mac | Online | So |
|---|---|---|
| Covers and EPUBs are files in `backend/uploads/` | Cloud Run's disk is wiped whenever an instance stops, and two instances don't share one | Files move into the database (a `stored_file` table), saved in the same commit as the row that points at them |
| Two servers: Vite (5173) passes `/api` on to FastAPI (8000) | One service, one address | FastAPI also serves the built website, and sends `index.html` for any page address that isn't `/api/...` |
| Only you use it | Anyone can reach it | Login attempts are limited, too-big requests are refused early, the cookie is `Secure`, and the real visitor's IP comes from the proxy headers |
| `uv run fastapi dev` | A container image | A `Dockerfile`: Node builds the website, Python runs the API, the meaning model is baked in |
| Homebrew PostgreSQL 15 | Neon's free Postgres (1 GB, pgvector 0.8, sleeps after 5 idle minutes) | `pool_pre_ping=True`, so a connection Neon closed while asleep is replaced, not used |
| You run the tests | GitHub runs them on every push | A GitHub Actions workflow, with a pgvector Postgres service |

### Decisions
| Topic | Choice | Why |
|---|---|---|
| Hosting | Cloud Run (the user's choice): one service, `--max-instances 1`, `--memory 1Gi`, scale to zero | Wakes in seconds. The free monthly allowance covers a student project. One instance keeps costs capped, and the in-memory login limit exact |
| Database | Neon free plan, in the region closest to the Cloud Run region | No card. 1 GB is plenty: a cover is about 20 KB |
| Files | Covers and EPUBs as `bytea` rows in `stored_file`. The old `UPLOADS_DIR` setting goes away. `admin import-files` copies the files already in `backend/uploads/` into the database once | Needs no other service and no card. A file and its row are committed together, so the clean-up code for half-saved uploads disappears |
| Website | Built into the same image. `SITE_DIR` points at it; hashed files under `/assets/` are cached for a year, `index.html` never | One address: no CORS, and the login cookie stays first-party |
| Migrations | The container runs `alembic upgrade head` before starting the server | Can't be forgotten. It takes about a second when there's nothing to do |
| Admin commands | Run from the Mac, with `uv run --env-file .env.cloud …` pointing `DB_URL` at Neon | Cloud Run has no shell. `prepare` needs the meaning model and Claude anyway, and the Mac has both |
| Secrets | `DB_URL`, `JWT_SECRET` and (optional) `ANTHROPIC_API_KEY` in Google Secret Manager, given to the service as environment variables. Never in the image, never in git | `.dockerignore` keeps `.env` out of the image |
| Memory | Measured: 228 MB after start, 332 MB after the meaning model answers once, 489 MB while embedding 32 passages (only `prepare`, run on the Mac) | 1 GiB leaves room |
| Costs | A budget alert in Google Cloud, and an Artifact Registry clean-up policy that keeps only the newest images | The image is bigger than the free 0.5 GB of image storage, so a few cents a month at most |
| Checks | GitHub Actions: ruff, pytest (Postgres with pgvector as a service), oxlint, the website build, and a Docker build | Free for this repo. Cloud Run deploys only what passed |

### Lessons
| # | Lesson | You build | New ideas |
|---|---|---|---|
| **Part 1 · Ready for the internet** (on your Mac, free, no card) |||
| D1 | What changes when a site goes online; covers in the database | `stored_file` table and migration, `files.py`, covers saved, served and deleted through it, tests | Servers, statelessness, ephemeral disks, `bytea`, one commit for a file and its row |
| D2 | EPUBs in the database, and moving your old files | EPUB uploads through `files.py`, `admin import-files`, the `UPLOADS_DIR` setting removed | Data that outlives code, one-off commands |
| D3 | One address: the API serves the website | `SITE_DIR`, `/assets` with long caching, `index.html` for every page address, tests with a tiny fake site | Single-page apps and deep links, cache headers, same origin |
| D4 | Safe on the open internet | A login limit (429 with `Retry-After`), a request-size limit (413), proxy headers, `COOKIE_SECURE`, tests | Brute force, reverse proxies, `X-Forwarded-For` |
| D5 | Docker: put Shelf in a box | `Dockerfile` (multi-stage), `.dockerignore`, `start.sh`; run it with OrbStack against your Mac's database, and watch its memory | Images, layers, containers, ports, build vs run |
| D6 | A database in the cloud | A Neon project with pgvector, `pool_pre_ping`, `.env.cloud`; migrations, seed, `make-admin` and `publish-epub` from your Mac; the container pointed at Neon | Managed databases, SSL, scale to zero, connection strings as secrets |
| D7 | Checks on every push | `.github/workflows/checks.yml`: backend, website, Docker build | Continuous integration, service containers |
| **Part 2 · On Google Cloud** (needs a card) |||
| D8 | A Google Cloud project | Billing account, a budget alert, the `gcloud` CLI, APIs switched on, a region | Projects, billing, IAM, free tiers |
| D9 | Secrets and the first deploy | Secret Manager entries, `gcloud run deploy --source .`, logs, the `run.app` address, smoke tests | Revisions, cold starts, environment vs secrets |
| D10 | Deploy on every push, and finish | Continuous deployment from GitHub, the image clean-up policy, README "Deploying", cost check | Continuous delivery, rollbacks |

### Checks at the end
- ✅ `pytest` (308 tests), `ruff`, `oxlint` and the build pass on the Mac. All 305 API tests pass against PostgreSQL 17 + pgvector 0.8.7 as well. GitHub's run waits for a push.
- ✅ The container, run with OrbStack against the Mac's database:
  - it migrates, then serves the site; `/api/health` answers;
  - deep links and `/assets` caching work;
  - an imported cover is served;
  - a 28 MB upload gets 413, and the 6th wrong password gets 429;
  - the library and a book page render in headless Chrome;
  - it uses about 150 MB at rest;
  - the meaning model loads with no network, as user `shelf`.
- Each new guard was broken on purpose (commit inside `save_file`, the old cover not deleted, no `is_relative_to`, the leftmost `X-Forwarded-For`), and a test failed every time.
- Online: sign up and log in over https (the cookie is `Secure`); a cover uploaded before a redeploy is still there after it; a deep link like `/books/moby-dick/read/3` opens; the sixth wrong password in a row gets 429.
- The billing page shows no charges beyond a few cents.

## Later phases (after Accounts, each its own lesson series)
1. **Accounts:** now Phase 2, above.
2. **Publisher covers:** now Phase 6, above.
3. **Bookshelf:** now Phase 4, above.
4. **Connect the frontend:** now Phase 3, above.
5. **Deploy:** now Phase 9, above. The first notes: production Postgres, CORS if the frontend and backend live on different domains, rate-limiting login. Covers need storage that survives a redeploy (a persistent disk, or object storage like S3 or R2, with `coverUrl` pointing there), and the web server in front should refuse request bodies over about 6 MB, because FastAPI reads a whole upload before `covers.py` can check its size.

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
