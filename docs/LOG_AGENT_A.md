
## v1 — 2026-12-21 03:04:11 +08:00

- **Files touched:** Created baseline snapshot ackend/versions/v1/ containing pp/, 	ests/, equirements.txt, val/run_eval.py, val/test_cases.json, .env.example, and README.md (root files under oot/). No active files changed in this logging/versioning step.
- **Why:** Preserve the current runnable implementation before the next meaningful revision, as required by PLAN.md Section 6. No earlier Agent A version or eval results file was present, so this is the initial baseline; no val/results_v1.json was copied or created because no full eval run/results existed.
- **Verification recorded for this baseline:** python -m pytest -q in ackend/ → 19 passed, 1 warning in 2.98s (urllib3 optional SOCKS support warning). python -m py_compile eval/run_eval.py from repository root → exit 0. Live TestClient POST for “The Moon is made of cheese.” → HTTP 200, overall Unverified; retrieved: https://en.wikipedia.org/wiki/The_Moon_Is_Made_of_Cheese_(But_I_Can't_Taste_It), https://en.wikipedia.org/wiki/The_Moon_is_made_of_green_cheese, https://grokipedia.com/page/The_Moon_is_made_of_green_cheese, https://idioms.thefreedictionary.com/the+moon+is+made+of+cheese, https://www.mentalfloss.com/culture/why-do-people-say-moon-made-cheese; warning: Wikipedia search unavailable: HTTPStatusError. Eval case JSON validation → 15 cases, required fields present; CLI --help passed. Full eval suite was not run.
- **Comparison vs previous version:** Initial version; no versioned predecessor to compare. Pick: retain as v1 baseline. Relative to the earlier unversioned state, this snapshot adds traceability without changing behavior.

## v2 — 2026-12-21 03:10:42 +08:00

- **Files touched:** ackend/app/config.py, ackend/app/main.py, ackend/app/pipeline/search.py, ackend/app/pipeline/ranker.py, ackend/app/pipeline/verify.py, ackend/tests/test_pipeline.py, new ackend/pytest.ini, .env.example, val/results_v1.json, val/results_v2.json; preserved snapshot at ackend/versions/v2/ (active app/tests/config, eval inputs/results, and root setup files). Existing ackend/versions/v1/ and earlier log entry were left intact.
- **Why:** Diagnose Wikipedia 403 responses and identify the app to Wikimedia; deduplicate repeated warnings; prioritize sources within providers; make LLM models configurable; guard malformed fact-check records; prevent version snapshots from being collected as duplicate active tests.
- **Exact tests:** python -m pytest -q from ackend/ → 22 passed, 1 warning in 1.52s (urllib3 optional SOCKS support warning).
- **Exact eval:** python eval/run_eval.py --base-url http://127.0.0.1:8000 --force-refresh --output eval/results_v1.json against v1 Uvicorn → 15/15 successful; accuracy 40.0% (6/15), citation rate 100.0%, opinion/satire skip 66.7% (2/3), Unverified-vs-False discipline 100.0% (3/3), average 1483 ms, p95 5586 ms. Same command with output val/results_v2.json against v2 Uvicorn → 15/15 successful; accuracy 40.0% (6/15), citation rate 100.0%, opinion/satire skip 66.7% (2/3), Unverified-vs-False discipline 100.0% (3/3), average 1953 ms, p95 5041 ms. Both runs used mock LLM and all verdicts were Unverified.
- **Wikipedia diagnosis:** direct request with old generic User-Agent returned HTTP 403; descriptive project User-Agent including the MediaWiki API etiquette URL returned HTTP 200. The v2 eval had no Wikipedia warning; intermittent DDGS failures were reported as warnings instead. v1 warning had only HTTPStatusError without status detail.
- **Comparison vs v1:** verdict accuracy, citations, opinion skipping, and uncertainty discipline were unchanged. Average latency was 470 ms slower; p95 improved by 545 ms. Tradeoff: v2 has clearer/reliable source handling and valid model config with a small observed mean-latency regression. Pick: v2; the measured verdict metrics are a mock-provider baseline, not evidence of improved factual accuracy.

