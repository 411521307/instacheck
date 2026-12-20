/**
 * Background service worker for AI Lab Fact-Checker.
 * - Registers "Fact-check selection" context menu
 * - Performs ALL network fetches to the backend
 * - Stores latest result/status in chrome.storage.local
 * - Updates the action badge
 */

const DEFAULT_API_BASE = 'http://localhost:8000';
const DEFAULT_WEB_APP = 'http://localhost:5173';
const API_BASE_KEY = 'apiBaseUrl';
const WEB_APP_KEY = 'webAppUrl';
const LATEST_KEY = 'latestResult';
const STATUS_KEY = 'lastStatus';
const ACCESS_TOKEN_KEY = 'accessToken';
const ACCESS_EXPIRES_KEY = 'accessTokenExpiresAt';
const MAX_SELECTION_CHARS = 15000;

function getApiBase() {
  return new Promise((resolve) => {
    chrome.storage.local.get([API_BASE_KEY], (items) => {
      const raw = (items && items[API_BASE_KEY]) || DEFAULT_API_BASE;
      resolve(String(raw).replace(/\/$/, ''));
    });
  });
}

function setStorage(obj) {
  return new Promise((resolve) => chrome.storage.local.set(obj, () => resolve()));
}

function getStorage(keys) {
  return new Promise((resolve) => chrome.storage.local.get(keys, (items) => resolve(items || {})));
}

async function setBadge(text, color) {
  try {
    await chrome.action.setBadgeText({ text });
    if (color) {
      await chrome.action.setBadgeBackgroundColor({ color });
    }
  } catch {
    // Badge updates are best-effort.
  }
}

function badgeForVerdict(verdict) {
  switch (verdict) {
    case 'Supported': return { text: 'OK', color: '#059669' };
    case 'Likely True': return { text: 'OK', color: '#65a30d' };
    case 'Mixed': return { text: 'MIX', color: '#d97706' };
    case 'Unverified': return { text: '?', color: '#64748b' };
    case 'Likely False': return { text: 'NO', color: '#ea580c' };
    case 'Refuted': return { text: 'NO', color: '#dc2626' };
    default: return { text: '', color: '#64748b' };
  }
}

async function setStatus(status) {
  await setStorage({ [STATUS_KEY]: { ...status, at: new Date().toISOString() } });
}

async function apiFetch(path, options = {}) {
  const base = await getApiBase();
  const url = `${base}${path}`;
  const { auth = true, headers: customHeaders = {}, ...requestOptions } = options;
  const headers = { 'Content-Type': 'application/json', ...customHeaders };
  if (auth) {
    const stored = await getStorage([ACCESS_TOKEN_KEY]);
    if (stored[ACCESS_TOKEN_KEY]) headers.Authorization = `Bearer ${stored[ACCESS_TOKEN_KEY]}`;
  }
  const res = await fetch(url, {
    ...requestOptions,
    headers,
  });
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    if (res.status === 401 && auth) await chrome.storage.local.remove([ACCESS_TOKEN_KEY, ACCESS_EXPIRES_KEY]);
    const detail = data && typeof data === 'object' && data.detail ? data.detail : `Request failed (${res.status})`;
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
  }
  return data;
}

async function fetchHealth() {
  try {
    const health = await apiFetch('/api/health', { auth: false });
    await setStorage({ health, healthError: null, healthCheckedAt: new Date().toISOString() });
    return { ok: true, health };
  } catch (err) {
    const message = err && err.message ? err.message : String(err);
    await setStorage({ health: null, healthError: message, healthCheckedAt: new Date().toISOString() });
    return { ok: false, error: message };
  }
}

async function runAccessLogin(password) {
  const result = await apiFetch('/api/auth/login', {
    method: 'POST',
    auth: false,
    body: JSON.stringify({ password: String(password || '') }),
  });
  await setStorage({
    [ACCESS_TOKEN_KEY]: result.access_token,
    [ACCESS_EXPIRES_KEY]: Date.now() + (Number(result.expires_in) || 3600) * 1000,
  });
  return { ok: true };
}

async function getAccessStatus() {
  const stored = await getStorage([ACCESS_TOKEN_KEY]);
  if (!stored[ACCESS_TOKEN_KEY]) return { ok: true, authenticated: false };
  try {
    await apiFetch('/api/auth/session');
    return { ok: true, authenticated: true };
  } catch {
    return { ok: true, authenticated: false };
  }
}

