# Field-season dashboard

One paddock, one growing season, one aligned figure: canopy NDVI with crop
stages, daily and cumulative rain, temperature extremes, and cumulative GDD on
a shared date axis.

![T5 Tullokan 2025 field-season dashboard](examples/output/fig01_field_season_dashboard.png)

## Assignment 3 at a glance

**Workflow:** `eda-field-season-dashboard` — one paddock, one season, one
aligned figure. It reads the `data-pipeline` weather and NDVI outputs, plus a
committed grower-operations shim (sowing and harvest dates).

**Selected field-year:** T5 Tullokan / Dalkeith (`1153763`), Tullokan farm,
Trungley Hall management zone, 2025, barley (Minotaur), 54.76 ha.

**Inputs** (runtime, read-only; paths relative to
`$DATA_PIPELINE_DATA_ROOT/data-pipeline/`):

| Input | Path |
|---|---|
| Daily weather (SILO 0.05°, farm centroid) | `growers/au-grain-grower/farms/tullokan/derived/tables/weather_daily.csv` |
| Sentinel-2 NDVI rasters | `growers/au-grain-grower/farms/tullokan/fields/1153763/satellite/sentinel/2025/` |
| Scene inventory | `growers/au-grain-grower/farms/tullokan/fields/1153763/satellite/sentinel/manifest.json` |
| Monthly NDVI check table | `growers/au-grain-grower/farms/tullokan/derived/tables/ndvi_monthly_stats.csv` |
| Paddock boundary | `growers/au-grain-grower/farms/tullokan/fields/1153763/boundary/field_boundary.geojson` |
| Committed NDVI extract | `examples/t5_tullokan_2025_ndvi_acquisitions.csv` |
| Committed identity / operations | `examples/field_metadata.csv`, `examples/field_operations.csv` |

**Weather metrics calculated:** daily rain; cumulative rain from 1 April; daily
`tmin` / `tmax` / `tavg`; growing degree days above a 0 °C base accumulated from
sowing; 30 °C heat and 0 °C frost crossings; dry spells (< 1 mm for 14+ days)
and heavy falls (≥ 15 mm). Season totals to harvest are **236 mm** of rain and
**2,014 °C·d**.

**Dashboard image:** `../eda/eda-field-season-dashboard/examples/output/fig01_field_season_dashboard.png`
relative to `my-farm-advisor/data-pipeline/`; in this README it is
[`examples/output/fig01_field_season_dashboard.png`](examples/output/fig01_field_season_dashboard.png),
embedded at the top.

**Rerun:**

```bash
export DATA_PIPELINE_DATA_ROOT=/absolute/path/to/my-farm-advisor-runtime

python src/build_ndvi_acquisitions.py \
  --farm-slug tullokan --field-id 1153763 --year 2025 \
  --out examples/t5_tullokan_2025_ndvi_acquisitions.csv
python src/render_field_season_dashboard.py
```

Expected: `16 acquisitions, 8 used by the monthly stage, 8 recovered`, then
`16 acquisitions · 230 weather days · 6 callouts`.

**Known data limitations:** 16 of the 44 scenes that passed the tile-cloud gate
are on disk (8 used monthly + 8 recovered); gaps are 15–30 days and the line is
never smoothed. Four of the six stage edges are inferred (NDVI landmarks plus
the GRDC 40–50 d flowering-to-maturity window) and drawn dashed. Weather is one
SILO grid point per farm, not an on-paddock station. GDD uses a 0 °C base with
no upper cutoff, so it is an accumulation index, not a crop model. The
operations file is a documented shim until the pipeline has an operations layer.
This view covers one field-year; it does not rank fields or seasons.

## What the figure answers

Read top to bottom on one axis, it answers: when did the canopy grow, peak and
senesce; what water did it get; what extremes did it meet; and how much heat had
accumulated when each stage arrived. Nothing here ranks fields or seasons —
that is [field comparison](../eda-field-comparison/SKILL.md).

| Panel | Encode | Accent event |
|---|---|---|
| 1 | Mean NDVI per acquisition, true dates, p10–p90 ribbon, five-block Zadoks ribbon inside the axes | 15 Sep canopy peak |
| 2 | Daily rain bars, cumulative season rain on the right axis | 11 Sep, 26 mm |
| 3 | Min–max band, mean line, 30 °C heat and 0 °C frost references | 20 Oct, 36.7 °C |
| 4 | Cumulative GDD, base 0 °C, from sowing | harvest total |

