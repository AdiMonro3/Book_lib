import { useAuth } from '../../auth/AuthContext'
import Button from '../ui/Button'
import Container from '../ui/Container'

const ReadingInvitation = () => {
  const { user } = useAuth()

  return (
    <section className="pt-8 pb-16">
      <Container className="flex flex-col gap-8 xl:flex-row">
        <h2 className="font-serif text-[34px] leading-tight sm:text-[42px] xl:w-[710px] xl:shrink-0">
          A little less scrolling.
          <br />
          A little more story.
        </h2>

        <div className="xl:max-w-[550px] xl:pt-3">
          <p className="text-[15px] leading-snug text-muted">
            Make space for a good book. Build your own bookshelf,
            <br className="hidden md:block" /> save your favorites, and find your way back to every story.
          </p>
          {/* Only for people we know aren't logged in. While we're still asking (undefined), show nothing, like the navbar. */}
          {user === null && (
            <>
              <Button to="/join" className="mt-8">
                Create your free account →
              </Button>
              <p className="mt-5 text-xs text-muted">Free to join. Made for the love of reading.</p>
            </>
          )}
          {/* Logged in: they already have an account, so point them at the books instead. */}
          {user && (
            <Button to="/library" className="mt-8">
              Browse the library →
            </Button>
          )}
        </div>
      </Container>
    </section>
  )
}

export default ReadingInvitation
