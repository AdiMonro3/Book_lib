import { useNavigate } from 'react-router'
import { HERO_CATEGORIES } from '../../data/books'
import Container from '../ui/Container'
import Pill from '../ui/Pill'
import FeaturedCovers from './FeaturedCovers'
import SearchBar from '../ui/SearchBar'

const Hero = () => {
  const navigate = useNavigate()

  const handleSearch = (query) => {
    if (query) {
      navigate(`/library?q=${encodeURIComponent(query)}`)
    } else {
      navigate('/library')
    }
  }

  return (
    <section>
      <Container className="flex flex-col gap-12 py-6 xl:flex-row xl:items-start xl:gap-9">
        {/* LEFT: words, search and categories */}
        <div className="xl:w-[620px] xl:shrink-0 xl:pt-8">
          <p className="text-[11px] font-bold">A LITTLE CURIOSITY. ENDLESS POSSIBILITIES.</p>

          <h1 className="mt-5 font-serif text-[32px] leading-tight sm:text-[48px] md:text-[64px]">
            Between the covers,
            <br />
            a world awaits.
          </h1>

          <p className="mt-4 text-[17px] text-muted">
            Discover timeless stories, find a new favorite, and get lost
            <br className="hidden md:block" /> in a good book. Your next chapter starts right here.
          </p>

          <SearchBar buttonLabel="Find a book" onSearch={handleSearch} className="mt-9 max-w-[565px]" />

          <div className="mt-5 flex flex-wrap items-center gap-3">
            <span className="mr-5 text-[10px] font-bold text-muted">EXPLORE</span>
            {HERO_CATEGORIES.map((category) => (
              <Pill key={category.label} to={category.to}>
                {category.label}
              </Pill>
            ))}
          </div>
        </div>

        {/* RIGHT: three tilted covers */}
        <FeaturedCovers />
      </Container>
    </section>
  )
}

export default Hero