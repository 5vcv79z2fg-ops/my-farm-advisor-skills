# Supplementary Dashboard Information

## 1. Purpose and intended audience

The Row Crop Intelligence Dashboard is an offline, interactive decision-support
and exploratory tool for Australian grain growers, farm managers, agronomists
and reviewers. It brings together authoritative farm records, paddock history
and geometry, satellite vegetation observations, farm-level weather context,
soil-depth screening information and terrain screening information in five
linked views. Its purpose is to help users ask better questions about their
farming operation and to identify where further field investigation may be
useful; it is not a prescription system and does not rank farms, crops or
paddocks.

The dashboard is designed for use on a normal desktop or mobile browser without
an internet connection. All charts, maps, tables and explanatory text are
contained in the delivered HTML files. A sticky farm and season selector lets
users move between an all-farms view and each of the six participating farms
while keeping the selected scope consistent across the five sections.

The dashboard is deliberately cautious about interpretation. It reports what
the available records show, retains gaps and insufficient observations visibly,
and separates descriptive evidence from any claim about performance, causation
or optimal management.

## 2. Agricultural questions investigated

The overarching integrated farm intelligence research question is: **how can
recorded cropping history, paddock geometry, in-season satellite vegetation
observations, farm-level seasonal climate and mapped soil and terrain context be
brought together to help a grower identify which paddocks, seasons and
management questions warrant closer field investigation, without overstating
what each dataset can show?**

The dashboard is organised around practical questions that a grower or adviser
might explore before deciding what to inspect in the paddock:

- What crops have been grown on each farm and paddock across recent seasons,
  and how has the recorded cropping area changed?
- Which paddock sequences are supported by consistent paddock identity and
  geometry from one season to the next, and where has the crop changed?
- How has vegetation greenness developed within individual paddocks across
  actual satellite acquisition dates, and where are observations missing or
  insufficient?
- How variable is vegetation greenness within each paddock at a given stage of
  the growing season, and in which paddocks or 60-day windows should that
  variability be investigated further?
- What were the farm-level growing-season rainfall, temperature and heat
  conditions alongside the paddock vegetation record?
- What broad soil and terrain context is available for the current mapped
  fields, and what are the limits of that screening information?
- Which observations, data gaps or patterns are worth discussing with an
  agronomist or checking with field sampling and operational records?

These questions are exploratory. The dashboard does not contain yield,
input-use, financial or observed crop-stage records, so it cannot answer
questions about profitability, yield gaps or optimal inputs.

## 3. Integrated farmer records and public datasets

The dashboard integrates a small number of authoritative local records with
publicly available environmental datasets. Every input remains traceable to its
source, and the original files are not altered.

### Farm and paddock records

The farming record is based on a grower-supplied workbook containing crop,
variety and sowing-date records for six farms: Brentwood, Caroleese, Kanoona,
Rio, Tullokan / Dalkeith and Woodlands. Farm management periods differ:
Brentwood contributes records from 2024, Woodlands from 2025, Rio through 2025,
and the remaining farms across 2022–2026. The workbook yields **164 managed
field-year records** with a cumulative managed field-year area of **11,669.9 ha**.
That figure is the sum of recorded paddock areas across managed field-years over
the five seasons; it is **not** the physical area of the farming operation.
These records comprise 149 sown-crop field-years and 15 pasture field-years
(10 established pasture and five sown pasture).

Paddock boundaries are taken from historical boundary sources for 2022–2024 and
the current merged farm boundaries for 2025–2026. Areas are measured from
geometry in an equal-area projection (EPSG:3577) rather than copied from text
attributes.
Where historical paddocks were later merged, the records are reconciled so that
land is counted once and historical split-child identities are not falsely
treated as continuous paddocks. Kanoona provides the main example of this
history: its separate historical paddock parts were merged into 16 current
fields, and 18 historical split-child rows are excluded from rotation-transition
counts where their identity cannot be followed across the boundary change.

### Satellite vegetation observations

Per-acquisition Sentinel-2 NDVI observations are extracted from existing
project satellite rasters for each managed field-year. NDVI is a vegetation
greenness index derived from red and near-infrared reflectance. Observations
are retained on their actual acquisition dates, with pixel-validity and quality
information, and are never interpolated across dates.

Across the 164 managed field-years there are **2,611 acquisition records**:
**2,453 meet the base quality rules** (`valid_fraction >= 0.50` and at least
250 valid pixels), and **2,422 meet the additional HVVI eligibility rule** of
spatial mean NDVI `>= 0.10`. The remaining 31 base-valid low-green observations
stay in the calendar NDVI record but are not used to calculate HVVI. HVVI
summaries additionally require **at least three eligible acquisitions** in a
field-year-window; windows with one or two are flagged insufficient and windows
with none are flagged as having no observations.

### Weather and climate context

Farm-level daily weather comes from the SILO (Scientific Information for Land
Owners) service for one 0.05-degree grid location per farm, covering daily
rainfall, maximum temperature, minimum temperature and derived mean temperature
and growing degree days. The climate tables summarise both growing seasons
(1 April–30 November) and calendar years for 2022–2026. The approved additive
weather refresh appends only new dates from 1 to 20 December 2026 after
preserving the base history through 30 November 2026. A later weather download
contained 718 historical value changes; these revisions were quarantined and
not applied to the analysis.

