# Phase 2 methodology — Row Crop Intelligence Dashboard

This document records the implemented Phase 1/2 data-build rules. It is the
concise methodology companion to the actual-output review in
[phase-2-review.md](phase-2-review.md) and the full build guide in
[../GUIDE.md](../GUIDE.md).

## 1. Runtime boundary and provenance

* Shared runtime root resolution: explicit `--runtime-root`, then
  `$DATA_PIPELINE_DATA_ROOT`, then `~/my-farm-advisor-runtime`. The project
  namespace is `${shared}/row-crop-intelligence-dashboard/` with `inputs/`,
  `derived/tables/`, `derived/cache/` and `reports/`.
* Existing `data-pipeline` grower inputs, manifests, rasters and derived outputs
  are read-only. Nothing is written into the data-pipeline tree.
* `src/prepare_inputs.py` copies the grower workbook into runtime
  `inputs/Planting dates.xlsx` and records SHA-256 plus source metadata in
  `inputs/provenance.json`; the original is never modified. Historical boundary
  sources `au_shp_2022`–`au_shp_2025` are copied into
  `inputs/historical_boundaries/` with per-file hashes and `original_modified=false`.
* Build order: `prepare_inputs.py` (once) → `run_phase1_phase2.py` (calls crop
  history → NDVI acquisitions → HVVI → environment → relationships) →
  `export_review_samples.py` (small documentation slices). Full derived outputs
  and caches remain outside Git.

## 2. Crop history, geometry and management scope

* The grower workbook `Planting dates.xlsx` is authoritative for crop, variety
  and sowing date. Runtime `field-crops.csv` is reconciled and reported, but
  workbook values win; six 2022–2026 crop conflicts are resolved to the workbook.
* Management terms determine which farm-years are managed: Brentwood from 2024,
  Woodlands from 2025, Rio through 2025, and Caroleese/Kanoona/Tullokan for all
  audited years (2022–2026). The result is **164 managed physical field-years**
  (149 sown crop, 10 established pasture, 5 sown pasture).
* Pasture is labelled `Pasture – Annual Pasture`. Established pasture (workbook
  pasture with no sowing date) keeps a null sowing date and status
  `sowing_date_not_applicable_established_pasture`. Pasture with a recorded
  sowing date is `sown_pasture`. All pasture is excluded from DAS-based HVVI.
* **Canonical geometry/area rule:** 2022–2024 use the Assignment 2 historical
  shapefile geometry for the physical record, including Kanoona split children
  (`Copperbella Creek`, `Hayshed`, `House`); 2025–2026 use the current runtime
  merged geometry, counting merged fields once. Six 2025–2026 Kanoona workbook
  child rows are verified identical to their parent and not counted as separate
  field-years.
* Areas are measured from geometry in EPSG:3577 (hectares), not from shapefile
  text attributes. Merged 2025 geometry differs from the sum of 2022–2024 child
  geometries by 0.97 ha (Copperbella), 0.01 ha (Lane Lucerne) and 0.28 ha
  (Oat Paddock).

## 3. Per-acquisition Sentinel-2 NDVI extraction

* Every on-disk NDVI raster for each managed field-year is re-read and
  summarised over the canonical paddock polygon. Rasters are the data-pipeline's
  SCL cloud/shadow-masked NDVI products; the extractor filters masked/nodata
  pixels and performs no interpolation, smoothing or gap filling.
* Polygon masking uses rasterisation with `all_touched=False` and transforms
  polygon geometry to the raster CRS when needed. Each acquisition records the
  raster CRS/size, expected polygon pixels, valid pixel count `n_px`, valid
  fraction, masked fraction, mean, spatial SD (ddof=1), spatial CV, p10/p50/p90,
  scene date/cloud cover/status and quality flags.
* Approved thresholds:
  * `valid_fraction >= 0.5`;
  * `n_px >= 250`;
  * base-valid = both pass;
  * HVVI-eligible = base-valid **and** spatial NDVI mean `>= 0.1`.
* Quality flag precedence: `zero_valid_pixels` → `excluded_valid_fraction_below_0.5`
  → `excluded_n_valid_px_below_250` → `base_valid_low_green_excluded_from_hvvi`
  → `hvvi_eligible`. Base-valid low-green observations remain in calendar NDVI
  context but are excluded from HVVI.
* Calendar-date NDVI series and field-year gap metrics (median/max gap days,
  count of gaps >30 days for all scenes, base-valid and HVVI-eligible series)
  are retained explicitly with `interpolation_applied=false`. No acquisition
  gaps are hidden.
* Per-field-year acquisition caches are written under
  `derived/cache/ndvi_acquisitions/` with a manifest that records thresholds,
  geometry hashes, masking rules and scene signatures; reruns reuse matching
  caches.

## 4. Spatial HVVI methodology

* **HVVI is spatial, not temporal.** For each valid acquisition:

  ```
  spatial CV (%) = (spatial SD of valid paddock NDVI pixels / spatial mean NDVI) × 100
  ```

  Spatial SD uses ddof=1. A temporal CV across acquisition dates is never
  calculated or called HVVI.
* HVVI is evaluated only for **sown crop** field-years and only in the approved
  DAS bands **0–59, 60–119, 120–179** days after sowing. No HVVI is calculated at
  180 DAS or later. DAS uses calendar-day differences from the workbook sowing
  date.
