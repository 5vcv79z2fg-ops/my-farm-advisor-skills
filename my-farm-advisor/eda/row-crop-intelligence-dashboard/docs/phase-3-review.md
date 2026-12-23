# Phase 3 review — Row Crop Intelligence Dashboard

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
> pasture analysis and terrain records remain in the embedded payload/core and
> are not additional rendered panels. No commit, push, merge or PR has been
> made; changes await approval.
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

**Review date:** 2026-12-23  
**Branch:** `assignment-4`  
**Status:** Phase 3 offline dashboard implementation, Stage 0 behavioural tests,
Stage 1 functional repairs, the Stage 2 Octopusbot-inspired visual redesign,
the **Stage 3D approved UX redesign / Stage 3E submission readiness**, and the
**Stage 4A presentation repairs / Stage 4B field-season intelligence** are
complete in the working tree; no commit, push, merge or PR has been made. This
review records implementation history across stages; earlier Stage 2/3D/3E/4A
interface descriptions (six metric cards, rendered transition/association/
pasture/terrain/query panels and disclosures) are historical records superseded
by the 22 Dec 2026 farmer-facing rescue (four Overview KPIs; only the five
sections and their controls rendered; retained analytical outputs stay in the
payload/core). The approved **Stage 3B.2
additive-only SILO climate refresh** has been applied and affected climate
outputs, dashboards, reports and review samples regenerated (shared history
preserved through 2026-11-30; new dates 2026-12-01–2026-12-20 appended;
historical revisions quarantined, not applied; new-date source-code flags
disclosed). **Stage 3C.2 controlled monthly climate analytical extension is
implemented** (360 farm-month rows + companion manifest) and embedded in the
Stage 3D monthly climate visuals from validated payload metadata. The
**approved final palette, five unnumbered farmer-facing sections/intros,
full-width maps, crop-history composition/rotation timeline, default-populated
paddock NDVI exploration, four-panel field-season hero, monthly climate
charts, selectable Category B soil depth profiles and deterministic
nine-template Farm Insights cards** are implemented per
[phase-3-design.md](phase-3-design.md). Stage 3E automated verification,
screenshots, rebuilt package and documentation are prepared; the Stage 3C.2
analytical baseline snapshot and Stage 3B browser result hash are preserved.
The manual rendered visual review of the Stage 4A/4B dashboard was accepted
on 22 Dec 2026 and automated Stage 3D/3E and Stage 4A/4B real-browser
regression is complete, subject to final verification. A comprehensive human
accessibility assessment has
**not been performed** and formal WCAG certification is **not claimed**, so the
combined visual/accessibility gate is **not fully passed**; automated browser
regression, screenshots and DOM-harness tests do not replace a comprehensive
human accessibility assessment.

This document records the implemented Phase 3 dashboard, Stage 0/Stage 1
repair evidence, Stage 2 design/palette implementation, Stage 3B.2 additive
climate refresh and regenerated outputs, files, build/asset versions, runtime
outputs, test and validation results, limitations and assurance status. The concise
method is in [phase-3-methodology.md](phase-3-methodology.md), the design
contract and HEX palette are in [phase-3-design.md](phase-3-design.md), the
framework choice is in [framework-decision.md](framework-decision.md), and AI
assistance/verification is recorded in [AI_USAGE.md](../AI_USAGE.md) (also
copied into the portable submission package).

## 1. Implemented dashboard

