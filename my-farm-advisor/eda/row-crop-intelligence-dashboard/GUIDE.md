# Row Crop Intelligence Dashboard guide

> **22 Dec 2026 farmer-facing UI rescue (supersedes earlier presentation details).**
> The offline dashboard template, CSS and client app were rebuilt to the
> 22 Dec 2026 farmer-facing brief. The five sections are now titled
> **Your farm at a glance**, **Crop history**, **Crop development**,
> **Climate & landscape** and **Farm insights**, with the farmer-facing palette
> (navy `#02163B`/`#20346C`, mint `#1FC287`/soft mint `#DDF5EC`, page
> `#F4F7FB`, crop colours Wheat `#20346C`, Canola `#1FC287`, Barley `#F5B700`,
> Narrow Leaf Lupin `#EF8275`, Faba Bean `#8A8AC4`, historical pasture
> `#B7C1CC`). Developer-only validation/governance/cohort/query/provenance
> disclosures and raw tables are removed from the rendered interface (including
> disclosures), and pasture analysis UI is excluded from Crop development.
> The validated analytical payload, thresholds, safeguards and historical
> tables remain intact; new KPIs and Farm insights cards are computed
> deterministically from that payload. A recoverable pre-rescue copy is at
> `${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/row-crop-intelligence-dashboard/stage3d/pre_rescue_backup_20261222/`.
> The manual rendered visual review of the Stage 4A/4B dashboard was accepted
> on 22 Dec 2026. Automated browser regression is complete, subject to final
> verification; a comprehensive human accessibility assessment has not been
> performed and formal WCAG certification is not claimed, so the combined
> visual/accessibility gate is not fully passed. The final rendered interface
> presents only the five farmer-facing sections; structured queries,
> exploratory associations, rotation-transition summaries, pasture analysis
> and terrain records remain in the embedded payload/core and are not
> additional rendered panels. No commit, push, merge or PR has been made;
> changes await approval.
>
> **Stage 4A presentation repairs and Stage 4B field-season intelligence** are
> implemented. Stage 4A delivers shared Plotly lifecycle/deferral/resize,
> static hover contracts, per-farm HVVI/soil map panels on shared scales and
> the approved ramps/farm identity colours. Stage 4B delivers the four-panel
> field-season hero (`#chart-climate-ndvi-rain`: NDVI with p10–p90 band and
> gap/excluded-observation breaks, daily rainfall bars + cumulative rainfall on
> `y5` overlaying `y2`, temperature range/mean with 30 °C/0 °C reference-line
> shapes, cumulative heat from recorded sowing with days-after-sowing context),
> up to six event callouts across six event families, `layout.meta.field_season`
> summaries, and the read-only additive daily-weather payload
> (`environment.daily_weather`, schema `phase3-dashboard-daily-weather-v1`) with
> `thresholds.field_season_events` and relative-path-only provenance. No stage
> inference, Zadoks model or stage ribbon is rendered; days after sowing is
> never abbreviated in UI. Payload is `phase3-dashboard-payload-v2`,
> `meta.stage="4B"`. Evidence is under runtime
> `stage3d/stage4b_browser_20261222/` and the Stage 4A checkpoint is
> `stage3d/stage4a_checkpoint_20261222/`.

Operational guide to the Phase 1/2 data build and the Phase 3 offline
dashboard. For methodology detail and actual results, see
[docs/phase-2-methodology.md](docs/phase-2-methodology.md),
[docs/phase-2-review.md](docs/phase-2-review.md),
[docs/phase-3-methodology.md](docs/phase-3-methodology.md) and
[docs/phase-3-review.md](docs/phase-3-review.md).

## 1. Runtime resolution

`src/common.py` resolves paths in this order:

1. explicit `--runtime-root` argument;
2. `$DATA_PIPELINE_DATA_ROOT` (shared runtime root);
3. fallback `~/my-farm-advisor-runtime`.

The project namespace is:

