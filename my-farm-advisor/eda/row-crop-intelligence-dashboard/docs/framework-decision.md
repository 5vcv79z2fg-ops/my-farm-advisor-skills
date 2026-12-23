# Framework decision — Row Crop Intelligence Dashboard

**Status:** decided after Phase 1 repository/dependency inspection and
implemented in Phase 3 (no commit, push, merge or PR has been made; changes
await final verification and user approval). This note records the chosen
presentation framework and its implementation constraints. The final accepted
interface renders only the five farmer-facing sections and their controls;
retained structured queries, exploratory associations, standalone transition
summaries, pasture analysis and terrain records remain in the embedded
payload/core.

## Decision

Use **Plotly.js static, self-contained HTML** for the Phase 3 dashboard. Do not
use Streamlit, and do not stand up an application server.

* Charts are defined as precomputed data/specs built from the validated Phase 2
  tables and rendered client-side with Plotly.js.
* The report is a static HTML artifact that can be opened from disk without a
  Python server or network access.
* Every metric shown in the dashboard is read from the Phase 2 runtime tables;
  the dashboard does not recompute HVVI, DAS, gaps, areas, climate, soil or
  terrain metrics.
* Interactive controls (farm/year/paddock/crop/band filters, hover detail,
  linked selection) are expressed in the generated HTML/JavaScript; no runtime
  backend is required.

The five unnumbered dashboard sections implement the approved Stage 3D design
contract with the final farmer-facing headings:
1. Your farm at a glance (historically Overview)
2. Crop history
3. Crop development
4. Climate & landscape
5. Farm insights

## Inspection facts behind the choice

Inspected the repository, Assignment 3 conventions and the configured runtime
environment on 2026-12-20. The runtime interpreter lives under the runtime
root convention `${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/data-pipeline/`
(inspected with a developer-machine Python 3.12 virtualenv; use your own
environment path):

| Check | Finding |
|---|---|
| Runtime interpreter | Runtime Python 3.12 virtualenv with pipeline dependencies (use your environment path; do not hardcode a user home directory) |
| Scientific/data libraries present | `pandas`, `numpy`, `scipy`, `geopandas`, `rasterio`, `shapely`, `pyproj`, `matplotlib` |
| Not installed in the runtime venv | `pytest`, `streamlit`, `plotly`, `openpyxl` |
| Repository chart/report conventions | Existing EDA workflows ship static artifacts: Assignment 3's field-season dashboard is a rendered PNG; field comparison ships a static HTML report plus derived tables |
| Asset policy | Runtime data, caches, downloaded assets and generated payloads stay outside Git; only small derived samples and documentation are committed |
| User preference | Streamlit is acceptable, but Plotly or D3 is preferred |

## Why this choice

* **No new server/runtime framework is needed.** Streamlit would add a server
  process and dependency to an otherwise deterministic read-only pipeline, and
  it is not installed in the runtime venv.
* **Plotly.js fits multi-section interactive review.** It supports linked
  hover/zoom, tabbed or sectioned layouts, maps/scatter/time series, and
  responsive tables without requiring a Python web server.
* **Static output matches the repository's artifact model.** A self-contained
  HTML file can be generated from Phase 2 tables, reviewed offline, and kept out
  of Git if large; small review artifacts or screenshots can be committed under
  the repository's asset policy.
* **D3 is lower-level than needed.** D3 would require hand-building axes,
  legends and hover behaviour for every chart; Plotly.js gives equivalent
  interactive primitives with less custom rendering code.
* **Reproducibility.** The dashboard generator can be a normal Python build
  script that reads Phase 2 tables and emits HTML/JSON. No server state or
  session-side recomputation can drift from the validated metrics.

## Implementation constraints for Phase 3 (implemented; see phase-3-review.md)

* Keep the dashboard generator under this subskill, writing generated HTML and
  assets to the runtime project namespace (or a documented output path), not
  into `data-pipeline`.
* Deliver Plotly.js in a way that works offline: either embed the pinned library
  in the generated HTML or stage a pinned runtime-only bundle; do not commit
  `node_modules/` or large vendor binaries. Document the chosen delivery method
  in the Phase 3 review.
* Keep heavy data and generated caches in the runtime namespace. If a small
  gallery/demo artifact is committed, it must satisfy the repository asset
  policy and figure-quality gate; no Phase 2 figures exist, so the gate has not
  been triggered yet.
* The dashboard reads validated tables only. It must not recalculate HVVI
  summaries, internal interpolation, pasture exclusions, or relationship
  statistics from raw rasters.
* Include explicit limitation/screening badges from the Phase 2 tables:
  farm-level SILO climate context, non-ANSIS SLGA/ASF soil screening context,
  Copernicus GLO-30 DSM fallback/coarse coverage/unconditioned terrain, and
  descriptive-only exploratory associations.
* Keep pasture DAS HVVI excluded; established-pasture Apr–Nov calendar HVVI is
  a separate, non-ranked view; sown pasture is calendar NDVI context only.

## Alternatives considered

| Option | Verdict | Reason |
|---|---|---|
| Streamlit | Rejected | Adds a server and dependency; not installed; static HTML is sufficient and more portable |
| Plotly.js static self-contained HTML | **Chosen** | Interactive, offline-capable, matches static report conventions, no backend drift |
| D3 static HTML | Rejected for now | More custom rendering code for the same basic interactive charts |
| Matplotlib static figures/HTML only | Fallback only | Repo already uses it for static figures, but it cannot provide linked interaction across five sections; can still supply print/review PNGs in Phase 3 |
| Notebook | Rejected | Not a deployable dashboard and encourages ad-hoc recomputation |

## Phase 3 implementation status

Phase 3 implements this decision as a deterministic Python generator
(`src/build_dashboard.py` plus `dashboard_data.py`, `dashboard_geometry.py`,
`dashboard_narratives.py`, `dashboard_html.py` and offline assets under
`src/dashboard_assets/`) producing self-contained HTML for all six farms and
individual farm views. Plotly.js v3.3.1 is downloaded at build time into the
runtime cache only when missing, verified against pinned SHA-256 hashes with
its MIT licence retained, and inlined into each HTML file; no `node_modules/`,
Python Plotly/Streamlit dependency or server is added.

The generated reports implement the constraints above: Phase 2 and Stage 3C.2
validated inputs and manifest verification, explicit cohort/comparison/
paddock-exploration separation, non-zero-filled missingness retention, separate
pasture treatment, deterministic evidence-linked insight cards (with restricted
structured-query core logic retained for audit/reuse and not rendered as a
query form), the approved final Stage 3D palette and five-section UX (monthly
climate visuals, four-panel field-season hero, Category B soil depth
profiles), and explicit visual and accessibility assurance status: manual
rendered visual review accepted on 22 Dec 2026; automated browser regression
complete, subject to final verification; comprehensive human accessibility
assessment not performed; formal WCAG certification not claimed; combined
visual/accessibility gate not fully passed. Final build metadata and the
generated package README carry this assurance wording. Full details are in
[phase-3-methodology.md](phase-3-methodology.md) and
[phase-3-review.md](phase-3-review.md).
