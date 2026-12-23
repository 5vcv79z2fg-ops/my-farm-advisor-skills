#!/usr/bin/env python3
"""Build farm-level climate and paddock soil/terrain context tables.

Sources are the existing, read-only data-pipeline runtime outputs:

* **Climate:** SILO farm-level daily rainfall/temperature context (2022-2026).
  It is context only: no long-term anomalies/percentiles are calculated because
  no historical baseline exists in these inputs, and no paddock-level climate
  differences are implied. Base history is read from the shared data-pipeline
  runtime table; an optional approved additive overlay (``derived/weather_refresh``)
  appends only dates after the preserved base cutoff. Incomplete calendar periods
  are marked ``period_complete=false`` using the common reporting cutoff.
* **Soil:** audited SLGA/ASF soil property rasters (7 properties x 5 depths),
  aggregated to fields. These are not assumed ANSIS site profiles. They are
  screening-level context and are not decision-grade for fertiliser, drainage,
  hydrology or erosion decisions.
* **Terrain:** Copernicus GLO-30 DSM fallback (30 m) for screening-level
  context only. All fields carry DSM fallback and coarse-coverage warnings and
  conditioning was skipped because the backend was unavailable. Advisory
  ponding/erosion proxy areas are omitted and no drainage/erosion/hydrology
  conclusions are supported.
"""

from __future__ import annotations

import argparse
import calendar
import json
import sys
from pathlib import Path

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

OVERLAY_RELATIVE = Path("derived") / "weather_refresh" / "weather_daily_overlay.csv"
OVERLAY_MANIFEST_RELATIVE = Path("derived") / "weather_refresh" / "manifest.json"
CANONICAL_WEATHER_COLUMNS = (
    "date",
    "tmax_c",
    "tmin_c",
    "rain_mm",
    "tavg_c",
    "gdd_base_0",
)
NUMERIC_WEATHER_COLUMNS = (
    "tmax_c",
    "tmin_c",
    "rain_mm",
    "tavg_c",
    "gdd_base_0",
)
OVERLAY_COLUMNS = ("farm_slug",) + CANONICAL_WEATHER_COLUMNS

CLIMATE_SOURCE_BASE = (
    "SILO farm-level daily weather context from data-pipeline runtime "
    "weather_daily.csv; farm-level context only, not paddock-level inference"
)
SOIL_SOURCE_NOTE = (
    "Audited SLGA/ASF soil property rasters; raster-derived estimates, not assumed "
    "ANSIS site soil profiles"
)
SOIL_LIMITATIONS = (
    "SLGA/ASF raster soil property context (approx. 90 m grid) aggregated to paddocks; "
    "not ANSIS site soil profile data and not a substitute for field sampling. "
    "Screening-level context only; not decision-grade for fertiliser, drainage, "
    "hydrology, erosion, or soil-constraint decisions."
)
TERRAIN_LIMITATIONS = (
    "Screening-level terrain context only from Copernicus GLO-30 DSM fallback "
    "(30 m, acquisition date 2011-01-01). All fields carry DSM fallback and "
    "coarse-coverage warnings; conditioning_status=skipped_backend_unavailable so "
    "hydrology/conditioning outputs are unconditioned. DSM elevations may include "
    "vegetation or structures and are not a bare-earth DTM. Advisory ponding/erosion "
    "proxy areas are omitted; no drainage, hydrology, erosion or decision-grade "
    "terrain conclusions are supported."
)

PERIOD_LABELS = {
    "calendar_year": "Calendar year (Jan 1-Dec 31)",
    "growing_season_apr_nov": "Growing season (Apr 1-Nov 30)",
}


def period_bounds(year: int, period: str) -> tuple[str, str, int]:
    """Return requested period start/end dates and expected day count."""

    if period == "calendar_year":
        start = pd.Timestamp(f"{year}-01-01")
        end = pd.Timestamp(f"{year}-12-31")
        expected = 366 if calendar.isleap(year) else 365
        return start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d"), expected
    if period == "growing_season_apr_nov":
        return f"{year}-04-01", f"{year}-11-30", 244
    raise ValueError(f"Unknown climate period: {period}")


def _read_daily_weather(path: Path, label: str) -> tuple[pd.DataFrame, dict[str, object]]:
    """Read and validate one canonical daily weather table."""

    if not path.is_file():
        raise FileNotFoundError(f"daily weather input missing: {path}")
    frame = pd.read_csv(path)
    missing = [col for col in CANONICAL_WEATHER_COLUMNS if col not in frame.columns]
    if missing:
        raise ValueError(f"{label} is missing daily weather columns: {missing}")
    frame = frame[list(CANONICAL_WEATHER_COLUMNS)].copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    for col in NUMERIC_WEATHER_COLUMNS:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    if frame["date"].isna().any():
        raise ValueError(f"{label} contains unparseable dates")
    if frame[list(NUMERIC_WEATHER_COLUMNS)].isna().any().any():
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
    _validate_daily_weather_values(frame, label)
    return frame, {
        "rows": int(len(frame)),
        "date_min": date_min,
        "date_max": date_max,
        "sha256": sha256_file(path),
    }


def _validate_daily_weather_values(frame: pd.DataFrame, label: str) -> None:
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


