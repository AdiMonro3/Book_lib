import { Link } from 'react-router'
import { useAuth } from '../../auth/AuthContext'
import useApi from '../../hooks/useApi'
import BookCover from '../books/BookCover'

// The books you've started, with where you are in each. Asked for only when someone is logged in.
const StartedBooks = ({ heading }) => {
  const { data: started } = useApi('/api/me/reading')
  if (!started?.length) return null

  return (
    <section aria-labelledby="continue-reading">
      <h2 id="continue-reading" className={heading}>
        Continue reading
      </h2>
      <ul className="mt-5 grid gap-x-8 gap-y-6 sm:grid-cols-2 lg:grid-cols-3">
        {started.slice(0, 6).map((item) => (
          <li key={item.book.id}>
            <Link to={`/books/${encodeURIComponent(item.book.id)}/read`} className="group flex items-center gap-4">
              <div aria-hidden="true" className="w-[64px] shrink-0">
                <BookCover book={item.book} className="max-w-none" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="leading-tight font-medium group-hover:underline">{item.book.title}</p>
                <p className="mt-1 truncate text-xs text-muted">{item.chapterName}</p>
                <div className="mt-3 h-[3px] bg-rule">
                  <div className="h-full bg-forest" style={{ width: `${item.percent}%` }} />
                </div>
                <p className="mt-1.5 text-[11px] text-muted">{item.percent}% of the book</p>
              </div>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

// "Continue reading" on the home page and the bookshelf. Nothing for visitors, or before you start a book.
const ContinueReading = ({ heading = 'font-serif text-[28px] leading-tight sm:text-[34px]' }) => {
  const { user } = useAuth()
  return user ? <StartedBooks heading={heading} /> : null
}

export default ContinueReading
