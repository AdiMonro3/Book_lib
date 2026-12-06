// One row: a real checkbox (hidden but still usable by keyboard and screen readers),
// a drawn box that copies its state, the label, and the count on the right.
const GenreRow = ({ label, count, checked, onChange }) => {
  return (
    <label className="flex h-9 cursor-pointer items-center gap-3 rounded-[4px] px-3 text-[13px] transition-colors hover:bg-sage/50 has-checked:bg-sage">
      <input type="checkbox" className="peer sr-only" checked={checked} onChange={onChange} />
      <span
        aria-hidden="true"
        className="grid size-4 shrink-0 place-items-center rounded-[3px] border border-rule bg-paper text-[11px] leading-none text-paper peer-checked:border-forest peer-checked:bg-forest peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-forest"
      >
        ✓
      </span>
      <span className="peer-checked:font-medium">{label}</span>
      <span className="ml-auto text-[11px] text-muted">{count}</span>
    </label>
  )
}

// `genres` comes from GET /api/genres: [{ slug: 'romance', label: 'Romance' }, …] in sidebar order.
const GenreFilter = ({ genres, selected, counts, total, onToggle, onClear }) => {
  return (
    <fieldset className="mt-6">
      <legend className="text-sm font-bold">Genre</legend>

      <div className="mt-4 flex flex-col gap-1">
        {/* "All genres" is ticked when nothing else is. Clicking it clears the selection. */}
        <GenreRow label="All genres" count={total} checked={selected.length === 0} onChange={onClear} />

        {genres.map((genre) => (
          <GenreRow
            key={genre.slug}
            label={genre.label}
            count={counts[genre.slug] ?? 0}
            checked={selected.includes(genre.slug)}
            onChange={() => onToggle(genre.slug)}
          />
        ))}
      </div>
    </fieldset>
  )
}

export default GenreFilter
