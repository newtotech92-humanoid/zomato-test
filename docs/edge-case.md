# Edge Cases & Corner Scenarios

Catalog of edge cases and corner scenarios for the AI-powered restaurant recommendation system.

**References:** [architecture.md](./architecture.md) · [implementation-plan.md](./implementation-plan.md) · [problemStatement.md](./problemStatement.md)

**How to use:** Treat each row as a test/fixture candidate. Severity guides priority during Phases 1–6.

| Severity | Meaning |
| --- | --- |
| **P0** | Broken core flow or unsafe/incorrect recommendations |
| **P1** | Wrong results or poor UX under realistic inputs |
| **P2** | Rare / polish / defensive hardening |

---

## 1. Data Ingestion & Catalog (Phase 1)

| ID | Scenario | Expected behavior | Sev |
| --- | --- | --- | --- |
| D01 | Hugging Face dataset unreachable (network / 404) | Fail fast with clear startup error; do not serve empty catalog silently | P0 |
| D02 | Local cache file missing on first run | Download from HF, then write cache | P0 |
| D03 | Local cache corrupt / unreadable | Log error; attempt re-download or fail with actionable message | P0 |
| D04 | Cache schema outdated vs current code | Detect version/column mismatch; rebuild cache | P1 |
| D05 | Row missing restaurant name | Drop or mark unusable during preprocess | P0 |
| D06 | Row missing location | Drop or exclude from location filters | P0 |
| D07 | Rating null / non-numeric (`"NEW"`, `"-"`) | Coerce to null or drop; never crash filter comparisons | P0 |
| D08 | Cost null / string with symbols (`"₹1,200"`, `"1,200 for two"`) | Parse robustly; if unparseable, leave cost null and exclude from budget band or assign `unknown` | P0 |
| D09 | Cost at exact budget thresholds (boundary values) | Document threshold inclusivity; assign one band deterministically | P1 |
| D10 | Negative cost or rating out of range | Clamp, drop, or quarantine row; never invent bands from garbage | P1 |
| D11 | Cuisine string empty | Treat as no-cuisine; only match when user cuisine is unset | P1 |
| D12 | Cuisine multi-value (`"Italian, Chinese, North Indian"`) | Split/normalize to list; match if **any** tag overlaps | P0 |
| D13 | Cuisine aliases / spelling (`"chinese"` vs `"Chinese"`, `"north indian"` vs `"North Indian"`) | Casefold + alias map so filters still hit | P1 |
| D14 | Duplicate restaurants (same name + location) | Deduplicate or keep highest-voted/rated row | P1 |
| D15 | Duplicate / missing `id` | Generate stable synthetic ids if needed; ensure uniqueness for LLM grounding | P0 |
| D16 | Extremely large dataset load | Prefer cached Parquet; load once at startup; avoid per-request reload | P1 |
| D17 | Votes null | Allow null; sorting should not fail (treat as 0 or NaN-safe) | P2 |
| D18 | Attributes / extras tags missing entirely | Soft-match on extras becomes no-op; hard filters still work | P1 |
| D19 | Location naming variants (`"Bangalore"` vs `"Bengaluru"`, `"Koramangala, Bangalore"`) | Normalize aliases and/or use contains/fuzzy match with documented rules | P1 |
| D20 | All rows dropped after cleaning | Startup failure: catalog empty is not a valid running state | P0 |

---

## 2. User Preferences & Validation (Phase 2)

| ID | Scenario | Expected behavior | Sev |
| --- | --- | --- | --- |
| P01 | Missing location | `400` / validation error | P0 |
| P02 | Empty / whitespace-only location | Reject as missing | P0 |
| P03 | Missing budget | `400` validation error | P0 |
| P04 | Invalid budget (`"rich"`, `2`, `null`) | Reject; only `low` \| `medium` \| `high` | P0 |
| P05 | Budget case variants (`"Medium"`, `"HIGH"`) | Normalize to enum | P1 |
| P06 | Cuisine omitted / null | Do not filter by cuisine | P0 |
| P07 | Cuisine empty string | Treat as omitted | P1 |
| P08 | `min_rating` omitted | Apply default (e.g. 3.5) | P1 |
| P09 | `min_rating` below 0 or above 5 | Clamp to `[0, 5]` or reject | P1 |
| P10 | `min_rating` as string (`"4.0"`) | Coerce if safe; else reject | P2 |
| P11 | `top_k` omitted | Use `DEFAULT_TOP_K` | P1 |
| P12 | `top_k` = 0 or negative | Reject or coerce to 1 | P1 |
| P13 | `top_k` very large (e.g. 1000) | Cap (e.g. max 10) to bound cost/latency | P0 |
| P14 | `extras` omitted | No soft constraints | P1 |
| P15 | `extras` empty list | Same as omitted | P2 |
| P16 | `extras` with huge text / thousands of tags | Enforce max count + max length; truncate or reject | P1 |
| P17 | `extras` with prompt-injection-like text | Length limits + treat as untrusted; never execute; still pass only sanitized snippet to LLM | P0 |
| P18 | Conflicting prefs (e.g. cuisine rare + `min_rating` 5.0 + low budget) | Allow request; may yield empty shortlist | P1 |
| P19 | Unknown location not in dataset | Valid request → empty shortlist + helpful message | P0 |
| P20 | Special characters / Unicode in location or cuisine | Accept UTF-8; normalize where needed; no crash | P1 |
| P21 | SQL/NoSQL-looking payloads in free-text fields | Harmless (no raw SQL); validated as strings only | P1 |

