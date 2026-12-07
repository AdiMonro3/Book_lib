import { useEffect, useState } from 'react'
import { getJson } from '../lib/api'
import { localPlace } from '../lib/reading'

/**
 * Where you stopped in a book: { chapter, paragraph }, or null if you haven't started it.
 * Logged in, it's the place in your account; logged out, the one in this browser.
 */
const useReadingPlaceOf = (bookId, user) => {
  // The account's answer, and which book and user it's for.
  const [answer, setAnswer] = useState(null)

  useEffect(() => {
    if (!user) return
    const controller = new AbortController()
    getJson(`/api/me/reading/${encodeURIComponent(bookId)}`, controller.signal)
      .then((place) => setAnswer({ bookId, userId: user.id, place }))
      .catch(() => {
        // Couldn't ask: as if not started.
      })
    return () => controller.abort()
  }, [bookId, user])

  if (!user) return localPlace(bookId)
  return answer?.bookId === bookId && answer.userId === user.id ? answer.place : null
}

export default useReadingPlaceOf
