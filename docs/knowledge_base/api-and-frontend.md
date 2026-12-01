# API Surface & Frontend Architecture

## 1. Backend REST API (`/api/v1`)

All routers are registered in `backend/app/api/v1/router.py` under `/api/v1`. Interactive OpenAPI docs are served at `/docs`.

### System & Reference Data
| Method & Path | Auth | Handler | Purpose |
|---|---|---|---|
| `GET /api/v1/health` | Public | `routes/system.py` | DB connectivity (`SELECT 1`), `environment`, `price_model_loaded`, `llm_configured` |
| `GET /api/v1/model-info` | Public | `routes/system.py` | Active price model metadata, split details, validation/test metrics, feature descriptions, caveat |
| `GET /api/v1/localities` | Public | `routes/meta.py` | All localities (optional `?city=` filter) |
| `GET /api/v1/meta/enums` | Public | `routes/meta.py` | All 13 enum label maps, `document_display_status`, `document_guidance`, `area_unit_sqft_factor`, `amenities` |

### Authentication & Current User
| Method & Path | Auth | Handler | Purpose |
|---|---|---|---|
| `POST /api/v1/auth/register` | Public | `routes/auth.py` | Register `buyer` or `seller` (`409` on duplicate email); returns `TokenResponse` |
| `POST /api/v1/auth/login` | Public | `routes/auth.py` | Password sign-in with per-(IP, email) failed-attempt rate limiting (`429`) |
| `GET /api/v1/users/me` | User | `routes/users.py` | Current user profile |
| `GET / PUT /api/v1/users/me/preferences` | User | `routes/users.py` | Get/save Advisor preferences (`UserPreference`) |
| `GET /users/me/favorites` | User | `routes/users.py` | List approved favourited properties |
| `PUT / DELETE /users/me/favorites/{id}` | User | `routes/users.py` | Add/remove favourite (`204`; `404` if not approved) |

### Listings, Documents & Images
| Method & Path | Auth | Handler | Purpose |
|---|---|---|---|
| `GET /api/v1/properties` | Optional | `routes/properties.py` | Search/filter/sort/paginate (`q`, `min_price`, `max_price`, `city`, `locality_id`, `property_type`, `land_classification`, `intended_land_use`, `layout_approval_status`, `conversion_status`, `road_access`, `has_document`, `min_area_sqft`, `max_area_sqft`, `is_synthetic`, `status` [admin], `mine` [owner], `sort`, `page`, `page_size` ≤ 50) |
| `GET /api/v1/properties/{id}` | Optional | `routes/properties.py` | Full `PropertyDetail` including documents, amenities, `data_warnings`, `risk_flags`, provenance |
| `POST /api/v1/properties` | Seller/Admin | `routes/properties.py` | Create listing (stored as `pending`) |
| `PATCH /api/v1/properties/{id}` | Owner/Admin | `routes/properties.py` | Update listing fields (non-admin edits reset status to `pending`) |
| `DELETE /api/v1/properties/{id}` | Owner/Admin | `routes/properties.py` | Soft-delete (`listing_status = "archived"`) |
| `PUT /api/v1/properties/{id}/documents` | Owner/Admin | `routes/properties.py` | Declare document availability |
| `POST /api/v1/properties/{id}/images` | Owner/Admin | `routes/properties.py` | Upload JPEG/PNG/WebP image (`<= 5 MB`, max `10` images) |
| `DELETE /api/v1/properties/{id}/images/{img_id}` | Owner/Admin | `routes/properties.py` | Delete uploaded image |

### Intelligence & Admin
| Method & Path | Auth | Handler | Purpose |
|---|---|---|---|
| `POST /api/v1/predictions/price` | Optional | `routes/predictions.py` | Price estimate by `property_id` or raw feature fields (`503` if model unavailable) |
| `POST /api/v1/recommendations` | Optional | `routes/recommendations.py` | Ranked `weighted-v1` results + exclusion counts + price checks; logs `RecommendationHistory` |
| `GET /api/v1/recommendations/config` | Public | `routes/recommendations.py` | Exposes weights, multipliers, and factor tables for UI transparency |
| `POST /api/v1/properties/compare` | Optional | `routes/recommendations.py` | Side-by-side comparison of 2–3 properties (optional preference match scoring) |
| `GET /api/v1/properties/{id}/similar` | Optional | `routes/recommendations.py` | Top-5 KNN similar approved listings |
| `POST /api/v1/ai/chat` | Optional | `routes/chat.py` | Grounded assistant (`mode: "llm" \| "basic_search"`), rate-limited (`429`) |
| `GET /api/v1/admin/properties` & `/pending` | Admin | `routes/admin.py` | Review queue filtered by `ListingStatus` |
| `POST /api/v1/admin/properties/{id}/{approve\|reject\|flag}` | Admin | `routes/admin.py` | Moderation action with optional/required `reason` |
| `POST /api/v1/admin/properties/{id}/documents/verification` | Admin | `routes/admin.py` | Update document verification status (`verified` blocked unless enabled) |
| `GET /api/v1/admin/stats` | Admin | `routes/admin.py` | Aggregate counts by status, type, city, synthetic/genuine origin, and user role |

