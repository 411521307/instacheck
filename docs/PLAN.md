# AI Lab Fact-Checker — Master Plan & Spec

**Project goal:** Build a live, web-searched fact-checking system (not just an LLM guessing from memory) with a **Web App** and a **Chrome Extension (MV3)** sharing one **FastAPI backend**.

**Roles:**
- **Lead / Reviewer:** Defines architecture, locks API contract, reviews each phase, verifies citations & edge cases.
- **Builder (GPT):** Sets up repo, installs needed packages/tools/skills, implements backend + web app + Chrome extension + evaluation script, runs tests, and reports progress at each milestone.

---

## 1. Non-Negotiable Rules

1. **Free / no-cost stack first.** Prefer zero-key tools (`ddgs`, Wikipedia API, `trafilatura`, SQLite) and free-tier APIs (Google Fact Check Tools API, Gemini free tier or Groq free tier). Never require paid APIs to run the core demo.
2. **Real search & grounded citations only.**
   - Assign short IDs (`S1`, `S2`, ...) to retrieved evidence passages in Python.
   - Force the LLM to cite only those IDs.
   - Map IDs back to real URLs in Python and drop/reject any unknown ID.
   - Never fabricate URLs, ratings, or quotes.
3. **Unverified ≠ False.** When evidence is weak, missing, or conflicting, return `Unverified` or `Mixed` instead of guessing `Refuted`.
4. **Separate opinions/satire from false facts.** Non-checkable statements should be noted as skipped/opinion, not labeled fake news.
5. **No secrets committed.** Use `.env` (gitignored) + `.env.example` with placeholders only.
6. **Follow the API contract below** so the Web App, Chrome Extension, and Backend stay in sync.
7. **Graceful degradation.** If one search source or scraper fails/rate-limits (`403`, timeout, missing API key), fall back cleanly to the remaining sources and search snippets.
8. **Only install reputable, open-source packages/plugins/skills** needed for this project. Document every installed dependency in `requirements.txt` / `package.json` / `README.md`.

---

## 2. Target Folder Structure

```text
s:\ailabfinal\
├── docs\
│   └── PLAN.md                 # This file (single source of truth)
├── backend\
│   ├── app\
│   │   ├── main.py             # FastAPI app, routes, CORS
│   │   ├── config.py           # Env settings (Pydantic Settings)
│   │   ├── schemas.py          # Request/response models matching Section 4
│   │   ├── cache.py            # SQLite cache & history store
│   │   └── pipeline\
│   │       ├── __init__.py
│   │       ├── ingest.py       # URL fetch + main text extraction (trafilatura)
│   │       ├── claims.py       # Extract atomic checkable claims + search queries
│   │       ├── search.py       # Parallel: Google Fact Check API + ddgs + Wikipedia
│   │       ├── ranker.py       # Snippet fetch, dedupe, source-tier weighting
│   │       ├── verify.py       # Grounded stance per source + cited verdict synthesis
│   │       └── llm_client.py   # Swappable LLM adapter (Gemini / Groq / Ollama / Mock)
│   ├── tests\
│   │   └── test_pipeline.py    # Unit tests (mocked network + schema/citation guards)
│   └── requirements.txt
├── web\                        # Web app (React + Vite + Tailwind)
│   ├── src\
│   └── package.json
├── extension\                  # Chrome Extension (Manifest V3)
│   ├── manifest.json
│   ├── background.js           # Service worker calling backend API
│   ├── content.js              # Selected text & article text extractor
│   ├── popup.html
│   ├── popup.css
│   └── popup.js
├── eval\
│   ├── test_cases.json         # 12–15 curated true/false/mixed/unverified/opinion cases
│   └── run_eval.py             # Evaluates accuracy, latency, and valid citation rate
├── .env.example
├── .gitignore
└── README.md                   # One-page setup & demo run guide
```

---

## 3. Pipeline Behavior

