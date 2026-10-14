import { useState } from 'react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useChangePassword } from '../useChangePassword'

export default function ResetPasswordForm() {
  const [oldPassword, setOldPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const changePassword = useChangePassword()

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (newPassword !== confirm) return toast.error('New passwords do not match')
    if (await changePassword(oldPassword, newPassword)) {
      setOldPassword('')
      setNewPassword('')
      setConfirm('')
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
