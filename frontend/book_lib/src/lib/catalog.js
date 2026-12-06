/**
 * Small helpers for the library's filters.
 *
 * The searching, filtering, sorting and counting happen on the server now (GET /api/books).
 * What's left here is what only the page needs: the sort choices, reading years from the URL,
 * and turning a year preset like "Before 1900" into the From/To years the API understands.
 */
import { YEAR_PRESETS } from '../data/books'

/** Sort dropdown choices. `value` is what goes in the URL and to the API. */
export const SORT_OPTIONS = [
  { value: 'title-asc', label: 'Title, A–Z' },
  { value: 'title-desc', label: 'Title, Z–A' },
  { value: 'author-asc', label: 'Author, A–Z' },
  { value: 'year-asc', label: 'Year (oldest)' },
  { value: 'year-desc', label: 'Year (newest)' },
]

export const DEFAULT_SORT = 'title-asc'

/** Text from a URL or an input → a year number. '1900' → 1900, and '' / 'abc' / null → null. */
export const parseYear = (value) => {
  const number = Number.parseInt(value, 10)
  return Number.isNaN(number) ? null : number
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