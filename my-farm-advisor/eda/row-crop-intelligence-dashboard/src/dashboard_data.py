#!/usr/bin/env python3
"""Phase 3 dashboard payload construction from validated Phase 2 outputs.

This module is deliberately read-only with respect to Phase 2: it loads the
validated runtime CSV tables, verifies their manifest hashes/row counts, and
packages display payloads plus dashboard-only grouping (cohort eligibility,
comparison availability, paddock exploration, missingness disclosures).

It never recalculates HVVI values, DAS, NDVI metrics, areas, climate, soil or
terrain statistics.  Cohort N/n/coverage counts are simple presentation
aggregations over existing ``hvvi_das_band_summary.csv`` rows, as approved in
the Phase 3 specification.
"""

from __future__ import annotations

import hashlib
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from common import (  # noqa: E402
    FARM_SLUGS,
    FARM_SLUG_TO_LABEL,
    FARM_SLUG_TO_ZONE,
    HVVI_DAS_BANDS,
    read_json,
    resolve_runtime_paths,
    sha256_file,
)

# Stage 4B field-season hero payload contract. Daily weather is an additive,
# read-only presentation payload derived from the approved daily base tables
# and optional additive overlay; it introduces no new data processing.
DAILY_WEATHER_SCHEMA_VERSION = "phase3-dashboard-daily-weather-v1"
DAILY_WEATHER_COLUMNS = ("rain_mm", "tmax_c", "tmin_c", "tavg_c", "gdd_base_0")

# Approved Stage 4B event thresholds and annotation budget. These are
# descriptive display rules only: no crop-stage inference, Zadoks ribbon or
# causal claim is implied.
FIELD_SEASON_EVENT_THRESHOLDS = {
    "heavy_rain_mm": 15.0,
    "low_rain_max_mm": 1.0,
    "low_rain_min_days": 14,
    "heat_tmax_c": 30.0,
    "frost_tmin_c": 0.0,
    "ndvi_rise_delta": 0.10,
    "ndvi_fall_delta": -0.15,
    "max_gap_days": 30,
    "break_on_excluded_observations": True,
    "max_annotations": 6,
    "event_families": [
        "ndvi_rise",
        "ndvi_fall",
        "low_rain",
        "heavy_rain",
        "heat",
        "frost",
    ],
    "selection_policy": (
        "one_annotation_per_event_family_selected_by_severity_capped_at_six"
    ),
    "period_context": "growing_season_apr_nov_or_calendar_year",
    "no_causal_claims": True,
    "no_stage_inference": True,
    "stage_ribbon_omitted": True,
    "das_basis": "recorded_sowing_date_only_days_after_sowing",
}

# Stage 3D approved final palette (supercedes the Stage 2 draft values in
# docs/phase-3-design.md). Crop colours are categorical identity only.
FINAL_PALETTE = {
    "crops": {
        "Wheat": "#20346C",
        "Canola": "#1FC287",
        "Barley": "#F5B700",
        "Narrow Leaf Lupin": "#EF8275",
        "Faba Bean": "#8A8AC4",
        "Pasture – Annual Pasture": "#B7C1CC",
    },
    "ndvi_ramp": ["#8FB8F0", "#0B5E8A"],
    "hvvi_ramp": [
        "#DCEAF5",
        "#B8D8E9",
        "#8AB5D1",
        "#578EB6",
        "#2473A8",
        "#20346C",
        "#02163B",
    ],
    "soil_ramp": ["#EEE0CB", "#DCC3A5", "#C4A17D", "#A6805F", "#8D6346"],
    "farm_identity": {
        "brentwood": "#315A96",
        "caroleese": "#168A83",
        "kanoona": "#D47732",
        "rio": "#8664A8",
        "tullokan": "#B74F75",
        "woodlands": "#657F39",
    },
    "accumulated_heat": "#8A8AC4",
    "status_pairs": {
        "Computed": {"fg": "#0B5E45", "bg": "#E3F7EF"},
        "Insufficient observations": {"fg": "#7A4A00", "bg": "#FDF2DF"},
        "No observations": {"fg": "#475569", "bg": "#EEF2F7"},
        "Partial": {"fg": "#20346C", "bg": "#E6EEFB"},
        "Warning": {"fg": "#8A1C3A", "bg": "#FCECEF"},
        "Exploratory": {"fg": "#4B2D8F", "bg": "#EFEAFA"},
    },
    "ui": {
        "navy": "#02163B",
        "navy_mid": "#20346C",
        "navy_soft": "#20346C",
        "primary": "#1FC287",
        "accent": "#3AD49C",
        "rainfall": "#5794D0",
        "vegetation": "#167C80",
        "temperature": "#EF8275",
        "soil": "#B08968",
        "blue": "#20346C",
        "blue_deep": "#02163B",
        "page_bg": "#F4F7FB",
        "surface": "#FFFFFF",
        "surface_muted": "#EEF3F8",
        "ink": "#0B1B34",
        "muted": "#4A5B73",
        "muted_on_dark": "#B9C7DA",
        "line": "#D9E2EC",
    },
}

# Only the validated monthly-climate fields needed by the dashboard UI are
# embedded in the payload (the 125-column analytical table remains unchanged).
MONTHLY_CLIMATE_COLUMNS = (
    "farm_slug",
    "farm_label",
    "zone",
    "year",
    "month",
    "month_name",
    "month_key",
    "month_start",
    "month_end_calendar",
    "period_end_effective",
    "expected_days_calendar",
    "expected_days_to_cutoff",
    "observed_days",
    "calendar_month_complete",
    "complete_to_cutoff",
    "partial_month_to_cutoff",
    "completeness_status",
    "in_management_scope",
    "rain_total_mm",
    "rain_total_scope",
    "rain_total_is_complete_month_total",
    "rain_days_ge_1mm",
    "rain_max_daily_mm",
    "tmean_mean_c",
    "tmax_mean_c",
    "tmin_mean_c",
    "tmax_max_c",
    "tmin_min_c",
    "gdd_base0_sum",
    "days_tmax_ge_30c",
    "days_tmax_ge_35c",
    "days_tmin_le_0c",
    "rainfall_reporting_label",
    "year_to_date_reporting_label",
    "temperature_reconciliation_method",
    "gdd_method",
    "input_weather_date_min",
    "input_weather_date_max",
    "common_reporting_cutoff",
    "history_preserved_through",
    "weather_overlay_applied",
    "weather_overlay_refresh_id",
    "limitations",
    "provenance_schema_version",
)

SOIL_DEPTH_ORDER = ("0-5cm", "5-15cm", "15-30cm", "30-60cm", "60-100cm")
SOIL_PROPERTY_ORDER = (
    "BULKDENSITY",
    "CARBON",
    "CEC",
    "CLAY",
    "PHCALCIUMCHLORIDE",
    "SAND",
    "SILT",
)

# ---------------------------------------------------------------------------
# Approved Phase 3 cohort/comparison governance constants
# ---------------------------------------------------------------------------

MIN_COHORT_COMPUTED = 10
ELIGIBLE_COVERAGE_PCT = 80.0
QUALIFIED_COVERAGE_PCT = 70.0
SPARSE_CROP_MIN_FIELD_YEARS = 10
COHORT_SCOPE = "farm_year_crop_das_band"
COMPARISON_METRIC = "spatial_cv_median_pct"
DOMAIN = "sown_crop"

REQUIRED_TABLES = (
    "crop_history_managed.csv",
    "workbook_records_all.csv",
    "management_scope_by_farm_year.csv",
    "season_area_by_year.csv",
    "season_area_by_crop_year.csv",
    "boundary_area_reconciliation.csv",
    "crop_conflicts_workbook_vs_runtime.csv",
    "merged_child_duplicate_checks.csv",
    "ndvi_acquisitions_all.csv",
    "ndvi_field_year_coverage.csv",
    "hvvi_das_band_summary.csv",
    "hvvi_das_observations.csv",
    "hvvi_das_coverage_overall.csv",
    "hvvi_das_coverage_by_crop.csv",
    "hvvi_das_coverage_by_year.csv",
    "hvvi_pasture_established_calendar_summary.csv",
    "hvvi_pasture_established_calendar_observations.csv",
    "hvvi_pasture_scope.csv",
    "climate_farm_season_context.csv",
    "soil_field_context.csv",
    "soil_property_depth_summary.csv",
    "terrain_field_context.csv",
    "hvvi_by_crop_descriptive.csv",
    "exploratory_hvvi_environment_dataset.csv",
    "exploratory_hvvi_environment_associations.csv",
)

STRING_COLUMNS = {
    "farm_slug",
    "farm_label",
    "zone",
    "paddock",
    "paddock_name",
    "unit_key",
    "runtime_field_id",
    "field_id",
    "field_slug",
    "sowing_date",
    "support_first_date",
    "support_last_date",
    "first_scene_date",
    "last_scene_date",
    "first_base_valid_date",
    "last_base_valid_date",
    "first_hvvi_eligible_date",
    "last_hvvi_eligible_date",
    "scene_date",
    "scene_id",
    "period_start",
    "period_end",
    "input_weather_date_min",
    "input_weather_date_max",
    "common_reporting_cutoff",
    "history_preserved_through",
    "weather_overlay_refresh_id",
    "calendar_window_start",
    "calendar_window_end",
}

