import { getYearRange } from '../lib/catalog'
import useApi from './useApi'

/**
 * One book, as GET /api/books and GET /api/books/{id} send it.
 *
 * @typedef {Object} BookCoverStyle
 * @property {string}   bg         Cover background color.
 * @property {string}   ink        Text, spine and inset-rule color (apply as `color`, use `currentColor`).
 * @property {string[]} lines      Title as it is broken across lines on the cover.
 * @property {number}   titleSize  Cover title font size in px at the 195px cover width (25 unless a book needs smaller).
 *
 * @typedef {Object} Book
 * @property {string} id      URL-safe slug, used for the book's page, `/books/:id`.
 * @property {string} title
 * @property {string} author
 * @property {string} genre   Genre slug; the labels come from GET /api/genres.
 * @property {number} year    First publication year.
 * @property {string|null} coverUrl  Publisher-uploaded cover image URL.
 *                                   When it is null, BookCover draws a generated cover from `cover`.
 * @property {BookCoverStyle} cover  Colors and title lines for the generated (fallback) cover.
 */

/**
 * The library's filters → the query string that GET /api/books understands, for example
 *   { q: 'austen', genres: ['romance'], year: 'before-1900', sort: 'year-desc' }
 *   → 'q=austen&genres=romance&to=1899&sort=year-desc'
 */
const toQueryString = (filters) => {
  const { from, to } = getYearRange(filters)
  const params = new URLSearchParams()
  if (filters.q) params.set('q', filters.q)
  if (filters.genres.length > 0) params.set('genres', filters.genres.join(','))
  if (from !== null) params.set('from', from)
  if (to !== null) params.set('to', to)
  params.set('sort', filters.sort)
  return params.toString()
}

/**
 * Asks the API for the books that match the filters, and asks again whenever they change.
 * `data` is { books: Book[], total, genreCounts }.
 */
const useBooks = (filters) => useApi(`/api/books?${toQueryString(filters)}`)

export default useBooks
