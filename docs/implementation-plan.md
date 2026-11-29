# Implementation Plan — AI-Powered Restaurant Recommendation System

Phase-wise plan for building the project described in [problemStatement.md](./problemStatement.md) and [architecture.md](./architecture.md).

**Guiding principle:** ship a working vertical slice early (filter → recommend → display), then harden each layer.

---

## Overview of Phases

| Phase | Name | Goal | Outcome |
| --- | --- | --- | --- |
| 0 | Project setup | Repo, deps, config | Runnable skeleton |
| 1 | Data ingestion | Load & normalize Zomato data | Queryable restaurant catalog |
| 2 | Preferences & filtering | Hard constraints + shortlist | Deterministic candidate list |
| 3 | LLM recommendation engine | Rank + explain | Structured AI recommendations |
| 4 | API / orchestration | Wire end-to-end service | `POST /recommend` works |
| 5 | Presentation UI | User-facing input/output | Demo-ready interface |
| 6 | Resilience & quality | Fallbacks, tests, polish | Reliable, documentable demo |

Each phase has **tasks**, **exit criteria**, and **suggested tests**. Do not start the next phase until exit criteria pass (or consciously defer with a tracked follow-up).

---

## Phase 0 — Project Setup

**Goal:** Establish a clean Python project that matches the architecture layout.

### Tasks

1. Create repository structure:
   ```text
   src/ingestion/
   src/models/
   src/filtering/
   src/llm/
   src/api/
   data/
   tests/
   docs/
   ```
2. Add `requirements.txt` (or `pyproject.toml`) with baseline deps:
   - `datasets`, `pandas` (or Polars)
   - `fastapi`, `uvicorn` (API)
   - LLM client SDK (e.g. OpenAI-compatible)
   - `python-dotenv`, `pydantic`, `pytest`
3. Add `.env.example` for:
   - `LLM_API_KEY`
   - `LLM_MODEL`
   - `CANDIDATE_LIMIT`
   - `DEFAULT_TOP_K`
   - `DATA_CACHE_PATH`
4. Add minimal `README.md` (how to install, configure, run).
5. Add a no-op entrypoint (`src/app.py` or `main.py`) that starts and prints “ok”.

### Exit criteria

- [x] `pip install -r requirements.txt` succeeds
- [x] App entrypoint runs without errors
- [x] Env template documents all required secrets/settings

### Tests

- Smoke: import package / start app process

---

## Phase 1 — Data Ingestion & Catalog

**Goal:** Load the Hugging Face dataset into a normalized, reusable restaurant catalog.

### Tasks

1. Implement `load_dataset` against  
   `ManikaSaini/zomato-restaurant-recommendation`.
2. Inspect raw columns; map to canonical schema:
   - `id`, `name`, `location`, `cuisines`, `cost_for_two`, `budget_band`, `rating`, `votes`, `attributes`
3. Implement preprocessing:
   - Drop unusable rows (missing name / location / rating as needed)
   - Normalize cuisine strings (split, trim, lowercase aliases)
   - Parse numeric cost and rating
   - Derive `budget_band` (`low` / `medium` / `high`) from cost thresholds
4. Cache cleaned output to `data/restaurants.parquet` (or CSV) so demos don’t re-download every run.
5. Expose a simple `get_catalog()` that returns an in-memory DataFrame / list of restaurant records.

### Exit criteria

- [x] Dataset loads successfully (live or from cache)
- [x] Canonical schema fields are populated for the majority of rows
- [x] Budget bands are assigned with documented thresholds
- [x] Second run uses cache when available

### Tests

- Unit: cuisine normalization helpers
- Unit: budget band derivation for sample costs
- Integration: load → schema columns present; row count > 0

### Deliverable

A script or notebook command: “load catalog and print 5 sample restaurants.”

```bash
python -m src.ingestion
```

---

## Phase 2 — Preferences Model & Filter Service

**Goal:** Accept user preferences and produce a grounded candidate shortlist **without** calling an LLM.

### Tasks

1. Define Pydantic (or dataclass) models:
   - `UserPreferences`
   - `Restaurant` (canonical record)
2. Validate preferences:
   - Required location + budget
   - Optional cuisine, extras, `min_rating`, `top_k`
   - Clamp / normalize ranges and string fields
3. Implement `FilterService`:
   - Location match
   - Budget band match
   - Cuisine match (if provided)
   - `rating >= min_rating`
   - Soft match on extras/attributes when available
   - Sort (rating desc, then cost fit)
   - Truncate to `CANDIDATE_LIMIT`