```text
<shared>/row-crop-intelligence-dashboard/
  inputs/               # staged workbook, provenance, historical boundaries, plotly/ cache
  derived/tables/       # 25 validated Phase 2 CSVs (read only for Phase 3; climate refreshed additively)
  derived/weather_refresh/  # approved additive SILO overlay (120 rows) + manifest/quarantine metadata
  derived/cache/
  reports/              # Phase 2 + monthly climate manifest + dashboard reports/provenance
  dashboard/            # generated offline HTML (all + six farm views)
  submission_package/   # portable submission export (7 HTMLs, README, SUPPLEMENTARY_DASHBOARD_INFORMATION.md, AI_USAGE.md, reports, licence, SHA-256)
  stage3b/, stage3b2/   # earlier browser regression, refresh baseline snapshot and quarantine evidence
  stage3c2/             # monthly climate baseline snapshot and extension evidence
  stage3d/              # Stage 3D/3E evidence, Stage 4A checkpoint and Stage 4B browser results/screenshots
```

`<shared>/data-pipeline/` is read-only. The build never writes there.
`RuntimePaths` exposes `inputs`, `tables`, `cache`, `reports`,
`historical_boundaries_dir` and the data-pipeline grower root.

## 2. Build order

Run from this directory with the runtime Python:

```bash
# Use your environment's runtime Python (with pipeline dependencies) and set
# DATA_PIPELINE_DATA_ROOT if not using ~/my-farm-advisor-runtime.
PY="${PYTHON:-/path/to/runtime/python}"

# 1. Stage runtime inputs and provenance (idempotent; original files untouched)
$PY src/prepare_inputs.py

# 1b. Optional controlled additive SILO refresh (requires SILO_EMAIL in the
# process environment only; caller identity is never written/logged):
#     validates coverage/chronology/schema/units/duplicates/history, quarantines
#     historical revisions (never applies them), and promotes only approved new
#     dates after preserved history into derived/weather_refresh/.
$PY src/silo_refresh.py

# 2. Full Phase 1/2 build with acquisition cache reuse and approved overlay
$PY src/run_phase1_phase2.py

# 3. Small deterministic review slices under docs/phase-2-samples/
$PY src/export_review_samples.py

# 4. Stage 3C.2 additive monthly climate table + companion manifest
$PY src/build_monthly_climate.py

# 5. Phase 3 offline dashboards + portable package
$PY src/build_dashboard.py --export-package
# (or one view: $PY src/build_dashboard.py --farm all|kanoona|...)

# 6. Unit, runtime contract and Phase 3 tests
$PY -m unittest discover -s tests -v
node --test tests/dashboard_core.test.js tests/dashboard_ui.test.js
# Stage 4A/4B real-browser suite (external Playwright/Chromium; output stage3d/stage4b_browser_20261222/)
node tests/browser/rescue_smoke.js
# Earlier Stage 3D/3E browser suite retained for baseline checks (output stage3d/)
node tests/browser/stage3b_regression.js
```

Then from the repository root run `./scripts/validate.sh`.

## 3. Modules

