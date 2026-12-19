import { Link } from 'react-router'
import useApi from '../../hooks/useApi'
import { readerPath } from '../../lib/reading'
import { KindMark } from './LoreMap'

const KIND = { person: 'Person', place: 'Place', group: 'Group', thing: 'Thing' }

/**
 * Everything the reader knows about one entry by their place: its other names, the facts in the
 * order they learned them (each a link to its paragraph), and its links to others.
 */
const LoreCard = ({ bookId, entryKey, at, onBack, onOpen, onChoose }) => {
  const id = encodeURIComponent(bookId)
  const { data: card, error, isLoading } = useApi(`/api/books/${id}/lore/${encodeURIComponent(entryKey)}?${at}`)

  return (
    <article aria-labelledby="lore-card-name" className="flex flex-col gap-5">
      <button type="button" className="cursor-pointer self-start text-[12px] text-(--reader-muted) hover:text-(--reader-ink)" onClick={onBack}>
        ←&nbsp;&nbsp;Everyone
      </button>
      {error && (
        <p role="alert" className="text-[13px]">
          {error.status === 404 ? 'You haven’t met them yet.' : error.message}
        </p>
      )}
      {(isLoading || !card) && !error && (
        <p role="status" className="text-[13px] text-(--reader-muted)">
          Opening the card…
        </p>
      )}
      {card && !isLoading && (
        <>
          <header>
            <p className="flex items-center gap-2 text-[10px] font-bold text-(--reader-muted) uppercase">
              <KindMark kind={card.kind} /> {KIND[card.kind]} · first met in chapter {card.firstChapter}
            </p>
            <h3 id="lore-card-name" className="mt-2 font-serif text-[26px] leading-tight text-(--reader-ink)">
              {card.name}
            </h3>
            {card.aliases.length > 0 && <p className="mt-1 text-[12px] text-(--reader-muted)">Also called {card.aliases.join(', ')}</p>}
          </header>

          {card.facts.length > 0 && (
            <section aria-label="What you know">
              <h4 className="text-[9px] font-bold text-(--reader-muted)">WHAT YOU KNOW</h4>
              <ul className="mt-2 flex flex-col gap-2">
                {card.facts.map((fact, index) => (
                  <li key={index} className="flex items-baseline justify-between gap-3 text-[14px] leading-snug">
                    <span>{fact.text}</span>
                    <Link
                      to={readerPath(bookId, fact.chapter, fact.paragraph)}
                      onClick={onChoose}
                      className="shrink-0 text-[10px] text-(--reader-muted) hover:text-(--reader-ink)"
                      aria-label={`Read it: chapter ${fact.chapter}`}
                    >
                      Ch. {fact.chapter}
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {card.links.length > 0 && (
            <section aria-label="Connections">
              <h4 className="text-[9px] font-bold text-(--reader-muted)">CONNECTIONS</h4>
              <ul className="mt-2 flex flex-col gap-1.5">
                {card.links.map((link, index) => (
                  <li key={index} className="text-[13px]">
                    {link.direction === 'out' ? (
                      <>
                        <span className="text-(--reader-muted)">{link.label} </span>
                        <LinkTo link={link} onOpen={onOpen} />
                      </>
                    ) : (
                      <>
                        <LinkTo link={link} onOpen={onOpen} />
                        <span className="text-(--reader-muted)">
                          {' '}
                          {link.label} {card.name}
                        </span>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </article>
  )
}

const LinkTo = ({ link, onOpen }) => (
  <button type="button" className="cursor-pointer font-medium text-(--reader-ink) underline decoration-(--reader-rule) underline-offset-2 hover:decoration-(--reader-ink)" onClick={() => onOpen(link.key)}>
    {link.name}
  </button>
)

export default LoreCard
