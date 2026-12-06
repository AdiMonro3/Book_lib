import searchIcon from '../../assets/icons/search.svg'

// A search box for your shelves. There's no button to press: the list it controls narrows with every letter.
// Escape empties it, and onEnter (if given) runs when Enter is pressed.
const ShelfSearch = ({ value, onChange, onEnter, className = '' }) => {
  const handleKeyDown = (event) => {
    if (event.key === 'Escape') onChange('')
    if (event.key === 'Enter') onEnter?.()
  }

  return (
    <div
      role="search"
      className={`flex items-center gap-2 rounded-control border border-rule bg-white px-3 transition-colors focus-within:border-forest ${className}`}
    >
      <img src={searchIcon} alt="" className="size-4 shrink-0" />
      <input
        type="search"
        value={value}
        maxLength={40}
        placeholder="Search your shelves"
        aria-label="Search your shelves"
        className="h-10 min-w-0 flex-1 bg-transparent text-[13px] outline-none placeholder:text-muted"
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={handleKeyDown}
      />
    </div>
  )
}

export default ShelfSearch
