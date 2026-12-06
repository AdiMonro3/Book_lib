import Button from '../ui/Button'

// Takes the place of the filters and books until the first answer arrives, or if asking fails.
const LibraryStatus = ({ error, loadingText = 'Opening the library…' }) => {
  return (
    <div role="status" className="mt-6 flex flex-col items-center rounded-control bg-mist px-6 py-16 text-center">
      {error ? (
        <>
          <p className="font-serif text-2xl">We couldn’t reach the library.</p>
          <p className="mt-2 text-sm text-muted">The books are safe. Please try again in a moment.</p>
          <Button className="mt-6" onClick={() => window.location.reload()}>
            Try again
          </Button>
        </>
      ) : (
        <p className="font-serif text-2xl">{loadingText}</p>
      )}
    </div>
  )
}

export default LibraryStatus