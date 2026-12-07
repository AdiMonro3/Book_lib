import BenefitsStrip from '../components/landing/BenefitsStrip'
import ContinueReading from '../components/reading/ContinueReading'
import Container from '../components/ui/Container'
import ClassicsShelf from '../components/landing/ClassicsShelf'
import GenreGrid from '../components/landing/GenreGrid'
import Hero from '../components/landing/Hero'
import PopularBooks from '../components/landing/PopularBooks'
import ReadingInvitation from '../components/landing/ReadingInvitation'

const LandingPage = () => {
  return (
    <>
      <Hero />
      {/* Only for readers who've started a book: nothing at all otherwise. */}
      <Container className="empty:hidden [&:has(section)]:pt-12">
        <ContinueReading />
      </Container>
      <BenefitsStrip />
      <PopularBooks />
      <GenreGrid />
      <ClassicsShelf />
      <ReadingInvitation />
    </>
  )
}

export default LandingPage
