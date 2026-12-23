# Phase 3 consolidated design specification — Stage 3C/3D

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
> days-after-sowing context. Up to six descriptive event annotations (one each
> for NDVI rise/fall, low rain, heavy rain, heat, frost; approved thresholds;
> selected by severity) are rendered with no stage inference, Zadoks model or
> stage ribbon; days after sowing is never abbreviated to `DAS` in UI. The
> payload embeds read-only additive daily weather (`environment.daily_weather`,
> schema `phase3-dashboard-daily-weather-v1`) and
> `thresholds.field_season_events` with relative-path-only provenance; payload
> schema is `phase3-dashboard-payload-v2` (`meta.stage="4B"`). Evidence is
> under runtime `stage3d/stage4b_browser_20261222/`; the accepted Stage 4A
> checkpoint is `stage3d/stage4a_checkpoint_20261222/`.

**Date:** 2026-12-23  
**Branch:** `assignment-4`  
**Status:** Consolidated approved design contract for Stage 3C/3D, now
**implemented in the working tree** for the approved Stage 3D UX redesign,
Stage 3E submission readiness and Stage 4A/4B presentation/field-season work
(final palette, five unnumbered farmer-facing sections/intros, full-width maps,
crop-history composition/rotation timeline, default-populated paddock NDVI
exploration with a three-paddock cap, Stage 4A per-farm HVVI/soil map panels,
Stage 4B four-panel field-season hero on one shared calendar axis with event
callouts and no stage inference, monthly climate visuals with manifest-derived
partial labels, selectable Category B soil depth profiles and the deterministic
nine-template Farm Insights library). **No commit, push, merge or PR has been
made.** The manual rendered visual review was accepted on 22 Dec 2026 and
automated real-browser regression is complete, subject to final verification.
A comprehensive human accessibility assessment has **not been performed**,
formal WCAG certification is **not claimed**, and the combined
visual/accessibility gate is therefore **not fully passed**. The final
rendered interface displays only the five farmer-facing sections and their
controls; retained structured queries, exploratory associations, standalone
transition summaries, pasture analysis and terrain records remain in the
embedded payload/core for audit and reuse. Satellite pixel rasters and terrain
hillshade visuals remain deferred/not authorised; historical/split-child soil
attribution and fertiliser/drainage/erosion/hydrology/soil-constraint
recommendations are prohibited. This document remains the approved contract
and deviation check for the implemented work; final build metadata and the
generated package README carry the final assurance wording.

## 1. Reference fidelity and boundaries

- Reference screenshots are the primary visual standard. The public
  Octopusbot.ai reference is secondary inspiration only. Never copy logos,
  wordmarks, proprietary imagery, copy, fonts or assets.
- Preserve the approved midnight-navy / mint / off-white / white identity:
  navy `#02163B` / `#20346C`, mint `#1FC287` / `#3AD49C`, off-white `#F4F7FB`,
  white `#FFFFFF`, primary text `#0B1B34`, secondary text `#4A5B73`, borders
  `#D9E2EC`, muted text on dark `#B9C7DA`, rainfall `#5794D0`, vegetation
  `#167C80`, temperature coral `#EF8275`.
- System-first sans-serif only; no bundled or remote fonts. Preserve approved
  type sizes, weights, generous white space, card hierarchy, restrained
  gridlines, solid fills, unnumbered navigation, readable maps, visual
  storytelling and concise limitation copy.
- No patterned fills, hatching, stippling or texture/pattern encodings. Colour
  is never the sole cue: use direct labels, units, legends, outlines, glyphs
  and tables. No red/green good-versus-bad performance encoding.
- Never use fictional reference values or invented geometry. Any material
  deviation from these references must be recorded for explicit approval.
- Offline operation: no runtime network calls, CDN, remote fonts, map tiles or
  live AI service. Offline-operation explanations stay understated in primary
  UI; technical details belong outside primary UI / in provenance disclosures.

## 2. Approval record and delivery sequence

### Approved for Stage 3D (subject to addendum / final conditions)

- **D1–D11** approved subject to addendum/final conditions.
- **M1** monthly climate extension approved now as an additive analytical
  table; monthly visualisations are deferred to Stage 3D.
- **M2** farm/paddock soil depth profiles approved for Stage 3D as **Category
  B** transformations using existing audited per-field property-depth
  statistics only (no new raster extraction, no new soil processing).
- **M3** approved.
- **Deferred / not authorised:** satellite pixel rasters and terrain hillshade
  visuals; historical or split-child soil attribution; external data
  acquisition; any commit.

### Delivery sequence (no retrofit ordering)

1. **Stage 3C.2** — controlled monthly climate analytical extension, validation,
   provenance and reproducibility (implemented, no UX change).
