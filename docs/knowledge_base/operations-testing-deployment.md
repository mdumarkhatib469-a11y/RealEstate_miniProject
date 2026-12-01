# Operations, Testing & Deployment

## 1. Local Development Setup

### Prerequisites
- **Python 3.11+** (tested on 3.11 and 3.13)
- **Node.js 20+** (tested on 22)
- **Optional**: Docker Desktop (for PostgreSQL 16; otherwise the backend uses local SQLite `backend/propwise.db`)

### Backend (SQLite default)
```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

cp ../.env.example ../.env         # optional for local dev; add ANTHROPIC_API_KEY to enable Claude mode
alembic upgrade head               # create database tables
python scripts/seed_db.py          # load 34 localities, 14 amenities, demo accounts, 306 synthetic + 22 real listings
uvicorn app.main:app --reload      # API at http://localhost:8000 (Swagger at /docs)
```

### Backend with PostgreSQL (`docker-compose.yml`)
```bash
docker compose up -d db
export DATABASE_URL="postgresql+psycopg://propwise:propwise@localhost:5432/propwise"
cd backend
alembic upgrade head
python scripts/seed_db.py
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
# Optional .env.local: NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 (default)
npm run dev                        # http://localhost:3000
```

### Seeded Demo Accounts (`backend/scripts/seed_db.py`)
Default password comes from `SEED_DEMO_PASSWORD` (default `DemoPass123`):
- **Admin**: `admin@demo.propwise.example`
- **Sellers**: `seller1@demo.propwise.example`, `seller2@demo.propwise.example`, `seller3@demo.propwise.example`
- **Buyer**: `buyer@demo.propwise.example`
- **Non-login import owner**: `public-listings-import@demo.propwise.example` (owns the 22 `1acre.in` listings; random unprinted password)

---

## 2. Operational & ML Scripts (`backend/scripts/`)

| Script | Command | What it does |
|---|---|---|
| `seed_db.py` | `python scripts/seed_db.py [--reset]` | Idempotently loads reference localities/amenities, demo users, 306 synthetic listings, and 22 real listings (`--reset` clears previously seeded listings first) |
| `create_admin.py` | `python scripts/create_admin.py --email you@example.com` | Creates a real administrator account (admins cannot self-register via `/auth/register`) |
| `generate_synthetic_data.py` | `python scripts/generate_synthetic_data.py --n 300 --seed 42` | Reproduces `data/raw/synthetic_properties_v1.csv` deterministically |
| `build_real_listings.py` | `python scripts/build_real_listings.py` | Rebuilds `data/raw/real_listings_1acre_v1.csv` from the transcribed `1acre.in` records (offline, no network needed) |
| `train_price_model.py` | `python scripts/train_price_model.py [--no-tune]` | Runs `data_prep` + `training`, saves `ml/artifacts/price_model/{price_model.joblib, metadata.json}`, writes `ml/reports/data_quality.md`, `ml/reports/model_evaluation.md`, and plots under `ml/reports/plots/` |
| `evaluate_recommender.py` | `python scripts/evaluate_recommender.py` | Runs 15 scripted scenarios against `weighted-v1` and KNN; writes `ml/reports/recommender_evaluation.{md,json}` |
| `render_start.sh` | `bash backend/scripts/render_start.sh` | Production entrypoint: `alembic upgrade head` → `python scripts/seed_db.py` → `uvicorn app.main:app --proxy-headers --forwarded-allow-ips='*'` |

> **Important**: `price_model.joblib` only loads under the `scikit-learn` version pinned in `backend/requirements.txt` (`1.7.2`). With a different version, `/api/v1/predictions/price` returns `503 model_unavailable` until retrained.

---

## 3. Automated Testing

### Backend (`backend/tests/` — 132 tests)
```bash
cd backend
pytest
# Or against PostgreSQL:
export TEST_DATABASE_URL="postgresql+psycopg://propwise:propwise@localhost:5432/propwise_test"
pytest
```
Covers: `test_auth.py`, `test_properties.py`, `test_admin.py`, `test_uploads.py`, `test_units_and_rules.py`, `test_risk_flags.py`, `test_seed_and_migrations.py`, `test_real_listings.py`, `test_price_model.py` (21 tests), `test_recommendations.py` (23 tests), `test_chat.py` (mocked provider, grounding, prompt-injection stripping, Basic mode fallback).

### Frontend Unit & E2E (`frontend/`)
```bash
cd frontend
npm run typecheck      # tsc --noEmit
npm run lint           # next lint
npm test               # vitest run (11 unit tests: format.test.ts, proxy.test.ts)

# Browser E2E (requires seeded backend on :8000 and built frontend `npm run build && npm start` on :3000):
npx playwright install chromium
npm run e2e            # 17 Playwright tests across browse, advisor, estimate, chat, workflow, mobile, demo
```

---

## 4. Deployment (`render.yaml` & `DEPLOY.md`)

`render.yaml` defines a free-tier Render Blueprint with 3 resources:
1. **`propwise-db`**: Managed PostgreSQL 16 (`propwise`).
2. **`propwise-api`**: Python `3.11.9` web service running `backend/scripts/render_start.sh`, health check `/api/v1/health`, `TRUST_PROXY_HEADERS=true`, auto-generated `JWT_SECRET` & `SEED_DEMO_PASSWORD`, optional `ANTHROPIC_API_KEY`.
3. **`propwise-web`**: Node `22.12.0` web service running `next start -p $PORT` with `NEXT_PUBLIC_API_BASE_URL=/` and `API_HOST` linked to `propwise-api`'s `RENDER_EXTERNAL_HOSTNAME` so all `/api/v1/*` and `/media/*` requests proxy same-origin.

### Known Free-Tier Operational Caveats
- **Cold starts**: Services sleep when idle (~1 minute wake-up); `proxy.ts` returns `502 backend_unreachable` with a clear retry message while waking.
- **Ephemeral disk**: Uploaded property images in `backend/storage/` are lost on service restart/redeploy.
- **In-memory rate limiting**: `rate_limit.py` applies per-process; multi-instance scaling would require a shared store (e.g., Redis).
- **Database expiry**: Render free-tier PostgreSQL expires after Render's free period.
