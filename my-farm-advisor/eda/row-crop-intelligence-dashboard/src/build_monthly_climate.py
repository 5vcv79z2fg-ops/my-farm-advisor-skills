#!/usr/bin/env python3
"""Stage 3C.2 controlled monthly climate analytical extension.

This module adds one additive analytical table and a companion provenance
manifest derived from already validated canonical daily SILO inputs:

    derived/tables/monthly_climate_farm_context.csv
    reports/monthly_climate_manifest.json

It never modifies shared ``data-pipeline/`` or ``au-paddocks/`` inputs, the
approved overlay, quarantined historical revisions, the existing 25 Phase 2
tables, their ``table_manifest.json``, dashboard HTML or submission package.
No dashboard/UX work from Stage 3D is implemented here.
"""

from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from common import (  # noqa: E402
    FARM_SLUG_TO_LABEL,
    FARM_SLUG_TO_ZONE,
    FARM_SLUGS,
    YEARS,
    add_runtime_args,
    read_json,
    require_runtime_inputs,
    resolve_runtime_paths,
    sha256_file,
    under_management,
    utc_now,
    write_csv,
    write_json,
)

# ---------------------------------------------------------------------------
# Paths and stage contracts
# ---------------------------------------------------------------------------

STAGE = "3C.2"
SCHEMA_VERSION = "stage3c2-monthly-climate-v1"
MANIFEST_SCHEMA_VERSION = "stage3c2-monthly-climate-manifest-v1"
BASE_START = "2022-01-01"
BASE_END = "2026-11-30"
OVERLAY_START = "2026-12-01"
COMMON_CUTOFF = "2026-12-20"
MIN_BASE_MONTH = (2022, 1)
MAX_MONTH = (2026, 12)
EXPECTED_FARM_MONTH_ROWS = 360
EXPECTED_COMPLETE_MONTHS = 354
EXPECTED_PARTIAL_TO_CUTOFF_MONTHS = 6

OVERLAY_RELATIVE = Path("derived") / "weather_refresh" / "weather_daily_overlay.csv"
OVERLAY_MANIFEST_RELATIVE = Path("derived") / "weather_refresh" / "manifest.json"
STAGE_MANIFEST_RELATIVE = (
    Path("derived") / "cache" / "silo_refresh" / "20261221" / "stage_manifest.json"
)
QUARANTINE_SUMMARY_RELATIVE = (
    Path("stage3b2") / "refresh" / "20261221" / "quarantine_summary.json"
)
VALIDATION_REPORT_RELATIVE = (
    Path("stage3b2") / "refresh" / "20261221" / "validation_report.json"
)
QUARANTINE_CSV_RELATIVE = (
    Path("stage3b2") / "refresh" / "20261221" / "quarantine" / "historical_revisions.csv"
)
REVISED_ROWS_CSV_RELATIVE = (
    Path("stage3b2")
    / "refresh"
    / "20261221"
    / "quarantine"
    / "historical_revised_rows.csv"
)
STAGE3C2_BASELINE_RELATIVE = Path("stage3c2") / "baseline" / "baseline_manifest.json"
OUT_TABLE_RELATIVE = Path("derived") / "tables" / "monthly_climate_farm_context.csv"
OUT_MANIFEST_RELATIVE = Path("reports") / "monthly_climate_manifest.json"

CANONICAL_WEATHER_COLUMNS = (
    "date",
    "tmax_c",
    "tmin_c",
    "rain_mm",
    "tavg_c",
    "gdd_base_0",
)
RAW_COLUMNS = (
    "latitude",
    "longitude",
    "YYYY-MM-DD",
    "daily_rain",
    "daily_rain_source",
    "max_temp",
    "max_temp_source",
    "min_temp",
    "min_temp_source",
    "radiation",
    "radiation_source",
    "evap_pan",
    "evap_pan_source",
    "metadata",
)
RAW_VARIABLE_TO_COLUMN = {
    "rain": ("daily_rain", "daily_rain_source"),
    "tmax": ("max_temp", "max_temp_source"),
    "tmin": ("min_temp", "min_temp_source"),
    "radiation": ("radiation", "radiation_source"),
    "evap_pan": ("evap_pan", "evap_pan_source"),
}
RAW_VARIABLES = ("rain", "tmax", "tmin", "radiation", "evap_pan")
CANONICAL_VALUE_FOR_RAW = {
    "rain": "rain_mm",
    "tmax": "tmax_c",
    "tmin": "tmin_c",
}
METRIC_VARIABLES = ("rain", "tmax", "tmin", "tavg", "gdd_base0")

# ---------------------------------------------------------------------------
# Official SILO code definitions (verbatim, retrieved 2026-12-21)
# ---------------------------------------------------------------------------

OFFICIAL_DOCS = {
    "url": "https://longpaddock.qld.gov.au/silo/about/about-data",
    "retrieved_date": "2026-12-21",
    "page_last_updated": "2023-11-02",
    "licence": "CC BY 4.0",
    "api_endpoint": "https://www.longpaddock.qld.gov.au/cgi-bin/silo/DataDrillDataset.php",
    "product": "RXNJE",
    "dataset": "BoM Only",
    "code_definitions": {
        "25": {
            "meaning": "Interpolated from daily observations for that date.",
            "official_wording": "Interpolated from daily observations for that date.",
        },
        "42": {
            "meaning": "Satellite radiation estimate from BoM",
            "official_wording": "Satellite radiation estimate from BoM",
        },
        "75": {
            "meaning": (
                "Interpolated from the long term averages of daily observations "
                "for that day of year."
            ),
            "official_wording": (
                "Interpolated from the long term averages of daily observations "
                "for that day of year."
            ),
        },
    },
    "unknown_code_policy": (
        "Source codes outside {25, 42, 75} or blank codes are counted separately "
        "in *_code_other_days / *_code_unknown_or_blank_days and are never "
        "reinterpreted as observed values or mapped to a known SILO code."
    ),
    "documentation_note": (
        "Official SILO documentation was read on 2026-12-21; code meanings are "
        "recorded verbatim from the Interpolation issues / data codes section."
    ),
}

# Proposed Stage 3C.1 43-column monthly schema.  The final schema preserves
# all concept-level fields but makes partial-period, missing-value, scope,
# labelling and provenance semantics explicit.
PROPOSED_43_COLUMNS = [
    "farm_slug",
    "farm_label",
    "zone",
    "year",
    "month",
    "month_label",
    "period_start",
    "period_end",
    "expected_days",
    "expected_days_to_cutoff",
    "observed_days",
    "period_complete",
    "complete_to_cutoff",
    "completeness_note",
    "in_management_scope",
    "management_scope_note",
    "rain_total_mm",
    "rain_total_scope",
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
    "input_weather_date_min",
    "input_weather_date_max",
    "common_reporting_cutoff",
    "coverage_equal_across_farms",
    "history_preserved_through",
    "weather_overlay_applied",
    "weather_overlay_refresh_id",
    "source",
    "spatial_scale",
    "long_term_baseline_available",
    "limitations",
    "provenance_schema_version",
]
PROPOSED_COLUMN_COUNT = 43

# Reconciliation tolerances declared before inspecting built outputs.
TOLERANCES = {
    "monthly_vs_daily": {
        "rain_total_mm": 0.01,
        "rain_max_daily_mm": 0.01,
        "tmean_mean_c": 0.01,
        "tmax_mean_c": 0.01,
        "tmin_mean_c": 0.01,
        "tmax_max_c": 0.01,
        "tmin_min_c": 0.01,
        "gdd_base0_sum": 0.01,
        "counts": 0,
    },
    "monthly_rollup_weighted_vs_existing_climate": {
        "rain_total_mm": 0.10,
        "gdd_base0_sum": 0.10,
        "temperature_means_c": 0.02,
        "temperature_extremes_c": 0.01,
        "counts": 0,
    },
    "daily_recompute_vs_existing_climate": {
        "rain_total_mm": 0.01,
        "gdd_base0_sum": 0.01,
        "temperature_means_c": 0.01,
        "temperature_extremes_c": 0.01,
        "counts": 0,
    },
}

CLIMATE_SOURCE_BASE = (
    "SILO farm-level daily weather context from data-pipeline runtime "
    "weather_daily.csv plus approved additive overlay only after 2026-11-30; "
    "monthly aggregation is farm-level context only, not paddock-level inference"
)
SPATIAL_SCALE = "farm_level_silo_grid_context_not_paddock"
LIMITATIONS = (
    "Farm-level SILO-derived monthly context only; do not imply paddock-level "
    "climate differences unsupported by the SILO grid. No long-term anomaly, "
    "percentile or causal interpretation is calculated. Missing dates and "
    "missing daily values are never zero-filled. Partial-period rainfall totals "
    "are partial-period totals only and are never presented as complete monthly "
    "totals. December 2026 covers 2026-12-01 to 2026-12-20 (complete to the "
    "common reporting cutoff; 2026-12-21 to 2026-12-31 lie after the cutoff and "
    "are not treated as missing). SILO code 75 on 2026-12-20 tmax is a "
    "long-term day-of-year interpolated value and propagates to tavg_c and "
    "gdd_base_0 for that date."
)


def _norm_code(value: Any) -> str:
    """Normalise a raw SILO source code to a trimmed string ('' if blank)."""

    if value is None:
        return ""
    if isinstance(value, (float, np.floating)):
        if math.isnan(float(value)):
            return ""
        if float(value).is_integer():
            return str(int(value))
        return str(float(value))
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    text = str(value).strip()
    if text.lower() in {"", "nan", "none", "null", "na", "n/a"}:
        return ""
    try:
        number = float(text)
        if math.isfinite(number) and number.is_integer():
            return str(int(number))
    except ValueError:
        pass
    return text


