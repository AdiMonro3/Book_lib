import { Link } from 'react-router'
import { citedNumbers, withCitations } from '../../lib/companion'
import { readerPath } from '../../lib/reading'

// Where a source is: "Ch. 3, ¶12–15".
const placeOf = (source) =>
  `Ch. ${source.chapter}, ¶${source.firstParagraph + 1}${source.lastParagraph > source.firstParagraph ? `–${source.lastParagraph + 1}` : ''}`

/**
 * The companion's answer as it streams in. Its citations ("[2]") become links to the passage they
 * came from, and the passages it cited are listed underneath. Choosing one closes the panel
 * (onChoose) and opens the reader there. The text is shown as text, never as HTML.
 */
const Answer = ({ bookId, stream, onChoose }) => {
  const { text, sources, status } = stream
  const byNumber = new Map(sources.map((source) => [source.n, source]))
  const cited = citedNumbers(text)
    .map((number) => byNumber.get(number))
    .filter(Boolean)

  return (
    <div>
      <p className="text-[15px] leading-relaxed whitespace-pre-line text-(--reader-text)" aria-live="polite" aria-busy={status === 'streaming'}>
        {withCitations(text).map((piece, index) =>
          typeof piece === 'string' ? (
            piece
          ) : (
            <sup key={index}>
              {piece.numbers.map((number) => {
                const source = byNumber.get(number)
                return source ? (
                  <Link
                    key={number}
                    to={readerPath(bookId, source.chapter, source.firstParagraph)}
                    onClick={onChoose}
                    className="mx-px rounded-sm px-0.5 text-[10px] font-bold text-(--reader-ink) underline decoration-(--reader-rule) underline-offset-2 hover:decoration-(--reader-ink)"
                    aria-label={`Source ${number}: ${placeOf(source)}`}
                  >
                    {number}
                  </Link>
                ) : null
              })}
            </sup>
          ),
        )}
        {status === 'streaming' && <span className="ml-0.5 inline-block h-3.5 w-1.5 animate-pulse bg-(--reader-muted) align-middle motion-reduce:animate-none" />}
      </p>

      {status === 'done' && cited.length > 0 && (
        <section aria-label="From the book" className="mt-5 border-t border-(--reader-rule) pt-4">
          <h3 className="text-[9px] font-bold text-(--reader-muted)">FROM THE BOOK</h3>
          <ol className="mt-2 flex flex-col gap-1.5">
            {cited.map((source) => (
              <li key={source.n} className="text-[12px]">
                <Link
                  to={readerPath(bookId, source.chapter, source.firstParagraph)}
                  onClick={onChoose}
                  className="text-(--reader-muted) hover:text-(--reader-ink)"
                >
                  <span className="font-bold text-(--reader-ink)">{source.n}</span> · {placeOf(source)} · {source.chapterName}
                </Link>
              </li>
            ))}
          </ol>
        </section>
      )}
    </div>
  )
}

export default Answer