| Item | Result |
|---|---|
| Output form | Self-contained offline Plotly.js static HTML; opens from `file://` with no server, CDN, external fonts, map tiles or runtime network calls |
| Views | `all` plus six individual farms: `brentwood`, `caroleese`, `kanoona`, `rio`, `tullokan`, `woodlands` (7 self-contained HTML files) |
| Sections | Five unnumbered farmer-facing sections with approved intros: **Your farm at a glance**; **Crop history**; **Crop development**; **Climate & landscape**; **Farm insights** (legacy/protected DOM IDs retained; never `AI Farm Intelligence`) |
| Data inputs | 25 validated Phase 2 CSVs verified by SHA-256/row count against `reports/table_manifest.json`; validated Stage 3C.2 `derived/tables/monthly_climate_farm_context.csv` + `reports/monthly_climate_manifest.json`; existing audited soil property-depth statistics (33 current fields, 1,155 property-depth rows); read-only daily SILO weather base + approved additive overlay (`20261221`, 2026-12-01–2026-12-20) imported from `build_environment._load_weather_context` (no edit to `build_environment.py`); read-only `data-pipeline`/`au-paddocks`; no metric recalculation, no new data acquisition. Climate table refreshed only by approved additive overlay (history preserved through 2026-11-30; 2026 calendar-year partial 354/365 days through common cutoff 2026-12-20; overlay metadata/disclosures included) |
| Cohort reconciliation | 117 cohorts = 39 farm-year-crop combinations × 3 DAS bands; 149 sown-crop field-years → 447 band rows; N includes computed/insufficient/no-observation rows; pasture excluded from crop denominators |
| Cohort classification | 4 Eligible, 0 Qualified, 113 descriptive-only, 0 pairwise-comparison-eligible; four Eligible cohorts have no eligible peer |
| Governance safeguards | Minimum 10 computed records; ≥80% Eligible; 70–<80% Qualified; sparse-crop suppression (<10 crop field-years: Barley 7, Faba Bean 3, Narrow Leaf Lupin 7); disclosed as governance safeguards, not validated confidence/power thresholds |
| Status separation | Cohort status, comparison status and paddock-exploration status shown separately; exploration never upgrades a descriptive-only cohort or creates a cohort-level peer group |
| Paddock exploration | Within same farm/year/crop/DAS band/sown-crop domain with ≥2 computed paddocks; neutral alphabetical order, never HVVI sorting; cohort change invalidates/clears selections; cross-cohort selection blocked |
| Missingness | Every managed paddock retained with status; missing/insufficient records stay visible in coverage denominators, never zero-filled; selections with missing records block numeric side-by-side/difference display with explicit copy (`insufficient observations (2 of 3 required)` etc.) |
| Difference label | `Descriptive difference — not statistically tested`; no ranking, significance, causal or agronomic claims |
| HVVI wording | Within-paddock spatial variability / spatial CV, never crop performance, soil health or a quality score |
| Pasture separation | Established pasture: separate Apr 1–Nov 30 calendar-window spatial HVVI (10 field-years, 152 observations, 5 unit keys), `comparable_to_crop_das_hvvi=false`, `ranked_with_crop_das_hvvi=false`; sown pasture (5 field-years) calendar NDVI only; no monthly pasture HVVI |
| Geometry | Display-only local-metre offsets from farm bbox centre, EPSG:3577 source, 164 field-year features (89 at Kanoona), holes preserved, areas from Phase 2 `area_ha` only |
| Farm scoping | Individual farm views restrict profiles/history/cohorts/pasture/environment/soil/climate/geometry to that farm (single-farm monthly climate 60 rows, soil profiles/summary for that farm only, `insights_by_scope`/`narratives_by_scope` empty; `insights` is the scoped object); the header farm selector centralises scope propagation across Overview, Crop History, Crop Development, Climate & Landscape and Farm Insights (scope pill, KPIs, maps/charts, tables, NDVI selector, query controls and active-farm narratives); all-farm payload embeds `narratives_by_scope` and `insights_by_scope` from per-farm payloads; farm crop-year area aggregates from scoped validated rows; unattributed global-reference tables are explicitly labelled all-farm context |
| Functional state (Stage 1) | Persistent History/Vegetation/query state preserves valid selections and cascade-resets invalid dependent options; farm changes route through one scope handler; query controls expose intent-specific visibility/disabled state, accept only intent-relevant parameters, clear stale results on dependent changes, block incomplete `compare_paddocks` query-intent calculations and label descriptive differences; cohort changes invalidate paddock selections and notify; empty charts are explicitly emptied without stale traces |
| Stage 2 visual redesign (historical) | Octopusbot-inspired navy/mint design system documented with HEX tokens before application in [phase-3-design.md](phase-3-design.md); navy header, sticky pill navigation, generous spacing, clean white cards, system-first sans; progressive-disclosure overview landing with scope callout, four metric cards and latest-season paddock map (single farm or six-farm grid); detailed tables/provenance moved into accessible `<details>` disclosures while all analytical outputs remain in the DOM; all cross-hatching, hatch fills, stippling and patterned chart encodings removed and replaced with solid fills, simple lines, direct labels, legends and status glyphs (historical template layout later superseded by Stage 3D and 22 Dec 2026 rescue) |
| Climate refresh (Stage 3B.2) | Controlled additive-only SILO refresh (`src/silo_refresh.py`): full-history staged validation, shared history preserved through 2026-11-30, only approved new dates 2026-12-01–2026-12-20 (product `RXNJE`, same six locations/variables/units/grid, no estimation/interpolation) appended by dashboard overlay (120 rows, refresh_id `20261221`), common reporting cutoff 2026-12-20, coverage equal across farms; 718 historical value changes (2025-12-20–2026-11-29; 0 source-code changes) quarantined and not applied; 2026-12-20 source-code flags (`tmax=75`, `evap_pan=75`, `radiation=25`) disclosed; payload/narratives/queries/HTML derive metadata |
| Stage 3C.2 monthly climate | Controlled additive monthly climate table (`derived/tables/monthly_climate_farm_context.csv`, 360 rows × 125 columns; 354 complete calendar months + 6 partial December 2026 rows complete to cutoff) and companion `reports/monthly_climate_manifest.json`; farm × month rainfall/temperature/GDD with explicit completeness/partial/missing semantics, per-variable source-quality provenance, official SILO code definitions and monthly↔daily/seasonal reconciliation; Stage 3C.2 itself made no dashboard HTML/UX change, and Stage 3D/3E now embeds the validated monthly values/provenance metadata in the monthly visuals and labels; full evidence in runtime `stage3c2/STAGE3C2_REPORT.md` |
| Stage 3D UX redesign (historical contract superseded by 22 Dec 2026 rescue where noted) | **Implemented; uncommitted at that stage. Historical details:** approved final palette and five unnumbered sections/intros; Overview full-width map prominence (desktop ~2–3 cards, mobile single-map selector; historical six metric cards superseded by four final KPIs with whole-hectare headline areas + exact detail), all-farm latest season five farms + Rio absence note; Crop History annual crop-composition chart + colour-coded rotation timeline, sowing/variety below, historical transition-stats disclosure superseded by retained payload/core summaries with kanoona `:historical:` split-child safeguards/no double counting and no standalone transition table; Crop Development default-populated paddock NDVI chart, compatible focused paddock or first suitable alphabetical paddock, up to 3 paddocks, identity-named traces, actual acquisition dates/quality flags, 30-day line breaks only; historical separate restricted descriptive HVVI comparison superseded by side-by-side final map/dot-plot/table values (core comparison rules retained, not a rendered comparison panel); pasture separate; Climate & Landscape vertical linked two-panel chart (`chart-climate-ndvi-rain`; superseded by the Stage 4B four-panel field-season hero below), monthly rainfall/GDD charts with manifest-derived partial labels/completeness, cross-farm rainfall never summed/averaged, complete season default, selectable discrete soil depth profiles with unweighted-mean farm summary + paddock resolution/support/`decision_grade=false`; Farm Insights nine-template library/cards, up to 5 primary insights (feature + supporting cards + progressive disclosure), explicit suppression/empty state, non-prescriptive considerations, `Explore your data` collapsed; no satellite/terrain raster visuals or prohibited soil attribution/recommendations |
| Stage 3D/3E tests and submission readiness | `tests/dashboard_ui.test.js` expanded (`11`); `tests/test_phase3_dashboard.py` expanded (`15` total Python discovery `66`); real-browser suite `tests/browser/stage3b_regression.js` with default runtime output `stage3d/` (4,483/4,483 assertions passed, 0 failed across 22 runs; 305 screenshots), screenshots/CVD/empty-insight captures, rebuilt 7-view package and updated docs/provenance; Stage 3C.2 baseline snapshot and Stage 3B result hash preserved |
| Stage 4A presentation repairs | Shared Plotly lifecycle/deferral/resize handling; static hover contract (structured `customdata` + static `hovertemplate` ending `<extra></extra>` + descriptive `name`; no `text`/`hoverinfo:"text"`/`.bartext`); per-farm HVVI/soil map panels on shared quantitative scales; soil map uses only exact current_geometry_key runtime boundaries; approved HVVI ramp `#DCEAF5`→`#02163B`, soil ramp `#EEE0CB`→`#DCC3A5`→`#C4A17D`→`#A6805F`→`#8D6346`; farm identity colours Brentwood `#315A96`, Caroleese `#168A83`, Kanoona `#D47732`, Rio `#8664A8`, Tullokan/Dalkeith `#B74F75`, Woodlands `#657F39`; single-farm rainfall `#5794D0`, temperature `#EF8275`, vegetation `#167C80`, accumulated heat `#8A8AC4`; Crop History `history-area-mode` relocated into “Crop area by season” card; Overview year-bar click syncs global season only when history range synced and preserves explicit choices |
| Stage 4B field-season intelligence | Four-panel hero `chart-climate-ndvi-rain` on one shared calendar date axis: (1) paddock NDVI (base-valid, optional p10–p90 band, explicit breaks for >30-day gaps AND excluded observations, no bridging); (2) daily rainfall bars + cumulative rainfall on `y5` overlaying `y2`; (3) temperature range/mean + 30 °C/0 °C reference-line shapes (no text annotations); (4) cumulative GDD base 0 from recorded sowing + days-after-sowing context (never rendered as `DAS`); up to six event annotations (six families: `ndvi_rise`, `ndvi_fall`, `low_rain`, `heavy_rain`, `heat`, `frost`; thresholds rainfall ≥15 mm, ≥14 consecutive days <1 mm, tmax ≥30 °C, tmin ≤0 °C, NDVI rise ≥+0.10, fall ≤−0.15; one per family by severity), `name="event:<kind>"`, `meta.event_kind`, `layout.meta.field_season` summaries; no stage inference, Zadoks model, stage ribbon or causal claim; dynamic note reports partial daily-weather cutoff and days-after-sowing end context; Rio 2026 empty state; payload `environment.daily_weather` (`phase3-dashboard-daily-weather-v1`, shared dates + per-farm `rain_mm`/`tmax_c`/`tmin_c`/`tavg_c`/`gdd_base_0`), `thresholds.field_season_events`, relative-path-only provenance, historical-revision counts (718 detected, 0 applied), source-code flags; build reports/provenance/manifest include `payload_size_bytes` (all 8,092,965; Brentwood 718,397) and `daily_weather_payload_size_bytes` (all 292,631; Brentwood 72,234) |
| Stage 4B tests and evidence | Python `test_phase3_dashboard.py` 16 tests OK (covers Stage 4B daily-weather payload/thresholds/coverage/provenance/relative-paths/build sizes); Node core 7/7; Node UI 8/8 (four-panel hero, breaks, events/meta, notes, empty state, no `DAS`/Zadoks/ribbon); `./scripts/validate.sh` PASS 44/0/0; real-browser `tests/browser/rescue_smoke.js` `PASS 58 browser regression checks across 7 views`, 40 screenshots under runtime `stage3d/stage4b_browser_20261222/`; accepted Stage 4A checkpoint at runtime `stage3d/stage4a_checkpoint_20261222/` |
| Narratives | Deterministic, evidence-linked build-time narratives citing Phase 2 tables/rows; prohibited-claim scanner rejects ranking/significance/causal/recommendation/performance claims outside approved disclaimers |
| Structured queries | Only `cohort_status`, `paddock_records`, `compare_paddocks`, `climate_context`, `pasture_scope`, `thresholds_policy`, `missingness`; unsupported/free-form intents return unavailable and state no live AI service is called |
| AI policy | No live LLM, API, network AI service or additional AI infrastructure at build time or runtime |
| Non-colour encodings | Status glyphs, text labels, direct data labels/units, outlines, legends, insight/status badges and tables; no pattern/hatch encoding; approved final Stage 3D palette and system-first sans-serif |

## 2. Files created / modified

### Created under `my-farm-advisor/eda/row-crop-intelligence-dashboard/`

Source modules:

- `src/dashboard_data.py` — validated payload (schema
  `phase3-dashboard-payload-v2`, `meta.stage="4B"`), final palette tokens,
  cohort governance, peer matching, missingness, farm scoping, pasture
  separation, Stage 3C.2 monthly climate payload, soil depth profile/summary
  presentation data, per-scope insights, Stage 4B read-only additive daily
  weather (`environment.daily_weather`, schema
  `phase3-dashboard-daily-weather-v1`) and `thresholds.field_season_events`;
  relative-path-only provenance; retains climate overlay/cutoff metadata.
- `src/dashboard_geometry.py` — display-only local-metre geometry extraction.
- `src/dashboard_narratives.py` — deterministic narratives and nine-template
  Farm Insights library (up to five primary insights, claim safeguards,
  suppression reasons, non-prescriptive considerations), prohibited-claim
  scanner, query catalog.
- `src/dashboard_html.py` — safe inline payload/script rendering and
  payload-derived disclosures.
- `src/build_dashboard.py` — CLI build (`--farm`, `--build-all-views`,
  `--export-package`), Plotly pinning/verification, build reports/provenance
  (including `payload_size_bytes`/`daily_weather_payload_size_bytes`),
  all-farm `insights_by_scope`, portable package export and package README
  generation.
