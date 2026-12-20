# AI Lab Fact-Checker

FastAPI checks submitted text against live DDGS and Wikipedia search results, with optional Google Fact Check Tools and Gemini/Groq providers. Python assigns evidence IDs and returns each ID with its retrieved URL. SQLite stores recent results.

## Setup

Use Python 3.10 or newer. From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
```

Core search works without keys. In `.env`, optionally set `GOOGLE_FACT_CHECK_API_KEY` for Google Fact Check Tools and choose `LLM_PROVIDER=gemini` with `GEMINI_API_KEY`, or `LLM_PROVIDER=groq` with `GROQ_API_KEY`. Those providers use direct HTTPS JSON calls through the already-listed `httpx` dependency. Missing keys or provider errors fall back to conservative local claim extraction/Unverified results. Never commit `.env`.

## Run the backend

```powershell
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Health: `http://localhost:8000/api/health`. POST checks to `/api/check`; recent summaries are at `/api/history`; complete saved checks are at `/api/checks/{id}`.

## Web app and Chrome extension

The plan reserves `web/` for React/Vite and `extension/` for a Manifest V3 extension, but these folders are not present in this checkout yet. When the web scaffold is added, run it with `cd web; npm install; npm run dev`. For the extension, open `chrome://extensions`, enable Developer mode, choose **Load unpacked**, and select the completed `extension/` folder. Both clients should use the backend at `http://localhost:8000`.

## Evaluate

With the backend running, from the repository root:

```powershell
python eval/run_eval.py --base-url http://localhost:8000 --output eval/results.json
python eval/run_eval.py --base-url http://localhost:8000 --limit 3 --force-refresh
```

The suite contains 15 stable, mixed, opinion, satire, and hard-to-verify examples. Results are an evaluation aid, not a guarantee: search coverage varies, and the no-key mock deliberately avoids making confident factual judgments. A verdict should be checked against the returned sources and ratings.

## Hosted, invite-only mode

The local demo remains open when `APP_ACCESS_PASSWORD` and `APP_AUTH_SIGNING_SECRET` are empty. For a hosted release, keep both values and all provider API keys in the backend host's private environment settings. Never put them in the repository, extension, web build, or release ZIP. Use HTTPS for the hosted API and web app.

Set a shared `APP_ACCESS_PASSWORD` of at least 12 characters and a separate `APP_AUTH_SIGNING_SECRET` of at least 32 characters. Generate a signing secret locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"`; paste the output directly into the host's private environment settings and do not commit it. Add the exact web app origin to `CORS_ALLOWED_ORIGINS`, for example `https://your-site.example`. The web app build needs `VITE_API_BASE_URL=https://your-api.example`. In Chrome extension Settings, set the HTTPS backend and web app URLs and approve the requested host permissions.

`backend/Dockerfile` packages the FastAPI service for a container host. Set `LLM_PROVIDER`, `GEMINI_API_KEY` (or `GROQ_API_KEY`), `APP_ACCESS_PASSWORD`, `APP_AUTH_SIGNING_SECRET`, `CORS_ALLOWED_ORIGINS`, and `DATABASE_PATH=/data/factchecker.db` in the host settings, then mount a persistent volume at `/data`. Build the web app with `VITE_API_BASE_URL` set to the HTTPS API URL. Deploy the `web/dist` output as a static site and point the extension to the same HTTPS API plus the static site URL.

Users enter the shared password in the web app or extension. The backend returns a one-hour bearer token. Defaults limit sign-in attempts to 5 per 15 minutes per client IP, API traffic to 60 requests per minute for the shared password, and paid-provider check operations to 30 per hour for everyone using that password. The counters use SQLite, so deploy one backend instance with a persistent database volume. Multiple independent instances would need a shared rate-limit store before public use. GitHub private access controls who can download the repository; it does not protect secrets embedded in files or ZIPs.

The shared password is an access gate, not individual user identity. Anyone who receives it can use the service within the shared limits. Rotate the password and signing secret if they are shared beyond the intended group.

## Five-minute demo

1. Start the backend and open `/api/health` to show which optional providers are active.
2. Submit “The Moon is made of cheese.” to `/api/check` and inspect source URLs, provider warnings, and the conservative verdict.
3. Submit an opinion such as “In my opinion, rainy days are beautiful.” and show `skipped_opinions`.
4. Submit a checkable stable fact and inspect each source ID beside its real URL and tier.
5. Open `/api/history`, then rerun the evaluation with `--limit 3` to show the Markdown metrics summary.