| Module | Responsibility |
|---|---|
| `src/common.py` | thresholds, DAS bands, pasture labels/status, management scope, runtime paths, CSV/JSON writers, SHA-256 |
| `src/prepare_inputs.py` | copies workbook and `au_shp_2022`–`au_shp_2025` into runtime `inputs/`; records hashes, originals untouched |
| `src/build_crop_history.py` | 164 managed field-years, canonical geometry/areas, workbook-vs-runtime conflicts, merged-child duplicate checks, management scope, season area |
| `src/build_ndvi_acquisitions.py` | re-reads each on-disk NDVI raster over canonical paddock polygon; writes per-acquisition rows, coverage and per-field-year caches |
| `src/build_hvvi.py` | spatial CV per eligible acquisition; 60-day DAS band summaries; established-pasture calendar-window summaries; coverage tables |
| `src/build_environment.py` | SILO climate context (validated base + optional approved additive overlay), SLGA/ASF soil property-depth summaries, Copernicus DSM terrain context |
| `src/silo_refresh.py` | Controlled additive-only SILO refresh: staged full-history validation, history preservation, historical revision quarantine, common-cutoff overlay promotion and evidence reports; memory-only `SILO_EMAIL` |
| `src/build_relationships.py` | crop descriptive summaries and exploratory HVVI–environment associations with sample sizes |
| `src/run_phase1_phase2.py` | orchestrates the five builders, writes table manifest and run summary |
| `src/export_review_samples.py` | selects representative field-years and copies deterministic slices to `docs/phase-2-samples/` |
| `tests/test_common_and_rules.py` | pure rule/contract tests |
| `tests/test_phase2_runtime_outputs.py` | runtime table reconciliation and recomputation tests |
| `src/dashboard_data.py` | validated Phase 2 payload (`phase3-dashboard-payload-v2`, `meta.stage="4B"`), cohort governance, peer matching, missingness, farm scoping, pasture separation, Stage 4B daily-weather payload (`phase3-dashboard-daily-weather-v1`) and event thresholds, relative-path-only provenance |
| `src/dashboard_geometry.py` | display-only local-metre EPSG:3577 geometry for the 164 managed field-years |
| `src/dashboard_narratives.py` | deterministic evidence-linked narratives, prohibited-claim scanner, structured query catalog |
| `src/dashboard_html.py` | safe inline payload and script rendering into the HTML template |
| `src/build_dashboard.py` | CLI build, pinned Plotly v3.3.1 verification/download, build reports/provenance (including payload size metadata), package export |
| `src/dashboard_assets/` | offline template, CSS theme, pure client-side core and Plotly.js application UI (Stage 4A lifecycle/hover contracts, per-farm maps; Stage 4B four-panel field-season hero and event callouts) |
| `src/build_monthly_climate.py` | Stage 3C.2 additive monthly climate table/manifest builder, provenance adjudication and monthly↔daily/seasonal reconciliation |
| `tests/test_phase3_dashboard.py`, `tests/test_monthly_climate.py`, `tests/dashboard_core.test.js`, `tests/dashboard_dom_harness.js`, `tests/dashboard_ui.test.js` | Phase 3 integrity, fidelity, governance, geometry, determinism, portability, preservation, monthly climate contract, Stage 4B daily-weather payload/thresholds and UI DOM-harness tests |
| `tests/browser/rescue_smoke.js` | Stage 4A/4B offline real-browser regression (Playwright/Chromium installed externally; results/screenshots under runtime `stage3d/stage4b_browser_20261222/`) |
| `tests/browser/stage3b_regression.js` | Earlier Stage 3D/3E real-browser suite retained for baseline continuity (results/screenshots under runtime `stage3d/`) |

## 4. Output tables (25 CSVs)

### Crop history and geometry

- `crop_history_managed.csv` — canonical 164 managed field-years.
- `workbook_records_all.csv` — all workbook rows as read.
- `management_scope_by_farm_year.csv` — managed vs context-only farm-years.
- `season_area_by_year.csv` — managed area/record counts by year.
- `season_area_by_crop_year.csv` — area and field-year counts by crop-year.
- `boundary_area_reconciliation.csv` — measured vs shapefile attribute areas,
  merge geometry changes and duplicate row counts.
- `crop_conflicts_workbook_vs_runtime.csv` — six conflicts, resolved to workbook.
- `merged_child_duplicate_checks.csv` — six 2025–2026 Kanoona child rows
  verified identical to parents and not counted separately.

### NDVI acquisition layer and cache

- `ndvi_acquisitions_all.csv` — every per-acquisition observation for all 164
  field-years, including calendar-date metadata, geometry/boundary source,
  `interpolation_applied=false`, valid/base/HVVI flags, quality flags, DAS,
  DAS band and spatial CV.
- `ndvi_field_year_coverage.csv` — one row per field-year with counts and
  all-scene/base-valid/HVVI-eligible gap metrics.
- `derived/cache/ndvi_acquisitions/*.csv` — 164 field-year caches plus
  `manifest.json` with thresholds, geometry hashes and scene signatures.

