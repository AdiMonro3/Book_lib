import { useState } from 'react'
import Button from '../ui/Button'

// The API allows shelf names of 1–40 characters.
const MAX_LENGTH = 40

// A small form for a shelf's name: making a new shelf, or renaming one.
// onSubmit(name) talks to the API. If it fails, the API's message appears and the form stays open;
// if it works, the parent closes the form.
const ShelfNameForm = ({ initialName = '', submitLabel, onSubmit, onCancel }) => {
  const [isSending, setIsSending] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (event) => {
    event.preventDefault()
    const name = new FormData(event.currentTarget).get('name').trim()
    if (!name) {
      setError('Give the shelf a name.')
      return
    }

    setIsSending(true)
    setError('')
    try {
      await onSubmit(name)
    } catch (error) {
      // Like "You already have a shelf called “Fiction”."
      setError(error.message)
      setIsSending(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="mt-3 max-w-md">
      <div className="flex flex-wrap items-center gap-3">
        <input
          name="name"
          defaultValue={initialName}
          maxLength={MAX_LENGTH}
          aria-label="Shelf name"
          aria-invalid={error ? true : undefined}
          placeholder="Shelf name, like Favourites"
          // The form appears because someone asked for it, so the cursor goes straight into the box.
          autoFocus
          onKeyDown={(event) => event.key === 'Escape' && onCancel()}
          // At least 192px wide: where that doesn't fit beside the buttons (the sidebar), they move below.
          className="h-12 min-w-48 flex-1 rounded-control border border-rule bg-white px-3 text-sm outline-none placeholder:text-muted focus:border-forest aria-invalid:border-rust"
        />
        <Button type="submit" disabled={isSending} className="px-6 disabled:cursor-wait disabled:opacity-70">
          {isSending ? 'Saving…' : submitLabel}
        </Button>
        <button type="button" className="cursor-pointer text-sm text-muted hover:text-forest" onClick={onCancel}>
          Cancel
        </button>
      </div>
      {error && (
        <p role="alert" className="mt-2 text-xs text-rust">
          {error}
        </p>
      )}
    </form>
  )
}

export default ShelfNameForm
