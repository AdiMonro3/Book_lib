import { useEffect, useRef, useState } from 'react'
import { keepLocalPlace, paragraphsOf } from '../lib/reading'

// How long to wait after you stop moving before saving your place to your account.
const SAVE_AFTER_MS = 2000

const sendPlace = (bookId, place, keepalive = false) =>
  fetch(`/api/me/reading/${encodeURIComponent(bookId)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(place),
    // keepalive: the browser still sends it while the page is closing.
    keepalive,
  }).catch(() => {
    // Offline, or the API is down: the place is still in this browser.
  })

/**
 * Follows which paragraph is at the top of the page as you read, and how far down the chapter you are.
 * Your place is saved in this browser straight away, and to your account (when logged in) once you pause,
 * and again as the page closes.
 *
 *   textRef    the element holding the chapter's paragraphs
 *   pageRef    the framed page that scrolls: a paragraph above its top edge has been read
 *   isReady    false until the chapter is on screen, so the place isn't saved while it loads.
 *              (The page scrolls it into place in a layout effect, which runs before these effects.)
 *
 * Returns { paragraph, fraction }: fraction is 0 at the top of the chapter and 1 at the end.
 */
const useReadingPlace = ({ bookId, chapter, textRef, pageRef, isReady, isLoggedIn }) => {
  // Which chapter it was measured in, so a place from the last chapter is never saved for this one.
  const [place, setPlace] = useState({ chapter, paragraph: 0, fraction: 0 })
  // The place waiting to be sent to the account, if there is one.
  const unsent = useRef(null)

  // Watch the page scroll. requestAnimationFrame: work it out at most once per frame.
  useEffect(() => {
    const page = pageRef.current
    if (!isReady || !page) return
    let frame = 0

    const measure = () => {
      frame = 0
      // The chapter isn't on the page (a message is shown instead): nothing to follow.
      if (!textRef.current) return
      const top = page.getBoundingClientRect().top
      const paragraphs = paragraphsOf(textRef.current)
      // The first paragraph that still shows below the page's top edge is the one you're reading.
      let paragraph = paragraphs.findIndex((element) => element.getBoundingClientRect().bottom > top + 1)
      if (paragraph === -1) paragraph = Math.max(0, paragraphs.length - 1)
      const scrollable = page.scrollHeight - page.clientHeight
      const fraction = scrollable > 0 ? Math.min(1, Math.max(0, page.scrollTop / scrollable)) : 1
      setPlace((old) =>
        old.chapter === chapter && old.paragraph === paragraph && Math.abs(old.fraction - fraction) < 0.002
          ? old
          : { chapter, paragraph, fraction },
      )
    }

    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(measure)
    }

    measure()
    page.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    return () => {
      cancelAnimationFrame(frame)
      page.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
    }
  }, [isReady, chapter, textRef, pageRef])

  const isMeasured = isReady && place.chapter === chapter

  // Save the place whenever the paragraph changes.
  useEffect(() => {
    if (!isMeasured) return
    const current = { chapter, paragraph: place.paragraph }
    keepLocalPlace(bookId, current)
    if (!isLoggedIn) return

    unsent.current = current
    const timer = setTimeout(() => {
      sendPlace(bookId, current)
      unsent.current = null
    }, SAVE_AFTER_MS)
    return () => clearTimeout(timer)
  }, [bookId, chapter, place.paragraph, isMeasured, isLoggedIn])

  // Leaving: send what hasn't been sent yet. When the tab is hidden or closed, and when this
  // chapter is left for another (the cleanup).
  useEffect(() => {
    const flush = () => {
      if (unsent.current) {
        sendPlace(bookId, unsent.current, true)
        unsent.current = null
      }
    }
    const onHide = () => {
      if (document.visibilityState === 'hidden') flush()
    }
    document.addEventListener('visibilitychange', onHide)
    window.addEventListener('pagehide', flush)
    return () => {
      document.removeEventListener('visibilitychange', onHide)
      window.removeEventListener('pagehide', flush)
      flush()
    }
  }, [bookId, chapter])

  return isMeasured ? place : { chapter, paragraph: 0, fraction: 0 }
}

export default useReadingPlace
