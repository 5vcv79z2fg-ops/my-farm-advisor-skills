---
name: row-crop-intelligence-dashboard
description: >
  Multi-farm row-crop intelligence data build and review workflow: canonical
  crop history and paddock geometry from the grower workbook and historical
  boundaries, per-acquisition Sentinel-2 NDVI extraction, spatial HVVI by
  60-day days-after-sowing band, established-pasture calendar-window HVVI,
  SILO climate, SLGA/ASF soil and Copernicus DSM terrain context, and
  descriptive exploratory relationships, and the offline Plotly.js static
  dashboard for all six validated farms. Use when building, validating or
  reviewing the Row Crop Intelligence Dashboard data foundation or dashboard.
license: Apache-2.0
metadata:
  author: Clayton Young / Superior Byte Works, LLC (@borealBytes)
  version: "0.3.0"
  skill-author: Clayton Young / Superior Byte Works, LLC (@borealBytes)
  skill-version: "0.3.0"
---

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


# Row Crop Intelligence Dashboard

Multi-farm data foundation and dashboard for the five-section Row Crop
Intelligence Dashboard (**Your farm at a glance**; **Crop history**; **Crop
development**; **Climate & landscape**; **Farm insights**; protected DOM IDs
and legacy controls retained). Phases 1 and 2 are built and
validated, with the approved Stage 3B.2 additive-only SILO climate refresh
applied (new dates 2026-12-01–2026-12-20 after preserved history through
2026-11-30; 2026 calendar-year partial at 354/365 days; historical revisions
quarantined, not applied). The Phase 3 offline Plotly.js static dashboard is
implemented in the working tree for all six validated farms and the all-farm
view, including Stage 0/1 behavioural repairs, the Stage 2 navy/mint redesign
and the **Stage 3D approved UX redesign** (final approved palette, five
unnumbered sections/intros, full-width map exploration, crop-history rotation
timeline, default-populated paddock NDVI exploration, a four-panel
field-season hero (paddock NDVI, daily and cumulative rainfall, daily
temperature, cumulative heat from recorded sowing) with up to six event
callouts and no stage inference, seasonal and monthly climate charts with
manifest-derived partial labels, selectable Category B soil depth profiles and
a nine-template Farm Insights library). **Stage 4A presentation repairs**
(shared Plotly lifecycle/deferral/resize, static hover contracts, per-farm
HVVI/soil map panels, approved ramps/farm identity colours) and **Stage 4B
field-season intelligence** (additive daily-weather payload
`environment.daily_weather`, schema `phase3-dashboard-daily-weather-v1`;
relative-path-only provenance; approved event thresholds; four-panel hero with
annotation metadata; no Zadoks/stage inference or stage ribbon) are implemented.
Stage 3C.2 controlled additive monthly climate extension is implemented (360
farm-month rows plus companion manifest) and Stage 3E automated verification,
screenshots, rebuilt package and documentation are prepared. Payload is
`phase3-dashboard-payload-v2` (`meta.stage="4B"`). No commit, push, merge or PR
has been made. The manual rendered visual review was accepted on 22 Dec 2026
and automated real-browser regression is complete, subject to final
verification; a comprehensive human accessibility assessment has not been
performed and formal WCAG certification is not claimed, so the combined
visual/accessibility gate is not fully passed. The final farmer-facing
interface renders only the five sections and their controls; structured
query functions, exploratory associations, standalone rotation-transition
summaries, pasture analysis and terrain context remain in the embedded
payload/core for audit/reuse.

## When to load

Load this subskill when the task is:

- Rebuilding or reviewing the managed crop-history, geometry and area tables.
- Extracting per-acquisition Sentinel-2 NDVI for managed field-years.
- Computing spatial HVVI by 60-day DAS band or established-pasture calendar
  HVVI.
- Preparing farm-level climate (including controlled additive-only SILO
  refreshes), paddock screening soil/terrain context, or descriptive
  HVVI–environment relationships.
- Building or reviewing the Phase 3 offline dashboard, cohort governance,
  paddock exploration, deterministic Farm Insights cards, retained structured
  query core logic or submission documentation.

Do not use it to interpret one field-season storyline; that is
[field-season dashboard](../eda-field-season-dashboard/SKILL.md). Do not rank
or compare management regions; that is
[field comparison](../eda-field-comparison/SKILL.md).

## Start here

| File | Why |
|---|---|
| [README.md](README.md) | overview, current phase status, headline counts, rerun commands |
| [GUIDE.md](GUIDE.md) | build order, modules, output tables, contracts and checks |
| [AGENTS.md](AGENTS.md) | local operating rules, boundaries and guardrails |
| [PROVENANCE.md](PROVENANCE.md) | origin, data sources and committed/runtime artifacts |
| [docs/phase-3-review.md](docs/phase-3-review.md) | **current review gate**: Stage 3D/3E implemented outputs, visualisations, tests, hashes, package and visual/accessibility assurance status |
| [SUPPLEMENTARY_DASHBOARD_INFORMATION.md](SUPPLEMENTARY_DASHBOARD_INFORMATION.md) | standalone assignment submission document: purpose, data, sections, findings, limitations, AI use and references |
| [docs/phase-3-design.md](docs/phase-3-design.md) | Consolidated Stage 3C/3D design contract: approved final palette, approval record and implemented section specifications |
| [docs/phase-3-methodology.md](docs/phase-3-methodology.md) | Implemented Phase 3 methodology: purpose/audience, datasets, visualisations/interactions, HVVI interpretation, limitations, reproducibility and attribution |
| [AI_USAGE.md](AI_USAGE.md) | actual AI assistance, deterministic boundaries and independent verification |
| [docs/phase-2-review.md](docs/phase-2-review.md) | Phase 2 outputs and validation |
| [docs/phase-2-methodology.md](docs/phase-2-methodology.md) | concise implemented methodology |
| [docs/framework-decision.md](docs/framework-decision.md) | Phase 3 framework decision (Plotly.js static HTML) |
| [docs/phase-0-data-audit.md](docs/phase-0-data-audit.md) | approved Phase 0 capability audit |
| [docs/phase-2-samples/README.md](docs/phase-2-samples/README.md) | small representative review CSVs |

