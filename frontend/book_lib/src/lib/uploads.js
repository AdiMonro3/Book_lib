/** Small helpers for EPUB uploads. */

/** Publishers and admins may upload books. */
export const mayUpload = (user) => user?.role === 'publisher' || Boolean(user?.isAdmin)

/** Where an uploader's uploads are listed: the publisher page, or the admin page for admins. */
export const uploadsHome = (user) => (user?.role === 'publisher' ? '/publisher' : '/admin')