Header carries the field identity — **including the management zone** (the
grower's region, `Trungley Hall`) — plus three generated summary lines. Every
panel carries month labels so each one reads on its own when zoomed; the stage
legend overlays panel 1's empty top-left corner, and panel 4's footer ties the
season together.

## Crop stages are dated from observations, not GDD

Crop development depends on vernalisation and photoperiod as much as
temperature, so there is no universal stage-to-GDD table. The ribbon is built
from two recorded operations, one cited duration and two NDVI landmarks:

| Edge | Source | 2025 |
|---|---|---|
| Sowing | recorded | 28 May |
| GS30 stem elongation | NDVI take-off | 17 Jul |
| GS45 booting / meiosis | canopy-maximum plateau | 15 Sep |
| GS61 anthesis | harvest − 45 d (GRDC: maturity 40–50 d after flowering) | 2 Oct |
| GS87 hard dough | anthesis + 31 d | 2 Nov |
| Harvest | recorded | 16 Nov |

Inferred edges are drawn as a dashed seam, so a reader can see which dates are
facts. The GRDC GrowNote's own thermal-time constants (130 °Cd to emergence,
100 °Cd per leaf) put 17 July at 2.9 leaves against an NDVI of 0.246 — they
under-predict this season, which is why the ribbon is not GDD-derived.
[GUIDE.md](GUIDE.md) records the full argument.

## Why per-acquisition, not monthly

The AU NDVI stage keeps one scene per month and discards the other candidate it
downloaded. Every discarded scene already has a clipped NDVI raster on disk, so
the discard is a reporting choice, not a data limit.

For **T5 Tullokan / Dalkeith (`1153763`), 2025, barley (Minotaur), 54.76 ha**:

| | |
|---|---|
| Sentinel-2 L2A acquisitions over the paddock, 1 Apr – 15 Nov 2025 | 57 (5-day grid) |
| Under the 70 % tile-cloud download gate | 44 |
| Downloaded and NDVI-computed on disk | 16 |
| Used by `ndvi_monthly_stats.csv` | 8 |
| **Recovered by this skill** | **8** |

All 16 on-disk scenes are 100 % valid over the paddock, including the 17 July
scene whose *tile* cloud is 49.8 %. Tile cloud is a whole-110 km-tile statistic;
the paddock was clear.

Recovering the eight discards takes the series from eight points with a 45-day
blind spot to sixteen points with gaps of 15–30 days:

```
08 Apr 0.112   11 Apr 0.102   01 May 0.109   31 May 0.128
05 Jun 0.120   27 Jun 0.150   17 Jul 0.246   20 Jul 0.255
04 Aug 0.418   24 Aug 0.626   15 Sep 0.656   18 Sep 0.651
15 Oct 0.429   18 Oct 0.370   02 Nov 0.177   12 Nov 0.141
```

That changes three captions:

- The break runs through **late June** — 0.150 on 27 June, 30 days after sowing.
- The peak is a **plateau, 15–18 September** (0.656 / 0.651).
- The **12 November frost was −0.2 °C**, not −2.0 °C. The coldest nights were
  winter ones (−3.7 °C on 21 June); the frost that lands in the story is
  **−0.3 °C on 18 September**, at the start of the meiosis/anthesis block.

## Reproduce

```bash
export DATA_PIPELINE_DATA_ROOT=/absolute/path/to/my-farm-advisor-runtime

# 1. per-acquisition NDVI from the on-disk scenes
python src/build_ndvi_acquisitions.py \
  --farm-slug tullokan --field-id 1153763 --year 2025 \
  --out examples/t5_tullokan_2025_ndvi_acquisitions.csv

# 2. the figure
python src/render_field_season_dashboard.py
```

Expected: `16 acquisitions, 8 used by the monthly stage, 8 recovered`, then
`16 acquisitions · 230 weather days · 6 callouts`.

## Reconciliation

The eight rows flagged `selected_monthly=true` reproduce
`tullokan/derived/tables/ndvi_monthly_stats.csv` exactly — median, p10, p90,
`n_px`, `valid_fraction` and `masked_fraction` all match (differences are
limited to the four-decimal CSV rounding). The extractor uses the same polygon
rasterisation and the same masked-array handling as
`data-pipeline/src/scripts/au/build_au_ndvi.py`; if that drifts, the
reconciliation check fails.

## Guardrails

- Read-only against the runtime tree: scripts write only to `--out`.
- Never commit a raster, a scene, or a weather file. Only the derived CSVs and
  the rendered figure.
- Never describe the series as monthly, and never smooth across the gaps.
- The tile-cloud gate is a selection step; report `16 of 44` rather than
  presenting sixteen points as the full record.
- Never date crop stages from a GDD table. Use the provenance edges, and let a
  recorded growth-stage date override an inferred one.
