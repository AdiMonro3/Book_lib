import { useRef } from 'react'
import Answer from './Answer'
import LoreTab from './LoreTab'
import Problem from './Problem'

const TABS = [
  { id: 'recap', label: 'Where was I?' },
  { id: 'ask', label: 'Ask' },
  { id: 'lore', label: 'People & places' },
]

const buttonClass =
  'inline-flex h-10 cursor-pointer items-center justify-center rounded-[5px] bg-(--reader-button) px-5 text-xs text-(--reader-button-text) transition-opacity hover:opacity-90 disabled:cursor-wait disabled:opacity-60'

const RecapTab = ({ companion }) => {
  const { recap, place } = companion
  // A recap made for another place (you've read on since) isn't shown.
  const isHere = recap.request?.chapter === place?.chapter && recap.request?.paragraph === place?.paragraph
  const isBusy = isHere && recap.status === 'streaming'

  return (
    <div className="flex flex-col gap-5">
      <p className="text-[13px] text-(--reader-muted)">A short reminder of the story so far, up to the paragraph you’re on.</p>
      {!(isHere && recap.status === 'done') && (
        <button type="button" className={`${buttonClass} self-start`} disabled={isBusy} onClick={companion.startRecap}>
          {isBusy ? 'Remembering…' : 'Where was I?'}
        </button>
      )}
      {isHere && recap.text && <Answer bookId={companion.bookId} stream={recap} onChoose={companion.close} />}
      {isHere && recap.status === 'error' && <Problem error={recap.error} />}
    </div>
  )
}

const AskTab = ({ companion }) => {
  const { answer } = companion
  const inputRef = useRef(null)
  const isBusy = answer.status === 'streaming'

  const submit = (event) => {
    event.preventDefault()
    const question = inputRef.current.value.trim()
    if (question) companion.ask(question)
  }

  return (
    <div className="flex flex-col gap-5">
      <form onSubmit={submit} className="flex flex-col gap-3">
        <label htmlFor="companion-question" className="text-[13px] text-(--reader-muted)">
          Ask about anything you’ve read so far: who someone is, what happened, why.
        </label>
        <textarea
          ref={inputRef}
          id="companion-question"
          rows={2}
          maxLength={500}
          placeholder="Who is the Cheshire Cat?"
          className="resize-none rounded-[5px] border border-(--reader-rule) bg-(--reader-page) px-3 py-2 text-[14px] text-(--reader-ink) outline-none placeholder:text-(--reader-muted) focus:border-(--reader-muted)"
          onKeyDown={(event) => {
            // Enter asks; Shift+Enter makes a new line.
            if (event.key === 'Enter' && !event.shiftKey) submit(event)
          }}
        />
        <button type="submit" className={`${buttonClass} self-start`} disabled={isBusy}>
          {isBusy ? 'Thinking…' : 'Ask'}
        </button>
      </form>
      {answer.request && (
        <div>
          <p className="mb-2 text-[12px] font-medium text-(--reader-muted)">“{answer.request.question}”</p>
          {answer.text && <Answer bookId={companion.bookId} stream={answer} onChoose={companion.close} />}
          {answer.status === 'error' && <Problem error={answer.error} />}
        </div>
      )}
    </div>
  )
}

/**
 * The reading companion, in a panel from the right: "Where was I?", Ask, and People & places.
 * Everything in it uses the book only up to the reader's place when it opened (companion.place).
 */
const CompanionPanel = ({ companion, chapterTitle }) => {
  const { dialogRef, tab, setTab, place } = companion

  // ← and → move between the tabs, as tab lists do.
  const onTabKey = (event) => {
    const index = TABS.findIndex((t) => t.id === tab)
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key]
    if (!step) return
    const next = TABS[(index + step + TABS.length) % TABS.length]
    setTab(next.id)
    document.getElementById(`companion-tab-${next.id}`)?.focus()
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="companion-title"
      className="fixed inset-y-0 right-0 left-auto m-0 h-full max-h-none w-full max-w-[460px] overflow-y-auto bg-(--reader-bg) p-6 text-(--reader-text) backdrop:bg-black/30 sm:p-8"
      onClick={(event) => {
        if (event.target === event.currentTarget) companion.close()
      }}
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 id="companion-title" className="font-serif text-[26px] leading-tight text-(--reader-ink)">
            Reading companion
          </h2>
          {place && (
            <p className="mt-1 text-[11px] text-(--reader-muted)">
              Knows the book up to where you are in {chapterTitle}, and nothing after.
            </p>
          )}
        </div>
        <button type="button" className="cursor-pointer text-xs text-(--reader-muted) hover:text-(--reader-ink)" onClick={companion.close}>
          ✕&nbsp;&nbsp;Close
        </button>
      </div>

      <div role="tablist" aria-label="Companion" className="mt-6 flex gap-1 border-b border-(--reader-rule)" onKeyDown={onTabKey}>
        {TABS.map((t) => (
          <button
            key={t.id}
            id={`companion-tab-${t.id}`}
            type="button"
            role="tab"
            aria-selected={tab === t.id}
            aria-controls="companion-tabpanel"
            tabIndex={tab === t.id ? 0 : -1}
            className={`-mb-px cursor-pointer border-b-2 px-3 py-2 text-[12px] ${
              tab === t.id ? 'border-(--reader-ink) font-medium text-(--reader-ink)' : 'border-transparent text-(--reader-muted) hover:text-(--reader-ink)'
            }`}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div id="companion-tabpanel" role="tabpanel" aria-labelledby={`companion-tab-${tab}`} className="mt-6">
        {tab === 'recap' && <RecapTab companion={companion} />}
        {tab === 'ask' && <AskTab companion={companion} />}
        {tab === 'lore' && place && <LoreTab bookId={companion.bookId} place={place} onChoose={companion.close} />}
      </div>
    </dialog>
  )
}

export default CompanionPanel
