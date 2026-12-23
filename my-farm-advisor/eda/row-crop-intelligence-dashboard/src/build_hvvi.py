#!/usr/bin/env python3
"""Build spatial HVVI summaries from per-acquisition NDVI observations.

HVVI is a **spatial** within-paddock variability index, not a temporal
coefficient of variation across dates. For every valid acquisition the mean
and spatial standard deviation of NDVI across the paddock's valid pixels give
a spatial CV (``spatial SD / spatial mean * 100``). Within each approved
60-day DAS band (0-59, 60-119, 120-179) the per-acquisition spatial CVs are
summarised with **median + IQR as primary** and **mean + SD as supplementary**.

Rules enforced here:

* A summary needs at least 3 valid HVVI observations in the field-year-band.
  ``n=1-2`` returns ``insufficient_observations``; ``n=0`` returns
  ``no_observations``. No metrics are computed when the threshold is not met.
* HVVI is never calculated at 180 DAS or later; there are no band rows there.
* All pasture is excluded from DAS-based HVVI.
* Established pasture receives a separate season-long calendar-window spatial
  HVVI (April 1 to November 30 per year), labelled separately and never ranked
  against crop DAS HVVI. No monthly pasture HVVI is computed.
* Sown pasture stays in calendar NDVI context only and has no HVVI.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from common import (  # noqa: E402
    HVVI_DAS_BANDS,
    MAX_HVVI_DAS,
    MIN_HVVI_OBS,
    MONTHLY_PASTURE_HVVI_ENABLED,
    THRESHOLD_CONTRACT,
    add_runtime_args,
    bool_series,
    require_runtime_inputs,
    resolve_runtime_paths,
    utc_now,
    write_csv,
    write_json,
)

METRIC_COLUMNS = (
    "hvvi_median_spatial_cv_pct",
    "hvvi_q1_spatial_cv_pct",
    "hvvi_q3_spatial_cv_pct",
    "hvvi_iqr_spatial_cv_pct",
    "hvvi_mean_spatial_cv_pct",
    "hvvi_sd_spatial_cv_pct",
    "hvvi_min_spatial_cv_pct",
    "hvvi_max_spatial_cv_pct",
)


def hvvi_status(n_obs: int) -> str:
    if n_obs >= MIN_HVVI_OBS:
        return "computed"
    if n_obs >= 1:
        return "insufficient_observations"
    return "no_observations"


def summarise_spatial_cv(values: pd.Series | np.ndarray) -> dict[str, float]:
    """Summarise per-acquisition spatial CV values (ddof=1 for SD)."""

    arr = np.asarray(pd.Series(values).dropna(), dtype="float64")
    if arr.size < MIN_HVVI_OBS:
        return {column: np.nan for column in METRIC_COLUMNS}
    q1 = float(np.percentile(arr, 25))
    q3 = float(np.percentile(arr, 75))
    median = float(np.median(arr))
    mean = float(arr.mean())
    sd = float(arr.std(ddof=1)) if arr.size > 1 else np.nan
    return {
        "hvvi_median_spatial_cv_pct": median,
        "hvvi_q1_spatial_cv_pct": q1,
        "hvvi_q3_spatial_cv_pct": q3,
        "hvvi_iqr_spatial_cv_pct": q3 - q1,
        "hvvi_mean_spatial_cv_pct": mean,
        "hvvi_sd_spatial_cv_pct": sd,
        "hvvi_min_spatial_cv_pct": float(arr.min()),
        "hvvi_max_spatial_cv_pct": float(arr.max()),
    }


def _read_inputs(paths):
    history = pd.read_csv(
        paths.tables_dir / "crop_history_managed.csv",
        dtype={
            "unit_key": str,
            "runtime_field_id": str,
            "farm_slug": str,
            "paddock": str,
            "sowing_date": str,
        },
    )
    acquisitions = pd.read_csv(
        paths.tables_dir / "ndvi_acquisitions_all.csv",
        dtype={
            "unit_key": str,
            "runtime_field_id": str,
            "farm_slug": str,
            "paddock": str,
            "sowing_date": str,
            "ndvi_tif": str,
            "scene_id": str,
        },
    )
    for col in (
        "valid_fraction_pass",
        "n_px_pass",
        "ndvi_mean_pass",
        "valid_base",
        "hvvi_eligible",
        "das_hvvi_eligible",
    ):
        acquisitions[col] = bool_series(acquisitions[col])
    if "in_das_hvvi_window" in acquisitions.columns:
        acquisitions["in_das_hvvi_window"] = bool_series(
            acquisitions["in_das_hvvi_window"]
        )
    acquisitions["das"] = pd.to_numeric(acquisitions["das"], errors="coerce")
    return history, acquisitions


def build_das_observations(acquisitions: pd.DataFrame) -> pd.DataFrame:
    sown = acquisitions["pasture_class"] == "sown_crop"
    band_mask = acquisitions["das_hvvi_band"].fillna("").astype(str) != ""
    eligible = acquisitions["hvvi_eligible"].astype(bool)
    selected = acquisitions[sown & band_mask & eligible].copy()
    if (selected["das"] > MAX_HVVI_DAS).any() or (selected["das"] < 0).any():
        raise ValueError("DAS HVVI observations outside approved 0-179 window")
    if (selected["pasture_class"] != "sown_crop").any():
        raise ValueError("Non-sown-crop record entered DAS HVVI observations")
    selected["hvvi_value_spatial_cv_pct"] = selected["ndvi_cv_pct"]
    selected["spatial_ndvi_mean"] = selected["ndvi_mean"]
    selected["spatial_ndvi_sd"] = selected["ndvi_sd"]
    selected["hvvi_method_family"] = "das_60day_band_spatial_hvvi"
    selected["hvvi_summary_primary"] = "median_and_iqr"
    selected["hvvi_summary_supplementary"] = "mean_and_sd"
    selected["interpolation_applied"] = False
    selected = selected.sort_values(
        ["farm_slug", "year", "paddock", "das", "scene_date", "scene_id"],
        kind="stable",
    ).reset_index(drop=True)
    # Explicitly drop any pre-existing helper boolean that could be ambiguous.
    if "in_das_hvvi_window" in selected.columns:
        selected = selected.drop(columns=["in_das_hvvi_window"])
    return selected


def build_das_band_summary(
    history: pd.DataFrame, acquisitions: pd.DataFrame
) -> pd.DataFrame:
    sown_history = history[history["pasture_class"] == "sown_crop"].copy()
    if len(sown_history) != 149:
        raise ValueError(
            f"Expected 149 sown-crop managed field-years, found {len(sown_history)}"
        )
    banded = acquisitions[
        (acquisitions["pasture_class"] == "sown_crop")
        & acquisitions["das_hvvi_band"].notna()
        & (acquisitions["das_hvvi_band"].astype(str) != "")
    ].copy()

    obs_by_key: dict[tuple[str, int, str, str], pd.DataFrame] = {}
    for (farm, year, paddock, band), group in banded.groupby(
        ["farm_slug", "year", "paddock", "das_hvvi_band"], sort=False
    ):
        obs_by_key[(str(farm), int(year), str(paddock), str(band))] = group

    rows: list[dict[str, object]] = []
    for record in sown_history.itertuples(index=False):
        for start, end, label in HVVI_DAS_BANDS:
            key = (str(record.farm_slug), int(record.year), str(record.paddock), label)
            group = obs_by_key.get(key)
            if group is None:
                group = banded.iloc[0:0]
            hvvi_obs = group[group["hvvi_eligible"].astype(bool)]
            n_scenes = int(len(group))
            n_base = int(group["valid_base"].astype(bool).sum()) if len(group) else 0
            n_hvvi = int(len(hvvi_obs))
            status = hvvi_status(n_hvvi)
            metrics = summarise_spatial_cv(
                hvvi_obs["ndvi_cv_pct"] if n_hvvi >= MIN_HVVI_OBS else pd.Series([])
            )
            support_das = pd.to_numeric(hvvi_obs["das"], errors="coerce").dropna()
            support_dates = hvvi_obs["scene_date"].dropna().astype(str)
            rows.append(
                {
                    "zone": record.zone,
                    "farm_slug": record.farm_slug,
                    "farm_label": record.farm_label,
                    "year": int(record.year),
                    "paddock": record.paddock,
                    "unit_key": record.unit_key,
                    "runtime_field_id": str(record.runtime_field_id),
                    "area_ha": float(record.area_ha),
                    "crop_history": record.crop_history,
                    "variety": "" if pd.isna(record.variety) else record.variety,
                    "sowing_date": "" if pd.isna(record.sowing_date) else record.sowing_date,
                    "pasture_class": "sown_crop",
                    "das_band": label,
                    "das_start": int(start),
                    "das_end": int(end),
                    "n_scenes_in_band": n_scenes,
                    "n_base_valid_in_band": n_base,
                    "n_hvvi_observations": n_hvvi,
                    "min_required_hvvi_observations": MIN_HVVI_OBS,
                    "hvvi_status": status,
                    "hvvi_method_family": "das_60day_band_spatial_hvvi",
                    "hvvi_summary_primary": "median_and_iqr",
                    "hvvi_summary_supplementary": "mean_and_sd",
                    "support_first_das": float(support_das.min()) if len(support_das) else np.nan,
                    "support_last_das": float(support_das.max()) if len(support_das) else np.nan,
                    "support_median_das": float(support_das.median()) if len(support_das) else np.nan,
                    "support_first_date": str(support_dates.min()) if len(support_dates) else "",
                    "support_last_date": str(support_dates.max()) if len(support_dates) else "",
                    "interpolation_applied": False,
                    **metrics,
                }
            )
    out = pd.DataFrame(rows)
    if len(out) != len(sown_history) * len(HVVI_DAS_BANDS):
        raise ValueError(f"Expected 447 DAS HVVI band rows, got {len(out)}")
    expected_computed = out.groupby("das_band")["hvvi_status"].apply(
        lambda s: int((s == "computed").sum())
    )
    expected_n = out.groupby("das_band")["n_hvvi_observations"].sum()
    if expected_n.to_dict() != {"0-59": 475, "60-119": 572, "120-179": 574}:
        raise ValueError(
            f"HVVI observation counts do not reconcile Phase 0: {expected_n.to_dict()}"
        )
    if expected_computed.to_dict() != {"0-59": 121, "60-119": 140, "120-179": 127}:
        raise ValueError(
            f"Computed HVVI field-year counts do not reconcile Phase 0: {expected_computed.to_dict()}"
        )
    return out


def _coverage_from_summary(summary: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for key, group in summary.groupby(group_cols, sort=True):
        if not isinstance(key, tuple):
            key = (key,)
        base = dict(zip(group_cols, key))
        n_fy = len(group)
        computed = int((group["hvvi_status"] == "computed").sum())
        insufficient = int((group["hvvi_status"] == "insufficient_observations").sum())
        no_obs = int((group["hvvi_status"] == "no_observations").sum())
        rows.append(
            {
                **base,
                "das_start": int(group["das_start"].iloc[0]),
                "das_end": int(group["das_end"].iloc[0]),
                "field_years_total": int(n_fy),
                "n_ge1_hvvi_obs": int((group["n_hvvi_observations"] >= 1).sum()),
                "n_ge2_hvvi_obs": int((group["n_hvvi_observations"] >= 2).sum()),
                "n_ge3_hvvi_obs": int((group["n_hvvi_observations"] >= 3).sum()),
                "computed_field_years": computed,
                "insufficient_observations_field_years": insufficient,
                "no_observations_field_years": no_obs,
                "pct_computed": round(computed / n_fy * 100.0, 1) if n_fy else np.nan,
                "pct_insufficient": round(insufficient / n_fy * 100.0, 1) if n_fy else np.nan,
                "pct_no_observations": round(no_obs / n_fy * 100.0, 1) if n_fy else np.nan,
                "total_base_valid_observations": int(group["n_base_valid_in_band"].sum()),
                "total_hvvi_observations": int(group["n_hvvi_observations"].sum()),
                "mean_hvvi_obs_per_field_year": round(
                    float(group["n_hvvi_observations"].mean()), 2
                ),
                "median_hvvi_obs_per_field_year": float(
                    group["n_hvvi_observations"].median()
                ),
                "max_hvvi_obs_per_field_year": int(
                    group["n_hvvi_observations"].max()
                ),
                "min_required_hvvi_observations": MIN_HVVI_OBS,
            }
        )
    result = pd.DataFrame(rows)
    sort_cols = ["das_start"] + [c for c in group_cols if c != "das_band"]
    return result.sort_values(sort_cols, kind="stable").reset_index(drop=True)


def build_established_pasture(history: pd.DataFrame, acquisitions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    established_history = history[
        history["pasture_class"] == "established_pasture"
    ].copy()
    if len(established_history) != 10:
        raise ValueError(
            f"Expected 10 established-pasture field-years, found {len(established_history)}"
        )
    est_acq = acquisitions[
        acquisitions["pasture_class"] == "established_pasture"
    ].copy()
    obs_rows: list[dict[str, object]] = []
    summary_rows: list[dict[str, object]] = []

    for record in established_history.itertuples(index=False):
        year = int(record.year)
        window_start = f"{year}-04-01"
        window_end = f"{year}-11-30"
        group = est_acq[
            (est_acq["farm_slug"] == record.farm_slug)
            & (est_acq["year"] == year)
            & (est_acq["paddock"] == record.paddock)
        ].copy()
        scene_dates = pd.to_datetime(group["scene_date"], errors="coerce")
        in_window = (scene_dates >= pd.Timestamp(window_start)) & (
            scene_dates <= pd.Timestamp(window_end)
        )
        window_group = group[in_window.fillna(False)].copy()
        window_group["calendar_window_start"] = window_start
        window_group["calendar_window_end"] = window_end
        window_group["calendar_window_label"] = "apr_nov"
        window_group["pasture_hvvi_scope"] = (
            "established_pasture_season_long_calendar_window_spatial_hvvi"
        )
        window_group["comparable_to_crop_das_hvvi"] = False
        window_group["ranking_group"] = "established_pasture_calendar_hvvi_only"
        window_group["monthly_hvvi_calculated"] = False
        hvvi_obs = window_group[window_group["hvvi_eligible"].astype(bool)].copy()
        hvvi_obs["hvvi_value_spatial_cv_pct"] = hvvi_obs["ndvi_cv_pct"]
        hvvi_obs["spatial_ndvi_mean"] = hvvi_obs["ndvi_mean"]
        hvvi_obs["spatial_ndvi_sd"] = hvvi_obs["ndvi_sd"]
        hvvi_obs["hvvi_method_family"] = (
            "calendar_window_spatial_hvvi_established_pasture"
        )
        hvvi_obs["hvvi_summary_primary"] = "median_and_iqr"
        hvvi_obs["hvvi_summary_supplementary"] = "mean_and_sd"
        hvvi_obs["interpolation_applied"] = False
        obs_rows.append(hvvi_obs)

        n_hvvi = int(len(hvvi_obs))
        status = hvvi_status(n_hvvi)
        metrics = summarise_spatial_cv(
            hvvi_obs["ndvi_cv_pct"] if n_hvvi >= MIN_HVVI_OBS else pd.Series([])
        )
        support_dates = hvvi_obs["scene_date"].dropna().astype(str)
        summary_rows.append(
            {
                "zone": record.zone,
                "farm_slug": record.farm_slug,
                "farm_label": record.farm_label,
                "year": year,
                "paddock": record.paddock,
                "unit_key": record.unit_key,
                "runtime_field_id": str(record.runtime_field_id),
                "area_ha": float(record.area_ha),
                "crop_history": record.crop_history,
                "pasture_class": "established_pasture",
                "sowing_date_status": record.sowing_date_status,
                "hvvi_method_family": "calendar_window_spatial_hvvi_established_pasture",
                "pasture_hvvi_scope": (
                    "established_pasture_season_long_calendar_window_spatial_hvvi"
                ),
                "calendar_window_label": "apr_nov",
                "calendar_window_start": window_start,
                "calendar_window_end": window_end,
                "calendar_window_definition": (
                    "April 1 to November 30 inclusive; season-long calendar window "
                    "per established-pasture field-year"
                ),
                "n_scenes_managed_season": int(len(group)),
                "n_scenes_in_calendar_window": int(len(window_group)),
                "n_scenes_outside_calendar_window": int(len(group) - len(window_group)),
                "n_base_valid_in_calendar_window": int(
                    window_group["valid_base"].astype(bool).sum()
                )
                if len(window_group)
                else 0,
                "n_hvvi_observations": n_hvvi,
                "min_required_hvvi_observations": MIN_HVVI_OBS,
                "hvvi_status": status,
                "hvvi_summary_primary": "median_and_iqr",
                "hvvi_summary_supplementary": "mean_and_sd",
                "support_first_date": str(support_dates.min()) if len(support_dates) else "",
                "support_last_date": str(support_dates.max()) if len(support_dates) else "",
                "comparable_to_crop_das_hvvi": False,
                "ranked_with_crop_das_hvvi": False,
                "ranking_group": "established_pasture_calendar_hvvi_only",
                "monthly_hvvi_calculated": False,
                "interpolation_applied": False,
                **metrics,
            }
        )

    observations = (
        pd.concat(obs_rows, ignore_index=True)
        if obs_rows
        else pd.DataFrame()
    )
    if len(observations):
        observations = observations.sort_values(
            ["farm_slug", "year", "paddock", "scene_date", "scene_id"],
            kind="stable",
        ).reset_index(drop=True)
    summary = pd.DataFrame(summary_rows)
    return summary, observations


def build_pasture_scope(
    history: pd.DataFrame,
    acquisitions: pd.DataFrame,
    established_summary: pd.DataFrame,
) -> pd.DataFrame:
    pasture = history[history["pasture_class"].isin(["established_pasture", "sown_pasture"])].copy()
    if len(pasture) != 15:
        raise ValueError(f"Expected 15 pasture field-years, found {len(pasture)}")
    est_lookup = established_summary.set_index(
        ["farm_slug", "year", "paddock"]
    ).to_dict(orient="index")
    rows: list[dict[str, object]] = []
    for record in pasture.itertuples(index=False):
        key = (str(record.farm_slug), int(record.year), str(record.paddock))
        group = acquisitions[
            (acquisitions["farm_slug"] == record.farm_slug)
            & (acquisitions["year"] == int(record.year))
            & (acquisitions["paddock"] == record.paddock)
        ]
        est = est_lookup.get(key, {})
        is_est = record.pasture_class == "established_pasture"
        rows.append(
            {
                "zone": record.zone,
                "farm_slug": record.farm_slug,
                "farm_label": record.farm_label,
                "year": int(record.year),
                "paddock": record.paddock,
                "unit_key": record.unit_key,
                "runtime_field_id": str(record.runtime_field_id),
                "area_ha": float(record.area_ha),
                "crop_history": record.crop_history,
                "pasture_class": record.pasture_class,
                "sowing_date": "" if pd.isna(record.sowing_date) else record.sowing_date,
                "sowing_date_status": record.sowing_date_status,
                "scope_status": (
                    "separate_calendar_window_spatial_hvvi_established_pasture_only"
                    if is_est
                    else "calendar_ndvi_context_only_no_hvvi"
                ),
                "das_hvvi_applied": False,
                "calendar_hvvi_applied": bool(is_est),
                "calendar_hvvi_window": "apr_nov" if is_est else "",
                "monthly_hvvi_applied": False,
                "monthly_hvvi_enabled": MONTHLY_PASTURE_HVVI_ENABLED,
                "n_scenes": int(len(group)),
                "n_base_valid": int(group["valid_base"].astype(bool).sum()) if len(group) else 0,
                "n_hvvi_eligible": int(group["hvvi_eligible"].astype(bool).sum()) if len(group) else 0,
                "n_hvvi_observations_calendar_window": int(
                    est.get("n_hvvi_observations", 0)
                )
                if is_est
                else 0,
                "calendar_hvvi_status": est.get("hvvi_status", "not_applicable")
                if is_est
                else "not_applicable_no_hvvi",
                "comparable_to_crop_das_hvvi": False,
                "ranked_with_crop_das_hvvi": False,
                "interpolation_applied": False,
                "note": (
                    "Established pasture: separate Apr-Nov calendar-window spatial HVVI; "
                    "null sowing date; not ranked against DAS-based crop HVVI."
                    if is_est
                    else "Sown pasture: calendar NDVI context only; excluded from all HVVI "
                    "and from DAS-based summaries in this initial implementation."
                ),
            }
        )
    return pd.DataFrame(rows)


def run(runtime_root=None) -> dict:
    paths = resolve_runtime_paths(runtime_root)
    require_runtime_inputs(paths)
    paths.ensure_project_dirs()
    if not (paths.tables_dir / "ndvi_acquisitions_all.csv").exists():
        raise SystemExit(
            "missing ndvi_acquisitions_all.csv; run build_ndvi_acquisitions.py first"
        )

    history, acquisitions = _read_inputs(paths)
    observations = build_das_observations(acquisitions)
    das_summary = build_das_band_summary(history, acquisitions)

    write_csv(observations, paths.tables_dir / "hvvi_das_observations.csv")
    write_csv(das_summary, paths.tables_dir / "hvvi_das_band_summary.csv")

    coverage_overall = _coverage_from_summary(das_summary, ["das_band"])
    coverage_by_crop = _coverage_from_summary(
        das_summary, ["das_band", "crop_history"]
    )
    coverage_by_year = _coverage_from_summary(das_summary, ["das_band", "year"])
    write_csv(
        coverage_overall, paths.tables_dir / "hvvi_das_coverage_overall.csv"
    )
    write_csv(
        coverage_by_crop, paths.tables_dir / "hvvi_das_coverage_by_crop.csv"
    )
    write_csv(
        coverage_by_year, paths.tables_dir / "hvvi_das_coverage_by_year.csv"
    )

    established_summary, established_observations = build_established_pasture(
        history, acquisitions
    )
    pasture_scope = build_pasture_scope(
        history, acquisitions, established_summary
    )
    write_csv(
        established_summary,
        paths.tables_dir / "hvvi_pasture_established_calendar_summary.csv",
    )
    write_csv(
        established_observations,
        paths.tables_dir
        / "hvvi_pasture_established_calendar_observations.csv",
    )
    write_csv(pasture_scope, paths.tables_dir / "hvvi_pasture_scope.csv")

    method_contract = {
        "generated_at_utc": utc_now(),
        "hvvi_definition": (
            "Spatial HVVI: per valid acquisition, spatial CV = spatial SD / spatial mean * 100 "
            "across valid paddock NDVI pixels (SD ddof=1); summarise per-acquisition spatial CVs "
            "within approved 60-day DAS band."
        ),
        "primary_summary": "median and IQR (Q1, Q3) of per-acquisition spatial CV",
        "supplementary_summary": "mean and SD (ddof=1) of per-acquisition spatial CV",
        "thresholds": THRESHOLD_CONTRACT,
        "statuses": {
            "computed": f"n >= {MIN_HVVI_OBS}",
            "insufficient_observations": "n in 1-2",
            "no_observations": "n = 0",
        },
        "das_bands": [
            {"label": label, "start": start, "end": end}
            for start, end, label in HVVI_DAS_BANDS
        ],
        "max_hvvi_das": MAX_HVVI_DAS,
        "no_das_hvvi_at_or_after_180": True,
        "no_temporal_cv_as_hvvi": True,
        "pasture_rules": {
            "all_pasture_excluded_from_das_hvvi": True,
            "established_pasture_separate_calendar_window_hvvi": {
                "window_label": "apr_nov",
                "window_definition": "April 1 to November 30 inclusive per field-year",
                "min_observations": MIN_HVVI_OBS,
                "comparable_to_crop_das_hvvi": False,
                "ranked_with_crop_das_hvvi": False,
            },
            "sown_pasture_scope": "calendar_ndvi_context_only_no_hvvi",
            "monthly_pasture_hvvi_enabled": MONTHLY_PASTURE_HVVI_ENABLED,
            "monthly_pasture_hvvi_calculated": False,
        },
        "interpolation_applied": False,
    }
    write_json(
        method_contract, paths.reports_dir / "hvvi_method_contract.json"
    )

    status_counts = (
        das_summary["hvvi_status"].value_counts().sort_index().to_dict()
    )
    by_band_status = {
        band: group["hvvi_status"].value_counts().sort_index().to_dict()
        for band, group in das_summary.groupby("das_band", sort=True)
    }
    report = {
        "generated_at_utc": utc_now(),
        "sown_crop_field_years": int(history["pasture_class"].eq("sown_crop").sum()),
        "established_pasture_field_years": int(
            history["pasture_class"].eq("established_pasture").sum()
        ),
        "sown_pasture_field_years": int(
            history["pasture_class"].eq("sown_pasture").sum()
        ),
        "das_band_rows": int(len(das_summary)),
        "das_observation_rows": int(len(observations)),
        "status_counts": {str(k): int(v) for k, v in status_counts.items()},
        "status_counts_by_band": {
            str(band): {str(k): int(v) for k, v in counts.items()}
            for band, counts in by_band_status.items()
        },
        "established_pasture_status_counts": {
            str(k): int(v)
            for k, v in established_summary["hvvi_status"]
            .value_counts()
            .sort_index()
            .to_dict()
            .items()
        },
        "established_pasture_observation_rows": int(len(established_observations)),
        "pasture_scope_rows": int(len(pasture_scope)),
        "monthly_pasture_hvvi_calculated": False,
        "temporal_cv_called_hvvi": False,
        "interpolation_applied": False,
    }
    write_json(report, paths.reports_dir / "hvvi_build_report.json")

    print(
        f"DAS HVVI band rows: {len(das_summary)} | observations: {len(observations)} | "
        f"statuses: {status_counts}"
    )
    print(f"statuses by band: {by_band_status}")
    print(
        f"established pasture rows: {len(established_summary)} | statuses: "
        f"{report['established_pasture_status_counts']}"
    )
    print(f"pasture scope rows: {len(pasture_scope)} (no monthly pasture HVVI)")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_runtime_args(parser)
    args = parser.parse_args(argv)
    run(runtime_root=args.runtime_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
