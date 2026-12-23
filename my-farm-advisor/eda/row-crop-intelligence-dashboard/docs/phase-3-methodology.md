# Phase 3 methodology — Row Crop Intelligence Dashboard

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
> presents only the five farmer-facing sections and their controls; structured
> queries, exploratory associations, standalone rotation-transition summaries,
> pasture analysis and terrain records remain in the embedded payload/core.
> No commit, push, merge or PR has been made; changes await approval.
>
> **Stage 4A presentation repairs and Stage 4B field-season intelligence are implemented.**
> Stage 4A adds shared Plotly lifecycle/deferral/resize handling, static hover
> contracts, per-farm HVVI/soil map panels on shared quantitative scales, the
> approved HVVI/soil ramps and farm identity colours, and the relocated Crop
> History area-mode control. Stage 4B replaces the old two-panel
> NDVI/monthly-rain visual with a four-panel field-season hero
> (`#chart-climate-ndvi-rain`) on one shared calendar axis: paddock NDVI (base
> valid observations, optional p10–p90 band, breaks for >30-day gaps and
> excluded observations), daily rainfall bars plus cumulative rainfall on a
> secondary right axis, daily temperature range/mean with 30 °C and 0 °C
> reference lines, and cumulative heat (GDD base 0) from recorded sowing with
> days-after-sowing context. Up to six event annotations (one each for NDVI
> rise/fall, low rain, heavy rain, heat, frost; approved thresholds; selected
> by severity) are descriptive with no stage inference or stage ribbon; days
> after sowing is never abbreviated to `DAS` in rendered UI. The payload embeds
> read-only additive daily weather (`environment.daily_weather`, schema
> `phase3-dashboard-daily-weather-v1`) and `thresholds.field_season_events`
> with relative-path-only provenance; payload schema is
> `phase3-dashboard-payload-v2` (`meta.stage="4B"`). Evidence is under runtime
> `stage3d/stage4b_browser_20261222/`; the accepted Stage 4A checkpoint is
> `stage3d/stage4a_checkpoint_20261222/`.

**Date:** 2026-12-23  
**Branch:** `assignment-4`  
**Status:** Phase 3 offline dashboard implementation, Stage 0/1 repairs,
Stage 2 Octopusbot-inspired visual redesign, Stage 3B.2 additive SILO climate
refresh regeneration, **Stage 3C.2 controlled additive monthly climate
extension**, the **Stage 3D approved UX redesign / Stage 3D-3E submission
readiness**, and the **Stage 4A/4B presentation and field-season implementation**
are built in the working tree; no commit, push, merge or PR has been made.
Phase 0/1/2 artifacts remain unchanged except the approved additive climate
refresh. The approved final palette, five unnumbered farmer-facing
sections/intros, monthly climate and soil-depth visualisations, deterministic
nine-template Farm Insights cards, Stage 4A Plotly lifecycle/per-farm map
panels, Stage 4B four-panel field-season hero with additive daily-weather
payload/thresholds and event callouts, browser regression suites, rebuilt
package and screenshots are implemented per the contract in
[phase-3-design.md](phase-3-design.md). The manual rendered visual review of
the Stage 4A/4B dashboard was accepted on 22 Dec 2026 and automated Stage
3D/3E and Stage 4A/4B real-browser regression is complete, subject to final
verification. A comprehensive human accessibility assessment has not been
performed and formal WCAG certification is not claimed, so the combined
visual/accessibility gate is not fully passed. The final rendered interface
presents only the five farmer-facing sections; earlier Stage 3D/3E descriptions
of rendered metric-card/query/comparison/transition/pasture/association/terrain
panels are superseded historical records, with retained outputs remaining in
the payload/core for audit/reuse.

## 1. Purpose, audience and scope

**Purpose and audience:** a decision-support and exploratory dashboard for
Australian grain growers, farm managers, agronomists and reviewers. It brings
validated farm records, paddock history and geometry, crop development, monthly
and seasonal climate context, soil depth screening and terrain context into five
unnumbered, offline views that support questions to investigate with a grower
or adviser. It does not prescribe management, rank farms or substitute for
in-field assessment.

Build the five-section Row Crop Intelligence Dashboard as self-contained,
offline Plotly.js static HTML for all six validated farms and each individual
farm, reading only validated Phase 2 runtime tables, the validated Stage 3C.2
monthly climate table/manifest, manifests/provenance and authoritative
boundaries for display-only geometry.

Sections (unnumbered, with approved intros):

1. **Overview** — “Explore your farms, current cropping program and how land use
   has changed over recent seasons.”
2. **Crop History** — “Explore cropping history, paddock rotations, crop
   varieties and sowing patterns.”
3. **Crop Development** — “Explore seasonal vegetation development and
   differences within your paddocks.”
4. **Climate & Landscape** — “Explore seasonal weather, mapped soil properties
   and landscape characteristics.”
5. **Farm Insights** — “Discover patterns across your farming operation and
   identify opportunities for further investigation.”

The dashboard does not recompute HVVI, DAS, gap, area, climate, soil, terrain
or relationship metrics from raw rasters. Its data payload is assembled from
the 25 validated Phase 2 CSVs after checking each table's SHA-256 hash and row
count against `reports/table_manifest.json`, plus the validated Stage 3C.2
`derived/tables/monthly_climate_farm_context.csv` and companion
`reports/monthly_climate_manifest.json`. Stage 3D/3E adds no external data
source, no acquisition and no metric recalculation; only approved presentation
transformations are applied (including Category B soil-depth views using the
existing audited per-field property-depth statistics for the 33 current
fields).

**Integrated datasets and source attribution:**

- Grower workbook (`Planting dates.xlsx`) — authoritative crop, variety and
  sowing-date records; copied unchanged to runtime `inputs/` with SHA-256
  provenance.
- Assignment 2 historical boundaries `au_shp_2022`–`au_shp_2025` — display-only
  and area geometry (2022–2024 canonical boundaries; 2025 reconciliation),
  copied unchanged to runtime `inputs/historical_boundaries/`.
- Sentinel-2 NDVI rasters and scene inventories in existing read-only
  `data-pipeline` inputs — per-acquisition NDVI and spatial HVVI Phase 2
  outputs; no raster pixel visuals in this dashboard.
- SILO daily weather (`RXNJE`, six existing locations) with the approved
  Stage 3B.2 additive overlay and Stage 3C.2 monthly table/manifest — farm-level
  climate context only; official SILO data documentation (CC BY 4.0) cited in
  the manifest and monthly provenance.
