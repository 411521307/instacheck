/**
 * Popup script for AI Lab Fact-Checker.
 * - Triggers checks via background service worker (which does all network calls)
 * - Displays latest result, health status, and link to full web report
 */

const DEFAULT_API_BASE = 'http://localhost:8000';
const DEFAULT_WEB_APP = 'http://localhost:5173';

const el = (id) => document.getElementById(id);

const healthDot = el('health-dot');
const healthText = el('health-text');
const healthIndicator = el('health-indicator');
const statusLine = el('status-line');
const manualText = el('manual-text');
const maxClaimsSelect = el('max-claims');
const btnSelection = el('btn-selection');
const btnPage = el('btn-page');
const btnCheckText = el('btn-check-text');
const btnOpenReport = el('btn-open-report');
const btnOpenTech = el('btn-open-tech');
const btnInvestigate = el('btn-investigate');
const investigateBlock = el('investigate-block');
const investigatePrompt = el('investigate-prompt');
const investigateResult = el('investigate-result');
const togglePill = el('toggle-pill');

const emptyState = el('empty-state');
const resultContent = el('result-content');
const verdictBadge = el('verdict-badge');
const confidenceText = el('confidence-text');
const topClaimEl = el('top-claim');
const warningsBlock = el('warnings-block');
const warningsList = el('warnings-list');
const sourcesList = el('sources-list');
const sourceCount = el('source-count');
const resultMeta = el('result-meta');
const cachedBadge = el('cached-badge');
const apiBaseLabel = el('api-base-label');
const apiBaseInput = el('api-base-input');
const webAppInput = el('web-app-input');
const btnSaveSettings = el('btn-save-settings');
const settingsSaved = el('settings-saved');
const hostedAuthControls = el('hosted-auth-controls');
const accessPasswordInput = el('access-password');
const btnAccessLogin = el('btn-access-login');
const btnAccessLogout = el('btn-access-logout');
const accessStatus = el('access-status');

let currentResult = null;
let currentApiBase = DEFAULT_API_BASE;
let currentWebApp = DEFAULT_WEB_APP;

function sendMessage(message) {
  return new Promise((resolve) => {
    chrome.runtime.sendMessage(message, (response) => {
      if (chrome.runtime.lastError) {
        resolve({ ok: false, error: chrome.runtime.lastError.message });
        return;
      }
      resolve(response);
    });
  });
}

function setStatus(message, tone) {
  statusLine.textContent = message || '';
  statusLine.className = 'status-line' + (tone ? ` ${tone}` : '');
}

function setBusy(isBusy) {
  btnSelection.disabled = isBusy;
  btnPage.disabled = isBusy;
  btnCheckText.disabled = isBusy;
}

function verdictClass(verdict) {
  const map = {
    'Supported': 'verdict-supported',
    'Likely True': 'verdict-likely-true',
    'Mixed': 'verdict-mixed',
    'Unverified': 'verdict-unverified',
    'Likely False': 'verdict-likely-false',
    'Refuted': 'verdict-refuted',
  };
  return map[verdict] || 'verdict-unverified';
}

function tierClass(tier) {
  const map = { high: 'tag-tier-high', medium: 'tag-tier-medium', low: 'tag-tier-low', unknown: 'tag-tier-unknown' };
  return map[tier] || 'tag-tier-unknown';
}

function stanceClass(stance) {
  const map = { supports: 'tag-stance-supports', refutes: 'tag-stance-refutes', neutral: 'tag-stance-neutral' };
  return map[stance] || 'tag-stance-neutral';
}

function safeText(value, fallback) {
  if (value === null || value === undefined) return fallback || '';
  const str = String(value);
  return str;
}

function truncate(str, max) {
  const s = String(str || '');
  if (s.length <= max) return s;
  return s.slice(0, max - 1).trimEnd() + '…';
}

function formatTime(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString();
}

function renderHealth(health, healthError) {
  healthDot.className = 'dot';
  if (health && health.status === 'ok') {
    healthDot.classList.add('dot-ok');
    const llm = health.providers && health.providers.llm ? health.providers.llm : {};
    const search = health.providers && health.providers.web_search ? health.providers.web_search : {};
    const llmLabel = llm.provider ? `LLM: ${llm.provider}` : 'LLM';
    const searchLabel = search.provider ? `Search: ${search.provider}` : 'Search';
    healthText.textContent = 'Online';
    healthIndicator.title = `Backend online. ${llmLabel}${llm.enabled === false ? ' (off)' : ''}. ${searchLabel}.`;
  } else if (healthError) {
    healthDot.classList.add('dot-bad');
    healthText.textContent = 'Offline';
    healthIndicator.title = `Backend unavailable: ${healthError}`;
  } else {
    healthDot.classList.add('dot-neutral');
    healthText.textContent = 'Unknown';
    healthIndicator.title = 'Backend status unknown.';
  }
}

