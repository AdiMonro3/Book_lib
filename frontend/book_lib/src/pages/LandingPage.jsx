import BenefitsStrip from '../components/landing/BenefitsStrip'
import ClassicsShelf from '../components/landing/ClassicsShelf'
import GenreGrid from '../components/landing/GenreGrid'
import Hero from '../components/landing/Hero'
import PopularBooks from '../components/landing/PopularBooks'
import ReadingInvitation from '../components/landing/ReadingInvitation'

const LandingPage = () => {
  return (
    <>
      <Hero />
      <BenefitsStrip />
      <PopularBooks />
      <GenreGrid />
      <ClassicsShelf />
      <ReadingInvitation />
    </>
  )
}

export default LandingPage
