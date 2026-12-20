# Agent B Log (Web + Extension)

Append-only log. Never overwrite or erase earlier entries.

---

## v1 — 2026-12-21 03:04:11 +08:00 (baseline)

### What changed (files touched + snapshot location)
- **Active runnable paths created/updated (v1 baseline):**
  - `web/package.json`, `web/package-lock.json`, `web/.env.example`, `web/index.html`, `web/vite.config.js`, `web/tailwind.config.js`, `web/postcss.config.js`
  - `web/src/main.jsx`, `web/src/index.css`, `web/src/lib/api.js`, `web/src/App.jsx`
  - `extension/manifest.json`, `extension/background.js`, `extension/content.js`, `extension/popup.html`, `extension/popup.css`, `extension/popup.js`
  - `extension/icons/icon16.png`, `extension/icons/icon48.png`, `extension/icons/icon128.png`
- **Snapshot saved (before any next big edit):**
  - `web/versions/v1/` (copy of web source/config files; excluded `node_modules/`, `dist/`, `versions/`)
  - `extension/versions/v1/` (full copy of extension files incl. icons; excluded `versions/`)
- **Log created:**
  - `docs/LOG_AGENT_B.md` (this file, append-only)

### Why
- Implement Phase 3 (Web App) and Phase 4 (Chrome Extension) per `docs/PLAN.md` against the locked API contract.
- Follow new mandatory rule (Section 6): never delete anything; version revisions; snapshot v1 baseline before next big edit; keep active runnable code in normal paths; log everything.

### Exact test/build/eval results (commands + real output)

**Environment**
- Command: `node -v; npm -v` (PowerShell `npm.ps1` blocked by execution policy; used `npm.cmd` directly)
- Output:
  - `v24.20.0`
  - `npm : File ...\npm.ps1 cannot be loaded because running scripts is disabled on this system...` (npm.ps1 blocked)
  - `& "C:\Users\Sheryn\AppData\Local\Microsoft\WinGet\Packages\OpenJS.NodeJS.LTS_Microsoft.Winget.Source_8wekyb3d8bbwe\node-v24.20.0-win-x64\npm.cmd" -v` => `11.19.0`

**Install (web/)**
- Command: `& "...\npm.cmd" install --no-fund --no-audit` (workdir `S:\ailabfinal\web`)
- Output (key lines):
  - `added 130 packages in 41s`
  - `npm warn install-scripts 1 package has install scripts not yet covered by allowScripts:` / `esbuild@0.25.12 (postinstall: node install.js)`
  - `npm notice New major version of npm available! 11.19.0 -> 12.2.3` (informational)

**Web build (PASS)**
- Command: `& "...\npm.cmd" run build` (workdir `S:\ailabfinal\web`)
- Output:
  ```
  > factchecker-web@0.1.0 build
  > vite build

  vite v6.4.6 building for production...
  transforming...
  ✓ 28 modules transformed.
  rendering chunks...
  computing gzip size...
  dist/index.html                 0.55 kB │ gzip:  0.35 kB
  dist/assets/index-DzWJ7BJF.css  19.48 kB │ gzip:  4.23 kB
  dist/assets/index-Cfv6bqzv.js   168.04 kB │ gzip: 52.59 kB
  ✓ built in 4.90s
  ```

**Manifest JSON validation (PASS)**
- Command: `python -c "import json; json.load(open(r'S:\ailabfinal\extension\manifest.json')); print('manifest.json: valid JSON')"`
- Output:
  - `manifest.json: valid JSON`

**Extension JS syntax checks (PASS)**
- Command: `node --check S:\ailabfinal\extension\background.js; echo "---"; node --check S:\ailabfinal\extension\content.js; echo "---"; node --check S:\ailabfinal\extension\popup.js`
- Output:
  - `---`
  - `---`
  - (exit code 0, no syntax errors)

**Post-snapshot confirmation recheck (PASS)**
- Command: `& "...\npm.cmd" run build` (workdir `S:\ailabfinal\web`)
- Output:
  - `✓ 28 modules transformed.`
  - `dist/assets/index-Cfv6bqzv.js   168.04 kB │ gzip: 52.59 kB`
  - `✓ built in 2.13s`
