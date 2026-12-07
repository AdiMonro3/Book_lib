import { Route, Routes } from 'react-router'
import Layout from './components/layout/Layout'
import AddToShelfPage from './pages/AddToShelfPage'
import AdminPage from './pages/AdminPage'
import AuthPage from './pages/AuthPage'
import BookPage from './pages/BookPage'
import BookshelfPage from './pages/BookshelfPage'
import ComingSoon from './pages/ComingSoon'
import LandingPage from './pages/LandingPage'
import LibraryPage from './pages/LibraryPage'
import PublisherPage from './pages/PublisherPage'
import ReaderPage from './pages/ReaderPage'
import ReviewUploadPage from './pages/ReviewUploadPage'
import UploadPage from './pages/UploadPage'

const App = () => {
  return (
    <Routes>
      {/* The reading room has its own bars, so it's outside the Layout (no navbar or footer). */}
      <Route path="/books/:bookId/read" element={<ReaderPage />} />
      <Route path="/books/:bookId/read/:chapter" element={<ReaderPage />} />

      <Route element={<Layout />}>
        <Route path="/" element={<LandingPage />} />
        <Route path="/library" element={<LibraryPage />} />
        <Route path="/books/:bookId" element={<BookPage />} />
        <Route path="/books/:bookId/shelves" element={<AddToShelfPage />} />
        <Route path="/bookshelf" element={<BookshelfPage />} />
        <Route path="/publisher" element={<PublisherPage />} />
        <Route path="/admin" element={<AdminPage />} />
        <Route path="/uploads/new" element={<UploadPage />} />
        <Route path="/uploads/:uploadId" element={<ReviewUploadPage />} />
        <Route path="/login" element={<AuthPage key="login" mode="login" />} />
        <Route path="/join" element={<AuthPage key="join" mode="join" />} />
        <Route path="*" element={<ComingSoon />} />
      </Route>
    </Routes>
  )
}

export default App
