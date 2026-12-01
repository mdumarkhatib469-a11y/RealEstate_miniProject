# PropWise AI — Project Knowledge Base

**PropWise AI** (*An Intelligent Real Estate Discovery, Price Prediction and Property Recommendation System Using AI and ML*) is an academic full-stack prototype scoped to **Hubballi–Dharwad, Dharwad District, Karnataka**.

It combines structured property discovery (with Indian land units and legal-document tracking), an explainable multi-factor recommendation engine (`weighted-v1`) + KNN similarity, a supervised ML asking-price estimator, and a grounded tool-calling AI assistant with a zero-key rule-based fallback.

---

## Knowledge Base Navigation

| Document | Covers |
|---|---|
| [Architecture, Backend & Data Model](./architecture-and-backend.md) | FastAPI app structure, settings, SQLAlchemy 2.0 schema (10 tables), 13 domain enums, Indian area-unit math, 12 document types & completeness scoring, RBAC/JWT auth, image storage, error envelope, rate limiting |
| [API Surface & Frontend Architecture](./api-and-frontend.md) | All `/api/v1` endpoints, Next.js 14 App Router pages & components, `api.ts` typed client, `Providers` contexts, production same-origin proxy (`proxy.ts`), security headers |
| [Data Pipeline & ML Price Prediction](./ml-pricing-and-data.md) | Synthetic + 1acre real dataset mix, cleaning & anomaly rules (`data_prep.py`), 14-feature pipeline (`features.py`), model selection & evaluation (`training.py`), actual metrics, inference & warnings |
| [Recommendation Engine, Risk Flags & AI Assistant](./recommendations-and-ai.md) | `weighted-v1` two-stage ranking, hard constraints, 5 weighted factors, KNN similarity, rule-based `risk_flags`, LLM orchestrator with 9 read-only tools, `<listing_data>` isolation, UUID grounding, Basic search mode |
| [Operations, Testing & Deployment](./operations-testing-deployment.md) | Local SQLite & Docker PostgreSQL setup, seeding & scripts, ML retraining & recommender evaluation, backend & frontend test suites, Render Blueprint deployment |

---

## System Architecture at a Glance

```mermaid
flowchart TB
  subgraph FE["Frontend — Next.js 14 (App Router, TypeScript, Tailwind)"]
    UI["Explore / Map · Details · Advisor · Assistant · Price Estimate · Compare · Seller · Admin · Methodology"]
    CLIENT["src/lib/api.ts + Providers (Auth / Meta / Compare)"]
    PROXY["Same-origin proxy (/api/v1/*, /media/*) in production"]
  end

  subgraph BE["Backend — FastAPI (Python 3.11+)"]
    API["/api/v1/* routers (auth, users, meta, properties, admin, recommendations, predictions, ai, system)"]
    SVC["Services (property, document_rules, area_units, geo, risk_flags, storage)"]
    REC["Recommender (weighted-v1 + KNN)"]
    ML["Price Model (joblib sklearn Pipeline)"]
    AI["AI Orchestrator (ClaudeProvider / basic_mode + 9 read-only tools)"]
  end

  subgraph DATA["Persistence & Artifacts"]
    DB[("SQLite (dev/test) or PostgreSQL 16")]
    FS[("Local disk: backend/storage/properties/")]
    ART[("ml/artifacts/price_model/ (price_model.joblib + metadata.json)")]
  end

  UI --> CLIENT
  CLIENT -- "Local: NEXT_PUBLIC_API_BASE_URL" --> API
  CLIENT -- "Prod (Render): same-origin" --> PROXY --> API
  API --> SVC --> DB
  SVC --> FS
  API --> REC --> DB
  API --> ML --> ART
  API --> AI --> SVC
  AI --> REC
  AI --> ML
```

---

## Repository Map

