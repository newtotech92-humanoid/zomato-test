# AI-Powered Restaurant Recommendation System

Filter Zomato restaurant data by user preferences, then use an LLM to rank a shortlist and explain each pick.

See [docs/problemStatement.md](docs/problemStatement.md), [docs/architecture.md](docs/architecture.md), and [docs/implementation-plan.md](docs/implementation-plan.md).

## Setup

1. Create and activate a virtual environment (recommended):

   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Configure environment variables:

   ```bash
   copy .env.example .env   # Windows
   # cp .env.example .env  # macOS / Linux
   ```

   Edit `.env` and set a Groq key as `LLM_API_KEY` (or `GROQ_API_KEY`). Default model is `openai/gpt-oss-20b`. Other settings (`LLM_MODEL`, `CANDIDATE_LIMIT`, `DEFAULT_TOP_K`, `DATA_CACHE_PATH`) are documented in `.env.example`.

## Run

Load (or rebuild) the restaurant catalog and print 5 samples:

```bash
python -m src.ingestion
# force re-download + preprocess:
python -m src.ingestion --refresh
```

Filter a shortlist (no LLM) for sample preferences:

```bash
python -m src.filtering
python -m src.filtering --location Bangalore --budget medium --cuisine Italian --min-rating 4.0
```

Rank + explain with Groq (filter → LLM → parsed JSON):

```bash
python -m src.llm
python -m src.llm --location Bangalore --budget medium --cuisine Italian --min-rating 4.0 --top-k 5
```

Requires `LLM_API_KEY` / `GROQ_API_KEY` in `.env`. On parse/API failure the engine retries once, then falls back to filter-ranked results.

### API server (Phase 4)

Start the FastAPI service (loads the catalog once at startup):

```bash
python -m src.app
# or:
uvicorn src.app:app --host 127.0.0.1 --port 8000
```

Health check:

```bash
curl http://127.0.0.1:8000/health
```

Recommend:

```bash
curl -X POST http://127.0.0.1:8000/recommend ^
  -H "Content-Type: application/json" ^
  -d "{\"location\":\"Bangalore\",\"budget\":\"medium\",\"cuisine\":\"Italian\",\"min_rating\":4.0,\"top_k\":5}"
```

macOS / Linux:

```bash
curl -X POST http://127.0.0.1:8000/recommend \
  -H "Content-Type: application/json" \
  -d '{"location":"Bangalore","budget":"medium","cuisine":"Italian","min_rating":4.0,"top_k":5}'
```

Optional helpers: `GET /meta/cuisines`, `GET /meta/locations`.  
Interactive docs: http://127.0.0.1:8000/docs

### Demo UI (Phase 5)

**React app (recommended)** — Vite + React in `frontend/`:

```bash
# terminal 1 — API
python -m src.app

# terminal 2 — React UI
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173 (proxies `/recommend` and `/meta` to the API on port 8000).

**Legacy static UI** — still served by FastAPI at http://127.0.0.1:8000.

**Manual UI checklist**

- [ ] Required location/budget validated before calling the API
- [ ] Loading state appears while waiting; submit is disabled
- [ ] Empty matches show a friendly message (try location `Atlantis`)
- [ ] API/network errors show a readable message
- [ ] Fallback note appears when `used_fallback` is true
- [ ] Name, cuisine, rating, estimated cost, and explanation are visible
- [ ] Layout works on a narrow mobile viewport

### Budget bands

Derived from `approx_cost(for two people)` in INR:

| Band | Cost for two |
| --- | --- |
| `low` | ≤ 500 |
| `medium` | 501–1000 |
| `high` | > 1000 |

Rows with unparseable cost keep `budget_band` as null.

Cached catalog path defaults to `data/restaurants.parquet` (`DATA_CACHE_PATH`).

## Project layout

```text
frontend/      # Vite + React Platewise UI (recommended)
src/
  ingestion/   # dataset load & preprocess
  models/      # preferences & restaurant schemas
  filtering/   # hard-constraint shortlist
  llm/         # prompt, client, parser
  api/         # FastAPI routes
  ui/static/   # legacy static demo UI
  app.py       # composition / entrypoint
data/          # cached catalog artifacts
tests/
docs/
```