- `src/silo_refresh.py` — controlled additive-only SILO refresh, staged
  validation, historical-revision quarantine, common-cutoff overlay promotion
  and evidence/report output; caller `SILO_EMAIL` stays in memory only.

Offline assets:

- `src/dashboard_assets/template.html` — five-section skeleton with
  farmer-facing headings/intros, full-width map section/mobile selector,
  `Field-season conditions` heading, `Field-season weather and vegetation`
  card, `#climate-field-season-note` and hero container, monthly climate/soil
  depth/insights containers, protected IDs and `<details>` progressive
  disclosure.
- `src/dashboard_assets/dashboard.css` — approved palette, responsive/mobile
  rules, focus/touch target sizing, insight/status styles, print rules,
  desktop/mobile hero container heights; no pattern/hatch fills.
- `src/dashboard_assets/dashboard_core.js` — climate query answer derives
  partial-period cutoff and refresh/quarantine disclosure from payload rows.
- `src/dashboard_assets/dashboard_app.js` — renderers/interactions: shared
  Plotly lifecycle/deferral/resize and static hover contracts, map
  cards/mobile selector, per-farm HVVI/soil map panels, crop-composition/
  rotation timeline, paddock NDVI exploration/gap breaks, four-panel
  field-season hero (NDVI band/breaks, daily+cumulative rain, temperature
  reference-line shapes, GDD from recorded sowing), severity-selected event
  callouts (`name="event:<kind>"`, `meta.event_kind`, `layout.meta.field_season`),
  dynamic field-season note, monthly climate charts, discrete soil depth
  profiles, insights cards/library, wrapping/label fixes and payload-derived
  climate disclosures.
- `src/build_monthly_climate.py` — Stage 3C.2 additive monthly climate
  builder, provenance adjudication and reconciliation/validation.
- `docs/phase-3-design.md` — consolidated Stage 3C/3D design specification and
  implemented contract (approved final palette, approval record, section
  specifications, implementation/assurance status).
- `src/build_monthly_climate.py` — Stage 3C.2 additive monthly climate
  builder, provenance adjudication and reconciliation/validation (no HTML/UX
  change).
- `tests/test_monthly_climate.py` — Stage 3C.2 provenance/aggregation units
  and runtime schema, partial-month, code-75, reconciliation, determinism and
  existing-output-preservation tests.

Tests:

- `tests/test_phase3_dashboard.py` — `16` runtime Python tests
  covering climate refresh metadata/disclosure, payload-derived narrative/HTML
  completeness, Stage 3D palette/five sections/intros/insights library/
  suppression/soil-climate payload, Stage 4B daily-weather payload/thresholds/
  coverage/provenance/relative-paths/build-size metadata, matrix/browser-output
  contracts and preserved baselines.
- `tests/dashboard_core.test.js` — 7 Node `node:test` tests.
- `tests/dashboard_dom_harness.js` — dependency-free Node DOM/event harness
  that loads generated HTML via a `file://` path, executes the embedded
  core/app scripts, records Plotly calls/console/network attempts and drives
  real select/checkbox/button events.
- `tests/dashboard_ui.test.js` — `8` Node tests: all seven generated views boot
  offline/all five sections render, persistent filters, linked selections,
  Stage 4A shared behaviour/per-farm map panels/area-mode placement and Stage
  4B four-panel field-season hero/events/meta/notes/empty state/no `DAS`-stage-
  ribbon wording plus Farm Insights behaviours (harness-only; not browser
  acceptance).
- `tests/browser/rescue_smoke.js` — Stage 4A/4B real-browser Playwright/
  Chromium suite (default output runtime `stage3d/stage4b_browser_20261222/`,
  override `STAGE4_OUT_SUBDIR`; 58 checks across all seven views desktop/mobile;
  40 screenshots) covering lifecycle/deferral/resize, hover contracts,
  per-farm map panels/legends, soil compatibility, Overview year-bar, hero
  structures/annotations/meta/breaks/empty state/notes and banned wording.
- `tests/browser/stage3b_regression.js` — earlier Stage 3D/3E real-browser
  Playwright/Chromium suite retained for baseline checks (default output runtime
  `stage3d/`; CLI options `--runtime-root`, `--output`, `--scope`, `--viewport`;
  desktop/mobile, empty-insight fixture and CVD captures).

Documentation:

- `AI_USAGE.md`
- `docs/phase-3-design.md` — Stage 2 reference observations, design direction,
  approved HEX palette/status/chart tokens, typography/components and
  section-by-section progressive-disclosure design (written before palette
  application)
- `docs/phase-3-methodology.md`
- `docs/phase-3-review.md` (this file)

### Modified

- `src/build_environment.py` — validates/loads optional approved additive
  overlay, preserves base history through 2026-11-30, applies common reporting
  cutoff 2026-12-20, records overlay/quarantine/source-code-flag metadata in
  climate rows and `environment_build_report.json`.
- `src/silo_refresh.py` — new controlled additive-only SILO refresh module.
- `src/dashboard_data.py`, `src/dashboard_narratives.py`,
  `src/dashboard_html.py`, `src/build_dashboard.py`,
  `src/dashboard_assets/template.html`, `src/dashboard_assets/dashboard.css`,
  `src/dashboard_assets/dashboard_core.js`, `src/dashboard_assets/dashboard_app.js`
  — Stage 3D final palette/sections/visualisations/interactions/insights,
  monthly climate/soil payloads and payload-driven climate refresh/
  completeness/quarantine disclosure.
- `docs/phase-2-methodology.md`, `docs/phase-2-review.md` — refreshed climate
  methodology/results, overlay/quarantine/source-flag disclosures and updated
  status.
- `docs/phase-3-design.md`, `docs/phase-3-methodology.md`,
  `docs/phase-3-review.md`, `SUPPLEMENTARY_DASHBOARD_INFORMATION.md` —
  Stage 3D/3E implemented status, visualisations/interactions, monthly
  climate/soil/insights methodology, tests, package, assurance status and the
  standalone supplementary dashboard information document.
- `tests/test_common_and_rules.py` — common reporting-cutoff capping test.
- `tests/test_phase2_runtime_outputs.py` — refreshed 354-day climate contract,
  overlay/quarantine/source-flag assertions and environment report assertions.
- `tests/test_phase3_dashboard.py`, `tests/dashboard_core.test.js`,
  `tests/dashboard_ui.test.js`, `tests/browser/stage3b_regression.js` — Stage
  3D/3E assertions, refresh metadata/disclosure and baseline-preservation
  verification; Stage 3B result hash preserved.
- `docs/phase-2-samples/` — deterministically re-exported 23 CSVs + README
  (climate sample carries refreshed metadata/values).
- `SKILL.md` — Phase 3/Stage 3D/3E implemented status, final section names,
  approved palette/UX summary, assurance status, build/test/browser commands;
  version 0.3.0.
- `README.md` — purpose/audience, Stage 3D/3E status/deliverables, final
  palette/visualisation/interaction/interpretation rows, runtime layout
  (`derived/weather_refresh/`, `stage3b2/`, `stage3c2/`, `stage3d/`), browser
  suite command and assurance status/guardrails.
- `GUIDE.md` — runtime tree, build order (including `build_monthly_climate.py`
  and browser suite), module/output table, Stage 3D implemented section
  behaviour and tests/evidence.
- `AGENTS.md` — phase gate, runtime boundary, additive refresh/monthly climate
  rules, `SILO_EMAIL` memory-only rule, implemented Stage 3D palette/section/
  insights/soil/crop-development guardrails, browser output `stage3d/` and
  assurance status.
- `PROVENANCE.md` — approved overlay/base and Stage 3C.2 provenance, no-new-data
  Stage 3D/3E statement, committed/runtime artifact lists (including
  `stage3c2/`, `stage3d/`, preserved baselines) and status.
- `AI_USAGE.md` — Stage 3D/3E actual AI assistance, implemented vs not
  implemented boundaries, deterministic behaviour and independent verification
  steps/artifacts.
- `docs/framework-decision.md` — current five unnumbered section names and
  Stage 3D implemented status/constraints.
- `README.md`, `docs/phase-3-*.md`, package `README.md` — Stage 3D/3E purpose/
  audience, datasets, visualisations/interactions, HVVI calculation/
  interpretation, findings/limitations, practical investigation
  considerations, reproducibility/execution and source attribution.
- `my-farm-advisor/eda/INDEX.md` — pre-existing entry updates for Phase 3
  dashboard/review; untouched by this refresh.

