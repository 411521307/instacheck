import { useEffect, useState } from 'react'
import { clearAccessToken, getAccessSession, getAccessToken, getHealth, login } from './lib/api'

export default function AuthGate({ children }) {
  const [mode, setMode] = useState('checking')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let alive = true
    const unlock = () => { if (alive) setMode('login') }
    window.addEventListener('ailab-auth-expired', unlock)
    getHealth().then(async (health) => {
      if (!alive) return
      if (!health?.access_control?.enabled) { setMode('open'); return }
      if (!getAccessToken()) { setMode('login'); return }
      try { await getAccessSession(); if (alive) setMode('open') }
      catch { clearAccessToken(); if (alive) setMode('login') }
    }).catch(() => { if (alive) setMode('open') })
    return () => { alive = false; window.removeEventListener('ailab-auth-expired', unlock) }
  }, [])

  async function handleSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try { await login(password); setPassword(''); setMode('open') }
    catch (err) { setError(err.message || 'Could not sign in.') }
    finally { setBusy(false) }
  }

  if (mode === 'checking') return <main className="min-h-screen bg-slate-50" aria-label="Checking access" />
  if (mode === 'open') return children

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10 text-slate-900">
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-7 shadow-sm">
        <p className="text-xs font-bold uppercase tracking-[0.16em] text-teal-700">AI Lab Fact & Scam Checker</p>
        <h1 className="mt-4 text-2xl font-bold">Sign in to continue</h1>
        <p className="mt-2 text-sm leading-6 text-slate-600">Enter the access password shared by the project owner. Your password stays in this form; the server returns a temporary sign-in token.</p>
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <label className="block text-sm font-medium" htmlFor="access-password">Access password</label>
          <input id="access-password" autoComplete="current-password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2.5 outline-none focus:border-teal-700 focus:ring-2 focus:ring-teal-100" required />
          {error && <p className="text-sm text-rose-700" role="alert">{error}</p>}
          <button disabled={busy} className="w-full rounded-lg bg-teal-700 px-4 py-2.5 font-semibold text-white hover:bg-teal-800 disabled:opacity-60">{busy ? 'Signing in…' : 'Sign in'}</button>
        </form>
      </section>
    </main>
  )
}