## v3 attempt — 2026-12-21 03:20:49 +08:00 (not a completed eval release)

- **Files touched:** Created ignored local .env from .env.example and configured Gemini; the credential value is intentionally omitted from this log. No backend source/tests changed. Code snapshot remains ackend/versions/v2/; no ackend/versions/v3/ code snapshot was made because there was no code revision. val/results_v3.json was not created because provider calls did not succeed.
- **Why:** User supplied a Gemini credential and requested a real-LLM evaluation plus running backend/web services.
- **Exact checks:** Backend /api/health → status ok, LLM provider gemini, Fact Check API disabled/missing key, DDGS and Wikipedia enabled. Smoke POST for “The Moon is made of cheese.” at 8s timeout → HTTP 200, Unverified, five retrieved sources, warnings: LLM claim extraction failed; deterministic fallback used (ReadTimeout). and Verification response rejected; claim left Unverified (ReadTimeout). Retry at 30s → still Unverified; warnings: LLM claim extraction failed; deterministic fallback used (HTTPStatusError). and Verification response rejected; claim left Unverified (ReadTimeout). Minimal _json_completion diagnostic → provider_call: ReadTimeout. Web at http://127.0.0.1:5173/ → HTTP 200. Full v3 eval not run because Gemini was not returning responses.
- **Comparison vs v2:** No factual-verdict comparison is valid: v2 is the mock baseline; attempted v3 requests fell back to Unverified. Pick: keep v2 eval results as the latest comparable metrics and hold v3 until a working Gemini/Groq credential and reachable provider call are confirmed.

## v3 — 2026-12-21 03:33:30 +08:00

- **Files touched:** ackend/app/config.py, ackend/app/pipeline/llm_client.py, ackend/tests/test_pipeline.py, .env.example, local ignored .env (credential omitted); generated val/results_v3.json; snapshot ackend/versions/v3/ created after edits and verification. Existing v1/v2 snapshots, logs, and eval result files were preserved.
- **Why:** Add configurable Gemini thinking level, default LOW, and switch the default Gemini model to gemini-3.1-flash-lite for responsive real-provider checks. Kept gemini-3.8-flash selectable using environment configuration.
- **Exact test:** python -m pytest -q from ackend/ → 23 passed, 1 warning in 1.86s (urllib3 optional SOCKS support warning).
- **Exact eval:** python eval/run_eval.py --base-url http://127.0.0.1:8000 --force-refresh --output eval/results_v3.json through local Uvicorn with Gemini and live search → 15/15 successful; accuracy 86.7% (13/15), valid citation rate 100.0%, opinion/satire skip accuracy 100.0% (3/3), Unverified-vs-False discipline 100.0% (3/3), average latency 10279 ms, p95 latency 15167 ms. The configured provider reported gemini.
- **Service check:** http://127.0.0.1:8000/api/health → HTTP 200, provider gemini; http://127.0.0.1:5173/ → HTTP 200. Both services are left running.
- **Comparison vs v2:** v2 accuracy 40.0% (6/15), valid citations 100.0%, opinion/satire skip 66.7% (2/3), uncertainty discipline 100.0%, average 1953 ms, p95 5041 ms. v3 accuracy 86.7% (13/15), valid citations 100.0%, opinion/satire skip 100.0%, uncertainty discipline 100.0%, average 10279 ms, p95 15167 ms. v3 improves verdict accuracy by 46.7 percentage points and opinion/satire skipping by 33.3 points, with substantially higher latency. Pick: v3 for the AI Lab demo where real LLM verdicts matter; v2 remains the faster no-key baseline.
- **v4:** Optional Flash comparison not run; v3 averaged over 10 seconds per case, so the optional comparison did not meet the “if fast” condition.

## v4 — 2026-12-21 03:43:07 +08:00 (Lead hotfix for live UI errors)

- **Files touched:** `backend/app/pipeline/ingest.py`, `backend/app/pipeline/search.py`; snapshot saved at `backend/versions/v4/` (`app/`, `tests/`, `pytest.ini`, `requirements.txt`). All `v1`–`v3` snapshots and earlier log entries were preserved untouched.
- **Why:**
  1. Checking the Web App's built-in Wikipedia Article URL (`https://en.wikipedia.org/wiki/Great_Wall_of_China`) returned HTTP `403 Forbidden` because `ingest.py` still used the generic `User-Agent: AILabFactChecker/1.0`.
  2. Intermittent `DDGSException` warnings lacked retry/detail and didn't ignore `"No results found"` empty responses.
