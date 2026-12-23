# Phase 2 review — Row Crop Intelligence Dashboard

**Review date:** 2026-12-20 (updated 2026-12-21 for Stage 3B.2 additive SILO
refresh)  
**Branch:** `assignment-4`  
**Status:** Phase 2 complete and updated by the approved additive-only SILO
refresh (Stage 3B.2); awaiting review. The Phase 3 offline dashboard is
implemented in the working tree (see [phase-3-review.md](phase-3-review.md));
Stage 3C UX redesign has not started and no commit has been made.

This document is the actual-output evidence pack for the review gate. The
concise rule summary is in [phase-2-methodology.md](phase-2-methodology.md), the
framework decision is in [framework-decision.md](framework-decision.md), and
small representative CSVs are in [phase-2-samples/](phase-2-samples/README.md).
Full derived tables, caches and reports remain outside Git in the runtime
namespace.

## 1. Scope, architecture and runtime boundary

### Processed scope

| Phase | Status |
|---|---|
| Phase 0 capability audit and tables | Complete, approved and unchanged in [phase-0-data-audit.md](phase-0-data-audit.md) and `docs/tables/` |
| Phase 1 runtime layout, provenance, caches, per-acquisition NDVI extractor | Complete |
| Phase 2 crop history, spatial HVVI, pasture calendar HVVI, climate/soil/terrain, descriptive/exploratory relationships | Complete; climate table refreshed by approved additive Stage 3B.2 overlay |
| Phase 3 dashboard implementation | Implemented in working tree (Stage 3B.2 regenerated affected outputs; see [phase-3-review.md](phase-3-review.md)); Stage 3C not started |

Existing `data-pipeline` inputs, manifests, rasters and derived outputs were
read only (`data_pipeline_access=read_only` in the run summary). Nothing was
written into `data-pipeline/`.

### Runtime namespace

Shared runtime root resolution is explicit `--runtime-root`, then
`$DATA_PIPELINE_DATA_ROOT`, then `~/my-farm-advisor-runtime`. The project
namespace is:

```text
${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/row-crop-intelligence-dashboard/
  inputs/
    Planting dates.xlsx              # unchanged copy of grower workbook
    provenance.json                  # SHA-256 and source metadata
    historical_boundaries/au_shp_2022 … au_shp_2025/
  derived/tables/                    # 25 CSVs
  derived/cache/ndvi_acquisitions/   # 164 per-field-year caches + manifest.json
  reports/                           # build reports, method contract, manifest, run summary
```

- Workbook copy SHA-256:
  `646d849f296753eb5ae00647ce740eda2d17a1258bb411647f90d68a75c95dc1`.
  Original workbook and historical shapefiles were not modified.
- Historical boundaries `au_shp_2022`–`au_shp_2024` supply canonical historical
  geometry/areas; `au_shp_2025` is reconciliation only.
- Per-field-year acquisition caches under `derived/cache/ndvi_acquisitions/`
  record thresholds, geometry hashes, masking rules and scene signatures. On
  the final full rerun the cache reported **164 hits, 0 rebuilds**.
- `reports/phase1_phase2_run_summary.json` records
  `no_commit_made_by_pipeline=true` and
  `no_phase3_dashboard_code_written=true`.

### Build order

`prepare_inputs.py` (staging and provenance) → `run_phase1_phase2.py`
(orchestrating crop history → NDVI acquisitions → HVVI → environment →
relationships) → `export_review_samples.py` (small documentation slices).
Tests run separately with the runtime Python.

### Provenance of inputs

| Input | Use | Bound |
|---|---|---|
| `Planting dates.xlsx` | authoritative crop, variety, sowing date | copied unchanged; SHA-256 recorded |
| `au_shp_2022`–`au_shp_2025` | 2022–2024 canonical geometry; 2025 reconciliation | copied unchanged; per-file hashes in `inputs/provenance.json` |
| Data-pipeline Sentinel-2 NDVI rasters/inventories | per-acquisition NDVI extraction | read-only |
| Data-pipeline runtime field boundaries | 2025–2026 merged geometry and current-field identity | read-only |
| Data-pipeline SILO `weather_daily.csv` | farm-level climate context | read-only |
| Data-pipeline SLGA/ASF soil rasters | screening soil context | read-only |
| Data-pipeline Copernicus GLO-30 DSM context | screening terrain context | read-only |
| Data-pipeline `field-crops.csv` | workbook reconciliation only | read-only; workbook supersedes it |

