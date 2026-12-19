import { useEffect, useState } from 'react'
import { getJson } from '../lib/api'
import { daysSince } from '../lib/companion'

/**
 * How many days since you last read this book, when you open it: from your account's saved place,
 * asked once, before the reading room saves your new place. null when logged out, or never read.
 */
const useDaysAway = (bookId, isLoggedIn) => {
  const [answer, setAnswer] = useState(null)

  useEffect(() => {
    if (!isLoggedIn) return
    const controller = new AbortController()
    getJson(`/api/me/reading/${encodeURIComponent(bookId)}`, controller.signal)
      .then((place) => setAnswer({ bookId, days: daysSince(place.updatedAt) }))
      .catch(() => {
        // Never read (404), or the API is down: no nudge.
      })
    return () => controller.abort()
  }, [bookId, isLoggedIn])

  return isLoggedIn && answer?.bookId === bookId ? answer.days : null
}

export default useDaysAway
