import { useEffect, useState } from 'react'
import { getCheck, postInvestigate, postSmartCheck } from './lib/api'

const SAMPLES = [
  { label: 'Moon landing', content: 'The Apollo 11 mission landed humans on the Moon in July 1969.' },
  { label: 'Fake news', content: 'Vaccines cause autism in children according to medical science.' },
  { label: 'Great Wall', content: 'The Great Wall of China was inscribed as a UNESCO World Heritage Site in 1987.' },
  { label: 'Scam DM', content: 'URGENT: Your bank account will be suspended in 24 hours. Send your OTP code or message me on Telegram right now.' },
]

function stripCitationTags(text) {
  return String(text || '')
    .replace(/\s*\(?\bS\d+(?:[,\s]+S\d+)*\)?/g, '')
    .replace(/\s{2,}/g, ' ')
    .replace(/\s+([.,;:])/g, '$1')
    .trim()
}

function classifyFact(verdict) {
  if (verdict === 'Supported' || verdict === 'Likely True') {
    return {
      icon: '✓',
      title: verdict === 'Supported' ? 'Yes, this looks true' : 'This looks mostly true',
      subtitle: 'Reliable sources agree with this statement.',
      card: 'border-emerald-200 bg-emerald-50 text-emerald-950',
      badge: 'bg-emerald-600 text-white',
      needsInvestigate: false,
    }
  }
  if (verdict === 'Refuted' || verdict === 'Likely False') {
    return {
      icon: '✕',
      title: verdict === 'Refuted' ? 'No, this looks false' : 'This looks mostly false',
      subtitle: 'Reliable sources contradict this statement.',
      card: 'border-rose-200 bg-rose-50 text-rose-950',
      badge: 'bg-rose-600 text-white',
      needsInvestigate: false,
    }
  }
  if (verdict === 'Mixed') {
    return {
      icon: '?',
      title: 'It’s mixed — partly true or unclear',
      subtitle: 'Sources disagree or only confirm part of it. Would you like me to investigate further?',
      card: 'border-amber-200 bg-amber-50 text-amber-950',
      badge: 'bg-amber-500 text-white',
      needsInvestigate: true,
    }
  }
  return {
    icon: '?',
    title: 'Not enough proof yet',
    subtitle: 'We couldn’t find clear proof right away. Would you like me to investigate further?',
    card: 'border-slate-300 bg-slate-100 text-slate-900',
    badge: 'bg-slate-600 text-white',
    needsInvestigate: true,
  }
}

function classifyRisk(level) {
  if (level === 'High Risk') {
    return { icon: '!', title: 'High Scam Risk', card: 'border-rose-200 bg-rose-50 text-rose-950', badge: 'bg-rose-600 text-white' }
  }
  if (level === 'Suspicious') {
    return { icon: '?', title: 'Suspicious — Be Careful', card: 'border-amber-200 bg-amber-50 text-amber-950', badge: 'bg-amber-500 text-white' }
  }
  return { icon: '✓', title: 'Low Risk', card: 'border-emerald-200 bg-emerald-50 text-emerald-950', badge: 'bg-emerald-600 text-white' }
}

function simpleFollowupTone(verdict) {
  if (verdict === 'Mostly True') return 'border-emerald-200 bg-emerald-50 text-emerald-900'
  if (verdict === 'Mostly False') return 'border-rose-200 bg-rose-50 text-rose-900'
  if (verdict === 'Partly True') return 'border-amber-200 bg-amber-50 text-amber-900'
  return 'border-slate-200 bg-slate-50 text-slate-900'
}

function severityBadge(sev) {
  if (sev === 'high') return 'bg-rose-100 text-rose-800'
  if (sev === 'medium') return 'bg-amber-100 text-amber-800'
  return 'bg-slate-100 text-slate-700'
}