## 2. Crop history, geometry and area results

### Managed scope

The managed scope is **164 physical field-years** across the approved
farm-year management windows:

| Farm | Managed years |
|---|---|
| Caroleese | 2022–2026 |
| Kanoona | 2022–2026 |
| Tullokan / Dalkeith | 2022–2026 |
| Rio | 2022–2025 (2026 climate context only) |
| Brentwood | 2024–2026 (2022–2023 climate context only) |
| Woodlands | 2025–2026 (2022–2024 climate context only) |

Breakdown: **149 sown crop**, **10 established pasture**, **5 sown pasture**.
Crop counts over managed field-years:

| Crop label | Field-years |
|---|---:|
| Wheat | 73 |
| Canola | 59 |
| Barley | 7 |
| Narrow Leaf Lupin | 7 |
| Faba Bean | 3 |
| Pasture – Annual Pasture | 15 |

### Managed area by season

Areas are measured from canonical geometry in EPSG:3577 hectares:

| Year | Managed farms | Physical units | Sown crop | Established pasture | Sown pasture | Managed area (ha) |
|---:|---:|---:|---:|---:|---:|---:|
| 2022 | 4 | 33 | 25 | 4 | 4 | 1,994.9087 |
| 2023 | 4 | 33 | 29 | 3 | 1 | 1,994.9087 |
| 2024 | 5 | 35 | 34 | 1 | 0 | 2,644.3043 |
| 2025 | 6 | 33 | 32 | 1 | 0 | 2,972.3893 |
| 2026 | 5 | 30 | 29 | 1 | 0 | 2,063.4202 |

### Workbook authority, conflicts and duplicates

- **6 workbook-vs-runtime crop conflicts resolved to the workbook:**
  `kanoona 2022/2023/2024 Copperbella` and
  `tullokan 2026 D1/T4/T5` (runtime `Faba/Broad/Field Bean`, workbook
  `Faba Bean`). Runtime `field-crops.csv` was not modified.
- **6 merged-child duplicate rows** in 2025–2026 Kanoona were verified
  identical to their parent and not counted as separate field-years:
  `Copperbella Creek → Copperbella`, `Hayshed → Lane Lucerne`,
  `House → Oat Paddock` (both 2025 and 2026). Kanoona therefore has 16
  physical field-years from 19 workbook rows in 2025 and 2026.
- **Canonical geometry:** 2022–2024 use Assignment 2 historical shapefile
  geometry, including Kanoona split children (`Copperbella Creek`, `Hayshed`,
  `House`); 2025–2026 use current runtime merged geometry and count each merged
  field once.
- **Area reconciliation:** measured managed area differs from shapefile text
  area attributes by 66.39 ha in 2022–2024 (maximum single-field absolute
  difference 92.12 ha); measured geometry is authoritative. Merging changed
  Kanoona areas by +0.97 ha (Copperbella), +0.01 ha (Lane Lucerne) and +0.28 ha
  (Oat Paddock) between the historical child sum and the 2025–2026 merged
  geometry.

### Representative fields in the review samples

- `kanoona 2025 Copperbella`: merged runtime geometry, Wheat `Illabo`, sowing
  `2025-04-16`, 30.3410 ha.
- `kanoona 2022 Copperbella`: historical geometry, Wheat `Vixen`, sowing
  `2022-05-20`, 13.5870 ha.
- `kanoona 2023 Hayshed`: historical split-child geometry, Canola `44Y30RR`,
  sowing `2023-04-28`, 5.8090 ha.
- `rio 2022 Rio Chanel`: historical geometry, Canola `44Y30RR`, sowing
  `2022-07-10`, 70.0555 ha.
- Established pasture `kanoona 2024 Pump Lane`: 6.9757 ha,
  `Pasture – Annual Pasture`, null sowing date, status
  `sowing_date_not_applicable_established_pasture`.

## 3. NDVI acquisition extraction and quality controls

