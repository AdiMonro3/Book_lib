import { useState } from 'react'
import { useAuth } from '../auth/AuthContext'
import ApplicationCard from '../components/admin/ApplicationCard'
import LibraryStatus from '../components/library/LibraryStatus'
import Button from '../components/ui/Button'
import Container from '../components/ui/Container'
import Notice from '../components/ui/Notice'
import UploadList from '../components/uploads/UploadList'
import YourUploads from '../components/uploads/YourUploads'
import useApi from '../hooks/useApi'

// Newest decision first. Dates are compared as dates: the API's text can carry different time zones.
const byDecisionDate = (a, b) => new Date(b.decidedAt) - new Date(a.decidedAt)

// Uploads sent for review: the waiting ones first, then the recently decided ones.
const BooksToReview = () => {
  const { data: uploads, error } = useApi('/api/admin/uploads')
  const waiting = uploads?.filter((upload) => upload.status === 'submitted')
  const decided = uploads?.filter((upload) => upload.status !== 'submitted')

  return (
    <section aria-labelledby="books-to-review">
      <h2 id="books-to-review" className="font-serif text-[32px] leading-tight">
        Books to review
      </h2>
      <p className="mt-2 text-sm text-muted">
        EPUBs publishers sent. Check each one, then publish it or reject it with a reason.
      </p>
      {!uploads ? (
        <LibraryStatus error={error} loadingText="Opening the uploads…" />
      ) : (
        <>
          <h3 className="mt-6 text-xs font-bold text-muted">WAITING ({waiting.length})</h3>
          {waiting.length === 0 ? (
            <p className="mt-3 rounded-control bg-mist px-6 py-8 text-center text-sm text-muted">Nothing is waiting. Uploads sent for review appear here.</p>
          ) : (
            <div className="mt-3">
              <UploadList uploads={waiting} forAdmin />
            </div>
          )}
          {decided.length > 0 && (
            <>
              <h3 className="mt-8 text-xs font-bold text-muted">RECENTLY DECIDED</h3>
              <div className="mt-3">
                <UploadList uploads={decided} forAdmin />
              </div>
            </>
          )}
        </>
      )}
    </section>
  )
}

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
    <section aria-labelledby="applications">
      <h2 id="applications" className="font-serif text-[32px] leading-tight">
        Publisher applications
      </h2>
      <p className="mt-2 text-sm text-muted">
        Approving makes the account a publisher and gives it the books it asked for. Rejecting needs a reason, which the
        applicant sees.
      </p>
      {!applications ? (
        <LibraryStatus error={error} loadingText="Opening the applications…" />
      ) : (
        <>
          <h3 className="mt-6 text-xs font-bold text-muted">WAITING ({waiting.length})</h3>
          {waiting.length === 0 ? (
            <p className="mt-3 rounded-control bg-mist px-6 py-8 text-center text-sm text-muted">
              Nothing is waiting. New applications appear here.
            </p>
          ) : (
            <div className="mt-3 flex flex-col gap-5">
              {waiting.map((application) => (
                <ApplicationCard key={application.id} application={application} onChange={handleChange} />
              ))}
            </div>
          )}

          {decided.length > 0 && (
            <>
              <h3 className="mt-8 text-xs font-bold text-muted">DECIDED</h3>
              <div className="mt-3 flex flex-col gap-5">
                {decided.map((application) => (
                  <ApplicationCard key={application.id} application={application} onChange={handleChange} />
                ))}
              </div>
            </>
          )}
        </>
      )}
    </section>
  )
}

// Everything an admin does: books to publish, their own uploads, and publisher applications.
const AdminDashboard = () => {
  return (
    <>
      <section>
        <Container className="flex flex-col gap-4 pt-8 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="text-[10px] font-bold text-muted">ADMIN</p>
            <h1 className="mt-2.5 font-serif text-[40px] leading-tight sm:text-[51px]">Review</h1>
            <p className="mt-2 max-w-2xl text-[15px] text-muted">
              Publish the books publishers upload, and decide who becomes a publisher.
            </p>
          </div>
          <Button to="/uploads/new" size="small" className="self-start md:self-auto">
            Upload an EPUB
          </Button>
        </Container>
      </section>

      <Container className="mt-10 pb-16">
        {/* One column, as wide as a card reads comfortably. */}
        <div className="flex max-w-4xl flex-col gap-16">
          <BooksToReview />
          <YourUploads />
          <ApplicationsReview />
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
        <LibraryStatus loadingText="Opening…" />
      </Container>
    )
  }

  if (user === null) {
    return (
      <Notice label="ADMIN" title="Log in to review." text="Admins publish the books publishers upload, and approve or reject applications to become a publisher.">
        <Button to="/login" state={{ from: '/admin' }}>
          Log in
        </Button>
      </Notice>
    )
  }

  if (!user.isAdmin) {
    return (
      <Notice label="ADMIN" title="This page is for admins." text="Admins publish the books publishers upload, and approve or reject applications to become a publisher.">
        <Button to="/">Go to the home page</Button>
      </Notice>
    )
  }

  return <AdminDashboard />
}

export default AdminPage