def _load_weather_context(paths) -> tuple[dict[str, pd.DataFrame], dict[str, object]]:
    """Load base runtime weather and an optional approved additive overlay.

    Base ``data-pipeline`` weather tables are read-only history. When
    ``derived/weather_refresh/weather_daily_overlay.csv`` and its manifest
    exist, only approved observations strictly after every base table's end
    date are appended; historical rows are never overridden here.
    """

    base_weather: dict[str, pd.DataFrame] = {}
    base_info: dict[str, dict[str, object]] = {}
    for farm_slug in FARM_SLUGS:
        weather_path = (
            paths.farms_root / farm_slug / "derived" / "tables" / "weather_daily.csv"
        )
        frame, info = _read_daily_weather(weather_path, f"base weather {farm_slug}")
        base_weather[farm_slug] = frame
        base_info[farm_slug] = info

    base_maxes = {base_info[slug]["date_max"] for slug in FARM_SLUGS}
    base_mins = {base_info[slug]["date_min"] for slug in FARM_SLUGS}
    if len(base_maxes) != 1 or len(base_mins) != 1:
        raise ValueError(
            "base data-pipeline weather tables have differing date coverage; "
            "an additive common-cutoff overlay requires uniform base coverage"
        )
    history_preserved_through = str(next(iter(base_maxes)))
    weather_by_farm = {slug: df.copy() for slug, df in base_weather.items()}

    overlay_path = paths.project_root / OVERLAY_RELATIVE
    manifest_path = paths.project_root / OVERLAY_MANIFEST_RELATIVE
    if overlay_path.exists() != manifest_path.exists():
        raise ValueError(
            "incomplete approved weather overlay state: overlay CSV and manifest "
            "must either both exist or both be absent"
        )

    meta: dict[str, object] = {
        "overlay_applied": False,
        "overlay_refresh_id": "",
        "overlay_refresh_date": "",
        "overlay_path": "",
        "overlay_manifest_path": "",
        "overlay_sha256": "",
        "overlay_manifest_sha256": "",
        "overlay_rows": 0,
        "overlay_per_farm_rows": {},
        "overlay_date_min": "",
        "overlay_date_max": "",
        "history_preserved_through": history_preserved_through,
        "base_weather_sha256": {
            slug: base_info[slug]["sha256"] for slug in FARM_SLUGS
        },
        "base_weather_rows": {
            slug: int(base_info[slug]["rows"]) for slug in FARM_SLUGS
        },
        "per_farm_date_min": {
            slug: str(base_info[slug]["date_min"]) for slug in FARM_SLUGS
        },
        "per_farm_date_max": {
            slug: str(base_info[slug]["date_max"]) for slug in FARM_SLUGS
        },
        "common_reporting_cutoff": history_preserved_through,
        "coverage_equal_across_farms": True,
        "historical_revisions": {
            "detected": False,
            "applied": False,
            "value_changes": 0,
            "source_code_changes": 0,
            "affected_farms": [],
            "affected_variables": [],
            "affected_date_count": 0,
            "affected_date_min": "",
            "affected_date_max": "",
            "quarantine_csv": "",
        },
        "new_source_code_flags": {},
    }

    if not overlay_path.is_file():
        return weather_by_farm, meta

    manifest = read_json(manifest_path)
    if not isinstance(manifest, dict):
        raise ValueError("approved weather overlay manifest is not a JSON object")
    if manifest.get("mode") != "additive_only_after_history_cutoff":
        raise ValueError(
            f"unsupported weather overlay mode: {manifest.get('mode')!r}"
        )
    if manifest.get("product") != "RXNJE":
        raise ValueError(
            f"weather overlay product must be RXNJE, got {manifest.get('product')!r}"
        )
    if str(manifest.get("history_preserved_through", "")) != history_preserved_through:
        raise ValueError(
            "weather overlay history_preserved_through does not match the base "
            f"runtime cutoff {history_preserved_through}"
        )
    overlay_sha = sha256_file(overlay_path)
    if manifest.get("overlay", {}).get("sha256") != overlay_sha:
        raise ValueError("approved weather overlay SHA-256 does not match manifest")
    manifest_sha = sha256_file(manifest_path)

    overlay = pd.read_csv(overlay_path, dtype={"farm_slug": str})
    if list(overlay.columns) != list(OVERLAY_COLUMNS):
        raise ValueError(
            f"approved weather overlay columns {list(overlay.columns)} do not match "
            f"expected {list(OVERLAY_COLUMNS)}"
        )
    overlay["date"] = pd.to_datetime(overlay["date"], errors="coerce")
    for col in NUMERIC_WEATHER_COLUMNS:
        overlay[col] = pd.to_numeric(overlay[col], errors="coerce")
    if overlay["farm_slug"].isna().any() or overlay["date"].isna().any():
        raise ValueError("approved weather overlay has missing farm_slug or date")
    if overlay[list(NUMERIC_WEATHER_COLUMNS)].isna().any().any():
        raise ValueError("approved weather overlay has null/non-numeric weather values")
    if overlay.duplicated(["farm_slug", "date"]).any():
        raise ValueError("approved weather overlay has duplicate farm/date rows")
    if set(overlay["farm_slug"].unique()) != set(FARM_SLUGS):
        raise ValueError(
            "approved weather overlay must cover all six farms exactly; found "
            f"{sorted(overlay['farm_slug'].unique().tolist())}"
        )
    refresh_date_text = str(manifest.get("refresh_date", ""))
    refresh_date = pd.to_datetime(refresh_date_text, errors="coerce")
    if pd.isna(refresh_date):
        raise ValueError("approved weather overlay manifest has invalid refresh_date")
    if (overlay["date"] > refresh_date).any():
        raise ValueError("approved weather overlay contains dates after refresh_date")
    if (overlay["date"] <= pd.Timestamp(history_preserved_through)).any():
        raise ValueError(
            "approved weather overlay contains dates on or before preserved history "
            f"cutoff {history_preserved_through}"
        )

    overlay_per_farm_rows: dict[str, int] = {}
    manifest_farms = manifest.get("farms", {}) or {}
    for farm_slug in FARM_SLUGS:
        farm_overlay = overlay[overlay["farm_slug"] == farm_slug].sort_values(
            "date", kind="stable"
        )
        if farm_overlay.empty:
            raise ValueError(f"approved weather overlay has no rows for {farm_slug}")
        base = base_weather[farm_slug]
        expected_first = base["date"].max() + pd.Timedelta(days=1)
        if farm_overlay["date"].min() != expected_first:
            raise ValueError(
                f"approved weather overlay for {farm_slug} must start on "
                f"{expected_first.strftime('%Y-%m-%d')}"
            )
        if (farm_overlay["date"] > refresh_date).any():
            raise ValueError(f"approved weather overlay for {farm_slug} has future dates")
        farm_manifest = manifest_farms.get(farm_slug)
        if not isinstance(farm_manifest, dict):
            raise ValueError(f"weather overlay manifest missing farm entry for {farm_slug}")
        if (
            farm_manifest.get("baseline_weather_sha256")
            != base_info[farm_slug]["sha256"]
        ):
            raise ValueError(
                f"base weather table for {farm_slug} differs from the overlay "
                "manifest baseline hash"
            )
        approved = farm_manifest.get("approved_overlay", {}) or {}
        actual_min = farm_overlay["date"].min().strftime("%Y-%m-%d")
        actual_max = farm_overlay["date"].max().strftime("%Y-%m-%d")
        if approved:
            if int(approved.get("rows", -1)) != len(farm_overlay):
                raise ValueError(
                    f"approved overlay row count for {farm_slug} disagrees with manifest"
                )
            if str(approved.get("min_date", "")) != actual_min or str(
                approved.get("max_date", "")
            ) != actual_max:
                raise ValueError(
                    f"approved overlay date range for {farm_slug} disagrees with manifest"
                )
        merged = pd.concat(
            [
                base[list(CANONICAL_WEATHER_COLUMNS)],
                farm_overlay[list(CANONICAL_WEATHER_COLUMNS)],
            ],
            ignore_index=True,
        ).sort_values("date", kind="stable").reset_index(drop=True)
        if merged["date"].duplicated().any():
            raise ValueError(f"merged weather for {farm_slug} has duplicate dates")
        expected_days = (
            merged["date"].max() - merged["date"].min()
        ).days + 1
        if len(merged) != expected_days:
            raise ValueError(
                f"merged weather for {farm_slug} is not chronologically continuous"
            )
        _validate_daily_weather_values(merged, f"merged weather {farm_slug}")
        weather_by_farm[farm_slug] = merged
        overlay_per_farm_rows[farm_slug] = int(len(farm_overlay))

    per_farm_min = {
        slug: weather_by_farm[slug]["date"].min().strftime("%Y-%m-%d")
        for slug in FARM_SLUGS
    }
    per_farm_max = {
        slug: weather_by_farm[slug]["date"].max().strftime("%Y-%m-%d")
        for slug in FARM_SLUGS
    }
    common_cutoff = min(per_farm_max.values())
    coverage_equal = (
        len(set(per_farm_max.values())) == 1
        and len(set(per_farm_min.values())) == 1
    )
    if str(manifest.get("common_reporting_cutoff", "")) != common_cutoff:
        raise ValueError(
            "weather overlay manifest common_reporting_cutoff does not match "
            f"derived {common_cutoff}"
        )
    if bool(manifest.get("coverage_equal_across_farms")) != coverage_equal:
        raise ValueError(
            "weather overlay manifest coverage_equal_across_farms disagrees with data"
        )

    history_revisions = manifest.get("historical_revisions", {}) or {}
    if bool(history_revisions.get("applied")):
        raise ValueError(
            "approved weather overlay manifest declares historical revisions applied; "
            "additive-only builds never apply historical revisions"
        )
    affected_dates = sorted(
        str(value) for value in (history_revisions.get("affected_dates", []) or [])
    )
    historical_summary = {
        "detected": bool(history_revisions.get("detected")),
        "applied": False,
        "value_changes": int(history_revisions.get("value_changes", 0) or 0),
        "source_code_changes": int(
            history_revisions.get("source_code_changes", 0) or 0
        ),
        "affected_farms": sorted(
            str(v) for v in (history_revisions.get("affected_farms", []) or [])
        ),
        "affected_variables": sorted(
            str(v) for v in (history_revisions.get("affected_variables", []) or [])
        ),
        "affected_date_count": len(affected_dates),
        "affected_date_min": affected_dates[0] if affected_dates else "",
        "affected_date_max": affected_dates[-1] if affected_dates else "",
        "quarantine_csv": str(history_revisions.get("quarantine_csv", "")),
    }

    flag_summary: dict[str, dict[str, list[str]]] = {}
    for farm_slug in FARM_SLUGS:
        farm_manifest = manifest_farms.get(farm_slug, {}) or {}
        unseen = farm_manifest.get("new_rows_with_unseen_source_code", {}) or {}
        source_codes = farm_manifest.get("source_code_summary", {}) or {}
        for variable, dates in unseen.items():
            entry = flag_summary.setdefault(
                str(variable), {"codes": set(), "dates": set(), "farms": set()}
            )
            entry["codes"].update(
                str(code)
                for code in (
                    source_codes.get(variable, {}) or {}
                ).get("new_code_not_in_historical_counts", [])
            )
            entry["dates"].update(str(d) for d in (dates or []))
            entry["farms"].add(farm_slug)
    new_source_code_flags = {
        variable: {
            "codes": sorted(values["codes"]),
            "dates": sorted(values["dates"]),
            "farms": sorted(values["farms"]),
        }
        for variable, values in sorted(flag_summary.items())
    }

    meta.update(
        {
            "overlay_applied": True,
            "overlay_refresh_id": str(manifest.get("refresh_id", "")),
            "overlay_refresh_date": refresh_date.strftime("%Y-%m-%d"),
            "overlay_path": str(OVERLAY_RELATIVE),
            "overlay_manifest_path": str(OVERLAY_MANIFEST_RELATIVE),
            "overlay_sha256": overlay_sha,
            "overlay_manifest_sha256": manifest_sha,
            "overlay_rows": int(len(overlay)),
            "overlay_per_farm_rows": overlay_per_farm_rows,
            "overlay_date_min": overlay["date"].min().strftime("%Y-%m-%d"),
            "overlay_date_max": overlay["date"].max().strftime("%Y-%m-%d"),
            "per_farm_date_min": per_farm_min,
            "per_farm_date_max": per_farm_max,
            "common_reporting_cutoff": common_cutoff,
            "coverage_equal_across_farms": coverage_equal,
            "historical_revisions": historical_summary,
            "new_source_code_flags": new_source_code_flags,
        }
    )
    return weather_by_farm, meta