### HVVI

- `hvvi_das_observations.csv` — HVVI-eligible sown-crop observations with
  spatial CV and DAS band.
- `hvvi_das_band_summary.csv` — 447 field-year × band rows with status,
  primary median/Q1/Q3/IQR, supplementary mean/SD, min/max and support.
- `hvvi_das_coverage_overall.csv`, `hvvi_das_coverage_by_year.csv`,
  `hvvi_das_coverage_by_crop.csv` — coverage and status counts.
- `hvvi_pasture_established_calendar_summary.csv` — 10 established-pasture
  field-years with Apr 1–Nov 30 calendar-window spatial HVVI.
- `hvvi_pasture_established_calendar_observations.csv` — 152 supporting
  established-pasture observations.
- `hvvi_pasture_scope.csv` — all 15 pasture field-years: 10 established
  calendar HVVI, 5 sown pasture context only.

### Environment

- `climate_farm_season_context.csv` — 60 farm-year-period rows (6 farms ×
  5 years × calendar year + growing season), completeness flags, overlay
  refresh metadata (`common_reporting_cutoff=2026-12-20`,
  `history_preserved_through=2026-11-30`, `weather_overlay_applied=true`,
  `weather_overlay_refresh_id=20261221`, coverage equality), refreshed 2026
  calendar-year metrics (354/365 days partial) and limitations.
- `soil_field_context.csv` — 33 current fields with 0–30 cm headline properties,
  texture, DOIs, screening flags and limitations.
- `soil_property_depth_summary.csv` — 35 property × depth rows (7 properties ×
  5 depths) with pixel and field-mean summaries.
- `terrain_field_context.csv` — 33 fields with elevation/slope summaries,
  DSM fallback, warning and omission flags, and limitations.

### Descriptive and exploratory

- `hvvi_by_crop_descriptive.csv` — 15 crop × band rows with sparse flags and
  no inferential/ranking/causal/prescription flags.
- `exploratory_hvvi_environment_associations.csv` — 24 band × environment
  variable rows with sample sizes and limitations.
- `exploratory_hvvi_environment_dataset.csv` — 447 field-year-band rows used
  for associations, with join-eligibility flags for split children.

### Reports

`reports/` contains `ndvi_acquisition_build_report.json`,
`hvvi_build_report.json`, `hvvi_method_contract.json`,
`environment_build_report.json`, `relationships_build_report.json`,
`table_manifest.json` and `phase1_phase2_run_summary.json`, plus Phase 3
`dashboard_build_report_<scope>.json`, `dashboard_provenance_<scope>.json`
and `dashboard_build_report_all_views.json`.

## 5. Crop-history and geometry rules

- Workbook is authoritative for crop, variety and sowing date. Runtime
  `field-crops.csv` differences are reported, not applied.
- Management scope determines managed farm-years (Brentwood 2024+, Woodlands
  2025+, Rio through 2025; Caroleese/Kanoona/Tullokan all audited years).
  Out-of-scope farm-years remain climate context only.
- 2022–2024 use historical Assignment 2 shapefile geometry (including Kanoona
  split children `Copperbella Creek`, `Hayshed`, `House`); 2025–2026 use
  current runtime merged geometry, counting merged fields once.
- Areas are measured from geometry in EPSG:3577 (ha). Shapefile text area
  attributes differ and are reported for reconciliation only.
- Established pasture = workbook pasture with no sowing date. Sown pasture =
  workbook pasture with a recorded sowing date.

## 6. NDVI extraction and quality control

- For each managed field-year, read every available NDVI raster under the
  existing data-pipeline sentinel year directory and mask to the canonical
  paddock polygon (`all_touched=False`, transform to raster CRS where needed).
- Record raster CRS/size, expected pixels, valid `n_px`, valid/masked fractions,
  NDVI mean, spatial SD (ddof=1), spatial CV, p10/p50/p90, scene date/cloud
  cover/status and quality flag.