export default function SimpleView({ onSwitchToTech }) {
  const [text, setText] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [smartResult, setSmartResult] = useState(null) // { kind, fact_result, scam_result }
  const [investigating, setInvestigating] = useState(false)
  const [investigation, setInvestigation] = useState(null)
  const [investigateError, setInvestigateError] = useState('')

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const id = params.get('id')
    if (!id) return
    let active = true
    setLoading(true)
    getCheck(id)
      .then((data) => {
        if (!active) return
        setSmartResult({ kind: 'fact', fact_result: data, scam_result: null })
        setText(data.input_summary || '')
      })
      .catch(() => {
        if (!active) return
        setError('Could not load that saved check right now. Make sure the app is running.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [])

  async function runUnifiedCheck(override) {
    const raw = String(override?.content ?? text).trim()
    if (!raw) {
      setError('Paste a claim, news link, or message first.')
      return
    }
    setLoading(true)
    setError('')
    setInvestigation(null)
    setInvestigateError('')
    try {
      const data = await postSmartCheck({
        content: raw,
        max_claims: 3,
        force_refresh: false,
      })
      setSmartResult(data)
      if (data.kind === 'fact' && data.fact_result?.id) {
        const url = new URL(window.location.href)
        url.searchParams.set('view', 'simple')
        url.searchParams.set('id', data.fact_result.id)
        window.history.replaceState({}, '', url)
      }
    } catch {
      setError('Sorry — we couldn’t reach the checker right now. Please make sure it is turned on and try again.')
    } finally {
      setLoading(false)
    }
  }

  async function handleInvestigate() {
    const fact = smartResult?.fact_result
    if (!fact) return
    const targetClaim =
      fact.claims?.find((c) => c.verdict === 'Mixed' || c.verdict === 'Unverified')?.claim ||
      fact.claims?.[0]?.claim ||
      fact.input_summary ||
      text.trim()
    if (!targetClaim) return
    setInvestigating(true)
    setInvestigateError('')
    try {
      const data = await postInvestigate({
        claim: targetClaim,
        previous_summary: fact.claims?.[0]?.reasoning || '',
      })
      setInvestigation(data)
    } catch {
      setInvestigateError('Could not run the deeper search right now. Please try again in a moment.')
    } finally {
      setInvestigating(false)
    }
  }

  const fact = smartResult?.kind === 'fact' ? smartResult.fact_result : null
  const scam = smartResult?.kind === 'scam' ? smartResult.scam_result : null
  const factInfo = (() => {
    if (!fact) return null
    const base = classifyFact(fact.overall_verdict)
    if (fact.overall_verdict === 'Unverified' && fact.news_judge?.risk_level === 'High Risk') {
      return {
        ...base,
        icon: '!',
        title: 'Warning ? looks like viral fake news',
        subtitle: 'No reliable sources confirm this, and our offline AI spotted strong fake-news panic signs.',
        card: 'border-rose-200 bg-rose-50 text-rose-950',
        badge: 'bg-rose-600 text-white',
      }
    }
    return base
  })()
  const scamInfo = scam ? classifyRisk(scam.risk_level) : null

  const uniqueFactSources = []
  if (fact) {
    const seen = new Set()
    for (const c of fact.claims || []) {
      for (const s of c.sources || []) {
        if (s?.url && !seen.has(s.url)) {
          seen.add(s.url)
          uniqueFactSources.push(s)
        }
        if (uniqueFactSources.length >= 4) break
      }
      if (uniqueFactSources.length >= 4) break
    }
  }

  const shortFactExplanation = (() => {
    if (!fact) return ''
    const claims = fact.claims || []
    if (claims.length === 1) return stripCitationTags(claims[0].reasoning)
    if (claims.length > 1) {
      let t = 0, f = 0, u = 0
      for (const c of claims) {
        if (c.verdict === 'Supported' || c.verdict === 'Likely True') t += 1
        else if (c.verdict === 'Refuted' || c.verdict === 'Likely False') f += 1
        else u += 1
      }
      const parts = []
      if (t) parts.push(`${t} looked true`)
      if (f) parts.push(`${f} looked false`)
      if (u) parts.push(`${u} needed a closer look`)
      return `We checked ${claims.length} facts: ${parts.join(', ')}.`
    }
    if (fact.skipped_opinions?.length) {
      return 'That looks more like an opinion or joke than a fact we can prove true or false.'
    }
    return 'We couldn’t find a clear fact to check in that text.'
  })()

  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-50 to-white text-slate-900">
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-2xl items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-xs font-bold text-white" aria-hidden="true">✓</span>
            <span className="text-base font-semibold tracking-tight text-slate-900">InstaCheck</span>
          </div>
          <div className="inline-flex rounded-full border border-slate-200 bg-slate-100 p-0.5 text-xs font-medium" role="group" aria-label="Choose page view">
            <button type="button" aria-pressed="true" className="rounded-full bg-white px-3 py-1 text-slate-900 shadow-sm">
              Simple
            </button>
            <button type="button" aria-pressed="false" onClick={onSwitchToTech} className="rounded-full px-3 py-1 text-slate-600 hover:text-slate-900">
              Tech view
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-2xl px-4 py-8 sm:py-12">
        <div className="text-center">
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
            Is it real, false, or a scam?
          </h1>
          <p className="mt-2 text-base text-slate-600">
            Paste a news claim, article link, or sketchy message. We’ll automatically check it in plain English.
          </p>
        </div>

        <form
          onSubmit={(e) => { e.preventDefault(); runUnifiedCheck() }}
          className="mt-7 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5"
        >
          <label htmlFor="smart-input" className="sr-only">Paste a claim, news link, or message</label>
          <textarea
            id="smart-input"
            rows={3}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste a sentence, news link, or suspicious message…"
            className="w-full resize-none rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-base text-slate-900 placeholder:text-slate-400 focus:border-slate-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-slate-900/10"
          />

          <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-xs text-slate-500">Try:</span>
              {SAMPLES.map((s) => (
                <button
                  key={s.label}
                  type="button"
                  onClick={() => {
                    setText(s.content)
                    runUnifiedCheck(s)
                  }}
                  className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                >
                  {s.label}
                </button>
              ))}
            </div>
            <button
              type="submit"
              disabled={loading || !text.trim()}
              className="rounded-xl bg-slate-900 px-6 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loading ? 'Checking…' : 'Check it'}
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
            <p className="mt-3 text-sm font-medium text-slate-700">Checking trusted sources & safety signals…</p>
            <p className="mt-1 text-xs text-slate-500">This usually takes just a few seconds.</p>
          </div>
        )}

        {!loading && fact && factInfo && (
          <article className={`mt-6 rounded-2xl border p-6 shadow-sm ${factInfo.card}`}>
            <div className="flex items-start gap-4">
              <div className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl text-xl font-bold shadow-sm ${factInfo.badge}`} aria-hidden="true">
                {factInfo.icon}
              </div>
              <div className="min-w-0 flex-1">
                <h2 className="text-2xl font-bold tracking-tight">{factInfo.title}</h2>
                <p className="mt-1 text-sm opacity-90">{factInfo.subtitle}</p>
              </div>
            </div>

            {shortFactExplanation && (
              <p className="mt-4 rounded-xl bg-white/80 p-4 text-base leading-relaxed text-slate-800">
                {shortFactExplanation}
              </p>
            )}

            {fact.news_judge && (
              <div className="mt-4 rounded-xl border border-black/10 bg-white/80 p-3.5 text-sm text-slate-800">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Two-Judge Check</span>
                  <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                    fact.news_judge.risk_level === 'High Risk'
                      ? 'bg-rose-100 text-rose-800'
                      : fact.news_judge.agreement === 'agree'
                        ? 'bg-emerald-100 text-emerald-800'
                        : 'bg-amber-100 text-amber-800'
                  }`}>
                    {fact.news_judge.risk_level === 'High Risk'
                      ? 'Fake-news style flagged !'
                      : fact.news_judge.agreement === 'agree'
                        ? 'Both judges agree ?'
                        : 'Mixed signal'}
                  </span>
                </div>
                <p className="mt-1.5 text-xs text-slate-600">
                  <strong>Judge 1 (Offline Fake-News AI):</strong> {Math.round(fact.news_judge.fake_probability * 100)}% fake-news pattern ?{' '}
                  <strong>Judge 2 (Live Web AI):</strong> {fact.overall_verdict}
                </p>
                {fact.news_judge.red_flags?.length > 0 && (
                  <ul className="mt-2.5 space-y-1.5 border-t border-slate-200 pt-2.5">
                    {fact.news_judge.red_flags.map((flag, idx) => (
                      <li key={`${flag.label}-${idx}`} className="flex items-start gap-2 text-xs">
                        <span className={`mt-0.5 shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${severityBadge(flag.severity)}`}>
                          {flag.severity}
                        </span>
                        <div>
                          <strong className="text-slate-900">{flag.label}:</strong>{' '}
                          <span className="text-slate-600">{flag.detail}</span>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            {factInfo.needsInvestigate && !investigation && (
              <div className="mt-4 flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  onClick={handleInvestigate}
                  disabled={investigating}
                  className="rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
                >
                  {investigating ? 'Looking closer…' : 'Investigate further'}
                </button>
                <span className="text-xs opacity-80">Quick extra search across different sites.</span>
              </div>
            )}

            {investigateError && <p className="mt-3 text-sm text-rose-700">{investigateError}</p>}

            {investigation && (
              <div className={`mt-5 rounded-xl border p-4 ${simpleFollowupTone(investigation.simple_verdict)}`}>
                <p className="text-xs font-semibold uppercase tracking-wide opacity-75">Closer look</p>
                <h3 className="mt-1 text-lg font-bold">{investigation.simple_verdict}: {investigation.headline}</h3>
                <p className="mt-1.5 text-sm leading-relaxed">{stripCitationTags(investigation.summary)}</p>
                {investigation.sources?.length > 0 && (
                  <ul className="mt-3 space-y-1.5">
                    {investigation.sources.slice(0, 3).map((s) => (
                      <li key={s.url}>
                        <a href={s.url} target="_blank" rel="noopener noreferrer" className="text-sm font-medium underline underline-offset-2 hover:opacity-80">
                          {s.title || s.domain} ↗
                        </a>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            {uniqueFactSources.length > 0 && (
              <details className="mt-5 rounded-xl bg-white/75 p-4">
                <summary className="cursor-pointer text-sm font-semibold text-slate-800">
                  See where this came from ({uniqueFactSources.length} link{uniqueFactSources.length === 1 ? '' : 's'})
                </summary>
                <ul className="mt-3 space-y-2.5">
                  {uniqueFactSources.map((s) => (
                    <li key={s.url} className="text-sm">
                      <a href={s.url} target="_blank" rel="noopener noreferrer" className="font-medium text-slate-900 underline decoration-slate-300 underline-offset-2 hover:decoration-slate-900">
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

        {!loading && scam && scamInfo && (
          <article className={`mt-6 rounded-2xl border p-6 shadow-sm ${scamInfo.card}`}>
            <div className="flex items-start gap-4">
              <div className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl text-xl font-bold shadow-sm ${scamInfo.badge}`} aria-hidden="true">
                {scamInfo.icon}
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-2xl font-bold tracking-tight">{scamInfo.title}</h2>
                  <span className="rounded-full bg-white/80 px-2.5 py-0.5 text-xs font-semibold text-slate-800">
                    Risk {scam.risk_score}/100
                  </span>
                </div>
                <p className="mt-1 text-sm font-medium opacity-90">{scam.scam_type}</p>
              </div>
            </div>

            <div className="mt-4 rounded-xl bg-white/85 p-4 text-slate-800">
              <p className="text-base font-semibold">{scam.headline}</p>
              <p className="mt-1 text-sm leading-relaxed text-slate-700">{stripCitationTags(scam.summary)}</p>
            </div>

            {scam.ml_judge && (
              <div className="mt-4 rounded-xl border border-black/10 bg-white/80 p-3.5 text-sm text-slate-800">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Two-Judge Check</span>
                  <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                    scam.ml_judge.agreement === 'agree'
                      ? 'bg-emerald-100 text-emerald-800'
                      : scam.ml_judge.agreement === 'disagree'
                        ? 'bg-amber-100 text-amber-800'
                        : 'bg-slate-100 text-slate-700'
                  }`}>
                    {scam.ml_judge.agreement === 'agree'
                      ? 'Both judges agree ✓'
                      : scam.ml_judge.agreement === 'disagree'
                        ? 'Judges disagree — look closer'
                        : 'Mixed signal'}
                  </span>
                </div>
                <p className="mt-1.5 text-xs text-slate-600">
                  <strong>Judge 1 (Offline AI):</strong> {Math.round(scam.ml_judge.scam_probability * 100)}% scam/spam pattern ·{' '}
                  <strong>Judge 2 (Live Web AI):</strong> {scam.risk_level}
                </p>
              </div>
            )}

            {scam.red_flags?.length > 0 && (
              <div className="mt-4 rounded-xl bg-white/80 p-4 text-slate-900">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Warning signs found ({scam.red_flags.length})
                </p>
                <ul className="mt-2.5 space-y-2">
                  {scam.red_flags.map((flag, idx) => (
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

            {scam.safe_next_steps?.length > 0 && (
              <div className="mt-4 rounded-xl bg-white/80 p-4 text-slate-900">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">What to do to stay safe</p>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-800">
                  {scam.safe_next_steps.map((step, i) => <li key={i}>{step}</li>)}
                </ul>
              </div>
            )}

            {scam.sources?.length > 0 && (
              <details className="mt-4 rounded-xl bg-white/75 p-4 text-slate-900">
                <summary className="cursor-pointer text-sm font-semibold">
                  Related web results ({scam.sources.length})
                </summary>
                <ul className="mt-2.5 space-y-2">
                  {scam.sources.map((s) => (
                    <li key={s.url} className="text-sm">
                      <a href={s.url} target="_blank" rel="noopener noreferrer" className="font-medium underline decoration-slate-300 underline-offset-2 hover:decoration-slate-900">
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

        <p className="mt-8 text-center text-xs text-slate-500">
          Want detailed citations, source tiers, and check history?{' '}
          <button type="button" onClick={onSwitchToTech} className="font-medium text-slate-800 underline underline-offset-2 hover:text-slate-950">
            Open Tech view
          </button>
        </p>
      </main>
    </div>
  )
}