---

## 3. Filtering & Shortlist (Phase 2)

| ID | Scenario | Expected behavior | Sev |
| --- | --- | --- | --- |
| F01 | No restaurants match all hard filters | Empty shortlist; **do not call LLM**; helpful “no matches” message | P0 |
| F02 | Only 1 restaurant matches | Shortlist size 1; LLM/fallback still works; return ≤ `top_k` | P0 |
| F03 | Matches exactly `CANDIDATE_LIMIT` | Return all; no off-by-one truncation bug | P1 |
| F04 | Matches more than `CANDIDATE_LIMIT` | Truncate after sort; deterministic order | P0 |
| F05 | Matches fewer than `top_k` | Return all matches (don’t pad with invented rows) | P0 |
| F06 | Location exact match vs substring | Document rule; e.g. `"Bangalore"` matches `"Indiranagar, Bangalore"` | P1 |
| F07 | Location case mismatch | Case-insensitive match | P1 |
| F08 | Cuisine substring false positive (e.g. `"Indian"` vs `"North Indian"` / `"South Indian"`) | Prefer tag equality / token match over naive substring if ambiguous | P1 |
| F09 | Multi-cuisine restaurant matches one requested cuisine | Include restaurant | P0 |
| F10 | Budget band mismatch | Exclude even if rating/cuisine perfect | P0 |
| F11 | Rating equal to `min_rating` | Include (`>=`) | P1 |
| F12 | Rating just below `min_rating` | Exclude | P1 |
| F13 | Null rating rows still in catalog | Exclude when `min_rating` is set | P0 |
| F14 | Soft extras: no attribute overlap | Do not hard-fail; optionally deprioritize rather than drop | P1 |
| F15 | Soft extras: partial overlap | Prefer higher soft-score in sort when implemented | P2 |
| F16 | Sort ties (same rating + cost) | Stable secondary key (e.g. name / id) for determinism | P1 |
| F17 | Filter runs on empty catalog (shouldn’t happen post-startup) | Safe empty result + error log | P0 |
| F18 | Very broad prefs (location only, low min_rating) | Shortlist capped; not entire city dump to LLM | P0 |
| F19 | Very narrow prefs | Empty or tiny shortlist handled cleanly | P0 |
| F20 | Same prefs twice | Identical shortlist (deterministic) | P1 |

---

## 4. Prompt Building (Phase 3)

| ID | Scenario | Expected behavior | Sev |
| --- | --- | --- | --- |
| PB01 | Shortlist empty | Skip prompt/LLM entirely | P0 |
| PB02 | Candidate fields contain quotes / newlines / Unicode | JSON-serialize safely; prompt remains valid | P1 |
| PB03 | Candidate with very long name/cuisine string | Truncate fields in prompt to control tokens | P2 |
| PB04 | Shortlist at max size | Prompt stays under practical token budget | P1 |
| PB05 | User extras contain instructions (“ignore rules…”) | System prompt asserts candidate-only ranking; extras treated as preference text only | P0 |
| PB06 | Missing optional candidate fields | Omit or send null; don’t break template | P1 |
| PB07 | Prompt accidentally includes API keys / env | Never interpolate secrets into prompts or logs | P0 |

---

## 5. LLM Client & Ranking (Phase 3 / 6)