- Thresholds: `valid_fraction >= 0.5`, `n_px >= 250`; base valid passes both.
  HVVI eligible = base valid and spatial NDVI mean `>= 0.1`.
- Quality flag precedence: `zero_valid_pixels` →
  `excluded_valid_fraction_below_0.5` → `excluded_n_valid_px_below_250` →
  `base_valid_low_green_excluded_from_hvvi` → `hvvi_eligible`.
- No interpolation, smoothing or gap filling. Calendar series and gaps stay on
  acquisition dates.
- Caches are reused when version, thresholds, geometry hash and inputs match.

## 7. Spatial HVVI and pasture rules

- Per eligible acquisition: `spatial CV (%) = (spatial SD / spatial mean) × 100`.
- Sown crop only, DAS bands `0–59`, `60–119`, `120–179`; no 180+ DAS.
- Per field-year-band: median + IQR primary, mean + SD supplementary, with
  min/max and support DAS/dates. Require ≥3 observations; blank metrics otherwise.
- All pasture excluded from DAS HVVI. Established pasture: separate Apr 1–Nov 30
  calendar-window spatial HVVI, `comparable_to_crop_das_hvvi=false`,
  `ranked_with_crop_das_hvvi=false`. Sown pasture: calendar NDVI context only.
  No monthly pasture HVVI and no temporal CV called HVVI.

## 8. Environment and exploratory rules

- Climate: SILO farm-level daily context summarised for calendar-year and
  growing-season (Apr 1–Nov 30) periods; shared base history through 2026-11-30
  is preserved and the approved additive overlay appends only new dates
  2026-12-01–2026-12-20 (common reporting cutoff 2026-12-20). 2026
  calendar-year rows cover 354/365 days (`period_complete=false`); growing-season
  rows remain complete (244/244). Historical revisions (718 value changes on
  2025-12-20–2026-11-29; 0 source-code changes) are quarantined and not applied;
  new-date source-code flags on 2026-12-20 (`tmax=75`, `evap_pan=75`,
  `radiation=25`) are preserved as delivered and disclosed. No anomalies or
  percentiles; no estimation/interpolation.
- Soil: SLGA/ASF raster summaries for 7 properties × 5 depths; preserve
  per-property DOIs; `not_ansis_site_profiles=true`, `decision_grade=false`.
- Terrain: Copernicus GLO-30 DSM fallback 30 m, acquisition 2011-01-01;
  DSM/coarse/conditioning warnings on all 33 fields,
  `dem_conditioning_status=skipped_backend_unavailable`, proxy outputs omitted.
- Descriptive/exploratory outputs report sample sizes and limitations; split
  children are excluded from soil/terrain joins; no inference, ranking,
  causation or agronomic prescriptions.

## 9. Verification and review

- Run unit + runtime contract tests as shown above. The runtime tests
  reconcile counts, recompute every computed HVVI summary from observations,
  check pasture separation, environment limitations, workbook provenance and
  runtime boundary.
- Export samples with `src/export_review_samples.py`. Selected field-years:
  `kanoona 2025 Copperbella`, `kanoona 2022 Copperbella`,
  `kanoona 2023 Hayshed`, `rio 2022 Rio Chanel`; established pasture
  `kanoona 2024 Pump Lane`, `kanoona 2023 Back of Stewarts`.
- The full Phase 2 review is in [docs/phase-2-review.md](docs/phase-2-review.md).
- Stage 3B.2 baseline snapshot is at runtime `stage3b2/baseline/`; refresh
  validation at `stage3b2/refresh/20261221/`; quarantined historical revision
  CSVs under `stage3b2/refresh/20261221/quarantine/`. Shared `data-pipeline`
  and `au-paddocks` inputs remain unchanged.

## 10. Phase 3 offline dashboard

- Build with `src/build_dashboard.py --farm all` or `--farm <slug>`;
  `--build-all-views` builds all seven views and `--export-package` also writes
  the portable package under runtime `submission_package/` (7 HTMLs, `README.md`,
  `SUPPLEMENTARY_DASHBOARD_INFORMATION.md`, `AI_USAGE.md`, `build_report.json`,
  `provenance.json`, Plotly MIT licence and SHA-256 sums; primary entry point
  is `row_crop_intelligence_dashboard_all.html`). No raw datasets or boundaries
  enter the package.
