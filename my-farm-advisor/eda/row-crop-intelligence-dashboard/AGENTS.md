# Local operating rules — Row Crop Intelligence Dashboard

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
> displays only the five farmer-facing sections; structured queries,
> exploratory associations, rotation-transition summaries, pasture analysis and
> terrain records remain in the embedded payload/core. No commit, push, merge
> or PR has been made; changes await approval.

Scope: `my-farm-advisor/eda/row-crop-intelligence-dashboard/`. Repo-wide policy
lives in `../../../AGENTS.md`; this file adds only what is specific here.

## Phase gate

- Phase 1 and Phase 2 are built and validated, with the approved Stage 3B.2
  additive-only SILO climate refresh applied (shared history through 2026-11-30
  preserved; only new dates 2026-12-01–2026-12-20 appended; historical
  revisions quarantined and not applied). Phase 3 offline dashboard code, tests,
  reports, documentation, Stage 1 functional repairs, the Stage 2 navy/mint
  Octopusbot-inspired visual redesign and the **Stage 3D approved UX redesign /
  Stage 3E submission readiness** are implemented in the working tree; no
  commit, push, merge or PR has been made.
- **Do not commit, push, merge or open a PR** until the user approves the final
  verification and documentation. The manual rendered visual review was
  accepted on 22 Dec 2026 and automated real-browser regression is complete,
  subject to final verification; a comprehensive human accessibility
  assessment has not been performed, formal WCAG certification is not claimed,
  and the combined visual/accessibility gate is not fully passed. Final build
  metadata and the generated package README carry this assurance wording; the
  rebuilt package includes `SUPPLEMENTARY_DASHBOARD_INFORMATION.md` and
  identifies the all-farms HTML as primary entry point.
- Stage 0 capability audit and tables are authoritative and unchanged. Phase 1
  and Phase 2 base sources/docs are unchanged except the approved additive
  refresh (`src/build_environment.py`, `src/silo_refresh.py` and disclosed
  climate metadata); pinned hashes in `tests/test_phase3_dashboard.py` verify
  the current approved baseline.
- Phase 3 reads validated Phase 2 runtime tables and must not recompute HVVI,
  gaps, areas, pasture exclusions, climate, soil, terrain or relationship
  metrics from raw rasters.
- **Stage 3C.2 additive monthly climate extension and the approved Stage 3D
  UX redesign/Stage 3E submission readiness are implemented.** The approved
  final palette (navy/mint/coral/earth, approved crop colours and historical
  pasture `#B7C1CC`) and five unnumbered sections/intros are applied in the
  working tree. Do not invent or apply a different palette/brand direction.
  Satellite pixel rasters and terrain hillshade visuals remain deferred/not
  authorised; historical/split-child soil attribution and fertiliser/drainage/
  erosion/hydrology/soil-constraint recommendations are prohibited. Monthly
  climate is farm-level context only with no extra climate variables, no
  zero-fill, explicit partial-period scope and per-variable provenance; partial
  labels/completeness derive from validated monthly payload metadata (no
  hardcoded stale dates). Category B soil depth profiles use only existing
  audited per-field property-depth statistics, discrete source depths (no
  smooth fitted curves), and explicitly unweighted-mean farm summaries.

## Runtime boundary

- Existing `data-pipeline` grower inputs, manifests, rasters and derived
  outputs are **read-only**. Never write into `data-pipeline/`.
- All new inputs, caches, derived tables, reports, pinned Plotly assets,
  generated HTML and package exports belong in
  `${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/row-crop-intelligence-dashboard/`
  with `inputs/`, `inputs/plotly/`, `derived/tables/`, `derived/weather_refresh/`,
  `derived/cache/`, `reports/`, `dashboard/`, `submission_package/`, and
  runtime-only `stage3b/`, `stage3b2/`, `stage3c2/` and `stage3d/` evidence
  directories.
