import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { useAuth } from '../auth/AuthContext'
import LibraryStatus from '../components/library/LibraryStatus'
import Button from '../components/ui/Button'
import Container from '../components/ui/Container'
import Notice from '../components/ui/Notice'
import ChapterChecklist from '../components/uploads/ChapterChecklist'
import StatusBadge from '../components/uploads/StatusBadge'
import UploaderNotice from '../components/uploads/UploaderNotice'
import useApi from '../hooks/useApi'
import { sendJson } from '../lib/api'
import { formatDate } from '../lib/dates'
import { mayUpload, uploadsHome } from '../lib/uploads'

const inputClass =
  'mt-2 w-full rounded-control border border-rule bg-white px-4 py-2.5 text-sm outline-none focus:border-forest disabled:bg-mist disabled:text-muted'
const labelClass = 'text-xs font-medium'
const hintClass = 'mt-1.5 text-xs leading-relaxed text-muted'
const disabledLook = 'disabled:cursor-wait disabled:opacity-70'
const THIS_YEAR = new Date().getFullYear()

// The form's copy of an upload: what the boxes show, and what Save sends back.
const formFrom = (upload) => ({
  bookId: upload.book?.id ?? '',
  title: upload.details.title ?? '',
  author: upload.details.author ?? '',
  year: upload.details.year ?? '',
  genre: upload.details.genre ?? '',
  description: upload.details.description ?? '',
  language: upload.details.language ?? '',
  useCover: upload.details.useCover,
  chapters: upload.chapters.map((chapter) => ({ include: chapter.include, title: chapter.title ?? '' })),
})

// The form → what PATCH /api/uploads/{id} expects. Empty boxes become null on the API's side.
const patchFrom = (form) => ({
  bookId: form.bookId || null,
  details: {
    title: form.title,
    author: form.author,
    year: form.year === '' ? null : Number(form.year),
    genre: form.genre || null,
    description: form.description,
    language: form.language,
    useCover: form.useCover,
  },
  chapters: form.chapters,
})

// "A new book", or "the text of a book already on Shelf" (one the uploader may add text to).
const BookChoice = ({ upload, form, setForm, canEdit }) => {
  const { user } = useAuth()
  const isUploader = upload.uploader.id === user.id
  // Publishers may add text to the books they publish; admins to any book.
  const { data: books } = useApi(user.isAdmin ? '/api/books?sort=title-asc' : '/api/publisher/books')
  const choices = Array.isArray(books) ? books : books?.books

  if (!canEdit || !isUploader) {
    return (
      <p className="text-sm">
        {upload.book ? (
          <>
            The text of{' '}
            <Link to={`/books/${upload.book.id}`} className="font-medium underline underline-offset-2">
              {upload.book.title}
            </Link>
            , already on Shelf.
          </>
        ) : (
          'A new book on Shelf.'
        )}
      </p>
    )
  }

  const suggested = upload.suggestedBook
  return (
    <fieldset>
      <legend className={labelClass}>Which book is it?</legend>
      <label className="mt-3 flex items-center gap-3 text-sm">
        <input type="radio" name="which" className="accent-forest" checked={form.bookId === ''} onChange={() => setForm({ ...form, bookId: '' })} />
        A new book on Shelf
      </label>
      <label className="mt-2 flex flex-wrap items-center gap-3 text-sm">
        <input
          type="radio"
          name="which"
          className="accent-forest"
          checked={form.bookId !== ''}
          disabled={!choices?.length}
          onChange={() => setForm({ ...form, bookId: suggested?.id ?? choices[0].id })}
        />
        The text of a book already on Shelf:
        <select
          aria-label="The book on Shelf"
          className="rounded-control border border-rule bg-white px-3 py-1.5 text-sm"
          value={form.bookId}
          disabled={!choices?.length}
          onChange={(event) => setForm({ ...form, bookId: event.target.value })}
        >
          <option value="">Choose a book</option>
          {choices?.map((book) => (
            <option key={book.id} value={book.id}>
              {book.title}
            </option>
          ))}
        </select>
      </label>
      {choices?.length === 0 && <p className={hintClass}>You don’t publish any books on Shelf yet, so this is a new book.</p>}
      {suggested && form.bookId === '' && (
        <p className="mt-3 rounded-control bg-lime/60 px-4 py-3 text-xs leading-relaxed">
          Shelf already has <span className="font-medium">{suggested.title}</span>. Is this its text?{' '}
          <button
            type="button"
            className="cursor-pointer font-medium underline underline-offset-2"
            onClick={() => setForm({ ...form, bookId: suggested.id })}
          >
            Yes, add it to that book
          </button>
        </p>
      )}
    </fieldset>
  )
}

