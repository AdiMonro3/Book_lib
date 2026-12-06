import { useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router'
import { useAuth } from '../auth/AuthContext'
import FeaturedCovers from '../components/landing/FeaturedCovers'
import Button from '../components/ui/Button'
import Container from '../components/ui/Container'
import { postJson } from '../lib/api'

// One page, two modes: "login" (/login) and "join" (/join). Only the words differ.
const COPY = {
  login: {
    eyebrow: 'WELCOME BACK',
    title: 'Log in to your shelf.',
    intro: 'Pick up right where you left off.',
    button: 'Log in',
    sendingButton: 'Logging in…',
    switchText: 'New to Shelf?',
    switchLink: 'Create a free account',
    switchTo: '/join',
  },
  join: {
    eyebrow: 'JOIN FOR FREE',
    title: 'Start your reading life.',
    intro: 'Build your own bookshelf, save your favorites, and find your way back to every story.',
    button: 'Create free account',
    sendingButton: 'Creating your account…',
    switchText: 'Already have an account?',
    switchLink: 'Log in',
    switchTo: '/login',
  },
}

// Where each form is sent. Both answer with the shelf_session cookie, so either way you end up logged in.
const ENDPOINTS = {
  login: '/api/auth/login',
  join: '/api/auth/register',
}

const labelClass = 'text-xs font-medium'
const inputClass =
  'mt-2 h-12 w-full rounded-control border border-rule bg-white px-4 text-sm outline-none transition-colors placeholder:text-muted focus:border-forest user-invalid:border-rust aria-invalid:border-rust'

const MIN_PASSWORD_LENGTH = 8

const AuthPage = ({ mode }) => {
  const copy = COPY[mode]
  const [showPassword, setShowPassword] = useState(false)
  const [passwordError, setPasswordError] = useState('')
  const [formError, setFormError] = useState('')
  const [isSending, setIsSending] = useState(false)
  const { user, setUser } = useAuth()
  // A page that sent you here to log in (the book page, the bookshelf) leaves its address in `state.from`.
  const location = useLocation()
  const backTo = location.state?.from ?? '/library'

  const handleSubmit = async (event) => {
    event.preventDefault()
    // The browser has already checked that every field is filled in and the email looks real.
    // { name, email, password } on the Join page, { email, password } on Log in.
    const details = Object.fromEntries(new FormData(event.currentTarget))
    setPasswordError('')
    setFormError('')

    // New accounts need a long enough password. (At login we don't judge an existing password.)
    if (mode === 'join' && details.password.length < MIN_PASSWORD_LENGTH) {
      setPasswordError(`Your password needs at least ${MIN_PASSWORD_LENGTH} characters.`)
      return
    }

    setIsSending(true)
    try {
      // The answer is the account, { id, name, email }. Tell the whole site who's logged in now.
      const account = await postJson(ENDPOINTS[mode], details)
      setUser(account)
    } catch (error) {
      // The server's own words, like "Wrong email or password."
      setFormError(error.message)
    } finally {
      setIsSending(false)
    }
  }

  // Logged in already, or just now: this page isn't for you any more. Go back where you came from, or to
  // the library. `replace` swaps /login for that page in the history, so Back doesn't bring you to the form.
  if (user) return <Navigate to={backTo} replace />

  return (
    <Container className="grid gap-12 py-12 lg:grid-cols-2 lg:items-center lg:py-16">
      {/* LEFT: the form */}
      <div className="mx-auto w-full max-w-[420px] lg:mx-0">
        <p className="text-[11px] font-bold">{copy.eyebrow}</p>
        <h1 className="mt-4 font-serif text-[36px] leading-tight text-balance sm:text-[42px]">{copy.title}</h1>
        <p className="mt-3 text-[15px] leading-snug text-muted">{copy.intro}</p>

        <form onSubmit={handleSubmit} className="mt-8 flex flex-col gap-5">
          {mode === 'join' && (
            <div>
              <label htmlFor="name" className={labelClass}>
                Name
              </label>
              <input id="name" name="name" autoComplete="name" required placeholder="Your name" className={inputClass} />
            </div>
          )}

          <div>
            <label htmlFor="email" className={labelClass}>
              Email
            </label>
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              required
              placeholder="you@example.com"
              className={inputClass}
            />
          </div>

          <div>
            <div className="flex items-baseline justify-between">
              <label htmlFor="password" className={labelClass}>
                Password
              </label>
              {mode === 'login' && (
                <Link to="/forgot-password" className="text-[11px] text-muted hover:text-forest">
                  Forgot password?
                </Link>
              )}
            </div>
            <div className="relative">
              <input
                id="password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                required
                minLength={mode === 'join' ? MIN_PASSWORD_LENGTH : undefined}
                placeholder={mode === 'join' ? `At least ${MIN_PASSWORD_LENGTH} characters` : ''}
                aria-invalid={passwordError ? true : undefined}
                aria-describedby={passwordError ? 'password-error' : undefined}
                className={`${inputClass} pr-16`}
              />
              <button
                type="button"
                className="absolute right-0 bottom-0 h-12 cursor-pointer px-4 text-xs font-medium text-muted hover:text-forest"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                onClick={() => setShowPassword(!showPassword)}
              >
                {showPassword ? 'Hide' : 'Show'}
              </button>
            </div>
            {passwordError && (
              <p id="password-error" role="alert" className="mt-2 text-xs text-rust">
                {passwordError}
              </p>
            )}
          </div>

          {/* Greyed out while we wait, so a second click can't send the form twice. */}
          <Button type="submit" disabled={isSending} className="mt-2 w-full disabled:cursor-wait disabled:opacity-70">
            {isSending ? copy.sendingButton : copy.button}
          </Button>
        </form>

        {/* What went wrong, in the server's words, like "An account with this email already exists." */}
        {formError && (
          <p role="alert" className="mt-4 rounded-control bg-mist px-4 py-3 text-xs leading-relaxed text-rust">
            {formError}
          </p>
        )}

        <p className="mt-6 text-sm text-muted">
          {copy.switchText}{' '}
          {/* state: switching between Log in and Join keeps the page to come back to. */}
          <Link to={copy.switchTo} state={location.state} className="font-medium text-forest hover:underline">
            {copy.switchLink}
          </Link>
        </p>
        {mode === 'join' && <p className="mt-2 text-xs text-muted">Free to join. Made for the love of reading.</p>}
      </div>

      {/* RIGHT: the same tilted covers as the home page (wide screens only) */}
      <div className="hidden justify-end lg:flex">
        <FeaturedCovers />
      </div>
    </Container>
  )
}

export default AuthPage
