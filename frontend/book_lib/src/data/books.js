/**
 * Folio mock catalog. Values come from the Figma frames:
 * 5:2 "Folio — Library" (catalog) and 2:2 "Folio — Book library" (landing).
 *
 * The shape matches what a future `GET /api/books` should return, so a fetch
 * can replace this import later without any component changes.
 *
 * @typedef {Object} BookCoverStyle
 * @property {string}   bg         Cover background color.
 * @property {string}   ink        Text, spine and inset-rule color (apply as `color`, use `currentColor`).
 * @property {string[]} lines      Title as it is broken across lines on the cover.
 * @property {number}  [titleSize] Cover title font size in px at the 195px cover width (defaults to 25).
 *
 * @typedef {Object} Book
 * @property {string} id      URL-safe slug, used for `/read/:id`.
 * @property {string} title
 * @property {string} author
 * @property {string} genre   Genre slug; see GENRES.
 * @property {number} year    First publication year.
 * @property {string|null} [coverUrl] Publisher-uploaded cover image URL, set by the backend.
 *                                    When it is missing, BookCover draws a generated cover from `cover`.
 * @property {BookCoverStyle} cover   Colors and title lines for the generated (fallback) cover.
 */

/** Genres in the order the library sidebar lists them. */
export const GENRES = [
  { slug: 'literary-fiction', label: 'Literary fiction' },
  { slug: 'romance', label: 'Romance' },
  { slug: 'childrens-fiction', label: 'Children’s fiction' },
  { slug: 'mystery', label: 'Mystery' },
  { slug: 'essays', label: 'Essays' },
  { slug: 'horror', label: 'Horror' },
]

/** Publication-year radio presets. `from` and `to` are inclusive; null means open-ended. */
export const YEAR_PRESETS = [
  { key: 'any', label: 'Any year', from: null, to: null },
  { key: 'before-1900', label: 'Before 1900', from: null, to: 1899 },
  { key: '1900-1949', label: '1900–1949', from: 1900, to: 1949 },
  { key: '1950-1999', label: '1950–1999', from: 1950, to: 1999 },
  { key: '2000-present', label: '2000–present', from: 2000, to: null },
]

/** @type {Book[]} Sorted by title A–Z, the library's default order. */
export const BOOKS = [
  {
    id: 'a-portrait-of-the-artist-as-a-young-man',
    title: 'A Portrait of the Artist as a Young Man',
    author: 'James Joyce',
    genre: 'literary-fiction',
    year: 1916,
    cover: { bg: '#745b48', ink: '#f0e4cc', lines: ['A PORTRAIT', 'OF THE', 'ARTIST'] },
  },
  {
    id: 'a-room-of-ones-own',
    title: 'A Room of One’s Own',
    author: 'Virginia Woolf',
    genre: 'essays',
    year: 1929,
    cover: { bg: '#e9d99d', ink: '#3c4c3b', lines: ['A ROOM', 'OF ONE’S', 'OWN'] },
  },
  {
    id: 'alices-adventures-in-wonderland',
    title: 'Alice’s Adventures in Wonderland',
    author: 'Lewis Carroll',
    genre: 'childrens-fiction',
    year: 1865,
    cover: {
      bg: '#d8e5a9',
      ink: '#264d3c',
      lines: ['ALICE’S', 'ADVENTURES', 'IN', 'WONDERLAND'],
      titleSize: 20,
    },
  },
  {
    id: 'anne-of-green-gables',
    title: 'Anne of Green Gables',
    author: 'L. M. Montgomery',
    genre: 'childrens-fiction',
    year: 1908,
    cover: { bg: '#8b9a6c', ink: '#fff2cf', lines: ['ANNE OF', 'GREEN', 'GABLES'] },
  },
  {
    id: 'frankenstein',
    title: 'Frankenstein',
    author: 'Mary Shelley',
    genre: 'horror',
    year: 1818,
    cover: { bg: '#4b5550', ink: '#e5e3c7', lines: ['FRANKENSTEIN'], titleSize: 18 },
  },
  {
    id: 'jane-eyre',
    title: 'Jane Eyre',
    author: 'Charlotte Brontë',
    genre: 'romance',
    year: 1847,
    cover: { bg: '#92717d', ink: '#fff0db', lines: ['JANE', 'EYRE'] },
  },
  {
    id: 'little-women',
    title: 'Little Women',
    author: 'Louisa May Alcott',
    genre: 'literary-fiction',
    year: 1868,
    cover: { bg: '#d5b7ad', ink: '#59382f', lines: ['Little', 'Women'] },
  },
  {
    id: 'moby-dick',
    title: 'Moby-Dick',
    author: 'Herman Melville',
    genre: 'literary-fiction',
    year: 1851,
    cover: { bg: '#486977', ink: '#ede8cf', lines: ['MOBY-', 'DICK'] },
  },
  {
    id: 'pride-and-prejudice',
    title: 'Pride and Prejudice',
    author: 'Jane Austen',
    genre: 'romance',
    year: 1813,
    cover: { bg: '#ad533c', ink: '#fff1d6', lines: ['PRIDE &', 'PREJUDICE'] },
  },
  {
    id: 'the-adventures-of-sherlock-holmes',
    title: 'The Adventures of Sherlock Holmes',
    author: 'Arthur Conan Doyle',
    genre: 'mystery',
    year: 1892,
    cover: { bg: '#4b4a62', ink: '#eae1d9', lines: ['SHERLOCK', 'HOLMES'] },
  },
  {
    id: 'the-great-gatsby',
    title: 'The Great Gatsby',
    author: 'F. Scott Fitzgerald',
    genre: 'literary-fiction',
    year: 1925,
    cover: { bg: '#233d49', ink: '#ebd292', lines: ['THE', 'GREAT', 'GATSBY'] },
  },
  {
    id: 'the-secret-garden',
    title: 'The Secret Garden',
    author: 'F. H. Burnett',
    genre: 'childrens-fiction',
    year: 1911,
    cover: { bg: '#3d6046', ink: '#f0e9bd', lines: ['THE', 'SECRET', 'GARDEN'] },
  },
]

/* ------------------------------------------------------------------ */
/* Landing page content (frame 2:2)                                    */
/* ------------------------------------------------------------------ */

/** "Find your next good read" row, in display order. */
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