- **Changes:**
  - `ingest.py`: switched to descriptive MediaWiki-compliant User-Agent (verified `HTTP 403 -> HTTP 200`, `635,626` bytes).
  - `search.py`: ignore `"no results found"` DDGS errors, retry once after `0.4s` on transient errors, and include short exception details when DDGS remains unavailable.
- **Exact checks:**
  - `python -m pytest -q` (from `backend/`) → `23 passed, 1 warning in 3.02s` (urllib3 optional SOCKS warning).
  - Restarted Uvicorn (`127.0.0.1:8000`) with updated code (previous PID `52572` had no `--reload`).
  - Live `POST /api/check` on `https://en.wikipedia.org/wiki/Great_Wall_of_China` (`max_claims: 3`, `force_refresh: true`) → `HTTP 200`, `overall_verdict: Mixed`, `3` claims (`5` sources each), **zero** Wikipedia warnings and **zero** DDGS warnings (`Unverified` on Ming wall length, `Supported 95%` on 7th century BC origin, `Supported` on sticky rice mortar).
- **Comparison vs v3:** Fixes URL ingestion for Wikimedia sites and eliminates transient/empty DDGS warning noise. Verdict logic unchanged (`v3` eval remains the full 15-case benchmark at `86.7%`). Pick: **v4** as the active backend.

## v5 baseline snapshot — 2026-12-21 03:53:51 +08:00

- **Files touched:** Created ackend/versions/v5/ from the active backend, tests, pytest config, requirements, eval inputs and esults_v1.json through esults_v4.json, plus .env.example and README under oot/. Local .env was excluded to keep credentials out of snapshots. Earlier version snapshots and result files were preserved.
- **Why:** Preserve the current active code before the next latency revision. It includes concurrent claim-query search and the Lead's recent Wikimedia/empty-result DDGS fixes.
- **Exact recorded checks:** Active v4 eval output val/results_v4.json → 15/15 successful, 86.7% accuracy (13/15), 100.0% valid citations, 100.0% opinion/satire skip (3/3), 100.0% Unverified-vs-False discipline (3/3), 10521 ms average and 20064 ms p95. One stage profile measured 1465 ms extraction, 49196 ms parallel search, and 1264 ms verification; DDGS connection failure was recorded. No new tests were run solely to create this snapshot.
- **Comparison vs v4:** No new eval result exists for this preserved active state, so the v4 metrics are a reference point only, not a measured v5 comparison. Pick: keep this snapshot as the exact baseline and test a separate search timeout in the next revision.

## v5 — 2026-12-21 04:09:50 +08:00 (Simple UX + Investigate Further + diversity/speed fixes)

- **Files touched:** `backend/app/schemas.py`, `backend/app/pipeline/ranker.py`, `backend/app/pipeline/llm_client.py`, `backend/app/pipeline/verify.py`, `backend/app/main.py`; pre-edit snapshot at `backend/versions/v5_pre/`, completed snapshot at `backend/versions/v5/`. All `v1`–`v4` snapshots and earlier log entries preserved.
- **Why:**
  1. Non-technical users needed a quick, plain-English **Investigate further** follow-up on `Mixed` / `Unverified` claims.
  2. Fixing duplicate `en.wikipedia.org` sources (`max_per_domain=2` on `/api/check`, `max_per_domain=1` on `/api/investigate`).
  3. Fixing `Mixed · 0% confidence` (now averages decided claims when present), stripping markdown table pipes from `input_summary`, and running claims concurrently (`asyncio.Semaphore(2)`).
- **Exact checks:** `python -m pytest -q` (from `backend/`) → `25 passed, 1 warning in 1.86s`.
- **Comparison vs v4:** Adds `POST /api/investigate`, prevents single-domain flooding, cleans infobox previews, removes misleading `0%` confidence on mixed checks, and speeds up multi-claim checks. Pick: **v5** as active backend.

