# Row Crop Intelligence Dashboard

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
> on 22 December 2026. Automated real-browser regression across all five
> sections and seven views is complete, subject to final verification; a
> comprehensive human accessibility assessment has not been performed and
> formal WCAG certification is not claimed, so the combined
> visual/accessibility gate is not fully passed. No commit, push, merge or PR
> has been made; changes await user approval.
>
> **Stage 4A presentation repairs and Stage 4B field-season intelligence are implemented.**
> Stage 4A added shared Plotly lifecycle/deferral/resize handling, static
> hover contracts, per-farm HVVI/soil map panels on shared quantitative scales,
> the approved HVVI/soil ramps and farm identity colours, and the relocated
> Crop History area-mode control. Stage 4B replaces the old two-panel
> NDVI/monthly-rain visual with a four-panel field-season hero
> (`#chart-climate-ndvi-rain`) on one shared calendar axis: paddock NDVI
> (base-valid observations, optional p10–p90 band, breaks for >30-day gaps and
> excluded observations), daily rainfall bars plus cumulative rainfall on a
> secondary right axis, daily temperature range/mean with 30 °C and 0 °C
> reference lines, and cumulative heat (GDD base 0) from recorded sowing with
> days-after-sowing context. Event callouts are capped at six (one per family:
> NDVI rise/fall, low rain, heavy rain, heat, frost), selected by severity, with
> no stage inference, Zadoks model or stage ribbon; days after sowing is never
> abbreviated in rendered UI. The payload embeds a read-only additive daily
> weather block (`environment.daily_weather`, schema
> `phase3-dashboard-daily-weather-v1`) with shared dates, per-farm arrays and
> relative-path-only provenance (overlay refresh `20261221`, preserved history
> through 2026-11-30, cutoff 2026-12-20, 718 historical revisions quarantined
> and not applied) plus approved event thresholds
> (`thresholds.field_season_events`). Payload metadata reports
> `meta.schema_version="phase3-dashboard-payload-v2"` and
> `meta.stage="4B"`; build reports, provenance and package views include
> `payload_size_bytes` and `daily_weather_payload_size_bytes`. Stage 4B
> real-browser evidence and screenshots are under runtime
> `stage3d/stage4b_browser_20261222/`; the accepted Stage 4A checkpoint is at
> `stage3d/stage4a_checkpoint_20261222/`.

## Quick Start

**Purpose and audience.** This subskill delivers an offline, decision-support
and exploratory dashboard for Australian grain growers, farm managers,
agronomists and reviewers. It integrates validated cropped-paddock history and
geometry, Sentinel-2 NDVI and within-paddock spatial variability, farm-level
SILO climate, mapped soil context and terrain screening into **five
unnumbered sections**:

1. **Your farm at a glance** — four KPIs, crop-mix donut, annual crop-area
   chart and crop-coloured farm maps.
2. **Crop history** — annual crop-area chart, colour-coded rotation timeline
   with boundary-change symbol, sowing calendar and searchable paddock records.
3. **Crop development** — up to three-paddock NDVI chart, per-farm HVVI map
   panels, neutral alphabetical HVVI dot plot/table and availability statement.
4. **Climate & landscape** — seasonal and monthly climate charts, the
   four-panel field-season hero, soil depth profiles and mapped 0–30 cm soil
   screening estimates.
5. **Farm insights** — deterministic, evidence-linked cards with no live AI or
   network service.

**Open the accepted dashboard.** Open the **all-farms HTML** directly in a
modern browser (`file://` works; no server, internet connection, CDN or map
tiles are required):

```text
${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/row-crop-intelligence-dashboard/dashboard/row_crop_intelligence_dashboard_all.html
```

The generated HTML outputs live under
`${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/row-crop-intelligence-dashboard/dashboard/`
with individual farm views
`row_crop_intelligence_dashboard_{brentwood,caroleese,kanoona,rio,tullokan,woodlands}.html`.
A matching portable export sits under
`${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/row-crop-intelligence-dashboard/submission_package/`
(zip or copy the package directory to share it). Both are generated runtime
outputs and are never committed to Git.

