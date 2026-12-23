# Provenance — Row Crop Intelligence Dashboard

## Origin

Locally authored in this repository as a new subskill under
`my-farm-advisor/eda/row-crop-intelligence-dashboard/` on branch
`assignment-4`. It reuses existing repository conventions and the existing
`data-pipeline` runtime inputs. No external skill was copied or vendored.
Upstream repository conventions and skill framework attribution remain Clayton
Young / Superior Byte Works, LLC (@borealBytes) under Apache-2.0 as recorded in
`SKILL.md`; this subskill and assignment work do not reassign upstream
authorship.

- created: 2026-12-20
- branch: `assignment-4`
- reference only: Assignment 3 dashboard/field-map/figure conventions
- Phase 0 audit and tables remain under `docs/phase-0-data-audit.md` and
  `docs/tables/`

## Inputs

Stage 3D/3E adds no new external data source, no new acquisition and no
metric recalculation: every dashboard number, label and geometry continues to
come from the validated Phase 2 runtime tables, validated monthly climate
table/manifest, existing authoritative display-only boundaries and existing
audited soil/terrain screening summaries listed below.

| Input | Source | Where it lives |
|---|---|---|
| Grower workbook `Planting dates.xlsx` | grower-supplied authoritative crop/variety/sowing record | copied unchanged into runtime `inputs/Planting dates.xlsx`; SHA-256 `646d849f296753eb5ae00647ce740eda2d17a1258bb411647f90d68a75c95dc1`; original not modified |
| Historical boundaries `au_shp_2022`–`au_shp_2025` | Assignment 2 annual shapefile sources | copied unchanged into runtime `inputs/historical_boundaries/`; 2022–2024 used for canonical geometry/areas, 2025 for reconciliation; per-file hashes in `inputs/provenance.json` |
| Sentinel-2 NDVI rasters and scene inventories | existing `data-pipeline` runtime (`growers/au-grain-grower/farms/<farm>/fields/<field>/satellite/sentinel/<year>/`) | read-only in `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/` |
| Runtime field boundaries | existing `data-pipeline` grower farm boundaries | read-only; used for 2025–2026 merged geometry and current-field identity |
| SILO daily weather | existing `data-pipeline` runtime `weather_daily.csv` per farm (read-only preserved history through 2026-11-30) plus approved dashboard-managed additive overlay `derived/weather_refresh/weather_daily_overlay.csv` (2026-12-01–2026-12-20 only, refresh `20261221`, product `RXNJE`, no estimation/interpolation); Stage 4B embeds this read-only context in the payload as additive `environment.daily_weather` (`phase3-dashboard-daily-weather-v1`) for the four-panel field-season hero | read-only shared base + runtime overlay; farm-level context only; shared `data-pipeline` and `au-paddocks` inputs unmodified; historical revisions quarantined and not applied; payload provenance uses relative paths only |
| SLGA/ASF soil property rasters | existing audited `data-pipeline` runtime rasters | read-only; 7 properties × 5 depths; per-property DOIs preserved |
| Copernicus GLO-30 DSM | existing `data-pipeline` terrain context/rasters | read-only; DSM fallback, 30 m, acquisition date 2011-01-01 |
| Runtime `field-crops.csv` | existing `data-pipeline` derived table | read-only reconciliation only; workbook is authoritative and supersedes it for canonical history |

Runtime provenance is recorded at
`<project-root>/inputs/provenance.json`. The original workbook and historical
shapefiles in `/tmp/opencode/` are never modified.

## Committed artifacts

Only code, documentation, tests and small deterministic review samples are
committed:

| Path | What it is |
|---|---|
| `SKILL.md`, `README.md`, `PROVENANCE.md`, `AGENTS.md`, `GUIDE.md` | subskill entrypoint and operating docs |
| `src/common.py` | shared runtime paths, thresholds, rules, I/O and hashing helpers |
| `src/prepare_inputs.py` | runtime input staging, workbook/historical-boundary copy, SHA-256 provenance |
| `src/build_crop_history.py` | managed crop history, canonical geometry/areas, conflict/duplicate reconciliation |
| `src/build_ndvi_acquisitions.py` | per-acquisition NDVI extractor and per-field-year cache |
| `src/build_hvvi.py` | spatial HVVI DAS-band summaries, pasture calendar HVVI, coverage tables |
| `src/build_environment.py` | SILO climate (validated base + optional approved additive overlay), SLGA/ASF soil and Copernicus DSM terrain context |
| `src/silo_refresh.py` | controlled additive-only SILO refresh, staged validation, historical-revision quarantine, overlay promotion and evidence reports; memory-only `SILO_EMAIL` |
| `src/build_monthly_climate.py` | Stage 3C.2 controlled monthly climate extension: validates daily inputs/overlay, original vs staged raw provenance and unchanged quarantine; builds monthly table and companion manifest; reconciles monthly↔daily and existing climate summaries |
| `src/build_relationships.py` | descriptive crop summaries and exploratory associations |
| `src/run_phase1_phase2.py` | orchestrator for the full Phase 1/2 build |
| `src/export_review_samples.py` | deterministic small sample export for review |
| `tests/test_common_and_rules.py`, `tests/test_phase2_runtime_outputs.py` | Phase 2 unit and runtime contract tests |
| `src/dashboard_data.py`, `src/dashboard_geometry.py`, `src/dashboard_narratives.py`, `src/dashboard_html.py`, `src/build_dashboard.py` | Phase 3 offline dashboard payload, geometry, narratives, HTML renderer and CLI/report/package builder |
| `src/dashboard_assets/` | Phase 3 offline HTML template, CSS theme, pure core JS and Plotly.js UI |
| `tests/test_phase3_dashboard.py`, `tests/dashboard_core.test.js`, `tests/dashboard_dom_harness.js`, `tests/dashboard_ui.test.js` | Phase 3 Python and Node tests plus Stage 0 dependency-free DOM harness (not browser acceptance) |
| `tests/test_monthly_climate.py` | Stage 3C.2 provenance/aggregation units and runtime schema, completeness, code-75, reconciliation, determinism and preservation tests |
| `tests/browser/rescue_smoke.js` | Stage 4A/4B Playwright real-browser regression suite (requires externally installed browser; results/screenshots written only under runtime `stage3d/stage4b_browser_20261222/`) |
| `tests/browser/stage3b_regression.js` | Earlier Stage 3D/3E Playwright real-browser suite retained as a historical baseline check (requires externally installed browser; results/screenshots written only under runtime `stage3d/`) |
| `AI_USAGE.md`, `docs/phase-3-design.md`, `docs/phase-3-methodology.md`, `docs/phase-3-review.md`, `SUPPLEMENTARY_DASHBOARD_INFORMATION.md` | AI usage record, consolidated Stage 3C/3D design contract/implementation status, Phase 3 methodology and review, standalone supplementary dashboard information |
| `docs/phase-2-review.md`, `docs/phase-2-methodology.md`, `docs/framework-decision.md` | review, methodology and framework decision |
| `docs/phase-0-data-audit.md`, `docs/tables/` | approved Phase 0 audit and tables (unchanged) |
| `docs/phase-2-samples/` | 23 small review CSVs + README (248 KB) |

## Runtime artifacts (not committed)

Full derived outputs live only under the runtime project namespace:

- `derived/tables/` — 25 CSVs from the full Phase 2 build plus the additive
  Stage 3C.2 `monthly_climate_farm_context.csv` (360 rows × 125 columns,
  655,954 bytes; SHA-256
  `51a405f04d7fd45507c318b8e40eb23804e167a39d20dba74c7b3ff60d4869e2`);
  only `climate_farm_season_context.csv` changed from the Stage 3B.2 base
  baseline (refreshed 60 rows, 39 columns, 354/365 partial 2026 calendar year)
  with additive overlay metadata; the other 24 Phase 2 tables remain
  byte-identical to the pre-stage baseline.
- `derived/weather_refresh/weather_daily_overlay.csv` (120 rows; SHA-256
  `15d29ec40cbcad602b4b59c5954ca79ff66ac3bfd290add8bc3fe1846f963f59`) and
  `derived/weather_refresh/manifest.json` (SHA-256
  `2eccb884b4d3a0d3b9683420e809db2df3bcc249152be55bb9e0cc4c09b36dca`):
  approved additive overlay appending only 2026-12-01–2026-12-20 after
  preserved base history through 2026-11-30.
- `stage3b2/baseline/` — recoverable 266-file baseline snapshot and manifest
  (manifest SHA-256
  `3341bef37fed2b51a88286b75f9259726fcaeb1aad4b94003951c0aa21129672`).
- `stage3b2/refresh/20261221/` — validation report, quarantine summary,
  `quarantine/historical_revisions.csv` (718 rows, not applied) and
  `quarantine/historical_revised_rows.csv` (566 rows).
- `reports/monthly_climate_manifest.json` — Stage 3C.2 companion manifest
  (content SHA-256
  `e694c490b2dfdc20add9df6e75f6e7075928d22f2990e3b557f814d5b36e0b3f`);
  records schema, input hashes, official code definitions, completeness/partial
  labels and monthly↔daily/seasonal reconciliation.
- `stage3c2/baseline/` — Stage 3C.2 pre-build 93-file baseline snapshot and
  manifest (SHA-256
  `13ecffa7d67c370d5b1f5e0e8261be1fa98d94f6312dd4ddeb2ae879c042a56c`);
  `stage3c2/STAGE3C2_REPORT.md` and `stage3c2/results/` hold the monthly
  extension evidence. This baseline snapshot remains untouched by Stage 3D/3E;
  all analytical tables, canonical daily weather inputs, monthly outputs,
  refresh overlay and quarantine files are verified for preservation.
