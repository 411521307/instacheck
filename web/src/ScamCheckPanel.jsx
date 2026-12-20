import { useState } from 'react'
import { postScamCheck } from './lib/api'

const SCAM_SAMPLES = [
  {
    label: 'Fake vs Real account',
    content: '@maybank_support_my2',
    official: 'Maybank',
    mode: 'account',
  },
  {
    label: 'Phishing link',
    content: 'http://paypal.com@verify-login.xyz/account',
    official: 'PayPal',
    mode: 'url',
  },
  {
    label: 'Scam DM',
    content: 'URGENT: Your bank account will be suspended in 24 hours. Send your OTP code or message me on Telegram right now.',
    official: '',
    mode: 'message',
  },
]

function stripCitationTags(text) {
  return String(text || '')
    .replace(/\s*\(?\bS\d+(?:[,\s]+S\d+)*\)?/g, '')
    .replace(/\s{2,}/g, ' ')
    .replace(/\s+([.,;:])/g, '$1')
    .trim()
}

function riskStyles(level) {
  if (level === 'High Risk') {
    return {
      card: 'border-rose-200 bg-rose-50 text-rose-950',
      badge: 'bg-rose-600 text-white',
      icon: '!',
      title: 'High Scam Risk',
    }
  }
  if (level === 'Suspicious') {
    return {
      card: 'border-amber-200 bg-amber-50 text-amber-950',
      badge: 'bg-amber-500 text-white',
      icon: '?',
      title: 'Suspicious — Be Careful',
    }
  }
  return {
    card: 'border-emerald-200 bg-emerald-50 text-emerald-950',
    badge: 'bg-emerald-600 text-white',
    icon: '✓',
    title: 'Low Risk',
  }
}

function severityBadge(sev) {
  if (sev === 'high') return 'bg-rose-100 text-rose-800'
  if (sev === 'medium') return 'bg-amber-100 text-amber-800'
  return 'bg-slate-100 text-slate-700'
}

