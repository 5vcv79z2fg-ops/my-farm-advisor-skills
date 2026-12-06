# Field-season storyline — build guide

How the one-field, one-season figure is put together: what it reads, how the
crop-stage ribbon is dated, which events get called out, and what the reviewer
must check before it is committed.

Read [README.md](README.md) for the result and reproduction command,
[AGENTS.md](AGENTS.md) for the local rules and
[PROVENANCE.md](PROVENANCE.md) for the data lineage.

## 1. What the figure is for

One paddock, one growing season, four stacked panels on one date axis. The
reader should be able to answer, without scrolling or cross-referencing:

1. When did the canopy grow, peak and senesce?
2. What water did it get, and how did the season total accumulate?
3. What temperature extremes did it meet, and when?
4. How much heat did it accumulate, and when did crop stages fall?

Everything else — comparative rankings, multi-year context, soil — belongs in
[field comparison](../eda-field-comparison/SKILL.md), not here.

## 2. Panel contract

| Panel | Encode | Axis |
|---|---|---|
| 1 | Mean NDVI per acquisition, true dates, connected line; p10–p90 ribbon; 5-block Zadoks ribbon inside the axes at the base | NDVI 0–0.75 left |
| 2 | Daily rain bars (primary) + cumulative season rain (secondary) | mm left, mm right |
| 3 | Min–max band, mean line, 30 °C heat reference, 0 °C frost reference | °C left |
| 4 | Cumulative GDD, base 0, from sowing | °C·d left |

Shared x axis: `season_start` → `harvest`, 1 Apr – 16 Nov 2025. All four
panels share the same x limits and each carries its own month labels, so any
single panel stays readable when zoomed on its own. Panel 4 adds the season
footer that ties the figure together.

The five-block Zadoks legend is overlaid in panel 1's empty top-left corner
(canopy there is ~0.11, and the ribbon sits on the base), not in the header.

## 3. Crop stages: provenance-tiered, not GDD-derived

Crop development is driven by vernalisation and photoperiod as much as
temperature, so there is no universal stage-to-GDD table. A GDD-derived ribbon
would be an invented chart dressed as a measured one.

The ribbon therefore uses six boundaries, each carrying a `source`:

| Boundary | Rule | Source | 2025 |
|---|---|---|---|
| Sowing (GS00) | recorded operation | `field_operations.sowing` | 28 May |
| GS30 stem elongation | first acquisition ≥ baseline + 0.10 that keeps rising | `ndvi_inflection` | 17 Jul |
| GS45 booting / meiosis | first acquisition of the canopy-maximum plateau (within 0.01 of max) | `ndvi_inflection` | 15 Sep |
| GS61 anthesis | harvest − 45 d (GRDC: maturity is 40–50 d after flowering) | `grdc_maturity_window` | 2 Oct |
| GS87 hard dough | anthesis + 31 d | `derived` | 2 Nov |
| Harvest (GS92) | recorded operation | `field_operations.harvest` | 16 Nov |

Blocks are half-open: each phase runs from its boundary up to the next.
Boundaries with source `ndvi_inflection` or `derived` are **inferred** and are
drawn as a dashed seam in the ribbon. Observed boundaries get a solid seam, so
a reader can see which edges are facts and which are estimates.

When the grower records real GS30/GS61 dates they go into
`examples/field_operations.csv` as `growth_stage` rows and override the rule.
The override is keyed on the operation name, so nothing else changes.

### Why not the GRDC thermal-time constants

The attached GRDC GrowNote gives 130 °Cd to emergence and 100 °Cd per leaf.
Applied to this season they put 17 July at **2.9 leaves**, against an NDVI of
0.246 and a canopy visibly taking off. The constants under-predict development
here, which is exactly why the ribbon is anchored on observations and landmarks
instead of accumulated heat.

The paper's one duration that does hold is the 40–50 d flowering-to-maturity
window, and that is the single place it sets a boundary.

### Base temperature

The paper specifies **0 °C during vegetative growth and 3 °C in the
reproductive phase**. Panel 4 plots a single base-0 series throughout: a
mid-season base change would put an invisible kink in a cumulative curve and
drop the harvest total from 2,014 to 1,648 °Cd without the reader being able to
see why. Base 0 is stated in the axis label; the piecewise alternative is
recorded here and is a config change, not a rewrite.

## 4. Palette

Light background, charcoal text, muted secondary series, one accent.