def _incomplete_period_notes(
    weather_by_farm: dict[str, pd.DataFrame], meta: dict[str, object]
) -> str:
    """Describe partial periods dynamically from merged weather and cutoff."""

    cutoff = pd.Timestamp(str(meta["common_reporting_cutoff"]))
    weather = weather_by_farm[FARM_SLUGS[0]]
    labels = {
        "calendar_year": "calendar-year",
        "growing_season_apr_nov": "growing-season (Apr-Nov)",
    }
    notes: list[str] = []
    for year in YEARS:
        for period in ("calendar_year", "growing_season_apr_nov"):
            start, end, expected = period_bounds(year, period)
            start_ts = pd.Timestamp(start)
            end_ts = pd.Timestamp(end)
            effective_end = min(end_ts, cutoff)
            if effective_end < start_ts:
                observed = 0
            else:
                observed = int(
                    (
                        (weather["date"] >= start_ts)
                        & (weather["date"] <= effective_end)
                    ).sum()
                )
            if observed != expected:
                cutoff_phrase = ""
                if effective_end < end_ts:
                    cutoff_phrase = (
                        " through common reporting cutoff "
                        f"{effective_end.strftime('%Y-%m-%d')}"
                    )
                notes.append(
                    f"{year} {labels[period]} metrics cover {start} to "
                    f"{effective_end.strftime('%Y-%m-%d')} ({observed} of {expected} "
                    f"days{cutoff_phrase}; period_complete=false)"
                )
    return ". ".join(notes)


