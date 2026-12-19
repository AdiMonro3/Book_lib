import { useRef, useState } from 'react'
import { lastReadParagraph } from '../lib/companion'
import useStream from './useStream'

/**
 * The reading companion's panel, for one chapter of the reader: whether it's open, which tab, the
 * reader's place when it opened, and the two answers it can stream (a recap, and an answer).
 *
 *   textRef, pageRef   the chapter's paragraphs, and the framed page that scrolls
 *
 * open(tab) works out the place from what's on the page right then: nothing after it is used.
 * open('recap', { recapNow: true }) also starts "Where was I?" straight away.
 */
const useCompanion = ({ bookId, chapter, textRef, pageRef }) => {
  const dialogRef = useRef(null)
  const [tab, setTab] = useState('recap')
  const [place, setPlace] = useState(null)
  const recap = useStream()
  const answer = useStream()
  const base = `/api/books/${encodeURIComponent(bookId)}`

  const startRecap = (at) => recap.start(`${base}/recap`, at)
  const ask = (question) => answer.start(`${base}/ask`, { question, ...place })

  const open = (which = tab, { recapNow = false } = {}) => {
    const here = { chapter, paragraph: lastReadParagraph(textRef.current, pageRef.current) }
    setPlace(here)
    setTab(which)
    dialogRef.current?.showModal()
    if (recapNow) startRecap(here)
  }

  const close = () => dialogRef.current?.close()

  return { dialogRef, bookId, tab, setTab, place, recap, answer, open, close, ask, startRecap: () => startRecap(place) }
}

export default useCompanion