Phase 2 base source and documentation hashes (including the approved additive
environment builder and refresh module) are pinned in
`tests/test_phase3_dashboard.py` and verified. Shared `data-pipeline/` and
`au-paddocks/` inputs are byte-identical to the baseline snapshot. Existing
Assignment 3 paths have no diff from `HEAD`.

## 3. Stage 0 behavioural tests and Stage 1 functional repairs

### Stage 0 defects reproduced

The Stage 0 tests execute the embedded scripts from each generated HTML file
through the dependency-free DOM/event harness and interact with real controls
(`change` on selects/checkboxes, `click` on buttons). They reproduced:

1. **History filter state:** selections were not persisted; dependent
   year/crop options could become stale or invalid; chart/table could fall back
   to unfiltered data; changing farm did not cascade-reset an invalid crop
   while preserving a valid year; single-farm HTML leaked all-farm History
   farm options.
2. **Vegetation cohort filters:** filter state was not persistent; cohort
   changes could leave old paddock selections active; all-farm default
   vegetation farm scope was not aligned; pasture crop labels appeared among
   crop DAS HVVI cohort options even though pasture is excluded from DAS
   HVVI cohorts; NDVI control selection was not farm-scoped.
3. **Farm scope propagation:** the header farm selector did not consistently
   propagate to scope labels, KPIs, History, Vegetation, NDVI, pasture,
   climate, soil/terrain tables, Farm Intelligence queries or active-farm
   narratives; unfiltered rows lacked explicit all-farm context labels.
4. **Farm Intelligence queries:** some query-control helper functions were
   missing/undefined; intent-specific control visibility/disabled state was not
   enforced; dependent options were not validated/preserved; stale query
   output was not cleared on dependent changes; queries sent parameters outside
   the selected intent; `compare_paddocks` could show a difference table or
   omit required badges/labels; missing/insufficient paddock selections lacked
   the explicit `Comparison unavailable` / `not zero-filled` explanation.
5. **Rendering consistency:** empty chart states could leave stale traces;
   cohort changes required explicit selection invalidation and notification.

### Stage 1 functional repairs

- `src/dashboard_assets/dashboard_app.js`: persistent `historyState`,
  `vegState` and `queryState`; validated/cascading dependent option rebuilds;
  centralised `applyFarmScope`; strict farm filtering for attributed rows with
  explicit all-farm context labels for unattributed reference tables; farm
  scoped NDVI/pasture/climate/soil/terrain/query rendering; active-farm
  `narratives_by_scope` selection; intent-specific query visibility and
  parameter filtering; stale result clearing; blocked missing-paddock
  comparison copy and guarded difference table; explicit empty-chart cleanup;
  selection invalidation through `core.setCohortScope` with notification.
- `src/dashboard_assets/dashboard.css`: functional `[hidden] { display: none
  !important; }` rule for the query-control visibility states. Existing visual
  styling, palette and non-colour encodings are otherwise unchanged.
- `src/build_dashboard.py`: all-farm payload embeds per-farm
  `narratives_by_scope` built from scoped payloads; narrative fields remain
  excluded from the payload fingerprint.
- No HVVI calculations, cohort eligibility, comparison restrictions,
  governance thresholds, Phase 1/2 sources or Phase 2 runtime tables were
  changed. No new dependencies were installed.

**Stage 2 visual redesign — implemented at that stage (historical; no commit
made):**

- `docs/phase-3-design.md` created first to document reference observations,
  design direction, approved HEX palette/status/chart tokens and
  section-by-section progressive-disclosure plan before applying the palette.
- `src/dashboard_data.py` palette payload replaced with the Stage 2 crop,
  HVVI/NDVI ramp, status and UI tokens.
- `src/dashboard_assets/dashboard.css` rewritten for the navy/mint system:
  navy header, sticky white pill navigation, cool light canvas, spacious white
  cards, pill controls, status badges, accessible disclosures, responsive
  breakpoints and print styling; old forest/warm/gold palette removed.
- `src/dashboard_assets/template.html` restructured for the five sections:
  overview landing host `#overview-content` added; detailed History records,
  Vegetation coverage/pasture tables, Climate tables and Farm Intelligence
  descriptive/association tables moved into accessible disclosures; all
  required section IDs, controls and analytical outputs retained.
- `src/dashboard_assets/dashboard_app.js`: `UI`/`CHART` tokens and
  `cropColour`/`chartFont` helpers added; `PATTERNS`, `SYMBOLS`,
  `CROP_PATTERNS` and all `pattern:` configs removed; overview rebuilt as a
  progressive-disclosure landing (scope callout, four metric cards, latest-
  season `renderOverviewMap`, filter/crop/vegetation context cards and
  disclosures for governance, profiles, area chart/tables, reconciliation/
  conflicts/duplicates and provenance); charts/maps converted to solid fills,
  new ramps and explicit amber incomplete/missing cues with direct labels;
  NDVI quality flags use fixed meaningful symbols; Stage 0/1 behaviour,
  filters, cascades, selection invalidation, missing-paddock blocking, query
  visibility and deterministic narratives/queries unchanged.
- No HVVI calculations, cohort eligibility, comparison restrictions,
  governance thresholds, Phase 1/2 sources or Phase 2 runtime tables were
  changed. No new dependencies were installed.

**Stage 2 design summary and section changes** (full token table in
[phase-3-design.md](phase-3-design.md)):

- Palette: navy `#02163B`/`#102A50`/`#142C54`/`#20346C`, mint
  `#1FC287`/`#3AD49C`, blue `#0348A9`/`#032767`, page `#F4F7FB`, surface
  `#FFFFFF`, muted surface `#EEF3F8`, line `#D9E2EC`, ink `#0B1B34`, secondary
  ink `#4A5B73`. Crops: Wheat `#D08C0A`, Canola `#B0448C`, Barley `#0E7490`,
  Narrow Leaf Lupin `#6D4BD1`, Faba Bean `#8A5A3B`, Pasture `#52708F`. Ramps:
  HVVI `#2473A8`→`#02163B`, NDVI `#8FB8F0`→`#0348A9`; grid `#E2E8F0`;
  incomplete/caution `#B45309`; missing fill `#E5EBF2`. Status pairs:
  Computed `#0B5E45`/`#E3F7EF`, Insufficient `#7A4A00`/`#FDF2DF`, No
  observations `#475569`/`#EEF2F7`, Partial `#032767`/`#E6EEFB`, Warning
  `#8A1C3A`/`#FCECEF`, Exploratory `#4B2D8F`/`#EFEAFA`.
- **Farm Overview:** scope/definition callout, four headline cards (managed
  field-years, farm-year-crop-band cohorts, data-eligible cohorts, missingness
  disclosure), latest-season paddock map (single farm or six-farm grid) and
  concise filter/crop/vegetation context cards. Governance safeguards, farm
  profiles, season-area chart and area tables, boundary reconciliation,
  crop conflicts, merged-child duplicate checks and provenance are in
  disclosures.
- **Crop History and Rotation:** persistent season/crop controls, concise
  summary, solid-colour area-by-season chart and neutral-order rotation matrix
  stay visible; detailed managed-record table is in a disclosure.
- **Vegetation and Crop Development:** metric-meaning callout, cohort controls,
  separate cohort/comparison/exploration status groups, solid-fill dot plot
  and paddock map, and paddock inspection stay visible; NDVI coverage table
  and established/sown pasture tables/chart are in disclosures with explicit
  non-comparability copy.
- **Climate and Landscape Intelligence:** farm/period controls, concise SILO
  summary, solid-colour rainfall and GDD charts with explicit incomplete
  labels/legend and limitation cards stay visible; climate, soil and terrain
  tables are in disclosures.
- **Farm Intelligence:** deterministic narrative cards and structured query
  panel stay visible; crop descriptive and exploratory association tables
  move into disclosures with all-farm/descriptive-only warnings.

**Stage 3D approved UX redesign and Stage 3E submission readiness —
implemented at that stage (historical; supersedes the Stage 2 palette/layout
descriptions above; sub-panels later superseded by the 22 Dec 2026 rescue as
noted):**

- **Global design:** final approved palette applied
  (`#02163B`/`#20346C`, `#1FC287`/`#3AD49C`, `#F4F7FB`/`#FFFFFF`,
  `#0B1B34`/`#4A5B73`, `#D9E2EC`, `#B9C7DA`, rainfall `#5794D0`, vegetation
  `#167C80`, temperature coral `#EF8275`, soil `#B08968`; crops Wheat `#20346C`,
  Canola `#1FC287`, Barley `#F5B700`, Narrow Leaf Lupin `#EF8275`, Faba Bean
  `#8A8AC4`, historical pasture `#B7C1CC` with dark text). Five unnumbered
  headings and exact approved intros: Overview, Crop History, Crop Development,
  Climate & Landscape, Farm Insights. No hatch/stipple/pattern encodings;
  colour is never the sole status cue.