- Command: `node --check S:\ailabfinal\extension\background.js; node --check S:\ailabfinal\extension\content.js; node --check S:\ailabfinal\extension\popup.js; Write-Output "ALL_NODE_CHECK_OK"`
- Output:
  - `ALL_NODE_CHECK_OK`

**Snapshot contents (verified)**
- `web/versions/v1/`: `.env.example, index.html, package-lock.json, package.json, postcss.config.js, tailwind.config.js, vite.config.js, src/App.jsx, src/index.css, src/main.jsx, src/lib/api.js`
- `extension/versions/v1/`: `background.js, content.js, manifest.json, popup.css, popup.html, popup.js, icons/icon128.png, icons/icon16.png, icons/icon48.png`

### Comparison vs previous version
- **Previous version:** none (v1 is the baseline).
- **Result:** baseline established.
- **Tradeoffs/notes:** No live end-to-end run against a running backend in this session (backend not started here); UI/extension were built/validated against the locked contract. npm PowerShell shim blocked by execution policy; used `npm.cmd` directly. One minor CSS typo (`gap-10px; gap:10px`) was corrected in `extension/popup.css` before snapshot (snapshot includes the fix).
- **Recommendation/pick:** **Pick v1 as current baseline.** Safe to iterate next as v2+; take a new snapshot before any big edit.

---

## v2 — 2026-12-21 03:07:48 +08:00

### What changed (files touched + snapshot location)
- **Files touched (active runnable paths):**
  - `web/src/App.jsx`
    - Scoped citation/source anchor IDs per claim: `claim-${index}-source-${id}` (no more cross-claim `#source-S1` collision).
    - Clicking an `S#` citation now smooth-scrolls to that claim's source card, updates the URL hash, and highlights the target card (amber ring/background); highlight state is per claim.
    - Deduplicated backend warning strings before rendering.
    - Added inline mock-mode note when `GET /api/health` reports `providers.llm.provider === "mock"`: "No-key mock mode. Verdicts stay conservative Unverified until GEMINI_API_KEY or GROQ_API_KEY is set in .env."
  - `extension/manifest.json`
    - Removed the always-on `"content_scripts"` block (`<all_urls>`); `activeTab` + `scripting` on-demand injection in `background.js` remains.
  - `extension/background.js`
    - Added on-demand `GET_SELECTION_TEXT` handler so popup gets selection via background (which injects `content.js` only when needed).
    - Added `webAppUrl` storage support (`DEFAULT_WEB_APP = 'http://localhost:5173'`, key `webAppUrl`): `SET_WEB_APP_URL`, `GET_WEB_APP_URL`, and included in `GET_STATE` / `GET_API_BASE`.
  - `extension/popup.html`
    - Added collapsible `<details>` Settings block with `apiBaseUrl` + `webAppUrl` inputs, Save button, saved status, and hint. No inline scripts.
  - `extension/popup.css`
    - Added settings styles (collapsible summary arrow, inputs, actions, hint); no external assets.
  - `extension/popup.js`
    - Uses background `GET_SELECTION_TEXT` instead of direct tab messaging (required after removing always-on content script).
    - Uses configurable `webAppUrl` for "Open full report" instead of hardcoded constant.
    - Loads/saves settings via background storage; updates API label and health after save.

- **Snapshots saved before v2 edits (non-destructive):**
  - `web/versions/v2/` — full copy of current v1 web source/config (`src/`, `.env.example`, `index.html`, `package.json`, `package-lock.json`, `postcss.config.js`, `tailwind.config.js`, `vite.config.js`); excluded `node_modules/`, `dist/`, `versions/`.
  - `extension/versions/v2/` — full copy of current v1 extension (`background.js`, `content.js`, `manifest.json`, `popup.html`, `popup.css`, `popup.js`, `icons/`); excluded `versions/`.

### Why
- Lead review of v1 approved v2 polish with 4 fixes: per-claim citation anchors + highlight, dedup warnings + mock-mode note, privacy cleanup of extension content scripts, and extension settings for API/web URLs.
- Follow Section 6: snapshot v2 before edits, keep active runnable paths, never delete anything, append-only log.