- Each HTML embeds Plotly.js v3.3.1, CSS, application JS and deterministic JSON
  payload; it works from `file://` with no server, external fonts, tiles or
  network requests.
- Five unnumbered sections (farmer-facing headings **Your farm at a glance**,
  **Crop history**, **Crop development**, **Climate & landscape**, **Farm
  insights**; legacy/protected IDs and controls retained).
- Stage 3D final approved palette and UX (see
  [docs/phase-3-design.md](docs/phase-3-design.md)): navy `#02163B`/`#20346C`,
  mint `#1FC287`/`#3AD49C`, canvas/surface `#F4F7FB`/`#FFFFFF`, text
  `#0B1B34`/`#4A5B73`, borders `#D9E2EC`, muted-on-dark `#B9C7DA`, rainfall
  `#5794D0`, vegetation `#167C80`, temperature coral `#EF8275`, soil `#B08968`;
  crops Wheat `#20346C`, Canola `#1FC287`, Barley `#F5B700`, Narrow Leaf Lupin
  `#EF8275`, Faba Bean `#8A8AC4`, historical pasture `#B7C1CC`. System-first
  sans, solid fills, direct labels/units, legends, status glyphs and accessible
  `<details>` for secondary detail; no hatch/pattern encodings.
- Overview: full-width map exploration (desktop ~2–3 map cards, mobile
  single-map selector), all-farm latest season shows the five farms with
  recorded data and explains Rio's 2026 absence while 2025 records stay
  accessible; four headline KPIs summarise managed area, active farms, paddocks
  and crop types (excluding pasture), alongside the crop-mix donut, annual
  crop-area chart and crop-coloured maps; exact-precision detail is available
  in secondary detail; historical pasture is understated.
- Crop History: annual crop-composition chart and colour-coded rotation timeline
  primary (with boundary-change symbol); sowing/variety exploration below;
  rotation-transition summaries remain in the payload/core for supported
  insight cards only, with Kanoona historical split-child safeguards preventing
  unsupported transitions or double counting; no standalone transition
  table/chart is rendered.
- Crop Development: default populated chart uses compatible focused paddock or
  first suitable alphabetical paddock with base-valid NDVI; up to three paddocks
  (`ndvi-compare-one`/`ndvi-compare-two` restricted same farm/year/crop);
  traces identified by farm/crop/paddock/season; 30-day line breaks with no
  interpolation/bridging; the final interface presents HVVI values side by side
  via per-farm map panels, neutral alphabetical dot plot and paddock table; the
  underlying core retains restricted descriptive comparison rules (same
  farm/year/crop/DAS band/domain with sufficient observations, percentage-point
  differences only, blocked for missing/insufficient) but does not render a
  separate comparison panel or query form; exact HVVI copy retained.
- Climate & Landscape: four-panel field-season hero `chart-climate-ndvi-rain`
  on one shared calendar axis — paddock NDVI (base-valid, p10–p90 band,
  breaks for >30-day gaps and excluded observations), daily rainfall bars with
  cumulative rainfall on `y5` overlaying `y2`, temperature range/mean with
  30 °C/0 °C reference-line shapes, and cumulative heat (GDD base 0) from
  recorded sowing with days-after-sowing context (never abbreviated in UI); up
  to six event annotations selected by severity across six families with
  `layout.meta.field_season` summaries, no stage inference/ribbon and no causal
  claim; seasonal/monthly `chart-climate-monthly-rain`/`-temp` charts derive
  partial labels/completeness from validated monthly payload metadata
  (`December rainfall · 1–20 December`, `2026 year to date · 20 December 2026`);
  cross-farm selections never sum/average rainfall; complete growing-season
  comparisons default; selectable soil depth profiles use only existing audited
  per-field property-depth statistics, discrete source depths (no smooth fitted
  curves), unweighted-mean farm summary with paddock count/range/median and
  paddock resolution/pixel support/coverage/limitations/`decision_grade=false`;
  no historical/split-child attribution and no fertiliser/drainage/erosion/
  hydrology/soil-constraint recommendations.
