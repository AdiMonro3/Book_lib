/**
 * Small helpers for the reading companion: where the reader is, its streamed answers, and citations.
 */
import { paragraphsOf } from './reading'

/**
 * The spoiler line: the last paragraph whose end is on the page (or already above it), 0 being the
 * first. A paragraph only counts once you can see its end, so a letter that's pages long doesn't
 * count while you're still reading it. -1: no paragraph of this chapter is finished yet.
 */
export const lastReadParagraph = (textElement, pageElement) => {
  if (!textElement || !pageElement) return -1
  const bottom = pageElement.getBoundingClientRect().bottom
  let last = -1
  paragraphsOf(textElement).forEach((paragraph, index) => {
    if (paragraph.getBoundingClientRect().bottom <= bottom + 1) last = index
  })
  return last
}

/** One server-sent event ("event: text\ndata: {…}") → { name: 'text', data: {…} }. */
export const parseEvent = (block) => {
  let name = 'message'
  let data = ''
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) name = line.slice(6).trim()
    else if (line.startsWith('data:')) data += line.slice(5).trim()
  }
  return { name, data: data ? JSON.parse(data) : null }
}

/**
 * An answer's text, cut where it cites passages: "It was the Hatter [2]." →
 * ['It was the Hatter ', { numbers: [2] }, '.']. "[1, 3]" cites two.
 */
export const withCitations = (text) =>
  text
    // A space before a citation goes with it: "answer [1]" reads "answer¹".
    .split(/\s*(\[\d+(?:\s*,\s*\d+)*\])/)
    .filter((piece) => piece !== '')
    .map((piece) => (/^\[[\d,\s]+\]$/.test(piece) ? { numbers: piece.slice(1, -1).split(',').map(Number) } : piece))

/** Every passage number an answer cites, once each, in order. */
export const citedNumbers = (text) => [
  ...new Set(withCitations(text).flatMap((piece) => (typeof piece === 'string' ? [] : piece.numbers))),
]

/** Whole days from then until now. */
export const daysSince = (isoDate, now = Date.now()) => Math.floor((now - new Date(isoDate).getTime()) / 86_400_000)
