import searchIcon from '../../assets/icons/search.svg'
import Button from './Button'

const SearchBar = ({ buttonLabel = 'Search', defaultValue = '', onSearch, autoFocus = false, className = '' }) => {
  const handleSubmit = (event) => {
    event.preventDefault()
    const formData = new FormData(event.currentTarget)
    const query = formData.get('q').trim()
    onSearch(query)
  }

  return (
    <form
      role="search"
      onSubmit={handleSubmit}
      className={`flex items-center gap-3 rounded-control border border-rule bg-white py-1.5 pr-1.5 pl-[18px] transition-colors focus-within:border-forest ${className}`}
    >
      <img src={searchIcon} alt="" className="size-[22px] shrink-0" />
      <input
        type="search"
        name="q"
        defaultValue={defaultValue}
        autoFocus={autoFocus}
        placeholder="Search by title, author, or keyword"
        aria-label="Search books"
        className="h-12 min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-muted"
      />
      <Button type="submit">{buttonLabel}</Button>
    </form>
  )
}

export default SearchBar