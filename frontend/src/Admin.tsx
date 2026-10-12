import { useEffect, useState } from 'react'

type Row = { name: string; email?: string; features: string[] }

const json = (method: string, body: unknown) => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export default function Admin() {
  const [features, setFeatures] = useState<string[]>([])
  const [rows, setRows] = useState<Row[]>([])
  const [error, setError] = useState('')
  const [form, setForm] = useState({ email: '', name: '' })
  const [busy, setBusy] = useState(false)

  const load = () =>
    fetch('/admin/users').then(async (r) => {
      if (!r.ok) return setError(r.status === 403 ? 'Org admins only' : 'Failed to load')
      const d = await r.json()
      setFeatures(d.features)
      setRows(d.users)
    })

  useEffect(() => {
    load()
  }, [])

  // One PUT at a time: each PUT replaces the whole feature list, so a click sent before the
  // previous PUT's reload finishes would overwrite that earlier change.
  const toggle = async (row: Row, f: string) => {
    if (busy) return
    setBusy(true)
    try {
      const next = row.features.includes(f) ? row.features.filter((x) => x !== f) : [...row.features, f]
      const r = await fetch(`/admin/users/${encodeURIComponent(row.name)}/features`, json('PUT', { features: next }))
      setError(r.ok ? '' : 'Update failed')
      await load()
    } finally {
      setBusy(false)
    }
  }

  const invite = async (e: React.FormEvent) => {
    e.preventDefault()
    const r = await fetch('/admin/users', json('POST', { ...form, features: [] }))
    // FastAPI sends a list of objects for 422 validation errors; only plain-string details can render.
    const detail = r.ok ? '' : (await r.json()).detail
    setError(r.ok ? '' : typeof detail === 'string' ? detail : 'Invite failed')
    if (r.ok) setForm({ email: '', name: '' })
    load()
  }

  return (
    <>
      <h1>Members</h1>
      {error && <p role="alert">{error}</p>}
      <form onSubmit={invite}>
        <input placeholder="email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        <input placeholder="username" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <button>Invite</button>
      </form>
      <table>
        <thead>
          <tr>
            <th>User</th>
            {features.map((f) => (
              <th key={f}>{f}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.name}>
              <td>{row.name}</td>
              {features.map((f) => (
                <td key={f}>
                  <input type="checkbox" disabled={busy} checked={row.features.includes(f)} onChange={() => toggle(row, f)} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p>Changes apply at the member's next login.</p>
      <a href="/dashboard">Back</a>
    </>
  )
}
