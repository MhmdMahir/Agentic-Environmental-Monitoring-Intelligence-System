import { useState } from 'react'

export default function ResetPassword() {
  const [oldPassword, setOldPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [message, setMessage] = useState('')

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (newPassword !== confirm) return setMessage('New passwords do not match')
    const r = await fetch('/auth/password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
    })
    if (r.ok) {
      setMessage('Password changed')
      setOldPassword('')
      setNewPassword('')
      setConfirm('')
    } else {
      // FastAPI sends a list of objects for 422 validation errors; only plain-string details can render.
      const d = await r.json().catch(() => ({}))
      setMessage(typeof d.detail === 'string' ? d.detail : 'Password change failed')
    }
  }

  return (
    <form onSubmit={submit}>
      <h2>Reset password</h2>
      <input type="password" placeholder="current password" required value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} />
      <input type="password" placeholder="new password (8+ characters)" required minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
      <input type="password" placeholder="confirm new password" required value={confirm} onChange={(e) => setConfirm(e.target.value)} />
      <button>Reset password</button>
      {message && <p role="status">{message}</p>}
    </form>
  )
}
