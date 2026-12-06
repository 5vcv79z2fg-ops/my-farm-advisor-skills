---
name: eda-field-season-dashboard
description: >
  One-field, one-season reading of an Australian grain paddock: per-acquisition
  Sentinel-2 NDVI plus daily SILO weather on a shared date axis, so an
  agronomist can see how rainfall, temperature extremes and growing degree days
  line up with canopy green-up, peak and senescence. Use when the question is
  what happened in a single field-year, not how fields compare.
---

# Field-season dashboard

A focused alternative to the multi-field comparison workflow: pick **one
paddock and one growing season**, then read the season from a single aligned
figure rather than a report.

This subskill currently ships the **data layer** — a per-acquisition NDVI
series recovered from NDVI rasters the monthly pipeline stage already holds on
disk. Panel layout, annotations and caption rules are the next step.

## When to load

Load this subskill when the task is:

- Reading one paddock's season: green-up, peak, senescence, and what weather
  drove each phase.
- Building a figure that must align NDVI, rainfall, temperature and cumulative
  GDD on one date axis.
- Asking why the monthly NDVI series looks coarser than the satellite's actual
  revisit — the acquisition extractor answers it.

Do not use it to rank fields or seasons against each other; that is
[eda-field-comparison](../eda-field-comparison/SKILL.md).

## Start here

| File | Why |
|---|---|
| [README.md](README.md) | the 16-vs-8 finding, reproduction command, guardrails |
| [PROVENANCE.md](PROVENANCE.md) | data sources and the read-only runtime contract |
| [AGENTS.md](AGENTS.md) | local rules for touching the runtime tree |
| [src/build_ndvi_acquisitions.py](src/build_ndvi_acquisitions.py) | per-acquisition NDVI extractor |
| [examples/t5_tullokan_2025_ndvi_acquisitions.csv](examples/t5_tullokan_2025_ndvi_acquisitions.csv) | the prototyped field-year |

## Pipeline order

```bash
export DATA_PIPELINE_DATA_ROOT=/absolute/path/to/my-farm-advisor-runtime

python src/build_ndvi_acquisitions.py \
  --farm-slug tullokan --field-id 1153763 --year 2025 \
  --out examples/t5_tullokan_2025_ndvi_acquisitions.csv
```

The script reads the field's Sentinel manifest, the on-disk NDVI rasters and
the farm's `ndvi_monthly_stats.csv`. It writes nothing into the runtime tree.

## Guardrails

- Read-only against the runtime: never rewrite, move or delete a raster.
- Reuse `build_au_ndvi.py`'s mask and masking rules so the monthly subset
  reconciles with `ndvi_monthly_stats.csv`; a drift here is a bug.
- Plot acquisitions at their true dates. Do not draw a smooth line over
  uneven sampling, and never call the result "monthly".
- State how many acquisitions exist and how many are shown. A cloud gate is a
  selection step and must be visible to the reader.
