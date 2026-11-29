# Architecture — AI-Powered Restaurant Recommendation System

## 1. Purpose

This document defines the system architecture for the Zomato-inspired restaurant recommendation service. The system combines structured filtering over a real restaurant dataset with an LLM that ranks candidates and explains why each fit the user’s preferences.

Related context: [problemStatement.md](./problemStatement.md)

---

## 2. Architectural Style

**Hybrid pipeline + service-oriented layers**

| Concern | Approach |
| --- | --- |
| Data filtering | Deterministic, rule-based (fast, cheap, auditable) |
| Ranking & explanation | LLM reasoning over a shortlist of candidates |
| Presentation | Thin UI / API layer that renders structured recommendation results |

Core idea: **filter first, then reason**. The LLM never sees the full dataset—only a filtered shortlist—so latency, cost, and hallucination risk stay controlled.

---

## 3. High-Level Architecture

```text
┌─────────────────────────────────────────────────────────────────┐
│                        Presentation Layer                        │
│              (Web UI / CLI / API clients)                        │
└────────────────────────────┬────────────────────────────────────┘
                             │ User preferences + request
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                         API / App Layer                          │
│         Validate input → Orchestrate pipeline → Format output    │
└────────────────────────────┬────────────────────────────────────┘
                             │
          ┌──────────────────┼──────────────────┐
          ▼                  ▼                  ▼
┌──────────────────┐ ┌────────────────┐ ┌──────────────────────┐
│  Data Layer      │ │ Integration    │ │ Recommendation       │
│  Ingestion &     │ │ Layer          │ │ Engine (LLM)         │
│  Store           │ │ Filter + Prompt│ │ Rank + Explain       │
└────────┬─────────┘ └───────┬────────┘ └──────────┬───────────┘
         │                   │                     │
         ▼                   ▼                     ▼
┌──────────────────┐ ┌────────────────┐ ┌──────────────────────┐
│ Hugging Face     │ │ Candidate      │ │ LLM Provider         │
│ Zomato Dataset   │ │ Shortlist      │ │ (OpenAI / local /    │
│                  │ │ (JSON/records) │ │  other API)          │
└──────────────────┘ └────────────────┘ └──────────────────────┘
```

---

## 4. End-to-End Data Flow

```text
1. Startup / batch
   Hugging Face dataset
        → ingest & clean
        → normalize schema
        → local store (CSV / Parquet / in-memory DataFrame)

2. Request time
   User preferences
        → validate & normalize
        → filter restaurants (location, budget, cuisine, rating, extras)
        → build candidate shortlist (top N by rating/cost fit)
        → construct LLM prompt (system + user + candidates)
        → LLM ranks + explains
        → parse structured response
        → return top-K recommendations to UI
```

### Sequence (request path)

```text
Client                API                 Filter Service          Prompt Builder           LLM Client
  │                    │                        │                       │                      │
  │── preferences ────►│                        │                       │                      │
  │                    │── validated prefs ────►│                       │                      │
  │                    │                        │── shortlist ─────────►│                      │
  │                    │                        │                       │── prompt ───────────►│
  │                    │                        │                       │◄── ranked JSON ──────│
  │◄── recommendations │◄── parsed results ─────┴───────────────────────┴──────────────────────│
```

---

## 5. Component Breakdown

### 5.1 Data Ingestion Module

**Responsibility:** Load the Hugging Face Zomato dataset once (or on refresh), clean it, and expose a queryable restaurant catalog.

| Step | Detail |
| --- | --- |
| Source | `ManikaSaini/zomato-restaurant-recommendation` |
| Load | Hugging Face `datasets` library (or cached CSV/Parquet export) |
| Clean | Drop nulls/duplicates; normalize cuisine strings; parse cost/rating |
| Map | Project raw columns onto an internal restaurant schema |
| Persist | In-memory DataFrame for demos; optional Parquet/SQLite for reuse |

**Internal restaurant schema (canonical):**