**Reusable skill run instructions.** Runtime paths resolve from
`--runtime-root`, then `$DATA_PIPELINE_DATA_ROOT`, then
`~/my-farm-advisor-runtime` (never hardcode a user home path in code or docs).
Examples below show one developer-machine path only as an illustration; use
your own environment's Python/Node installations. From this directory:

```bash
PY="${PYTHON:-/home/coder/my-farm-advisor-runtime/data-pipeline/.venv/bin/python}"  # example path only
# Full analytical rebuild requires the existing private runtime inputs listed below:
$PY src/prepare_inputs.py                 # optional once: stage workbook/historical boundaries
$PY src/run_phase1_phase2.py              # rebuild validated runtime tables (with cache reuse)
$PY src/build_monthly_climate.py          # Stage 3C.2 monthly climate extension, if rebuilding that table
$PY src/build_dashboard.py --export-package   # build 7 self-contained HTML views + portable package
$PY -m unittest discover -s tests -v      # Python tests
node --test tests/dashboard_core.test.js tests/dashboard_ui.test.js   # JS core + DOM-harness tests
```

An optional additive SILO refresh is run with `$PY src/silo_refresh.py` only
when `SILO_EMAIL` is supplied in the process environment (read in memory only;
never persisted or logged). See [GUIDE.md](GUIDE.md) and
[PROVENANCE.md](PROVENANCE.md) for build order and provenance details.

**Dependencies and prerequisites.**

- **To open/share the dashboard:** only a modern desktop or mobile browser.
  The portable package's seven HTML files are self-contained and work offline;
  no Python, Node, network or private data are needed to view them.
- **To run tests or rebuild dashboards:** Python 3.12 with pandas, numpy,
  geopandas, rasterio, shapely, pyproj and matplotlib; Node.js for JavaScript
  tests; optionally Playwright/Chromium installed outside the repository for
  the real-browser regression suite. Pinned Plotly.js v3.3.1 is fetched into
  the runtime cache (hash-verified) if absent and inlined into each HTML.
- **For a full analytical reproduction from raw inputs:** the existing
  read-only private runtime sources under
  `${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/data-pipeline/` are
  required — Sentinel-2 NDVI rasters/scene inventories, shared SILO daily
  weather base history, SLGA/ASF soil rasters and Copernicus GLO-30 terrain
  rasters/context, current farm boundaries — plus the grower workbook
  (`Planting dates.xlsx`) and project historical boundaries staged by the
  skill. These are private/existing data and are **not** included in Git or
  the portable package. Without them the scripts cannot rebuild the analytical
  tables, but the delivered offline HTML dashboards still function fully.

**Further documents.** [SUPPLEMENTARY_DASHBOARD_INFORMATION.md](SUPPLEMENTARY_DASHBOARD_INFORMATION.md)
is the standalone overview of purpose, data, dashboard sections,
interpretation, findings, limitations, AI use and references.
[AI_USAGE.md](AI_USAGE.md) discloses actual ChatGPT (OpenAI) and OpenCode
assistance, deterministic boundaries and automated verification versus human
review.

A multi-farm agricultural intelligence data foundation for an Australian grain
enterprise. It combines grower workbook crop history, historical and current
paddock geometry, per-acquisition Sentinel-2 NDVI, spatial HVVI, SILO climate,
SLGA/ASF soil and Copernicus DSM terrain context into validated runtime tables
for the five-section dashboard.

**Purpose and audience:** a decision-support and exploratory dashboard for
Australian grain growers, farm managers, agronomists and reviewers. It brings
validated farm records, paddock history and geometry, crop development, climate
context, soil/terrain screening and deterministic evidence-linked insights
together in five unnumbered, offline views. It supports questions to investigate
with a grower or adviser; it does not prescribe management or rank farms.

