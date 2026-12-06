// Like "7 December 2026".
const dateFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })

/** A date from the API (like "2026-12-07T03:12:01+05:30") in words, in the reader's own time zone. */
export const formatDate = (isoDate) => dateFormat.format(new Date(isoDate))
