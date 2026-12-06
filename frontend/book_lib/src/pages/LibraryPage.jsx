import { useLocation } from 'react-router'
import BookGrid from '../components/library/BookGrid'
import EmptyState from '../components/library/EmptyState'
import FilterSidebar from '../components/library/FilterSidebar'
import LibraryIntro from '../components/library/LibraryIntro'
import LibraryStatus from '../components/library/LibraryStatus'
import ResultsHeader from '../components/library/ResultsHeader'
import Container from '../components/ui/Container'
import SearchBar from '../components/ui/SearchBar'
import useApi from '../hooks/useApi'
import useBooks from '../hooks/useBooks'
import useLibraryFilters from '../hooks/useLibraryFilters'

// Every book has exactly one genre, so the genre counts add up to the "All genres" number.
const sumOf = (counts) => Object.values(counts).reduce((sum, count) => sum + count, 0)

const LibraryPage = () => {
  const location = useLocation()
  const { filters, setQuery, toggleGenre, clearGenres, setYearPreset, setYearRange, setSort, resetAll } =
    useLibraryFilters()

  // The API does the searching, filtering, sorting and counting now.
  const { data, error, isLoading } = useBooks(filters)
  // The genre names for the sidebar and the book cards, in sidebar order. Asked for at the same time as the books.
  const { data: genres, error: genresError } = useApi('/api/genres')

  return (
    <>
      <LibraryIntro total={data?.total} />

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

      {/* The page needs both answers: books to show, and genre names to label them with. */}
      {data && genres ? (
        <Container className="mt-6 flex flex-col gap-8 pb-10 lg:flex-row lg:gap-10 xl:gap-[66px]">
          <FilterSidebar
            filters={filters}
            genres={genres}
            genreCounts={data.genreCounts}
            genreTotal={sumOf(data.genreCounts)}
            onToggleGenre={toggleGenre}
            onClearGenres={clearGenres}
            onYearPreset={setYearPreset}
            onYearRange={setYearRange}
            onReset={resetAll}
          />

          {/* While newer results load, keep the old ones on screen, faded. */}
          <section
            aria-label="Results"
            aria-busy={isLoading}
            className={`min-w-0 flex-1 transition-opacity ${isLoading ? 'opacity-60' : ''}`}
          >
            <ResultsHeader
              title={filters.q ? `Results for “${filters.q}”` : 'All books'}
              shown={data.books.length}
              total={data.total}
              sort={filters.sort}
              onSortChange={setSort}
            />
            {data.books.length > 0 ? (
              <BookGrid books={data.books} genres={genres} />
            ) : (
              <EmptyState onReset={resetAll} />
            )}
          </section>
        </Container>
      ) : (
        <Container className="pb-10">
          <LibraryStatus error={error ?? genresError} />
        </Container>
      )}
    </>
  )
}

export default LibraryPage