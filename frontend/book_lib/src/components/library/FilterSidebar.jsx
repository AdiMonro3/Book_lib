import { useState } from 'react'
import GenreFilter from './GenreFilter'
import YearFilter from './YearFilter'

const FilterSidebar = ({
  filters,
  genres,
  genreCounts,
  genreTotal,
  onToggleGenre,
  onClearGenres,
  onYearPreset,
  onYearRange,
  onReset,
}) => {
  // Small screens only: is the filter panel open?
  const [open, setOpen] = useState(false)

  const hasYearFilter = filters.year !== 'any' || filters.from !== null || filters.to !== null
  const activeCount = filters.genres.length + (hasYearFilter ? 1 : 0)

  return (
    <aside aria-label="Filters" className="lg:w-[244px] lg:shrink-0">
      {/* Under 1024px: a button that opens and closes the panel */}
      <button
        type="button"
        className="flex h-11 w-full cursor-pointer items-center justify-between rounded-control border border-rule px-4 text-sm font-medium lg:hidden"
        aria-expanded={open}
        aria-controls="library-filters"
        onClick={() => setOpen(!open)}
      >
        <span>Filters{activeCount > 0 && ` (${activeCount} active)`}</span>
        <span aria-hidden="true" className="text-lg leading-none">
          {open ? '−' : '+'}
        </span>
      </button>

      {/* The panel: always shown from 1024px up, toggled below that */}
      <div id="library-filters" className={`${open ? 'block' : 'hidden'} mt-6 lg:mt-0 lg:block`}>
        <div className="flex items-center justify-between border-b border-rule pb-5">
          <h2 className="font-serif text-[22px] leading-tight">Filters</h2>
          <button type="button" className="cursor-pointer text-[11px] text-muted hover:text-forest" onClick={onReset}>
            Reset all
          </button>
        </div>

        <GenreFilter
          genres={genres}
          selected={filters.genres}
          counts={genreCounts}
          total={genreTotal}
          onToggle={onToggleGenre}
          onClear={onClearGenres}
        />

        <YearFilter
          year={filters.year}
          from={filters.from}
          to={filters.to}
          onPreset={onYearPreset}
          onRange={onYearRange}
        />

        <div className="mt-8 rounded-control bg-mist p-4">
          <p className="font-serif text-lg leading-snug">A story for every mood.</p>
          <p className="mt-3 text-xs text-muted">
            Mix a genre with a year range
            <br />
            to find your next great read.
          </p>
        </div>
      </div>
    </aside>
  )
}

export default FilterSidebar
