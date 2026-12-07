import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { useAuth } from '../../auth/AuthContext'
import { sendForm, sendJson } from '../../lib/api'
import { useShelf } from '../../shelf/ShelfContext'
import BookCover from '../books/BookCover'
import Button from '../ui/Button'

// The same rules as the API (covers.py). Checking them here too means a wrong file gets an answer
// straight away, before it's sent anywhere.
const TYPES = ['image/jpeg', 'image/png', 'image/webp']
const MAX_BYTES = 5 * 1024 * 1024
const NOT_AN_IMAGE = 'That file isn’t a JPEG, PNG or WebP image we can open.'

const coverPath = (bookId) => `/api/publisher/books/${encodeURIComponent(bookId)}/cover`

// One of a publisher's books: its cover, and the buttons to change it.
// onChange(book) runs after each change, with the book as the API now has it.
const CoverEditor = ({ book, onChange }) => {
  const { setUser } = useAuth()
  const { refreshBook } = useShelf()
  // The hidden file box. The "Upload a cover" button opens it.
  const inputRef = useRef(null)
  // The image that was chosen but isn't saved yet: { file, url }. The url shows it on the page before it's sent.
  const [chosen, setChosen] = useState(null)
  const [isSending, setIsSending] = useState(false)
  const [error, setError] = useState('')
  // What just happened ("Cover saved."), shown under the buttons and read out by screen readers.
  const [message, setMessage] = useState('')

  // A preview url keeps the image in memory until it's let go. Let go of each one when it's replaced,
  // and when the page closes.
  useEffect(() => {
    if (!chosen) return
    return () => URL.revokeObjectURL(chosen.url)
  }, [chosen])

  const choose = (event) => {
    const file = event.target.files[0]
    // Empty the box, so choosing the same file again (after Cancel) still counts as a choice.
    event.target.value = ''
    if (!file) return

    setMessage('')
    // The browser guesses the type from the file's name (.jpg, .png…). The API checks what's really inside.
    if (!TYPES.includes(file.type)) {
      setError('Choose a JPEG, PNG or WebP image.')
      return
    }
    if (file.size > MAX_BYTES) {
      setError('That image is bigger than 5 MB.')
      return
    }
    setError('')
    setChosen({ file, url: URL.createObjectURL(file) })
  }

  // Saving and removing both go through here: one request at a time, and the API's message if it fails.
  const change = async (request, done) => {
    setIsSending(true)
    setError('')
    try {
      const updated = await request()
      onChange(updated)
      // If the book is on your bookshelf, show the new cover there too.
      refreshBook(updated)
      setChosen(null)
      setMessage(done)
    } catch (error) {
      // The login has expired: the whole site forgets the user, and this page asks them to log in.
      if (error.status === 401) setUser(null)
      setError(error.message)
    } finally {
      setIsSending(false)
    }
  }

  const save = () => {
    const form = new FormData()
    // "file" is the name the API expects: the `file` parameter of upload_cover.
    form.append('file', chosen.file)
    change(() => sendForm('PUT', coverPath(book.id), form), 'Cover saved. It’s on the site now.')
  }

  const remove = () => {
    if (!window.confirm(`Remove the cover of ${book.title}? Shelf will draw one again.`)) return
    change(() => sendJson('DELETE', coverPath(book.id)), 'Cover removed. Shelf draws one again.')
  }

  const disabledLook = 'disabled:cursor-wait disabled:opacity-70'

  return (
    <li className="flex flex-col gap-6 py-8 sm:flex-row sm:gap-8">
      {/* The cover on the site, or the chosen image as it will look: cropped from the middle, like the API does. */}
      <div className="w-[140px] shrink-0">
        {chosen ? (
          <img
            src={chosen.url}
            alt={`New cover for ${book.title}, not saved yet`}
            className="aspect-[195/245] w-full rounded-cover bg-white object-cover"
            // The browser can't open it either (a broken file, or not an image at all), so don't offer to save it.
            onError={() => {
              setChosen(null)
              setError(NOT_AN_IMAGE)
            }}
          />
        ) : (
          // key: a new cover is a new image, so BookCover starts again for it.
          <BookCover key={book.coverUrl ?? 'drawn'} book={book} className="max-w-none" />
        )}
        <p className="mt-2 text-center text-[11px] text-muted">
          {chosen ? 'Preview' : book.coverUrl ? 'Uploaded cover' : 'Drawn cover'}
        </p>
      </div>

      <div className="min-w-0 flex-1">
        <h2 className="font-serif text-[26px] leading-tight">{book.title}</h2>
        <p className="mt-1 text-sm text-muted">
          by {book.author} · {book.year} ·{' '}
          {book.chapterCount > 0 ? `${book.chapterCount} ${book.chapterCount === 1 ? 'chapter' : 'chapters'} to read` : 'no text yet'}
        </p>

        <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-3">
          {chosen ? (
            <>
              <Button size="small" aria-label={`Save cover for ${book.title}`} className={disabledLook} disabled={isSending} onClick={save}>
                {isSending ? 'Saving…' : 'Save cover'}
              </Button>
              <button
                type="button"
                aria-label={`Cancel the new cover for ${book.title}`}
                className="cursor-pointer text-xs text-muted hover:text-forest disabled:cursor-wait"
                disabled={isSending}
                onClick={() => setChosen(null)}
              >
                Cancel
              </button>
            </>
          ) : (
            <>
              {/* "Upload a cover" alone is unclear to a screen reader in a list of books, so the label says which. */}
              <Button
                size="small"
                aria-label={`${book.coverUrl ? 'Change cover' : 'Upload a cover'} for ${book.title}`}
                className={disabledLook}
                disabled={isSending}
                onClick={() => inputRef.current.click()}
              >
                {book.coverUrl ? 'Change cover' : 'Upload a cover'}
              </Button>
              {book.coverUrl && (
                <button
                  type="button"
                  aria-label={`Remove cover from ${book.title}`}
                  className="cursor-pointer text-xs text-muted hover:text-rust disabled:cursor-wait"
                  disabled={isSending}
                  onClick={remove}
                >
                  {isSending ? 'Removing…' : 'Remove cover'}
                </button>
              )}
            </>
          )}
          <Link
            to={`/uploads/new?book=${encodeURIComponent(book.id)}`}
            aria-label={`${book.chapterCount > 0 ? 'Replace the text' : 'Upload the text'} of ${book.title}`}
            className="text-xs text-muted hover:text-forest"
          >
            {book.chapterCount > 0 ? 'Replace its text (EPUB)' : 'Upload its text (EPUB)'}
          </Link>
          <Link to={`/books/${book.id}`} className="text-xs text-muted hover:text-forest">
            View book page ↗
          </Link>
        </div>

        {/* Hidden: the button above opens it. accept= makes the file picker offer only these types. */}
        <input ref={inputRef} type="file" accept={TYPES.join(',')} hidden onChange={choose} />

        <p className="mt-4 text-xs leading-relaxed text-muted">
          {chosen
            ? 'This is how it will look. Save it to put it on the site.'
            : 'JPEG, PNG or WebP, up to 5 MB. It’s cropped from the middle to the cover’s shape.'}
        </p>

        {error && (
          <p role="alert" className="mt-3 rounded-control bg-mist px-4 py-3 text-xs leading-relaxed text-rust">
            {error}
          </p>
        )}
        <p aria-live="polite" className="mt-3 text-xs font-medium text-forest empty:hidden">
          {message}
        </p>
      </div>
    </li>
  )
}

export default CoverEditor