function safeHttpUrl(value) {
  if (!value || typeof value !== 'string') return null;
  return /^https?:\/\/\S+$/i.test(value.trim()) ? value.trim() : null;
}

async function sendTabCardMessage(tabId, payload) {
  if (!tabId) return;
  try {
    await chrome.tabs.sendMessage(tabId, payload);
  } catch {
    const injected = await injectContentScript(tabId);
    if (!injected) return;
    try {
      await chrome.tabs.sendMessage(tabId, payload);
    } catch {
      // ignore restricted pages (chrome://, Web Store, etc.)
    }
  }
}

async function runInvestigate({ claim, previousSummary, sourceUrl }) {
  const clean = String(claim || '').trim().slice(0, 1200);
  if (!clean) {
    return { ok: false, error: 'No claim to investigate.' };
  }
  try {
    const result = await apiFetch('/api/investigate', {
      method: 'POST',
      body: JSON.stringify({
        claim: clean,
        previous_summary: previousSummary ? String(previousSummary).slice(0, 1000) : null,
        source_url: safeHttpUrl(sourceUrl),
      }),
    });
    return { ok: true, result };
  } catch (err) {
    return { ok: false, error: err && err.message ? err.message : String(err) };
  }
}

async function runSmartCheck({ content, officialReference, sourceUrl, maxClaims }) {
  const trimmed = String(content || '').trim().slice(0, MAX_SELECTION_CHARS);
  if (!trimmed) {
    return { ok: false, error: 'No text found to check.' };
  }
  await setBadge('...', '#2563eb');
  await setStatus({ state: 'checking', message: 'Checking…' });
  try {
    const data = await apiFetch('/api/smart-check', {
      method: 'POST',
      body: JSON.stringify({
        content: trimmed,
        official_reference: officialReference ? String(officialReference).trim() : null,
        source_url: safeHttpUrl(sourceUrl),
        max_claims: typeof maxClaims === 'number' ? maxClaims : 2,
        force_refresh: false,
      }),
    });
    if (data.kind === 'scam' && data.scam_result) {
      const r = data.scam_result;
      const color = r.risk_level === 'High Risk' ? '#dc2626' : (r.risk_level === 'Suspicious' ? '#d97706' : '#059669');
      const text = r.risk_level === 'High Risk' ? 'SCAM' : (r.risk_level === 'Suspicious' ? '!' : 'OK');
      await setBadge(text, color);
      await setStorage({ latestScamResult: r });
      await setStatus({ state: 'done', message: r.risk_level });
      return { ok: true, kind: 'scam', scam_result: r };
    }
    const result = data.fact_result;
    const badge = badgeForVerdict(result && result.overall_verdict);
    await setStorage({ [LATEST_KEY]: result, lastError: null });
    await setBadge(badge.text, badge.color);
    await setStatus({ state: 'done', message: 'Done', verdict: result.overall_verdict, id: result.id });
    fetchHealth();
    return { ok: true, kind: 'fact', fact_result: result };
  } catch (err) {
    const message = err && err.message ? err.message : String(err);
    await setStorage({ lastError: message });
    await setBadge('ERR', '#dc2626');
    await setStatus({ state: 'error', message });
    return { ok: false, error: message };
  }
}

async function runScamCheck({ content, officialReference, mode = 'auto' }) {
  const trimmed = String(content || '').trim().slice(0, 6000);
  if (!trimmed) {
    return { ok: false, error: 'No text found to check for scams.' };
  }
  await setBadge('...', '#d97706');
  try {
    const result = await apiFetch('/api/scam-check', {
      method: 'POST',
      body: JSON.stringify({
        content: trimmed,
        official_reference: officialReference ? String(officialReference).trim() : null,
        mode,
      }),
    });
    const color = result.risk_level === 'High Risk' ? '#dc2626' : (result.risk_level === 'Suspicious' ? '#d97706' : '#059669');
    const text = result.risk_level === 'High Risk' ? 'SCAM' : (result.risk_level === 'Suspicious' ? '!' : 'OK');
    await setBadge(text, color);
    await setStorage({ latestScamResult: result });
    return { ok: true, result };
  } catch (err) {
    await setBadge('ERR', '#dc2626');
    return { ok: false, error: err && err.message ? err.message : String(err) };
  }
}

