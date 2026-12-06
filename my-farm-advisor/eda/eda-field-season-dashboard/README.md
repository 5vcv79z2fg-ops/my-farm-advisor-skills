# Field-season dashboard

One paddock, one growing season, one aligned figure. This subskill exists to
answer a narrow question — *what seasonal weather and vegetation pattern shows
up for this field-year, and how quickly can an advisor read it?* — without
producing another multi-field report.

## Current scope

The data layer is implemented: a **per-acquisition NDVI series** for a single
field-year. The dashboard figure (aligned NDVI / precipitation / temperature /
cumulative GDD panels with annotations) is the next step and is not built here
yet.

## Why per-acquisition, not monthly

The AU NDVI stage keeps one scene per month and discards the other candidate it
downloaded. Every one of those discarded scenes already has a clipped NDVI
raster on disk, so the discard is a reporting choice, not a data limit.

For **T5 Tullokan / Dalkeith (`1153763`), 2025, barley (Minotaur), 54.76 ha**:

| | |
|---|---|
| Sentinel-2 L2A acquisitions over the paddock, 1 Apr – 15 Nov 2025 | 57 (5-day grid) |
| Under the 70 % tile-cloud download gate | 44 |
| Downloaded and NDVI-computed on disk | 16 |
| Used by `ndvi_monthly_stats.csv` | 8 |
| **Recovered by this script** | **8** |

All 16 on-disk scenes are **100 % valid over the paddock**, including the
17 July scene whose *tile* cloud is 49.8 %. Tile cloud is a whole-110 km-tile
statistic; the paddock was clear.

Recovering the eight discards takes the series from eight points with a 45-day
blind spot to sixteen points with gaps of 15–30 days:

```
08 Apr 0.112   11 Apr 0.102   01 May 0.109   31 May 0.128
05 Jun 0.120   27 Jun 0.150   17 Jul 0.246   20 Jul 0.255
04 Aug 0.418   24 Aug 0.626   15 Sep 0.656   18 Sep 0.651
15 Oct 0.429   18 Oct 0.370   02 Nov 0.177   12 Nov 0.141
```

That changes three captions:

- The break runs through **late June**, not "sometime before 20 July" — 0.150
  on 27 June, three days after a 15 mm rain.
- The peak is a **plateau, 15–18 September** (0.656 / 0.651), not one scene.
- The **12 November frost (−2.0 °C)** landed on a crop already at 0.141, so the
  honest reading is "frost met a finished crop", not "frost ended the season".

## Reproduce

```bash
export DATA_PIPELINE_DATA_ROOT=/absolute/path/to/my-farm-advisor-runtime

python src/build_ndvi_acquisitions.py \
  --farm-slug tullokan --field-id 1153763 --year 2025 \
  --out examples/t5_tullokan_2025_ndvi_acquisitions.csv
```

Expected output: `16 acquisitions, 8 used by the monthly stage, 8 recovered`.

## Reconciliation

The eight rows flagged `selected_monthly=true` reproduce
`tullokan/derived/tables/ndvi_monthly_stats.csv` exactly — median, p10, p90,
`n_px`, `valid_fraction` and `masked_fraction` all match (differences are
limited to the four-decimal CSV rounding). The extractor uses the same polygon
rasterisation and the same masked-array handling as
`data-pipeline/src/scripts/au/build_au_ndvi.py`; if that drifts, the
reconciliation check fails.

## Guardrails

- Read-only against the runtime tree: the script writes only to `--out`.
- Never commit a raster, a scene, or a weather file. Only the derived CSV.
- Never describe the series as monthly, and never smooth across the gaps.
- The tile-cloud gate is a selection step; report `16 of 44` rather than
  presenting sixteen points as the full record.