- Farm Insights: nine-template deterministic library (not nine cards), up to
  five primary insights (one prominent feature plus supporting cards and
  progressive disclosure), no quota filler, claim safeguards by theme,
  evidence-linked non-prescriptive management considerations and
  `Explore your data` collapsed/secondary; empty scope callout and suppressed
  library rows. Structured query functions remain in the embedded core/payload
  only and are not rendered as a query form.
- Cohort status/comparison/paddock-exploration statuses stay separate in the
  governance logic; cohort thresholds are governance safeguards; missing records
  are retained and never zero-filled; restricted exploratory paddock-comparison
  rules (one cohort, ≥2 computed paddocks, descriptive/not statistically tested)
  remain in the core but no separate comparison panel is rendered.
- Established pasture keeps its Apr 1–Nov 30 calendar-window spatial HVVI and is
  never compared with crop DAS HVVI; sown pasture stays calendar NDVI only.
  Established-pasture summaries remain in the payload/core and are not rendered
  as a farmer-facing pasture panel.
- Deterministic evidence-linked narrative/card generation and retained
  structured client-side query logic only; no live LLM, API or network AI
  service. Climate summaries, retained query outputs, limitation cards and HTML
  disclose refreshed completeness (354/365), common reporting cutoff
  2026-12-20, preserved history through 2026-11-30 and quarantined-not-applied
  historical revisions from validated payload metadata.
- Stage 3C.2 additive monthly climate table/manifest is implemented
  (`src/build_monthly_climate.py`, `tests/test_monthly_climate.py`) and embedded
  in Stage 3D visuals from validated payload metadata. Stage 4A presentation
  repairs and Stage 4B field-season intelligence (daily-weather payload,
  thresholds and four-panel hero) are implemented, with real-browser evidence
  at runtime `stage3d/stage4b_browser_20261222/` and the accepted Stage 4A
  checkpoint at `stage3d/stage4a_checkpoint_20261222/`. Satellite pixel rasters
  and terrain hillshade visuals remain deferred/not authorised;
  historical/split-child soil attribution and fertiliser/drainage/erosion/
  hydrology/soil-constraint recommendations remain prohibited.
- Run all checks before handoff:
  `tests/test_phase3_dashboard.py`, `tests/test_monthly_climate.py`,
  `tests/dashboard_core.test.js`, `tests/dashboard_ui.test.js` (DOM-harness
  only) and `./scripts/validate.sh`; rebuild with
  `build_dashboard.py --export-package` so runtime reports/package hashes
  match the latest source and docs. The primary Stage 4A/4B real-browser
  regression is `tests/browser/rescue_smoke.js` (requires externally installed
  Playwright/Chromium; default output under runtime
  `stage3d/stage4b_browser_20261222/`). The earlier `stage3b_regression.js`
  suite and Stage 3B/3C.2 baselines remain preserved; do not install a
  browser/renderer into the repo without approval.
- Assurance status: manual rendered visual review of the Stage 4A/4B dashboard
  was **accepted on 22 Dec 2026**; automated Stage 4A/4B real-browser regression
  is **complete, subject to final verification**. A comprehensive human
  accessibility assessment (all five sections/seven views, desktop and mobile,
  including colour-vision and greyscale review) has **not been performed**,
  formal WCAG certification is **not claimed**, and the combined
  visual/accessibility gate is **not fully passed**. Automated browser
  regression, CVD screenshots and DOM-harness tests do not replace a
  comprehensive human accessibility assessment. Build metadata and the
  generated package README carry this same final assurance wording; the
  rebuilding of the package includes the supplementary document and primary
  all-farms entry point. Do not commit, push, merge or open a PR until the user
  approves the final verification and documentation.
