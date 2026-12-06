import { createContext, useContext } from 'react'

/**
 * Who's logged in, shared with every component inside <AuthProvider>.
 * The value is { user, setUser, logOut, refreshUser }; AuthProvider.jsx fills it in.
 */
export const AuthContext = createContext(null)

/** Read the login state from any component: const { user } = useAuth() */
export const useAuth = () => {
  const auth = useContext(AuthContext)
  // null means there's no <AuthProvider> above this component, which is a mistake in the code.
  if (auth === null) throw new Error('useAuth() only works inside <AuthProvider>.')
  return auth
}
