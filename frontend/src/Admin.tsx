import { useEffect, useState } from 'react'

type Row = { name: string; email?: string; role: string; features: string[] }

const json = (method: string, body: unknown) => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export default function Admin() {
  const [features, setFeatures] = useState<string[]>([])
  const [roles, setRoles] = useState<string[]>([])
  const [rows, setRows] = useState<Row[]>([])
  const [error, setError] = useState('')
  const [form, setForm] = useState({ email: '', name: '', role: 'viewer' })
  const [busy, setBusy] = useState(false)

  const load = () =>
    fetch('/admin/users').then(async (r) => {
      if (!r.ok) return setError(r.status === 403 ? 'Org admins only' : 'Failed to load')
      const d = await r.json()
      setFeatures(d.features)
      setRoles(d.roles)
      setRows(d.users)
    })

  useEffect(() => {
    load()
  }, [])

  // One PUT at a time: each PUT replaces the whole feature list, so a click sent before the
  // previous PUT's reload finishes would overwrite that earlier change.
  const put = async (row: Row, what: 'features' | 'role', body: unknown) => {
    if (busy) return
    setBusy(true)
    try {
      const r = await fetch(`/admin/users/${encodeURIComponent(row.name)}/${what}`, json('PUT', body))
      setError(r.ok ? '' : 'Update failed')
      await load()
    } finally {
      setBusy(false)
    }
  }

  const toggle = (row: Row, f: string) =>
    put(row, 'features', { features: row.features.includes(f) ? row.features.filter((x) => x !== f) : [...row.features, f] })

  const invite = async (e: React.FormEvent) => {
    e.preventDefault()
    const r = await fetch('/admin/users', json('POST', { ...form, features: [] }))
    // FastAPI sends a list of objects for 422 validation errors; only plain-string details can render.
    const detail = r.ok ? '' : (await r.json()).detail
    setError(r.ok ? '' : typeof detail === 'string' ? detail : 'Invite failed')
    if (r.ok) setForm({ email: '', name: '', role: 'viewer' })
    load()
  }

  return (
    <>
      <h1>Members</h1>
      {error && <p role="alert">{error}</p>}
      <form onSubmit={invite}>
        <input placeholder="email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        <input placeholder="username" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
          {roles.map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
        <button>Invite</button>
      </form>
      <table>
        <thead>
          <tr>
            <th>User</th>
            <th>Role</th>
            {features.map((f) => (
              <th key={f}>{f}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.name}>
              <td>{row.name}</td>
              <td>
                <select disabled={busy} value={row.role} onChange={(e) => put(row, 'role', { role: e.target.value })}>
                  {roles.map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </td>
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