* Within each field-year × 60-day DAS band, per-acquisition spatial CVs are
  summarised with:
  * **primary:** median + IQR (Q1, Q3, IQR = Q3 − Q1);
  * **supplementary:** mean + SD (ddof=1);
  * plus min/max and support DAS/date metadata.
* A summary requires **≥3 valid HVVI observations** in that field-year-band:
  `n=0` → `no_observations`; `n=1–2` → `insufficient_observations`; `n≥3` →
  `computed`. Metrics are blank when not computed.
* **Pasture rules:** all pasture is excluded from DAS-based HVVI. Established
  pasture receives a separate season-long calendar-window spatial HVVI using
  valid acquisitions from **April 1 to November 30** inclusive for each
  established-pasture field-year; it is labelled separately, flagged
  `comparable_to_crop_das_hvvi=false` and `ranked_with_crop_das_hvvi=false`, and
  is never ranked against crop DAS HVVI. Sown pasture stays in calendar NDVI
  context only with no HVVI. No monthly pasture HVVI is calculated.

## 5. Climate, soil and terrain context

* **Climate:** SILO farm-level daily rainfall/temperature context for 2022–2026
  is summarised for calendar-year and growing-season (Apr 1–Nov 30, 244 days)
  periods: rainfall totals/days/max, mean/max/min temperatures, GDD base 0 °C
  and threshold days. Context is farm-level only; no paddock-level climate
  differences are implied. No long-term anomalies/percentiles are calculated
  because the inputs contain no historical baseline. Base runtime weather
  history through 2026-11-30 is read-only from `data-pipeline` and preserved
  unchanged. An optional approved additive overlay
  (`derived/weather_refresh/weather_daily_overlay.csv` with its manifest;
  refresh_id `20261221`, product `RXNJE`, same variables/units, no estimation
  or interpolation) appends only new dates 2026-12-01–2026-12-20 (20 days ×
  6 farms = 120 rows) after the preserved cutoff; no historical row is
  overwritten and no future date is admitted. Periods use the common reporting
  cutoff 2026-12-20 (per-farm coverage equal). 2026 calendar-year rows are
  partial at **354/365 days** and flagged `period_complete=false`; all 30
  growing-season rows remain complete (244/244). Historical SILO revisions in
  the refresh response (718 value changes across 6 farms, 0 source-code
  changes; `evap_pan`, `rain`, `tmax`, `tmin`) are quarantined and **not
  applied**. Source-code flags on new dates (2026-12-20 only: `tmax=75`,
  `evap_pan=75`, `radiation=25`) are preserved as delivered and disclosed.
* **Soil:** audited SLGA/ASF raster soil property context (approx. 90 m) covers
  7 properties × 5 depths (0–5, 5–15, 15–30, 30–60, 60–100 cm) = 35
  property-depth summaries across 33 fields. Per-property DOIs are preserved.
  These are raster-derived screening estimates, explicitly **not ANSIS site soil
  profiles** and `decision_grade=false`; they are not for fertiliser, drainage,
  hydrology or erosion decisions.
* **Terrain:** Copernicus GLO-30 DSM fallback (30 m, acquisition date
  2011-01-01) supplies screening-level elevation and slope summaries for 33
  fields. Every field carries DSM fallback and coarse-coverage warnings, and
  conditioning is `skipped_backend_unavailable`. DSM is not bare-earth DTM.
  Advisory ponding/erosion proxy areas are omitted; no drainage, hydrology,
  erosion or decision-grade terrain conclusions are supported.

## 6. Descriptive and exploratory relationships

* Crop descriptive tables summarise field-year-band primary spatial HVVI
  medians across crops (15 rows = 3 bands × 5 crops). Sparse crops
  (Barley 7, Faba Bean 3, Narrow Leaf Lupin 7 field-years) are flagged and must
  not be ranked or compared; comparative claims are disabled for them.
* Exploratory associations cover 3 bands × 8 environment variables: SILO
  growing-season rain/GDD/mean temperature (farm-year repeated across paddocks),
  SLGA/ASF clay/organic carbon/pH 0–30 cm, and Copernicus DSM median slope/
  elevation range. Every row reports sample sizes (field-years, paddocks, farms,
  years, crops, farm-years, missingness) and limitations.
* Outputs are descriptive/exploratory only: no inferential tests, p-values,
  significance claims, rankings, crop adjustment, causal language or agronomic
  prescriptions. Historical split-child paddocks have no separate soil/terrain
  context row and are excluded from soil/terrain joins; climate remains
  farm-level.
* Correlation coefficients (Spearman/Pearson) are reported only as descriptive
  summaries where `n>=3` and both series vary; small samples or sparse crops are
  not interpreted.

## 7. Verification

* Pure unit tests cover thresholds, management scope, pasture labels, quality
  flag precedence, DAS band boundaries (no ≥180), n≥3 statuses, median/IQR and
  mean/SD summaries, no temporal CV, weather completeness/leap days and
  descriptive-only relationship rules.
* Runtime contract tests reconcile actual tables against the approved counts
  (164 managed field-years, 2,611 acquisitions, 2,453 base-valid, 2,422
  HVVI-eligible, 447 DAS band rows, 1,621 DAS observations, 152 established
  pasture observations, 60 climate rows, 33 soil/terrain fields), recompute
  every computed HVVI summary from per-acquisition observations, and check
  limitations/flags.
* Run from the repository root after Phase 2 changes:

  ```bash
  ./scripts/validate.sh
  ```