def _climate_source_note(meta: dict[str, object]) -> str:
    if not meta["overlay_applied"]:
        return CLIMATE_SOURCE_BASE
    return (
        f"{CLIMATE_SOURCE_BASE}; approved additive SILO overlay "
        f"{meta['overlay_path']} (refresh_id {meta['overlay_refresh_id']}, "
        f"{meta['overlay_date_min']} to {meta['overlay_date_max']}) appended after "
        f"preserved base history through {meta['history_preserved_through']}; "
        "shared data-pipeline weather tables remain unmodified"
    )


def _climate_limitations(
    meta: dict[str, object],
    incomplete_notes: str,
) -> str:
    parts = [
        "Farm-level SILO-derived daily context only; do not imply paddock-level "
        "climate differences unsupported by the SILO grid.",
        "No long-term anomaly or percentile is calculated because no historical "
        "baseline exists in these inputs.",
    ]
    if incomplete_notes:
        parts.append(incomplete_notes + ".")
    if meta["overlay_applied"]:
        parts.append(
            f"Base history through {meta['history_preserved_through']} is preserved "
            "from the read-only shared data-pipeline tables; only approved new dates "
            f"through {meta['common_reporting_cutoff']} were appended from the "
            f"dashboard overlay (refresh {meta['overlay_refresh_id']})."
        )
        if not bool(meta["coverage_equal_across_farms"]):
            parts.append(
                "Per-farm SILO coverage differs; summaries use the common reporting "
                "cutoff and retain per-farm input_weather_date_max disclosures."
            )
    else:
        parts.append(
            f"Base data-pipeline history is available through "
            f"{meta['common_reporting_cutoff']}; no approved overlay is applied."
        )
    revisions = meta["historical_revisions"]
    if revisions["detected"]:
        parts.append(
            f"The SILO refresh response differed from cached history on "
            f"{revisions['value_changes']} value(s) and "
            f"{revisions['source_code_changes']} source-code change(s) across "
            f"{len(revisions['affected_farms'])} farm(s), "
            f"{revisions['affected_date_min']} to {revisions['affected_date_max']} "
            f"({', '.join(revisions['affected_variables'])}); those historical "
            "revisions were quarantined and not applied."
        )
    flags = meta["new_source_code_flags"]
    if flags:
        flag_text = "; ".join(
            f"{variable} code(s) {', '.join(info['codes'])} on "
            f"{', '.join(info['dates'])}"
            for variable, info in flags.items()
        )
        parts.append(
            "SILO source-code flags on new dates differ from the historical cache "
            f"({flag_text}); values are preserved as delivered with no estimation "
            "or adjustment."
        )
    return " ".join(parts)


