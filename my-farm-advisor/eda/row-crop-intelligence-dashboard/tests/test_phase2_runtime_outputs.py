#!/usr/bin/env python3
"""Contract tests against the actual Phase 1/2 runtime outputs.

These reconcile the generated tables with the approved thresholds, Phase 0
counts and methodology rules. They are skipped when the runtime outputs have
not been built yet.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

SKILL_ROOT = Path(__file__).resolve().parent.parent
SRC = SKILL_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import build_crop_history  # noqa: E402
import common  # noqa: E402

PATHS = common.resolve_runtime_paths()
TABLES = PATHS.tables_dir
REPORTS = PATHS.reports_dir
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
OUTPUTS_AVAILABLE = all((TABLES / name).exists() for name in REQUIRED_TABLES)


def _read(name: str, **kwargs) -> pd.DataFrame:
    return pd.read_csv(TABLES / name, **kwargs)


@unittest.skipUnless(
    OUTPUTS_AVAILABLE,
    f"Phase 1/2 runtime outputs not built at {TABLES}",
)
class Phase2RuntimeContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dtype_ids = {
            "farm_slug": str,
            "paddock": str,
            "paddock_name": str,
            "unit_key": str,
            "runtime_field_id": str,
            "field_id": str,
            "sowing_date": str,
        }
        cls.history = _read("crop_history_managed.csv", dtype=dtype_ids)
        cls.coverage = _read("ndvi_field_year_coverage.csv", dtype=dtype_ids)
        cls.acquisitions = _read("ndvi_acquisitions_all.csv", dtype=dtype_ids)
        cls.band_summary = _read("hvvi_das_band_summary.csv", dtype=dtype_ids)
        cls.das_obs = _read("hvvi_das_observations.csv", dtype=dtype_ids)
        cls.pasture_summary = _read(
            "hvvi_pasture_established_calendar_summary.csv", dtype=dtype_ids
        )
        cls.pasture_obs = _read(
            "hvvi_pasture_established_calendar_observations.csv", dtype=dtype_ids
        )
        cls.pasture_scope = _read("hvvi_pasture_scope.csv", dtype=dtype_ids)
        cls.climate = _read("climate_farm_season_context.csv", dtype={"farm_slug": str})
        cls.soil_field = _read(
            "soil_field_context.csv", dtype={"farm_slug": str, "field_id": str}
        )
        cls.soil_depth = _read("soil_property_depth_summary.csv")
        cls.terrain = _read(
            "terrain_field_context.csv", dtype={"farm_slug": str, "field_id": str}
        )
        cls.by_crop = _read("hvvi_by_crop_descriptive.csv")
        cls.associations = _read(
            "exploratory_hvvi_environment_associations.csv"
        )
        cls.dataset = _read(
            "exploratory_hvvi_environment_dataset.csv", dtype=dtype_ids
        )

    # ------------------------------------------------------------------
    # Crop history, workbook and geometry rules
    # ------------------------------------------------------------------
    def test_crop_history_counts_and_canonical_rules(self):
        h = self.history
        self.assertEqual(len(h), 164)
        self.assertEqual(
            h["pasture_class"].value_counts().to_dict(),
            {"sown_crop": 149, "established_pasture": 10, "sown_pasture": 5},
        )
        self.assertEqual(
            h["crop_history"].value_counts().to_dict(),
            {
                "Wheat": 73,
                "Canola": 59,
                "Barley": 7,
                "Narrow Leaf Lupin": 7,
                "Faba Bean": 3,
                "Pasture – Annual Pasture": 15,
            },
        )
        self.assertFalse(
            h.duplicated(["farm_slug", "year", "paddock"]).any()
        )
        # Merged child duplicate rows are not counted in 2025-2026.
        merged_children = h[
            (h["farm_slug"] == "kanoona")
            & (h["year"] >= 2025)
            & (h["paddock"].isin(["Copperbella Creek", "Hayshed", "House"]))
        ]
        self.assertEqual(len(merged_children), 0)
        # Pasture label and null sowing date rule for established pasture.
        pasture = h[h["pasture_class"].isin(["established_pasture", "sown_pasture"])]
        self.assertTrue(
            (pasture["crop_history"] == "Pasture – Annual Pasture").all()
        )
        established = h[h["pasture_class"] == "established_pasture"]
        self.assertTrue(established["sowing_date"].isna().all())
        self.assertTrue(
            (
                established["sowing_date_status"]
                == "sowing_date_not_applicable_established_pasture"
            ).all()
        )
        self.assertTrue((~h.loc[h["pasture_class"] == "sown_crop", "das_hvvi_eligible"]).sum() == 0)
        self.assertTrue(
            (h.loc[h["pasture_class"] != "sown_crop", "das_hvvi_exclusion_reason"] != "").all()
        )

    def test_workbook_provenance_and_duplicate_checks(self):
        provenance_path = PATHS.inputs_dir / "provenance.json"
        self.assertTrue(provenance_path.exists())
        provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
        self.assertEqual(
            provenance["workbook"]["staged_sha256"],
            common.sha256_file(PATHS.workbook_path),
        )
        self.assertFalse(provenance["workbook"]["original_modified"])
        workbook = build_crop_history.parse_workbook(PATHS.workbook_path)
        self.assertEqual(len(workbook), 180)
        checks = _read("merged_child_duplicate_checks.csv")
        self.assertEqual(len(checks), 6)
        self.assertTrue(checks["same_crop_variety_sowing_date_as_parent"].all())

    def test_area_and_geometry_reconciliation(self):
        areas = _read("season_area_by_year.csv")
        self.assertEqual(len(areas), 5)
        by_year = areas.set_index("year")
        self.assertAlmostEqual(by_year.loc[2022, "managed_area_ha"], 1994.9, places=1)
        self.assertAlmostEqual(by_year.loc[2023, "managed_area_ha"], 1994.9, places=1)
        self.assertAlmostEqual(by_year.loc[2024, "managed_area_ha"], 2644.3, places=1)
        self.assertAlmostEqual(by_year.loc[2025, "managed_area_ha"], 2972.4, places=1)
        self.assertAlmostEqual(by_year.loc[2026, "managed_area_ha"], 2063.4, places=1)
        recon = _read("boundary_area_reconciliation.csv")
        merge_rows = recon[recon["check_type"] == "merge_geometry_change"]
        self.assertEqual(len(merge_rows), 3)
        diffs = merge_rows["difference_ha"].round(2).tolist()
        self.assertEqual(sorted(diffs), sorted([0.97, 0.01, 0.28]))
        conflicts = _read("crop_conflicts_workbook_vs_runtime.csv")
        self.assertEqual(len(conflicts), 6)
        self.assertTrue((conflicts["resolution"] == "workbook_is_authoritative").all())

    # ------------------------------------------------------------------
    # NDVI extraction, quality flags, gaps and cache
    # ------------------------------------------------------------------
    def test_ndvi_quality_counts_reconcile(self):
        a = self.acquisitions
        self.assertEqual(len(a), 2611)
        self.assertEqual(len(self.coverage), 164)
        self.assertEqual(a["quality_flag"].value_counts().to_dict(), {
            "zero_valid_pixels": 68,
            "excluded_valid_fraction_below_0.5": 90,
            "base_valid_low_green_excluded_from_hvvi": 31,
            "hvvi_eligible": 2422,
        })
        self.assertEqual(int(a["valid_base"].sum()), 2453)
        self.assertEqual(int(a["hvvi_eligible"].sum()), 2422)
        self.assertEqual(
            int((a["quality_flag"] == "excluded_n_valid_px_below_250").sum()), 0
        )
        self.assertEqual(int(self.coverage["n_scenes"].sum()), 2611)
        self.assertEqual(int(self.coverage["n_base_valid"].sum()), 2453)
        self.assertEqual(int(self.coverage["n_hvvi_eligible"].sum()), 2422)
        # Flags follow the approved thresholds.
        self.assertTrue(
            (a["valid_fraction_pass"] == (a["valid_fraction"] >= 0.5)).all()
        )
        self.assertTrue((a["n_px_pass"] == (a["n_px"] >= 250)).all())
        self.assertTrue(
            (a["valid_base"] == (a["valid_fraction_pass"] & a["n_px_pass"])).all()
        )
        self.assertTrue(
            (
                a["hvvi_eligible"]
                == (a["valid_base"] & a["ndvi_mean_pass"])
            ).all()
        )

    def test_spatial_cv_is_pixel_scale_and_no_interpolation(self):
        a = self.acquisitions
        usable = a[
            a["ndvi_mean"].notna()
            & (a["ndvi_mean"] > 0)
            & a["ndvi_sd"].notna()
        ].head(100)
        expected = usable["ndvi_sd"] / usable["ndvi_mean"] * 100.0
        self.assertTrue(np.allclose(usable["ndvi_cv_pct"], expected, rtol=1e-9))
        self.assertTrue((~self.coverage["interpolation_applied"].astype(bool)).all())
        self.assertTrue(
            (
                self.coverage["series_granularity"]
                == "per_acquisition_calendar_date_no_interpolation"
            ).all()
        )
        self.assertTrue((~a["interpolation_applied"].astype(bool)).all())
        # Explicit gap metrics exist and are populated for multi-scene field-years.
        self.assertTrue(
            self.coverage["max_gap_days_base_valid"].notna().sum() >= 160
        )

    def test_ndvdi_cache_manifest_and_outputs(self):
        manifest_path = PATHS.cache_dir / "ndvi_acquisitions" / "manifest.json"
        self.assertTrue(manifest_path.exists())
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["n_units"], 164)
        self.assertEqual(manifest["thresholds"], common.THRESHOLD_CONTRACT)
        self.assertFalse(manifest["masking"]["polygon_rasterize_all_touched"])
        cache_files = list((PATHS.cache_dir / "ndvi_acquisitions").glob("*.csv"))
        self.assertEqual(len(cache_files), 164)

    # ------------------------------------------------------------------
    # DAS HVVI contract
    # ------------------------------------------------------------------
    def test_das_hvvi_band_summary_contract(self):
        s = self.band_summary
        self.assertEqual(len(s), 447)
        self.assertEqual(set(s["das_band"]), {"0-59", "60-119", "120-179"})
        self.assertTrue((s["das_start"] < 180).all())
        self.assertTrue((s["das_end"] <= 179).all())
        # Only sown-crop field-years appear; every one has exactly three bands.
        keys = set(map(tuple, self.history.loc[self.history["pasture_class"] == "sown_crop", ["farm_slug", "year", "paddock"]].to_numpy()))
        summary_keys = set(map(tuple, s[["farm_slug", "year", "paddock"]].drop_duplicates().to_numpy()))
        self.assertEqual(keys, summary_keys)
        self.assertEqual(len(summary_keys), 149)
        self.assertTrue((s.groupby(["farm_slug", "year", "paddock"]).size() == 3).all())
        expected_status = {
            "0-59": {"computed": 121, "insufficient_observations": 28, "no_observations": 0},
            "60-119": {"computed": 140, "insufficient_observations": 9, "no_observations": 0},
            "120-179": {"computed": 127, "insufficient_observations": 18, "no_observations": 4},
        }
        for band, counts in expected_status.items():
            with self.subTest(band=band):
                got = (
                    s.loc[s["das_band"] == band, "hvvi_status"]
                    .value_counts()
                    .to_dict()
                )
                for status in ("computed", "insufficient_observations", "no_observations"):
                    self.assertEqual(got.get(status, 0), counts[status])
        self.assertEqual(
            s.groupby("das_band")["n_hvvi_observations"].sum().to_dict(),
            {"0-59": 475, "60-119": 572, "120-179": 574},
        )
        # Status matches observation count threshold.
        for row in s.itertuples(index=False):
            n = int(row.n_hvvi_observations)
            if n >= 3:
                self.assertEqual(row.hvvi_status, "computed")
            elif n >= 1:
                self.assertEqual(row.hvvi_status, "insufficient_observations")
            else:
                self.assertEqual(row.hvvi_status, "no_observations")
        metric_cols = list(build_metric_columns())
        not_computed = s[s["hvvi_status"] != "computed"]
        self.assertTrue(not_computed[metric_cols].isna().all().all())
        computed = s[s["hvvi_status"] == "computed"]
        self.assertTrue(computed[metric_cols].notna().all().all())
        # Primary median+IQR and supplementary mean+SD columns exist.
        self.assertIn("hvvi_median_spatial_cv_pct", s.columns)
        self.assertIn("hvvi_iqr_spatial_cv_pct", s.columns)
        self.assertIn("hvvi_mean_spatial_cv_pct", s.columns)
        self.assertIn("hvvi_sd_spatial_cv_pct", s.columns)
        self.assertTrue((s["hvvi_summary_primary"] == "median_and_iqr").all())
        self.assertTrue((s["hvvi_summary_supplementary"] == "mean_and_sd").all())
        self.assertTrue((~s["interpolation_applied"].astype(bool)).all())

    def test_das_hvvi_observations_contract(self):
        o = self.das_obs
        self.assertEqual(len(o), 1621)
        self.assertTrue((o["pasture_class"] == "sown_crop").all())
        self.assertTrue((o["das"] >= 0).all())
        self.assertTrue((o["das"] <= 179).all())
        self.assertEqual(set(o["das_hvvi_band"]), {"0-59", "60-119", "120-179"})
        self.assertTrue(o["hvvi_eligible"].astype(bool).all())
        self.assertTrue(np.allclose(o["hvvi_value_spatial_cv_pct"], o["ndvi_cv_pct"]))
        expected = o["spatial_ndvi_sd"] / o["spatial_ndvi_mean"] * 100.0
        self.assertTrue(np.allclose(o["hvvi_value_spatial_cv_pct"], expected, rtol=1e-9))
        self.assertFalse(any("temporal" in c.lower() for c in o.columns))
        self.assertEqual(
            o.groupby("das_hvvi_band").size().to_dict(),
            {"0-59": 475, "60-119": 572, "120-179": 574},
        )

    def test_hvvi_summary_recomputed_from_observations(self):
        # Recompute every computed band summary from the per-acquisition observations.
        o = self.das_obs
        s = self.band_summary[self.band_summary["hvvi_status"] == "computed"]
        grouped = {
            (str(k[0]), int(k[1]), str(k[2]), str(k[3])): g
            for k, g in o.groupby(
                ["farm_slug", "year", "paddock", "das_hvvi_band"], sort=False
            )
        }
        for row in s.itertuples(index=False):
            g = grouped.get(
                (str(row.farm_slug), int(row.year), str(row.paddock), str(row.das_band))
            )
            self.assertIsNotNone(g)
            vals = g["hvvi_value_spatial_cv_pct"].to_numpy(dtype=float)
            self.assertEqual(len(vals), int(row.n_hvvi_observations))
            self.assertAlmostEqual(row.hvvi_median_spatial_cv_pct, float(np.median(vals)), places=8)
            self.assertAlmostEqual(row.hvvi_q1_spatial_cv_pct, float(np.percentile(vals, 25)), places=8)
            self.assertAlmostEqual(row.hvvi_q3_spatial_cv_pct, float(np.percentile(vals, 75)), places=8)
            self.assertAlmostEqual(row.hvvi_iqr_spatial_cv_pct, row.hvvi_q3_spatial_cv_pct - row.hvvi_q1_spatial_cv_pct, places=8)
            self.assertAlmostEqual(row.hvvi_mean_spatial_cv_pct, float(vals.mean()), places=8)
            self.assertAlmostEqual(row.hvvi_sd_spatial_cv_pct, float(vals.std(ddof=1)), places=8)

    def test_das_coverage_tables(self):
        overall = _read("hvvi_das_coverage_overall.csv")
        self.assertEqual(len(overall), 3)
        overall_idx = overall.set_index("das_band")
        self.assertEqual(int(overall_idx.loc["0-59", "computed_field_years"]), 121)
        self.assertEqual(int(overall_idx.loc["60-119", "computed_field_years"]), 140)
        self.assertEqual(int(overall_idx.loc["120-179", "computed_field_years"]), 127)
        self.assertEqual(int(overall_idx.loc["120-179", "no_observations_field_years"]), 4)
        self.assertTrue((overall["field_years_total"] == 149).all())
        by_crop = _read("hvvi_das_coverage_by_crop.csv")
        self.assertEqual(len(by_crop), 15)
        by_year = _read("hvvi_das_coverage_by_year.csv")
        self.assertEqual(len(by_year), 15)

    # ------------------------------------------------------------------
    # Pasture scope and separate calendar HVVI
    # ------------------------------------------------------------------
    def test_pasture_exclusion_and_established_calendar_hvvi(self):
        p = self.pasture_summary
        self.assertEqual(len(p), 10)
        self.assertTrue((p["pasture_class"] == "established_pasture").all())
        self.assertTrue((p["hvvi_status"] == "computed").all())
        self.assertTrue((p["n_hvvi_observations"] >= 3).all())
        self.assertFalse(p["comparable_to_crop_das_hvvi"].astype(bool).any())
        self.assertFalse(p["ranked_with_crop_das_hvvi"].astype(bool).any())
        self.assertFalse(p["monthly_hvvi_calculated"].astype(bool).any())
        self.assertTrue((~p["interpolation_applied"].astype(bool)).all())
        for row in p.itertuples(index=False):
            year = int(row.year)
            self.assertEqual(row.calendar_window_start, f"{year}-04-01")
            self.assertEqual(row.calendar_window_end, f"{year}-11-30")
            self.assertEqual(row.calendar_window_label, "apr_nov")
            self.assertGreaterEqual(int(row.n_hvvi_observations), 3)
            self.assertTrue(
                pd.Timestamp(row.support_first_date)
                >= pd.Timestamp(f"{year}-04-01")
            )
            self.assertTrue(
                pd.Timestamp(row.support_last_date)
                <= pd.Timestamp(f"{year}-11-30")
            )
        obs = self.pasture_obs
        self.assertEqual(len(obs), 152)
        self.assertTrue((obs["pasture_class"] == "established_pasture").all())
        self.assertFalse(obs["comparable_to_crop_das_hvvi"].astype(bool).any())
        self.assertTrue((obs["hvvi_eligible"].astype(bool)).all())
        self.assertTrue(
            (
                pd.to_datetime(obs["scene_date"])
                >= pd.to_datetime(obs["calendar_window_start"])
            ).all()
        )
        self.assertTrue(
            (
                pd.to_datetime(obs["scene_date"])
                <= pd.to_datetime(obs["calendar_window_end"])
            ).all()
        )
        if "das_hvvi_band" in obs.columns:
            self.assertTrue(
                obs["das_hvvi_band"].astype("string").fillna("").eq("").all()
            )
        scope = self.pasture_scope
        self.assertEqual(len(scope), 15)
        self.assertEqual(
            scope["pasture_class"].value_counts().to_dict(),
            {"established_pasture": 10, "sown_pasture": 5},
        )
        self.assertFalse(scope["das_hvvi_applied"].astype(bool).any())
        self.assertFalse(scope["monthly_hvvi_applied"].astype(bool).any())
        self.assertFalse(scope["comparable_to_crop_das_hvvi"].astype(bool).any())
        self.assertFalse(scope["ranked_with_crop_das_hvvi"].astype(bool).any())
        est = scope[scope["pasture_class"] == "established_pasture"]
        self.assertTrue(est["calendar_hvvi_applied"].astype(bool).all())
        self.assertTrue((est["calendar_hvvi_window"] == "apr_nov").all())
        sown = scope[scope["pasture_class"] == "sown_pasture"]
        self.assertFalse(sown["calendar_hvvi_applied"].astype(bool).any())
        self.assertFalse(sown["das_hvvi_applied"].astype(bool).any())
        self.assertTrue(
            (sown["scope_status"] == "calendar_ndvi_context_only_no_hvvi").all()
        )
        self.assertTrue(
            (sown["calendar_hvvi_status"] == "not_applicable_no_hvvi").all()
        )

    # ------------------------------------------------------------------
    # Climate, soil, terrain context and limitations
    # ------------------------------------------------------------------
    def test_climate_context_contract_and_limitations(self):
        c = self.climate
        self.assertEqual(len(c), 60)
        self.assertEqual(c["farm_slug"].nunique(), 6)
        self.assertEqual(sorted(c["year"].unique().tolist()), [2022, 2023, 2024, 2025, 2026])
        self.assertEqual(set(c["period"]), {"calendar_year", "growing_season_apr_nov"})
        partial = c[(c["year"] == 2026) & (c["period"] == "calendar_year")]
        self.assertEqual(len(partial), 6)
        self.assertTrue((~partial["period_complete"].astype(bool)).all())
        self.assertTrue((partial["observed_days"] == 354).all())
        self.assertTrue((partial["expected_days"] == 365).all())
        self.assertTrue((partial["common_reporting_cutoff"] == "2026-12-20").all())
        self.assertTrue((partial["history_preserved_through"] == "2026-11-30").all())
        self.assertTrue(
            (partial["weather_overlay_refresh_id"].astype(str) == "20261221").all()
        )
        self.assertTrue(
            partial["limitations"]
            .str.contains("354 of 365", regex=False)
            .all()
        )
        self.assertTrue(
            partial["limitations"]
            .str.contains("quarantined and not applied", regex=False)
            .all()
        )
        self.assertTrue(
            partial["limitations"]
            .str.contains("source-code flags on new dates", regex=False)
            .all()
        )
        others = c.drop(partial.index)
        self.assertTrue(others["period_complete"].astype(bool).all())
        self.assertTrue(c["weather_overlay_applied"].astype(bool).all())
        self.assertTrue(c["coverage_equal_across_farms"].astype(bool).all())
        self.assertTrue((c["common_reporting_cutoff"] == "2026-12-20").all())
        self.assertTrue((c["history_preserved_through"] == "2026-11-30").all())
        self.assertTrue((c["input_weather_date_min"] == "2022-01-01").all())
        self.assertTrue((c["input_weather_date_max"] == "2026-12-20").all())
        self.assertTrue(
            c["source"].str.contains(
                "approved additive SILO overlay", case=False, regex=False
            ).all()
        )
        self.assertFalse(c["long_term_baseline_available"].astype(bool).any())
        self.assertFalse(c["anomaly_calculated"].astype(bool).any())
        self.assertFalse(c["rain_percentile_calculated"].astype(bool).any())
        self.assertTrue(
            (c["spatial_scale"] == "farm_level_silo_grid_context_not_paddock").all()
        )
        self.assertTrue(
            c["limitations"].str.contains("long-term anomaly", case=False).all()
        )
        # Metrics complete for all available rows.
        metric_cols = [
            "rain_total_mm",
            "tmean_mean_c",
            "tmax_mean_c",
            "tmin_mean_c",
            "tmax_max_c",
            "tmin_min_c",
            "gdd_base0_sum",
        ]
        self.assertTrue(c[metric_cols].notna().all().all())
        self.assertEqual(int(c["in_management_scope"].astype(bool).sum()), 48)

    def test_soil_context_contract_and_limitations(self):
        s = self.soil_field
        self.assertEqual(len(s), 33)
        self.assertEqual(s["field_id"].nunique(), 33)
        self.assertTrue((s["soil_source"] == "slga_asf").all())
        self.assertTrue(s["not_ansis_site_profiles"].astype(bool).all())
        self.assertFalse(s["decision_grade"].astype(bool).any())
        self.assertTrue(
            (s["use_scope"] == "screening_level_soil_context_only").all()
        )
        self.assertTrue(s["doi"].str.contains("10.25919").all())
        self.assertTrue(
            s["limitations"].str.contains("not ANSIS", case=False).all()
        )
        self.assertTrue(
            (s["n_property_depth_stats"] == 35).all()
        )
        depth = self.soil_depth
        self.assertEqual(len(depth), 35)
        self.assertEqual(depth["property"].nunique(), 7)
        self.assertEqual(depth["depth"].nunique(), 5)
        self.assertTrue((depth["n_fields"] == 33).all())
        self.assertTrue(depth["not_ansis_site_profiles"].astype(bool).all())
        self.assertFalse(depth["decision_grade"].astype(bool).any())
        self.assertTrue((depth["source"] == "slga_asf").all())

    def test_terrain_context_contract_and_limitations(self):
        t = self.terrain
        self.assertEqual(len(t), 33)
        self.assertEqual(t["field_id"].nunique(), 33)
        self.assertTrue((t["terrain_source_adapter"] == "copernicus_glo30").all())
        self.assertTrue((t["terrain_surface_type"] == "DSM").all())
        self.assertTrue((t["terrain_resolution_m"] == 30.0).all())
        self.assertTrue(t["terrain_dsm_fallback"].astype(bool).all())
        self.assertTrue(t["coarse_coverage_warning_present"].astype(bool).all())
        self.assertTrue(t["conditioning_warning_present"].astype(bool).all())
        self.assertTrue(t["hydrology_proxy_warning_present"].astype(bool).all())
        self.assertTrue(
            (t["dem_conditioning_status"] == "skipped_backend_unavailable").all()
        )
        self.assertFalse(t["decision_grade"].astype(bool).any())
        self.assertFalse(t["bare_earth_dtm"].astype(bool).any())
        self.assertTrue(t["hydrology_proxy_outputs_omitted"].astype(bool).all())
        self.assertTrue(t["erosion_proxy_outputs_omitted"].astype(bool).all())
        self.assertTrue(t["ponding_proxy_outputs_omitted"].astype(bool).all())
        # Advisory ponding/erosion proxy areas are not exposed as decision metrics.
        self.assertNotIn("ponding_risk_area", t.columns)
        self.assertNotIn("erosion_proxy_area", t.columns)
        self.assertTrue(
            (t["use_scope"] == "screening_level_terrain_context_only").all()
        )
        self.assertTrue(
            t["limitations"].str.contains("Screening-level", case=False).all()
        )
        for column in (
            "elevation_min_m",
            "elevation_max_m",
            "elevation_range_m",
            "slope_percent_p05",
            "slope_percent_p50",
            "slope_percent_p95",
        ):
            self.assertTrue(t[column].notna().all())
        self.assertTrue(
            (t["elevation_range_m"] >= 0).all()
        )

    # ------------------------------------------------------------------
    # Descriptive and exploratory relationships
    # ------------------------------------------------------------------
    def test_crop_descriptive_contract(self):
        d = self.by_crop
        self.assertEqual(len(d), 15)
        self.assertEqual(set(d["das_band"]), {"0-59", "60-119", "120-179"})
        self.assertEqual(d["crop_history"].nunique(), 5)
        for crop in ("Barley", "Narrow Leaf Lupin", "Faba Bean"):
            self.assertTrue(d.loc[d["crop_history"] == crop, "sparse_crop_flag"].astype(bool).all())
            self.assertFalse(
                d.loc[d["crop_history"] == crop, "comparative_claims_allowed"].astype(bool).any()
            )
        for crop in ("Wheat", "Canola"):
            self.assertFalse(d.loc[d["crop_history"] == crop, "sparse_crop_flag"].astype(bool).any())
        self.assertFalse(d["inferential_test_performed"].astype(bool).any())
        self.assertFalse(d["p_value_calculated"].astype(bool).any())
        self.assertFalse(d["ranking_performed"].astype(bool).any())
        self.assertFalse(d["causal_claims_allowed"].astype(bool).any())
        self.assertFalse(d["agronomic_prescription_provided"].astype(bool).any())
        self.assertEqual(
            d.groupby("das_band")["computed_field_years"].sum().to_dict(),
            {"0-59": 121, "60-119": 140, "120-179": 127},
        )

    def test_exploratory_associations_contract(self):
        a = self.associations
        self.assertEqual(len(a), 24)
        self.assertEqual(set(a["das_band"]), {"0-59", "60-119", "120-179"})
        self.assertEqual(
            set(a["environment_variable"]),
            {
                "growing_season_rain_total_mm",
                "growing_season_gdd_base0_sum",
                "growing_season_tmean_mean_c",
                "clay_pct_0_30",
                "organic_carbon_pct_0_30",
                "ph_cacl2_0_30",
                "slope_percent_p50",
                "elevation_range_m",
            },
        )
        self.assertEqual(set(a["environment_domain"]), {"climate", "soil", "terrain"})
        for col in ("n_field_years", "n_paddocks", "n_farms", "n_years", "n_crops", "n_farm_years"):
            self.assertTrue((a[col] >= 1).all())
            self.assertTrue(a[col].notna().all())
        self.assertTrue(a["relationship_is_descriptive_only"].astype(bool).all())
        self.assertFalse(a["inferential_test_performed"].astype(bool).any())
        self.assertFalse(a["p_value_calculated"].astype(bool).any())
        self.assertFalse(a["causation_implied"].astype(bool).any())
        self.assertFalse(a["ranking_performed"].astype(bool).any())
        self.assertFalse(a["agronomic_prescription_provided"].astype(bool).any())
        self.assertFalse(a["crop_adjusted"].astype(bool).any())
        self.assertNotIn("p_value", a.columns)
        self.assertTrue(a["limitations"].str.len().gt(0).all())
        climate = a[a["environment_domain"] == "climate"]
        self.assertEqual(climate.groupby("das_band")["n_field_years"].first().to_dict(),
                         {"0-59": 121, "60-119": 140, "120-179": 127})
        self.assertTrue((climate["n_missing_environment_values"] == 0).all())
        soil_terrain = a[a["environment_domain"].isin(["soil", "terrain"])]
        self.assertTrue((soil_terrain["n_missing_environment_values"] > 0).all())
        self.assertTrue(soil_terrain["n_field_years"].between(118, 134).all())

    def test_exploratory_dataset_split_child_exclusion(self):
        d = self.dataset
        self.assertEqual(len(d), 447)
        self.assertTrue((~d["interpolation_applied"].astype(bool)).all())
        children = d[d["paddock"].isin(["Copperbella Creek", "Hayshed", "House"])]
        self.assertGreater(len(children), 0)
        self.assertFalse(children["soil_terrain_join_eligible"].astype(bool).any())
        for col in ("clay_pct_0_30", "slope_percent_p50", "elevation_range_m"):
            self.assertTrue(children[col].isna().all())
        self.assertTrue(
            (
                children["soil_terrain_join_status"]
                == "excluded_historical_split_child_no_separate_context_row"
            ).all()
        )
        # Climate join remains available for all rows (farm-level context).
        self.assertTrue(d["growing_season_rain_total_mm"].notna().all())

    # ------------------------------------------------------------------
    # Reports / manifest / runtime separation
    # ------------------------------------------------------------------
    def test_reports_tables_and_runtime_boundary(self):
        run_summary_path = REPORTS / "phase1_phase2_run_summary.json"
        self.assertTrue(run_summary_path.exists())
        run_summary = json.loads(run_summary_path.read_text(encoding="utf-8"))
        self.assertTrue(run_summary["no_phase3_dashboard_code_written"])
        self.assertTrue(run_summary["no_commit_made_by_pipeline"])
        self.assertEqual(run_summary["data_pipeline_access"], "read_only")
        hvvi_report = json.loads(
            (REPORTS / "hvvi_build_report.json").read_text(encoding="utf-8")
        )
        self.assertFalse(hvvi_report["monthly_pasture_hvvi_calculated"])
        self.assertFalse(hvvi_report["temporal_cv_called_hvvi"])
        self.assertFalse(hvvi_report["interpolation_applied"])
        environment_report = json.loads(
            (REPORTS / "environment_build_report.json").read_text(encoding="utf-8")
        )
        climate_report = environment_report["climate"]
        self.assertFalse(climate_report["long_term_baseline_available"])
        self.assertFalse(climate_report["anomaly_calculated"])
        self.assertEqual(climate_report["reporting_cutoff"], "2026-12-20")
        self.assertTrue(climate_report["coverage_equal_across_farms"])
        self.assertEqual(climate_report["history_preserved_through"], "2026-11-30")
        self.assertEqual(climate_report["incomplete_rows"], 6)
        self.assertEqual(climate_report["incomplete_periods"], ["2026:calendar_year"])
        self.assertTrue(climate_report["weather_overlay"]["applied"])
        self.assertEqual(climate_report["weather_overlay"]["refresh_id"], "20261221")
        self.assertEqual(climate_report["weather_overlay"]["rows"], 120)
        self.assertEqual(
            climate_report["weather_overlay"]["date_min"], "2026-12-01"
        )
        self.assertEqual(
            climate_report["weather_overlay"]["date_max"], "2026-12-20"
        )
        self.assertEqual(
            climate_report["weather_overlay"]["per_farm_rows"],
            {slug: 20 for slug in common.FARM_SLUGS},
        )
        self.assertEqual(climate_report["base_weather_rows"], {slug: 1795 for slug in common.FARM_SLUGS})
        self.assertEqual(
            climate_report["per_farm_date_max"],
            {slug: "2026-12-20" for slug in common.FARM_SLUGS},
        )
        self.assertEqual(
            climate_report["per_farm_date_min"],
            {slug: "2022-01-01" for slug in common.FARM_SLUGS},
        )
        revisions = climate_report["historical_revisions"]
        self.assertTrue(revisions["detected"])
        self.assertFalse(revisions["applied"])
        self.assertEqual(revisions["value_changes"], 718)
        self.assertEqual(revisions["source_code_changes"], 0)
        self.assertEqual(revisions["affected_farms"], sorted(common.FARM_SLUGS))
        self.assertEqual(
            revisions["affected_variables"], ["evap_pan", "rain", "tmax", "tmin"]
        )
        self.assertEqual(
            revisions["quarantine_csv"],
            "stage3b2/refresh/20261221/quarantine/historical_revisions.csv",
        )
        flags = climate_report["new_source_code_flags"]
        self.assertEqual(sorted(flags), ["evap_pan", "radiation", "tmax"])
        self.assertEqual(flags["evap_pan"]["codes"], ["75"])
        self.assertEqual(flags["tmax"]["codes"], ["75"])
        self.assertEqual(flags["radiation"]["codes"], ["25"])
        for info in flags.values():
            self.assertEqual(info["dates"], ["2026-12-20"])
            self.assertEqual(info["farms"], sorted(common.FARM_SLUGS))
        self.assertIn("quarantined and not applied", climate_report["limitations"])
        self.assertIn("source-code flags on new dates", climate_report["limitations"])
        self.assertTrue(environment_report["soil"]["not_ansis_site_profiles"])
        self.assertFalse(environment_report["soil"]["decision_grade"])
        self.assertTrue(environment_report["terrain"]["hydrology_proxy_outputs_omitted"])
        self.assertFalse(environment_report["terrain"]["decision_grade"])
        # Runtime namespace must not be inside the repository tree.
        repo_root = SKILL_ROOT.parents[2]
        self.assertNotIn(str(repo_root), str(PATHS.project_root))


def build_metric_columns() -> tuple[str, ...]:
    return (
        "hvvi_median_spatial_cv_pct",
        "hvvi_q1_spatial_cv_pct",
        "hvvi_q3_spatial_cv_pct",
        "hvvi_iqr_spatial_cv_pct",
        "hvvi_mean_spatial_cv_pct",
        "hvvi_sd_spatial_cv_pct",
        "hvvi_min_spatial_cv_pct",
        "hvvi_max_spatial_cv_pct",
    )


if __name__ == "__main__":
    unittest.main()
