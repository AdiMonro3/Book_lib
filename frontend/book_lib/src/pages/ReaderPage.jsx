import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { useAuth } from '../auth/AuthContext'
import CompanionPanel from '../components/companion/CompanionPanel'
import ReaderBookmarks from '../components/reader/ReaderBookmarks'
import ReaderContents from '../components/reader/ReaderContents'
import ReaderSettings from '../components/reader/ReaderSettings'
import useApi from '../hooks/useApi'
import useCompanion from '../hooks/useCompanion'
import useDaysAway from '../hooks/useDaysAway'
import useReaderSettings from '../hooks/useReaderSettings'
import useReadingPlace from '../hooks/useReadingPlace'
import { getJson, sendJson } from '../lib/api'
import { chapterName, localPlace, minutesToRead, paragraphsOf, readerPath } from '../lib/reading'

// The forest button of the design ("Next chapter →"), in the theme's colours.
const buttonClass =
  'inline-flex h-10 shrink-0 items-center justify-center rounded-[5px] bg-(--reader-button) px-5 text-xs text-(--reader-button-text) transition-opacity hover:opacity-90 lg:h-[45px] lg:w-[182px]'

// The small dark button in the bottom bar ("Next chapter →").
const nextClass =
  'inline-flex h-8 shrink-0 items-center justify-center rounded-[5px] bg-(--reader-button) px-4 text-xs text-(--reader-button-text) transition-opacity hover:opacity-90'

// Space left above a paragraph scrolled to the top of the page.
const BREATHING_ROOM = 24

// How far the arrow keys move the page, in pixels: about a line of text.
const LINE = 40

// Away from a book this many days or more, and the reading companion offers a recap.
const NUDGE_DAYS = 3

// Scroll the page so this paragraph sits at its top.
const scrollToParagraph = (paragraph, pageRef) => {
  const page = pageRef.current
  if (!page) return
  page.scrollTop += paragraph.getBoundingClientRect().top - page.getBoundingClientRect().top - BREATHING_ROOM
}

// The bar across the top: the logo, back to the library, the book's title, and (passed in) buttons.
const ReaderBar = ({ title, children }) => {
  return (
    <header className="shrink-0 border-b border-(--reader-rule) bg-(--reader-bg)">
      <div className="relative flex h-16 items-center gap-4 px-5 lg:h-[85px] lg:px-12">
        <Link to="/" className="font-serif text-[26px] text-(--reader-ink) lg:text-[32px]">
          Shelf
        </Link>
        <Link to="/library" className="hidden text-[13px] text-(--reader-muted) hover:text-(--reader-ink) sm:block lg:ml-[52px]">
          ←&nbsp;&nbsp;Back to library
        </Link>
        {title && (
          <p className="absolute left-1/2 hidden max-w-[36%] -translate-x-1/2 truncate text-[11px] font-medium text-(--reader-muted) uppercase md:block">
            {title}
          </p>
        )}
        <div className="ml-auto flex items-center gap-2 sm:gap-3">{children}</div>
      </div>
    </header>
  )
}

// A message in the middle of the reader, for when there's no chapter to show.
const ReaderMessage = ({ title, text, children }) => {
  return (
    <div role="status" className="mx-auto flex max-w-xl flex-col items-center px-6 py-32 text-center">
      <h1 className="font-serif text-[34px] leading-tight text-balance text-(--reader-ink)">{title}</h1>
      {text && <p className="mt-3 text-(--reader-muted)">{text}</p>}
      {children && <div className="mt-8 flex flex-wrap justify-center gap-4">{children}</div>}
    </div>
  )
}

// /books/:bookId/read, without a chapter: open where you stopped (in your account when you're
// logged in, or in this browser), or at the start.
const OpenWhereYouStopped = ({ bookId }) => {
  const { user } = useAuth()
  const navigate = useNavigate()

  useEffect(() => {
    // Still asking who's logged in.
    if (user === undefined) return
    const controller = new AbortController()

    const open = async () => {
      let place = null
      if (user) {
        try {
          place = await getJson(`/api/me/reading/${encodeURIComponent(bookId)}`, controller.signal)
        } catch (error) {
          if (error.name === 'AbortError') return
          // Couldn't ask: this browser's place will do.
        }
      }
      place ??= localPlace(bookId)
      navigate(readerPath(bookId, place?.chapter ?? 1, place?.paragraph ?? 0), { replace: true })
    }

    open()
    return () => controller.abort()
  }, [bookId, user, navigate])

  return (
    <>
      <ReaderBar />
      <ReaderMessage title="Opening the book…" />
    </>
  )
}

