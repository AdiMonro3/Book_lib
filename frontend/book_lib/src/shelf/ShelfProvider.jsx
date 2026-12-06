import { useEffect, useState } from 'react'
import { useAuth } from '../auth/AuthContext'
import { getJson, sendJson } from '../lib/api'
import { ShelfContext } from './ShelfContext'

const ShelfProvider = ({ children }) => {
  const { user, setUser } = useAuth()
  const userId = user?.id

  // The latest shelf from the API, and whose it is: { userId, books } or { userId, error }.
  const [answer, setAnswer] = useState(null)

  // Whenever someone logs in, ask for their shelf. Nobody logged in (or still checking): nothing to ask.
  useEffect(() => {
    if (userId === undefined) return

    const controller = new AbortController()

    const load = async () => {
      try {
        const books = await getJson('/api/me/shelf', controller.signal)
        setAnswer({ userId, books })
      } catch (error) {
        if (error.name === 'AbortError') return
        setAnswer({ userId, error })
      }
    }

    load()
    return () => controller.abort()
  }, [userId])

  // Only an answer about whoever is logged in right now counts, never the previous reader's.
  const current = user && answer?.userId === userId ? answer : undefined
  // null: nobody is logged in. undefined: still loading. Otherwise the saved books, newest first.
  const books = user === null ? null : current?.books

  const isSaved = (bookId) => books?.some((saved) => saved.id === bookId) ?? false

  // Saving and removing both go through here. A 401 means the login has expired since the site opened,
  // so the whole site forgets the user, and the page shows its logged-out version.
  const change = async (method, bookId) => {
    try {
      await sendJson(method, `/api/me/shelf/${encodeURIComponent(bookId)}`)
    } catch (error) {
      if (error.status === 401) setUser(null)
      throw error
    }
  }

  // After the API says yes, update our copy of the list, instead of asking for the whole shelf again.
  const save = async (book) => {
    await change('PUT', book.id)
    setAnswer((old) => ({ ...old, books: [book, ...old.books.filter((saved) => saved.id !== book.id)] }))
  }

  const remove = async (bookId) => {
    await change('DELETE', bookId)
    setAnswer((old) => ({ ...old, books: old.books.filter((saved) => saved.id !== bookId) }))
  }

  return (
    <ShelfContext value={{ books, error: current?.error, isSaved, save, remove }}>{children}</ShelfContext>
  )
}

export default ShelfProvider