4. Handle empty results with a clear message (no LLM call).
5. Add a CLI or temporary function to print shortlist for sample prefs (e.g. Bangalore / medium / Italian / 4.0).

### Exit criteria

- [x] Invalid prefs are rejected with clear errors
- [x] Valid prefs return a shortlist of ≤ `CANDIDATE_LIMIT`
- [x] Impossible prefs return empty shortlist + helpful message
- [x] Filtering is deterministic for the same catalog + prefs

### Tests

- Unit: validation edge cases
- Unit: each filter dimension in isolation
- Unit: combined filters + shortlist truncation
- Fixture: “known restaurant should appear for matching prefs”

### Deliverable

`filter(prefs) → list[Restaurant]` usable by later phases.

```bash
python -m src.filtering --location Bangalore --budget medium --cuisine Italian --min-rating 4.0
```

---

## Phase 3 — LLM Recommendation Engine

**Goal:** Rank the shortlist and generate explanations via an LLM, returning parseable JSON.

### Tasks

1. Implement `PromptBuilder`:
   - System instructions (role, rules, output schema)
   - Inject normalized user preferences
   - Inject compact candidate records (ids + key fields only)
   - Instruct: **only recommend from provided candidates**
2. Implement `LLMClient`:
   - Configurable model via env
   - Low/moderate temperature
   - Timeout handling
3. Define response JSON contract:
   - `summary`
   - `recommendations[]` with `id`, `name`, `rank`, `cuisine`, `rating`, `estimated_cost`, `explanation`
4. Implement `ResponseParser`:
   - Strict JSON parse
   - Schema validation
   - Map results back to full restaurant metadata by `id`
   - Enforce `top_k` and drop unknown ids
5. Add one-retry on parse failure; prepare hook for deterministic fallback (completed in Phase 6 if needed).
6. Manual dry-run: shortlist → prompt → LLM → parsed recommendations printed to console.

### Exit criteria

- [x] LLM returns valid ranked recommendations for a sample shortlist
- [x] Explanations reference user prefs in a useful way
- [x] Parser rejects / retries malformed output
- [x] No restaurant appears that was not in the shortlist

### Tests

- Unit: prompt contains prefs + candidate ids
- Unit: parser accepts golden JSON fixture
- Unit: parser rejects invented ids
- Optional integration: live LLM call behind a marker / env flag

### Deliverable

`recommend_with_llm(prefs, shortlist) → RecommendationResult`

Provider: **Groq** (`groq` SDK). Configure `LLM_API_KEY` / `GROQ_API_KEY` and optional `LLM_MODEL` (default `openai/gpt-oss-20b`).

```bash
python -m src.llm --location Bangalore --budget medium --cuisine Italian --min-rating 4.0
```

---

## Phase 4 — API & Pipeline Orchestration

**Goal:** Expose the full pipeline as a service.

### Tasks

1. Create FastAPI app with composition root that loads catalog once at startup.
2. Implement endpoints:
   - `GET /health`
   - `POST /recommend` (main path)
   - Optional: `GET /meta/cuisines` or locations for UI helpers
3. Orchestrate request path:
   validate prefs → filter → (if empty, return early) → prompt → LLM → parse → response
4. Attach response metadata: `request_id`, `candidate_count`, `model`.
5. Standardize error responses (`400` validation, `503` upstream LLM hard failure if no fallback yet).
6. Document example `curl` / HTTP request in README.

### Exit criteria

- [x] `GET /health` returns OK
- [x] `POST /recommend` returns top recommendations for sample prefs
- [x] Empty filter path returns a clean empty payload (no LLM call)
- [x] Catalog is loaded once, not per request

### Tests

- API tests with TestClient:
  - validation errors
  - happy path with mocked LLM
  - empty shortlist path
- Ensure LLM client is mockable via dependency injection

### Deliverable

Local server: `uvicorn` serving a working `/recommend` API.

```bash
python -m src.app
curl -X POST http://127.0.0.1:8000/recommend -H "Content-Type: application/json" -d "{\"location\":\"Bangalore\",\"budget\":\"medium\",\"cuisine\":\"Italian\",\"min_rating\":4.0}"
```

---

## Phase 5 — Presentation UI

**Goal:** Let a user enter preferences and see recommendations clearly.

### Tasks

