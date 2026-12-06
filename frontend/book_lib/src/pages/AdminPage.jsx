import { useState } from 'react'
import { useAuth } from '../auth/AuthContext'
import ApplicationCard from '../components/admin/ApplicationCard'
import LibraryStatus from '../components/library/LibraryStatus'
import Button from '../components/ui/Button'
import Container from '../components/ui/Container'
import Notice from '../components/ui/Notice'
import useApi from '../hooks/useApi'

// Newest decision first. Dates are compared as dates: the API's text can carry different time zones.
const byDecisionDate = (a, b) => new Date(b.decidedAt) - new Date(a.decidedAt)

// The applications to become a publisher: the waiting ones to decide on, then the decided ones.
const ApplicationsReview = () => {
  const { data, error } = useApi('/api/admin/applications')
  // Applications decided on this page since it loaded, by id, as the API returned them.
  const [changed, setChanged] = useState({})

  const applications = data?.map((application) => changed[application.id] ?? application)
  const waiting = applications?.filter((application) => application.status === 'pending')
  const decided = applications?.filter((application) => application.status !== 'pending').sort(byDecisionDate)

  const handleChange = (application) => setChanged((old) => ({ ...old, [application.id]: application }))

  return (
    <>
      <section>
        <Container className="flex flex-col gap-3 pt-8 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="text-[10px] font-bold text-muted">ADMIN</p>
            <h1 className="mt-2.5 font-serif text-[40px] leading-tight sm:text-[51px]">Publisher applications</h1>
            <p className="mt-2 max-w-2xl text-[15px] text-muted">
              Approving makes the account a publisher and gives it the books it asked for. Rejecting needs a reason, which the
              applicant sees.
            </p>
          </div>
          {waiting && <p className="shrink-0 text-xs text-muted">{waiting.length} waiting</p>}
        </Container>
      </section>

      <Container className="mt-9 pb-16">
        {/* One column, as wide as a card reads comfortably. */}
        <div className="max-w-4xl">
        {!applications ? (
          <LibraryStatus error={error} loadingText="Opening the applications…" />
        ) : (
          <>
            <h2 className="font-serif text-[28px] leading-tight">Waiting for review</h2>
            {waiting.length === 0 ? (
              <p className="mt-4 rounded-control bg-mist px-6 py-10 text-center text-sm text-muted">
                Nothing is waiting. New applications appear here.
              </p>
            ) : (
              <div className="mt-5 flex flex-col gap-5">
                {waiting.map((application) => (
                  <ApplicationCard key={application.id} application={application} onChange={handleChange} />
                ))}
              </div>
            )}

            {decided.length > 0 && (
              <>
                <h2 className="mt-14 font-serif text-[28px] leading-tight">Decided</h2>
                <div className="mt-5 flex flex-col gap-5">
                  {decided.map((application) => (
                    <ApplicationCard key={application.id} application={application} onChange={handleChange} />
                  ))}
                </div>
              </>
            )}
          </>
        )}
        </div>
      </Container>
    </>
  )
}

// /admin: for admins only (an admin is made with the admin command, backend/src/backend/admin.py).
const AdminPage = () => {
  const { user } = useAuth()

  // Still asking the API who's logged in.
  if (user === undefined) {
    return (
      <Container className="pb-10">
        <LibraryStatus loadingText="Opening the applications…" />
      </Container>
    )
  }

  if (user === null) {
    return (
      <Notice label="ADMIN" title="Log in to review applications." text="Admins approve or reject the applications to become a publisher.">
        <Button to="/login" state={{ from: '/admin' }}>
          Log in
        </Button>
      </Notice>
    )
  }

  if (!user.isAdmin) {
    return (
      <Notice label="ADMIN" title="This page is for admins." text="Admins approve or reject the applications to become a publisher.">
        <Button to="/">Go to the home page</Button>
      </Notice>
    )
  }

  return <ApplicationsReview />
}

export default AdminPage
