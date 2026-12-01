# Recommendation Engine, Risk Flags & AI Assistant

## 1. Explainable Recommendation Engine (`weighted-v1`)

Implemented in `backend/app/ml/recommendation/engine.py`, `config.py`, and `backend/app/services/recommendation_service.py`. It operates on plain `Candidate` dataclasses so it can be tested and evaluated without a database.

### Two-Stage Pipeline
1. **Stage 1 — Hard-Constraint Filtering (`exclusion_reason`)**:
   - `budget_strict=True`: excludes `price > max_budget` (or `price < min_budget`).
   - `budget_strict=False`: excludes only `price > max_budget × 1.10` (`BUDGET_OVERRUN = 0.10`).
   - `types_strict=True`: excludes non-matching `property_types`.
   - `location_strict=True`: excludes listings outside `locality_ids` and `cities`.
   - `area_strict=True`: excludes listings below `min_area_value` (converted to sq ft).
   - Excluded counts are aggregated by reason and returned so the user knows which strict rule to relax.
2. **Stage 2 — Weighted Scoring (`factor_scores`)**:
   $$\text{Score} = 100 \times \frac{\sum w_i \cdot s_i}{\sum w_i}, \qquad \text{Coverage} = \frac{\sum w_i \cdot \text{known}_i}{\sum w_i}$$
   Factors without a stated preference or marked `"not_important"` (`0.0`) are dropped and the remaining weights are renormalized.

| Factor | Default Weight | Scoring Logic (`s_i ∈ [0, 1]`) |
|---|---|---|
| `budget` | `30` | `60–100%` of `max_budget` → `1.0`; `< 60%` → `ratio / 0.60`; `100–110%` (non-strict) → linear decay `1 - (ratio - 1) / 0.10` |
| `location` | `25` | Preferred locality (or preferred city when no localities chosen) → `1.0`; preferred city (when specific localities chosen) → `0.7`; other city → `0.3` |
| `purpose` | `20` | `PURPOSE_BASE[objective][property_type]` (`0.05–1.0`) × `NON_PREFERRED_TYPE_MULT` (`0.5` if non-strict type mismatch) × `EXPECTED_CLASSIFICATION` multiplier (`0.6` mismatch, `0.8` unknown) × `CONVERSION_MULT` × `LAYOUT_MULT` (strict for `build_house`/`commercial_use`, mild for `long_term_investment`, skipped for `farming` and `agricultural_land`) |
| `connectivity` | `15` | `highway`: `1.0`, `main_road`: `0.85`, `paved_internal`: `0.65`, `unpaved`: `0.35`, `no_direct_access`: `0.0`, `unknown`: `0.0` (`known=0`) |
| `documentation` | `10` | `doc_completeness` (`0..1` weighted share of applicable documents declared `provided`); `known` is fraction of applicable docs not `unknown` |

- **Importance Multipliers (`IMPORTANCE`)**: `very_important: 2.0`, `important: 1.0`, `somewhat: 0.5`, `not_important: 0.0`.
- **Deterministic Tie-Breaking**: `(-score, -doc_completeness, price, str(id))`.
- **Explanations (`explain`)**: Top 2 strong factors (`score >= 0.5`), trade-offs (`score < 0.5` or below non-strict min area), missing-info warnings, and independent-verification prompts—all generated directly from the computed `Factor` numbers.
- **Recommender Evaluation (`ml/reports/recommender_evaluation.md`)**: Across 15 scripted scenarios on 275 synthetic listings, `0` constraint violations, `99%` pairwise agreement with rule-derived expectations, `100%` of available ideal listings in top 5 (vs `0%` cheapest-first, `13%` newest-first), and mean Kendall's $\tau = 0.94$ under $\pm 20\%$ random weight perturbations.

---

## 2. KNN Similar Properties (`backend/app/ml/recommendation/knn.py`)

