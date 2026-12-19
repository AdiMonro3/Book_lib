import { useState } from 'react'
import useApi from '../../hooks/useApi'
import LoreCard from './LoreCard'
import LoreMap, { KindMark } from './LoreMap'
import Problem from './Problem'

const KIND_NAMES = { person: 'People', place: 'Places', group: 'Groups', thing: 'Things' }

/**
 * People & places: everyone and everything the reader has met by their place, as a list (grouped,
 * with a search) or a drawn map. Choosing one shows its card.
 */
const LoreTab = ({ bookId, place, onChoose }) => {
  const [view, setView] = useState('map')
  const [query, setQuery] = useState('')
  const [chosen, setChosen] = useState(null)
  const at = `chapter=${place.chapter}&paragraph=${place.paragraph}`
  const { data: lore, error, isLoading } = useApi(`/api/books/${encodeURIComponent(bookId)}/lore?${at}`)

  if (chosen) {
    return <LoreCard bookId={bookId} entryKey={chosen} at={at} onBack={() => setChosen(null)} onOpen={setChosen} onChoose={onChoose} />
  }
  if (error) return <Problem error={error} />
  if (isLoading || !lore) {
    return (
      <p role="status" className="text-[13px] text-(--reader-muted)">
        Finding who you’ve met…
      </p>
    )
  }
  if (lore.entries.length === 0) {
    return <p className="text-[13px] text-(--reader-muted)">Nobody yet. Read on, and the people and places you meet will appear here.</p>
  }

  const wanted = query.trim().toLocaleLowerCase()
  const matches = lore.entries.filter((entry) =>
    [entry.name, ...entry.aliases].some((name) => name.toLocaleLowerCase().includes(wanted)),
  )

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-[12px] text-(--reader-muted)">
          {lore.entries.length} so far · {lore.links.length} {lore.links.length === 1 ? 'link' : 'links'}
        </p>
        <div className="flex rounded-[5px] border border-(--reader-rule) p-0.5" role="group" aria-label="Show as">
          {['map', 'list'].map((option) => (
            <button
              key={option}
              type="button"
              aria-pressed={view === option}
              className={`cursor-pointer rounded-[3px] px-3 py-1 text-[11px] ${view === option ? 'bg-(--reader-current) text-(--reader-ink)' : 'text-(--reader-muted)'}`}
              onClick={() => setView(option)}
            >
              {option === 'map' ? 'Map' : 'List'}
            </button>
          ))}
        </div>
      </div>

      {view === 'map' ? (
        <LoreMap lore={lore} onOpen={setChosen} />
      ) : (
        <>
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Find someone"
            aria-label="Find someone"
            className="rounded-[5px] border border-(--reader-rule) bg-(--reader-page) px-3 py-2 text-[13px] text-(--reader-ink) outline-none placeholder:text-(--reader-muted) focus:border-(--reader-muted)"
          />
          {matches.length === 0 && <p className="text-[13px] text-(--reader-muted)">Nobody you’ve met is called that.</p>}
          {Object.entries(KIND_NAMES).map(([kind, heading]) => {
            const ofKind = matches.filter((entry) => entry.kind === kind)
            if (ofKind.length === 0) return null
            return (
              <section key={kind} aria-label={heading}>
                <h3 className="text-[9px] font-bold text-(--reader-muted) uppercase">{heading}</h3>
                <ul className="mt-2 flex flex-col">
                  {ofKind.map((entry) => (
                    <li key={entry.key}>
                      <button
                        type="button"
                        className="flex w-full cursor-pointer items-baseline gap-2 rounded-[4px] px-2 py-1.5 text-left hover:bg-(--reader-current)"
                        onClick={() => setChosen(entry.key)}
                      >
                        <KindMark kind={entry.kind} />
                        <span className="text-[14px] text-(--reader-ink)">{entry.name}</span>
                        {entry.aliases.length > 0 && <span className="truncate text-[11px] text-(--reader-muted)">also {entry.aliases.join(', ')}</span>}
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            )
          })}
        </>
      )}
    </div>
  )
}

export default LoreTab
