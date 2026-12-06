import Container from '../ui/Container'

const LibraryIntro = ({ total }) => {
  return (
    <section>
      <Container className="flex flex-col gap-3 pt-8 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="text-[10px] font-bold text-muted">DISCOVER YOUR NEXT CHAPTER</p>
          <h1 className="mt-2.5 font-serif text-[40px] leading-tight sm:text-[51px]">The library</h1>
          <p className="mt-2 text-[15px] text-muted">
            Timeless stories, curious ideas, and a little something for every reader.
          </p>
        </div>
        {/* Until the API answers, we don't know the number yet, so leave the line out. */}
        {total !== undefined && <p className="shrink-0 text-xs text-muted">{total} books. Endless places to go.</p>}
      </Container>
    </section>
  )
}

export default LibraryIntro
