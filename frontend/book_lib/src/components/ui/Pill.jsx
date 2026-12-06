import { Link } from 'react-router'

const Pill = ({ to, children }) => {
  return (
    <Link
      to={to}
      className="inline-flex h-[34px] items-center rounded-chip border border-rule px-4 text-xs transition-colors hover:bg-sage"
    >
      {children}
    </Link>
  )
}

export default Pill