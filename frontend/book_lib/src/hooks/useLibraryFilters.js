import { useSearchParams } from 'react-router'
import { DEFAULT_SORT, SORT_OPTIONS, parseYear } from '../lib/catalog'

/**
 * The library's filters, stored in the URL, for example:
 *   /library?q=austen&genres=romance,mystery&year=before-1900&sort=year-desc
 *
 * Keeping them in the URL means links from the landing page work, a filtered page can be
 * bookmarked or shared, and the browser's Back button undoes the last filter change.
 */
const useLibraryFilters = () => {
  const [searchParams, setSearchParams] = useSearchParams()

  const sortParam = searchParams.get('sort')

  // 1. READ: turn the URL's text values into a tidy object.
  const filters = {
    q: searchParams.get('q') ?? '',
    genres: searchParams.get('genres')?.split(',').filter(Boolean) ?? [],
    year: searchParams.get('year') ?? 'any',
    from: parseYear(searchParams.get('from')),
    to: parseYear(searchParams.get('to')),
    sort: SORT_OPTIONS.some((o) => o.value === sortParam) ? sortParam : DEFAULT_SORT,
  }

  // 2. WRITE: change some params and keep all the others.
  //    Empty values (null or '') are removed, so the URL only shows what's actually in use.
  const update = (changes) => {
    setSearchParams((current) => {
      const next = new URLSearchParams(current)
      for (const [key, value] of Object.entries(changes)) {
        if (value === null || value === '') {
          next.delete(key)
        } else {
          next.set(key, String(value))
        }
      }
      return next
    })
  }

  const toggleGenre = (slug) => {
    const genres = filters.genres.includes(slug)
      ? filters.genres.filter((g) => g !== slug) // already selected → remove it
      : [...filters.genres, slug] // not selected → add it
    update({ genres: genres.join(',') })
  }

  const setYearRange = (from, to) => {
    // If someone types them the wrong way round (From 1950, To 1900), swap them.
    const swap = from !== null && to !== null && from > to
    update({ from: swap ? to : from, to: swap ? from : to, year: null })
  }

  return {
    filters,
    setQuery: (q) => update({ q }),
    toggleGenre,
    clearGenres: () => update({ genres: null }),
    setYearPreset: (key) => update({ year: key === 'any' ? null : key, from: null, to: null }),
    setYearRange,
    setSort: (sort) => update({ sort: sort === DEFAULT_SORT ? null : sort }),
    resetAll: () => setSearchParams({}),
  }
}

export default useLibraryFilters