Every managed field-year (164/164) has per-acquisition observations from the
on-disk data-pipeline Sentinel-2 NDVI rasters. The extractor masks to the
canonical paddock polygon (`all_touched=False`, transformed to raster CRS where
needed), reads cloud/shadow-masked NDVI pixels, and records raster metadata,
valid pixel counts/fractions, statistical summaries, quality flags and scene
dates. There is **no interpolation, smoothing or gap filling**.

| Metric | Actual count |
|---|---:|
| Managed field-years | 164 |
| Per-acquisition rows | 2,611 |
| Base-valid observations (`valid_fraction >= 0.5` and `n_px >= 250`) | 2,453 |
| HVVI-eligible observations (base-valid and spatial NDVI mean `>= 0.1`) | 2,422 |
| Base-valid low-green observations excluded from HVVI (remain in calendar context) | 31 |
| Excluded `valid_fraction < 0.5` | 90 |
| Zero valid pixels | 68 |
| Excluded `n_px < 250` | 0 |

Quality-flag precedence implemented and verified: `zero_valid_pixels` →
`excluded_valid_fraction_below_0.5` → `excluded_n_valid_px_below_250` →
`base_valid_low_green_excluded_from_hvvi` → `hvvi_eligible`.

Each acquisition row preserves `interpolation_applied=false` and
`series_granularity=per_acquisition_calendar_date_no_interpolation`; coverage
tables retain scene counts, first/last dates and gap metrics for all scenes,
base-valid and HVVI-eligible series. No acquisition gaps are hidden.

## 4. Spatial HVVI methodology and worked examples

For each HVVI-eligible acquisition:

```text
spatial CV (%) = (spatial SD of valid paddock NDVI pixels / spatial mean NDVI) × 100
```

Spatial SD uses ddof=1 across valid paddock pixels. A temporal CV across
acquisition dates is **never** calculated or called HVVI.

- **Crop DAS HVVI:** sown-crop field-years only, evaluated in the approved
  60-day bands `0–59`, `60–119`, `120–179` DAS. No HVVI is calculated at
  180 DAS or later.
- **Within a field-year × band:** primary summary is median + IQR (Q1, Q3,
  IQR = Q3 − Q1); supplementary summary is mean + SD (ddof=1). Min/max and
  support DAS/dates are retained.
- **Status rule:** ≥3 valid HVVI observations (`n_hvvi_observations`) are
  required. `n=0` → `no_observations`; `n=1–2` →
  `insufficient_observations`; `n≥3` → `computed`. Summary metrics remain blank
  when not computed.
- **Pasture:** all pasture is excluded from DAS HVVI. Established pasture has a
  separate Apr 1–Nov 30 calendar-window spatial HVVI (§5). Sown pasture is
  calendar NDVI context only. No monthly pasture HVVI is calculated.

### Worked example: `kanoona 2022 Copperbella`, `0–59` DAS

Wheat `Vixen`, sowing `2022-05-20`, historical geometry (13.5870 ha), 4
HVVI-eligible observations in the band:

| Scene date | DAS | Valid `n_px` | Valid fraction | Spatial NDVI mean | Spatial NDVI SD | Spatial CV (%) |
|---|---:|---:|---:|---:|---:|---:|
| 2022-05-24 | 4 | 1,344 | 1.000 | 0.147364 | 0.037677 | 25.567091 |
| 2022-06-18 | 29 | 1,344 | 1.000 | 0.166561 | 0.036677 | 22.019860 |
| 2022-06-26 | 37 | 1,344 | 1.000 | 0.122105 | 0.023544 | 19.281884 |
| 2022-07-06 | 47 | 1,344 | 1.000 | 0.231924 | 0.031494 | 13.579363 |

First-row arithmetic check: `0.037677 / 0.147364 × 100 = 25.567091`.

Within-band summary from the four spatial CVs:

| Summary | Value (%) |
|---|---:|
| Primary median | 20.650872 |
| Q1 | 17.856254 |
| Q3 | 22.906668 |
| IQR (primary) | 5.050414 |
| Supplementary mean | 20.112050 |
| Supplementary SD | 5.058405 |
| Min / max | 13.579363 / 25.567091 |

