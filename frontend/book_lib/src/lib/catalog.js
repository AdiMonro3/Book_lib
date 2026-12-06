/**
 * Catalog logic: searching, filtering, sorting and counting books.
 *
 * Every function here is "pure": it only looks at its inputs and returns a new value.
 * It never changes the books it's given, never reads the URL and knows nothing about React,
 * so it's easy to test and reuse (for example, on a backend later).
 */
import { GENRES, YEAR_PRESETS } from '../data/books'

/** Sort dropdown choices. `compare` tells Array.sort which of two books comes first. */
export const SORT_OPTIONS = [
  { value: 'title-asc', label: 'Title, A–Z', compare: (a, b) => a.title.localeCompare(b.title) },
  { value: 'title-desc', label: 'Title, Z–A', compare: (a, b) => b.title.localeCompare(a.title) },
  { value: 'author-asc', label: 'Author, A–Z', compare: (a, b) => a.author.localeCompare(b.author) },
  { value: 'year-asc', label: 'Year (oldest)', compare: (a, b) => a.year - b.year },
  { value: 'year-desc', label: 'Year (newest)', compare: (a, b) => b.year - a.year },
]

export const DEFAULT_SORT = 'title-asc'

/** Text from a URL or an input → a year number. '1900' → 1900, and '' / 'abc' / null → null. */
export const parseYear = (value) => {
  const number = Number.parseInt(value, 10)
  return Number.isNaN(number) ? null : number
}

/** 'childrens-fiction' → 'Children’s fiction' (falls back to the slug if it's unknown). */
export const genreLabel = (slug) => GENRES.find((genre) => genre.slug === slug)?.label ?? slug

/** Does the search text appear in the title, the author or the genre name? Ignores capital letters. */
const matchesQuery = (book, query) => {
  if (!query) return true

  const needle = query.toLowerCase()
  const haystacks = [book.title, book.author, genreLabel(book.genre)]
  return haystacks.some((text) => text.toLowerCase().includes(needle))
}

/**
 * Works out which years are allowed. A custom From/To range wins over a preset.
 * `null` means "no limit on that side".
 */
export const getYearRange = ({ year, from, to }) => {
  if (from !== null || to !== null) return { from, to }

  const preset = YEAR_PRESETS.find((p) => p.key === year)
  return preset ? { from: preset.from, to: preset.to } : { from: null, to: null }
}

/** Keeps only the books that pass every active filter. */
export const filterBooks = (books, filters) => {
  const { from, to } = getYearRange(filters)

  return books.filter((book) => {
    const queryOk = matchesQuery(book, filters.q)
    const genreOk = filters.genres.length === 0 || filters.genres.includes(book.genre)
    const fromOk = from === null || book.year >= from
    const toOk = to === null || book.year <= to
    return queryOk && genreOk && fromOk && toOk
  })
}

/** Returns a sorted copy. `[...books]` copies first, because `.sort()` would rearrange the original list. */
export const sortBooks = (books, sortValue) => {
  const option = SORT_OPTIONS.find((o) => o.value === sortValue) ?? SORT_OPTIONS[0]
  return [...books].sort(option.compare)
}

/** { 'literary-fiction': 4, romance: 2, ... } for the sidebar's counts. */
export const countByGenre = (books) => {
  const counts = {}
  for (const book of books) {
    counts[book.genre] = (counts[book.genre] ?? 0) + 1
  }
  return counts
}