- SLGA/ASF soil raster summaries — existing audited per-field property-depth
  statistics (1,155 rows; 7 properties × 5 depths for 33 current fields) with
  per-property DOIs and `decision_grade=false`; no new extraction.
- Copernicus GLO-30 DSM fallback — existing terrain screening summaries (30 m,
  `bare_earth_dtm=false`, `decision_grade=false`); no hillshade visuals.
- Pinned Plotly.js v3.3.1 (MIT) and its licence — verified by SHA-256 and
  fully inlined; system fonts only, no third-party fonts or map tiles.

## 2. Runtime boundary and inputs

Runtime root resolution is explicit `--runtime-root`, then
`$DATA_PIPELINE_DATA_ROOT`, then `~/my-farm-advisor-runtime`. The project
namespace is:

```text
${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/row-crop-intelligence-dashboard/
  inputs/                            # staged workbook/boundaries; inputs/plotly/ pinned Plotly.js v3.3.1 + MIT licence
  derived/tables/                    # 25 validated Phase 2 CSVs + Stage 3C.2 monthly_climate_farm_context.csv (read only for dashboard)
  derived/weather_refresh/           # approved additive SILO overlay + quarantine metadata
  reports/                           # Phase 2 manifests + monthly_climate_manifest.json + dashboard reports/provenance
  dashboard/                         # generated offline HTML reports (7 views; not committed)
  submission_package/                # portable export (not committed)
  stage3b/, stage3b2/, stage3c2/, stage3d/  # preserved baselines, browser results, screenshots and evidence (not committed)
```

`<shared>/data-pipeline/` is read only. No dashboard code writes into it and
no runtime HTML, CSV payload, Plotly bundle, cache or package is tracked
by Git. Authoritative display geometry is read from the validated Phase 2
managed crop-history keys against Assignment 2 historical shapefiles
(2022–2024) and current runtime boundaries (2025–2026), transformed to
EPSG:3577 and reduced to per-farm local-metre offsets for display only.

## 3. Build modules

| Module | Responsibility |
|---|---|
| `src/dashboard_data.py` | Validate Phase 2 tables + Stage 3C.2 monthly climate table/manifest; build deterministic payload (schema `phase3-dashboard-payload-v2`, `meta.stage="4B"`), final palette tokens, cohorts, peer matching, missingness, farm profiles, pasture separation, monthly climate/soil-depth presentation data, insights per scope, display tables, Stage 4B read-only additive daily-weather payload (`environment.daily_weather`, schema `phase3-dashboard-daily-weather-v1`, importing `build_environment._load_weather_context` without modifying it) and `thresholds.field_season_events`; payload provenance uses relative paths only |
| `src/dashboard_geometry.py` | Extract display-only local-metre geometries for all 164 managed field-years; no area metrics from display geometry |
| `src/dashboard_narratives.py` | Deterministic, evidence-linked narratives and the nine-template Farm Insights library (up to five evidence-supported primary insights per scope, claim safeguards, suppression reasons, non-prescriptive considerations); prohibited-claim scanner; structured query catalog |
| `src/dashboard_html.py` | Safe inline payload/script rendering and payload-derived disclosures into the HTML template |
| `src/build_dashboard.py` | CLI build (`--farm all|slug`, `--build-all-views`, `--export-package`), pinned Plotly verification/download, build reports/provenance (including `payload_size_bytes`/`daily_weather_payload_size_bytes`), deterministic all-farm `insights_by_scope`, package export and package README generation |
| `src/dashboard_assets/template.html` | Five unnumbered farmer-facing sections/intros, full-width map layout, mobile map selector, field-season hero heading (`Field-season conditions`/`Field-season weather and vegetation`) and IDs, climate/soil/insight DOM IDs, protected legacy IDs and `<details>` progressive disclosure |
| `src/dashboard_assets/dashboard.css` | Approved palette/theme, responsive/mobile rules, focus/touch targets, status and insight styles, system-first sans-serif; no pattern/hatch fills |
| `src/dashboard_assets/dashboard_core.js` | Pure client-side cohort selection, comparison blocking, paddock exploration, monthly climate completeness queries and structured query logic |
| `src/dashboard_assets/dashboard_app.js` | Offline Plotly.js UI for five sections: shared Plotly lifecycle/deferral/resize and static hover contracts; map cards/mobile selector; per-farm HVVI/soil map panels on shared scales; crop-composition/rotation timeline; paddock NDVI exploration (up to 3 paddocks, 30-day gap breaks); four-panel field-season hero with daily weather, event callouts and `layout.meta.field_season` (no stage inference/ribbon); seasonal/monthly climate charts; discrete soil depth profiles; insights cards/library and provenance tables |
| `src/silo_refresh.py` | Controlled additive-only SILO refresh: staged full-history validation, history preservation through 2026-11-30, historical-revision quarantine (never applied), common-cutoff append-only overlay promotion and evidence reports; `SILO_EMAIL` stays in memory only |
| `src/build_monthly_climate.py` | Stage 3C.2 additive monthly climate extension: validates daily base/overlay inputs, original contemporaneous raw caches, staged later-download overlay provenance and unchanged quarantine; builds `derived/tables/monthly_climate_farm_context.csv` and companion `reports/monthly_climate_manifest.json`; reconciles monthly↔daily and monthly↔existing seasonal/calendar summaries |

## 4. Payload and governance rules

### Cohort reconciliation

- **117 cohorts** = **39** observed farm-year-crop combinations × **3** DAS
  bands; **149** sown-crop field-years → **447** band rows.
- Cohort `N` includes all `computed`, `insufficient_observations` and
  `no_observations` rows. `n computed` requires ≥3 valid HVVI observations.
  Coverage = `n / N × 100`. Pasture is excluded from crop cohort denominators.
- Current classification: **4 Eligible**, **0 Qualified**, **113
  descriptive-only**, **0 pairwise-comparison-eligible**.
- The 4 Eligible cohorts have no matching eligible crop+band peer.

### Thresholds (dashboard governance safeguards)

- Minimum **10 computed records**
- **≥80%** coverage → Eligible
- **70–<80%** coverage → Qualified (with coverage caution)
- Sparse-crop suppression: crops with fewer than 10 sown-crop field-years across
  the dataset (Barley, Faba Bean, Narrow Leaf Lupin) are descriptive-only and
  cannot support comparative claims.