- `stage3d/` — Stage 3D/3E real-browser suite results
  (`results/stage3d_browser_results.json`) and desktop/mobile screenshots
  including per-scope empty-insight states and desktop colour-vision-deficiency
  captures; `stage4a_checkpoint_20261222/` (accepted Stage 4A checkpoint);
  `stage4b_browser_20261222/` (Stage 4B browser regression results and 40
  screenshots); runtime-only evidence for review, not committed.
- `stage3b/results/stage3b_browser_results.json` — preserved Stage 3B baseline
  result (SHA-256
  `02d554768a871f32c5a07106f52cdf14a3ef5deb93489fdb6bfed9b122dc231e`).
- `derived/cache/ndvi_acquisitions/` — 164 per-field-year acquisition caches
  and `manifest.json`.
- `reports/` — Phase 2 build reports, method contract, table manifest and run
  summary (environment report now includes overlay/quarantine/source-code-flag
  metadata), Stage 3C.2 companion `monthly_climate_manifest.json`, plus Phase 3
  `dashboard_build_report_*.json` and `dashboard_provenance_*.json` (including
  `payload_size_bytes` and `daily_weather_payload_size_bytes`).
- `inputs/plotly/` — pinned Plotly.js v3.3.1 MIT bundle and licence, verified
  by SHA-256 at build time and inlined into generated HTML; never committed.
- `dashboard/` — generated self-contained offline HTML for all farms and each
  individual farm; never committed.
- `submission_package/` — rebuilt portable package (7 self-contained HTMLs
  with `row_crop_intelligence_dashboard_all.html` as primary entry point,
  `README.md`, `SUPPLEMENTARY_DASHBOARD_INFORMATION.md`, `AI_USAGE.md`,
  `build_report.json`, `provenance.json`, Plotly MIT licence and SHA-256
  sums); no raw datasets or boundaries; never committed. Package `README.md`
  covers purpose/audience, primary entry point, sections/interactions, HVVI
  interpretation, limitations, practical investigation considerations,
  reproducibility and attribution; `AI_USAGE.md` records actual ChatGPT
  (OpenAI) and OpenCode assistance, deterministic boundaries and independent
  verification. Build metadata and package README carry the final assurance
  wording: manual rendered visual review accepted 22 Dec 2026; automated
  browser regression complete, subject to final verification; comprehensive
  human accessibility assessment not performed; formal WCAG certification not
  claimed; combined visual/accessibility gate not fully passed.

No raster, scene cache, workbook copy, historical shapefile copy, full derived
table, Plotly bundle, generated dashboard HTML or package export is committed.

## Status

Phase 1 and Phase 2 data build complete and validated, updated by the approved
Stage 3B.2 additive-only SILO climate refresh (shared history preserved through
2026-11-30, approved new dates 2026-12-01–2026-12-20 appended, historical
revisions quarantined and not applied, new-date source-code flags disclosed).
Phase 3 offline dashboard implemented for all six farms and the all-farm view,
including Stage 0/1 functional repairs, the Stage 2 navy/mint redesign, the
**Stage 3D approved UX redesign** (final palette, five unnumbered sections and
intros, map prominence, crop-history timeline, crop development controls,
climate/soil charts and deterministic nine-template Farm Insights), and the
**Stage 4A/4B rescue and field-season implementation** (22 Dec 2026
farmer-facing rescue; Stage 4A shared Plotly lifecycle/hover contracts and
per-farm HVVI/soil map panels; Stage 4B four-panel field-season hero with
read-only additive daily weather, approved thresholds and up to six event
callouts; no stage inference/ribbon). **Stage 3C.2** additive monthly climate
analytical extension (`monthly_climate_farm_context.csv` + companion manifest)
is embedded by the Stage 3D layout from validated payload metadata. **Stage
3E** automated verification, screenshots, submission-package rebuild and
documentation are prepared in the working tree. No commit, push, merge or PR
has been made on `assignment-4`. The manual rendered visual review of the
Stage 4A/4B dashboard was **accepted on 22 Dec 2026**, and automated
real-browser regression (`stage3d/stage4b_browser_20261222/`) plus the
preserved Stage 3D/3E results are recorded separately; automated regression is
**complete, subject to final verification**. A comprehensive human
accessibility assessment has **not been performed** and formal WCAG
certification is **not claimed**; do not describe the combined
visual/accessibility gate as fully passed. Build metadata, the generated
package README and the rebuilt package (including
`SUPPLEMENTARY_DASHBOARD_INFORMATION.md` and all-farms primary entry point)
carry this final assurance wording. The final rendered interface displays only
the five farmer-facing sections; structured queries, exploratory associations,
standalone rotation-transition summaries, pasture analysis and terrain records
remain in the embedded payload/core. Satellite pixel raster and terrain
hillshade visuals remain deferred/not authorised, and historical/split-child
soil attribution remains prohibited.
