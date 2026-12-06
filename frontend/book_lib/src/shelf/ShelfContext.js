import { createContext, useContext } from 'react'

/**
 * The logged-in reader's bookshelf, shared with every component inside <ShelfProvider>.
 * The value is { books, error, isSaved, save, remove }; ShelfProvider.jsx fills it in.
 */
export const ShelfContext = createContext(null)

/** Read the bookshelf from any component: const { books, save } = useShelf() */
export const useShelf = () => {
  const shelf = useContext(ShelfContext)
  // null means there's no <ShelfProvider> above this component, which is a mistake in the code.
  if (shelf === null) throw new Error('useShelf() only works inside <ShelfProvider>.')
  return shelf
}
