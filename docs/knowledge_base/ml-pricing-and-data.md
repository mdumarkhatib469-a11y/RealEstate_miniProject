# Data Pipeline & ML Price Prediction

## 1. Datasets & Provenance (`data/`)

| Dataset | Rows | Provenance |
|---|---|---|
| `data/raw/synthetic_properties_v1.csv` | 306 | Generated deterministically by `backend/scripts/generate_synthetic_data.py --n 300 --seed 42` (300 base rows + 6 planted near-duplicates; plus planted dimension mismatches, price outliers, and missing road access). Uses multiplicative locality base rates × property/legal/road factors × area power + log-normal noise. |
| `data/raw/real_listings_1acre_v1.csv` | 22 | Built by `backend/scripts/build_real_listings.py` from real land/plot listings copied from public `1acre.in` pages on `2026-10-20` (`is_synthetic=false`, `data_source="1acre_public_listing"`, `source_url` & `source_retrieved_on` preserved). |
| `data/processed/clean_properties_v1.csv` | 303 | Output of `data_prep.py` cleaning (`288` synthetic + `15` real rows). |
| `data/training/price_training_v1.csv` | 303 | Training snapshot written by `scripts/train_price_model.py`. |

---

## 2. Cleaning & Anomaly Detection (`backend/app/ml/data_prep.py`)

`data_prep.py` merges both raw CSVs without silently dropping rows—every exclusion or flag is logged to `ml/reports/data_quality.md`.

