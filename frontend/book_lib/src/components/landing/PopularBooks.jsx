import { Link } from 'react-router'
import { BOOKS, POPULAR_IDS } from '../../data/books'
import BookCard from '../books/BookCard'
import Container from '../ui/Container'

// Turn the list of ids into the matching book objects, in the same order.
const POPULAR_BOOKS = POPULAR_IDS.map((id) => BOOKS.find((book) => book.id === id))

const PopularBooks = () => {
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
        <ul className="mt-6 flex snap-x snap-mandatory gap-[22px] overflow-x-auto pb-4 xl:grid xl:grid-cols-6 xl:overflow-visible xl:pb-0">
          {POPULAR_BOOKS.map((book) => (
            <li key={book.id} className="w-[195px] shrink-0 snap-start xl:w-auto">
              <BookCard book={book} variant="compact" />
            </li>
          ))}
        </ul>
      </Container>
    </section>
  )
}

export default PopularBooks
