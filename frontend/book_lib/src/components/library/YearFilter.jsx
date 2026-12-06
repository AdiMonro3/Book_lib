import { YEAR_PRESETS } from '../../data/books'
import { parseYear } from '../../lib/catalog'
import Button from '../ui/Button'

const yearInputClass =
  'h-11 w-full min-w-0 rounded-[5px] border border-rule bg-white px-3 text-xs outline-none transition-colors placeholder:text-muted focus:border-forest'

const YearFilter = ({ year, from, to, onPreset, onRange }) => {
  const hasRange = from !== null || to !== null

  // The From/To boxes are a draft: nothing changes until "Apply filters" submits the form.
  const handleApply = (event) => {
    event.preventDefault()
    const formData = new FormData(event.currentTarget)
    onRange(parseYear(formData.get('from')), parseYear(formData.get('to')))
  }

  return (
    <div className="mt-7 border-t border-rule pt-6">
      <fieldset>
        <legend className="text-sm font-bold">Publication year</legend>

        <div className="mt-4 flex flex-col gap-1">
          {YEAR_PRESETS.map((preset) => (
            <label
              key={preset.key}
              className="relative flex h-[34px] cursor-pointer items-center gap-3 rounded-[4px] px-3 text-[13px] transition-colors hover:bg-sage/50"
            >
              <input
                type="radio"
                name="year"
                className="peer sr-only"
                checked={!hasRange && year === preset.key}
                onChange={() => onPreset(preset.key)}
              />
              {/* the ring */}
              <span
                aria-hidden="true"
                className="size-4 shrink-0 rounded-full border border-rule bg-paper peer-checked:border-forest peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-forest"
              />
              {/* the dot, only visible when this radio is selected */}
              <span aria-hidden="true" className="absolute left-4 size-2 rounded-full bg-forest opacity-0 peer-checked:opacity-100" />
              {preset.label}
            </label>
          ))}
        </div>
      </fieldset>

      {/* key: when the applied range changes (Apply, Reset all, picking a preset),
          React rebuilds this form so the boxes show the new values. */}
      <form key={`${from}-${to}`} onSubmit={handleApply} className="mt-7">
        <p className="text-xs text-muted">Or choose a year range</p>
        <div className="mt-3 flex items-center gap-1.5">
          <input
            name="from"
            inputMode="numeric"
            maxLength={4}
            defaultValue={from ?? ''}
            placeholder="From"
            aria-label="From year"
            className={yearInputClass}
          />
          <span className="text-xs text-muted">–</span>
          <input
            name="to"
            inputMode="numeric"
            maxLength={4}
            defaultValue={to ?? ''}
            placeholder="To"
            aria-label="To year"
            className={yearInputClass}
          />
        </div>
        <Button type="submit" className="mt-5 w-full">
          Apply filters
        </Button>
      </form>
    </div>
  )
}

export default YearFilter
