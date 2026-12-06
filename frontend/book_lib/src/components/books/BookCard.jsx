import { Link } from 'react-router'
import BookCover from './BookCover'

// variant="catalog" (library page): "Genre · Year" and then "Read book ↗".
// variant="compact" (landing page): genre on the left and "Read ↗" on the right, on one line.
// `genres` is the list from GET /api/genres; the book only knows its genre's slug, like 'romance'.
const BookCard = ({ book, genres, variant = 'catalog' }) => {
  const genre = genres.find((g) => g.slug === book.genre)
  const titleSize = book.title.length > 28 ? 'text-[13px]' : 'text-[15px]'

  return (
    <Link to={`/books/${book.id}`} className="group block">
      <div aria-hidden="true" className="transition-transform duration-200 group-hover:-translate-y-1">
        <BookCover book={book} />
      </div>

      <h3 className={`mt-4.5 min-h-10 font-medium leading-5 ${titleSize}`}>{book.title}</h3>
      <p className="mt-1 text-xs text-muted">{book.author}</p>

      {variant === 'compact' ? (
        <div className="mt-2 flex items-baseline justify-between gap-2">
          <p className="text-[10px] text-muted">{genre.label}</p>
          <p className="shrink-0 text-xs font-medium group-hover:underline">Read ↗</p>
        </div>
      ) : (
        <>
          <p className="mt-2 text-[11px] text-muted">
            {genre.label} · {book.year}
          </p>
          <p className="mt-2 text-xs font-medium group-hover:underline">Read book ↗</p>
        </>
      )}
    </Link>
  )
}

export default BookCard