- **Overview:** full-width map section; desktop shows ~2–3 adequately sized
  farm map cards, mobile uses a single-map selector. All-farm latest season
  (2026) shows the five farms with recorded data and explains Rio's absence
  while 2025 restores Rio/six maps. Six metric cards include managed and
  cropped areas rounded to whole hectares with exact-precision secondary
  detail. Historical pasture is understated secondary context.
- **Crop History:** annual crop-composition chart and colour-coded rotation
  timeline are primary; sowing patterns/variety exploration sit below;
  transition statistics are secondary and progressively disclosed. Rotation
  transitions require same farm, `unit_key`, consecutive year, matching
  runtime field ID, non-empty boundary sources, positive areas and same
  paddock name; Kanoona `:historical:` split-child keys are excluded; no
  unsupported transitions or double counting.
- **Crop Development:** chart populated on load with a compatible focused
  paddock else first suitable paddock alphabetically with base-valid NDVI in
  current scope; never silently broaden explicit farm/crop/season; up to three
  paddocks (`ndvi-compare-one`/`ndvi-compare-two` restricted to same
  farm/year/crop, distinct); traces identified by farm/crop/paddock/season;
  actual acquisition dates/quality flags; presentation-only 30-day line breaks
  with no interpolation/bridging of excluded/invalid gaps; separate numerical
  HVVI comparison only same farm/year/crop/DAS band/domain with sufficient
  observations and descriptive percentage-point differences; exact HVVI copy
  retained; pasture treatment unchanged/separate.
- **Climate & Landscape:** four-panel field-season hero
  (`chart-climate-ndvi-rain`) on one shared calendar date axis: paddock NDVI
  with p10–p90 band and explicit breaks for >30-day gaps and excluded
  observations; daily rainfall bars plus cumulative rainfall on a secondary
  right axis (`y5` overlaying `y2`); daily temperature range/mean with 30 °C
  and 0 °C reference-line shapes; cumulative heat (GDD base 0) from recorded
  sowing with days-after-sowing context; cross-farm selections never
  sum/average rainfall; monthly climate visuals
  (`chart-climate-monthly-rain`/`chart-climate-monthly-gdd`) and labels derive
  partial periods/completeness from validated monthly payload metadata
  (`December rainfall · 1–20 December`, `2026 year to date · 20 December
  2026`) and the dynamic note reports partial daily-weather cutoff; complete
  growing-season comparisons default and partial periods are never silently
  compared with complete periods; selectable soil depth profiles use only
  existing audited per-field property-depth statistics for 33 current fields,
  discrete source-depth bars/stepped profiles (no smooth fitted curve),
  explicit unweighted-mean farm summary with paddock count/range/median,
  paddock resolution/pixel support/coverage/limitations/`decision_grade=false`;
  no historical/split-child attribution and no
  fertiliser/drainage/erosion/hydrology/soil-constraint recommendations.
- **Stage 4A presentation repairs and Stage 4B field-season intelligence:**
  shared Plotly lifecycle/deferral/resize and static hover contracts; per-farm
  HVVI/soil map panels on shared scales; approved HVVI/soil ramps and farm
  identity colours; relocated Crop History area-mode control; up to six event
  callouts (NDVI rise/fall, low rain, heavy rain, heat, frost; approved
  thresholds; one per family by severity) with `name="event:<kind>"`,
  `meta.event_kind` and `layout.meta.field_season`; no stage inference, Zadoks
  model, stage ribbon or rendered `DAS` abbreviation; read-only additive
  daily-weather payload (`environment.daily_weather`,
  `phase3-dashboard-daily-weather-v1`) with relative-path-only provenance and
  historical-revision counts (718 detected, not applied).
- **Farm Insights:** nine-template deterministic library (not nine cards); up
  to five primary insights per scope (one `.insight-feature` plus supporting
  cards and closed `details.insights-secondary`), suppression reasons and
  library rows (`○ Supported`/`○ Suppressed`), non-prescriptive evidence-linked
  management considerations, `Explore your data` collapsed/secondary, empty
  callout with no `.insights-intro` and no filler.
- **Preservation/verification:** no metric recalculation or new external data;
  Stage 3C.2 baseline snapshot unchanged (only presentation files classified
  as changed); Stage 3B browser result hash
  `02d554768a871f32c5a07106f52cdf14a3ef5deb93489fdb6bfed9b122dc231e`
  preserved. Tests/browser/package details in sections 4–6.

An explicit `prohibited unsupported insight` guard and the approved display
copy keep HVVI described as within-paddock spatial variability/ spatial CV,
not crop performance, soil health or a quality score.

## 4. Build and pinned asset versions

| Item | Version / provenance |
|---|---|
| Python build runtime | Python 3.12 in existing data-pipeline virtualenv (pandas, numpy, geopandas, rasterio, shapely, pyproj, matplotlib; no Streamlit/Python Plotly dependency added) |
| JavaScript test runtime | Node.js v24.22.2 |
| Plotly.js | **v3.3.1**, official release `https://github.com/plotly/plotly.js/releases/tag/v3.3.1` |
| Plotly JS source | `https://cdn.plot.ly/plotly-3.3.1.min.js` |
| Plotly JS SHA-256 | `e2b0f77ee8156ff9d525852fe4acb7bfe7d85e8a2e1da0523f6d16209b848968` (4,838,938 bytes) |
| Plotly licence | MIT; `https://raw.githubusercontent.com/plotly/plotly.js/v3.3.1/LICENSE` |
| Plotly licence SHA-256 | `8c45d9eaf50c2f72dd9c7ab9ef440788ba58a3538484b5c51c1f17d5128752e7` |
| Delivery | Downloaded at build time into runtime cache `inputs/plotly/` only if missing, hash-verified, fully inlined into each HTML with licence comment; never committed |
| Payload schema | `phase3-dashboard-payload-v2` (`meta.stage="4B"`); daily weather `phase3-dashboard-daily-weather-v1` |
| Build report schema | `phase3-dashboard-build-report-v1` / package `phase3-dashboard-package-build-report-v1` |
| Provenance schema | `phase3-dashboard-provenance-v1` / package `phase3-dashboard-package-provenance-v1` |
| Build determinism | Deterministic; no wall-clock timestamp embedded in payload/HTML; payload fingerprint SHA-256 recorded |

## 5. Runtime outputs (outside Git)

Runtime root:
`${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/row-crop-intelligence-dashboard/`

### Offline HTML views (`dashboard/`)

| View | HTML file | Bytes | SHA-256 | Payload fingerprint SHA-256 |
|---|---|---:|---|---|
| All six farms | `row_crop_intelligence_dashboard_all.html` | 13,142,407 | `60c059cb3b568f397e9af3440e35ed5a5df5fc123cf6f19dccd020c06408409e` | `420a6010bcf399b3834d536d53d43b47a3ccee93260babbb4b9abdce70bbfdc7` |
| Brentwood | `row_crop_intelligence_dashboard_brentwood.html` | 5,767,629 | `c831364f0bc7df36f26036684473070412874aa29ec15596a2b0b22431c9cf83` | `8938076e325cd7ded883da960ad93d9ad2f74b8b516755180f1bbd7ccc9f2b88` |
| Caroleese | `row_crop_intelligence_dashboard_caroleese.html` | 6,442,479 | `8fc9da57deea317a9860fae557926e319eef389a93f1be1b3cb05707c855261e` | `06b26ee7d2f1c5a7baad44e4aa631a64bfd474eb985d5becd501046d4acb9bdf` |
| Kanoona | `row_crop_intelligence_dashboard_kanoona.html` | 8,793,766 | `14cca6a488ead2003939ae5370e00e4855d359d1ac77c03c1129c4a14506b75b` | `64af8b4eb296e67a6eaf5014f3df6a5759d2c7056f542f3be99dc1cccd688b50` |
| Rio | `row_crop_intelligence_dashboard_rio.html` | 5,965,025 | `49aa0e9464e04d6275ebe7454654f53adb40fd382d17f9e578a76b12b3cce3db` | `f9e3445c99d79d79821b1d75af5c69314583d089422672a5ddefa9671a96e9a1` |
| Tullokan / Dalkeith | `row_crop_intelligence_dashboard_tullokan.html` | 6,667,119 | `32b6763b6a99cb640116944d83d7afa682afa9a20ce6a85b32bfe024b207ca09` | `47f7bf43889adb2dc55ccd04bd24291085d00664d9999484e6b0c7af2aff76c4` |
| Woodlands | `row_crop_intelligence_dashboard_woodlands.html` | 5,560,500 | `632868288c01c3469824d0ab457532c5c9975ea51287a2b7532d676b90aa4f26` | `8c7ffde51f6dec4d0c4b7b66524748489ebb585e012bfac37a87963e03e3a4ee` |