- Thresholds are disclosed as dashboard governance safeguards, not
  statistically validated confidence/power thresholds or evidence that computed
  subsets are representative. Systematic missingness and representativeness
  warnings are shown even above 80% coverage.

Worked example: Kanoona 2023 Canola 0–59 has N=10, n=9, 90.0% coverage; it is
descriptive-only because fewer than 10 records are computed. Far Manning
remains listed as `insufficient observations (2 of 3 required)`; the cohort's 9
computed paddocks remain individually explorable, and the cohort remains
ineligible for cohort comparison.

### Peer matching and comparison status

Cohort matching uses fixed `domain`, `crop`, DAS band, metric and comparable
cohort scope; pooled multi-season/farm scopes are not substituted as peers for
farm-year cohorts. Cohort status, comparison status and paddock-exploration
status are displayed separately. Approved status copy includes:

- `Cohort status: Descriptive only — not eligible for cohort comparison`
- `Comparison status: Comparison unavailable — no eligible peer`
- `Comparison status: Comparison unavailable — descriptive-only cohort`

No rankings, benchmarks, peer averages or unsupported comparative narratives
are shown.

### Paddock exploration and selection scope

- Individual computed records remain explorable within their cohort, including
  descriptive-only cohorts.
- Every managed paddock remains visible with status; missing/insufficient
  records are retained in coverage denominators and never silently dropped or
  zero-filled.
- Paddocks are listed in neutral alphabetical order, never sorted by HVVI.
- Paddock-to-paddock exploratory inspection is allowed only within the same
  farm, year, crop, DAS band and sown-crop domain with at least two computed
  paddocks selected.
- Changing cohort invalidates and clears prior selections; cross-cohort
  selection is blocked.
- Missing or insufficient selections remain visible and block numeric
  side-by-side and difference displays.
- Differences are labelled `Descriptive difference — not statistically tested`;
  no ranking, significance, causal or agronomic claims are made.
- Exploratory paddock inspection never upgrades a descriptive-only cohort or
  creates a cohort-level peer group.

### HVVI wording and pasture separation

- HVVI is always described as within-paddock spatial variability / spatial CV,
  never crop performance, soil health or a quality score.
- Established pasture keeps its separate Apr 1–Nov 30 calendar-window spatial
  HVVI treatment (10 field-years, 152 observations, 5 unit keys) and is never
  compared with or ranked against crop DAS HVVI
  (`comparable_to_crop_das_hvvi=false`, `ranked_with_crop_das_hvvi=false`).
- Sown pasture (5 field-years) remains calendar NDVI context only with no HVVI
  and no monthly HVVI.

### Farm-specific scoping

The all-farm view carries all 164 managed field-years, 6 farm profiles and 117
cohorts. Individual farm views restrict profiles, history, cohorts, pasture
scope, environment tables and geometry to that farm; farm-specific
season-area-by-crop-year tables are aggregated from scoped validated crop-history
rows, and global-reference tables are labelled as such. Relationships
`by_crop_descriptive` and `environment_associations` retain validated all-farm
context with an explicit scope note.

### Stage 3B.2 additive-only climate refresh

- The dashboard-managed approved overlay
  `derived/weather_refresh/weather_daily_overlay.csv` (SHA-256
  `15d29ec40cbcad602b4b59c5954ca79ff66ac3bfd290add8bc3fe1846f963f59`;
  manifest `derived/weather_refresh/manifest.json`, SHA-256
  `2eccb884b4d3a0d3b9683420e809db2df3bcc249152be55bb9e0cc4c09b36dca`)
  appends only new dates **2026-12-01–2026-12-20** (20 days × 6 farms = 120
  rows) after preserved shared base history through **2026-11-30**. The shared
  `data-pipeline/` and `au-paddocks/` inputs remain read-only and byte-identical
  to the baseline snapshot.
- Product `RXNJE`, existing six SILO locations, same variables/units/grid
  methodology; no estimation, interpolation, assumption or future observations;
  per-farm coverage equal at the common reporting cutoff **2026-12-20**.
- Climate rows now include `common_reporting_cutoff`,
  `coverage_equal_across_farms`, `history_preserved_through`,
  `weather_overlay_applied` and `weather_overlay_refresh_id`; all 60 rows carry
  `input_weather_date_max=2026-12-20` and `weather_overlay_applied=true`.
- **2026 calendar-year** rows cover **354/365 days** and remain
  `period_complete=false`; all 30 growing-season (Apr 1–Nov 30, 244 days) rows
  remain complete. Refreshed 2026 calendar-year ranges: rainfall 485.3–580.4 mm
  and GDD base 0 5,633.45–6,356.55 °C-days; earlier calendar years and all
  growing-season metrics are unchanged from baseline.
- Historical revisions detected in the refresh response (718 value changes
  across 6 farms on 151 dates 2025-12-20–2026-11-29; `evap_pan`, `rain`,
  `tmax`, `tmin`; 0 source-code changes) are quarantined under
  `stage3b2/refresh/20261221/quarantine/` and **not applied**
  (`historical_revisions.applied=false`).
- New-date SILO source-code flags on 2026-12-20 only (`tmax=75`, `evap_pan=75`,
  `radiation=25`) are preserved as delivered and disclosed; no estimation or
  adjustment is applied.
- Dashboard payload, narratives, climate query answers, climate summary and
  limitation HTML derive these completeness/refresh/quarantine facts from the
  validated payload metadata rather than hardcoded dates.

### Stage 3C.2 controlled monthly climate extension

Stage 3C.2 implements only the approved additive monthly climate analytical
extension; it makes no dashboard HTML/UX, Stage 3D, visual or commit change.

- **Outputs (runtime, not committed):**
  - `derived/tables/monthly_climate_farm_context.csv` — 360 farm × calendar
    month rows (6 farms × 60 months, 2022-01 to 2026-12), 125 columns,
    354 complete calendar months and 6 partial December 2026 rows complete to
    the common reporting cutoff 2026-12-20. Canonical order: `FARM_SLUGS`,
    then year, then month.
  - `reports/monthly_climate_manifest.json` — companion provenance manifest,
    separate from the existing 25-table `reports/table_manifest.json`, which is
    unchanged.
- **Authorised inputs only:** existing canonical daily base
  `weather_daily.csv` (6 × 1,795 = 10,770 rows through 2026-11-30), approved
  additive overlay `derived/weather_refresh/weather_daily_overlay.csv`
  (120 rows, 2026-12-01–2026-12-20) and compatible staged quality metadata.
  Combined daily rows = 10,890. No external fetch, no quarantined revision
  applied, no shared input or existing Phase 2 output modified.
