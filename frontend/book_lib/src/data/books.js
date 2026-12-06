/**
 * What the API doesn't know about. The books and genres themselves come from the API
 * (GET /api/books and GET /api/genres; see backend/README.md). This file keeps only
 * the library's year presets and the home page's hand-picked content.
 * Values come from the Figma frames 5:2 "Folio — Library" and 2:2 "Folio — Book library".
 */

/** Publication-year radio presets. `from` and `to` are inclusive; null means open-ended. */
export const YEAR_PRESETS = [
  { key: 'any', label: 'Any year', from: null, to: null },
  { key: 'before-1900', label: 'Before 1900', from: null, to: 1899 },
  { key: '1900-1949', label: '1900–1949', from: 1900, to: 1949 },
  { key: '1950-1999', label: '1950–1999', from: 1950, to: 1999 },
  { key: '2000-present', label: '2000–present', from: 2000, to: null },
]

/* ------------------------------------------------------------------ */
/* Landing page content (frame 2:2)                                    */
/* ------------------------------------------------------------------ */

/** "Find your next good read" row, in display order. PopularBooks fetches the books and picks these. */
export const POPULAR_IDS = [
  'pride-and-prejudice',
  'the-great-gatsby',
  'little-women',
  'the-secret-garden',
  'a-room-of-ones-own',
  'the-adventures-of-sherlock-holmes',
]

/**
 * Hero "Featured book collection": three tilted covers on the 623×520 sage blob.
 * These colors are hand-tuned art direction and differ slightly from the catalog covers.
 * All numbers are Figma px on the 623px-wide blob.
 * `x`/`y` place the cover's top-left corner *before* rotation (CSS rotates around the center),
 * `width`/`height` are the cover size, and `rotate` is in degrees.
 * Array order = paint order (last is on top).
 */
export const FEATURED_COVERS = [
  {
    bookId: 'the-secret-garden',
    bg: '#284e41',
    ink: '#e0e8bc',
    lines: ['THE', 'SECRET', 'GARDEN'],
    titleSize: 28.35,
    author: 'FRANCES HODGSON BURNETT',
    width: 210,
    height: 308,
    rotate: -9,
    x: 59.8,
    y: 106.7,
  },
  {
    bookId: 'pride-and-prejudice',
    bg: '#b35639',
    ink: '#ffeac6',
    lines: ['PRIDE', '&', 'PREJUDICE'],
    titleSize: 25,
    author: 'JANE AUSTEN',
    width: 204,
    height: 307,
    rotate: 9,
    x: 355.7,
    y: 105.1,
  },
  {
    bookId: 'alices-adventures-in-wonderland',
    bg: '#d8e5a9',
    ink: '#264d3c',
    lines: ['ALICE’S', 'ADVENTURES', 'IN', 'WONDERLAND'],
    titleSize: 24,
    author: 'LEWIS CARROLL',
    width: 244,
    height: 368,
    rotate: 3,
    x: 203.2,
    y: 53.1,
  },
]

/** Hero "EXPLORE" chips. `to` is where each chip links. */
export const HERO_CATEGORIES = [
  { label: 'Fiction', to: '/library?q=fiction' },
  { label: 'Classics', to: '/library' },
  { label: 'Mystery', to: '/library?q=mystery' },
  { label: 'Poetry', to: '/library?q=poetry' },
]

/** "Where will your curiosity take you?" cards. */
export const MOOD_GENRES = [
  { label: 'Fiction', tagline: 'Lives beyond your own.', bg: '#ebebdd', to: '/library?q=fiction' },
  { label: 'Mystery', tagline: 'Just one more chapter.', bg: '#e8e3d9', to: '/library?q=mystery' },
  { label: 'Romance', tagline: 'A little room for love.', bg: '#f1e1da', to: '/library?q=romance' },
  { label: 'Philosophy', tagline: 'Think a little deeper.', bg: '#e2e7dd', to: '/library?q=philosophy' },
]
