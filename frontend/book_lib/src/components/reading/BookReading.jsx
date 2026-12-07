import { useState } from 'react'
import { Link } from 'react-router'
import { useAuth } from '../../auth/AuthContext'
import useApi from '../../hooks/useApi'
import useReadingPlaceOf from '../../hooks/useReadingPlaceOf'
import { chapterName, readerPath, timeToRead } from '../../lib/reading'
import Button from '../ui/Button'

// How many chapters the book page lists before "Show all".
const FIRST_FEW = 8

// "Start reading", or "Continue reading" with where you stopped. For a book with text to read.
export const ReadButton = ({ book }) => {
  const { user } = useAuth()
  const place = useReadingPlaceOf(book.id, user)

  if (book.chapterCount === 0) {
    return <p className="text-sm text-muted">Not available to read yet.</p>
  }

  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
      <Button to={`/books/${encodeURIComponent(book.id)}/read`}>{place ? 'Continue reading' : 'Start reading'}</Button>
      {place && (
        <Link to={readerPath(book.id, 1)} className="text-xs text-muted hover:text-forest">
          Start from the beginning
        </Link>
      )}
    </div>
  )
}

// Your bookmarks in this book (logged in only), each a way back to its paragraph.
const Bookmarks = ({ bookId }) => {
  const { data: bookmarks } = useApi(`/api/me/bookmarks?book=${encodeURIComponent(bookId)}`)
  if (!bookmarks?.length) return null

  return (
    <section aria-labelledby="bookmarks-heading" className="mt-12">
      <h2 id="bookmarks-heading" className="font-serif text-[24px] leading-tight">
        Your bookmarks
      </h2>
      <ul className="mt-4 flex flex-col gap-3">
        {bookmarks.map((bookmark) => (
          <li key={bookmark.id}>
            <Link to={readerPath(bookId, bookmark.chapter, bookmark.paragraph)} className="group block text-sm">
              <span className="font-medium group-hover:underline">{bookmark.chapterName}</span>
              <span className="block text-muted">“{bookmark.excerpt}”</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

// The book's chapters, each a link into the reading room, and your bookmarks. For a book with text.
export const BookContents = ({ book }) => {
  const { user } = useAuth()
  const { data: contents } = useApi(`/api/books/${encodeURIComponent(book.id)}/chapters`)
  const [showAll, setShowAll] = useState(false)

  if (!contents) return null
  const chapters = showAll ? contents.chapters : contents.chapters.slice(0, FIRST_FEW)

  return (
    <div className="mt-14 max-w-3xl border-t border-rule pt-10">
      <section aria-labelledby="contents-heading">
        <div className="flex flex-wrap items-baseline gap-x-5">
          <h2 id="contents-heading" className="font-serif text-[28px] leading-tight">
            Contents
          </h2>
          <p className="text-xs text-muted">
            {contents.chapters.length} chapters · {timeToRead(contents.totalWords)} of reading
          </p>
        </div>
        <ol className="mt-5 grid gap-x-10 sm:grid-cols-2">
          {chapters.map((chapter) => (
            <li key={chapter.position}>
              <Link to={readerPath(book.id, chapter.position)} className="flex items-baseline gap-4 py-1.5 text-sm hover:text-forest hover:underline">
                <span className="w-7 shrink-0 text-[11px] text-muted tabular-nums">{String(chapter.position).padStart(2, '0')}</span>
                <span>{chapterName(chapter)}</span>
              </Link>
            </li>
          ))}
        </ol>
        {contents.chapters.length > FIRST_FEW && (
          <button type="button" className="mt-3 cursor-pointer text-xs font-medium hover:underline" onClick={() => setShowAll(!showAll)}>
            {showAll ? 'Show fewer' : `Show all ${contents.chapters.length} chapters`}
          </button>
        )}
      </section>
      {user && <Bookmarks bookId={book.id} />}
    </div>
  )
}