- **Aggregation:** farm × calendar month grain (no extra climate variables).
  Rainfall = sum of available daily rain, wet days rain ≥ 1 mm, maximum daily
  rain; temperature = mean of daily `tavg_c` / `tmax_c` / `tmin_c` and daily
  extremes, with `tavg_c = (tmax_c + tmin_c) / 2`; GDD base 0 = sum of daily
  `max(0, tavg_c)`, never derived from monthly mean temperature. Units: mm,
  °C, °C·day and days.
- **Completeness and partial periods:** distinguish complete calendar months
  (`completeness_status=complete_calendar_month`), partial months complete to
  cutoff (`partial_month_complete_to_cutoff`; December 2026 expected 31
  calendar days, expected 20 days to cutoff, 20 observed, 0 missing, 11
  post-cutoff days not called missing), missing dates (`missing_dates`,
  `days_with_missing_dates`) and missing individual values
  (`missing_value_days_*`, `valid_days_*`). No zero-fill. `rain_total_scope`
  and `rain_total_is_complete_month_total` prevent partial-period rainfall
  totals from being presented as complete monthly totals; zero rain is valid
  only when the available period is supported. Reporting labels include
  “December rainfall · 1–20 December” and “2026 year to date · 20 December
  2026”. The Apr 1–Nov 30 growing-season definition is preserved.
- **Source-quality provenance correction:** base-period codes come only from
  the original contemporaneous SILO raw caches under
  `au-paddocks/weather/raw/` after product (`RXNJE`), dataset (`BoM Only`),
  location, date, schema and exact value comparison. Approved overlay dates
  use only the staged later-download cache after stage-manifest/hash and exact
  retained-overlay value comparison. Later refresh-download codes are never
  joined to retained historical values; matching values alone are not proof of
  original codes. Historical revisions between original and later caches were
  recomputed as 718 value changes and 0 source-code changes and remain
  quarantined/not applied. Per-variable provenance columns record verified
  original contemporaneous, verified refresh download, unverified, unavailable
  and metadata-unknown states; unknown/blank codes are counted separately and
  never reinterpreted as observed. Code 75 on 2026-12-20 `tmax` (6 farm-days)
  is preserved as delivered and its long-term-average interpolation limitation
  propagates to `tavg_c` and `gdd_base_0` for that date and the December 2026
  monthly rows (`tavg_inherited_code_75_days=1`,
  `gdd_base0_inherited_code_75_days=1` per farm).
- **Official SILO documentation (retrieved 2026-12-21):**
  `https://longpaddock.qld.gov.au/silo/about/about-data` (page last updated
  2 November 2023, CC BY 4.0); API endpoint
  `https://www.longpaddock.qld.gov.au/cgi-bin/silo/DataDrillDataset.php`;
  product `RXNJE`; dataset `BoM Only`. Official code definitions recorded
  verbatim:
  - `25` — “Interpolated from daily observations for that date.”
  - `42` — “Satellite radiation estimate from BoM”
  - `75` — “Interpolated from the long term averages of daily observations for
    that day of year.”
  - Codes outside `{25, 42, 75}` or blank codes are counted separately and
    never mapped to a known code or treated as observed.
- **Reconciliation:** monthly metrics recomputed from daily observations
  (360 rows; declared tolerance 0.01 mm/°C/°C·day and 0 counts) and against
  the existing 60-row `climate_farm_season_context.csv` both by direct daily
  recomputation (tolerance 0.01) and by observation-weighted monthly rollup
  (temperature weighted by valid daily observation counts, not an unweighted
  mean of monthly means; tolerance 0.10 mm/°C·day and 0.02 °C for means /
  0.01 °C extremes). Observed maximum differences are recorded in the
  companion manifest.
- **Schema evolution:** starts from the Stage 3C.1 proposed 43-column monthly
  schema; final schema is 125 columns with five renames
  (`month_name`, `month_start`, `period_end_effective`,
  `expected_days_calendar`, `calendar_month_complete`), 83 added columns
  (explicit partial/missing/scope/method fields and per-variable provenance),
  and no removed columns. Exact columns, schema diff, input hashes, official
  definitions, reconciliation and validation evidence are in the companion
  manifest and the Stage 3C.2 review report.
- **Preservation and verification:** existing 25 Phase 2 tables, existing
  `table_manifest.json`, dashboard HTML/screenshots/submission package, shared
  `data-pipeline`/`au-paddocks` inputs and quarantine files remain byte-identical
  to the Stage 3C.2 pre-build baseline. Deterministic generation is verified by
  repeated build equality (table SHA-256 and normalized manifest content hash).
- **Stage 3D/3E implementation:** the approved final palette and five-section
  UX are implemented in the working tree from these validated inputs and
  payload metadata (see section 4b and
  [phase-3-design.md](phase-3-design.md)). No Stage 3C.2 table value or
  provenance was altered by presentation work; the Stage 3C.2 93-file baseline
  snapshot remains untouched. Satellite pixel rasters and terrain hillshade
  visuals remain deferred/not authorised; historical/split-child soil
  attribution and fertiliser/drainage/erosion/hydrology/soil-constraint
  recommendations are prohibited.

### Historical Stage 3D/3E implemented dashboard contract (superseded by the 22 Dec 2026 rescue)

> **Historical record:** this Stage 3D/3E presentation contract is retained for
> audit history. The 22 Dec 2026 farmer-facing rescue superseded its rendered
> interface details (six metric cards, rendered transition-statistics
> disclosures, separate numerical HVVI comparison controls, rendered
> pasture/coverage tables, association/terrain disclosures and any rendered
> query form). In the final accepted interface, four Overview KPIs and the
> five farmer-facing sections described in the rescue blockquote are rendered;
> retained analytical outputs stay in the payload/core and are not additional
> rendered panels.

- **Overview (historical):** full-width map exploration with desktop map cards (~2–3) and a
  mobile single-map selector; all-farm latest season shows the five farms with
  recorded 2026 data and explicitly explains Rio's absence while preserving
  access to 2025 records; six metric cards include managed and cropped areas
  rounded to whole hectares with exact-precision secondary detail; historical
  pasture is understated secondary context.
- **Crop History:** annual crop-composition chart and colour-coded rotation
  timeline primary; sowing/variety exploration below; transition statistics
  secondary and progressively disclosed; Kanoona historical split-child
  `:historical:` identities excluded with no unsupported transitions across
  merges/splits/changed keys/unresolved geometry and no double counting.
