# Deployment Plan — Vercel (Frontend) + Railway (Backend)

Deploy Platewise free of cost using:

| Layer | Service | What it hosts |
| --- | --- | --- |
| Frontend | [Vercel](https://vercel.com) | Vite + React SPA (`frontend/`) |
| Backend | [Railway](https://railway.app) | FastAPI + catalog + Groq LLM (`src/`) |
| LLM | [Groq](https://console.groq.com) | Ranking / explanations (existing free API key) |

Related docs: [architecture.md](./architecture.md), [implementation-plan.md](./implementation-plan.md).

---

## 1. Current gaps (fix before first deploy)

These must be done in code; local Vite proxy will not work in production.

| Gap | Why it blocks deploy | Required change |
| --- | --- | --- |
| API calls use relative paths (`/recommend`, `/meta/...`) | Browser will hit Vercel, not Railway | Add `VITE_API_URL` and prefix fetches in `frontend/src/api/client.ts` |
| No CORS middleware | Browser blocks cross-origin calls from `*.vercel.app` → Railway | Add FastAPI `CORSMiddleware` allowing the Vercel origin(s) |
| `uvicorn` binds `127.0.0.1:8000` | Railway needs `0.0.0.0` and dynamic `$PORT` | Start with `uvicorn src.app:app --host 0.0.0.0 --port $PORT` |
| `data/*.parquet` is gitignored | Fresh Railway clone has no catalog | Commit a build step / release command that runs ingestion, **or** commit a small cache artifact deliberately |
| React Router (`BrowserRouter`) | Deep links (`/find`, `/results`) 404 on refresh | Add Vercel SPA rewrite to `index.html` |
| Root `app.py` `main()` is localhost-only | Fine for local; do not use for Railway start | Prefer CLI start command above, not `python -m src.app` as-is |

Do **not** commit `.env` or real API keys.

---

## 2. Target architecture

```text
User browser
    │
    ▼
┌──────────────────────┐         HTTPS          ┌──────────────────────────┐
│  Vercel              │ ─────────────────────► │  Railway                 │
│  platewise.vercel…   │   /recommend, /meta,   │  *.up.railway.app        │
│  static React build  │   /health              │  FastAPI + Parquet + Groq│
└──────────────────────┘                        └────────────┬─────────────┘
                                                             │
                                                             ▼
                                                    Groq API (LLM)
```

Order of rollout: **backend first**, then frontend (so `VITE_API_URL` is known at build time).

---

## 3. Prerequisites

1. GitHub (or GitLab/Bitbucket) repo with this project pushed.
2. Accounts: [Railway](https://railway.app), [Vercel](https://vercel.com), [Groq](https://console.groq.com/keys).
3. Groq key ready as `LLM_API_KEY` (or `GROQ_API_KEY`).
4. Hugging Face token ready as `HF_TOKEN` (for Railway catalog download; parquet is not in git).
5. Local sanity check before deploy:
   - `python -m src.app` + `cd frontend && npm run dev` works
   - `GET /health` returns `ok` and non-zero `catalog_rows`
   - Recommend flow returns results for a known Bangalore query

---

## 4. Code prep checklist

Complete these in the repo, then push to the branch you will deploy.

### 4.1 Frontend — API base URL

- Read `import.meta.env.VITE_API_URL` (no trailing slash).
- Build absolute URLs, e.g. `${API_BASE}/recommend`.
- Local default: empty string so Vite proxy still works in `npm run dev`.
- Document in `frontend/.env.example`:

  ```bash
  # Production: Railway public URL (no trailing slash)
  # VITE_API_URL=https://your-service.up.railway.app
  VITE_API_URL=
  ```

### 4.2 Backend — CORS

Allow the Vercel origin(s), e.g. via env:

```bash
CORS_ORIGINS=https://your-app.vercel.app,http://localhost:5173
```

Wire `CORSMiddleware` in `src/app.py` with those origins, `allow_methods=["*"]`, `allow_headers=["*"]`.

### 4.3 Backend — Railway start / catalog

Recommended start command:

```bash
uvicorn src.app:app --host 0.0.0.0 --port $PORT
```

Catalog options (pick one):

| Option | Pros | Cons |
| --- | --- | --- |
| **A.** Release / start hook: `python -m src.ingestion` then uvicorn | Cache stays gitignored | First deploy slower; needs Hugging Face download |
| **B.** Force-include `data/restaurants.parquet` in git for deploy | Fast cold start | Larger repo; schema updates need re-commit |
| **C.** Build once on Railway volume / persistent disk | Survives restarts | Free tier disk limits / complexity |

**Suggested for free tier:** Option A with `DATA_CACHE_PATH=data/restaurants.parquet`, so the first boot downloads and caches under the service filesystem.

Optional `Procfile` at repo root (Railway also accepts a UI start command):

```text
web: uvicorn src.app:app --host 0.0.0.0 --port $PORT
```

Optional release phase (if using Railway release command):

```bash
python -m src.ingestion
```

### 4.4 Vercel — SPA routing

Add `frontend/vercel.json` (when Root Directory is `frontend`):

```json
{
  "rewrites": [{ "source": "/(.*)", "destination": "/index.html" }]
}
```

### 4.5 Python / Node versions

- Railway: Python **3.11+** (match local if possible).
- Vercel: Node **20+** (Vite 8 / React 19).

Pin via `runtime.txt` / `PYTHON_VERSION` on Railway and Vercel Node setting if builds drift.

---

## 5. Deploy backend on Railway

### 5.1 Create service

1. Log in to Railway → **New Project** → **Deploy from GitHub repo**.
2. Select this repository and the deploy branch (e.g. `main`).
3. Create a **Web Service** pointing at the **repo root** (not `frontend/`).

### 5.2 Build settings

| Setting | Value |
| --- | --- |
| Build | Nixpacks / Railway default (detects `requirements.txt`) |
| Install | `pip install -r requirements.txt` |
| Start | `uvicorn src.app:app --host 0.0.0.0 --port $PORT` |
| Release (optional) | `python -m src.ingestion` |

Watch build logs for dependency install failures (`pyarrow`, `datasets`).

### 5.3 Environment variables (Railway)

Set these in the service **Variables** tab (never commit real values to git).
They mirror `.env.example` plus Railway / Hugging Face needs for a cold deploy
(parquet is gitignored, so the first boot downloads the catalog).

#### Required (set these before the first successful recommend call)

| Variable | Example / notes |
| --- | --- |
| `LLM_API_KEY` | Groq API key from https://console.groq.com/keys. **Required** for LLM ranking. |
| `GROQ_API_KEY` | Optional alias — the app accepts either `LLM_API_KEY` or `GROQ_API_KEY` (same key). Set one of them. |
| `CORS_ORIGINS` | Comma-separated browser origins allowed to call the API. Default in code is only `http://localhost:5173`, which **will block** the Vercel UI. |
| `HF_TOKEN` | Hugging Face access token (https://huggingface.co/settings/tokens, read access). Strongly recommended on Railway so the first-boot catalog download is not rate-limited / rejected from cloud IPs. Without a usable cache, `/health` fails at startup. |

`PORT` is injected by Railway when a public domain exists — **do not set it manually**.

Minimum starter values (API-only smoke test before Vercel exists):

```bash
LLM_API_KEY=gsk_your_groq_key_here
CORS_ORIGINS=*
HF_TOKEN=hf_your_huggingface_token_here
```

After the first successful Vercel deploy, replace `CORS_ORIGINS=*` with exact URL(s), e.g.:

```bash
CORS_ORIGINS=https://platewise.vercel.app,https://platewise-git-main-yourteam.vercel.app
```

#### Optional (safe defaults already exist in code)

| Variable | Default | Notes |
| --- | --- | --- |
| `LLM_MODEL` | `openai/gpt-oss-20b` | Groq model id |
| `LLM_TEMPERATURE` | `0.3` | Sampling temperature |
| `LLM_TIMEOUT_SECONDS` | `45` | Groq request timeout |
| `CANDIDATE_LIMIT` | `20` | Max restaurants passed to the LLM |
| `DEFAULT_TOP_K` | `5` | Default recommendations returned |
| `DATA_CACHE_PATH` | `data/restaurants.parquet` | On-disk catalog cache path |
| `RAILPACK_PYTHON_VERSION` | Railpack default | Pin Python if builds drift (e.g. `3.12`) |

`HOST` is only used by `python -m src.app` locally; the Procfile already binds `0.0.0.0` and does not need `HOST` on Railway.

### 5.4 Public networking

1. Open the service → **Settings** → **Networking** → **Generate domain**.
2. Copy the public URL, e.g. `https://platewise-api-production.up.railway.app`.
3. Smoke-test:

```bash
curl https://YOUR-RAILWAY-URL/health
curl -X POST https://YOUR-RAILWAY-URL/recommend \
  -H "Content-Type: application/json" \
  -d "{\"location\":\"Bangalore\",\"budget\":\"medium\",\"cuisine\":\"Italian\",\"min_rating\":4.0,\"top_k\":5}"
```

Expect `status: ok` and a JSON recommendation payload (or a clean empty-match / fallback response).

### 5.5 Railway free-tier notes

- Trial / usage credits apply; monitor the project usage dashboard.
- Cold starts and sleep behavior depend on the current free plan — first request after idle can be slow.
- Hugging Face download on first boot needs outbound network, enough memory/disk for the catalog, and usually an `HF_TOKEN` from cloud IPs.
- Set `CORS_ORIGINS` on Railway before pointing the Vercel UI at the API; the code default (`http://localhost:5173`) is not enough for production.

---

## 6. Deploy frontend on Vercel

### 6.1 Import project

1. Log in to Vercel → **Add New** → **Project** → import the same GitHub repo.
2. Configure:

| Setting | Value |
| --- | --- |
| Root Directory | `frontend` |
| Framework Preset | Vite |
| Build Command | `npm run build` |
| Output Directory | `dist` |
| Install Command | `npm install` |

### 6.2 Environment variables (Vercel)

| Variable | Environment | Value |
| --- | --- | --- |
| `VITE_API_URL` | Production (and Preview if desired) | `https://YOUR-RAILWAY-URL` (no trailing slash) |

`VITE_*` vars are baked in at **build** time. After changing `VITE_API_URL`, trigger a **redeploy**.

### 6.3 SPA rewrite

Ensure `frontend/vercel.json` rewrites exist (section 4.4) so `/find`, `/loading`, `/results` work on refresh.

### 6.4 Deploy and verify UI

1. Deploy → open the `*.vercel.app` URL.
2. Confirm home → Find → submit preferences → loading → results.
3. In browser DevTools → Network: `/recommend` and `/meta/*` go to the Railway host, status 200.
4. If CORS errors appear, update Railway `CORS_ORIGINS` to the Vercel URL and redeploy/restart the API.

### 6.5 Lock CORS

Once the production Vercel domain is stable:

1. Set Railway `CORS_ORIGINS` to that domain (plus `http://localhost:5173` if you still develop against the remote API).
2. Restart the Railway service.
3. Remove any temporary `*` origin.

---

## 7. End-to-end verification checklist

- [ ] Railway `/health` → `ok`, `catalog_loaded: true`, `catalog_rows` > 0
- [ ] Railway `/meta/locations` and `/meta/cuisines` return non-empty lists
- [ ] Railway `POST /recommend` works via curl
- [ ] Vercel site loads over HTTPS
- [ ] Client uses `VITE_API_URL` (absolute Railway host in Network tab)
- [ ] No CORS errors in the browser console
- [ ] Empty-match path still shows a friendly message (e.g. location `Atlantis`)
- [ ] Fallback note appears when `used_fallback` is true (optional: force by invalidating Groq temporarily)
- [ ] Refresh on `/find` and `/results` does not 404
- [ ] Mobile-width layout still usable

---

## 8. Ongoing workflow

```text
git push → Railway rebuilds API
        → Vercel rebuilds UI (if frontend/ or vercel.json / env changed)
```

| Change type | Redeploy |
| --- | --- |
| Backend Python / data / env | Railway |
| Frontend UI / `VITE_API_URL` | Vercel |
| CORS allowlist | Railway env + restart |
| Groq key rotation | Railway `LLM_API_KEY` (or `GROQ_API_KEY`) only |
| HF catalog download failures | Railway `HF_TOKEN` |

Keep secrets only in Railway / Vercel dashboards. Rotate Groq keys if leaked.

---

## 9. Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| API 502 / crash on boot | Catalog missing / HF download failed | Check logs; run `python -m src.ingestion`; confirm disk and network |
| `Missing Groq API key` | Env not set on Railway | Set `LLM_API_KEY` or `GROQ_API_KEY` |
| Browser CORS error | Origin not allowed | Set `CORS_ORIGINS` to exact Vercel URL (not the localhost default) |
| Catalog / startup crash on Railway | HF download blocked or rate-limited | Set `HF_TOKEN`; check logs; optionally run release `python -m src.ingestion` |
| UI calls `*.vercel.app/recommend` | `VITE_API_URL` missing at build | Set env and **redeploy** frontend |
| `/find` 404 on refresh | Missing SPA rewrite | Add `vercel.json` rewrites |
| Slow first request | Free-tier cold start | Wait / retry; keep service warm only if plan allows |
| Recommend timeout | Groq latency / `LLM_TIMEOUT_SECONDS` | Raise timeout; check Groq status / model id |

---

## 10. Deployment order (summary)

1. Implement API base URL, CORS, and Railway-friendly start command; push.
2. Deploy **Railway** → set `LLM_API_KEY`, `CORS_ORIGINS`, and `HF_TOKEN` → generate domain → verify `/health` and `/recommend`.
3. Deploy **Vercel** with Root Directory `frontend` and `VITE_API_URL` = Railway URL.
4. Restrict `CORS_ORIGINS` to the Vercel domain(s).
5. Run the verification checklist; fix using the troubleshooting table.

Optional later: custom domains on both Vercel and Railway, preview env vars for PR deploys, and a committed `railway.toml` / `Procfile` for reproducible starts.
