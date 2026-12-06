import { useLocation } from 'react-router'
import BookGrid from '../components/library/BookGrid'
import EmptyState from '../components/library/EmptyState'
import FilterSidebar from '../components/library/FilterSidebar'
import LibraryIntro from '../components/library/LibraryIntro'
import ResultsHeader from '../components/library/ResultsHeader'
import Container from '../components/ui/Container'
import SearchBar from '../components/ui/SearchBar'
import { BOOKS } from '../data/books'
import useLibraryFilters from '../hooks/useLibraryFilters'
import { countByGenre, filterBooks, sortBooks } from '../lib/catalog'

const LibraryPage = () => {
  const location = useLocation()
  const { filters, setQuery, toggleGenre, clearGenres, setYearPreset, setYearRange, setSort, resetAll } =
    useLibraryFilters()

  // The grid: books that pass every filter, in the chosen order.
  const results = sortBooks(filterBooks(BOOKS, filters), filters.sort)

  // The sidebar counts: books that pass every filter EXCEPT the genre checkboxes,
  // so each number shows how many books that genre would add.
  const booksForCounts = filterBooks(BOOKS, { ...filters, genres: [] })
  const genreCounts = countByGenre(booksForCounts)

  return (
    <>
      <LibraryIntro total={BOOKS.length} />

      <Container className="mt-9">
        {/* key: when the search changes from outside (Reset all, Back button), rebuild the box with the new text */}
        <SearchBar
          key={filters.q}
          buttonLabel="Search books"
          defaultValue={filters.q}
          onSearch={setQuery}
          autoFocus={location.state?.focusSearch === true}
        />
      </Container>

      <Container className="mt-6 flex flex-col gap-8 pb-10 lg:flex-row lg:gap-10 xl:gap-[66px]">
        <FilterSidebar
          filters={filters}
          genreCounts={genreCounts}
          genreTotal={booksForCounts.length}
          onToggleGenre={toggleGenre}
          onClearGenres={clearGenres}
          onYearPreset={setYearPreset}
          onYearRange={setYearRange}
          onReset={resetAll}
        />

        <section aria-label="Results" className="min-w-0 flex-1">
          <ResultsHeader
            title={filters.q ? `Results for “${filters.q}”` : 'All books'}
            shown={results.length}
            total={BOOKS.length}
            sort={filters.sort}
            onSortChange={setSort}
          />
          {results.length > 0 ? <BookGrid books={results} /> : <EmptyState onReset={resetAll} />}
        </section>
      </Container>
    </>
  )
}

export default LibraryPage