def summarise_weather(
    weather: pd.DataFrame,
    farm_slug: str,
    year: int,
    period: str,
    reporting_cutoff: str | None = None,
) -> dict[str, object]:
    """Aggregate farm-level daily SILO context over one requested period."""

    df = weather.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    start, end, expected_days = period_bounds(int(year), period)
    mask = (df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))
    if reporting_cutoff:
        mask &= df["date"] <= pd.Timestamp(reporting_cutoff)
    period_df = df.loc[mask].sort_values("date")
    observed_days = int(len(period_df))
    period_complete = bool(observed_days == expected_days)
    in_scope = bool(under_management(farm_slug, int(year)))
    if observed_days == 0:
        metrics = {
            "rain_total_mm": np.nan,
            "rain_days_ge_1mm": 0,
            "rain_max_daily_mm": np.nan,
            "tmean_mean_c": np.nan,
            "tmax_mean_c": np.nan,
            "tmin_mean_c": np.nan,
            "tmax_max_c": np.nan,
            "tmin_min_c": np.nan,
            "gdd_base0_sum": np.nan,
            "days_tmax_ge_30c": 0,
            "days_tmax_ge_35c": 0,
            "days_tmin_le_0c": 0,
        }
    else:
        tmax = pd.to_numeric(period_df["tmax_c"], errors="coerce")
        tmin = pd.to_numeric(period_df["tmin_c"], errors="coerce")
        tavg = pd.to_numeric(period_df["tavg_c"], errors="coerce")
        rain = pd.to_numeric(period_df["rain_mm"], errors="coerce")
        gdd = pd.to_numeric(period_df["gdd_base_0"], errors="coerce")
        metrics = {
            "rain_total_mm": round(float(rain.sum()), 2),
            "rain_days_ge_1mm": int((rain >= 1.0).sum()),
            "rain_max_daily_mm": round(float(rain.max()), 2),
            "tmean_mean_c": round(float(tavg.mean()), 2),
            "tmax_mean_c": round(float(tmax.mean()), 2),
            "tmin_mean_c": round(float(tmin.mean()), 2),
            "tmax_max_c": round(float(tmax.max()), 2),
            "tmin_min_c": round(float(tmin.min()), 2),
            "gdd_base0_sum": round(float(gdd.sum()), 2),
            "days_tmax_ge_30c": int((tmax >= 30.0).sum()),
            "days_tmax_ge_35c": int((tmax >= 35.0).sum()),
            "days_tmin_le_0c": int((tmin <= 0.0).sum()),
        }
    completeness_note = ""
    if not period_complete:
        cutoff_note = (
            f" through reporting cutoff {reporting_cutoff}" if reporting_cutoff else ""
        )
        completeness_note = (
            f"Observed {observed_days} of {expected_days} requested days"
            f"{cutoff_note}; metrics cover available dates only."
        )
    return {
        "period_start": start,
        "period_end": end,
        "expected_days": expected_days,
        "observed_days": observed_days,
        "period_complete": period_complete,
        "completeness_note": completeness_note,
        "in_management_scope": in_scope,
        "management_scope_note": (
            "farm in management scope for this year"
            if in_scope
            else "farm outside management scope for this year; climate context only"
        ),
        **metrics,
    }


def build_climate(paths) -> tuple[pd.DataFrame, dict[str, object]]:
    weather_by_farm, meta = _load_weather_context(paths)
    incomplete_notes = _incomplete_period_notes(weather_by_farm, meta)
    source_note = _climate_source_note(meta)
    limitations = _climate_limitations(meta, incomplete_notes)
    common_cutoff = meta["common_reporting_cutoff"]
    rows: list[dict[str, object]] = []
    for farm_slug in FARM_SLUGS:
        weather = weather_by_farm[farm_slug]
        input_min = weather["date"].min().strftime("%Y-%m-%d")
        input_max = weather["date"].max().strftime("%Y-%m-%d")
        for year in YEARS:
            for period in ("calendar_year", "growing_season_apr_nov"):
                summary = summarise_weather(
                    weather,
                    farm_slug,
                    year,
                    period,
                    reporting_cutoff=common_cutoff,
                )
                rows.append(
                    {
                        "farm_slug": farm_slug,
                        "farm_label": FARM_SLUG_TO_LABEL[farm_slug],
                        "zone": FARM_SLUG_TO_ZONE[farm_slug],
                        "year": int(year),
                        "period": period,
                        "period_label": PERIOD_LABELS[period],
                        **summary,
                        "input_weather_date_min": input_min,
                        "input_weather_date_max": input_max,
                        "common_reporting_cutoff": common_cutoff,
                        "coverage_equal_across_farms": bool(
                            meta["coverage_equal_across_farms"]
                        ),
                        "history_preserved_through": meta[
                            "history_preserved_through"
                        ],
                        "weather_overlay_applied": bool(meta["overlay_applied"]),
                        "weather_overlay_refresh_id": meta["overlay_refresh_id"],
                        "source": source_note,
                        "spatial_scale": "farm_level_silo_grid_context_not_paddock",
                        "long_term_baseline_available": False,
                        "anomaly_calculated": False,
                        "rain_percentile_calculated": False,
                        "limitations": limitations,
                    }
                )
    out = pd.DataFrame(rows)
    if len(out) != 60:
        raise ValueError(f"Expected 60 climate context rows, found {len(out)}")
    return out, meta


def _extract_soil_inputs(paths):
    profile_frames: list[pd.DataFrame] = []
    stats_frames: list[pd.DataFrame] = []
    manifests: dict[str, dict] = {}
    for farm_slug in FARM_SLUGS:
        farm_dir = paths.farms_root / farm_slug
        profile = pd.read_csv(farm_dir / "derived" / "tables" / "slga_asf_profile.csv")
        stats = pd.read_csv(
            farm_dir / "derived" / "tables" / "slga_asf_property_stats.csv"
        )
        profile["field_id"] = profile["field_id"].astype(str)
        stats["field_id"] = stats["field_id"].astype(str)
        profile["farm_slug"] = farm_slug
        stats["farm_slug"] = farm_slug
        profile_frames.append(profile)
        stats_frames.append(stats)
        manifest_path = farm_dir / "manifests" / "slga_asf_ingest.json"
        manifests[farm_slug] = (
            json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest_path.exists()
            else {}
        )
    return (
        pd.concat(profile_frames, ignore_index=True),
        pd.concat(stats_frames, ignore_index=True),
        manifests,
    )