function clearChildren(node) {
  while (node.firstChild) node.removeChild(node.firstChild);
}

function makeTag(text, className) {
  const span = document.createElement('span');
  span.className = `tag ${className}`;
  span.textContent = text;
  return span;
}

function simpleVerdictLabel(verdict) {
  const map = {
    'Supported': 'Looks True',
    'Likely True': 'Mostly True',
    'Mixed': 'Mixed — unclear',
    'Unverified': 'Not clear yet',
    'Likely False': 'Mostly False',
    'Refuted': 'Looks False',
  };
  return map[verdict] || 'Not clear yet';
}

function safeTabHttpUrl(tab) {
  const u = tab && tab.url ? String(tab.url).trim() : '';
  return /^https?:\/\/\S+$/i.test(u) ? u : null;
}

function stripCitations(text) {
  return String(text || '')
    .replace(/\s*\(?\bS\d+(?:[,\s]+S\d+)*\)?/g, '')
    .replace(/\s{2,}/g, ' ')
    .replace(/\s+([.,;:])/g, '$1')
    .trim();
}

function renderResult(result) {
  currentResult = result || null;
  if (!result) {
    emptyState.style.display = 'block';
    resultContent.style.display = 'none';
    btnOpenReport.disabled = true;
    btnOpenTech.disabled = true;
    cachedBadge.style.display = 'none';
    investigateBlock.style.display = 'none';
    return;
  }

  emptyState.style.display = 'none';
  resultContent.style.display = 'block';
  btnOpenReport.disabled = !result.id;
  btnOpenTech.disabled = !result.id;
  cachedBadge.style.display = result.cached ? 'inline-flex' : 'none';

  const verdict = safeText(result.overall_verdict, 'Unverified');
  verdictBadge.textContent = simpleVerdictLabel(verdict);
  verdictBadge.className = `verdict-badge ${verdictClass(verdict)}`;

  const needsInvestigate = verdict === 'Mixed' || verdict === 'Unverified';
  confidenceText.textContent = needsInvestigate ? 'Check closer below' : 'Sources agree';

  const claims = Array.isArray(result.claims) ? result.claims : [];
  const topClaim = claims.length > 0 ? claims[0] : null;
  topClaimEl.textContent = topClaim
    ? stripCitations(safeText(topClaim.reasoning || topClaim.claim, ''))
    : safeText(result.input_summary, 'No clear fact found.');

  investigateResult.style.display = 'none';
  clearChildren(investigateResult);
  btnInvestigate.disabled = false;
  btnInvestigate.textContent = 'Investigate further';
  if (needsInvestigate) {
    investigateBlock.style.display = 'block';
    investigatePrompt.textContent = verdict === 'Mixed'
      ? 'Mixed opinion — would you like me to investigate further?'
      : 'Not enough proof yet — would you like me to investigate further?';
  } else {
    investigateBlock.style.display = 'none';
  }

  // Warnings
  const warnings = Array.isArray(result.warnings) ? result.warnings.filter(Boolean) : [];
  clearChildren(warningsList);
  if (warnings.length > 0) {
    warningsBlock.style.display = 'block';
    warnings.slice(0, 3).forEach((w) => {
      const li = document.createElement('li');
      li.textContent = safeText(w, '');
      warningsList.appendChild(li);
    });
  } else {
    warningsBlock.style.display = 'none';
  }

  // Sources (top 3 from top claim, falling back to any claim sources)
  let sources = [];
  if (topClaim && Array.isArray(topClaim.sources)) {
    sources = topClaim.sources.slice(0, 3);
  }
  if (sources.length === 0) {
    for (const c of claims) {
      if (Array.isArray(c.sources)) {
        for (const s of c.sources) {
          sources.push(s);
          if (sources.length >= 3) break;
        }
      }
      if (sources.length >= 3) break;
    }
  }

  clearChildren(sourcesList);
  sourceCount.textContent = sources.length ? `${sources.length} shown` : 'none';
  if (sources.length === 0) {
    const li = document.createElement('li');
    li.className = 'source-item';
    const p = document.createElement('p');
    p.className = 'top-claim';
    p.style.color = '#64748b';
    p.textContent = 'No sources available for this result.';
    li.appendChild(p);
    sourcesList.appendChild(li);
  } else {
    sources.forEach((s) => {
      const li = document.createElement('li');
      li.className = 'source-item';

      const top = document.createElement('div');
      top.className = 'source-top';

      const left = document.createElement('div');
      left.style.minWidth = '0';

      const link = document.createElement('a');
      link.className = 'source-link';
      link.href = safeText(s.url, '#');
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.textContent = truncate(safeText(s.title, safeText(s.domain, 'Source')), 90);
      link.title = safeText(s.url, '');

      const domain = document.createElement('span');
      domain.className = 'source-domain';
      domain.textContent = safeText(s.domain, '');

      left.appendChild(link);
      left.appendChild(domain);
      top.appendChild(left);

      const badges = document.createElement('div');
      badges.className = 'source-badges';
      badges.appendChild(makeTag(safeText(s.source_tier, 'unknown'), tierClass(s.source_tier)));
      badges.appendChild(makeTag(safeText(s.stance, 'neutral'), stanceClass(s.stance)));

      li.appendChild(top);
      li.appendChild(badges);
      sourcesList.appendChild(li);
    });
  }

  const metaParts = [];
  if (result.id) metaParts.push(`ID: ${truncate(result.id, 18)}`);
  if (result.processing_ms !== undefined && result.processing_ms !== null) metaParts.push(`${result.processing_ms} ms`);
  if (result.created_at) metaParts.push(formatTime(result.created_at));
  resultMeta.textContent = metaParts.join(' · ');
}

