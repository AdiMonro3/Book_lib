import { useState } from 'react'
import { useAuth } from '../../auth/AuthContext'
import { sendJson } from '../../lib/api'
import Button from '../ui/Button'

const labelClass = 'text-xs font-medium'
const inputClass =
  'mt-2 h-12 w-full rounded-control border border-rule bg-white px-4 text-sm outline-none transition-colors placeholder:text-muted focus:border-forest'

// The "Become a publisher" form. `choices` is every book, with `available` false for the ones that
// already have a publisher. `initial` fills it in again (after a rejection, or withdrawing).
// onSent(application) runs once the API has it.
const ApplicationForm = ({ choices, initial, onSent }) => {
  const { setUser } = useAuth()
  const [isSending, setIsSending] = useState(false)
  const [error, setError] = useState('')

  // Ticked again: the books from before that nobody has taken since.
  const wasPicked = new Set(initial?.books.map((book) => book.id))

  const handleSubmit = async (event) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const houseName = form.get('houseName').trim()
    const message = form.get('message').trim()
    let website = form.get('website').trim()
    // Every ticked box sends its own "bookIds" value, so getAll gives the list.
    const bookIds = form.getAll('bookIds')

    if (!houseName) return setError('Give the name of your publishing house.')
    if (bookIds.length === 0) return setError('Tick at least one book you publish.')
    if (!message) return setError('Tell us how we can check that you’re a real publisher.')
    // "penguin.co.uk" is fine to type: the API needs the https:// in front, so add it.
    if (website && !/^https?:\/\//i.test(website)) website = `https://${website}`

    setIsSending(true)
    setError('')
    try {
      const application = await sendJson('POST', '/api/me/publisher-application', {
        houseName,
        website,
        message,
        bookIds,
      })
      onSent(application)
    } catch (error) {
      // The login has expired: the whole site forgets the user, and the page asks them to log in.
      if (error.status === 401) setUser(null)
      // Like "Moby-Dick already has a publisher." if someone else got it in the meantime.
      setError(error.message)
      setIsSending(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="max-w-2xl">
      <div className="grid gap-6 sm:grid-cols-2">
        <div>
          <label htmlFor="houseName" className={labelClass}>
            Publishing house
          </label>
          <input
            id="houseName"
            name="houseName"
            maxLength={100}
            defaultValue={initial?.houseName}
            placeholder="Like Penguin Classics"
            className={inputClass}
          />
        </div>
        <div>
          <label htmlFor="website" className={labelClass}>
            Website <span className="font-normal text-muted">(optional)</span>
          </label>
          <input
            id="website"
            name="website"
            inputMode="url"
            maxLength={200}
            defaultValue={initial?.website ?? ''}
            placeholder="penguin.co.uk"
            className={inputClass}
          />
        </div>
      </div>

      <fieldset className="mt-8">
        <legend className={labelClass}>Which books do you publish?</legend>
        <p className="mt-1 text-xs text-muted">Each book has one publisher on Shelf, so books that already have one can’t be ticked.</p>
        <ul className="mt-3 grid gap-x-6 sm:grid-cols-2">
          {choices.map((book) => (
            <li key={book.id}>
              <label
                className={`flex items-start gap-3 border-b border-rule py-3 ${
                  book.available ? 'cursor-pointer' : 'cursor-not-allowed opacity-55'
                }`}
              >
                <input
                  type="checkbox"
                  name="bookIds"
                  value={book.id}
                  disabled={!book.available}
                  defaultChecked={book.available && wasPicked.has(book.id)}
                  className="mt-1 size-4 shrink-0 accent-forest"
                />
                <span className="min-w-0">
                  <span className="block text-sm font-medium">{book.title}</span>
                  <span className="block text-xs text-muted">
                    {book.available ? `${book.author} · ${book.year}` : 'Already has a publisher'}
                  </span>
                </span>
              </label>
            </li>
          ))}
        </ul>
      </fieldset>

      <div className="mt-8">
        <label htmlFor="message" className={labelClass}>
          How can we check that you’re a real publisher?
        </label>
        <textarea
          id="message"
          name="message"
          rows={4}
          maxLength={1000}
          defaultValue={initial?.message}
          placeholder="For example, a page on your website that lists these books, or your office’s phone number."
          className={`${inputClass} h-auto py-3 leading-relaxed`}
        />
      </div>

      {error && (
        <p role="alert" className="mt-6 rounded-control bg-mist px-4 py-3 text-xs leading-relaxed text-rust">
          {error}
        </p>
      )}

      <Button type="submit" disabled={isSending} className="mt-8 disabled:cursor-wait disabled:opacity-70">
        {isSending ? 'Sending…' : 'Send application'}
      </Button>
    </form>
  )
}

export default ApplicationForm
