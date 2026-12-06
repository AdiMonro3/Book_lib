import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import App from './App.jsx'
import AuthProvider from './auth/AuthProvider'
import ShelfProvider from './shelf/ShelfProvider'
import './index.css'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        {/* Inside AuthProvider, because the shelf depends on who's logged in. */}
        <ShelfProvider>
          <App />
        </ShelfProvider>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)
