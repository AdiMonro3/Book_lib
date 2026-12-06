import Container from '../ui/Container'

const BENEFITS = [
  { number: '01', title: 'A library without limits', text: 'Explore at your own pace' },
  { number: '02', title: 'Read right here', text: 'No downloads, just good stories' },
  { number: '03', title: 'Your place, always saved', text: 'Pick up where you left off' },
]

const BenefitsStrip = () => {
  return (
    <section className="bg-mist">
      <Container>
        <ul className="grid gap-5 py-6 md:h-[88px] md:grid-cols-3 md:items-center md:gap-0 md:py-0 xl:grid-cols-[440px_440px_1fr]">
          {BENEFITS.map((benefit) => (
            <li key={benefit.number} className="flex items-center">
              <span className="w-[50px] shrink-0 font-serif text-2xl">{benefit.number}</span>
              <div>
                <p className="text-sm font-medium">{benefit.title}</p>
                <p className="mt-1 text-xs text-muted">{benefit.text}</p>
              </div>
            </li>
          ))}
        </ul>
      </Container>
    </section>
  )
}

export default BenefitsStrip
