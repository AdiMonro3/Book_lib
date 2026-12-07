import { Link } from 'react-router'
import { formatDate } from '../../lib/dates'
import StatusBadge from './StatusBadge'

// When something last happened to an upload, in words.
const dateline = (upload) => {
  if (upload.status === 'submitted') return `Sent ${formatDate(upload.submittedAt)}`
  if (upload.status === 'published') return `Published ${formatDate(upload.decidedAt)}`
  if (upload.status === 'rejected') return `Rejected ${formatDate(upload.decidedAt)}`
  return `Uploaded ${formatDate(upload.createdAt)}`
}

// What the link at the end of each row says.
const ACTIONS = {
  draft: 'Check it',
  submitted: 'View',
  rejected: 'Correct it',
  published: 'View',
}

// EPUB uploads, one per row: the cover, what it is, how it's going, and a link to its review page.
// forAdmin: say who uploaded each one, and "Review" for the ones waiting.
const UploadList = ({ uploads, forAdmin = false }) => {
  return (
    <ul className="divide-y divide-rule border-y border-rule">
      {uploads.map((upload) => (
        <li key={upload.id} className="flex items-start gap-4 py-5">
          <div className="w-[52px] shrink-0">
            {upload.coverUrl ? (
              <img src={upload.coverUrl} alt="" className="aspect-[195/245] w-full rounded-cover bg-mist object-cover" />
            ) : (
              <div className="aspect-[195/245] w-full rounded-cover bg-mist" />
            )}
          </div>
          <div className="min-w-0 flex-1">
            <p className="font-serif text-[20px] leading-tight">{upload.title ?? upload.originalName}</p>
            <p className="mt-1 text-xs text-muted">
              {[
                upload.author,
                `${upload.chapterCount} ${upload.chapterCount === 1 ? 'chapter' : 'chapters'}`,
                upload.book ? `the text of ${upload.book.title}` : 'a new book',
                forAdmin && `from ${upload.uploader.name}`,
              ]
                .filter(Boolean)
                .join(' · ')}
            </p>
            <div className="mt-2 flex flex-wrap items-center gap-3">
              <StatusBadge status={upload.status} />
              <span className="text-xs text-muted">{dateline(upload)}</span>
            </div>
            {upload.status === 'rejected' && upload.reason && (
              <p className="mt-2 text-xs leading-relaxed text-rust">“{upload.reason}”</p>
            )}
          </div>
          <Link
            to={`/uploads/${upload.id}`}
            aria-label={`${ACTIONS[upload.status]}: ${upload.title ?? upload.originalName}`}
            className="shrink-0 self-center text-xs font-medium hover:underline"
          >
            {forAdmin && upload.status === 'submitted' ? 'Review' : ACTIONS[upload.status]} →
          </Link>
        </li>
      ))}
    </ul>
  )
}

export default UploadList