# Dashboard-critical columns to keep payload lean while retaining all values
# needed by the five sections and the runtime query engine.
KEEP_COLUMNS: dict[str, tuple[str, ...] | None] = {
    "crop_history_managed.csv": None,
    "management_scope_by_farm_year.csv": None,
    "season_area_by_year.csv": None,
    "season_area_by_crop_year.csv": None,
    "boundary_area_reconciliation.csv": None,
    "crop_conflicts_workbook_vs_runtime.csv": None,
    "merged_child_duplicate_checks.csv": None,
    "ndvi_field_year_coverage.csv": None,
    "hvvi_das_band_summary.csv": None,
    "hvvi_das_coverage_overall.csv": None,
    "hvvi_das_coverage_by_crop.csv": None,
    "hvvi_das_coverage_by_year.csv": None,
    "hvvi_pasture_established_calendar_summary.csv": None,
    "hvvi_pasture_scope.csv": None,
    "climate_farm_season_context.csv": None,
    "soil_field_context.csv": None,
    "soil_property_depth_summary.csv": None,
    "terrain_field_context.csv": None,
    "hvvi_by_crop_descriptive.csv": None,
    "exploratory_hvvi_environment_associations.csv": None,
    "exploratory_hvvi_environment_dataset.csv": None,
    "ndvi_acquisitions_all.csv": (
        "farm_slug",
        "farm_label",
        "year",
        "paddock",
        "unit_key",
        "crop_history",
        "variety",
        "sowing_date",
        "pasture_class",
        "scene_date",
        "cloud_cover",
        "scene_status",
        "n_px",
        "valid_fraction",
        "ndvi_mean",
        "ndvi_sd",
        "ndvi_p10",
        "ndvi_p50",
        "ndvi_p90",
        "valid_fraction_pass",
        "n_px_pass",
        "ndvi_mean_pass",
        "valid_base",
        "hvvi_eligible",
        "quality_flag",
        "das",
        "das_hvvi_band",
        "in_das_hvvi_window",
        "das_hvvi_observation",
        "interpolation_applied",
    ),
    "hvvi_das_observations.csv": (
        "farm_slug",
        "farm_label",
        "year",
        "paddock",
        "unit_key",
        "crop_history",
        "sowing_date",
        "scene_date",
        "cloud_cover",
        "n_px",
        "valid_fraction",
        "ndvi_mean",
        "spatial_ndvi_mean",
        "spatial_ndvi_sd",
        "ndvi_cv_pct",
        "hvvi_value_spatial_cv_pct",
        "quality_flag",
        "das",
        "das_hvvi_band",
        "das_hvvi_observation",
    ),
    "hvvi_pasture_established_calendar_observations.csv": (
        "farm_slug",
        "farm_label",
        "year",
        "paddock",
        "unit_key",
        "pasture_class",
        "scene_date",
        "cloud_cover",
        "n_px",
        "valid_fraction",
        "ndvi_mean",
        "spatial_ndvi_mean",
        "spatial_ndvi_sd",
        "ndvi_cv_pct",
        "hvvi_value_spatial_cv_pct",
        "quality_flag",
        "calendar_window_start",
        "calendar_window_end",
        "calendar_window_label",
        "pasture_hvvi_scope",
        "comparable_to_crop_das_hvvi",
        "ranking_group",
        "monthly_hvvi_calculated",
        "interpolation_applied",
    ),
    "workbook_records_all.csv": None,
}


# ---------------------------------------------------------------------------
# JSON-safe conversion and CSV readers
# ---------------------------------------------------------------------------


def _clean_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (int,)):
        return value
    if isinstance(value, (float, np.floating)):
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def records(df: pd.DataFrame, columns: tuple[str, ...] | None = None) -> list[dict[str, Any]]:
    """Convert a DataFrame to deterministic JSON-safe records."""

    if columns is not None:
        keep = [col for col in columns if col in df.columns]
        frame = df[keep]
    else:
        frame = df
    rows: list[dict[str, Any]] = []
    for item in frame.to_dict(orient="records"):
        rows.append({str(k): _clean_value(v) for k, v in item.items()})
    return rows


def _read_table(path: Path, columns: tuple[str, ...] | None = None) -> pd.DataFrame:
    header = pd.read_csv(path, nrows=0).columns.tolist()
    dtype = {col: str for col in STRING_COLUMNS if col in header}
    df = pd.read_csv(path, dtype=dtype)
    if columns is not None:
        keep = [col for col in columns if col in df.columns]
        df = df[keep].copy()
    return df


def load_phase2_tables(paths) -> dict[str, pd.DataFrame]:
    """Load all 25 validated Phase 2 tables from the runtime namespace."""

    missing = [name for name in REQUIRED_TABLES if not (paths.tables_dir / name).is_file()]
    if missing:
        raise FileNotFoundError(
            "Phase 2 runtime tables missing: "
            + ", ".join(missing)
            + f" (expected under {paths.tables_dir})"
        )
    tables: dict[str, pd.DataFrame] = {}
    for name in REQUIRED_TABLES:
        tables[name] = _read_table(paths.tables_dir / name, KEEP_COLUMNS.get(name))
    return tables


def verify_phase2_integrity(paths, tables: dict[str, pd.DataFrame] | None = None) -> dict[str, Any]:
    """Verify Phase 2 runtime tables against ``reports/table_manifest.json``.

    This proves the dashboard is reading the validated Phase 2 outputs and that
    they have not been altered.
    """

    manifest_path = paths.reports_dir / "table_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Phase 2 table manifest not found: {manifest_path}")
    manifest = read_json(manifest_path)
    entries = {entry["table"]: entry for entry in manifest.get("tables", [])}
    missing_manifest = [name for name in REQUIRED_TABLES if name not in entries]
    if missing_manifest:
        raise ValueError(
            "Table manifest is missing required tables: " + ", ".join(missing_manifest)
        )
    checked: dict[str, dict[str, Any]] = {}
    for name in REQUIRED_TABLES:
        entry = entries[name]
        path = paths.tables_dir / name
        if not path.is_file():
            raise FileNotFoundError(f"Required Phase 2 table missing: {path}")
        actual_hash = sha256_file(path)
        if actual_hash != entry.get("sha256"):
            raise ValueError(
                f"Phase 2 table hash mismatch for {name}: manifest "
                f"{entry.get('sha256')} != actual {actual_hash}"
            )
        with path.open("rb") as handle:
            actual_rows = sum(1 for _ in handle) - 1
        if actual_rows != int(entry.get("rows", -1)):
            raise ValueError(
                f"Phase 2 table row-count mismatch for {name}: manifest "
                f"{entry.get('rows')} != actual {actual_rows}"
            )
        if tables is not None and name in tables:
            if len(tables[name]) != actual_rows:
                raise ValueError(
                    f"Loaded table row count mismatch for {name}: "
                    f"{len(tables[name])} != {actual_rows}"
                )
        checked[name] = {
            "table": name,
            "rows": int(entry["rows"]),
            "columns": list(entry.get("columns", [])),
            "sha256": actual_hash,
            "size_bytes": path.stat().st_size,
        }
    run_summary_path = paths.reports_dir / "phase1_phase2_run_summary.json"
    run_summary_info: dict[str, Any] = {}
    if run_summary_path.is_file():
        summary = read_json(run_summary_path)
        # Do not embed absolute runtime paths in the portable payload.
        run_summary_info = {
            "data_pipeline_access": summary.get("data_pipeline_access"),
            "project_namespace": "row-crop-intelligence-dashboard",
            "generated_at_utc": summary.get("generated_at_utc"),
        }
        if summary.get("data_pipeline_access") != "read_only":
            raise ValueError("Phase 2 run summary does not declare read-only data-pipeline access")
    return {
        "manifest_path": str(manifest_path.name),
        "manifest_sha256": sha256_file(manifest_path),
        "tables": checked,
        "run_summary": run_summary_info,
    }


# ---------------------------------------------------------------------------
# Cohort eligibility, comparison availability and paddock exploration
# ---------------------------------------------------------------------------


def number_word(value: int) -> str:
    words = {
        0: "Zero",
        1: "One",
        2: "Two",
        3: "Three",
        4: "Four",
        5: "Five",
        6: "Six",
        7: "Seven",
        8: "Eight",
        9: "Nine",
        10: "Ten",
        11: "Eleven",
        12: "Twelve",
        13: "Thirteen",
        14: "Fourteen",
        15: "Fifteen",
        16: "Sixteen",
        17: "Seventeen",
        18: "Eighteen",
        19: "Nineteen",
        20: "Twenty",
    }
    return words.get(int(value), str(int(value)))


def band_display(band: str) -> str:
    text = str(band)
    if "-" in text:
        left, right = text.split("-", 1)
        return f"{left}–{right}"
    return text


def _format_pct(value: float) -> str:
    return f"{value:.1f}%"


def _join_names(names: list[str]) -> str:
    names = list(names)
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f" and {names[-1]}"


def sparse_crops_from_history(history: pd.DataFrame) -> dict[str, int]:
    """Crops with fewer than 10 sown-crop field-years across the dataset."""

    if history.empty:
        return {}
    sown = history[history["pasture_class"] == "sown_crop"]
    counts = sown.groupby("crop_history").size().to_dict()
    return {
        str(crop): int(count)
        for crop, count in sorted(counts.items())
        if int(count) < SPARSE_CROP_MIN_FIELD_YEARS
    }


def classify_cohort(
    n_computed: int,
    n_total: int,
    crop_history: str,
    sparse_crops: dict[str, int],
) -> dict[str, Any]:
    """Apply the approved governance rules without lowering thresholds."""

    coverage_raw = (n_computed / n_total * 100.0) if n_total else 0.0
    coverage_pct = round(coverage_raw, 1)
    reasons: list[dict[str, str]] = []
    if crop_history in sparse_crops:
        reasons.append(
            {
                "code": "sparse_crop",
                "label": "sparse crop (fewer than 10 crop field-years across the dataset)",
            }
        )
    if n_computed < MIN_COHORT_COMPUTED:
        reasons.append(
            {
                "code": "fewer_than_10_computed_records",
                "label": "fewer than 10 computed records",
            }
        )
    if coverage_raw < QUALIFIED_COVERAGE_PCT:
        reasons.append(
            {
                "code": "coverage_below_70_pct",
                "label": "coverage below 70%",
            }
        )

    if reasons:
        data_status = "descriptive_only"
    elif coverage_raw >= ELIGIBLE_COVERAGE_PCT:
        data_status = "eligible"
    else:
        data_status = "qualified"

    if data_status == "eligible":
        badge = "Cohort status: Data eligible — Eligible"
        reason_labels: list[str] = []
    elif data_status == "qualified":
        badge = "Cohort status: Data eligible — Qualified"
        reason_labels = []
    else:
        badge = "Cohort status: Descriptive only — not eligible for cohort comparison"
        primary = reasons[0]["label"] if reasons else "not eligible for cohort comparison"
        # Primary reason is the first failed rule in governance order; keep all
        # failed reasons available for transparent disclosure.
        reason_labels = [f"Reason: {reason['label']}" for reason in reasons]
        badge = badge + f" ({primary})"

    data_line = f"Data: {n_computed} of {n_total} computed ({_format_pct(coverage_pct)})"
    if data_status == "qualified":
        data_line += "; coverage caution"

    return {
        "data_status": data_status,
        "coverage_pct": coverage_pct,
        "coverage_raw_pct": round(coverage_raw, 6),
        "governance_reasons": reasons,
        "primary_reason": reasons[0]["code"] if reasons else None,
        "cohort_status_badge": badge,
        "data_line": data_line,
        "reason_labels": reason_labels,
    }