2. **Stage 3D** — full UX implementation including monthly climate visuals,
   aligned rainfall/NDVI comparisons and approved soil depth profiles.
3. **Stage 3E** — rendered visual acceptance, accessibility review, regression
   and submission-package preparation.
4. **Commit** only after explicit approval following Stage 3E.

## 3. Global page structure, headings and copy

- Five unnumbered navigation sections: farmer-facing headings **Your farm at a
  glance**, **Crop history**, **Crop development**, **Climate & landscape**,
  **Farm insights** (earlier `Overview`/`Crop History`/`Crop Development`/
  `Climate & Landscape`/`Farm Insights` labels are superseded; protected DOM
  IDs and legacy controls retained).
- Each page has one unnumbered heading and one concise intro sentence. Hallmark
  research questions are design objectives only, never extra visible headings.
  Avoid repeating the same message via heading, question and intro.
- Approved page intros:
  - Overview — “Explore your farms, current cropping program and how land use
    has changed over recent seasons.”
  - Crop History — “Explore cropping history, paddock rotations, crop varieties
    and sowing patterns.”
  - Crop Development — “Explore seasonal vegetation development and differences
    within your paddocks.”
  - Climate & Landscape — “Explore seasonal weather, mapped soil properties and
    landscape characteristics.”
  - Farm Insights — “Discover patterns across your farming operation and
    identify opportunities for further investigation.”
- Use farmer-facing everyday language. Keep offline-operation explanations
  understated and technical details outside primary UI.

## 4. Section specifications

### 4.1 Overview

- Give farm maps greater prominence: the exploration map section spans
  full-width; desktop uses approximately two to three adequately sized map
  cards (not tiny thumbnails); mobile uses a single-map selector.
- Preserve map proportions, orientation, crop colours, paddock selection,
  linked detail panels and season labels.
- The all-farms 2026 view shows the five farms with recorded data and explains
  Rio's absence while keeping its 2025 records accessible.
- Headline managed and cropped areas round to whole hectares while retaining
  full precision in underlying data/disclosures.
- Historical pasture is secondary and understated in composition.

### 4.2 Crop History

- Annual crop-composition chart and colour-coded rotation timeline are the
  primary visuals.
- Sowing patterns and variety exploration sit below the primary visuals.
- Transition summaries are retained in the embedded payload/core for audit and
  supported insight cards; no standalone transition table/chart is rendered in
  the final farmer-facing interface. Preserve historical identity safeguards and
  the Kanoona boundary treatment: no unsupported transitions across
  merges/splits, changed keys or unresolved geometry; no double counting.

### 4.3 Crop Development

- Default chart is populated on load. Preserve a compatible focused paddock;
  otherwise choose the first suitable paddock in neutral alphabetical order
  with available base-valid NDVI observations in the current scope.
- Never silently broaden an explicit crop, farm or season scope.
- Up to three paddocks may be explored; identify each trace by farm, crop,
  paddock and season.
- Distinguish multi-paddock NDVI exploration from numerical HVVI comparison.
  Numerical HVVI comparison logic is retained in the core only for the same
  farm, season, crop, DAS window and analytical domain with sufficient
  observations for each series; no cohort-eligibility upgrade and no
  unsupported peer comparison. The final interface presents side-by-side HVVI
  values in per-farm map panels, a neutral alphabetical dot plot and paddock
  records rather than a separate comparison panel.
- Permitted retained HVVI differences are descriptive, in percentage points,
  with no statistical test.
- Show actual acquisition dates and quality flags. The 30-day line-break
  convention is presentation only: never interpolate or bridge excluded/invalid
  gaps.
- Exact HVVI copy:
  - “Measures relative variation in vegetation greenness within a paddock.”
  - “Greater variability does not necessarily mean poorer crop health.”

### 4.4 Climate & Landscape

- Monthly climate visualisations are implemented in Stage 3D (Stage 3C.2
  provides the additive monthly table and manifest only).
- Stage 4B replaces the earlier two-panel chart with a **four-panel
  field-season hero** (`#chart-climate-ndvi-rain`) under the subsection heading
  **Field-season conditions** and card title **Field-season weather and
  vegetation**, with intro “Follow paddock vegetation alongside daily rainfall,
  temperature and accumulated heat for the same farm and season.” The four
  stacked panels share one calendar/period date axis:
  1. Paddock NDVI using base-valid observations only on true dates, with
     optional p10–p90 band and explicit breaks for gaps >30 days **and**
     excluded observations (never bridge gaps or excluded observations).
  2. Daily rainfall columns plus cumulative rainfall on a secondary right-hand
     axis (`y5` overlaying `y2`).
  3. Daily temperature range/mean with 30 °C and 0 °C reference lines drawn as
     shapes (no text annotations).
  4. Cumulative heat (GDD base 0) from recorded sowing with days-after-sowing
     hover/end context; days after sowing is never abbreviated `DAS` in
     rendered UI.