// One chapter of a book, as in the Figma frame "Folio — Reading room".
const Reader = ({ bookId, position, settings }) => {
  const { user, setUser } = useAuth()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  // ?p=12: open at the 13th paragraph (a bookmark, or where you stopped).
  const startAt = Math.max(0, Number.parseInt(searchParams.get('p') ?? '', 10) || 0)

  const id = encodeURIComponent(bookId)
  const { data: contents, error: contentsError } = useApi(`/api/books/${id}/chapters`)
  const { data: chapter, error: chapterError, isLoading } = useApi(`/api/books/${id}/chapters/${position}`)

  // The framed page: it holds the chapter, and it's what scrolls (the screen itself doesn't).
  const pageRef = useRef(null)
  const textRef = useRef(null)
  const drawerRef = useRef(null)
  const [bookmarks, setBookmarks] = useState(null)
  const [isSavingBookmark, setIsSavingBookmark] = useState(false)
  const companion = useCompanion({ bookId, chapter: position, textRef, pageRef })
  const daysAway = useDaysAway(bookId, Boolean(user))
  const [isNudgeClosed, setIsNudgeClosed] = useState(false)

  // Which chapter (and starting paragraph) is on screen, once it's there.
  const chapterKey = chapter && !isLoading ? `${position}?p=${startAt}` : null
  const isReady = chapterKey !== null

  const place = useReadingPlace({ bookId, chapter: position, textRef, pageRef, isReady, isLoggedIn: Boolean(user) })
  // The latest place, for the effects below that shouldn't re-run every time it changes.
  const placeRef = useRef(place)
  useEffect(() => {
    placeRef.current = place
  }, [place])

  // A new chapter starts at the top of the page while it loads.
  useLayoutEffect(() => {
    pageRef.current?.scrollTo(0, 0)
  }, [position])

  // Once the chapter is on screen: scroll to ?p= (or stay at the top). A layout effect, so it's done
  // before the screen is drawn, and before useReadingPlace starts following your place.
  useLayoutEffect(() => {
    const page = pageRef.current
    if (!chapterKey || !textRef.current || !page) return
    const target = startAt > 0 ? paragraphsOf(textRef.current)[startAt] : null
    if (target) scrollToParagraph(target, pageRef)
    // Focus the page, so Space, Page Down and the arrow keys scroll it straight away.
    page.focus({ preventScroll: true })

    // Lora may arrive after this first layout and move the paragraphs. If you haven't scrolled
    // since, put the paragraph back at the top once it has.
    if (target && document.fonts) {
      const scrolledTo = page.scrollTop
      document.fonts.ready.then(() => {
        if (Math.abs(page.scrollTop - scrolledTo) < 2 && target.isConnected) scrollToParagraph(target, pageRef)
      })
    }
  }, [chapterKey, startAt])

  // A new text size moves everything: keep the paragraph you were reading at the top.
  useLayoutEffect(() => {
    if (!textRef.current || placeRef.current.paragraph === 0) return
    const target = paragraphsOf(textRef.current)[placeRef.current.paragraph]
    if (target) scrollToParagraph(target, pageRef)
  }, [settings.fontSize])

  // Your bookmarks in this book, when you're logged in.
  useEffect(() => {
    if (!user) return
    const controller = new AbortController()
    getJson(`/api/me/bookmarks?book=${id}`, controller.signal)
      .then(setBookmarks)
      .catch(() => {
        // Not shown if they can't be loaded; the reading still works.
      })
    return () => controller.abort()
  }, [user, id])

  const count = chapter?.chapterCount ?? contents?.chapters.length ?? 0
  const previous = position > 1 ? position - 1 : null
  const next = position < count ? position + 1 : null

  // ← and → go to the previous and next chapter, unless you're typing somewhere. When nothing has
  // focus (you clicked beside the page), Space, Page Up/Down and ↑ ↓ still move the page.
  useEffect(() => {
    const onKey = (event) => {
      if (event.altKey || event.ctrlKey || event.metaKey) return
      if (event.target.closest?.('input, textarea, select, [contenteditable="true"], dialog[open]')) return
      if (event.key === 'ArrowLeft' && !event.shiftKey && previous) navigate(readerPath(bookId, previous))
      else if (event.key === 'ArrowRight' && !event.shiftKey && next) navigate(readerPath(bookId, next))
      else if (event.target === document.body && pageRef.current) {
        const screen = pageRef.current.clientHeight - LINE
        const by = { ' ': event.shiftKey ? -screen : screen, PageDown: screen, PageUp: -screen, ArrowDown: LINE, ArrowUp: -LINE }[event.key]
        if (by !== undefined) {
          event.preventDefault()
          pageRef.current.scrollBy({ top: by })
        }
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [bookId, previous, next, navigate])

  const visibleBookmarks = user ? bookmarks : null
  const isBookmarked = visibleBookmarks?.some(
    (bookmark) => bookmark.chapter === position && bookmark.paragraph === place.paragraph,
  )

  const saveBookmark = async () => {
    // Logged out: log in, then come straight back to this paragraph.
    if (!user) {
      navigate('/login', { state: { from: readerPath(bookId, position, place.paragraph) } })
      return
    }
    setIsSavingBookmark(true)
    try {
      const saved = await sendJson('POST', '/api/me/bookmarks', { bookId, chapter: position, paragraph: place.paragraph })
      setBookmarks((old) =>
        [...(old ?? []).filter((bookmark) => bookmark.id !== saved.id), saved].sort(
          (a, b) => a.chapter - b.chapter || a.paragraph - b.paragraph,
        ),
      )
    } catch (error) {
      if (error.status === 401) setUser(null)
      window.alert(error.message)
    } finally {
      setIsSavingBookmark(false)
    }
  }

  const removeBookmark = async (bookmark) => {
    try {
      await sendJson('DELETE', `/api/me/bookmarks/${bookmark.id}`)
      setBookmarks((old) => old.filter((other) => other.id !== bookmark.id))
    } catch (error) {
      if (error.status === 401) setUser(null)
      window.alert(error.message)
    }
  }

  const closeDrawer = () => drawerRef.current?.close()

  const bookmarkButton = (
    <button
      type="button"
      className="h-10 cursor-pointer rounded-[5px] bg-(--reader-current) px-3 text-xs text-(--reader-ink) disabled:cursor-wait sm:px-4 lg:w-40"
      disabled={!isReady || isSavingBookmark}
      onClick={saveBookmark}
    >
      {isSavingBookmark ? (
        'Saving…'
      ) : isBookmarked ? (
        'Bookmarked ✓'
      ) : (
        <>
          {/* Shorter on phones, so the bar's buttons fit beside the logo. */}
          <span className="sm:hidden">Bookmark</span>
          <span className="hidden sm:inline">Save bookmark</span>
        </>
      )}
    </button>
  )

  // The reading companion: always offered. If it can't answer (the book isn't prepared, the
  // server has no key, you're logged out), the panel shows the API's message.
  const companionButton = (
    <button
      type="button"
      className="h-10 cursor-pointer rounded-[5px] border border-(--reader-rule) px-2.5 text-xs text-(--reader-ink) disabled:cursor-wait sm:px-3"
      aria-haspopup="dialog"
      disabled={!isReady}
      onClick={() => companion.open()}
    >
      <span className="sm:hidden">Ask</span>
      <span className="hidden sm:inline">Companion</span>
    </button>
  )
  // Back after a while: offer a recap, once.
  const showNudge = isReady && daysAway >= NUDGE_DAYS && !isNudgeClosed

  // ---- The states with no chapter to show ----

  const book = contents?.book
  let message = null
  if (contentsError?.status === 404) {
    message = (
      <ReaderMessage title="We couldn’t find that book." text="It may have been removed from the library.">
        <Link to="/library" className={buttonClass}>
          Browse the library
        </Link>
      </ReaderMessage>
    )
  } else if (contents && contents.chapters.length === 0) {
    message = (
      <ReaderMessage title="Not available to read yet." text={`${contents.book.title} has no text on Shelf yet. It will be here once its publisher adds it.`}>
        <Link to={`/books/${id}`} className={buttonClass}>
          Back to the book
        </Link>
      </ReaderMessage>
    )
  } else if (chapterError?.status === 404 && !isLoading) {
    message = (
      <ReaderMessage title={`There’s no chapter ${position}.`} text={count ? `${book?.title ?? 'This book'} has ${count} chapters.` : null}>
        <Link to={readerPath(bookId, 1)} className={buttonClass}>
          Go to the first chapter
        </Link>
      </ReaderMessage>
    )
  } else if (contentsError || chapterError) {
    message = (
      <ReaderMessage title="We couldn’t reach the library." text="The book is safe. Please try again in a moment.">
        <button type="button" className={`${buttonClass} cursor-pointer`} onClick={() => window.location.reload()}>
          Try again
        </button>
      </ReaderMessage>
    )
  }

  if (message) {
    return (
      <>
        <ReaderBar title={book?.title} />
        {message}
      </>
    )
  }

  // How far into the book you are: the chapters before this one, and how far down this one.
  const percent = chapter && isReady ? Math.round((100 * (chapter.wordsBefore + place.fraction * chapter.words)) / Math.max(1, chapter.totalWords)) : 0
  // Above the title: the label when there's a title too ("CHAPTER I"), and the part ("PART II").
  const eyebrow =
    chapter && ([chapter.part, chapter.label && chapter.title ? chapter.label : null].filter(Boolean).join(' · ') || `${position} of ${count}`)

  // The left column on wide screens, and the drawer on phones. idPrefix keeps their ids apart.
  const sidebar = (idPrefix) =>
    contents && (
      <>
        <ReaderContents book={contents.book} chapters={contents.chapters} current={position} onChoose={closeDrawer} idPrefix={idPrefix} />
        <div className="mt-6 h-px w-[244px] max-w-full shrink-0 bg-(--reader-rule)" />
        <div className="mt-[26px] shrink-0">
          <ReaderSettings settings={settings} idPrefix={idPrefix} />
        </div>
        <div className="mt-8 shrink-0">
          <ReaderBookmarks bookId={bookId} bookmarks={visibleBookmarks} onRemove={removeBookmark} onChoose={closeDrawer} idPrefix={idPrefix} />
        </div>
      </>
    )

  // One screen high: the top bar, the contents beside the framed page, and the bottom bar. Only the
  // page scrolls, so its whole boundary is always in view.
  return (
    <div className="flex h-dvh flex-col">
      <ReaderBar title={book?.title}>
        <button
          type="button"
          className="h-10 cursor-pointer rounded-[5px] border border-(--reader-rule) px-3 text-xs text-(--reader-ink) lg:hidden"
          aria-haspopup="dialog"
          onClick={() => drawerRef.current?.showModal()}
        >
          Contents
        </button>
        {companionButton}
        {bookmarkButton}
      </ReaderBar>

      <div className="mx-auto flex min-h-0 w-full max-w-[1440px] flex-1 gap-16 px-3 py-3 sm:px-5 sm:py-5 lg:px-12 lg:py-8 xl:gap-[133px]">
        {/* The left column: on wide screens only. Phones open the same things in a drawer. */}
        <aside className="hidden w-[260px] shrink-0 flex-col overflow-y-auto pt-[18px] pr-2 lg:flex">{sidebar('contents')}</aside>

        <main className="flex min-h-0 min-w-0 flex-1 flex-col lg:max-w-[790px]">
          {showNudge && (
            <div className="mb-3 flex shrink-0 items-center gap-3 rounded-panel border border-(--reader-rule) bg-(--reader-panel) px-4 py-2 text-[13px] text-(--reader-ink)">
              <p className="flex-1">
                It’s been {daysAway} days. <span className="hidden sm:inline">Want a quick reminder of where you were?</span>
              </p>
              <button
                type="button"
                className="h-8 shrink-0 cursor-pointer rounded-[5px] bg-(--reader-button) px-3 text-xs text-(--reader-button-text)"
                onClick={() => {
                  setIsNudgeClosed(true)
                  companion.open('recap', { recapNow: true })
                }}
              >
                Where was I?
              </button>
              <button
                type="button"
                aria-label="No thanks"
                className="cursor-pointer px-1 text-base leading-none text-(--reader-muted) hover:text-(--reader-ink)"
                onClick={() => setIsNudgeClosed(true)}
              >
                ×
              </button>
            </div>
          )}
          {/* The page: a sheet with a border, as tall as the space allows, scrolling on its own. It's
              focused when a chapter opens, so the keys scroll it; a darker border shows that, not a ring. */}
          <div
            ref={pageRef}
            tabIndex={0}
            role="region"
            aria-label="Chapter text"
            className="min-h-0 flex-1 overflow-y-auto overscroll-contain rounded-panel border border-(--reader-rule) bg-(--reader-page) px-5 py-8 shadow-[0_1px_4px_rgb(0_0_0/0.06)] outline-none focus-visible:border-(--reader-muted) sm:px-10 lg:px-14 lg:py-12"
          >
            {!chapter || isLoading ? (
              <p role="status" className="font-serif text-2xl text-(--reader-muted)">
                Opening the chapter…
              </p>
            ) : (
              <article aria-labelledby="chapter-title">
                <p className="text-[10px] font-bold text-(--reader-muted) uppercase">{eyebrow}</p>
                <h1 id="chapter-title" className="mt-6 font-serif text-[32px] leading-tight text-balance text-(--reader-ink) lg:text-[40px]">
                  {chapterName(chapter)}
                </h1>
                <p className="mt-4 text-xs text-(--reader-muted)">{minutesToRead(chapter.words)}</p>
                {/* The API only sends plain tags with no attributes (backend epub_text.py rebuilds every
                    chapter that way), which is what makes it safe to put on the page as HTML. */}
                <div
                  ref={textRef}
                  className="reader-text mt-12 max-w-[690px]"
                  style={{ fontSize: settings.fontSize }}
                  dangerouslySetInnerHTML={{ __html: chapter.html }}
                />
              </article>
            )}
          </div>
        </main>
      </div>

      {/* The bar along the bottom: how far into the book you are, and the way to the next chapter. */}
      <footer className="shrink-0 bg-(--reader-panel)">
        <div className="h-[3px] bg-(--reader-rule)">
          <div className="h-full bg-(--reader-ink)" style={{ width: `${percent}%` }} />
        </div>
        <div className="mx-auto flex h-11 max-w-[1440px] items-center justify-between gap-4 px-5 lg:px-12">
          <div className="flex-1">
            {previous && (
              <Link to={readerPath(bookId, previous)} className="text-xs text-(--reader-muted) hover:text-(--reader-ink)">
                ←&nbsp;&nbsp;<span className="hidden sm:inline">Previous chapter</span>
                <span className="sm:hidden">Previous</span>
              </Link>
            )}
          </div>
          {count > 0 && (
            <p className="text-center text-xs whitespace-nowrap text-(--reader-ink)">
              Chapter {position} of {count}
              <span className="text-(--reader-muted)">
                {' '}
                · {percent}%<span className="hidden sm:inline"> of the book</span>
              </span>
            </p>
          )}
          <div className="flex flex-1 justify-end">
            {next ? (
              <Link to={readerPath(bookId, next)} className={nextClass}>
                <span className="hidden sm:inline">Next chapter&nbsp;&nbsp;→</span>
                <span className="sm:hidden">Next&nbsp;→</span>
              </Link>
            ) : (
              count > 0 && (
                <Link to={`/books/${id}`} className={nextClass}>
                  The end · back to the book
                </Link>
              )
            )}
          </div>
        </div>
      </footer>

      {/* Phones: the contents and settings in a drawer from the left. Tapping outside it closes it. */}
      <dialog
        ref={drawerRef}
        aria-label="Contents and settings"
        className="fixed inset-y-0 left-0 m-0 h-full max-h-none w-[86%] max-w-sm overflow-y-auto bg-(--reader-bg) p-6 text-(--reader-text) backdrop:bg-black/40"
        onClick={(event) => {
          if (event.target === event.currentTarget) closeDrawer()
        }}
      >
        <button
          type="button"
          className="mb-6 cursor-pointer text-xs text-(--reader-muted) hover:text-(--reader-ink)"
          onClick={closeDrawer}
        >
          ✕&nbsp;&nbsp;Close
        </button>
        {sidebar('drawer')}
      </dialog>

      {/* The reading companion, from the right. */}
      <CompanionPanel companion={companion} chapterTitle={chapter ? chapterName(chapter) : ''} />
    </div>
  )
}

// /books/:bookId/read/:chapter, and /books/:bookId/read (which opens where you stopped).
// The reading room has its own bars, so it's outside the site's Layout (no navbar or footer).
const ReaderPage = () => {
  const { bookId, chapter } = useParams()
  const settings = useReaderSettings()
  const position = Number(chapter)

  let content
  if (chapter === undefined) {
    content = <OpenWhereYouStopped bookId={bookId} />
  } else if (Number.isInteger(position) && position >= 1) {
    // key: another book starts the reader afresh.
    content = <Reader key={bookId} bookId={bookId} position={position} settings={settings} />
  } else {
    content = (
      <>
        <ReaderBar />
        <ReaderMessage title={`There’s no chapter “${chapter}”.`}>
          <Link to={readerPath(bookId, 1)} className={buttonClass}>
            Go to the first chapter
          </Link>
        </ReaderMessage>
      </>
    )
  }

  return <div className={`reader-${settings.theme} min-h-screen bg-(--reader-bg) text-(--reader-text)`}>{content}</div>
}

export default ReaderPage
