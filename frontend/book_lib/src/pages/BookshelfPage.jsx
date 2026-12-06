import { useState } from 'react'
import { useAuth } from '../auth/AuthContext'
import BookCard from '../components/books/BookCard'
import LibraryStatus from '../components/library/LibraryStatus'
import Button from '../components/ui/Button'
import Container from '../components/ui/Container'
import useApi from '../hooks/useApi'
import { useShelf } from '../shelf/ShelfContext'

// Logged out: there's no shelf to show, so invite them in. `from` brings them back here afterwards.
const ShelfInvitation = () => {
  return (
    <Container className="flex flex-col items-center py-32 text-center">
      <p className="text-[11px] font-bold text-muted">MY BOOKSHELF</p>
      <h1 className="mt-4 font-serif text-[42px] leading-tight">A shelf of your own.</h1>
      <p className="mt-3 max-w-md text-muted">
        Log in to see the books you’ve saved, or join for free and start your own shelf.
      </p>
      <div className="mt-8 flex flex-wrap justify-center gap-4">
        <Button to="/login" state={{ from: '/bookshelf' }}>
          Log in
        </Button>
        <Button to="/join" variant="accent" state={{ from: '/bookshelf' }}>
          Join for free
        </Button>
      </div>
    </Container>
  )
}

// Logged in, nothing saved yet.
const EmptyShelf = () => {
  return (
    <div className="mt-8 flex flex-col items-center rounded-control bg-mist px-6 py-16 text-center">
      <p className="font-serif text-2xl">Your bookshelf is empty, for now.</p>
      <p className="mt-2 text-sm text-muted">Open any book in the library and save it. It will wait for you here.</p>
      <Button to="/library" className="mt-6">
        Browse the library
      </Button>
    </div>
  )
}

// Under each book: take it off the shelf. When that works, the book (and this button) disappear.
const RemoveButton = ({ book }) => {
  const { remove } = useShelf()
  const [isRemoving, setIsRemoving] = useState(false)

  const handleClick = async () => {
    setIsRemoving(true)
    try {
      await remove(book.id)
    } catch (error) {
      // It's still on the shelf. Say why nothing changed.
      window.alert(error.message)
      setIsRemoving(false)
    }
  }

  return (
    <button
      type="button"
      // "Remove" alone is unclear to a screen reader in a list of books, so say which one.
      aria-label={`Remove ${book.title} from your bookshelf`}
      className="mt-3 cursor-pointer text-xs text-muted hover:text-rust disabled:cursor-wait"
      disabled={isRemoving}
      onClick={handleClick}
    >
      {isRemoving ? 'Removing…' : 'Remove from shelf'}
    </button>
  )
}

const BookshelfPage = () => {
  const { user } = useAuth()
  const { books, error } = useShelf()
  const { data: genres, error: genresError } = useApi('/api/genres')

  if (user === null) return <ShelfInvitation />

  return (
    <>
      <section>
        <Container className="flex flex-col gap-3 pt-8 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="text-[10px] font-bold text-muted">YOUR LIBRARY</p>
            <h1 className="mt-2.5 font-serif text-[40px] leading-tight sm:text-[51px]">My bookshelf</h1>
            <p className="mt-2 text-[15px] text-muted">The books you’ve saved, the newest first.</p>
          </div>
          {books && (
            <p className="shrink-0 text-xs text-muted">
              {books.length} {books.length === 1 ? 'book' : 'books'} saved
            </p>
          )}
        </Container>
      </section>

      <Container className="pb-16">
        {books && genres ? (
          books.length > 0 ? (
            <ul className="mt-8 grid grid-cols-2 gap-x-4 gap-y-8 sm:gap-x-[30px] md:grid-cols-3 xl:grid-cols-4">
              {books.map((book) => (
                <li key={book.id}>
                  <BookCard book={book} genres={genres} />
                  <RemoveButton book={book} />
                </li>
              ))}
            </ul>
          ) : (
            <EmptyShelf />
          )
        ) : (
          // Still checking who's logged in, still loading, or the API can't be reached.
          <LibraryStatus error={error ?? genresError} loadingText="Opening your bookshelf…" />
        )}
      </Container>
    </>
  )
}

export default BookshelfPage
