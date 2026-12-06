import { Link, useParams } from 'react-router'
import BookCover from '../components/books/BookCover'
import SaveButton from '../components/books/SaveButton'
import LibraryStatus from '../components/library/LibraryStatus'
import Button from '../components/ui/Button'
import Container from '../components/ui/Container'
import useApi from '../hooks/useApi'

// No book has this id: a typo in the link, or a book that has left the catalog.
const BookNotFound = () => {
  return (
    <Container className="flex flex-col items-center py-32 text-center">
      <p className="text-[11px] font-bold text-muted">BOOK NOT FOUND</p>
      <h1 className="mt-4 font-serif text-[42px] leading-tight">We couldn’t find that book.</h1>
      <p className="mt-3 text-muted">The link may have a typo, or the book has left the catalog.</p>
      <Button to="/library" className="mt-8">
        Browse the library
      </Button>
    </Container>
  )
}

const BookPage = () => {
  // The :bookId part of the address, so /books/moby-dick gives 'moby-dick'.
  const { bookId } = useParams()
  // encodeURIComponent: whatever is typed in the address bar stays one piece of the API's path.
  const { data: book, error, isLoading } = useApi(`/api/books/${encodeURIComponent(bookId)}`)
  const { data: genres, error: genresError } = useApi('/api/genres')

  // The API answered 404. Any other error means it couldn't be reached, which LibraryStatus handles below.
  if (error?.status === 404) return <BookNotFound />

  // isLoading: we may still hold the previous book while this one loads, so don't show it.
  if (!book || isLoading || !genres) {
    return (
      <Container className="pb-10">
        <LibraryStatus error={error ?? genresError} loadingText="Opening the book…" />
      </Container>
    )
  }

  const genre = genres.find((g) => g.slug === book.genre)

  return (
    <Container className="pt-8 pb-16">
      <Link to="/library" className="text-sm text-muted hover:text-forest">
        ← Back to the library
      </Link>

      <div className="mt-8 flex flex-col gap-10 sm:flex-row sm:items-start sm:gap-14">
        {/* The same cover as on the cards, drawn bigger: 220px wide on phones, 300px from 640px up. */}
        <div className="w-full max-w-[220px] shrink-0 sm:max-w-[300px]">
          <BookCover book={book} className="max-w-none" />
        </div>

        <div className="min-w-0">
          <p className="text-[11px] font-bold text-muted uppercase">
            {genre.label} · {book.year}
          </p>
          <h1 className="mt-4 font-serif text-[36px] leading-tight text-balance sm:text-[48px]">{book.title}</h1>
          <p className="mt-3 text-[17px] text-muted">by {book.author}</p>

          <dl className="mt-8 grid max-w-sm grid-cols-[auto_1fr] gap-x-8 gap-y-3 border-t border-rule pt-6 text-sm">
            <dt className="text-muted">Genre</dt>
            <dd>
              <Link to={`/library?genres=${book.genre}`} className="hover:text-forest hover:underline">
                {genre.label}
              </Link>
            </dd>
            <dt className="text-muted">First published</dt>
            <dd>{book.year}</dd>
          </dl>

          <div className="mt-8">
            <SaveButton book={book} />
          </div>
        </div>
      </div>
    </Container>
  )
}

export default BookPage