- **Crop Development:** default chart populated using a compatible focused
  paddock else first suitable paddock alphabetically with base-valid NDVI in
  current scope; never silently broaden an explicit farm/crop/season; up to
  three paddocks (`ndvi-compare-one`/`ndvi-compare-two` restricted to same
  farm/year/crop and distinct paddocks); traces identified by farm, crop,
  paddock and season; actual acquisition dates/quality flags; presentation-only
  30-day line breaks without interpolating/bridging excluded/invalid gaps;
  separate numerical HVVI comparison only same farm/year/crop/DAS band/domain
  with sufficient observations and descriptive percentage-point differences;
  exact interpretation copy “Measures relative variation in vegetation
  greenness within a paddock.” and “Greater variability does not necessarily
  mean poorer crop health.”
- **Climate & Landscape:** four-panel field-season hero
  (`chart-climate-ndvi-rain`) on one shared calendar date axis: (1) paddock
  NDVI using base-valid observations only, optional p10–p90 band, explicit
  breaks for >30-day gaps and excluded observations (never bridge excluded or
  invalid observations); (2) daily rainfall columns plus cumulative rainfall on
  a secondary right-hand axis (`y5` overlaying `y2`); (3) daily temperature
  range/mean with 30 °C and 0 °C reference lines drawn as shapes (no text
  annotations); (4) cumulative heat (GDD base 0) from recorded sowing with
  days-after-sowing context (never abbreviated `DAS` in rendered UI); event
  annotations capped at six (one each for NDVI rise/fall, low rain, heavy
  rain, heat, frost; thresholds in `thresholds.field_season_events`: rainfall
  ≥15 mm, ≥14 consecutive days <1 mm, tmax ≥30 °C, tmin ≤0 °C, NDVI rise
  ≥+0.10, fall ≤−0.15; selected by severity), `name="event:<kind>"`/
  `meta.event_kind` and `layout.meta.field_season` summaries; no stage
  inference, Zadoks model, stage ribbon or causal claim; monthly
  rainfall/GDD charts derive partial labels and completeness from validated
  monthly payload metadata (e.g. “December rainfall · 1–20 December”, “2026
  year to date · 20 December 2026”), and the dynamic note reports partial
  daily-weather cutoff and days-after-sowing end context; cross-farm selections
  never sum/average rainfall; complete growing-season comparisons default and
  partial periods are never silently compared with complete periods;
  selectable soil-depth profiles use only existing audited per-field
  property-depth statistics for 33 current fields, discrete source-depth
  bars/stepped profiles (no smooth fitted curve), explicit unweighted-mean
  farm summary with paddock count/range/median, and paddock
  resolution/pixel support/coverage/limitations/`decision_grade=false`; no
  historical/split-child attribution.
- **Stage 4A presentation and Stage 4B payload:** Stage 4A adds shared Plotly
  lifecycle/deferral/resize handling, static hover contracts (structured
  `customdata`, static `hovertemplate` ending `<extra></extra>`, descriptive
  trace `name`, no `text`/`hoverinfo:"text"`), per-farm HVVI/soil map panels
  with shared quantitative scales, approved HVVI ramp
  `#DCEAF5`→`#02163B`, soil ramp
  `#EEE0CB`→`#DCC3A5`→`#C4A17D`→`#A6805F`→`#8D6346`, farm identity colours
  (Brentwood `#315A96`, Caroleese `#168A83`, Kanoona `#D47732`, Rio `#8664A8`,
  Tullokan/Dalkeith `#B74F75`, Woodlands `#657F39`), and relocated Crop History
  area-mode control. Stage 4B embeds additive daily weather
  (`environment.daily_weather`, schema `phase3-dashboard-daily-weather-v1`)
  with shared `dates` and per-farm `rain_mm`/`tmax_c`/`tmin_c`/`tavg_c`/
  `gdd_base_0` arrays, overlay refresh `20261221` (2026-12-01–2026-12-20,
  preserved history through 2026-11-30), relative-path-only provenance,
  quarantine metadata, historical-revision counts (718 value changes detected,
  not applied) and source-code flags; build reports/provenance/manifest expose
  `payload_size_bytes` and `daily_weather_payload_size_bytes` (all-farms daily
  weather 292,631 bytes; total payload 8,092,965 bytes; Brentwood 72,234 of
  718,397).
- **Farm Insights:** nine deterministic thematic templates form a library (not
  nine cards); up to five primary insights per scope are populated only when
  evidence supports them (one prominent feature plus supporting cards and
  progressive disclosure); explicit suppression reasons and empty-state
  callout; claim safeguards by theme; evidence-linked non-prescriptive
  management considerations; `Explore your data` collapsed/secondary; no quota
  filler and no live AI service.
- **Validation and evidence:** Stage 3D/3E real-browser regression (desktop
  1440×1000, mobile 390×844; all seven scopes; empty-insight fixture; 20
  colour-vision-deficiency captures) is recorded under runtime `stage3d/`
  (`tests/browser/stage3b_regression.js`). The Stage 4A/4B suite
  `tests/browser/rescue_smoke.js` covers all seven scopes across five sections
  on desktop/mobile, deferred chart rendering, resize, hover contracts,
  per-farm map panels/legends, soil compatibility, Overview year-bar
  interactions, the four-panel field-season hero, event annotations/meta,
  excluded-observation breaks, Rio empty state, partial weather/sowing notes and
  banned wording (`PASS 58 browser regression checks across 7 views`, 40
  screenshots under runtime `stage3d/stage4b_browser_20261222/`). Node UI/core
  tests (8 UI / 7 core), Python tests (16 dashboard + monthly climate), and
  `./scripts/validate.sh` are recorded in [phase-3-review.md](phase-3-review.md).
  The manual rendered visual review was accepted on 22 Dec 2026; a
  comprehensive human accessibility assessment has not been performed and
  formal WCAG certification is not claimed.

## 5. Geometry display contract

- Source CRS: EPSG:3577; display coordinates are local metre offsets from the
  farm bounding-box centre with rounding applied for stable payload output.
- Display-only: areas are read from validated Phase 2 `crop_history_managed.csv`
  (`area_ha`), never recalculated from display geometry.
- All 164 field-year features are included (89 at Kanoona in the full view /
  Kanoona view), with holes preserved and local-metre axes for maps.
- Each feature carries farm, paddock, year, unit key and boundary provenance.

## 6. Plotly.js asset pinning and offline delivery

