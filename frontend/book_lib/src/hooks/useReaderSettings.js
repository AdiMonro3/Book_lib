import { useEffect, useState } from 'react'

// The text sizes A− and A+ step through, in pixels. 18 is the size in the Figma design.
export const TEXT_SIZES = [15, 16, 17, 18, 20, 22, 24]
const DEFAULT_SIZE = TEXT_SIZES.indexOf(18)

export const THEMES = [
  { id: 'paper', label: 'Paper' },
  { id: 'sepia', label: 'Sepia' },
  { id: 'night', label: 'Night' },
]

const KEY = 'shelf.reader'

// What was chosen last time on this browser, or the defaults. Anything odd in storage is ignored.
const load = () => {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY))
    return {
      size: Number.isInteger(saved?.size) && TEXT_SIZES[saved.size] ? saved.size : DEFAULT_SIZE,
      theme: THEMES.some((theme) => theme.id === saved?.theme) ? saved.theme : 'paper',
    }
  } catch {
    return { size: DEFAULT_SIZE, theme: 'paper' }
  }
}

/**
 * The reader's text size and theme, kept in this browser (localStorage), so they're the same next time.
 * Returns { fontSize, theme, canShrink, canGrow, shrink, grow, setTheme }.
 */
const useReaderSettings = () => {
  // A function, so localStorage is only read once, when the reader opens.
  const [settings, setSettings] = useState(load)

  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(settings))
    } catch {
      // Storage is turned off: the settings last until the page closes.
    }
  }, [settings])

  return {
    fontSize: TEXT_SIZES[settings.size],
    theme: settings.theme,
    canShrink: settings.size > 0,
    canGrow: settings.size < TEXT_SIZES.length - 1,
    shrink: () => setSettings((old) => ({ ...old, size: Math.max(0, old.size - 1) })),
    grow: () => setSettings((old) => ({ ...old, size: Math.min(TEXT_SIZES.length - 1, old.size + 1) })),
    setTheme: (theme) => setSettings((old) => ({ ...old, theme })),
  }
}

export default useReaderSettings