## v6 — 2026-12-21 04:13:05 +08:00

- **Files touched:** ackend/app/config.py, ackend/app/pipeline/search.py, ackend/tests/test_pipeline.py, .env.example, ignored local .env (credential not copied or logged); saved val/results_v6.json; snapshot ackend/versions/v6/. Earlier snapshots/results remain intact.
- **Why:** Split the 30-second LLM/article timeout from a 5-second search-provider timeout. Added a unit check for the DDGS timeout setting. Claim queries remain concurrent.
- **Exact tests:** python -m pytest -q from ackend/ → 25 passed, 1 warning in 1.30s (urllib3 optional SOCKS support warning).
- **Eval:** python eval/run_eval.py --base-url http://127.0.0.1:8000 --force-refresh --output eval/results_v6.json reached the actual v6 backend after a stale server was stopped. 15 attempts: 12 completed and 3 connection errors after the server process exited; among completed checks, accuracy 83.3% (10/12), citations 100.0%, opinion/satire skip 100.0% (1/1), Unverified-vs-False discipline 66.7% (2/3), average 18603 ms, p95 24942 ms. Not directly comparable with v4 because of failed requests. A separate current-code profile measured extraction 1073 ms, parallel search 15863 ms, verification 1536 ms for one claim with two queries.
- **Comparison vs v5/v4:** The measured eval does not show a speed improvement and was incomplete due backend connection errors. Keep v6 as a diagnostic checkpoint only; do not claim faster overall performance. Further search-specific work is needed.

## v7 — 2026-12-21 04:18:32 +08:00

- **Files touched:** ackend/app/pipeline/search.py, ackend/tests/test_pipeline.py; val/results_v7.json; snapshot ackend/versions/v7/ contains the hard-deadline code. Earlier snapshots and result files remain intact.
- **Why:** Add an async caller-side deadline to DDGS so the Python route can continue to Wikipedia and other results when DDGS stalls.
- **Exact tests:** python -m pytest -q from ackend/ → 26 passed, 1 warning in 1.46s (urllib3 optional SOCKS support warning).
- **Exact eval:** python eval/run_eval.py --base-url http://127.0.0.1:8000 --force-refresh --output eval/results_v7.json against verified persistent v7 Uvicorn → 15/15 requests successful; accuracy 73.3% (11/15), valid citations 100.0%, opinion/satire skip 100.0% (3/3), Unverified-vs-False discipline 66.7% (2/3), average 6389 ms, p95 8754 ms.
- **Comparison vs v4:** average latency improved from 10521 to 6389 ms (39.2% lower); p95 improved from 20064 to 8754 ms (56.4% lower). Accuracy fell from 86.7% to 73.3%, and uncertainty discipline from 100.0% to 66.7%. Pick: v7 is faster but not safe enough as the default; test a 10-second cap for a better balance.

## v8 — 2026-12-21 04:29:40 +08:00 (10-second search deadline)

- **Files touched:** ackend/app/config.py, .env.example, ignored local .env (credential not copied or logged); v8 snapshot saved at ackend/versions/v8/. The initial snapshot copy accidentally included __pycache__ files; they are retained under the no-delete rule. Failed first live attempt preserved at val/results_v8.json; successful retry saved at val/results_v9.json and copied into the v8 snapshot as an evaluation artifact.
- **Why:** v7's 5-second DDGS deadline reduced latency but dropped accuracy and uncertainty discipline. Raised the configurable deadline to 10 seconds to test a quality/speed compromise.
- **Exact tests:** python -m pytest -q from ackend/ → 26 passed, 1 warning in 1.21s (urllib3 optional PySocks support warning).
- **First eval attempt:** python eval/run_eval.py --base-url http://127.0.0.1:8000 --force-refresh --output eval/results_v8.json → 15 connection timeouts because an old unresponsive listener occupied port 8000. Preserved as a failed diagnostic run; no metrics treated as valid.
- **Successful eval retry:** python eval/run_eval.py --base-url http://127.0.0.1:8000 --force-refresh --output eval/results_v9.json against restarted backend → 15/15 successful; accuracy 80.0% (12/15), citation rate 100.0%, opinion/satire skip 100.0% (3/3), Unverified-vs-False discipline 66.7% (2/3), average latency 10439 ms, p95 13391 ms.
- **Service check:** backend http://127.0.0.1:8000/api/health HTTP 200; web http://127.0.0.1:5173/ HTTP 200.
- **Comparison:** v4 baseline was 86.7% accuracy, 100.0% uncertainty discipline, 10521 ms average, 20064 ms p95. v7 at 5 seconds was 73.3%, 66.7%, 6389 ms average, 8754 ms p95. v8's 10-second setting improves accuracy over v7 by 6.7 points and matches v7 uncertainty discipline, while latency is 63.4% higher than v7 average; it is only 0.8% faster than v4 average and has lower accuracy and uncertainty discipline than v4. Pick: retain v4 as the stronger measured demo-quality tradeoff; v8 is a useful faster-than-v4 tail-latency experiment, but not the overall winner.