- Never hardcode a developer-machine home directory in code or docs. Resolve
  the shared root from `--runtime-root`, `$DATA_PIPELINE_DATA_ROOT`, then
  `~/my-farm-advisor-runtime`; any machine-specific path is an illustrative
  example only.
- Never modify the original `Planting dates.xlsx` or historical shapefiles.
  Stage copies into runtime `inputs/` and record SHA-256 in provenance.
- Never modify shared `data-pipeline/` or `au-paddocks/` inputs. The additive
  weather refresh promotes only a dashboard-managed overlay under
  `derived/weather_refresh/` after preserving a baseline snapshot under
  `stage3b2/baseline/`.
- `SILO_EMAIL` is caller identity read from the process environment in memory
  only; never persist, log, report, embed or commit it in any file, manifest,
  report, dashboard, screenshot or source.
- Full derived tables, caches, rasters and runtime payloads stay outside Git.
  No `data/`, `.cache/`, `node_modules/` or generated runtime outputs.

## Crop-history rules

- The grower workbook is authoritative for crop, variety and sowing date.
  Runtime `field-crops.csv` is reconciliation only; never overwrite it.
- Preserve all 164 managed physical field-years; do not drop out-of-scope farm
  years silently, but keep them excluded from managed scope as documented.
- Established pasture stays `Pasture – Annual Pasture`, keeps a null sowing date
  and status `sowing_date_not_applicable_established_pasture`. Pasture with a
  workbook sowing date is `sown_pasture`.
- Use canonical geometry/area: historical shapefile geometry for 2022–2024 and
  current runtime merged geometry for 2025–2026. Measure area in EPSG:3577,
  not from shapefile text attributes. Do not double-count merged child rows.

## NDVI and HVVI rules

- Keep per-acquisition, calendar-date observations with scene metadata, valid
  pixel counts, valid fractions and quality flags. **Never interpolate** or
  hide acquisition gaps.
- Approved quality thresholds: `valid_fraction >= 0.5`, `n_px >= 250`; base
  valid passes both. HVVI eligibility additionally requires spatial NDVI mean
  `>= 0.1`; base-valid low-green observations stay in calendar NDVI context.
- **HVVI is spatial**: per valid acquisition,
  `spatial CV (%) = (spatial SD / spatial mean) × 100` across valid paddock
  pixels. Never calculate a temporal CV across acquisition dates and call it
  HVVI.
- DAS HVVI applies only to sown crop field-years, only in `0–59`, `60–119`,
  `120–179` DAS; never compute or report HVVI at 180+ DAS.
- Within each field-year × 60-day band, summarise spatial CV with median + IQR
  primary and mean + SD supplementary. Require ≥3 observations: n=0 →
  `no_observations`, n=1–2 → `insufficient_observations`; metrics stay blank
  when not computed.
- Exclude all pasture from DAS HVVI. Calculate only a separate season-long
  Apr 1–Nov 30 calendar-window spatial HVVI for established pasture; flag it
  non-comparable/non-ranked against crop DAS HVVI. Sown pasture is calendar
  NDVI context only. No monthly pasture HVVI.

## Environment and relationship rules

- Climate is SILO farm-level context only. Do not imply paddock-level climate
  differences unsupported by the SILO grid. Do not compute long-term anomalies
  or percentiles without a historical baseline.
- Additive climate refreshes must preserve shared base history through the
  approved cutoff (2026-11-30), append only validated approved new dates after
  that cutoff using the same six locations/product `RXNJE`/variables/units/grid
  methodology, use no estimation/interpolation/future observations, validate
  coverage/chronology/duplicates/schema/units/completeness/history preservation
  before promotion, and report the common reporting cutoff. Historical revisions
  are quarantined separately (never applied) and new-date source-code flags are
  preserved as delivered and disclosed. Do not apply quarantined revisions
  without separate explicit approval.
- Soil is SLGA/ASF raster screening context, not ANSIS site profiles; record
  per-property DOIs and keep `decision_grade=false`. No fertiliser, drainage,
  hydrology or erosion decisions.
