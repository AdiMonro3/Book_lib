# Shelf

**An online library of classic books, with a reading room and an AI reading companion that never spoils the story.**

**Try it live:** https://shelf-600701817549.asia-southeast1.run.app

On Shelf you can browse a library of books, save them to shelves of your own, and read them in the browser. While you read, an AI companion can tell you where you left off, answer questions about the story, and draw a map of the characters and places. It does all of this using **only the pages you've already read**, so it never gives away what happens next.

## Features

### Browse the library
- Search by title or author, filter by genre and by publication year, and sort by title, author or year.
- Every book has its own page. A book without a real cover gets a drawn one.

### Your bookshelf
- Make an account and save books to your bookshelf.
- Sort them into shelves you name yourself, like playlists. A book can be on several shelves at once.
- Find a shelf instantly with the search in the sidebar, and pick up a book where you left it with **Continue reading**.

### The reading room
- Read whole books in the browser, chapter by chapter. Their text comes from real EPUB files.
- Choose a page colour (Paper, Sepia or Night) and one of seven text sizes.
- Shelf remembers your place down to the paragraph. When you're logged in, it's saved to your account, so it follows you to any device. When you're not, it's saved in your browser.
- Save bookmarks to come back to.

### Publishers and admins
- Readers can apply to become publishers and choose the books they want to look after. An admin approves or rejects each application.
- Publishers upload a cover for each of their books. Shelf crops it to the right shape and makes it smaller for the web.
- Publishers upload books as EPUB files. Shelf checks the file, splits it into chapters, and cleans up its formatting. A review page lets them choose which chapters to keep, and an admin publishes the book.

## The AI reading companion

The companion is Shelf's main feature. Press **Companion** in the reading room and you get three tools:

| Tool | What it does |
|---|---|
| **Where was I?** | A short recap of the story so far, ending with "You stopped at: …". If you come back to a book after 3 days or more, Shelf offers you one. |
| **Ask** | Ask anything, like "Who is Desi again?" The answer appears word by word, with links that jump to the paragraphs it came from. |
| **People & places** | A drawn map of the characters, places and groups, with lines showing how they're connected. Tap one to see everything you've learned about them so far. |

### No spoilers, by design

Every piece of the book the AI is allowed to use carries its place in the book: a chapter and a paragraph. That includes each passage of text, each chapter summary, and each fact about a character. Your place is the last paragraph you've finished reading on the screen. **Anything after your place is removed before the AI sees it.** On top of that:

- **The current chapter's summary is never used**, because it describes the whole chapter, including the part you haven't read. The AI gets the chapter's actual text, up to your place, instead.
- **Characters appear under the name they're introduced with.** If someone turns out to be someone else, that link only shows up once you've read the reveal. A character you haven't met yet isn't on the map at all. Even asking for them directly gets "not found".
- **Claude may already know famous books** from its training. So its instructions forbid using anything except the text it's given. Every fact on the lore map must also quote the book, and Shelf's code checks that the quote really is in the paragraph it names. Facts that fail the check are thrown away.
- **The book's text is treated as quoted material, never as instructions.** So words hidden in an uploaded book can't take control of the AI. This kind of attack is called prompt injection.

### How it works

**1. Preparing a book (once per book).** An admin runs this once for each book. After that, every reader can use the companion on it.

| Step | What it makes | Cost |
|---|---|---|
| Passages | Cuts each chapter into passages of about 200 words, always at the end of a paragraph | Free |
| Embeddings | Turns each passage into a list of 384 numbers that capture its meaning, so passages can be found by meaning as well as by wording. This uses a small model (`bge-small-en-v1.5`) that runs on Shelf's own server | Free |
| Summaries | One Claude call per chapter: a summary, a one-line version and the key events | Paid |
| Lore | Claude reads the chapters in order. For each one, it gets the list of characters found so far, and returns new characters, new names, facts and connections. Each comes with its paragraph number and a quote | Paid |

For example, preparing *Gone Girl* (71 chapters) cost about $0.30 with Claude Haiku 5.5.

**2. Answering a question.** This is hybrid **retrieval-augmented generation (RAG)**: Shelf first finds the right passages, then gives only those to Claude.

```
your question
   ├─► keyword search  (PostgreSQL full-text search)
   └─► meaning search  (pgvector: the closest embeddings)
          │
          ▼
   both lists cut off at your place, then merged into one ranking
   (Reciprocal Rank Fusion), and the best 8 passages kept
          │
          ▼
   Claude gets: those 8 passages + the page you're on + facts about anyone you named
          │
          ▼
   the answer, sent to your screen as it's written, with numbered links back to the book
```

Keyword search finds exact names and phrases. Meaning search finds passages that say the same thing in other words. Using both gives better results than either one alone.

**3. Where was I?** Claude gets the summaries of the 3 chapters before yours in full, one line for each chapter before those, and the text of your current chapter up to your place.

### Keeping the cost under control
- Each reader can make 30 AI requests a day. The number is a setting.
- A recap is saved for the place it was made, so asking again at the same spot is free.
- The People & places map costs nothing to open, because it reads the lore saved when the book was prepared.
- Every call to Claude is logged with the tokens it used, and one command adds up what everything has cost.
- The Claude model is a single setting, so you can switch between Opus, Sonnet and Haiku to trade quality against cost.

## How it's built

| Part | Built with |
|---|---|
| Website | React 19, Vite, Tailwind CSS, React Router, d3-force (the lore map) |
| API | Python 3.13, FastAPI, SQLAlchemy 2, Alembic, Pydantic |
| Database | PostgreSQL, with pgvector for meaning search and built-in full-text search for keywords |
| AI | Claude through LangChain, and fastembed for the embeddings |
| Hosting | Google Cloud Run and Neon |
| Checks | 310 automated tests (pytest), ruff, oxlint, and GitHub Actions on every push |

Online, the whole of Shelf runs in **one container**. The API also serves the built website, so both share one address:

```
browser ──https──► Google Cloud Run: one container ──► Neon: PostgreSQL + pgvector
                   (FastAPI: the API, plus the     ──► Claude API (the companion)
                    built React website)
```

Uploaded covers and books are kept in the database rather than on the server's disk, so they survive restarts.

**Security:**
- Passwords are stored as Argon2 hashes.
- Logins use a cookie that the page's JavaScript can't read.
- After 5 wrong passwords, logging in to that account is paused for 15 minutes.
- Uploads over 25 MB are refused.
- Uploaded EPUBs are checked and cleaned before anything from them is shown.

## Project layout

| Folder or file | What's in it |
|---|---|
| [`backend/`](backend/) | The API, the AI companion (`src/backend/ai/`), the database migrations and the tests. Its [README](backend/README.md) lists every endpoint and admin command |
| [`frontend/book_lib/`](frontend/book_lib/) | The website. See [its README](frontend/book_lib/README.md) |
| [`Dockerfile`](Dockerfile) | Builds the website and the API into one container |
| [`DEVELOPING.md`](DEVELOPING.md) | How to run Shelf on your own computer |
| [`DEPLOY.md`](DEPLOY.md) | How to put it online with Neon and Google Cloud Run |
| [`backend/PLAN.md`](backend/PLAN.md), [`frontend/PLAN.md`](frontend/PLAN.md) | How Shelf was planned and built, phase by phase |
