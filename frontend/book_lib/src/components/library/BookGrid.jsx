import BookCard from '../books/BookCard'

const BookGrid = ({ books, genres }) => {
  const count = books.length

  return (
    <>
      <ul className="mt-6 grid grid-cols-2 gap-x-4 gap-y-4 sm:gap-x-[30px] md:grid-cols-3 xl:grid-cols-4">
        {books.map((book) => (
          <li key={book.id}>
            <BookCard book={book} genres={genres} />
          </li>
        ))}
      </ul>

      <p className="mt-5 text-xs text-muted">
        {count} {count === 1 ? 'story' : 'stories'} waiting to be discovered. Which one will you open first?
      </p>
    </>
  )
}

export default BookGrid
