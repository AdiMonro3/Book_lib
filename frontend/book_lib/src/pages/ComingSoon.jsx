import Button from '../components/ui/Button'
import Container from '../components/ui/Container'

const ComingSoon = () => {
  return (
    <Container className="flex flex-col items-center py-32 text-center">
      <p className="text-[11px] font-bold text-muted">COMING SOON</p>
      <h1 className="mt-4 font-serif text-[42px]">This chapter is still being written.</h1>
      <p className="mt-3 text-muted">We’re working on this page. In the meantime, there’s plenty to read.</p>
      <Button to="/library" className="mt-8">
        Browse the library
      </Button>
    </Container>
  )
}

export default ComingSoon