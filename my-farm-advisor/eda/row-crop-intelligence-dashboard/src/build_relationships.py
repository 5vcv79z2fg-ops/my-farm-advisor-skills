#!/usr/bin/env python3
"""Descriptive crop comparisons and exploratory HVVI-environment associations.

All outputs here are explicitly descriptive/exploratory:

* No inferential tests, p-values, significance claims, rankings or causal
  language.
* Sample sizes (field-years, paddocks, farms, years, crops, farm-years) are
  reported for every comparison.
* Sparse crops (Barley, Narrow Leaf Lupin, Faba Bean; <10 field-years) are
  flagged and must not be ranked or compared.
* Climate predictors come from the SILO farm-level growing-season context and
  are repeated across paddocks within a farm-year; no paddock-level climate
  differences are implied.
* Soil/terrain predictors are static paddock-level screening context (SLGA/ASF
  rasters; Copernicus GLO-30 DSM fallback), joined by farm and paddock name.
  Historical split-child paddocks (Copperbella Creek, Hayshed, House) are
  excluded from soil/terrain joins because they have no separate context row.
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
    SPLITS,
    add_runtime_args,
    require_runtime_inputs,
    resolve_runtime_paths,
    utc_now,
    write_csv,
    write_json,
)

SPARSE_CROP_FIELD_YEAR_THRESHOLD = 10

ENV_SPECS = (
    {
        "environment_domain": "climate",
        "environment_variable": "growing_season_rain_total_mm",
        "source_column": "growing_season_rain_total_mm",
        "environment_units": "mm",
        "context_scale": "farm_level_silo_grid_growing_season_apr_nov",
    },
    {
        "environment_domain": "climate",
        "environment_variable": "growing_season_gdd_base0_sum",
        "source_column": "growing_season_gdd_base0_sum",
        "environment_units": "degree-days (base 0 C)",
        "context_scale": "farm_level_silo_grid_growing_season_apr_nov",
    },
    {
        "environment_domain": "climate",
        "environment_variable": "growing_season_tmean_mean_c",
        "source_column": "growing_season_tmean_mean_c",
        "environment_units": "degC",
        "context_scale": "farm_level_silo_grid_growing_season_apr_nov",
    },
    {
        "environment_domain": "soil",
        "environment_variable": "clay_pct_0_30",
        "source_column": "clay_pct_0_30",
        "environment_units": "%",
        "context_scale": "paddock_level_slga_asf_raster_context_0_30cm_not_ansis",
    },
    {
        "environment_domain": "soil",
        "environment_variable": "organic_carbon_pct_0_30",
        "source_column": "organic_carbon_pct_0_30",
        "environment_units": "%",
        "context_scale": "paddock_level_slga_asf_raster_context_0_30cm_not_ansis",
    },
    {
        "environment_domain": "soil",
        "environment_variable": "ph_cacl2_0_30",
        "source_column": "ph_cacl2_0_30",
        "environment_units": "pH (1:5 CaCl2)",
        "context_scale": "paddock_level_slga_asf_raster_context_0_30cm_not_ansis",
    },
    {
        "environment_domain": "terrain",
        "environment_variable": "slope_percent_p50",
        "source_column": "slope_percent_p50",
        "environment_units": "%",
        "context_scale": "paddock_level_copernicus_glo30_dsm_screening_context",
    },
    {
        "environment_domain": "terrain",
        "environment_variable": "elevation_range_m",
        "source_column": "elevation_range_m",
        "environment_units": "m",
        "context_scale": "paddock_level_copernicus_glo30_dsm_screening_context",
    },
)

CLIMATE_LIMITATION = (
    "Farm-level SILO growing-season (Apr-Nov) context repeated across fields "
    "within farm-year; effective independent unit is farm-year. No paddock-level "
    "climate inference, no long-term anomaly; descriptive exploratory association "
    "only; no p-values/inference/causation or agronomic prescription."
)
SOIL_LIMITATION = (
    "Static paddock-level SLGA/ASF raster soil context (approx. 90 m) joined by "
    "farm and paddock; historical split-child paddocks excluded; not ANSIS site "
    "profiles and not decision-grade for fertiliser/drainage/erosion/soil "
    "constraints. Descriptive exploratory association only; no p-values/inference/"
    "causation or agronomic prescription."
)
TERRAIN_LIMITATION = (
    "Static paddock-level Copernicus GLO-30 DSM fallback terrain context joined by "
    "farm and paddock; historical split-child paddocks excluded; DSM with "
    "coarse-coverage warnings, unconditioned surface and no bare-earth DTM. "
    "Screening-level only; descriptive exploratory association only; no "
    "drainage/erosion/hydrology conclusions, p-values/inference/causation or "
    "agronomic prescription."
)


def correlation_summary(x: pd.Series, y: pd.Series) -> dict[str, object]:
    """Return sample size and descriptive Spearman/Pearson coefficients only."""

    pair = pd.concat(
        [
            pd.to_numeric(x, errors="coerce").rename("x"),
            pd.to_numeric(y, errors="coerce").rename("y"),
        ],
        axis=1,
    ).dropna()
    n = int(len(pair))
    spearman = np.nan
    pearson = np.nan
    if n >= 3 and pair["x"].nunique() > 1 and pair["y"].nunique() > 1:
        try:
            spearman = float(pair["x"].corr(pair["y"], method="spearman"))
        except Exception:
            spearman = np.nan
        try:
            pearson = float(pair["x"].corr(pair["y"], method="pearson"))
        except Exception:
            pearson = np.nan
    return {"n_pairs": n, "spearman_rho": spearman, "pearson_r": pearson}


def build_hvvi_by_crop_descriptive(paths) -> pd.DataFrame:
    summary = pd.read_csv(paths.tables_dir / "hvvi_das_band_summary.csv")
    rows: list[dict[str, object]] = []
    for start, end, label in HVVI_DAS_BANDS:
        band = summary[summary["das_band"] == label]
        for crop, group in band.groupby("crop_history", sort=True):
            computed = group[group["hvvi_status"] == "computed"]
            values = pd.to_numeric(
                computed["hvvi_median_spatial_cv_pct"], errors="coerce"
            ).dropna()
            n_total = int(len(group))
            n_computed = int(len(computed))
            sparse = bool(n_total < SPARSE_CROP_FIELD_YEAR_THRESHOLD)
            if len(values):
                q1 = float(np.percentile(values, 25))
                q3 = float(np.percentile(values, 75))
                median = float(np.median(values))
                mean = float(values.mean())
                sd = float(values.std(ddof=1)) if len(values) > 1 else np.nan
            else:
                q1 = q3 = median = mean = sd = np.nan
            rows.append(
                {
                    "das_band": label,
                    "das_start": int(start),
                    "das_end": int(end),
                    "crop_history": crop,
                    "unit_of_analysis": "field_year_band_primary_spatial_hvvi_median",
                    "field_years_total": n_total,
                    "computed_field_years": n_computed,
                    "insufficient_observations_field_years": int(
                        (group["hvvi_status"] == "insufficient_observations").sum()
                    ),
                    "no_observations_field_years": int(
                        (group["hvvi_status"] == "no_observations").sum()
                    ),
                    "pct_computed": round(n_computed / n_total * 100.0, 1)
                    if n_total
                    else np.nan,
                    "n_paddocks": int(group["paddock"].nunique()),
                    "n_farms": int(group["farm_slug"].nunique()),
                    "n_years": int(group["year"].nunique()),
                    "total_hvvi_observations": int(group["n_hvvi_observations"].sum()),
                    "spatial_cv_median_of_field_year_medians_pct": median,
                    "spatial_cv_q1_of_field_year_medians_pct": q1,
                    "spatial_cv_q3_of_field_year_medians_pct": q3,
                    "spatial_cv_iqr_of_field_year_medians_pct": q3 - q1
                    if np.isfinite(q1) and np.isfinite(q3)
                    else np.nan,
                    "spatial_cv_mean_of_field_year_medians_pct": mean,
                    "spatial_cv_sd_of_field_year_medians_pct": sd,
                    "spatial_cv_min_of_field_year_medians_pct": float(values.min())
                    if len(values)
                    else np.nan,
                    "spatial_cv_max_of_field_year_medians_pct": float(values.max())
                    if len(values)
                    else np.nan,
                    "sparse_crop_flag": sparse,
                    "sparse_crop_threshold_field_years": SPARSE_CROP_FIELD_YEAR_THRESHOLD,
                    "inferential_test_performed": False,
                    "p_value_calculated": False,
                    "ranking_performed": False,
                    "comparative_claims_allowed": not sparse,
                    "causal_claims_allowed": False,
                    "agronomic_prescription_provided": False,
                    "limitations": (
                        "Sparse crop sample (<10 field-years in this band); present "
                        "descriptively only; do not rank or make comparative claims "
                        "across crops."
                        if sparse
                        else "Descriptive summary only across field-year band primary "
                        "spatial HVVI medians; no inferential test, ranking, causal "
                        "claim or agronomic prescription. Mixed paddocks, seasons and "
                        "management; exploratory."
                    ),
                }
            )
    out = pd.DataFrame(rows)
    if len(out) != len(HVVI_DAS_BANDS) * 5:
        raise ValueError(f"Expected 15 crop descriptive rows, got {len(out)}")
    return out.sort_values(["das_start", "crop_history"], kind="stable").reset_index(
        drop=True
    )


def build_joined_dataset(paths) -> pd.DataFrame:
    hvvi = pd.read_csv(
        paths.tables_dir / "hvvi_das_band_summary.csv",
        dtype={
            "farm_slug": str,
            "paddock": str,
            "unit_key": str,
            "runtime_field_id": str,
            "crop_history": str,
        },
    )
    climate = pd.read_csv(
        paths.tables_dir / "climate_farm_season_context.csv",
        dtype={"farm_slug": str},
    )
    climate_season = climate[climate["period"] == "growing_season_apr_nov"].copy()
    climate_rename = {
        "rain_total_mm": "growing_season_rain_total_mm",
        "gdd_base0_sum": "growing_season_gdd_base0_sum",
        "tmean_mean_c": "growing_season_tmean_mean_c",
        "period_complete": "climate_period_complete",
    }
    climate_keep = climate_season[
        ["farm_slug", "year", *climate_rename.keys()]
    ].rename(columns=climate_rename)
    joined = hvvi.merge(climate_keep, on=["farm_slug", "year"], how="left")

    soil = pd.read_csv(
        paths.tables_dir / "soil_field_context.csv", dtype={"farm_slug": str}
    )[
        [
            "farm_slug",
            "paddock_name",
            "clay_pct_0_30",
            "organic_carbon_pct_0_30",
            "ph_cacl2_0_30",
        ]
    ].rename(
        columns={
            "paddock_name": "_soil_paddock_name",
            "clay_pct_0_30": "_soil_clay_pct_0_30",
            "organic_carbon_pct_0_30": "_soil_organic_carbon_pct_0_30",
            "ph_cacl2_0_30": "_soil_ph_cacl2_0_30",
        }
    )
    terrain = pd.read_csv(
        paths.tables_dir / "terrain_field_context.csv", dtype={"farm_slug": str}
    )[
        ["farm_slug", "paddock_name", "slope_percent_p50", "elevation_range_m"]
    ].rename(
        columns={
            "paddock_name": "_terrain_paddock_name",
            "slope_percent_p50": "_terrain_slope_percent_p50",
            "elevation_range_m": "_terrain_elevation_range_m",
        }
    )
    joined["_paddock_for_join"] = joined["paddock"].astype(str)
    joined["_historical_split_child"] = joined["paddock"].isin(SPLITS.keys())
    joined = joined.merge(
        soil,
        left_on=["farm_slug", "_paddock_for_join"],
        right_on=["farm_slug", "_soil_paddock_name"],
        how="left",
    ).merge(
        terrain,
        left_on=["farm_slug", "_paddock_for_join"],
        right_on=["farm_slug", "_terrain_paddock_name"],
        how="left",
    )
    # Exclude historical split-child rows from soil/terrain joins by design.
    child_mask = joined["_historical_split_child"].astype(bool)
    for col in (
        "_soil_clay_pct_0_30",
        "_soil_organic_carbon_pct_0_30",
        "_soil_ph_cacl2_0_30",
        "_terrain_slope_percent_p50",
        "_terrain_elevation_range_m",
    ):
        joined.loc[child_mask, col] = np.nan
    joined = joined.rename(
        columns={
            "_soil_clay_pct_0_30": "clay_pct_0_30",
            "_soil_organic_carbon_pct_0_30": "organic_carbon_pct_0_30",
            "_soil_ph_cacl2_0_30": "ph_cacl2_0_30",
            "_terrain_slope_percent_p50": "slope_percent_p50",
            "_terrain_elevation_range_m": "elevation_range_m",
            "_soil_paddock_name": "soil_context_paddock_name",
            "_terrain_paddock_name": "terrain_context_paddock_name",
        }
    )
    joined["soil_terrain_join_eligible"] = ~child_mask
    joined["soil_terrain_join_status"] = np.where(
        child_mask,
        "excluded_historical_split_child_no_separate_context_row",
        np.where(
            joined["clay_pct_0_30"].notna() & joined["slope_percent_p50"].notna(),
            "matched_by_farm_and_paddock",
            "no_matching_context",
        ),
    )
    joined["climate_join_scope"] = "farm_level_silo_grid_growing_season_apr_nov"
    joined["soil_context_scope"] = "paddock_slga_asf_raster_context_not_ansis"
    joined["terrain_context_scope"] = "paddock_copernicus_glo30_dsm_screening_context"
    joined["interpolation_applied"] = False
    columns = [
        "zone",
        "farm_slug",
        "farm_label",
        "year",
        "paddock",
        "unit_key",
        "runtime_field_id",
        "area_ha",
        "crop_history",
        "variety",
        "sowing_date",
        "das_band",
        "das_start",
        "das_end",
        "hvvi_status",
        "n_scenes_in_band",
        "n_base_valid_in_band",
        "n_hvvi_observations",
        "hvvi_median_spatial_cv_pct",
        "hvvi_q1_spatial_cv_pct",
        "hvvi_q3_spatial_cv_pct",
        "hvvi_iqr_spatial_cv_pct",
        "hvvi_mean_spatial_cv_pct",
        "hvvi_sd_spatial_cv_pct",
        "growing_season_rain_total_mm",
        "growing_season_gdd_base0_sum",
        "growing_season_tmean_mean_c",
        "climate_period_complete",
        "clay_pct_0_30",
        "organic_carbon_pct_0_30",
        "ph_cacl2_0_30",
        "slope_percent_p50",
        "elevation_range_m",
        "soil_terrain_join_eligible",
        "soil_terrain_join_status",
        "climate_join_scope",
        "soil_context_scope",
        "terrain_context_scope",
        "interpolation_applied",
    ]
    return joined[columns].sort_values(
        ["das_start", "farm_slug", "year", "paddock"], kind="stable"
    ).reset_index(drop=True)


def build_associations(dataset: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for start, end, label in HVVI_DAS_BANDS:
        band = dataset[
            (dataset["das_band"] == label) & (dataset["hvvi_status"] == "computed")
        ].copy()
        for spec in ENV_SPECS:
            column = spec["source_column"]
            pair_mask = band[column].notna()
            pair = band.loc[pair_mask].copy()
            corr = correlation_summary(
                pair["hvvi_median_spatial_cv_pct"], pair[column]
            )
            n_pairs = int(corr["n_pairs"])
            if spec["environment_domain"] == "climate":
                limitation = CLIMATE_LIMITATION
            elif spec["environment_domain"] == "soil":
                limitation = SOIL_LIMITATION
            else:
                limitation = TERRAIN_LIMITATION
            rows.append(
                {
                    "das_band": label,
                    "das_start": int(start),
                    "das_end": int(end),
                    "environment_domain": spec["environment_domain"],
                    "environment_variable": spec["environment_variable"],
                    "environment_units": spec["environment_units"],
                    "context_scale": spec["context_scale"],
                    "hvvi_metric": "hvvi_median_spatial_cv_pct",
                    "analysis_unit": "sown_crop_field_year_band_primary_spatial_hvvi_median",
                    "n_field_years": n_pairs,
                    "n_paddocks": int(pair["paddock"].nunique()),
                    "n_farms": int(pair["farm_slug"].nunique()),
                    "n_years": int(pair["year"].nunique()),
                    "n_crops": int(pair["crop_history"].nunique()),
                    "n_farm_years": int(
                        pair[["farm_slug", "year"]].drop_duplicates().shape[0]
                    ),
                    "n_missing_environment_values": int(len(band) - n_pairs),
                    "spearman_rho": corr["spearman_rho"],
                    "pearson_r": corr["pearson_r"],
                    "relationship_is_descriptive_only": True,
                    "inferential_test_performed": False,
                    "p_value_calculated": False,
                    "causation_implied": False,
                    "ranking_performed": False,
                    "agronomic_prescription_provided": False,
                    "crop_adjusted": False,
                    "limitations": limitation,
                }
            )
    out = pd.DataFrame(rows)
    expected = len(HVVI_DAS_BANDS) * len(ENV_SPECS)
    if len(out) != expected:
        raise ValueError(f"Expected {expected} association rows, got {len(out)}")
    return out.sort_values(
        ["das_start", "environment_domain", "environment_variable"], kind="stable"
    ).reset_index(drop=True)


def run(runtime_root=None) -> dict:
    paths = resolve_runtime_paths(runtime_root)
    require_runtime_inputs(paths)
    paths.ensure_project_dirs()
    for name in (
        "hvvi_das_band_summary.csv",
        "climate_farm_season_context.csv",
        "soil_field_context.csv",
        "terrain_field_context.csv",
    ):
        if not (paths.tables_dir / name).exists():
            raise SystemExit(
                f"missing {name}; run build_hvvi.py and build_environment.py first"
            )

    by_crop = build_hvvi_by_crop_descriptive(paths)
    dataset = build_joined_dataset(paths)
    associations = build_associations(dataset)

    write_csv(by_crop, paths.tables_dir / "hvvi_by_crop_descriptive.csv")
    write_csv(dataset, paths.tables_dir / "exploratory_hvvi_environment_dataset.csv")
    write_csv(
        associations,
        paths.tables_dir / "exploratory_hvvi_environment_associations.csv",
    )

    sparse_crops = (
        by_crop[by_crop["sparse_crop_flag"]]
        .groupby("crop_history")["field_years_total"]
        .max()
        .to_dict()
    )
    report = {
        "generated_at_utc": utc_now(),
        "hvvi_by_crop_rows": int(len(by_crop)),
        "crop_descriptive_rows": int(len(by_crop)),
        "crop_descriptive_sparse_crops": {
            str(k): int(v) for k, v in sparse_crops.items()
        },
        "crop_descriptive_inferential_test_performed": False,
        "crop_descriptive_ranking_performed": False,
        "exploratory_dataset_rows": int(len(dataset)),
        "association_rows": int(len(associations)),
        "environment_variables": sorted(
            associations["environment_variable"].unique().tolist()
        ),
        "sample_size_columns": [
            "n_field_years",
            "n_paddocks",
            "n_farms",
            "n_years",
            "n_crops",
            "n_farm_years",
            "n_missing_environment_values",
        ],
        "association_min_field_years": int(associations["n_field_years"].min()),
        "association_max_field_years": int(associations["n_field_years"].max()),
        "soil_terrain_split_children_excluded": sorted(SPLITS.keys()),
        "inferential_test_performed": False,
        "p_value_calculated": False,
        "causation_implied": False,
        "agronomic_prescription_provided": False,
        "limitations": [
            CLIMATE_LIMITATION,
            SOIL_LIMITATION,
            TERRAIN_LIMITATION,
        ],
    }
    write_json(report, paths.reports_dir / "relationships_build_report.json")

    print(
        f"HVVI by crop descriptive rows: {len(by_crop)} | sparse crops: {report['crop_descriptive_sparse_crops']}"
    )
    print(
        f"exploratory dataset rows: {len(dataset)} | association rows: {len(associations)} | "
        f"n_field_years range: {report['association_min_field_years']}-{report['association_max_field_years']}"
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