async function refreshHealth() {
  const res = await sendMessage({ type: 'GET_HEALTH' });
  if (res && res.ok) {
    renderHealth(res.health, null);
    const enabled = Boolean(res.health && res.health.access_control && res.health.access_control.enabled);
    if (hostedAuthControls) hostedAuthControls.style.display = enabled ? 'block' : 'none';
    if (enabled) {
      const auth = await sendMessage({ type: 'AUTH_STATUS' });
      if (accessStatus) accessStatus.textContent = auth && auth.authenticated ? 'Signed in on this browser.' : 'Enter the shared access password to sign in.';
    }
  } else {
    // Try to show stored health error
    const stateRes = await sendMessage({ type: 'GET_STATE' });
    const state = stateRes && stateRes.state ? stateRes.state : {};
    renderHealth(state.health || null, state.healthError || (res && res.error) || 'Offline');
  }
}

function requestHostPermissions(...values) {
  const origins = [];
  for (const value of values) {
    let parsed;
    try { parsed = new URL(value); } catch { return Promise.resolve(false); }
    if (parsed.protocol === 'http:' && ['localhost', '127.0.0.1'].includes(parsed.hostname)) continue;
    if (parsed.protocol !== 'https:') return Promise.resolve(false);
    origins.push(`${parsed.origin}/*`);
  }
  if (!origins.length) return Promise.resolve(true);
  return new Promise((resolve) => chrome.permissions.request({ origins: [...new Set(origins)] }, resolve));
}

async function handleAccessLogin() {
  const password = (accessPasswordInput && accessPasswordInput.value) || '';
  if (!password) { if (accessStatus) accessStatus.textContent = 'Enter the hosted access password first.'; return; }
  btnAccessLogin.disabled = true;
  const result = await sendMessage({ type: 'AUTH_LOGIN', password });
  accessPasswordInput.value = '';
  btnAccessLogin.disabled = false;
  if (accessStatus) accessStatus.textContent = result && result.ok ? 'Signed in on this browser.' : (result && result.error) || 'Sign-in failed.';
}

async function handleAccessLogout() {
  await sendMessage({ type: 'AUTH_LOGOUT' });
  if (accessStatus) accessStatus.textContent = 'Signed out.';
}

async function loadState() {
  const res = await sendMessage({ type: 'GET_STATE' });
  if (!res || !res.ok) return;
  const state = res.state || {};
  if (state.apiBaseUrl) {
    currentApiBase = state.apiBaseUrl;
    apiBaseLabel.textContent = `API: ${currentApiBase}`;
    apiBaseInput.value = currentApiBase;
  }
  if (state.webAppUrl) {
    currentWebApp = state.webAppUrl;
    webAppInput.value = currentWebApp;
  }
  renderHealth(state.health || null, state.healthError || null);
  if (state.latestResult) {
    renderResult(state.latestResult);
  }
  if (state.lastStatus && state.lastStatus.message) {
    const tone = state.lastStatus.state === 'error' ? 'error' : (state.lastStatus.state === 'done' ? 'ok' : '');
    setStatus(state.lastStatus.message, tone);
  } else if (state.lastError) {
    setStatus(state.lastError, 'error');
  }
}

