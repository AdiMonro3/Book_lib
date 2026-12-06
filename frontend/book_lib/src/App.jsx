import { Route, Routes } from 'react-router'
import Layout from './components/layout/Layout'
import AddToShelfPage from './pages/AddToShelfPage'
import AuthPage from './pages/AuthPage'
import BookPage from './pages/BookPage'
import BookshelfPage from './pages/BookshelfPage'
import ComingSoon from './pages/ComingSoon'
import LandingPage from './pages/LandingPage'
import LibraryPage from './pages/LibraryPage'

const App = () => {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<LandingPage />} />
        <Route path="/library" element={<LibraryPage />} />
        <Route path="/books/:bookId" element={<BookPage />} />
        <Route path="/books/:bookId/shelves" element={<AddToShelfPage />} />
        <Route path="/bookshelf" element={<BookshelfPage />} />
        <Route path="/login" element={<AuthPage key="login" mode="login" />} />
        <Route path="/join" element={<AuthPage key="join" mode="join" />} />
        <Route path="*" element={<ComingSoon />} />
      </Route>
    </Routes>
  )
}

export default App