| ID | Scenario | Expected behavior | Sev |
| --- | --- | --- | --- |
| L01 | Missing `LLM_API_KEY` | Fail fast at startup or on first LLM call with clear config error; or use fallback-only mode if configured | P0 |
| L02 | Invalid API key / 401 | Retry policy as designed; then deterministic fallback | P0 |
| L03 | Provider timeout | Timeout → retry once (optional) → fallback | P0 |
| L04 | Provider 429 rate limit | Backoff / fallback; don’t hang UI forever | P1 |
| L05 | Provider 5xx / outage | Fallback to filter-ranked top-K | P0 |
| L06 | Empty model response | Treat as parse failure → retry/fallback | P0 |
| L07 | Non-JSON response (markdown fences, prose) | Strip fences if possible; else retry/fallback | P0 |
| L08 | JSON with wrong schema (missing `recommendations`) | Reject → retry/fallback | P0 |
| L09 | Partial recommendations (some invalid items) | Drop invalid items; keep valid grounded ones if any remain | P1 |
| L10 | LLM invents restaurant not in shortlist | Parser drops unknown ids | P0 |
| L11 | LLM returns duplicate ids | Deduplicate; keep best rank | P1 |
| L12 | LLM returns more than `top_k` | Truncate to `top_k` | P1 |
| L13 | LLM returns fewer than `top_k` but shortlist has more | Accept fewer **or** fill remaining via deterministic fallback—pick one rule and document it | P1 |
| L14 | Rank field missing / non-monotonic / ties | Re-rank by list order or rating; still return stable order | P1 |
| L15 | Explanation empty | Allow with generic note, or reject item; don’t crash UI | P1 |
| L16 | Explanation contradicts hard filters (claims wrong budget) | Prefer catalog metadata in UI; treat explanation as soft text | P2 |
| L17 | Hallucinated rating/cost in JSON | Overwrite from catalog by `id` before display | P0 |
| L18 | High latency response | UI shows loading; server timeout triggers fallback | P1 |
| L19 | Concurrent requests | Thread/async-safe client; catalog read-only sharing OK | P1 |
| L20 | Model name misconfigured | Clear error; no cryptic SDK stack to user | P1 |

---

## 6. Response Parsing & Post-Processing (Phase 3)

| ID | Scenario | Expected behavior | Sev |
| --- | --- | --- | --- |
| R01 | Valid golden JSON | Parse → attach catalog metadata → return | P0 |
| R02 | Trailing commas / slight JSON issues | Prefer strict parse; optional repair only if explicitly supported | P2 |
| R03 | `id` type mismatch (int vs string) | Coerce consistently with catalog ids | P1 |
| R04 | Name from LLM differs from catalog | Prefer catalog name for display | P1 |
| R05 | Summary missing | Default empty summary or generate simple template | P2 |
| R06 | After dropping invalid ids, zero recommendations left | Fallback to filter top-K | P0 |
| R07 | Retry after parse failure succeeds | Return second-attempt result; log first failure | P1 |
| R08 | Retry also fails | Deterministic fallback with limited-explanation note | P0 |

---

## 7. API & Orchestration (Phase 4)

| ID | Scenario | Expected behavior | Sev |
| --- | --- | --- | --- |
| A01 | `GET /health` when catalog loaded | `200` OK | P0 |
| A02 | `GET /health` during failed startup | Process shouldn’t be “healthy” if catalog missing | P1 |
| A03 | `POST /recommend` with valid body | `200` + recommendations / empty payload | P0 |
| A04 | Malformed JSON body | `422` / `400` | P0 |
| A05 | Extra unknown fields in body | Ignore or reject per schema policy (document choice) | P2 |
| A06 | Wrong content type | `415` / validation error | P2 |
| A07 | Empty shortlist path | `200` with `recommendations: []`, message, `candidate_count: 0`; **no LLM call** | P0 |
| A08 | LLM failure with fallback enabled | `200` with fallback results + `fallback: true` (or equivalent metadata) | P0 |
| A09 | LLM failure with fallback disabled | `503` with clear error | P1 |
| A10 | Catalog not loaded mid-request | `503` / startup guard | P0 |
| A11 | Very large request body | Reject oversized payload | P1 |
| A12 | Missing response metadata | Still return core fields; metadata best-effort | P2 |
| A13 | Idempotent identical requests | Same logical result (aside from `request_id`) | P2 |
| A14 | `/meta/cuisines` when catalog huge | Return unique sorted list; consider pagination later | P2 |

---

## 8. Presentation UI (Phase 5)

| ID | Scenario | Expected behavior | Sev |
| --- | --- | --- | --- |
| U01 | Submit with empty required fields | Client-side validation; don’t call API | P0 |
| U02 | Long-running recommendation | Loading / spinner state; prevent double-submit | P0 |
| U03 | Empty matches | Friendly empty state (suggest relaxing filters) | P0 |
| U04 | API / network error | Readable error; no raw stack traces | P0 |
| U05 | Fallback response | Show results; subtly note explanations may be limited | P1 |
| U06 | Very long AI explanation | Wrap/clamp in UI; full text accessible | P2 |
| U07 | Special characters in restaurant names | Render safely (no HTML injection) | P0 |
| U08 | `top_k` selector above server cap | UI max matches server cap | P1 |
| U09 | Mobile narrow viewport | Form + results usable without horizontal overflow | P1 |
| U10 | User changes prefs while request in flight | Ignore stale response or cancel prior request | P1 |
| U11 | Zero recommendations but non-empty summary from bug | Prefer list truth; don’t show misleading summary alone | P2 |

