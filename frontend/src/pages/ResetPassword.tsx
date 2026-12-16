import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { useAuth } from '../hooks/useAuth'
import { supabase } from '../lib/supabase'

export default function ResetPassword() {
  const { session, loading } = useAuth()
  const navigate = useNavigate()
  const [saving, setSaving] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const password = String(fields.get('password'))
    if (password !== fields.get('confirm')) {
      toast.error('Passwords do not match')
      return
    }
    setSaving(true)
    try {
      const { error } = await supabase.auth.updateUser({ password })
      if (error) throw error
      toast.success('Password updated')
      navigate('/dashboard', { replace: true })
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Could not update your password')
    } finally {
      setSaving(false)
    }
  }

  return (
    <main className="min-h-screen grid place-items-center bg-[var(--bg-base)] text-[var(--text-primary)] p-6">
      <section className="w-full max-w-sm space-y-5">
        <h1 className="text-2xl font-bold">Reset your password</h1>
        {loading ? <p>Checking your link…</p> : session ? (
          <form onSubmit={submit} className="space-y-5">
            {['password', 'confirm'].map(name => (
              <label key={name} className="block">
                {name === 'password' ? 'New password' : 'Confirm password'}
                <input className="block w-full rounded border p-3 mt-2" name={name}
                  type="password" autoComplete="new-password" minLength={8} required />
              </label>
            ))}
            <button type="submit" disabled={saving} className="w-full bg-purple-600 rounded p-3 text-white">
              {saving ? 'Saving…' : 'Update password'}
            </button>
          </form>
        ) : (
          <p>Open the link from your reset email or <Link className="underline" to="/login">request a new one</Link>.</p>
        )}
      </section>
    </main>
  )
}