- Official release: Plotly.js **v3.3.1**, MIT licence.
- JS URL: `https://cdn.plot.ly/plotly-3.3.1.min.js`,
  SHA-256 `e2b0f77ee8156ff9d525852fe4acb7bfe7d85e8a2e1da0523f6d16209b848968`
  (4,838,938 bytes).
- Licence URL:
  `https://raw.githubusercontent.com/plotly/plotly.js/v3.3.1/LICENSE`,
  SHA-256 `8c45d9eaf50c2f72dd9c7ab9ef440788ba58a3538484b5c51c1f17d5128752e7`.
- At build time the assets are downloaded only if not already present in the
  runtime cache and are always verified against those pinned SHA-256 hashes.
  The JS bundle, MIT licence comment, CSS, application JS and payload are
  inlined into each HTML file. No CDN, external font, tile, iframe or runtime
  network request is used by the generated reports.

## 7. Visual design system, accessibility and non-colour encodings

The consolidated Stage 3C/3D design contract is in
[phase-3-design.md](phase-3-design.md) (reference observations, principles,
approval record, final palette HEX values/intended uses and section contracts).
The **final approved Stage 3D palette and UX are implemented** in the working
tree. Palette and interaction summary:

- **Design direction:** deep navy anchor (`#02163B` primary, `#20346C`
  secondary), clean cool-white canvas (`#F4F7FB`), white surfaces (`#FFFFFF`),
  restrained mint (`#1FC287`, `#3AD49C`) accents, primary/secondary text
  `#0B1B34`/`#4A5B73`, borders `#D9E2EC`, muted text on dark `#B9C7DA`,
  rainfall `#5794D0`, vegetation `#167C80`, temperature coral `#EF8275`, soil
  `#B08968`; generous spacing, clear hierarchy and progressive disclosure. No
  logo, copy, proprietary asset or external font from the reference is used;
  font stack is system-first sans-serif.
- **Progressive disclosure:** Overview opens with a scope callout, four
  headline KPIs (managed area, active farms, paddocks and crop types excluding
  pasture), a crop-mix donut, annual crop-area chart, crop-coloured maps and
  concise context cards; historical pasture is understated secondary context.
  Crop history, Crop development, Climate & landscape and Farm insights use
  accessible `<details>` disclosures for secondary detail and provenance
  limitations. The final rendered interface does not include rendered
  governance/cohort/transition-statistics/association/query/pasture-analysis/
  terrain panels; those outputs remain in the validated payload/core for audit
  and reuse and no validated analytical output was removed or recalculated.
- **Charts/maps:** no cross-hatching, hatch fills, stippling or pattern
  encodings. Charts use solid fills, simple lines, direct data labels/units,
  legends and explicit status text; climate incomplete periods and
  missing/insufficient map records use solid amber/missing fills with explicit
  labels and outlines. NDVI quality flags use fixed meaningful symbols. Maps
  use solid crop or spatial-CV fills with clear outlines, local-metre axes,
  automatic rotation and explicit north arrow; colour is never the sole cue.
- **Crop colours (approved final palette):** Wheat `#20346C`, Canola `#1FC287`,
  Barley `#F5B700`, Narrow Leaf Lupin `#EF8275`, Faba Bean `#8A8AC4`,
  Historical pasture `#B7C1CC` (with dark `#0B1B34` text; white text on Wheat
  `#20346C`). Rainfall `#5794D0`, vegetation `#167C80`, temperature coral
  `#EF8275`, soil `#B08968`. No hatching accompanies crop colours.
- **Ramps/context:** Stage 4A HVVI ramp `#DCEAF5`→`#02163B` (within-cohort
  spatial CV, not performance); Stage 4A soil ramp
  `#EEE0CB`→`#DCC3A5`→`#C4A17D`→`#A6805F`→`#8D6346`; NDVI context
  `#8FB8F0`→`#0348A9`; Stage 4B single-farm rainfall `#5794D0`, temperature
  `#EF8275`, vegetation `#167C80`, accumulated heat `#8A8AC4`; farm identity
  colours Brentwood `#315A96`, Caroleese `#168A83`, Kanoona `#D47732`, Rio
  `#8664A8`, Tullokan/Dalkeith `#B74F75`, Woodlands `#657F39`; grid `#E2E8F0`;
  incomplete/caution `#B45309`; missing fill `#E5EBF2`.
- **Status pairs (fg/bg):** Computed `#0B5E45`/`#E3F7EF`, Insufficient
  `#7A4A00`/`#FDF2DF`, No observations `#475569`/`#EEF2F7`, Partial
  `#032767`/`#E6EEFB`, Warning `#8A1C3A`/`#FCECEF`, Exploratory
  `#4B2D8F`/`#EFEAFA`; glyphs and explicit text accompany colour.
- **Non-colour encodings:** status glyphs, text labels, direct data labels and
  units, outlines, legends, tables and insight badges (`○ Feature insight`,
  `○ Supporting insight`, `○ Supported`/`○ Suppressed`); no pattern/hatch
  encoding remains. Colour is never the sole status cue and crop colours are
  categorical identity, not ranking; paddock order stays neutral alphabetical,
  never HVVI-sorted.

**Real-browser and accessibility verification (Stage 3D/3E and Stage 4A/4B):**
`tests/browser/stage3b_regression.js` runs offline Chromium over all seven
views at desktop 1440×1000 and mobile 390×844, checking chart rendering/trace
data/units, filters, linked selection, missing/empty transitions, monthly
completeness/partial labels, soil geometry attribution, insights suppression,
historical-boundary safeguards, responsive layout/overflow, keyboard/focus,
touch targets, contrast/colour-vision-deficiency captures, offline operation
and zero unexpected network/console errors. `tests/browser/rescue_smoke.js`
is the primary Stage 4A/4B real-browser regression across all seven views,
desktop and mobile, verifying shared Plotly lifecycle/deferral/resize, static
hover contracts, per-farm HVVI/soil map panels and legends, soil compatibility,
Overview year-bar interactions, the four-panel field-season hero, event
annotations/meta, excluded-observation breaks, Rio empty state, partial
weather/sowing notes and banned wording (58 checks, 40 screenshots). Results
and screenshots are under runtime `stage3d/` (`stage4b_browser_20261222/` for
Stage 4B; accepted Stage 4A checkpoint at `stage4a_checkpoint_20261222/`);
the separate Stage 3B baseline result hash is preserved.