async function getActiveTab() {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  return tabs && tabs[0] ? tabs[0] : null;
}

async function handleCheckSelection() {
  setBusy(true);
  setStatus('Getting selected text…', '');
  try {
    const tab = await getActiveTab();
    if (!tab || !tab.id) {
      setStatus('No active tab found.', 'error');
      return;
    }
    // Ask background to get selection; it injects content.js on demand with activeTab/scripting.
    const selectionRes = await sendMessage({ type: 'GET_SELECTION_TEXT', tabId: tab.id });
    const selection = selectionRes && selectionRes.ok ? (selectionRes.text || '') : '';
    if (!selection) {
      setStatus('No selection detected. Select text on the page first, or use Scan current page.', 'error');
      return;
    }
    setStatus('Checking selected text…', '');
    const res = await sendMessage({
      type: 'CHECK_TEXT',
      text: selection,
      inputType: 'selection',
      sourceUrl: safeTabHttpUrl(tab),
      maxClaims: Number(maxClaimsSelect.value) || 5,
      forceRefresh: false,
    });
    if (res && res.ok) {
      renderResult(res.result);
      setStatus('Check complete.', 'ok');
      await refreshHealth();
    } else {
      setStatus(res && res.error ? res.error : 'Check failed.', 'error');
    }
  } finally {
    setBusy(false);
  }
}

async function handleScanPage() {
  setBusy(true);
  setStatus('Reading page text…', '');
  try {
    const tab = await getActiveTab();
    if (!tab || !tab.id) {
      setStatus('No active tab found.', 'error');
      return;
    }
    const res = await sendMessage({
      type: 'CHECK_PAGE',
      tabId: tab.id,
      sourceUrl: tab.url || null,
      maxClaims: Number(maxClaimsSelect.value) || 5,
      forceRefresh: false,
    });
    if (res && res.ok) {
      renderResult(res.result);
      setStatus('Check complete.', 'ok');
      await refreshHealth();
    } else {
      setStatus(res && res.error ? res.error : 'Could not scan this page.', 'error');
    }
  } finally {
    setBusy(false);
  }
}

async function handleCheckPasted() {
  const text = (manualText.value || '').trim();
  if (!text) {
    setStatus('Paste some text to check first.', 'error');
    manualText.focus();
    return;
  }
  setBusy(true);
  setStatus('Checking pasted text…', '');
  try {
    const tab = await getActiveTab();
    const res = await sendMessage({
      type: 'CHECK_TEXT',
      text,
      inputType: 'text',
      sourceUrl: safeTabHttpUrl(tab),
      maxClaims: Number(maxClaimsSelect.value) || 5,
      forceRefresh: false,
    });
    if (res && res.ok) {
      renderResult(res.result);
      setStatus('Check complete.', 'ok');
      await refreshHealth();
    } else {
      setStatus(res && res.error ? res.error : 'Check failed.', 'error');
    }
  } finally {
    setBusy(false);
  }
}

function handleOpenReport(view = 'simple') {
  if (!currentResult || !currentResult.id) return;
  const base = String(currentWebApp || DEFAULT_WEB_APP).replace(/\/$/, '');
  const url = `${base}/?view=${encodeURIComponent(view)}&id=${encodeURIComponent(currentResult.id)}`;
  chrome.tabs.create({ url });
}

async function handleInvestigate() {
  if (!currentResult) return;
  const claims = Array.isArray(currentResult.claims) ? currentResult.claims : [];
  const target =
    (claims.find((c) => c.verdict === 'Mixed' || c.verdict === 'Unverified') || claims[0] || {}).claim ||
    currentResult.input_summary ||
    '';
  if (!target) return;
  btnInvestigate.disabled = true;
  btnInvestigate.textContent = 'Looking closer…';
  const prev = (claims[0] && claims[0].reasoning) || '';
  const tab = await getActiveTab();
  const res = await sendMessage({
    type: 'INVESTIGATE_CLAIM',
    claim: target,
    previousSummary: prev,
    sourceUrl: safeTabHttpUrl(tab),
  });
  btnInvestigate.disabled = false;
  btnInvestigate.textContent = 'Investigate again';
  if (!res || !res.ok || !res.result) {
    investigateResult.style.display = 'block';
    investigateResult.textContent = 'Could not run deeper search right now. Try again in a moment.';
    return;
  }
  const d = res.result;
  clearChildren(investigateResult);
  const title = document.createElement('strong');
  title.textContent = `${d.simple_verdict}: ${d.headline}`;
  const p = document.createElement('p');
  p.style.margin = '4px 0 0';
  p.textContent = stripCitations(d.summary);
  investigateResult.appendChild(title);
  investigateResult.appendChild(p);
  if (Array.isArray(d.sources) && d.sources.length) {
    d.sources.slice(0, 3).forEach((s) => {
      if (!s || !s.url) return;
      const a = document.createElement('a');
      a.href = s.url;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      a.style.display = 'block';
      a.style.marginTop = '4px';
      a.style.color = '#0f172a';
      a.textContent = `${truncate(s.title || s.domain, 55)} ↗`;
      investigateResult.appendChild(a);
    });
  }
  investigateResult.style.display = 'block';
}