async function runCheck({ content, inputType, sourceUrl, maxClaims, forceRefresh }) {
  const trimmed = String(content || '').trim().slice(0, MAX_SELECTION_CHARS);
  if (!trimmed) {
    throw new Error('No text found to fact-check.');
  }

  await setBadge('...', '#2563eb');
  await setStatus({ state: 'checking', message: 'Checking…' });

  const cleanSourceUrl = inputType === 'url' ? safeHttpUrl(sourceUrl || trimmed) : safeHttpUrl(sourceUrl);
  const payload = {
    input_type: inputType || 'text',
    content: trimmed,
    source_url: cleanSourceUrl,
    options: {
      max_claims: typeof maxClaims === 'number' ? maxClaims : 5,
      force_refresh: Boolean(forceRefresh),
    },
  };

  try {
    const result = await apiFetch('/api/check', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    const badge = badgeForVerdict(result && result.overall_verdict);
    await setStorage({ [LATEST_KEY]: result, lastError: null });
    await setBadge(badge.text, badge.color);
    await setStatus({ state: 'done', message: 'Done', verdict: result.overall_verdict, id: result.id });
    // Also refresh health opportunistically.
    fetchHealth();
    return { ok: true, result };
  } catch (err) {
    const message = err && err.message ? err.message : String(err);
    await setStorage({ lastError: message });
    await setBadge('ERR', '#dc2626');
    await setStatus({ state: 'error', message });
    return { ok: false, error: message };
  }
}

async function injectContentScript(tabId) {
  try {
    await chrome.scripting.executeScript({ target: { tabId }, files: ['content.js'] });
    return true;
  } catch {
    return false;
  }
}

async function requestPageText(tabId) {
  try {
    const response = await chrome.tabs.sendMessage(tabId, { type: 'GET_PAGE_TEXT' });
    if (response && response.ok && response.text) return response;
  } catch {
    // try injection then retry once
  }
  const injected = await injectContentScript(tabId);
  if (!injected) return null;
  try {
    const response = await chrome.tabs.sendMessage(tabId, { type: 'GET_PAGE_TEXT' });
    if (response && response.ok && response.text) return response;
  } catch {
    return null;
  }
  return null;
}

async function requestSelectionText(tabId) {
  try {
    const response = await chrome.tabs.sendMessage(tabId, { type: 'GET_SELECTION_TEXT' });
    if (response && response.ok) return response;
  } catch {
    // ignore and try injection
  }
  await injectContentScript(tabId);
  try {
    const response = await chrome.tabs.sendMessage(tabId, { type: 'GET_SELECTION_TEXT' });
    if (response && response.ok) return response;
  } catch {
    return null;
  }
  return null;
}

// Context menu setup
chrome.runtime.onInstalled.addListener(() => {
  try {
    chrome.contextMenus.create({
      id: 'smartcheck-selection',
      title: 'Check this (fact or scam)',
      contexts: ['selection', 'link'],
    });
  } catch {
    // ignore duplicate/create errors
  }
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== 'smartcheck-selection') return;
  const target = (info.linkUrl || info.selectionText || '').trim();
  const sourceUrl = (tab && tab.url) || null;
  if (!target) return;
  await sendTabCardMessage(tab && tab.id, { type: 'FC_SHOW_LOADING', text: target });
  const outcome = await runSmartCheck({ content: target, sourceUrl, maxClaims: 2 });
  if (!outcome.ok) {
    await sendTabCardMessage(tab && tab.id, { type: 'FC_SHOW_ERROR', error: outcome.error });
  } else if (outcome.kind === 'scam') {
    await sendTabCardMessage(tab && tab.id, { type: 'FC_SHOW_SCAM_RESULT', result: outcome.scam_result });
  } else {
    await sendTabCardMessage(tab && tab.id, { type: 'FC_SHOW_RESULT', result: outcome.fact_result, text: target });
  }
});

