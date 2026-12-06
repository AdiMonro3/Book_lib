import { createContext, useContext } from 'react'

/**
 * The logged-in reader's bookshelf, shared with every component inside <ShelfProvider>:
 * the saved books, the shelves they named (like "Favourites"), and the functions that change them.
 * ShelfProvider.jsx fills it in.
 */
export const ShelfContext = createContext(null)

/** Read the bookshelf from any component: const { books, save } = useShelf() */
export const useShelf = () => {
  const shelf = useContext(ShelfContext)
  // null means there's no <ShelfProvider> above this component, which is a mistake in the code.
  if (shelf === null) throw new Error('useShelf() only works inside <ShelfProvider>.')
  return shelf
}