async function handleSaveSettings() {
  const apiBase = (apiBaseInput.value || '').trim().replace(/\/$/, '') || DEFAULT_API_BASE;
  const webApp = (webAppInput.value || '').trim().replace(/\/$/, '') || DEFAULT_WEB_APP;
  const showPill = togglePill ? Boolean(togglePill.checked) : true;
  const hostsAllowed = await requestHostPermissions(apiBase, webApp);
  if (!hostsAllowed) {
    settingsSaved.textContent = 'Use local URLs or HTTPS URLs with extension permission.';
    return;
  }
  const [a, w] = await Promise.all([
    sendMessage({ type: 'SET_API_BASE', apiBaseUrl: apiBase }),
    sendMessage({ type: 'SET_WEB_APP_URL', webAppUrl: webApp }),
    chrome.storage.local.set({ showSelectionPill: showPill }),
  ]);
  if (a && a.ok) {
    currentApiBase = a.apiBaseUrl;
    apiBaseLabel.textContent = `API: ${currentApiBase}`;
    apiBaseInput.value = currentApiBase;
  }
  if (w && w.ok) {
    currentWebApp = w.webAppUrl;
    webAppInput.value = currentWebApp;
  }
  settingsSaved.textContent = (a && a.ok && w && w.ok) ? 'Saved.' : 'Save failed.';
  await refreshHealth();
}

function init() {
  btnSelection.addEventListener('click', handleCheckSelection);
  btnPage.addEventListener('click', handleScanPage);
  btnCheckText.addEventListener('click', handleCheckPasted);
  btnOpenReport.addEventListener('click', () => handleOpenReport('simple'));
  btnOpenTech.addEventListener('click', () => handleOpenReport('tech'));
  btnInvestigate.addEventListener('click', handleInvestigate);
  btnSaveSettings.addEventListener('click', handleSaveSettings);
  if (btnAccessLogin) btnAccessLogin.addEventListener('click', handleAccessLogin);
  if (btnAccessLogout) btnAccessLogout.addEventListener('click', handleAccessLogout);

  chrome.storage.local.get(['showSelectionPill'], (items) => {
    if (togglePill && typeof items?.showSelectionPill === 'boolean') {
      togglePill.checked = items.showSelectionPill;
    }
  });

  chrome.storage.onChanged.addListener((changes, area) => {
    if (area !== 'local') return;
    if (changes.latestResult && changes.latestResult.newValue) {
      renderResult(changes.latestResult.newValue);
    }
    if (changes.lastStatus && changes.lastStatus.newValue && changes.lastStatus.newValue.message) {
      const st = changes.lastStatus.newValue;
      const tone = st.state === 'error' ? 'error' : (st.state === 'done' ? 'ok' : '');
      setStatus(st.message, tone);
    }
  });

  loadState().then(() => {
    // Refresh health in background when popup opens.
    refreshHealth().catch(() => {});
    // Ensure API base label and settings inputs are set.
    sendMessage({ type: 'GET_API_BASE' }).then((res) => {
      if (res && res.ok && res.apiBaseUrl) {
        currentApiBase = res.apiBaseUrl;
        apiBaseLabel.textContent = `API: ${currentApiBase}`;
        apiBaseInput.value = currentApiBase;
      } else {
        apiBaseLabel.textContent = `API: ${currentApiBase}`;
        apiBaseInput.value = currentApiBase;
      }
      if (res && res.ok && res.webAppUrl) {
        currentWebApp = res.webAppUrl;
        webAppInput.value = currentWebApp;
      } else {
        webAppInput.value = currentWebApp;
      }
    });
  });
}

document.addEventListener('DOMContentLoaded', init);