## v9 — 2026-12-21 04:48:56 +08:00 (Speed optimization — smart grace window, pooling, fast path)

- **Files touched:** `backend/app/pipeline/search.py`, `backend/app/pipeline/llm_client.py`, `backend/app/main.py`, `extension/content.js`; pre-edit snapshots at `backend/versions/v9_pre/`, `extension/versions/v4_pre/`; completed snapshots at `backend/versions/v9/`, `extension/versions/v4/`. All earlier snapshots and log entries preserved.
- **Why:** Live profiling showed DDGS routinely stalled for the full 10s deadline (`13.2s` single claim, `11.7s` investigate) even when Wikipedia already returned strong results in ~`0.4s`, plus cold `httpx` connections and redundant claim extraction on short single-sentence checks.
- **Changes:**
  - `search.py`: shared keep-alive `httpx.AsyncClient`, 5-minute in-memory per-query search cache, smart 3s DDGS grace window when Wikipedia/Fact Check already returned `>= 2` hits (still waits full 10s otherwise), and fast-fail retry guard (only retry if first failure took `< 1.5s`, capped at `3s`).
  - `llm_client.py`: shared keep-alive `httpx.AsyncClient` for Gemini/Groq.
  - `main.py`: single-sentence fast path skipping redundant LLM claim extraction on clean short checks (`max_claims == 1` or `selection`, no opinion/question markers); claim concurrency raised to `Semaphore(3)`.
  - `extension/content.js`: sends `maxClaims: 1` for single short highlighted sentences.
- **Exact checks:**
  - `python -m pytest -q` (from `backend/`) → `26 passed, 1 warning in 0.84s`.
  - `node --check extension/content.js` → exit `0`.
  - Live benchmark vs v8 (`force_refresh: true`):
    - Single claim cold (Eiffel Tower): `13217 ms` (`DDGS timeout warning`) → **`5770 ms`** (`Supported`, `warnings=[]`).
    - Investigate further (Great Wall UNESCO 1987): `11697 ms` (`DDGS timeout warning`) → **`5238 ms`** (`Mostly True`, `warnings=[]`).
    - Single claim warm (Water boils at 100°C): **`4644 ms`** (`Supported`, `warnings=[]`).
- **Comparison vs v8:** Over **2.2×–2.8× faster** live latency with **zero timeout warnings** on standard claims while keeping the full 10s DDGS window for sparse/obscure claims. Pick: **v9** as active backend/extension.

### v9 full 15-case eval — 2026-12-21 04:57:15 +08:00 (`eval/results_v10.json`)
- **Command:** `python eval/run_eval.py --base-url http://127.0.0.1:8000 --force-refresh --output eval/results_v10.json`
- **Results:** `15/15` successful; **accuracy `86.7%` (13/15)**, **valid citation rate `97.2%`** (0 hallucinated IDs; `unverified-01` triggered the safe rejection fallback message which cites no `S#`), **opinion/satire skip `66.7%` (2/3)** (`opinion-02` `"This is the best movie ever made."` was passed through by the LLM once), **Unverified-vs-False discipline `100.0%` (3/3)**, **avg latency `5182 ms`**, **p95 `12651 ms`**.
- **Comparison vs all previous versions:** `v9` beats `v4` (`10521 ms` avg, `20064 ms` p95) by **50.7% faster average latency** and even beats `v7` (`6389 ms` avg) while **tying `v4`'s best-ever `86.7%` accuracy and `100.0%` uncertainty discipline**. Pick: **v9 is the clear overall winner** (minor follow-up: tighten subjective/opinion instruction for `opinion-02` and `mixed` compound-claim instructions in `v10`).