**Status:** Phase 1 and Phase 2 data build is complete and validated, with the
approved Stage 3B.2 additive-only SILO climate refresh applied (new dates
2026-12-01–2026-12-20 appended after preserved history through 2026-11-30; 2026
calendar-year rows partial at 354/365 days). The Phase 3 offline **Plotly.js
static, self-contained HTML** dashboard is implemented in the working tree for
all six validated farms and the all-farm view, with Stage 0/1 behavioural
repairs, the Stage 2 navy/mint redesign and the **Stage 3D approved UX redesign
implemented**: final approved palette, five unnumbered sections and intros,
full-width farm map exploration, crop-history composition and rotation timeline,
default-populated paddock development exploration with a three-paddock cap,
a four-panel field-season hero (paddock NDVI, daily and cumulative rainfall,
temperature range/mean, and cumulative heat from recorded sowing),
selectable soil depth profiles, and a deterministic nine-template Farm Insights
library showing up to five evidence-supported insights (one feature plus
supporting cards). **Stage 4A presentation repairs** (shared Plotly lifecycle,
hover contracts, per-farm HVVI/soil map panels, palette/ramp updates) and
**Stage 4B integrated field-season intelligence** (daily-weather payload and
event annotations with no stage inference) are implemented. **Stage 3C.2
controlled additive monthly climate extension** (360 farm-month rows plus
companion provenance manifest) and **Stage 3E submission preparation and
automated verification** are implemented, with rebuilt offline views,
regression suite, screenshots, updated submission package, reports, provenance
and documentation. **No commit, push, merge or PR has been made.** The manual
rendered visual review of the Stage 4A/4B dashboard was accepted on 22 Dec 2026,
and automated real-browser regression across all five sections and seven views
is complete, subject to final verification. A comprehensive human
accessibility assessment has not been performed, formal WCAG certification is
not claimed, and the combined visual/accessibility gate is therefore not fully
passed.

## What Phase 1/2 delivers

| Area | Delivered |
|---|---|
| Runtime boundary | Dedicated project namespace under `${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/row-crop-intelligence-dashboard/` with `inputs/`, `derived/tables/`, `derived/cache/`, `reports/`; existing data-pipeline tree read-only |
| Crop history | 164 managed physical field-years (149 sown crop, 10 established pasture, 5 sown pasture), canonical geometry/areas, workbook provenance and conflict handling |
| NDVI | 2,611 per-acquisition observations across 164 field-years; 2,453 base-valid and 2,422 HVVI-eligible; calendar-date series with no interpolation |
| Spatial HVVI | 447 sown-crop field-year × 60-day band rows; 1,621 observations; primary median + IQR, supplementary mean + SD; 388 computed, 55 insufficient, 4 no observations |
| Pasture | 10 established-pasture field-years with separate Apr 1–Nov 30 calendar-window spatial HVVI (152 observations, 10 computed); 5 sown-pasture field-years calendar NDVI context only; no pasture DAS HVVI, no monthly pasture HVVI |
| Environment | 60 SILO farm-year climate rows refreshed by the approved additive-only overlay (shared history preserved through 2026-11-30; new dates 2026-12-01–2026-12-20 appended, 120 rows, common reporting cutoff 2026-12-20; 2026 calendar-year partial at 354/365 days; 718 historical revisions quarantined, not applied; 2026-12-20 source-code flags disclosed); 33 fields of SLGA/ASF soil screening context (35 property-depth rows); 33 fields of Copernicus GLO-30 DSM terrain context with explicit limitations |
| Relationships | 15 descriptive crop-band rows and 24 exploratory association rows with sample sizes; no inference, ranking, causation or prescriptions |
| Review artifacts | Full runtime tables/caches/reports outside Git; 23 small deterministic CSVs under [`docs/phase-2-samples/`](docs/phase-2-samples/README.md) |

## What Phase 3 delivers

