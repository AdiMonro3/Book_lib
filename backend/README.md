# Shelf API

The backend for **Shelf**, a website for browsing classic books. It's a FastAPI app that serves the book catalog from PostgreSQL. It can search, filter by genre and year, and sort, and it gives the per-genre counts that the library sidebar shows. It also handles accounts (sign-up, login with a secure cookie, and logout) and each reader's bookshelf of saved books, which they can sort into shelves they name themselves. Readers can apply to become publishers; once an admin approves them, they can upload a real cover for each book they publish. Publishers and admins add books by uploading **EPUB** files, which bring each book's whole text: an admin checks and publishes them, and then anyone can read them in the reading room, where logged-in readers keep their place and bookmarks. Once an admin prepares a book, the **reading companion** (Claude, through LangChain) recaps the story and answers questions about it, using only what the reader has read so far, and draws a map of the people and places they've met.

## What you need

- Python 3.13 and [uv](https://docs.astral.sh/uv/)
- PostgreSQL 15 or newer, running on `localhost:5432`, with the [pgvector](https://github.com/pgvector/pgvector) extension installed (step 2 below)
- For the reading companion only: an Anthropic API key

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

   Then install pgvector into PostgreSQL, once. The reading companion keeps each passage's "meaning" in a pgvector column, and a migration turns it on in `shelf` (and the tests in `shelf_test`). Homebrew's `pgvector` only fits PostgreSQL 18 and newer, so for Homebrew's PostgreSQL 15 build it from source (the Xcode command line tools are enough):

   ```sh
   git clone --branch v1.0.0 --depth 1 https://github.com/pgvector/pgvector.git /tmp/pgvector
   cd /tmp/pgvector
   make PG_CONFIG=/opt/homebrew/opt/postgresql@15/bin/pg_config
   make install PG_CONFIG=/opt/homebrew/opt/postgresql@15/bin/pg_config
   ```

   On a hosted PostgreSQL, pgvector is usually there already.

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

To run it together with the website, see the [README one folder up](../README.md). To put it online, see [DEPLOY.md](../DEPLOY.md).

## Endpoints

| Method | Path | Returns |
|---|---|---|
| GET | `/api/health` | `{"status": "ok", "database": "ok"}`, or 503 if PostgreSQL can't be reached |
| GET | `/api/genres` | The 6 genres, in sidebar order |
| GET | `/api/books` | The matching books, plus `total` and `genreCounts` |
| GET | `/api/books/{book_id}` | One book, or 404. Every book also has `description` and `chapterCount` (0 until its text is published) |
| GET | `/api/books/{book_id}/chapters` | The book and its contents: each chapter's `position`, `label`, `title`, `part` and `words`, and `totalWords`. Empty if it can't be read yet |
| GET | `/api/books/{book_id}/chapters/{position}` | One chapter's text as safe `html`, with `wordsBefore`, `totalWords` and `chapterCount` (for "8% of the book"), or 404 |
| POST | `/api/auth/register` | Creates an account and logs you in: 201 with `id`, `name`, `email`, `role` (`"reader"`) and `isAdmin`, 409 if the email is taken, 422 if a field is invalid |
| POST | `/api/auth/login` | Logs you in: 200 with the account, or 401 `Wrong email or password.` After 5 wrong passwords for one account (or 50 for any) from one address in 15 minutes: 429, with `Retry-After` |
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
| POST | `/api/uploads` | Publishers and admins: uploads an EPUB (form field `file`, and `bookId` for the text of an existing book). It's read at once: 201 with the draft, 413 over 25 MB, 422 saying what's wrong with the file |
| GET | `/api/uploads` | Your uploads, the newest first, with their `status` |
| GET | `/api/uploads/{upload_id}` | One of your uploads (admins: anyone's): its `details`, `chapters` (without their text), `warnings`, `coverUrl`, and the `problems` to fix before it can go on |
| GET | `/api/uploads/{upload_id}/chapters/{position}` | One chapter found in it, with its text, to preview |
| PATCH | `/api/uploads/{upload_id}` | Corrects it: `{"details": {...}, "bookId": ..., "chapters": [{"include", "title"}, ...]}`. Only what's sent changes. 409 once it's waiting for review (except for admins) or published |
| POST | `/api/uploads/{upload_id}/submit` | Sends your upload for review: 422 listing what's missing, like the year |
| DELETE | `/api/uploads/{upload_id}` | Discards your draft or rejected upload, with its file: 204 |
| GET | `/api/admin/uploads` | Admins only: uploads waiting for review (oldest first), then the recently decided ones |
| POST | `/api/admin/uploads/{upload_id}/publish` | Admins only: publishes it, as a new book or as the new text of an existing one. Also an admin's own draft |
| POST | `/api/admin/uploads/{upload_id}/reject` | Admins only: rejects it with `{"reason": "..."}`, which the uploader sees |
| GET | `/api/me/reading` | The books you've started, the most recent first, with your chapter and `percent` |
| GET | `/api/me/reading/{book_id}` | Where you stopped in a book (`chapter`, `paragraph`), or `null` |
| PUT | `/api/me/reading/{book_id}` | Saves your place from `{"chapter": 3, "paragraph": 12}` |
| DELETE | `/api/me/reading/{book_id}` | Forgets your place in a book: 204 |
| GET | `/api/me/bookmarks` | Your bookmarks, the newest first, or one book's in reading order with `?book=moby-dick` |
| POST | `/api/me/bookmarks` | Bookmarks a paragraph from `{"bookId", "chapter", "paragraph"}`: 201, or 200 with the same bookmark if it's already there |
| DELETE | `/api/me/bookmarks/{bookmark_id}` | Removes one of your bookmarks: 204 |
| POST | `/api/books/{book_id}/ask` | Asks the reading companion `{"question", "chapter", "paragraph"}`. The answer streams back as server-sent events (see below), using only the book up to that place |
| POST | `/api/books/{book_id}/recap` | "Where was I?" for `{"chapter", "paragraph"}`: a short recap, streamed the same way. A recap already written for that place comes back at once |
| GET | `/api/books/{book_id}/lore?chapter=&paragraph=` | The lore map at that place: the `entries` (people, places, groups and things) you've met, with their other names and how many facts you know, and the `links` between them |
| GET | `/api/books/{book_id}/lore/{key}?chapter=&paragraph=` | One entry's card: its names, the facts in the order you learned them, and its links. 404 if you haven't met it yet, the same as if it didn't exist |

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
| `publish-epub FILE you@example.com --book moby-dick` | Uploads an EPUB as this admin and publishes it straight away, as the text of an existing book |
| `publish-epub FILE you@example.com --year 1924 --genre childrens-fiction` | The same for a new book. Without `--year` and `--genre` it stops, and leaves a draft to finish on the website |
| `import-files` | Copies the covers and EPUBs from the old `uploads/` folder into the database, where they live now. Safe to run again. Afterwards you can delete `uploads/` |

Each one runs as `uv run python -m backend.admin <command>` from `backend/`.

### Covers

Publishers upload covers on the Publisher page, which calls `PUT /api/publisher/books/{book_id}/cover`. The API checks the image (JPEG, PNG or WebP, by what's really in the file), turns phone photos upright, crops the middle to the cover's shape, and saves it as a 390 × 490 WebP **in the database** (the `stored_file` table), in the same commit as the book's new `coverUrl`. Online, the server's own disk is wiped whenever it restarts, so files never go there. Every upload gets a new name, so browsers may keep a cover for a year without asking again.

## Books from EPUBs

A book's text comes from an EPUB: a zip of small web pages with a description of the book. On the website, publishers and admins choose **Upload an EPUB** (on `/publisher` or `/admin`):

1. **Read.** The API opens it straight away (`epub.py`, `epub_text.py`). It refuses anything that isn't a readable EPUB: not a zip, a zip bomb (over 2,000 files or 200 MB unpacked), XML tricks (`defusedxml`), or copy protection (DRM). It reads the title, author, language, description, subjects and cover, and splits the text into chapters where the table of contents points, and where each page starts. Title pages, licences and notes are left out; extras like a dedication are listed but unticked. Then every chapter is rebuilt from a short list of plain tags (`<p>`, `<em>`, `<blockquote>`...) **with no attributes**, so nothing in an uploaded file can run code or load anything on the site. Pictures are left out (the reading room is text only), and the uploader is told.
2. **Check.** The review page (`/uploads/{id}`) shows what was read. An EPUB describes the ebook, not the original book, so a person fills in the year it was first published (its own date is when the ebook was made) and the genre. They also choose whether it's a new book or the text of one already on Shelf, tick chapters and correct their titles. A publisher may only add text to the books they publish.
3. **Review.** A publisher sends it for review. An admin publishes it or rejects it with a reason, which the publisher sees, and they can correct it and send it again. An admin's own uploads can be published straight away.
4. **Publish.** In one transaction: a new book (its id from its title, a drawn cover in one of the 12 covers' colours, or the EPUB's cover) or an existing book whose chapters are replaced. New books uploaded by a publisher are theirs.

The uploaded file is kept in the database too (`stored_file`), so it can be read again if the importer improves. To see what the importer makes of an EPUB without uploading it:

```sh
uv run python -m backend.epub data/epubs/moby-dick.epub
```

```sh
uv run python -m backend.epub data/epubs/moby-dick.epub --chapter 3
```

The first lists the details and every chapter; the second prints one chapter's HTML. `data/epubs/` is for EPUBs to try things on: git ignores it. The [Standard Ebooks](https://standardebooks.org) EPUBs of the 11 books it has are there, plus *When We Were Very Young*; *A Room of One's Own* isn't on Standard Ebooks.

## The reading companion

Three things in the reading room, all using **only what the reader has read**:

- **Where was I?** A short recap of the story up to the reader's place.
- **Ask.** A question about the book, answered with links back to the paragraphs it used.
- **People & places.** A map of everyone and everything the reader has met, with a card for each.

**The spoiler line.** The reading room sends the reader's place: the chapter, and the last paragraph whose end they've seen. Everything the companion uses has a place too, and only what's at or before the reader's is used. In SQL that's `(chapter, last_paragraph) <= (3, 12)`. Claude knows many classics already, so the prompts tell it to use only the text it's given, and every lore fact must quote the paragraph it comes from. Quotes that aren't really there are dropped.

**Preparing a book.** An admin does it once per book. The last two steps cost money, so it says roughly how much first and asks:

```sh
uv run python -m backend.ai prepare alices-adventures-in-wonderland
```

1. **passages**: each chapter cut into passages of about 200 words, at paragraph ends (free).
2. **embeddings**: each passage's meaning as 384 numbers, from a small model that runs on this computer (free; the model, about 130 MB, downloads into `models/` the first time; a few minutes for a long novel).
3. **summaries**: Claude summarises each chapter, seeing only that chapter (about $1.50 for a 120,000-word novel on Opus 5.5).
4. **lore**: Claude reads the chapters in order and lists who and what appears, other names, facts and links, each with its paragraph and a quote (about $5 for a 120,000-word novel).

Each step skips what's done, so a run that stopped can simply be run again. `--step embeddings` runs one step. When all four are done, the book's `aiReady` is `true` and the companion can answer. The reading room always shows the Companion button. Until then (or with no key, or no credit on the account) the panel shows the API's own error, such as "The reading companion isn't ready for this book yet." Publishing a new text for the book removes everything the companion made from the old one.

```sh
uv run python -m backend.ai search alices-adventures-in-wonderland "Who stole the tarts?" --at 12 100
uv run python -m backend.ai costs
```

`search` shows what the companion would find for a reader at chapter 12, paragraph 100 (`--how keyword`, `meaning` or `both`). `costs` adds up every Claude call so far from the `ai_request` table.

**How an answer is made.** Keyword search (PostgreSQL full-text search) and meaning search (pgvector) each find 20 passages before the reader's place. Reciprocal Rank Fusion merges them, and the best 8 go to Claude in book order. Claude also gets the last ~600 words before the place, and notes on anyone the question names. Book text goes in as quoted material, never as instructions. Recaps use the summaries of the finished chapters, never the current chapter's, which covers the rest of it, plus the current chapter's text up to the place.

**Streaming.** `/ask` and `/recap` answer with `text/event-stream`:

```
event: sources            /ask only: the passages the answer may cite, numbered from 1
data: {"sources": [{"n": 1, "chapter": 3, "firstParagraph": 10, "lastParagraph": 14, "chapterName": "..."}]}

event: text               the next few words
data: {"text": "The White Rabbit is "}

event: done               finished
data: {"cached": false}

event: error              stopped, with a message for the reader
data: {"message": "The companion can't answer that."}
```

Try it with `curl -N`, which shows each event as it arrives.

**Limits.** All four endpoints need a login. Each reader may ask for 30 answers and recaps in 24 hours (`AI_DAILY_LIMIT` in `.env`); cached recaps don't count. They answer 409 if the book isn't prepared, 429 past the limit, and 503 if there's no `ANTHROPIC_API_KEY`.

**Tests.** `tests/fakes.py` has stand-ins for Claude and the meaning model, so `pytest` makes no network calls and costs nothing. The marker book in it says where each paragraph is ("Marker c2p3"), and the tests ask at every place in it and check that nothing past the place reached Claude.

## Endpoints that need a login

Add a `CurrentUser` parameter. FastAPI then answers 401 to anyone who isn't logged in, and hands your function the logged-in `User`. `routers/shelf.py` is a full example:

```python
from backend.security import CurrentUser


@router.get("/greeting")
def greeting(user: CurrentUser) -> dict:
    """Say hello to whoever is logged in."""
    return {"message": f"Hello, {user.name}!"}
```

For publishers only, use `CurrentPublisher` instead: it also answers 403 to readers. `routers/publisher.py` uses it. For admins only, use `CurrentAdmin`, as `routers/review.py` does. For publishers and admins (who may upload books), use `CurrentUploader`, as `routers/uploads.py` does.

## Test and lint

```sh
uv run pytest
uv run ruff check
uv run ruff format
```

The tests use the `shelf_test` database. On every run they empty it, build the tables by running every migration, and load the data, so they never touch your `shelf` data. Covers and EPUBs uploaded by the tests are saved in `shelf_test` too. The tests make their own tiny EPUBs (`tests/epub_maker.py`); `test_real_epubs.py` also reads every EPUB in `data/epubs/` and checks each chapter is safe, and is skipped if there are none.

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
data/epubs/        EPUBs to try the importer on (not in git)
start.sh           how the Docker container starts: migrations, then the server
src/backend/
  main.py          creates the app and plugs in the routers
  routers/         the endpoints, one file per group
  catalog.py       the SQL for searching, filtering, sorting and counting
  covers.py        checks, crops and saves uploaded cover images
  files.py         uploaded files (covers, EPUBs), kept in the stored_file table
  website.py       serves the built website, once deployed (SITE_DIR)
  limits.py        the login limit, the request-size limit, safety headers
  epub.py          opens an EPUB safely and reads its details; `python -m backend.epub`
  epub_text.py     the EPUB's pages → chapters of safe HTML
  uploads.py       EPUB uploads: from the file to a draft, and from a draft to a book
  reading.py       a stored chapter's paragraphs, for bookmarks
  ai/              the reading companion; `python -m backend.ai`
    llm.py           the chat model (Claude), and what calls cost: the only file that knows it's Claude
    passages.py      chapters → passages
    embeddings.py    the local meaning model
    search.py        keyword, meaning and hybrid search, all stopping at the reader's place
    answer.py        the prompt for answers
    summaries.py     chapter summaries
    recap.py         the prompt for "Where was I?"
    lore.py          the lore map: extraction, checks, and what a reader knows at a place
    evidence.py      checking that a quote is really in its paragraph
    prepare.py       the prepare steps
    usage.py         the request log, the daily limit, costs
  applications.py  applications to become a publisher, shared by two routers
  admin.py         the admin commands: admins, publishers, their books, publish-epub, import-files
  schemas.py       the JSON shapes the API takes in and sends back
  security.py      password hashing, login tokens, CurrentUser, CurrentPublisher, CurrentAdmin, CurrentUploader
  models.py        the database tables
  db.py            the database connection
  config.py        reads the settings from .env
  seed.py          loads data/ into the tables
models/            the meaning model, once downloaded (not in git)
tests/             the pytest tests
```
