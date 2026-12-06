import { SORT_OPTIONS } from '../../lib/catalog'

const ResultsHeader = ({ title, shown, total, sort, onSortChange }) => {
  return (
    <div className="flex flex-col gap-4 border-b border-rule pb-4 sm:flex-row sm:items-start sm:justify-between">
      <div>
        <h2 className="font-serif text-[23px] leading-tight">{title}</h2>
        <p className="mt-2.5 text-xs text-muted" aria-live="polite">
          Showing {shown} of {total} books
        </p>
      </div>

      {/* A real <select>, restyled. "Sort by:" and the ⌄ arrow are drawn on top of it. */}
      <label className="relative flex h-[42px] w-full shrink-0 items-center rounded-[5px] border border-rule text-xs transition-colors focus-within:border-forest sm:mt-0.5 sm:w-[240px]">
        <span className="pointer-events-none absolute left-[13px]">Sort by:</span>
        <select
          value={sort}
          onChange={(event) => onSortChange(event.target.value)}
          className="h-full w-full cursor-pointer appearance-none bg-transparent pr-9 pl-[62px] outline-none"
        >
          {SORT_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <span aria-hidden="true" className="pointer-events-none absolute right-[13px] -mt-2 text-[17px] leading-none">
          ⌄
        </span>
      </label>
    </div>
  )
}

export default ResultsHeader
