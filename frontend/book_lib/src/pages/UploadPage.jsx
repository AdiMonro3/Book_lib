import { useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { useAuth } from '../auth/AuthContext'
import LibraryStatus from '../components/library/LibraryStatus'
import Container from '../components/ui/Container'
import UploaderNotice from '../components/uploads/UploaderNotice'
import useApi from '../hooks/useApi'
import { sendForm } from '../lib/api'
import { mayUpload, uploadsHome } from '../lib/uploads'

// The same limit as the API (backend uploads.py), checked here too so a wrong file gets an answer at once.
const MAX_BYTES = 25 * 1024 * 1024

// "This EPUB will be the text of Moby-Dick", for /uploads/new?book=moby-dick.
const ForBook = ({ bookId }) => {
  const { data: book } = useApi(`/api/books/${encodeURIComponent(bookId)}`)
  if (!book) return null
  return (
    <p className="mt-4 rounded-control bg-mist px-5 py-4 text-sm">
      This EPUB will be the text of <span className="font-medium">{book.title}</span>
      {book.chapterCount > 0 && ', in place of the text it has now'}.
    </p>
  )
}

// /uploads/new: choose an EPUB (or drop one), and it's read straight away. Then its review page opens.
const UploadPage = () => {
  const { user, setUser } = useAuth()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const bookId = searchParams.get('book')
  const inputRef = useRef(null)
  const [isDragging, setIsDragging] = useState(false)
  const [isSending, setIsSending] = useState(false)
  const [error, setError] = useState('')

  if (user === undefined) {
    return (
      <Container className="pb-10">
        <LibraryStatus loadingText="Opening…" />
      </Container>
    )
  }
  if (!mayUpload(user)) {
    return <UploaderNotice user={user} here={`/uploads/new${bookId ? `?book=${encodeURIComponent(bookId)}` : ''}`} />
  }

  const send = async (file) => {
    if (!file || isSending) return
    // The name is a first check; the API looks at what's really inside.
    if (!file.name.toLowerCase().endsWith('.epub')) {
      setError('Choose an EPUB file: its name ends in .epub.')
      return
    }
    if (file.size > MAX_BYTES) {
      setError('That EPUB is bigger than 25 MB.')
      return
    }
    setError('')
    setIsSending(true)
    const form = new FormData()
    form.append('file', file)
    if (bookId) form.append('bookId', bookId)
    try {
      const upload = await sendForm('POST', '/api/uploads', form)
      navigate(`/uploads/${upload.id}`)
    } catch (error) {
      if (error.status === 401) setUser(null)
      setError(error.message)
      setIsSending(false)
    }
  }

  const choose = (event) => {
    const file = event.target.files[0]
    // Empty the box, so choosing the same file again still counts as a choice.
    event.target.value = ''
    send(file)
  }

  const drop = (event) => {
    event.preventDefault()
    setIsDragging(false)
    send(event.dataTransfer.files[0])
  }

  return (
    <Container className="pt-8 pb-20">
      <Link to={uploadsHome(user)} className="text-sm text-muted hover:text-forest">
        ← Back to your uploads
      </Link>
      <div className="mt-8 max-w-2xl">
        <p className="text-[10px] font-bold text-muted">UPLOAD A BOOK</p>
        <h1 className="mt-2.5 font-serif text-[40px] leading-tight sm:text-[51px]">Add a book from an EPUB</h1>
        <p className="mt-3 text-[15px] leading-relaxed text-muted">
          Shelf reads its title, author, description, cover and chapters. You check them next, and fill in what an EPUB
          can’t say, like the year the book was first published.
          {user.isAdmin ? ' As an admin, you can publish it straight away.' : ' Then an admin reviews it before it goes on Shelf.'}
        </p>
        {bookId && <ForBook bookId={bookId} />}

        {/* The whole box is a button: click it to choose a file, or drop one on it. */}
        <button
          type="button"
          className={`mt-8 flex w-full cursor-pointer flex-col items-center rounded-panel border-2 border-dashed px-6 py-16 text-center transition-colors disabled:cursor-wait ${
            isDragging ? 'border-forest bg-sage' : 'border-rule bg-mist hover:border-forest'
          }`}
          disabled={isSending}
          onClick={() => inputRef.current.click()}
          onDragOver={(event) => {
            event.preventDefault()
            setIsDragging(true)
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={drop}
        >
          {isSending ? (
            <span role="status" className="font-serif text-2xl">
              Reading the EPUB…
            </span>
          ) : (
            <>
              <span className="font-serif text-2xl">Choose an EPUB file, or drop it here</span>
              <span className="mt-2 text-sm text-muted">Up to 25 MB. Copy-protected (DRM) EPUBs can’t be read.</span>
            </>
          )}
        </button>
        <input ref={inputRef} type="file" accept=".epub,application/epub+zip" hidden onChange={choose} />

        {error && (
          <p role="alert" className="mt-4 rounded-control bg-mist px-5 py-4 text-sm leading-relaxed text-rust">
            {error}
          </p>
        )}

        <p className="mt-8 text-xs leading-relaxed text-muted">
          Good EPUBs for classics: <a href="https://standardebooks.org" target="_blank" rel="noreferrer" className="underline underline-offset-2 hover:text-forest">Standard Ebooks</a>{' '}
          (carefully proofread, and free to use).
        </p>
      </div>
    </Container>
  )
}

export default UploadPage