### Google Fact Check Tools API enabled — 2026-12-21 05:10:08 +08:00
- Saved `GOOGLE_FACT_CHECK_API_KEY` into ignored local `.env` (credential omitted from logs/code) and restarted Uvicorn (`127.0.0.1:8000`).
- `/api/health` → all 4 providers enabled: `llm: gemini`, `factcheck_api: enabled`, `web_search: ddgs`, `wikipedia: enabled`.
- Live check on `"Vaccines cause autism."` (`max_claims: 1`, `force_refresh: true`) → `HTTP 200`, **`Refuted`**, **`6141 ms`**, **`warnings: []`**, retrieved real `fact_checks`: `FactCheck.org (Flawed Paper)`, `FactCheck.org (False)`, `Africa Check (True)`.

## v10 — 2026-12-21 05:12:53 +08:00 (Prompt polish + Unverified confidence cap + start/stop scripts)

- **Files touched:** `backend/app/pipeline/llm_client.py`, `backend/app/pipeline/verify.py`, new `start.ps1`, new `stop.ps1`; pre-edit snapshot at `backend/versions/v10_pre/`, completed snapshot at `backend/versions/v10/`. All earlier snapshots and logs preserved.
- **Why:** Tighten subjective opinion/value-judgment skipping (`opinion-02`), instruct verifier to return `Mixed` for partially true/exaggerated compound claims and read fact-check headlines carefully, cap `Unverified` confidence at `35`, and add one-click `start.ps1` / `stop.ps1` launchers.
- **Exact tests:** `python -m pytest -q` (from `backend/`) → `26 passed, 1 warning in 1.17s`.
- **Eval (`eval/results_v11.json`, all 4 providers incl. Google Fact Check API):** `15/15` HTTP `200`; `80.0% (12/15)` accuracy, `87.5%` citation rate, `66.7% (2/3)` opinion/satire skip, `100.0% (3/3)` Unverified-vs-False discipline, `3730 ms` avg / `6362 ms` p95.
- **Diagnostic finding:** Starting at `mixed-02`, Gemini's free tier hit its per-minute rate limit (`HTTPStatusError`) from the back-to-back burst (after ~20+ rapid calls with `--force-refresh`). All 8 cases before throttling passed cleanly with `warnings=[]` in `5.5–6.3s` (`4/4` True → `Supported`, `3/3` False → `Refuted`). Graceful fallback kept every request returning `HTTP 200 Unverified` rather than crashing.
- **Comparison vs v9:** `v10` keeps the same `5.5–6.3s` live speed even with Google Fact Check API enabled, adds stricter `Unverified` confidence capping (`<= 35`) and one-click launchers; `v9` (`eval/results_v10.json`, **`86.7%`**, `5.2s` avg) remains the cleanest un-throttled 15-case benchmark. Re-run `eval/run_eval.py` after waiting a minute (with spacing between calls) for a clean un-throttled `v10` score.

## v11 — 2026-12-21 05:28:08 +08:00 (Scam, Phishing & Fake-vs-Real Account Detector)