The seven `submission_package/` HTML copies are byte-identical (same sizes and
SHA-256 values) to `dashboard/`, and each `reports/dashboard_build_report_*.json`,
`dashboard_provenance_*.json` and the combined
`dashboard_build_report_all_views.json` records the same sizes/hashes,
`payload_size_bytes` and `daily_weather_payload_size_bytes` (all-farms daily
weather 292,631 bytes of 8,092,965-byte payload; Brentwood 72,234 of 718,397),
`insight_count` (`library_size=9`, `primary=5`, `secondary=4` per scope),
`section_names` for the five unnumbered farmer-facing sections, the
package's `primary_entry_point` (`row_crop_intelligence_dashboard_all.html`) and
`package_contents` (including `SUPPLEMENTARY_DASHBOARD_INFORMATION.md`), and the
final `rendered_visual_accessibility_gate` metadata (`status:
"manual_visual_accepted_accessibility_not_assessed"`, manual rendered visual
review `accepted_2026-12-22`, automated browser regression
`completed_subject_to_final_verification`, comprehensive human accessibility
assessment `not_performed`, formal WCAG certification `not_claimed`,
`combined_visual_accessibility_gate_fully_passed=false`). A comprehensive human
accessibility assessment has not been performed and the combined gate is not
fully passed; automated regression and screenshots are recorded separately
under runtime `stage3d/`.

### Stage 4A/4B evidence (`stage3d/stage4a_checkpoint_20261222/`, `stage3d/stage4b_browser_20261222/`)

- `stage3d/stage4a_checkpoint_20261222/` — accepted Stage 4A checkpoint/evidence.
- `stage3d/stage4b_browser_20261222/browser_regression_results.json` —
  `PASS 58 browser regression checks across 7 views` (desktop 1440×1000,
  mobile 390×844; offline `file://`; 0 console/page errors or unexpected
  network requests) with 40 screenshots under
  `stage3d/stage4b_browser_20261222/screenshots/` (all seven views across
  sections; desktop/mobile).
- Daily-weather payload (`environment.daily_weather`,
  `phase3-dashboard-daily-weather-v1`): 1,815 shared dates (2022-01-01 →
  2026-12-20), 6 farms × 5 arrays (`rain_mm`, `tmax_c`, `tmin_c`, `tavg_c`,
  `gdd_base_0`), base rows through 2026-11-30, overlay 120 rows
  (`refresh_id=20261221`, `refresh_date=2026-12-21`, 20 rows/farm,
  2026-12-01 → 2026-12-20), historical revisions 718 value / 0 source-code
  changes on 151 dates (2025-12-20 → 2026-11-29; variables
  `evap_pan`/`rain`/`tmax`/`tmin`), quarantine relative path
  `stage3b2/refresh/20261221/quarantine/historical_revisions.csv`, new
  source-code flags on 2026-12-20 (`evap_pan` 75, `radiation` 25, `tmax` 75);
  no absolute paths embedded.

### Climate refresh evidence (`derived/weather_refresh/` and `stage3b2/`)

- `derived/weather_refresh/weather_daily_overlay.csv` — approved additive-only
  overlay, 120 rows (6 farms × 20 new dates 2026-12-01–2026-12-20), SHA-256
  `15d29ec40cbcad602b4b59c5954ca79ff66ac3bfd290add8bc3fe1846f963f59`;
  `manifest.json` SHA-256
  `2eccb884b4d3a0d3b9683420e809db2df3bcc249152be55bb9e0cc4c09b36dca`.
- `derived/tables/climate_farm_season_context.csv` — 60 rows, 39 columns,
  107,547 bytes, SHA-256
  `4d2b71897c42720c77874a589d02de2c9da4a1f96584e1e5b0e5cbabeacb8d70`
  (the only derived table changed from baseline).
- `stage3b2/baseline/` — recoverable 266-file baseline snapshot and manifest
  (manifest SHA-256
  `3341bef37fed2b51a88286b75f9259726fcaeb1aad4b94003951c0aa21129672`);
  all 14 shared `data-pipeline`/`au-paddocks` input entries remain
  byte-identical.
- `stage3b2/refresh/20261221/validation_report.json` —
  `validation_passed=true`, `errors=[]`, `coverage_equal_across_farms=true`,
  `history_preserved_through=2026-11-30`, product `RXNJE`, refresh_id
  `20261221`.
- `stage3b2/refresh/20261221/quarantine/historical_revisions.csv` (718 value
  changes across 6 farms on 151 dates 2025-12-20–2026-11-29; variables
  `evap_pan`, `rain`, `tmax`, `tmin`; 0 source-code changes) and
  `historical_revised_rows.csv` (566 rows), SHA-256
  `06c1d2470508a0f62eb055860b226e8485b10706a0709276091e84a6bee09ba5` and
  `bbfab4b368cfd66d3c6f8a10fe79c565d433008d97fe30fdc3d58c22cb7663f0`;
  `applied=false`.
- `stage3b2/refresh/20261221/quarantine_summary.json` and
  `stage3b2/results/` — test logs, browser regression results copy, final
  results JSON and `STAGE3B2_REPORT.md`.
- Refreshed 2026 calendar-year metrics: rainfall 485.3–580.4 mm and GDD base 0
  5,633.45–6,356.55 °C-days (354/365 days observed, `period_complete=false`);
  all 30 growing-season rows complete (244/244) and unchanged from baseline.
  New-date source-code flags on 2026-12-20 only: `tmax=75`, `evap_pan=75`,
  `radiation=25`, preserved as delivered and disclosed.

### Preserved baselines and Stage 3C.2 snapshot verification

- The Stage 3C.2 93-file analytical baseline snapshot at runtime
  `stage3c2/baseline/` remains untouched by Stage 3D/3E. Direct SHA-256
  comparison confirms **zero analytical/baseline input changes** (all 25
  Phase 2 derived tables including the monthly climate table, canonical daily
  weather and approved overlay, raw caches, shared `data-pipeline`/`au-paddocks`
  inputs and quarantine evidence are byte-identical); 33 presentation/report/
  package files are classified separately as intentional Stage 3D/3E updates.
- The Stage 3B browser result at runtime
  `stage3b/results/stage3b_browser_results.json` remains byte-identical
  (SHA-256
  `02d554768a871f32c5a07106f52cdf14a3ef5deb93489fdb6bfed9b122dc231e`);
  Stage 3D/3E writes only under runtime `stage3d/`.

### Build reports and provenance (`reports/`)

- `dashboard_build_report_<scope>.json` and
  `dashboard_provenance_<scope>.json` for `all` and each farm slug.
- `dashboard_build_report_all_views.json` — combined seven-view manifest.
- Each report/provenance records build status, SHA-256, payload fingerprint,
  section names, cohort summary, Plotly version/hashes/licence, Phase 2
  manifest/tables verification, runtime boundary, limitations and the final
  `rendered_visual_accessibility_gate` metadata (manual rendered visual review
  `accepted_2026-12-22`; automated browser regression
  `completed_subject_to_final_verification`; comprehensive human accessibility
  assessment `not_performed`; formal WCAG certification `not_claimed`;
  `combined_visual_accessibility_gate_fully_passed=false`).

### Portable submission package (`submission_package/`)

Contains 7 self-contained HTML files (primary all-farms entry point
`row_crop_intelligence_dashboard_all.html`), `README.md`,
`SUPPLEMENTARY_DASHBOARD_INFORMATION.md`, `AI_USAGE.md`, `build_report.json`,
`provenance.json`, `plotly-3.3.1.LICENSE.txt` and
`plotly-3.3.1.SHA256SUMS.txt`. No raw CSV/GeoJSON/Shapefile/raster datasets or
historical boundaries are copied into the package. Existing data-pipeline and
Phase 2 runtime outputs were not overwritten.

## 6. Test and validation results

Run from repository root with the runtime Python and Node:

- Python discovery (`test_common_and_rules.py` 14 tests,
  `test_phase2_runtime_outputs.py` 18 tests, `test_phase3_dashboard.py`
  `16` tests, `test_monthly_climate.py` `19` tests):
  **`67` tests run, OK** (dashboard suite alone re-run 16/16 OK after Stage 4B
  finalisation).
- Node core tests (`node --test tests/dashboard_core.test.js`): **7 pass, 0
  fail**.
- Node UI tests (`node --test tests/dashboard_ui.test.js`): **`8` pass, 0
  fail** — all seven generated views boot offline with no console errors/network
  calls and render all five sections; persistent History/Vegetation/query state,
  farm scope propagation, linked selections, Stage 4A shared behaviour/per-farm
  map panels/area-mode placement and Stage 4B four-panel field-season hero/
  event callouts/meta/notes/empty state/no `DAS`-stage-ribbon wording, missing/
  insufficient paddock blocking, and Farm Insights behaviours drive real
  controls through `tests/dashboard_dom_harness.js` (harness-only; not browser
  acceptance).