**Source-code limitation.** The staged SILO refresh response flagged maximum
temperature (`tmax`) with SILO source code **75** ("interpolated from long-term
averages of daily observations") on **20 December 2026** for all six farm
locations (six farm-day rows). The raw delivered values are preserved
unadjusted, and the limitation propagates into derived mean temperature
`tavg_c = (tmax_c + tmin_c) / 2` and growing degree days
`gdd_base_0 = max(0, tavg_c)` for that date, and therefore into the December
2026 monthly temperature/GDD summary row for each farm (six farm-day rows in
each derived series). The same response also carried source-code 75 on
`evap_pan` and code 25 on `radiation` on that date; those variables are not
monthly climate metric variables. The flag is disclosed alongside the values
and does not represent observed daily maximum temperature for that date.

Climate data are farm-level SILO grid context. They are not paddock
measurements and do not contain a long-term historical baseline from which to
calculate anomalies or percentiles.

### Soil and terrain context

Soil screening context uses SLGA/ASF raster soil-property summaries at
approximately 90 m grid resolution for the 33 current mapped fields. Seven
properties are summarised across five source depth intervals (0–5, 5–15,
15–30, 30–60 and 60–100 cm), giving 1,155 field–property–depth rows. The
properties are bulk density, organic carbon, cation exchange capacity, clay,
pH in calcium chloride, sand and silt. Paddock statistics summarise raster
pixels intersecting the current audited field geometry; farm summaries displayed
in the dashboard are **unweighted means of paddock estimates**, with paddock
count, median and range, and are never area-weighted. These rasters are
screening context, not ANSIS site soil profiles, and are not a substitute for
field sampling. **Mapped soil organic carbon is a soil intelligence and
sustainability indicator** relevant to soil condition and carbon context, but
it remains a coarse raster screening estimate with `decision_grade=false` and
must not be treated as measured site soil carbon or used alone for management
decisions. HVVI is not a soil health indicator.

Terrain context uses the Copernicus GLO-30 Public Digital Surface Model (DSM)
fallback at 30 m resolution for the same 33 current fields, with the source
acquisition date recorded as **1 January 2011** (not a recent or field-survey
date). Elevation and slope summaries are retained as screening context only.
A DSM may include vegetation and structures, so it is not a bare-earth digital
terrain model; all 33 fields carry DSM-fallback, coarse-coverage, conditioning
and hydrology-proxy warnings, conditioning status is
`skipped_backend_unavailable`, and the terrain information has not been
conditioned for hydrological interpretation and is not decision-grade.

### Integration and traceability

Validated analytical tables are read consistently by the dashboard, and every
displayed metric, label and geometry is derived from those tables rather than
recomputed from raw imagery in the browser. The dashboard reports its coverage
explicitly, including which farms have records in each season: four farms in
2022, four in 2023, five in 2024, six in 2025 and five in 2026. Rio has managed
crop records through 2025 and remains available as climate context in 2026,
which is explained in the interface rather than silently omitted.

**Final interface vs underlying analytical foundation.** The final accepted
farmer-facing dashboard renders the five sections and controls described in
Section 4. The embedded payload and internal core also retain validated
analytical outputs that are not all displayed in the farmer-facing interface:
rotation-transition summaries (used only where an insight card is supported),
exploratory HVVI–environment association tables, crop-by-window descriptive
rows, established-pasture calendar-window HVVI summaries, soil/terrain context
records and restricted structured client-side query functions. There is no
rendered query form, no standalone rotation-transition table/chart, no rendered
exploratory-association chart, no pasture-analysis panel and no terrain chart in
the final interface. Those retained outputs support audit, deterministic
insights and reuse; they do not imply additional visible dashboard features.

## 4. The five dashboard sections and their interactions

### 4.1 Your farm at a glance

This section introduces the selected farm and season. Four headline indicators
summarise managed area, active farms, paddocks and crop types (excluding
pasture). Supporting displays include a crop-mix donut excluding historical
pasture, a stacked annual crop-area chart and crop-coloured farm maps.

Users can select a farm or season from the sticky header and see all sections
update together. On desktop, farm maps are shown as several readable map cards;
on mobile, a single-map selector is used. Hovering or tapping a paddock reveals
its details. Farms without a record in the selected season are identified
explicitly, and headline areas are rounded for readability with exact values
available in secondary detail.

### 4.2 Crop history

The Crop history section presents the recorded cropping sequence. A crop-area
chart shows area by season in hectares or percentage (including managed
pasture), and a colour-coded rotation timeline lets users toggle crops in the
legend and reset the view; a boundary-change symbol marks paddocks whose mapped
boundary changed from the previous season. A historical sowing-calendar dot plot
shows recorded sowing dates by crop and variety, and an expandable, searchable
paddock records table lists the underlying records. The final farmer-facing
section does **not** render a standalone rotation-transition table or chart.
Supported rotation-transition summaries remain in the underlying analytical
payload and are used in Farm Insights only when an evidence-supported card is
produced; they are calculated only where the same farm, paddock identity, field
identifier and resolved geometry continue between consecutive seasons, with
Kanoona historical split-child records excluded.

### 4.3 Crop development

The Crop development section focuses first on vegetation development (NDVI)
for a selected farm, season, crop and up to three compatible paddocks. Traces
use actual satellite acquisition dates and are separated by a break wherever
the interval exceeds 30 days or an observation is excluded by quality rules.
Missing dates are not interpolated or bridged.

Within-paddock variability (HVVI) is displayed separately for three 60-day
days-after-sowing windows: 0–59, 60–119 and 120–179 days. Each window includes a
per-farm paddock map panel, a neutral alphabetical dot plot with quartile range
bars, an availability statement and a paddock table. Missing or insufficient
paddocks remain visible and are never zero-filled. In the final interface,
HVVI values are presented side by side for the selected farm, season, crop and
window; there is no rendered pairwise difference panel or structured query form.
The underlying core retains deterministic descriptive comparison logic (never
statistically tested, and blocked for missing/insufficient paddocks), but it is
not exposed as a farmer-facing control. Established pasture analysis is not
shown in this farmer-facing crop-development view; pasture remains semantically
separate from crop HVVI.

### 4.4 Climate and landscape

The Climate & landscape section combines seasonal weather summaries, a
field-season visualisation and soil/terrain context. Seasonal controls allow
users to inspect growing-season or calendar-year rainfall, monthly rainfall,
monthly temperature and growing degree days. Partial periods are labelled
explicitly: December 2026 covers 1–20 December, and the 2026 calendar year is
labelled as year-to-date to 20 December 2026. Cross-farm selections are shown as
separate farm values and are never summed or averaged into a single rainfall or
heat figure.

The **field-season weather and vegetation** visualisation is the integrated
hero described in Section 5. Below it, soil-depth profiles allow users to select
a soil property and view discrete source-depth estimates for a paddock and an
explicitly unweighted average of paddock estimates for the selected farm. The
interface shows paddock resolution, pixel support, coverage and
explicit not-decision-grade limitations, and provides mapped 0–30 cm paddock
soil estimates on per-farm map panels. Terrain context is retained in the
payload/provenance as screening-only context with its DSM-fallback,
coarse-coverage, acquisition-date and unconditioned warnings; the final
interface does not render a terrain chart or hillshade and includes a screening
caveat in the soil/terrain subsection. No satellite pixel rasters are displayed,
and no soil estimates are attributed to historical or split-child geometries.

### 4.5 Farm insights

The Farm insights section presents deterministic, evidence-linked cards for the
selected farm and season. A prominent feature insight is supported by up to four
additional cards. Each card offers a plain-language headline, a key figure or
small chart, an observed pattern, a practical prompt for further investigation
and a link to the relevant section. The insights library contains nine thematic
templates, but only evidence-supported insights are shown; no filler is added
when a theme is unsupported, and an empty-scope callout explains when no
insight is available.

The section is descriptive and non-prescriptive. It does not use a live large
language model, external API or network AI service, and its cards do not
provide yield, profit, crop-health or fertiliser recommendations. Deterministic
structured client-side query functions and build-time narrative records remain
in the underlying core/payload for audit and reuse, but the final farmer-facing
interface does not render a query form or a separate narrative list; the
evidence-linked cards are the visible output.

## 5. NDVI, HVVI and the integrated field-season visualisation

### 5.1 NDVI

NDVI measures relative vegetation greenness using red and near-infrared
reflectance. Higher values generally indicate greener or denser vegetation, but
NDVI is affected by soil background, crop type and variety, sowing date,
moisture, nutrition, pests, weeds and atmospheric or cloud effects. It is
therefore an observation of vegetation condition, not a direct measure of
yield or crop health.

The dashboard plots NDVI against actual acquisition dates for individual
paddocks. This makes the timing of green-up, variation between paddocks and the
presence of observation gaps visible without suggesting that missing dates
have been filled. Because paddocks can differ in crop, sowing date and
acquisition schedule, the dashboard does not pool heterogeneous series into an
inferred common peak or decline.

### 5.2 HVVI

HVVI is a within-paddock spatial variability measure. For each eligible
acquisition it is the coefficient of variation of valid NDVI pixels within the
paddock, expressed as a percentage:

`spatial CV (%) = (spatial standard deviation / spatial mean NDVI) × 100`

Higher HVVI means greater relative variation in vegetation greenness inside the
paddock on that date. It does not measure variation through time, and it is not
a crop performance, soil health or quality score. A highly variable paddock may
reflect genuine differences in soil, drainage, establishment, pests, weeds or
management, or it may reflect observation effects; the dashboard treats it as a
prompt for exploration rather than a conclusion.

HVVI is summarised for sown crops in three 60-day days-after-sowing windows:
0–59, 60–119 and 120–179 days. Per-acquisition eligibility requires valid pixel
fraction `>= 0.50`, at least 250 valid pixels, and spatial mean NDVI `>= 0.10`
(2,453 of 2,611 acquisitions are base-valid and 2,422 are HVVI-eligible; 31
base-valid low-green observations are retained only in calendar NDVI). At least
three eligible observations are required in a field-year-window before a summary
is computed; windows with one or two observations are flagged as insufficient,
and windows with none are flagged as having no observations (388 computed, 55
insufficient, 4 no observations out of 447 field-year-window rows). Median and
interquartile range are the primary summary, with mean and standard deviation
supplementary. No HVVI is calculated at 180 days or more after sowing. All
pasture is excluded from crop HVVI. Established pasture has a separate,
non-ranked April–November calendar-window spatial HVVI computed from the
existing validated tables (10 field-years, 152 observations); sown pasture
remains calendar NDVI context only, and no monthly pasture HVVI is calculated.
The final farmer-facing Crop development section renders crop HVVI only and
does not render a pasture-analysis panel; established-pasture summaries remain
in the underlying analytical foundation for audit/reuse and are not compared or
ranked against crop DAS HVVI.

### 5.3 Integrated field-season visualisation

The field-season visualisation brings paddock and farm-level information onto
one shared calendar axis in four linked panels:

1. **Paddock NDVI** on actual acquisition dates, with an optional 10th–90th
   percentile band and explicit breaks for gaps longer than 30 days and for
   excluded observations.
2. **Daily rainfall** as bars, with **cumulative rainfall** on a secondary right
   axis.
3. **Daily temperature range and mean**, with 30 °C and 0 °C reference lines.
4. **Cumulative heat** as growing degree days (base 0 °C) calculated from the
   recorded sowing date, with days-after-sowing context in the hover details.

Up to six threshold-based descriptive event callouts can be shown across six
families: NDVI rise, NDVI fall, low rainfall, heavy rainfall, heat and frost.
The callouts indicate co-occurring conditions for interpretation; they do not
infer a crop growth stage, use a crop-stage model, imply causation or prescribe
an action. The visualisation is accompanied by explicit notes when the daily
weather record is partial or when days-after-sowing context ends at the latest
available observation or weather date.

## 6. What the data show: supported agricultural findings

The following findings are descriptive summaries of the validated records. They
describe the available dataset and should be read with the limitations in
Section 8.

### 6.1 Cropping mix and farm coverage

Across the 164 managed field-years, wheat and canola dominate the recorded
cropping program. Wheat accounts for 73 field-years, canola for 59, barley for
7, narrow leaf lupin for 7, faba bean for 3 and pasture for 15 field-years.
Farm coverage is not constant across seasons: the all-farms view covers 4
farms in 2022, 4 in 2023, 5 in 2024, 6 in 2025 and 5 in 2026. Seasonal crop
composition is therefore shown within each season rather than presented as a
single constant-farm trend. In 2026, the five farms with crop records are
Brentwood, Caroleese, Kanoona, Tullokan / Dalkeith and Woodlands; Rio's managed
record ends in 2025.

### 6.2 Recorded rotation sequences

The underlying analytical records contain 113 supported consecutive-season
transitions that meet the physical continuity rule: 17 remain in the same crop
and 96 record a crop change. The most frequent recorded sequences are canola to
wheat (40), wheat to canola (30), wheat to wheat (9), wheat to barley (7),
narrow leaf lupin to canola (6), pasture to pasture (6) and pasture to canola
(5). These are counts of recorded sequences only, calculated where farm,
paddock identity, field identifier and resolved geometry continue between
consecutive seasons (Kanoona historical split-child keys excluded). They do not
demonstrate that a rotation was planned or agronomically optimal, and the final
farmer-facing Crop history view does not render a standalone transition table
or chart; transition summaries are used only where a supported Farm Insights
card references them.

### 6.3 Vegetation development and within-paddock variability

NDVI records cover 164 field-years with 2,453 base-valid observations across
2,611 acquisition records (2,422 HVVI-eligible). Individual paddock series allow
users to examine greenness through the observed season, while retaining the
gaps and quality flags in the display.

For HVVI, 447 field-year × 60-day window rows were assessed. Of these, 388
(86.8%) had sufficient eligible observations to compute a spatial CV summary,
55 had insufficient observations (one or two) and 4 had no observations. Across
the computed rows, field-year-window median spatial CV values span 2.6% to
43.4%, with an overall median of 12.0%. The medians of the computed
field-year-window medians by window were 18.0% in 0–59 days after sowing (121
computed of 149 rows), 10.8% in 60–119 days (140 of 149) and 8.8% in 120–179
days (127 of 149). This indicates that within-paddock spatial variability was
generally greater in the earlier window among the computed subset.

These window medians should be read with coverage and composition caveats:
the three windows have different numbers of computed rows (121, 140 and 127)
and different crop mixes (for example, 47, 57 and 54 computed canola rows and
59, 69 and 58 computed wheat rows for 0–59, 60–119 and 120–179 days
respectively), and individual paddocks can show non-monotonic patterns. The
difference is therefore **not** evidence of a longitudinal improvement in
individual paddocks or of better performance in later windows; it is a
descriptive summary of different eligible subsets. The early-window variability
is relevant to establishment investigations because heterogeneous greenness
soon after sowing can prompt checks of establishment, soil variation, drainage,
weeds or machinery effects, while acknowledging that it may also reflect
observation effects and does not itself diagnose a cause.

Two verified named paddock-season examples illustrate practical use:

- **Kanoona · Back of Stewarts · 2025 wheat (variety Illabo, sown 2025-04-16,
  13.8 ha):** HVVI was computed for all three windows: 27.7% in 0–59 days (3
  eligible observations, 2025-05-01 to 2025-06-05), 13.1% in 60–119 days (3
  observations, 2025-06-27 to 2025-07-24) and 8.8% in 120–179 days (5
  observations, 2025-08-14 to 2025-10-10). This paddock also illustrates
  rotation and soil context: its recorded sequence is 2024 canola → 2025 wheat
  → 2026 canola, and its mapped 0–30 cm organic carbon estimate is about 1.04%
  (0–5 cm about 2.01%), which is a screening estimate rather than a field
  sample and does not make HVVI a soil-health score.
- **Brentwood · Brentwood North · 2025 wheat (variety RockStar, sown
  2025-05-20, 170.8 ha):** HVVI was 16.6% in 0–59 days (4 observations), 11.5%
  in 60–119 days (4 observations) and 16.3% in 120–179 days (5 observations) —
  a non-monotonic pattern. In 2026 canola on the same paddock, the 0–59 day
  window had only one eligible observation and was flagged insufficient (no
  HVVI value), showing why missing/insufficient windows stay visible and why
  window medians must not be read as individual-paddock trends. Its mapped
  0–30 cm organic carbon estimate is about 0.95% (0–5 cm about 1.59%).

Both examples are descriptive. Higher or lower HVVI is not a performance,
quality or soil-health rating, and mapped soil carbon is screening context for
soil investigation and sustainability discussion, not a measured site value.

Established pasture has separate April–November calendar-window spatial HVVI
context for 10 field-years and 152 observations in the underlying analytical
outputs; it is not ranked against crop HVVI and is not rendered as a
farmer-facing pasture panel in the final interface.

### 6.4 Seasonal weather context

Across the six farm locations, 30 complete growing-season records (1 April–30
November, 2022–2026) show growing-season rainfall from 227.2 mm to 750.4 mm and
growing degree days (base 0 °C) from 2,823.15 to 3,543.15 °C-days. For the 2026
growing season, farm-level rainfall across the six climate locations ranges
from 337.1 mm to 442.1 mm and growing degree days from 3,093.0 to 3,543.15
°C-days. Because there is no long-term baseline in these inputs, the dashboard
describes these values as context and does not label them as above or below
normal.

The 2026 calendar-year summaries are partial to 20 December 2026 (354 of 365
days) and are labelled accordingly. Rio's 2025 growing season is available as
climate context (237.7 mm rainfall and 3,341.3 °C-days), while its 2026 crop
record is outside management scope.

### 6.5 Soil and terrain screening context

Soil screening profiles are available for 33 current fields (7 properties × 5
depths; 1,155 field–property–depth rows; approximately 90 m raster grid
resolved to current audited field geometry). Across those mapped fields, the
depth summaries show a consistent vertical pattern: mean organic carbon
decreases from 1.82% at 0–5 cm through 1.14% at 5–15 cm, 0.55% at 15–30 cm,
0.35% at 30–60 cm to 0.26% at 60–100 cm; clay increases from 17.7% to 40.3%;
pH (1:5 CaCl2) increases from 5.17 to 6.42; and bulk density increases from 1.38
to 1.54 g/cm³. These are coarse raster screening estimates aggregated to
paddocks (paddock mean, with farm displays using an unweighted mean of paddock
estimates), not site-sampled soil profiles, and they should be checked against
field sampling before any soil-management decision. **Mapped soil organic
carbon is the principal soil-condition/sustainability indicator** in the
dashboard, useful for screening where soil carbon and other properties warrant
sampling; it is not decision-grade and does not make HVVI a soil-health metric.

Terrain context covers the same 33 fields from the Copernicus GLO-30 DSM
fallback at 30 m, with recorded acquisition date **1 January 2011**. Mapped
field minimum elevations range from about 229.7 m to 396.4 m and maximum
elevations to about 441.8 m; median slopes across fields range from 0.5% to
10.8%. All 33 fields carry DSM-fallback, coarse-coverage, conditioning and
hydrology-proxy warnings (`dem_conditioning_status=skipped_backend_unavailable`,
`decision_grade=false`), and the terrain information is not decision-grade for
drainage, hydrology or erosion. The final farmer-facing climate/landscape
section renders soil depth profiles and mapped 0–30 cm soil estimates (with a
screening caveat) but does not render a terrain chart or hillshade; terrain
records remain in the payload/provenance.

### 6.6 Exploratory relationships and data gaps

The underlying validated tables retain descriptive crop-by-window summaries
(`hvvi_by_crop_descriptive.csv`, 15 rows) and exploratory associations between
HVVI and climate, soil and terrain variables
(`exploratory_hvvi_environment_associations.csv`, 24 rows) with sample sizes
shown. They are provided for follow-up exploration only and are **not rendered
as charts, tables or panels in the final farmer-facing interface**; the final
interface also has no rendered structured-query form. No inferential test,
ranking or causal claim is made, and sparse crops (barley, narrow leaf lupin
and faba bean each have fewer than 10 field-years) are flagged and not ranked.

Data gaps are material to interpretation. Of 2,611 Sentinel-2 acquisition rows,
158 do not meet the base quality rules; of 447 HVVI window rows, 59 are not
computed; and six 2026 calendar-year climate rows are partial to 20 December.
Missing records remain in coverage denominators and are never silently dropped
or zero-filled, so computed summaries may not represent all managed
field-years.

## 7. How these findings can inform future farm management investigations

The dashboard is intended to help a grower or adviser decide where to look
next, not to dictate a management action. Its findings can support
investigations in several practical ways:

- **Target field inspection.** Paddocks or windows with higher within-paddock
  spatial variability can be checked in the field for differences in
  establishment, soil, drainage, weeds, pests or machinery effects. Lower
  variability is not evidence of good performance; it simply indicates more
  uniform greenness on the observed dates.
- **Check the record before acting.** Each NDVI or HVVI pattern should be read
  alongside the paddock's crop, variety, sowing date, observation dates and
  data coverage (including the per-window eligibility rules). Apparent changes
  may reflect missing observations, crop phenology, cloud or pixel-quality exclusions rather than a field problem.
- **Discuss rotations and sowing patterns.** The recorded rotation timeline
  and sowing calendar can support conversations with an agronomist about crop
  sequence, variety choice and sowing timing, while making clear that these are
  recorded decisions rather than tested recommendations.
- **Pair weather context with field observations.** The field-season
  visualisation lets users look at rainfall, temperature and accumulated heat
  beside paddock vegetation greenness. This is useful for framing questions
  about seasonal conditions, but it does not establish cause and effect, and
  farm-level weather should not be treated as a paddock measurement.
- **Prioritise soil sampling.** The soil depth profiles and mapped 0–30 cm soil
  estimates can highlight broad differences between paddocks and depths —
  including mapped organic carbon as a soil-condition and sustainability
  screening indicator — that merit targeted sampling and laboratory analysis.
  They are not a basis for fertiliser, drainage, erosion, hydrology or
  soil-constraint decisions on their own.
- **Use terrain screening cautiously.** Terrain summaries retained in the
  underlying records can help frame a site visit or a conversation about
  landscape position, but DSM-based elevation and slope are approximate,
  dated 1 January 2011 and unconditioned, and do not support drainage or erosion
  diagnosis.
- **Record what was found.** Field observations, yield data, input records and
  agronomist advice can be combined with the dashboard's evidence to test
  whether a flagged pattern is real and whether it changes management. Those
  additional records are outside the current dashboard.

These prompts are deliberately non-prescriptive. Any decision should combine
the dashboard with field evidence, agronomic advice and the grower's own
knowledge of the paddocks.

## 8. Important variables, data limitations and interpretation safeguards

### Key variables

| Variable or concept | What it represents | Important limitation |
|---|---|---|
| NDVI | Satellite vegetation greenness from red and near-infrared reflectance | Not yield or health; affected by soil, crop, weather, pests and observation quality; missing dates are not interpolated |
| HVVI (spatial CV) | Relative variation of valid NDVI pixels within a paddock on an acquisition date | Within-paddock and time-specific; not a performance, quality or soil-health score. Per-acquisition eligibility requires valid fraction `>= 0.50`, at least 250 valid pixels and spatial mean NDVI `>= 0.10`; summaries additionally require at least three eligible acquisitions in each 60-day field-year-window |
| Days after sowing (DAS) | Days from recorded sowing date to an observation or window | Depends on the recorded sowing date; windows stop in the 120–179 day band; no crop-stage inference |
| Growing-season rainfall and GDD | Farm-level SILO rainfall and growing degree days (base 0 °C), 1 April–30 November | Farm-level grid context only, not paddock measurements; no long-term anomaly or percentile baseline. The 20 December 2026 SILO response flagged `tmax` with source code 75 for all six farms; raw values are unadjusted and the flag propagates to derived mean temperature and GDD for that date and the December 2026 monthly row |
| Soil properties | SLGA/ASF raster estimates for seven properties at five depth intervals | Approximately 90 m screening context, not ANSIS site profiles; not decision-grade for fertiliser, drainage, hydrology, erosion or soil-constraint decisions. Paddock statistics use current audited geometry only; farm summaries are unweighted means of paddock estimates |
| Mapped soil organic carbon | SLGA/ASF 0–30 cm (and source-depth) raster organic-carbon estimate aggregated to current paddocks | Soil intelligence and sustainability screening indicator only; coarse raster estimate, not a measured site value and not decision-grade |
| Terrain elevation and slope | Copernicus GLO-30 DSM fallback summaries | 30 m DSM, acquisition date 1 January 2011, not a bare-earth DTM; all 33 fields carry DSM-fallback, coarse-coverage, conditioning and hydrology-proxy warnings; not decision-grade |
| Rotation transition | Consecutive-season crop sequence where farm, paddock identity, field identifier and geometry continuity are resolved | Records observed crop sequence only; split-child and unresolved identities are excluded; does not imply an optimal rotation |
| Descriptive summaries | Counts, medians, ranges, descriptive crop-by-window rows and exploratory associations | Descriptive only; no inferential testing, ranking or causal interpretation; sparse crops and missingness are flagged |

**Final interface vs retained analytical outputs.** The final farmer-facing
dashboard renders the five sections, charts, maps, tables and deterministic
insight cards described in Sections 4–5. Restricted structured client-side
query functions, crop-by-window descriptive rows (15), exploratory
HVVI–environment association rows (24), rotation-transition summaries,
established-pasture calendar-window HVVI summaries and terrain records remain
available in the embedded payload/internal core for audit and reuse, but there
is no rendered query form, standalone transition table/chart, exploratory
association chart, pasture-analysis panel or terrain chart in the final
interface. Retained outputs should not be described as additional visible
features.

### Data limitations

- **No yield, input, financial or observed crop-stage data.** The dashboard
  cannot assess profitability, yield gaps or crop stage.
- **Changing farm coverage.** Not every farm has records in every season, and
  Rio has no managed crop record in 2026. Seasonal comparisons must keep farm
  coverage in view.
- **Farm-level climate.** SILO provides one grid point per farm; paddock-level
  weather differences are not supported. There is no long-term baseline, so no
  anomaly or percentile is calculated.
- **Partial periods.** The 2026 calendar year and December 2026 monthly rows end
  at the common reporting cutoff of 20 December 2026 and are labelled partial.
  Partial periods are not silently compared with complete periods.
- **Historical weather revisions and source codes.** 718 historical value
  changes detected in a later SILO response were quarantined and not applied.
  Only approved new dates after the preserved history were appended. On
  20 December 2026 the SILO refresh flagged maximum temperature (`tmax`) with
  source code 75 for all six farms; raw values are preserved unadjusted and the
  flag propagates through derived mean temperature and GDD for that date and
  the December 2026 monthly summary. Source code 75 indicates interpolation
  from long-term averages of daily observations, not a fully observed daily
  maximum temperature.
- **Coarse soil and terrain context.** SLGA/ASF soil rasters are approximately
  90 m screening products, not site soil profiles; mapped organic carbon is a
  screening indicator, not a measured carbon stock. Copernicus GLO-30 is a DSM
  fallback acquired 1 January 2011, not a recent bare-earth DTM, and all 33
  fields carry DSM-fallback, coarse-coverage, conditioning and hydrology-proxy
  warnings. No soil property is attributed to historical or split-child
  geometries.
- **Final interface scope.** The approved final farmer-facing interface renders
  the five sections and their charts, maps, tables and deterministic insight
  cards only. Structured queries, exploratory associations, transition
  summaries where not used by an insight card, pasture analysis and terrain
  records are retained in the payload/core for audit and reuse, not as rendered
  controls or panels.
- **Missing observations.** Missing or insufficient satellite observations are
  retained in coverage denominators and never zero-filled. Computed subsets may
  therefore not represent all managed field-years.
- **Sparse crops.** Barley (7 field-years), narrow leaf lupin (7) and faba bean
  (3) are below the 10-field-year threshold for comparative claims and are
  shown descriptively only.
- **Pasture separation.** Established pasture has a separate calendar-window
  spatial HVVI and is never compared with crop DAS HVVI. Sown pasture is
  calendar NDVI context only; no monthly pasture HVVI is produced.
- **Historical identity changes.** Merged or split paddock histories are
  reconciled carefully; historical split-child rows without resolved continuity
  are excluded from transition counts and soil attribution.
- **No satellite raster or terrain hillshade views.** The dashboard uses
  validated summaries and interactive charts rather than displaying raw
  satellite pixels or terrain hillshades.

### Interpretation safeguards

- Cohort status, comparison status and paddock-exploration status remain
  separate in the governance logic and are not conflated. Paddock exploration
  never upgrades a descriptive-only group into a comparison or creates a peer
  group. The final farmer-facing interface presents side-by-side HVVI values
  for the selected scope; it does not render a separate comparison panel or
  numerical-difference table.
- Paddocks are listed in neutral alphabetical order, never sorted by HVVI.
  Colour is never the sole status cue, and crop colours are categorical
  identity rather than a good/bad scale.
- Evidence-group thresholds are governance safeguards to avoid unstable or
  unfair comparisons, not statistically validated confidence or power limits.
  Of 117 farm–season–crop–window groups, 4 met the minimum eligibility rule and
  113 are descriptive only; none met the qualified threshold or supported
  pairwise comparison.
- Numerical paddock differences are explicitly labelled descriptive and not
  statistically tested. Missing or insufficient selections remain visible and
  block numeric comparison.
- Narrative claim rules suppress rankings, significance claims, causal
  statements, prescriptions and unsupported performance language. The
  dashboard's interpretation copy describes HVVI as within-paddock spatial
  variability, not crop performance, soil health or quality. Retained query
  logic and comparison/difference functions are not displayed as farmer-facing
  controls in the final interface.

## 9. Responsible use of AI and independent verification

Two AI systems were used under human direction. **ChatGPT (OpenAI)** assisted
with agricultural research-question framing and scope, review of the analytical
methodology and interpretation safeguards, dashboard design concepts, visual
hierarchy, palette and reference ideas, preparation and review of instructions
for the OpenCode coding agent, and review of implementation, documentation and
submission readiness. No specific ChatGPT model version is recorded or claimed
here. **OpenCode** (coding agent; model `sync/opencode-go/deepseek-v4.1-flash`
as reported by the harness) assisted with writing, editing and testing the
implementation, documentation, data-pipeline integration, dashboard code,
browser checks and package regeneration.

AI-assisted work comprised coding, data-pipeline scripts, documentation,
analysis code and verification. **No agricultural observations, measurements,
farm records or analytical values were invented or generated by AI.** Every
displayed number, crop-history record, geometry, vegetation observation,
climate value, soil/terrain summary and insight is derived from the
authoritative grower workbook, project geometry, Sentinel-2 data, SILO climate
records and SLGA/ASF/Copernicus rasters through the validated pipeline tables.
The dashboard itself does not call a live large language model, generative
API, network AI service or other AI infrastructure at build time or runtime.
Its Farm Insights cards are deterministic, evidence-linked summaries generated
from the validated analytical records; restricted structured query functions
remain in the underlying core for audit/reuse and are not rendered as a
farmer-facing query form.

### What AI did not do (by stage)

- **Data and analysis stages:** AI did not acquire new external data, create or
  alter the Phase 0 audit, the grower workbook, historical boundary sources,
  shared `data-pipeline` or `au-paddocks` inputs, or the validated Phase 1/2
  base history through 30 November 2026. It did not invent or estimate
  observations or future dates, did not apply the 718 quarantined historical
  SILO revisions, and did not modify the SILO code-75 raw values. AI-assisted
  coding produced the Stage 3C.2 monthly-climate extension and additive overlay
  workflow, but all values come from validated source responses.
- **Dashboard implementation stages:** AI did not proceed beyond the approved
  dashboard brief. It did not implement satellite pixel raster, terrain
  hillshade or pasture-analysis panels in the final interface, nor fertiliser,
  drainage, erosion, hydrology or soil-constraint recommendations, nor
  historical/split-child soil attribution. It did not add a live AI/network
  service or expose `SILO_EMAIL` (read from the process environment in memory
  only).
- **Documentation, review and Git:** AI did not claim human accessibility
  sign-off or formal WCAG certification, did not perform a comprehensive human
  accessibility assessment, and did not commit, push, merge or open a pull
  request. Human approval of the visual presentation was a rendered visual
  review, not a claim that the reviewer personally inspected every source file
  or manually re-ran every automated test.

### Automated verification versus human review

Independent checks include source-data integrity and SHA-256 manifest
verification, Python unit/integration tests, JavaScript core and DOM-harness
behaviour tests, offline real-browser regression across all seven views at
desktop and mobile sizes, documentation/source validation, package checksum
verification and analytical-baseline preservation checks. These were run in
the development environment using the runtime Python, Node and externally
installed Playwright/Chromium; they provide automated verification evidence,
not a guarantee of correctness.

The rendered dashboard was reviewed visually by the user and its presentation
was **accepted on 22 December 2026**. Automated real-browser regression across
all five sections and seven views (desktop/mobile) is complete, subject to the
final verification recorded in the build reports. To avoid overstating
assurance, the following distinctions are important:

- **Manual rendered visual review:** accepted by the user on 22 December 2026.
- **Automated browser regression:** completed across all seven views (all farms
  plus each of the six farm views) at desktop and mobile sizes, subject to
  final verification, with no unexpected network requests or console errors in
  the recorded runs.
- **Comprehensive human accessibility assessment:** not performed.
- **Formal WCAG certification:** not claimed.

The combined visual and accessibility assurance process is therefore **not
fully passed**. Automated tests and screenshots do not substitute for a
comprehensive human accessibility assessment, and no formal accessibility
conformance certification is asserted.

## 10. References and data source attribution

### Farm and boundary records

- Grower-supplied planting workbook, *Planting dates.xlsx*, providing
  authoritative crop, variety and sowing-date records for the six participating
  farms. The original file is retained unchanged; a verified runtime copy is
  used for analysis.
- Project historical paddock boundaries (2022–2025) and current farm boundary
  geometry, used for area measurement, display geometry and reconciliation of
  merged or split paddocks.

### Satellite observations

- European Space Agency / Copernicus Programme, **Copernicus Sentinel-2 Level
  2A** imagery and derived NDVI rasters, accessed through the project's existing
  offline data pipeline. Sentinel-2 data are provided through the Copernicus
  Programme; see <https://dataspace.copernicus.eu/> for the Copernicus Data
  Space Ecosystem.

### Climate

- Queensland Government, **SILO — Scientific Information for Land Owners**,
  Australian daily climate data (product RXNJE, BoM Only dataset), accessed
  through the SILO Data Drill, 2022–2026. Official documentation:
  <https://longpaddock.qld.gov.au/silo/about/about-data> (last updated 2 November
  2023; CC BY 4.0; retrieved 21 December 2026). Data endpoint:
  <https://www.longpaddock.qld.gov.au/cgi-bin/silo/DataDrillDataset.php>.

