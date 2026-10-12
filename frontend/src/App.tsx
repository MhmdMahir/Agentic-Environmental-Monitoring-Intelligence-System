import { useEffect, useState } from 'react'

type User = { name: string; email?: string }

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
  if (!user) return <a href="/auth/login">Log in</a>
  return (
    <>
      <p>Hello {user.name}</p>
      <a href="/auth/logout">Log out</a>
    </>
  )
}

export default App
