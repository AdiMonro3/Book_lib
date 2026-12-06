import Button from '../ui/Button'
import Container from '../ui/Container'

const ClassicsShelf = () => {
  return (
    <section className="pt-2.5 pb-10">
      <Container>
        <div className="flex flex-col gap-20 rounded-panel bg-forest px-6 py-9 sm:px-[42px] xl:flex-row xl:gap-0">
          {/* LEFT: the pitch */}
          <div className="xl:w-[668px] xl:shrink-0">
            <p className="text-[10px] font-bold text-lime">FROM THE CLASSICS SHELF</p>
            <h2 className="mt-4 font-serif text-[32px] leading-tight text-paper sm:text-[39px]">
              Curiouser and curiouser.
            </h2>
            <p className="mt-4 text-[15px] leading-snug text-fog">
              Follow Alice down the rabbit hole into a world where nothing
              <br className="hidden md:block" /> is quite as it seems. Some stories never lose their wonder.
            </p>
            <p className="mt-5 text-xs text-fog">Alice’s Adventures in Wonderland · Lewis Carroll</p>

            <div className="mt-8 flex flex-wrap items-center gap-5">
              <Button variant="accent" to="/books/alices-adventures-in-wonderland">
                Start reading →
              </Button>
              <p className="text-xs text-fog">A 12-chapter adventure</p>
            </div>
          </div>

          {/* RIGHT: the quote, with a big decorative quote mark hanging above-left of it */}
          <figure className="relative xl:mt-[71px] xl:w-[432px]">
            <span
              aria-hidden="true"
              className="absolute -top-[52px] left-0 font-serif text-[130px] leading-none text-moss xl:-left-[61px]"
            >
              “
            </span>
            <blockquote className="relative font-serif text-[22px] leading-tight text-cream italic sm:text-[27px]">
              And what is the use of a book,
              <br className="hidden sm:block" /> thought Alice, without
              <br className="hidden sm:block" /> pictures or conversations?
            </blockquote>
            <figcaption className="mt-12 text-[9px] font-medium text-lime">
              CHAPTER I · DOWN THE RABBIT-HOLE
            </figcaption>
          </figure>
        </div>
      </Container>
    </section>
  )
}

export default ClassicsShelf
