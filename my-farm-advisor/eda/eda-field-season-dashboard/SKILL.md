---
name: eda-field-season-dashboard
description: >
  One-field, one-season storyline figure for an Australian grain paddock: mean
  NDVI per acquisition on a shared date axis with a Zadoks crop-stage ribbon,
  daily and cumulative rain, temperature extremes, and cumulative GDD, with
  detected events called out. Use when the question is what happened in a
  single field-year, not how fields compare.
---

# Field-season dashboard

A focused alternative to the multi-field comparison workflow: pick **one
paddock and one growing season**, then read the season from a single aligned
figure rather than a report.

![Field-season dashboard](examples/output/fig01_field_season_dashboard.png)

## When to load

Load this subskill when the task is:

- Reading one paddock's season: green-up, peak, senescence, and what weather
  drove each phase.
- Building or changing a figure that must align NDVI, rainfall, temperature and
  cumulative GDD on one date axis.
- Asking why the monthly NDVI series looks coarser than the satellite's actual
  revisit — the acquisition extractor answers it.
- Dating crop stages for one paddock without inventing a GDD chart.

Do not use it to rank fields or seasons against each other; that is
[eda-field-comparison](../eda-field-comparison/SKILL.md).

## Start here

| File | Why |
|---|---|
| [GUIDE.md](GUIDE.md) | panel contract, stage provenance, palette, event rules, review gate |
| [README.md](README.md) | the 16-vs-8 finding, reproduction, reconciliation |
| [PROVENANCE.md](PROVENANCE.md) | data sources and the read-only runtime contract |
| [AGENTS.md](AGENTS.md) | local rules for touching the runtime tree |
| [src/build_ndvi_acquisitions.py](src/build_ndvi_acquisitions.py) | per-acquisition NDVI extractor |
| [src/render_field_season_dashboard.py](src/render_field_season_dashboard.py) | the four-panel figure |
| [src/common.py](src/common.py) | palette, stage rules, event thresholds, callout budget |
| [examples/t5_tullokan_2025_ndvi_acquisitions.csv](examples/t5_tullokan_2025_ndvi_acquisitions.csv) | the prototyped field-year |

## Pipeline order

```bash
export DATA_PIPELINE_DATA_ROOT=/absolute/path/to/my-farm-advisor-runtime

python src/build_ndvi_acquisitions.py \
  --farm-slug tullokan --field-id 1153763 --year 2025 \
  --out examples/t5_tullokan_2025_ndvi_acquisitions.csv

python src/render_field_season_dashboard.py
```

Both scripts read the runtime tree and write only where told. The figure lands
in `examples/output/` by default.

## Guardrails

- Read-only against the runtime: never rewrite, move or delete a raster.
- Reuse `build_au_ndvi.py`'s mask and masking rules so the monthly subset
  reconciles with `ndvi_monthly_stats.csv`; a drift here is a bug.
- Plot acquisitions at their true dates. Do not draw a smooth line over uneven
  sampling, and never call the result "monthly".
- Never date crop stages from a GDD table. Development is driven by
  vernalisation and photoperiod too; use the provenance edges in `GUIDE.md` and
  let a recorded growth-stage date override an inferred one.
- One accent colour per panel, at most two callouts per panel. The budget is in
  `src/common.py` and the renderer enforces it.
- Re-run the vision gate in `CONTRIBUTING.md` after any renderer or palette
  change, and record the verdict in the commit message.