| Area | Delivered |
|---|---|
| Offline dashboard (Stage 3D/3E + Stage 4A/4B) | Seven self-contained offline HTML views (`all` plus `brentwood`, `caroleese`, `kanoona`, `rio`, `tullokan`, `woodlands`) with five unnumbered sections: **Your farm at a glance** (four KPIs), **Crop history**, **Crop development**, **Climate & landscape**, **Farm insights**; approved intros, full-width map exploration (desktop map cards/mobile single-map selector), annual crop composition and colour-coded rotation timeline, default populated paddock NDVI chart with up to three paddocks, per-farm HVVI map panels, four-panel field-season hero with event callouts and no stage inference, seasonal and monthly climate charts, selectable soil depth profiles, nine-template deterministic insights library (up to five primary supporting insights with feature card), and progressive-disclosure secondary detail; Stage 4A shared Plotly lifecycle/deferral/resize and hover contract. **Final interface scope:** only the five rendered sections and controls are visible; restricted structured queries, exploratory associations, rotation-transition summaries (except where used by a supported insight card), established-pasture analysis and terrain records remain in the embedded payload/core for audit and reuse and are not additional rendered panels |
| Cohort governance | 117 cohorts (39 farm-year-crop × 3 DAS bands; 447 band rows): 4 Eligible, 0 Qualified, 113 descriptive-only, 0 pairwise-comparison-eligible; minimum 10 computed records, ≥80% Eligible, 70–<80% Qualified, sparse-crop suppression; statuses kept separate from comparison and paddock exploration |
| Paddock exploration | Neutral alphabetical ordering; all managed records and missingness retained; missing/insufficient never zero-filled and block numeric comparison; cohort-scoped selection with invalidation; descriptive differences explicitly not statistically tested |
| Pasture | Established pasture separate Apr 1–Nov 30 calendar-window spatial HVVI (10 field-years, 152 observations); sown pasture calendar NDVI only; never compared with crop DAS HVVI |
| Design system (Stage 3C/3D + Stage 4A final) | Approved final palette applied (navy `#02163B`/`#20346C`, mint `#1FC287`/`#3AD49C`, canvas/surface `#F4F7FB`/`#FFFFFF`, text `#0B1B34`/`#4A5B73`, borders `#D9E2EC`, muted-on-dark `#B9C7DA`, rainfall `#5794D0`, vegetation `#167C80`, temperature coral `#EF8275`, soil `#B08968`, crop colours Wheat `#20346C`, Canola `#1FC287`, Barley `#F5B700`, Narrow Leaf Lupin `#EF8275`, Faba Bean `#8A8AC4`, historical pasture `#B7C1CC`); Stage 4A HVVI ramp `#DCEAF5`→`#02163B`, soil ramp `#EEE0CB`→`#DCC3A5`→`#C4A17D`→`#A6805F`→`#8D6346`, farm identity colours Brentwood `#315A96`, Caroleese `#168A83`, Kanoona `#D47732`, Rio `#8664A8`, Tullokan/Dalkeith `#B74F75`, Woodlands `#657F39`; single-farm rainfall `#5794D0`, temperature `#EF8275`, vegetation `#167C80`, accumulated heat `#8A8AC4`; system-first sans, no external fonts; no hatch/pattern/stipple fills; solid fills, direct labels/units, legends, status glyphs and accessible `<details>` for secondary tables/provenance; colour never sole cue |
| Overview / Crop History | Full-width map prominence with desktop map cards (~2–3) and mobile single-map selector; all-farms latest view shows the five farms with recorded data and explains Rio's 2026 absence while keeping 2025 records accessible; headline managed/cropped areas round to whole ha with exact-precision detail; historical pasture secondary/understated; annual crop-composition chart and colour-coded rotation timeline primary; sowing/variety exploration below; rotation-transition summaries are retained in the payload/core with Kanoona historical split-child safeguards (no unsupported transitions or double counting) and used only where a supported insight card references them; no standalone transition table/chart is rendered |
| Crop Development | Default populated chart uses a compatible focused paddock or first suitable alphabetical paddock with base-valid NDVI; up to three paddocks; traces identified by farm/crop/paddock/season; 30-day line breaks only, never interpolating excluded/invalid gaps; the final interface presents HVVI values side by side in per-farm map panels, a neutral alphabetical dot plot and paddock records; the underlying core retains restricted descriptive comparison rules (same farm/year/crop/DAS band/domain with sufficient observations, percentage-point differences only, blocked for missing/insufficient) and structured query functions but does not render a separate comparison panel or query form; exact HVVI interpretation copy retained; pasture remains separate/not ranked against crop DAS HVVI |
| Climate & Landscape and soil | Four-panel field-season hero (`chart-climate-ndvi-rain`) on one shared calendar date axis: paddock NDVI (base-valid observations, optional p10–p90 band, breaks for >30-day gaps and excluded observations, no bridging), daily rainfall bars plus cumulative rainfall on a right-hand overlay axis (`y5` overlaying `y2`), daily temperature range/mean with 30 °C and 0 °C reference lines drawn as shapes, and cumulative heat (GDD base 0) from recorded sowing with days-after-sowing context (never abbreviated `DAS` in UI); event annotations capped at six (one each for NDVI rise/fall, low rain, heavy rain, heat, frost; thresholds 15 mm rain, 14 consecutive days <1 mm, tmax ≥30 °C, tmin ≤0 °C, NDVI rise ≥+0.10, fall ≤−0.15), with `layout.meta.field_season` summaries and `name="event:<kind>"`/`meta.event_kind`; no stage inference, Zadoks model, stage ribbon or causal claim; seasonal/monthly rainfall and temperature charts retain manifest-derived partial labels (`December rainfall · 1–20 December`, `2026 year to date · 20 December 2026`) and completeness; cross-farm selections never sum/average rainfall; complete growing-season comparisons default; selectable soil depth profiles use only existing audited per-field property-depth statistics, discrete source-depth bars (never fitted smooth curves), farm summary unweighted mean of paddock estimates with paddock count/range/median and explicit paddock resolution/pixel support/coverage/limitations/`decision_grade=false`; no fertiliser/drainage/erosion/hydrology/soil-constraint recommendations; no historical/split-child soil attribution; daily-weather payload (`environment.daily_weather`, schema `phase3-dashboard-daily-weather-v1`) embeds shared dates, per-farm `rain_mm`/`tmax_c`/`tmin_c`/`tavg_c`/`gdd_base_0`, thresholds at `thresholds.field_season_events`, relative-path-only overlay/quarantine provenance, historical-revision counts (718 value changes detected, 0 applied) and source-code flags |
| Farm Insights | Nine deterministic thematic templates as a library (not nine cards), up to five primary insights: one prominent feature plus supporting cards and progressive disclosure; no quota filler; claim safeguards by theme; evidence-linked non-prescriptive management considerations; `Explore your data` collapsed/secondary; no live LLM, API or network AI service |
| Monthly climate (Stage 3C.2) | Additive `derived/tables/monthly_climate_farm_context.csv` (360 farm × month rows, 125 columns; 354 complete calendar months + 6 partial December 2026 rows complete to 2026-12-20) and companion `reports/monthly_climate_manifest.json`; farm-level rainfall/temperature/GDD, explicit partial/missing/scope semantics, per-variable original-vs-refresh provenance and code-75 propagation, official SILO meanings and monthly↔daily/seasonal reconciliation; monthly visuals and labels embedded in Stage 3D views from validated payload metadata |
| Climate refresh (Stage 3B.2) | Approved additive-only SILO overlay (`product RXNJE`, six existing locations/variables/units, no estimation or interpolation) appended only 2026-12-01–2026-12-20 after preserved base history; common reporting cutoff 2026-12-20; historical revisions quarantined and not applied; new-date source-code flags preserved as delivered and disclosed; shared data-pipeline/au-paddocks inputs unchanged; dashboard payload/narratives/query/HTML derive completeness and refresh disclosures from validated metadata |
| Narratives and queries | Deterministic, evidence-linked build-time narratives rendered as Farm Insights cards; seven restricted structured client-side query intents remain in the embedded core/payload for audit and reuse and are not rendered as a query form; no live LLM, API or network AI service |
| Provenance and assets | Plotly.js v3.3.1 pinned, MIT licence retained, SHA-256 verified, fully inlined; machine-readable build reports/provenance include payload size metadata (`payload_size_bytes`, `daily_weather_payload_size_bytes`; runtime all-farms daily weather 292,631 bytes of 8,092,965-byte payload; Brentwood 72,234 bytes of 718,397) and final assurance metadata; rebuilt portable package under runtime `submission_package/` (7 HTMLs, README, `SUPPLEMENTARY_DASHBOARD_INFORMATION.md`, `AI_USAGE.md`, reports, licence, checksums; primary entry all-farms HTML); Stage 3D/3E, Stage 4A checkpoint and Stage 4B browser results/screenshots under runtime `stage3d/`; no raw datasets or boundaries included. **Assurance:** manual rendered visual review accepted 22 Dec 2026; automated browser regression complete, subject to final verification; comprehensive human accessibility assessment not performed; formal WCAG certification not claimed; combined visual/accessibility gate not fully passed |

