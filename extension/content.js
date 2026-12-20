/**
 * Content script for AI Lab Fact-Checker (v5).
 * - Shows a tiny "Check fact" pill when the user selects text on a webpage
 *   (NO network calls happen unless the user clicks it).
 * - Renders a clean, non-blocking Shadow DOM floating verdict card right on
 *   the page showing True / False / Mixed + an "Investigate further" button.
 * - Also responds to GET_SELECTION_TEXT and GET_PAGE_TEXT requests.
 */

(() => {
  if (globalThis.__aiLabFactCheckerLoaded) return;
  globalThis.__aiLabFactCheckerLoaded = true;

  const MIN_SELECTION_CHARS = 15;
  const MAX_SELECTION_CHARS = 1200;
  let showPillEnabled = true;

  let pillHost = null;
  let cardHost = null;
  let cardShadow = null;
  let lastSelectedText = '';
  let lastRangeRect = null;
  let currentCardResult = null;
  let currentWebAppUrl = 'http://localhost:5173';

  function loadPrefs() {
    try {
      chrome.storage.local.get(['showSelectionPill', 'webAppUrl'], (items) => {
        if (chrome.runtime.lastError) return;
        if (typeof items?.showSelectionPill === 'boolean') {
          showPillEnabled = items.showSelectionPill;
        }
        if (items?.webAppUrl) {
          currentWebAppUrl = String(items.webAppUrl).replace(/\/$/, '');
        }
      });
      chrome.storage.onChanged.addListener((changes, area) => {
        if (area !== 'local') return;
        if (changes.showSelectionPill && typeof changes.showSelectionPill.newValue === 'boolean') {
          showPillEnabled = changes.showSelectionPill.newValue;
          if (!showPillEnabled) removePill();
        }
        if (changes.webAppUrl && changes.webAppUrl.newValue) {
          currentWebAppUrl = String(changes.webAppUrl.newValue).replace(/\/$/, '');
        }
      });
    } catch {
      // ignore storage errors in restricted contexts
    }
  }

  function getSelectionText() {
    try {
      const sel = window.getSelection ? window.getSelection().toString() : '';
      return (sel || '').trim();
    } catch {
      return '';
    }
  }

  function getPageText() {
    const selectors = ['article', 'main', '[role="main"]', '.article-body', '.post-content', '.entry-content', '#content'];
    let root = null;
    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el && (el.innerText || '').trim().length > 200) {
        root = el;
        break;
      }
    }
    if (!root) root = document.body || document.documentElement;
    if (!root) return '';
    const clone = root.cloneNode(true);
    const removeSelectors = ['script', 'style', 'noscript', 'svg', 'canvas', 'nav', 'footer', 'header', 'aside', 'form', 'button'];
    for (const sel of removeSelectors) {
      clone.querySelectorAll(sel).forEach((n) => n.remove());
    }
    return (clone.innerText || clone.textContent || '')
      .replace(/\r/g, '')
      .replace(/[ \t]+/g, ' ')
      .replace(/\n{3,}/g, '\n\n')
      .trim()
      .slice(0, 15000);
  }

  function stripCitations(text) {
    return String(text || '')
      .replace(/\s*\(?\bS\d+(?:[,\s]+S\d+)*\)?/g, '')
      .replace(/\s{2,}/g, ' ')
      .replace(/\s+([.,;:])/g, '$1')
      .trim();
  }

  function classifyVerdict(verdict) {
    if (verdict === 'Supported' || verdict === 'Likely True') {
      return {
        tone: 'true',
        icon: '✓',
        label: verdict === 'Supported' ? 'Looks True' : 'Mostly True',
        sub: 'Reliable sources agree with this.',
        needsMore: false,
      };
    }
    if (verdict === 'Refuted' || verdict === 'Likely False') {
      return {
        tone: 'false',
        icon: '✕',
        label: verdict === 'Refuted' ? 'Looks False' : 'Mostly False',
        sub: 'Reliable sources say this is wrong.',
        needsMore: false,
      };
    }
    if (verdict === 'Mixed') {
      return {
        tone: 'mixed',
        icon: '?',
        label: 'Mixed — not totally clear',
        sub: 'Would you like me to investigate further?',
        needsMore: true,
      };
    }
    return {
      tone: 'unclear',
      icon: '?',
      label: 'Not enough proof yet',
      sub: 'Would you like me to investigate further?',
      needsMore: true,
    };
  }

  function removePill() {
    if (pillHost && pillHost.parentNode) pillHost.parentNode.removeChild(pillHost);
    pillHost = null;
  }

  function removeCard() {
    if (cardHost && cardHost.parentNode) cardHost.parentNode.removeChild(cardHost);
    cardHost = null;
    cardShadow = null;
    currentCardResult = null;
  }

  function showSelectionPill(rect, text) {
    removePill();
    if (!showPillEnabled || !rect) return;
    lastSelectedText = text;
    lastRangeRect = rect;

    pillHost = document.createElement('div');
    pillHost.id = 'ailab-fc-pill-host';
    const top = Math.max(8, Math.min(window.innerHeight - 44, rect.bottom + 8));
    const left = Math.max(8, Math.min(window.innerWidth - 135, rect.left + Math.min(rect.width / 2 - 55, 160)));
    pillHost.style.cssText = `position:fixed;z-index:2147483646;top:${top}px;left:${left}px;pointer-events:auto;`;

    const shadow = pillHost.attachShadow({ mode: 'open' });
    const style = document.createElement('style');
    style.textContent = `
      button {
        all: initial;
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 7px 12px;
        border-radius: 999px;
        background: #0f172a;
        color: #ffffff;
        font: 600 12.5px/1 system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.25);
        cursor: pointer;
        border: 1px solid rgba(255,255,255,0.16);
        transition: transform 0.12s ease, background 0.12s ease;
      }
      button:hover { background: #1e293b; transform: translateY(-1px); }
      button:focus-visible { outline: 2px solid #38bdf8; outline-offset: 2px; }
      .dot { width: 14px; height: 14px; border-radius: 999px; background: #10b981; color: #fff; display: inline-flex; align-items: center; justify-content: center; font-size: 10px; font-weight: 800; }
    `;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.setAttribute('aria-label', 'Fact-check selected text');
    const dot = document.createElement('span');
    dot.className = 'dot';
    dot.textContent = '✓';
    const label = document.createElement('span');
    label.textContent = 'Check';
    btn.appendChild(dot);
    btn.appendChild(label);

    btn.addEventListener('mousedown', (e) => {
      e.preventDefault();
      e.stopPropagation();
    });
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      const chosen = lastSelectedText;
      removePill();
      startQuickCheck(chosen);
    });

    shadow.appendChild(style);
    shadow.appendChild(btn);
    document.documentElement.appendChild(pillHost);
  }

  function ensureCard() {
    if (cardHost && cardShadow) return cardShadow;
    cardHost = document.createElement('div');
    cardHost.id = 'ailab-fc-card-host';
    cardHost.style.cssText = 'position:fixed;z-index:2147483647;top:16px;right:16px;width:356px;max-width:calc(100vw - 24px);pointer-events:auto;';
    cardShadow = cardHost.attachShadow({ mode: 'open' });

    const style = document.createElement('style');
    style.textContent = `
      * { box-sizing: border-box; font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
      .card {
        background: #ffffff;
        color: #0f172a;
        border: 1px solid #e2e8f0;
        border-radius: 16px;
        box-shadow: 0 20px 48px rgba(15, 23, 42, 0.22);
        overflow: hidden;
        animation: fc-in 0.16s ease-out;
      }
      @keyframes fc-in {
        from { opacity: 0; transform: translateY(-6px) scale(0.98); }
        to { opacity: 1; transform: translateY(0) scale(1); }
      }
      .top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 10px 12px 10px 14px;
        border-bottom: 1px solid #f1f5f9;
        background: #f8fafc;
      }
      .brand { font-size: 12px; font-weight: 700; color: #334155; display: flex; align-items: center; gap: 6px; }
      .brand-dot { width: 18px; height: 18px; border-radius: 6px; background: #0f172a; color: #fff; font-size: 10px; display: inline-flex; align-items: center; justify-content: center; }
      .close {
        border: none; background: transparent; color: #64748b; font-size: 18px; line-height: 1;
        width: 28px; height: 28px; border-radius: 8px; cursor: pointer; display: inline-flex; align-items: center; justify-content: center;
      }
      .close:hover { background: #e2e8f0; color: #0f172a; }
      .body { padding: 14px; }
      .banner {
        display: flex; align-items: flex-start; gap: 11px; padding: 12px; border-radius: 12px; border: 1px solid transparent;
      }
      .banner.true { background: #ecfdf5; border-color: #a7f3d0; color: #064e3b; }
      .banner.false { background: #fef2f2; border-color: #fecaca; color: #7f1d1d; }
      .banner.mixed { background: #fffbeb; border-color: #fde68a; color: #78350f; }
      .banner.unclear { background: #f1f5f9; border-color: #cbd5e1; color: #1e293b; }
      .banner.loading { background: #f8fafc; border-color: #e2e8f0; color: #334155; }
      .icon {
        flex-shrink: 0; width: 32px; height: 32px; border-radius: 10px; display: inline-flex; align-items: center; justify-content: center;
        color: #fff; font-weight: 800; font-size: 15px;
      }
      .true .icon { background: #059669; }
      .false .icon { background: #dc2626; }
      .mixed .icon { background: #d97706; }
      .unclear .icon { background: #475569; }
      .verdict-title { margin: 0; font-size: 16px; font-weight: 800; line-height: 1.25; }
      .verdict-sub { margin: 3px 0 0; font-size: 12.5px; line-height: 1.4; opacity: 0.9; }
      .reason { margin: 11px 0 0; font-size: 13px; line-height: 1.5; color: #334155; }
      .spinner {
        width: 22px; height: 22px; border: 3px solid #e2e8f0; border-top-color: #0f172a; border-radius: 50%;
        animation: fc-spin 0.7s linear infinite; flex-shrink: 0; margin-top: 2px;
      }
      @keyframes fc-spin { to { transform: rotate(360deg); } }
      .btn-investigate {
        margin-top: 12px; width: 100%; border: none; border-radius: 10px; padding: 10px 12px;
        background: #0f172a; color: #fff; font-size: 13px; font-weight: 700; cursor: pointer;
      }
      .btn-investigate:hover { background: #1e293b; }
      .btn-investigate:disabled { opacity: 0.6; cursor: not-allowed; }
      .followup {
        margin-top: 12px; padding: 11px; border-radius: 10px; border: 1px solid #e2e8f0; background: #f8fafc;
      }
      .followup.true { background: #ecfdf5; border-color: #a7f3d0; }
      .followup.false { background: #fef2f2; border-color: #fecaca; }
      .followup.mixed { background: #fffbeb; border-color: #fde68a; }
      .followup-tag { margin: 0; font-size: 10.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: #475569; }
      .followup-title { margin: 3px 0 0; font-size: 14px; font-weight: 700; color: #0f172a; }
      .followup-text { margin: 4px 0 0; font-size: 12.5px; line-height: 1.45; color: #334155; }
      .links { margin: 10px 0 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 5px; }
      .links a {
        font-size: 12px; color: #0f172a; text-decoration: underline; text-decoration-color: #cbd5e1;
        text-underline-offset: 2px; display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
      }
      .links a:hover { text-decoration-color: #0f172a; }
      .footer {
        display: flex; align-items: center; justify-content: space-between; gap: 8px;
        padding: 9px 14px; border-top: 1px solid #f1f5f9; background: #f8fafc;
      }
      .footer-link {
        font-size: 12px; font-weight: 600; color: #0f172a; text-decoration: none;
        border: 1px solid #cbd5e1; background: #fff; border-radius: 8px; padding: 5px 9px;
      }
      .footer-link:hover { background: #f1f5f9; }
      .footer-muted {
        font-size: 11.5px; font-weight: 600; color: #64748b; text-decoration: none;
      }
      .footer-muted:hover { color: #0f172a; }
      .quote { margin: 0 0 10px; font-size: 12px; color: #64748b; font-style: italic; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
    `;

    const wrapper = document.createElement('div');
    wrapper.id = 'root';
    cardShadow.appendChild(style);
    cardShadow.appendChild(wrapper);
    document.documentElement.appendChild(cardHost);
    return cardShadow;
  }

  function renderCardHeader() {
    const top = document.createElement('div');
    top.className = 'top';
    const brand = document.createElement('span');
    brand.className = 'brand';
    const dot = document.createElement('span');
    dot.className = 'brand-dot';
    dot.textContent = '✓';
    const text = document.createElement('span');
    text.textContent = 'Quick Fact-Check';
    brand.appendChild(dot);
    brand.appendChild(text);

    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'close';
    closeBtn.setAttribute('aria-label', 'Close fact-check popup');
    closeBtn.textContent = '×';
    closeBtn.addEventListener('click', removeCard);

    top.appendChild(brand);
    top.appendChild(closeBtn);
    return top;
  }

  function renderCardLoading(claimText) {
    const shadow = ensureCard();
    const root = shadow.getElementById('root');
    root.textContent = '';

    const card = document.createElement('div');
    card.className = 'card';
    card.setAttribute('role', 'status');
    card.setAttribute('aria-live', 'polite');
    card.appendChild(renderCardHeader());

    const body = document.createElement('div');
    body.className = 'body';
    if (claimText) {
      const q = document.createElement('p');
      q.className = 'quote';
      q.textContent = `“${claimText.slice(0, 160)}${claimText.length > 160 ? '…' : ''}”`;
      body.appendChild(q);
    }
    const banner = document.createElement('div');
    banner.className = 'banner loading';
    const spinner = document.createElement('div');
    spinner.className = 'spinner';
    const wrap = document.createElement('div');
    const title = document.createElement('p');
    title.className = 'verdict-title';
    title.textContent = 'Checking this for you…';
    const sub = document.createElement('p');
    sub.className = 'verdict-sub';
    sub.textContent = 'Searching trusted sources online.';
    wrap.appendChild(title);
    wrap.appendChild(sub);
    banner.appendChild(spinner);
    banner.appendChild(wrap);
    body.appendChild(banner);
    card.appendChild(body);
    root.appendChild(card);
  }

  function renderCardError(message) {
    const shadow = ensureCard();
    const root = shadow.getElementById('root');
    root.textContent = '';

    const card = document.createElement('div');
    card.className = 'card';
    card.appendChild(renderCardHeader());

    const body = document.createElement('div');
    body.className = 'body';
    const banner = document.createElement('div');
    banner.className = 'banner unclear';
    const icon = document.createElement('div');
    icon.className = 'icon';
    icon.textContent = '!';
    const wrap = document.createElement('div');
    const title = document.createElement('p');
    title.className = 'verdict-title';
    title.textContent = 'Couldn’t check right now';
    const sub = document.createElement('p');
    sub.className = 'verdict-sub';
    sub.textContent = message || 'Please make sure the fact-checker app is running on your computer.';
    wrap.appendChild(title);
    wrap.appendChild(sub);
    banner.appendChild(icon);
    banner.appendChild(wrap);
    body.appendChild(banner);
    card.appendChild(body);
    root.appendChild(card);
  }

  function appendLinksList(parent, sources) {
    if (!Array.isArray(sources) || !sources.length) return;
    const ul = document.createElement('ul');
    ul.className = 'links';
    sources.slice(0, 3).forEach((s) => {
      if (!s || !s.url) return;
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.href = s.url;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      a.textContent = `${s.title || s.domain || 'Source'} ↗`;
      li.appendChild(a);
      ul.appendChild(li);
    });
    if (ul.childNodes.length) parent.appendChild(ul);
  }

  function renderCardResult(result, claimFallback) {
    currentCardResult = result;
    const shadow = ensureCard();
    const root = shadow.getElementById('root');
    root.textContent = '';

    const card = document.createElement('div');
    card.className = 'card';
    card.setAttribute('role', 'region');
    card.setAttribute('aria-label', 'Fact-check result');
    card.appendChild(renderCardHeader());

    const body = document.createElement('div');
    body.className = 'body';
    const info = classifyVerdict(result?.overall_verdict);

    const banner = document.createElement('div');
    banner.className = `banner ${info.tone}`;
    const icon = document.createElement('div');
    icon.className = 'icon';
    icon.textContent = info.icon;
    const wrap = document.createElement('div');
    const title = document.createElement('p');
    title.className = 'verdict-title';
    title.textContent = info.label;
    const sub = document.createElement('p');
    sub.className = 'verdict-sub';
    sub.textContent = info.sub;
    wrap.appendChild(title);
    wrap.appendChild(sub);
    banner.appendChild(icon);
    banner.appendChild(wrap);
    body.appendChild(banner);

    const claims = Array.isArray(result?.claims) ? result.claims : [];
    const primaryClaim = claims[0];
    if (primaryClaim?.reasoning) {
      const reason = document.createElement('p');
      reason.className = 'reason';
      reason.textContent = stripCitations(primaryClaim.reasoning);
      body.appendChild(reason);
    }

    const topSources = (primaryClaim?.sources || []).slice(0, 2);
    appendLinksList(body, topSources);

    const followupSlot = document.createElement('div');
    body.appendChild(followupSlot);

    if (info.needsMore) {
      const invBtn = document.createElement('button');
      invBtn.type = 'button';
      invBtn.className = 'btn-investigate';
      invBtn.textContent = 'Investigate further';
      invBtn.addEventListener('click', () => {
        const target =
          claims.find((c) => c.verdict === 'Mixed' || c.verdict === 'Unverified')?.claim ||
          primaryClaim?.claim ||
          claimFallback ||
          result?.input_summary ||
          '';
        if (!target) return;
        invBtn.disabled = true;
        invBtn.textContent = 'Looking closer…';
        chrome.runtime.sendMessage(
          { type: 'INVESTIGATE_CLAIM', claim: target, previousSummary: primaryClaim?.reasoning || '' },
          (res) => {
            if (chrome.runtime.lastError || !res || !res.ok) {
              invBtn.disabled = false;
              invBtn.textContent = 'Try again — investigate further';
              return;
            }
            const data = res.result;
            invBtn.remove();
            const box = document.createElement('div');
            const tone = data.simple_verdict === 'Mostly True' ? 'true' : (data.simple_verdict === 'Mostly False' ? 'false' : (data.simple_verdict === 'Partly True' ? 'mixed' : ''));
            box.className = `followup ${tone}`;
            const tag = document.createElement('p');
            tag.className = 'followup-tag';
            tag.textContent = `Closer look · ${data.simple_verdict}`;
            const ft = document.createElement('p');
            ft.className = 'followup-title';
            ft.textContent = data.headline;
            const fp = document.createElement('p');
            fp.className = 'followup-text';
            fp.textContent = stripCitations(data.summary);
            box.appendChild(tag);
            box.appendChild(ft);
            box.appendChild(fp);
            appendLinksList(box, data.sources || []);
            followupSlot.appendChild(box);
          }
        );
      });
      body.appendChild(invBtn);
    }

    card.appendChild(body);

    const footer = document.createElement('div');
    footer.className = 'footer';
    const base = currentWebAppUrl || 'http://localhost:5173';
    const simpleLink = document.createElement('a');
    simpleLink.className = 'footer-link';
    simpleLink.href = `${base}/?view=simple&id=${encodeURIComponent(result.id || '')}`;
    simpleLink.target = '_blank';
    simpleLink.rel = 'noopener noreferrer';
    simpleLink.textContent = 'See full simple page ↗';

    const techLink = document.createElement('a');
    techLink.className = 'footer-muted';
    techLink.href = `${base}/?view=tech&id=${encodeURIComponent(result.id || '')}`;
    techLink.target = '_blank';
    techLink.rel = 'noopener noreferrer';
    techLink.textContent = 'Tech view';

    footer.appendChild(simpleLink);
    footer.appendChild(techLink);
    card.appendChild(footer);
    root.appendChild(card);
  }

  function renderCardScamResult(result) {
    const shadow = ensureCard();
    const root = shadow.getElementById('root');
    root.textContent = '';

    const card = document.createElement('div');
    card.className = 'card';
    card.setAttribute('role', 'region');
    card.setAttribute('aria-label', 'Scam check result');
    card.appendChild(renderCardHeader());

    const body = document.createElement('div');
    body.className = 'body';
    const level = result?.risk_level || 'Suspicious';
    const tone = level === 'High Risk' ? 'false' : (level === 'Suspicious' ? 'mixed' : 'true');
    const iconChar = level === 'High Risk' ? '!' : (level === 'Suspicious' ? '?' : '✓');

    const banner = document.createElement('div');
    banner.className = `banner ${tone}`;
    const icon = document.createElement('div');
    icon.className = 'icon';
    icon.textContent = iconChar;
    const wrap = document.createElement('div');
    const title = document.createElement('p');
    title.className = 'verdict-title';
    title.textContent = `${level} (${result?.risk_score ?? 0}/100)`;
    const sub = document.createElement('p');
    sub.className = 'verdict-sub';
    sub.textContent = result?.scam_type || 'Scam check';
    wrap.appendChild(title);
    wrap.appendChild(sub);
    banner.appendChild(icon);
    banner.appendChild(wrap);
    body.appendChild(banner);

    if (result?.headline) {
      const h = document.createElement('p');
      h.className = 'reason';
      h.style.fontWeight = '700';
      h.textContent = result.headline;
      body.appendChild(h);
    }
    if (result?.summary) {
      const s = document.createElement('p');
      s.className = 'reason';
      s.style.marginTop = '4px';
      s.textContent = stripCitations(result.summary);
      body.appendChild(s);
    }
    if (Array.isArray(result?.red_flags) && result.red_flags.length) {
      const box = document.createElement('div');
      box.className = 'followup';
      const tag = document.createElement('p');
      tag.className = 'followup-tag';
      tag.textContent = `Warning signs (${result.red_flags.length})`;
      box.appendChild(tag);
      result.red_flags.slice(0, 3).forEach((f) => {
        const p = document.createElement('p');
        p.className = 'followup-text';
        p.textContent = `• ${f.label}`;
        box.appendChild(p);
      });
      body.appendChild(box);
    }
    appendLinksList(body, result?.sources || []);
    card.appendChild(body);

    const footer = document.createElement('div');
    footer.className = 'footer';
    const base = currentWebAppUrl || 'http://localhost:5173';
    const fullLink = document.createElement('a');
    fullLink.className = 'footer-link';
    fullLink.href = `${base}/?view=simple`;
    fullLink.target = '_blank';
    fullLink.rel = 'noopener noreferrer';
    fullLink.textContent = 'Compare fake vs real ↗';
    footer.appendChild(fullLink);
    card.appendChild(footer);
    root.appendChild(card);
  }

  function startQuickCheck(text) {
    const clean = String(text || '').trim().slice(0, MAX_SELECTION_CHARS);
    if (!clean) return;
    renderCardLoading(clean);
    const sourceUrl = /^https?:\/\//i.test(location.href) ? location.href : null;
    const maxClaims = clean.length <= 220 && !/[.!]\s+\S/.test(clean) ? 1 : 2;
    chrome.runtime.sendMessage(
      { type: 'SMART_CHECK', content: clean, sourceUrl, maxClaims },
      (res) => {
        if (chrome.runtime.lastError) {
          renderCardError('Could not connect to the extension. Try reloading the page.');
          return;
        }
        if (res && res.ok && res.kind === 'scam' && res.scam_result) {
          renderCardScamResult(res.scam_result);
        } else if (res && res.ok && res.kind === 'fact' && res.fact_result) {
          renderCardResult(res.fact_result, clean);
        } else {
          renderCardError(res?.error || 'Could not reach the checker app.');
        }
      }
    );
  }

  document.addEventListener('mouseup', (e) => {
    if (pillHost && e.composedPath().includes(pillHost)) return;
    if (cardHost && e.composedPath().includes(cardHost)) return;
    if (!showPillEnabled) return;
    requestAnimationFrame(() => {
      const sel = window.getSelection ? window.getSelection() : null;
      const text = sel ? sel.toString().trim() : '';
      if (text.length < MIN_SELECTION_CHARS || text.length > MAX_SELECTION_CHARS) {
        removePill();
        return;
      }
      try {
        const range = sel.getRangeAt(0);
        const rect = range.getBoundingClientRect();
        if (!rect || (rect.width === 0 && rect.height === 0)) {
          removePill();
          return;
        }
        showSelectionPill(rect, text);
      } catch {
        removePill();
      }
    });
  });

  document.addEventListener('mousedown', (e) => {
    if (pillHost && !e.composedPath().includes(pillHost)) {
      removePill();
    }
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      removePill();
      removeCard();
    }
  });

  chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
    if (!message || typeof message !== 'object') return undefined;

    if (message.type === 'GET_SELECTION_TEXT') {
      sendResponse({ ok: true, text: getSelectionText(), url: location.href, title: document.title || '' });
      return true;
    }

    if (message.type === 'GET_PAGE_TEXT') {
      const selection = getSelectionText();
      const text = selection || getPageText();
      sendResponse({ ok: true, text, usedSelection: Boolean(selection), url: location.href, title: document.title || '' });
      return true;
    }

    if (message.type === 'FC_SHOW_LOADING') {
      renderCardLoading(message.text || '');
      sendResponse({ ok: true });
      return true;
    }

    if (message.type === 'FC_SHOW_RESULT') {
      renderCardResult(message.result, message.text || '');
      sendResponse({ ok: true });
      return true;
    }

    if (message.type === 'FC_SHOW_SCAM_RESULT') {
      renderCardScamResult(message.result);
      sendResponse({ ok: true });
      return true;
    }

    if (message.type === 'FC_SHOW_ERROR') {
      renderCardError(message.error || 'Could not check right now.');
      sendResponse({ ok: true });
      return true;
    }

    if (message.type === 'PING') {
      sendResponse({ ok: true });
      return true;
    }

    return undefined;
  });

  loadPrefs();
})();
