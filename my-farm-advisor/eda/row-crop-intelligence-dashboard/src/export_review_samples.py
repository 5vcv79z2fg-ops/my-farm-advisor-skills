#!/usr/bin/env python3
"""Export small deterministic Phase 2 review samples into docs/phase-2-samples/.

The full derived tables, cache and reports stay in the runtime namespace
(outside Git). This script writes only small representative slices and a few
compact summary tables that reviewers can read without runtime access.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from common import (  # noqa: E402
    add_runtime_args,
    require_runtime_inputs,
    resolve_runtime_paths,
    utc_now,
    write_csv,
)

SKILL_ROOT = HERE.parent
DEFAULT_OUT = SKILL_ROOT / "docs" / "phase-2-samples"

# Representative sown-crop field-years: merged runtime geometry all bands
# computed; historical geometry with insufficient 120-179; historical split
# child all computed; calendar/no-scenes case with no_observations in 120-179.
SELECTED_FIELD_YEARS = (
    ("kanoona", 2025, "Copperbella", "Merged runtime geometry (2025); all three 60-day bands computed"),
    ("kanoona", 2022, "Copperbella", "Historical geometry (2022); 0-59 and 60-119 computed, 120-179 insufficient (n=1)"),
    ("kanoona", 2023, "Hayshed", "Historical split-child geometry (2023); all three bands computed"),
    ("rio", 2022, "Rio Chanel", "Canola field-year; 120-179 has no observations (no_observations)"),
)
SELECTED_PASTURE_FIELD_YEARS = (
    ("kanoona", 2024, "Pump Lane", "Established pasture, separate Apr-Nov calendar-window spatial HVVI"),
    ("kanoona", 2023, "Back of Stewarts", "Established pasture, separate Apr-Nov calendar-window spatial HVVI"),
)


def _key_mask(df: pd.DataFrame, keys: tuple) -> pd.Series:
    mask = pd.Series(False, index=df.index)
    for farm, year, paddock in keys:
        mask |= (
            (df["farm_slug"] == farm)
            & (df["year"].astype(int) == int(year))
            & (df["paddock"] == paddock)
        )
    return mask


def run(runtime_root=None, out_dir: str | Path | None = None) -> dict:
    paths = resolve_runtime_paths(runtime_root)
    require_runtime_inputs(paths)
    dest = Path(out_dir).expanduser().resolve() if out_dir else DEFAULT_OUT
    dest.mkdir(parents=True, exist_ok=True)

    keys = tuple((f, y, p) for f, y, p, _ in SELECTED_FIELD_YEARS)
    pasture_keys = tuple((f, y, p) for f, y, p, _ in SELECTED_PASTURE_FIELD_YEARS)

    history = pd.read_csv(
        paths.tables_dir / "crop_history_managed.csv",
        dtype={"farm_slug": str, "paddock": str, "unit_key": str, "runtime_field_id": str},
    )
    acquisitions = pd.read_csv(
        paths.tables_dir / "ndvi_acquisitions_all.csv",
        dtype={"farm_slug": str, "paddock": str, "unit_key": str, "runtime_field_id": str},
    )
    coverage = pd.read_csv(
        paths.tables_dir / "ndvi_field_year_coverage.csv",
        dtype={"farm_slug": str, "paddock": str, "unit_key": str, "runtime_field_id": str},
    )
    band_summary = pd.read_csv(
        paths.tables_dir / "hvvi_das_band_summary.csv",
        dtype={"farm_slug": str, "paddock": str, "unit_key": str, "runtime_field_id": str},
    )
    das_obs = pd.read_csv(
        paths.tables_dir / "hvvi_das_observations.csv",
        dtype={"farm_slug": str, "paddock": str, "unit_key": str, "runtime_field_id": str},
    )
    pasture_summary = pd.read_csv(
        paths.tables_dir / "hvvi_pasture_established_calendar_summary.csv",
        dtype={"farm_slug": str, "paddock": str, "unit_key": str, "runtime_field_id": str},
    )
    pasture_obs = pd.read_csv(
        paths.tables_dir / "hvvi_pasture_established_calendar_observations.csv",
        dtype={"farm_slug": str, "paddock": str, "unit_key": str, "runtime_field_id": str},
    )
    pasture_scope = pd.read_csv(
        paths.tables_dir / "hvvi_pasture_scope.csv",
        dtype={"farm_slug": str, "paddock": str, "unit_key": str, "runtime_field_id": str},
    )

    # Selected field-year declarations.
    selected_rows: list[dict[str, object]] = []
    for farm, year, paddock, rationale in SELECTED_FIELD_YEARS:
        match = history[
            (history["farm_slug"] == farm)
            & (history["year"] == year)
            & (history["paddock"] == paddock)
        ].iloc[0]
        selected_rows.append(
            {
                "farm_slug": farm,
                "farm_label": match["farm_label"],
                "year": year,
                "paddock": paddock,
                "crop_history": match["crop_history"],
                "variety": match["variety"],
                "sowing_date": match["sowing_date"],
                "pasture_class": match["pasture_class"],
                "boundary_source": match["boundary_source"],
                "unit_key": match["unit_key"],
                "runtime_field_id": str(match["runtime_field_id"]),
                "rationale": rationale,
            }
        )
    write_csv(pd.DataFrame(selected_rows), dest / "selected_field_years.csv")

    # Acquisition / coverage / HVVI samples for selected field-years.
    acq_mask = _key_mask(acquisitions, keys)
    write_csv(
        acquisitions.loc[acq_mask].sort_values(
            ["farm_slug", "year", "paddock", "scene_date", "scene_id"], kind="stable"
        ),
        dest / "ndvi_acquisitions_sample.csv",
    )
    cov_mask = _key_mask(coverage, keys)
    write_csv(
        coverage.loc[cov_mask].sort_values(
            ["farm_slug", "year", "paddock"], kind="stable"
        ),
        dest / "ndvi_field_year_coverage_sample.csv",
    )
    obs_mask = _key_mask(das_obs, keys)
    write_csv(
        das_obs.loc[obs_mask].sort_values(
            ["farm_slug", "year", "paddock", "das", "scene_date", "scene_id"], kind="stable"
        ),
        dest / "hvvi_das_observations_sample.csv",
    )
    summary_mask = _key_mask(band_summary, keys)
    write_csv(
        band_summary.loc[summary_mask].sort_values(
            ["farm_slug", "year", "paddock", "das_start"], kind="stable"
        ),
        dest / "hvvi_das_band_summary_sample.csv",
    )

    # Established pasture sample observations and summary.
    pasture_obs_mask = _key_mask(pasture_obs, pasture_keys)
    write_csv(
        pasture_obs.loc[pasture_obs_mask].sort_values(
            ["farm_slug", "year", "paddock", "scene_date", "scene_id"], kind="stable"
        ),
        dest / "established_pasture_observations_sample.csv",
    )
    pasture_summary_mask = _key_mask(pasture_summary, pasture_keys)
    write_csv(
        pasture_summary.loc[pasture_summary_mask].sort_values(
            ["farm_slug", "year", "paddock"], kind="stable"
        ),
        dest / "established_pasture_hvvi_summary_sample.csv",
    )
    write_csv(
        pasture_scope.sort_values(
            ["farm_slug", "year", "paddock"], kind="stable"
        ),
        dest / "pasture_scope_all.csv",
    )

    # Representative crop-history slices + compact full summaries.
    rep = history.loc[_key_mask(history, keys)].copy()
    rep_extra = history[
        (history["pasture_class"].isin(["established_pasture", "sown_pasture"]))
        | (
            (history["farm_slug"] == "kanoona")
            & (history["year"] >= 2025)
            & (history["paddock"].isin(["Copperbella", "Lane Lucerne", "Oat Paddock"]))
        )
    ].copy()
    rep = pd.concat([rep, rep_extra], ignore_index=True).drop_duplicates()
    write_csv(
        rep.sort_values(["farm_slug", "year", "paddock"], kind="stable"),
        dest / "crop_history_representative.csv",
    )
    for table in (
        "season_area_by_year.csv",
        "season_area_by_crop_year.csv",
        "boundary_area_reconciliation.csv",
        "crop_conflicts_workbook_vs_runtime.csv",
        "merged_child_duplicate_checks.csv",
        "hvvi_das_coverage_overall.csv",
        "hvvi_das_coverage_by_crop.csv",
        "hvvi_das_coverage_by_year.csv",
        "hvvi_by_crop_descriptive.csv",
        "exploratory_hvvi_environment_associations.csv",
        "soil_property_depth_summary.csv",
    ):
        source = paths.tables_dir / table
        write_csv(pd.read_csv(source), dest / table)

    # Climate curated sample rows (small but covers scope and partial 2026).
    climate = pd.read_csv(
        paths.tables_dir / "climate_farm_season_context.csv",
        dtype={"farm_slug": str},
    )
    climate_keys = (
        ("brentwood", 2022, "calendar_year"),
        ("brentwood", 2022, "growing_season_apr_nov"),
        ("kanoona", 2022, "growing_season_apr_nov"),
        ("kanoona", 2026, "calendar_year"),
        ("kanoona", 2026, "growing_season_apr_nov"),
        ("rio", 2025, "growing_season_apr_nov"),
        ("woodlands", 2025, "growing_season_apr_nov"),
        ("tullokan", 2024, "growing_season_apr_nov"),
    )
    cmask = pd.Series(False, index=climate.index)
    for farm, year, period in climate_keys:
        cmask |= (
            (climate["farm_slug"] == farm)
            & (climate["year"] == year)
            & (climate["period"] == period)
        )
    write_csv(climate.loc[cmask], dest / "climate_context_sample.csv")

    # Soil / terrain field samples: first field of four farms, spanning farms.
    soil = pd.read_csv(
        paths.tables_dir / "soil_field_context.csv", dtype={"farm_slug": str}
    )
    terrain = pd.read_csv(
        paths.tables_dir / "terrain_field_context.csv", dtype={"farm_slug": str}
    )
    soil_sample = (
        soil.sort_values(["farm_slug", "paddock_name"])
        .groupby("farm_slug", as_index=False)
        .head(1)
        .query("farm_slug in ['brentwood', 'kanoona', 'rio', 'woodlands']")
        .reset_index(drop=True)
    )
    terrain_sample = (
        terrain.sort_values(["farm_slug", "paddock_name"])
        .groupby("farm_slug", as_index=False)
        .head(1)
        .query("farm_slug in ['brentwood', 'kanoona', 'rio', 'woodlands']")
        .reset_index(drop=True)
    )
    write_csv(soil_sample, dest / "soil_field_context_sample.csv")
    write_csv(terrain_sample, dest / "terrain_field_context_sample.csv")

    files = sorted(p.name for p in dest.glob("*.csv"))
    readme = (
        "# Phase 2 review samples\n\n"
        f"Generated: {utc_now()}\n\n"
        "Small deterministic slices exported from the full runtime outputs by "
        "`src/export_review_samples.py`. Full tables and caches remain in the "
        "runtime namespace (`derived/tables/`, `derived/cache/`, `reports/`) and "
        "are not duplicated in Git.\n\n"
        "Samples include representative sown-crop field-years covering merged "
        "runtime geometry, historical geometry, historical split-child geometry, "
        "insufficient observations and no observations, plus established-pasture "
        "calendar-window observations/summary, pasture scope, crop-history and "
        "area/reconciliation slices, climate/soil/terrain context slices, and "
        "descriptive/exploratory relationship tables.\n\n"
        "Files:\n\n"
        + "\n".join(f"- `{name}`" for name in files)
        + "\n"
    )
    (dest / "README.md").write_text(readme, encoding="utf-8")
    print(f"wrote {len(files)} review sample CSVs + README to {dest}")
    return {"out_dir": str(dest), "files": files}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_runtime_args(parser)
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Output directory (default: docs/phase-2-samples inside the subskill)",
    )
    args = parser.parse_args(argv)
    run(runtime_root=args.runtime_root, out_dir=args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