// What's happening with it, at the top of the page.
const StatusMessage = ({ upload, isUploader }) => {
  if (upload.status === 'submitted') {
    return (
      <p className="rounded-control bg-lime/60 px-5 py-4 text-sm leading-relaxed">
        {isUploader
          ? `Sent for review on ${formatDate(upload.submittedAt)}. An admin will publish it or say what to change. You’ll see their answer here.`
          : `${upload.uploader.name} sent this for review on ${formatDate(upload.submittedAt)}. Check it, correct anything small, then publish it or reject it with a reason.`}
      </p>
    )
  }
  if (upload.status === 'rejected') {
    return (
      <p className="rounded-control bg-mist px-5 py-4 text-sm leading-relaxed">
        <span className="text-rust">
          Rejected{upload.decidedBy && ` by ${upload.decidedBy.name}`} on {formatDate(upload.decidedAt)}: “{upload.reason}”
        </span>{' '}
        {isUploader && 'Correct it below, then send it again.'}
      </p>
    )
  }
  if (upload.status === 'published') {
    return (
      <p className="rounded-control bg-sage px-5 py-4 text-sm leading-relaxed">
        Published on {formatDate(upload.decidedAt)}
        {upload.decidedBy && ` by ${upload.decidedBy.name}`}.{' '}
        <Link to={`/books/${upload.book.id}/read`} className="font-medium underline underline-offset-2">
          Read {upload.book.title} →
        </Link>
      </p>
    )
  }
  return null
}