def build_soil(paths) -> tuple[pd.DataFrame, pd.DataFrame]:
    profile, stats, manifests = _extract_soil_inputs(paths)
    if len(profile) != 33:
        raise ValueError(f"Expected 33 soil profile field rows, found {len(profile)}")
    if len(stats) != 33 * 35:
        raise ValueError(
            f"Expected 1155 SLGA/ASF property-depth field rows, found {len(stats)}"
        )

    pixel = stats.groupby(["farm_slug", "field_id"], as_index=False).agg(
        n_property_depth_stats=("property", "size"),
        n_distinct_properties=("property", "nunique"),
        n_distinct_depths=("depth", "nunique"),
        n_pixels_min=("n_pixels", "min"),
        n_pixels_median=("n_pixels", "median"),
        n_pixels_max=("n_pixels", "max"),
        doi=("doi", lambda s: "; ".join(sorted({str(v) for v in s.dropna()}))),
        accessed_at=("accessed_at", lambda s: str(s.dropna().max()) if s.notna().any() else ""),
        source=("source", lambda s: "; ".join(sorted({str(v) for v in s.dropna()}))),
    )

    pixel_lookup = {
        (str(row.farm_slug), str(row.field_id)): row._asdict()
        for row in pixel.itertuples(index=False)
    }
    field_rows: list[dict[str, object]] = []
    for record in profile.to_dict(orient="records"):
        farm_slug = str(record["farm_slug"])
        field_id = str(record["field_id"])
        pix_row = pixel_lookup.get((farm_slug, field_id), {})

        def _num(key: str) -> float:
            value = record.get(key, np.nan)
            try:
                return float(value)
            except (TypeError, ValueError):
                return np.nan

        field_rows.append(
            {
                "zone": FARM_SLUG_TO_ZONE[farm_slug],
                "farm_slug": farm_slug,
                "farm_label": FARM_SLUG_TO_LABEL[farm_slug],
                "field_id": field_id,
                "field_slug": str(record.get("field_slug", field_id)),
                "paddock_name": str(record.get("paddock_name", "")),
                "soil_source": "slga_asf",
                "soil_dataset_label": (
                    "SLGA/ASF soil property rasters (approx. 90 m); not ANSIS site profiles"
                ),
                "not_ansis_site_profiles": True,
                "use_scope": "screening_level_soil_context_only",
                "decision_grade": False,
                "source": SOIL_SOURCE_NOTE,
                "doi": pix_row.get("doi", ""),
                "accessed_at": pix_row.get("accessed_at", ""),
                "farm_ingest_missing_fields": ";".join(
                    str(x) for x in manifests.get(farm_slug, {}).get("missing", [])
                ),
                "n_property_depth_stats": int(pix_row.get("n_property_depth_stats", 0)),
                "n_distinct_properties": int(pix_row.get("n_distinct_properties", 0)),
                "n_distinct_depths": int(pix_row.get("n_distinct_depths", 0)),
                "n_pixels_min": float(pix_row.get("n_pixels_min", np.nan)),
                "n_pixels_median": float(pix_row.get("n_pixels_median", np.nan)),
                "n_pixels_max": float(pix_row.get("n_pixels_max", np.nan)),
                "clay_pct_0_5": _num("CLAY_0-5cm"),
                "clay_pct_0_30": _num("CLAY_0_30"),
                "clay_pct_0_100": _num("CLAY_0_100"),
                "silt_pct_0_30": _num("SILT_0_30"),
                "silt_pct_0_100": _num("SILT_0_100"),
                "sand_pct_0_30": _num("SAND_0_30"),
                "sand_pct_0_100": _num("SAND_0_100"),
                "cec_meq_100g_0_30": _num("CEC_0_30"),
                "cec_meq_100g_0_100": _num("CEC_0_100"),
                "ph_cacl2_0_30": _num("PHCALCIUMCHLORIDE_0_30"),
                "ph_cacl2_0_100": _num("PHCALCIUMCHLORIDE_0_100"),
                "organic_carbon_pct_0_5": _num("CARBON_0-5cm"),
                "organic_carbon_pct_0_30": _num("CARBON_0_30"),
                "organic_carbon_pct_0_100": _num("CARBON_0_100"),
                "bulk_density_g_cm3_0_30": _num("BULKDENSITY_0_30"),
                "bulk_density_g_cm3_0_100": _num("BULKDENSITY_0_100"),
                "texture_usda_0_30": str(record.get("texture_usda_0_30", "")),
                "carbon_stock_t_ha_0_30": _num("carbon_stock_t_ha_0_30"),
                "carbon_stock_t_ha_0_100": _num("carbon_stock_t_ha_0_100"),
                "limitations": SOIL_LIMITATIONS,
            }
        )
    field_df = pd.DataFrame(field_rows)
    field_df = field_df.sort_values(["farm_slug", "paddock_name"]).reset_index(drop=True)

    depth_order = {"0-5cm": 0, "5-15cm": 1, "15-30cm": 2, "30-60cm": 3, "60-100cm": 4}
    summary_rows: list[dict[str, object]] = []
    for key, group in stats.groupby(
        ["property", "attribute", "units", "depth", "depth_top_m", "depth_thickness_m"],
        sort=False,
    ):
        prop, attribute, units, depth, top_m, thickness_m = key
        n_fields = int(group["field_id"].nunique())
        summary_rows.append(
            {
                "property": prop,
                "attribute": attribute,
                "units": units,
                "depth": depth,
                "depth_top_m": float(top_m),
                "depth_thickness_m": float(thickness_m),
                "n_fields": n_fields,
                "n_pixels_total": int(group["n_pixels"].sum()),
                "n_pixels_min": int(group["n_pixels"].min()),
                "n_pixels_median": float(group["n_pixels"].median()),
                "mean_of_field_means": round(float(group["mean"].mean()), 4),
                "median_of_field_means": round(float(group["mean"].median()), 4),
                "min_of_field_means": round(float(group["mean"].min()), 4),
                "max_of_field_means": round(float(group["mean"].max()), 4),
                "min_value_observed": round(float(group["min"].min()), 4),
                "max_value_observed": round(float(group["max"].max()), 4),
                "source": "slga_asf",
                "doi": "; ".join(sorted({str(v) for v in group["doi"].dropna()})),
                "accessed_at": str(group["accessed_at"].dropna().max()),
                "not_ansis_site_profiles": True,
                "use_scope": "screening_level_soil_context_only",
                "decision_grade": False,
                "limitations": SOIL_LIMITATIONS,
            }
        )
    summary = pd.DataFrame(summary_rows)
    summary["_depth_order"] = summary["depth"].map(depth_order).fillna(99)
    summary = (
        summary.sort_values(["property", "_depth_order"])
        .drop(columns=["_depth_order"])
        .reset_index(drop=True)
    )
    if len(summary) != 35:
        raise ValueError(f"Expected 35 soil property-depth summary rows, got {len(summary)}")
    return field_df, summary


