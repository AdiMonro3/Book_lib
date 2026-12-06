import { useState } from 'react'

// Every cover has the same shape, 195 × 245, and fills the width it's given, up to its maximum.
const SHAPE = 'aspect-[195/245] w-full rounded-cover'

// Turns a Figma pixel number into a size that scales with the cover.
// The cover is 195px wide in Figma, so at full size u(10) is exactly 10px.
const u = (px) => `${(px / 195) * 100}cqw`

const GeneratedCover = ({ book, className }) => {
  const { bg, ink, lines, titleSize = 25 } = book.cover

  return (
    <div className={`${SHAPE} ${className} @container relative overflow-hidden`} style={{ backgroundColor: bg, color: ink }}>
      {/* SPINE: a faint stripe near the left edge */}
      <div className="absolute inset-y-0 bg-current opacity-20" style={{ left: u(6), width: u(2) }} />

      {/* INSET RULE: a thin frame 15px inside every edge */}
      <div className="absolute border opacity-55" style={{ inset: u(15) }} />

      {/* LABEL */}
      <p className="absolute tracking-[0.3em]" style={{ left: u(25), top: u(28), fontSize: u(8) }}>
        SHELF EDITIONS
      </p>

      {/* TITLE: one line per entry in cover.lines */}
      <div
        className="absolute font-serif leading-tight"
        style={{ left: u(24), right: u(20), top: u(65), fontSize: u(titleSize) }}
      >
        {lines.map((line) => (
          <p key={line}>{line}</p>
        ))}
      </div>

      {/* YEAR + AUTHOR */}
      <p className="absolute font-serif italic" style={{ left: u(25), top: u(192), fontSize: u(20) }}>
        {book.year}
      </p>
      <p className="absolute font-medium uppercase" style={{ left: u(25), top: u(219), fontSize: u(8) }}>
        {book.author}
      </p>
    </div>
  )
}

// className sets the biggest it gets: 195px wide on the cards, bigger on a book's own page.
const BookCover = ({ book, className = 'max-w-[195px]' }) => {
  // The uploaded image that failed to load (deleted file, server down, bad link…), if one did.
  // It's the URL rather than true/false, so a new cover (a new URL) gets its own chance.
  const [failedUrl, setFailedUrl] = useState(null)

  if (book.coverUrl && book.coverUrl !== failedUrl) {
    return (
      <img
        src={book.coverUrl}
        alt={`Cover of ${book.title}`}
        loading="lazy"
        className={`${SHAPE} ${className} object-cover`}
        onError={() => setFailedUrl(book.coverUrl)}
      />
    )
  }

  return <GeneratedCover book={book} className={className} />
}

export default BookCover