### Exact test/build/eval results (commands + real output)

**Web build (PASS)**
- Command: `& "...\npm.cmd" run build` (workdir `S:\ailabfinal\web`)
- Output:
  ```
  > factchecker-web@0.1.0 build
  > vite build

  vite v6.4.6 building for production...
  transforming...
  ✓ 28 modules transformed.
  rendering chunks...
  computing gzip size...
  dist/index.html                 0.55 kB │ gzip:  0.35 kB
  dist/assets/index-DpdmS3OH.css  20.79 kB │ gzip:  4.35 kB
  dist/assets/index-DUxUJTRP.js   169.51 kB │ gzip: 53.04 kB
  ✓ built in 3.29s
  ```

**Manifest JSON validation (PASS)**
- Command: `python -c "import json; json.load(open(r'S:\ailabfinal\extension\manifest.json')); print('manifest.json: valid JSON')"`
- Output:
  - `manifest.json: valid JSON`

**Extension JS syntax checks (PASS)**
- Command: `node --check S:\ailabfinal\extension\background.js; node --check S:\ailabfinal\extension\content.js; node --check S:\ailabfinal\extension\popup.js; Write-Output "ALL_NODE_CHECK_OK"`
- Output:
  - `ALL_NODE_CHECK_OK`

**Snapshot contents (verified)**
- `web/versions/v2/`: `.env.example, index.html, package-lock.json, package.json, postcss.config.js, tailwind.config.js, vite.config.js, src/App.jsx, src/index.css, src/main.jsx, src/lib/api.js`
- `extension/versions/v2/`: `background.js, content.js, manifest.json, popup.css, popup.html, popup.js, icons/icon128.png, icons/icon16.png, icons/icon48.png`

### Comparison vs previous version (v1 vs v2)
- **Better:**
  - Citation links no longer collide across claims; clicking `S1` in Claim 2 jumps to Claim 2's `S1` and visually highlights it (clearer evidence navigation).
  - Warning banner is cleaner (duplicates removed) and mock-mode note explains why verdicts are conservative, reducing confusion during no-key demos.
  - Extension no longer runs a content script on every URL; injection happens only for the active tab when the user asks. Cleaner privacy posture and avoids double injection.
  - Settings make the extension usable if backend/web ports differ, without code edits.
- **Tradeoffs:**
  - Source-card highlight is visual only (no persistent persistence across reloads); acceptable for demo use.
  - On-demand injection relies on `activeTab` + `scripting`; if the popup is used without an active page tab, selection/page scan reports a clear error (handled).
  - Slight increase in bundle size (JS `168.04 -> 169.51 kB`, CSS `19.48 -> 20.79 kB`) due to new UI state/styles.
- **Recommendation/pick:** **Pick v2 as the new active version.** v1 remains preserved in `web/versions/v1/` and `extension/versions/v1/` for comparison; v2 pre-edit snapshots preserved in `web/versions/v2/` and `extension/versions/v2/`.

---

## v3 (v5 milestone) — 2026-12-21 04:09:50 +08:00 (Beginner-friendly Simple View + Floating On-Page Popup)

- **Files touched:**
  - `web/src/SimpleView.jsx` (new), `web/src/main.jsx`, `web/src/App.jsx`, `web/src/lib/api.js`
  - `extension/manifest.json`, `extension/content.js`, `extension/background.js`, `extension/popup.html`, `extension/popup.js`
  - Pre-edit snapshots: `web/versions/v3_pre/`, `extension/versions/v3_pre/`. Completed snapshots: `web/versions/v3/`, `extension/versions/v3/`. All earlier snapshots (`v1`, `v2`) preserved.
- **Why:** User asked for a beginner-friendly experience: two web views (keep existing Tech view + add Simple view), instant floating popup on webpages when selecting text showing True/False/Mixed + **"Investigate further"**, and fixing the non-http `sourceUrl` 422 bug in `popup.js`.
- **Exact checks:**
  - `web/`: `npm.cmd run build` → PASS (`29 modules transformed`, built in `1.31s`).
  - `extension/`: `manifest.json` valid MV3 (`activeTab`, `contextMenus`, `storage`, `scripting`, `content_scripts` scoped to `http://*/*` + `https://*/*`); `node --check` PASS on `background.js`, `content.js`, `popup.js`.