- Event callouts are capped at six, one per family (`ndvi_rise`, `ndvi_fall`,
  `low_rain`, `heavy_rain`, `heat`, `frost`) selected by severity, using
  approved thresholds (rainfall ≥15 mm; low rain ≥14 consecutive days <1 mm;
  `tmax` ≥30 °C; `tmin` ≤0 °C; NDVI rise ≥+0.10; fall ≤−0.15), annotation
  `name="event:<kind>"`, `meta.event_kind` and `layout.meta.field_season`
  summaries. No `ndvi_peak` family, no stage inference, Zadoks model or stage
  ribbon, and no causal claim.
- Cross-farm selections never sum or average rainfall or imply selected-farm
  rainfall. Clearly label farm-level rainfall versus paddock-level vegetation.
- Complete growing-season comparisons are the default; never silently compare
  partial calendar periods with complete periods. Use partial-period labels
  such as “December rainfall · 1–20 December” and “2026 year to date · 20
  December 2026” as supplied by the validated monthly table/provenance; the
  dynamic field-season note reports partial daily-weather cutoff and
  days-after-sowing end context.
- Stage 4B embeds read-only additive daily weather as
  `environment.daily_weather` (`phase3-dashboard-daily-weather-v1`: shared
  `dates`, per-farm `rain_mm`/`tmax_c`/`tmin_c`/`tavg_c`/`gdd_base_0`),
  `thresholds.field_season_events`, and relative-path-only overlay/quarantine
  provenance; no absolute paths enter the payload and no quarantined historical
  revision is applied. Stage 4A adds per-farm HVVI/soil map panels on shared
  quantitative scales (soil map uses only exact `current_geometry_key` where
  `boundary_source === "runtime_boundary"`).

### 4.5 Soil depth profiles (Category B, Stage 3D)

- Farm and paddock profiles use only the existing 1,155 audited
  property-depth statistics for 33 current field geometries; no new raster
  extraction or soil processing.
- Provide selectable properties, actual source depth intervals, and discrete
  depth-layer bars or a stepped profile — never a smooth fitted curve.
- Use an oat-to-earth visual identity. If colour encodes magnitude it must
  reflect value, not depth; otherwise use consistent earth fill with bar length.
- Farm summary is explicitly labelled as an unweighted mean of paddock
  estimates with paddock count and range or median; never area-weighted. A
  one-paddock farm is not evidence of farm-wide variation.
- Paddock view shows source resolution, pixel support, property coverage,
  limitations and `decision_grade=false`.
- Never attribute profiles to historical/split-child geometries; give only a
  concise unavailable explanation, never substitute an operation-wide summary.
- No fertiliser, drainage, erosion, hydrology or soil-constraint
  recommendations.

### 4.6 Farm Insights

- The nine thematic insight templates are a library, not nine cards. Show up to
  five primary insights, normally three to five where supported: one prominent
  feature plus concise supporting cards and progressive disclosure; no filler
  to reach a quota.
- Claim safeguards by theme:
  - **Composition:** acknowledge changing farm coverage.
  - **Rotation transitions:** only with supported physical continuity.
  - **Vegetation development:** never infer a pooled common peak/decline across
    heterogeneous crops, paddocks or dates; define exact scope/aggregation or
    suppress.
  - **Variability:** prioritise useful exploration over coverage statistics.
  - **Weather:** use farm-specific values or explicitly labelled across-farm
    ranges; never sum rainfall or GDD across farms as one climate measurement.
  - **Soil/terrain:** retain property-specific resolution, coverage and limits.
  - **Data gaps:** surface only material/relevant gaps and consolidate them.
- Management considerations are non-prescriptive and evidence-linked.
- `Explore your data` stays collapsed and secondary.

### 4.7 Historical pasture

- Preserve Stage 3C.1 treatment: retain genuine sown-pasture sowing dates and
  distinguish established versus sown pasture in historical records.
- No dedicated pasture vegetation, HVVI or comparison analysis is added to the
  UI; underlying outputs and methodology are preserved.

## 5. Approved Stage 3C palette (final)

Crop colours are categorical identity, never ranking or good/bad encoding. The
final palette below supersedes the earlier Stage 2 draft colour values; no
hatching or pattern fills accompany them.

