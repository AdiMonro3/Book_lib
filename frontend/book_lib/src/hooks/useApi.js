import { useEffect, useState } from 'react'
import { getJson } from '../lib/api'

/**
 * GETs `path` from the API (for example '/api/genres'), and asks again whenever `path` changes.
 * Returns { data, error, isLoading }:
 *   data       the latest answer's JSON, kept on screen while a newer one loads (undefined until the first)
 *   error      set when asking failed. An ApiError has a `status`, like 404, when the API answered with an error
 *   isLoading  true from the moment `path` changes until its answer arrives
 */
const useApi = (path) => {
  // The server's latest answer, and which path it answers.
  const [answer, setAnswer] = useState(null)

  useEffect(() => {
    // Lets us cancel this request if the path changes before it finishes.
    const controller = new AbortController()

    const load = async () => {
      try {
        const data = await getJson(path, controller.signal)
        setAnswer({ path, data })
      } catch (error) {
        // We cancelled it ourselves (see below), so nobody is waiting for this answer.
        if (error.name === 'AbortError') return
        setAnswer({ path, error })
      }
    }

    load()

    // Cleanup: React runs this before the next request, and when the component leaves the page.
    return () => controller.abort()
  }, [path])

  // The answer we have is for an older path (or there's none yet), so a newer one is on its way.
  const isLoading = answer?.path !== path

  return {
    data: answer?.data,
    // An old error stops counting once we've asked again.
    error: isLoading ? undefined : answer.error,
    isLoading,
  }
}

export default useApi