def _float_or_nan(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return float("nan")
    return number if math.isfinite(number) else float("nan")


def _safe_round(value: float, digits: int = 2) -> float:
    if value is None or not math.isfinite(float(value)):
        return float("nan")
    return round(float(value), digits)


def _count_bool(value: Any) -> bool:
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def _month_label(year: int, month: int) -> str:
    return f"{calendar.month_name[int(month)]} {int(year)}"


def _month_key(year: int, month: int) -> str:
    return f"{int(year):04d}-{int(month):02d}"


def _iter_months() -> list[tuple[int, int]]:
    months: list[tuple[int, int]] = []
    for year in YEARS:
        for month in range(1, 13):
            if (int(year), month) < MIN_BASE_MONTH or (int(year), month) > MAX_MONTH:
                continue
            months.append((int(year), month))
    return months


def _hash_file_or_empty(path: Path) -> str:
    return sha256_file(path) if path.is_file() else ""


def _metadata_tokens(frame: pd.DataFrame) -> list[str]:
    if "metadata" not in frame.columns:
        return []
    tokens: list[str] = []
    for value in frame["metadata"].dropna().unique():
        text = str(value).strip()
        if text and text not in tokens:
            tokens.append(text)
    return sorted(tokens)


def _metadata_value(tokens: list[str], key: str) -> str:
    prefix = f"{key}="
    for token in tokens:
        if token.startswith(prefix):
            return token[len(prefix) :].strip()
    return ""


def _parse_raw_csv(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, skipinitialspace=True)
    if list(frame.columns) != list(RAW_COLUMNS):
        raise ValueError(
            f"raw SILO cache {path} columns {list(frame.columns)} do not match "
            f"expected {list(RAW_COLUMNS)}"
        )
    return frame


def _validate_raw_frame(
    frame: pd.DataFrame,
    label: str,
    expected_lat: float,
    expected_lon: float,
    min_date: str,
    max_date: str,
    expected_rows: int,
) -> dict[str, Any]:
    if len(frame) != expected_rows:
        raise ValueError(f"{label}: expected {expected_rows} rows, found {len(frame)}")
    dates = pd.to_datetime(frame["YYYY-MM-DD"], errors="coerce")
    if dates.isna().any():
        raise ValueError(f"{label}: unparseable dates")
    if dates.duplicated().any():
        raise ValueError(f"{label}: duplicate dates")
    if dates.min().strftime("%Y-%m-%d") != min_date or dates.max().strftime(
        "%Y-%m-%d"
    ) != max_date:
        raise ValueError(
            f"{label}: dates {dates.min().date()}..{dates.max().date()} do not match "
            f"{min_date}..{max_date}"
        )
    expected_days = (pd.Timestamp(max_date) - pd.Timestamp(min_date)).days + 1
    if len(frame) != expected_days:
        raise ValueError(
            f"{label}: {len(frame)} rows do not cover {expected_days} continuous days"
        )
    for col in ("latitude", "longitude"):
        vals = pd.to_numeric(frame[col], errors="coerce")
        if vals.isna().any():
            raise ValueError(f"{label}: null/non-numeric {col}")
        if not np.allclose(vals.astype(float), vals.astype(float).iloc[0], atol=1e-9):
            raise ValueError(f"{label}: {col} changes within file")
    lat = float(pd.to_numeric(frame["latitude"], errors="coerce").iloc[0])
    lon = float(pd.to_numeric(frame["longitude"], errors="coerce").iloc[0])
    if abs(lat - float(expected_lat)) > 1e-6 or abs(lon - float(expected_lon)) > 1e-6:
        raise ValueError(
            f"{label}: location ({lat}, {lon}) does not match manifest "
            f"({expected_lat}, {expected_lon})"
        )
    for variable, (value_col, code_col) in RAW_VARIABLE_TO_COLUMN.items():
        if pd.to_numeric(frame[value_col], errors="coerce").isna().any():
            raise ValueError(f"{label}: null/non-numeric {value_col}")
        codes = frame[code_col].map(_norm_code)
        if (codes == "").any():
            # Blank codes are allowed at the raw stage only if values are also
            # absent; raw SILO caches must not conceal missing metadata.
            raise ValueError(f"{label}: blank {code_col} values")
    tokens = _metadata_tokens(frame)
    if _metadata_value(tokens, "reference") != OFFICIAL_DOCS["product"]:
        raise ValueError(
            f"{label}: metadata reference={_metadata_value(tokens, 'reference')!r} "
            f"does not equal product {OFFICIAL_DOCS['product']!r}"
        )
    if _metadata_value(tokens, "dataset") != OFFICIAL_DOCS["dataset"]:
        raise ValueError(
            f"{label}: metadata dataset={_metadata_value(tokens, 'dataset')!r} "
            f"does not equal {OFFICIAL_DOCS['dataset']!r}"
        )
    extracted = _metadata_value(tokens, "extracted")
    if not extracted:
        raise ValueError(f"{label}: metadata missing extracted token")
    return {
        "rows": int(len(frame)),
        "date_min": dates.min().strftime("%Y-%m-%d"),
        "date_max": dates.max().strftime("%Y-%m-%d"),
        "lat": lat,
        "lon": lon,
        "metadata_tokens": tokens,
        "product_reference": _metadata_value(tokens, "reference"),
        "dataset": _metadata_value(tokens, "dataset"),
        "extracted": extracted,
        "elevation": _metadata_value(tokens, "elevation"),
        "code_counts": {
            variable: dict(
                sorted(Counter(frame[code_col].map(_norm_code)).items())
            )
            for variable, (_, code_col) in RAW_VARIABLE_TO_COLUMN.items()
        },
    }


def _validate_daily_values(frame: pd.DataFrame, label: str) -> None:
    tmax = frame["tmax_c"].astype(float)
    tmin = frame["tmin_c"].astype(float)
    if (tmax < tmin - 1e-9).any():
        raise ValueError(f"{label} has tmax_c < tmin_c rows")
    if (frame["rain_mm"].astype(float) < -1e-9).any():
        raise ValueError(f"{label} has negative rain_mm rows")
    expected_tavg = (tmax + tmin) / 2.0
    if not np.allclose(frame["tavg_c"].astype(float), expected_tavg, atol=1e-6, rtol=0.0):
        raise ValueError(f"{label} tavg_c does not equal (tmax_c + tmin_c) / 2")
    expected_gdd = np.maximum(0.0, frame["tavg_c"].astype(float))
    if not np.allclose(frame["gdd_base_0"].astype(float), expected_gdd, atol=1e-6, rtol=0.0):
        raise ValueError(f"{label} gdd_base_0 does not equal max(0, tavg_c)")


def _read_daily_weather(path: Path, label: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    if not path.is_file():
        raise FileNotFoundError(f"daily weather input missing: {path}")
    frame = pd.read_csv(path)
    missing = [col for col in CANONICAL_WEATHER_COLUMNS if col not in frame.columns]
    if missing:
        raise ValueError(f"{label} is missing daily weather columns: {missing}")
    frame = frame[list(CANONICAL_WEATHER_COLUMNS)].copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    for col in CANONICAL_WEATHER_COLUMNS[1:]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    if frame["date"].isna().any():
        raise ValueError(f"{label} contains unparseable dates")
    if frame[list(CANONICAL_WEATHER_COLUMNS[1:])].isna().any().any():
        raise ValueError(f"{label} contains null/non-numeric weather values")
    if frame["date"].duplicated().any():
        raise ValueError(f"{label} contains duplicate dates")
    frame = frame.sort_values("date", kind="stable").reset_index(drop=True)
    date_min = frame["date"].min().strftime("%Y-%m-%d")
    date_max = frame["date"].max().strftime("%Y-%m-%d")
    expected_days = (frame["date"].max() - frame["date"].min()).days + 1
    if len(frame) != expected_days:
        raise ValueError(
            f"{label} has {len(frame)} rows but {expected_days} calendar days "
            f"between {date_min} and {date_max}"
        )
    _validate_daily_values(frame, label)
    return frame, {
        "path": str(path),
        "rows": int(len(frame)),
        "date_min": date_min,
        "date_max": date_max,
        "sha256": sha256_file(path),
        "size_bytes": int(path.stat().st_size),
    }


def load_weather_inputs(
    paths,
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame, dict[str, Any]]:
    """Load and strictly validate canonical base weather plus approved overlay."""

    base_weather: dict[str, pd.DataFrame] = {}
    base_info: dict[str, dict[str, Any]] = {}
    for slug in FARM_SLUGS:
        path = paths.farms_root / slug / "derived" / "tables" / "weather_daily.csv"
        frame, info = _read_daily_weather(path, f"base weather {slug}")
        base_weather[slug] = frame
        base_info[slug] = info
        if info["date_min"] != BASE_START or info["date_max"] != BASE_END:
            raise ValueError(
                f"base weather {slug} must cover {BASE_START}..{BASE_END}, found "
                f"{info['date_min']}..{info['date_max']}"
            )

    overlay_path = paths.project_root / OVERLAY_RELATIVE
    manifest_path = paths.project_root / OVERLAY_MANIFEST_RELATIVE
    if not overlay_path.is_file() or not manifest_path.is_file():
        raise FileNotFoundError(
            "approved additive weather overlay and manifest are required for "
            "Stage 3C.2 monthly climate"
        )
    manifest = read_json(manifest_path)
    if not isinstance(manifest, dict):
        raise ValueError("approved weather overlay manifest is not a JSON object")
    if manifest.get("mode") != "additive_only_after_history_cutoff":
        raise ValueError(f"unsupported overlay mode: {manifest.get('mode')!r}")
    if manifest.get("product") != OFFICIAL_DOCS["product"]:
        raise ValueError(f"overlay product must be RXNJE, got {manifest.get('product')!r}")
    if str(manifest.get("history_preserved_through", "")) != BASE_END:
        raise ValueError("overlay history_preserved_through must equal 2026-11-30")
    if str(manifest.get("common_reporting_cutoff", "")) != COMMON_CUTOFF:
        raise ValueError("overlay common_reporting_cutoff must equal 2026-12-20")
    overlay_sha = sha256_file(overlay_path)
    if manifest.get("overlay", {}).get("sha256") != overlay_sha:
        raise ValueError("approved weather overlay SHA-256 does not match manifest")
    manifest_sha = sha256_file(manifest_path)

    overlay = pd.read_csv(overlay_path, dtype={"farm_slug": str})
    expected_overlay_columns = ("farm_slug",) + CANONICAL_WEATHER_COLUMNS
    if list(overlay.columns) != list(expected_overlay_columns):
        raise ValueError(
            f"overlay columns {list(overlay.columns)} do not match "
            f"{list(expected_overlay_columns)}"
        )
    overlay["date"] = pd.to_datetime(overlay["date"], errors="coerce")
    for col in CANONICAL_WEATHER_COLUMNS[1:]:
        overlay[col] = pd.to_numeric(overlay[col], errors="coerce")
    if overlay["farm_slug"].isna().any() or overlay["date"].isna().any():
        raise ValueError("overlay has missing farm_slug or date")
    if overlay[list(CANONICAL_WEATHER_COLUMNS[1:])].isna().any().any():
        raise ValueError("overlay has null/non-numeric weather values")
    if overlay.duplicated(["farm_slug", "date"]).any():
        raise ValueError("overlay has duplicate farm/date rows")
    if set(overlay["farm_slug"].unique()) != set(FARM_SLUGS):
        raise ValueError("overlay must cover all six farms exactly")
    if (overlay["date"] <= pd.Timestamp(BASE_END)).any():
        raise ValueError("overlay contains dates on or before preserved history")
    if (overlay["date"] > pd.Timestamp(COMMON_CUTOFF)).any():
        raise ValueError("overlay contains dates after common reporting cutoff")

    merged_by_farm: dict[str, pd.DataFrame] = {}
    farm_summaries: dict[str, dict[str, Any]] = {}
    manifest_farms = manifest.get("farms", {}) or {}
    for slug in FARM_SLUGS:
        farm_overlay = overlay[overlay["farm_slug"] == slug].sort_values(
            "date", kind="stable"
        )
        if farm_overlay.empty:
            raise ValueError(f"overlay has no rows for {slug}")
        if farm_overlay["date"].min().strftime("%Y-%m-%d") != OVERLAY_START:
            raise ValueError(f"overlay for {slug} must start on {OVERLAY_START}")
        if farm_overlay["date"].max().strftime("%Y-%m-%d") != COMMON_CUTOFF:
            raise ValueError(f"overlay for {slug} must end on {COMMON_CUTOFF}")
        farm_manifest = manifest_farms.get(slug)
        if not isinstance(farm_manifest, dict):
            raise ValueError(f"overlay manifest missing farm entry for {slug}")
        if farm_manifest.get("baseline_weather_sha256") != base_info[slug]["sha256"]:
            raise ValueError(
                f"base weather table for {slug} differs from overlay manifest hash"
            )
        approved = farm_manifest.get("approved_overlay", {}) or {}
        if int(approved.get("rows", -1)) != len(farm_overlay):
            raise ValueError(f"approved overlay row count mismatch for {slug}")
        if str(approved.get("min_date", "")) != OVERLAY_START or str(
            approved.get("max_date", "")
        ) != COMMON_CUTOFF:
            raise ValueError(f"approved overlay date range mismatch for {slug}")
        merged = pd.concat(
            [
                base_weather[slug][list(CANONICAL_WEATHER_COLUMNS)],
                farm_overlay[list(CANONICAL_WEATHER_COLUMNS)],
            ],
            ignore_index=True,
        ).sort_values("date", kind="stable").reset_index(drop=True)
        if merged["date"].duplicated().any():
            raise ValueError(f"merged weather for {slug} has duplicate dates")
        expected_days = (merged["date"].max() - merged["date"].min()).days + 1
        if len(merged) != expected_days:
            raise ValueError(f"merged weather for {slug} is not continuous")
        _validate_daily_values(merged, f"merged weather {slug}")
        if len(merged) != 1815:
            raise ValueError(
                f"merged weather for {slug} expected 1815 daily rows, found {len(merged)}"
            )
        merged_by_farm[slug] = merged
        farm_summaries[slug] = {
            "base": base_info[slug],
            "overlay_manifest_entry": {
                "cache_filename": str(farm_manifest.get("cache_filename", "")),
                "raw_relative_path": str(farm_manifest.get("raw_relative_path", "")),
                "raw_sha256": str(farm_manifest.get("raw_sha256", "")),
                "baseline_raw_sha256": str(
                    farm_manifest.get("baseline_raw_sha256", "")
                ),
                "lat": _float_or_nan(farm_manifest.get("lat")),
                "lon": _float_or_nan(farm_manifest.get("lon")),
                "baseline_weather_sha256": str(
                    farm_manifest.get("baseline_weather_sha256", "")
                ),
                "source_code_summary": farm_manifest.get("source_code_summary", {}),
                "historical_diff": {
                    key: value
                    for key, value in (
                        farm_manifest.get("historical_diff", {}) or {}
                    ).items()
                    if key not in {"changes", "affected_dates"}
                },
            },
            "overlay_rows": int(len(farm_overlay)),
            "overlay_date_min": OVERLAY_START,
            "overlay_date_max": COMMON_CUTOFF,
            "merged_rows": int(len(merged)),
            "merged_date_min": merged["date"].min().strftime("%Y-%m-%d"),
            "merged_date_max": merged["date"].max().strftime("%Y-%m-%d"),
        }

    total_overlay_rows = int(len(overlay))
    if total_overlay_rows != 120:
        raise ValueError(f"overlay expected 120 rows, found {total_overlay_rows}")
    meta: dict[str, Any] = {
        "base_weather_by_farm": base_info,
        "overlay": {
            "path": str(overlay_path),
            "relative_path": str(OVERLAY_RELATIVE),
            "manifest_path": str(manifest_path),
            "relative_manifest_path": str(OVERLAY_MANIFEST_RELATIVE),
            "sha256": overlay_sha,
            "manifest_sha256": manifest_sha,
            "rows": total_overlay_rows,
            "date_min": OVERLAY_START,
            "date_max": COMMON_CUTOFF,
            "refresh_id": str(manifest.get("refresh_id", "")),
            "refresh_date": str(manifest.get("refresh_date", "")),
            "mode": str(manifest.get("mode", "")),
            "product": str(manifest.get("product", "")),
            "history_preserved_through": BASE_END,
            "common_reporting_cutoff": COMMON_CUTOFF,
            "coverage_equal_across_farms": bool(
                manifest.get("coverage_equal_across_farms")
            ),
            "per_farm_rows": {
                slug: int(farm_summaries[slug]["overlay_rows"])
                for slug in FARM_SLUGS
            },
        },
        "farms": farm_summaries,
        "merged_daily_rows": int(sum(len(df) for df in merged_by_farm.values())),
    }
    if not meta["overlay"]["coverage_equal_across_farms"]:
        raise ValueError("overlay coverage_equal_across_farms is not true")
    return merged_by_farm, overlay, meta


def _compare_raw_series(
    left: pd.DataFrame, right: pd.DataFrame, left_col: str, right_col: str
) -> dict[str, Any]:
    left_frame = left[["YYYY-MM-DD", left_col]].rename(
        columns={left_col: "_left_value"}
    )
    right_frame = right[["YYYY-MM-DD", right_col]].rename(
        columns={right_col: "_right_value"}
    )
    joined = left_frame.merge(right_frame, on="YYYY-MM-DD", how="inner")
    diffs = (
        joined["_left_value"].astype(float) - joined["_right_value"].astype(float)
    ).abs()
    return {
        "compared_rows": int(len(joined)),
        "max_abs_diff": float(diffs.max()) if len(joined) else 0.0,
        "changed_rows": int((diffs > 1e-9).sum()),
    }


def load_and_validate_raw_provenance(
    paths,
    weather_by_farm: dict[str, pd.DataFrame],
    weather_meta: dict[str, Any],
    overlay: pd.DataFrame,
) -> tuple[dict[tuple[str, str, str], dict[str, Any]], dict[str, Any]]:
    """Validate original and staged raw caches and build verified provenance.

    Original contemporaneous raw caches are the only source of base-period
    source codes.  Staged later-download caches are used only for overlaid
    dates and never contribute historical codes.
    """

    stage_manifest_path = paths.project_root / STAGE_MANIFEST_RELATIVE
    if not stage_manifest_path.is_file():
        raise FileNotFoundError(f"stage manifest missing: {stage_manifest_path}")
    stage_manifest = read_json(stage_manifest_path)
    stage_manifest_sha = sha256_file(stage_manifest_path)
    if stage_manifest.get("refresh_date") != "2026-12-21":
        raise ValueError("stage manifest refresh_date must be 2026-12-21")
    if stage_manifest.get("refresh_id") != "20261221":
        raise ValueError("stage manifest refresh_id must be 20261221")
    if stage_manifest.get("request", {}).get("product") != OFFICIAL_DOCS["product"]:
        raise ValueError("stage manifest request product must be RXNJE")
    stage_farms = stage_manifest.get("farms", {}) or {}

    quarantine_summary_path = paths.project_root / QUARANTINE_SUMMARY_RELATIVE
    validation_report_path = paths.project_root / VALIDATION_REPORT_RELATIVE
    if not quarantine_summary_path.is_file() or not validation_report_path.is_file():
        raise FileNotFoundError(
            "Stage 3B.2 quarantine summary and validation report are required"
        )
    quarantine_summary = read_json(quarantine_summary_path)
    validation_report = read_json(validation_report_path)
    if quarantine_summary.get("refresh_id") != "20261221":
        raise ValueError("quarantine summary refresh_id mismatch")
    if int(quarantine_summary.get("value_changes", -1)) != 718:
        raise ValueError("quarantine summary value_changes must be 718")
    if int(quarantine_summary.get("source_code_changes", -1)) != 0:
        raise ValueError("quarantine summary source_code_changes must be 0")
    if bool(quarantine_summary.get("historical_revisions_applied", True)):
        raise ValueError("quarantine summary says revisions were applied")
    if not bool(validation_report.get("validation_passed")):
        raise ValueError("Stage 3B.2 validation report did not pass")
    if validation_report.get("errors"):
        raise ValueError("Stage 3B.2 validation report contains errors")
    hist_check = validation_report.get("historical_check", {}) or {}
    if bool(hist_check.get("historical_revisions_applied", True)):
        raise ValueError("validation report says historical revisions were applied")
    if int(hist_check.get("historical_value_changes", -1)) != 718:
        raise ValueError("validation report historical value changes must be 718")
    if int(hist_check.get("historical_source_code_changes", -1)) != 0:
        raise ValueError("validation report historical source code changes must be 0")
    if validation_report.get("common_reporting_cutoff") != COMMON_CUTOFF:
        raise ValueError("validation report cutoff mismatch")

    raw_dir = paths.shared_root / "au-paddocks" / "weather" / "raw"
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"original raw SILO cache directory missing: {raw_dir}")
    raw_provenance: dict[tuple[str, str, str], dict[str, Any]] = {}
    raw_summary: dict[str, Any] = {
        "original_raw_dir": str(raw_dir),
        "original_caches": {},
        "staged_caches": {},
        "stage_manifest": {
            "path": str(stage_manifest_path),
            "relative_path": str(STAGE_MANIFEST_RELATIVE),
            "sha256": stage_manifest_sha,
            "refresh_id": "20261221",
            "refresh_date": "2026-12-21",
        },
        "quarantine_evidence": {
            "summary_path": str(quarantine_summary_path),
            "summary_relative_path": str(QUARANTINE_SUMMARY_RELATIVE),
            "summary_sha256": sha256_file(quarantine_summary_path),
            "validation_report_path": str(validation_report_path),
            "validation_report_relative_path": str(VALIDATION_REPORT_RELATIVE),
            "validation_report_sha256": sha256_file(validation_report_path),
            "quarantine_csv_path": str(
                paths.project_root / QUARANTINE_CSV_RELATIVE
            ),
            "quarantine_csv_sha256": _hash_file_or_empty(
                paths.project_root / QUARANTINE_CSV_RELATIVE
            ),
            "revised_rows_csv_path": str(
                paths.project_root / REVISED_ROWS_CSV_RELATIVE
            ),
            "revised_rows_csv_sha256": _hash_file_or_empty(
                paths.project_root / REVISED_ROWS_CSV_RELATIVE
            ),
            "reported_value_changes": int(quarantine_summary.get("value_changes", 0)),
            "reported_source_code_changes": int(
                quarantine_summary.get("source_code_changes", 0)
            ),
            "recomputed_value_changes": 0,
            "recomputed_source_code_changes": 0,
            "historical_revisions_applied": False,
            "historical_dates_contaminated_into_monthly": False,
            "affected_farms": sorted(
                str(v) for v in quarantine_summary.get("affected_farms", [])
            ),
            "affected_variables": sorted(
                str(v) for v in quarantine_summary.get("affected_variables", [])
            ),
            "affected_date_count": len(quarantine_summary.get("affected_dates", [])),
        },
        "overlay_retained_value_checks": {},
        "base_retained_value_checks": {},
        "historical_revision_diff_by_farm": {},
    }

    total_value_changes = 0
    total_code_changes = 0
    for slug in FARM_SLUGS:
        farm_meta = weather_meta["farms"][slug]
        entry = farm_meta["overlay_manifest_entry"]
        cache_filename = entry["cache_filename"]
        if not cache_filename:
            raise ValueError(f"manifest missing cache_filename for {slug}")
        original_path = raw_dir / cache_filename
        if not original_path.is_file():
            raise FileNotFoundError(f"original raw cache missing for {slug}: {original_path}")
        original_sha = sha256_file(original_path)
        if entry["baseline_raw_sha256"] != original_sha:
            raise ValueError(
                f"original raw cache SHA for {slug} differs from overlay manifest "
                "baseline_raw_sha256"
            )
        original_frame = _parse_raw_csv(original_path)
        original_validation = _validate_raw_frame(
            original_frame,
            f"original raw {slug}",
            entry["lat"],
            entry["lon"],
            BASE_START,
            BASE_END,
            1795,
        )
        original_validation.update(
            {
                "path": str(original_path),
                "sha256": original_sha,
                "size_bytes": int(original_path.stat().st_size),
                "source_kind": "original_contemporaneous",
            }
        )

        stage_entry = stage_farms.get(slug, {}) or {}
        staged_rel = str(stage_entry.get("raw_relative_path", ""))
        if not staged_rel:
            raise ValueError(f"stage manifest missing raw_relative_path for {slug}")
        staged_path = paths.project_root / staged_rel
        if not staged_path.is_file():
            raise FileNotFoundError(f"staged raw cache missing for {slug}: {staged_path}")
        staged_sha = sha256_file(staged_path)
        if stage_entry.get("raw_sha256") != staged_sha:
            raise ValueError(f"staged raw cache SHA for {slug} differs from stage manifest")
        if int(stage_entry.get("raw_bytes", -1)) != int(staged_path.stat().st_size):
            raise ValueError(f"staged raw cache byte size for {slug} differs from manifest")
        if entry["raw_sha256"] != staged_sha:
            raise ValueError(
                f"staged raw cache SHA for {slug} differs from overlay manifest raw_sha256"
            )
        if stage_entry.get("cache_filename") != cache_filename:
            raise ValueError(f"staged cache_filename mismatch for {slug}")
        staged_frame = _parse_raw_csv(staged_path)
        staged_validation = _validate_raw_frame(
            staged_frame,
            f"staged raw {slug}",
            entry["lat"],
            entry["lon"],
            BASE_START,
            COMMON_CUTOFF,
            1815,
        )
        staged_validation.update(
            {
                "path": str(staged_path),
                "relative_path": staged_rel,
                "sha256": staged_sha,
                "size_bytes": int(staged_path.stat().st_size),
                "source_kind": "refresh_download",
            }
        )
        if staged_validation["extracted"] != "20261221":
            raise ValueError(
                f"staged raw cache extracted token for {slug} is not 20261221"
            )
        if staged_validation["product_reference"] != OFFICIAL_DOCS["product"]:
            raise ValueError(f"staged raw product reference mismatch for {slug}")
        if staged_validation["dataset"] != OFFICIAL_DOCS["dataset"]:
            raise ValueError(f"staged raw dataset mismatch for {slug}")

        # Base retained values must match the original contemporaneous raw cache.
        base_canonical = weather_by_farm[slug]
        base_slice = base_canonical[
            base_canonical["date"] <= pd.Timestamp(BASE_END)
        ].copy()
        base_slice["YYYY-MM-DD"] = base_slice["date"].dt.strftime("%Y-%m-%d")
        base_checks: dict[str, Any] = {}
        for variable, canonical_col in CANONICAL_VALUE_FOR_RAW.items():
            value_col, _ = RAW_VARIABLE_TO_COLUMN[variable]
            check = _compare_raw_series(
                original_frame, base_slice, value_col, canonical_col
            )
            if check["compared_rows"] != 1795 or check["changed_rows"] != 0:
                raise ValueError(
                    f"original raw {variable} values for {slug} do not match canonical "
                    f"base weather: {check}"
                )
            base_checks[variable] = check

        # Overlay retained values must match the staged later download on only
        # the approved overlay dates.
        overlay_dates = overlay[overlay["farm_slug"] == slug].copy()
        overlay_dates["YYYY-MM-DD"] = overlay_dates["date"].dt.strftime("%Y-%m-%d")
        overlay_checks: dict[str, Any] = {}
        for variable, canonical_col in CANONICAL_VALUE_FOR_RAW.items():
            value_col, _ = RAW_VARIABLE_TO_COLUMN[variable]
            check = _compare_raw_series(
                staged_frame, overlay_dates, value_col, canonical_col
            )
            if check["compared_rows"] != 20 or check["changed_rows"] != 0:
                raise ValueError(
                    f"staged raw {variable} values for {slug} do not match retained "
                    f"overlay: {check}"
                )
            overlay_checks[variable] = check

        # Historical revisions between original and later staged download are
        # recomputed and must equal the quarantined 718 / 0 evidence.
        staged_history = staged_frame[
            staged_frame["YYYY-MM-DD"] <= BASE_END
        ].copy()
        diff_by_var: dict[str, Any] = {}
        farm_value_changes = 0
        farm_code_changes = 0
        for variable, (value_col, code_col) in RAW_VARIABLE_TO_COLUMN.items():
            value_check = _compare_raw_series(
                original_frame, staged_history, value_col, value_col
            )
            code_compare = _compare_raw_series(
                original_frame, staged_history, code_col, code_col
            )
            farm_value_changes += value_check["changed_rows"]
            farm_code_changes += code_compare["changed_rows"]
            diff_by_var[variable] = {
                "value_changes": value_check["changed_rows"],
                "max_value_abs_diff": value_check["max_abs_diff"],
                "source_code_changes": code_compare["changed_rows"],
            }
        total_value_changes += farm_value_changes
        total_code_changes += farm_code_changes
        if farm_code_changes != 0:
            raise ValueError(
                f"quarantined historical source-code changes for {slug} must be 0"
            )
        raw_summary["historical_revision_diff_by_farm"][slug] = {
            "value_changes": farm_value_changes,
            "source_code_changes": farm_code_changes,
            "by_variable": diff_by_var,
        }

        # Build the date-scoped verified provenance lookup.  Historical dates
        # ONLY receive original contemporaneous codes; overlay dates ONLY receive
        # staged refresh codes.  Radiation/evap codes are captured for audit but
        # are not used in monthly metrics.
        base_rows = original_frame.set_index("YYYY-MM-DD")
        staged_rows = staged_frame.set_index("YYYY-MM-DD")
        for date_str, row in base_rows.iterrows():
            for variable, (value_col, code_col) in RAW_VARIABLE_TO_COLUMN.items():
                raw_provenance[(slug, variable, str(date_str))] = {
                    "raw_code": _norm_code(row[code_col]),
                    "raw_value": float(pd.to_numeric(row[value_col], errors="coerce")),
                    "source_kind": "original_contemporaneous",
                    "source_sha256": original_sha,
                    "metadata_verified": True,
                    "extracted": original_validation["extracted"],
                    "product_reference": original_validation["product_reference"],
                    "dataset": original_validation["dataset"],
                }
        for _, overlay_row in overlay_dates.iterrows():
            date_str = str(overlay_row["YYYY-MM-DD"])
            if date_str not in staged_rows.index:
                raise ValueError(f"staged raw missing approved overlay date {date_str}")
            row = staged_rows.loc[date_str]
            for variable, (value_col, code_col) in RAW_VARIABLE_TO_COLUMN.items():
                raw_provenance[(slug, variable, date_str)] = {
                    "raw_code": _norm_code(row[code_col]),
                    "raw_value": float(pd.to_numeric(row[value_col], errors="coerce")),
                    "source_kind": "refresh_download",
                    "source_sha256": staged_sha,
                    "metadata_verified": True,
                    "extracted": staged_validation["extracted"],
                    "product_reference": staged_validation["product_reference"],
                    "dataset": staged_validation["dataset"],
                }

        raw_summary["original_caches"][slug] = original_validation
        raw_summary["staged_caches"][slug] = staged_validation
        raw_summary["base_retained_value_checks"][slug] = base_checks
        raw_summary["overlay_retained_value_checks"][slug] = overlay_checks

    if total_value_changes != 718 or total_code_changes != 0:
        raise ValueError(
            "recomputed historical quarantine mismatch: "
            f"value_changes={total_value_changes}, source_code_changes={total_code_changes}"
        )
    raw_summary["quarantine_evidence"]["recomputed_value_changes"] = total_value_changes
    raw_summary["quarantine_evidence"][
        "recomputed_source_code_changes"
    ] = total_code_changes
    raw_summary["total_base_raw_rows"] = int(
        sum(v["rows"] for v in raw_summary["original_caches"].values())
    )
    raw_summary["total_staged_raw_rows"] = int(
        sum(v["rows"] for v in raw_summary["staged_caches"].values())
    )
    raw_summary["base_raw_code_counts"] = {
        slug: raw_summary["original_caches"][slug]["code_counts"]
        for slug in FARM_SLUGS
    }
    raw_summary["staged_raw_code_counts"] = {
        slug: raw_summary["staged_caches"][slug]["code_counts"]
        for slug in FARM_SLUGS
    }
    return raw_provenance, raw_summary


# ---------------------------------------------------------------------------
# Source-quality provenance adjudication (pure, unit-testable)
# ---------------------------------------------------------------------------

PROVENANCE_STATUSES = (
    "verified_original_contemporaneous",
    "verified_refresh_download",
    "verified_mixed_sources",
    "unverified",
    "unavailable",
    "metadata_unknown",
)
KNOWN_CODES = tuple(sorted(OFFICIAL_DOCS["code_definitions"].keys()))


def adjudicate_source_quality_metadata(
    variable: str,
    canonical_value: Any,
    raw_code: Any,
    metadata_verified: bool,
    source_kind: str,
    *,
    expected_source_kind: str | None = None,
    raw_value: Any = None,
    product_reference: str | None = None,
    dataset: str | None = None,
    value_tolerance: float = 1e-9,
) -> dict[str, Any]:
    """Adjudicate one daily observation's source-quality metadata.

    Critical rules:
    * Matching canonical and raw values alone never establishes verified
      source metadata.
    * Later refresh-download codes are only valid for overlay dates; base dates
      must carry original contemporaneous metadata.
    * Codes outside the official {25, 42, 75} set (or blank codes) are tracked
      separately and never reinterpreted as observed values.
    * Missing canonical values are ``unavailable``; missing/invalid metadata is
      ``metadata_unknown`` or ``unverified`` depending on whether metadata is
      absent or present-but-failing validation.
    """

    code = _norm_code(raw_code)
    value = _float_or_nan(canonical_value)
    raw_val = _float_or_nan(raw_value)
    base = {
        "variable": str(variable),
        "code": code,
        "source_kind": str(source_kind or ""),
        "metadata_verified": bool(metadata_verified),
        "code_status": "unknown",
        "status": "metadata_unknown",
        "reason": "",
    }
    if math.isnan(value):
        base.update({"status": "unavailable", "reason": "canonical_value_unavailable"})
        return base
    if not code:
        base.update(
            {
                "status": "metadata_unknown",
                "code_status": "unknown_or_blank",
                "reason": "source_code_blank_or_missing",
            }
        )
        return base
    if code not in OFFICIAL_DOCS["code_definitions"]:
        base.update(
            {
                "status": "metadata_unknown",
                "code_status": "other",
                "reason": "unknown_silo_source_code",
            }
        )
        return base
    base["code_status"] = "known"
    if not metadata_verified:
        base.update({"status": "unverified", "reason": "metadata_not_verified"})
        return base
    if source_kind not in {"original_contemporaneous", "refresh_download"}:
        base.update({"status": "unverified", "reason": "unsupported_source_kind"})
        return base
    if expected_source_kind is not None and source_kind != expected_source_kind:
        base.update(
            {"status": "unverified", "reason": "source_kind_mismatch_for_date_region"}
        )
        return base
    if product_reference is not None and product_reference != OFFICIAL_DOCS["product"]:
        base.update(
            {"status": "unverified", "reason": "product_reference_mismatch"}
        )
        return base
    if dataset is not None and dataset != OFFICIAL_DOCS["dataset"]:
        base.update({"status": "unverified", "reason": "dataset_mismatch"})
        return base
    if not math.isnan(raw_val) and abs(raw_val - value) > value_tolerance:
        base.update(
            {
                "status": "unverified",
                "reason": "raw_value_differs_from_canonical_value",
            }
        )
        return base
    status = (
        "verified_original_contemporaneous"
        if source_kind == "original_contemporaneous"
        else "verified_refresh_download"
    )
    base.update({"status": status, "reason": "verified_metadata_and_value"})
    return base


def adjudicate_derived_quality_metadata(
    variable: str,
    canonical_value: Any,
    parent_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Propagate parent provenance to derived tavg_c / gdd_base_0.

    If either parent is unavailable, unverified or metadata-unknown the derived
    value carries the same limitation.  Code 75 on any parent is inherited and
    exposed through parent code fields so tavg/GDD rows disclose the limitation.
    """

    value = _float_or_nan(canonical_value)
    parent_codes = {str(rec.get("code", "")) for rec in parent_records}
    parent_statuses = [str(rec.get("status", "")) for rec in parent_records]
    result: dict[str, Any] = {
        "variable": str(variable),
        "code": "",
        "parent_codes": sorted(parent_codes),
        "source_kind": "",
        "metadata_verified": False,
        "code_status": "known",
        "status": "unverified",
        "reason": "",
    }
    if any(code == "" for code in parent_codes) or any(
        rec.get("code_status") in {"other", "unknown_or_blank"}
        for rec in parent_records
    ):
        result["code_status"] = (
            "unknown_or_blank"
            if any(code == "" for code in parent_codes)
            else "other"
        )
    if math.isnan(value) or any(s == "unavailable" for s in parent_statuses):
        result.update({"status": "unavailable", "reason": "derived_value_unavailable"})
        return result
    if any(s == "unverified" for s in parent_statuses):
        result.update(
            {"status": "unverified", "reason": "parent_provenance_unverified"}
        )
        return result
    if any(s == "metadata_unknown" for s in parent_statuses):
        result.update(
            {
                "status": "metadata_unknown",
                "reason": "parent_source_metadata_unknown_or_unknown_code",
            }
        )
        return result
    verified_parents = {
        "verified_original_contemporaneous",
        "verified_refresh_download",
        "verified_mixed_sources",
    }
    if not parent_statuses or any(s not in verified_parents for s in parent_statuses):
        result.update(
            {"status": "unverified", "reason": "parent_provenance_incomplete"}
        )
        return result
    if all(s == "verified_original_contemporaneous" for s in parent_statuses):
        result["status"] = "verified_original_contemporaneous"
        result["source_kind"] = "original_contemporaneous"
        result["metadata_verified"] = True
        result["reason"] = "verified_derived_from_verified_parents"
    elif all(s == "verified_refresh_download" for s in parent_statuses):
        result["status"] = "verified_refresh_download"
        result["source_kind"] = "refresh_download"
        result["metadata_verified"] = True
        result["reason"] = "verified_derived_from_verified_parents"
    else:
        result["status"] = "verified_mixed_sources"
        result["source_kind"] = "mixed"
        result["metadata_verified"] = True
        result["reason"] = "verified_derived_from_mixed_verified_parent_sources"
    return result


def summarise_quality_status(statuses: list[str]) -> str:
    """Summarise day-level provenance statuses into one row-level status."""

    counts = Counter(statuses)
    observed = len(statuses)
    if observed == 0 or counts.get("unavailable", 0) == observed:
        return "unavailable"
    verified_total = sum(
        counts.get(status, 0)
        for status in (
            "verified_original_contemporaneous",
            "verified_refresh_download",
            "verified_mixed_sources",
        )
    )
    if verified_total == observed:
        if counts.get("verified_mixed_sources", 0):
            return "verified_mixed_sources"
        if counts.get("verified_original_contemporaneous", 0) == observed:
            return "original_contemporaneous_verified"
        if counts.get("verified_refresh_download", 0) == observed:
            return "refresh_download_verified"
        return "verified_mixed_sources"
    if verified_total > 0:
        return "partially_verified"
    if counts.get("unverified", 0) > 0:
        return "unverified"
    if counts.get("metadata_unknown", 0) > 0:
        return "metadata_unknown"
    if counts.get("unavailable", 0) > 0:
        return "unavailable"
    return "unverified"


# ---------------------------------------------------------------------------
# Monthly completeness, aggregation and provenance summarisation
# ---------------------------------------------------------------------------


def month_bounds(year: int, month: int, cutoff: str = COMMON_CUTOFF) -> dict[str, Any]:
    year = int(year)
    month = int(month)
    last_day = calendar.monthrange(year, month)[1]
    start = pd.Timestamp(year=year, month=month, day=1)
    calendar_end = pd.Timestamp(year=year, month=month, day=last_day)
    cutoff_ts = pd.Timestamp(cutoff)
    if start > cutoff_ts:
        effective_end: pd.Timestamp | None = None
        expected_to_cutoff = 0
    else:
        effective_end = min(calendar_end, cutoff_ts)
        expected_to_cutoff = int((effective_end - start).days) + 1
    expected_calendar = int(last_day)
    return {
        "year": year,
        "month": month,
        "month_name": calendar.month_name[month],
        "month_key": f"{year:04d}-{month:02d}",
        "month_start": start,
        "month_end_calendar": calendar_end,
        "effective_end": effective_end,
        "expected_days_calendar": expected_calendar,
        "expected_days_to_cutoff": expected_to_cutoff,
        "post_cutoff_calendar_days": expected_calendar - expected_to_cutoff,
    }


def _aggregate_valid_values(values: np.ndarray) -> dict[str, Any]:
    valid = values[~np.isnan(values)]
    return {
        "valid_count": int(len(valid)),
        "missing_count": int(len(values) - len(valid)),
        "values": valid,
    }


def aggregate_month_metrics(
    month_df: pd.DataFrame,
    year: int,
    month: int,
    cutoff: str = COMMON_CUTOFF,
) -> dict[str, Any]:
    """Aggregate one farm-month from daily rows without zero-filling.

    All calculations use daily observations: monthly temperature means are
    means of daily values (observation-weighted), and monthly GDD is the sum of
    daily ``max(0, tavg_c)`` rather than a monthly-mean approximation.  Missing
    daily values are counted and excluded, never replaced with zero.
    """

    bounds = month_bounds(year, month, cutoff)
    if bounds["expected_days_to_cutoff"] <= 0:
        return {}
    frame = month_df.copy()
    if "date" in frame.columns:
        frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    else:
        frame["date"] = pd.NaT
    start = bounds["month_start"]
    effective_end = bounds["effective_end"]
    mask = (
        frame["date"].notna()
        & (frame["date"] >= start)
        & (frame["date"] <= effective_end)
    )
    period_df = frame.loc[mask].sort_values("date", kind="stable")
    observed_dates = [
        ts.strftime("%Y-%m-%d") for ts in pd.to_datetime(period_df["date"])
    ]
    expected_dates = pd.date_range(start, effective_end, freq="D")
    expected_strs = [ts.strftime("%Y-%m-%d") for ts in expected_dates]
    observed_set = set(observed_dates)
    missing_dates = [d for d in expected_strs if d not in observed_set]
    observed_days = int(len(period_df))
    expected_calendar = int(bounds["expected_days_calendar"])
    expected_to_cutoff = int(bounds["expected_days_to_cutoff"])
    calendar_complete = bool(observed_days == expected_calendar)
    complete_to_cutoff = bool(observed_days == expected_to_cutoff)
    partial_month_to_cutoff = bool(expected_to_cutoff < expected_calendar)

    if observed_days == 0:
        completeness_status = "no_data"
    elif missing_dates:
        completeness_status = "incomplete_with_missing_dates"
    elif calendar_complete:
        completeness_status = "complete_calendar_month"
    elif complete_to_cutoff:
        completeness_status = "partial_month_complete_to_cutoff"
    else:
        completeness_status = "incomplete"

    rain_series = pd.to_numeric(period_df.get("rain_mm"), errors="coerce").to_numpy(
        dtype=float
    ) if "rain_mm" in period_df.columns else np.full(observed_days, np.nan)
    tmax_series = pd.to_numeric(period_df.get("tmax_c"), errors="coerce").to_numpy(
        dtype=float
    ) if "tmax_c" in period_df.columns else np.full(observed_days, np.nan)
    tmin_series = pd.to_numeric(period_df.get("tmin_c"), errors="coerce").to_numpy(
        dtype=float
    ) if "tmin_c" in period_df.columns else np.full(observed_days, np.nan)
    tavg_series = pd.to_numeric(period_df.get("tavg_c"), errors="coerce").to_numpy(
        dtype=float
    ) if "tavg_c" in period_df.columns else np.full(observed_days, np.nan)
    # GDD is always derived as the sum of daily max(0, tavg), never from a
    # monthly mean.  The validated daily table carries gdd_base_0 as well; a
    # NaN in either tavg_c or gdd_base_0 is treated as a missing daily value.
    if "gdd_base_0" in period_df.columns:
        gdd_input = pd.to_numeric(period_df["gdd_base_0"], errors="coerce").to_numpy(
            dtype=float
        )
        gdd_series = np.where(
            np.isnan(tavg_series) | np.isnan(gdd_input),
            np.nan,
            np.maximum(0.0, tavg_series),
        )
    else:
        gdd_series = np.maximum(0.0, tavg_series)

    rain_valid = _aggregate_valid_values(rain_series)
    tmax_valid = _aggregate_valid_values(tmax_series)
    tmin_valid = _aggregate_valid_values(tmin_series)
    tavg_valid = _aggregate_valid_values(tavg_series)
    gdd_valid = _aggregate_valid_values(gdd_series)

    def _safe_sum(values: np.ndarray) -> float:
        return _safe_round(float(np.sum(values)), 2) if len(values) else float("nan")

    def _safe_mean(values: np.ndarray) -> float:
        return _safe_round(float(np.mean(values)), 2) if len(values) else float("nan")

    def _safe_max(values: np.ndarray) -> float:
        return _safe_round(float(np.max(values)), 2) if len(values) else float("nan")

    def _safe_min(values: np.ndarray) -> float:
        return _safe_round(float(np.min(values)), 2) if len(values) else float("nan")

    rain_vals = rain_valid["values"]
    tmax_vals = tmax_valid["values"]
    tmin_vals = tmin_valid["values"]
    tavg_vals = tavg_valid["values"]
    gdd_vals = gdd_valid["values"]

    rain_total = _safe_sum(rain_vals)
    if len(rain_vals) == 0:
        rain_scope = "unavailable"
    elif (
        missing_dates
        or rain_valid["missing_count"] > 0
        or partial_month_to_cutoff
    ):
        rain_scope = (
            "partial_to_cutoff_complete"
            if (
                not missing_dates
                and rain_valid["missing_count"] == 0
                and complete_to_cutoff
                and partial_month_to_cutoff
            )
            else "partial_available_values_only"
        )
    else:
        rain_scope = "complete_calendar_month"

    return {
        **bounds,
        "observed_days": observed_days,
        "days_with_missing_dates": int(len(missing_dates)),
        "missing_dates": ";".join(missing_dates),
        "calendar_month_complete": calendar_complete,
        "complete_to_cutoff": complete_to_cutoff,
        "partial_month_to_cutoff": partial_month_to_cutoff,
        "completeness_status": completeness_status,
        "valid_days_rain": rain_valid["valid_count"],
        "missing_value_days_rain": rain_valid["missing_count"],
        "valid_days_tmax": tmax_valid["valid_count"],
        "missing_value_days_tmax": tmax_valid["missing_count"],
        "valid_days_tmin": tmin_valid["valid_count"],
        "missing_value_days_tmin": tmin_valid["missing_count"],
        "valid_days_tavg": tavg_valid["valid_count"],
        "missing_value_days_tavg": tavg_valid["missing_count"],
        "valid_days_gdd_base0": gdd_valid["valid_count"],
        "missing_value_days_gdd_base0": gdd_valid["missing_count"],
        "rain_total_mm": rain_total,
        "rain_total_scope": rain_scope,
        "rain_total_is_complete_month_total": bool(
            rain_scope == "complete_calendar_month"
            and calendar_complete
            and not missing_dates
            and rain_valid["missing_count"] == 0
        ),
        "rain_days_ge_1mm": int((rain_vals >= 1.0).sum()) if len(rain_vals) else 0,
        "rain_max_daily_mm": _safe_max(rain_vals),
        "tmean_mean_c": _safe_mean(tavg_vals),
        "tmax_mean_c": _safe_mean(tmax_vals),
        "tmin_mean_c": _safe_mean(tmin_vals),
        "tmax_max_c": _safe_max(tmax_vals),
        "tmin_min_c": _safe_min(tmin_vals),
        "gdd_base0_sum": _safe_sum(gdd_vals),
        "days_tmax_ge_30c": int((tmax_vals >= 30.0).sum()) if len(tmax_vals) else 0,
        "days_tmax_ge_35c": int((tmax_vals >= 35.0).sum()) if len(tmax_vals) else 0,
        "days_tmin_le_0c": int((tmin_vals <= 0.0).sum()) if len(tmin_vals) else 0,
    }


# ---------------------------------------------------------------------------
# Per-month provenance summaries
# ---------------------------------------------------------------------------

VERIFIED_STATUSES = {
    "verified_original_contemporaneous",
    "verified_refresh_download",
    "verified_mixed_sources",
}


def _source_day_record(
    slug: str,
    variable: str,
    date_str: str,
    canonical_value: Any,
    raw_provenance: dict[tuple[str, str, str], dict[str, Any]],
) -> dict[str, Any]:
    expected_kind = (
        "original_contemporaneous"
        if pd.Timestamp(date_str) <= pd.Timestamp(BASE_END)
        else "refresh_download"
    )
    prov = raw_provenance.get((slug, variable, date_str))
    if prov is None:
        return adjudicate_source_quality_metadata(
            variable,
            canonical_value,
            None,
            False,
            "missing",
            expected_source_kind=expected_kind,
        )
    return adjudicate_source_quality_metadata(
        variable,
        canonical_value,
        prov.get("raw_code"),
        bool(prov.get("metadata_verified")),
        str(prov.get("source_kind", "")),
        expected_source_kind=expected_kind,
        raw_value=prov.get("raw_value"),
        product_reference=prov.get("product_reference"),
        dataset=prov.get("dataset"),
    )


def _provenance_columns_for_variable(
    variable: str, records: list[dict[str, Any]], derived: bool
) -> dict[str, Any]:
    status_counts = Counter(str(rec.get("status", "")) for rec in records)
    statuses = [str(rec.get("status", "")) for rec in records]
    out: dict[str, Any] = {
        f"{variable}_quality_status": summarise_quality_status(statuses)
    }
    for status in PROVENANCE_STATUSES:
        out[f"{variable}_{status}_days"] = int(status_counts.get(status, 0))

    code_25 = 0
    code_42 = 0
    code_75 = 0
    other = 0
    unknown_blank = 0
    for rec in records:
        status = str(rec.get("status", ""))
        verified = status in VERIFIED_STATUSES
        if not derived:
            code = str(rec.get("code", ""))
            code_status = str(rec.get("code_status", ""))
            if code_status == "other" or (
                code and code not in OFFICIAL_DOCS["code_definitions"]
            ):
                other += 1
            elif code_status == "unknown_or_blank" or not code:
                unknown_blank += 1
            elif verified:
                if code == "25":
                    code_25 += 1
                elif code == "42":
                    code_42 += 1
                elif code == "75":
                    code_75 += 1
                else:
                    other += 1
        else:
            parent_codes = {
                str(code)
                for code in (rec.get("parent_codes", []) or [])
                if str(code) != ""
            }
            has_blank = any(
                str(code) == "" for code in (rec.get("parent_codes", []) or [])
            )
            if has_blank or rec.get("code_status") == "unknown_or_blank":
                unknown_blank += 1
            if any(
                code not in OFFICIAL_DOCS["code_definitions"] for code in parent_codes
            ) or rec.get("code_status") == "other":
                other += 1
            if verified:
                if "25" in parent_codes:
                    code_25 += 1
                if "42" in parent_codes:
                    code_42 += 1
                if "75" in parent_codes:
                    code_75 += 1
    if derived:
        out[f"{variable}_parent_code_25_days"] = int(code_25)
        out[f"{variable}_parent_code_42_days"] = int(code_42)
        out[f"{variable}_inherited_code_75_days"] = int(code_75)
        out[f"{variable}_parent_code_other_days"] = int(other)
        out[f"{variable}_parent_code_unknown_or_blank_days"] = int(unknown_blank)
    else:
        out[f"{variable}_code_25_days"] = int(code_25)
        out[f"{variable}_code_42_days"] = int(code_42)
        out[f"{variable}_code_75_days"] = int(code_75)
        out[f"{variable}_code_other_days"] = int(other)
        out[f"{variable}_code_unknown_or_blank_days"] = int(unknown_blank)
    return out


def build_month_provenance(
    slug: str,
    period_df: pd.DataFrame,
    raw_provenance: dict[tuple[str, str, str], dict[str, Any]],
) -> dict[str, Any]:
    """Build all per-variable quality columns for one observed month."""

    dated = period_df.copy()
    if "date" in dated.columns:
        dated["date"] = pd.to_datetime(dated["date"], errors="coerce")
    else:
        dated["date"] = pd.NaT
    dated = dated[dated["date"].notna()].sort_values("date", kind="stable")
    records: dict[str, list[dict[str, Any]]] = {
        variable: [] for variable in METRIC_VARIABLES
    }
    for _, row in dated.iterrows():
        date_str = pd.Timestamp(row["date"]).strftime("%Y-%m-%d")
        rain_record = _source_day_record(
            slug, "rain", date_str, row.get("rain_mm"), raw_provenance
        )
        tmax_record = _source_day_record(
            slug, "tmax", date_str, row.get("tmax_c"), raw_provenance
        )
        tmin_record = _source_day_record(
            slug, "tmin", date_str, row.get("tmin_c"), raw_provenance
        )
        records["rain"].append(rain_record)
        records["tmax"].append(tmax_record)
        records["tmin"].append(tmin_record)
        tavg_value = row.get("tavg_c")
        gdd_value = row.get("gdd_base_0")
        if (
            gdd_value is None or not math.isfinite(_float_or_nan(gdd_value))
        ) and math.isfinite(_float_or_nan(tavg_value)):
            gdd_value = max(0.0, _float_or_nan(tavg_value))
        records["tavg"].append(
            adjudicate_derived_quality_metadata(
                "tavg", tavg_value, [tmax_record, tmin_record]
            )
        )
        records["gdd_base0"].append(
            adjudicate_derived_quality_metadata(
                "gdd_base0", gdd_value, [tmax_record, tmin_record]
            )
        )

    out: dict[str, Any] = {}
    for variable in ("rain", "tmax", "tmin"):
        out.update(
            _provenance_columns_for_variable(variable, records[variable], derived=False)
        )
    for variable in ("tavg", "gdd_base0"):
        out.update(
            _provenance_columns_for_variable(variable, records[variable], derived=True)
        )
    output_order = ["rain", "tmax", "tmin", "tavg", "gdd_base0"]
    ordered: dict[str, Any] = {}
    for variable in output_order:
        prefix = f"{variable}_"
        for key in list(out.keys()):
            if key.startswith(prefix) and key not in ordered:
                ordered[key] = out[key]
    return ordered


def _completeness_note(metrics: dict[str, Any]) -> str:
    status = metrics["completeness_status"]
    start = metrics["month_start"].strftime("%Y-%m-%d")
    effective_end = metrics["effective_end"].strftime("%Y-%m-%d")
    if status == "complete_calendar_month":
        return ""
    if status == "partial_month_complete_to_cutoff":
        day_after = (
            metrics["effective_end"] + pd.Timedelta(days=1)
        ).strftime("%Y-%m-%d")
        month_end = metrics["month_end_calendar"].strftime("%Y-%m-%d")
        return (
            f"Partial month: {start} to {effective_end} is complete to common "
            f"reporting cutoff {COMMON_CUTOFF} ({metrics['observed_days']} of "
            f"{metrics['expected_days_to_cutoff']} expected days); {day_after} to "
            f"{month_end} lie after the cutoff and are not treated as missing."
        )
    if metrics["missing_dates"]:
        return (
            f"Observed {metrics['observed_days']} of "
            f"{metrics['expected_days_to_cutoff']} expected days through "
            f"{effective_end}; missing dates: {metrics['missing_dates']}; metrics "
            "cover available dates only and missing dates/values are not zero-filled."
        )
    return (
        f"Observed {metrics['observed_days']} of "
        f"{metrics['expected_days_to_cutoff']} expected days through {effective_end}; "
        "metrics cover available dates only."
    )


def build_monthly_table(
    weather_by_farm: dict[str, pd.DataFrame],
    raw_provenance: dict[tuple[str, str, str], dict[str, Any]],
    weather_meta: dict[str, Any],
) -> pd.DataFrame:
    """Aggregate daily farm weather into the additive monthly table."""

    rows: list[dict[str, Any]] = []
    overlay_refresh_id = str(weather_meta["overlay"].get("refresh_id", ""))
    for slug in FARM_SLUGS:
        merged = weather_by_farm[slug]
        input_min = merged["date"].min().strftime("%Y-%m-%d")
        input_max = merged["date"].max().strftime("%Y-%m-%d")
        for year, month in _iter_months():
            bounds = month_bounds(year, month, COMMON_CUTOFF)
            if bounds["expected_days_to_cutoff"] <= 0:
                continue
            metrics = aggregate_month_metrics(merged, year, month, COMMON_CUTOFF)
            if not metrics:
                continue
            start = bounds["month_start"]
            effective_end = bounds["effective_end"]
            mask = (merged["date"] >= start) & (merged["date"] <= effective_end)
            period_df = merged.loc[mask].sort_values("date", kind="stable")
            prov = build_month_provenance(slug, period_df, raw_provenance)
            month_name = metrics["month_name"]
            day_to_cutoff = metrics["effective_end"].day
            day_calendar_end = metrics["month_end_calendar"].day
            if metrics["partial_month_to_cutoff"]:
                rainfall_label = (
                    f"{month_name} rainfall · 1–{day_to_cutoff} {month_name}"
                )
            else:
                rainfall_label = (
                    f"{month_name} rainfall · 1–{day_calendar_end} {month_name}"
                )
            if int(year) == 2026:
                ytd_label = "2026 year to date · 20 December 2026"
            else:
                ytd_label = f"{year} year to date · 31 December {year}"
            in_scope = bool(under_management(slug, int(year)))
            row: dict[str, Any] = {
                "farm_slug": slug,
                "farm_label": FARM_SLUG_TO_LABEL[slug],
                "zone": FARM_SLUG_TO_ZONE[slug],
                "year": int(year),
                "month": int(month),
                "month_name": month_name,
                "month_key": metrics["month_key"],
                "month_start": metrics["month_start"].strftime("%Y-%m-%d"),
                "month_end_calendar": metrics["month_end_calendar"].strftime(
                    "%Y-%m-%d"
                ),
                "period_end_effective": metrics["effective_end"].strftime("%Y-%m-%d"),
                "expected_days_calendar": int(metrics["expected_days_calendar"]),
                "expected_days_to_cutoff": int(metrics["expected_days_to_cutoff"]),
                "observed_days": int(metrics["observed_days"]),
                "days_with_missing_dates": int(metrics["days_with_missing_dates"]),
                "post_cutoff_calendar_days": int(metrics["post_cutoff_calendar_days"]),
                "calendar_month_complete": bool(metrics["calendar_month_complete"]),
                "complete_to_cutoff": bool(metrics["complete_to_cutoff"]),
                "partial_month_to_cutoff": bool(metrics["partial_month_to_cutoff"]),
                "completeness_status": metrics["completeness_status"],
                "completeness_note": _completeness_note(metrics),
                "missing_dates": metrics["missing_dates"],
                "in_management_scope": in_scope,
                "management_scope_note": (
                    "farm in management scope for this year"
                    if in_scope
                    else "farm outside management scope for this year; climate context only"
                ),
                "valid_days_rain": int(metrics["valid_days_rain"]),
                "missing_value_days_rain": int(metrics["missing_value_days_rain"]),
                "valid_days_tmax": int(metrics["valid_days_tmax"]),
                "missing_value_days_tmax": int(metrics["missing_value_days_tmax"]),
                "valid_days_tmin": int(metrics["valid_days_tmin"]),
                "missing_value_days_tmin": int(metrics["missing_value_days_tmin"]),
                "valid_days_tavg": int(metrics["valid_days_tavg"]),
                "missing_value_days_tavg": int(metrics["missing_value_days_tavg"]),
                "valid_days_gdd_base0": int(metrics["valid_days_gdd_base0"]),
                "missing_value_days_gdd_base0": int(
                    metrics["missing_value_days_gdd_base0"]
                ),
                "rain_total_mm": metrics["rain_total_mm"],
                "rain_total_scope": metrics["rain_total_scope"],
                "rain_total_is_complete_month_total": bool(
                    metrics["rain_total_is_complete_month_total"]
                ),
                "rain_days_ge_1mm": int(metrics["rain_days_ge_1mm"]),
                "rain_max_daily_mm": metrics["rain_max_daily_mm"],
                "tmean_mean_c": metrics["tmean_mean_c"],
                "tmax_mean_c": metrics["tmax_mean_c"],
                "tmin_mean_c": metrics["tmin_mean_c"],
                "tmax_max_c": metrics["tmax_max_c"],
                "tmin_min_c": metrics["tmin_min_c"],
                "gdd_base0_sum": metrics["gdd_base0_sum"],
                "days_tmax_ge_30c": int(metrics["days_tmax_ge_30c"]),
                "days_tmax_ge_35c": int(metrics["days_tmax_ge_35c"]),
                "days_tmin_le_0c": int(metrics["days_tmin_le_0c"]),
                "rainfall_reporting_label": rainfall_label,
                "year_to_date_reporting_label": ytd_label,
                "temperature_reconciliation_method": (
                    "observation_weighted_daily_values_not_unweighted_monthly_means"
                ),
                "gdd_method": "sum_daily_max(0,tavg_c)_not_monthly_mean_derived",
                "input_weather_date_min": input_min,
                "input_weather_date_max": input_max,
                "common_reporting_cutoff": COMMON_CUTOFF,
                "coverage_equal_across_farms": bool(
                    weather_meta["overlay"].get("coverage_equal_across_farms")
                ),
                "history_preserved_through": BASE_END,
                "weather_overlay_applied": True,
                "weather_overlay_refresh_id": overlay_refresh_id,
                "source": CLIMATE_SOURCE_BASE,
                "spatial_scale": SPATIAL_SCALE,
                "long_term_baseline_available": False,
                "anomaly_calculated": False,
                "rain_percentile_calculated": False,
                "limitations": LIMITATIONS,
                "provenance_schema_version": SCHEMA_VERSION,
            }
            row.update(prov)
            rows.append(row)
    out = pd.DataFrame(rows)
    if len(out) == 0:
        raise ValueError("monthly climate aggregation produced no rows")
    farm_order = {slug: index for index, slug in enumerate(FARM_SLUGS)}
    out["_farm_order"] = out["farm_slug"].map(farm_order)
    out = (
        out.sort_values(["_farm_order", "year", "month"], kind="stable")
        .drop(columns=["_farm_order"])
        .reset_index(drop=True)
    )
    return out


# ---------------------------------------------------------------------------
# Reconciliation against daily observations and existing seasonal/calendar table
# ---------------------------------------------------------------------------

RECONCILIATION_METRIC_COLUMNS = (
    "rain_total_mm",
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
)
COUNT_METRICS = {
    "rain_days_ge_1mm",
    "days_tmax_ge_30c",
    "days_tmax_ge_35c",
    "days_tmin_le_0c",
}


def _round2(value: float) -> float:
    if value is None or not math.isfinite(float(value)):
        return float("nan")
    return round(float(value), 2)


def _direct_climate_summary(
    frame: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp
) -> dict[str, Any]:
    """Independent observation-weighted direct daily recomputation."""

    sub = frame[(frame["date"] >= start) & (frame["date"] <= end)].sort_values(
        "date", kind="stable"
    )
    observed = int(len(sub))
    rain = pd.to_numeric(sub["rain_mm"], errors="coerce").dropna().to_numpy(float)
    tmax = pd.to_numeric(sub["tmax_c"], errors="coerce").dropna().to_numpy(float)
    tmin = pd.to_numeric(sub["tmin_c"], errors="coerce").dropna().to_numpy(float)
    tavg = pd.to_numeric(sub["tavg_c"], errors="coerce").dropna().to_numpy(float)
    # Daily GDD recomputed from daily tavg; never monthly mean temperature.
    gdd = np.maximum(0.0, tavg)
    return {
        "observed_days": observed,
        "rain_total_mm": _round2(np.sum(rain)) if len(rain) else float("nan"),
        "rain_days_ge_1mm": int(np.sum(rain >= 1.0)) if len(rain) else 0,
        "rain_max_daily_mm": _round2(np.max(rain)) if len(rain) else float("nan"),
        "tmean_mean_c": _round2(np.mean(tavg)) if len(tavg) else float("nan"),
        "tmax_mean_c": _round2(np.mean(tmax)) if len(tmax) else float("nan"),
        "tmin_mean_c": _round2(np.mean(tmin)) if len(tmin) else float("nan"),
        "tmax_max_c": _round2(np.max(tmax)) if len(tmax) else float("nan"),
        "tmin_min_c": _round2(np.min(tmin)) if len(tmin) else float("nan"),
        "gdd_base0_sum": _round2(np.sum(gdd)) if len(gdd) else float("nan"),
        "days_tmax_ge_30c": int(np.sum(tmax >= 30.0)) if len(tmax) else 0,
        "days_tmax_ge_35c": int(np.sum(tmax >= 35.0)) if len(tmax) else 0,
        "days_tmin_le_0c": int(np.sum(tmin <= 0.0)) if len(tmin) else 0,
    }


def reconcile_monthly_to_daily(
    monthly: pd.DataFrame, weather_by_farm: dict[str, pd.DataFrame]
) -> dict[str, Any]:
    """Compare every monthly row against direct daily recomputation."""

    tolerance = TOLERANCES["monthly_vs_daily"]
    max_diffs: dict[str, float] = {col: 0.0 for col in RECONCILIATION_METRIC_COLUMNS}
    max_diffs["observed_days"] = 0.0
    mismatches: list[dict[str, Any]] = []
    checked = 0
    for row in monthly.to_dict(orient="records"):
        slug = str(row["farm_slug"])
        year = int(row["year"])
        month = int(row["month"])
        bounds = month_bounds(year, month, COMMON_CUTOFF)
        direct = _direct_climate_summary(
            weather_by_farm[slug],
            bounds["month_start"],
            bounds["effective_end"],
        )
        checked += 1
        observed_diff = abs(int(row["observed_days"]) - int(direct["observed_days"]))
        max_diffs["observed_days"] = max(max_diffs["observed_days"], float(observed_diff))
        if observed_diff != 0:
            mismatches.append(
                {
                    "farm_slug": slug,
                    "month_key": row["month_key"],
                    "metric": "observed_days",
                    "monthly_value": row["observed_days"],
                    "daily_value": direct["observed_days"],
                    "abs_diff": observed_diff,
                    "tolerance": 0,
                }
            )
        for metric in RECONCILIATION_METRIC_COLUMNS:
            table_value = row.get(metric)
            direct_value = direct.get(metric)
            table_num = _float_or_nan(table_value)
            direct_num = _float_or_nan(direct_value)
            if math.isnan(table_num) and math.isnan(direct_num):
                diff = 0.0
            elif math.isnan(table_num) or math.isnan(direct_num):
                diff = float("inf")
            else:
                diff = abs(table_num - direct_num)
            if math.isfinite(diff):
                max_diffs[metric] = max(max_diffs[metric], float(diff))
            allowed = 0 if metric in COUNT_METRICS else float(tolerance[metric])
            if diff > allowed + 1e-12:
                mismatches.append(
                    {
                        "farm_slug": slug,
                        "month_key": row["month_key"],
                        "metric": metric,
                        "monthly_value": table_value,
                        "daily_value": direct_value,
                        "abs_diff": diff if math.isfinite(diff) else str(diff),
                        "tolerance": allowed,
                    }
                )
    return {
        "method": "monthly_metrics_recomputed_from_daily_observations",
        "rows_checked": checked,
        "expected_rows": EXPECTED_FARM_MONTH_ROWS,
        "tolerances": tolerance,
        "max_abs_diff_by_metric": max_diffs,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches[:50],
        "passed": len(mismatches) == 0 and checked == EXPECTED_FARM_MONTH_ROWS,
    }


def _period_expected_days(year: int, period: str) -> int:
    if period == "calendar_year":
        return 366 if calendar.isleap(int(year)) else 365
    if period == "growing_season_apr_nov":
        return 244
    raise ValueError(f"unknown period {period}")


def reconcile_monthly_to_existing_climate(
    monthly: pd.DataFrame, weather_by_farm: dict[str, pd.DataFrame], climate_path: Path
) -> dict[str, Any]:
    """Reconcile monthly table with existing seasonal/calendar summaries.

    Temperature comparisons use observation-weighted daily calculations:
    monthly means are weighted by each month's valid daily observation count
    (equivalently, direct daily recomputation is used); an unweighted mean of
    monthly means is not used.
    """

    if not climate_path.is_file():
        return {
            "available": False,
            "passed": False,
            "error": f"existing climate table not found: {climate_path}",
        }
    existing = pd.read_csv(climate_path)
    if len(existing) != 60:
        return {
            "available": True,
            "passed": False,
            "rows_checked": int(len(existing)),
            "error": f"existing climate table expected 60 rows, found {len(existing)}",
            "mismatches": [],
        }
    direct_tol = TOLERANCES["daily_recompute_vs_existing_climate"]
    rollup_tol = TOLERANCES["monthly_rollup_weighted_vs_existing_climate"]
    max_direct: dict[str, float] = {col: 0.0 for col in ("expected_days",) + RECONCILIATION_METRIC_COLUMNS}
    max_rollup: dict[str, float] = {col: 0.0 for col in ("expected_days",) + RECONCILIATION_METRIC_COLUMNS}
    max_direct["observed_days"] = 0.0
    max_rollup["observed_days"] = 0.0
    mmax_direct: list[dict[str, Any]] = []
    mmax_rollup: list[dict[str, Any]] = []
    rows_checked = 0
    unweighted_vs_weighted: list[dict[str, Any]] = []

    def _tolerance_for(metric: str, table: dict[str, Any]) -> float:
        if metric in COUNT_METRICS:
            return 0.0
        if metric in {"rain_total_mm", "gdd_base0_sum"}:
            return float(table[metric])
        if metric in {"tmean_mean_c", "tmax_mean_c", "tmin_mean_c"}:
            return float(table["temperature_means_c"])
        return float(table["temperature_extremes_c"])

    for row in existing.to_dict(orient="records"):
        slug = str(row["farm_slug"])
        year = int(row["year"])
        period = str(row["period"])
        start = pd.Timestamp(str(row["period_start"]))
        end = min(pd.Timestamp(str(row["period_end"])), pd.Timestamp(COMMON_CUTOFF))
        direct = _direct_climate_summary(weather_by_farm[slug], start, end)
        expected_days = _period_expected_days(year, period)
        rows_checked += 1

        month_mask = (
            (monthly["farm_slug"] == slug)
            & (monthly["year"] == year)
            & (monthly["month_start"] >= row["period_start"])
            & (monthly["month_end_calendar"] <= row["period_end"])
        )
        mrows = monthly.loc[month_mask]
        if mrows.empty:
            mmax_rollup.append(
                {
                    "farm_slug": slug,
                    "year": year,
                    "period": period,
                    "metric": "monthly_rows",
                    "abs_diff": "no_monthly_rows",
                }
            )
            continue

        def _weighted_mean(metric: str, valid_col: str) -> float:
            values = pd.to_numeric(mrows[metric], errors="coerce").to_numpy(float)
            weights = pd.to_numeric(mrows[valid_col], errors="coerce").to_numpy(float)
            mask = (~np.isnan(values)) & (~np.isnan(weights)) & (weights > 0)
            if not mask.any():
                return float("nan")
            return float(np.sum(values[mask] * weights[mask]) / np.sum(weights[mask]))

        rollup = {
            "observed_days": int(
                pd.to_numeric(mrows["observed_days"], errors="coerce").sum()
            ),
            "rain_total_mm": _round2(
                pd.to_numeric(mrows["rain_total_mm"], errors="coerce").sum()
            ),
            "rain_days_ge_1mm": int(
                pd.to_numeric(mrows["rain_days_ge_1mm"], errors="coerce").sum()
            ),
            "rain_max_daily_mm": _round2(
                pd.to_numeric(mrows["rain_max_daily_mm"], errors="coerce").max()
            ),
            "tmean_mean_c": _round2(_weighted_mean("tmean_mean_c", "valid_days_tavg")),
            "tmax_mean_c": _round2(_weighted_mean("tmax_mean_c", "valid_days_tmax")),
            "tmin_mean_c": _round2(_weighted_mean("tmin_mean_c", "valid_days_tmin")),
            "tmax_max_c": _round2(
                pd.to_numeric(mrows["tmax_max_c"], errors="coerce").max()
            ),
            "tmin_min_c": _round2(
                pd.to_numeric(mrows["tmin_min_c"], errors="coerce").min()
            ),
            "gdd_base0_sum": _round2(
                pd.to_numeric(mrows["gdd_base0_sum"], errors="coerce").sum()
            ),
            "days_tmax_ge_30c": int(
                pd.to_numeric(mrows["days_tmax_ge_30c"], errors="coerce").sum()
            ),
            "days_tmax_ge_35c": int(
                pd.to_numeric(mrows["days_tmax_ge_35c"], errors="coerce").sum()
            ),
            "days_tmin_le_0c": int(
                pd.to_numeric(mrows["days_tmin_le_0c"], errors="coerce").sum()
            ),
        }

        # Evidence that unweighted month means are not the reconciliation method.
        unweighted_tmean = _round2(
            pd.to_numeric(mrows["tmean_mean_c"], errors="coerce").mean()
        )
        weighted_tmean = _round2(
            _weighted_mean("tmean_mean_c", "valid_days_tavg")
        )
        unweighted_vs_weighted.append(
            {
                "farm_slug": slug,
                "year": year,
                "period": period,
                "unweighted_monthly_mean_c": unweighted_tmean,
                "observation_weighted_mean_c": weighted_tmean,
                "difference_c": (
                    abs(unweighted_tmean - weighted_tmean)
                    if math.isfinite(_float_or_nan(unweighted_tmean))
                    and math.isfinite(_float_or_nan(weighted_tmean))
                    else float("nan")
                ),
            }
        )

        def _check_value(
            metric: str,
            table_value: Any,
            recomputed_value: Any,
            tolerance: float,
            direct_compare: bool,
        ) -> None:
            table_num = _float_or_nan(table_value)
            comp_num = _float_or_nan(recomputed_value)
            if math.isnan(table_num) and math.isnan(comp_num):
                diff = 0.0
            elif math.isnan(table_num) or math.isnan(comp_num):
                diff = float("inf")
            else:
                diff = abs(table_num - comp_num)
            target = max_direct if direct_compare else max_rollup
            if math.isfinite(diff):
                target[metric] = max(target[metric], float(diff))
            if diff > tolerance + 1e-12:
                record = {
                    "farm_slug": slug,
                    "year": year,
                    "period": period,
                    "metric": metric,
                    "existing_value": table_value,
                    "recomputed_value": recomputed_value,
                    "abs_diff": diff if math.isfinite(diff) else str(diff),
                    "tolerance": tolerance,
                }
                (mmax_direct if direct_compare else mmax_rollup).append(record)

        for metric in ("expected_days", "observed_days"):
            table_value = row.get(metric)
            expected_metric = (
                expected_days if metric == "expected_days" else direct["observed_days"]
            )
            _check_value(metric, table_value, expected_metric, 0.0, True)
            _check_value(
                metric,
                table_value,
                expected_days if metric == "expected_days" else rollup[metric],
                0.0,
                False,
            )
        for metric in RECONCILIATION_METRIC_COLUMNS:
            _check_value(
                metric,
                row.get(metric),
                direct.get(metric),
                _tolerance_for(metric, direct_tol),
                True,
            )
            _check_value(
                metric,
                row.get(metric),
                rollup.get(metric),
                _tolerance_for(metric, rollup_tol),
                False,
            )

    max_unweighted_diff = max(
        (
            abs(float(item["difference_c"]))
            for item in unweighted_vs_weighted
            if math.isfinite(_float_or_nan(item["difference_c"]))
        ),
        default=0.0,
    )
    return {
        "available": True,
        "method": (
            "observation_weighted_daily_values_for_temperature_not_unweighted_"
            "monthly_means"
        ),
        "rows_checked": rows_checked,
        "expected_rows": 60,
        "tolerances": {
            "daily_recompute_vs_existing_climate": direct_tol,
            "monthly_rollup_weighted_vs_existing_climate": rollup_tol,
        },
        "daily_recompute_max_abs_diff_by_metric": max_direct,
        "monthly_rollup_weighted_max_abs_diff_by_metric": max_rollup,
        "daily_recompute_mismatch_count": len(mmax_direct),
        "monthly_rollup_mismatch_count": len(mmax_rollup),
        "daily_recompute_mismatches": mmax_direct[:50],
        "monthly_rollup_mismatches": mmax_rollup[:50],
        "unweighted_monthly_mean_max_abs_difference_c": max_unweighted_diff,
        "unweighted_method_used_for_reconciliation": False,
        "passed": (
            rows_checked == 60
            and len(mmax_direct) == 0
            and len(mmax_rollup) == 0
        ),
    }


# ---------------------------------------------------------------------------
# Baseline / unchanged-outputs verification
# ---------------------------------------------------------------------------


def _is_stage3d_presentation_path(baseline_path: str) -> bool:
    """Return True for dashboard presentation/package files rebuilt in Stage 3D.

    The Stage 3C.2 snapshot remains untouched. Stage 3D/3E rebuilds the dashboard
    HTML, per-view dashboard reports/provenance and the exported submission package;
    those are presentation outputs, never analytical inputs. Every analytical table,
    weather overlay, quarantine artefact and shared input must still match exactly.
    """

    path = str(baseline_path or "")
    if path.startswith("project/dashboard/"):
        return True
    if path.startswith("project/submission_package/"):
        return True
    if path.startswith("project/reports/"):
        name = path[len("project/reports/"):]
        if name.startswith("dashboard_build_report_") and name.endswith(".json"):
            return True
        if name.startswith("dashboard_provenance_") and name.endswith(".json"):
            return True
    return False


def verify_stage3c2_baseline(paths) -> dict[str, Any]:
    """Verify pre-build Stage 3C.2 snapshot analytical files are byte-identical.

    Stage 3D/3E presentation outputs (dashboard HTML, dashboard build reports and
    provenance, submission package export) are reported separately and do not fail
    the analytical baseline check.
    """

    manifest_path = paths.project_root / STAGE3C2_BASELINE_RELATIVE
    if not manifest_path.is_file():
        return {
            "available": False,
            "passed": True,
            "reason": "Stage 3C.2 baseline snapshot not present",
            "baseline_manifest_path": str(manifest_path),
        }
    manifest = read_json(manifest_path)
    files = manifest.get("files", []) or []
    changed: list[dict[str, Any]] = []
    missing: list[str] = []
    checked = 0
    for entry in files:
        source = Path(str(entry.get("source_path", "")))
        expected_sha = str(entry.get("sha256", ""))
        checked += 1
        if not source.is_file():
            missing.append(str(entry.get("baseline_path", source)))
            continue
        actual = sha256_file(source)
        if actual != expected_sha:
            changed.append(
                {
                    "baseline_path": str(entry.get("baseline_path", "")),
                    "source_path": str(source),
                    "expected_sha256": expected_sha,
                    "actual_sha256": actual,
                }
            )
    analytical_changed = [
        entry
        for entry in changed
        if not _is_stage3d_presentation_path(entry.get("baseline_path", ""))
    ]
    presentation_changed = [
        entry
        for entry in changed
        if _is_stage3d_presentation_path(entry.get("baseline_path", ""))
    ]
    table_entries = [
        e
        for e in files
        if str(e.get("baseline_path", "")).startswith("project/derived/tables/")
    ]
    table_manifest_entries = [
        e
        for e in files
        if str(e.get("baseline_path", "")) == "project/reports/table_manifest.json"
    ]
    return {
        "available": True,
        "passed": len(analytical_changed) == 0 and len(missing) == 0,
        "baseline_manifest_path": str(manifest_path),
        "baseline_manifest_sha256": sha256_file(manifest_path),
        "files_checked": checked,
        "files_unchanged": checked - len(changed) - len(missing),
        "changed_files": changed[:50],
        "analytical_changed_files": analytical_changed[:50],
        "analytical_changed_count": len(analytical_changed),
        "presentation_changed_files": presentation_changed[:50],
        "presentation_changed_count": len(presentation_changed),
        "presentation_changes_excluded_from_analytical_check": bool(
            presentation_changed
        ),
        "missing_files": missing[:50],
        "existing_25_tables_checked": len(table_entries),
        "existing_25_tables_unchanged": len(table_entries) == 25
        and all(
            str(e.get("source_path", "")) not in {c["source_path"] for c in changed}
            and str(e.get("baseline_path", "")) not in set(missing)
            for e in table_entries
        ),
        "existing_table_manifest_unchanged": len(table_manifest_entries) == 1
        and all(
            str(e.get("source_path", "")) not in {c["source_path"] for c in changed}
            for e in table_manifest_entries
        ),
    }


# ---------------------------------------------------------------------------
# Manifest construction and deterministic build
# ---------------------------------------------------------------------------


def _schema_diff(final_columns: list[str]) -> dict[str, Any]:
    rename_map = {
        "month_label": "month_name",
        "period_start": "month_start",
        "period_end": "period_end_effective",
        "expected_days": "expected_days_calendar",
        "period_complete": "calendar_month_complete",
    }
    remaining_proposed = [c for c in PROPOSED_43_COLUMNS if c not in rename_map]
    renamed_targets = set(rename_map.values())
    added = [
        c
        for c in final_columns
        if c not in remaining_proposed and c not in renamed_targets
    ]
    removed = [c for c in remaining_proposed if c not in set(final_columns)]
    return {
        "proposed_schema": "Stage 3C.1 proposed 43-column monthly climate table",
        "proposed_column_count": PROPOSED_COLUMN_COUNT,
        "proposed_columns": list(PROPOSED_43_COLUMNS),
        "final_schema_version": SCHEMA_VERSION,
        "final_column_count": len(final_columns),
        "final_columns": list(final_columns),
        "renamed_columns": [
            {"proposed": old, "final": new} for old, new in rename_map.items()
        ],
        "added_columns": added,
        "removed_columns": removed,
        "changed_semantics": [
            "Grain is farm x calendar month (year, month) replacing seasonal/calendar period rows.",
            "expected_days is split into expected_days_calendar and expected_days_to_cutoff; post_cutoff_calendar_days records calendar days after the reporting cutoff without calling them missing.",
            "period_complete is split into calendar_month_complete, complete_to_cutoff, partial_month_to_cutoff and completeness_status, with missing_dates and per-variable missing_value_days_* explicit.",
            "rain_total_scope and rain_total_is_complete_month_total prevent partial-month or missing-value rainfall sums from being presented as complete monthly totals; no zero-fill occurs.",
            "valid_days_* and missing_value_days_* distinguish missing individual daily values from missing dates.",
            "rainfall_reporting_label uses 'December rainfall · 1–20 December' for the partial month; year_to_date_reporting_label uses '2026 year to date · 20 December 2026'.",
            "temperature_reconciliation_method and gdd_method explicitly document observation-weighted daily temperature and daily-sum GDD.",
            "Per-variable source-quality provenance columns were added for rain, tmax, tmin, tavg and gdd_base0, including verified original contemporaneous vs refresh download day counts, unverified/unavailable/metadata_unknown counts, code 25/42/75/other/unknown counts, and code-75 inheritance for tavg/GDD.",
        ],
    }


def _provenance_manifest(
    monthly: pd.DataFrame,
    raw_provenance: dict[tuple[str, str, str], dict[str, Any]],
    raw_summary: dict[str, Any],
) -> dict[str, Any]:
    code_counts: dict[str, dict[str, dict[str, int]]] = {
        variable: {"original_contemporaneous": {}, "refresh_download": {}}
        for variable in RAW_VARIABLES
    }
    for (_slug, variable, _date), rec in raw_provenance.items():
        if variable not in code_counts:
            continue
        source_kind = str(rec.get("source_kind", ""))
        code = str(rec.get("raw_code", ""))
        bucket = code_counts[variable].setdefault(source_kind, {})
        bucket[code] = bucket.get(code, 0) + 1

    quality_status_day_counts: dict[str, dict[str, int]] = {}
    quality_status_row_counts: dict[str, dict[str, int]] = {}
    code_column_totals: dict[str, dict[str, int]] = {}
    for variable in METRIC_VARIABLES:
        quality_status_day_counts[variable] = {
            status: int(monthly[f"{variable}_{status}_days"].sum())
            for status in PROVENANCE_STATUSES
        }
        quality_status_row_counts[variable] = {
            str(k): int(v) for k, v in monthly[f"{variable}_quality_status"].value_counts().items()
        }
        prefix = f"{variable}_"
        code_column_totals[variable] = {
            col: int(monthly[col].sum())
            for col in monthly.columns
            if col.startswith(prefix)
            and (
                col.endswith("_code_25_days")
                or col.endswith("_code_42_days")
                or col.endswith("_code_75_days")
                or col.endswith("_code_other_days")
                or col.endswith("_code_unknown_or_blank_days")
                or col.endswith("_parent_code_25_days")
                or col.endswith("_parent_code_42_days")
                or col.endswith("_inherited_code_75_days")
                or col.endswith("_parent_code_other_days")
                or col.endswith("_parent_code_unknown_or_blank_days")
            )
        }

    code_75_dates = sorted(
        {
            (slug, date)
            for (slug, variable, date), rec in raw_provenance.items()
            if variable == "tmax" and str(rec.get("raw_code", "")) == "75"
        }
    )
    tavg_75_rows = monthly[
        pd.to_numeric(monthly["tavg_inherited_code_75_days"], errors="coerce") > 0
    ]
    gdd_75_rows = monthly[
        pd.to_numeric(monthly["gdd_base0_inherited_code_75_days"], errors="coerce") > 0
    ]
    return {
        "official_silo_documentation": OFFICIAL_DOCS,
        "attribution_policy": {
            "base_history_2022_01_01_to_2026_11_30": (
                "Only original contemporaneous raw SILO caches under "
                "au-paddocks/weather/raw after product/location/date/schema and "
                "exact value comparison."
            ),
            "approved_overlay_2026_12_01_to_2026_12_20": (
                "Only the staged later refresh download for approved overlay dates "
                "after stage manifest/hash/product/location/date and exact retained "
                "overlay value comparison."
            ),
            "later_codes_never_joined_to_history": True,
            "historical_revisions_not_applied": True,
            "matching_values_alone_not_proof": (
                "Raw and canonical values must match exactly, but matching values "
                "alone are never treated as proof of original source codes; verified "
                "contemporaneous metadata is required for base dates."
            ),
            "unknown_code_policy": OFFICIAL_DOCS["unknown_code_policy"],
            "code_75_propagation_policy": (
                "A tmax source code 75 on a date propagates the long-term-average "
                "interpolation limitation to derived tavg_c and gdd_base_0 for that "
                "date and to the containing monthly row; raw values are preserved "
                "as delivered and not adjusted."
            ),
            "code_42_scope_note": (
                "Code 42 (satellite radiation estimate from BoM) occurs on raw "
                "radiation only; radiation and evap_pan are not monthly climate "
                "metric variables and do not enter monthly rainfall, temperature or "
                "GDD metrics."
            ),
        },
        "daily_source_code_counts_by_variable_and_source_kind": code_counts,
        "monthly_quality_status_day_counts_by_variable": quality_status_day_counts,
        "monthly_quality_status_row_counts_by_variable": quality_status_row_counts,
        "monthly_code_and_inheritance_column_totals": code_column_totals,
        "code_75_propagation": {
            "tmax_code_75_farm_dates": [
                {"farm_slug": slug, "date": date} for slug, date in code_75_dates
            ],
            "tmax_code_75_day_count": len(code_75_dates),
            "tmax_code_75_dates": sorted({date for _, date in code_75_dates}),
            "tmax_code_75_farms": sorted({slug for slug, _ in code_75_dates}),
            "tavg_rows_with_inherited_code_75": int(len(tavg_75_rows)),
            "gdd_base0_rows_with_inherited_code_75": int(len(gdd_75_rows)),
            "tavg_inherited_code_75_day_count": int(
                monthly["tavg_inherited_code_75_days"].sum()
            ),
            "gdd_base0_inherited_code_75_day_count": int(
                monthly["gdd_base0_inherited_code_75_days"].sum()
            ),
            "affected_month_keys": sorted(set(tavg_75_rows["month_key"].astype(str))),
            "limitation_propagated_to_tavg_and_gdd": bool(
                int(monthly["tavg_inherited_code_75_days"].sum())
                == len(code_75_dates)
                and int(monthly["gdd_base0_inherited_code_75_days"].sum())
                == len(code_75_dates)
            ),
        },
        "quarantine_and_raw_validation": raw_summary,
        "provenance_summary_counts": {
            "verified_original_contemporaneous_days": int(
                monthly["rain_verified_original_contemporaneous_days"].sum()
            ),
            "verified_refresh_download_days": int(
                monthly["rain_verified_refresh_download_days"].sum()
            ),
            "unverified_days_any_metric": int(
                sum(
                    monthly[f"{variable}_unverified_days"].sum()
                    for variable in METRIC_VARIABLES
                )
            ),
            "unavailable_days_any_metric": int(
                sum(
                    monthly[f"{variable}_unavailable_days"].sum()
                    for variable in METRIC_VARIABLES
                )
            ),
            "metadata_unknown_days_any_metric": int(
                sum(
                    monthly[f"{variable}_metadata_unknown_days"].sum()
                    for variable in METRIC_VARIABLES
                )
            ),
            "unknown_code_days_any_metric": int(
                sum(
                    monthly[
                        f"{variable}_code_other_days"
                        if variable in {"rain", "tmax", "tmin"}
                        else f"{variable}_parent_code_other_days"
                    ].sum()
                    for variable in METRIC_VARIABLES
                )
            ),
            "blank_code_days_any_metric": int(
                sum(
                    monthly[
                        f"{variable}_code_unknown_or_blank_days"
                        if variable in {"rain", "tmax", "tmin"}
                        else f"{variable}_parent_code_unknown_or_blank_days"
                    ].sum()
                    for variable in METRIC_VARIABLES
                )
            ),
        },
    }


def _coverage_manifest(monthly: pd.DataFrame) -> dict[str, Any]:
    per_farm: dict[str, Any] = {}
    for slug in FARM_SLUGS:
        sub = monthly[monthly["farm_slug"] == slug]
        per_farm[slug] = {
            "monthly_rows": int(len(sub)),
            "complete_calendar_months": int(
                (sub["completeness_status"] == "complete_calendar_month").sum()
            ),
            "partial_months_complete_to_cutoff": int(
                (sub["completeness_status"] == "partial_month_complete_to_cutoff").sum()
            ),
            "incomplete_months": int(
                (
                    ~sub["completeness_status"].isin(
                        [
                            "complete_calendar_month",
                            "partial_month_complete_to_cutoff",
                        ]
                    )
                ).sum()
            ),
            "months_with_missing_dates": int(
                (sub["days_with_missing_dates"] > 0).sum()
            ),
            "missing_dates_total": int(sub["days_with_missing_dates"].sum()),
            "expected_days_calendar_total": int(sub["expected_days_calendar"].sum()),
            "expected_days_to_cutoff_total": int(sub["expected_days_to_cutoff"].sum()),
            "observed_days_total": int(sub["observed_days"].sum()),
            "post_cutoff_calendar_days_total": int(
                sub["post_cutoff_calendar_days"].sum()
            ),
            "missing_value_days_total": {
                "rain": int(sub["missing_value_days_rain"].sum()),
                "tmax": int(sub["missing_value_days_tmax"].sum()),
                "tmin": int(sub["missing_value_days_tmin"].sum()),
                "tavg": int(sub["missing_value_days_tavg"].sum()),
                "gdd_base0": int(sub["missing_value_days_gdd_base0"].sum()),
            },
            "month_min": str(sub["month_key"].min()),
            "month_max": str(sub["month_key"].max()),
        }
    return {
        "farm_count": int(monthly["farm_slug"].nunique()),
        "monthly_rows": int(len(monthly)),
        "expected_farm_month_rows": EXPECTED_FARM_MONTH_ROWS,
        "complete_calendar_month_rows": int(
            (monthly["completeness_status"] == "complete_calendar_month").sum()
        ),
        "expected_complete_calendar_month_rows": EXPECTED_COMPLETE_MONTHS,
        "partial_month_complete_to_cutoff_rows": int(
            (
                monthly["completeness_status"]
                == "partial_month_complete_to_cutoff"
            ).sum()
        ),
        "expected_partial_to_cutoff_rows": EXPECTED_PARTIAL_TO_CUTOFF_MONTHS,
        "incomplete_rows": int(
            (
                ~monthly["completeness_status"].isin(
                    ["complete_calendar_month", "partial_month_complete_to_cutoff"]
                )
            ).sum()
        ),
        "days_with_missing_dates_total": int(monthly["days_with_missing_dates"].sum()),
        "post_cutoff_calendar_days_total": int(
            monthly["post_cutoff_calendar_days"].sum()
        ),
        "december_2026": {
            "expected_days_calendar": 31,
            "expected_days_to_cutoff": 20,
            "observed_days_per_farm": {
                slug: int(
                    monthly.loc[
                        (monthly["farm_slug"] == slug)
                        & (monthly["month_key"] == "2026-12"),
                        "observed_days",
                    ].iloc[0]
                )
                for slug in FARM_SLUGS
            },
            "rainfall_reporting_label": str(
                monthly.loc[monthly["month_key"] == "2026-12", "rainfall_reporting_label"]
                .iloc[0]
            ),
            "year_to_date_reporting_label": str(
                monthly.loc[
                    monthly["month_key"] == "2026-12",
                    "year_to_date_reporting_label",
                ].iloc[0]
            ),
            "post_cutoff_dates_not_called_missing": bool(
                (
                    monthly.loc[monthly["month_key"] == "2026-12", "missing_dates"]
                    == ""
                ).all()
            ),
        },
        "per_farm": per_farm,
    }


def _manifest_content_sha256(manifest: dict[str, Any]) -> str:
    copy = json.loads(json.dumps(manifest, sort_keys=True, default=str))
    copy.pop("created_at_utc", None)
    copy.pop("content_sha256", None)
    payload = json.dumps(copy, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _stage3d_payload_impact(
    monthly: pd.DataFrame, csv_text: str, existing_climate_path: Path
) -> dict[str, Any]:
    records_json = monthly.to_json(orient="records")
    existing_size = (
        int(existing_climate_path.stat().st_size)
        if existing_climate_path.is_file()
        else None
    )
    return {
        "dashboard_or_html_changed": False,
        "embedding_scope": (
            "Additive monthly table is intended for Stage 3D Climate & Landscape "
            "monthly visualisations and farm-year aggregate references in Farm "
            "Insights only; no HTML, submission package or existing table manifest "
            "was changed in Stage 3C.2."
        ),
        "monthly_rows": int(len(monthly)),
        "monthly_columns": int(len(monthly.columns)),
        "csv_bytes": len(csv_text.encode("utf-8")),
        "json_records_bytes": len(records_json.encode("utf-8")),
        "existing_climate_season_table_bytes": existing_size,
        "estimated_additional_csv_payload_bytes": len(csv_text.encode("utf-8")),
        "estimated_additional_json_payload_bytes": len(records_json.encode("utf-8")),
        "note": (
            "Payload size is an offline Stage 3D planning estimate from the actual "
            "serialized table; no dashboard payload was regenerated."
        ),
    }


def build_manifest(
    monthly: pd.DataFrame,
    csv_text: str,
    weather_meta: dict[str, Any],
    raw_provenance: dict[tuple[str, str, str], dict[str, Any]],
    raw_summary: dict[str, Any],
    baseline_check: dict[str, Any],
    reconciliation_daily: dict[str, Any],
    reconciliation_existing: dict[str, Any],
    paths,
) -> dict[str, Any]:
    final_columns = list(monthly.columns)
    coverage = _coverage_manifest(monthly)
    provenance = _provenance_manifest(monthly, raw_provenance, raw_summary)
    schema_diff = _schema_diff(final_columns)
    table_sha = hashlib.sha256(csv_text.encode("utf-8")).hexdigest()

    actual_baseline = {
        "farm_count": coverage["farm_count"],
        "monthly_rows": coverage["monthly_rows"],
        "complete_calendar_month_rows": coverage["complete_calendar_month_rows"],
        "partial_month_complete_to_cutoff_rows": coverage[
            "partial_month_complete_to_cutoff_rows"
        ],
        "combined_daily_rows": weather_meta["merged_daily_rows"],
        "base_daily_rows": int(
            sum(
                v["rows"]
                for v in weather_meta["base_weather_by_farm"].values()
            )
        ),
        "overlay_daily_rows": weather_meta["overlay"]["rows"],
        "quarantine_value_changes": raw_summary["quarantine_evidence"][
            "recomputed_value_changes"
        ],
        "quarantine_source_code_changes": raw_summary["quarantine_evidence"][
            "recomputed_source_code_changes"
        ],
        "december_2026_expected_days_calendar": coverage["december_2026"][
            "expected_days_calendar"
        ],
        "december_2026_expected_days_to_cutoff": coverage["december_2026"][
            "expected_days_to_cutoff"
        ],
    }
    expected = {
        "farm_count": 6,
        "monthly_rows": 360,
        "complete_calendar_month_rows": 354,
        "partial_month_complete_to_cutoff_rows": 6,
        "combined_daily_rows": 10890,
        "base_daily_rows": 10770,
        "overlay_daily_rows": 120,
        "quarantine_value_changes": 718,
        "quarantine_source_code_changes": 0,
        "december_2026_expected_days_calendar": 31,
        "december_2026_expected_days_to_cutoff": 20,
    }
    discrepancies = [
        {"metric": key, "expected": expected[key], "actual": actual_baseline.get(key)}
        for key in expected
        if actual_baseline.get(key) != expected[key]
    ]

    input_hashes = {
        "base_weather_daily": {
            slug: {
                "path": weather_meta["base_weather_by_farm"][slug]["path"],
                "sha256": weather_meta["base_weather_by_farm"][slug]["sha256"],
                "rows": weather_meta["base_weather_by_farm"][slug]["rows"],
                "date_min": weather_meta["base_weather_by_farm"][slug]["date_min"],
                "date_max": weather_meta["base_weather_by_farm"][slug]["date_max"],
            }
            for slug in FARM_SLUGS
        },
        "approved_overlay": {
            "csv_path": weather_meta["overlay"]["path"],
            "csv_sha256": weather_meta["overlay"]["sha256"],
            "manifest_path": weather_meta["overlay"]["manifest_path"],
            "manifest_sha256": weather_meta["overlay"]["manifest_sha256"],
            "rows": weather_meta["overlay"]["rows"],
            "date_min": weather_meta["overlay"]["date_min"],
            "date_max": weather_meta["overlay"]["date_max"],
        },
        "original_raw_caches": {
            slug: {
                "path": raw_summary["original_caches"][slug]["path"],
                "sha256": raw_summary["original_caches"][slug]["sha256"],
                "rows": raw_summary["original_caches"][slug]["rows"],
                "extracted": raw_summary["original_caches"][slug]["extracted"],
            }
            for slug in FARM_SLUGS
        },
        "staged_raw_caches": {
            slug: {
                "path": raw_summary["staged_caches"][slug]["path"],
                "relation": raw_summary["staged_caches"][slug]["relative_path"],
                "sha256": raw_summary["staged_caches"][slug]["sha256"],
                "rows": raw_summary["staged_caches"][slug]["rows"],
                "extracted": raw_summary["staged_caches"][slug]["extracted"],
            }
            for slug in FARM_SLUGS
        },
        "stage_manifest": raw_summary["stage_manifest"],
        "quarantine_evidence": {
            key: raw_summary["quarantine_evidence"][key]
            for key in (
                "summary_path",
                "summary_sha256",
                "validation_report_path",
                "validation_report_sha256",
                "quarantine_csv_path",
                "quarantine_csv_sha256",
                "revised_rows_csv_path",
                "revised_rows_csv_sha256",
            )
        },
    }

    reconciliation_passed = bool(
        reconciliation_daily.get("passed") and reconciliation_existing.get("passed")
    )
    validation_passed = bool(
        reconciliation_passed
        and not discrepancies
        and raw_summary["quarantine_evidence"]["recomputed_value_changes"] == 718
        and raw_summary["quarantine_evidence"]["recomputed_source_code_changes"] == 0
        and bool(provenance["code_75_propagation"]["limitation_propagated_to_tavg_and_gdd"])
        and baseline_check.get("passed", True)
        and len(monthly) == len(monthly.drop_duplicates(["farm_slug", "year", "month"]))
    )

    manifest: dict[str, Any] = {
        "stage": STAGE,
        "schema_version": SCHEMA_VERSION,
        "manifest_schema_version": MANIFEST_SCHEMA_VERSION,
        "created_at_utc": utc_now(),
        "table": {
            "relative_path": str(OUT_TABLE_RELATIVE),
            "path": str(paths.tables_dir / "monthly_climate_farm_context.csv"),
            "rows": int(len(monthly)),
            "columns": len(final_columns),
            "column_names": final_columns,
            "sha256": table_sha,
            "size_bytes": len(csv_text.encode("utf-8")),
            "primary_key": ["farm_slug", "year", "month"],
            "grain": "farm x calendar month",
            "ordering": "FARM_SLUGS canonical order, then year, month ascending",
            "unique_farm_month_rows": bool(
                len(monthly) == len(monthly.drop_duplicates(["farm_slug", "year", "month"]))
            ),
            "units": {
                "rain_total_mm": "mm",
                "rain_max_daily_mm": "mm",
                "rain_days_ge_1mm": "days",
                "tmean_mean_c": "degC",
                "tmax_mean_c": "degC",
                "tmin_mean_c": "degC",
                "tmax_max_c": "degC",
                "tmin_min_c": "degC",
                "gdd_base0_sum": "degC.day",
            },
        },
        "manifest_file": {
            "relative_path": str(OUT_MANIFEST_RELATIVE),
            "path": str(paths.reports_dir / "monthly_climate_manifest.json"),
            "companion_not_replacement_for": "reports/table_manifest.json",
        },
        "aggregation_definitions": {
            "grain": "farm_slug x calendar year/month",
            "rain_total_mm": "sum of available daily rain_mm; no zero-fill; partial scope explicit",
            "rain_days_ge_1mm": "count of available daily rain_mm >= 1.0",
            "rain_max_daily_mm": "maximum available daily rain_mm",
            "tmean_mean_c": "mean of daily tavg_c where tavg_c=(tmax_c+tmin_c)/2",
            "tmax_mean_c": "mean of available daily tmax_c",
            "tmin_mean_c": "mean of available daily tmin_c",
            "tmax_max_c": "maximum available daily tmax_c",
            "tmin_min_c": "minimum available daily tmin_c",
            "gdd_base0_sum": "sum of daily max(0, tavg_c); never derived from monthly mean temperature",
            "tavg_c": "(tmax_c + tmin_c) / 2",
            "temperature_reconciliation": "observation-weighted daily values; never unweighted mean of monthly means",
            "no_additional_climate_variables": True,
        },
        "completeness_semantics": {
            "complete_calendar_month": "all calendar days of the month are within the reporting window and observed",
            "partial_month_complete_to_cutoff": "month extends past common reporting cutoff 2026-12-20 but all expected days through the cutoff are observed",
            "missing_dates": "dates inside expected window through cutoff with no daily row; never zero-filled",
            "missing_individual_values": "per-variable daily null/non-numeric values counted in missing_value_days_*; never zero-filled",
            "post_cutoff_dates": "2026-12-21 to 2026-12-31 are after the common reporting cutoff and are not called missing",
            "zero_rain": "zero rain is valid only when the available period is fully supported; partial totals are never presented as complete monthly totals",
            "partial_labels": {
                "december_2026_rainfall": "December rainfall · 1–20 December",
                "year_to_date_2026": "2026 year to date · 20 December 2026",
            },
            "growing_season_definition_preserved": "Apr 1-Nov 30 (existing seasonal climate table unchanged)",
        },
        "schema_diff_from_proposed_43_columns": schema_diff,
        "input_hashes_and_provenance": input_hashes,
        "coverage_and_completeness_by_farm": coverage,
        "baseline_expectations": {
            "expected": expected,
            "actual": actual_baseline,
            "discrepancies": discrepancies,
            "forced_output": False,
            "note": "Computed from inputs; expected baseline values are validation expectations and never forced.",
        },
        "reconciliation": {
            "monthly_vs_daily": reconciliation_daily,
            "monthly_vs_existing_seasonal_and_calendar": reconciliation_existing,
            "passed": reconciliation_passed,
        },
        "provenance": provenance,
        "quarantine_preservation": raw_summary["quarantine_evidence"],
        "existing_outputs_unchanged": baseline_check,
        "stage3d_payload_impact": _stage3d_payload_impact(
            monthly,
            csv_text,
            paths.tables_dir / "climate_farm_season_context.csv",
        ),
        "validation": {
            "validation_passed": validation_passed,
            "errors": [],
            "discrepancies": discrepancies,
            "input_validation_passed": True,
            "overlay_validation_passed": True,
            "quarantine_recomputed_value_changes": raw_summary["quarantine_evidence"][
                "recomputed_value_changes"
            ],
            "quarantine_recomputed_source_code_changes": raw_summary[
                "quarantine_evidence"
            ]["recomputed_source_code_changes"],
            "reconciliation_passed": reconciliation_passed,
            "existing_outputs_unchanged_passed": baseline_check.get("passed", True),
            "deterministic_table_sha256": table_sha,
        },
    }
    manifest["content_sha256"] = _manifest_content_sha256(manifest)
    return manifest


def compute_monthly_climate(paths) -> tuple[pd.DataFrame, dict[str, Any], str]:
    """Compute monthly table, manifest and deterministic CSV text."""

    baseline_before = verify_stage3c2_baseline(paths)
    weather_by_farm, overlay, weather_meta = load_weather_inputs(paths)
    raw_provenance, raw_summary = load_and_validate_raw_provenance(
        paths, weather_by_farm, weather_meta, overlay
    )
    monthly = build_monthly_table(weather_by_farm, raw_provenance, weather_meta)
    csv_text = monthly.to_csv(index=False, lineterminator="\n")
    reconciliation_daily = reconcile_monthly_to_daily(monthly, weather_by_farm)
    reconciliation_existing = reconcile_monthly_to_existing_climate(
        monthly,
        weather_by_farm,
        paths.tables_dir / "climate_farm_season_context.csv",
    )
    manifest = build_manifest(
        monthly,
        csv_text,
        weather_meta,
        raw_provenance,
        raw_summary,
        baseline_before,
        reconciliation_daily,
        reconciliation_existing,
        paths,
    )
    return monthly, manifest, csv_text


def build_monthly_climate(paths, *, write: bool = True) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Build and optionally write the additive monthly climate outputs."""

    monthly, manifest, csv_text = compute_monthly_climate(paths)
    table_path = paths.project_root / OUT_TABLE_RELATIVE
    manifest_path = paths.project_root / OUT_MANIFEST_RELATIVE
    if write:
        paths.tables_dir.mkdir(parents=True, exist_ok=True)
        paths.reports_dir.mkdir(parents=True, exist_ok=True)
        write_csv(monthly, table_path)
        written_sha = sha256_file(table_path)
        expected_sha = hashlib.sha256(csv_text.encode("utf-8")).hexdigest()
        if written_sha != expected_sha:
            raise RuntimeError(
                "written monthly climate CSV SHA-256 differs from deterministic content"
            )
        write_json(manifest, manifest_path)
        if sha256_file(table_path) != manifest["table"]["sha256"]:
            raise RuntimeError("monthly table changed while writing manifest")
    return monthly, manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Build the Stage 3C.2 additive monthly climate table and companion "
            "provenance manifest from validated daily SILO inputs."
        )
    )
    add_runtime_args(parser)
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="Validate and compute in memory without writing outputs",
    )
    args = parser.parse_args(argv)
    paths = resolve_runtime_paths(args.runtime_root)
    require_runtime_inputs(paths)
    _monthly, manifest = build_monthly_climate(paths, write=not args.no_write)
    print(
        json.dumps(
            {
                "stage": manifest["stage"],
                "table": manifest["table"]["path"],
                "manifest": manifest["manifest_file"]["path"],
                "rows": manifest["table"]["rows"],
                "columns": manifest["table"]["columns"],
                "table_sha256": manifest["table"]["sha256"],
                "content_sha256": manifest["content_sha256"],
                "validation_passed": manifest["validation"]["validation_passed"],
                "discrepancies": manifest["baseline_expectations"]["discrepancies"],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0 if manifest["validation"]["validation_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())


