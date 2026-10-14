import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import Admin from './Admin'
import { apiRaw } from './lib/api'
import HeroPage from './pages/HeroPage'
import DashboardPage from './pages/DashboardPage'
import { currentUser } from './components/watermelon/tallie-dashboard/data'

type User = { name: string; email?: string; org: string; isAdmin: boolean; permissions: string[] }

function App() {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    apiRaw.get('/auth/me')
      .then((r) => (r.ok ? r.json() : null))
      .then((u) => {
        // ponytail: mutates the dashboard's mock user; swap for a context/prop if more fields are needed
        if (u) Object.assign(currentUser, { name: u.name, email: u.email ?? '', company: u.org, permissions: u.permissions })
        setUser(u)
      })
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
              <HeroPage />
            )
          }
        />
        <Route path="/dashboard/*" element={user ? <DashboardPage /> : <Navigate to="/" replace />} />
        <Route path="/account" element={<Navigate to="/dashboard/account" replace />} />
        <Route path="/members" element={user ? <Admin /> : <Navigate to="/" replace />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
