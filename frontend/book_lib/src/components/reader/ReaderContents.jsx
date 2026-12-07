import { useEffect, useRef } from 'react'
import { Link } from 'react-router'
import { chapterName, readerPath } from '../../lib/reading'

// "01", "02"... "135": at least two digits, like the Figma design.
const number = (position) => String(position).padStart(2, '0')

// The left column's top half: CONTENTS, the book, and every chapter, the current one highlighted.
// A part's name ("Part I") goes above its first chapter. onChoose runs when a chapter is picked.
// In the wide layout the list scrolls on its own (a long book has 138 chapters), so the settings
// below it stay in view, and the current chapter is scrolled into sight.
const ReaderContents = ({ book, chapters, current, onChoose, idPrefix = 'contents' }) => {
  const listRef = useRef(null)

  useEffect(() => {
    const list = listRef.current
    const link = list?.querySelector('[aria-current=page]')
    // Only when the list scrolls (the wide layout) and the chapter is out of sight.
    if (!link || list.scrollHeight <= list.clientHeight) return
    if (link.offsetTop < list.scrollTop || link.offsetTop > list.scrollTop + list.clientHeight - link.offsetHeight) {
      list.scrollTop = link.offsetTop - list.clientHeight / 2
    }
  }, [current])

  return (
    <nav aria-labelledby={`${idPrefix}-heading`} className="flex min-h-0 flex-col">
      <h2 id={`${idPrefix}-heading`} className="text-[11px] font-bold text-(--reader-muted)">
        CONTENTS
      </h2>
      <p className="mt-[22px] font-serif text-[23px] leading-[1.3] text-(--reader-ink)">{book.title}</p>
      <p className="mt-2 text-[13px] text-(--reader-muted)">{book.author}</p>
      <div className="mt-[26px] h-px w-[244px] max-w-full shrink-0 bg-(--reader-rule)" />

      <ol ref={listRef} className="relative -mx-2.5 mt-[22px] flex min-h-0 flex-col gap-1 overflow-y-auto">
        {chapters.map((chapter, index) => {
          const isCurrent = chapter.position === current
          const startsPart = chapter.part && chapter.part !== chapters[index - 1]?.part
          return (
            <li key={chapter.position}>
              {startsPart && (
                <p className="mt-3 mb-1 px-2.5 text-[9px] font-bold tracking-wide text-(--reader-muted) uppercase">
                  {chapter.part}
                </p>
              )}
              <Link
                to={readerPath(book.id, chapter.position)}
                aria-current={isCurrent ? 'page' : undefined}
                className={`flex min-h-9 items-baseline gap-[17px] rounded-[4px] px-2.5 py-[9px] text-[11px] leading-snug ${
                  isCurrent
                    ? 'bg-(--reader-current) font-medium text-(--reader-ink)'
                    : 'text-(--reader-muted) hover:text-(--reader-ink)'
                }`}
                onClick={onChoose}
              >
                <span className="w-2.5 shrink-0 text-[10px] font-normal tabular-nums">{number(chapter.position)}</span>
                <span>{chapterName(chapter)}</span>
              </Link>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}

export default ReaderContents