| Field | Type | Notes |
| --- | --- | --- |
| `id` | string / int | Stable identifier |
| `name` | string | Restaurant name |
| `location` | string | City / locality |
| `cuisines` | list[string] | Normalized cuisine tags |
| `cost_for_two` | number | Numeric cost used for budget bucketing |
| `budget_band` | enum | `low` \| `medium` \| `high` (derived) |
| `rating` | float | Aggregate rating |
| `votes` | int \| null | Optional popularity signal |
| `attributes` | map / tags | e.g. family-friendly, delivery, quick service |

### 5.2 User Preference Model

**Responsibility:** Capture and validate what the user wants.

```text
UserPreferences
├── location: string          # required (e.g. "Bangalore")
├── budget: low|medium|high   # required
├── cuisine: string | null    # optional
├── min_rating: float         # default e.g. 3.5
├── extras: list[string]      # free-form tags / constraints
└── top_k: int                # how many recommendations to return
```

Validation rules:

- Reject empty location
- Clamp `min_rating` to a sensible range (e.g. 0–5)
- Normalize cuisine and extras to lowercase / aliases
- Cap `top_k` (e.g. max 10) to bound LLM cost

### 5.3 Integration Layer (Filter + Prompt)

**Responsibility:** Bridge structured data and the LLM.

#### A. Filter Service

Applies hard constraints before any LLM call:

1. Match `location` (exact or fuzzy / contains)
2. Match `budget_band`
3. Match cuisine if provided (substring / tag overlap)
4. Enforce `rating >= min_rating`
5. Soft-match `extras` against attribute tags when available
6. Sort remaining rows (rating desc, then cost fit)
7. Truncate to a **candidate shortlist** (e.g. 15–30 restaurants)

If the shortlist is empty → return a graceful “no matches” response without calling the LLM.

#### B. Prompt Builder

Builds a structured prompt from:

- System instructions (role, ranking criteria, output schema)
- User preferences (verbatim, normalized)
- Candidate restaurant records (compact JSON / table)

**Prompt design goals:**

- Instruct the model to **only** choose from the provided candidates
- Require ranked output with explanations
- Enforce a machine-parseable response format (JSON)

Example output contract expected from the LLM:

```json
{
  "summary": "Short overview of the suggestions",
  "recommendations": [
    {
      "id": "123",
      "name": "Restaurant Name",
      "rank": 1,
      "cuisine": "Italian",
      "rating": 4.5,
      "estimated_cost": "medium",
      "explanation": "Why this fits the user’s preferences"
    }
  ]
}
```

### 5.4 Recommendation Engine (LLM)

**Responsibility:** Rank the shortlist and generate human-like explanations.

| Concern | Design |
| --- | --- |
| Input | Prompt from Integration Layer |
| Model | Configurable (cloud API or local model) |
| Temperature | Low–moderate for more consistent ranking |
| Parsing | Strict JSON parse + schema validation |
| Fallback | If parse fails, retry once; else return filter-ranked list with a generic note |
| Safety | Never invent restaurants not in the shortlist |

Optional post-processing:

- Re-attach full metadata from the data store by `id`
- Deduplicate by name/location
- Ensure returned count ≤ `top_k`

### 5.5 Presentation / API Layer

**Responsibility:** Collect preferences, invoke the pipeline, and display results.

**Suggested API surface:**

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Liveness |
| `GET` | `/meta/cuisines` | Optional: list known cuisines/locations |
| `POST` | `/recommend` | Main recommendation endpoint |

`POST /recommend` request body mirrors `UserPreferences`.  
Response body mirrors the LLM JSON contract plus any server-added metadata (`request_id`, `candidate_count`, `model`).

**UI display fields (minimum):**

- Restaurant name  
- Cuisine  
- Rating  
- Estimated cost  
- AI-generated explanation  
- Optional short summary of all picks  

---

## 6. Suggested Repository Layout

```text
zomato-project/
├── docs/
│   ├── problemStatement.md
│   └── architecture.md
├── data/                      # cached/cleaned dataset artifacts
├── src/
│   ├── ingestion/
│   │   ├── load_dataset.py
│   │   └── preprocess.py
│   ├── models/
│   │   ├── preferences.py
│   │   └── restaurant.py
│   ├── filtering/
│   │   └── filter_service.py
│   ├── llm/
│   │   ├── prompt_builder.py
│   │   ├── client.py
│   │   └── parser.py
│   ├── api/
│   │   └── routes.py
│   └── app.py                 # composition / entrypoint
├── tests/
├── .env.example               # API keys, model name, shortlist size
├── requirements.txt
└── README.md
```