// Message handler for popup/content
chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  (async () => {
    if (!message || typeof message !== 'object') return;

    if (message.type === 'SMART_CHECK') {
      const res = await runSmartCheck({
        content: message.content,
        officialReference: message.officialReference || null,
        sourceUrl: message.sourceUrl || null,
        maxClaims: message.maxClaims,
      });
      sendResponse(res);
      return;
    }

    if (message.type === 'SCAM_CHECK') {
      const res = await runScamCheck({
        content: message.content,
        officialReference: message.officialReference || null,
        mode: message.mode || 'auto',
      });
      sendResponse(res);
      return;
    }

    if (message.type === 'INVESTIGATE_CLAIM') {
      const res = await runInvestigate({
        claim: message.claim,
        previousSummary: message.previousSummary,
        sourceUrl: message.sourceUrl || null,
      });
      sendResponse(res);
      return;
    }

    if (message.type === 'CHECK_TEXT') {
      const res = await runCheck({
        content: message.text,
        inputType: message.inputType || 'text',
        sourceUrl: message.sourceUrl || null,
        maxClaims: message.maxClaims,
        forceRefresh: message.forceRefresh,
      });
      sendResponse(res);
      return;
    }

    if (message.type === 'CHECK_PAGE') {
      const tabId = message.tabId;
      const page = tabId ? await requestPageText(tabId) : null;
      const text = page && page.text ? page.text : '';
      if (!text) {
        const err = 'Could not read page text. Try selecting text or a different page.';
        await setStorage({ lastError: err });
        await setBadge('ERR', '#dc2626');
        await setStatus({ state: 'error', message: err });
        sendResponse({ ok: false, error: err });
        return;
      }
      const res = await runCheck({
        content: text,
        inputType: page && page.usedSelection ? 'selection' : 'text',
        sourceUrl: (page && page.url) || message.sourceUrl || null,
        maxClaims: message.maxClaims,
        forceRefresh: message.forceRefresh,
      });
      sendResponse(res);
      return;
    }

    if (message.type === 'GET_HEALTH') {
      const res = await fetchHealth();
      sendResponse(res);
      return;
    }

    if (message.type === 'GET_SELECTION_TEXT') {
      const tabId = message.tabId;
      if (!tabId) {
        sendResponse({ ok: false, error: 'No active tab.' });
        return;
      }
      const res = await requestSelectionText(tabId);
      if (res && res.ok) {
        sendResponse({ ok: true, text: res.text, url: res.url || '', title: res.title || '' });
      } else {
        sendResponse({ ok: true, text: '', url: '', title: '' });
      }
      return;
    }

    if (message.type === 'GET_STATE') {
      const data = await getStorage([LATEST_KEY, STATUS_KEY, 'lastError', 'health', 'healthError', 'healthCheckedAt', API_BASE_KEY, WEB_APP_KEY, ACCESS_TOKEN_KEY, ACCESS_EXPIRES_KEY]);
      sendResponse({ ok: true, state: data });
      return;
    }

    if (message.type === 'SET_API_BASE') {
      const value = String(message.apiBaseUrl || DEFAULT_API_BASE).replace(/\/$/, '');
      await setStorage({ [API_BASE_KEY]: value });
      sendResponse({ ok: true, apiBaseUrl: value });
      return;
    }

    if (message.type === 'AUTH_LOGIN') {
      try { sendResponse(await runAccessLogin(message.password)); }
      catch (err) { sendResponse({ ok: false, error: err && err.message ? err.message : String(err) }); }
      return;
    }

    if (message.type === 'AUTH_STATUS') {
      sendResponse(await getAccessStatus());
      return;
    }

    if (message.type === 'AUTH_LOGOUT') {
      await chrome.storage.local.remove([ACCESS_TOKEN_KEY, ACCESS_EXPIRES_KEY]);
      sendResponse({ ok: true });
      return;
    }

    if (message.type === 'GET_API_BASE') {
      const base = await getApiBase();
      const items = await getStorage([WEB_APP_KEY]);
      sendResponse({ ok: true, apiBaseUrl: base, webAppUrl: items[WEB_APP_KEY] || DEFAULT_WEB_APP });
      return;
    }

    if (message.type === 'SET_WEB_APP_URL') {
      const value = String(message.webAppUrl || DEFAULT_WEB_APP).replace(/\/$/, '');
      await setStorage({ [WEB_APP_KEY]: value });
      sendResponse({ ok: true, webAppUrl: value });
      return;
    }

    if (message.type === 'GET_WEB_APP_URL') {
      const items = await getStorage([WEB_APP_KEY]);
      sendResponse({ ok: true, webAppUrl: items[WEB_APP_KEY] || DEFAULT_WEB_APP });
      return;
    }

    sendResponse({ ok: false, error: 'Unknown message type' });
  })().catch((err) => {
    const message = err && err.message ? err.message : String(err);
    sendResponse({ ok: false, error: message });
  });

  // Return true to indicate async response.
  return true;
});