## Key documents

| Document | Purpose |
|---|---|
| [docs/phase-3-review.md](docs/phase-3-review.md) | Phase 3 implementation review: Stage 3D/3E plus Stage 4A/4B changes, visualisations, tests, hashes, submission package and visual/accessibility assurance status |
| [docs/phase-3-design.md](docs/phase-3-design.md) | Consolidated Stage 3C/3D approved design contract and implementation status: final palette, approvals, section contracts and assurance status |
| [docs/phase-3-methodology.md](docs/phase-3-methodology.md) | Implemented Phase 3 methodology: purpose/audience, datasets, visualisations/interactions, HVVI calculation/interpretation, climate/soil/insights, limitations, reproducibility and source attribution |
| [AI_USAGE.md](AI_USAGE.md) | Actual AI assistance, deterministic boundaries and independent verification |
| [docs/phase-2-review.md](docs/phase-2-review.md) | Actual Phase 2 outputs, calculations, reconciliation notes and validation |
| [docs/phase-2-methodology.md](docs/phase-2-methodology.md) | Implemented methodology and rules |
| [docs/framework-decision.md](docs/framework-decision.md) | Framework choice, Phase 3 implementation and constraints |
| [docs/phase-0-data-audit.md](docs/phase-0-data-audit.md) | Approved Phase 0 capability audit |
| [GUIDE.md](GUIDE.md) | Build order, modules, output tables and checks |
| [AGENTS.md](AGENTS.md) | Local operating rules and guardrails |
| [PROVENANCE.md](PROVENANCE.md) | Origin, inputs and artifact provenance |
| [SUPPLEMENTARY_DASHBOARD_INFORMATION.md](SUPPLEMENTARY_DASHBOARD_INFORMATION.md) | Standalone assignment submission document: purpose, data, sections, findings, limitations, AI use and references |