def _missingness_warning(n_computed: int, n_total: int) -> str | None:
    if n_computed < n_total:
        return (
            f"Computed subset: {n_computed} of {n_total} records. Missing records "
            "are retained as missing, not zero-filled. Missingness may be "
            "non-random; this summary describes the computed subset and is not "
            "guaranteed to represent all managed field-years."
        )
    return None


def _paddock_status_fields(row: dict[str, Any]) -> dict[str, Any]:
    status = str(row.get("hvvi_status"))
    n_obs = int(row.get("n_hvvi_observations") or 0)
    required = int(row.get("min_required_hvvi_observations") or 3)
    if status == "computed":
        label = "Computed"
        detail = f"Computed — {n_obs} HVVI observations (minimum {required})"
        missing_reason = None
    elif status == "insufficient_observations":
        label = "Insufficient observations"
        detail = f"Insufficient observations — {n_obs} of {required} required HVVI observations"
        missing_reason = f"insufficient observations ({n_obs} of {required} required)"
    else:
        label = "No observations"
        detail = f"No observations — 0 of {required} required HVVI observations"
        missing_reason = f"no observations (0 of {required} required)"
    return {
        "paddock_status_label": label,
        "paddock_status_detail": detail,
        "missing_reason": missing_reason,
        "is_computed": status == "computed",
        "retained_in_coverage": True,
    }