def _load_terrain_sources(paths):
    rows: list[dict[str, object]] = []
    for farm_slug in FARM_SLUGS:
        farm_dir = paths.farms_root / farm_slug
        farm_summary = pd.read_csv(
            farm_dir / "derived" / "tables" / f"{farm_slug}_dem_summary.csv",
            dtype={"field_id": str, "field_slug": str},
        )
        names = pd.read_csv(
            farm_dir / "manifests" / "field-names.csv", dtype={"field_id": str}
        )
        name_lookup = {
            str(row.field_id): str(row.paddock_name)
            for row in names.itertuples(index=False)
        }
        for frow in farm_summary.itertuples(index=False):
            field_id = str(frow.field_id)
            field_dir = farm_dir / "fields" / field_id
            manifest_path = field_dir / "manifests" / "dem_terrain_manifest.json"
            manifest = (
                json.loads(manifest_path.read_text(encoding="utf-8"))
                if manifest_path.exists()
                else {}
            )
            terrain_summary = pd.read_csv(
                field_dir / "derived" / "tables" / "dem_terrain_summary.csv"
            )
            trow = terrain_summary.iloc[0] if len(terrain_summary) else {}
            selected = manifest.get("selected_source", {}) or {}
            processing = manifest.get("processing_parameters", {}) or {}

            def _clean(value) -> str:
                if value is None:
                    return ""
                if isinstance(value, float) and np.isnan(value):
                    return ""
                text = str(value).strip()
                return "" if text.lower() in {"nan", "none"} else text
            warnings = manifest.get("warnings", []) or []
            warning_text = " ".join(str(w) for w in warnings)
            selected_warnings = selected.get("warnings", []) or []
            selected_warning_text = " ".join(str(w) for w in selected_warnings)
            all_warning_text = (warning_text + " " + selected_warning_text).lower()
            rows.append(
                {
                    "zone": FARM_SLUG_TO_ZONE[farm_slug],
                    "farm_slug": farm_slug,
                    "farm_label": FARM_SLUG_TO_LABEL[farm_slug],
                    "field_id": field_id,
                    "paddock_name": name_lookup.get(field_id, ""),
                    "terrain_source_adapter": str(selected.get("adapter_id", "")),
                    "terrain_source_name": str(
                        selected.get("source_name")
                        or selected.get("adapter_name")
                        or ""
                    ),
                    "terrain_source_id": str(selected.get("source_id", "")),
                    "terrain_surface_type": str(
                        manifest.get("surface_type")
                        or selected.get("surface_type")
                        or ""
                    ),
                    "terrain_resolution_m": float(
                        manifest.get("source_resolution_m")
                        or selected.get("resolution_m")
                        or np.nan
                    ),
                    "terrain_acquisition_date": str(
                        selected.get("acquisition_date", "")
                    ),
                    "terrain_fallback_reason": str(
                        selected.get("fallback_reason", "")
                    ),
                    "terrain_dsm_fallback": bool(
                        str(selected.get("fallback_reason", "")) == "dsm_fallback"
                        or str(manifest.get("surface_type", "")) == "DSM"
                    ),
                    "terrain_source_citation": str(selected.get("citation", "")),
                    "terrain_source_license": str(selected.get("license", "")),
                    "terrain_data_status": str(frow.status),
                    "synthetic_fixture": bool(
                        manifest.get("synthetic_fixture", frow.synthetic_fixture)
                    ),
                    "analysis_crs": str(
                        manifest.get("analysis_crs") or frow.analysis_crs or ""
                    ),
                    "dem_conditioning_status": _clean(
                        processing.get("conditioning_status")
                        or trow.get("conditioning_status", "")
                        or frow.conditioning_status
                    ),
                    "dem_conditioning_backend": _clean(
                        processing.get("conditioning_backend")
                        or trow.get("conditioning_backend", "")
                    ),
                    "manifest_warning_count": int(len(warnings)),
                    "quality_warning_count": int(
                        trow.get("quality_warning_count", np.nan)
                    ),
                    "coarse_coverage_warning_present": bool(
                        "coarse dem coverage" in all_warning_text
                        or "limited worldwide 30m coverage" in all_warning_text
                    ),
                    "dsm_surface_warning_present": bool(
                        "dsm fallback selected" in all_warning_text
                        or "surface_type" in all_warning_text
                    ),
                    "conditioning_warning_present": bool(
                        "conditioning_backend_unavailable" in all_warning_text
                        or "conditioning backend unavailable" in all_warning_text
                    ),
                    "hydrology_proxy_warning_present": bool(
                        "advisory_hydrology_proxy" in all_warning_text
                    ),
                    "elevation_min_m": float(trow.get("elevation_min_m", np.nan)),
                    "elevation_max_m": float(trow.get("elevation_max_m", np.nan)),
                    "elevation_range_m": float(trow.get("elevation_range_m", np.nan)),
                    "slope_percent_p05": float(trow.get("slope_percent_p05", np.nan)),
                    "slope_percent_p50": float(trow.get("slope_percent_p50", np.nan)),
                    "slope_percent_p95": float(trow.get("slope_percent_p95", np.nan)),
                    "use_scope": "screening_level_terrain_context_only",
                    "decision_grade": False,
                    "bare_earth_dtm": False,
                    "hydrology_proxy_outputs_omitted": True,
                    "erosion_proxy_outputs_omitted": True,
                    "ponding_proxy_outputs_omitted": True,
                    "limitations": TERRAIN_LIMITATIONS,
                }
            )
    return pd.DataFrame(rows)


