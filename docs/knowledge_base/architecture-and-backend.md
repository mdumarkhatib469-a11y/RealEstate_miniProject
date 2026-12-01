# Architecture, Backend & Data Model

## 1. Application Factory & Middleware (`backend/app/main.py`)

`create_app()` constructs the FastAPI application (`PropWise AI API`, version `0.1.0`) with:
- **CORS (`CORSMiddleware`)**: Configured from `settings.cors_origins` (`allow_credentials=False`, methods `GET, POST, PUT, PATCH, DELETE`, headers `Authorization, Content-Type`).
- **Uniform Error Handlers (`backend/app/core/errors.py`)**: Every error—`AppError`, `StarletteHTTPException`, `RequestValidationError` (422), and unhandled `Exception` (500)—is serialized into:
  ```json
  {"error": {"code": "...", "message": "...", "details": [{"field": "...", "issue": "..."}]}}
  ```
- **Security Headers Middleware**: Adds `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and `X-Frame-Options: DENY` to every API response.
- **API & Media Mounts**: Includes `api_router` at `/api/v1` and mounts local property photos at `/media/properties` from `<storage_dir>/properties`. Private document files are never served from `/media`.

---

## 2. Configuration (`backend/app/core/config.py`)

Settings are loaded via `pydantic-settings` (`Settings` class, cached via `@lru_cache get_settings()`) reading from `<repo>/.env` and `backend/.env`:

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | `development` | `development \| test \| production` |
| `DATABASE_URL` | `sqlite:///.../backend/propwise.db` | Auto-rewrites `postgres://` and `postgresql://` to `postgresql+psycopg://` |
| `JWT_SECRET` | `None` | In dev/test, generates a random per-process secret; in `production`, missing `JWT_SECRET` raises `RuntimeError` |
| `ACCESS_TOKEN_MINUTES` | `120` | JWT expiration window |
| `BCRYPT_ROUNDS` | `12` | Password hashing cost |
| `CORS_ORIGINS` | `["http://localhost:3000", "http://127.0.0.1:3000"]` | Accepts JSON list or comma-separated string |
| `STORAGE_DIR` | `backend/storage` | Local directory for property photos |
| `MAX_UPLOAD_MB` / `MAX_IMAGES_PER_PROPERTY` | `5` / `10` | Image upload limits |
| `DOCUMENT_VERIFICATION_PROCESS_ENABLED` | `False` | Blocks setting `verification_status = verified` when `False` |
| `PRICE_MODEL_DIR` | `ml/artifacts/price_model` | Directory holding `price_model.joblib` and `metadata.json` |
| `GEO_LAT_MIN/MAX`, `GEO_LNG_MIN/MAX` | `11.5–18.5`, `74.0–78.6` | Karnataka coordinate bounding box |
| `ANTHROPIC_API_KEY` (alias `LLM_API_KEY`) | `None` | Enables Claude assistant; omitted → Basic search mode |
| `LLM_MODEL` / `LLM_EFFORT` / `LLM_MAX_TOKENS` | `claude-opus-5-5` / `low` / `16000` | Claude Messages API parameters |
| `LLM_TIMEOUT_SECONDS` / `LLM_MAX_TOOL_ROUNDS` | `60.0` / `5` | LLM call timeout & max tool loops |
| `AI_RATE_LIMIT_PER_MINUTE` | `12` | Sliding-window limit per client on `/api/v1/ai/chat` |
| `LOGIN_FAILURES_PER_MINUTE` | `10` | Sliding-window limit per `(client_ip, email)` on `/api/v1/auth/login` |
| `TRUST_PROXY_HEADERS` | `False` | Reads `X-Forwarded-For` when `True` (enabled on Render) |

---

## 3. Database Schema (`backend/app/models/__init__.py`)

Portable SQLAlchemy 2.0 ORM definitions work identically on **SQLite** and **PostgreSQL 16**:
- **Money**: `Numeric(14, 2)` · **Area**: `Numeric(16, 4)` · **Coordinates**: `Numeric(9, 6)`
- **Enums**: Stored via `str_enum()` as `VARCHAR(40)` with `CHECK` constraints (`native_enum=False`) rather than Postgres native enum types.
- **Migrations**: Managed with Alembic (`backend/alembic/versions/0001_initial_schema.py`, `0002_listing_provenance.py`).