// The review page itself, for one upload. Keeps the latest copy from the API, and the form's copy.
const UploadReview = ({ initial }) => {
  const { user, setUser } = useAuth()
  const navigate = useNavigate()
  const { data: genres } = useApi('/api/genres')
  const [upload, setUpload] = useState(initial)
  const [saved, setSaved] = useState(() => formFrom(initial))
  const [form, setForm] = useState(saved)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [isRejecting, setIsRejecting] = useState(false)

  const { status } = upload
  const isUploader = upload.uploader.id === user.id
  const isOpen = status === 'draft' || status === 'rejected'
  // The same rules as the API (backend uploads.py and the routers).
  const canEdit = (isUploader && isOpen) || (user.isAdmin && status !== 'published')
  const canSubmit = isUploader && !user.isAdmin && isOpen
  const canPublish = user.isAdmin && (status === 'submitted' || (isUploader && isOpen))
  const canReject = user.isAdmin && status === 'submitted'
  const canDiscard = isUploader && isOpen
  const isDirty = JSON.stringify(form) !== JSON.stringify(saved)
  const isNewBook = form.bookId === ''
  const path = `/api/uploads/${upload.id}`

  // The API's answer after a change: show it, and start the form again from it.
  const show = (latest) => {
    setUpload(latest)
    const fresh = formFrom(latest)
    setSaved(fresh)
    setForm(fresh)
  }

  // One action at a time; unsaved changes are saved first. The API's message if anything fails.
  const run = async (label, action, done) => {
    setBusy(label)
    setError('')
    setMessage('')
    try {
      if (isDirty && canEdit) show(await sendJson('PATCH', path, patchFrom(form)))
      if (action) show(await action())
      setMessage(done)
      return true
    } catch (error) {
      if (error.status === 401) setUser(null)
      setError(error.message)
      return false
    } finally {
      setBusy('')
    }
  }

  const publish = () => {
    const what = isNewBook ? `${form.title || 'this book'} as a new book` : `this text in place of ${upload.book?.title ?? 'the book'}’s`
    if (window.confirm(`Publish ${what}? Readers can read it straight away.`)) {
      run('publish', () => sendJson('POST', `/api/admin/uploads/${upload.id}/publish`), 'Published. It’s on Shelf now.')
    }
  }

  const reject = async (event) => {
    event.preventDefault()
    const reason = new FormData(event.currentTarget).get('reason').trim()
    if (!reason) {
      setError('Say why, so they know what to change.')
      return
    }
    const ok = await run('reject', () => sendJson('POST', `/api/admin/uploads/${upload.id}/reject`, { reason }), 'Rejected. They’ll see your reason.')
    if (ok) setIsRejecting(false)
  }

  const discard = async () => {
    if (!window.confirm('Discard this upload? The EPUB you uploaded is deleted too.')) return
    setBusy('discard')
    try {
      await sendJson('DELETE', path)
      navigate(uploadsHome(user))
    } catch (error) {
      if (error.status === 401) setUser(null)
      setError(error.message)
      setBusy('')
    }
  }

  const field = (name) => ({
    value: form[name],
    disabled: !canEdit,
    onChange: (event) => setForm({ ...form, [name]: event.target.value }),
  })
  const ebookYear = upload.details.ebookDate?.slice(0, 4)

  return (
    <Container className="pt-8 pb-10">
      <Link to={uploadsHome(user)} className="text-sm text-muted hover:text-forest">
        ← Back to {user.isAdmin && !isUploader ? 'the review list' : 'your uploads'}
      </Link>

      <div className="mt-8 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="text-[10px] font-bold text-muted">UPLOAD</p>
          <h1 className="mt-2.5 font-serif text-[36px] leading-tight text-balance sm:text-[46px]">{upload.details.title ?? upload.originalName}</h1>
          <p className="mt-2 text-sm text-muted">
            From <span className="break-all">{upload.originalName}</span> · uploaded {formatDate(upload.createdAt)}
            {!isUploader && ` by ${upload.uploader.name}`}
          </p>
        </div>
        <StatusBadge status={status} />
      </div>

      <div className="mt-6 max-w-4xl">
        <StatusMessage upload={upload} isUploader={isUploader} />
      </div>

      <div className="mt-10 grid max-w-5xl gap-10 lg:grid-cols-[180px_1fr] lg:gap-14">
        {/* The cover read from the EPUB, if it had one. */}
        <div>
          {upload.coverUrl ? (
            <>
              <img src={upload.coverUrl} alt={`The EPUB’s cover for ${upload.details.title ?? 'this book'}`} className="aspect-[195/245] w-[180px] rounded-cover object-cover" />
              <label className="mt-3 flex items-start gap-2 text-xs leading-snug">
                <input
                  type="checkbox"
                  className="mt-0.5 accent-forest"
                  checked={form.useCover}
                  disabled={!canEdit}
                  onChange={(event) => setForm({ ...form, useCover: event.target.checked })}
                />
                {isNewBook ? 'Use it as the book’s cover. Otherwise Shelf draws one.' : 'Use it in place of the book’s cover.'}
              </label>
            </>
          ) : (
            <p className="rounded-control bg-mist px-4 py-6 text-center text-xs leading-relaxed text-muted">No cover image in the EPUB. Shelf draws one.</p>
          )}
        </div>

        <div className="flex flex-col gap-6">
          <BookChoice upload={upload} form={form} setForm={setForm} canEdit={canEdit} />

          {isNewBook ? (
            <div className="grid gap-x-6 gap-y-5 sm:grid-cols-2">
              <label className="sm:col-span-2">
                <span className={labelClass}>Title</span>
                <input type="text" maxLength={200} className={inputClass} {...field('title')} />
              </label>
              <label className="sm:col-span-2">
                <span className={labelClass}>Author</span>
                <input type="text" maxLength={200} className={inputClass} {...field('author')} />
              </label>
              <label>
                <span className={labelClass}>First published</span>
                <input type="number" min={1000} max={THIS_YEAR} placeholder="Like 1865" className={inputClass} {...field('year')} />
                <p className={hintClass}>
                  The year the book first came out.
                  {ebookYear && ` The EPUB’s own date (${ebookYear}) is when the ebook was made.`}
                </p>
              </label>
              <label>
                <span className={labelClass}>Genre</span>
                <select className={inputClass} {...field('genre')}>
                  <option value="">Choose a genre</option>
                  {genres?.map((genre) => (
                    <option key={genre.slug} value={genre.slug}>
                      {genre.label}
                    </option>
                  ))}
                </select>
                {upload.details.subjects.length > 0 && <p className={hintClass}>The EPUB’s subjects: {upload.details.subjects.join('; ')}</p>}
              </label>
            </div>
          ) : (
            <p className={hintClass}>Its title, author, year and genre stay as Shelf has them. Only its text (and, if you like, description and cover) change.</p>
          )}

          <label>
            <span className={labelClass}>Description</span>
            <textarea rows={4} maxLength={3000} className={`${inputClass} leading-relaxed`} {...field('description')} />
            <p className={hintClass}>Shown on the book’s page.</p>
          </label>
          <label className="max-w-xs">
            <span className={labelClass}>Language</span>
            <input type="text" maxLength={35} placeholder="Like en-GB" className={inputClass} {...field('language')} />
          </label>
          {upload.details.identifier && <p className={hintClass}>The EPUB’s identifier: {upload.details.identifier}</p>}

          {upload.warnings.length > 0 && (
            <div className="rounded-control bg-mist px-5 py-4">
              <p className="text-xs font-bold">Good to know</p>
              <ul className="mt-2 flex list-disc flex-col gap-1 pl-4 text-xs leading-relaxed text-muted">
                {upload.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>

      <div className="mt-14 max-w-5xl">
        <ChapterChecklist
          uploadId={upload.id}
          chapters={upload.chapters}
          value={form.chapters}
          onChange={(chapters) => setForm({ ...form, chapters })}
          canEdit={canEdit}
        />
      </div>

      {/* The actions, kept at the bottom of the screen so they're near even with 100 chapters. */}
      {/* Also kept while it has something to say ("Sent."), after the last action is used up. */}
      {(canEdit || canDiscard || canPublish || message) && (
        <div className="sticky bottom-0 z-10 mt-10 border-t border-rule bg-paper py-5">
          <div className="max-w-5xl">
            {upload.problems.length > 0 && !isDirty && (canSubmit || canPublish) && (
              <p className="mb-3 text-xs leading-relaxed text-rust">Before it can go on Shelf: {upload.problems.join(' ')}</p>
            )}
            {isRejecting ? (
              <form onSubmit={reject} className="flex flex-col gap-3">
                <label htmlFor="reason" className="text-xs font-medium">
                  Why not? {upload.uploader.name} will see this.
                </label>
                <textarea id="reason" name="reason" rows={2} maxLength={500} autoFocus className={inputClass} />
                <div className="flex flex-wrap items-center gap-4">
                  <Button type="submit" size="small" disabled={Boolean(busy)} className={disabledLook}>
                    {busy === 'reject' ? 'Rejecting…' : 'Reject upload'}
                  </Button>
                  <button type="button" className="cursor-pointer text-xs text-muted hover:text-forest" onClick={() => setIsRejecting(false)}>
                    Cancel
                  </button>
                </div>
              </form>
            ) : (
              <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
                {canSubmit && (
                  <Button size="small" disabled={Boolean(busy)} className={disabledLook} onClick={() => run('submit', () => sendJson('POST', `${path}/submit`), 'Sent. An admin will review it.')}>
                    {busy === 'submit' ? 'Sending…' : 'Send for review'}
                  </Button>
                )}
                {canPublish && (
                  <Button size="small" disabled={Boolean(busy)} className={disabledLook} onClick={publish}>
                    {busy === 'publish' ? 'Publishing…' : 'Publish'}
                  </Button>
                )}
                {canEdit && (
                  <Button size="small" variant="accent" disabled={Boolean(busy) || !isDirty} className="disabled:cursor-default disabled:opacity-50" onClick={() => run('save', null, 'Saved.')}>
                    {busy === 'save' ? 'Saving…' : isDirty ? 'Save changes' : 'Saved'}
                  </Button>
                )}
                {canReject && (
                  <button type="button" className="cursor-pointer text-xs text-muted hover:text-rust" disabled={Boolean(busy)} onClick={() => setIsRejecting(true)}>
                    Reject
                  </button>
                )}
                {canDiscard && (
                  <button type="button" className="cursor-pointer text-xs text-muted hover:text-rust disabled:cursor-wait" disabled={Boolean(busy)} onClick={discard}>
                    {busy === 'discard' ? 'Discarding…' : 'Discard'}
                  </button>
                )}
                <p aria-live="polite" className="text-xs font-medium text-forest empty:hidden">
                  {message}
                </p>
              </div>
            )}
            {error && (
              <p role="alert" className="mt-3 rounded-control bg-mist px-4 py-3 text-xs leading-relaxed text-rust">
                {error}
              </p>
            )}
          </div>
        </div>
      )}
    </Container>
  )
}

// /uploads/:uploadId: check what was read from an EPUB, correct it, and send it on.
const ReviewUploadPage = () => {
  const { uploadId } = useParams()
  const { user } = useAuth()
  const { data: upload, error } = useApi(`/api/uploads/${encodeURIComponent(uploadId)}`)

  if (user === undefined || (!upload && !error && user)) {
    return (
      <Container className="pb-10">
        <LibraryStatus loadingText="Opening the upload…" />
      </Container>
    )
  }
  if (!mayUpload(user)) return <UploaderNotice user={user} here={`/uploads/${uploadId}`} />
  if (error?.status === 404 || error?.status === 422) {
    return (
      <Notice label="UPLOAD" title="We couldn’t find that upload." text="It may have been discarded, or it’s someone else’s.">
        <Button to={uploadsHome(user)}>Back to your uploads</Button>
      </Notice>
    )
  }
  if (error) {
    return (
      <Container className="pb-10">
        <LibraryStatus error={error} />
      </Container>
    )
  }
  // key: another upload starts the form afresh.
  return <UploadReview key={upload.id} initial={upload} />
}

export default ReviewUploadPage