def build_terrain(paths) -> pd.DataFrame:
    out = _load_terrain_sources(paths)
    if len(out) != 33:
        raise ValueError(f"Expected 33 terrain field rows, found {len(out)}")
    return out.sort_values(["farm_slug", "paddock_name"]).reset_index(drop=True)


def run(runtime_root=None) -> dict:
    paths = resolve_runtime_paths(runtime_root)
    require_runtime_inputs(paths)
    paths.ensure_project_dirs()

    climate, climate_meta = build_climate(paths)
    soil_field, soil_depth = build_soil(paths)
    terrain = build_terrain(paths)

    write_csv(climate, paths.tables_dir / "climate_farm_season_context.csv")
    write_csv(soil_field, paths.tables_dir / "soil_field_context.csv")
    write_csv(soil_depth, paths.tables_dir / "soil_property_depth_summary.csv")
    write_csv(terrain, paths.tables_dir / "terrain_field_context.csv")

    report = {
        "generated_at_utc": utc_now(),
        "climate": {
            "rows": int(len(climate)),
            "farms": int(climate["farm_slug"].nunique()),
            "years": [int(y) for y in sorted(climate["year"].unique())],
            "periods": sorted(climate["period"].unique().tolist()),
            "incomplete_rows": int((~climate["period_complete"]).sum()),
            "incomplete_periods": sorted(
                {
                    f"{row.year}:{row.period}"
                    for row in climate[~climate["period_complete"]].itertuples(index=False)
                }
            ),
            "reporting_cutoff": climate_meta["common_reporting_cutoff"],
            "coverage_equal_across_farms": climate_meta[
                "coverage_equal_across_farms"
            ],
            "per_farm_date_min": climate_meta["per_farm_date_min"],
            "per_farm_date_max": climate_meta["per_farm_date_max"],
            "history_preserved_through": climate_meta[
                "history_preserved_through"
            ],
            "base_weather_rows": climate_meta["base_weather_rows"],
            "base_weather_sha256": climate_meta["base_weather_sha256"],
            "weather_overlay": {
                "applied": climate_meta["overlay_applied"],
                "refresh_id": climate_meta["overlay_refresh_id"],
                "refresh_date": climate_meta["overlay_refresh_date"],
                "overlay_path": climate_meta["overlay_path"],
                "manifest_path": climate_meta["overlay_manifest_path"],
                "overlay_sha256": climate_meta["overlay_sha256"],
                "manifest_sha256": climate_meta["overlay_manifest_sha256"],
                "rows": climate_meta["overlay_rows"],
                "per_farm_rows": climate_meta["overlay_per_farm_rows"],
                "date_min": climate_meta["overlay_date_min"],
                "date_max": climate_meta["overlay_date_max"],
            },
            "historical_revisions": climate_meta["historical_revisions"],
            "new_source_code_flags": climate_meta["new_source_code_flags"],
            "source": str(climate["source"].iloc[0]),
            "limitations": str(climate["limitations"].iloc[0]),
            "long_term_baseline_available": False,
            "anomaly_calculated": False,
        },
        "soil": {
            "field_rows": int(len(soil_field)),
            "property_depth_summary_rows": int(len(soil_depth)),
            "fields": int(soil_field["field_id"].nunique()),
            "properties": sorted(soil_depth["property"].unique().tolist()),
            "depths": sorted(
                soil_depth["depth"].unique().tolist(),
                key=lambda d: float(soil_depth.loc[soil_depth["depth"] == d, "depth_top_m"].iloc[0]),
            ),
            "source": SOIL_SOURCE_NOTE,
            "doi": sorted(soil_depth["doi"].unique().tolist()),
            "doi_by_property": {
                str(prop): sorted(group["doi"].unique().tolist())
                for prop, group in soil_depth.groupby("property", sort=True)
            },
            "limitations": SOIL_LIMITATIONS,
            "not_ansis_site_profiles": True,
            "decision_grade": False,
        },
        "terrain": {
            "rows": int(len(terrain)),
            "fields": int(terrain["field_id"].nunique()),
            "surface_types": sorted(terrain["terrain_surface_type"].unique().tolist()),
            "adapters": sorted(terrain["terrain_source_adapter"].unique().tolist()),
            "dsm_fallback_fields": int(terrain["terrain_dsm_fallback"].sum()),
            "coarse_coverage_warning_fields": int(
                terrain["coarse_coverage_warning_present"].sum()
            ),
            "conditioning_statuses": sorted(
                terrain["dem_conditioning_status"].unique().tolist()
            ),
            "conditioning_warning_fields": int(
                terrain["conditioning_warning_present"].sum()
            ),
            "hydrology_proxy_outputs_omitted": True,
            "limitations": TERRAIN_LIMITATIONS,
            "decision_grade": False,
            "bare_earth_dtm": False,
        },
    }
    write_json(report, paths.reports_dir / "environment_build_report.json")

    print(
        f"climate rows: {len(climate)} | reporting cutoff: "
        f"{climate_meta['common_reporting_cutoff']} | overlay: "
        f"{climate_meta['overlay_applied']} ({climate_meta['overlay_rows']} rows) | "
        f"incomplete: {report['climate']['incomplete_rows']} "
        f"({report['climate']['incomplete_periods']})"
    )
    print(
        f"soil field rows: {len(soil_field)} | property-depth rows: {len(soil_depth)} | "
        f"doi={report['soil']['doi']}"
    )
    print(
        f"terrain rows: {len(terrain)} | DSM fallback={report['terrain']['dsm_fallback_fields']} | "
        f"conditioning={report['terrain']['conditioning_statuses']}"
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_runtime_args(parser)
    args = parser.parse_args(argv)
    run(runtime_root=args.runtime_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
