/**
 * Sending things to the Shelf API. Every path starts with /api, so Vite's proxy passes it on.
 */

/** The API said no. `message` is ready to show on the page, and `status` is the HTTP code, like 401. */
export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

/**
 * FastAPI's `detail` → one sentence for the page.
 *   401, 409: it's already a sentence, like "Wrong email or password."
 *   422: it's a list of problems, like [{ loc: ['body', 'email'], msg: 'value is not a valid email address: …' }]
 */
const messageFrom = (detail) => {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length > 0) {
    const { loc, msg } = detail[0]
    return `Check your ${loc.at(-1)}: ${msg}`
  }
  return 'Something went wrong on our side. Please try again in a moment.'
}

/** POSTs `body` as JSON and returns the JSON answer. Throws an ApiError if it doesn't work. */
export const postJson = async (path, body) => {
  let response
  try {
    response = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  } catch {
    // No answer at all: the connection is down.
    throw new ApiError(0, 'We couldn’t reach Shelf. Check your connection and try again.')
  }

  // Not every answer has a JSON body (the proxy's error when the API is stopped doesn't), so fall back to null.
  const data = await response.json().catch(() => null)

  if (!response.ok) throw new ApiError(response.status, messageFrom(data?.detail))
  return data
}