- **Comparison vs previous version:** Keeps full Tech view intact while adding an approachable Simple view (`?view=simple`), instant Shadow DOM floating selection pill (`✓ Check fact` — zero network traffic until clicked) + non-blocking floating verdict card with one-click **Investigate further**, safe `http/https` `sourceUrl` guard, and live `chrome.storage.onChanged` updates in the popup. Pick: **v3 (v5 milestone)** as active frontend/extension.

## v4 (v11 milestone) — 2026-12-21 05:28:08 +08:00 (Scam / Fake Account UI in Web + Extension)

- **Previous versions before this edit:** `web/versions/v3/`, `extension/versions/v4/`. Pre-edit snapshots saved at `web/versions/v4_pre/`, `extension/versions/v5_pre/`. Completed snapshots saved at `web/versions/v4/`, `extension/versions/v5/`.
- **Files touched:**
  - Web: new `web/src/ScamCheckPanel.jsx`, `web/src/SimpleView.jsx` (added **Check a Fact | Scam / Fake Account** switcher + `?tool=scam` deep link), `web/src/lib/api.js` (added `postScamCheck`).
  - Extension: `extension/background.js` (added `"Check for scam / fake account"` context menu + `SCAM_CHECK` handler), `extension/content.js` (added `FC_SHOW_SCAM_RESULT` floating Shadow DOM card).
- **Exact checks:**
  - `web/`: `npm.cmd run build` → PASS (`30 modules transformed`, `1.27s`).
  - `extension/`: `manifest.json` valid JSON; `node --check` PASS on `background.js`, `content.js`, `popup.js`.

## v5 (v12 milestone) — 2026-12-21 05:31:34 +08:00 (Unified Single-Box Simple View + Extension)

- **Previous versions:** `web/versions/v4/`, `extension/versions/v5/`. Pre-edit snapshots at `web/versions/v5_pre/`, `extension/versions/v6_pre/`. Completed snapshots at `web/versions/v5/`, `extension/versions/v6/`.
- **Files touched:**
  - Web: `web/src/lib/api.js` (`postSmartCheck`), `web/src/SimpleView.jsx` (one unified box for claims, links, accounts, and scam messages + collapsible optional real-account compare box).
  - Extension: `extension/background.js` (one unified `"Check this (fact or scam)"` right-click menu + `SMART_CHECK` handler), `extension/content.js` (floating `✓ Check` pill calls `SMART_CHECK` and automatically shows either the Fact or Scam floating card).
- **Exact checks:** `web/`: `npm.cmd run build` → PASS (`29 modules transformed`, `1.04s`); `extension/`: `manifest.json` valid JSON, `node --check` PASS on all 3 JS files.

## v6 (v13 milestone) — 2026-12-21 05:44:28 +08:00 (Two-Judge Check UI)

- **Previous version:** `web/versions/v5/`. Pre-edit snapshot at `web/versions/v6_pre/`; completed snapshot at `web/versions/v6/`.
- **Files touched:** `web/src/SimpleView.jsx` (added clean **Two-Judge Check** pill showing Judge 1 offline AI probability vs Judge 2 live web verdict and **Both judges agree ✓ / Judges disagree — look closer**).
- **Exact checks:** `web/`: `npm.cmd run build` → PASS (`29 modules transformed`, `947 ms`).

## v9 — rollback of hosted client changes

- **Files and snapshots:** Restored previously published web and extension files via Git rollback commit `3d9a946`. Before rollback, copied current web/src and web/.env.example to web/versions/v9_pre/, and current extension client files to extension/versions/v8_pre/. Commit `58283cb` remains in Git history.
- **Why:** The user requested undoing the latest source publication. No API key was added to any file.
- **Exact operation:** `git revert --no-edit 58283cb` and `git push origin main` succeeded; push reported `58283cb..3d9a946 main -> main`. Tests were not rerun because source was restored to the prior release.
- **Comparison vs v8:** Active clients are back to the previous release; newer client files remain in the local version snapshot and Git history. Repository visibility remains private.