### Cleaning Rules Applied (328 raw → 303 clean, 25 excluded, 53 flagged & kept)
1. **Schema & Enum Validation**: Verifies 19 `REQUIRED_COLUMNS` and checks all 7 enum columns; invalid values or non-positive prices/areas are excluded.
2. **Unit Normalization & Geo Bounds**: Converts `area_value` to `normalized_area_sqft`; coordinates outside Karnataka (`11.5–18.5° N`, `74.0–78.6° E`) are nulled.
3. **Listing Status Exclusion**: `rejected` and `archived` rows (`10` synthetic rows) are excluded.
4. **Near-Duplicate Grouping (`near_duplicate_groups`)**: Union-find over pairs matching `(locality, property_type)` with area and price within `2%` and haversine distance `<= 0.1 km`. Keeps one copy per group (`6` near-duplicates excluded; `dup_group_id` prevents leakage across splits).
5. **Price Outliers**: Compares `log(₹/sq ft)` against the median of similar listings (same locality + type, or same type if `< 3` rows):
   - Beyond `1.5 × IQR`: flagged and kept.
   - Beyond `EXTREME_RATIO = 5.0×` (above `5×` or below `1/5×`): excluded as typo-like (`2` synthetic + `7` real `1acre` farmland rows whose market prices are much higher than the synthetic generator's farmland rates).
6. **Consistency Checks**: Flags (and keeps) width × length mismatch `> 10%`, agricultural/conversion contradictions, and unknown road access.
7. **Planted Anomaly Audit**: `injected_anomaly` is never used during cleaning; afterwards it verifies detection (`3/3` dimension mismatches, `6/6` near-duplicates, `5/5` removed road access, `2/3` price outliers—the `3×` outlier is intentionally kept).

---

## 3. Feature Engineering (`backend/app/ml/features.py`)

The exact same `build_features()` function runs in both offline training (`training.py`) and online API inference (`pricing.py`):

| Group | Features (`14` total) | Handling |
|---|---|---|
| **Categorical (`6`)** | `city`, `locality`, `property_type`, `land_classification`, `conversion_status`, `layout_approval_status` | `OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=5)` |
| **Numeric (`5`)** | `log_area_sqft`, `road_access_ord` (`0`=`no_direct_access` .. `4`=`highway`; `unknown`→`NaN`), `road_frontage_ft`, `amenity_count`, `distance_to_centre_km` | `SimpleImputer(strategy="median")` → `StandardScaler()` |
| **Binary (`3`)** | `is_corner_plot`, `road_access_unknown`, `road_frontage_missing` | `passthrough` (`0.0` / `1.0`) |

---

## 4. Training, Selection & Evaluation (`backend/app/ml/training.py`)

- **Target**: `asking_price_inr` wrapped in `TransformedTargetRegressor(func=np.log, inverse_func=np.exp)`.
- **Leakage-Safe Split**: `GroupShuffleSplit` on `dup_group_id` (`70%` train = `211`, `15%` val = `46`, `15%` test = `46`).
- **Candidates**:
  1. `baseline_median`: `DummyRegressor(strategy="median")` on `log(price)`
  2. `baseline_locality_type_ppsf` (`backend/app/ml/baselines.py`): `area × median(₹/sq ft)` per `(locality, property_type)` (min group size `3`, fallback to type median, then overall median)
  3. `linear_regression`: `LinearRegression()` on log target
  4. `random_forest`: `RandomForestRegressor(n_estimators=300)` tuned via 5-fold `GroupKFold` grid search (`8` combos)
  5. `gradient_boosting`: `GradientBoostingRegressor(subsample=0.8)` tuned via 5-fold `GroupKFold` grid search (`8` combos)
- **Model Selection**: Lowest validation MAE (INR). Test set is evaluated **once** after selection.
- **Indicative Interval**: Empirical `10th–90th` percentile of validation log-residuals (`exp(q_lo)` to `exp(q_hi)`), giving a nominal `80%` prediction interval (`×0.79` to `×1.37` in the current artifact).

### Current Model Metrics (`ml/reports/model_evaluation.md`)
Active model version: `20261020-58e40f68-linear_regression` (trained `2026-10-20`, scikit-learn `1.7.2`):

| Split | Model | MAE | RMSE | R² | MAPE | Median APE |
|---|---|---|---|---|---|---|
| Validation (`n=46`) | Baseline: overall median | ₹37.27 lakh | ₹66.82 lakh | -0.079 | 81.7% | 46.4% |
| Validation (`n=46`) | Baseline: locality+type ₹/sq ft | ₹18.09 lakh | ₹40.30 lakh | 0.608 | 23.0% | 16.2% |
| Validation (`n=46`) | **Linear Regression (selected)** | **₹13.21 lakh** | **₹30.26 lakh** | **0.779** | **16.6%** | **13.4%** |
| Validation (`n=46`) | Gradient Boosting | ₹16.58 lakh | ₹40.64 lakh | 0.601 | 23.5% | 16.6% |
| Validation (`n=46`) | Random Forest | ₹19.67 lakh | ₹47.49 lakh | 0.455 | 29.4% | 21.5% |
| Test (`n=46`) | **Linear Regression** | **₹10.81 lakh** | **₹15.99 lakh** | **0.875** | **19.4%** | **13.2%** |

- **Why Linear Regression wins**: The synthetic generator multiplies a locality rate by type/conversion/layout/road factors and a power of area; taking `log(price)` turns multiplication into linear addition.
- **Interval coverage on test (`n=46`)**: `76.1%`.
- **Unseen-locality holdout (5-fold `GroupKFold` by locality)**: Linear Regression MAE `₹46.02 lakh` (`105.3%` MAPE) vs. locality+type baseline MAE `₹27.60 lakh` (`48.2%` MAPE), showing poor generalization to localities absent from training.
- **Top permutation importance features (test set)**: `log_area_sqft`, `conversion_status`, `property_type`, `locality`, `road_access_ord`.

---

## 5. Online Inference (`backend/app/ml/pricing.py` & `prediction_service.py`)

- **Strict Version Guard**: `_load()` checks `metadata["library_versions"]["scikit-learn"] == sklearn.__version__`. A mismatch or missing artifact raises `ModelUnavailable` → API returns `503 model_unavailable` rather than loading an incompatible pickle.
- **Rounding**: Predictions are rounded to nearest `₹1,000` (if `>= ₹10 lakh`) or `₹100`.
- **Comparables**: Returns up to 5 approved listings of the same `property_type` and `city` with area within `0.5×–2.0×`, sorted by same locality first, then closest `|log(area_ratio)|`.
- **Input Warnings (`input_warnings`)**: Warns when the model was trained on synthetic data, when a property type has `< 30` training examples, when `area` is outside the training min/max for that type, when `locality` was unseen in training, when `road_access` is `unknown`, when coordinates fell back to locality centre, or when the listing has a `source_record_id` (meaning it may have been in the training set).
