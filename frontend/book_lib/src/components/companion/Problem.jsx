import { Link } from 'react-router'

/**
 * What went wrong, in the API's own words ("The reading companion isn't ready for this book yet.",
 * "Not logged in.", "The companion couldn't answer: Your credit balance is too low…"). When it's
 * a login that's missing, a link to log in comes with it.
 */
const Problem = ({ error }) => (
  <p role="alert" className="rounded-[5px] bg-(--reader-box) px-4 py-3 text-[13px] text-(--reader-ink)">
    {error.message}
    {error.status === 401 && (
      <>
        {' '}
        <Link to="/login" className="font-medium underline underline-offset-2">
          Log in
        </Link>
      </>
    )}
  </p>
)

export default Problem
