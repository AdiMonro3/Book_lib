import { useEffect, useState } from 'react'
import { useAuth } from '../auth/AuthContext'
import { getJson, sendJson } from '../lib/api'
import { ShelfContext } from './ShelfContext'

// Book ids go into URLs, so they're encoded to stay one piece of the path.
const bookPath = (bookId) => encodeURIComponent(bookId)

// Alphabetical, ignoring capitals: the same order the API sends the shelves in.
const byName = (shelves) => [...shelves].sort((a, b) => a.name.localeCompare(b.name))

// Adds a book to the saved list, unless it's there already. (Saving it again doesn't make it newer.)
const withBook = (books, book) => (books.some((saved) => saved.id === book.id) ? books : [book, ...books])

const ShelfProvider = ({ children }) => {
  const { user, setUser } = useAuth()
  const userId = user?.id

  // The latest answer from the API, and whose it is: { userId, books, shelves } or { userId, error }.
  //   books    the saved books, newest first
  //   shelves  the shelves this reader named, like [{ id: 3, name: 'Favourites', bookIds: ['moby-dick'] }]
  const [answer, setAnswer] = useState(null)

  // Whenever someone logs in, ask for their bookshelf. Nobody logged in (or still checking): nothing to ask.
  useEffect(() => {
    if (userId === undefined) return

    const controller = new AbortController()

    const load = async () => {
      try {
        // Both at once: the saved books, and the shelves they're sorted into.
        const [books, shelves] = await Promise.all([
          getJson('/api/me/shelf', controller.signal),
          getJson('/api/me/shelves', controller.signal),
        ])
        setAnswer({ userId, books, shelves })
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
  // null: nobody is logged in. undefined: still loading.
  const books = user === null ? null : current?.books
  const shelves = user === null ? null : current?.shelves

  const isSaved = (bookId) => books?.some((saved) => saved.id === bookId) ?? false

  // Every change goes through here. A 401 means the login has expired since the site opened,
  // so the whole site forgets the user, and the page shows its logged-out version.
  const send = async (method, path, body) => {
    try {
      return await sendJson(method, path, body)
    } catch (error) {
      if (error.status === 401) setUser(null)
      throw error
    }
  }

  // After the API says yes, each change below updates our copy, instead of asking for everything again.
  const update = (change) => setAnswer((old) => ({ ...old, ...change(old) }))
  const updateShelf = (shelfId, change) =>
    update((old) => ({ shelves: old.shelves.map((shelf) => (shelf.id === shelfId ? change(shelf) : shelf)) }))

  const save = async (book) => {
    await send('PUT', `/api/me/shelf/${bookPath(book.id)}`)
    update((old) => ({ books: withBook(old.books, book) }))
  }

  const remove = async (bookId) => {
    await send('DELETE', `/api/me/shelf/${bookPath(bookId)}`)
    // Off the bookshelf, and so off every shelf it was on (the database does the same).
    update((old) => ({
      books: old.books.filter((saved) => saved.id !== bookId),
      shelves: old.shelves.map((shelf) => ({ ...shelf, bookIds: shelf.bookIds.filter((id) => id !== bookId) })),
    }))
  }

  const createShelf = async (name) => {
    const shelf = await send('POST', '/api/me/shelves', { name })
    update((old) => ({ shelves: byName([...old.shelves, shelf]) }))
    return shelf
  }

  const renameShelf = async (shelfId, name) => {
    const renamed = await send('PATCH', `/api/me/shelves/${shelfId}`, { name })
    update((old) => ({ shelves: byName(old.shelves.map((shelf) => (shelf.id === shelfId ? renamed : shelf))) }))
  }

  const deleteShelf = async (shelfId) => {
    await send('DELETE', `/api/me/shelves/${shelfId}`)
    // Its books stay saved; only the shelf goes.
    update((old) => ({ shelves: old.shelves.filter((shelf) => shelf.id !== shelfId) }))
  }

  const addToShelf = async (shelfId, book) => {
    await send('PUT', `/api/me/shelves/${shelfId}/books/${bookPath(book.id)}`)
    // The API saved the book too, if it wasn't already, because a shelf is a section of the bookshelf.
    update((old) => ({ books: withBook(old.books, book) }))
    updateShelf(shelfId, (shelf) =>
      shelf.bookIds.includes(book.id) ? shelf : { ...shelf, bookIds: [...shelf.bookIds, book.id] },
    )
  }

  const removeFromShelf = async (shelfId, bookId) => {
    await send('DELETE', `/api/me/shelves/${shelfId}/books/${bookPath(bookId)}`)
    updateShelf(shelfId, (shelf) => ({ ...shelf, bookIds: shelf.bookIds.filter((id) => id !== bookId) }))
  }

  // A book changed somewhere else (its publisher uploaded a new cover): show the new version here too.
  const refreshBook = (book) => {
    if (!books) return
    update((old) => ({ books: old.books.map((saved) => (saved.id === book.id ? book : saved)) }))
  }

  const value = {
    books,
    shelves,
    error: current?.error,
    isSaved,
    save,
    remove,
    createShelf,
    renameShelf,
    deleteShelf,
    addToShelf,
    removeFromShelf,
    refreshBook,
  }

  return <ShelfContext value={value}>{children}</ShelfContext>
}

export default ShelfProvider
