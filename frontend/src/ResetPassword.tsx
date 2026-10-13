import { useState } from 'react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

export default function ResetPassword() {
  const [oldPassword, setOldPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirm, setConfirm] = useState('')

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (newPassword !== confirm) return toast.error('New passwords do not match')
    const r = await fetch('/auth/password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
    })
    if (r.ok) {
      toast.success('Password changed')
      setOldPassword('')
      setNewPassword('')
      setConfirm('')
    } else {
      // FastAPI sends a list of objects for 422 validation errors; only plain-string details can render.
      const d = await r.json().catch(() => ({}))
      toast.error(typeof d.detail === 'string' ? d.detail : 'Password change failed')
    }
  }

  return (
    <form onSubmit={submit} className="flex max-w-sm flex-col gap-3">
      <Input type="password" placeholder="Current password" required value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} />
      <Input type="password" placeholder="New password (8+ characters)" required minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
      <Input type="password" placeholder="Confirm new password" required value={confirm} onChange={(e) => setConfirm(e.target.value)} />
      <Button type="submit" className="self-start">Change password</Button>
    </form>
  )
}
