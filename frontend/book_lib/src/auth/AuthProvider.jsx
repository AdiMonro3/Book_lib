import { useEffect, useState } from 'react'
import { postJson } from '../lib/api'
import { AuthContext } from './AuthContext'

const AuthProvider = ({ children }) => {
  // undefined: still asking the API. null: nobody is logged in. Otherwise { id, name, email }.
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

  // The API deletes the cookie, then everyone on the page forgets the user.
  const logOut = async () => {
    await postJson('/api/auth/logout')
    setUser(null)
  }

  return <AuthContext value={{ user, setUser, logOut }}>{children}</AuthContext>
}

export default AuthProvider
