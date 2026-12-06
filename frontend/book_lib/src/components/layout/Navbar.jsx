import { useState } from 'react'
import { Link, NavLink } from 'react-router'
import searchIcon from '../../assets/icons/search.svg'
import { useAuth } from '../../auth/AuthContext'
import Button from '../ui/Button'
import Container from '../ui/Container'

const NAV_LINKS = [
  { label: 'Discover', to: '/' },
  { label: 'Library', to: '/library' },
  { label: 'My bookshelf', to: '/bookshelf' },
]

// Publishers get a link to the page where they upload their books' covers, and admins one to the
// page where they review applications. (Readers find "For publishers" in the footer.)
const linksFor = (user) => [
  ...NAV_LINKS,
  ...(user?.role === 'publisher' ? [{ label: 'Publisher', to: '/publisher' }] : []),
  ...(user?.isAdmin ? [{ label: 'Admin', to: '/admin' }] : []),
]

const linkClass = ({ isActive }) =>
  isActive ? 'font-bold text-forest' : 'text-muted transition-colors hover:text-forest'

const mobileLinkClass = ({ isActive }) =>
  `block py-3 text-base ${isActive ? 'font-bold text-forest' : 'text-muted'}`

const Navbar = () => {
  const [menuOpen, setMenuOpen] = useState(false)
  const closeMenu = () => setMenuOpen(false)
  const { user, logOut } = useAuth()
  const links = linksFor(user)

  const handleLogOut = async () => {
    closeMenu()
    try {
      await logOut()
    } catch (error) {
      // The server never got the message, so you're still logged in. Say why nothing changed.
      window.alert(error.message)
    }
  }

  return (
    <header>
      <Container>
        <div className="flex h-24 items-center border-b border-rule">
          {/* LEFT: logo */}
          <div className="flex flex-1 items-center gap-6">
            <Link to="/" className="font-serif text-[38px]" onClick={closeMenu}>
              Shelf
            </Link>
            <span className="hidden text-[9px] font-bold text-muted sm:block">YOUR NEXT CHAPTER</span>
          </div>

          {/* MIDDLE: page links (only on wide screens) */}
          {/* Closer together when a publisher or admin has extra links, so they still fit at 1024px. */}
          <nav aria-label="Main" className={`hidden text-sm lg:flex ${links.length > 3 ? 'gap-8 xl:gap-12' : 'gap-12'}`}>
            {links.map((link) => (
              <NavLink key={link.to} to={link.to} end={link.to === '/'} className={linkClass}>
                {link.label}
              </NavLink>
            ))}
          </nav>

          {/* RIGHT: search, log in, join, and the menu button on small screens */}
          <div className="flex flex-1 items-center justify-end gap-4 whitespace-nowrap sm:gap-8 lg:gap-12">
            <Link
              to="/library"
              state={{ focusSearch: true }}
              aria-label="Search the library"
              onClick={closeMenu}
            >
              <img src={searchIcon} alt="" className="size-[22px]" />
            </Link>
            {/* Nothing here while we're still asking the API, so the wrong links never flash up. */}
            {user === null && (
              <>
                <Link to="/login" className="hidden text-sm sm:block">
                  Log in
                </Link>
                <div className="hidden sm:block">
                  <Button to="/join">Join for free</Button>
                </div>
              </>
            )}
            {user && (
              <>
                <span className="hidden text-sm text-muted sm:block">Hi, {user.name.split(' ')[0]}</span>
                <button type="button" className="hidden cursor-pointer text-sm hover:text-forest sm:block" onClick={handleLogOut}>
                  Log out
                </button>
              </>
            )}

            <button
              type="button"
              className="-mr-2 cursor-pointer p-2 lg:hidden"
              aria-label={menuOpen ? 'Close menu' : 'Open menu'}
              aria-expanded={menuOpen}
              aria-controls="mobile-menu"
              onClick={() => setMenuOpen(!menuOpen)}
            >
              <svg viewBox="0 0 24 24" className="size-6" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
                {menuOpen ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 7h16M4 12h16M4 17h16" />}
              </svg>
            </button>
          </div>
        </div>

        {/* MOBILE MENU: only drawn while it's open, and never on wide screens */}
        {menuOpen && (
          <nav id="mobile-menu" aria-label="Main" className="border-b border-rule py-2 lg:hidden">
            {links.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.to === '/'}
                className={mobileLinkClass}
                onClick={closeMenu}
              >
                {link.label}
              </NavLink>
            ))}
            {user === null && (
              <div className="sm:hidden">
                <Link to="/login" className="block py-3 text-base text-muted" onClick={closeMenu}>
                  Log in
                </Link>
                <Button to="/join" className="my-3 w-full" onClick={closeMenu}>
                  Join for free
                </Button>
              </div>
            )}
            {user && (
              <div className="sm:hidden">
                <p className="py-3 text-base text-muted">Logged in as {user.name}</p>
                <button type="button" className="block cursor-pointer py-3 text-base" onClick={handleLogOut}>
                  Log out
                </button>
              </div>
            )}
          </nav>
        )}
      </Container>
    </header>
  )
}

export default Navbar
