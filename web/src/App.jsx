import { useEffect, useMemo, useState } from 'react'
import { getApiBase, getCheck, getHealth, getHistory, postCheck } from './lib/api'

const SAMPLES = [
  {
    label: 'Moon landing',
    inputType: 'text',
    content: 'The Apollo 11 mission landed humans on the Moon in July 1969.',
  },
  {
    label: 'Caffeine claim',
    inputType: 'text',
    content: 'Drinking coffee dehydrates you because caffeine is a diuretic, so coffee does not count toward daily fluid intake.',
  },
  {
    label: 'Article URL',
    inputType: 'url',
    content: 'https://en.wikipedia.org/wiki/Great_Wall_of_China',
  },
]

const VERDICT_STYLES = {
  Supported: 'bg-emerald-100 text-emerald-800 ring-emerald-200',
  'Likely True': 'bg-lime-100 text-lime-800 ring-lime-200',
  Mixed: 'bg-amber-100 text-amber-800 ring-amber-200',
  Unverified: 'bg-slate-100 text-slate-800 ring-slate-200',
  'Likely False': 'bg-orange-100 text-orange-800 ring-orange-200',
  Refuted: 'bg-rose-100 text-rose-800 ring-rose-200',
}

const VERDICT_BAR = {
  Supported: 'bg-emerald-500',
  'Likely True': 'bg-lime-500',
  Mixed: 'bg-amber-500',
  Unverified: 'bg-slate-400',
  'Likely False': 'bg-orange-500',
  Refuted: 'bg-rose-500',
}

const TIER_STYLES = {
  high: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  medium: 'bg-sky-50 text-sky-700 ring-sky-200',
  low: 'bg-rose-50 text-rose-700 ring-rose-200',
  unknown: 'bg-slate-100 text-slate-600 ring-slate-200',
}

const STANCE_STYLES = {
  supports: 'bg-emerald-100 text-emerald-800',
  refutes: 'bg-rose-100 text-rose-800',
  neutral: 'bg-slate-100 text-slate-700',
}

function verdictClass(verdict) {
  return VERDICT_STYLES[verdict] || VERDICT_STYLES.Unverified
}
function verdictBar(verdict) {
  return VERDICT_BAR[verdict] || VERDICT_BAR.Unverified
}

function formatDate(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString()
}

function isNetworkError(err) {
  return err instanceof TypeError || /failed to fetch|networkerror|load failed/i.test(String(err?.message || ''))
}

function Reasoning({ text, sources, anchorPrefix, onCiteClick }) {
  const sourceIds = new Set((sources || []).map((s) => s.id))
  const parts = String(text || '').split(/(\bS\d+\b)/g)
  return (
    <p className="text-sm leading-6 text-slate-700">
      {parts.map((part, i) => {
        if (/^S\d+$/.test(part) && sourceIds.has(part)) {
          const anchorId = `${anchorPrefix}-source-${part}`
          return (
            <a
              key={`${part}-${i}`}
              href={`#${anchorId}`}
              onClick={(e) => {
                e.preventDefault()
                const el = document.getElementById(anchorId)
                if (el) {
                  el.scrollIntoView({ behavior: 'smooth', block: 'center' })
                  // update hash without default jump jank
                  window.history.replaceState(null, '', `#${anchorId}`)
                }
                if (onCiteClick) onCiteClick(part)
              }}
              className="mx-0.5 inline-flex items-center rounded bg-amber-100 px-1.5 py-0.5 text-xs font-semibold text-amber-900 ring-1 ring-inset ring-amber-200 hover:bg-amber-200"
              title={`Jump to ${part}`}
            >
              {part}
            </a>
          )
        }
        return <span key={i}>{part}</span>
      })}
    </p>
  )
}

function ConfidenceBar({ value, verdict }) {
  const v = Math.max(0, Math.min(100, Number(value) || 0))
  return (
    <div className="w-full">
      <div className="mb-1 flex items-center justify-between text-xs text-slate-600">
        <span>Confidence</span>
        <span className="font-medium text-slate-800">{v}%</span>
      </div>
      <div className="h-2.5 w-full rounded-full bg-slate-200" aria-hidden="true">
        <div className={`h-2.5 rounded-full ${verdictBar(verdict)}`} style={{ width: `${v}%` }} />
      </div>
      <div className="sr-only">Confidence {v} percent</div>
    </div>
  )
}

