import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, messageFrom } from '../lib/api'
import { parseEvent } from '../lib/companion'

const IDLE = { status: 'idle', text: '', sources: [], error: null, cached: false, request: null }

/**
 * An answer the API streams back as server-sent events (the companion's answers and recaps).
 *
 *   const answer = useStream()
 *   answer.start('/api/books/alice/ask', { question, chapter, paragraph })
 *
 * While it comes in, answer.status is 'streaming' and answer.text grows a few words at a time. Then it's
 * 'done', or 'error' with answer.error (an ApiError: its status and a message to show). Starting again,
 * or leaving the page, stops the one before. answer.request is the body it was started with.
 */
const useStream = () => {
  const [state, setState] = useState(IDLE)
  const controllerRef = useRef(null)

  const stop = useCallback(() => {
    controllerRef.current?.abort()
    controllerRef.current = null
  }, [])

  // Leaving the page stops it.
  useEffect(() => stop, [stop])

  const start = useCallback(
    async (path, body) => {
      stop()
      const controller = new AbortController()
      controllerRef.current = controller
      setState({ ...IDLE, status: 'streaming', request: body })
      const fail = (error) => setState((old) => ({ ...old, status: 'error', error }))

      try {
        const response = await fetch(path, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
          signal: controller.signal,
        })
        if (!response.ok) {
          const data = await response.json().catch(() => null)
          fail(new ApiError(response.status, messageFrom(data?.detail)))
          return
        }

        // Read the stream as it arrives. Events end with a blank line; a piece can stop mid-event,
        // so what's left over waits in `buffer` for the next piece.
        const reader = response.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''
        let finished = false
        for (;;) {
          const { value, done } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })
          let end
          while ((end = buffer.indexOf('\n\n')) !== -1) {
            const { name, data } = parseEvent(buffer.slice(0, end))
            buffer = buffer.slice(end + 2)
            if (name === 'sources') setState((old) => ({ ...old, sources: data.sources }))
            else if (name === 'text') setState((old) => ({ ...old, text: old.text + data.text }))
            else if (name === 'done') {
              finished = true
              setState((old) => ({ ...old, status: 'done', cached: data.cached }))
            } else if (name === 'error') {
              finished = true
              fail(new ApiError(200, data.message))
            }
          }
        }
        if (!finished) fail(new ApiError(0, 'The answer was cut off. Please try again.'))
      } catch (error) {
        if (error.name === 'AbortError') return
        fail(new ApiError(0, 'We couldn’t reach Shelf. Check your connection and try again.'))
      }
    },
    [stop],
  )

  return { ...state, start, stop }
}

export default useStream
