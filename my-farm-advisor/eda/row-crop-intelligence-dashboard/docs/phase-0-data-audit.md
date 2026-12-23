# Phase 0 Data Audit — Row Crop Intelligence Dashboard

**Status:** Phase 0 complete (read-only audit). No dashboard code was written and nothing was committed.
**Audit date:** 20 December 2026
**Repository branch:** `assignment-4` (from `assignment-3` at `6543673`)
**Scope:** Crop/farm records and available geospatial data for the six farms over 2022–2026, respecting each farm's management period, with the `Planting dates.xlsx` workbook treated as the authoritative farming record.

This report records what exists, what is usable without qualification, what is usable only with explicit flags/caveats, and what must not be calculated. Recommendations that require owner sign-off before Phase 1 are collected in [Section 9](#9-recommendations-and-decisions-requested).

---

## 1. Executive summary

- **Authoritative farming history is sufficient to build an accurate field-year/rotation spine.** The workbook yields **164 managed physical field-years** across 2022–2026 after applying management periods, using historical split-paddock geometries for 2022–2024, and deduplicating merged-entity child rows for 2025–2026. This comprises **149 sown-crop field-years** and **15 pasture field-years** (10 established pasture, 5 sown pasture).
- **Hectares reconcile and are counted once.** Managed area is 1,994.9 ha (2022 and 2023, 33 units), 2,644.3 ha (2024, 35 units), 2,972.4 ha (2025, 33 units) and 2,063.4 ha (2026, 30 units; Rio excluded). Areas are computed from measured geometry in EPSG:3577; the historical shapefile `area` text attribute is unreliable.
- **Sentinel-2 coverage is good at field-year level but sparse inside 30-day DAS windows.** All 164 managed field-years have 10–16 base-valid observations across April–November 2022–2026. However, only 8.7–32.9% of sown-crop field-years have ≥3 HVVI-eligible observations inside any given 30-day DAS band.
- **Recommended feasible HVVI windows:** **three 60-day DAS bands (0–59, 60–119, 120–179)**, each requiring **≥3 valid HVVI observations per field-year**, with median + IQR primary and mean + SD supplementary. Field-years/windows with 1–2 observations must be flagged `insufficient_observations`, not calculated. Do **not** produce HVVI at ≥180 DAS. Keep 30-day DAS only as an optional drilldown/exploratory view where observation count is shown explicitly.
- **All pasture is excluded from DAS-based HVVI.** Established pasture stays as `Pasture – Annual Pasture`, has null sowing date with status `sowing_date_not_applicable_established_pasture`, and remains visible in calendar NDVI context. Season-long calendar-window spatial HVVI is feasible for established pasture (14–16 valid observations per field-year) **only as a separate, clearly labelled view**; monthly pasture HVVI is not feasible (0/80 field-year-months have ≥3 observations).
- **Environmental layers are usable only as coarse screening context.** Weather is farm-level SILO daily data for 2022–2026 only (no long-term baseline). Soil is SLGA/ASF rasters (not ANSIS site/profile records). Terrain is Copernicus GLO-30 DSM with coarse-coverage/DSM-fallback warnings on all 33 fields (not an ELVIS bare-earth DTM). None should be over-interpreted.
- **Sparse crops must be descriptive only.** Barley (7 field-years), Narrow Leaf Lupin (7), and Faba Bean (3, all 2026) have too few field-years for cross-crop ranking or inference.
- **No yield, input, financial or observed phenology data were found** in the audited runtime. The dashboard can cover farming history plus EO/environmental context, not yield gaps or profitability unless additional data is supplied.

Supporting audit tables are in `docs/tables/`; all are linked in [Appendix A](#appendix-a-supporting-audit-tables).

---

## 2. Authoritative inputs and source inventory

### 2.1 Farming record workbook

Input: `/tmp/opencode/uploads/7f7d88cf-b07d-4537-9f34-79aecbe4ff2d/Planting dates.xlsx` (farmer-supplied, authoritative for crop, variety and sowing date).

- Contains **6 farms**, **3 zones**, **36 paddock series** and **180 field-year cells** (2022–2026 × 36).
- Zones: **Harden** (Kanoona), **Trungley Hall** (Caroleese, Tullokan / Dalkeith), **Lease country** (Brentwood, Rio, Woodlands).
- The 36 paddock series consist of the 33 current runtime paddocks plus the three historical split child names (`Copperbella Creek`, `Hayshed`, `House`).
- Every managed non-pasture record has a crop, variety and sowing date. Sowing dates range **2022-03-12 to 2026-05-13**. There are no blank crop or blank sowing-date rows inside management scope except established pasture (sowing date not applicable).
- 10 field-year cells are outside management scope and blank in the workbook (Brentwood 2022–2023; Woodlands 2022–2024; Rio 2026). These are excluded, not treated as missing data.
- Canonical pasture label for crop history: **`Pasture – Annual Pasture`** (workbook crop `Pasture`, variety `Annual Pasture`).

### 2.2 Management periods and scope

| Farm | Zone | Managed years | Current runtime fields | 2025/26 measured area (ha) | Notes |
|---|---|---|---:|---:|---|
| Kanoona | Harden | 2022–2026 | 16 | 386.2 | 19 workbook units in 2022–2024 include 3 split pairs and 3 child names; 16 merged units in 2025–2026 |
| Caroleese | Trungley Hall | 2022–2026 | 5 | 351.6 | All years |
| Tullokan / Dalkeith | Trungley Hall | 2022–2026 | 6 | 349.5 | All years |
| Brentwood | Lease country | 2024–2026 | 2 | 649.4 | 2022–2023 out of scope |
| Woodlands | Lease country | 2025–2026 | 1 | 326.8 | 2022–2024 out of scope |
| Rio | Lease country | 2022–2025 | 3 | 909.0 | 2026 out of scope; included in 2022–2025 totals |

Managed physical field-years by farm/year are tabulated in [phase0_management_scope_by_farm_year.csv](tables/phase0_management_scope_by_farm_year.csv). After excluding 10 out-of-management cells and 6 duplicate merged-child rows (2025–2026), **164 physical field-years** remain.

### 2.3 Source inventory

| Source | Location / coverage | Granularity / period | Audit verdict / limitation |
|---|---|---|---|
| Planting workbook | Farmer upload | Paddock × year × crop/variety/sowing date; 2022–2026 | Authoritative crop record; 36 paddock series, 180 field-year cells |
| Current field boundaries | Runtime `growers/au-grain-grower/farms/<farm>/boundary/field_boundaries.geojson` | 33 current fields, EPSG:4326; all valid, no material overlap | Used for 2025–2026 geometry; reprojected to EPSG:3577 for areas |
| Historical boundaries | Assignment 2 shapefiles `/tmp/opencode/au_shp_2022`–`au_shp_2025` | 33 fields (2022, 2023), 35 (2024), 32 (2025) | Used for 2022–2024 physical units; 2025 shapefile omits Pump Lane, so runtime geometry is used for 2025–2026 |
| Sentinel-2 L2A NDVI | Runtime per-field manifests and clipped rasters | 10 m-class NDVI (`EPSG:4326`, res ~0.0001036°), SCL 20 m; Apr–Nov 2022–2026 | 2,615 runtime field-scene records audited; exact-polygon stats; 2,611 managed physical field-scene records |
| Daily weather | Runtime `farms/*/derived/tables/weather_daily.csv`, cached SILO | One 0.05° point per farm, daily 2022-01-01–2026-11-30 (1,795 rows/farm) | Complete, no nulls; farm-level only, no long-term normals baseline |
| Soil | Runtime `farms/<farm>/derived/tables/slga_asf_property_stats.csv` and per-field rasters | **SLGA/ASF**, 7 properties × 5 depths, ~90 m | Complete for 33 fields; **not ANSIS site/profile records**; coarse screening only |
| Terrain | Runtime per-field DEM derivatives and summaries | **Copernicus GLO-30 DSM**, nominal 30 m; derivative EPSG:32755 ≈27.95 m | **DSM not bare-earth DTM**; all 33 fields carry DSM-fallback and coarse-coverage warnings; conditioning skipped |
| Yield / operations / economics | Not present in audited runtime | — | No yield, input, cost/revenue or observed stage data found |

---

## 3. Farming history, boundary reconciliation and data quality

### 3.1 Managed crop history

The 164 managed physical field-years break down as follows (sown crop plus pasture):

| Crop | 2022 | 2023 | 2024 | 2025 | 2026 | Total |
|---|---:|---:|---:|---:|---:|---:|
| Wheat | 12 | 10 | 23 | 12 | 16 | **73** |
| Canola | 10 | 16 | 7 | 16 | 10 | **59** |
| Barley | 0 | 3 | 1 | 3 | 0 | **7** |
| Narrow Leaf Lupin | 3 | 0 | 3 | 1 | 0 | **7** |
| Faba Bean | 0 | 0 | 0 | 0 | 3 | **3** |
| Pasture – Annual Pasture | 8 | 4 | 1 | 1 | 1 | **15** |
| **Total** | **33** | **33** | **35** | **33** | **30** | **164** |

The full row-level record, including canonical crop label, area, boundary source, sowing-date status and HVVI eligibility, is in [phase0_managed_crop_history.csv](tables/phase0_managed_crop_history.csv). The audit of all 180 workbook cells, including out-of-scope and duplicate rows, is in [phase0_workbook_records_all.csv](tables/phase0_workbook_records_all.csv).

### 3.2 Paddock merges and area accounting (no double counting, no dropped area)

Three Kanoona paddock families were separate in 2022–2024 and merged in 2025–2026:

| Family | 2022–2024 separate parts (ha) | 2022–2024 sum (ha) | 2025–2026 merged runtime geometry (ha) | Difference |
|---|---:|---:|---:|---:|
| Copperbella + Copperbella Creek | 13.59 + 15.79 | 29.38 | 30.34 | +0.97 ha (+3.29%) |
| Lane Lucerne + Hayshed | 26.19 + 5.81 | 32.00 | 32.01 | +0.01 ha (+0.04%) |
| Oat Paddock + House | 12.73 + 7.30 | 20.03 | 20.31 | +0.28 ha (+1.38%) |

Rules applied for the audit and recommended for Phase 1:

- **2022–2024:** treat each separate paddock as its own physical unit, with historical child geometry from the session shapefiles. Mask split-child Sentinel rasters using the child geometry against the parent's runtime raster (the source rasters were clipped to the merged/current paddock).
- **2025–2026:** count each merged entity once using the merged runtime geometry and the parent row's crop/sowing/variety. The workbook repeats identical crop, variety and sowing date on child rows `Copperbella Creek`, `Hayshed` and `House`; those 6 child rows are verified duplicates of the parent and are not separate field-years.
- **Do not use the shapefile `area` text attribute.** On the AU shapefiles it understates measured EPSG:3577 geometry by 66.4–66.9 ha across the collection and has a single-field absolute discrepancy up to 92.12 ha. See [phase0_boundary_area_reconciliation.csv](tables/phase0_boundary_area_reconciliation.csv).
- **2025 shapefile issue:** it contains 32 fields and omits `Pump Lane` (6.98 ha); use the current runtime boundary (33 fields) for 2025 and 2026. 2026 boundaries are unchanged from 2025.
- All 33 runtime geometries are valid in EPSG:4326; shared-edge sliver overlaps are negligible (<0.00000017 deg² maximum pair overlap), so no material area double count exists in current boundaries.

Measured managed area by year (EPSG:3577 geometry, after management-scope and merge rules):

| Year | Managed farms | Physical units | Managed area (ha) |
|---|---|---:|---:|
| 2022 | Kanoona, Caroleese, Tullokan / Dalkeith, Rio | 33 | 1,994.9 |
| 2023 | Kanoona, Caroleese, Tullokan / Dalkeith, Rio | 33 | 1,994.9 |
| 2024 | + Brentwood | 35 | 2,644.3 |
| 2025 | + Woodlands (all six farms) | 33 | 2,972.4 |
| 2026 | Rio excluded (five farms) | 30 | 2,063.4 |

### 3.3 Workbook vs runtime crop conflicts

Comparing the authoritative workbook with existing runtime `field-crops.csv` found **6 managed field-year differences**; the workbook takes precedence everywhere:

| Farm | Year | Paddock | Workbook crop (used) | Runtime `field-crops.csv` crop |
|---|---:|---|---|---|
| Kanoona | 2022 | Copperbella | Wheat | Pasture |
| Kanoona | 2023 | Copperbella | Wheat | Canola |
| Kanoona | 2024 | Copperbella | Canola | Wheat |
| Tullokan / Dalkeith | 2026 | D1 | Faba Bean | Faba/Broad/Field Bean |
| Tullokan / Dalkeith | 2026 | T4 | Faba Bean | Faba/Broad/Field Bean |
| Tullokan / Dalkeith | 2026 | T5 | Faba Bean | Faba/Broad/Field Bean |

The three Faba Bean differences are a vocabulary difference: canonicalise to **`Faba Bean`** from the workbook. Full table: [phase0_crop_conflicts_workbook_vs_runtime.csv](tables/phase0_crop_conflicts_workbook_vs_runtime.csv).

### 3.4 Pasture representation (15 field-years, all Kanoona)

All 15 pasture field-years receive crop history label **`Pasture – Annual Pasture`**.

| Paddock | Year(s) | Class | Sowing date | `sowing_date_status` |
|---|---|---|---|---|
| Back of Stewarts | 2022, 2023 | Established pasture | null | `sowing_date_not_applicable_established_pasture` |
| Far Manning | 2022 | Established pasture | null | `sowing_date_not_applicable_established_pasture` |
| House | 2022, 2023 | Established pasture | null | `sowing_date_not_applicable_established_pasture` |
| Pump Lane | 2024, 2025, 2026 | Established pasture | null | `sowing_date_not_applicable_established_pasture` |
| Stewarts | 2022, 2023 | Established pasture | null | `sowing_date_not_applicable_established_pasture` |
| Copperbella Creek | 2022 | Sown pasture | 2022-03-12 | `recorded` |
| Little Hill | 2022 | Sown pasture | 2022-03-12 | `recorded` |
| Pump Lane | 2022 | Sown pasture | 2022-07-05 | `recorded` |
| Pump Lane | 2023 | Sown pasture | 2023-03-25 | `recorded` |
| Sheepyard | 2022 | Sown pasture | 2022-03-12 | `recorded` |

Treatment rules:

- Established pasture has a **null sowing date** and status **`sowing_date_not_applicable_established_pasture`**; it is excluded from sowing-date/DAS arithmetic and from DAS-based HVVI, but remains visible in calendar NDVI context.
- **All pasture (established and sown) is excluded from DAS-based HVVI** per owner decision. Sown pasture retains its recorded sowing date in crop history only; it is not included in sown-crop DAS HVVI.
- Optional separate calendar-window HVVI is assessed in [Section 6](#6-pasture-calendar-window-feasibility).
- 10 pasture records have null dates (established pasture); 5 have recorded dates (sown pasture). In the managed non-pasture records, no dates are null.

---

## 4. Sentinel-2 / NDVI data audit

### 4.1 Method and pipeline relationship

- Runtime Sentinel-2 inputs are L2A per-field clipped rasters with red/NIR/SCL/NDVI. NDVI is ~10 m equivalent in EPSG:4326; SCL cloud/shadow masking uses `SENTINEL_CLOUD_CLASSES = {3, 8, 9, 10, 11}` (shadow, medium/high-probability cloud, thin cirrus, snow/ice) and masked pixels are NaN in the NDVI raster.
- All statistics in this audit were recomputed from the per-scene NDVI rasters using the **exact paddock polygon** (`all_touched=False`), not the buffered clip. For 2022–2024 split children, the child geometry from the assignment shapefile was applied to the parent's scene rasters.
- Audit definitions:
  - `expected_polygon_px` = pixels touched by the exact paddock polygon.
  - `valid_fraction` = valid (unmasked and finite) paddock pixels / `expected_polygon_px`.
  - `masked_fraction_raster` = 1 − finite raster cells / total clip cells (context, not used for gating).
  - Spatial NDVI CV (%) = `sd(valid polygon pixels, ddof=1) / mean(valid polygon pixels) × 100`.
- **Existing runtime output limitation:** `build_au_ndvi.py` writes monthly summaries with one selected scene per month (best valid-fraction candidate), whereas this audit read **all manifest scenes** (13–17 dates per farm-year). Phase 1 will need a per-acquisition all-scene extractor/cache to compute DAS-window HVVI; the monthly-stat table alone is insufficient.
- This audit covers managed physical field-years; 2,615 runtime field-scene records exist across 33 fields × 5 years (including out-of-scope field-years), while the managed physical scope (164 field-years, including historical split-child masks) has **2,611 field-scene records**.

### 4.2 Acquisition coverage by year (managed physical scope)

| Year | Managed field-years | Scenes audited | Base-valid obs | HVVI-eligible obs |
|---|---:|---:|---:|---:|
| 2022 | 33 | 513 | 418 | 416 |
| 2023 | 33 | 538 | 508 | 508 |
| 2024 | 35 | 552 | 527 | 516 |
| 2025 | 33 | 528 | 525 | 511 |
| 2026 | 30 | 480 | 475 | 471 |
| **Total** | **164** | **2,611** | **2,453** | **2,422** |

- Acquisitions run **April–November** in every farm-year. Each farm-year has 13–17 dated scenes; 2022 is sparsest/cloudiest (valid_fraction ≥0.5 passes on 81.5% of scenes vs 94–99% in later years).
- **Every managed field-year has 10–16 base-valid observations** (median 16; minimum 10 in 2022 field-years); no field-year is entirely without valid observations.
- Farm acquisition calendars are not identical: dates are farm-wide per manifest but differ by farm/year; 2025–2026 include some 3-day pairs from overlapping Sentinel-2 satellite passes. Count these as distinct acquisitions but do not treat close pairs as independent temporal evidence.
- Valid observation gaps per field-year: median gap **12 days** (per-field-year median range 10–20 days); maximum gap median **35 days** (range 25–65 days). **All 164** field-years have at least one gap ≥21 days, **142/164 (86.6%)** ≥28 days, and **99/164 (60.4%)** ≥35 days. This irregular cadence is why fixed 30-day DAS bands are often under-filled.

Per-field-year coverage, dates, pixel counts and crop/variety are in [phase0_field_year_sentinel_coverage.csv](tables/phase0_field_year_sentinel_coverage.csv). All per-scene audit records (including DAS, pixel statistics and validity flags) are in [phase0_sentinel_scene_audit.csv](tables/phase0_sentinel_scene_audit.csv).

### 4.3 Thresholds and their effect

Applied gates: **`valid_fraction ≥ 0.5`** (aligned with the existing `build_au_ndvi.py` `MIN_VALID_FRACTION = 0.5`), **`n_valid_px ≥ 250`**, and, for HVVI eligibility, **`ndvi_mean ≥ 0.1`**.

| Rule | Retained obs | Removed vs all | Min valid px | Median CV (%) | Max CV (%) | Effect / decision |
|---|---:|---:|---:|---:|---:|---|
| All managed field-scene records | 2,611 | 0 | 0 | — | — | Includes clouded/zero-valid scenes |
| `valid_fraction ≥ 0.5` | 2,453 | 158 | 356 | 13.4 | 530.9 | Retains 93.9%; 68 removed scenes have zero valid pixels |
| `valid_fraction ≥ 0.5` **and** `n_px ≥ 250` (base-valid) | 2,453 | 158 | 356 | 13.4 | 530.9 | Pixel floor is non-binding in current data |
| Base-valid **and** `ndvi_mean ≥ 0.1` (HVVI-eligible) | 2,422 | 189 (31 of base-valid) | 356 | 13.3 | 72.1 | Removes 31 low-green/near-bare observations that otherwise cause extreme CV (up to 530.9%) |

Interpretation and recommendation:

- The 0.5 visible-fraction rule removes cloud/shadow-obscured scenes robustly; 158 of 2,611 (6.0%) are removed, with 68 scenes completely masked. The 250-pixel floor never binds (minimum base-valid pixel count is 356, on a historical split child), but it remains an appropriate guard for small paddocks.
- The `ndvi_mean ≥ 0.1` threshold removes only 31 base-valid observations (1.3%) and is strongly justified: CV is undefined/unstable when mean NDVI approaches zero, and max CV falls from 530.9% to 72.1% while median CV stays ~13.3%. Retain this gate; report pixel count and visible fraction alongside every summary so users can see data support.
- Record the number of base-valid and HVVI-eligible observations, and the pixel count, for each field-year/window. See [phase0_threshold_sensitivity.csv](tables/phase0_threshold_sensitivity.csv).

---

## 5. Sowing-date / DAS window feasibility

### 5.1 Scope and pre-sowing observations

- DAS = `scene_date − sowing_date` in days; windows are anchored to each field-year's own sowing date.
- DAS analysis covers the **149 sown-crop field-years** only (73 Wheat, 59 Canola, 7 Barley, 7 Narrow Leaf Lupin, 3 Faba Bean). **All 15 pasture field-years are excluded** from DAS-based HVVI.
- Pre-sowing observations exist (372 field-scene records, DAS −1 to −84; 363 base-valid) and remain available for calendar NDVI context, but are excluded from DAS windows. Observations at DAS <0 are not assigned to any band.

### 5.2 Aggregate 30-day DAS coverage — too sparse to force as primary bands

Counts below are out of **149 sown-crop field-years**; percentages in parentheses. `Base` = base-valid observations (`valid_fraction ≥ 0.5`, `n_px ≥ 250`). `HVVI` = additionally `ndvi_mean ≥ 0.1`.

| DAS band | ≥1 base obs | ≥2 base obs | ≥2 HVVI obs | ≥3 HVVI obs | Max obs per field-year | Assessment |
|---|---:|---:|---:|---:|---:|---|
| 0–29 | 143 (96.0%) | 110 (73.8%) | 99 (66.4%) | 22 (14.8%) | 3 | Too sparse for min-3 primary; drilldown only |
| 30–59 | 132 (88.6%) | 69 (46.3%) | 69 (46.3%) | 13 (8.7%) | 3 | Inadequate |
| 60–89 | 148 (99.3%) | 109 (73.2%) | 109 (73.2%) | 49 (32.9%) | 4 | Moderate only |
| 90–119 | 128 (85.9%) | 81 (54.4%) | 81 (54.4%) | 31 (20.8%) | 3 | Inadequate for min-3 |
| 120–149 | 141 (94.6%) | 120 (80.5%) | 120 (80.5%) | 41 (27.5%) | 4 | Moderate only |
| 150–179 | 131 (87.9%) | 106 (71.1%) | 106 (71.1%) | 32 (21.5%) | 3 | Moderate only |
| 180–209 | 100 (67.1%) | 62 (41.6%) | 62 (41.6%) | 0 (0%) | 2 | Not feasible |
| 210–239 | 41 (27.5%) | 26 (17.4%) | 26 (17.4%) | 0 (0%) | 2 | Not feasible |
| 240–269 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 | No observations |

Key findings:

- At the preferred **minimum of 3 HVVI observations per window**, no 30-day band reaches even one-third of field-years (best is 32.9% in 60–89); across the core season only 8.7–32.9% of field-years qualify.
- Even at a relaxed minimum of **2 HVVI observations**, 30-day coverage is patchy: 46–80% in the main bands and only 17–42% after DAS 180. A 30-day cadence would require widespread nulls/flags and would undermine fair cross-field comparison.
- There are **zero observations at ≥240 DAS** and very few after 180 DAS. No crop supports a 240–269 band.
- Full 30-day tables: [overall 30-day coverage](tables/phase0_das_coverage_overall_30day.csv) and [by crop 30-day coverage](tables/phase0_das_coverage_by_crop_30day.csv).

### 5.3 Feasible 60-day bands (recommended)

Collapsing to **60-day sowing-date-anchored bands** produces adequate support:

| DAS band | ≥2 HVVI obs / 149 | ≥3 HVVI obs / 149 | Mean HVVI obs per field-year | Max HVVI obs per field-year | Recommendation |
|---|---:|---:|---:|---:|---|
| 0–59 | 135 (90.6%) | 121 (81.2%) | 3.2 | 5 | **Use** (min 3; flag n=1–2) |
| 60–119 | 149 (100%) | 140 (94.0%) | 3.8 | 5 | **Use** (min 3) |
| 120–179 | 133 (89.3%) | 127 (85.2%) | 3.9 | 6 | **Use** (min 3; flag n=1–2) |
| 180–239 | 86 (57.7%) | 27 (18.1%) | 1.5 | 4 | **Do not use** |

The slight dip in 0–59 coverage vs 0–29 is caused by removing low-NDVI near-bare observations under the `mean ≥ 0.1` gate; this is expected and preferable to calculating unstable CVs. Full 60-day breakdown including base and crop cuts: [phase0_das_coverage_60day.csv](tables/phase0_das_coverage_60day.csv).

### 5.4 Crop-specific DAS ranges and sparse-crop handling

| Crop | Field-years | Max base-valid DAS observed | 60-day ≥3 HVVI coverage: 0–59 / 60–119 / 120–179 | 30-day ≥2 HVVI coverage in 0–179 | Recommended handling |
|---|---:|---:|---|---|---|
| Wheat | 73 | 236 | 59/73 (80.8%) / 69/73 (94.5%) / 58/73 (79.5%) | 52–82% across 6 bands; best 120–149 (82%) | Primary crop; 60-day bands, min 3 |
| Canola | 59 | 234 | 47/59 (79.7%) / 57/59 (96.6%) / 54/59 (91.5%) | 39–86% across 6 bands; best 150–179 (86%) | Primary crop; 60-day bands, min 3 |
| Barley | 7 | 168 | 6/7 (85.7%) / 7/7 (100%) / 7/7 (100%) | Small n; e.g. 0–29 6/7, 30–59 2/7, 150–179 3/7 | **Descriptive only**, no cross-crop ranking/inference |
| Narrow Leaf Lupin | 7 | 196 | 6/7 (85.7%) / 4/7 (57.1%) / 5/7 (71.4%) | 1/7 in 90–119, 3/7 in 30–59 | **Descriptive only**; 60–119 weakest |
| Faba Bean | 3 | 196 | 3/3 (100%) / 3/3 (100%) / 3/3 (100%) | Only 3 field-years, all 2026; 0/3 in 90–119 | **Descriptive only**, single season |

Crop-specific conclusions:

- **Wheat and Canola** carry the quantitative HVVI analysis. Even for them, 30-day bands are patchy; 60-day bands 0–59, 60–119, 120–179 are the feasible aggregation.
- **Barley, Narrow Leaf Lupin and Faba Bean** have 7, 7 and 3 field-years respectively; Faba Bean appears only in 2026. Present their history and, where useful, simple descriptive values with counts shown, but **do not rank or make comparative claims across crops from these samples**.
- All crops have their last base-valid observation before DAS 240 (Wheat 236, Canola 234, Lupin/Faba 196, Barley 168). Do not create HVVI windows at ≥180 DAS; after that point only single-observation calendar context is available.

### 5.5 Recommended HVVI aggregation contract (subject to sign-off)

1. **Primary bands:** sowing-date-anchored 60-day windows **0–59, 60–119, 120–179 DAS**. Do not force 30-day bands where observations are inadequate; if finer resolution is desired, show per-acquisition HVVI points along a DAS/calendar axis in drilldown, or optional 30-day summaries only where `n ≥ 2` with explicit `low_confidence` and `n_obs` labels.
2. **Minimum observation threshold:** **≥3 HVVI-valid observations** per field-year per band for a summary. With `n = 1–2`, return `null` and an explicit `insufficient_observations` status; never interpolate, fill or substitute zero.
3. **Metric:** per acquisition spatial NDVI CV = pixel SD / pixel mean × 100 over valid SCL-masked 10 m pixels within the exact paddock polygon. Summarise across valid observations in each window using **median + IQR primary**, with **mean + SD as supplementary**. Report `n_obs`, median/min pixel count, median visible fraction and observation dates.
4. **Pixel and observation gates:** retain `valid_fraction ≥ 0.5`, `n_valid_px ≥ 250`, `ndvi_mean ≥ 0.1`; flag observations/scenes below gates rather than calculating unreliable values.
5. **Hard caps:** no HVVI at **DAS ≥ 180**; no HVVI for **any pasture** in DAS space; sparse crops (Barley, Lupin, Faba Bean) descriptive only.

---

## 6. Pasture calendar-window feasibility

All 15 pasture field-years are excluded from DAS-based HVVI. They remain visible in calendar NDVI context, using exact acquisition dates (not DAS).

**Established pasture (10 field-years, all Kanoona):**

- 161 scenes audited → 152 base-valid and 152 HVVI-eligible observations; **14–16 valid observations per field-year** across April–November.
- Median valid pixel counts per scene range 682–2,261; median scene CV 6.9–16.4% — enough spatial support for a season-long calendar summary.
- **Season-long calendar-window spatial HVVI is feasible** if kept strictly separate from DAS HVVI: median + IQR across the season's 14–16 valid observations per field-year, clearly labelled calendar-based and never ranked against crop DAS HVVI.
- **Monthly calendar-window HVVI is not feasible:** across 80 possible field-year-months (10 field-years × April–November), **0 have ≥3 valid observations**; 72 have 2 and 8 have 1. Every monthly window should carry `insufficient_observations` and no monthly HVVI summary should be calculated at the ≥3 threshold.

**Sown pasture (5 field-years, 2022–2023):** 81 scenes → 71 base-valid / 71 HVVI-eligible observations; 13–16 valid observations per field-year. Retain in crop history with recorded sowing dates and calendar context; exclude from DAS HVVI. If season-long calendar HVVI is extended to sown pasture, keep sown/established classes labelled separately and do not mix with crop DAS comparisons.

Details: [phase0_pasture_calendar_coverage.csv](tables/phase0_pasture_calendar_coverage.csv) and [phase0_pasture_established_monthly_coverage.csv](tables/phase0_pasture_established_monthly_coverage.csv).

---

## 7. Weather, soil and terrain audit

| Dataset | Actual runtime source and coverage | Quality / limitations | Dashboard handling |
|---|---|---|---|
| Daily weather | SILO cache; one 0.05° grid point per farm; staged `weather_daily.csv` has **1,795 daily rows per farm, 2022-01-01–2026-11-30**, zero nulls; fields `tmax_c`, `tmin_c`, `rain_mm`, `tavg_c`, `gdd_base_0` | Farm-level point only (no within-farm spatial variability); only 2022–2026 staged; no long-term climate normals/anomaly baseline; nearby Caroleese/Tullokan points are 0.05° apart | Use for farm-level seasonal context and within-record comparisons with sample-size caveat. **No long-term climate percentiles/anomalies** unless longer SILO history is fetched. |
| Soil | Runtime **SLGA/ASF** property rasters and stats: 7 properties (`BULKDENSITY`, `CARBON`, `CEC`, `CLAY`, `PHCALCIUMCHLORIDE`, `SAND`, `SILT`) × 5 depth intervals (0–5, 5–15, 15–30, 30–60, 60–100 cm); ~90 m EPSG:4326; all 33 fields complete | Source is **SLGA/ASF, not ANSIS site/profile records**; no local ANSIS site profiles found. Coarse raster/model-derived values; small paddocks (7–20 ha) contain only a few pixels | Label source explicitly. Use as broad screening context only; do not present as site-measured profiles or derive site-specific constraints/PAWC as if measured. |
| Terrain | Runtime **Copernicus GLO-30 DSM** (nominal 30 m; analysis derivatives EPSG:32755 ≈27.95 m). All 33 fields have DSM-fallback and coarse-coverage quality warnings (2 warnings each); `conditioning_status = skipped_backend_unavailable` for all 33 fields. Elevation across fields 229.7–441.8 m; median slope 0.5–10.8%, p95 2.0–15.7% | **DSM includes vegetation/buildings; not a bare-earth DTM.** No ELVIS DTM present. No conditioned hydrologically correct DEM. Smallest paddocks have only ~89–240 30 m pixels | Label as coarse DSM screening context only; do not describe as bare-earth DTM or use for earthworks/hydrology/erosion decisions. |

**Other data gaps:** no yield monitor/harvest yield, input application, financial, observed phenology/Zadoks, irrigation or soil-test site data were found in the audited runtime. The dashboard should not invent or imply these.

---

## 8. Capability go / no-go matrix

| Capability | Verdict | Evidence / required condition |
|---|---|---|
| Managed crop / rotation / variety history 2022–2026 | **GO** | Workbook authoritative; 164 managed physical field-years; merge/dedupe rules fixed; 6 runtime crop conflicts resolved to workbook |
| Sowing-date and DAS assembly | **GO** | 149 sown-crop records with dates (2022-03-12 to 2026-05-13); established pasture null date with required status |
| Pasture history labeling | **GO with rule** | All 15 pasture field-years labelled `Pasture – Annual Pasture`; 10 established null-date status; 5 sown pasture dates retained |
| Area totals and maps | **GO** | Measured EPSG:3577 geometry; historical split children for 2022–2024 and merged runtime geometry for 2025–2026; count once; runtime 2026 excludes Rio |
| Per-acquisition NDVI trajectory (calendar) | **GO** | 10–16 base-valid observations per field-year; April–November; exact dates and observation counts; no interpolation; note gaps up to 65 days |
| DAS-window HVVI — primary aggregation | **GO for 60-day bands 0–59 / 60–119 / 120–179, min 3 HVVI obs** | 81.2% / 94.0% / 85.2% of 149 sown-crop field-years have ≥3 eligible observations; median+IQR primary, mean+SD supplementary; all thresholds retained |
| DAS-window HVVI — 30-day bands as primary | **NO-GO** | Only 8.7–32.9% of field-years have ≥3 HVVI obs in any 30-day band; 46–80% at relaxed min 2 in core bands; use only as optional drilldown with explicit n/flags |
| DAS-window HVVI at ≥180 DAS | **NO-GO** | 0/149 field-years have ≥3 HVVI obs in 180–209 or 210–239; max 2 obs; zero observations ≥240; cap at 179 |
| Sparse crops (Barley, Narrow Leaf Lupin, Faba Bean) | **Descriptive only; NO-GO for ranking/inference** | 7, 7 and 3 field-years; Faba Bean only 2026; NLL 60–119 has 4/7 ≥3 |
| All pasture in DAS-based HVVI | **NO-GO (hard exclusion)** | Owner decision; established and sown pasture excluded from DAS HVVI; established pasture also excluded from DAS arithmetic |
| Established pasture calendar context | **GO** | 10 field-years with 14–16 valid observations across April–November, visible in calendar NDVI |
| Pasture season-long calendar-window spatial HVVI | **GO only if separate** | Supported for 10 established field-years (and feasible for 5 sown pasture if separately scoped); label as calendar-based, never rank against DAS crop HVVI |
| Pasture monthly calendar-window HVVI | **NO-GO** | 0/80 established-pasture field-year-months have ≥3 valid observations (72 have 2, 8 have 1) |
| Farm-level weather context | **GO descriptive (2022–2026); NO-GO long-term anomalies** | SILO complete 1,795 days/farm; one 0.05° point/farm; no long-term baseline |
| Soil layers | **GO with coarse-source caveat; NO-GO ANSIS site profile interpretation** | SLGA/ASF 7 properties × 5 depths, ~90 m, complete for 33 fields; not ANSIS site records |
| Terrain derivatives | **Screening context only; NO-GO decision-grade DTM/hydrology/erosion** | Copernicus GLO-30 DSM; all 33 fields DSM-fallback + coarse warnings; conditioning skipped; not ELVIS bare-earth DTM |
| Yield, economics, observed phenology | **NO-GO** | Not present in audited data; do not fabricate or infer |

---

## 9. Recommendations and decisions requested

Before any dashboard implementation begins, please confirm:

1. **Canonical history rules (recommended GO):** workbook is authoritative; 164 managed physical field-years; historical split-paddock geometries for 2022–2024; merged runtime geometries counted once for 2025–2026 with child duplicate rows removed; Rio excluded from 2026; Brentwood from 2024 and Woodlands from 2025; all areas from measured EPSG:3577 geometry.
2. **HVVI band design:** approve **60-day DAS bands 0–59, 60–119, 120–179** with a **minimum of 3 HVVI-valid observations per field-year-band**, median+IQR primary / mean+SD supplementary, and explicit `insufficient_observations` for n=1–2. Confirm that 30-day bands are **not** primary (optional drilldown only with explicit n/low-confidence labelling) and that no HVVI is produced at ≥180 DAS. If 30-day primary bands are required instead, the owner would be accepting that only ~9–33% of field-years have ≥3 observations per band and 46–80% even at minimum 2.
3. **Thresholds and sparse crops:** retain `valid_fraction ≥ 0.5`, `n_valid_px ≥ 250`, `ndvi_mean ≥ 0.1`; keep Barley, Narrow Leaf Lupin and Faba Bean descriptive only (no cross-crop ranking); keep all pasture excluded from DAS HVVI.
4. **Pasture calendar handling:** established pasture stays `Pasture – Annual Pasture` with null date and `sowing_date_not_applicable_established_pasture`. Approve optional separate season-long calendar-window HVVI for established pasture (10 field-years, 14–16 obs each) and suppression of all monthly pasture HVVI; confirm whether sown pasture is included in that separate calendar view or left as calendar context only.
5. **Environmental-source limitations:** accept and label SILO 2022–2026 farm-level weather (no long-term baseline), SLGA/ASF soil rasters (not ANSIS site profiles), and Copernicus GLO-30 DSM terrain (not bare-earth DTM; coarse warnings on all fields) as screening context — or provide/authorise additional source data before Phase 1.
6. **Implementation note for Phase 1:** the existing `build_au_ndvi.py` monthly summary selects one scene per month; a new per-acquisition all-scene HVVI extractor/cache is required to implement the audited metric.

No dashboard code has been started and no commit has been made. The working tree contains only this report and its supporting audit tables for review.

---

## Appendix A. Supporting audit tables

All tables are in `my-farm-advisor/eda/row-crop-intelligence-dashboard/docs/tables/`.

| File | Rows (excl. header) | Contents |
|---|---:|---|
| [phase0_managed_crop_history.csv](tables/phase0_managed_crop_history.csv) | 164 | Canonical managed physical field-year history: farm, zone, paddock, unit key, measured area, crop history label, workbook crop/variety, sowing date and status, pasture class, DAS HVVI eligibility, boundary source |
| [phase0_workbook_records_all.csv](tables/phase0_workbook_records_all.csv) | 180 | Every workbook field-year cell and scope status: managed record, historical split record, merged child duplicate (not counted), or out of management scope |
| [phase0_management_scope_by_farm_year.csv](tables/phase0_management_scope_by_farm_year.csv) | 30 | Farm × year management scope, workbook row counts, managed physical records, crop/pasture record counts and measured area |
| [phase0_boundary_area_reconciliation.csv](tables/phase0_boundary_area_reconciliation.csv) | 12 | Season managed areas, shapefile `area` attribute discrepancies, and merged vs historical split geometry comparisons |
| [phase0_crop_conflicts_workbook_vs_runtime.csv](tables/phase0_crop_conflicts_workbook_vs_runtime.csv) | 6 | Field-years where workbook crop differs from old runtime `field-crops.csv`, with workbook-authoritative resolution |
| [phase0_sentinel_scene_audit.csv](tables/phase0_sentinel_scene_audit.csv) | 2,611 | Per managed field-year × scene audit: date, cloud cover, DAS, expected/valid pixels, valid/masked fractions, NDVI mean/SD/CV/percentiles, base-valid and HVVI-eligible flags |
| [phase0_field_year_sentinel_coverage.csv](tables/phase0_field_year_sentinel_coverage.csv) | 164 | Per managed field-year coverage summary: scenes, valid base/HVVI counts, zero-valid and excluded scene counts, pixel and CV statistics, first/last scene dates |
| [phase0_threshold_sensitivity.csv](tables/phase0_threshold_sensitivity.csv) | 4 | Effect of valid-fraction, pixel-count and NDVI-mean gates on retained observations and CV stability |
| [phase0_das_coverage_overall_30day.csv](tables/phase0_das_coverage_overall_30day.csv) | 9 | All-crop 30-day DAS coverage: ≥1/≥2/≥3 base and HVVI-eligible counts and percentages, mean/max obs per field-year |
| [phase0_das_coverage_by_crop_30day.csv](tables/phase0_das_coverage_by_crop_30day.csv) | 45 | 30-day DAS coverage per crop (5 crops × 9 bands) with base and HVVI-eligible counts/percentages |
| [phase0_das_coverage_60day.csv](tables/phase0_das_coverage_60day.csv) | 24 | Feasibility table for 60-day DAS bands 0–59, 60–119, 120–179, 180–239; all sown crops and per-crop coverage |
| [phase0_pasture_calendar_coverage.csv](tables/phase0_pasture_calendar_coverage.csv) | 15 | All pasture field-years (10 established + 5 sown): dates, valid observation counts, pixel/CV stats, sowing-date status, calendar HVVI feasibility status |
| [phase0_pasture_established_monthly_coverage.csv](tables/phase0_pasture_established_monthly_coverage.csv) | 80 | Established-pasture field-year × month coverage (April–November) showing 0–2 observations per month and `insufficient_observations` status |

## Appendix B. Audit method and provenance notes

- **Audit basis:** read-only inspection of the farmer workbook, runtime data under `/home/coder/my-farm-advisor-runtime/data-pipeline` (grower `au-grain-grower`, six farms), and historical Assignment 2 shapefiles under `/tmp/opencode/au_shp_2022`–`au_shp_2025`. Temporary audit outputs were generated outside the repository and curated into the tables above.
- **Workbook parsing:** the 2022–2026 year columns were parsed per paddock row into 180 field-year cells; crops/varieties were normalised only where needed (`Pasture` → `Pasture – Annual Pasture` in crop history; `Faba Bean` canonical label). Farm names map to runtime slugs: Brentwood→`brentwood`, Caroleese→`caroleese`, Kanoona→`kanoona`, Rio→`rio`, Tullokan / Dalkeith→`tullokan`, Woodlands→`woodlands`.
- **Geometry and areas:** all area measurements computed in EPSG:3577 (Australian Albers equal-area) from polygons loaded from EPSG:4326 sources. Historical split child geometry is used for 2022–2024; merged runtime geometry for 2025–2026. Boundary validity and overlap checks were run on all six farm GeoJSONs.
- **Scene statistics:** all manifest scenes for each relevant field-year were read directly from the runtime NDVI rasters; statistics use exact paddock polygon rasterisation (`all_touched=False`). For split children (2022–2024) the child shapefile geometry was rasterised onto the parent's scene grid. Spatial CV uses sample standard deviation (`ddof=1`) of valid pixels divided by pixel mean × 100; scenes with zero valid pixels or fraction <0.5 are excluded; low-green observations (`ndvi_mean < 0.1`) are excluded from HVVI-eligible counts but retained in base-valid counts.
- **DAS definitions:** DAS is integer days from sowing date to scene date; windows are left-closed/right-open in days (e.g., 0–59 means 0 ≤ DAS ≤ 59; 60–119 means 60 ≤ DAS ≤ 119). Pre-sowing (negative DAS) observations are not included in any DAS window. Coverage feasibility tables use field-year × window observation counts from base-valid/HVVI-eligible observations; window statistics in Phase 1 must follow the same eligibility definitions.
- **Pasture monthly windows:** established-pasture monthly coverage evaluates April–November for each of the 10 established-pasture field-years (80 field-year-months); no month has ≥3 valid observations.
- **Traceability:** no figures were generated in Phase 0, so the repository figure-quality gate was not triggered; no runtime data or external assets were modified.
