import { useState } from 'react'
import { useAuth } from '../../auth/AuthContext'
import useApi from '../../hooks/useApi'
import { sendJson } from '../../lib/api'
import { formatDate } from '../../lib/dates'
import LibraryStatus from '../library/LibraryStatus'
import Container from '../ui/Container'
import ApplicationForm from './ApplicationForm'

// How becoming a publisher works, shown above everything else.
const STEPS = [
  ['Apply', 'Tell us who you are and which books you publish.'],
  ['An admin reviews it', 'They approve it or say why not. You’ll see the answer on this page.'],
  ['Upload your covers', 'Once you’re approved, this page is where you change your books’ covers.'],
]

// The application is with an admin: what was sent, and a way to take it back.
const WaitingForReview = ({ application, onWithdrawn }) => {
  const { setUser } = useAuth()
  const [isSending, setIsSending] = useState(false)
  const [error, setError] = useState('')

  const withdraw = async () => {
    if (!window.confirm('Withdraw your application? You can apply again whenever you like.')) return
    setIsSending(true)
    setError('')
    try {
      await sendJson('DELETE', '/api/me/publisher-application')
      onWithdrawn()
    } catch (error) {
      if (error.status === 401) setUser(null)
      setError(error.message)
      setIsSending(false)
    }
  }

  return (
    <section className="max-w-2xl rounded-control bg-mist px-6 py-8 sm:px-10">
      <p className="text-[11px] font-bold text-muted">WAITING FOR REVIEW</p>
      <h2 className="mt-3 font-serif text-[28px] leading-tight">Thanks, {application.houseName}. Your application is with us.</h2>
      <p className="mt-2 text-sm text-muted">
        Sent on {formatDate(application.createdAt)}. An admin will approve or reject it, and you’ll see the answer here.
      </p>

      <dl className="mt-6 grid gap-x-8 gap-y-4 text-sm sm:grid-cols-[auto_1fr]">
        <dt className="text-muted">Books</dt>
        <dd>{application.books.map((book) => book.title).join(', ')}</dd>
        {application.website && (
          <>
            <dt className="text-muted">Website</dt>
            <dd className="break-all">{application.website}</dd>
          </>
        )}
        <dt className="text-muted">How to check you</dt>
        <dd className="whitespace-pre-line">{application.message}</dd>
      </dl>

      {error && (
        <p role="alert" className="mt-6 text-xs text-rust">
          {error}
        </p>
      )}
      <button
        type="button"
        className="mt-8 cursor-pointer text-xs text-muted hover:text-rust disabled:cursor-wait"
        disabled={isSending}
        onClick={withdraw}
      >
        {isSending ? 'Withdrawing…' : 'Withdraw application'}
      </button>
    </section>
  )
}

// /publisher for a reader: how to become a publisher, and the application, wherever it's got to.
const BecomePublisher = () => {
  const mine = useApi('/api/me/publisher-application')
  const choices = useApi('/api/me/publisher-application/books')
  // The application after this page changed it (sent one, or withdrew it). undefined: no change yet.
  const [latest, setLatest] = useState(undefined)
  // A withdrawn application, so the form starts with what they'd written.
  const [draft, setDraft] = useState(null)

  // null: they've never applied.
  const application = latest !== undefined ? latest : mine.data
  const isLoading = mine.isLoading || choices.isLoading
  const error = mine.error ?? choices.error

  const rejected = application?.status === 'rejected' ? application : null

  return (
    <>
      <section>
        <Container className="pt-8">
          <p className="text-[10px] font-bold text-muted">PUBLISHER</p>
          <h1 className="mt-2.5 font-serif text-[40px] leading-tight sm:text-[51px]">Become a publisher</h1>
          <p className="mt-2 max-w-2xl text-[15px] text-muted">
            Publishers upload real covers for the books they publish, in place of the drawn ones.
          </p>

          <ol className="mt-8 grid max-w-4xl gap-4 sm:grid-cols-3">
            {STEPS.map(([title, text], index) => (
              <li key={title} className="rounded-control border border-rule px-5 py-4">
                <p className="text-[11px] font-bold text-muted">STEP {index + 1}</p>
                <p className="mt-1 font-serif text-xl">{title}</p>
                <p className="mt-1 text-xs leading-relaxed text-muted">{text}</p>
              </li>
            ))}
          </ol>
        </Container>
      </section>

      <Container className="mt-12 pb-16">
        {isLoading || error ? (
          <LibraryStatus error={error} loadingText="Opening your application…" />
        ) : application?.status === 'pending' ? (
          <WaitingForReview
            application={application}
            onWithdrawn={() => {
              setDraft(application)
              setLatest(null)
            }}
          />
        ) : (
          <>
            {rejected && (
              <div className="mb-8 max-w-2xl rounded-control border border-rust/30 bg-mist px-5 py-4">
                <p className="text-sm font-medium text-rust">
                  Your application of {formatDate(rejected.createdAt)} wasn’t approved.
                </p>
                <p className="mt-2 text-sm whitespace-pre-line">{rejected.reason}</p>
                <p className="mt-2 text-xs text-muted">You can change it below and apply again.</p>
              </div>
            )}
            <h2 className="mb-6 font-serif text-[28px] leading-tight">Your application</h2>
            <ApplicationForm
              // A new key starts the form afresh when what it's filled in with changes.
              key={(draft ?? rejected)?.id ?? 'new'}
              choices={choices.data}
              initial={draft ?? rejected}
              onSent={(sent) => {
                setDraft(null)
                setLatest(sent)
              }}
            />
          </>
        )}
      </Container>
    </>
  )
}

export default BecomePublisher