1. **Ingest (`ingest.py`)**
   - `input_type == "url"`: validate URL (`http`/`https` only, block localhost/private IPs to prevent SSRF), fetch with timeout, extract article body using `trafilatura`.
   - `input_type == "text" | "selection"`: normalize whitespace and cap length cleanly.
2. **Claim Extraction (`claims.py`)**
   - Use LLM to extract up to `options.max_claims` (default `5`) atomic, verifiable factual claims.
   - Generate 2–3 neutral search queries per claim.
   - Identify skipped opinion/non-factual statements if any.
3. **Parallel Retrieval (`search.py`)**
   - Run concurrently (`asyncio.gather` with per-source timeouts):
     - **Google Fact Check Tools API** (skip gracefully if `GOOGLE_FACT_CHECK_API_KEY` is unset).
     - **DuckDuckGo Web Search (`ddgs`)** (zero key; handle rate limits gracefully).
     - **Wikipedia Search/Summary API** (zero key).
4. **Evidence Fetch & Ranking (`ranker.py`)**
   - Deduplicate by canonical URL.
   - Attempt lightweight snippet fetch for top 3–5 results per claim (fallback to search snippet on timeout/`403`).
   - Assign `source_tier`: `high` (official `.gov`/`.edu`/major wire/reference/fact-checkers), `medium` (established news/encyclopedia), `low` (satire/blogs/forums/social), `unknown`.
   - Label each passage with a deterministic ID (`S1`, `S2`, ...).
5. **Verification (`verify.py`)**
   - Score each source's `stance`: `supports` | `refutes` | `neutral`.
   - Synthesize per-claim `verdict` (`Supported`, `Likely True`, `Mixed`, `Unverified`, `Likely False`, `Refuted`), `confidence` (`0–100`), and concise `reasoning` referencing only valid `S#` IDs.
   - Compute overall verdict & confidence across claims (do not average blindly when claims strongly contradict).
   - If zero usable evidence was retrieved, return `Unverified` with low confidence.
   - Include a clean optional hook for local NLI cross-checking (not required for MVP unless easy).
6. **Cache & History (`cache.py`)**
   - SQLite database caching normalized `(input_type, content, max_claims)` hashes unless `force_refresh: true`.
   - Save summaries for `GET /api/history`.

---

## 4. Locked API Contract

Base URL (local dev): `http://localhost:8000`

### `GET /api/health`
```json
{
  "status": "ok",
  "providers": {
    "llm": { "enabled": true, "provider": "gemini" },
    "factcheck_api": { "enabled": false, "reason": "missing_key" },
    "web_search": { "enabled": true, "provider": "ddgs" },
    "wikipedia": { "enabled": true }
  }
}
```

### `POST /api/check`
**Request:**
```json
{
  "input_type": "text",
  "content": "string",
  "source_url": null,
  "options": { "max_claims": 5, "force_refresh": false }
}
```
(`input_type` ∈ `"text" | "url" | "selection"`)

**Response:**
```json
{
  "id": "uuid",
  "cached": false,
  "created_at": "2026-12-21T00:00:00Z",
  "input_summary": "string",
  "overall_verdict": "Supported | Likely True | Mixed | Unverified | Likely False | Refuted",
  "overall_confidence": 0,
  "skipped_opinions": ["string"],
  "processing_ms": 0,
  "claims": [
    {
      "claim": "atomic factual statement",
      "verdict": "Refuted",
      "confidence": 88,
      "reasoning": "short evidence-grounded explanation",
      "fact_checks": [
        { "publisher": "string", "title": "string", "rating": "string", "url": "https://..." }
      ],
      "sources": [
        {
          "id": "S1",
          "title": "string",
          "url": "https://...",
          "domain": "string",
          "source_tier": "high | medium | low | unknown",
          "stance": "supports | refutes | neutral",
          "snippet": "quoted passage",
          "published_date": null
        }
      ]
    }
  ],
  "warnings": []
}
```

### `GET /api/history?limit=20`
Returns recent check summaries (`id`, `created_at`, `input_type`, `input_summary`, `overall_verdict`, `overall_confidence`, `claim_count`).

