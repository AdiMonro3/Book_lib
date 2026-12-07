/**
 * Small helpers for the reading room: chapter names, addresses, and places kept in this browser.
 */

/** "Down the Rabbit-Hole", or "Chapter I" when a chapter has no title. */
export const chapterName = (chapter) => chapter.title ?? chapter.label ?? `Chapter ${chapter.position}`

// How fast most people read, in words a minute.
const WORDS_A_MINUTE = 230

/** "12 min read", for one chapter. */
export const minutesToRead = (words) => `${Math.max(1, Math.round(words / WORDS_A_MINUTE))} min read`

/** "about 35 minutes", "about 1 hour", "about 15 hours": how long a whole book takes. */
export const timeToRead = (words) => {
  const minutes = Math.max(1, Math.round(words / WORDS_A_MINUTE))
  if (minutes < 60) return `about ${minutes} ${minutes === 1 ? 'minute' : 'minutes'}`
  const hours = Math.round(minutes / 60)
  return `about ${hours} ${hours === 1 ? 'hour' : 'hours'}`
}

/** The reader's address for a chapter, and a paragraph in it to open at (0, the first, needs none). */
export const readerPath = (bookId, chapter, paragraph = 0) =>
  `/books/${encodeURIComponent(bookId)}/read/${chapter}${paragraph > 0 ? `?p=${paragraph}` : ''}`

/**
 * A chapter's paragraphs, the way the API counts them (backend reading.py): each block at the top,
 * except that a quote's own paragraphs count one by one.
 */
export const paragraphsOf = (container) =>
  [...container.children].flatMap((element) => (element.tagName === 'BLOCKQUOTE' ? [...element.children] : [element]))

// ---- Your place, kept in this browser (for when you're logged out) ----

const placeKey = (bookId) => `shelf.place.${bookId}`

/** Where you stopped in this book on this browser: { chapter, paragraph }, or null. */
export const localPlace = (bookId) => {
  try {
    const place = JSON.parse(localStorage.getItem(placeKey(bookId)))
    const isValid = Number.isInteger(place?.chapter) && place.chapter >= 1 && Number.isInteger(place.paragraph) && place.paragraph >= 0
    return isValid ? place : null
  } catch {
    // Private browsing, or something else wrote there: as if there were no place.
    return null
  }
}

export const keepLocalPlace = (bookId, place) => {
  try {
    localStorage.setItem(placeKey(bookId), JSON.stringify(place))
  } catch {
    // Storage is full or turned off: the place just isn't remembered on this browser.
  }
}
