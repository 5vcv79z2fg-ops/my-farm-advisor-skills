# Local operating rules — field-season dashboard

Scope: `my-farm-advisor/eda/eda-field-season-dashboard/`. Repo-wide policy
lives in `../../../AGENTS.md`; this file adds only what is specific here.

## Runtime contract

The runtime tree is read-only for this workflow. Read from
`${DATA_PIPELINE_DATA_ROOT}/data-pipeline/growers/<grower>/farms/<farm>/...`
and write derived tables into this subskill's `examples/` or to an explicit
`--out` path. Never rewrite, move, prune or delete a scene directory, raster or
manifest — boundary repair and re-ingest own that tree, not this workflow.

## Statistics contract

Per-acquisition statistics must stay reconcilable with
`<farm>/derived/tables/ndvi_monthly_stats.csv`. That means the same polygon
rasterisation (`all_touched=False`), the same masked-array read, and the same
`valid_fraction = n_px / polygon_px` definition. If `build_au_ndvi.py` changes
its masking, change this extractor in the same commit and re-run the
reconciliation check, or the two tables will quietly disagree.

## Stage-provenance rule

Never date crop stages from a GDD table. Development is driven by vernalisation
and photoperiod as much as temperature, and the GRDC thermal-time constants
under-predict this season. Stage boundaries come from `PHASE_EDGES` in
`src/common.py`: recorded operations, NDVI landmarks, and one cited duration.
Inferred edges are drawn as a dashed seam and must stay indistinguishable from
fact only where they really are facts. A recorded `growth_stage` operation in
`examples/field_operations.csv` overrides an inferred edge.

## Operations shim

`examples/field_operations.csv` is a documented shim, not the destination. It
exists because the data pipeline has no operations layer yet. When one appears,
point the loader at it and delete the shim rather than keeping two sources.

## Reporting rules

- Plot acquisitions at their true dates; never smooth across uneven sampling.
- Never label the series "monthly". It is per acquisition.
- Report the selection honestly: acquisitions available, acquisitions under the
  cloud gate, acquisitions shown.
- Tile-level `eo:cloud_cover` is not paddock contamination. Check
  `valid_fraction` before discarding a scene, and never rank paddocks by tile
  cloud or by pixel count.
- One accent colour per panel, at most two callouts per panel; the budget is in
  `src/common.py` and the renderer enforces it. Every caption number is
  computed at render time, so a caption cannot disagree with the chart.

## Figure rules

- Any renderer or palette change re-triggers the five-point vision gate in
  `../../../CONTRIBUTING.md` for the whole figure. Record the verdict in the
  commit message.
- Panels share one date axis and are cut off at harvest. Every panel carries
  month labels so any one panel reads on its own when zoomed; the bottom panel
  adds the season footer.
- The stage ribbon is categorical with a discrete legend overlaid in panel 1's
  top-left (kept clear of the data and the peak callout); there is no
  continuous colourbar, so the continuous-colourbar clause does not apply.
- This is not a field map: the metre-frame / north-arrow clause does not apply.

## Before committing

1. Re-run the extractor and confirm `16 acquisitions, 8 used, 8 recovered`.
2. Confirm the eight `selected_monthly=true` rows still match
   `ndvi_monthly_stats.csv`.
3. Re-render the figure and confirm `16 acquisitions · 230 weather days · 6 callouts`.
4. Inspect the PNG against the root figure gate and record the verdict.
5. Run `./scripts/validate.sh` from the repository root.

## Validation

Keep this directory free of `data/`, tracked binaries, scene caches and
generated runtime payloads.
