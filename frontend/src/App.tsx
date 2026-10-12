import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import heroImg from './assets/hero.png'
import Admin from './Admin'
import ResetPassword from './ResetPassword'

type User = { name: string; email?: string; org: string; isAdmin: boolean }

function App() {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetch('/auth/me')
      .then((r) => (r.ok ? r.json() : null))
      .then(setUser)
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <p>Loading…</p>

  // Backend redirects to "/" after login/logout, so "/" sends signed-in users to the dashboard.
  return (
    <BrowserRouter>
      <Routes>
        <Route
          path="/"
          element={
            user ? (
              <Navigate to="/dashboard" replace />
            ) : (
              <>
                <img src={heroImg} alt="" width={200} />
                <h1>Armstrong Environment Monitor</h1>
                <a href="/auth/login">Log in</a>
              </>
            )
          }
        />
        <Route
          path="/dashboard"
          element={
            user ? (
              <>
                <p>Organization: {user.org}</p>
                <p>Username: {user.name}</p>
                <p>Email: {user.email ?? '—'}</p>
                <ResetPassword />
                {user.isAdmin && <a href="/members">Manage members</a>}
                <a href="/auth/logout">Log out</a>
              </>
            ) : (
              <Navigate to="/" replace />
            )
          }
        />
        <Route path="/members" element={user ? <Admin /> : <Navigate to="/" replace />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
