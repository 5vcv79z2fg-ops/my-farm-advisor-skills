#!/usr/bin/env python3
"""Deterministic, evidence-linked build-time narratives for Phase 3.

Every sentence is generated from validated payload values and cites the Phase 2
tables/rows it came from.  There is no live LLM, external API or generative
runtime call.  Narrative copy follows the approved guardrails: no rankings,
comparative claims without valid peers, causal claims, recommendations,
statistical significance claims, or good/bad performance encoding.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from dashboard_data import number_word  # noqa: E402

HVVI_DEFINITION = (
    "HVVI is described here as within-paddock spatial variability (spatial CV, %) "
    "and is not a crop performance, soil health or quality score."
)

# Patterns that must not appear as unsupported claims in generated narrative or
# query copy.  Negated governance/methodology phrases are checked separately by
# ``assert_safe_copy`` so mandatory disclaimers remain allowed.
PROHIBITED_CLAIM_PATTERNS = (
    r"\bbest\b",
    r"\bworst\b",
    r"\btop\b",
    r"\bbottom\b",
    r"\brank(?:ed|ing|s)?\b",
    r"\bhighest\b",
    r"\blowest\b",
    r"\bsignificant(?:ly)?\b",
    r"\bp\s*[-=]\s*value\b",
    r"\bconfidence interval\b",
    r"\bcaus(?:e|es|ed|al|ation|ations)\b",
    r"\brecommend(?:ed|ation|ations)?\b",
    r"\bshould\b",
    r"\bbenchmark(?:s|ed|ing)?\b",
    r"\bpeer average\b",
    r"\bmore productive\b",
    r"\bless productive\b",
    r"\bhealthier\b",
    r"\bsuperior\b",
    r"\binferior\b",
    r"\bwinner\b",
    r"\bloser\b",
)


def _allowed_disclaimer_spans(text: str) -> list[tuple[int, int]]:
    """Spans containing approved negation/governance disclaimer phrases."""

    allowed_phrases = (
        "not a crop performance, soil health or quality score",
        "not statistically tested",
        "no statistically tested",
        "no statistical significance",
        "with no statistical significance, agronomic performance, causal or validated-result implication",
        "no significance claims",
        "comparisons, rankings and benchmarks are unavailable",
        "cohort comparisons, rankings and benchmarks are unavailable",
        "cohort comparisons, rankings and benchmarks are unavailable",
        "unrestricted rankings and benchmarks remain unavailable",
        "no p-values, inference, causation, ranking or agronomic prescription",
        "no inferential tests, p-values, causal claims or prescriptions",
        "no inferential tests, p-values, causal claims, comparative ordering or agronomic prescriptions",
        "causal claims",
        "no ranking",
        "no rankings",
        "not ranked",
        "never compared with or ranked against",
        "no p-values",
        "no inferential",
        "no comparative ordering",
        "no peer averages or benchmarks",
        "rankings and benchmarks",
        "ranking",
        "ranked",
        "benchmark",
        "performance, soil health or quality score",
    )
    spans: list[tuple[int, int]] = []
    lower = text.lower()
    for phrase in allowed_phrases:
        start = 0
        while True:
            idx = lower.find(phrase.lower(), start)
            if idx == -1:
                break
            spans.append((idx, idx + len(phrase)))
            start = idx + 1
    return spans


def find_prohibited_claims(text: str) -> list[str]:
    """Return prohibited claim matches not covered by approved disclaimers."""

    spans = _allowed_disclaimer_spans(text)
    hits: list[str] = []
    for pattern in PROHIBITED_CLAIM_PATTERNS:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            start, end = match.span()
            if any(a <= start and end <= b for a, b in spans):
                continue
            hits.append(match.group(0))
    return sorted(set(hits))


def assert_safe_copy(text: str) -> None:
    hits = find_prohibited_claims(text)
    if hits:
        raise ValueError(f"Prohibited claim language in generated copy: {hits} in: {text}")


def _evidence(table: str, rows: int | None = None, columns: list[str] | None = None, note: str | None = None) -> dict[str, Any]:
    item: dict[str, Any] = {"table": table}
    if rows is not None:
        item["rows"] = int(rows)
    if columns:
        item["columns"] = columns
    if note:
        item["note"] = note
    return item


def _counts_from_payload(payload: dict[str, Any]) -> dict[str, Any]:
    cohorts = payload.get("cohorts", [])
    summary = payload.get("cohort_summary", {})
    profiles = payload.get("overview", {}).get("farm_profiles", [])
    veg = payload.get("vegetation", {})
    env = payload.get("environment", {})
    rel = payload.get("relationships", {})
    hist = payload.get("history", {})
    return {
        "cohorts": len(cohorts),
        "summary": summary,
        "profiles": profiles,
        "history_rows": len(hist.get("managed_field_years", [])),
        "band_summary_rows": len(veg.get("hvvi_das_band_summary", [])),
        "ndvi_coverage_rows": len(veg.get("ndvi_coverage", [])),
        "acquisition_rows": len(veg.get("ndvi_acquisitions", [])),
        "pasture_summary_rows": len(veg.get("pasture_established_summary", [])),
        "pasture_scope_rows": len(veg.get("pasture_scope", [])),
        "climate_rows": len(env.get("climate", [])),
        "soil_field_rows": len(env.get("soil_field_context", [])),
        "soil_depth_rows": len(env.get("soil_property_depth_summary", [])),
        "terrain_rows": len(env.get("terrain_field_context", [])),
        "by_crop_rows": len(rel.get("by_crop_descriptive", [])),
        "association_rows": len(rel.get("environment_associations", [])),
        "dataset_rows": len(rel.get("environment_dataset", [])),
    }


def build_narratives(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Create deterministic evidence-linked narratives for the payload scope."""

    meta = payload["meta"]
    scope = meta["farm_scope"]
    scope_label = meta["farm_scope_label"]
    counts = _counts_from_payload(payload)
    summary = counts["summary"]
    narratives: list[dict[str, Any]] = []

    def add(
        narrative_id: str,
        section: str,
        title: str,
        text: str,
        evidence: list[dict[str, Any]],
    ) -> None:
        assert_safe_copy(text)
        narratives.append(
            {
                "id": narrative_id,
                "section": section,
                "scope": scope,
                "title": title,
                "text": text,
                "evidence": evidence,
            }
        )

    # 1. Scope / overview narrative
    total_area = sum(float(p["managed_area_ha"]) for p in counts["profiles"])
    total_sown = sum(int(p["sown_crop_field_years"]) for p in counts["profiles"])
    total_est = sum(int(p["established_pasture_field_years"]) for p in counts["profiles"])
    total_sown_pas = sum(int(p["sown_pasture_field_years"]) for p in counts["profiles"])
    farm_names = ", ".join(str(p["farm_label"]) for p in counts["profiles"])
    add(
        f"overview_scope_{scope}",
        "Overview",
        "Validated scope and provenance",
        (
            f"This dashboard view covers {scope_label} across {len(counts['profiles'])} farm(s): "
            f"{farm_names}. The validated managed scope contains {counts['history_rows']} "
            f"physical field-years: {total_sown} sown crop, {total_est} established pasture "
            f"and {total_sown_pas} sown pasture, totalling {total_area:.1f} ha measured from "
            "canonical Phase 2 geometry. Only validated Phase 2 derived tables, manifests, "
            "provenance records and authoritative display-only boundaries are read; Phase 2 "
            "metrics are not recalculated or reinterpreted."
        ),
        [
            _evidence("crop_history_managed.csv", counts["history_rows"]),
            _evidence("management_scope_by_farm_year.csv", len(payload["overview"]["management_scope_by_farm_year"])),
            _evidence("season_area_by_year.csv", len(payload["overview"]["season_area_by_year"])),
        ],
    )

    # 2. Per-farm narratives (all-farm view only; farm view has one profile)
    for profile in counts["profiles"]:
        crop_bits = ", ".join(
            f"{crop}: {count}" for crop, count in profile["crop_counts"].items()
        )
        cohort_bits = profile["cohort_counts"]
        add(
            f"overview_farm_{profile['farm_slug']}",
            "Overview",
            f"{profile['farm_label']} managed context",
            (
                f"{profile['farm_label']} ({profile['zone']}) is inside the managed scope for "
                f"{len(profile['managed_years'])} season(s) "
                f"({', '.join(str(y) for y in profile['managed_years']) if profile['managed_years'] else 'none'}). "
                f"The farm contributes {profile['managed_field_years']} managed field-years "
                f"({profile['sown_crop_field_years']} sown crop, "
                f"{profile['established_pasture_field_years']} established pasture, "
                f"{profile['sown_pasture_field_years']} sown pasture; {profile['managed_area_ha']:.1f} ha). "
                f"Crop field-year counts — {crop_bits}. Across its {cohort_bits['total']} "
                f"farm-year-crop-band cohorts, {cohort_bits['eligible']} are Eligible, "
                f"{cohort_bits['qualified']} Qualified and {cohort_bits['descriptive_only']} "
                "descriptive only. Paddock records remain exploratory within each cohort."
            ),
            [
                _evidence("management_scope_by_farm_year.csv", len(profile["management_scope_rows"])),
                _evidence("crop_history_managed.csv", profile["managed_field_years"]),
                _evidence("hvvi_das_band_summary.csv", profile["hvvi_band_rows"]),
            ],
        )

    # 3. Cohort governance / comparison policy
    eligible_list = summary.get("eligible_cohorts", [])
    eligible_names = ", ".join(
        f"{c['farm_label']} {c['year']} {c['crop_history']} {c['das_band']} DAS"
        for c in eligible_list
    ) or "none in this scope"
    add(
        "cohort_governance",
        "Farm Insights",
        "Cohort governance and comparison status",
        (
            f"Cohort grouping uses farm, year, crop and DAS band: {counts['cohorts']} cohorts "
            f"from {summary.get('farm_year_crop_combinations', 0)} farm-year-crop combinations "
            f"and {summary.get('das_band_rows', counts['band_summary_rows'])} field-year-band rows. "
            f"In this scope {summary.get('eligible_count', 0)} cohorts are Eligible, "
            f"{summary.get('qualified_count', 0)} Qualified, "
            f"{summary.get('descriptive_only_count', 0)} descriptive only, and "
            f"{summary.get('pairwise_comparison_eligible_count', 0)} support pairwise cohort comparison. "
            f"Data-eligible cohorts: {eligible_names}. The 10 computed-record minimum, 80% Eligible "
            "threshold, 70–<80% Qualified threshold and sparse-crop suppression are dashboard "
            "governance safeguards, not statistically validated confidence or power thresholds. "
            "Where no valid eligible peer group exists, cohort comparisons, rankings and "
            "benchmarks are unavailable and descriptive values only are shown. "
            + HVVI_DEFINITION
        ),
        [
            _evidence("hvvi_das_band_summary.csv", counts["band_summary_rows"]),
            _evidence("crop_history_managed.csv", counts["history_rows"]),
            _evidence("hvvi_by_crop_descriptive.csv", counts["by_crop_rows"], note="sparse crop flags"),
        ],
    )

    # 4. Missingness disclosure
    conc = summary.get("missingness_concentration", {})
    missing_notes = " ".join(conc.get("notes", []))
    if not missing_notes:
        missing_notes = (
            f"No non-computed field-year-band rows are present in this scope's "
            f"{counts['band_summary_rows']} rows."
        )
    add(
        "missingness_disclosure",
        "Crop Development",
        "Coverage and systematic missingness",
        (
            missing_notes
            + " Computed subsets may not be representative of all managed field-years. "
            "Missing records stay in cohort denominators and are never silently removed "
            "or zero-filled."
        ),
        [
            _evidence("hvvi_das_band_summary.csv", counts["band_summary_rows"]),
            _evidence("hvvi_das_coverage_overall.csv", len(payload["vegetation"]["coverage_overall"])),
        ],
    )

    # 5. Pasture separation
    est_rows = payload["vegetation"]["pasture_established_summary"]
    est_obs = sum(int(r.get("n_hvvi_observations") or 0) for r in est_rows)
    sown_rows = [
        r
        for r in payload["vegetation"]["pasture_scope"]
        if r.get("pasture_class") == "sown_pasture"
    ]
    pasture_locations = sorted({str(r.get("farm_label")) for r in payload["vegetation"]["pasture_scope"]})
    add(
        "pasture_scope",
        "Crop Development",
        "Separate pasture handling",
        (
            f"Pasture records in this scope are located at {', '.join(pasture_locations) if pasture_locations else 'no farm'}: "
            f"{len(est_rows)} established-pasture field-year(s) use a separate April 1 to "
            f"November 30 calendar-window spatial HVVI ({est_obs} observations across "
            f"{len(payload['vegetation']['pasture_established_summary'])} summaries), and "
            f"{len(sown_rows)} sown-pasture field-year(s) remain calendar NDVI context only "
            "with no HVVI. Pasture is excluded from DAS-based crop HVVI and established "
            "pasture is never compared with or ranked against crop DAS HVVI."
        ),
        [
            _evidence("hvvi_pasture_established_calendar_summary.csv", len(est_rows)),
            _evidence("hvvi_pasture_scope.csv", len(payload["vegetation"]["pasture_scope"])),
        ],
    )

    # 6. Climate context
    climate = payload["environment"]["climate"]
    incomplete = [r for r in climate if not bool(r.get("period_complete"))]
    incomplete_notes = sorted(
        {
            f"{r.get('farm_label')} {r.get('year')} {r.get('period')} ({r.get('observed_days')} of {r.get('expected_days')} days)"
            for r in incomplete
        }
    )
    cutoffs = sorted(
        {
            str(r.get("common_reporting_cutoff"))
            for r in incomplete
            if r.get("common_reporting_cutoff")
        }
    )
    refresh_ids = sorted(
        {
            str(r.get("weather_overlay_refresh_id"))
            for r in climate
            if r.get("weather_overlay_applied") and r.get("weather_overlay_refresh_id")
        }
    )
    history_cutoffs = sorted(
        {
            str(r.get("history_preserved_through"))
            for r in climate
            if r.get("history_preserved_through")
        }
    )
    cutoff_note = f"reported through {', '.join(cutoffs)}" if cutoffs else "partial"
    overlay_note = ""
    if refresh_ids:
        overlay_note = (
            f"Approved additive SILO refresh {', '.join(refresh_ids)} appends only "
            "new dates after preserved base history"
            + (
                f" through {', '.join(history_cutoffs)}"
                if history_cutoffs
                else ""
            )
            + ". Historical revisions are quarantined and not applied. "
        )
    add(
        "climate_context",
        "Climate & Landscape",
        "Farm-level climate context and completeness",
        (
            f"Climate summaries hold {len(climate)} SILO farm-year-period rows (calendar year "
            "and growing season April 1 to November 30). Climate is farm-level grid context "
            "only and does not imply paddock-level climate differences. "
            + (
                f"{len(incomplete)} row(s) are incomplete: {', '.join(incomplete_notes)}; "
                f"incomplete periods are {cutoff_note} and flagged period_complete=false. "
                if incomplete
                else "All climate rows in this scope are complete for their stated period. "
            )
            + overlay_note
            + "No long-term anomaly or rainfall percentile is calculated because no historical "
            "baseline exists in these inputs; rainfall and GDD values are absolute context only."
        ),
        [
            _evidence("climate_farm_season_context.csv", len(climate)),
        ],
    )

    # 7. Soil and terrain screening context
    soil = payload["environment"]["soil_field_context"]
    terrain = payload["environment"]["terrain_field_context"]
    soil_depths = payload["environment"]["soil_property_depth_summary"]
    add(
        "soil_terrain_context",
        "Climate & Landscape",
        "Soil and terrain screening limitations",
        (
            f"Soil context covers {len(soil)} field(s) and {len(soil_depths)} property-depth "
            "summary rows from SLGA/ASF raster screening (approx. 90 m), not ANSIS site soil "
            "profiles, with decision_grade=false and property DOIs preserved. Terrain context "
            f"covers {len(terrain)} field(s) from Copernicus GLO-30 DSM fallback (30 m, "
            "acquisition 2011-01-01), with coarse-coverage, DSM-surface and conditioning "
            "warnings and omitted ponding/erosion proxy outputs. Neither layer is decision-grade "
            "for fertiliser, drainage, hydrology, erosion or soil-constraint decisions."
        ),
        [
            _evidence("soil_field_context.csv", len(soil)),
            _evidence("soil_property_depth_summary.csv", len(soil_depths)),
            _evidence("terrain_field_context.csv", len(terrain)),
        ],
    )

    # 8. Relationships and Farm Intelligence scope
    add(
        "relationships_scope",
        "Farm Insights",
        "Descriptive and exploratory relationship outputs",
        (
            f"The crop descriptive table contains {counts['by_crop_rows']} crop-band rows and the "
            f"exploratory association table contains {counts['association_rows']} band-variable "
            f"rows over {counts['dataset_rows']} field-year-band dataset rows. Sparse crops "
            "(Barley, Faba Bean and Narrow Leaf Lupin, each fewer than 10 field-years) are "
            "flagged and not used for comparative claims. Relationship rows report sample sizes "
            "and limitations; no inferential tests, p-values, causal claims, comparative ordering "
            "or agronomic prescriptions are supported. Farm Intelligence narratives and "
            "structured queries are deterministic and evidence-linked; no live LLM, external "
            "API or network AI service is used."
        ),
        [
            _evidence("hvvi_by_crop_descriptive.csv", counts["by_crop_rows"]),
            _evidence("exploratory_hvvi_environment_associations.csv", counts["association_rows"]),
            _evidence("exploratory_hvvi_environment_dataset.csv", counts["dataset_rows"]),
        ],
    )

    # 9. Paddock exploration scope
    add(
        "paddock_exploration_scope",
        "Crop Development",
        "Within-cohort paddock exploration",
        (
            "Individual computed paddock HVVI values can be viewed descriptively within a "
            "single farm, year, crop and DAS band even when the cohort is descriptive only. "
            "All managed paddock records remain listed with their missingness status and in "
            "coverage reporting; missing values are never zero-filled or silently removed. "
            "Paddock records use neutral alphabetical ordering rather than HVVI ordering. "
            "Selecting two or more computed paddocks within the same cohort enables "
            "exploratory side-by-side inspection; any difference is labelled descriptive and "
            "not statistically tested, with no statistical significance, agronomic performance, "
            "causal or validated-result implication. " + HVVI_DEFINITION
        ),
        [
            _evidence("hvvi_das_band_summary.csv", counts["band_summary_rows"]),
            _evidence("hvvi_das_observations.csv", len(payload["vegetation"]["hvvi_das_observations"])),
        ],
    )

    return narratives


