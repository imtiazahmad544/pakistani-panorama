# Pakistani Panorama (Python)

Offline-first heritage explorer for Pakistan. **Flet** mobile app (Python UI,
10 screens: Splash, Language EN/Urdu, Home, AI Recognition, Explore, AI Guide,
Audio Guide, Place Details, Search, Settings) + **FastAPI** backend + SQLite.

- **Gemini = image recognition ONLY.** Photo → Gemini JSON place name.
- **Groq = chatbot guide ONLY.** Recognized name/context → Groq detail.
- Unknown / low-confidence recognition is **never** sent to Groq as a guess.
- Predefined Q&A (712 place Q&A + general Q&A) is checked **before** Groq,
  on-device and on the server, to minimize API usage.
- 89 places bundled offline in the app; 12 more in 4 downloadable packs
  (101 total). No API keys are stored in the app.

## Secrets (names only — never commit values)

Set these in the backend host's environment / Replit Secrets / GitHub
environment as applicable. Never paste keys into chat or source code.

| Name | Where | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | backend only | image recognition |
| `GEMINI_MODEL` | backend | default `gemini-3.5-flash-lite` |
| `GROQ_API_KEY` | backend only | chatbot guide |
| `GROQ_MODEL` | backend | default `openai/gpt-oss-20b` |
| `GOOGLE_MAPS_API_KEY` | backend | restricted Maps JS key, served via `/api/v1/maps/config` |
| `APP_SHARED_SECRET` | backend | strong random string for install-token signing |
| `BACKEND_BASE_URL` | APK build input / app Settings | public HTTPS backend URL |

Copy `.env.example` to `backend/.env` for local runs and fill values there.

### API key rotation (auto-detect, 0..n keys)

Just add keys — the backend auto-detects how many exist and rotates them.
First key uses the base name; the 2nd and beyond use suffix `_n-1`:

```
GEMINI_API_KEY=...        # 1st Gemini key
GEMINI_API_KEY_1=...      # 2nd
GEMINI_API_KEY_2=...      # 3rd
GROQ_API_KEY=...          # 1st Groq key
GROQ_API_KEY_1=...        # 2nd
GOOGLE_MAPS_API_KEY=...   # same scheme for Maps
GOOGLE_MAPS_API_KEY_1=...
APP_SHARED_SECRET=...     # single, no rotation
```

Requests rotate round-robin. On a quota/auth error (429/401/403) that key
is parked (quota 5 min, auth 1 h) and the request fails over to the next
key; it only errors when every key is exhausted. Gaps in numbering are
tolerated, duplicates ignored. `GET /api/v1/health` reports pool sizes as
`gemini_keys` / `groq_keys` / `maps_keys` (counts only, never values).
On Vercel, add each key as its own Environment Variable with exactly
these names, then redeploy.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e backend -e app
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000   # terminal 1
cd app && python main.py                                   # terminal 2 (desktop)
```

Tests: `pytest backend/tests` · Content check: `python tools/verify_content.py`

## Deploy the backend without a bank card

Option A — **Hugging Face Spaces (Docker, free, no card):** create a Docker
Space, push this repo, set the secrets above in Space settings
(`PORT=7860`), use `https://<user>-<space>.hf.space` as `BACKEND_BASE_URL`.
Note: free Spaces sleep when idle; first request after sleep is slow.

Option B — **Render free web service:** connect the GitHub repo, Docker
runtime using `backend/Dockerfile`, add the env vars above. Free services
spin down when idle (cold starts) and have monthly hour limits.

Either way the backend must be reachable over public HTTPS before building
the release APK; never ship an APK pointing at localhost.

## Build the Android APK (GitHub Actions, free)

1. Push this project to a GitHub repository.
2. Deploy the backend (above) and note its HTTPS URL.
3. In GitHub: **Actions → Build Pakistani Panorama Android APK → Run
   workflow**, paste the backend URL as `backend_base_url`.
4. When the run finishes, download the `pakistani-panorama-release-apk`
   artifact, unzip it, and install the `.apk` on the phone
   (allow "install from unknown sources" for your file manager).

The workflow runs the backend tests + content verification first, injects
the backend URL into `app/src/build_config.py`, builds with
`flet build apk` (camera/location/photo permissions, app name
"Pakistani Panorama"), and uploads the APK as an artifact.

Local APK build (optional, needs Flutter + Android SDK + JDK 17):
`cd app && flet build apk --yes`

## Layout

- `app/main.py` — Flet UI, all 10 screens
- `app/src/` — offline SQLite DB, API client, Q&A matcher, search, TTS, i18n
- `app/assets/seed/places_seed.json` — bundled offline catalogue (89 places)
- `backend/app/` — FastAPI routers/services (Gemini recognize, Groq chat)
- `data/` — place source files, packs, Q&A, seed builder
- `.github/workflows/build-apk.yml` — CI APK build
## Deployment status (2026-12-12)

- Backend LIVE on Vercel: https://pakistani-panorama-api-imtiazahmad54544-8406s-projects.vercel.app
  - Verified: GET /api/v1/health -> 200 (89 bundled / 101 total places), POST /api/v1/installs -> token, POST /api/v1/chat predefined Q&A -> local_qa answer without Groq.
  - Serverless entry: api/index.py + [tool.vercel] entrypoint in pyproject.toml; SQLite seeded in /tmp from data/catalog.gz.b64.part* (ephemeral; catalogue reseeds per cold start).
  - Add these env vars in Vercel project settings (values never in code): GEMINI_API_KEY (+ GEMINI_API_KEY_1, _2, ... for rotation), GROQ_API_KEY (+ _1, _2, ...), GOOGLE_MAPS_API_KEY (+ _1, ...), APP_SHARED_SECRET. Optional: GEMINI_MODEL, GROQ_MODEL. Until added, recognize/chat-AI return honest config errors; health/places/Q&A work.
- APK: GitHub Actions workflow .github/workflows/build-apk.yml builds on push to main / manual dispatch with backend URL defaulting to the Vercel URL above. Repo creation via GitHub App is blocked (403 Resource not accessible by integration); create empty public repo `pakistani-panorama` in browser, then push this project.