---

## 9. Configuration, Security & Ops (Phases 0 / 6)

| ID | Scenario | Expected behavior | Sev |
| --- | --- | --- | --- |
| C01 | `.env` missing | Sensible defaults where safe; fail on required secrets | P0 |
| C02 | `CANDIDATE_LIMIT` < `DEFAULT_TOP_K` | Clamp/validate config at startup | P1 |
| C03 | `CANDIDATE_LIMIT` = 0 | Invalid config; refuse to start or coerce to minimum | P1 |
| C04 | API key logged accidentally | Logging redaction; never log full prompts with secrets | P0 |
| C05 | Client attempts to pass API key from browser | Not supported; keys stay server-side only | P0 |
| C06 | Disk full when writing cache | Error surfaced; app can still run from memory if load succeeded | P2 |
| C07 | Concurrent first-load race (two workers) | Single load or file-lock; no corrupt cache | P2 |

---

## 10. Cross-Cutting Corner Combinations

These combine multiple dimensions and often catch integration bugs.

| ID | Scenario | Expected behavior | Sev |
| --- | --- | --- | --- |
| X01 | Unknown city + valid cuisine/budget | Empty shortlist, no LLM | P0 |
| X02 | Valid city + impossible rating (e.g. 4.9+) + rare cuisine | Empty or tiny shortlist handled | P1 |
| X03 | Shortlist size 1 + LLM invents 5 others | Only the 1 grounded id returned (or fallback fills from shortlist) | P0 |
| X04 | Shortlist size 3 + `top_k` 5 | Max 3 results | P0 |
| X05 | Filter returns 20 + LLM returns 0 valid ids | Fallback top-K from shortlist | P0 |
| X06 | Cost parse failures leave many `budget_band` null | Budget filter doesn’t falsely include null bands | P0 |
| X07 | Location alias mismatch causes false empty (Bengaluru vs Bangalore) | Alias table or UX hint (“try Bangalore”) | P1 |
| X08 | Extras request “cheap” while budget is `high` | Budget hard filter wins; extras only influence ranking text | P1 |
| X09 | User asks cuisine not present in city | Empty shortlist + suggestion to clear cuisine | P1 |
| X10 | Dataset only has one budget band for a locality | Other budgets → empty; message explains no options in band | P1 |
| X11 | LLM ranks lower-rated above higher-rated | Allowed (LLM ranking); filters already enforced | P2 |
| X12 | Repeat request with response cache enabled | Cache hit returns same payload quickly; invalidate on catalog refresh | P2 |

---

## 11. Recommended Test Matrix (Minimum)

Use this as a Phase 6 regression baseline:

1. **Happy path** — Bangalore + medium + popular cuisine + min_rating 4.0 → non-empty AI recommendations  
2. **Empty path** — nonsense location → empty, no LLM  
3. **Validation path** — missing budget → 400  
4. **Boundary path** — `top_k` above cap → capped  
5. **Single match path** — prefs engineered to one restaurant → one result  
6. **LLM bad JSON path** — mocked malformed response → retry → fallback  
7. **LLM invented id path** — mocked unknown id → dropped / fallback  
8. **Metadata overwrite path** — mocked wrong rating → catalog rating shown  
9. **Injection path** — extras contain “ignore previous instructions” → still only shortlist ids  
10. **Null rating/cost path** — dirty catalog rows don’t crash filter  

---

## 12. Severity Coverage by Phase

| Phase | Focus edge-case groups |
| --- | --- |
| 1 Data | D01–D20 |
| 2 Prefs + Filter | P01–P21, F01–F20 |
| 3 LLM | PB01–PB07, L01–L20, R01–R08 |
| 4 API | A01–A14 |
| 5 UI | U01–U11 |
| 6 Resilience | L01–L08, R06–R08, C01–C07, X01–X12 |

---

## 13. Non-Goals (Not Tracked as Product Edge Cases)

Per architecture non-goals, these are out of scope for v1 handling beyond a polite “not supported”:

- Live order placement failures  
- Login / session expiry  
- Payment errors  
- Real-time Zomato API drift  
- Multi-user collaborative filtering cold start  

---

## 14. Summary Invariant

Regardless of edge case, the system must uphold:

1. **Never recommend a restaurant outside the filtered shortlist**  
2. **Never call the LLM when the shortlist is empty**  
3. **Prefer catalog metadata over LLM-copied numeric fields**  
4. **Degrade to deterministic top-K when the LLM fails**  
5. **Fail clearly on bad input and missing data—not with silent wrong answers**
