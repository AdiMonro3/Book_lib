import { Link } from 'react-router'
import { POPULAR_IDS } from '../../data/books'
import useApi from '../../hooks/useApi'
import BookCard from '../books/BookCard'
import Container from '../ui/Container'

// Shared by the real cards and the placeholders, so both take up the same space.
const itemClass = 'w-[195px] shrink-0 snap-start xl:w-auto'

// A grey stand-in the size of a book card, shown until the books arrive, so the page below doesn't jump.
const PlaceholderCard = () => {
  return (
    <div aria-hidden="true" className="motion-safe:animate-pulse">
      <div className="aspect-[195/245] w-full max-w-[195px] rounded-cover bg-mist" />
      <div className="mt-4.5 h-4 w-4/5 rounded-sm bg-mist" />
      <div className="mt-3 mb-[44px] h-3 w-1/2 rounded-sm bg-mist" />
    </div>
  )
}

const PopularBooks = () => {
  // Which books to show is our choice (POPULAR_IDS); the books themselves come from the API.
  const { data, error } = useApi('/api/books')
  const { data: genres, error: genresError } = useApi('/api/genres')

  // Turn the list of ids into the matching books, in the same order. If a book has left the catalog,
  // find() gives undefined, and filter(Boolean) drops it instead of crashing the page.
  const popularBooks =
    data && genres ? POPULAR_IDS.map((id) => data.books.find((book) => book.id === id)).filter(Boolean) : undefined

  return (
    <section className="pt-12 pb-9">
      <Container>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <h2 className="font-serif text-[28px] leading-tight sm:text-[34px]">Find your next good read</h2>
            <p className="mt-2 text-sm text-muted">Well-loved stories, ready when you are.</p>
          </div>
          <Link to="/library" className="shrink-0 text-sm font-medium hover:underline sm:mt-5">
            View all books ↗
          </Link>
        </div>

        {/* Below 1280px this row scrolls sideways; at 1280px and up it's a 6-column grid. */}
        {error || genresError ? (
          <p role="status" className="mt-6 rounded-control bg-mist px-6 py-12 text-center text-sm text-muted">
            We couldn’t load these books just now. Please try again in a moment.
          </p>
        ) : (
          <ul
            aria-busy={!popularBooks}
            className="mt-6 flex snap-x snap-mandatory gap-[22px] overflow-x-auto pb-4 xl:grid xl:grid-cols-6 xl:overflow-visible xl:pb-0"
          >
            {popularBooks
              ? popularBooks.map((book) => (
                  <li key={book.id} className={itemClass}>
                    <BookCard book={book} genres={genres} variant="compact" />
                  </li>
                ))
              : POPULAR_IDS.map((id) => (
                  <li key={id} className={itemClass}>
                    <PlaceholderCard />
                  </li>
                ))}
          </ul>
        )}
      </Container>
    </section>
  )
}

export default PopularBooks