## Current gate

- Phase 0 complete and unchanged.
- Phase 1 runtime inputs, provenance, caches and per-acquisition NDVI extractor
  complete.
- Phase 2 crop history, spatial HVVI, pasture calendar HVVI, environment
  context, descriptive/exploratory tables, tests and review samples complete.
  The approved Stage 3B.2 additive-only SILO refresh updated the climate table
  (2026-12-01–2026-12-20 appended after preserved history through 2026-11-30;
  2026 calendar-year partial 354/365 days through common cutoff 2026-12-20;
  historical revisions quarantined/not applied; new-date source-code flags
  disclosed).
- Phase 3 offline Plotly.js static HTML dashboard implemented for `--farm all`
  and six individual farms, with deterministic payload/insights, retained
  structured-query core logic, machine-readable reports, rebuilt portable
  submission package (including `SUPPLEMENTARY_DASHBOARD_INFORMATION.md` with
  all-farms HTML as primary entry), Stage 1 functional repairs, the Stage 2
  navy/mint visual redesign and the **Stage 3D approved UX redesign** (final
  palette, five unnumbered sections/intros, full-width maps with desktop
  cards/mobile selector, crop composition/rotation timeline, default populated
  paddock NDVI exploration up to three paddocks with gap breaks, Stage 4B
  four-panel field-season hero (`chart-climate-ndvi-rain`) with
  manifest-derived partial labels, monthly climate charts, selectable
  Category B soil depth profiles, nine-template deterministic insights library
  with up to five evidence-supported primary insights; solid fills, direct
  labels/units, legends, status glyphs, no hatch/pattern encodings). The final
  interface displays only the five sections and controls; structured queries,
  exploratory associations, standalone transition summaries, pasture analysis
  and terrain records remain in the payload/core.
- Stage 4A/4B offline dashboard presentation/field-season layer: shared Plotly
  lifecycle/deferral/resize and static hover contracts, per-farm HVVI/soil map
  panels, approved HVVI/soil ramps and farm identity colours, and the
  four-panel field-season hero (`#chart-climate-ndvi-rain`) driven by read-only
  daily SILO weather embedded as additive `environment.daily_weather`
  (`phase3-dashboard-daily-weather-v1`) with `thresholds.field_season_events`,
  event callouts capped at six and `layout.meta.field_season` summaries. No
  stage inference, Zadoks model or stage ribbon; days after sowing is never
  rendered as `DAS`. Evidence is under runtime `stage3d/stage4b_browser_20261222/`
  with the Stage 4A checkpoint at `stage3d/stage4a_checkpoint_20261222/`.
- Stage 3C.2 additive monthly climate analytical extension implemented:
  `derived/tables/monthly_climate_farm_context.csv` (360 rows × 125 columns)
  and companion `reports/monthly_climate_manifest.json` (provenance,
  reconciliation, validation); its monthly values/labels are embedded in
  Stage 3D visuals from validated payload/metadata.
- **Assurance status:** manual rendered visual review of the Stage 4A/4B
  dashboard was **accepted on 22 Dec 2026**, and automated real-browser
  regression across all five sections and seven views (desktop and mobile) is
  **complete, subject to final verification**. A comprehensive human
  accessibility assessment has **not been performed**, formal WCAG
  certification is **not claimed**, and the combined visual/accessibility gate
  is therefore **not fully passed**. Automated browser regression and
  screenshots support but do not replace a comprehensive accessibility
  assessment. Package metadata (`build_report.json`, `provenance.json`) and
  the generated package README carry this final wording; the portable package
  includes `SUPPLEMENTARY_DASHBOARD_INFORMATION.md` and identifies the
  all-farms HTML as primary entry point.
- **Do not commit, push, merge or open a PR** until the user approves the
  documentation and final verification; do not represent the combined
  visual/accessibility gate as fully passed.

## Build order

```bash
# once, to stage runtime inputs and provenance
python src/prepare_inputs.py
# optional controlled additive SILO refresh (SILO_EMAIL in process env only;
# validates/quarantines history revisions; appends only approved new dates)
python src/silo_refresh.py
# full Phase 1/2 build (uses validated base + approved additive overlay)
python src/run_phase1_phase2.py
# small review-sample export
python src/export_review_samples.py
# Phase 3 dashboard build + portable package (runtime outputs, never committed)
python src/build_dashboard.py --export-package
# unit and runtime contract tests
python -m unittest discover -s tests -v
# JavaScript core + Stage 0 DOM-harness tests (Node)
node --test tests/dashboard_core.test.js tests/dashboard_ui.test.js
```

See [GUIDE.md](GUIDE.md) for the runtime root resolution and exact commands.