## Runtime layout

```text
${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/
  data-pipeline/                    # existing runtime; read-only for this skill
  row-crop-intelligence-dashboard/
    inputs/                         # copied workbook + provenance + historical boundaries
    inputs/plotly/                  # pinned Plotly.js v3.3.1 bundle + MIT licence cache
    derived/tables/                 # 25 derived CSVs (Phase 1/2 outputs, read only for Phase 3)
    derived/weather_refresh/        # promoted approved additive SILO overlay (120 rows) + manifest metadata
    derived/cache/ndvi_acquisitions/# 164 per-field-year caches + manifest
    reports/                        # Phase 2 + monthly manifest + dashboard build reports, provenance and run summary JSON
    dashboard/                      # generated self-contained offline HTML reports
    submission_package/             # portable offline package (7 HTMLs, README, SUPPLEMENTARY_DASHBOARD_INFORMATION.md, AI_USAGE.md, reports, licence, SHA-256)
    stage3b/, stage3b2/             # earlier runtime-only browser regression, baseline snapshot and refresh/quarantine evidence
    stage3c2/                       # Stage 3C.2 baseline snapshot and monthly extension evidence
    stage3d/                        # Stage 3D/3E browser results, Stage 4A checkpoint and Stage 4B browser evidence/screenshots
```