1. Choose UI approach (pick one for v1):
   - **Streamlit** (fastest demo), or
   - Simple web form calling the FastAPI backend
2. Build preference form:
   - Location, budget, cuisine, min rating, extras, top_k
3. Display results:
   - Summary
   - Cards/list rows with name, cuisine, rating, estimated cost, explanation
4. UX states:
   - Loading while calling API/LLM
   - Empty matches message
   - Error message on failure
5. Wire UI to `/recommend` (or call the orchestration function directly for Streamlit-only demos).

### Exit criteria

- [x] User can submit prefs and see ranked recommendations
- [x] All required display fields from the problem statement are visible
- [x] Empty and error states are understandable

### Tests

- Manual UI walkthrough checklist
- Optional: component/smoke test if using a heavier frontend

### Deliverable

Demo flow: open UI → enter Bangalore prefs → see AI-ranked restaurants with explanations.

UI approach chosen: **simple web form** served by FastAPI at `/` (Platewise), calling `POST /recommend`.

```bash
python -m src.app
# open http://127.0.0.1:8000
```

---

## Phase 6 — Resilience, Evaluation & Polish

**Goal:** Make the system demo-reliable and maintainable.

### Tasks

1. **Fallbacks**
   - On LLM timeout/outage/parse failure: return filter-ranked top-K with a note that explanations are limited
2. **Observability**
   - Log candidate count, filter latency, LLM latency, parse success (no secrets)
3. **Config hardening**
   - Sensible defaults; fail fast on missing API key when LLM path is required
4. **Evaluation fixtures**
   - 5–10 preference scenarios with expected “must include / must exclude” checks on the filter layer
5. **README completion**
   - Setup, env vars, how to run API + UI, architecture pointer, sample screenshots optional
6. **Cleanup**
   - Remove dead scripts, ensure `docs/` links are consistent
7. **Optional stretch (only if time)**
   - Response cache for identical prefs
   - Cuisine/location autocomplete from catalog
   - Soft extras matching improvements

### Exit criteria

- [ ] LLM failure still returns useful deterministic recommendations
- [ ] Core unit/API tests pass
- [ ] README is enough for a new person to run the demo
- [ ] Docs (`problemStatement`, `architecture`, `implementation-plan`) stay aligned with what was built

### Tests

- Fallback path unit/API tests (mocked LLM errors)
- Regression suite on filter fixtures
- End-to-end manual demo script

### Deliverable

Stable v1 demo of the full product.

---

## Suggested Build Order (Week-Style Cadence)

| Window | Focus |
| --- | --- |
| Day 1 | Phase 0 + Phase 1 (setup + data) |
| Day 2 | Phase 2 (filtering) |
| Day 3 | Phase 3 (LLM rank/explain) |
| Day 4 | Phase 4 (API wiring) |
| Day 5 | Phase 5 (UI) |
| Day 6 | Phase 6 (fallback, tests, README polish) |

Adjust pacing if dataset quirks or LLM parsing take longer—Phases 1–3 are the highest risk.

---

## Definition of Done (Project v1)

The project is done when all of the following are true:

1. Real Zomato Hugging Face data is loaded and normalized  
2. User preferences drive deterministic filtering  
3. An LLM ranks a shortlist and explains each pick  
4. Results are shown via API and a simple UI  
5. Empty matches and LLM failures degrade gracefully  
6. Docs explain what was built and how to run it  

---

## Out of Scope for This Plan (Deferred)

Aligned with architecture non-goals:

- Live Zomato scraping / ordering / payments  
- User accounts and personal history  
- Fine-tuned custom ranking models  
- Production deployment (Docker/cloud) — optional follow-up after v1  

---

## Phase Checklist (Quick Tracker)

- [x] **Phase 0** — Setup  
- [x] **Phase 1** — Data ingestion  
- [x] **Phase 2** — Preferences & filtering  
- [x] **Phase 3** — LLM engine  
- [x] **Phase 4** — API orchestration  
- [x] **Phase 5** — UI  
- [ ] **Phase 6** — Resilience & polish  

---

## Traceability

| Problem-statement step | Implemented in |
| --- | --- |
| Data ingestion | Phase 1 |
| User input | Phases 2 & 5 |
| Integration layer (filter + prompt) | Phases 2 & 3 |
| Recommendation engine | Phase 3 |
| Output display | Phases 4 & 5 |
| Reliability / demo readiness | Phase 6 |
