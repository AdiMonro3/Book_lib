import { Link, useParams } from 'react-router'
import BookCover from '../components/books/BookCover'
import BookNotFound from '../components/books/BookNotFound'
import SaveButton from '../components/books/SaveButton'
import LibraryStatus from '../components/library/LibraryStatus'
import { BookContents, ReadButton } from '../components/reading/BookReading'
import Container from '../components/ui/Container'
import useApi from '../hooks/useApi'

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
          {book.description && <p className="mt-6 max-w-xl text-[15px] leading-relaxed text-muted">{book.description}</p>}

          <dl className="mt-8 grid max-w-sm grid-cols-[auto_1fr] gap-x-8 gap-y-3 border-t border-rule pt-6 text-sm">
            <dt className="text-muted">Genre</dt>
            <dd>
              <Link to={`/library?genres=${book.genre}`} className="hover:text-forest hover:underline">
                {genre.label}
              </Link>
            </dd>
            <dt className="text-muted">First published</dt>
            <dd>{book.year}</dd>
            {book.chapterCount > 0 && (
              <>
                <dt className="text-muted">Chapters</dt>
                <dd>{book.chapterCount}</dd>
              </>
            )}
          </dl>

          <div className="mt-8">
            <ReadButton book={book} />
          </div>
          <div className="mt-6">
            <SaveButton book={book} />
          </div>
        </div>
      </div>

      {book.chapterCount > 0 && <BookContents book={book} />}
    </Container>
  )
}

export default BookPage
