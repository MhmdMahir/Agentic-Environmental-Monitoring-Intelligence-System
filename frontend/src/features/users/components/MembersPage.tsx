import { useState } from 'react'
import { Toaster } from '@/components/ui/sonner'
import { useUsers } from '../hooks/useUsers'

export default function MembersPage() {
  const { features, roles, rows, error, busy, setRole, toggleFeature, invite } = useUsers()
  const [form, setForm] = useState({ email: '', name: '', role: 'viewer' })

  const submitInvite = async (e: React.FormEvent) => {
    e.preventDefault()
    if (await invite(form)) setForm({ email: '', name: '', role: 'viewer' })
  }

  return (
    <>
      <h1>Members</h1>
      {error && <p role="alert">{error}</p>}
      <form onSubmit={submitInvite}>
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
                <select disabled={busy} value={row.role} onChange={(e) => setRole(row, e.target.value)}>
                  {roles.map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </td>
              {features.map((f) => (
                <td key={f}>
                  <input type="checkbox" disabled={busy} checked={row.features.includes(f)} onChange={() => toggleFeature(row, f, f)} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p>Changes apply at the member's next login.</p>
      <a href="/dashboard">Back</a>
      <Toaster />
    </>
  )
}
