import Button from '../ui/Button'
import Notice from '../ui/Notice'

// For the upload pages, when the visitor may not upload: logged out, or a reader.
// `here` is this page's address, to come back to after logging in.
const UploaderNotice = ({ user, here }) => {
  if (user === null) {
    return (
      <Notice
        label="UPLOAD A BOOK"
        title="Log in to upload a book."
        text="Publishers and admins upload EPUBs here, and check them before they go on Shelf."
      >
        <Button to="/login" state={{ from: here }}>
          Log in
        </Button>
      </Notice>
    )
  }
  return (
    <Notice
      label="UPLOAD A BOOK"
      title="Uploading books is for publishers."
      text="Publishers add the books they publish to Shelf. Apply to become one, and an admin will check it."
    >
      <Button to="/publisher">Become a publisher</Button>
    </Notice>
  )
}

export default UploaderNotice
