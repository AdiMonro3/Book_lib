import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { useAuth } from '../auth/AuthContext'
import BookCard from '../components/books/BookCard'
import ShelfSidebar from '../components/bookshelf/ShelfSidebar'
import ShelfNameForm from '../components/books/ShelfNameForm'
import ContinueReading from '../components/reading/ContinueReading'
import LibraryStatus from '../components/library/LibraryStatus'
import Button from '../components/ui/Button'
import Container from '../components/ui/Container'
import useApi from '../hooks/useApi'
import { bookCount } from '../lib/shelves'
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

// Nothing to show: either nothing is saved yet, or this shelf has no books on it yet.
const EmptyShelf = ({ shelf }) => {
  return (
    <div className="mt-8 flex flex-col items-center rounded-control bg-mist px-6 py-16 text-center">
      {shelf ? (
        <>
          <p className="font-serif text-2xl">Nothing on {shelf.name} yet.</p>
          <p className="mt-2 text-sm text-muted">
            Open any book and choose Add to a shelf to put it here.
          </p>
        </>
      ) : (
        <>
          <p className="font-serif text-2xl">Your bookshelf is empty, for now.</p>
          <p className="mt-2 text-sm text-muted">Open any book in the library and save it. It will wait for you here.</p>
        </>
      )}
      <Button to="/library" className="mt-6">
        Browse the library
      </Button>
    </div>
  )
}

// Under each book. On "All" it takes the book off the bookshelf (and every shelf);
// on one of your shelves it only takes it off that shelf.
const RemoveButton = ({ label, ariaLabel, onRemove }) => {
  const [isRemoving, setIsRemoving] = useState(false)

  const handleClick = async () => {
    setIsRemoving(true)
    try {
      // When it works, the book (and this button) disappear from the list.
      await onRemove()
    } catch (error) {
      // It's still there. Say why nothing changed.
      window.alert(error.message)
      setIsRemoving(false)
    }
  }

  return (
    <button
      type="button"
      // "Remove" alone is unclear to a screen reader in a list of books, so say which one.
      aria-label={ariaLabel}
      className="mt-3 cursor-pointer text-left text-xs text-muted hover:text-rust disabled:cursor-wait"
      disabled={isRemoving}
      onClick={handleClick}
    >
      {isRemoving ? 'Removing…' : label}
    </button>
  )
}

const BookshelfPage = () => {
  const { user } = useAuth()
  const { books, shelves, error, remove, renameShelf, deleteShelf, removeFromShelf } = useShelf()
  const { data: genres, error: genresError } = useApi('/api/genres')
  const [searchParams, setSearchParams] = useSearchParams()
  const [isRenaming, setIsRenaming] = useState(false)

  if (user === null) return <ShelfInvitation />

  const isReady = books && shelves && genres

  // ?shelf=3 shows one of your shelves, so it can be bookmarked and the Back button works.
  // No id, or one that isn't yours (a deleted shelf, an old link), shows all your books.
  const shelf = shelves?.find((s) => String(s.id) === searchParams.get('shelf'))
  // A shelf shows your saved books that are on it, in the same newest-first order.
  const shown = isReady && (shelf ? books.filter((book) => shelf.bookIds.includes(book.id)) : books)

  const handleRename = async (name) => {
    await renameShelf(shelf.id, name)
    setIsRenaming(false)
  }

  const handleDelete = async () => {
    if (!window.confirm(`Delete the shelf “${shelf.name}”? Its books stay on your bookshelf.`)) return
    try {
      await deleteShelf(shelf.id)
      setSearchParams({})
    } catch (error) {
      window.alert(error.message)
    }
  }

  return (
    <>
      <section>
        <Container className="flex flex-col gap-3 pt-8 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="text-[10px] font-bold text-muted">YOUR LIBRARY</p>
            <h1 className="mt-2.5 font-serif text-[40px] leading-tight sm:text-[51px]">My bookshelf</h1>
            <p className="mt-2 text-[15px] text-muted">The books you’ve saved, the newest first.</p>
          </div>
          {books && <p className="shrink-0 text-xs text-muted">{bookCount(books.length)} saved</p>}
        </Container>
      </section>

      <Container className="empty:hidden [&:has(section)]:mt-9">
        <ContinueReading heading="font-serif text-[28px] leading-tight" />
      </Container>

      {isReady ? (
        // The same layout as the library: the list of shelves on the left, the books on the right.
        <Container className="mt-9 flex flex-col gap-8 pb-16 lg:flex-row lg:gap-10 xl:gap-[66px]">
          <ShelfSidebar activeId={shelf?.id} onNavigate={() => setIsRenaming(false)} />

          <section aria-label={shelf ? shelf.name : 'All books'} className="min-w-0 flex-1">
            {/* What's on screen: its name and size, and for one of your shelves, ways to change it. */}
            <div className="border-b border-rule pb-5">
              {isRenaming ? (
                <ShelfNameForm
                  initialName={shelf.name}
                  submitLabel="Rename"
                  onSubmit={handleRename}
                  onCancel={() => setIsRenaming(false)}
                />
              ) : (
                <div className="flex flex-wrap items-baseline gap-x-6 gap-y-2">
                  <h2 className="font-serif text-[28px] leading-tight">{shelf ? shelf.name : 'All books'}</h2>
                  <p className="text-xs text-muted">{bookCount(shown.length)}</p>
                  {shelf && (
                    <div className="flex gap-5 sm:ml-auto">
                      <button
                        type="button"
                        className="cursor-pointer text-xs text-muted hover:text-forest"
                        onClick={() => setIsRenaming(true)}
                      >
                        Rename
                      </button>
                      <button
                        type="button"
                        className="cursor-pointer text-xs text-muted hover:text-rust"
                        onClick={handleDelete}
                      >
                        Delete shelf
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>

            {shown.length > 0 ? (
              <ul className="mt-8 grid grid-cols-2 gap-x-4 gap-y-8 sm:gap-x-[30px] md:grid-cols-3 xl:grid-cols-4">
                {shown.map((book) => (
                  <li key={book.id}>
                    <BookCard book={book} genres={genres} />
                    {shelf ? (
                      <RemoveButton
                        label={`Take off ${shelf.name}`}
                        ariaLabel={`Take ${book.title} off ${shelf.name}`}
                        onRemove={() => removeFromShelf(shelf.id, book.id)}
                      />
                    ) : (
                      <RemoveButton
                        label="Remove from bookshelf"
                        ariaLabel={`Remove ${book.title} from your bookshelf`}
                        onRemove={() => remove(book.id)}
                      />
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyShelf shelf={shelf} />
            )}
          </section>
        </Container>
      ) : (
        // Still checking who's logged in, still loading, or the API can't be reached.
        <Container className="pb-16">
          <LibraryStatus error={error ?? genresError} loadingText="Opening your bookshelf…" />
        </Container>
      )}
    </>
  )
}

export default BookshelfPage