## Rerun (from this directory)

Use the runtime Python (it has pandas, numpy, scipy, geopandas, rasterio,
shapely, pyproj and matplotlib):

```bash
# Example developer path only — use your environment's runtime Python and set
# DATA_PIPELINE_DATA_ROOT (or pass --runtime-root) if not using ~/my-farm-advisor-runtime.
PY="${PYTHON:-/home/coder/my-farm-advisor-runtime/data-pipeline/.venv/bin/python}"
$PY src/prepare_inputs.py          # stage workbook/historical boundaries + hashes (once)
# optional controlled SILO refresh (requires SILO_EMAIL in process env only; never persisted/logged):
# $PY src/silo_refresh.py          # stages validation, quarantines historical revisions, promotes additive overlay
$PY src/run_phase1_phase2.py       # full Phase 1/2 build with cache reuse and approved overlay
$PY src/export_review_samples.py   # small deterministic review slices
$PY src/build_dashboard.py --export-package  # all 7 offline dashboards + portable package
$PY -m unittest discover -s tests -v
node --test tests/dashboard_core.test.js tests/dashboard_ui.test.js  # JS core + UI DOM-harness tests (not browser acceptance)
```

The approved additive overlay is read from `derived/weather_refresh/` only when
its manifest/validation metadata are present and valid; shared base history
through 2026-11-30 remains read-only. No historical revision is ever applied.

To open a generated dashboard, open the **primary all-farms HTML** directly in a
modern browser (`file://` works; no server, CDN, tiles or network required):
`${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/row-crop-intelligence-dashboard/dashboard/row_crop_intelligence_dashboard_all.html`
or the matching HTML inside `submission_package/`. Farm-specific files are
`row_crop_intelligence_dashboard_<farm_slug>.html` for `brentwood`, `caroleese`,
`kanoona`, `rio`, `tullokan` and `woodlands`. Full analytical reproduction
additionally requires the private/existing runtime inputs described in Quick
Start; the portable HTML dashboards themselves need only a browser.

### Real-browser regression (Stage 4A/4B suite)

The Stage 4A/4B browser suite (`tests/browser/rescue_smoke.js`) requires Node and
Playwright/Chromium installed outside this repository (no browser dependencies
are vendored; no network is used). It opens all seven generated HTML files from
`file://` in an offline Chromium context for desktop (1440×1000) and mobile
(390×844), verifies chart rendering/deferral/resize, static hover contracts,
the four-panel field-season hero, event annotations/meta, threshold-driven
event selection, breaks for gaps and excluded observations, dynamic partial
weather/sowing notes, per-farm HVVI/soil map panels and legends, soil
compatibility, Overview year-bar interaction, banned wording and zero
unexpected requests/errors. It writes results and screenshots under runtime
`stage3d/` (default subdirectory `stage4b_browser_20261222/`; override with
`STAGE4_OUT_SUBDIR`):

```bash
NODE_PATH=/path/to/external/node_modules \
  node tests/browser/rescue_smoke.js
```

The older Stage 3D/3E suite `tests/browser/stage3b_regression.js` is retained
for historical baseline checks and writes under runtime `stage3d/`; preserve
the Stage 3B baseline results file separately under runtime `stage3b/`.

`DATA_PIPELINE_DATA_ROOT` may be set explicitly; otherwise the shared runtime
falls back to `~/my-farm-advisor-runtime`. No script writes into
`data-pipeline/`.

## Guardrails at a glance

- HVVI is **spatial** CV of valid paddock NDVI pixels per acquisition, never a
  temporal CV across acquisition dates.
- DAS HVVI applies only to sown crops in `0–59`, `60–119`, `120–179` DAS; never
  at 180+ DAS; ≥3 observations per field-year-band are required.