- Terrain is Copernicus GLO-30 DSM fallback screening context, not bare-earth
  DTM; preserve DSM fallback, coarse-coverage and conditioning warnings. Do not
  output advisory ponding/erosion proxy areas or decision-grade terrain
  conclusions.
- Relationships are descriptive/exploratory only: report sample sizes and
  limitations; no p-values, inference, causation, crop ranking or agronomic
  prescriptions. Sparse crops (<10 field-years) are flagged and must not be
  ranked or compared.

## Phase 3 dashboard rules

- Five unnumbered sections only: farmer-facing headings **Your farm at a
  glance**, **Crop history**, **Crop development**, **Climate & landscape**,
  **Farm insights**, each with the approved concise intro sentence. Keep
  protected DOM IDs and legacy controls/behaviour. Never label the section
  "AI Farm Intelligence".
- HVVI is always described as within-paddock spatial variability/spatial CV,
  never crop performance, soil health or a quality score.
- Cohort safeguards: minimum 10 computed records; ≥80% Eligible; 70–<80%
  Qualified; sparse-crop suppression (<10 crop field-years across dataset); no
  rankings, benchmarks, peer averages or unsupported comparative narratives.
  Thresholds are governance safeguards, not validated confidence/power limits.
- Cohort status, comparison status and paddock-exploration status stay separate.
  Exploratory paddock inspection never upgrades a descriptive-only cohort or
  creates a cohort-level peer group; only same farm/year/crop/DAS band/domain
  with ≥2 computed paddocks is allowed, selections invalidate on cohort change,
  missing/insufficient selections remain visible and block numeric comparison,
  and differences are descriptive/not statistically tested.
- Preserve every managed paddock; never drop or zero-fill missing records
  silently; keep neutral alphabetical ordering, never HVVI sorting.
- Crop Development defaults to a populated chart using a compatible focused
  paddock or the first suitable paddock alphabetically with base-valid NDVI
  observations; never silently broaden an explicit farm/crop/season. Up to
  three paddocks; identify traces by farm/crop/paddock/season; break lines
  across >30-day gaps without interpolating or bridging excluded/invalid gaps.
  Numerical HVVI comparison is restricted to same farm/year/crop/DAS band/domain
  with sufficient observations each and descriptive percentage-point
  differences only; never upgrade cohort status or compare missing/insufficient
  paddocks numerically.
- Climate & Landscape preserves the four-panel field-season hero
  (`chart-climate-ndvi-rain`): paddock NDVI with p10–p90 band and explicit
  breaks for >30-day gaps and excluded observations; daily rainfall bars plus
  cumulative rainfall on a secondary right axis overlaying the rainfall axis;
  daily temperature range/mean with 30 °C and 0 °C reference-line shapes; and
  cumulative heat (GDD base 0) from recorded sowing with days-after-sowing
  context. Event annotations are capped at six (one each for NDVI rise/fall,
  low rain, heavy rain, heat, frost; approved thresholds in payload
  `thresholds.field_season_events`), use `name="event:<kind>"`/`meta.event_kind`
  and are summarised in `layout.meta.field_season`. Never infer crop stage,
  render a Zadoks model/stage ribbon, abbreviate days after sowing as `DAS` in
  rendered UI, or imply causation. Seasonal/monthly rainfall and temperature
  charts retain manifest-derived partial labels; cross-farm selections never sum
  or average rainfall; complete growing-season comparisons default; never
  silently compare partial with complete periods. Soil depth views show
  selectable properties and actual source depths, paddock resolution/pixel
  support/coverage/limitations/`decision_grade=false`, and explicit farm
  unweighted-mean summary with paddock count/range/median; never attribute
  soil to historical or split-child geometries and never output
  fertiliser/drainage/erosion/hydrology/soil-constraint recommendations.
