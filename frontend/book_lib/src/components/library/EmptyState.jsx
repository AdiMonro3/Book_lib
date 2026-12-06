import Button from '../ui/Button'

const EmptyState = ({ onReset }) => {
  return (
    <div className="mt-6 flex flex-col items-center rounded-control bg-mist px-6 py-16 text-center">
      <p className="font-serif text-2xl">No stories match those filters yet.</p>
      <p className="mt-2 text-sm text-muted">Try another genre, a wider year range, or a different search.</p>
      <Button className="mt-6" onClick={onReset}>
        Reset all
      </Button>
    </div>
  )
}

export default EmptyState
