import { Link } from 'react-router'
import { readerPath } from '../../lib/reading'

// The bookmarks you saved in this book, under the settings. Each opens the reader at its paragraph.
const ReaderBookmarks = ({ bookId, bookmarks, onRemove, onChoose, idPrefix = 'reader' }) => {
  if (!bookmarks?.length) return null

  return (
    <section aria-labelledby={`${idPrefix}-bookmarks`}>
      <h2 id={`${idPrefix}-bookmarks`} className="text-[9px] font-bold text-(--reader-muted)">
        YOUR BOOKMARKS
      </h2>
      <ul className="mt-3 flex flex-col gap-3">
        {bookmarks.map((bookmark) => (
          <li key={bookmark.id} className="group flex items-start gap-2">
            <Link
              to={readerPath(bookId, bookmark.chapter, bookmark.paragraph)}
              className="min-w-0 flex-1 text-[11px] leading-snug text-(--reader-muted) hover:text-(--reader-ink)"
              onClick={onChoose}
            >
              <span className="block font-medium text-(--reader-ink)">{bookmark.chapterName}</span>
              <span className="line-clamp-2">{bookmark.excerpt}</span>
            </Link>
            <button
              type="button"
              aria-label={`Remove the bookmark in ${bookmark.chapterName}`}
              className="cursor-pointer px-1 text-sm leading-none text-(--reader-muted) hover:text-(--reader-ink)"
              onClick={() => onRemove(bookmark)}
            >
              ×
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

export default ReaderBookmarks
