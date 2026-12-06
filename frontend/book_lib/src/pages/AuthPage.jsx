import { useState } from 'react'
import { Link } from 'react-router'
import FeaturedCovers from '../components/landing/FeaturedCovers'
import Button from '../components/ui/Button'
import Container from '../components/ui/Container'

// One page, two modes: "login" (/login) and "join" (/join). Only the words differ.
const COPY = {
  login: {
    eyebrow: 'WELCOME BACK',
    title: 'Log in to your shelf.',
    intro: 'Pick up right where you left off.',
    button: 'Log in',
    switchText: 'New to Shelf?',
    switchLink: 'Create a free account',
    switchTo: '/join',
  },
  join: {
    eyebrow: 'JOIN FOR FREE',
    title: 'Start your reading life.',
    intro: 'Build your own bookshelf, save your favorites, and find your way back to every story.',
    button: 'Create free account',
    switchText: 'Already have an account?',
    switchLink: 'Log in',
    switchTo: '/login',
  },
}

const labelClass = 'text-xs font-medium'
const inputClass =
  'mt-2 h-12 w-full rounded-control border border-rule bg-white px-4 text-sm outline-none transition-colors placeholder:text-muted focus:border-forest user-invalid:border-rust aria-invalid:border-rust'

const MIN_PASSWORD_LENGTH = 8

const AuthPage = ({ mode }) => {
  const copy = COPY[mode]
  const [showPassword, setShowPassword] = useState(false)
  const [passwordError, setPasswordError] = useState('')
  const [submitted, setSubmitted] = useState(false)

  const handleSubmit = (event) => {
    event.preventDefault()
    // The browser has already checked that every field is filled in and the email looks real.
    const password = new FormData(event.currentTarget).get('password')

    // New accounts need a long enough password. (At login we don't judge an existing password.)
    if (mode === 'join' && password.length < MIN_PASSWORD_LENGTH) {
      setPasswordError(`Your password needs at least ${MIN_PASSWORD_LENGTH} characters.`)
      setSubmitted(false)
      return
    }

    setPasswordError('')
    // When the backend exists, this is where we send the details to it, e.g.
    //   fetch('/api/login', { method: 'POST', body: new FormData(event.currentTarget) })
    setSubmitted(true)
  }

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

          <Button type="submit" className="mt-2 w-full">
            {copy.button}
          </Button>
        </form>

        {/* There's no server yet, so be honest instead of pretending to sign in. */}
        {submitted && (
          <p role="status" className="mt-4 rounded-control bg-mist px-4 py-3 text-xs leading-relaxed">
            Thanks! Accounts aren’t switched on yet. Once the Shelf server is connected, this form will{' '}
            {mode === 'login' ? 'log you in' : 'create your account'}.
          </p>
        )}

        <p className="mt-6 text-sm text-muted">
          {copy.switchText}{' '}
          <Link to={copy.switchTo} className="font-medium text-forest hover:underline">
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