def find_peer_cohorts(cohort: dict[str, Any], all_cohorts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Find matching data-eligible peers for cohort-to-cohort comparison.

    A peer must have the same domain, crop, DAS band, metric and farm-year
    cohort scope and itself be data-eligible (Eligible or Qualified).  Pooled
    multi-farm/multi-season contexts are not substituted as peers.
    """

    peers: list[dict[str, Any]] = []
    for other in all_cohorts:
        if other["key"] == cohort["key"]:
            continue
        if other.get("domain") != cohort.get("domain"):
            continue
        if other.get("crop_history") != cohort.get("crop_history"):
            continue
        if other.get("das_band") != cohort.get("das_band"):
            continue
        if other.get("comparison_metric") != cohort.get("comparison_metric"):
            continue
        if other.get("cohort_scope") != cohort.get("cohort_scope"):
            continue
        if other.get("data_status") not in {"eligible", "qualified"}:
            continue
        peers.append(other)
    return sorted(
        peers,
        key=lambda c: (
            FARM_SLUGS.index(c["farm_slug"]) if c["farm_slug"] in FARM_SLUGS else 99,
            c["year"],
            c["key"],
        ),
    )


def build_cohorts(
    band_summary: pd.DataFrame,
    history: pd.DataFrame,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build the 117-cohort view with separate data/comparison/paddock statuses."""

    sparse_crops = sparse_crops_from_history(history)
    bands_order = [label for _, _, label in HVVI_DAS_BANDS]
    crop_order = sorted(history.loc[history["pasture_class"] == "sown_crop", "crop_history"].dropna().unique())
    band_rows = records(band_summary)

    grouped: dict[tuple[str, int, str, str], list[dict[str, Any]]] = {}
    for row in band_rows:
        key = (
            str(row["farm_slug"]),
            int(row["year"]),
            str(row["crop_history"]),
            str(row["das_band"]),
        )
        grouped.setdefault(key, []).append(row)

    cohorts: list[dict[str, Any]] = []
    for (farm_slug, year, crop_history, das_band), rows in grouped.items():
        # Neutral paddock ordering (alphabetical by paddock name), never by HVVI.
        rows_sorted = sorted(
            rows,
            key=lambda r: (str(r.get("paddock", "")).casefold(), str(r.get("unit_key", ""))),
        )
        n_total = len(rows_sorted)
        n_computed = sum(1 for r in rows_sorted if r.get("hvvi_status") == "computed")
        n_insufficient = sum(
            1 for r in rows_sorted if r.get("hvvi_status") == "insufficient_observations"
        )
        n_no_obs = sum(1 for r in rows_sorted if r.get("hvvi_status") == "no_observations")
        classification = classify_cohort(n_computed, n_total, crop_history, sparse_crops)
        cohort_key = f"{farm_slug}|{year}|{crop_history}|{das_band}"
        farm_label = str(rows_sorted[0].get("farm_label") or FARM_SLUG_TO_LABEL.get(farm_slug, farm_slug))
        band_label = band_display(das_band)

        paddock_rows: list[dict[str, Any]] = []
        missing_records: list[dict[str, Any]] = []
        for idx, row in enumerate(rows_sorted, start=1):
            status_fields = _paddock_status_fields(row)
            item = dict(row)
            item.update(status_fields)
            item["selection_id"] = str(row.get("unit_key"))
            item["neutral_order"] = idx
            if not item["is_computed"]:
                item["missing_message"] = (
                    f"{item.get('paddock')} remains visible and retained in this cohort as "
                    f"{item['missing_reason']}. Values are not zero-filled; its HVVI value "
                    "is not computed and is not plotted as a number or zero. Numeric "
                    "comparison is unavailable for missing or insufficient selections. "
                    f"Coverage remains {n_computed} of {n_total} "
                    f"({_format_pct(classification['coverage_pct'])})."
                )
                missing_records.append(
                    {
                        "paddock": item.get("paddock"),
                        "unit_key": item.get("unit_key"),
                        "paddock_status_label": item["paddock_status_label"],
                        "paddock_status_detail": item["paddock_status_detail"],
                        "n_hvvi_observations": item.get("n_hvvi_observations"),
                        "min_required_hvvi_observations": item.get("min_required_hvvi_observations"),
                        "n_scenes_in_band": item.get("n_scenes_in_band"),
                        "n_base_valid_in_band": item.get("n_base_valid_in_band"),
                        "missing_reason": item["missing_reason"],
                        "retained_in_coverage": True,
                        "missing_message": item["missing_message"],
                    }
                )
            else:
                item["missing_message"] = None
            paddock_rows.append(item)

        missing_names = [str(r["paddock"]) for r in missing_records]
        if missing_records:
            missing_message = (
                f"{number_word(len(missing_records))} managed "
                f"{'paddock' if len(missing_records) == 1 else 'paddocks'} "
                f"({_join_names(missing_names)}) "
                f"{'remains' if len(missing_records) == 1 else 'remain'} listed with "
                f"{'its' if len(missing_records) == 1 else 'their'} status and in coverage "
                "reporting. Values are not zero-filled; HVVI values are not computed for "
                "these records and are not plotted as numbers or zero. Numeric comparison "
                "is unavailable for missing or insufficient selections. "
                f"Coverage remains {n_computed} of {n_total} "
                f"({_format_pct(classification['coverage_pct'])})."
            )
        else:
            missing_message = None

        if classification["data_status"] == "descriptive_only":
            if n_computed > 0:
                computed_clause = (
                    f"{number_word(n_computed)} computed paddock value"
                    f"{'' if n_computed == 1 else 's'} "
                    f"{'is' if n_computed == 1 else 'are'} available to explore within "
                    f"{farm_label} {year} {crop_history} {band_label} DAS."
                )
            else:
                computed_clause = (
                    f"No computed paddock values are available within {farm_label} "
                    f"{year} {crop_history} {band_label} DAS."
                )
            if missing_records:
                missing_clause = (
                    f"{number_word(len(missing_records))} managed "
                    f"{'paddock' if len(missing_records) == 1 else 'paddocks'}, "
                    f"{_join_names(missing_names)}, "
                    f"{'is' if len(missing_records) == 1 else 'are'} not computed and "
                    f"{'remains' if len(missing_records) == 1 else 'remain'} listed with "
                    f"{'its' if len(missing_records) == 1 else 'their'} status."
                )
            else:
                missing_clause = "All managed paddocks in this cohort are computed."
            exploration_message = (
                f"{computed_clause} {missing_clause} Paddock viewing does not make "
                "this cohort eligible for cohort-to-cohort comparison."
            )
        elif n_computed > 0:
            exploration_message = (
                f"{number_word(n_computed)} computed paddock value"
                f"{'' if n_computed == 1 else 's'} "
                f"{'is' if n_computed == 1 else 'are'} available to explore within "
                f"{farm_label} {year} {crop_history} {band_label} DAS. "
                "Paddock exploration is descriptive only and does not create a "
                "cohort-level peer group."
            )
        else:
            exploration_message = "No computed paddock values are available to explore."

        cohort = {
            "key": cohort_key,
            "farm_slug": farm_slug,
            "farm_label": farm_label,
            "year": year,
            "crop_history": crop_history,
            "das_band": das_band,
            "das_band_label": band_label,
            "das_start": int(rows_sorted[0].get("das_start") or 0),
            "das_end": int(rows_sorted[0].get("das_end") or 0),
            "domain": DOMAIN,
            "cohort_scope": COHORT_SCOPE,
            "comparison_metric": COMPARISON_METRIC,
            "N": n_total,
            "n_computed": n_computed,
            "n_insufficient_observations": n_insufficient,
            "n_no_observations": n_no_obs,
            "coverage_pct": classification["coverage_pct"],
            "coverage_raw_pct": classification["coverage_raw_pct"],
            "data_status": classification["data_status"],
            "cohort_status_badge": classification["cohort_status_badge"],
            "data_line": classification["data_line"],
            "reason_labels": classification["reason_labels"],
            "governance_reasons": classification["governance_reasons"],
            "primary_reason": classification["primary_reason"],
            "sparse_crop": crop_history in sparse_crops,
            "sparse_crop_field_years": sparse_crops.get(crop_history),
            "missing_records_count": n_total - n_computed,
            "missing_records": missing_records,
            "missingness_message": missing_message,
            "missingness_warning": _missingness_warning(n_computed, n_total),
            "exploration_available": n_computed >= 1,
            "paddock_inspection_available": n_computed >= 2,
            "exploration_message": exploration_message,
            "paddocks": paddock_rows,
            "comparison_status": "pending",
            "comparison_badge": "",
            "comparison_message": "",
            "comparison_available": False,
            "comparison_peer_count": 0,
            "comparison_peers": [],
            "candidate_peer_cohort_count": 0,
        }
        cohorts.append(cohort)

    cohorts.sort(
        key=lambda c: (
            FARM_SLUGS.index(c["farm_slug"]) if c["farm_slug"] in FARM_SLUGS else 99,
            c["year"],
            crop_order.index(c["crop_history"]) if c["crop_history"] in crop_order else 99,
            bands_order.index(c["das_band"]) if c["das_band"] in bands_order else 99,
            c["key"],
        )
    )

    # Peer matching after all cohorts exist.
    for cohort in cohorts:
        peers = find_peer_cohorts(cohort, cohorts)
        cohort["comparison_peer_count"] = len(peers)
        cohort["comparison_peers"] = [
            {
                "key": peer["key"],
                "farm_slug": peer["farm_slug"],
                "farm_label": peer["farm_label"],
                "year": peer["year"],
                "crop_history": peer["crop_history"],
                "das_band": peer["das_band"],
                "data_status": peer["data_status"],
                "n_computed": peer["n_computed"],
                "N": peer["N"],
                "coverage_pct": peer["coverage_pct"],
            }
            for peer in peers
        ]
        matches = [
            c
            for c in cohorts
            if c["key"] != cohort["key"]
            and c["domain"] == cohort["domain"]
            and c["crop_history"] == cohort["crop_history"]
            and c["das_band"] == cohort["das_band"]
            and c["comparison_metric"] == cohort["comparison_metric"]
            and c["cohort_scope"] == cohort["cohort_scope"]
        ]
        cohort["candidate_peer_cohort_count"] = len(matches)
        band_label = cohort["das_band_label"]
        if cohort["data_status"] in {"eligible", "qualified"}:
            if peers:
                cohort["comparison_status"] = "available"
                cohort["comparison_available"] = True
                peer_word = "peer" if len(peers) == 1 else "peers"
                cohort["comparison_badge"] = (
                    f"Comparison status: Comparison available — {len(peers)} eligible {peer_word}"
                )
                cohort["comparison_message"] = (
                    f"Comparison available with {len(peers)} matching data-eligible "
                    f"{peer_word} for {cohort['crop_history']} / {band_label} DAS / "
                    f"{DOMAIN} / farm-year scope. Qualified peers retain a coverage "
                    "caution label; unrestricted rankings and benchmarks remain unavailable."
                )
            else:
                cohort["comparison_status"] = "unavailable_no_eligible_peer"
                cohort["comparison_badge"] = (
                    "Comparison status: Comparison unavailable — no eligible peer"
                )
                cohort["comparison_message"] = (
                    "This cohort passes the data thresholds for "
                    f"{cohort['farm_label']} {cohort['year']} {cohort['crop_history']} "
                    f"{band_label} DAS ({cohort['n_computed']} of {cohort['N']} computed, "
                    f"{_format_pct(cohort['coverage_pct'])}), but no other eligible cohort "
                    "matches the crop, DAS band, domain and farm-year scope. Cohort "
                    "comparisons, rankings and benchmarks are unavailable. Individual "
                    "computed paddock records can still be explored descriptively."
                )
        else:
            cohort["comparison_status"] = "unavailable_descriptive_only"
            cohort["comparison_badge"] = "Comparison status: Comparison unavailable — descriptive-only cohort"
            cohort["comparison_message"] = (
                "Cohort-to-cohort comparison is unavailable because this cohort is "
                "descriptive only (not eligible for cohort comparison). Individual "
                "computed paddock values can still be explored within this cohort; "
                "paddock viewing does not make the cohort eligible for "
                "cohort-to-cohort comparison."
            )

    summary = build_cohort_summary(cohorts, band_summary, sparse_crops)
    return cohorts, summary


def _missingness_concentration(band_summary: pd.DataFrame) -> dict[str, Any]:
    missing = band_summary[band_summary["hvvi_status"] != "computed"].copy()
    total_missing = int(len(missing))
    by_status = {
        str(k): int(v)
        for k, v in missing["hvvi_status"].value_counts().sort_index().items()
    }
    by_band = {
        band_display(str(k)): int(v)
        for k, v in missing["das_band"].value_counts().sort_index().items()
    }
    by_year = {
        str(int(k)): int(v)
        for k, v in missing["year"].value_counts().sort_index().items()
    }
    by_farm = {
        str(k): int(v)
        for k, v in missing["farm_slug"].value_counts().sort_index().items()
    }
    by_crop = {
        str(k): int(v)
        for k, v in missing["crop_history"].value_counts().sort_index().items()
    }
    notes: list[str] = []
    if total_missing:
        notes.append(
            "Missing records are retained in cohort denominators; no missing "
            f"value is zero-filled. {total_missing} of {len(band_summary)} "
            "field-year-band rows are not computed "
            f"({by_status.get('insufficient_observations', 0)} insufficient "
            f"observations; {by_status.get('no_observations', 0)} no observations)."
        )
        band_bits = ", ".join(f"{band}: {count}" for band, count in by_band.items())
        year_bits = ", ".join(f"{year}: {count}" for year, count in by_year.items())
        farm_bits = ", ".join(f"{farm}: {count}" for farm, count in by_farm.items())
        crop_bits = ", ".join(f"{crop}: {count}" for crop, count in by_crop.items())
        notes.append(f"Missingness by DAS band — {band_bits}.")
        notes.append(f"Missingness by year — {year_bits}.")
        notes.append(f"Missingness by farm — {farm_bits}.")
        notes.append(f"Missingness by crop — {crop_bits}.")
        notes.append(
            "Missingness may be non-random and may be concentrated by farm, "
            "year and band; computed subsets are not guaranteed to represent "
            "all managed field-years."
        )
    return {
        "total_missing_rows": total_missing,
        "total_rows": int(len(band_summary)),
        "by_status": by_status,
        "by_band": by_band,
        "by_year": by_year,
        "by_farm": by_farm,
        "by_crop": by_crop,
        "notes": notes,
    }


def build_cohort_summary(
    cohorts: list[dict[str, Any]],
    band_summary: pd.DataFrame,
    sparse_crops: dict[str, int],
) -> dict[str, Any]:
    eligible = [c for c in cohorts if c["data_status"] == "eligible"]
    qualified = [c for c in cohorts if c["data_status"] == "qualified"]
    descriptive = [c for c in cohorts if c["data_status"] == "descriptive_only"]
    pairwise = [
        c
        for c in cohorts
        if c["data_status"] in {"eligible", "qualified"} and c["comparison_available"]
    ]
    combinations = {
        (c["farm_slug"], c["year"], c["crop_history"]) for c in cohorts
    }
    return {
        "total_cohorts": len(cohorts),
        "farm_year_crop_combinations": len(combinations),
        "das_band_rows": int(len(band_summary)),
        "sown_crop_field_years": int(
            band_summary.groupby(["farm_slug", "year", "unit_key"]).ngroups
        )
        if not band_summary.empty
        else 0,
        "data_eligible_total": len(eligible) + len(qualified),
        "eligible_count": len(eligible),
        "qualified_count": len(qualified),
        "descriptive_only_count": len(descriptive),
        "pairwise_comparison_eligible_count": len(pairwise),
        "eligible_cohorts": [
            {
                "key": c["key"],
                "farm_slug": c["farm_slug"],
                "farm_label": c["farm_label"],
                "year": c["year"],
                "crop_history": c["crop_history"],
                "das_band": c["das_band"],
                "N": c["N"],
                "n_computed": c["n_computed"],
                "coverage_pct": c["coverage_pct"],
                "comparison_status": c["comparison_status"],
                "comparison_peer_count": c["comparison_peer_count"],
                "candidate_peer_cohort_count": c["candidate_peer_cohort_count"],
            }
            for c in eligible + qualified
        ],
        "sparse_crops": sparse_crops,
        "thresholds": {
            "min_cohort_computed_records": MIN_COHORT_COMPUTED,
            "eligible_min_coverage_pct": ELIGIBLE_COVERAGE_PCT,
            "qualified_min_coverage_pct": QUALIFIED_COVERAGE_PCT,
            "qualified_max_coverage_pct_exclusive": ELIGIBLE_COVERAGE_PCT,
            "sparse_crop_min_field_years": SPARSE_CROP_MIN_FIELD_YEARS,
            "policy_interpretation": (
                "Dashboard governance safeguards to limit fragile small-sample "
                "displays and high-missingness comparisons; not statistically "
                "validated confidence thresholds, power calculations, or evidence "
                "that computed subsets are representative."
            ),
        },
        "missingness_concentration": _missingness_concentration(band_summary),
        "eligible_no_peer_note": (
            "The four currently Eligible cohorts have no eligible matching peer; "
            "there are zero pairwise-comparison-eligible cohorts."
            if len(eligible) == 4 and len(pairwise) == 0
            else (
                "Pairwise comparison eligibility is determined by matching "
                "data-eligible peers with the same domain, crop, DAS band, metric "
                "and farm-year cohort scope."
            )
        ),
    }


# ---------------------------------------------------------------------------
# Farm overview profiles
# ---------------------------------------------------------------------------


def _farm_profiles(
    tables: dict[str, pd.DataFrame],
    history: pd.DataFrame,
    cohorts: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    scope_df = tables["management_scope_by_farm_year.csv"]
    coverage_df = tables["ndvi_field_year_coverage.csv"]
    band_df = tables["hvvi_das_band_summary.csv"]
    pasture_summary = tables["hvvi_pasture_established_calendar_summary.csv"]
    pasture_scope = tables["hvvi_pasture_scope.csv"]
    climate = tables["climate_farm_season_context.csv"]
    soil = tables["soil_field_context.csv"]
    terrain = tables["terrain_field_context.csv"]

    present_slugs = [
        slug
        for slug in FARM_SLUGS
        if slug in set(history["farm_slug"].astype(str))
        or slug in set(scope_df["farm_slug"].astype(str))
    ]
    profiles: list[dict[str, Any]] = []
    for slug in present_slugs:
        hist = history[history["farm_slug"] == slug]
        scope = scope_df[scope_df["farm_slug"] == slug]
        cov = coverage_df[coverage_df["farm_slug"] == slug]
        bands = band_df[band_df["farm_slug"] == slug]
        farm_coh = [c for c in cohorts if c["farm_slug"] == slug]
        pscope = pasture_scope[pasture_scope["farm_slug"] == slug]
        psummary = pasture_summary[pasture_summary["farm_slug"] == slug]
        clim = climate[climate["farm_slug"] == slug]
        soil_f = soil[soil["farm_slug"] == slug]
        terr_f = terrain[terrain["farm_slug"] == slug]

        crop_counts = {
            str(k): int(v)
            for k, v in hist["crop_history"].value_counts().sort_index().items()
        }
        season_rows: list[dict[str, Any]] = []
        for year in sorted(hist["year"].astype(int).unique().tolist()):
            sub = hist[hist["year"] == year]
            season_rows.append(
                {
                    "year": int(year),
                    "managed_farms": 1 if len(sub) else 0,
                    "physical_units": int(len(sub)),
                    "sown_crop_records": int((sub["pasture_class"] == "sown_crop").sum()),
                    "established_pasture_records": int(
                        (sub["pasture_class"] == "established_pasture").sum()
                    ),
                    "sown_pasture_records": int(
                        (sub["pasture_class"] == "sown_pasture").sum()
                    ),
                    "managed_area_ha": round(float(sub["area_ha"].sum()), 4),
                }
            )
        profiles.append(
            {
                "farm_slug": slug,
                "farm_label": FARM_SLUG_TO_LABEL.get(slug, slug),
                "zone": FARM_SLUG_TO_ZONE.get(slug, ""),
                "managed_years": [
                    int(y)
                    for y in scope.loc[scope["in_management_scope"].astype(bool), "year"].tolist()
                ],
                "management_scope_rows": records(scope),
                "season_area_by_year": season_rows,
                "managed_field_years": int(len(hist)),
                "sown_crop_field_years": int((hist["pasture_class"] == "sown_crop").sum()),
                "established_pasture_field_years": int(
                    (hist["pasture_class"] == "established_pasture").sum()
                ),
                "sown_pasture_field_years": int((hist["pasture_class"] == "sown_pasture").sum()),
                "managed_area_ha": round(float(hist["area_ha"].sum()), 4),
                "crop_counts": crop_counts,
                "ndvi_scene_count": int(cov["n_scenes"].sum()) if len(cov) else 0,
                "ndvi_base_valid_count": int(cov["n_base_valid"].sum()) if len(cov) else 0,
                "ndvi_hvvi_eligible_count": int(cov["n_hvvi_eligible"].sum()) if len(cov) else 0,
                "hvvi_band_rows": int(len(bands)),
                "hvvi_computed_field_year_bands": int((bands["hvvi_status"] == "computed").sum())
                if len(bands)
                else 0,
                "hvvi_insufficient_field_year_bands": int(
                    (bands["hvvi_status"] == "insufficient_observations").sum()
                )
                if len(bands)
                else 0,
                "hvvi_no_observations_field_year_bands": int(
                    (bands["hvvi_status"] == "no_observations").sum()
                )
                if len(bands)
                else 0,
                "cohort_counts": {
                    "total": len(farm_coh),
                    "eligible": sum(1 for c in farm_coh if c["data_status"] == "eligible"),
                    "qualified": sum(1 for c in farm_coh if c["data_status"] == "qualified"),
                    "descriptive_only": sum(
                        1 for c in farm_coh if c["data_status"] == "descriptive_only"
                    ),
                },
                "established_pasture_field_years_hvvi": int(len(psummary)),
                "established_pasture_hvvi_observations": int(psummary["n_hvvi_observations"].sum())
                if len(psummary)
                else 0,
                "sown_pasture_scope_records": int(
                    (pscope["pasture_class"] == "sown_pasture").sum()
                )
                if len(pscope)
                else 0,
                "climate_rows": int(len(clim)),
                "climate_incomplete_rows": int((~clim["period_complete"].astype(bool)).sum())
                if len(clim)
                else 0,
                "soil_fields": int(len(soil_f)),
                "terrain_fields": int(len(terr_f)),
            }
        )
    return profiles


# ---------------------------------------------------------------------------
# Payload assembly
# ---------------------------------------------------------------------------


def _filter_tables(tables: dict[str, pd.DataFrame], farm_scope: str) -> dict[str, pd.DataFrame]:
    if farm_scope == "all":
        return tables
    if farm_scope not in FARM_SLUGS:
        raise ValueError(f"Unsupported farm slug: {farm_scope}")
    out: dict[str, pd.DataFrame] = {}
    for name, df in tables.items():
        if "farm_slug" in df.columns:
            out[name] = df[df["farm_slug"].astype(str) == farm_scope].reset_index(drop=True)
        else:
            out[name] = df.copy()
    return out


def load_monthly_climate(paths) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Load validated Stage 3C.2 monthly climate context and provenance.

    The analytical table and manifest are validated runtime inputs.  Only the
    fields needed for dashboard visualisation/interpretation are embedded; no
    absolute runtime paths enter the payload.
    """

    table_path = paths.tables_dir / "monthly_climate_farm_context.csv"
    manifest_path = paths.reports_dir / "monthly_climate_manifest.json"
    if not table_path.is_file():
        raise FileNotFoundError(f"Validated monthly climate table missing: {table_path}")
    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"Validated monthly climate manifest missing: {manifest_path}"
        )
    manifest = read_json(manifest_path)
    expected = (manifest.get("table") or {}).get("sha256")
    actual = sha256_file(table_path)
    if expected and actual != expected:
        raise ValueError(
            f"Monthly climate table hash mismatch: manifest {expected} != actual {actual}"
        )
    string_cols = {
        "farm_slug",
        "farm_label",
        "zone",
        "month_name",
        "month_key",
        "month_start",
        "month_end_calendar",
        "period_end_effective",
        "completeness_status",
        "rain_total_scope",
        "rainfall_reporting_label",
        "year_to_date_reporting_label",
        "temperature_reconciliation_method",
        "gdd_method",
        "input_weather_date_min",
        "input_weather_date_max",
        "common_reporting_cutoff",
        "history_preserved_through",
        "weather_overlay_refresh_id",
        "limitations",
        "provenance_schema_version",
    }
    df = pd.read_csv(
        table_path,
        dtype={col: str for col in string_cols if col in pd.read_csv(table_path, nrows=0).columns},
    )
    expected_rows = (manifest.get("table") or {}).get("rows")
    if expected_rows is not None and len(df) != int(expected_rows):
        raise ValueError(
            f"Monthly climate row count mismatch: manifest {expected_rows} != actual {len(df)}"
        )
    keep = [col for col in MONTHLY_CLIMATE_COLUMNS if col in df.columns]
    rows = records(df, tuple(keep))
    completeness = manifest.get("completeness_semantics") or {}
    provenance = manifest.get("provenance") or {}
    quarantine = manifest.get("quarantine_preservation") or {}
    impact = manifest.get("stage3d_payload_impact") or {}
    public_manifest = {
        "schema_version": manifest.get("schema_version"),
        "stage": manifest.get("stage"),
        "content_sha256": manifest.get("content_sha256"),
        "table": {
            key: (manifest.get("table") or {}).get(key)
            for key in (
                "rows",
                "columns",
                "sha256",
                "primary_key",
                "grain",
                "units",
                "relative_path",
            )
        },
        "aggregation_definitions": manifest.get("aggregation_definitions") or {},
        "completeness_semantics": completeness,
        "partial_labels": completeness.get("partial_labels") or {},
        "coverage_and_completeness_by_farm": manifest.get(
            "coverage_and_completeness_by_farm"
        )
        or {},
        "provenance": {
            "attribution_policy": provenance.get("attribution_policy") or {},
            "code_75_propagation": provenance.get("code_75_propagation") or {},
        },
        "quarantine_preservation": {
            key: quarantine.get(key)
            for key in (
                "affected_date_count",
                "affected_farms",
                "affected_variables",
                "historical_dates_contaminated_into_monthly",
                "historical_revisions_applied",
                "recomputed_source_code_changes",
                "recomputed_value_changes",
                "reported_source_code_changes",
                "reported_value_changes",
                "summary_relative_path",
                "summary_sha256",
            )
        },
        "reconciliation": {
            "passed": (manifest.get("reconciliation") or {}).get("passed"),
            "monthly_vs_daily_passed": (
                (manifest.get("reconciliation") or {}).get("monthly_vs_daily") or {}
            ).get("passed"),
        },
        "validation": {
            key: (manifest.get("validation") or {}).get(key)
            for key in (
                "deterministic_table_sha256",
                "validation_passed",
                "reconciliation_passed",
                "existing_outputs_unchanged_passed",
            )
        },
        "embedding_scope": impact.get("embedding_scope"),
    }
    return rows, public_manifest


def _public_relative_path(value: Any) -> str:
    """Return a relative provenance path or blank; never leak absolute paths."""

    text = str(value or "").strip()
    if not text:
        return ""
    if text.startswith("~"):
        return ""
    try:
        if Path(text).is_absolute():
            return ""
    except (OSError, ValueError):
        return ""
    return text


def load_daily_weather(paths, farm_scope: str) -> dict[str, Any]:
    """Load the approved daily-weather payload (read-only, additive).

    Reuses ``build_environment._load_weather_context`` without modifying it so
    base history validation, approved additive overlay rules, historical
    revision quarantine metadata and common cutoff semantics remain identical.
    Only the scoped farm arrays and relative/sanitized provenance are embedded.
    """

    # Import read-only dependency lazily to keep module load simple and avoid
    # changing the pinned Phase 2 source file.
    import build_environment as _build_environment  # noqa: PLC0415

    weather_by_farm, meta = _build_environment._load_weather_context(paths)
    scope_slugs = list(FARM_SLUGS) if farm_scope == "all" else [farm_scope]
    missing = [slug for slug in scope_slugs if slug not in weather_by_farm]
    if missing:
        raise ValueError(f"Daily weather missing for farm scope: {missing}")

    reference_dates = [
        value.strftime("%Y-%m-%d")
        for value in weather_by_farm[scope_slugs[0]]["date"].tolist()
    ]
    if not reference_dates:
        raise ValueError("Daily weather contains no dates")

    farms_payload: dict[str, dict[str, list[float]]] = {}
    per_farm_rows: dict[str, int] = {}
    per_farm_min: dict[str, str] = {}
    per_farm_max: dict[str, str] = {}
    for slug in scope_slugs:
        frame = weather_by_farm[slug]
        dates = [value.strftime("%Y-%m-%d") for value in frame["date"].tolist()]
        if dates != reference_dates:
            raise ValueError(
                f"Daily weather dates for {slug} do not match the shared date axis"
            )
        for column in DAILY_WEATHER_COLUMNS:
            if column not in frame.columns:
                raise ValueError(f"Daily weather for {slug} is missing {column}")
        arrays: dict[str, list[float]] = {}
        for column in DAILY_WEATHER_COLUMNS:
            values = frame[column].astype(float).tolist()
            if len(values) != len(reference_dates):
                raise ValueError(
                    f"Daily weather {column} length mismatch for {slug}"
                )
            if any(not math.isfinite(value) for value in values):
                raise ValueError(
                    f"Daily weather {column} has non-finite values for {slug}"
                )
            arrays[column] = [round(float(value), 2) for value in values]
        farms_payload[slug] = arrays
        per_farm_rows[slug] = int(len(frame))
        per_farm_min[slug] = dates[0]
        per_farm_max[slug] = dates[-1]

    # Read affected dates from the validated manifest when present. The
    # manifest was already validated by _load_weather_context above.
    affected_dates: list[str] = []
    manifest_path = (
        paths.project_root / "derived" / "weather_refresh" / "manifest.json"
    )
    if manifest_path.is_file():
        manifest = read_json(manifest_path)
        if isinstance(manifest, dict):
            revisions = manifest.get("historical_revisions") or {}
            affected_dates = sorted(
                str(value) for value in (revisions.get("affected_dates") or [])
            )

    historical = meta.get("historical_revisions") or {}
    flag_summary = meta.get("new_source_code_flags") or {}
    overlay_per_farm = meta.get("overlay_per_farm_rows") or {}
    base_rows_all = meta.get("base_weather_rows") or {}
    base_hashes_all = meta.get("base_weather_sha256") or {}

    provenance = {
        "schema_version": DAILY_WEATHER_SCHEMA_VERSION,
        "source": (
            "SILO farm-level daily weather context from the shared data-pipeline "
            "weather_daily tables with the approved additive overlay only"
        ),
        "farm_level_only": True,
        "spatial_scale": "farm_level_silo_grid_context_not_paddock",
        "daily_aggregation": "SILO daily 0.05 degree grid point per farm",
        "units": {
            "rain_mm": "mm",
            "tmax_c": "degrees_celsius",
            "tmin_c": "degrees_celsius",
            "tavg_c": "degrees_celsius",
            "gdd_base_0": "degree_days_base_0_c",
        },
        "date_min": reference_dates[0],
        "date_max": reference_dates[-1],
        "days": len(reference_dates),
        "per_farm_rows": per_farm_rows,
        "per_farm_date_min": per_farm_min,
        "per_farm_date_max": per_farm_max,
        "coverage_equal_across_farms": bool(
            meta.get("coverage_equal_across_farms")
        ),
        "history_preserved_through": str(
            meta.get("history_preserved_through") or ""
        ),
        "common_reporting_cutoff": str(
            meta.get("common_reporting_cutoff") or ""
        ),
        "base_weather_rows": {
            slug: int(base_rows_all.get(slug, 0)) for slug in scope_slugs
        },
        "base_weather_sha256": {
            slug: str(base_hashes_all.get(slug, "")) for slug in scope_slugs
        },
        "overlay": {
            "applied": bool(meta.get("overlay_applied")),
            "refresh_id": str(meta.get("overlay_refresh_id") or ""),
            "refresh_date": str(meta.get("overlay_refresh_date") or ""),
            "relative_path": _public_relative_path(meta.get("overlay_path")),
            "manifest_relative_path": _public_relative_path(
                meta.get("overlay_manifest_path")
            ),
            "sha256": str(meta.get("overlay_sha256") or ""),
            "manifest_sha256": str(
                meta.get("overlay_manifest_sha256") or ""
            ),
            "rows": int(meta.get("overlay_rows") or 0),
            "per_farm_rows": {
                slug: int(overlay_per_farm.get(slug, 0))
                for slug in scope_slugs
            },
            "date_min": str(meta.get("overlay_date_min") or ""),
            "date_max": str(meta.get("overlay_date_max") or ""),
        },
        "historical_revisions": {
            "detected": bool(historical.get("detected")),
            "applied": bool(historical.get("applied")),
            "value_changes": int(historical.get("value_changes", 0) or 0),
            "source_code_changes": int(
                historical.get("source_code_changes", 0) or 0
            ),
            "affected_date_count": int(
                historical.get("affected_date_count", 0) or 0
            ),
            "affected_date_min": str(
                historical.get("affected_date_min") or ""
            ),
            "affected_date_max": str(
                historical.get("affected_date_max") or ""
            ),
            "affected_dates": affected_dates,
            "affected_farms": sorted(
                str(value)
                for value in (historical.get("affected_farms") or [])
            ),
            "affected_variables": sorted(
                str(value)
                for value in (historical.get("affected_variables") or [])
            ),
            "quarantine_csv": _public_relative_path(
                historical.get("quarantine_csv")
            ),
        },
        "new_source_code_flags": flag_summary,
        "no_stage_inference": True,
        "no_causal_claims": True,
        "no_interpolation_or_imputation": True,
        "interpolation_or_estimation": False,
        "das_basis": "recorded_sowing_date_only_days_after_sowing",
        "value_rounding": "rounded_to_2_decimals_for_presentation_payload",
        "relative_paths_only": True,
    }
    return {
        "schema_version": DAILY_WEATHER_SCHEMA_VERSION,
        "farm_scope": farm_scope,
        "dates": reference_dates,
        "farms": farms_payload,
        "provenance": provenance,
    }


def _as_float(value: Any) -> float | None:
    try:
        if value is None or pd.isna(value):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def load_soil_depth_payload(paths, soil_context: pd.DataFrame) -> dict[str, Any]:
    """Load audited per-field SLGA/ASF property-depth statistics (read-only).

    Category B presentation aggregation adds farm-level unweighted means of
    paddock estimates with paddock counts and ranges.  No new raster
    extraction, weighting or historical/split-child attribution is performed.
    """

    context = soil_context.copy()
    context["field_id"] = context["field_id"].astype(str)
    mapped = context[["farm_slug", "farm_label", "field_id", "paddock_name"]].drop_duplicates()
    paddock_rows: list[dict[str, Any]] = []
    property_meta: dict[str, dict[str, Any]] = {}
    depth_meta: dict[str, dict[str, Any]] = {}
    for farm_slug, group in mapped.groupby("farm_slug", sort=False):
        stats_path = (
            paths.farms_root
            / str(farm_slug)
            / "derived"
            / "tables"
            / "slga_asf_property_stats.csv"
        )
        if not stats_path.is_file():
            raise FileNotFoundError(f"Audited soil property stats missing: {stats_path}")
        stats = pd.read_csv(stats_path, dtype={"field_id": str, "paddock_name": str})
        allowed_ids = set(group["field_id"].astype(str))
        stats = stats[stats["field_id"].astype(str).isin(allowed_ids)].copy()
        name_lookup = {
            str(row.field_id): str(row.paddock_name) for row in group.itertuples(index=False)
        }
        farm_label = str(group.iloc[0]["farm_label"])
        for item in stats.to_dict(orient="records"):
            if str(item.get("property")) not in SOIL_PROPERTY_ORDER:
                continue
            if str(item.get("depth")) not in SOIL_DEPTH_ORDER:
                continue
            row = {
                "farm_slug": str(farm_slug),
                "farm_label": farm_label,
                "field_id": str(item.get("field_id")),
                "paddock_name": name_lookup.get(str(item.get("field_id")), item.get("paddock_name")),
                "property": str(item.get("property")),
                "attribute": _clean_value(item.get("attribute")),
                "units": _clean_value(item.get("units")),
                "depth": str(item.get("depth")),
                "depth_top_m": _as_float(item.get("depth_top_m")),
                "depth_thickness_m": _as_float(item.get("depth_thickness_m")),
                "mean": _as_float(item.get("mean")),
                "min": _as_float(item.get("min")),
                "max": _as_float(item.get("max")),
                "n_pixels": (
                    int(item.get("n_pixels"))
                    if item.get("n_pixels") is not None and not pd.isna(item.get("n_pixels"))
                    else None
                ),
                "source": _clean_value(item.get("source")),
                "doi": _clean_value(item.get("doi")),
                "accessed_at": _clean_value(item.get("accessed_at")),
                "not_ansis_site_profiles": True,
                "use_scope": "screening_level_soil_context_only",
                "decision_grade": False,
                "limitations": _clean_value(item.get("limitations")),
            }
            paddock_rows.append(row)
            prop = row["property"]
            if prop not in property_meta:
                property_meta[prop] = {
                    "property": prop,
                    "attribute": row["attribute"],
                    "units": row["units"],
                    "source": row["source"],
                    "doi": row["doi"],
                    "accessed_at": row["accessed_at"],
                    "not_ansis_site_profiles": True,
                    "use_scope": row["use_scope"],
                    "decision_grade": False,
                    "limitations": row["limitations"],
                }
            depth = row["depth"]
            if depth not in depth_meta:
                depth_meta[depth] = {
                    "depth": depth,
                    "depth_top_m": row["depth_top_m"],
                    "depth_thickness_m": row["depth_thickness_m"],
                }

    paddock_rows.sort(
        key=lambda r: (
            FARM_SLUGS.index(r["farm_slug"]) if r["farm_slug"] in FARM_SLUGS else 99,
            str(r["paddock_name"]).casefold(),
            SOIL_PROPERTY_ORDER.index(r["property"]),
            SOIL_DEPTH_ORDER.index(r["depth"]),
        )
    )
    frame = pd.DataFrame(paddock_rows)
    farm_summary: list[dict[str, Any]] = []
    if not frame.empty:
        for (farm_slug, farm_label, prop, depth), group in frame.groupby(
            ["farm_slug", "farm_label", "property", "depth"], sort=False
        ):
            means = group["mean"].dropna().astype(float)
            if means.empty:
                continue
            pixels = group["n_pixels"].dropna().astype(float)
            meta_row = group.iloc[0]
            farm_summary.append(
                {
                    "farm_slug": str(farm_slug),
                    "farm_label": str(farm_label),
                    "property": str(prop),
                    "attribute": _clean_value(meta_row.get("attribute")),
                    "units": _clean_value(meta_row.get("units")),
                    "depth": str(depth),
                    "depth_top_m": _as_float(meta_row.get("depth_top_m")),
                    "depth_thickness_m": _as_float(meta_row.get("depth_thickness_m")),
                    "unweighted_mean_of_paddock_estimates": float(means.mean()),
                    "median_of_paddock_estimates": float(means.median()),
                    "min_of_paddock_estimates": float(means.min()),
                    "max_of_paddock_estimates": float(means.max()),
                    "paddock_count": int(means.count()),
                    "n_pixels_min": int(pixels.min()) if not pixels.empty else None,
                    "n_pixels_median": float(pixels.median()) if not pixels.empty else None,
                    "n_pixels_max": int(pixels.max()) if not pixels.empty else None,
                    "source": _clean_value(meta_row.get("source")),
                    "doi": _clean_value(meta_row.get("doi")),
                    "not_ansis_site_profiles": True,
                    "use_scope": "screening_level_soil_context_only",
                    "decision_grade": False,
                    "aggregation_method": "unweighted_mean_of_paddock_estimates_category_b",
                    "limitations": _clean_value(meta_row.get("limitations")),
                    "one_paddock_farm": bool(int(means.count()) == 1),
                }
            )
        farm_summary.sort(
            key=lambda r: (
                FARM_SLUGS.index(r["farm_slug"]) if r["farm_slug"] in FARM_SLUGS else 99,
                SOIL_PROPERTY_ORDER.index(r["property"]),
                SOIL_DEPTH_ORDER.index(r["depth"]),
            )
        )
    return {
        "properties": [
            property_meta[p]
            for p in SOIL_PROPERTY_ORDER
            if p in property_meta
        ],
        "depths": [depth_meta[d] for d in SOIL_DEPTH_ORDER if d in depth_meta],
        "paddock_profiles": paddock_rows,
        "farm_summary": farm_summary,
        "summary_scope": "category_b_unweighted_mean_of_paddock_estimates_not_area_weighted",
        "decision_grade": False,
        "not_ansis_site_profiles": True,
        "source_resolution_note": (
            "SLGA/ASF raster screening at approximately 90 m grid resolution; "
            "paddock statistics summarise raster pixels intersecting current "
            "audited field geometry (33 fields). Not ANSIS site soil profiles "
            "and not a substitute for field sampling."
        ),
        "historical_geometry_policy": (
            "Historical and split-child geometries are not mapped to soil "
            "profiles; only the 33 current audited field geometries receive "
            "paddock profiles. No operation-wide summary is substituted for an "
            "unavailable historical geometry."
        ),
        "limitations": (
            "Screening-level soil context only; not decision-grade for "
            "fertiliser, drainage, hydrology, erosion or soil-constraint "
            "decisions. Farm summaries are unweighted means of paddock "
            "estimates with paddock count and range; never area-weighted."
        ),
    }


def annotate_soil_geometry_compatibility(
    soil_rows: list[dict[str, Any]],
    geometry: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Attach the exact current runtime-boundary geometry key to soil rows.

    Only ``boundary_source == "runtime_boundary"`` features are eligible and
    the highest year for the same farm/field identity wins.  Historical
    shapefile and split-child geometries are never selected for soil maps.
    """

    features = geometry.get("features") or {}
    best: dict[tuple[str, str], dict[str, Any]] = {}
    for key, feature in features.items():
        if str(feature.get("boundary_source")) != "runtime_boundary":
            continue
        slug = str(feature.get("farm_slug"))
        unit = str(feature.get("unit_key"))
        try:
            year = int(feature.get("year"))
        except (TypeError, ValueError):
            continue
        exact_key = str(feature.get("key") or key)
        current = best.get((slug, unit))
        if current is None or year > current["year"]:
            best[(slug, unit)] = {"year": year, "key": exact_key}

    annotated: list[dict[str, Any]] = []
    incompatible: list[dict[str, Any]] = []
    compatible_years: set[int] = set()
    for raw in soil_rows:
        row = dict(raw)
        slug = str(row.get("farm_slug"))
        field_id = str(row.get("field_id"))
        match = best.get((slug, field_id))
        if match is not None and match["key"] in features:
            row["current_geometry_compatible"] = True
            row["current_geometry_year"] = int(match["year"])
            row["current_geometry_key"] = str(match["key"])
            compatible_years.add(int(match["year"]))
        else:
            row["current_geometry_compatible"] = False
            row["current_geometry_year"] = None
            row["current_geometry_key"] = None
            incompatible.append(
                {
                    "farm_slug": slug,
                    "farm_label": row.get("farm_label"),
                    "field_id": field_id,
                    "paddock_name": row.get("paddock_name"),
                }
            )
        annotated.append(row)

    summary = {
        "rule": (
            "current_geometry_key is the highest-year geometry feature with "
            "boundary_source == 'runtime_boundary' for the same farm_slug and "
            "field_id/unit_key. Historical and split-child geometries are never "
            "used for soil maps; unmatched fields are excluded."
        ),
        "checked_field_count": len(soil_rows),
        "compatible_field_count": len(soil_rows) - len(incompatible),
        "incompatible_field_count": len(incompatible),
        "all_compatible": len(incompatible) == 0 and len(soil_rows) > 0,
        "current_geometry_years": sorted(compatible_years),
        "excluded_incompatible_fields": incompatible,
    }
    return annotated, summary


def build_rotation_transitions(history: pd.DataFrame) -> list[dict[str, Any]]:
    """Compute supported same-farm, same-unit-key, consecutive-year transitions.

    Kanoona historical split-child keys and any changed/absent unit key or
    non-consecutive year are deliberately excluded; no transition is inferred
    across a merge, split, key change or unresolved geometry identity.
    """

    if history.empty:
        return []
    rows = history.copy()
    rows["unit_key"] = rows["unit_key"].astype(str)
    rows["runtime_field_id"] = rows["runtime_field_id"].astype(str)
    transitions: list[dict[str, Any]] = []
    grouped = rows.groupby(["farm_slug", "unit_key"], sort=False)
    for (farm_slug, unit_key), group in grouped:
        group = group.sort_values("year", kind="stable")
        items = list(group.to_dict(orient="records"))
        for prev, curr in zip(items, items[1:]):
            y1, y2 = int(prev["year"]), int(curr["year"])
            if y2 != y1 + 1:
                continue
            # Exclude historical split-child identity rows and any changed key.
            if ":historical:" in unit_key:
                continue
            if unit_key != str(prev.get("runtime_field_id")) or unit_key != str(
                curr.get("runtime_field_id")
            ):
                continue
            if str(prev.get("boundary_source", "")) == "" or str(
                curr.get("boundary_source", "")
            ) == "":
                continue
            if not (_as_float(prev.get("area_ha")) and _as_float(curr.get("area_ha"))):
                continue
            if str(prev.get("paddock")) != str(curr.get("paddock")):
                continue
            transitions.append(
                {
                    "farm_slug": str(farm_slug),
                    "farm_label": str(curr.get("farm_label")),
                    "unit_key": unit_key,
                    "paddock": str(curr.get("paddock")),
                    "from_year": y1,
                    "to_year": y2,
                    "from_crop": str(prev.get("crop_history")),
                    "to_crop": str(curr.get("crop_history")),
                    "same_crop": str(prev.get("crop_history"))
                    == str(curr.get("crop_history")),
                    "to_pasture": str(curr.get("pasture_class"))
                    in {"established_pasture", "sown_pasture"},
                    "from_pasture": str(prev.get("pasture_class"))
                    in {"established_pasture", "sown_pasture"},
                    "from_boundary_source": str(prev.get("boundary_source")),
                    "to_boundary_source": str(curr.get("boundary_source")),
                    "physical_continuity": "same_farm_same_unit_key_consecutive_year",
                }
            )
    transitions.sort(
        key=lambda r: (
            FARM_SLUGS.index(r["farm_slug"]) if r["farm_slug"] in FARM_SLUGS else 99,
            r["from_year"],
            str(r["paddock"]).casefold(),
        )
    )
    return transitions


def summarise_rotation_transitions(
    transitions: list[dict[str, Any]],
    history: pd.DataFrame,
    farm_scope: str,
) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for item in transitions:
        key = f"{item['from_crop']} → {item['to_crop']}"
        counts[key] = counts.get(key, 0) + 1
    same_crop = sum(1 for t in transitions if t["same_crop"])
    changed = len(transitions) - same_crop
    historical_rows = int(
        history["unit_key"].astype(str).str.contains(":historical:", na=False).sum()
    ) if not history.empty else 0
    return {
        "scope": farm_scope,
        "supported_transition_count": len(transitions),
        "same_crop_transition_count": same_crop,
        "crop_change_transition_count": changed,
        "transition_counts": [
            {"transition": key, "count": counts[key]} for key in sorted(counts)
        ],
        "historical_split_identity_rows": historical_rows,
        "excluded_identity_note": (
            "Only same-farm, same-unit_key, consecutive-year transitions with "
            "resolved physical continuity are counted. Kanoona historical "
            "split-child identities and any changed or absent keys are excluded; "
            "no transitions are inferred across merges, splits or unresolved "
            "geometry and records are not double-counted."
        ),
        "transitions": transitions,
    }


def _payload_meta(
    paths,
    farm_scope: str,
    integrity: dict[str, Any],
) -> dict[str, Any]:
    return {
        "schema_version": "phase3-dashboard-payload-v2",
        "stage": "4B",
        "farm_scope": farm_scope,
        "farm_scope_label": (
            "All six validated farms" if farm_scope == "all" else FARM_SLUG_TO_LABEL[farm_scope]
        ),
        "generated_by": "row-crop-intelligence-dashboard/src/build_dashboard.py",
        "deterministic": True,
        "wall_clock_timestamp_embedded": False,
        "hvvi_definition": (
            "HVVI is within-paddock spatial variability: the coefficient of "
            "variation (spatial SD / spatial mean x 100) of valid paddock NDVI "
            "pixels for each eligible acquisition. It is not a crop performance, "
            "soil health or quality score."
        ),
        "narrative_query_policy": (
            "Deterministic build-time narratives and structured client-side "
            "queries only. No live LLM, external API, network AI service or "
            "additional AI infrastructure is used at runtime."
        ),
        "pasture_policy": (
            "Established pasture uses a separate Apr 1-Nov 30 calendar-window "
            "spatial HVVI and is never compared with or ranked against crop DAS "
            "HVVI. Sown pasture stays calendar NDVI context only with no HVVI."
        ),
        "phase2_integrity": integrity,
        "runtime_tables": sorted(REQUIRED_TABLES),
        "plotly": {
            "library": "plotly.js",
            "version": "3.3.1",
            "license": "MIT",
            "delivery": "inline_embedded_offline",
        },
    }


def build_payload(
    paths=None,
    farm_scope: str = "all",
    geometry: dict[str, Any] | None = None,
    tables: dict[str, pd.DataFrame] | None = None,
    integrity: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the complete deterministic dashboard payload."""

    if paths is None:
        paths = resolve_runtime_paths()
    if tables is None:
        tables = load_phase2_tables(paths)
    if integrity is None:
        integrity = verify_phase2_integrity(paths, tables)
    scoped = _filter_tables(tables, farm_scope)
    monthly_climate_all, monthly_manifest = load_monthly_climate(paths)
    if farm_scope != "all":
        monthly_climate = [
            row for row in monthly_climate_all if str(row.get("farm_slug")) == farm_scope
        ]
    else:
        monthly_climate = monthly_climate_all
    soil_depth_all = load_soil_depth_payload(paths, scoped["soil_field_context.csv"])
    daily_weather = load_daily_weather(paths, farm_scope)
    if farm_scope != "all":
        soil_depth = {
            **soil_depth_all,
            "paddock_profiles": [
                row
                for row in soil_depth_all["paddock_profiles"]
                if row.get("farm_slug") == farm_scope
            ],
            "farm_summary": [
                row
                for row in soil_depth_all["farm_summary"]
                if row.get("farm_slug") == farm_scope
            ],
        }
    else:
        soil_depth = soil_depth_all

    history = scoped["crop_history_managed.csv"]
    band_summary = scoped["hvvi_das_band_summary.csv"]
    if history.empty or band_summary.empty:
        raise ValueError(f"No validated Phase 2 rows available for farm scope {farm_scope}")

    cohorts, cohort_summary = build_cohorts(band_summary, history)
    profiles = _farm_profiles(scoped, history, cohorts)
    rotation_transitions = build_rotation_transitions(history)
    rotation_summary = summarise_rotation_transitions(
        rotation_transitions, history, farm_scope
    )

    if geometry is None:
        from dashboard_geometry import load_canonical_geometries

        geometry = load_canonical_geometries(paths, tables["crop_history_managed.csv"])
    if farm_scope != "all":
        geometry = {
            **geometry,
            "origins": {
                slug: origin
                for slug, origin in geometry.get("origins", {}).items()
                if slug == farm_scope
            },
            "features": {
                key: feat
                for key, feat in geometry.get("features", {}).items()
                if feat.get("farm_slug") == farm_scope
            },
        }
        geometry["feature_count"] = len(geometry["features"])

    soil_context_rows, soil_geometry_compatibility = annotate_soil_geometry_compatibility(
        records(scoped["soil_field_context.csv"]), geometry
    )

    overview = {
        "farm_profiles": profiles,
        "season_area_by_year": records(scoped["season_area_by_year.csv"]),
        "season_area_by_crop_year": records(scoped["season_area_by_crop_year.csv"]),
        "management_scope_by_farm_year": records(scoped["management_scope_by_farm_year.csv"]),
        "boundary_area_reconciliation": records(scoped["boundary_area_reconciliation.csv"]),
        "crop_conflicts": records(scoped["crop_conflicts_workbook_vs_runtime.csv"]),
        "merged_child_duplicate_checks": records(scoped["merged_child_duplicate_checks.csv"]),
    }
    if farm_scope != "all":
        # Farm-specific season area derived by summing existing Phase 2 area
        # values for the scoped farm; no new measurement or metric is computed.
        farm_profile = profiles[0]
        overview["season_area_by_year"] = farm_profile["season_area_by_year"]
        overview["season_area_by_year_scope"] = "aggregated_from_crop_history_managed_rows_for_farm"
        crop_year_rows: list[dict[str, Any]] = []
        grouped_cy = history.groupby(["year", "crop_history"], as_index=False).agg(
            field_years=("area_ha", "size"), area_ha=("area_ha", "sum")
        )
        for cy in grouped_cy.sort_values(["year", "crop_history"], kind="stable").itertuples(index=False):
            crop_year_rows.append(
                {
                    "year": int(cy.year),
                    "crop_history": str(cy.crop_history),
                    "field_years": int(cy.field_years),
                    "area_ha": round(float(cy.area_ha), 4),
                }
            )
        overview["season_area_by_crop_year"] = crop_year_rows
        overview["season_area_by_crop_year_scope"] = (
            "aggregated_from_crop_history_managed_rows_for_farm"
        )
        overview["boundary_area_reconciliation_scope"] = (
            "validated_phase2_global_reference_table_all_farms"
        )
        overview["merged_child_duplicate_checks_scope"] = (
            "validated_phase2_global_reference_table_all_farms"
        )
    else:
        overview["season_area_by_year_scope"] = "validated_phase2_season_area_by_year_table"
        overview["season_area_by_crop_year_scope"] = (
            "validated_phase2_season_area_by_crop_year_table"
        )
        overview["boundary_area_reconciliation_scope"] = "validated_phase2_table"
        overview["merged_child_duplicate_checks_scope"] = "validated_phase2_table"

    payload: dict[str, Any] = {
        "meta": _payload_meta(paths, farm_scope, integrity),
        "thresholds": {
            "phase2_threshold_contract": {
                "min_valid_fraction": 0.5,
                "min_valid_px": 250,
                "min_hvvi_ndvi_mean": 0.1,
                "min_hvvi_observations": 3,
                "das_hvvi_bands": [label for _, _, label in HVVI_DAS_BANDS],
                "max_hvvi_das": 179,
                "monthly_pasture_hvvi_enabled": False,
            },
            "cohort_governance": cohort_summary["thresholds"],
            "field_season_events": dict(FIELD_SEASON_EVENT_THRESHOLDS),
        },
        "palette": FINAL_PALETTE,
        "overview": overview,
        "history": {
            "managed_field_years": records(scoped["crop_history_managed.csv"]),
            "workbook_records_all": records(scoped["workbook_records_all.csv"]),
            "rotation_transitions_summary": rotation_summary,
        },
        "cohorts": cohorts,
        "cohort_summary": cohort_summary,
        "vegetation": {
            "ndvi_coverage": records(scoped["ndvi_field_year_coverage.csv"]),
            "ndvi_acquisitions": records(
                scoped["ndvi_acquisitions_all.csv"],
                KEEP_COLUMNS["ndvi_acquisitions_all.csv"],
            ),
            "hvvi_das_band_summary": records(scoped["hvvi_das_band_summary.csv"]),
            "hvvi_das_observations": records(
                scoped["hvvi_das_observations.csv"],
                KEEP_COLUMNS["hvvi_das_observations.csv"],
            ),
            "coverage_overall": records(scoped["hvvi_das_coverage_overall.csv"]),
            "coverage_by_year": records(scoped["hvvi_das_coverage_by_year.csv"]),
            "coverage_by_crop": records(scoped["hvvi_das_coverage_by_crop.csv"]),
            "pasture_established_summary": records(
                scoped["hvvi_pasture_established_calendar_summary.csv"]
            ),
            "pasture_established_observations": records(
                scoped["hvvi_pasture_established_calendar_observations.csv"],
                KEEP_COLUMNS["hvvi_pasture_established_calendar_observations.csv"],
            ),
            "pasture_scope": records(scoped["hvvi_pasture_scope.csv"]),
        },
        "environment": {
            "climate": records(scoped["climate_farm_season_context.csv"]),
            "monthly_climate": monthly_climate,
            "monthly_climate_provenance": monthly_manifest,
            "daily_weather": daily_weather,
            "soil_field_context": soil_context_rows,
            "soil_geometry_compatibility": soil_geometry_compatibility,
            "soil_property_depth_summary": records(
                scoped["soil_property_depth_summary.csv"]
            ),
            "soil_depth": soil_depth,
            "terrain_field_context": records(scoped["terrain_field_context.csv"]),
        },
        "relationships": {
            "scope_note": (
                "All-farm descriptive/exploratory context from validated Phase 2 "
                "relationship tables; no p-values, inference, causation, ranking "
                "or agronomic prescription."
            ),
            "by_crop_descriptive": records(scoped["hvvi_by_crop_descriptive.csv"]),
            "environment_associations": records(
                scoped["exploratory_hvvi_environment_associations.csv"]
            ),
            "environment_dataset": records(
                scoped["exploratory_hvvi_environment_dataset.csv"]
            ),
        },
        "geometry": geometry,
    }
    return payload


def payload_fingerprint(payload: dict[str, Any]) -> str:
    """Stable SHA-256 of the canonical payload JSON (without narratives)."""

    import json

    blob = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()
