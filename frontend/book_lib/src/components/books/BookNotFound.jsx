import Button from '../ui/Button'
import Container from '../ui/Container'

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

export default BookNotFound
