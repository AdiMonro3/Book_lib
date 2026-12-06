/**
 * Small helpers for the shelves you name yourself, used by the bookshelf sidebar and the "Add to a shelf" page.
 */

/** The shelves whose names contain `query`, ignoring capitals, so "psy" finds "Psychological". All of them if it's empty. */
export const matchingShelves = (shelves, query) => {
  const wanted = query.trim().toLocaleLowerCase()
  return wanted ? shelves.filter((shelf) => shelf.name.toLocaleLowerCase().includes(wanted)) : shelves
}

/** 1 → "1 book", 3 → "3 books". */
export const bookCount = (n) => `${n} ${n === 1 ? 'book' : 'books'}`