Status: `computed` (n=4). Support: DAS 4–47, dates 2022-05-24 to 2022-07-06.

### Additional representative examples

| Field-year-band | Geometry | n obs | Primary median (%) | IQR (%) | Supplementary mean (%) | SD (%) | Status |
|---|---|---:|---:|---:|---:|---:|---|
| `kanoona 2025 Copperbella` 0–59 | merged runtime, 30.3410 ha | 3 | 12.664804 | 3.479211 | 14.219568 | 3.730670 | computed |
| `kanoona 2025 Copperbella` 60–119 | merged runtime | 3 | 11.768916 | 2.055174 | 12.713619 | 2.212033 | computed |
| `kanoona 2025 Copperbella` 120–179 | merged runtime | 5 | 8.807756 | 0.369467 | 8.688567 | 0.281140 | computed |
| `kanoona 2023 Hayshed` 0–59 | historical split child, 5.8090 ha | 4 | 23.155501 | 12.853722 | 23.164373 | 10.607089 | computed |
| `kanoona 2023 Hayshed` 120–179 | historical split child | 4 | 34.112142 | 3.545625 | 33.569953 | 4.764463 | computed |
| `kanoona 2022 Copperbella` 120–179 | historical, 13.5870 ha | 1 | — | — | — | — | insufficient_observations |
| `rio 2022 Rio Chanel` 120–179 | historical, 70.0555 ha | 0 | — | — | — | — | no_observations |

The insufficient and no-observation rows retain blank metrics and explicit
statuses; they are not silently dropped or filled.

## 5. DAS HVVI coverage and pasture results

### Overall sown-crop HVVI coverage

447 field-year × band rows (149 sown-crop field-years × 3 bands) from 1,621
HVVI-eligible observations:

| DAS band | Field-years | Computed | Insufficient (n=1–2) | No observations (n=0) | % computed | Base-valid obs in band | HVVI obs in band |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0–59 | 149 | 121 | 28 | 0 | 81.2% | 492 | 475 |
| 60–119 | 149 | 140 | 9 | 0 | 94.0% | 572 | 572 |
| 120–179 | 149 | 127 | 18 | 4 | 85.2% | 574 | 574 |
| **Total** | **447** | **388** | **55** | **4** | — | **1,638** | **1,621** |

### Coverage by year (computed field-years / total)

| Year | 0–59 | 60–119 | 120–179 |
|---:|---:|---:|---:|
| 2022 | 18/25 | 18/25 | 7/25 (14 insufficient, 4 no observations) |
| 2023 | 28/29 | 28/29 | 25/29 |
| 2024 | 17/34 | 34/34 | 34/34 |
| 2025 | 32/32 | 31/32 | 32/32 |
| 2026 | 26/29 | 29/29 | 29/29 |

### Coverage by crop (computed field-years / total)

| Crop | 0–59 | 60–119 | 120–179 |
|---|---:|---:|---:|
| Barley | 6/7 | 7/7 | 7/7 |
| Canola | 47/59 | 57/59 | 54/59 (3 no obs) |
| Faba Bean | 3/3 | 3/3 | 3/3 |
| Narrow Leaf Lupin | 6/7 | 4/7 | 5/7 (1 no obs) |
| Wheat | 59/73 | 69/73 | 58/73 |

Every sown-crop field-year has at least one in-band base-valid observation in
0–59 and 60–119; in 120–179, 145 of 149 have at least one and 4 have no
observations. All 31 base-valid low-green observations (excluded from HVVI)
remain in the calendar series and coverage counts.

### Established-pasture calendar-window spatial HVVI

- **10 established-pasture field-years** (Kanoona 2022–2026), all **computed**,
  with **152** HVVI-eligible observations across the season-long **April 1 to
  November 30** calendar window.
- Every row is labelled
  `calendar_window_spatial_hvvi_established_pasture`,
  `comparable_to_crop_das_hvvi=false`,
  `ranked_with_crop_das_hvvi=false`,
  `ranking_group=established_pasture_calendar_hvvi_only`, and
  `monthly_hvvi_calculated=false`. These values are never ranked against
  DAS-based crop HVVI.