- Repository validation (`./scripts/validate.sh`): **44 pass, 0 warn, 0 fail — PASS**.
- `build_dashboard.py --export-package` built all 7 views deterministically and
  wrote reports/provenance/package under the runtime namespace; rebuilt package
  contents include updated `README.md`, `AI_USAGE.md`, size metadata
  (`payload_size_bytes`, `daily_weather_payload_size_bytes`) and exactly match
  the 7 dashboard HTML hashes above.
- Stage 4A/4B real-browser regression (`tests/browser/rescue_smoke.js`,
  Playwright/Chromium installed outside the repository, offline `file://`
  contexts) passed **`PASS 58 browser regression checks across 7 views`** with
  **40 screenshots** under runtime `stage3d/stage4b_browser_20261222/`
  (desktop 1440×1000 and mobile 390×844; all seven scopes across five
  sections; 0 console/page errors or failed/unexpected network requests).
  Clean desktop/mobile hero and empty-state screenshots were inspected, plus
  contact sheets/spot checks for non-climate views; no blank panel, clipping or
  overlap defect was observed. Automated browser regression, screenshots and
  contact-sheet inspection support the manual rendered visual review accepted
  on 22 Dec 2026 but do not replace a comprehensive human accessibility
  assessment.
- Stage 3D/3E real-browser regression
  (`tests/browser/stage3b_regression.js`) historical results remain recorded
  at **4,483 assertions, 0 failed across 22 runs**, 305 screenshots under
  runtime `stage3d/`; the preserved Stage 3B baseline result hash
  `02d554768a871f32c5a07106f52cdf14a3ef5deb93489fdb6bfed9b122dc231e` is
  unchanged. The accepted Stage 4A checkpoint sits at
  `stage3d/stage4a_checkpoint_20261222/`.
- Stage 3C.2 baseline snapshot at runtime `stage3c2/baseline/` remains untouched
  (all analytical tables, canonical daily weather inputs, refresh overlay,
  quarantine and monthly outputs verified; presentation-only files classified
  separately).
- Stage 3B.2 refresh/quarantine evidence remains under runtime `stage3b2/`.

Key test coverage:

- Input integrity and manifest hashes/row counts; payload fidelity to Phase 2
  CSV values and Stage 3C.2 monthly table/manifest; exact cohort/N/n/coverage/
  missingness counts; worked Kanoona 2023 Canola 0–59 case (N=10, n=9, 90.0%,
  Far Manning insufficient 2 of 3).
- Cohort eligibility thresholds, sparse-crop suppression, peer scope matching
  and no synthetic peers; four Eligible cohorts with zero peers; selection
  scope/invalidation, neutral ordering, missing/insufficient selection blocking
  numeric comparison, cross-scope/fewer-than-two blocks, two-computed
  descriptive difference.
- Farm-specific generation for all six farms and `all`; determinism; package
  contents/no raw datasets; local-metre display geometry and area
  reconciliation to Phase 2 `area_ha`; all-farm `narratives_by_scope` and
  `insights_by_scope` consistency; missingness retention/null metrics, not
  zero-filled; pasture separation and calendar-window constraints.
- Climate additive-refresh contract and Stage 3C.2 monthly extension:
  preserved base history through 2026-11-30, additive dates 2026-12-01–
  2026-12-20, 2026 calendar year 354/365 partial flag, common cutoff
  2026-12-20, monthly 360 rows/125 columns, partial labels derived from
  manifest/payload metadata (no stale hardcoded dates), code-75 propagation,
  deterministic equality, monthly↔daily/seasonal reconciliation, only monthly
  table changed from Stage 3B.2 base baseline, quarantine not applied.
- Stage 4A palette/ramp/identity tokens (HVVI `#DCEAF5`→`#02163B`, soil
  `#EEE0CB`→`#8D6346`, farm identity colours, single-farm climate colours), no
  CSS pattern/hatch/stipple/Plotly marker patterns/SVG pattern elements, five
  unnumbered headings/intros, map year/mobile selector, per-farm HVVI/soil map
  panels/shared scales/soil runtime boundary, relocated Crop History area-mode
  control, Overview year-bar synchronisation preserving explicit choices, six
  metric cards with whole-ha + exact precision (historical; final interface has
  four Overview KPIs), rotation timeline with kanoona safeguards, retained
  NDVI comparison logic without a rendered separate comparison panel, NDVI
  trace names/30-day gap breaks/no interpolation, four-panel field-season hero axes/bands/shapes/break rules
  (>30-day gap AND excluded observation)/hovertemplates/event selection
  names/meta/max six/no stage or ribbon/no causal claim/no rendered `DAS`/
  partial weather and days-after-sowing notes/Rio empty state, Stage 4B
  payload `environment.daily_weather` (`phase3-dashboard-daily-weather-v1`)
  shared dates/arrays/finite values/relative-path-only provenance/overlay
  refresh/source flags/historical-revision counts/thresholds/build size
  metadata and farm-scoped payload; monthly partial labels, soil depth
  discrete profiles/farm unweighted summary/paddock `decision_grade=false`/no
  historical-split-child attribution, nine-template insights library/up to
  five primary/suppression/empty callout/non-prescriptive considerations,
  responsive overflow, keyboard/focus skip link, accessible names, touch
  targets, offline self-contained source, no unexpected network/console errors.
- Narratives deterministic/evidence-linked; prohibited-claim scanner; query
  intent allowlist and unsupported-intent refusal; pinned Plotly hashes/licence;
  Phase 2 source/doc hashes and Assignment 3 preservation.
## 7. Phase 2 preservation confirmation

- All pinned Phase 2 source and documentation files match the current approved
  baseline SHA-256 in `tests/test_phase3_dashboard.py` (hashes updated for the
  approved additive refresh in `src/build_environment.py`,
  `src/silo_refresh.py`, `docs/phase-2-methodology.md` and
  `docs/phase-2-review.md`).
- All 25 runtime Phase 2 tables match the refreshed
  `reports/table_manifest.json` hashes. Relative to the Stage 3B.2 baseline
  snapshot, only `derived/tables/climate_farm_season_context.csv` changed
  (approved additive overlay); the other 24 derived tables are byte-identical
  to baseline. All 14 shared `data-pipeline/` and `au-paddocks/` input entries
  remain byte-identical to the baseline snapshot, and no dashboard write target
  is inside shared `data-pipeline/`.
- Historical SILO revisions (718 value changes) are quarantined under runtime
  `stage3b2/refresh/20261221/quarantine/` and were not applied.
- Assignment 3 committed EDA paths have no working-tree diff; the pre-existing
  dirty `my-farm-advisor/eda/INDEX.md` was not modified by the refresh.

## 8. Limitations and assurance status

- **Manual rendered visual review and accessibility assurance.** The user's
  manual rendered visual review of the Stage 4A/4B dashboard across all five
  sections and seven views (desktop/mobile) was accepted on 22 Dec 2026.
  Automated Stage 3D/3E and Stage 4A/4B real-browser regression and screenshots
  (Playwright/Chromium installed outside the repository; results under runtime
  `stage3d/`) were completed separately, subject to final verification, and
  support, but do not replace, that review.
- **Comprehensive human accessibility assessment: not performed.** A
  comprehensive human accessibility assessment covering normal vision,
  protanopia, deuteranopia, tritanopia and greyscale across all five sections
  and seven views (desktop/mobile) has not been performed; formal WCAG
  certification is **not claimed**, and the combined visual/accessibility gate
  is therefore **not fully passed**. Final reports/provenance and the generated
  package README record this same final assurance wording (manual visual
  acceptance 22 Dec 2026; automated regression complete subject to final
  verification; accessibility assessment not performed; WCAG certification not
  claimed; combined gate not fully passed). Do not claim formal WCAG conformance
  or a fully passed combined visual/accessibility gate.
- **UI tests are harness-only.** `tests/dashboard_ui.test.js` executes the
  generated HTML's embedded scripts against a dependency-free Node DOM/event
  harness (`tests/dashboard_dom_harness.js`) with real control events and a
  `file://`-style path loader. Passing these tests is not browser acceptance and
  does not substitute for a comprehensive human accessibility assessment.
- Five-point vision review of rendered figures remains part of the accessibility
  assurance process; targeted rendered diagnostics on the worst-case dot/pasture
  chart cohorts cleared clipping/overlap defects, but a comprehensive human
  accessibility assessment is still outstanding.