---

## 2. Frontend Architecture (`frontend/src/`)

Built with **Next.js 14.2.35** (App Router), **React 18**, **TypeScript 5.9**, **Tailwind CSS 3.4**, **Leaflet / react-leaflet** (OpenStreetMap tiles), and **Recharts**.

### Pages (`frontend/src/app/`)

| Route | File | Purpose |
|---|---|---|
| `/` | `page.tsx` | Landing page: quick search hero, property categories, featured listings, how-it-works |
| `/properties` | `properties/page.tsx` | Explore page: filter sidebar (`FilterSidebar.tsx`), sorting, pagination, list/map toggle (`MapView.tsx`) |
| `/properties/[id]` | `properties/[id]/page.tsx` | Property detail: gallery, land/legal claims, `DocMeter.tsx`, `PropertyMap.tsx`, `PriceCard.tsx`, `risk_flags`, KNN similar listings, "Ask the assistant" deep links |
| `/advisor` | `advisor/page.tsx` | AI Advisor: preference form (persisted to localStorage and synced to `/users/me/preferences` when logged in), ranked `RecommendationCard.tsx` + `MatchDetails.tsx` + `MethodReport.tsx` |
| `/chat` | `chat/page.tsx` | Conversational assistant: sends message + last turns + saved Advisor preferences; renders `RichText.tsx` markdown links, property cards, tool badges, and mode indicator (`llm` vs. `basic_search`) |
| `/estimate` | `estimate/page.tsx` | Price estimate tool: estimate by listing or custom fields (`EstimateResult.tsx`, `ModelReport.tsx`) |
| `/compare` | `compare/page.tsx` | Side-by-side comparison of 2–3 properties from the compare tray with category-aware `₹/sq ft` warning |
| `/about` | `about/page.tsx` | Methodology page: data sources, document model, price model metrics, recommendation weights, disclaimers |
| `/favorites` | `favorites/page.tsx` | Authenticated buyer's saved favourites (wrapped in `RequireRole.tsx`) |
| `/login`, `/register` | `login/page.tsx`, `register/page.tsx` | JWT authentication forms |
| `/seller`, `/seller/new`, `/seller/[id]/edit` | `seller/...` | Seller dashboard (`ListingForm.tsx`, `PhotoManager.tsx`, document declarations, archive) |
| `/admin` | `admin/page.tsx` | Admin moderation queue (approve/reject/flag) and `StatsCharts.tsx` (Recharts) |

### Client State, API Client & Production Proxy

- **Global Contexts (`frontend/src/lib/providers.tsx`)**:
  - `AuthCtx` (`useAuth`): Loads JWT from `localStorage` (`propwise.token`), fetches `/users/me` on mount, exposes `login`, `register`, `logout`.
  - `CompareCtx` (`useCompare`): Manages up to `COMPARE_MAX = 3` listing IDs in `localStorage` (`propwise.compare`).
  - `MetaCtx` (`useMeta`, `label`): Fetches `/meta/enums` once on mount and provides consistent enum label resolution.
- **Typed API Client (`frontend/src/lib/api.ts`)**: Single module wrapping `fetch` against `NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`). Automatically attaches `Authorization: Bearer <token>`, clears stale tokens on `401`, and throws typed `ApiError`.
- **Same-Origin Production Proxy (`frontend/src/lib/proxy.ts`)**:
  - Exposed via Next.js route handlers `src/app/api/v1/[...path]/route.ts` and `src/app/media/[...path]/route.ts`.
  - When `NEXT_PUBLIC_API_BASE_URL=/` (used on Render), browser calls stay same-origin and Next.js forwards requests to `API_PROXY_URL` or `https://${API_HOST}`, forwarding `Authorization`, `Content-Type`, `Accept`, and `X-Forwarded-For` without needing cross-origin CORS.
- **Browser Security Headers (`frontend/next.config.mjs`)**: Sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy: camera=(), microphone=(), geolocation=()` on all routes (`/:path*`), with `poweredByHeader: false`.