- **5 sown-pasture field-years** (Kanoona 2022–2023) are
  `calendar_ndvi_context_only_no_hvvi`: no DAS HVVI, no calendar HVVI, no
  monthly HVVI.
- All 15 pasture field-years are listed in `hvvi_pasture_scope.csv`.

Representative established-pasture rows:

| Field-year | Area (ha) | Window | Obs | Support | Median (%) | IQR (%) | Mean (%) | SD (%) |
|---|---:|---|---:|---|---:|---:|---:|---:|
| `kanoona 2023 Back of Stewarts` | 13.8146 | 2023-04-01 to 2023-11-30 | 16 | 2023-04-19 to 2023-11-18 | 7.965852 | 1.613511 | 8.612151 | 2.509416 |
| `kanoona 2024 Pump Lane` | 6.9757 | 2024-04-01 to 2024-11-30 | 16 | 2024-04-11 to 2024-11-22 | 16.373057 | 6.003527 | 16.725911 | 5.373772 |

Across all 10 established-pasture field-years the primary median spatial CV
ranges from 6.926343% to 16.373057%; the 2022 rows each have 14 observations
and the 2023–2026 rows each have 16. These are seasonal context summaries, not
crop-DAS comparisons.

## 6. Climate, soil and terrain outputs

### Climate (SILO farm-level context)

`climate_farm_season_context.csv` holds **60 rows** = 6 farms × 5 years (2022–2026)
× 2 periods (`calendar_year`, `growing_season_apr_nov`). 48 rows are within the
farm-year management scope; out-of-scope farm-years are labelled climate
context only.

- 54 rows are complete; **6 rows are incomplete**, all `2026:calendar_year`
  (observed **354 of 365 days**, common reporting cutoff 2026-12-20,
  `period_complete=false`). All 30 growing-season rows are complete (244/244
  days, Apr 1–Nov 30).
- Additive refresh metadata: base history preserved through **2026-11-30**;
  approved dashboard overlay `derived/weather_refresh/weather_daily_overlay.csv`
  (refresh_id `20261221`, product `RXNJE`) appends only **2026-12-01–2026-12-20**
  (20 days × 6 farms = 120 rows); shared `data-pipeline` weather tables remain
  unmodified; per-farm coverage is equal at the common reporting cutoff
  **2026-12-20**. `weather_overlay_applied=true` for all 60 rows.
- Refreshed 2026 calendar-year totals across the six farms: rainfall
  **485.3–580.4 mm** and GDD base 0 **5,633.45–6,356.55 °C-days** over the
  354 observed days (e.g. Kanoona 2026 calendar year 572.1 mm, GDD 5,633.45).
  Only the six 2026 calendar-year metric rows changed; all earlier calendar
  years and all 30 growing-season metrics are unchanged from the baseline
  (each row now additionally discloses `input_weather_date_max=2026-12-20`).
- **Historical revisions quarantined, not applied:** the 2026-12-21 SILO
  refresh response differed from cached history on **718 value changes** across
  all six farms (brentwood 124, caroleese 140, kanoona 100, rio 110,
  tullokan 132, woodlands 112) for `evap_pan`, `rain`, `tmax`, `tmin` on
  **2025-12-20–2026-11-29** (151 affected dates; **0 historical source-code
  changes**). Full evidence is quarantined under runtime
  `stage3b2/refresh/20261221/quarantine/historical_revisions.csv` and
  `historical_revised_rows.csv`; `historical_revisions_applied=false`.
- **New-date source-code flags disclosed:** on 2026-12-20 only, all six farms
  carry `tmax=75` and `evap_pan=75` (historical mode 25) and `radiation=25`
  (historical mode 42). Values are preserved as delivered with no estimation,
  interpolation or adjustment.
- Examples: Kanoona 2022 Apr–Nov rain **750.4 mm**, GDD base 0 **2,823.15**;
  Kanoona 2025 Apr–Nov rain **362.1 mm**, GDD **2,912.70**; Kanoona 2026
  Apr–Nov rain **442.1 mm**, GDD **3,093.00**. Across all 30 growing-season
  farm-years, rainfall ranges 227.2–750.4 mm and GDD 2,823.15–3,543.15.