- Stage 4B daily-weather provenance: `environment.daily_weather`
  (`phase3-dashboard-daily-weather-v1`) is read-only farm-level SILO context
  built by importing `build_environment._load_weather_context` without
  modifying `build_environment.py`. Do not alter canonical daily climate
  sources, base history through 2026-11-30, the approved additive overlay
  (`20261221`, 2026-12-01–2026-12-20), or quarantine rules; embed only relative
  paths in payload provenance and never apply quarantined historical revisions.
- Farm Insights is a nine-template deterministic library (not nine cards), with
  up to five primary insights: one prominent feature plus supporting cards and
  progressive disclosure, no quota filler, claim safeguards by theme,
  evidence-linked non-prescriptive management considerations and
  `Explore your data` collapsed/secondary. Empty scopes show the approved
  callout and suppressed library rows, never an intro paragraph.
- Established pasture is separate Apr 1–Nov 30 calendar-window spatial HVVI and
  is never compared with crop DAS HVVI; sown pasture stays calendar NDVI only.
- Farm Intelligence uses deterministic evidence-linked build-time narratives and
  restricted structured client-side queries only; no live LLM, API, network AI
  service or additional AI infrastructure.
- Offline outputs only: no external fonts, tiles, CDNs or runtime network calls.
  The approved final palette and interactions are documented in
  `docs/phase-3-design.md`: navy `#02163B`/`#20346C`, mint `#1FC287`/`#3AD49C`,
  canvas/surface `#F4F7FB`/`#FFFFFF`, text `#0B1B34`/`#4A5B73`, borders
  `#D9E2EC`, muted-on-dark `#B9C7DA`, rainfall `#5794D0`, vegetation `#167C80`,
  temperature coral `#EF8275`, soil `#B08968`; crops Wheat `#20346C`, Canola
  `#1FC287`, Barley `#F5B700`, Narrow Leaf Lupin `#EF8275`, Faba Bean
  `#8A8AC4`, historical pasture `#B7C1CC`. System-first sans, progressive-
  disclosure `<details>` for secondary detail, status glyphs/text and
  non-colour encodings. No cross-hatching, hatch fills, stippling or patterned
  chart encodings: use solid fills, simple lines, direct labels, legends and
  tables. Colour must never be the sole status cue and crop colours must not
  imply good/bad performance. Do not copy reference logos, branding, copy,
  fonts or proprietary assets.
- Climate completeness, common reporting cutoff, additive refresh and
  quarantined-revision disclosures in payload, narratives, queries, tables and
  HTML must derive from validated payload metadata (no hardcoded stale dates).

## Figure and validation rules

- No Phase 2 figures are produced. Phase 3 HTML dashboards embed rendered
  charts; the Stage 4A/4B rendered views received manual visual acceptance on
  22 Dec 2026 and automated real-browser regression is complete, subject to
  final verification. A comprehensive human accessibility assessment (normal
  vision, protanopia, deuteranopia, tritanopia, greyscale) has not been
  performed and formal WCAG certification is not claimed; do not describe the
  combined visual/accessibility gate as fully passed. Record the manual visual
  acceptance in the commit message when a commit is later approved. Automated
  browser regression results and screenshots under runtime `stage3d/` support
  but do not replace a comprehensive accessibility assessment; preserve the
  Stage 3B baseline result hash and the Stage 3C.2 baseline snapshot untouched.
- Run tests and validation before handing off:

  ```bash
  PY="${PYTHON:-/path/to/runtime/python}"  # runtime Python with pipeline dependencies
  $PY -m unittest discover -s tests -v
  node --test tests/dashboard_core.test.js
  node --test tests/dashboard_ui.test.js  # final UI DOM-harness behaviour (not browser acceptance)
  ./scripts/validate.sh   # from repository root
  ```

- Real-browser Stage 3D/3E regression (playwright/chromium installed outside
  the repo; never vendored): `tests/browser/stage3b_regression.js` with default
  output under runtime `stage3d/` (preserves the Stage 3B baseline under
  `stage3b/`).

- Keep `__pycache__/` and other build residue out of the worktree.
