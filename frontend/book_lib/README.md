# Shelf website

The website for **Shelf**, a place to browse and read classic books. It's a React app built with Vite. Everything it shows (books, genres, accounts, bookshelves, covers, a book's text, the reading companion) comes from the Shelf API in [`backend/`](../../backend/). This folder holds only the pages.

What Shelf is and what it does is in the [main README](../../README.md). How to run the API and the website together is in [DEVELOPING.md](../../DEVELOPING.md).

## What you need

- [Node.js](https://nodejs.org/) 20.19 or newer (22 is fine)
- The Shelf API running on `localhost:8000`. Setting it up is in [backend/README.md](../../backend/README.md#set-up).

Without the API, the website still opens. It says it couldn't reach the books and shows you as logged out. Start the API, reload, and everything comes back.

## Set up

Run every command from this folder, `frontend/book_lib/`.

```sh
npm install
```

## Run it

Start the API first, then:

```sh
npm run dev
```

Open http://localhost:5173. The page reloads by itself when you save a file. Stop it with Ctrl+C.

| Command | What it does |
|---|---|
| `npm run dev` | Runs the website on port 5173, and passes `/api/...` on to the API |
| `npm run lint` | Checks the code with [oxlint](https://oxc.rs/docs/guide/usage/linter). It prints nothing when all is well |
| `npm run build` | Builds the finished site into `dist/` |
| `npm run preview` | Serves `dist/` to try the build |

## Built with

- **React 19** for the pages
- **Vite 8** to run and build them
- **Tailwind CSS 4** for styling. The colours, fonts and corner sizes are in `@theme` in [src/index.css](src/index.css)
- **React Router 7** for the pages' addresses
- **d3-force** to lay out the reading companion's map of people and places

The fonts (DM Sans and Lora) load from Google Fonts in [index.html](index.html). The design comes from a Figma file. Its colours, sizes and decisions are in [frontend/PLAN.md](../PLAN.md).

## Pages

| Address | Page | What it's for |
|---|---|---|
| `/` | [LandingPage](src/pages/LandingPage.jsx) | The home page: popular books, genres, and "Continue reading" when you're logged in |
| `/library` | [LibraryPage](src/pages/LibraryPage.jsx) | Search, filter by genre and year, and sort. The filters live in the address, so a filtered page can be shared |
| `/books/:bookId` | [BookPage](src/pages/BookPage.jsx) | One book: its details, Save, and its chapters if it has text |
| `/books/:bookId/read/:chapter` | [ReaderPage](src/pages/ReaderPage.jsx) | The reading room: one chapter, bookmarks, text size and theme (Paper, Sepia, Night), and the reading companion. `/books/:bookId/read` opens where you stopped |
| `/books/:bookId/shelves` | [AddToShelfPage](src/pages/AddToShelfPage.jsx) | Put a book on your own named shelves |
| `/bookshelf` | [BookshelfPage](src/pages/BookshelfPage.jsx) | Your saved books, and your shelves (`?shelf=3`) |
| `/publisher` | [PublisherPage](src/pages/PublisherPage.jsx) | Apply to become a publisher. Publishers manage their books' covers and uploads here |
| `/admin` | [AdminPage](src/pages/AdminPage.jsx) | Admins approve publishers and review uploaded books |
| `/uploads/new` | [UploadPage](src/pages/UploadPage.jsx) | Upload a book as an EPUB file |
| `/uploads/:uploadId` | [ReviewUploadPage](src/pages/ReviewUploadPage.jsx) | Check an upload's details and chapters, then send it for review or publish it |
| `/login`, `/join` | [AuthPage](src/pages/AuthPage.jsx) | Log in, or make an account |
| anything else | [ComingSoon](src/pages/ComingSoon.jsx) | "This chapter is still being written" |

The routes are in [src/App.jsx](src/App.jsx). The reading room sits outside the shared layout, so it has its own bars instead of the navbar and footer.

## How it talks to the API

The browser only talks to the website on port 5173. Any request under `/api/...` is passed on by Vite to the API on port 8000 (`server.proxy` in [vite.config.js](vite.config.js)). To the browser everything comes from one address, so there's no CORS to set up, and the login cookie goes with every request.

- [src/lib/api.js](src/lib/api.js) sends every request. When the API says no, it throws an `ApiError` with the HTTP `status` (like 404) and a `message` that's ready to show on the page.
- [src/hooks/useApi.js](src/hooks/useApi.js) loads data for a page, and asks again when the address changes.
- [AuthProvider](src/auth/AuthProvider.jsx) asks `GET /api/auth/me` once, when the site opens, to learn who's logged in. The login cookie is `httpOnly`, so the page itself can't read it.
- [ShelfProvider](src/shelf/ShelfProvider.jsx) keeps your saved books and shelves, so every Save button knows its state.

DEVELOPING.md lists [which page asks for what](../../DEVELOPING.md#how-the-two-talk).

Online there's no Vite: `npm run build` makes `dist/`, and the API serves it at the same address as `/api` ([backend/src/backend/website.py](../../backend/src/backend/website.py)). The pages call the same `/api/...` paths, so nothing in `src/` changes. See [DEPLOY.md](../../DEPLOY.md).

### Kept in the browser

| Where | What |
|---|---|
| `localStorage["shelf.reader"]` | The reading room's text size and theme |
| `localStorage["shelf.place.<bookId>"]` | Where you stopped in a book, when you're logged out. Logged in, your place is saved to your account |
| The address bar | The library's search, filters and sort |

## The reading companion

In the reading room, the **Companion** button (**Ask** on phones) opens a side panel with three tabs:

- **Where was I?**: a short recap of the story up to the paragraph on your screen.
- **Ask**: ask a question about the book. The answer only uses what you've read so far, and its `[1]`-style citations jump to the paragraph they came from.
- **People & places**: a map of everyone and everything you've met so far, with a searchable list beside it. Tap one to see what you've learned about them.

The answers stream in word by word. [useStream](src/hooks/useStream.js) reads the API's server-sent events. Asking something new, or leaving the page, cancels the answer still coming in. When you come back to a prepared book after 3 or more days, the reading room offers a recap.

The button always shows. If the companion can't help, the panel says why in the API's own words: you're logged out, the book isn't prepared yet, the server has no API key, or the AI model's own error.

A book has to be prepared on the server before the companion works with it. See [The reading companion](../../backend/README.md#the-reading-companion) in the backend README.

## Project layout

```
index.html           the one HTML page: the fonts, and where React starts
vite.config.js       Vite's settings, and the /api proxy
public/              files served as they are (the favicon)
src/
  main.jsx           starts React, with the router, AuthProvider and ShelfProvider around the app
  App.jsx            the routes: which address shows which page
  index.css          Tailwind, the theme colours and fonts, and the reading room's themes
  pages/             one file per page
  components/
    layout/          the navbar, footer, and the layout around most pages
    ui/              small shared pieces: Button, Container, Pill, SearchBar, Notice
    books/           book cards, drawn covers, the Save button
    landing/         the home page's sections
    library/         the library's filters, results and empty state
    bookshelf/       the bookshelf's sidebar and search
    reading/         "Continue reading", and a book page's chapter list
    reader/          the reading room's contents, bookmarks and settings drawers
    companion/       the reading companion's panel, answer, map and cards
    publisher/       applying to be a publisher, and editing covers
    admin/           publisher applications, for admins
    uploads/         EPUB uploads: lists, status badges and chapter checks
  auth/              who's logged in (AuthProvider, and the context it fills)
  shelf/             your saved books and shelves (ShelfProvider, and its context)
  hooks/             reusable logic: loading data, the library's filters, your reading place, reader settings, streaming answers
  lib/               small helpers with no React in them: API calls, dates, chapter names, citations
  data/books.js      the home page's fixed content: featured covers, popular books, genre tiles, year presets
  assets/icons/      SVG icons
```