### `GET /api/checks/{id}`
Returns the full stored result for a previous check (so the Chrome extension can link directly to "Open full report" in the Web App).

---

## 5. Phased Execution Plan & Acceptance Criteria

### Phase 1 — Scaffold & Config
- Create repo structure, `.gitignore`, `.env.example`, `backend/requirements.txt`.
- **Done when:** Health endpoint runs, `.env.example` documents all optional keys, and deps install cleanly.

### Phase 2 — Backend Pipeline
- Implement `ingest`, `claims`, `search`, `ranker`, `verify`, `llm_client`, `cache`, and FastAPI routes + CORS (`http://localhost:*` and `chrome-extension://*`).
- Add unit tests verifying schema shape, URL validation (SSRF check), graceful fallback when keys are missing, and rejection of fake citation IDs.
- **Done when:** `pytest` passes and a real `POST /api/check` call returns live web-searched, cited JSON.

### Phase 3 — Web App (`web/`)
- Clean, readable UI: paste text/claim/URL, toggle max claims, show overall verdict badge + confidence bar, per-claim breakdown, stance tags (`Supports` / `Refutes` / `Neutral`), source-tier badges, clickable citations, skipped-opinions notice, and check history panel.
- Handle loading, error, and empty/`Unverified` states gracefully. Support `/report/:id` (or `?id=`) so the extension can open full reports.
- **Done when:** `npm run build` succeeds with zero errors and live backend checks render end to end.

### Phase 4 — Chrome Extension (`extension/`, MV3)
- Popup UI showing quick verdict + top sources + "Open full report" button.
- Right-click context menu: **"Fact-check selection"**.
- Button to scan the current tab's text/URL.
- All network calls go through `background.js` (service worker) to `http://localhost:8000`.
- **Done when:** Loads cleanly as an unpacked extension in Chrome with zero manifest/console errors.

### Phase 5 — Evaluation & Demo Pack (`eval/` + `README.md`)
- Curate 12–15 diverse test cases (true, false, mixed, opinion, brand-new/unverified).
- Run `eval/run_eval.py` and print verdict accuracy, average latency, and valid-citation rate.
- Write a crisp `README.md` with setup, free API key instructions, how to run backend/web/extension, and demo tips.
- **Done when:** All smoke checks pass and the repo is ready for an AI Lab live demo.

---

## 6. Logging & Non-Destructive Versioning Rules (Applies to ALL Agents)

1. **Never delete anything.** Do not delete old code, old prompts, old UI layouts, or old evaluation outputs. Keep everything so versions can be compared side by side.
2. **Version every revision as `v1`, `v2`, `v3`, ...**
   - Before making a meaningful change or replacement, snapshot the existing version into a version folder (without breaking active imports/builds/Chrome loading):
     - Agent A: `backend/versions/v1/`, `backend/versions/v2/`, ... and `eval/results_v1.json`, `eval/results_v2.json`, ...
     - Agent B: `web/versions/v1/`, `web/versions/v2/`, ... and `extension/versions/v1/`, `extension/versions/v2/`, ...
   - Keep the latest active version in the normal runnable paths (`backend/app/`, `web/src/`, `extension/`) so tests, Vite builds, and Chrome "Load Unpacked" keep working.
   - Alternative experiments you aren't sure about yet can live directly as sibling version folders (`v2/`, `v3/`) until the Lead picks the winner.
3. **Log every action and decision (separate file per agent so nothing collides):**
   - Agent A appends to `docs/LOG_AGENT_A.md`
   - Agent B appends to `docs/LOG_AGENT_B.md`
   - Never overwrite or erase earlier log entries — only **append**.
4. **Each log entry must include:**
   - Version (`v1`, `v2`, `v3`, ...) and timestamp
   - What changed (files touched + snapshot path)
   - Why you changed it
   - Exact test/build/eval results (numbers, errors, screenshots/notes)
   - Comparison vs previous version (`better / worse / tradeoff` + recommendation)

