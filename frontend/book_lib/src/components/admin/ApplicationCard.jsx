import { useState } from 'react'
import { useAuth } from '../../auth/AuthContext'
import { sendJson } from '../../lib/api'
import { formatDate } from '../../lib/dates'
import { bookCount } from '../../lib/shelves'
import Button from '../ui/Button'

const BADGES = {
  pending: ['Waiting', 'bg-lime text-forest'],
  approved: ['Approved', 'bg-sage text-forest'],
  rejected: ['Rejected', 'bg-mist text-rust'],
}

// What's happening with one requested book, from the admin's point of view.
const bookNote = (book, application) => {
  if (!book.publisher) return null
  const isTheirs = book.publisher.id === application.applicant.id
  if (application.status === 'pending') {
    return isTheirs ? 'Already theirs' : `Already published by ${book.publisher.name}`
  }
  return isTheirs ? 'Now theirs' : `Published by ${book.publisher.name}`
}

// One application on the admin page: who applied, what they sent, and (while it's waiting)
// Approve and Reject. onChange(application) runs with the API's answer after a decision.
const ApplicationCard = ({ application, onChange }) => {
  const { setUser } = useAuth()
  const [isRejecting, setIsRejecting] = useState(false)
  const [isSending, setIsSending] = useState(false)
  const [error, setError] = useState('')

  const { applicant } = application
  const isPending = application.status === 'pending'
  const [badge, badgeClass] = BADGES[application.status]
  // Approving gives them only the books that nobody publishes yet.
  const free = application.books.filter((book) => !book.publisher).length

  const decide = async (path, body) => {
    setIsSending(true)
    setError('')
    try {
      onChange(await sendJson('POST', `/api/admin/applications/${application.id}/${path}`, body))
    } catch (error) {
      if (error.status === 401) setUser(null)
      setError(error.message)
    } finally {
      setIsSending(false)
    }
  }

  const approve = () => {
    const question = `Approve ${application.houseName}? ${applicant.name} becomes a publisher of ${bookCount(free)}.`
    if (window.confirm(question)) decide('approve')
  }

  const reject = (event) => {
    event.preventDefault()
    const reason = new FormData(event.currentTarget).get('reason').trim()
    if (!reason) {
      setError('Say why, so they know what to change.')
      return
    }
    decide('reject', { reason })
  }

  return (
    <article aria-label={application.houseName} className="rounded-control border border-rule px-6 py-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="font-serif text-[24px] leading-tight">{application.houseName}</h3>
          <p className="mt-1 text-sm text-muted">
            {applicant.name} · <span className="break-all">{applicant.email}</span> · sent {formatDate(application.createdAt)}
          </p>
        </div>
        <span className={`shrink-0 rounded-full px-3 py-1 text-[11px] font-bold ${badgeClass}`}>{badge}</span>
      </div>

      <dl className="mt-5 grid gap-x-8 gap-y-4 text-sm sm:grid-cols-[auto_1fr]">
        <dt className="text-muted">Website</dt>
        <dd className="break-all">
          {application.website ? (
            <a href={application.website} target="_blank" rel="noreferrer" className="text-forest underline underline-offset-2">
              {application.website}
            </a>
          ) : (
            <span className="text-muted">None given</span>
          )}
        </dd>
        <dt className="text-muted">How to check them</dt>
        <dd className="whitespace-pre-line">{application.message}</dd>
        <dt className="text-muted">Books</dt>
        <dd>
          <ul className="flex flex-col gap-1">
            {application.books.map((book) => {
              const note = bookNote(book, application)
              const isWarning = isPending && note && book.publisher.id !== applicant.id
              return (
                <li key={book.id}>
                  {book.title} <span className="text-muted">by {book.author}</span>
                  {note && <span className={`ml-2 text-xs ${isWarning ? 'text-rust' : 'text-muted'}`}>· {note}</span>}
                </li>
              )
            })}
          </ul>
        </dd>
      </dl>

      {/* Decided: who decided, when, and why (for a rejection). */}
      {!isPending && (
        <p className="mt-5 border-t border-rule pt-4 text-xs text-muted">
          {application.status === 'approved' ? 'Approved' : 'Rejected'}
          {application.decidedBy && ` by ${application.decidedBy.name}`} on {formatDate(application.decidedAt)}
          {application.reason && (
            <>
              : <span className="text-forest">“{application.reason}”</span>
            </>
          )}
        </p>
      )}

      {/* Waiting: Approve, or Reject with a reason the applicant will see. */}
      {isPending &&
        (isRejecting ? (
          <form onSubmit={reject} className="mt-6 border-t border-rule pt-5">
            <label htmlFor={`reason-${application.id}`} className="text-xs font-medium">
              Why not? {applicant.name} will see this.
            </label>
            <textarea
              id={`reason-${application.id}`}
              name="reason"
              rows={3}
              maxLength={500}
              autoFocus
              className="mt-2 w-full rounded-control border border-rule bg-white px-4 py-3 text-sm leading-relaxed outline-none focus:border-forest"
            />
            <div className="mt-3 flex flex-wrap items-center gap-4">
              <Button type="submit" size="small" disabled={isSending} className="disabled:cursor-wait disabled:opacity-70">
                {isSending ? 'Rejecting…' : 'Reject application'}
              </Button>
              <button type="button" className="cursor-pointer text-xs text-muted hover:text-forest" onClick={() => setIsRejecting(false)}>
                Cancel
              </button>
            </div>
          </form>
        ) : (
          <div className="mt-6 flex flex-wrap items-center gap-4 border-t border-rule pt-5">
            <Button size="small" disabled={isSending} className="disabled:cursor-wait disabled:opacity-70" onClick={approve}>
              {isSending ? 'Approving…' : 'Approve'}
            </Button>
            <button
              type="button"
              className="cursor-pointer text-xs text-muted hover:text-rust"
              disabled={isSending}
              onClick={() => {
                setError('')
                setIsRejecting(true)
              }}
            >
              Reject
            </button>
          </div>
        ))}

      {error && (
        <p role="alert" className="mt-4 rounded-control bg-mist px-4 py-3 text-xs leading-relaxed text-rust">
          {error}
        </p>
      )}
    </article>
  )
}

export default ApplicationCard