INSIGHT_TEMPLATE_LIBRARY = (
    {
        "theme": "composition",
        "label": "Crop composition",
        "claim_safeguard": (
            "Acknowledge changing farm coverage; seasonal composition is not a "
            "constant-coverage trend."
        ),
    },
    {
        "theme": "rotation_transitions",
        "label": "Rotation transitions",
        "claim_safeguard": (
            "Count transitions only with supported same-farm, same-key, "
            "consecutive-season physical continuity."
        ),
    },
    {
        "theme": "vegetation_development",
        "label": "Vegetation development",
        "claim_safeguard": (
            "No pooled common peak or decline across heterogeneous crops, "
            "paddocks or acquisition dates."
        ),
    },
    {
        "theme": "spatial_variability",
        "label": "Within-paddock spatial variability",
        "claim_safeguard": (
            "HVVI is within-paddock spatial CV only, never a performance, soil "
            "health or quality score; prioritise useful exploration over "
            "coverage statistics."
        ),
    },
    {
        "theme": "weather_context",
        "label": "Weather context",
        "claim_safeguard": (
            "Use farm-specific values or an explicitly labelled across-farm "
            "range; never sum rainfall or GDD across farms."
        ),
    },
    {
        "theme": "soil_profile_context",
        "label": "Soil depth context",
        "claim_safeguard": (
            "Retain property-specific source depths, resolution, coverage and "
            "decision_grade=false; farm summaries are unweighted means of "
            "paddock estimates."
        ),
    },
    {
        "theme": "terrain_context",
        "label": "Terrain screening context",
        "claim_safeguard": (
            "Retain DSM fallback, coarse resolution and conditioning "
            "limitations; no drainage, hydrology or erosion conclusions."
        ),
    },
    {
        "theme": "data_gaps",
        "label": "Material data gaps",
        "claim_safeguard": (
            "Surface only material gaps and consolidate them; never zero-fill "
            "or hide missing records."
        ),
    },
    {
        "theme": "management_considerations",
        "label": "Non-prescriptive investigation prompts",
        "claim_safeguard": (
            "Evidence-linked prompts for further exploration only; never "
            "agronomic prescriptions or recommendations."
        ),
    },
)


