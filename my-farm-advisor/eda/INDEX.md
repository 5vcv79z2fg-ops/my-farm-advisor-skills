# EDA Index

Open these guides when analyzing agricultural datasets, comparing conditions, or building visuals.

- [Explore Guide](eda-explore/GUIDE.md) - first-pass inspection and summaries
- [Compare Guide](eda-compare/GUIDE.md) - grouped and category comparisons
- [Correlate Guide](eda-correlate/GUIDE.md) - pairwise and multivariate relationships
- [Time Series Guide](eda-time-series/GUIDE.md) - seasonal and longitudinal views
- [Visualize Guide](eda-visualize/GUIDE.md) - charts, plots, and dashboards
- [Field Comparison subskill](eda-field-comparison/SKILL.md) - manifest: when to load, pipeline order, guardrails; links README, GUIDE, AGENTS, ANALYSIS and the report
- [Field Comparison Guide](eda-field-comparison/GUIDE.md) - multi-year paddock panels, boundary QC, rotation and weather comparison across regions
- [Field Season Dashboard subskill](eda-field-season-dashboard/SKILL.md) - one paddock, one season: per-acquisition NDVI recovered from on-disk scenes, aligned with daily rain, temperature and cumulative GDD on one date axis
- [Field Season Dashboard Guide](eda-field-season-dashboard/GUIDE.md) - the four-panel contract, provenance-tiered Zadoks ribbon (observed + inferred edges drawn as dashed seams), colourblind-safe palette, event detection and the callout budget
- [Row Crop Intelligence Dashboard subskill](row-crop-intelligence-dashboard/SKILL.md) - multi-farm Phase 1/2 data build plus Phase 3 offline Plotly.js dashboard: managed crop history/geometry, per-acquisition Sentinel-2 NDVI, spatial HVVI by 60-day DAS band, established-pasture calendar HVVI, climate/soil/terrain context, exploratory relationships, five dashboard sections and cohort governance
- [Row Crop Intelligence Dashboard Guide](row-crop-intelligence-dashboard/GUIDE.md) - runtime namespace, build order, 25 output tables, extraction/HVVI/pasture/environment rules, offline dashboard build and verification
- [Row Crop Intelligence Dashboard Phase 3 review](row-crop-intelligence-dashboard/docs/phase-3-review.md) - implemented dashboard outputs, tests, hashes and limitations; manual rendered visual review accepted 22 Dec 2026, automated browser regression complete, human accessibility assessment not performed and formal WCAG certification not claimed