| Path | Purpose |
|---|---|
| `backend/app/` | FastAPI application (`main.py`), core config/auth/errors (`core/`), DB session/base (`db/`), ORM (`models/`), Pydantic schemas (`schemas/`), business logic (`services/`), ML pipelines (`ml/`), AI assistant (`ai/`), REST routers (`api/v1/routes/`) |
| `backend/alembic/` | Alembic schema migrations (`0001_initial_schema.py`, `0002_listing_provenance.py`) |
| `backend/scripts/` | CLI utilities: `generate_synthetic_data.py`, `build_real_listings.py`, `seed_db.py`, `train_price_model.py`, `evaluate_recommender.py`, `create_admin.py`, `render_start.sh` |
| `backend/tests/` | 132 automated pytest tests covering auth, properties, uploads, units/rules, risk flags, ML pricing, recommendations, real listings, admin, chat |
| `frontend/src/` | Next.js 14 App Router pages (`app/`), reusable components (`components/`), typed client/contexts/formatters/proxy (`lib/`) |
| `frontend/e2e/` | Playwright browser test suites (`browse.spec.ts`, `advisor.spec.ts`, `estimate.spec.ts`, `chat.spec.ts`, `workflow.spec.ts`, `mobile.spec.ts`, `demo.spec.ts`) |
| `data/` | `raw/` (`synthetic_properties_v1.csv`, `real_listings_1acre_v1.csv`), `processed/` (`clean_properties_v1.csv`), `training/` (`price_training_v1.csv`) |
| `ml/` | Saved model artifact (`artifacts/price_model/`) and generated evaluation reports + plots (`reports/`) |
| `docs/` | Technical blueprint (`BLUEPRINT.md`), checklist (`REQUIREMENTS_CHECKLIST.md`), data dictionary (`data_dictionary.md`), API examples (`api.md`), milestone summaries (`milestones/`), academic report material (`report/`), and this knowledge base (`knowledge_base/`) |
| `render.yaml`, `docker-compose.yml` | Render Blueprint (`propwise-db`, `propwise-api`, `propwise-web`) and local Postgres 16 Compose definition |

---

## Core Design Invariants & Data Honesty Rules

1. **Separated Land Semantics**: `property_type`, `intended_land_use`, `land_classification`, `conversion_status`, `layout_approval_status`, and per-document statuses are modelled as distinct fields—never collapsed into one label.
2. **Unverified Declarations Only**: Document availability (`provided`, `not_provided`, `not_applicable`, `unknown`) is separate from `verification_status`. `document_verification_process_enabled` defaults to `False`, blocking `"verified"` status across the platform.
3. **Synthetic vs. Real Provenance**: Every listing carries `is_synthetic` and `data_source`. Of the seeded rows, 306 are synthetic (`synthetic_generator_v1`, seed 42) and 22 are real land/plot listings copied from public `1acre.in` pages (`1acre_public_listing`, with `source_url` and `source_retrieved_on`, owned by a non-login import account).
4. **Canonical Decimal Units**: Prices (`Numeric(14, 2)`) and areas (`Numeric(16, 4)`) use `Decimal` arithmetic. All areas convert to `normalized_area_sqft` while preserving the seller's original `area_value` and `area_unit`.
5. **Grounded Assistant**: Chat answers may only cite listing UUIDs returned by read-only tools in that turn (`grounded()` check). Tool output is wrapped in `<listing_data>` tags to resist prompt injection, and any LLM failure falls back to rule-based **Basic search mode**.
6. **Soft Delete & Hidden Listings**: Deleting a listing archives it (`listing_status = "archived"`). Unapproved/hidden listings return HTTP `404` (not `403`) to unauthorized callers so hidden records are never leaked.

---

## Related Existing Documentation

- [Technical Blueprint](../BLUEPRINT.md) — Original pre-implementation architecture & design specification
- [Requirements Checklist](../REQUIREMENTS_CHECKLIST.md) — Milestone-by-milestone completion matrix (M1–M6)
- [Data Dictionary](../data_dictionary.md) — Detailed CSV & schema column definitions
- [API Reference Examples](../api.md) — Request/response payloads per endpoint
- [Limitations](../report/limitations.md) & [Viva Q&A](../report/viva_qa.md) — Academic defense & prototype caveats