- `long_term_baseline_available=false`, `anomaly_calculated=false`,
  `rain_percentile_calculated=false`; spatial scale is
  `farm_level_silo_grid_context_not_paddock`.
- **Limitation:** farm-level SILO grid context only; do not imply paddock-level
  climate differences unsupported by the grid. No long-term anomaly or
  percentile is calculated because no historical baseline is in these inputs.
  2026 calendar-year metrics are partial through 2026-12-20 (354 of 365 days);
  historical revisions are quarantined and not applied, and new-date
  source-code flags are disclosed.

### Soil (SLGA/ASF raster screening context)

- `soil_field_context.csv`: **33 fields**, all complete; 35 property-depth
  statistics per field; 7 properties × 5 depths (`0–5`, `5–15`, `15–30`,
  `30–60`, `60–100 cm`) in `soil_property_depth_summary.csv` (35 rows).
- Properties: `BULKDENSITY`, `CARBON`, `CEC`, `CLAY`, `PHCALCIUMCHLORIDE`,
  `SAND`, `SILT`. All 7 per-property DOIs are preserved (also joined in the
  field table); `https://doi.org/10.25919/gxyn-pd07` is one of them.
- Examples (0–30 cm): Brentwood North clay **34.51%**, organic carbon
  **0.95%**, pH CaCl₂ **6.25**, texture `sandy clay loam`; Back of Stewarts
  clay **16.78%**, organic carbon **1.04%**, pH **5.13**, `sandy loam`;
  Rio Chanel clay **23.23%**, organic carbon **1.00%**, pH **5.49**,
  `sandy clay loam`. Property-depth example: organic carbon 0–5 cm mean
  1.8194%, 60–100 cm mean 0.2578%; bulk density 0–5 cm mean 1.3821 g/cm³,
  60–100 cm mean 1.5360 g/cm³.
- Flags: `not_ansis_site_profiles=true`, `decision_grade=false`,
  `use_scope=screening_level_soil_context_only`.
- **Limitation:** SLGA/ASF raster soil property context (approx. 90 m grid)
  aggregated to paddocks; not ANSIS site soil profile data and not a substitute
  for field sampling. Screening-level context only; not decision-grade for
  fertiliser, drainage, hydrology, erosion or soil-constraint decisions.

### Terrain (Copernicus GLO-30 DSM fallback)

- `terrain_field_context.csv`: **33 fields**, all with elevation/slope
  summaries populated. Source is Copernicus GLO-30 **DSM fallback** (30 m,
  acquisition date 2011-01-01); 33 fields carry DSM fallback, coarse-coverage
  and conditioning warnings; `dem_conditioning_status=skipped_backend_unavailable`.
- Examples: Brentwood North elevation 230.26–240.78 m, range 10.51 m, median
  slope 0.52%, p95 slope 6.93%; Back of Stewarts 361.86–427.81 m, range
  65.96 m, median slope 10.78%, p95 15.71%; Rio Chanel 237.81–256.96 m,
  range 19.15 m, median slope 0.61%, p95 7.22%; Woodlands 255.82–279.75 m,
  range 23.93 m, median slope 0.93%, p95 4.51%.
- Flags: `bare_earth_dtm=false`, `decision_grade=false`,
  `hydrology_proxy_outputs_omitted=true`,
  `erosion_proxy_outputs_omitted=true`, `ponding_proxy_outputs_omitted=true`;
  numeric ponding/erosion proxy areas are omitted.
- **Limitation:** screening-level context only from DSM fallback; elevations may
  include vegetation or structures and are not bare-earth DTM; all fields are
  unconditioned with coarse-coverage warnings. No drainage, hydrology, erosion
  or decision-grade terrain conclusions are supported.

## 7. Descriptive and exploratory relationship outputs

### Crop descriptive table

`hvvi_by_crop_descriptive.csv` has **15 rows** (3 DAS bands × 5 crops):
field-year counts, computed/insufficient/no-observation counts, total HVVI
observations, and descriptive summaries across field-year primary median
spatial CVs.

- Example 0–59 DAS: Canola median of field-year medians 19.749098% (IQR
  9.035307, 47 computed field-years, 190 obs); Wheat 18.141000% (IQR 9.469281,
  59 computed, 232 obs). These are descriptive summaries only, not rankings.