| Use | HEX |
|---|---|
| Navy primary / secondary | `#02163B` / `#20346C` |
| Mint accent / light accent | `#1FC287` / `#3AD49C` |
| Off-white canvas / white surface | `#F4F7FB` / `#FFFFFF` |
| Primary / secondary text | `#0B1B34` / `#4A5B73` |
| Borders | `#D9E2EC` |
| Muted text on dark | `#B9C7DA` |
| Rainfall | `#5794D0` |
| Vegetation | `#167C80` |
| Temperature (coral) | `#EF8275` |
| Accumulated heat (Stage 4B) | `#8A8AC4` |
| HVVI ramp (Stage 4A) | `#DCEAF5`→`#02163B` |
| Soil ramp (Stage 4A) | `#EEE0CB`→`#DCC3A5`→`#C4A17D`→`#A6805F`→`#8D6346` |
| Farm identity: Brentwood | `#315A96` |
| Farm identity: Caroleese | `#168A83` |
| Farm identity: Kanoona | `#D47732` |
| Farm identity: Rio | `#8664A8` |
| Farm identity: Tullokan / Dalkeith | `#B74F75` |
| Farm identity: Woodlands | `#657F39` |
| Wheat | `#20346C` |
| Canola | `#1FC287` |
| Barley | `#F5B700` |
| Narrow Leaf Lupin | `#EF8275` |
| Faba Bean | `#8A8AC4` |
| Historical pasture | `#B7C1CC` |

Exact crop palette is subject to the Stage 3E rendered accessibility review.

## 6. Stage 3C.2 boundary and current implementation

- Stage 3C.2 adds only:
  - `derived/tables/monthly_climate_farm_context.csv` (360 farm-month rows,
    125 columns, 6 farms × 60 months; 354 complete calendar months plus 6
    partial December 2026 rows complete to the 2026-12-20 cutoff).
  - `reports/monthly_climate_manifest.json` (companion provenance manifest;
    separate from the unchanged 25-table `table_manifest.json`).
  - `src/build_monthly_climate.py`, `tests/test_monthly_climate.py`, and
    methodology/documentation updates.
- No dashboard HTML, submission package, Stage 3D UX, monthly visual, NDVI
  visual, soil profile visual, satellite/terrain visual or existing Phase 2
  table was changed.
- Monthly methodology, provenance attribution, official SILO code meanings and
  reconciliation evidence are recorded in `docs/phase-3-methodology.md` and the
  runtime manifest; the Stage 3C.2 review report records the full validation
  evidence.

## 7. Implementation status and assurance

- Stage 3D UX implementation is complete in the working tree with the approved
  final palette and section contracts, using only validated runtime tables,
  validated monthly climate metadata, existing audited soil property-depth
  statistics and existing display-only geometry. No new external data, metric
  recalculation or prohibited satellite/terrain/soil-attribution visual was
  introduced; the Stage 3C.2 analytical baseline snapshot and Stage 3B browser
  baseline result remain untouched.
- Stage 3E automated verification and submission preparation are complete in
  the working tree: all seven offline HTML views rebuilt, portable package
  rebuilt (including `SUPPLEMENTARY_DASHBOARD_INFORMATION.md` and all-farms
  primary entry point), automated Node/Python tests and `./scripts/validate.sh`
  passing, Stage 3D/3E real-browser evidence and screenshots recorded under
  runtime `stage3d/` (including empty-insight states and colour-vision-deficiency
  captures), and documentation updated. Automated browser regression is
  recorded separately as complete, subject to final verification.
- Stage 4A presentation repairs and Stage 4B field-season intelligence are
  implemented and rebuilt: payload schema `phase3-dashboard-payload-v2`
  (`meta.stage="4B"`), additive `environment.daily_weather`
  (`phase3-dashboard-daily-weather-v1`), `thresholds.field_season_events`,
  four-panel hero/event callouts/`layout.meta.field_season`, build size
  metadata, Python 16 dashboard tests, Node core 7 / UI 8 tests,
  `./scripts/validate.sh` PASS 44/0/0, and real-browser
  `tests/browser/rescue_smoke.js` `PASS 58 browser regression checks across 7
  views` with 40 screenshots under runtime
  `stage3d/stage4b_browser_20261222/` (Stage 4A checkpoint under
  `stage3d/stage4a_checkpoint_20261222/`).
- **Visual and accessibility assurance:** manual rendered visual review was
  accepted on 22 Dec 2026 and automated Stage 4A/4B real-browser regression is
  complete, subject to final verification. A comprehensive human accessibility
  assessment of all five sections and seven views, desktop/mobile, normal
  vision, protanopia, deuteranopia, tritanopia and greyscale has **not been
  performed**, and formal WCAG certification is **not claimed**. The combined
  visual/accessibility gate is therefore **not fully passed**; automated tests
  and screenshots never substitute for a comprehensive human accessibility
  assessment. Final build metadata and the generated package README carry this
  assurance wording.
- No commit, push, merge or PR occurs without explicit approval after final
  verification and documentation review.