function VerdictBadge({ verdict, size = 'md' }) {
  const cls = size === 'lg' ? 'px-3 py-1.5 text-sm' : 'px-2.5 py-1 text-xs'
  return (
    <span className={`inline-flex items-center rounded-full font-semibold ring-1 ring-inset ${cls} ${verdictClass(verdict)}`}>
      {verdict || 'Unverified'}
    </span>
  )
}

function SourceCard({ source, anchorId, highlight }) {
  return (
    <div id={anchorId} className={`scroll-mt-24 rounded-lg border bg-white p-3 transition-colors ${highlight ? 'border-amber-300 ring-2 ring-amber-200 bg-amber-50/60' : 'border-slate-200'}`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center rounded bg-slate-800 px-1.5 py-0.5 text-[11px] font-bold text-white">{source.id}</span>
            <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${TIER_STYLES[source.source_tier] || TIER_STYLES.unknown}`}>
              {source.source_tier || 'unknown'} tier
            </span>
            <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium ${STANCE_STYLES[source.stance] || STANCE_STYLES.neutral}`}>
              {source.stance || 'neutral'}
            </span>
          </div>
          <p className="mt-2 text-sm font-medium text-slate-900">{source.title || source.domain || 'Source'}</p>
          <p className="mt-0.5 text-xs text-slate-500">
            {source.domain}{source.published_date ? ` · ${source.published_date}` : ''}
          </p>
        </div>
        <a
          href={source.url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex shrink-0 items-center rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          Open source ↗
        </a>
      </div>
      {source.snippet && <p className="mt-2 text-sm leading-6 text-slate-700">“{source.snippet}”</p>}
    </div>
  )
}

function ClaimCard({ claim, index }) {
  const [open, setOpen] = useState(index === 0)
  const [highlightedSource, setHighlightedSource] = useState(null)
  const anchorPrefix = `claim-${index}`
  const sources = claim.sources || []
  const factChecks = claim.fact_checks || []
  return (
    <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-start gap-3 p-4 text-left hover:bg-slate-50/70"
        aria-expanded={open}
      >
        <span className="mt-0.5 inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-100 text-xs font-semibold text-slate-700">{index + 1}</span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <VerdictBadge verdict={claim.verdict} />
            <span className="text-xs text-slate-500">{claim.confidence}% confidence</span>
            <span className="text-xs text-slate-400">· {sources.length} source{sources.length === 1 ? '' : 's'}</span>
          </div>
          <p className="mt-2 text-sm font-medium leading-6 text-slate-900">{claim.claim}</p>
        </div>
        <span className="mt-1 text-slate-400" aria-hidden="true">{open ? '▾' : '▸'}</span>
      </button>
      {open && (
        <div className="border-t border-slate-200 px-4 pb-4 pt-3">
          <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_220px]">
            <div>
              <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Reasoning</p>
              <Reasoning
                text={claim.reasoning}
                sources={sources}
                anchorPrefix={anchorPrefix}
                onCiteClick={(id) => setHighlightedSource(id)}
              />
            </div>
            <div>
              <ConfidenceBar value={claim.confidence} verdict={claim.verdict} />
            </div>
          </div>

          {factChecks.length > 0 && (
            <div className="mt-4">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Google Fact Check</p>
              <div className="grid gap-2">
                {factChecks.map((fc, i) => (
                  <a
                    key={`${fc.url}-${i}`}
                    href={fc.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-indigo-100 bg-indigo-50/60 px-3 py-2 text-sm hover:bg-indigo-50"
                  >
                    <div className="min-w-0">
                      <p className="font-medium text-slate-900">{fc.title || 'Fact check'}</p>
                      <p className="text-xs text-slate-600">{fc.publisher}</p>
                    </div>
                    <span className="inline-flex items-center rounded-full bg-white px-2.5 py-1 text-xs font-semibold text-indigo-800 ring-1 ring-inset ring-indigo-200">
                      {fc.rating || 'Rated'}
                    </span>
                  </a>
                ))}
              </div>
            </div>
          )}

          <div className="mt-4">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Sources</p>
            {sources.length > 0 ? (
              <div className="grid gap-2">
                {sources.map((s) => (
                  <SourceCard
                    key={s.id}
                    source={s}
                    anchorId={`${anchorPrefix}-source-${s.id}`}
                    highlight={highlightedSource === s.id}
                  />
                ))}
              </div>
            ) : (
              <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 py-4 text-sm text-slate-600">
                No usable sources were attached to this claim. Treat this as unverified unless stronger evidence appears.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

function LoadingSkeleton() {
  return (
    <div className="space-y-4" aria-label="Loading results">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="h-5 w-40 animate-pulse rounded bg-slate-200" />
        <div className="mt-4 h-3 w-full animate-pulse rounded bg-slate-200" />
        <div className="mt-2 h-3 w-2/3 animate-pulse rounded bg-slate-200" />
      </div>
      {[1, 2].map((n) => (
        <div key={n} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="h-4 w-24 animate-pulse rounded bg-slate-200" />
          <div className="mt-3 h-4 w-full animate-pulse rounded bg-slate-200" />
          <div className="mt-2 h-4 w-5/6 animate-pulse rounded bg-slate-200" />
        </div>
      ))}
    </div>
  )
}

function HealthPill({ health, error }) {
  const ok = health?.status === 'ok' && !error
  const llm = health?.providers?.llm
  const search = health?.providers?.web_search
  const label = ok
    ? `API online · LLM: ${llm?.provider || 'unknown'}${llm?.enabled ? '' : ' (off)'} · Search: ${search?.provider || 'web'}`
    : 'API offline'
  return (
    <div className={`inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-medium ring-1 ring-inset ${ok ? 'bg-emerald-50 text-emerald-800 ring-emerald-200' : 'bg-rose-50 text-rose-800 ring-rose-200'}`}
      title={error ? String(error) : getApiBase()}>
      <span className={`h-2 w-2 rounded-full ${ok ? 'bg-emerald-500' : 'bg-rose-500'}`} aria-hidden="true" />
      <span>{label}</span>
    </div>
  )
}

export default function App({ onSwitchToSimple }) {
  const [inputType, setInputType] = useState('text')
  const [content, setContent] = useState('')
  const [maxClaims, setMaxClaims] = useState(5)
  const [forceRefresh, setForceRefresh] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [backendOffline, setBackendOffline] = useState(false)
  const [result, setResult] = useState(null)
  const [history, setHistory] = useState([])
  const [historyLoading, setHistoryLoading] = useState(false)
  const [health, setHealth] = useState(null)
  const [healthError, setHealthError] = useState(null)
  const [activeId, setActiveId] = useState(null)

  const canSubmit = content.trim().length > 0 && !loading

  async function refreshHealth() {
    try {
      const h = await getHealth()
      setHealth(h)
      setHealthError(null)
    } catch (e) {
      setHealth(null)
      setHealthError(e.message || 'Health check failed')
    }
  }

  async function refreshHistory() {
    setHistoryLoading(true)
    try {
      const items = await getHistory(20)
      setHistory(Array.isArray(items) ? items : [])
    } catch {
      // history failure shouldn't block main UI; keep existing list
    } finally {
      setHistoryLoading(false)
    }
  }

  async function loadById(id, { syncUrl = true } = {}) {
    if (!id) return
    setLoading(true)
    setError(null)
    setBackendOffline(false)
    try {
      const data = await getCheck(id)
      setResult(data)
      setActiveId(data.id)
      if (syncUrl) {
        const url = new URL(window.location.href)
        url.searchParams.set('id', data.id)
        window.history.replaceState({}, '', url)
      }
    } catch (e) {
      const offline = isNetworkError(e)
      setBackendOffline(offline)
      setError(offline ? 'Could not reach the backend API. Make sure the FastAPI server is running on the configured base URL.' : (e.message || 'Failed to load saved report.'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refreshHealth()
    refreshHistory()
    const params = new URLSearchParams(window.location.search)
    const id = params.get('id')
    if (id) {
      loadById(id, { syncUrl: false })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function onSubmit(e) {
    e.preventDefault()
    const trimmed = content.trim()
    if (!trimmed) return
    setLoading(true)
    setError(null)
    setBackendOffline(false)
    try {
      const payload = {
        input_type: inputType,
        content: trimmed,
        source_url: inputType === 'url' ? trimmed : null,
        options: { max_claims: Number(maxClaims), force_refresh: !!forceRefresh },
      }
      const data = await postCheck(payload)
      setResult(data)
      setActiveId(data.id)
      const url = new URL(window.location.href)
      url.searchParams.set('id', data.id)
      window.history.replaceState({}, '', url)
      refreshHistory()
      refreshHealth()
    } catch (e) {
      const offline = isNetworkError(e)
      setBackendOffline(offline)
      setError(offline ? 'Could not reach the backend API. Make sure it is running at ' + getApiBase() + ' (or set VITE_API_BASE_URL).' : (e.message || 'Something went wrong while checking.'))
    } finally {
      setLoading(false)
    }
  }

  function applySample(sample) {
    setInputType(sample.inputType)
    setContent(sample.content)
    setError(null)
  }

  const overall = result?.overall_verdict || 'Unverified'
  const claimCount = result?.claims?.length || 0

  const uniqueWarnings = useMemo(() => {
    const seen = new Set()
    return (result?.warnings || []).filter((w) => {
      const key = String(w)
      if (seen.has(key)) return false
      seen.add(key)
      return true
    })
  }, [result])

  const isMockLlm = health?.providers?.llm?.provider === 'mock'

  const showEmpty = !loading && !result && !error

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div>
            <div className="flex items-center gap-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-sm font-bold text-white">FC</div>
              <div>
                <h1 className="text-lg font-semibold tracking-tight text-slate-900">AI Lab Fact-Checker</h1>
                <p className="text-sm text-slate-600">Live web search, grounded citations, honest verdicts.</p>
              </div>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {onSwitchToSimple && (
              <div className="inline-flex rounded-full border border-slate-200 bg-slate-100 p-0.5 text-xs font-medium" role="group" aria-label="Choose page view">
                <button
                  type="button"
                  aria-pressed="false"
                  onClick={onSwitchToSimple}
                  className="rounded-full px-3 py-1 text-slate-600 hover:text-slate-900"
                >
                  Simple
                </button>
                <button
                  type="button"
                  aria-pressed="true"
                  className="rounded-full bg-white px-3 py-1 text-slate-900 shadow-sm"
                >
                  Tech view
                </button>
              </div>
            )}
            <HealthPill health={health} error={healthError} />
            <button type="button" onClick={() => { refreshHealth(); refreshHistory(); }} className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50">
              Refresh status
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto grid max-w-7xl gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-6">
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-panel">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Check a claim</h2>
                <p className="mt-1 text-sm text-slate-600">Paste text or an article URL. The backend searches the web and cites real sources.</p>
              </div>
              <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-1">
                <button type="button" onClick={() => setInputType('text')} className={`rounded-md px-3 py-1.5 text-sm font-medium ${inputType === 'text' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}>
                  Claim / Text
                </button>
                <button type="button" onClick={() => setInputType('url')} className={`rounded-md px-3 py-1.5 text-sm font-medium ${inputType === 'url' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}>
                  Article URL
                </button>
              </div>
            </div>

            <form onSubmit={onSubmit} className="mt-4 space-y-4">
              <div>
                <label htmlFor="content" className="mb-1.5 block text-sm font-medium text-slate-800">
                  {inputType === 'url' ? 'Article URL' : 'Text or claim'}
                </label>
                {inputType === 'url' ? (
                  <input
                    id="content"
                    type="url"
                    value={content}
                    onChange={(e) => setContent(e.target.value)}
                    placeholder="https://example.com/article"
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-200"
                  />
                ) : (
                  <textarea
                    id="content"
                    value={content}
                    onChange={(e) => setContent(e.target.value)}
                    rows={5}
                    placeholder="e.g. The Eiffel Tower was completed in 1889 for the World's Fair."
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm leading-6 text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-200"
                  />
                )}
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <span className="text-xs text-slate-500">Try a sample:</span>
                  {SAMPLES.map((s) => (
                    <button key={s.label} type="button" onClick={() => applySample(s)} className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100">
                      {s.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex flex-col gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:items-end sm:justify-between">
                <div className="flex flex-wrap items-end gap-4">
                  <label className="block">
                    <span className="mb-1 block text-xs font-medium text-slate-700">Max claims</span>
                    <select value={maxClaims} onChange={(e) => setMaxClaims(Number(e.target.value))} className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-200">
                      {Array.from({ length: 10 }, (_, i) => i + 1).map((n) => (
                        <option key={n} value={n}>{n}</option>
                      ))}
                    </select>
                  </label>
                  <label className="inline-flex items-center gap-2 pb-2 text-sm text-slate-700">
                    <input type="checkbox" checked={forceRefresh} onChange={(e) => setForceRefresh(e.target.checked)} className="h-4 w-4 rounded border-slate-300 text-slate-900 focus:ring-slate-400" />
                    <span>Force refresh</span>
                    <span className="text-xs text-slate-500">(bypass cache)</span>
                  </label>
                </div>
                <button type="submit" disabled={!canSubmit} className="inline-flex items-center justify-center rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-300">
                  {loading ? 'Checking…' : 'Check facts'}
                </button>
              </div>
            </form>
          </section>

          {error && (
            <div className={`rounded-xl border px-4 py-4 ${backendOffline ? 'border-rose-200 bg-rose-50' : 'border-amber-200 bg-amber-50'}`} role="alert">
              <div className="flex items-start gap-3">
                <span className={`mt-0.5 inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${backendOffline ? 'bg-rose-200 text-rose-800' : 'bg-amber-200 text-amber-900'}`}>!</span>
                <div>
                  <p className={`text-sm font-semibold ${backendOffline ? 'text-rose-900' : 'text-amber-900'}`}>
                    {backendOffline ? 'Backend offline' : 'Could not complete check'}
                  </p>
                  <p className={`mt-1 text-sm ${backendOffline ? 'text-rose-800' : 'text-amber-800'}`}>{error}</p>
                  {backendOffline && (
                    <p className="mt-2 text-xs text-rose-700">
                      Start the API (default <code className="rounded bg-rose-100 px-1">http://localhost:8000</code>) and try again. Current API base: <code className="rounded bg-rose-100 px-1">{getApiBase()}</code>
                    </p>
                  )}
                </div>
              </div>
            </div>
          )}

          {loading && <LoadingSkeleton />}

          {!loading && result && (
            <section className="space-y-4">
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-panel">
                <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                  <div className="min-w-0">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Overall verdict</p>
                    <div className="mt-2 flex flex-wrap items-center gap-3">
                      <VerdictBadge verdict={overall} size="lg" />
                      <span className="text-sm text-slate-600">{result.overall_confidence}% confidence</span>
                      <span className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${result.cached ? 'bg-sky-50 text-sky-800 ring-sky-200' : 'bg-violet-50 text-violet-800 ring-violet-200'}`}>
                        {result.cached ? 'Cached' : 'Live check'}
                      </span>
                      <span className="inline-flex items-center rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700 ring-1 ring-inset ring-slate-200">
                        {result.processing_ms} ms
                      </span>
                    </div>
                    <p className="mt-3 text-sm leading-6 text-slate-700">
                      <span className="font-medium text-slate-900">Checked:</span> {result.input_summary || '—'}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">ID: {result.id} · {formatDate(result.created_at)}</p>
                  </div>
                  <div className="w-full max-w-sm">
                    <ConfidenceBar value={result.overall_confidence} verdict={overall} />
                    <div className="mt-3 grid grid-cols-2 gap-2 text-center text-xs">
                      <div className="rounded-lg bg-slate-50 p-2 ring-1 ring-inset ring-slate-200">
                        <p className="font-semibold text-slate-900">{claimCount}</p>
                        <p className="text-slate-500">claim{claimCount === 1 ? '' : 's'}</p>
                      </div>
                      <div className="rounded-lg bg-slate-50 p-2 ring-1 ring-inset ring-slate-200">
                        <p className="font-semibold text-slate-900">{(result.skipped_opinions || []).length}</p>
                        <p className="text-slate-500">skipped</p>
                      </div>
                    </div>
                  </div>
                </div>

                {overall === 'Unverified' && (
                  <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">
                    <span className="font-semibold text-slate-900">Honest note:</span> This result is <span className="font-medium">Unverified</span>, not proven false. The available evidence was missing, weak, or conflicting, so the system is not guessing.
                  </div>
                )}

                {isMockLlm && (
                  <div className="mt-4 rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-3">
                    <div className="flex items-start gap-2">
                      <span className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-indigo-200 text-[11px] font-bold text-indigo-900">i</span>
                      <p className="text-sm text-indigo-900">
                        <span className="font-semibold">No-key mock mode.</span> Verdicts stay conservative Unverified until <code className="rounded bg-indigo-100 px-1">GEMINI_API_KEY</code> or <code className="rounded bg-indigo-100 px-1">GROQ_API_KEY</code> is set in <code className="rounded bg-indigo-100 px-1">.env</code>.
                      </p>
                    </div>
                  </div>
                )}

                {uniqueWarnings.length > 0 && (
                  <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3">
                    <p className="text-sm font-semibold text-amber-900">Warnings</p>
                    <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-amber-800">
                      {uniqueWarnings.map((w, i) => <li key={i}>{w}</li>)}
                    </ul>
                  </div>
                )}
              </div>

              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-slate-900">Per-claim breakdown</h3>
                  <p className="text-xs text-slate-500">Click a claim to expand evidence and sources.</p>
                </div>
                {(result.claims || []).length > 0 ? (
                  result.claims.map((claim, i) => <ClaimCard key={`${i}-${claim.claim.slice(0, 30)}`} claim={claim} index={i} />)
                ) : (
                  <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-sm text-slate-600">
                    No factual claims were returned. If the input was an opinion or too vague, try a specific, checkable statement.
                  </div>
                )}
              </div>

              {(result.skipped_opinions || []).length > 0 && (
                <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                  <h3 className="text-sm font-semibold text-slate-900">Skipped opinions / non-factual statements</h3>
                  <p className="mt-1 text-sm text-slate-600">These were not fact-checked because they are opinions, predictions, or not verifiable as stated.</p>
                  <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-700">
                    {result.skipped_opinions.map((s, i) => <li key={i}>{s}</li>)}
                  </ul>
                </div>
              )}
            </section>
          )}

          {showEmpty && (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center">
              <p className="text-base font-medium text-slate-900">Ready to fact-check</p>
              <p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-slate-600">
                Enter a claim or article URL above. Results will show a verdict, confidence, per-claim evidence, and clickable source citations. Unverified means there wasn’t enough reliable evidence—not that a claim is false.
              </p>
            </div>
          )}
        </div>

        <aside className="space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-panel">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">History</h2>
                <p className="text-xs text-slate-500">Recent checks from this backend.</p>
              </div>
              <button type="button" onClick={refreshHistory} className="rounded-md border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50">
                {historyLoading ? 'Loading…' : 'Reload'}
              </button>
            </div>
            <div className="mt-3 space-y-2">
              {history.length === 0 && !historyLoading && (
                <p className="rounded-lg bg-slate-50 px-3 py-4 text-sm text-slate-600">No history yet. Run a check to see it here.</p>
              )}
              {history.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => loadById(item.id)}
                  className={`w-full rounded-lg border px-3 py-3 text-left transition ${activeId === item.id ? 'border-slate-400 bg-slate-50' : 'border-slate-200 bg-white hover:bg-slate-50'}`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <VerdictBadge verdict={item.overall_verdict} />
                    <span className="text-[11px] text-slate-500">{item.overall_confidence}%</span>
                  </div>
                  <p className="mt-2 line-clamp-2 text-xs leading-5 text-slate-700">{item.input_summary || '(no summary)'}</p>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                    <span>{item.claim_count} claim{item.claim_count === 1 ? '' : 's'} · {item.input_type}</span>
                    <span>{formatDate(item.created_at)}</span>
                  </div>
                </button>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="text-sm font-semibold text-slate-900">How to read verdicts</h3>
            <ul className="mt-2 space-y-1.5 text-xs leading-5 text-slate-600">
              <li><span className="font-medium text-emerald-700">Supported / Likely True:</span> evidence agrees with the claim.</li>
              <li><span className="font-medium text-amber-700">Mixed:</span> credible sources disagree or cover different parts.</li>
              <li><span className="font-medium text-slate-700">Unverified:</span> not enough reliable evidence to decide.</li>
              <li><span className="font-medium text-rose-700">Likely False / Refuted:</span> evidence contradicts the claim.</li>
            </ul>
          </div>
        </aside>
      </main>

      <footer className="border-t border-slate-200 bg-white px-4 py-4 text-center text-xs text-slate-500 sm:px-6">
        Built for the AI Lab fact-checking demo. Uses live search results; always inspect sources for high-stakes decisions.
      </footer>
    </div>
  )
}