- **Sparse crops** (<10 field-years) are flagged:
  Barley 7, Faba Bean 3, Narrow Leaf Lupin 7 field-years. Their rows carry
  `sparse_crop_flag=true`, `comparative_claims_allowed=false` and a do-not-rank
  limitation.
- All 15 rows set `inferential_test_performed=false`,
  `p_value_calculated=false`, `ranking_performed=false`,
  `causal_claims_allowed=false`, `agronomic_prescription_provided=false`.

### Exploratory associations

`exploratory_hvvi_environment_associations.csv` has **24 rows** (3 DAS bands ×
8 environment variables: growing-season rain, GDD and mean temperature;
0–30 cm clay, organic carbon and pH; median slope and elevation range).
`exploratory_hvvi_environment_dataset.csv` has **447 rows** for the underlying
field-year-band dataset.

| Domain | Variables | Effective sample size by band | Missing environment values |
|---|---|---|---|
| Climate (farm-level SILO) | rain, GDD, mean temperature | 0–59: n=121; 60–119: n=140; 120–179: n=127 | 0 |
| Soil (SLGA/ASF raster) | clay, organic carbon, pH 0–30 cm | 0–59: n=118; 60–119: n=134; 120–179: n=122 | 3 / 6 / 5 |
| Terrain (GLO-30 DSM) | median slope, elevation range | 0–59: n=118; 60–119: n=134; 120–179: n=122 | 3 / 6 / 5 |

All rows report sample sizes (`n_field_years`, `n_paddocks`, `n_farms`,
`n_years`, `n_crops`, `n_farm_years`, `n_missing_environment_values`) and set
`relationship_is_descriptive_only=true`, `inferential_test_performed=false`,
`p_value_calculated=false`, `causation_implied=false`,
`ranking_performed=false`, `agronomic_prescription_provided=false`,
`crop_adjusted=false`. Descriptive Spearman/Pearson coefficients are retained
for review context only; no significance claims are made and small samples or
sparse crops are not interpreted as evidence.

- **Limitations:** climate context repeats farm-level values across paddocks
  within a farm-year (effective independent unit is farm-year); no paddock-level
  climate inference or long-term anomaly. Soil/terrain joins are static
  screening context; historical split-child paddocks (`Copperbella Creek`,
  `Hayshed`, `House`) have no separate soil/terrain row and are excluded from
  soil/terrain joins (`soil_terrain_join_eligible=false`, climate join remains
  present). No drainage/erosion/hydrology conclusions or agronomic
  prescriptions are supported.

## 8. Unit tests and repository validation

### Unit and runtime contract tests

Command:

```bash
/home/coder/my-farm-advisor-runtime/data-pipeline/.venv/bin/python -m unittest discover \
  -s my-farm-advisor/eda/row-crop-intelligence-dashboard/tests -v
```

Result: **31 tests ran, all passed (`OK`, 2.127s)** across
`tests/test_common_and_rules.py` and `tests/test_phase2_runtime_outputs.py`.
Coverage includes:

- thresholds, management scope, pasture labels/status, quality-flag precedence;
- DAS band boundaries (`0–59`, `60–119`, `120–179`; no 180+), n≥3 status rules
  and blank metrics for insufficient/no observations;
- primary median/IQR and supplementary mean/SD summaries, spatial-CV pixel-scale
  semantics and no temporal CV called HVVI;
- recomputation of **every computed HVVI band summary** from the persisted
  per-acquisition observations, plus cross-table reconciliation of managed
  field-years, acquisitions, coverage totals, pasture separation and environment
  limitations;
- workbook provenance/hash and duplicate checks, runtime boundary checks, and
  descriptive-only relationship flags.

### Repository validation

Command from repository root:

```bash
./scripts/validate.sh
```

Result: **44 pass, 0 warn, 0 fail — `RESULT: PASS`** (manifests, metadata,
forbidden paths/assets, markdown relative links and stale-reference checks).

### Generated/untracked hygiene

- Full runtime tables, caches, reports, workbook copy and historical boundary
  copies remain outside Git under the runtime namespace.
