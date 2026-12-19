/**
 * Talking to the Shelf API. Every path starts with /api, so Vite's proxy passes it on.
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
 *   401, 404, 409: it's already a sentence, like "Wrong email or password."
 *   422: it's a list of problems, like [{ loc: ['body', 'email'], msg: 'value is not a valid email address: …' }]
 */
export const messageFrom = (detail) => {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length > 0) {
    const { loc, msg } = detail[0]
    return `Check your ${loc.at(-1)}: ${msg}`
  }
  return 'Something went wrong on our side. Please try again in a moment.'
}

/**
 * GETs `path` and returns the JSON answer. Throws an ApiError (with the status, like 404) if the API says no.
 * `signal` comes from an AbortController, so the request can be cancelled.
 */
export const getJson = async (path, signal) => {
  const response = await fetch(path, { signal })
  // Not every answer has a JSON body (the proxy's error when the API is stopped doesn't), so fall back to null.
  const data = await response.json().catch(() => null)
  if (!response.ok) throw new ApiError(response.status, messageFrom(data?.detail))
  return data
}

/**
 * Sends one request and returns the JSON answer, or null when there's none (like a 204).
 * Throws an ApiError if it doesn't work. sendJson and sendForm both use it.
 */
const send = async (path, options) => {
  let response
  try {
    response = await fetch(path, options)
  } catch {
    // No answer at all: the connection is down.
    throw new ApiError(0, 'We couldn’t reach Shelf. Check your connection and try again.')
  }

  const data = await response.json().catch(() => null)

  if (!response.ok) throw new ApiError(response.status, messageFrom(data?.detail))
  return data
}

/**
 * Sends a request with this method (POST, PUT, DELETE), with `body` as JSON if there is one,
 * and returns the JSON answer, or null when there's none (like a 204). Throws an ApiError if it doesn't work.
 */
export const sendJson = (method, path, body) =>
  send(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    // JSON.stringify(undefined) is undefined, so a request without a body sends none.
    body: JSON.stringify(body),
  })

/**
 * Sends a form that holds a file, like a cover image. There's no Content-Type here on purpose:
 * the browser sets it itself (multipart/form-data, plus the boundary that separates the parts).
 */
export const sendForm = (method, path, formData) => send(path, { method, body: formData })

/** POSTs `body` as JSON: sendJson for the forms and logging out. */
export const postJson = (path, body) => sendJson('POST', path, body)
