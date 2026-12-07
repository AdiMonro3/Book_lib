import { useState } from 'react'
import useApi from '../../hooks/useApi'

// One chapter's text, fetched when its Preview is opened, in the reading room's Paper theme.
const ChapterPreview = ({ uploadId, position }) => {
  const { data: chapter, error } = useApi(`/api/uploads/${uploadId}/chapters/${position}`)

  if (error) return <p className="px-5 py-4 text-xs text-rust">{error.message}</p>
  if (!chapter) return <p className="px-5 py-4 text-xs text-muted">Opening the chapter…</p>
  return (
    <div
      className="reader-paper reader-text max-h-96 overflow-y-auto px-6 py-5 text-[15px]"
      // The API's chapter text: plain tags only, made safe by the backend (epub_text.py).
      dangerouslySetInnerHTML={{ __html: chapter.html }}
    />
  )
}

// The chapters found in an upload: tick the ones to keep, correct their titles, preview their text.
//   chapters  from the API: { position, label, title, part, words }
//   value     the form's copy: [{ include, title }], one for each chapter
//   onChange  gets a new copy of value after each change
const ChapterChecklist = ({ uploadId, chapters, value, onChange, canEdit }) => {
  const [openPosition, setOpenPosition] = useState(null)

  const ticked = chapters.filter((_, index) => value[index].include)
  const words = ticked.reduce((total, chapter) => total + chapter.words, 0)

  const change = (index, changes) => onChange(value.map((item, i) => (i === index ? { ...item, ...changes } : item)))
  const tickAll = (include) => onChange(value.map((item) => ({ ...item, include })))

  return (
    <section aria-labelledby="chapters-heading">
      <div className="flex flex-wrap items-baseline gap-x-6 gap-y-2 border-b border-rule pb-4">
        <h2 id="chapters-heading" className="font-serif text-[28px] leading-tight">
          Chapters
        </h2>
        <p className="text-xs text-muted">
          {ticked.length} of {chapters.length} ticked · {words.toLocaleString('en-GB')} words
        </p>
        {canEdit && (
          <div className="flex gap-5 sm:ml-auto">
            <button type="button" className="cursor-pointer text-xs text-muted hover:text-forest" onClick={() => tickAll(true)}>
              Tick all
            </button>
            <button type="button" className="cursor-pointer text-xs text-muted hover:text-forest" onClick={() => tickAll(false)}>
              Untick all
            </button>
          </div>
        )}
      </div>
      <p className="mt-3 text-xs leading-relaxed text-muted">
        Ticked chapters become the book, in this order. Extras like a dedication start unticked; title pages, licences
        and notes were already left out.
      </p>

      <ol className="mt-4 divide-y divide-rule border-b border-rule">
        {chapters.map((chapter, index) => {
          const item = value[index]
          const isOpen = openPosition === chapter.position
          const startsPart = chapter.part && chapter.part !== chapters[index - 1]?.part
          return (
            <li key={chapter.position}>
              {startsPart && <p className="pt-4 text-[10px] font-bold tracking-wide text-muted uppercase">{chapter.part}</p>}
              <div className={`flex flex-wrap items-center gap-x-4 gap-y-2 py-3 ${item.include ? '' : 'opacity-60'}`}>
                <input
                  type="checkbox"
                  aria-label={`Keep ${chapter.title ?? chapter.label ?? `chapter ${chapter.position}`}`}
                  className="size-4 accent-forest"
                  checked={item.include}
                  disabled={!canEdit}
                  onChange={(event) => change(index, { include: event.target.checked })}
                />
                <span className="w-7 text-[11px] text-muted tabular-nums">{String(chapter.position).padStart(2, '0')}</span>
                {chapter.label && <span className="text-sm text-muted">{chapter.label}</span>}
                {canEdit ? (
                  <input
                    type="text"
                    aria-label={`Title of ${chapter.label ?? `chapter ${chapter.position}`}`}
                    placeholder={chapter.label ? 'No title' : 'Title'}
                    maxLength={200}
                    className="min-w-0 flex-1 rounded-control border border-transparent bg-transparent px-2 py-1 text-sm hover:border-rule focus:border-forest focus:bg-white focus:outline-none"
                    value={item.title}
                    onChange={(event) => change(index, { title: event.target.value })}
                  />
                ) : (
                  <span className="min-w-0 flex-1 text-sm">{item.title}</span>
                )}
                <span className="text-xs text-muted tabular-nums">{chapter.words.toLocaleString('en-GB')} words</span>
                <button
                  type="button"
                  aria-expanded={isOpen}
                  className="cursor-pointer text-xs font-medium hover:underline"
                  onClick={() => setOpenPosition(isOpen ? null : chapter.position)}
                >
                  {isOpen ? 'Close' : 'Preview'}
                </button>
              </div>
              {isOpen && (
                <div className="mb-4 rounded-control border border-rule">
                  <ChapterPreview uploadId={uploadId} position={chapter.position} />
                </div>
              )}
            </li>
          )
        })}
      </ol>
    </section>
  )
}

export default ChapterChecklist