- **Previous version before v11:** `backend/versions/v10/` (all 4 providers, `26 passed`, `Unverified` cap `<= 35`). Pre-edit snapshot saved at `backend/versions/v11_pre/`; completed snapshot saved at `backend/versions/v11/`.
- **Files touched:** `backend/app/schemas.py`, new `backend/app/pipeline/scam.py`, `backend/app/main.py` (added `POST /api/scam-check`, API `v0.2.0`), new `backend/tests/test_scam.py`.
- **What it detects:**
  - **Account / 1 fake vs 1 real compare:** Unicode/Cyrillic homoglyphs, typosquatting edit-distance (`SequenceMatcher`), extra digits/separators, impersonation keywords (`support`, `helpdesk`, `giveaway`, `verify`, etc.), major brand spoofing.
  - **Phishing URLs (NEVER fetched — safe!):** `http://`, `@` redirect trick, punycode `xn--`, raw IP host, high-risk TLDs (`.xyz`, `.top`, `.click`, `.tk`, etc.), shorteners, subdomain stacking, login/verify keywords, brand-mismatch root domain.
  - **Scam messages (7 categories):** OTP/credential theft, gift-card/crypto/advance-fee payments, urgency/threats, off-platform jump (Telegram/WhatsApp), prize/giveaway bait, easy-money task/job scams, phishing prompts, free-email impersonation.
  - Cross-checks live web search (`search_claim`) + Gemini/Groq synthesis with strict `validate_citations()` and safe deterministic fallback.
- **Exact tests:** `python -m pytest -q` (from `backend/`) → `32 passed, 1 warning in 0.75s` (6 new scam tests).

## v12 — 2026-12-21 05:31:34 +08:00 (Unified Smart Check — Fact + Scam in One Endpoint)

- **Previous version:** `backend/versions/v11/`. Pre-edit snapshot at `backend/versions/v12_pre/`; completed snapshot at `backend/versions/v12/`.
- **Files touched:** `backend/app/schemas.py`, `backend/app/pipeline/scam.py` (added `decide_smart_route`), `backend/app/main.py` (added `POST /api/smart-check`, kept `/api/check` and `/api/scam-check` untouched for backwards compatibility, API `v0.3.0`), `backend/tests/test_scam.py`.
- **Exact tests:** `python -m pytest -q` (from `backend/`) → `33 passed, 1 warning in 0.83s`.

## v13 — 2026-12-21 05:44:28 +08:00 (Two-Judge Hybrid ML + Real Public Dataset Report Card)

- **Previous version:** `backend/versions/v12/`. Pre-edit snapshot at `backend/versions/v13_pre/`; completed snapshot at `backend/versions/v13/`.
- **Packages installed:** `scikit-learn 1.10.0` (documented in `backend/requirements.txt` alongside `joblib`).
- **Files created/touched:** new `ml/train_scam_model.py`, new `backend/app/ml/scam_model.joblib`, new `backend/app/pipeline/ml_judge.py`, new `eval/ml_benchmark_v13.json`, new `eval/REAL_BENCHMARK.md`, updated `backend/app/schemas.py`, `backend/app/pipeline/scam.py`, `backend/tests/test_scam.py`.
- **Real dataset training & evaluation (UCI SMS Spam Collection, 5,574 messages, 4,459 train / 1,115 unseen test):**
  - `MultinomialNB`: acc `98.7%`, prec `97.9%`, rec `92.0%`, F1 `94.8%` (`fp=3`, `fn=12`)
  - `LogisticRegression` *(selected for calibrated probabilities)*: acc **`99.3%`**, prec **`98.6%`**, rec **`96.0%`**, F1 **`97.3%`** (`fp=2`, `fn=6`)
  - `LinearSVC`: acc `99.4%`, prec `100.0%`, rec `95.3%`, F1 `97.6%` (`fp=0`, `fn=7`)
  - Ablation: Rules Only (`88.9%` acc, `18.8%` recall, `31.1%` F1) → Hybrid (`99.3%` acc, `96.0%` recall, **`97.3%` F1**, `0.21%` FPR).
- **Exact checks:** `python -m pytest -q` (from `backend/`) → **`34 passed, 1 warning in 2.24s`**. Live `POST /api/scam-check` → `HTTP 200`, `High Risk 95/100`, `ml_judge`: `0.999` scam, `agreement: "agree"`, `5910 ms`.

## v14 — 2026-12-21 06:50:36 +08:00 (Hosted access control and shared usage limits)

