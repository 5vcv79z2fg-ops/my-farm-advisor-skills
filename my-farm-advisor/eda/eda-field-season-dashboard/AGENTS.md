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

## Reporting rules

- Plot acquisitions at their true dates; never smooth across uneven sampling.
- Never label the series "monthly". It is per acquisition.
- Report the selection honestly: acquisitions available, acquisitions under the
  cloud gate, acquisitions shown.
- Tile-level `eo:cloud_cover` is not paddock contamination. Check
  `valid_fraction` before discarding a scene, and never rank paddocks by tile
  cloud or by pixel count.

## Before committing

1. Re-run the extractor and confirm `16 acquisitions, 8 used, 8 recovered`.
2. Confirm the eight `selected_monthly=true` rows still match
   `ndvi_monthly_stats.csv`.
3. Run `./scripts/validate.sh` from the repository root.

## Validation

Keep this directory free of `data/`, tracked binaries, scene caches and
generated runtime payloads.
