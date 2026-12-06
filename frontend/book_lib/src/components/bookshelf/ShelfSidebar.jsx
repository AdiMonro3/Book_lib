import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { useShelf } from '../../shelf/ShelfContext'
import { matchingShelves } from '../../lib/shelves'
import ShelfNameForm from '../books/ShelfNameForm'
import ShelfSearch from './ShelfSearch'

// One row of the list: the name on the left, how many books on the right, like the library's genres.
const ShelfLink = ({ to, label, count, isActive, onClick }) => {
  return (
    <Link
      to={to}
      aria-current={isActive ? 'page' : undefined}
      className={`flex h-9 items-center gap-3 rounded-[4px] px-3 text-[13px] transition-colors hover:bg-sage/50 ${
        isActive ? 'bg-sage font-medium' : ''
      }`}
      onClick={onClick}
    >
      <span className="min-w-0 truncate">{label}</span>
      <span className="ml-auto text-[11px] font-normal text-muted">{count}</span>
    </Link>
  )
}

// The bookshelf page's sidebar: all your shelves, with a search box that narrows the list as you type.
// activeId is the shelf on screen (undefined for All books). onNavigate runs whenever it opens another one.
const ShelfSidebar = ({ activeId, onNavigate }) => {
  const { books, shelves, createShelf } = useShelf()
  const navigate = useNavigate()
  // Small screens only: is the list open?
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState('')
  const [isCreating, setIsCreating] = useState(false)
  const [error, setError] = useState('')

  // Every letter typed narrows the list. Capitals don't matter, and it matches anywhere in the name.
  const query = search.trim()
  const matches = matchingShelves(shelves, query)

  const activeName = shelves.find((shelf) => shelf.id === activeId)?.name ?? 'All books'

  const leave = () => {
    setOpen(false)
    onNavigate()
  }

  const openShelf = (id) => {
    leave()
    navigate(`/bookshelf?shelf=${id}`)
  }

  // Enter opens the first match, so typing "fic" + Enter goes straight to Fiction.
  const openFirstMatch = () => {
    if (query && matches.length > 0) openShelf(matches[0].id)
  }

  const create = async (name) => {
    const created = await createShelf(name)
    setIsCreating(false)
    setSearch('')
    openShelf(created.id)
  }

  // From the "no match" message: make a shelf with the name that was searched for.
  const createFromSearch = async () => {
    setError('')
    try {
      await create(query)
    } catch (error) {
      setError(error.message)
    }
  }

  return (
    <aside aria-label="Your shelves" className="lg:w-[244px] lg:shrink-0">
      {/* Under 1024px: a button that opens and closes the list, like the library's filters */}
      <button
        type="button"
        className="flex h-11 w-full cursor-pointer items-center justify-between gap-3 rounded-control border border-rule px-4 text-sm font-medium lg:hidden"
        aria-expanded={open}
        aria-controls="shelf-list"
        onClick={() => setOpen(!open)}
      >
        <span className="min-w-0 truncate">Shelves: {activeName}</span>
        <span aria-hidden="true" className="text-lg leading-none">
          {open ? '−' : '+'}
        </span>
      </button>

      {/* The list: always shown from 1024px up, toggled below that */}
      <div id="shelf-list" className={`${open ? 'block' : 'hidden'} mt-6 lg:mt-0 lg:block`}>
        <h2 className="border-b border-rule pb-5 font-serif text-[22px] leading-tight">Your shelves</h2>

        {shelves.length > 0 ? (
          <ShelfSearch value={search} onChange={setSearch} onEnter={openFirstMatch} className="mt-5" />
        ) : (
          <p className="mt-5 px-3 text-xs leading-relaxed text-muted">
            Make shelves to sort your books, like Fiction or Psychological.
          </p>
        )}

        <ul className="mt-4 flex flex-col gap-1">
          {/* "All books" isn't a shelf, so the search never hides it. */}
          <li>
            <ShelfLink to="/bookshelf" label="All books" count={books.length} isActive={activeId === undefined} onClick={leave} />
          </li>
          {matches.map((shelf) => (
            <li key={shelf.id}>
              <ShelfLink
                to={`/bookshelf?shelf=${shelf.id}`}
                label={shelf.name}
                count={shelf.bookIds.length}
                isActive={shelf.id === activeId}
                onClick={leave}
              />
            </li>
          ))}
        </ul>

        {query && matches.length === 0 && (
          <div className="mt-2 px-3 text-xs text-muted">
            <p>No shelf matches “{query}”.</p>
            <button
              type="button"
              className="mt-2 cursor-pointer text-left font-medium text-forest hover:underline"
              onClick={createFromSearch}
            >
              + Make a shelf called “{query}”
            </button>
          </div>
        )}

        {/* Read out to screen readers as the list changes, since the change itself is silent. */}
        <p aria-live="polite" className="sr-only">
          {query ? `${matches.length} ${matches.length === 1 ? 'shelf' : 'shelves'} found` : ''}
        </p>

        {isCreating ? (
          <ShelfNameForm submitLabel="Create" onSubmit={create} onCancel={() => setIsCreating(false)} />
        ) : (
          <button
            type="button"
            className="mt-3 flex h-9 w-full cursor-pointer items-center rounded-[4px] px-3 text-[13px] text-muted transition-colors hover:bg-sage/50 hover:text-forest"
            onClick={() => setIsCreating(true)}
          >
            + New shelf
          </button>
        )}

        {error && (
          <p role="alert" className="mt-2 px-3 text-xs text-rust">
            {error}
          </p>
        )}
      </div>
    </aside>
  )
}

export default ShelfSidebar
