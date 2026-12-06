import { useState } from 'react'
import { Link, useLocation } from 'react-router'
import { useAuth } from '../../auth/AuthContext'
import { useShelf } from '../../shelf/ShelfContext'
import Button from '../ui/Button'

// "Fiction and Favourites", "A, B, and C": a list of names as a sentence.
const listFormat = new Intl.ListFormat('en', { type: 'conjunction' })

// The book page's "Save to my bookshelf" and "Add to a shelf", in all their states.
const SaveButton = ({ book }) => {
  const { user } = useAuth()
  const { books, shelves, isSaved, save, remove } = useShelf()
  const location = useLocation()
  const [isSending, setIsSending] = useState(false)
  const [error, setError] = useState('')

  // Still asking who's logged in: show nothing rather than the wrong thing, like the navbar.
  if (user === undefined) return null

  // Logged out: offer to log in. `state` remembers this page, so logging in brings you straight back.
  if (user === null) {
    return (
      <p className="text-sm text-muted">
        <Link to="/login" state={{ from: location.pathname }} className="font-medium text-forest hover:underline">
          Log in
        </Link>{' '}
        to save this book to your bookshelf.
      </p>
    )
  }

  const saved = isSaved(book.id)
  // The names of your shelves this book is on, for the line under the buttons.
  const onShelves = (shelves ?? []).filter((shelf) => shelf.bookIds.includes(book.id)).map((shelf) => shelf.name)

  // Like "Add to playlist": a page listing all your shelves, each with an Add button.
  const addToShelfLink = (
    <Button to={`/books/${book.id}/shelves`} variant="accent">
      Add to a shelf
    </Button>
  )

  const handleClick = async () => {
    setIsSending(true)
    setError('')
    try {
      if (saved) await remove(book.id)
      else await save(book)
    } catch (error) {
      setError(error.message)
    } finally {
      setIsSending(false)
    }
  }

  return (
    <>
      {saved ? (
        <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
          {/* role="status": screen readers announce it when it appears after saving. */}
          <p role="status" className="inline-flex h-12 items-center rounded-control bg-sage px-6 text-sm font-medium text-forest">
            ✓ On your bookshelf
          </p>
          <button
            type="button"
            className="cursor-pointer text-sm text-muted hover:text-forest disabled:cursor-wait"
            disabled={isSending}
            onClick={handleClick}
          >
            {isSending ? 'Removing…' : 'Remove'}
          </button>
          <Link to="/bookshelf" className="text-sm font-medium hover:underline">
            See my bookshelf ↗
          </Link>
        </div>
      ) : (
        <div className="flex flex-wrap gap-3">
          {/* Disabled while the shelf is still loading, because we don't know yet whether it's saved. */}
          <Button
            disabled={isSending || books === undefined}
            className="disabled:cursor-wait disabled:opacity-70"
            onClick={handleClick}
          >
            {isSending ? 'Saving…' : 'Save to my bookshelf'}
          </Button>
          {addToShelfLink}
        </div>
      )}

      {/* Saved: which of your shelves it's on, and the way to add it to another. */}
      {saved && (
        <div className="mt-6">
          <p className="text-xs text-muted">
            {onShelves.length > 0 ? `On your shelves: ${listFormat.format(onShelves)}.` : 'Not on any of your shelves yet.'}
          </p>
          <div className="mt-3">{addToShelfLink}</div>
        </div>
      )}

      {error && (
        <p role="alert" className="mt-4 max-w-sm rounded-control bg-mist px-4 py-3 text-xs leading-relaxed text-rust">
          {error}
        </p>
      )}
    </>
  )
}

export default SaveButton