### Tables

| Table | Primary Key | Key Columns & Constraints |
|---|---|---|
| `users` | `UUID` | `name`, `email` (unique, indexed), `password_hash`, `auth_provider_id` (reserved for FUT-6), `role` (`UserRole`), `is_active`, `is_demo_account`, `created_at` |
| `localities` | `Integer` | `locality_name`, `city` (indexed), `district`, `state`, `center_lat`, `center_lng`, `coordinates_approximate`, `is_rural`; unique `(locality_name, city)` |
| `properties` | `UUID` | `owner_id` (FK `users`), `locality_id` (FK `localities`), `title`, `description`, 5 classification/approval enums, `asking_price_inr` (`> 0`), `area_value` (`> 0`), `area_unit`, `normalized_area_sqft` (`> 0`), `plot_width_ft`, `plot_length_ft`, `road_frontage_ft` (`NULL or > 0`), `road_access`, `is_corner_plot`, `general_address`, `latitude` (`[-90, 90]`), `longitude` (`[-180, 180]`), `coordinates_approximate`, `listing_status`, `review_reason`, `restriction_notes`, `additional_notes`, `relevant_authorities`, provenance (`is_synthetic`, `data_source`, `source_record_id`, `source_url`, `source_retrieved_on`, `last_verified_on`), timestamps. Composite index `ix_properties_status_type` |
| `property_images` | `Integer` | `property_id` (FK `properties`, cascade), `storage_path`, `content_type`, `ordering` |
| `property_documents` | `Integer` | `property_id` (FK `properties`, cascade), `document_type`, `availability`, `verification_status`, `storage_path`, `verification_notes`, `applicable_authority`; unique `(property_id, document_type)` |
| `amenities` | `Integer` | `code` (unique), `label`, `category` (`AmenityCategory`) |
| `property_amenities` | `(property_id, amenity_id)` | `approx_distance_km` (`Numeric(6, 2)`), `distance_is_synthetic` |
| `user_preferences` | `user_id` (PK & FK `users`) | `minimum_budget`, `maximum_budget`, JSON lists (`preferred_locality_ids`, `preferred_cities`, `preferred_property_types`), `objective`, `investment_horizon_years`, `other` (stores full Advisor `Preferences` JSON) |
| `favorites` | `(user_id, property_id)` | `created_at` |
| `recommendation_history` | `Integer` | `user_id` (nullable FK `users`), `session_ref`, `input_criteria` (JSON), `engine_version`, `result_property_ids` (JSON) |
| `model_metadata` | `Integer` | `model_name`, `model_version`, `training_date`, `dataset_version`, `feature_schema` (JSON), `evaluation_metrics` (JSON), `trained_on_synthetic`, `artifact_path`, `is_active` |

### Reference Data (`backend/app/services/reference_data.py`)
- **21 reference localities** in Dharwad district (`10` Hubballi, `11` Dharwad) plus **13 additional localities** created by `seed_db.py` from `real_listings_1acre_v1.csv` (34 total). Coordinates are hand-placed approximations (`coordinates_approximate=True`).
- **14 amenities** across 7 categories (`education`, `health`, `transport`, `utilities`, `shopping`, `agriculture`, `recreation`).

---

## 4. Domain Enums (`backend/app/models/enums.py`)

`GET /api/v1/meta/enums` serves every enum's value → display label mapping (`LABELS`) so frontend and backend share a single source of truth:

- `UserRole`: `buyer`, `seller`, `admin`
- `PropertyType`: `residential_plot`, `independent_house`, `agricultural_land`, `commercial_plot`, `commercial_building`
- `IntendedLandUse`: `residential`, `agricultural`, `commercial`, `mixed`, `unknown`
- `LandClassification`: `agricultural`, `non_agricultural_residential`, `non_agricultural_commercial`, `unknown`
- `ConversionStatus`: `converted_claimed`, `conversion_in_progress`, `not_converted`, `not_applicable`, `unknown`
- `LayoutApprovalStatus`: `approved_layout_claimed`, `unapproved_layout`, `not_applicable`, `unknown`
- `AreaUnit`: `sqft`, `sqm`, `gunta`, `acre`
- `RoadAccess`: `highway`, `main_road`, `paved_internal`, `unpaved`, `no_direct_access`, `unknown`
- `ListingStatus`: `pending`, `approved`, `rejected`, `flagged`, `archived`
- `DocumentType` (12): `rtc_pahani`, `mutation_record`, `encumbrance_certificate`, `khata`, `sale_deed`, `dc_conversion_order`, `layout_approval`, `building_plan_approval`, `commencement_certificate`, `completion_certificate`, `occupancy_certificate`, `rera_registration`
- `DocumentAvailability`: `provided`, `not_provided`, `not_applicable`, `unknown`
- `VerificationStatus`: `unverified`, `pending`, `verified`, `not_applicable`
- `AmenityCategory`: `education`, `health`, `transport`, `utilities`, `shopping`, `agriculture`, `recreation`

---

## 5. Core Domain Services

### Area Unit Conversion (`backend/app/services/area_units.py`)
All conversions use `Decimal` with `ROUND_HALF_UP` quantized to 4 decimal places (`0.0001`):
- `1 sqft` = `1` sq ft
- `1 sqm` = `10.7639104` sq ft
- `1 gunta` = `1089` sq ft (`40` guntas = `1` acre)
- `1 acre` = `43560` sq ft

### Document Applicability & Completeness (`backend/app/services/document_rules.py`)
1. **Applicable documents**:
   - Base for all types: `rtc_pahani`, `mutation_record`, `encumbrance_certificate`, `sale_deed`.
   - If not `agricultural_land`: adds `khata`, and adds `dc_conversion_order` unless `conversion_status == not_applicable`.
   - If plot (`residential_plot` or `commercial_plot`) and `layout_approval_status != not_applicable`: adds `layout_approval`.
   - If built (`independent_house` or `commercial_building`): adds `building_plan_approval`, `commencement_certificate`, `completion_certificate`, `occupancy_certificate`.
2. **Display status**: Collapses `(availability, verification_status)` into 6 labels (`not_applicable`, `unknown`, `not_provided`, `verified`, `verification_pending`, `provided_unverified`).
3. **Completeness score (`0..1`)**: Weighted ratio of applicable documents declared `provided`. Key documents (`rtc_pahani`, `encumbrance_certificate`, `sale_deed`, `dc_conversion_order`, `layout_approval`) carry weight `2`; others carry weight `1`.

### Listing Lifecycle, Validation & Visibility (`backend/app/services/property_service.py`)
- **Visibility**: Public callers see only `approved` listings; owners and admins see non-public listings. Unauthorized access to hidden listings returns `404` (`not_found`), not `403`.
- **Seller edits**: Sellers can only create/update/archive their own listings; editing a listing resets `listing_status` to `pending` for admin re-review.
- **Admin review**: `approve`, `reject`, `flag` (reason required for `reject` and `flag`).
- **Consistency warnings (`consistency_warnings`)**: Non-blocking flags for agricultural vs. non-agricultural contradictions, missing conversion status on non-farmland, `plot_width_ft × plot_length_ft` differing by `> 10%` from `normalized_area_sqft`, unknown road access, or missing/approximate coordinates.

### Authentication, Security & Rate Limiting
- **JWT (`backend/app/core/security.py`, `backend/app/api/deps.py`)**: HS256 tokens carry `sub` (user UUID), `iat`, `exp`, and `typ: "access"`. Role is **never** read from the token; `get_current_user_optional` queries `users` from the DB on every request and enforces `is_active`.
- **Self-registration**: `POST /api/v1/auth/register` only accepts `buyer` or `seller` roles; admins must be created via `backend/scripts/create_admin.py`.
- **Rate Limiting (`backend/app/ai/rate_limit.py`)**: Thread-safe in-memory 60-second sliding window (`deque` per key). Enforces `ai_rate_limit_per_minute` (12) on `/ai/chat` and `login_failures_per_minute` (10) on failed `/auth/login` attempts (returning `429 rate_limited`). Single-instance only.
- **Image Storage (`backend/app/services/storage.py`)**: Validates file size (`<= 5 MB`), non-empty bytes, and magic-byte signatures (`JPEG`, `PNG`, `WebP` via `RIFF...WEBP`). Saves under `properties/<property_id>/<uuid4>.<ext>`.