### Soil

- SLGA/ASF soil property rasters (approximately 90 m resolution), aggregated to
  current paddock boundaries for screening context. Property-specific DOIs:

  - Bulk density: <https://doi.org/10.25919/gxyn-pd07>
  - Organic carbon: <https://doi.org/10.25919/ejhm-c070>
  - Cation exchange capacity: <https://doi.org/10.25919/pkva-gf85>
  - Clay: <https://doi.org/10.25919/hc4s-3130>
  - pH (1:5 CaCl2): <https://doi.org/10.25919/7320-hw30>
  - Sand: <https://doi.org/10.25919/rjmy-pa10>
  - Silt: <https://doi.org/10.25919/2ew1-0w57>

  These raster products are not ANSIS site soil profile data.

### Terrain

- European Space Agency / Copernicus Programme, **Copernicus DEM GLO-30
  Public DSM**, derived from COP-DEM_GLO-30-DGED and published as public COGs,
  30 m resolution, acquisition date 1 January 2011. Used as DSM fallback
  screening context only.

### Software and document attribution

- Plotly.js v3.3.1, MIT licence, used for the offline interactive
  visualisations (<https://plotly.com/javascript/>). The library and its
  licence are embedded in the delivered dashboard files.
- Accompanying Row Crop Intelligence Dashboard technical documentation:
  *Phase 2 Methodology*, *Phase 3 Methodology* and *Phase 3 Review* (repository
  documents). These provide implementation detail, validation evidence and
  reproducibility records supporting this supplementary information.
- **Authorship and licence attribution:** the wider My Farm Advisor skill
  framework and repository conventions are attributed to Clayton Young /
  Superior Byte Works, LLC (@borealBytes) under the Apache-2.0 licence recorded
  in `SKILL.md`. The Row Crop Intelligence Dashboard subskill, assignment
  pipeline and this supplementary document were developed as assignment work
  on branch `assignment-4`, with AI assistance disclosed in Section 9; no
  upstream authorship is reassigned or newly claimed here.
