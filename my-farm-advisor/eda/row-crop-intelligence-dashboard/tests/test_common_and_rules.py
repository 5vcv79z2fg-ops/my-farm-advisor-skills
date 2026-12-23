#!/usr/bin/env python3
"""Pure unit tests for Phase 2 rules, thresholds and summarisers."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

SKILL_ROOT = Path(__file__).resolve().parent.parent
SRC = SKILL_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import build_environment  # noqa: E402
import build_hvvi  # noqa: E402
import build_ndvi_acquisitions  # noqa: E402
import build_relationships  # noqa: E402
import common  # noqa: E402


class ThresholdAndScopeTests(unittest.TestCase):
    def test_threshold_contract(self):
        self.assertEqual(common.MIN_VALID_FRACTION, 0.5)
        self.assertEqual(common.MIN_VALID_PX, 250)
        self.assertEqual(common.MIN_HVVI_NDVI_MEAN, 0.1)
        self.assertEqual(common.MIN_HVVI_OBS, 3)
        self.assertEqual(
            [label for _, _, label in common.HVVI_DAS_BANDS],
            ["0-59", "60-119", "120-179"],
        )
        self.assertEqual(common.MAX_HVVI_DAS, 179)
        self.assertFalse(common.MONTHLY_PASTURE_HVVI_ENABLED)

    def test_management_scope_terms(self):
        self.assertFalse(common.under_management("brentwood", 2022))
        self.assertTrue(common.under_management("brentwood", 2024))
        self.assertFalse(common.under_management("woodlands", 2024))
        self.assertTrue(common.under_management("woodlands", 2025))
        self.assertTrue(common.under_management("rio", 2025))
        self.assertFalse(common.under_management("rio", 2026))
        self.assertTrue(common.under_management("kanoona", 2022))
        self.assertTrue(common.under_management("kanoona", 2026))

    def test_pasture_labels_and_sowing_status(self):
        self.assertEqual(common.canonical_crop_label("Pasture"), "Pasture – Annual Pasture")
        self.assertEqual(common.canonical_crop_label("Wheat"), "Wheat")
        self.assertEqual(common.classify_pasture("Pasture", None), "established_pasture")
        self.assertEqual(common.classify_pasture("Pasture", ""), "established_pasture")
        self.assertEqual(
            common.classify_pasture("Pasture", "2022-03-12"), "sown_pasture"
        )
        self.assertEqual(common.classify_pasture("Wheat", "2025-05-01"), "sown_crop")
        self.assertEqual(
            common.sowing_date_status_for("established_pasture"),
            "sowing_date_not_applicable_established_pasture",
        )
        self.assertEqual(common.sowing_date_status_for("sown_crop"), "recorded")
        self.assertEqual(
            common.das_hvvi_exclusion_reason("established_pasture"),
            "established_pasture_excluded_from_DAS_HVVI",
        )
        self.assertEqual(
            common.das_hvvi_exclusion_reason("sown_pasture"),
            "sown_pasture_excluded_from_DAS_HVVI",
        )
        self.assertEqual(common.das_hvvi_exclusion_reason("sown_crop"), "")


class QualityFlagTests(unittest.TestCase):
    def test_quality_flag_precedence_and_statuses(self):
        flags = build_ndvi_acquisitions.apply_quality_flags(
            {"n_px": 0, "valid_fraction": 0.0, "ndvi_mean": np.nan}
        )
        self.assertEqual(flags["quality_flag"], "zero_valid_pixels")
        self.assertFalse(flags["valid_base"])
        self.assertFalse(flags["hvvi_eligible"])

        flags = build_ndvi_acquisitions.apply_quality_flags(
            {"n_px": 100, "valid_fraction": 0.4, "ndvi_mean": 0.5}
        )
        self.assertEqual(flags["quality_flag"], "excluded_valid_fraction_below_0.5")
        self.assertFalse(flags["valid_fraction_pass"])
        self.assertFalse(flags["valid_base"])

        flags = build_ndvi_acquisitions.apply_quality_flags(
            {"n_px": 200, "valid_fraction": 0.8, "ndvi_mean": 0.5}
        )
        self.assertEqual(flags["quality_flag"], "excluded_n_valid_px_below_250")
        self.assertTrue(flags["valid_fraction_pass"])
        self.assertFalse(flags["n_px_pass"])
        self.assertFalse(flags["valid_base"])

        flags = build_ndvi_acquisitions.apply_quality_flags(
            {"n_px": 500, "valid_fraction": 0.9, "ndvi_mean": 0.05}
        )
        self.assertEqual(
            flags["quality_flag"], "base_valid_low_green_excluded_from_hvvi"
        )
        self.assertTrue(flags["valid_base"])
        self.assertFalse(flags["ndvi_mean_pass"])
        self.assertFalse(flags["hvvi_eligible"])

        flags = build_ndvi_acquisitions.apply_quality_flags(
            {"n_px": 500, "valid_fraction": 0.9, "ndvi_mean": 0.1}
        )
        self.assertEqual(flags["quality_flag"], "hvvi_eligible")
        self.assertTrue(flags["valid_base"])
        self.assertTrue(flags["hvvi_eligible"])
        self.assertEqual(flags["hvvi_exclusion_reason"], "")


class DasBandTests(unittest.TestCase):
    def test_das_band_boundaries_and_no_180_plus(self):
        cases = {
            -5: "",
            0: "0-59",
            59: "0-59",
            60: "60-119",
            119: "60-119",
            120: "120-179",
            179: "120-179",
            180: "",
            181: "",
            240: "",
            None: "",
        }
        for das, expected in cases.items():
            with self.subTest(das=das):
                self.assertEqual(build_ndvi_acquisitions.das_band_for(das), expected)

    def test_hvvi_status_thresholds(self):
        self.assertEqual(build_hvvi.hvvi_status(0), "no_observations")
        self.assertEqual(build_hvvi.hvvi_status(1), "insufficient_observations")
        self.assertEqual(build_hvvi.hvvi_status(2), "insufficient_observations")
        self.assertEqual(build_hvvi.hvvi_status(3), "computed")
        self.assertEqual(build_hvvi.hvvi_status(10), "computed")


class HvviSummaryTests(unittest.TestCase):
    def test_median_iqr_primary_and_mean_sd_supplementary(self):
        summary = build_hvvi.summarise_spatial_cv([10.0, 20.0, 30.0])
        self.assertAlmostEqual(summary["hvvi_median_spatial_cv_pct"], 20.0)
        self.assertAlmostEqual(summary["hvvi_q1_spatial_cv_pct"], 15.0)
        self.assertAlmostEqual(summary["hvvi_q3_spatial_cv_pct"], 25.0)
        self.assertAlmostEqual(summary["hvvi_iqr_spatial_cv_pct"], 10.0)
        self.assertAlmostEqual(summary["hvvi_mean_spatial_cv_pct"], 20.0)
        self.assertAlmostEqual(summary["hvvi_sd_spatial_cv_pct"], 10.0)
        self.assertAlmostEqual(summary["hvvi_min_spatial_cv_pct"], 10.0)
        self.assertAlmostEqual(summary["hvvi_max_spatial_cv_pct"], 30.0)

    def test_insufficient_observations_return_blank_metrics(self):
        for values in ([], [12.0], [12.0, 14.0]):
            with self.subTest(values=values):
                summary = build_hvvi.summarise_spatial_cv(values)
                for column in build_hvvi.METRIC_COLUMNS:
                    self.assertTrue(pd.isna(summary[column]))
        self.assertTrue(
            all("spatial_cv" in column for column in build_hvvi.METRIC_COLUMNS)
        )

    def test_metrics_do_not_include_temporal_cv(self):
        columns = " ".join(build_hvvi.METRIC_COLUMNS).lower()
        self.assertNotIn("temporal", columns)
        self.assertNotIn("across_dates", columns)


class WeatherSummaryTests(unittest.TestCase):
    def test_partial_2026_calendar_year_flagged(self):
        dates = pd.date_range("2026-01-01", "2026-11-30", freq="D")
        weather = pd.DataFrame(
            {
                "date": dates,
                "tmax_c": 25.0,
                "tmin_c": 10.0,
                "tavg_c": 17.5,
                "rain_mm": 1.0,
                "gdd_base_0": 17.5,
            }
        )
        summary = build_environment.summarise_weather(
            weather, "kanoona", 2026, "calendar_year"
        )
        self.assertEqual(summary["observed_days"], 334)
        self.assertEqual(summary["expected_days"], 365)
        self.assertFalse(summary["period_complete"])
        self.assertIn("334 of 365", summary["completeness_note"])
        self.assertAlmostEqual(summary["rain_total_mm"], 334.0)
        self.assertAlmostEqual(summary["gdd_base0_sum"], 334 * 17.5)
        self.assertEqual(summary["days_tmax_ge_30c"], 0)
        self.assertEqual(summary["days_tmin_le_0c"], 0)

    def test_reporting_cutoff_caps_partial_periods(self):
        dates = pd.date_range("2026-01-01", "2026-12-20", freq="D")
        weather = pd.DataFrame(
            {
                "date": dates,
                "tmax_c": 25.0,
                "tmin_c": 10.0,
                "tavg_c": 17.5,
                "rain_mm": 1.0,
                "gdd_base_0": 17.5,
            }
        )
        before_cutoff = build_environment.summarise_weather(
            weather,
            "kanoona",
            2026,
            "calendar_year",
            reporting_cutoff="2026-11-30",
        )
        self.assertEqual(before_cutoff["observed_days"], 334)
        self.assertFalse(before_cutoff["period_complete"])
        self.assertIn("334 of 365", before_cutoff["completeness_note"])
        self.assertIn(
            "reporting cutoff 2026-11-30", before_cutoff["completeness_note"]
        )
        self.assertAlmostEqual(before_cutoff["rain_total_mm"], 334.0)
        at_cutoff = build_environment.summarise_weather(
            weather,
            "kanoona",
            2026,
            "calendar_year",
            reporting_cutoff="2026-12-20",
        )
        self.assertEqual(at_cutoff["observed_days"], 354)
        self.assertFalse(at_cutoff["period_complete"])
        self.assertIn("354 of 365", at_cutoff["completeness_note"])
        self.assertIn(
            "reporting cutoff 2026-12-20", at_cutoff["completeness_note"]
        )
        self.assertAlmostEqual(at_cutoff["rain_total_mm"], 354.0)
        self.assertAlmostEqual(at_cutoff["gdd_base0_sum"], 354 * 17.5)

    def test_full_leap_year_and_growing_season_complete(self):
        dates = pd.date_range("2024-01-01", "2024-12-31", freq="D")
        weather = pd.DataFrame(
            {
                "date": dates,
                "tmax_c": 31.0,
                "tmin_c": 0.0,
                "tavg_c": 15.0,
                "rain_mm": 2.0,
                "gdd_base_0": 15.0,
            }
        )
        summary = build_environment.summarise_weather(
            weather, "brentwood", 2024, "calendar_year"
        )
        self.assertTrue(summary["period_complete"])
        self.assertEqual(summary["observed_days"], 366)
        self.assertEqual(summary["days_tmax_ge_30c"], 366)
        self.assertEqual(summary["days_tmin_le_0c"], 366)
        season = build_environment.summarise_weather(
            weather, "brentwood", 2024, "growing_season_apr_nov"
        )
        self.assertEqual(season["expected_days"], 244)
        self.assertTrue(season["period_complete"])
        self.assertEqual(season["observed_days"], 244)
        self.assertAlmostEqual(season["rain_total_mm"], 488.0)


class RelationshipRuleTests(unittest.TestCase):
    def test_correlation_summary_descriptive_only(self):
        result = build_relationships.correlation_summary(
            pd.Series([1.0, 2.0, 3.0, 4.0]),
            pd.Series([2.0, 4.0, 6.0, 8.0]),
        )
        self.assertEqual(result["n_pairs"], 4)
        self.assertAlmostEqual(result["spearman_rho"], 1.0)
        self.assertAlmostEqual(result["pearson_r"], 1.0)
        self.assertNotIn("p_value", result)
        self.assertNotIn("pvalue", result)
        small = build_relationships.correlation_summary(
            pd.Series([1.0, 2.0]), pd.Series([2.0, 4.0])
        )
        self.assertEqual(small["n_pairs"], 2)
        self.assertTrue(np.isnan(small["spearman_rho"]))

    def test_environment_variable_specs(self):
        variables = {spec["environment_variable"] for spec in build_relationships.ENV_SPECS}
        for expected in (
            "growing_season_rain_total_mm",
            "growing_season_gdd_base0_sum",
            "growing_season_tmean_mean_c",
            "clay_pct_0_30",
            "organic_carbon_pct_0_30",
            "ph_cacl2_0_30",
            "slope_percent_p50",
            "elevation_range_m",
        ):
            self.assertIn(expected, variables)
        self.assertEqual(len(build_relationships.ENV_SPECS), 8)


if __name__ == "__main__":
    unittest.main()