The manual rendered visual review of all five sections and seven views was
accepted on 22 Dec 2026 and automated browser regression is complete, subject
to final verification. A comprehensive human accessibility assessment
(desktop and mobile, normal vision, protanopia, deuteranopia, tritanopia,
greyscale) has **not been performed** and formal WCAG certification is **not
claimed**; automated browser regression, CVD captures and DOM-harness tests do
not replace that assessment. The combined visual/accessibility gate is
therefore **not fully passed**. Build metadata and the generated package README
carry the final assurance wording (manual visual acceptance 22 Dec 2026;
automated regression complete subject to final verification; accessibility
assessment not performed; WCAG certification not claimed; combined gate not
fully passed).

## 8. Farm Insights narratives and structured queries

- Build-time narratives and the Farm Insights library are deterministic,
  generated from validated payload values and cite the source tables/rows used
  (`<code>table</code> · rows: N` evidence lines). The library has nine thematic
  templates; a view populates up to five primary insights (one prominent
  feature plus supporting cards and progressive disclosure) only where
  evidence supports them, with no quota filler and explicit suppression
  reasons for unsupported themes.
- Claim safeguards apply by theme: composition acknowledges changing farm
  coverage; rotation transitions require supported physical continuity
  (Kanoona historical split-child keys excluded); vegetation development never
  pools heterogeneous crops/paddocks/dates into an inferred common peak/decline
  and defines exact scope/aggregation or suppresses; variability prioritises
  exploration; weather uses farm-specific values or labelled across-farm ranges
  and never sums rainfall/GDD across farms as one measurement; soil/terrain
  retain property-specific resolution/coverage/limits; data gaps surface only
  material relevant gaps. Management considerations are evidence-linked and
  non-prescriptive.
- A prohibited-claim scanner rejects unsupported ranking, significance, causal,
  recommendation or performance language unless it appears only inside an
  approved negation disclaimer.
- Structured client-side queries retained in the embedded core cover only
  `cohort_status`, `paddock_records`, `compare_paddocks`, `climate_context`,
  `pasture_scope`, `thresholds_policy` and `missingness`. Unsupported/free-form
  intents return an unavailable message stating no live AI service is called.
  In the final farmer-facing interface these functions remain in the core for
  audit/reuse and are not rendered as a query form; visible Farm Insights output
  is deterministic evidence-linked cards. `Explore your data` remains collapsed
  and secondary where present.
- There is no live LLM, API, network AI service or additional AI infrastructure
  at build time or runtime.

## 9. Practical investigation considerations

These are non-prescriptive prompts for reviewing the dashboard with a grower,
agronomist or adviser; they are not recommendations and the dashboard does not
prescribe management:

- **Check scope and completeness first.** Confirm the selected farm, season,
  crop, DAS band and COVERAGE/status before interpreting any value; missing or
  insufficient paddocks remain listed and block numeric comparison. Farm-level
  and paddock-level layers are distinct (climate is farm-level SILO grid
  context; soil profiles are paddock raster screening summaries).
- **Use HVVI as a relative within-paddock variability indicator.** Inspect the
  actual NDVI acquisition dates, quality flags and 30-day gap breaks alongside
  HVVI; greater variability does not necessarily mean poorer crop health, and
  no cohort is upgraded to comparative or performance claims.
- **Compare complete periods like-for-like.** Use complete growing-season
  comparisons by default; where a partial period is shown (e.g. December 2026
  to the 20 December cutoff), read the explicit partial label and do not
  compare it silently with complete periods or sum/average rainfall across
  farms. Check SILO code-75 provenance limitations where relevant.
- **Treat soil depth screening and retained terrain context as screening context.** Review property,
  source depth, coverage, resolution/pixel support and `decision_grade=false`
  limitations; a one-paddock farm mean is not evidence of farm-wide variation.
  No fertiliser, drainage, erosion, hydrology or soil-constraint decision should
  be derived from these views.
- **Use insights as investigation prompts.** Read the evidence rows, scope and
  limitations, and follow up with field inspection, soil testing or local advice
  before any management action; suppressed themes indicate insufficient
  evidence in the current scope.
- **Historical boundary changes matter.** Kanoona split-child/merged boundaries
  and changed keys limit year-to-year transitions and soil attribution; use
  only supported same-identity comparisons and never double-count merged
  children.

## 10. Outputs and verification

CLI (from repository root or skill root with runtime Python; see README/GUIDE
for exact environment paths):

```bash
PY=python  # use the existing data-pipeline virtualenv interpreter
$PY src/build_monthly_climate.py          # Stage 3C.2 additive monthly table + manifest
$PY src/build_dashboard.py --farm all
$PY src/build_dashboard.py --farm kanoona
$PY src/build_dashboard.py --build-all-views
$PY src/build_dashboard.py --export-package
```

Reproducible build and execution:

- Inputs are content-addressed (SHA-256 in provenance/build reports); payload
  and HTML are deterministic with no wall-clock timestamp embedded; repeat
  builds produce identical payload fingerprints and HTML hashes.
- Dashboard HTML embeds pinned Plotly.js v3.3.1 (SHA-256 verified), CSS,
  application JS, payload JSON and licence comment; open any file directly via
  `file://` in a modern browser with no server/network.
- Python tests: `$PY -m unittest discover -s tests -v` (Phase 2, Phase 3
  dashboard, Stage 3C.2 monthly climate; see review for exact counts). Node:
  `node --test tests/dashboard_core.test.js tests/dashboard_ui.test.js`
  (core + DOM-harness UI). Repository validation:
  `./scripts/validate.sh`.
- Stage 4A/4B browser suite (externally installed Playwright/Chromium, not
  vendored): `node tests/browser/rescue_smoke.js` writes results and 40
  screenshots under runtime `stage3d/stage4b_browser_20261222/` by default
  (override with `STAGE4_OUT_SUBDIR`). Stage 3D/3E browser suite:
  `node tests/browser/stage3b_regression.js` writes results and screenshots
  under runtime `stage3d/` by default; `--runtime-root`, `--output`, `--scope`,
  `--viewport` options are documented in the script header. Host Chromium
  library/font variables may be needed. Preserve the Stage 3B result hash,
  Stage 3C.2 baseline snapshot and accepted Stage 4A checkpoint.

Runtime outputs (not committed):

- `dashboard/row_crop_intelligence_dashboard_{all,brentwood,caroleese,kanoona,rio,tullokan,woodlands}.html`
- `reports/dashboard_build_report_<scope>.json` (including
  `payload_size_bytes` and `daily_weather_payload_size_bytes`)
