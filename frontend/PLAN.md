# 📚 Folio — Frontend Build Plan

> The landing page and library page for **Folio**, a site for reading classic books. The pages are built from the Figma design in React and Tailwind.
>
> 📁 Run every npm command from **`frontend/book_lib/`**.

**Contents:**
[Overview](#1-overview) ·
[Progress](#2-progress) ·
[Lessons](#lesson-roadmap) ·
[Design tokens](#3-design-tokens) ·
[File structure](#4-file-structure) ·
[Routes](#5-routes) ·
[Data](#6-data) ·
[Shared components](#7-shared-components) ·
[Layout](#8-layout-navbar--footer) ·
[Landing page](#9-landing-page) ·
[Library page](#10-library-page) ·
[Responsive](#11-responsive-behavior) ·
[Design decisions](#12-design-decisions) ·
[Verification](#13-verification)

---

## 1. Overview

| | |
|---|---|
| **App** | `frontend/book_lib`, using Vite 8 and React 19 |
| **Styling** | Tailwind CSS v4 (`@tailwindcss/vite`) |
| **Routing** | React Router v7, imported from `"react-router"` |
| **Data** | Frontend mock data shaped like a future `GET /api/books` response |
| **Layout** | Desktop-first: matches the 1440px design exactly, with tablet and mobile breakpoints |
| **Figma file** | `GFqFAipZsUn9PfMEC76ilw` |

### Figma frames

| Frame | Node ID | Becomes | In scope? |
|---|---|---|---|
| Folio — Book library | `2:2` | Landing page `/` | ✅ Yes |
| Folio — Library | `5:2` | Library page `/library` | ✅ Yes |
| Folio — Reading room | `2:203` | Reader `/books/:bookId/read/:chapter` | ✅ Built (backend/PLAN.md, Phase 7) |

---

## 2. Progress

| # | Phase | Status | Notes |
|---|---|---|---|
| 1 | Project setup | ✅ Done | Packages installed, Tailwind plugin added, fonts loaded, router wrapped |
| 2 | Theme tokens (`index.css`) | ✅ Done | Colors, fonts and radii in `@theme` |
| 3 | Icon assets | ✅ Done | `search.svg` (22×22) and `book.svg` (20×20) in `src/assets/icons/` |
| 4 | Mock data (`books.js`) | ✅ Done | 12 books plus genres, year presets and landing content |
| 5 | Shared components | ✅ Done | ✅ Container, Button, BookCover, BookCard, Pill, SearchBar |
| 6 | Layout (Navbar, Footer) | ✅ Done | Layout + Outlet, sticky footer, mobile ☰ menu (`useState`), scroll-to-top on page change (`useEffect`) |
| 7 | Routing (`App.jsx`) | ✅ Done | `/`, `/library`, and `*` → ComingSoon |
| 8 | Landing page | ✅ Done | Hero, FeaturedCovers, BenefitsStrip, PopularBooks, GenreGrid, ClassicsShelf, ReadingInvitation |
| 9 | Library page | ✅ Done | Search, genre + year filters with counts, sort, grid, empty state, all stored in the URL |
| 10 | Responsive pass | ✅ Done | Covers scale with `cqw`; no sideways overflow at 375 / 768 / 1024 / 1440 |
| 11 | Verification | ✅ Done | Lint + build pass; all library interaction tests pass (see §13) |

### Lesson roadmap

You build the app step by step, typing every line yourself. There are about **20 lessons**. A big lesson may get split, and two small ones may get merged.

**Status:** ✅ done · 🟡 in progress · ⬜ to do

#### Part 1: Foundations

| # | Lesson | You learn | Files | Status |
|---|---|---|---|---|
| 1 | First component | JSX, `className`, export/import | `App.jsx` | ✅ |
| 2 | `Container` | props, `children`, default values | `ui/Container.jsx` | ✅ |
| 3 | `Button` | variants, `Link`, `...rest` | `ui/Button.jsx` | ✅ |
| 4 | `Navbar` | `NavLink`, `isActive`, `? :` | `layout/Navbar.jsx` | ✅ |
| 5 | `Footer` | arrays, `.map()`, `key` | `layout/Footer.jsx` | ✅ |
| 6 | `Layout` + routes | `Routes`, `Outlet`, pages | `layout/Layout.jsx`, `pages/*`, `App.jsx` | ✅ |
| 7 | `BookCover` | uploaded image vs. generated fallback, `style`, positioning | `books/BookCover.jsx` | ✅ |

#### Part 2: Building the pages

| # | Lesson | You learn | Files | Status |
|---|---|---|---|---|
| 8 | `BookCard` + library grid | `grid`, reusing components | `books/BookCard.jsx`, `pages/LibraryPage.jsx` | ✅ |
| 9 | `Pill` + `SearchBar` | forms, `onSubmit`, going to another page from code | `ui/Pill.jsx`, `ui/SearchBar.jsx` | ✅ |
| 10 | Hero section | putting components together | `landing/Hero.jsx` | ✅ |
| 11 | Featured covers | rotation, layering, shapes that scale | `landing/FeaturedCovers.jsx` | ✅ |
| 12 | Benefits strip + Popular books | finding books by id (`.find()`), scrolling rows | `landing/BenefitsStrip.jsx`, `landing/PopularBooks.jsx` | ✅ |
| 13 | Genres + Classics shelf + Reading invitation | layout practice | `landing/GenreGrid.jsx`, `landing/ClassicsShelf.jsx`, `landing/ReadingInvitation.jsx` | ✅ |

#### Part 3: Making things interactive

| # | Lesson | You learn | Files | Status |
|---|---|---|---|---|
| 14 | Mobile menu, broken-image fallback, scroll-to-top | `useState`, `useEffect` | `layout/Navbar.jsx`, `books/BookCover.jsx`, `layout/Layout.jsx` | ✅ |
| 15 | Search and sort logic | `.filter()`, `.sort()`, pure functions | `lib/catalog.js` | ✅ |
| 16 | Filters in the URL | `useSearchParams`, writing your own hook | `hooks/useLibraryFilters.js` | ✅ |
| 17 | Library search, sort dropdown, empty state | connecting the logic to the page | `library/LibraryIntro.jsx`, `library/ResultsHeader.jsx`, `library/BookGrid.jsx`, `library/EmptyState.jsx` | ✅ |
| 18 | Filter sidebar, part 1: genres | checkboxes, counts | `library/FilterSidebar.jsx` | ✅ |
| 19 | Filter sidebar, part 2: years | radio buttons, number inputs, "Apply" | `library/FilterSidebar.jsx` | ✅ |

#### Part 4: Finishing

| # | Lesson | You learn | Files | Status |
|---|---|---|---|---|
| 20 | Responsive pass + final checks | phone and tablet layouts, the [verification checklist](#13-verification) | all | ✅ |

> **After the 20 lessons:** the backend (publisher cover uploads, a real `GET /api/books`) can be its own series. The frontend only needs `coverUrl` and the book list from it.

---

## 3. Design tokens

These are already defined in `src/index.css`. Use them as Tailwind classes such as `bg-paper`, `text-forest` or `border-rule`.

### 🎨 Colors

| Token | Hex | Class example | Used for |
|---|---|---|---|
| `paper` | `#f9f7f1` | `bg-paper` | Page background, text on dark buttons |
| `forest` | `#183e34` | `text-forest` | Primary text, primary buttons, classics panel |
| `muted` | `#68736a` | `text-muted` | Secondary text |
| `rule` | `#daddd1` | `border-rule` | Dividers, input borders |
| `sage` | `#e8ecdd` | `bg-sage` | Hero background shape, active filter row |
| `mist` | `#eef0e6` | `bg-mist` | Benefits strip, filter tip card |
| `lime` | `#d8eaad` | `bg-lime` | Classics eyebrow, "Start reading" button |
| `fog` | `#d8dfd3` | `text-fog` | Classics body text |
| `cream` | `#f2edd9` | `text-cream` | Classics quote |
| `moss` | `#54745a` | `text-moss` | Large quote mark |

### 🔤 Typography

| Role | Font | Size | Where |
|---|---|---|---|
| Hero H1 | Lora | 64px | "Between the covers…" |
| Page H1 | Lora | 51px | "The library" |
| Large heading | Lora | 42 / 39px | Reading invitation, classics panel |
| Section heading | Lora | 34 / 32px | "Find your next good read", "Where will your curiosity…" |
| Logo | Lora | 38px | "folio" |
| Quote | Lora *Italic* | 27px | Classics panel quote |
| Card heading | Lora | 25 / 23 / 22 / 18px | Genre cards, "All books", "Filters", tip card |
| Lead text | DM Sans | 17 / 15px | Hero subtitle, page intros |
| UI text | DM Sans Medium | 14 / 13px | Nav, buttons, filter labels |
| Meta text | DM Sans | 12 / 11px | Authors, counts, footer links |
| Eyebrow | DM Sans **Bold**, uppercase | 9–11px | "A LITTLE CURIOSITY…", "EXPLORE" |

Use `font-serif` for Lora and `font-sans` for DM Sans. Both are loaded from Google Fonts in `index.html`.

### 📐 Radii and layout

| Token / rule | Value | Used for |
|---|---|---|
| `rounded-cover` | 3px | Book covers |
| `rounded-control` | 6px | Buttons, inputs, genre cards |
| `rounded-chip` | 18px | Hero category chips |
| `rounded-panel` | 8px | Classics panel |
| `rounded-blob` | 110px | Hero background shape |
| Container | `max-w-[1440px] mx-auto px-5 md:px-10 xl:px-20` | Gives a 1280px content width at a 1440px viewport |

---

## 4. File structure

`✅` = built. All paths are under `frontend/book_lib/src/`.

```text
src/
├── main.jsx                        ✅  imports index.css, wraps <App/> in <BrowserRouter>
├── App.jsx                         ✅  routes
├── index.css                       ✅  Tailwind + @theme tokens
├── assets/icons/
│   ├── search.svg                  ✅
│   └── book.svg                    ✅
├── data/
│   └── books.js                    ✅  mock catalog + landing content
├── lib/
│   └── catalog.js                  ✅  filterBooks, sortBooks, countByGenre, parseYear, SORT_OPTIONS
├── hooks/
│   └── useLibraryFilters.js        ✅  filter state stored in URL search params
├── components/
│   ├── layout/   Layout · Navbar · Footer                                  ✅
│   ├── ui/       Container · Button · Pill · SearchBar                     ✅
│   ├── books/    BookCover · BookCard                                      ✅
│   ├── landing/  Hero · FeaturedCovers · BenefitsStrip · PopularBooks
│   │             GenreGrid · ClassicsShelf · ReadingInvitation             ✅
│   └── library/  LibraryIntro · FilterSidebar · GenreFilter · YearFilter
│                 ResultsHeader · BookGrid · EmptyState                     ✅
└── pages/
    ├── LandingPage.jsx             ✅
    ├── LibraryPage.jsx             ✅
    └── ComingSoon.jsx              ✅
```

---

## 5. Routes

Every route renders inside `<Route element={<Layout/>}>`, which provides the Navbar, Footer and scroll-to-top.

| Path | Page | Notes |
|---|---|---|
| `/` | `LandingPage` | Nav item "Discover" |
| `/library` | `LibraryPage` | Reads `?q=`, `?genres=` and the other filter params |
| `/books/:bookId/read/:chapter` | `ReaderPage` | The Reading room (built in Phase 7; `/books/:bookId/read` opens where you stopped) |
| `/bookshelf` | `ComingSoon` | Nav item "My bookshelf" |
| `/login` | `AuthPage mode="login"` | Navbar "Log in". Email + password, Show/Hide, "Forgot password?" (→ ComingSoon) |
| `/join` | `AuthPage mode="join"` | "Join for free" and "Create your free account →". Name + email + password (8+ characters). No backend yet: submitting shows an honest "not switched on yet" note |
| `*` | `ComingSoon` | "This chapter is still being written" + link to the library |

---

## 6. Data

✅ **Done:** `src/data/books.js`

| Export | What it is | Used by |
|---|---|---|
| `BOOKS` | 12 books (`id`, `title`, `author`, `genre`, `year`, `cover`), already sorted A–Z | Library grid, popular row |
| `GENRES` | 6 `{ slug, label }` entries in sidebar order | Filter sidebar, genre labels |
| `YEAR_PRESETS` | 5 `{ key, label, from, to }` year ranges | Year radios |
| `POPULAR_IDS` | 6 book IDs in display order | Landing "Find your next good read" |
| `FEATURED_COVERS` | 3 tilted hero covers with colors, rotation and position | Landing hero |
| `HERO_CATEGORIES` | Fiction / Classics / Mystery / Poetry chips with link targets | Landing hero |
| `MOOD_GENRES` | 4 genre cards with label, tagline, color and link | Landing genre grid |

### Expected counts (match the Figma sidebar)

| Genre | Books | | Year range | Books |
|---|---|---|---|---|
| Literary fiction | 4 | | Any year | 12 |
| Romance | 2 | | Before 1900 | 7 |
| Children's fiction | 3 | | 1900–1949 | 5 |
| Mystery | 1 | | 1950–1999 | 0 |
| Essays | 1 | | 2000–present | 0 |
| Horror | 1 | | | |

---

## 7. Shared components

| Component | Key props | Spec |
|---|---|---|
| **Container** | `children`, `className` | `max-w-[1440px] mx-auto px-5 md:px-10 xl:px-20` |
| **Button** | `variant`, `to?`, `size?` | `primary` = forest background with paper text; `accent` = lime background with forest text. 48 or 46px tall, `rounded-control`. Renders as a `<Link>` when `to` is set |
| **Pill** | `to`, `children` | 34px tall, `border-rule`, `rounded-chip`, 12px text, `hover:bg-sage` |
| **SearchBar** | `buttonLabel`, `defaultValue`, `onSubmit`, `size` | Real `<form>` with a white field, `border-rule`, search icon, placeholder "Search by title, author, or keyword" and a forest button |
| **BookCover** | `cover`, `author`, `year`, `variant` | See below |
| **BookCard** | `book`, `variant` | See below |

### SearchBar sizes

| Where | Size | Button label | On submit |
|---|---|---|---|
| Landing hero | 565 × 62px | "Find a book" | Navigate to `/library?q=…` |
| Library page | full width × 58px | "Search books" | Set the `q` param |

### BookCover

> **Decision (Lesson 7):** publishers upload real cover images, and the backend stores them and returns `coverUrl` on each book. `BookCover` shows `<img src={coverUrl}>` (`object-cover`, `loading="lazy"`, alt "Cover of …") when it is set. Otherwise it draws the **generated cover** specified below. A broken image URL should also fall back; add that with `useState` + `onError` once state has been taught.

- Sizing: `w-full max-w-[195px] aspect-[195/245] @container`. It renders at exactly **195×245px** at desktop size and scales down on mobile.
- Inner measurements use **`cqw` units** (Figma px ÷ 1.95), so the text scales with the cover.
- Colors: set `style={{ backgroundColor: bg, color: ink }}`. Every child then uses `currentColor`.

| Layer | Spec |
|---|---|
| Spine | 2px strip at `left: 6px`, `bg-current opacity-20` |
| Inset rule | 15px inset, `border border-current opacity-55` |
| Label | "F O L I O   E D I T I O N S", DM Sans 8px |
| Title | Lora 25px (or `cover.titleSize`), one element per entry in `cover.lines` |
| Year | Lora *Italic* 20px, near the bottom |
| Author | `author.toUpperCase()`, DM Sans Medium 8px |

> **Decision (Lesson 11):** the hero covers are a separate `FeaturedCover` helper inside `landing/FeaturedCovers.jsx` instead of a BookCover variant. Every size goes through `u(px) = (px / 623 × 100)cqw`, so the whole arrangement scales with the blob. `FEATURED_COVERS` stores `x`/`y` (the top-left before rotation) instead of a bounding box.

**`variant="featured"`** (hero only) differs from the standard cover:
- the label reads "THE FOLIO COLLECTION"
- a "—" ornament is added
- the author sits at the bottom and there is no year
- the border is 0.7px with an 18px inset
- size and colors come from `FEATURED_COVERS`

### BookCard variants

| | `compact` (landing) | `catalog` (library) |
|---|---|---|
| Width | 195px | 220px |
| Line 1 | Title, 15px medium | Title, 15px medium |
| Line 2 | Author, 12px muted | Author, 12px muted |
| Line 3 | Genre (10px), with **"Read ↗"** aligned right | "Genre · Year" (11px) |
| Line 4 | — | **"Read book ↗"** |

Rules for both variants:
- Titles longer than about 28 characters drop to **13px**: Sherlock, Alice and Portrait.
- Reserve a two-line title slot so the author lines align across a row.
- The whole card links to `/read/:id`.

---

## 8. Layout: Navbar & Footer

### Navbar (96px tall, bottom rule)

| Zone | Contents |
|---|---|
| Left | "folio" (Lora 38px) + "YOUR NEXT CHAPTER" eyebrow (9px bold, muted) |
| Center | `NavLink`s to Discover `/`, Library `/library` and My bookshelf `/bookshelf`. Active = **bold forest**, inactive = regular muted |
| Right | Search icon (links to `/library` and focuses the search field), "Log in", and a **Join for free** button (160×48) |
| Below `md` | The center links and "Log in" collapse into a menu button with a stacked panel |

### Footer (250px)

| Column | Heading | Links |
|---|---|---|
| Brand | "folio" logo | "A home for curious minds and well-loved stories." |
| 2 (x 655) | Discover | All books · Genres · The classics |
| 3 (x 900) | Your library | My bookshelf · Saved books · Reading history |
| 4 (x 1145) | About Folio | Our story · Help & support · Get in touch |
| Bottom row | — | "© 2026 Folio…" on the left · "Privacy policy · Terms of use" on the right |

---

## 9. Landing page

Figma frame `2:2`, top to bottom:

| # | Section | Component | Key specs | Links |
|---|---|---|---|---|
| 1 | **Hero** (580px) | `Hero` + `FeaturedCovers` | **Left:** eyebrow, H1 "Between the covers, / a world awaits." (64px), subtitle (17px), SearchBar, "EXPLORE" chips. **Right:** 623×520 sage background shape, 3 tilted covers, and the "Old favorites. New discoveries." label with the book icon | Search → `/library?q=` · chips → `HERO_CATEGORIES[].to` |
| 2 | **Benefits strip** (88px) | `BenefitsStrip` | Full-width `bg-mist`. Three items: number (Lora 24px), title (14px), subtitle (12px) | — |
| 3 | **Find your next good read** | `PopularBooks` | Heading (34px), subtitle, 6 compact BookCards in `grid-cols-6 gap-x-[22px]` (6×195 + 5×22 = 1280) | "View all books ↗" → `/library` |
| 4 | **Where will your curiosity take you?** | `GenreGrid` | Heading (32px), four 305×112 cards using colors from `MOOD_GENRES` | Cards → `MOOD_GENRES[].to` · "Browse all genres ↗" → `/library` |
| 5 | **Classics shelf** | `ClassicsShelf` | Forest panel, 1280×332. **Left:** lime eyebrow, "Curiouser and curiouser." (39px), body text, lime **Start reading →** button. **Right:** moss "“" (130px), italic quote (27px) | → `/read/alices-adventures-in-wonderland` |
| 6 | **Reading invitation** | `ReadingInvitation` | "A little less scrolling. / A little more story." (42px) on the left; body text, **Create your free account →** button and fine print on the right | → `/join` |

### Hero cover stack

| Cover | Colors (bg / ink) | Rotation | Layer |
|---|---|---|---|
| The Secret Garden | `#284e41` / `#e0e8bc` | −9° | Back |
| Pride & Prejudice | `#b35639` / `#ffeac6` | +9° | Middle |
| Alice's Adventures in Wonderland | `#d8e5a9` / `#264d3c` | +3° | **Front** |

> 💡 The shape is `aspect-[623/520]` and an `@container`. Every size inside goes through `u(px)` (Figma px → `cqw`), using `FEATURED_COVERS[].x / y / width / height / rotate`, so the whole stack scales with the shape.

---

## 10. Library page

Figma frame `5:2`:

| # | Section | Component | Key specs |
|---|---|---|---|
| 1 | **Intro** | `LibraryIntro` | Eyebrow "DISCOVER YOUR NEXT CHAPTER", H1 "The library" (51px), subtitle (15px); "{total} books. Endless places to go." aligned right |
| 2 | **Search** | `SearchBar` | Full width; submitting sets `q` |
| 3 | **Sidebar** (244px) | `FilterSidebar` | Filter controls, described below |
| 4 | **Results header** | `ResultsHeader` | "All books" (23px), "Showing {n} of {total} books", sort dropdown (240×42), rule underneath |
| 5 | **Grid** (970px) | `BookGrid` | `grid-cols-4 gap-x-[30px] gap-y-4` (4×220 + 3×30 = 970). End note: "{n} stories waiting to be discovered…" |
| 6 | **Empty state** | `EmptyState` | Shown when n = 0: "No stories match those filters yet." + **Reset all** |

The sidebar sits to the left of the results, with a 66px gap.

### Filter sidebar controls

| Control | UI | Behavior |
|---|---|---|
| **Reset all** | Text button (11px, muted) | Clears every param |
| **Genre** | Checkboxes: 36px rows, 16px box, `bg-sage` on the active row, counts aligned right | Multi-select, **applies immediately**. "All genres" is checked when nothing is selected, and clicking it clears the selection |
| **Publication year** | Radios: 16px ring with an 8px forest dot | Single-select, **applies immediately**. Choosing one clears From/To |
| **Year range** | From / To number inputs (111×44) | Local draft that is only applied by **Apply filters** |
| **Apply filters** | Primary button, 244×46 | Applies From/To and clears the preset radio |
| **Tip card** | `bg-mist`: "A story for every mood." | Static |

### URL params (`useLibraryFilters`)

Filter state lives in the URL, so links from the landing page work and the Back button restores filters.

| Param | Example | Meaning |
|---|---|---|
| `q` | `?q=austen` | Matches title, author **and** genre label, case-insensitive |
| `genres` | `?genres=romance,mystery` | Comma-separated genre slugs |
| `year` | `?year=before-1900` | A `YEAR_PRESETS` key |
| `from` / `to` | `?from=1900&to=1930` | Custom year range, inclusive |
| `sort` | `?sort=year-desc` | See below |

### Sort options

| Value | Label | Rule |
|---|---|---|
| `title-asc` *(default)* | Title, A–Z | Literal `localeCompare`, so "The …" sorts under T |
| `title-desc` | Title, Z–A | |
| `author-asc` | Author, A–Z | |
| `year-asc` | Year (oldest) | |
| `year-desc` | Year (newest) | |

---

## 11. Responsive behavior

`xl` (≥1280px) matches the Figma design exactly. Smaller breakpoints adapt from there.

| Section | `xl` ≥1280 | `lg` ≥1024 | `md` ≥768 | Mobile <640 |
|---|---|---|---|---|
| Navbar | Full | Full | Links in ☰ menu; Log in + Join stay | ☰ menu holds links, Log in and Join |
| Hero | 2 columns | Stacked, H1 64px | Stacked, H1 64px | Stacked, H1 32px (48px from 640) |
| Benefits | 3 columns | 3 columns | 3 columns | 1 column |
| Popular books | 6-column grid | Horizontal scroll | Horizontal scroll | Horizontal scroll |
| Genre cards | 4 columns | 2 columns | 2 columns | 1 column (2 from 640) |
| Classics / Invitation | 2 columns | Stacked | Stacked | Stacked |
| Library sidebar | Left column | Left column | Collapsible "Filters (k active)" panel | Collapsible panel |
| Library grid | 4 columns | 3 columns | 3 columns | 2 columns (covers shrink) |

> The hero, classics shelf and reading invitation only go side by side at `xl`: at 1024px the two columns don't fit the design's text widths.

---

## 12. Design decisions

| Figma issue | Resolution |
|---|---|
| Little Women is labeled "Coming of age" on the landing page but "Literary fiction" in the library | Use the catalog value, **Literary fiction**, on both pages |
| The layer is named "✳" but renders as "—" on the hero covers | Use **"—"** to match the render |
| An "Apply filters" button suggests every filter waits for a click | Only the **custom year range** waits; checkboxes, radios and sort apply immediately |
| The "Poetry" and "Philosophy" links have no matching books | They land on the library's **empty state** |
| The hero covers use different colors from the catalog covers | Treated as intentional art direction and kept separately in `FEATURED_COVERS` |

### Out of scope for now
- The Reading room page (Figma `2:203`); only a placeholder route is added. (Built later: backend/PLAN.md, Phase 7.)
- Auth, the bookshelf, and saved books
- The FastAPI backend. `books.js` can later be swapped for `fetch('/api/books')`

---

## 13. Verification

### Build checks
- [x] `npm run dev` → `/` and `/library` look like the Figma design at a **1440px** viewport
- [x] No horizontal page overflow at **1024 / 768 / 375px**
- [x] The mobile nav menu and the filter panel both open and close
- [x] `npm run lint` passes
- [x] `npm run build` passes

### Library interaction tests

Each test starts from a reset state unless it says otherwise.

| # | Action | Expected result |
|---|---|---|
| 1 | Search "austen" in the landing hero | Goes to `/library?q=austen`, shows **1** book (Pride and Prejudice), and the search box is prefilled |
| 2 | Tick **Romance** | **2** books |
| 3 | Then (keeping Romance) pick **Before 1900** | Still **2**: Jane Eyre, Pride and Prejudice |
| 4 | Pick **1900–1949** | **5** books |
| 5 | Enter From 1900 / To 1930, then **Apply filters** | **5** books |
| 6 | Sort **Year (newest)** | *A Room of One's Own* comes first |
| 7 | Sort **Title A–Z** | *A Portrait…* first, *The Secret Garden* last |
| 8 | Click the landing **Poetry** chip | Empty state |
| 9 | Click **Reset all** | **12** books, with "All genres" and "Any year" selected |
| 10 | Press the browser **Back** button after changing filters | The previous filters come back |