- `docs/phase-2-samples/` is **23 CSVs + README**, deterministically exported by
  `src/export_review_samples.py` (refreshed with the additive climate cutoff).
- No Phase 2 figures exist, so the figure-quality gate is not triggered.
- Working tree remains uncommitted on `assignment-4`; Phase 3 dashboard
  source/HTML and Stage 3B.2 refresh evidence remain outside Git or in the
  uncommitted working tree as documented in [phase-3-review.md](phase-3-review.md).

## 9. Outstanding data-quality issues and reconciliation notes

1. **2022 late-season coverage is sparse:** 120–179 DAS has only 7/25 computed
   field-years (14 insufficient, 4 `no_observations`). This is reported as
   coverage/status, not filled or hidden; downstream views must display the
   status and sample size.
2. **2024 early-band coverage is lower:** 0–59 DAS has 17/34 computed (17
   insufficient), reflecting limited per-field-year observation counts in that
   band. Other 2024 bands are 34/34 computed.
3. **2026 calendar year is partial:** 6 `2026:calendar_year` climate rows cover
   354/365 days through the common reporting cutoff 2026-12-20 and are flagged
   `period_complete=false`; growing-season rows are complete.
4. **Sparse crops:** Barley (7), Faba Bean (3) and Narrow Leaf Lupin (7)
   field-years are flagged; descriptive rows must not be ranked or used for
   comparative claims.
5. **Soil/terrain join coverage:** 33 current fields have soil/terrain context;
   historical split children (`Copperbella Creek`, `Hayshed`, `House`) do not
   have separate rows and are excluded from soil/terrain joins, leaving 3/5/6
   missing environment values in the 0–59/60–119/120–179 association rows.
6. **Terrain is screening-only:** all 33 fields use the Copernicus GLO-30 DSM
   fallback with coarse-coverage and conditioning warnings; conditioning is
   `skipped_backend_unavailable`; ponding/erosion proxy outputs are omitted and
   terrain is not decision-grade.
7. **Established pasture is Kanoona-only** (10 field-years, Apr 1–Nov 30
   calendar window); it is intentionally not comparable to or ranked against
   crop DAS HVVI. Sown pasture remains calendar NDVI context only.
8. **Phase 0 reconciliation nuance (not a blocker):** Phase 0's 30-day scene
   observations used runtime/merged geometry (`n_px` 3004/1973 for two Kanoona
   2024 fields), while Phase 2 uses approved historical 2022–2024 geometry
   (`n_px` 1344/1233). This changes only the 0–59 band attribution by one
   observation for two field-years: `kanoona 2024 Copperbella` Canola Phase 2
   n=2 vs Phase 0 n=1, and `kanoona 2024 Oat Paddock` Wheat Phase 2 n=1 vs
   Phase 0 n=2. Both remain `insufficient_observations`; all band totals
   (475/572/574), computed counts (121/140/127) and status counts match Phase 0.
9. **Crop-history reconciliation:** 6 workbook-vs-runtime conflicts were
   resolved to the workbook; 6 merged-child rows were deduplicated; canonical
   measured geometry is used rather than shapefile text area attributes (66.39 ha total
   attribute difference across managed 2022–2024 fields).
10. **Stage 3B.2 SILO refresh disclosures:** base history through 2026-11-30 is
    preserved and only approved new dates 2026-12-01–2026-12-20 are appended by
    the additive overlay. The SILO response's 718 historical value changes
    (evap_pan/rain/tmax/tmin across six farms on 2025-12-20–2026-11-29; 0
    historical source-code changes) are quarantined and not applied. New-date
    source-code flags on 2026-12-20 (tmax=75, evap_pan=75, radiation=25 vs
    historical modes 25/25/42) are preserved as delivered and disclosed. No
    interpolation, estimation or fabricated future observations are used.

## 10. Review-gate decision

The Phase 1/2 data foundation is ready for review against the approved rules.
The approved additive-only Stage 3B.2 SILO refresh is applied to the climate
context table and affected dashboard outputs; the Phase 3 dashboard is
implemented in the working tree (see [phase-3-review.md](phase-3-review.md)).
Stage 3C UX redesign has not started. No Git commit has been made; stop here
and await user review.