- **Stage 3D approved UX redesign, Stage 3E submission readiness, and Stage
  4A presentation repairs / Stage 4B field-season intelligence are implemented
  in the working tree** with rebuilt views/package, tests, screenshots and
  updated docs; no commit, push, merge or PR has been made pending user
  approval. The manual rendered visual review was accepted on 22 Dec 2026 and
  automated regression is complete, subject to final verification; a
  comprehensive human accessibility assessment and formal WCAG certification
  remain outstanding, so the combined visual/accessibility gate is not fully
  passed. The final rendered interface presents only the five farmer-facing
  sections; retained query, association, transition, pasture and terrain
  outputs stay in the payload/core.
- **Stage 4A/4B boundaries:** Stage 4A/4B did not acquire new data, process
  rasters, apply quarantined climate revisions, alter canonical climate
  sources or the monthly climate table, modify Assignment 3 or
  `eda-field-season-dashboard`, or edit `build_environment.py` (read-only
  import of `_load_weather_context` only). Stage 4B daily weather is farm-level
  SILO context, descriptive only; event callouts are not causal, there is no
  stage inference/Zadoks model/stage ribbon, and days after sowing uses
  recorded sowing dates only (never rendered as `DAS`).
- **Stage 3C.2 monthly climate extension is implemented** with its companion
  manifest and reconciliation/provenance evidence and is embedded in the Stage
  3D views from validated payload metadata. The Stage 3C.2 baseline snapshot
  remains untouched. **Stage 3D/3E adds no new external data or metric
  recalculation.**
- **Deferred/prohibited boundaries:** satellite pixel rasters and terrain
  hillshade visuals remain deferred/not authorised; historical/split-child soil
  attribution is prohibited; soil depth views cover only the 33 current mapped
  fields and are raster screening context (`decision_grade=false`), not ANSIS
  site profiles; no fertiliser, drainage, erosion, hydrology or soil-constraint
  recommendations are produced.
- Cohort thresholds are dashboard governance safeguards, not statistically
  validated confidence/power thresholds; systematic missingness and
  representativeness warnings apply even above 80% coverage.
- Climate is farm-level SILO grid context only with no historical anomaly or
  percentile baseline. Shared base history through 2026-11-30 is preserved;
  the approved additive overlay appends only 2026-12-01–2026-12-20 (common
  reporting cutoff 2026-12-20); 2026 calendar-year rows are partial at 354/365
  days; historical revisions are quarantined and not applied; new-date
  source-code flags (2026-12-20: `tmax=75`, `evap_pan=75`, `radiation=25`) are
  preserved as delivered and disclosed; no estimation/interpolation/future
  observations are used. Soil is raster screening context (not ANSIS profiles,
  `decision_grade=false`); terrain is Copernicus GLO-30 DSM fallback (30 m,
  `bare_earth_dtm=false`, `decision_grade=false`, conditioning skipped).
- Relationships are descriptive/exploratory with no inference, causal or
  agronomic claims.
- No commit, push, merge or PR has been made; all work remains on `assignment-4`
  for final verification and user approval.

## 9. How to open and review

No server is required. Open a runtime HTML file in a modern browser directly:

```text
${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/row-crop-intelligence-dashboard/dashboard/row_crop_intelligence_dashboard_all.html
```

or a farm-specific file such as
`row_crop_intelligence_dashboard_kanoona.html`, or the copies under
`submission_package/`.

Review steps and visual/accessibility assurance checklist:

1. Confirm offline loading (disconnect network or open via `file://`) and the
   five unnumbered farmer-facing headings with exact approved intros: Your farm
   at a glance, Crop history, Crop development, Climate & landscape, Farm
   insights; confirm final palette, no hatch/stipple/pattern fills, readable
   labels at desktop and mobile sizes, and no console/page/network errors.
2. In Overview, confirm full-width maps with desktop map cards (~2–3) and mobile
   single-map selector; all-farm 2026 shows five farms with recorded data and
   explains Rio's absence while 2025 restores Rio/six maps; four headline KPIs
   summarise managed area, active farms, paddocks and crop types (excluding
   pasture), alongside the crop-mix donut/annual crop-area chart/maps with
   whole-hectare headline managed/cropped areas and exact precision detail;
   historical pasture is understated.
3. In Crop History, confirm annual crop-composition chart and colour-coded
   rotation timeline (with boundary-change symbol) are primary, sowing/variety
   controls below, and Kanoona historical split-child safeguards/years show no
   unsupported transitions or double counting; confirm no standalone transition
   table/chart is rendered (transition summaries remain in the payload/core for
   supported insight cards/audit).
4. In Crop Development, confirm the chart is populated on load with a
   compatible focused paddock or first suitable alphabetical paddock; add up to
   three paddocks in the same farm/year/crop, confirm each trace is identified
   by farm/crop/paddock/season, acquisition dates/quality flags and 30-day gap
   breaks without interpolated bridging; confirm HVVI interpretation copy, side
   by side values in per-farm map panels, neutral alphabetical dot plot and
   paddock table (no separate rendered comparison/query panel); confirm
   established pasture remains semantically separate and never ranked against
   crop DAS HVVI.
5. In Climate & landscape, confirm the four-panel field-season hero
   (`Field-season weather and vegetation`) on one shared calendar axis: paddock
   NDVI with p10–p90 band and explicit breaks for >30-day gaps and excluded
   observations; daily rainfall columns plus cumulative rainfall on the right
   axis; temperature range/mean with 30 °C/0 °C reference lines; cumulative
   heat (GDD base 0) from recorded sowing with days-after-sowing context;
   event callouts capped at six with legible labels and no stage inference/
   Zadoks/stage ribbon/`DAS`; Rio 2026 empty-state message; confirm cross-farm
   selections never sum/average rainfall; confirm complete growing-season
   default and manifest-derived partial labels (`December rainfall · 1–20
   December`, `2026 year to date · 20 December 2026`) plus dynamic partial
   daily-weather cutoff note; confirm monthly climate charts; select soil
   properties/source depths and confirm discrete bars/stepped profiles (no
   smooth fitted curve), explicit unweighted-mean farm summary with paddock
   count/range/median, paddock resolution/pixel support/coverage/limitations/
   `decision_grade=false`, no historical/split-child attribution and no
   fertiliser/drainage/erosion/hydrology/soil-constraint recommendations.
6. In Farm Insights, confirm up to five primary insights (one feature plus
   supporting cards + progressive disclosure), evidence links, non-prescriptive
   considerations, library disclosure with nine templates and supported/
   suppressed placements, `Explore your data` collapsed/secondary; confirm
   empty-state callout/no filler in an unsupported scope.
7. Confirm retained structured-query core logic refuses unsupported/free-form
   intent with no live AI call (retained in embedded core, not rendered as a
   query form); confirm refreshed climate completeness (2026 calendar year 354
   of 365 days observed, `period_complete=false`, cutoff 2026-12-20), approved
   additive overlay `20261221`/preserved history through 2026-11-30, quarantined
   revisions not applied, no long-term anomaly/percentile, and 2026-12-20
   source-code flags disclosed.
8. Confirm automated checks: `node --test tests/dashboard_core.test.js
   tests/dashboard_ui.test.js` (`7` core + `8` UI pass), Python discovery
   (`67` tests OK; dashboard suite `16` OK), `./scripts/validate.sh` PASS, and
   rerun the Stage 4A/4B real-browser suite (`tests/browser/rescue_smoke.js`
   with externally installed Playwright/Chromium; default output runtime
   `stage3d/stage4b_browser_20261222/`, 58 checks and 40 screenshots).
   The earlier Stage 3D/3E suite (`tests/browser/stage3b_regression.js`,
   preserving `stage3b/` baseline) remains available for baseline checks.
   Automated tests/screenshots support but do not replace human review.
9. Manual rendered visual review and accessibility assurance. The user's manual
   rendered visual review of the Stage 4A/4B dashboard was accepted on
   22 Dec 2026, and automated real-browser regression across all five sections
   and seven views (desktop/mobile) is complete, subject to final verification.
   A comprehensive human accessibility assessment (normal vision, protanopia,
   deuteranopia, tritanopia and greyscale), five-point figure review and
   responsive mobile/desktop review across all seven views has **not been
   performed**; formal WCAG certification is **not claimed**, and the combined
   visual/accessibility gate is therefore **not fully passed**. In particular,
   inspect the regenerated Stage 4B screenshots
   (`stage3d/stage4b_browser_20261222/screenshots/`), the Stage 4A checkpoint
   and the Stage 3D screenshots/contact sheets listed above, including
   empty-insight/empty-state and CVD captures. Do not treat passing harness
   tests or automated browser regression as a comprehensive accessibility
   assessment or formal WCAG certification; do not commit, push, merge or open
   a PR until the user approves the final verification and documentation.
