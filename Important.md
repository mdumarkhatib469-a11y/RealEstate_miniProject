# PropWise AI — Tech Stack

A concise reference of the technologies, libraries, and versions used in **PropWise AI** (`RealEstate_miniproj`).

## Frontend

- **Framework & Language:** Next.js `14.2.35` (App Router), React `18.3.1`, TypeScript `5.9.3` ([`frontend/package.json`](frontend/package.json))
- **Styling:** Tailwind CSS `3.4.19`, PostCSS `8.5.6`, Autoprefixer `10.4.22`, with the Urbanist font and custom theme tokens ([`frontend/tailwind.config.ts`](frontend/tailwind.config.ts))
- **Maps & Charts:** Leaflet `1.9.4` + `react-leaflet` `4.2.1` (OpenStreetMap tiles) for interactive property maps, and Recharts `2.15.4` for analytics/stats charts ([`frontend/package.json`](frontend/package.json))
- **API Proxying & Security:** Next.js catch-all routes forward `/api/v1/*` and `/media/*` to the FastAPI backend, with security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`) configured in [`frontend/next.config.mjs`](frontend/next.config.mjs)

## Backend

- **Framework & Server:** FastAPI `0.143.0` on Python `3.11+` (`3.11.9` in Render config) served by Uvicorn `0.54.0` ([`backend/requirements.txt`](backend/requirements.txt), [`backend/app/main.py`](backend/app/main.py))
- **Validation & Configuration:** Pydantic `2.14.1`, `pydantic-settings` `2.15.0`, `email-validator` `2.3.0`, and `python-multipart` `0.0.32` ([`backend/requirements.txt`](backend/requirements.txt), [`backend/app/core/config.py`](backend/app/core/config.py))
- **Authentication & Security:** Custom JWT authentication via `PyJWT` `2.15.1` (`HS256`) and password hashing via `bcrypt` `5.0.0`, with server-side role-based access control (`buyer`, `seller`, `admin`) ([`backend/requirements.txt`](backend/requirements.txt), [`backend/app/api/deps.py`](backend/app/api/deps.py))

## Database & Storage

- **ORM & Migrations:** SQLAlchemy `2.1.4` and Alembic `1.20.0` ([`backend/requirements.txt`](backend/requirements.txt), [`backend/app/models/__init__.py`](backend/app/models/__init__.py))
- **Databases:**
  - **PostgreSQL 16** (`postgres:16-alpine` via Docker Compose locally; managed Postgres 16 on Render) using `psycopg[binary]` `3.3.6` ([`docker-compose.yml`](docker-compose.yml), [`render.yaml`](render.yaml))
  - **SQLite** zero-install fallback (`backend/propwise.db`) for local development and fast testing ([`backend/app/core/config.py`](backend/app/core/config.py))
- **Photo Storage:** New uploads are normalized with Pillow and saved in `property_images.image_data` in the database (migration `0003`). `/media/properties/...` serves registered image records with a fallback for existing files under `backend/storage/properties`. Durable uploads require a persistent database. Illustrative demo photos are bundled in `frontend/public/demo-properties`.

## AI & Machine Learning

- **ML Stack:** `scikit-learn` `1.7.2`, `pandas` `2.3.3`, `numpy` `2.3.5`, `joblib` `1.5.2`, plus `matplotlib` `3.10.7` for training evaluation plots ([`backend/requirements.txt`](backend/requirements.txt), [`backend/requirements-dev.txt`](backend/requirements-dev.txt))
  - **Price Prediction:** `TransformedTargetRegressor` (log-price target) pipelines comparing baselines, Linear Regression, Random Forest, and Gradient Boosting ([`backend/app/ml/training.py`](backend/app/ml/training.py))
  - **Recommendations:** Rule-based hard-constraint filtering and configurable weighted scoring (`weighted-v1`), alongside `NearestNeighbors` (Euclidean KNN on standardized features) for similar properties ([`backend/app/ml/recommendation/knn.py`](backend/app/ml/recommendation/knn.py))
- **Conversational AI:** Anthropic Python SDK `1.15.0` behind a provider-neutral `LLMProvider` interface (`ClaudeProvider`, default model configured as `claude-opus-5-5`), with a rule-based **Basic search mode** fallback when `ANTHROPIC_API_KEY` is unset ([`backend/app/ai/provider.py`](backend/app/ai/provider.py), [`backend/app/core/config.py`](backend/app/core/config.py))

## Testing & Deployment

- **Backend Testing:** `pytest` `9.1.1` + `httpx` `0.28.1` ([`backend/requirements-dev.txt`](backend/requirements-dev.txt))
- **Frontend Testing & Linting:** Vitest `3.2.7` (unit tests), Playwright `1.56.1` (E2E browser tests), ESLint `8.57.1` (`eslint-config-next`) ([`frontend/package.json`](frontend/package.json))
- **Containerization & Hosting:** Docker Compose (local PostgreSQL) and Render Blueprint (`render.yaml` defining `propwise-db`, `propwise-api`, and `propwise-web` on Node `22.12.0` / Python `3.11.9`) ([`docker-compose.yml`](docker-compose.yml), [`render.yaml`](render.yaml))