export default function ScamCheckPanel() {
  const [content, setContent] = useState('')
  const [official, setOfficial] = useState('')
  const [mode, setMode] = useState('auto')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)

  async function runCheck(override) {
    const raw = String(override?.content ?? content).trim()
    const ref = String(override?.official ?? official).trim()
    const m = override?.mode ?? mode
    if (!raw) {
      setError('Paste a suspicious account, link, or message first.')
      return
    }
    setLoading(true)
    setError('')
    try {
      const data = await postScamCheck({
        content: raw,
        official_reference: ref || null,
        mode: m,
      })
      setResult(data)
    } catch {
      setError('Could not reach the checker right now. Make sure the backend is turned on and try again.')
    } finally {
      setLoading(false)
    }
  }

  const style = result ? riskStyles(result.risk_level) : null

  return (
    <div>
      <form
        onSubmit={(e) => { e.preventDefault(); runCheck() }}
        className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5"
      >
        <div className="mb-3 flex flex-wrap gap-1.5" role="group" aria-label="What are you checking?">
          {[
            ['auto', 'Auto-detect'],
            ['account', 'Fake account'],
            ['url', 'Risky link'],
            ['message', 'Scam message'],
          ].map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setMode(key)}
              className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                mode === key
                  ? 'bg-slate-900 text-white'
                  : 'border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <label htmlFor="scam-input" className="sr-only">Paste suspicious account, link, or message</label>
        <textarea
          id="scam-input"
          rows={3}
          value={content}
          onChange={(e) => setContent(e.target.value)}
          placeholder="Paste a suspicious @account, link, DM, email, or job offer…"
          className="w-full resize-none rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-base text-slate-900 placeholder:text-slate-400 focus:border-slate-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-slate-900/10"
        />

        <div className="mt-3">
          <label htmlFor="official-ref" className="block text-xs font-medium text-slate-600">
            Compare with the real account or brand <span className="text-slate-400">(optional — great for 1 fake vs 1 real account)</span>
          </label>
          <input
            id="official-ref"
            type="text"
            value={official}
            onChange={(e) => setOfficial(e.target.value)}
            placeholder="e.g. @paypal, Maybank, or official website name"
            className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-slate-900/10"
          />
        </div>

        <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-xs text-slate-500">Try:</span>
            {SCAM_SAMPLES.map((s) => (
              <button
                key={s.label}
                type="button"
                onClick={() => {
                  setContent(s.content)
                  setOfficial(s.official)
                  setMode(s.mode)
                  runCheck(s)
                }}
                className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                {s.label}
              </button>
            ))}
          </div>
          <button
            type="submit"
            disabled={loading || !content.trim()}
            className="rounded-xl bg-slate-900 px-6 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? 'Checking…' : 'Check for scam'}
          </button>
        </div>
      </form>

      {error && (
        <div role="alert" className="mt-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {loading && (
        <div className="mt-6 rounded-2xl border border-slate-200 bg-white p-6 text-center shadow-sm">
          <div className="mx-auto h-8 w-8 animate-spin rounded-full border-4 border-slate-200 border-t-slate-900" aria-hidden="true" />
          <p className="mt-3 text-sm font-medium text-slate-700">Scanning for scam tricks & impersonation…</p>
          <p className="mt-1 text-xs text-slate-500">We never open suspicious links directly.</p>
        </div>
      )}

      {!loading && result && style && (
        <article className={`mt-6 rounded-2xl border p-6 shadow-sm ${style.card}`}>
          <div className="flex items-start gap-4">
            <div className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl text-xl font-bold shadow-sm ${style.badge}`} aria-hidden="true">
              {style.icon}
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-2xl font-bold tracking-tight">{style.title}</h2>
                <span className="rounded-full bg-white/80 px-2.5 py-0.5 text-xs font-semibold text-slate-800">
                  Risk {result.risk_score}/100
                </span>
              </div>
              <p className="mt-1 text-sm font-medium opacity-90">{result.scam_type}</p>
            </div>
          </div>

          <div className="mt-4 rounded-xl bg-white/85 p-4 text-slate-800">
            <p className="text-base font-semibold">{result.headline}</p>
            <p className="mt-1 text-sm leading-relaxed text-slate-700">{stripCitationTags(result.summary)}</p>
          </div>

          {result.compare && (
            <div className="mt-4 rounded-xl border border-black/10 bg-white/80 p-4 text-slate-900">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Account / Brand Comparison</p>
              <div className="mt-2 grid gap-2 sm:grid-cols-2">
                <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2">
                  <p className="text-[11px] font-semibold uppercase text-rose-700">Checked (suspect)</p>
                  <p className="truncate font-mono text-sm font-semibold text-slate-900">{result.compare.suspect}</p>
                </div>
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2">
                  <p className="text-[11px] font-semibold uppercase text-emerald-700">Real / Official</p>
                  <p className="truncate font-mono text-sm font-semibold text-slate-900">{result.compare.official}</p>
                </div>
              </div>
              <p className="mt-2 text-xs text-slate-700">
                {result.compare.similarity_percent > 0 && <strong className="mr-1.5">{result.compare.similarity_percent}% lookalike match.</strong>}
                {result.compare.verdict}
              </p>
            </div>
          )}

          {result.red_flags?.length > 0 && (
            <div className="mt-4 rounded-xl bg-white/80 p-4 text-slate-900">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Warning signs found ({result.red_flags.length})
              </p>
              <ul className="mt-2.5 space-y-2">
                {result.red_flags.map((flag, idx) => (
                  <li key={`${flag.label}-${idx}`} className="flex items-start gap-2 text-sm">
                    <span className={`mt-0.5 shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${severityBadge(flag.severity)}`}>
                      {flag.severity}
                    </span>
                    <div>
                      <p className="font-semibold text-slate-900">{flag.label}</p>
                      <p className="text-xs text-slate-600">{flag.detail}</p>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {result.safe_next_steps?.length > 0 && (
            <div className="mt-4 rounded-xl bg-white/80 p-4 text-slate-900">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">What to do to stay safe</p>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-800">
                {result.safe_next_steps.map((step, i) => (
                  <li key={i}>{step}</li>
                ))}
              </ul>
            </div>
          )}

          {result.sources?.length > 0 && (
            <details className="mt-4 rounded-xl bg-white/75 p-4 text-slate-900">
              <summary className="cursor-pointer text-sm font-semibold">
                Related web results ({result.sources.length})
              </summary>
              <ul className="mt-2.5 space-y-2">
                {result.sources.map((s) => (
                  <li key={s.url} className="text-sm">
                    <a
                      href={s.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="font-medium underline decoration-slate-300 underline-offset-2 hover:decoration-slate-900"
                    >
                      {s.title || s.domain} ↗
                    </a>
                    <span className="ml-2 text-xs text-slate-500">{s.domain}</span>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </article>
      )}
    </div>
  )
}
