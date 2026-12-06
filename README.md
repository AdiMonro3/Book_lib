# Shelf

A website for browsing classic books. You can search the library, filter it by genre and publication year, sort it, open any book's page, and create an account to save books to your own bookshelf and sort them into shelves you name yourself, like playlists. Readers can apply to become publishers, and once an admin approves them, upload a real cover for each book they publish.

It comes in two parts that run side by side:

| Folder | What it is | Built with |
|---|---|---|
| [`backend/`](backend/) | The API: books, genres, accounts, bookshelves and covers, stored in PostgreSQL | FastAPI, SQLAlchemy, Alembic, Pillow |
| [`frontend/book_lib/`](frontend/book_lib/) | The website you open in the browser | React, Vite, Tailwind CSS, React Router |

## What you need

- [Node.js](https://nodejs.org/) 20.19 or newer (22 is fine)
- Python 3.13 and [uv](https://docs.astral.sh/uv/)
- PostgreSQL 15 or newer, running on `localhost:5432`

## Set up (once)

1. Set up the backend: create the databases, fill in `.env`, build the tables and load the books. The steps are in [backend/README.md](backend/README.md#set-up).

2. Install the website's packages:

   ```sh
   cd frontend/book_lib
   ```

   ```sh
   npm install
   ```

## Run it

Start both servers, each in its own terminal window.

**Terminal 1: the API**, on port 8000:

```sh
cd backend
```

```sh
uv run fastapi dev src/backend/main.py
```

**Terminal 2: the website**, on port 5173:

```sh
cd frontend/book_lib
```

```sh
npm run dev
```

Then open http://localhost:5173.

Both commands reload by themselves when you save a file. Stop either one with Ctrl+C.

## How the two talk

The browser only ever talks to the website, on `localhost:5173`. Whenever the page asks for something under `/api/...`, Vite passes the request on to the API on port 8000 (see `server.proxy` in [vite.config.js](frontend/book_lib/vite.config.js)). To the browser, everything comes from one address. That means there's no CORS to set up, and the login cookie is sent with every request.

```
browser ──► localhost:5173 (Vite) ──/api/...──► localhost:8000 (FastAPI) ──► PostgreSQL
```

The books, genres and bookshelves live only in the database. The website asks for them each time a page needs them:

| Page | Asks for |
|---|---|
| Every page | `GET /api/auth/me`, once when the site opens, to know who's logged in |
| Every page, when logged in | `GET /api/me/shelf` and `GET /api/me/shelves`, once after logging in, for the Save buttons, the shelves and the bookshelf |
| Home | `GET /api/books` and `GET /api/genres` for the "Find your next good read" row |
| Library | `GET /api/books?…` with the search, filters and sort, and `GET /api/genres` for the sidebar |
| A book (`/books/moby-dick`) | `GET /api/books/moby-dick` and `GET /api/genres`. Save and Remove send `PUT` and `DELETE /api/me/shelf/moby-dick` |
| Add to a shelf (`/books/moby-dick/shelves`) | `GET /api/books/moby-dick`. Add and Remove send `PUT` and `DELETE /api/me/shelves/{id}/books/moby-dick` |
| My bookshelf (`/bookshelf`, `/bookshelf?shelf=3`) | The saved books and shelves it already has, and `GET /api/genres`. New shelf, Rename and Delete shelf send `POST`, `PATCH` and `DELETE /api/me/shelves/…` |
| Publisher (`/publisher`), for a reader | `GET /api/me/publisher-application` and `GET /api/me/publisher-application/books`. Send application and Withdraw send `POST` and `DELETE /api/me/publisher-application` |
| Publisher (`/publisher`), for a publisher | `GET /api/publisher/books`. Save cover and Remove cover send `PUT` and `DELETE /api/publisher/books/moby-dick/cover` |
| Admin (`/admin`, for admins) | `GET /api/admin/applications`. Approve and Reject send `POST /api/admin/applications/{id}/approve` and `…/reject` |
| Log in, Join | `POST /api/auth/login`, `POST /api/auth/register` |

Uploaded covers load from `/api/covers/…`, wherever a book appears. Books without one get a drawn cover. How readers become publishers, and how to make yourself the first admin, is in [Becoming a publisher](backend/README.md#becoming-a-publisher).

If the API isn't running, the website still opens: the library, the book pages and the home page's book row say they couldn't reach the books, and the navbar shows you as logged out. Start the API, reload, and everything comes back.

## Checks

From `frontend/book_lib`:

```sh
npm run lint
```

```sh
npm run build
```

From `backend` (the tests use their own `shelf_test` database):

```sh
uv run pytest
```

```sh
uv run ruff check
```

## Plans

- [backend/PLAN.md](backend/PLAN.md): the API, accounts, and connecting the website, step by step
- [frontend/PLAN.md](frontend/PLAN.md): the website's design and pages
