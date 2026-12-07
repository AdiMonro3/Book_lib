import { useEffect, useState } from 'react'
import { useAuth } from '../auth/AuthContext'
import LibraryStatus from '../components/library/LibraryStatus'
import BecomePublisher from '../components/publisher/BecomePublisher'
import CoverEditor from '../components/publisher/CoverEditor'
import Button from '../components/ui/Button'
import Container from '../components/ui/Container'
import Notice from '../components/ui/Notice'
import YourUploads from '../components/uploads/YourUploads'
import useApi from '../hooks/useApi'
import { bookCount } from '../lib/shelves'

// A publisher's books, each with its cover and text, and their EPUB uploads.
const PublisherBooks = () => {
  const { refreshUser } = useAuth()
  const { data: books, error } = useApi('/api/publisher/books')
  // Books changed on this page since they loaded (a new cover), by id, as the API returned them.
  const [changed, setChanged] = useState({})

  // 403: the account stopped being a publisher after the site opened. Ask who they are now,
  // and the page shows them what a reader sees.
  const isNoLongerPublisher = error?.status === 403
  useEffect(() => {
    if (isNoLongerPublisher) refreshUser()
  }, [isNoLongerPublisher, refreshUser])
  if (isNoLongerPublisher) return null

  return (
    <>
      <section>
        <Container className="flex flex-col gap-3 pt-8 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="text-[10px] font-bold text-muted">PUBLISHER</p>
            <h1 className="mt-2.5 font-serif text-[40px] leading-tight sm:text-[51px]">Your books</h1>
            <p className="mt-2 max-w-2xl text-[15px] text-muted">
              Upload an EPUB to add a book’s text, or a new book, for an admin to review. Upload a cover to replace the
              drawn one everywhere on Shelf.
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-5">
            {books && <p className="text-xs text-muted">{bookCount(books.length)}</p>}
            <Button to="/uploads/new" size="small">
              Upload an EPUB
            </Button>
          </div>
        </Container>
      </section>

      <Container className="mt-9 flex flex-col gap-14 pb-16">
        <YourUploads />
        <section aria-label="Your books">
        {!books ? (
          <LibraryStatus error={error} loadingText="Opening your books…" />
        ) : books.length === 0 ? (
          <div className="flex flex-col items-center rounded-control bg-mist px-6 py-16 text-center">
            <p className="font-serif text-2xl">No books yet.</p>
            <p className="mt-2 max-w-md text-sm text-muted">
              Upload an EPUB of a book you publish: once an admin publishes it, it appears here, ready for its cover.
            </p>
          </div>
        ) : (
          <ul className="max-w-3xl divide-y divide-rule border-y border-rule">
            {books.map((book) => (
              <CoverEditor
                key={book.id}
                book={changed[book.id] ?? book}
                onChange={(updated) => setChanged((old) => ({ ...old, [updated.id]: updated }))}
              />
            ))}
          </ul>
        )}
        </section>
      </Container>
    </>
  )
}

// /publisher: readers apply to become a publisher here, and once an admin approves them,
// it's where they upload covers for their books.
const PublisherPage = () => {
  const { user, refreshUser } = useAuth()

  // Ask the API who's logged in again on every visit: an admin may have approved them since the
  // site opened, and then this page (and the navbar) should show the publisher's version.
  useEffect(() => {
    refreshUser()
  }, [refreshUser])

  // Still asking the API who's logged in.
  if (user === undefined) {
    return (
      <Container className="pb-10">
        <LibraryStatus loadingText="Opening your books…" />
      </Container>
    )
  }

  if (user === null) {
    return (
      <Notice
        label="PUBLISHER"
        title="Log in to become a publisher."
        text="Publishers upload real covers for the books they publish. Log in or join for free, then apply here. Already a publisher? Log in to manage your covers."
      >
        <Button to="/login" state={{ from: '/publisher' }}>
          Log in
        </Button>
        <Button to="/join" variant="accent" state={{ from: '/publisher' }}>
          Join for free
        </Button>
      </Notice>
    )
  }

  if (user.role !== 'publisher') return <BecomePublisher />

  return <PublisherBooks />
}

export default PublisherPage