def build_insights(payload: dict[str, Any]) -> dict[str, Any]:
    """Build the nine-template deterministic insight library for the scope.

    At most five primary insights are surfaced (one feature plus supporting
    cards); remaining supported themes are progressively disclosed.  No filler
    is generated when a theme lacks supporting validated evidence.
    """

    meta = payload["meta"]
    scope = meta["farm_scope"]
    scope_label = meta["farm_scope_label"]
    history = payload.get("history", {}).get("managed_field_years", [])
    env = payload.get("environment", {})
    veg = payload.get("vegetation", {})
    profiles = payload.get("overview", {}).get("farm_profiles", [])
    rows_by_theme: dict[str, dict[str, Any] | None] = {}
    suppression: dict[str, str] = {}

    def add(
        theme: str,
        title: str,
        text: str,
        evidence: list[dict[str, Any]],
        consideration: str,
    ) -> None:
        assert_safe_copy(text)
        assert_safe_copy(consideration)
        rows_by_theme[theme] = {
            "id": f"insight_{theme}_{scope}",
            "theme": theme,
            "scope": scope,
            "title": title,
            "text": text,
            "consideration": consideration,
            "consideration_type": "non_prescriptive_investigation_prompt",
            "evidence": evidence,
        }

    # 1. Composition — explicitly acknowledges changing farm coverage.
    if history:
        years = sorted({int(r["year"]) for r in history})
        farm_counts = []
        for y in years:
            count = len({str(r["farm_slug"]) for r in history if int(r["year"]) == y})
            farm_counts.append(f"{y}: {count} farm{'s' if count != 1 else ''}")
        years_text = ", ".join(str(y) for y in years)
        if len(farm_counts) > 1:
            text = (
                f"Managed crop composition in this view covers {len(history)} "
                f"field-years across {len(profiles)} farm(s) and seasons "
                f"{years_text}. Farm coverage changes between seasons "
                f"({'; '.join(farm_counts)}), so seasonal area composition is "
                "described within each season rather than as a trend across a "
                "constant set of farms. Historical pasture is shown as a "
                "secondary, understated composition component."
            )
        else:
            text = (
                f"Managed crop composition in this view covers {len(history)} "
                f"field-years on {len(profiles)} farm across season {years_text}. "
                "Seasonal area composition is described within this scope "
                "without an unsupported multi-farm comparison. Historical "
                "pasture is shown as a secondary, understated component."
            )
        add(
            "composition",
            "Seasonal crop composition with changing farm coverage",
            text,
            [
                _evidence("crop_history_managed.csv", len(history)),
                _evidence(
                    "season_area_by_year.csv",
                    len(payload.get("overview", {}).get("season_area_by_year", [])),
                ),
            ],
            "Explore composition season by season in Crop History, keeping each "
            "season's farm coverage in view; this is descriptive context, not a "
            "cropping prescription.",
        )
    else:
        suppression["composition"] = "No managed crop-history rows in this scope."

    # 2. Rotation transitions — strict physical continuity only.
    rotation = payload.get("history", {}).get("rotation_transitions_summary") or {}
    n_trans = int(rotation.get("supported_transition_count") or 0)
    if n_trans:
        historical_rows = int(rotation.get("historical_split_identity_rows") or 0)
        add(
            "rotation_transitions",
            "Supported rotation transitions under physical-continuity rules",
            (
                f"{n_trans} supported consecutive-season transition(s) meet the "
                "same-farm, same-unit-key and resolved-geometry continuity rule: "
                f"{int(rotation.get('same_crop_transition_count') or 0)} remain in "
                f"the same crop and {int(rotation.get('crop_change_transition_count') or 0)} "
                "record a crop change. "
                + (
                    f"{historical_rows} Kanoona historical split-child row(s) are "
                    "excluded from transition counts because their historical keys "
                    "do not continue into the revised boundary identity. "
                    if historical_rows
                    else ""
                )
                + "Transitions are never inferred across merges, splits, changed "
                "keys or unresolved geometry, and records are not double-counted."
            ),
            [
                _evidence("crop_history_managed.csv", len(history)),
            ],
            "Explore paddock timelines in Crop History where continuity is "
            "resolved; transition counts describe recorded crop sequence only "
            "and do not imply an agronomic rotation plan.",
        )
    else:
        suppression["rotation_transitions"] = (
            "No supported same-farm, same-key consecutive-season transitions in this scope."
        )

    # 3. Vegetation development — no pooled peak/decline across heterogeneous series.
    coverage = veg.get("ndvi_coverage", [])
    acquisitions = veg.get("ndvi_acquisitions", [])
    if coverage:
        base_valid = sum(int(r.get("n_base_valid") or 0) for r in coverage)
        add(
            "vegetation_development",
            "Calendar-date NDVI development by field-year, never pooled",
            (
                f"Calendar-date NDVI context is available for {len(coverage)} "
                f"field-year(s) with {base_valid} base-valid observation(s) across "
                f"{len(acquisitions)} acquisition row(s), plotted on actual "
                "acquisition dates with quality flags and no interpolation. "
                "Field-years can differ in crop, sowing date, paddock and "
                "acquisition schedule, so no pooled common peak or decline is "
                "inferred across heterogeneous series; explore individual "
                "paddock development instead."
            ),
            [
                _evidence("ndvi_field_year_coverage.csv", len(coverage)),
                _evidence("ndvi_acquisitions_all.csv", len(acquisitions)),
            ],
            "Explore one paddock or up to three compatible paddocks in Crop "
            "Development using actual dates and quality flags; the chart is "
            "exploratory context, not a performance judgement.",
        )
    else:
        suppression["vegetation_development"] = "No NDVI coverage rows in this scope."

    # 4. Within-paddock spatial variability — useful exploration first.
    band_rows = veg.get("hvvi_das_band_summary", [])
    computed_rows = [r for r in band_rows if r.get("hvvi_status") == "computed"]
    if computed_rows:
        values = sorted(
            float(r["hvvi_median_spatial_cv_pct"])
            for r in computed_rows
            if r.get("hvvi_median_spatial_cv_pct") is not None
        )
        if values:
            mid = len(values) // 2
            median = (
                values[mid]
                if len(values) % 2
                else (values[mid - 1] + values[mid]) / 2.0
            )
            spread = (
                f"Computed field-year-band spatial CV medians span "
                f"{values[0]:.1f}% to {values[-1]:.1f}% (median {median:.1f}%; "
                f"n={len(values)} computed rows). "
            )
        else:
            spread = ""
        add(
            "spatial_variability",
            "Within-paddock spatial variability is an exploration measure",
            (
                f"HVVI is computed for {len(computed_rows)} of {len(band_rows)} "
                f"field-year-band rows in this scope. {spread}"
                "It measures relative variation in vegetation greenness within a "
                "paddock and greater variability does not necessarily mean poorer "
                "crop health. Missing or insufficient rows remain listed and in "
                "coverage denominators, and multi-paddock numeric comparison is "
                "limited to same farm, year, crop, DAS band and domain with "
                "sufficient observations for each series."
            ),
            [
                _evidence("hvvi_das_band_summary.csv", len(band_rows)),
                _evidence(
                    "hvvi_das_observations.csv",
                    len(veg.get("hvvi_das_observations", [])),
                ),
            ],
            "Explore within-paddock variability patterns across DAS bands and "
            "acquisition dates; the value is not a crop score and does not by "
            "itself identify why variation exists or prescribe a management action.",
        )
    else:
        suppression["spatial_variability"] = (
            "No computed HVVI field-year-band rows in this scope."
        )

    # 5. Weather context — farm-specific or explicitly labelled ranges.
    climate = env.get("climate", [])
    monthly = env.get("monthly_climate", [])
    managed_years = sorted(
        {
            int(y)
            for p in profiles
            for y in (p.get("managed_years") or [])
        }
    )
    target_year = max(managed_years) if managed_years else 2026
    slugs = {str(p.get("farm_slug")) for p in profiles}
    season_rows = [
        r
        for r in climate
        if r.get("farm_slug") in slugs
        and int(r.get("year") or 0) == target_year
        and r.get("period") == "growing_season_apr_nov"
        and bool(r.get("period_complete"))
    ]
    if season_rows:
        rains = [float(r["rain_total_mm"]) for r in season_rows if r.get("rain_total_mm") is not None]
        gdds = [float(r["gdd_base0_sum"]) for r in season_rows if r.get("gdd_base0_sum") is not None]
        if len(season_rows) == 1:
            weather_measure = (
                f"For the complete {target_year} growing season (Apr 1–Nov 30), "
                f"{season_rows[0].get('farm_label')} recorded "
                f"{rains[0]:.1f} mm rainfall and {gdds[0]:.1f} GDD base 0 °C "
                "in SILO farm-level grid context."
            )
        else:
            weather_measure = (
                f"For the complete {target_year} growing season (Apr 1–Nov 30), "
                f"farm-level SILO rainfall across the {len(season_rows)} farms in "
                f"this scope ranges {min(rains):.1f}–{max(rains):.1f} mm and GDD "
                f"base 0 °C ranges {min(gdds):.1f}–{max(gdds):.1f} °C-days. These "
                "are farm-specific values summarised as an explicitly labelled "
                "across-farm range; rainfall and GDD are never summed or averaged "
                "across farms as one climate measurement."
            )
        partial_labels = (
            (env.get("monthly_climate_provenance") or {}).get("partial_labels") or {}
        )
        partial_note = ""
        if partial_labels:
            label_bits = [
                f"“{label}”" for label in sorted(partial_labels.values())
            ]
            partial_note = (
                f" Monthly context includes partial-period labels {', '.join(label_bits)} "
                "at the common reporting cutoff and never treats them as complete "
                "calendar-month totals."
            )
        add(
            "weather_context",
            "Farm-specific growing-season weather context",
            weather_measure + partial_note,
            [
                _evidence("climate_farm_season_context.csv", len(season_rows)),
                _evidence("monthly_climate_farm_context.csv", len(monthly)),
            ],
            "Explore seasonal weather alongside paddock NDVI in Climate & "
            "Landscape, keeping farm-level rainfall distinct from paddock "
            "vegetation; no anomaly or percentile is calculated without a "
            "historical baseline.",
        )
    else:
        suppression["weather_context"] = (
            "No complete growing-season climate rows for the latest managed year in this scope."
        )

    # 6. Soil depth context — Category B farm summaries.
    soil_depth = env.get("soil_depth") or {}
    soil_paddocks = soil_depth.get("paddock_profiles") or []
    soil_farm = soil_depth.get("farm_summary") or []
    if soil_paddocks:
        field_count = len({r.get("field_id") for r in soil_paddocks})
        properties = len({r.get("property") for r in soil_paddocks})
        depths = len({r.get("depth") for r in soil_paddocks})
        counts = sorted({int(r.get("paddock_count") or 0) for r in soil_farm if r.get("paddock_count")})
        if counts:
            count_text = (
                f"{counts[0]} paddock" if counts[0] == counts[-1]
                else f"{counts[0]}–{counts[-1]} paddocks per farm"
            )
        else:
            count_text = "paddock estimates"
        one_note = (
            " A one-paddock farm is not evidence of farm-wide variation."
            if counts and counts[-1] == 1
            else ""
        )
        add(
            "soil_profile_context",
            "Soil depth screening context by property and source depth",
            (
                f"Soil screening profiles cover {field_count} current audited "
                f"field(s), {properties} properties and {depths} actual source "
                f"depth intervals ({len(soil_paddocks)} field-property-depth rows). "
                "Farm summaries are explicitly unweighted means of paddock "
                f"estimates ({count_text}) with range and pixel support; they are "
                "never area-weighted. Profiles are SLGA/ASF raster screening "
                "context at approximately 90 m, not ANSIS site soil profiles, "
                "decision_grade=false, and historical or split-child geometries "
                "are not attributed profiles."
                + one_note
            ),
            [
                _evidence("soil_field_context.csv", len(env.get("soil_field_context", []))),
                _evidence(
                    "soil_property_depth_summary.csv",
                    len(env.get("soil_property_depth_summary", [])),
                ),
            ],
            "Explore property-specific depth profiles in Climate & Landscape "
            "with their resolution, pixel support and limitations; the screening "
            "context is not a basis for fertiliser, drainage, erosion, hydrology "
            "or soil-constraint decisions.",
        )
    else:
        suppression["soil_profile_context"] = (
            "No audited current-field soil depth statistics in this scope."
        )

    # 7. Terrain screening context.
    terrain = env.get("terrain_field_context", [])
    if terrain:
        add(
            "terrain_context",
            "Terrain screening retains DSM fallback limitations",
            (
                f"Terrain screening context covers {len(terrain)} field(s) from "
                "Copernicus GLO-30 DSM fallback (30 m, acquisition 2011-01-01). "
                "It is not a bare-earth DTM, decision_grade=false, and retains "
                "coarse-coverage, DSM-surface and conditioning warnings. Ponding "
                "and erosion proxy outputs are omitted; no drainage, hydrology or "
                "erosion conclusions are supported."
            ),
            [
                _evidence("terrain_field_context.csv", len(terrain)),
            ],
            "Explore terrain screening limitations alongside soil profiles in "
            "Climate & Landscape; any field visit can rely on appropriate "
            "ground evidence rather than this screening context.",
        )
    else:
        suppression["terrain_context"] = "No terrain screening context rows in this scope."

    # 8. Material data gaps — consolidated.
    if band_rows or coverage or monthly:
        status_counts: dict[str, int] = {}
        for r in band_rows:
            if r.get("hvvi_status") != "computed":
                key = str(r.get("hvvi_status") or "unknown")
                status_counts[key] = status_counts.get(key, 0) + 1
        missing_bands = sum(status_counts.values())
        non_base = sum(1 for r in acquisitions if not bool(r.get("valid_base")))
        partial_months = sum(
            1
            for r in monthly
            if bool(r.get("partial_month_to_cutoff"))
            or str(r.get("completeness_status")) == "partial_month_complete_to_cutoff"
        )
        gap_bits = [
            (
                f"{missing_bands} of {len(band_rows)} field-year-band HVVI rows are "
                f"not computed ({status_counts.get('insufficient_observations', 0)} "
                f"insufficient observations; {status_counts.get('no_observations', 0)} "
                "no observations) and remain in coverage denominators"
            ),
            (
                f"{non_base} of {len(acquisitions)} NDVI acquisition rows are not "
                "base-valid and stay disclosed against actual dates"
            ),
            (
                f"{partial_months} monthly climate row(s) are partial to the "
                "validated reporting cutoff and carry explicit partial-period labels"
            ),
        ]
        add(
            "data_gaps",
            "Material data gaps are retained and consolidated",
            "Material gaps in this scope are consolidated here: "
            + "; ".join(gap_bits)
            + ". Missing values are never zero-filled, interpolated or silently "
            "dropped; computed subsets may not be representative.",
            [
                _evidence("hvvi_das_band_summary.csv", len(band_rows)),
                _evidence("ndvi_acquisitions_all.csv", len(acquisitions)),
                _evidence("monthly_climate_farm_context.csv", len(monthly)),
            ],
            "Explore the coverage and missingness disclosures before reading any "
            "computed subset; the disclosure is context for interpretation, not "
            "a reason to disregard retained records.",
        )
    else:
        suppression["data_gaps"] = "No managed coverage rows in this scope."

    # 9. Non-prescriptive management considerations (evidence-linked).
    consideration_points = []
    if "spatial_variability" in rows_by_theme and rows_by_theme["spatial_variability"]:
        consideration_points.append(
            "within-paddock variability patterns across DAS bands and acquisition dates in Crop Development"
        )
    if "soil_profile_context" in rows_by_theme and rows_by_theme["soil_profile_context"]:
        consideration_points.append(
            "property-specific soil depth screening context alongside its pixel support and decision_grade=false limitation in Climate & Landscape"
        )
    if "weather_context" in rows_by_theme and rows_by_theme["weather_context"]:
        consideration_points.append(
            "farm-level growing-season rainfall and GDD beside paddock NDVI, keeping farm and paddock levels distinct"
        )
    if "rotation_transitions" in rows_by_theme and rows_by_theme["rotation_transitions"]:
        consideration_points.append(
            "supported paddock rotation transitions in Crop History where physical continuity is resolved"
        )
    if consideration_points:
        add(
            "management_considerations",
            "Non-prescriptive prompts for further investigation",
            "Evidence-linked prompts for further exploration (non-prescriptive): "
            + "; ".join(consideration_points)
            + ". Any follow-up can be checked against field observations and "
            "appropriate site-specific evidence.",
            [
                _evidence("hvvi_das_band_summary.csv", len(band_rows)),
                _evidence("crop_history_managed.csv", len(history)),
                _evidence("monthly_climate_farm_context.csv", len(monthly)),
            ],
            "Treat these prompts as starting points for investigation; the "
            "dashboard does not prescribe management actions or decisions.",
        )
    else:
        suppression["management_considerations"] = (
            "No supported evidence themes available for investigation prompts."
        )

    templates = []
    for template in INSIGHT_TEMPLATE_LIBRARY:
        theme = template["theme"]
        item = rows_by_theme.get(theme)
        templates.append(
            {
                **template,
                "supported": bool(item),
                "suppression_reason": None if item else suppression.get(theme),
            }
        )

    feature_order = [
        "composition",
        "rotation_transitions",
        "spatial_variability",
        "weather_context",
        "soil_profile_context",
        "vegetation_development",
        "terrain_context",
        "data_gaps",
        "management_considerations",
    ]
    supported = [
        rows_by_theme[theme]
        for theme in feature_order
        if theme in rows_by_theme and rows_by_theme[theme]
    ]
    # Feature plus up to four supporting insights (maximum five primary cards).
    primary = supported[:5]
    secondary = supported[5:]
    for idx, item in enumerate(primary):
        item["role"] = "feature" if idx == 0 else "supporting"
    for item in secondary:
        item["role"] = "secondary_progressive_disclosure"
    return {
        "scope": scope,
        "scope_label": scope_label,
        "library_size": len(INSIGHT_TEMPLATE_LIBRARY),
        "templates": templates,
        "primary": primary,
        "secondary": secondary,
        "selection_policy": (
            "Nine-template deterministic library; only evidence-supported themes "
            "are populated; at most five primary cards (one feature plus concise "
            "supporting cards) with remaining supported themes progressively "
            "disclosed. No filler is generated to reach a quota."
        ),
        "deterministic": True,
        "live_llm_or_api_used": False,
        "evidence_linked": True,
    }


