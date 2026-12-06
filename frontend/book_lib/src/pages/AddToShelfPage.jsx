import { useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'
import { useAuth } from '../auth/AuthContext'
import BookCover from '../components/books/BookCover'
import BookNotFound from '../components/books/BookNotFound'
import ShelfNameForm from '../components/books/ShelfNameForm'
import ShelfSearch from '../components/bookshelf/ShelfSearch'
import LibraryStatus from '../components/library/LibraryStatus'
import Button from '../components/ui/Button'
import Container from '../components/ui/Container'
import useApi from '../hooks/useApi'
import { bookCount, matchingShelves } from '../lib/shelves'
import { useShelf } from '../shelf/ShelfContext'

// Logged out: there are no shelves to show. `from` brings them back to this page after logging in.
const LogInFirst = () => {
  const location = useLocation()
  return (
    <Container className="flex flex-col items-center py-32 text-center">
      <p className="text-[11px] font-bold text-muted">ADD TO A SHELF</p>
      <h1 className="mt-4 font-serif text-[42px] leading-tight">Log in to use your shelves.</h1>
      <p className="mt-3 max-w-md text-muted">Your shelves belong to your account, so log in first.</p>
      <Button to="/login" state={{ from: location.pathname }} className="mt-8">
        Log in
      </Button>
    </Container>
  )
}

// /books/:bookId/shelves: like "Add to playlist" in a music app. It lists all your shelves, with a search box
// to find one quickly, and an Add button beside each that puts this book on that shelf only.
const AddToShelfPage = () => {
  const { bookId } = useParams()
  const { user } = useAuth()
  const { shelves, error: shelfError, isSaved, addToShelf, removeFromShelf, createShelf } = useShelf()
  const { data: book, error, isLoading } = useApi(`/api/books/${encodeURIComponent(bookId)}`)
  const [search, setSearch] = useState('')
  // The shelf whose request is on its way, so its button can't be pressed twice.
  const [busyId, setBusyId] = useState(null)
  const [isCreating, setIsCreating] = useState(false)
  // What just happened ("Added to Fiction."), read out by screen readers; the row itself shows ✓ Added.
  const [message, setMessage] = useState('')
  const [failure, setFailure] = useState('')

  if (error?.status === 404) return <BookNotFound />
  if (user === null) return <LogInFirst />

  // Still loading the book or your shelves, or the API can't be reached.
  if (!book || isLoading || !shelves) {
    return (
      <Container className="pb-10">
        <LibraryStatus error={error ?? shelfError} loadingText="Opening your shelves…" />
      </Container>
    )
  }

  const query = search.trim()
  const matches = matchingShelves(shelves, query)

  // Runs one change, keeping only one request per shelf on its way, and showing what went wrong if it fails.
  const change = async (shelfId, work, done) => {
    setBusyId(shelfId)
    setFailure('')
    try {
      await work()
      setMessage(done)
    } catch (error) {
      setFailure(error.message)
    } finally {
      setBusyId(null)
    }
  }

  const add = (shelf) => change(shelf.id, () => addToShelf(shelf.id, book), `Added to ${shelf.name}.`)
  const remove = (shelf) => change(shelf.id, () => removeFromShelf(shelf.id, book.id), `Taken off ${shelf.name}.`)

  // A shelf made here starts with this book on it.
  const create = async (name) => {
    const shelf = await createShelf(name)
    await addToShelf(shelf.id, book)
    setIsCreating(false)
    setSearch('')
    setMessage(`Made ${shelf.name} and added the book.`)
  }

  const createFromSearch = async () => {
    setFailure('')
    try {
      await create(query)
    } catch (error) {
      setFailure(error.message)
    }
  }

  return (
    <Container className="pt-8 pb-16">
      <Link to={`/books/${book.id}`} className="text-sm text-muted hover:text-forest">
        ← Back to {book.title}
      </Link>

      {/* Which book this is about: a small cover, the title and the author. */}
      <div className="mt-8 flex items-center gap-5">
        <div aria-hidden="true" className="w-[72px] shrink-0">
          <BookCover book={book} className="max-w-none" />
        </div>
        <div className="min-w-0">
          <p className="text-[11px] font-bold text-muted">ADD TO A SHELF</p>
          <h1 className="mt-2 font-serif text-[32px] leading-tight text-balance sm:text-[40px]">{book.title}</h1>
          <p className="mt-1 text-sm text-muted">by {book.author}</p>
        </div>
      </div>

      <div className="mt-10 max-w-2xl">
        {/* A shelf is a section of your bookshelf, so adding a book to one saves it there too. */}
        {!isSaved(book.id) && (
          <p className="mb-4 text-xs text-muted">
            This book isn’t on your bookshelf yet. Adding it to a shelf saves it there too.
          </p>
        )}

        {shelves.length > 0 ? (
          <ShelfSearch value={search} onChange={setSearch} />
        ) : (
          <p className="text-sm text-muted">You haven’t made any shelves yet. Make your first one below.</p>
        )}

        {matches.length > 0 && (
          <ul className="mt-4 divide-y divide-rule border-y border-rule">
            {matches.map((shelf) => {
              const isOn = shelf.bookIds.includes(book.id)
              const isBusy = busyId === shelf.id
              return (
                <li key={shelf.id} className="flex items-center gap-4 py-4">
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-[15px] font-medium">{shelf.name}</p>
                    <p className="mt-0.5 text-xs text-muted">{bookCount(shelf.bookIds.length)}</p>
                  </div>

                  {/* On the right: Add, or (once it's there) ✓ Added with a way to undo it. */}
                  {isOn ? (
                    <div className="flex shrink-0 items-center gap-4">
                      <span className="text-xs font-medium text-forest">✓ Added</span>
                      <button
                        type="button"
                        aria-label={`Take ${book.title} off ${shelf.name}`}
                        className="cursor-pointer text-xs text-muted hover:text-rust disabled:cursor-wait"
                        disabled={isBusy}
                        onClick={() => remove(shelf)}
                      >
                        {isBusy ? 'Removing…' : 'Remove'}
                      </button>
                    </div>
                  ) : (
                    <Button
                      size="small"
                      // "Add" alone is unclear to a screen reader in a list, so say where to.
                      aria-label={`Add ${book.title} to ${shelf.name}`}
                      className="shrink-0 disabled:cursor-wait disabled:opacity-70"
                      disabled={isBusy}
                      onClick={() => add(shelf)}
                    >
                      {isBusy ? 'Adding…' : 'Add'}
                    </Button>
                  )}
                </li>
              )
            })}
          </ul>
        )}

        {query && matches.length === 0 && (
          <div className="mt-4 text-sm text-muted">
            <p>No shelf matches “{query}”.</p>
            <button
              type="button"
              className="mt-2 cursor-pointer text-left font-medium text-forest hover:underline"
              onClick={createFromSearch}
            >
              + Make a shelf called “{query}” and add the book
            </button>
          </div>
        )}

        {isCreating ? (
          <ShelfNameForm submitLabel="Create and add" onSubmit={create} onCancel={() => setIsCreating(false)} />
        ) : (
          <button
            type="button"
            className="mt-4 block cursor-pointer text-sm font-medium text-forest hover:underline"
            onClick={() => setIsCreating(true)}
          >
            + New shelf
          </button>
        )}

        {failure && (
          <p role="alert" className="mt-4 rounded-control bg-mist px-4 py-3 text-xs leading-relaxed text-rust">
            {failure}
          </p>
        )}
        <p aria-live="polite" className="sr-only">
          {message}
        </p>

        <div className="mt-10">
          <Button to={`/books/${book.id}`}>Done</Button>
        </div>
      </div>
    </Container>
  )
}

export default AddToShelfPage
