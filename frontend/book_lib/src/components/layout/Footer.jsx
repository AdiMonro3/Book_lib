import React from 'react'
import { Link } from 'react-router'
import Container from '../ui/Container'

const FOOTER_COLUMN=[
    {
        title : 'Discover',
        links: [
            { label: 'All books', to: '/library' },
            { label: 'Genres', to: '/library' },
            { label: 'The classics', to: '/library' },
        ],
    },
    {
        title: 'Your library',
        links: [
            { label: 'My bookshelf', to: '/bookshelf' },
            { label: 'Saved books', to: '/bookshelf' },
            { label: 'Reading history', to: '/bookshelf' },
        ],
    },
    {
        title: 'About Shelf',
        links: [
            { label: 'Our story', to: '/about' },
            { label: 'Help & support', to: '/help' },
            { label: 'Get in touch', to: '/contact' },
            { label: 'For publishers', to: '/publisher' },
        ],
    },
]
const YEAR = new Date().getFullYear()

const Footer = () => {
  return (
    <footer>
        <Container>
            <div className="border-t border-rule py-7">
                {/* TOP ROW: logo on the left, link columns on the right */}
                <div className="flex flex-col gap-10 lg:flex-row lg:justify-between">
                <div>
                    <Link to="/" className="font-serif text-[38px]">
                    Shelf
                    </Link>
                    <p className="mt-1 text-[13px] text-muted">
                    A home for curious minds
                    <br />
                    and well-loved stories.
                    </p>
                </div>
                <div className ="grid grid-cols-2 gap-8 sm:grid-cols-3 lg:mt-3 lg:w-[705px]">
                    {FOOTER_COLUMN.map((column) => (
                    <div key={column.title}>
                        <h2 className="text-[13px] font-bold">{column.title}</h2>
                        <ul className="mt-5 flex flex-col gap-3">
                        {column.links.map((link) => (
                            <li key={link.label}>
                            <Link to={link.to} className="text-xs text-muted transition-colors hover:text-forest">
                                {link.label}
                            </Link>
                            </li>
                        ))}
                        </ul>
                    </div>
                    ))}
                </div>
                </div>
                {/* BOTTOM ROW: copyright on the left, legal links on the right */}
                <div className="mt-14 flex flex-col gap-2 text-[11px] text-muted sm:flex-row sm:justify-between">
                    <p>© {YEAR} Shelf. A new chapter, every day.</p>
                    <div className="flex gap-4">
                    <Link to="/privacy" className="hover:text-forest">
                        Privacy policy
                    </Link>
                    <span>·</span>
                    <Link to="/terms" className="hover:text-forest">
                        Terms of use
                    </Link>
                    </div>
                </div>
            </div>
        </Container>
    </footer>
  )
}

export default Footer