def attach_narratives(payload: dict[str, Any]) -> dict[str, Any]:
    """Add deterministic narratives and insights to payload in place."""

    payload["narratives"] = build_narratives(payload)
    payload["insights"] = build_insights(payload)
    payload["narrative_policy"] = {
        "deterministic": True,
        "evidence_linked": True,
        "live_llm_or_api_used": False,
        "build_time_only": True,
        "number_of_narratives": len(payload["narratives"]),
        "number_of_primary_insights": len(payload["insights"]["primary"]),
        "insight_template_library_size": payload["insights"]["library_size"],
    }
    return payload


def query_catalog() -> list[dict[str, Any]]:
    """Structured client-side query intents exposed by the dashboard."""

    return [
        {
            "intent": "cohort_status",
            "label": "Cohort status, coverage and missingness",
            "params": ["farm_slug", "year", "crop_history", "das_band"],
        },
        {
            "intent": "paddock_records",
            "label": "List all paddock records in one cohort",
            "params": ["farm_slug", "year", "crop_history", "das_band"],
        },
        {
            "intent": "compare_paddocks",
            "label": "Exploratory paddock-to-paddock inspection",
            "params": [
                "farm_slug",
                "year",
                "crop_history",
                "das_band",
                "selected_paddock_ids",
            ],
        },
        {
            "intent": "climate_context",
            "label": "Farm climate context",
            "params": ["farm_slug", "year", "period"],
        },
        {
            "intent": "pasture_scope",
            "label": "Pasture scope and separate handling",
            "params": ["farm_slug"],
        },
        {
            "intent": "thresholds_policy",
            "label": "Cohort thresholds and governance policy",
            "params": [],
        },
        {
            "intent": "missingness",
            "label": "Missingness and coverage disclosure",
            "params": ["farm_slug", "year", "crop_history", "das_band"],
        },
    ]