Used **only** for `GET /api/v1/properties/{id}/similar` (never for Advisor recommendations, because KNN has no concept of hard constraints):
- Standardizes 6 numeric features (`log(price)`, `log(area_sqft)`, `latitude`, `longitude`, `ROAD_SCORE`, `doc_completeness`) via `StandardScaler` over the approved pool (listings with coordinates).
- Concatenates one-hot `property_type` (weighted `×3.0` so plots don't match farms) and one-hot `city`.
- Finds top `k=5` Euclidean nearest neighbours (`sklearn.neighbors.NearestNeighbors`) and emits checkable similarity bullets (`similarities()`).

---

## 3. Rule-Based Risk Flags (`backend/app/services/risk_flags.py`)

Screening prompts attached to `PropertyDetail.risk_flags`:
- `missing_key_documents` (`high`): Any applicable document in `KEY_DOCUMENTS` (`rtc_pahani`, `encumbrance_certificate`, `sale_deed`, `dc_conversion_order`, `layout_approval`) not declared `provided`.
- `conversion_not_established` (`high`): Non-agricultural property type with `agricultural` land classification or `not_converted` / `unknown` conversion status.
- `unapproved_layout` (`high`): `residential_plot` or `commercial_plot` with `unapproved_layout`.
- `no_road_access` (`high`) / `road_access_unknown` (`medium`).
- `price_below_model_range` (`medium`) / `price_above_model_range` (`low`): Asking price outside the M3 price model's `10th–90th` percentile interval (skipped if model unavailable).
- `no_location` (`low`): Missing latitude/longitude.

---

## 4. Conversational Assistant (`backend/app/ai/`)

```mermaid
flowchart LR
  U["User message + history (last 10) + Advisor preferences"] --> RL["Rate limiter (12/min)"]
  RL --> P{"ANTHROPIC_API_KEY set?"}
  P -- "Yes" --> LLM["ClaudeProvider (Messages API, tool loop ≤ 5 rounds)"]
  LLM -- "Tool calls" --> TOOLS["9 Pydantic-validated read-only tools (<listing_data> wrapped)"]
  TOOLS --> LLM
  LLM -- "Answer" --> CHK{"UUID grounding check: all cited IDs in ctx.seen?"}
  CHK -- "Pass" --> OUT["ChatResponse (mode: llm)"]
  CHK -- "Fail or ProviderError" --> BM["basic_mode.answer() (regex parser + same tools)"]
  P -- "No" --> BM --> OUT2["ChatResponse (mode: basic_search)"]
```

### Read-Only Tool Registry (`backend/app/ai/tools.py`)
All 9 tools validate inputs with Pydantic, enforce the caller's visibility (`ctx.user`), and serialize outputs inside `<listing_data tool="...">...</listing_data>` (stripping any seller-injected `<listing_data>` tags via `_clean()`):
1. `search_properties` — Filter/sort approved listings.
2. `get_property_details` — Full facts, land claims, documents, amenities, warnings, risk flags.
3. `recommend_properties` — Runs `recommendation_service.recommend`.
4. `predict_property_price` — Runs `prediction_service.estimate_price` (marks `ctx.used_model_estimate = True`).
5. `compare_properties` — Side-by-side comparison of 2–3 IDs (uses saved Advisor preferences if sent).
6. `explain_ranking` — Explains per-factor points and rank order for 1–3 IDs.
7. `get_document_information` — Document statuses for a listing, applicability by type, or official portal links (`Bhoomi`, `Kaveri`, `Karnataka RERA`, `HDMC`).
8. `get_location_summary` — Counts, median price, range, and median `₹/sq ft` for approved listings in a city/locality/type.
9. `explain_term` — Exact/word-boundary lookup against `backend/app/ai/glossary.py` (12 document terms + 11 real-estate/platform terms like `gunta`, `acre`, `guidance value`, `suitability score`, `price estimate`). Returns `found=false` for unapproved terms instead of guessing.

### Guardrails & Fallback (`orchestrator.py`, `basic_mode.py`, `provider.py`)
- **Provider Abstraction (`provider.py`)**: `LLMProvider` protocol (`ClaudeProvider` uses `client.beta.messages.create` with `server-side-fallback-2026-07-01` and `output_config={"effort": ...}`). Tests inject fakes via `set_provider_override()`.
- **Grounding Check (`grounded()`)**: Regex-extracts every UUID in the LLM reply and verifies every one exists in `ctx.seen` (IDs returned by tools in that turn). If any unknown UUID appears, the answer is replaced with `SAFE_ANSWER` + `basic_mode` output (`grounded=False`).
- **Basic Search Mode (`basic_mode.py`)**: Deterministic regex parser extracting Indian money (`lakh`, `lac`, `crore`, `k`, `₹`), areas (`acre`, `gunta`, `sqft`, `sqm`), cities/localities, property types, objectives, and UUIDs, routing directly to the same 9 tools (`explain_ranking`, `compare_properties`, `predict_property_price`, `get_document_information`, `get_location_summary`, `explain_term`, `recommend_properties`, `search_properties`).
