import { Link } from 'react-router'
import { MOOD_GENRES } from '../../data/books'
import Container from '../ui/Container'

const GenreGrid = () => {
  return (
    <section className="pt-6 pb-10">
      <Container>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="font-serif text-[28px] leading-tight sm:text-[32px]">Where will your curiosity take you?</h2>
          <Link to="/library" className="shrink-0 text-sm font-medium hover:underline">
            Browse all genres ↗
          </Link>
        </div>

        <ul className="mt-7 grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
          {MOOD_GENRES.map((genre) => (
            <li key={genre.label}>
              <Link
                to={genre.to}
                className="relative block h-28 rounded-control px-[23px] pt-[21px] transition hover:brightness-95"
                style={{ backgroundColor: genre.bg }}
              >
                <p className="font-serif text-[25px] leading-tight">{genre.label}</p>
                <p className="mt-4 text-xs text-muted">{genre.tagline}</p>
                <span aria-hidden="true" className="absolute top-[23px] right-[23px] text-[23px] leading-none">
                  ↗
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </Container>
    </section>
  )
}

export default GenreGrid