- **Files touched:** ackend/app/config.py, ackend/app/main.py, ackend/app/schemas.py, new ackend/app/security.py, new ackend/app/usage_limits.py, new ackend/tests/test_auth.py, .env.example, README.md; client auth changes are recorded in Agent B's v7 entry. Pre-edit snapshots: ackend/versions/v14_pre/, web/versions/v7_pre/, xtension/versions/v7_pre/. Completed snapshots: ackend/versions/v14/, web/versions/v7/, xtension/versions/v7/. The ignored local .env and its provider key were not copied or logged.
- **Why:** Let invited demo users access a hosted backend without putting the Gemini/Groq key in GitHub or the extension. Keep local development open when both hosted auth settings are empty.
- **Changes:** Added shared-password login, signed one-hour bearer tokens, a public readiness endpoint that reports whether access control is enabled, protected data/check routes, CORS origin configuration, per-IP login throttling, and SQLite-backed shared request/check caps (60 requests/minute and 30 costly checks/hour by default). Web and extension hold only temporary access tokens. The backend requires HTTPS when hosted. Added six auth and usage-limit tests. No packages installed.
- **Exact checks:** python -m pytest -q from ackend/ → 40 passed, 1 warning in 6.00s (urllib3 optional PySocks warning). 
pm.cmd run build from web/ → ✓ 30 modules transformed; ✓ built in 2.16s. 
ode --check background.js, 
ode --check popup.js, 
ode --check content.js, and JSON parse of manifest.json from xtension/ → all passed; output manifest.json valid JSON.
- **Eval/deployment:** No full eval or hosted smoke test was run because no hosting destination, HTTPS API URL, or server-side secrets were configured. Existing API checks passed in mocked TestClient tests. The user's API key remains outside tracked files.
- **Comparison vs v13:** v14 adds invite-password access and shared quota caps while keeping local mode open and leaving the fact/scam verdict pipeline unchanged. Tradeoff: shared-password users share one global quota, and SQLite limits require one persistent backend volume; multiple independent replicas need a shared rate-limit store. Pick: v14 for a single-instance presentation deployment after host settings are configured; do not publish an API key in source or release files.

## v15 — 2026-12-21 06:50:36 +08:00 (Container deployment package)

- **Files touched:** new ackend/Dockerfile, deployment guidance in README.md; preserved pre-packaging state at ackend/versions/v15_pre/ and web/versions/v8_pre/. Completed snapshots at ackend/versions/v15/ and web/versions/v8/; extension v7 snapshots remain the latest extension revision. No .env or key copied.
- **Why:** Give a hosting service a repeatable FastAPI container recipe and tell the Lead which secrets, CORS origin, static web URL, and persistent SQLite volume to configure.
- **Exact checks:** python -m pytest -q → 40 passed, 1 warning in 6.00s; 
pm.cmd run build → 30 modules transformed, successful in 2.16s; extension syntax and manifest checks passed. Docker image build not run because no hosting runtime or configured image builder was available.
- **Comparison vs v14:** v15 adds packaging/deployment instructions only; runtime auth and limit behavior are unchanged. Tradeoff: host still needs private environment settings, a persistent volume, and exact web/API URLs. Pick: v15 as the current deployable source package; deployment itself remains pending a host choice.

## v15 correction — authoritative readable record

- **Version and time:** v15, 2026-12-21 (local time; correction appended after the original v15 entry).
- **Files/snapshots:** backend/app/config.py, backend/app/main.py, backend/app/schemas.py, backend/app/security.py, backend/app/usage_limits.py, backend/tests/test_auth.py, backend/Dockerfile, .env.example, README.md. Snapshots: backend/versions/v14_pre/ and backend/versions/v14/; backend/versions/v15_pre/ and backend/versions/v15/. No secret file was copied.
- **Why:** The earlier appended v14/v15 log entries contain escaped path characters from shell processing. This correction records the paths and results in readable form while preserving the earlier append-only entries.
- **Exact results:** `python -m pytest -q` (backend/) → `40 passed, 1 warning in 6.00s`; `npm.cmd run build` (web/) → `30 modules transformed; built in 2.16s`; extension JavaScript syntax checks and manifest JSON parse → passed. No deployment or live hosted check: no hosting provider, URL, or server environment is configured.
- **Comparison:** v15 adds the container recipe and hosted setup guidance over v14. It is source ready for deployment, but not yet a ready-to-extract hosted client release because the API host URL and server-side settings are missing.
