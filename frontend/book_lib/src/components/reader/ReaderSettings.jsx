import { THEMES } from '../../hooks/useReaderSettings'

// The swatch for each theme: its own background, so you can see what you'll get.
const SWATCHES = {
  paper: 'bg-[#f9f7f1] text-[#183e34]',
  sepia: 'bg-[#eaddc5] text-[#2f261b]',
  night: 'bg-[#263f37] text-white',
}

// "Make yourself comfortable": text size (A− / A+) and theme (Paper, Sepia, Night).
// `settings` comes from useReaderSettings.
const ReaderSettings = ({ settings, idPrefix = 'reader' }) => {
  return (
    <section aria-labelledby={`${idPrefix}-comfortable`}>
      <h2 id={`${idPrefix}-comfortable`} className="text-[9px] font-bold text-(--reader-muted)">
        MAKE YOURSELF COMFORTABLE
      </h2>

      <div className="mt-[15px] flex h-11 w-[244px] max-w-full items-center justify-between rounded-[5px] bg-(--reader-box) px-2">
        <button
          type="button"
          aria-label="Smaller text"
          className="cursor-pointer rounded-[4px] px-2 py-1 text-base text-(--reader-ink) disabled:cursor-default disabled:opacity-35"
          disabled={!settings.canShrink}
          onClick={settings.shrink}
        >
          A−
        </button>
        {/* Read out after each change, so a screen reader hears the new size. */}
        <span aria-live="polite" className="text-[11px] text-(--reader-muted)">
          Text size <span className="sr-only">{settings.fontSize} pixels</span>
        </span>
        <button
          type="button"
          aria-label="Bigger text"
          className="cursor-pointer rounded-[4px] px-2 py-1 text-base text-(--reader-ink) disabled:cursor-default disabled:opacity-35"
          disabled={!settings.canGrow}
          onClick={settings.grow}
        >
          A+
        </button>
      </div>

      <div role="radiogroup" aria-labelledby={`${idPrefix}-theme`} className="mt-3.5 flex items-center gap-2.5">
        <span id={`${idPrefix}-theme`} className="w-[65px] text-xs text-(--reader-muted)">
          Theme
        </span>
        {THEMES.map((theme) => {
          const isChosen = settings.theme === theme.id
          return (
            <button
              key={theme.id}
              type="button"
              role="radio"
              aria-checked={isChosen}
              aria-label={theme.label}
              title={theme.label}
              className={`h-9 w-[43px] cursor-pointer rounded-[5px] border text-[11px] ${SWATCHES[theme.id]} ${
                isChosen ? 'border-(--reader-swatch-border) ring-1 ring-(--reader-swatch-border)' : 'border-(--reader-rule)'
              }`}
              onClick={() => settings.setTheme(theme.id)}
            >
              Aa
            </button>
          )
        })}
      </div>
    </section>
  )
}

export default ReaderSettings