Exact framework choices (FastAPI vs Streamlit vs Flask) can vary; the module boundaries above should stay stable.

---

## 7. Technology Stack (Recommended)

| Layer | Option | Rationale |
| --- | --- | --- |
| Language | Python 3.10+ | Best fit for Hugging Face + LLM SDKs |
| Data | `datasets`, `pandas` / Polars | Dataset load + filtering |
| API | FastAPI | Typed request/response models |
| UI (optional) | Streamlit or simple React/HTML | Fast demo surface |
| LLM | OpenAI-compatible API or local model | Ranking + explanations |
| Config | Environment variables / `.env` | Keys, model, limits |
| Tests | `pytest` | Unit tests for filter + parser |

---

## 8. Cross-Cutting Concerns

### 8.1 Configuration

| Setting | Example | Purpose |
| --- | --- | --- |
| `LLM_API_KEY` | secret | Provider auth |
| `LLM_MODEL` | e.g. `gpt-4o-mini` | Model selection |
| `CANDIDATE_LIMIT` | `20` | Shortlist size before LLM |
| `DEFAULT_TOP_K` | `5` | Default recommendations returned |
| `DATA_CACHE_PATH` | `data/restaurants.parquet` | Avoid re-downloading |

### 8.2 Error Handling

| Case | Behavior |
| --- | --- |
| Invalid preferences | `400` with field-level errors |
| Empty filter results | `200` with empty list + helpful message |
| LLM timeout / outage | Fallback to deterministic top-K from shortlist |
| Malformed LLM JSON | One retry; then fallback |
| Dataset missing | Fail fast at startup with clear log |

### 8.3 Observability

- Log preference hash, candidate count, latency (filter vs LLM), and parse success
- Do not log raw API keys or full prompt dumps containing secrets
- Optional request IDs for tracing a single recommendation call

### 8.4 Security & Privacy

- Keep LLM API keys server-side only
- Treat free-text `extras` as untrusted input (length limits, sanitization)
- Do not send the entire dataset to the LLM

### 8.5 Performance

- Cache preprocessed dataset in memory after first load
- Keep shortlist small (tens of rows, not thousands)
- Prefer structured JSON responses to simplify parsing
- Optional: cache identical preference → recommendation results for a short TTL

---

## 9. Design Decisions

| Decision | Choice | Why |
| --- | --- | --- |
| Filter before LLM | Mandatory | Cost, speed, grounding |
| LLM for ranking + explanation | Yes | Personalized, human-readable rationale |
| Structured JSON from LLM | Required | Reliable UI rendering |
| Grounding to shortlist IDs | Required | Prevent invented restaurants |
| Deterministic fallback | Required | Resilience when LLM fails |
| Separate modules for ingest / filter / LLM / API | Required | Testability and clear ownership |

---

## 10. Non-Goals (Current Scope)

- Real-time live Zomato API scraping
- User accounts, order placement, or payments
- Collaborative filtering / user history models
- Multi-city geo-search beyond dataset location fields
- Fine-tuning a custom recommendation model

These can be future extensions without changing the core filter-then-LLM architecture.

---

## 11. Extension Points

| Extension | Hook |
| --- | --- |
| Embeddings retrieval | Replace or augment Filter Service with vector search over cuisine/description |
| Multi-turn chat | Add session memory before Prompt Builder |
| A/B ranking | Swap Recommendation Engine implementations behind one interface |
| Richer UI | Consume the same `/recommend` contract |
| Offline eval | Replay preference fixtures through Filter + Parser without calling LLM |

---

## 12. Summary

The system is a **layered recommendation pipeline**:

1. **Ingest** restaurant data into a normalized catalog  
2. **Collect** validated user preferences  
3. **Filter** to a grounded shortlist  
4. **Prompt** an LLM to rank and explain  
5. **Display** structured top recommendations  

Deterministic filtering owns relevance constraints; the LLM owns ranking narrative and personalization. That separation is the central architectural invariant of the project.