- All pasture is excluded from DAS HVVI. Established pasture gets a separate
  Apr 1–Nov 30 calendar-window spatial HVVI and is never ranked against crop
  DAS HVVI; sown pasture is calendar NDVI context only.
- NDVI is not interpolated; gaps and quality flags remain explicit.
- Climate is farm-level SILO context with no long-term anomaly baseline; shared
  base history through 2026-11-30 is preserved, only approved additive new dates
  through the common reporting cutoff 2026-12-20 are appended, historical
  revisions are quarantined and never applied, and new-date source-code flags
  are preserved as delivered and disclosed; soil is SLGA/ASF raster screening
  context, not ANSIS site profiles; terrain is Copernicus GLO-30 DSM fallback
  with coarse/unconditioned warnings, not a bare-earth DTM. None is
  decision-grade for drainage, hydrology, erosion or fertiliser prescriptions.
- Exploratory relationships are descriptive only: no p-values, inference,
  causation, crop ranking or prescriptions.

Phase 3 dashboard guardrails:

- HVVI is always described as within-paddock spatial variability/spatial CV,
  never a crop performance, soil health or quality score.
- Cohort status, comparison status and paddock-exploration status remain
  visibly separate; exploration never upgrades a descriptive-only cohort or
  creates a cohort-level peer group.
- Cohort thresholds are governance safeguards, not statistically validated
  confidence/power thresholds; missingness and representativeness warnings
  apply even above 80% coverage.
- Farm Intelligence renders deterministic evidence-linked insight cards in the
  final interface, while restricted structured client-side query functions
  remain in the embedded core for audit/reuse only. No live LLM, API or network
  AI service is used; no rendered query form is shown.
- Offline outputs only: no external fonts, tiles, CDNs or network requests.
  The Stage 3D approved final palette is implemented, with no hatch/pattern/
  stipple encodings, solid fills, direct labels/units, legends, status glyphs
  and system-first sans. Preserve the five unnumbered section headings/intros,
  protected paddock/cohort safeguards and no-fill/no-interpolation rules.
- Climate visualisations are farm-level SILO context only; never sum or average
  rainfall across farms, never compare partial with complete periods silently,
  and derive partial labels/completeness from validated monthly payload
  metadata. Soil depth profiles use only existing audited per-field property-
  depth statistics; farm summaries are unweighted means of paddock estimates,
  never area-weighted; paddocks are discrete source depths; no smooth fitted
  curve, no historical/split-child attribution and no fertiliser/drainage/
  erosion/hydrology/soil-constraint recommendations. Satellite pixel rasters
  and terrain hillshade visuals remain deferred/not authorised.
- Manual rendered visual review of the Stage 4A/4B dashboard: **accepted on
  22 Dec 2026**. Automated browser regression across all five sections and seven
  views (desktop/mobile): **completed, subject to final verification**.
  Comprehensive human accessibility assessment: **not performed**. Formal WCAG
  certification: **not claimed**. The combined visual/accessibility gate is
  therefore **not fully passed**; automated tests and screenshots do not
  replace a comprehensive accessibility assessment. Build metadata and the
  generated package README carry this same final assurance wording.
- All operational data, caches, Plotly bundle, generated HTML and package
  outputs stay outside Git under the runtime namespace. `SILO_EMAIL` is read
  from the process environment in memory only and is never written, logged or
  embedded in any file, report or dashboard.

Full Phase 2 details are in [docs/phase-2-review.md](docs/phase-2-review.md);
Phase 3 details are in [docs/phase-3-review.md](docs/phase-3-review.md).
Upstream attribution: the My Farm Advisor repository conventions and skill
framework are attributed to Clayton Young / Superior Byte Works, LLC
(@borealBytes) under Apache-2.0 as recorded in `SKILL.md`; the Row Crop
Intelligence Dashboard subskill and assignment documentation were developed as
assignment work on branch `assignment-4` without reassigning upstream
authorship.