- `reports/dashboard_provenance_<scope>.json` (same size metadata)
- `reports/dashboard_build_report_all_views.json`
- `derived/tables/monthly_climate_farm_context.csv` (Stage 3C.2, 360 × 125)
- `reports/monthly_climate_manifest.json` (Stage 3C.2 companion manifest)
- `submission_package/` with 7 self-contained HTML views, package `README.md`
  (purpose/audience, sections, interpretation, practical considerations,
  reproducibility, attribution), `AI_USAGE.md`, `build_report.json`,
  `provenance.json`, Plotly MIT licence and SHA-256 sums.
- `stage3d/results/stage3d_browser_results.json`,
  `stage3d/screenshots/{desktop,mobile}/<scope>/*.png`, per-scope empty
  insights state and 20 desktop CVD captures under `stage3d/screenshots/`;
  `stage3d/stage4a_checkpoint_20261222/` (accepted Stage 4A checkpoint);
  `stage3d/stage4b_browser_20261222/` (Stage 4B results, 40 screenshots).

Tests and verification:

- `tests/dashboard_core.test.js` (Node `node:test`): governance wording,
  payload fidelity, eligible-no-peer behaviour, selection scope/invalidation,
  missingness blocking, query restrictions, narrative safety, non-colour
  encodings and offline source constraints.
- `tests/dashboard_ui.test.js` (Node DOM harness, not browser acceptance):
  all seven views boot offline, section rendering, filter persistence,
  linked selections, Stage 3D Overview/Crop History/Crop Development/Climate &
  Landscape/Farm Insights behaviour, Stage 4A shared behaviour/per-farm map
  panels/area-mode placement, Stage 4B four-panel field-season hero
  traces/axes/band/breaks/hovertemplates/events/meta/notes/empty state, no
  stage/DAS wording, trace data/units, empty/computed states and insight library
  semantics (8 UI tests passing).
- `tests/test_phase3_dashboard.py` (runtime Python `unittest`): manifest/input
  integrity, payload fidelity, public rule cases, peer matching, farm-specific
  generation, determinism, package export, local-metre display geometry,
  missingness/pasture separation, narrative/query restrictions, Stage 3D
  palette/sections/insights/library/suppression/soil and offline portability,
  Stage 4B daily-weather payload/thresholds/coverage/provenance/relative-paths
  and build size metadata, baseline preservation and Assignment 3 preservation
  (16 dashboard tests passing).
- `tests/test_monthly_climate.py` (runtime Python `unittest`): Stage 3C.2
  provenance-adjudication and aggregation units plus runtime schema,
  completeness/partial-month labels, provenance/code-75 propagation,
  reconciliation, deterministic generation, existing-25-table and quarantine
  preservation.
- `tests/browser/stage3b_regression.js` (Stage 3D/3E Playwright/Chromium):
  real-browser regression across all seven scopes desktop/mobile plus
  empty-insight and CVD captures as described in section 7.
- `tests/browser/rescue_smoke.js` (Stage 4A/4B Playwright/Chromium): primary
  real-browser regression across all seven scopes desktop/mobile
  (`PASS 58 browser regression checks across 7 views`, 40 screenshots under
  `stage3d/stage4b_browser_20261222/`).
- Existing Phase 2 tests and `./scripts/validate.sh` are run before handoff;
  exact counts/results are recorded in [phase-3-review.md](phase-3-review.md).

## 11. Limitations and assurance status

- **Manual rendered visual review: accepted on 22 Dec 2026.** Automated
  Stage 3D/3E and Stage 4A/4B real-browser regression and screenshots under
  runtime `stage3d/` are complete, subject to final verification, and support
  but do not replace that review.
- **Comprehensive human accessibility assessment: not performed.** Formal WCAG
  certification is **not claimed**; the combined visual/accessibility gate is
  **not fully passed**. Build metadata, the generated package README and the
  rebuilt package (including `SUPPLEMENTARY_DASHBOARD_INFORMATION.md` and
  all-farms primary entry point) carry this final assurance wording.
- **UI tests are harness-only.** `tests/dashboard_ui.test.js` executes the
  generated HTML's embedded scripts against a dependency-free Node DOM/event
  harness (`tests/dashboard_dom_harness.js`) with real control events and a
  `file://`-style path loader. Passing these tests is not browser acceptance and
  does not substitute for a comprehensive accessibility assessment.
- Targeted rendered diagnostics on the worst-case dot/pasture chart cohorts
  cleared clipping/overlap defects; a comprehensive human accessibility
  assessment is still outstanding.
- **Stage 3D approved UX redesign, Stage 3E submission readiness, and Stage
  4A presentation repairs / Stage 4B field-season intelligence are implemented
  in the working tree** with rebuilt views/package, tests, screenshots and
  updated docs, but no commit, push, merge or PR has been made pending user
  approval. The manual rendered visual review was accepted on 22 Dec 2026;
  automated regression is complete subject to final verification; a
  comprehensive human accessibility assessment and formal WCAG certification
  remain outstanding, so the combined visual/accessibility gate is not fully
  passed. The final interface renders only the five farmer-facing sections;
  structured queries, exploratory associations, standalone transition
  summaries, pasture analysis and terrain records remain in the payload/core,
  not as rendered panels.
- Satellite pixel rasters and terrain hillshade visuals remain deferred/not
  authorised. Historical/split-child soil attribution is prohibited; soil
  depth views cover only the 33 current mapped fields. No fertiliser, drainage,
  erosion, hydrology or soil-constraint recommendations are produced.
- Established pasture remains separate Apr 1–Nov 30 calendar-window context and
  is never compared/ranked against crop DAS HVVI; sown pasture has calendar
  NDVI only. No monthly pasture HVVI or dedicated new pasture analysis is
  present.
- Dashboard cohort thresholds are governance safeguards, not validated
  statistical power/confidence thresholds; computed subsets may not represent
  all managed field-years.
- Climate is SILO farm-level grid context only with no long-term anomaly
  baseline; shared history through 2026-11-30 is preserved and only the
  approved additive overlay 2026-12-01–2026-12-20 is appended with historical
  revisions quarantined and not applied and new-date source-code flags
  disclosed; soil is SLGA/ASF raster screening context (not ANSIS site
  profiles, `decision_grade=false`); terrain is Copernicus GLO-30 DSM fallback
  (30 m, `bare_earth_dtm=false`, `decision_grade=false`, conditioning skipped).
- No commit, push, merge or PR has been made; all changes remain on
  `assignment-4` pending user approval.
