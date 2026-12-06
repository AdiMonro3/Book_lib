import { useCallback, useEffect, useState } from 'react'
import { postJson } from '../lib/api'
import { AuthContext } from './AuthContext'

const AuthProvider = ({ children }) => {
  // undefined: still asking the API. null: nobody is logged in. Otherwise { id, name, email, role, isAdmin }.
  const [user, setUser] = useState(undefined)

  // When the site opens, ask once who's logged in. The page can't read the httpOnly cookie, but the API can.
  useEffect(() => {
    const controller = new AbortController()

    const load = async () => {
      try {
        const response = await fetch('/api/auth/me', { signal: controller.signal })
        // 200: the logged-in account. 401: nobody is logged in, which is a normal answer, not an error.
        setUser(response.ok ? await response.json() : null)
      } catch (error) {
        if (error.name === 'AbortError') return
        // The API can't be reached: show the site as logged out rather than not at all.
        setUser(null)
      }
    }

    load()
    return () => controller.abort()
  }, [])

  // Ask again who's logged in, for when it may have changed since the site opened: an admin
  // approved you as a publisher, say. useCallback keeps it the same function on every render,
  // so a page can run it in a useEffect without running it over and over.
  const refreshUser = useCallback(async () => {
    try {
      const response = await fetch('/api/auth/me')
      setUser(response.ok ? await response.json() : null)
    } catch {
      // The API can't be reached: keep what we already know.
    }
  }, [])

  // The API deletes the cookie, then everyone on the page forgets the user.
  const logOut = async () => {
    await postJson('/api/auth/logout')
    setUser(null)
  }

  return <AuthContext value={{ user, setUser, logOut, refreshUser }}>{children}</AuthContext>
}

export default AuthProvider