| Role | Hex | Notes |
|---|---|---|
| Background | `#FBFAF7` | never pure white |
| Text | `#2B2B2B` | charcoal, 13.6:1 on background |
| Grid / spines | `#E4E1DA` | y-grid only |
| Accent | `#D55E00` | **one event per panel, never two hues** |
| NDVI line / markers | `#1F4E3D` | |
| NDVI p10–p90 | `#9FB8AC` at 35 % | |
| Rain bars | `#4B5D8A` | |
| Cumulative rain | `#3A3A3A` | thin, end value labelled |
| Temperature band | `#D9B382` at 45 % | |
| Temperature mean | `#4A4A4A` | |
| 30 °C reference | `#B23A2E` | dashed |
| 0 °C frost reference | `#6E8CA0` | dotted |
| Cumulative GDD | `#7B5EA7` | |

### Crop-stage fills

Chosen for deuteranope separation, not for tradition. Under deuteranopia green,
red, orange and yellow collapse onto one axis, so lightness is the only reliable
channel; the ramp therefore alternates value. Measured adjacent ΔE2000:
**min 41.9 normal, 33.1 deuteranope**.

| Phase | Zadoks | Hex | L* | Label |
|---|---|---|---|---|
| Vegetative | GS10–29 | `#79A05A` | 61.6 | charcoal 4.7:1 |
| Stem elongation & ear development | GS30–59 | `#8E3323` | 34.5 | white 7.6:1 |
| Meiosis & anthesis | GS45–69 | `#2F6C9E` | 43.9 | white 5.4:1 |
| Grain filling | GS71–89 | `#E8C46A` | 80.6 | charcoal 8.5:1 |
| Ripening → harvest | GS90–99 | `#4E3568` | 27.2 | white 9.9:1 |

The intuitive green→gold phenology ramp was rejected: vegetative green and
grain-fill gold collapse to ΔE 3.2 under deuteranopia. Hue here is decoration;
the text label does the work.

## 5. Events and callouts

Rules live in `src/common.py`. Detection is deterministic; selection is ranked by
severity and capped.

| Event | Rule | Severity | 2025 hits |
|---|---|---|---|
| Heavy rain | ≥ 15 mm between sowing and harvest | depth (mm) | 23 May 27.8, 24 Jun 15.0, 11 Sep 25.6 |
| Dry spell | ≥ 14 consecutive days < 1 mm | length (d) | 1 Apr–21 May (51), 21 Sep–8 Oct (18) |
| Heat | tmax ≥ 30 °C | tmax | 10 days in window |
| Frost | tmin ≤ 0 °C | \|tmin\|, +10 inside the anthesis window | 36 nights |
| NDVI rise | ≥ +0.10 between consecutive acquisitions | ΔNDVI | 20 Jul→4 Aug, 4 Aug→24 Aug |
| NDVI fall | ≤ −0.15 between consecutive acquisitions | ΔNDVI | 18 Sep→15 Oct, 18 Oct→2 Nov |

Budget: **2 callouts per panel, 6 total**, ranked by severity. Without a cap,
panel 3 alone would carry 36 frost nights.

Sowing and harvest get full-height dotted rules because they are structural —
they define the GDD origin and the axis end. They are not callouts and do not
consume budget.

### Captions (hybrid)

Every number in a caption is computed at render time from the tables being
plotted; a caption can therefore never disagree with the chart. The wording
around the numbers is curated per event family. If a threshold changes, the
caption text changes with it.

## 6. Figure contract

- `examples/output/fig01_field_season_dashboard.png`, ~13 × 15 in at 170 dpi.
- Header: title line, identity line, three generated summary lines.
- Stage legend: overlaid in panel 1's top-left corner, on a translucent panel
  background, clear of the data and the peak callout.
- Month labels on every panel; panel 4 carries the season footer.
- Identity line reads `paddock · farm · region · year · crop (variety) · area`.
  `region` is the management zone; there is no sub-field zone layer in the data.
- Callout boxes: rounded, background-coloured, accent edge, thin leader line.
- No annotation may overlap a panel title, another callout, or the ribbon.

## 7. Review gate

Before committing, inspect the rendered PNG against the root figure gate in
`CONTRIBUTING.md` and record the verdict in the commit message:

1. No empty, blank or half-covered panel. Panel 1 is deliberately sparse
   between 1 Apr and 28 May — the caption must say why (pre-sowing, 51-day dry
   spell).
2. Not a field map, so the metre-frame / north-arrow clause does not apply.
3. No rasters, so the masking clause does not apply.
4. Colourbar semantics: no continuous colourbar; the phase ribbon is
   categorical with a discrete legend and per-block labels.
5. Legends and labels legible at README size; every number in the header and
   captions traceable to the committed tables.

## 8. Extending

- New field-year: add the metadata row, the operations rows, regenerate the
  NDVI CSV with `build_ndvi_acquisitions.py`, re-render.
- New crop: add its stage-fill set and any crop-specific thresholds to
  `common.py`; do not fork the renderer.
- Pipeline gains an operations table: point the loader at it. The committed
  `field_operations.csv` is a shim, not the destination.
