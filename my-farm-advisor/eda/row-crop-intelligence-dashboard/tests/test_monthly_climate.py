#!/usr/bin/env python3
"""Stage 3C.2 monthly climate extension contract tests.

Covers pure aggregation/provenance units and, when runtime inputs exist,
end-to-end validation/reconciliation/determinism/unchanged-baseline checks.
"""

from __future__ import annotations

import hashlib
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

SKILL_ROOT = Path(__file__).resolve().parent.parent
SRC = SKILL_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import build_monthly_climate as bmc  # noqa: E402
import common  # noqa: E402

PATHS = common.resolve_runtime_paths()
INPUTS_AVAILABLE = (
    all(
        (PATHS.farms_root / slug / "derived" / "tables" / "weather_daily.csv").is_file()
        for slug in common.FARM_SLUGS
    )
    and (PATHS.project_root / bmc.OVERLAY_RELATIVE).is_file()
    and (PATHS.project_root / bmc.OVERLAY_MANIFEST_RELATIVE).is_file()
    and (PATHS.project_root / bmc.STAGE_MANIFEST_RELATIVE).is_file()
)
OUTPUTS_AVAILABLE = INPUTS_AVAILABLE and (
    PATHS.tables_dir / "monthly_climate_farm_context.csv"
).is_file() and (PATHS.reports_dir / "monthly_climate_manifest.json").is_file()


class ProvenanceAdjudicationTests(unittest.TestCase):
    def test_verified_original_and_refresh_codes(self):
        original = bmc.adjudicate_source_quality_metadata(
            "rain",
            2.5,
            25,
            True,
            "original_contemporaneous",
            expected_source_kind="original_contemporaneous",
            raw_value=2.5,
            product_reference="RXNJE",
            dataset="BoM Only",
        )
        self.assertEqual(original["status"], "verified_original_contemporaneous")
        self.assertEqual(original["code_status"], "known")
        refresh = bmc.adjudicate_source_quality_metadata(
            "rain",
            2.5,
            25,
            True,
            "refresh_download",
            expected_source_kind="refresh_download",
            raw_value=2.5,
            product_reference="RXNJE",
            dataset="BoM Only",
        )
        self.assertEqual(refresh["status"], "verified_refresh_download")

    def test_matching_values_alone_never_prove_original_codes(self):
        result = bmc.adjudicate_source_quality_metadata(
            "rain",
            2.5,
            25,
            False,
            "original_contemporaneous",
            expected_source_kind="original_contemporaneous",
            raw_value=2.5,
            product_reference="RXNJE",
            dataset="BoM Only",
        )
        self.assertEqual(result["status"], "unverified")
        self.assertEqual(result["reason"], "metadata_not_verified")

    def test_later_codes_never_verified_for_base_history(self):
        result = bmc.adjudicate_source_quality_metadata(
            "tmax",
            30.0,
            75,
            True,
            "refresh_download",
            expected_source_kind="original_contemporaneous",
            raw_value=30.0,
            product_reference="RXNJE",
            dataset="BoM Only",
        )
        self.assertEqual(result["status"], "unverified")
        self.assertEqual(result["reason"], "source_kind_mismatch_for_date_region")

    def test_value_mismatch_product_and_dataset_fail_verification(self):
        mismatch = bmc.adjudicate_source_quality_metadata(
            "rain",
            2.5,
            25,
            True,
            "original_contemporaneous",
            expected_source_kind="original_contemporaneous",
            raw_value=2.6,
            product_reference="RXNJE",
            dataset="BoM Only",
        )
        self.assertEqual(mismatch["status"], "unverified")
        self.assertEqual(mismatch["reason"], "raw_value_differs_from_canonical_value")
        product = bmc.adjudicate_source_quality_metadata(
            "rain",
            2.5,
            25,
            True,
            "original_contemporaneous",
            expected_source_kind="original_contemporaneous",
            raw_value=2.5,
            product_reference="OTHER",
            dataset="BoM Only",
        )
        self.assertEqual(product["reason"], "product_reference_mismatch")
        dataset = bmc.adjudicate_source_quality_metadata(
            "rain",
            2.5,
            25,
            True,
            "original_contemporaneous",
            expected_source_kind="original_contemporaneous",
            raw_value=2.5,
            product_reference="RXNJE",
            dataset="Other",
        )
        self.assertEqual(dataset["reason"], "dataset_mismatch")

    def test_unknown_blank_and_unavailable_states_are_separate(self):
        unknown = bmc.adjudicate_source_quality_metadata(
            "rain", 2.5, 99, True, "original_contemporaneous",
            expected_source_kind="original_contemporaneous", raw_value=2.5,
        )
        self.assertEqual(unknown["status"], "metadata_unknown")
        self.assertEqual(unknown["code_status"], "other")
        blank = bmc.adjudicate_source_quality_metadata(
            "rain", 2.5, None, True, "original_contemporaneous",
            expected_source_kind="original_contemporaneous", raw_value=2.5,
        )
        self.assertEqual(blank["status"], "metadata_unknown")
        self.assertEqual(blank["code_status"], "unknown_or_blank")
        unavailable = bmc.adjudicate_source_quality_metadata(
            "rain", float("nan"), 25, True, "original_contemporaneous",
            expected_source_kind="original_contemporaneous",
        )
        self.assertEqual(unavailable["status"], "unavailable")

    def test_code_75_verified_and_derived_propagation(self):
        tmax = bmc.adjudicate_source_quality_metadata(
            "tmax", 31.4, "75", True, "refresh_download",
            expected_source_kind="refresh_download", raw_value=31.4,
            product_reference="RXNJE", dataset="BoM Only",
        )
        tmin = bmc.adjudicate_source_quality_metadata(
            "tmin", 16.1, "25", True, "refresh_download",
            expected_source_kind="refresh_download", raw_value=16.1,
            product_reference="RXNJE", dataset="BoM Only",
        )
        self.assertEqual(tmax["status"], "verified_refresh_download")
        derived = bmc.adjudicate_derived_quality_metadata(
            "tavg", 23.75, [tmax, tmin]
        )
        self.assertEqual(derived["status"], "verified_refresh_download")
        self.assertIn("75", derived["parent_codes"])
        gdd = bmc.adjudicate_derived_quality_metadata(
            "gdd_base0", 23.75, [tmax, tmin]
        )
        self.assertIn("75", gdd["parent_codes"])

    def test_derived_states_follow_parents(self):
        good = bmc.adjudicate_source_quality_metadata(
            "tmax", 30.0, 25, True, "original_contemporaneous",
            expected_source_kind="original_contemporaneous", raw_value=30.0,
        )
        bad = bmc.adjudicate_source_quality_metadata(
            "tmin", 10.0, 25, False, "original_contemporaneous",
            expected_source_kind="original_contemporaneous", raw_value=10.0,
        )
        self.assertEqual(
            bmc.adjudicate_derived_quality_metadata("tavg", 20.0, [good, bad])["status"],
            "unverified",
        )
        missing = bmc.adjudicate_source_quality_metadata(
            "tmin", float("nan"), 25, True, "original_contemporaneous",
            expected_source_kind="original_contemporaneous", raw_value=10.0,
        )
        self.assertEqual(
            bmc.adjudicate_derived_quality_metadata("tavg", 20.0, [good, missing])["status"],
            "unavailable",
        )
        no_metadata = bmc.adjudicate_source_quality_metadata(
            "tmin", 10.0, None, False, "original_contemporaneous",
            expected_source_kind="original_contemporaneous", raw_value=10.0,
        )
        self.assertEqual(
            bmc.adjudicate_derived_quality_metadata(
                "tavg", 20.0, [good, no_metadata]
            )["status"],
            "metadata_unknown",
        )

    def test_summarise_quality_status(self):
        self.assertEqual(bmc.summarise_quality_status([]), "unavailable")
        self.assertEqual(
            bmc.summarise_quality_status(
                ["verified_original_contemporaneous"] * 3
            ),
            "original_contemporaneous_verified",
        )
        self.assertEqual(
            bmc.summarise_quality_status(["verified_refresh_download"] * 2),
            "refresh_download_verified",
        )
        self.assertEqual(
            bmc.summarise_quality_status(
                ["verified_original_contemporaneous", "unverified"]
            ),
            "partially_verified",
        )
        self.assertEqual(
            bmc.summarise_quality_status(["unverified", "metadata_unknown"]),
            "unverified",
        )
        self.assertEqual(
            bmc.summarise_quality_status(["metadata_unknown"]), "metadata_unknown"
        )


class MonthlyAggregationUnitTests(unittest.TestCase):
    def _frame(self, start: str, periods: int) -> pd.DataFrame:
        dates = pd.date_range(start, periods=periods, freq="D")
        n = len(dates)
        tmax = np.linspace(30.0, 34.0, n)
        tmin = np.linspace(12.0, 16.0, n)
        tavg = (tmax + tmin) / 2.0
        rain = np.resize(np.array([0.0, 0.5, 1.0, 2.5, 0.0]), n)
        gdd = np.maximum(0.0, tavg)
        return pd.DataFrame(
            {
                "date": dates,
                "tmax_c": tmax,
                "tmin_c": tmin,
                "rain_mm": rain,
                "tavg_c": tavg,
                "gdd_base_0": gdd,
            }
        )

    def test_complete_month_metrics_and_daily_gdd(self):
        frame = self._frame("2024-01-01", 31)
        # Include days with negative tavg so daily max(0, tavg) summation differs
        # from max(0, monthly mean) * days.
        frame.loc[0:4, "tmax_c"] = 2.0
        frame.loc[0:4, "tmin_c"] = -6.0
        frame.loc[0:4, "tavg_c"] = -2.0
        frame.loc[5:, "tmax_c"] = 30.0
        frame.loc[5:, "tmin_c"] = 20.0
        frame.loc[5:, "tavg_c"] = 25.0
        frame["gdd_base_0"] = np.maximum(0.0, frame["tavg_c"])
        metrics = bmc.aggregate_month_metrics(frame, 2024, 1, "2026-12-20")
        self.assertEqual(metrics["completeness_status"], "complete_calendar_month")
        self.assertTrue(metrics["calendar_month_complete"])
        self.assertTrue(metrics["rain_total_is_complete_month_total"])
        self.assertEqual(metrics["observed_days"], 31)
        self.assertEqual(metrics["days_with_missing_dates"], 0)
        self.assertAlmostEqual(metrics["rain_total_mm"], round(float(frame["rain_mm"].sum()), 2))
        self.assertEqual(metrics["rain_days_ge_1mm"], int((frame["rain_mm"] >= 1).sum()))
        self.assertAlmostEqual(
            metrics["gdd_base0_sum"], round(float(np.maximum(0, frame["tavg_c"]).sum()), 2)
        )
        # Never monthly-mean-derived GDD.
        monthly_mean_gdd = round(max(0.0, float(frame["tavg_c"].mean())) * 31, 2)
        self.assertNotAlmostEqual(metrics["gdd_base0_sum"], monthly_mean_gdd, places=2)

    def test_partial_month_to_cutoff_and_labels(self):
        frame = self._frame("2026-12-01", 20)
        metrics = bmc.aggregate_month_metrics(frame, 2026, 12, "2026-12-20")
        self.assertEqual(
            metrics["completeness_status"], "partial_month_complete_to_cutoff"
        )
        self.assertFalse(metrics["calendar_month_complete"])
        self.assertTrue(metrics["complete_to_cutoff"])
        self.assertTrue(metrics["partial_month_to_cutoff"])
        self.assertEqual(metrics["expected_days_calendar"], 31)
        self.assertEqual(metrics["expected_days_to_cutoff"], 20)
        self.assertEqual(metrics["post_cutoff_calendar_days"], 11)
        self.assertEqual(metrics["missing_dates"], "")
        self.assertEqual(metrics["rain_total_scope"], "partial_to_cutoff_complete")
        self.assertFalse(metrics["rain_total_is_complete_month_total"])
        bounds = bmc.month_bounds(2026, 12)
        self.assertEqual(bounds["expected_days_to_cutoff"], 20)

    def test_missing_dates_are_not_zero_filled(self):
        frame = self._frame("2024-01-01", 31).drop(index=[4, 5])
        metrics = bmc.aggregate_month_metrics(frame, 2024, 1, "2026-12-20")
        self.assertEqual(metrics["observed_days"], 29)
        self.assertEqual(metrics["days_with_missing_dates"], 2)
        self.assertEqual(metrics["missing_dates"], "2024-01-05;2024-01-06")
        self.assertEqual(metrics["completeness_status"], "incomplete_with_missing_dates")
        self.assertFalse(metrics["calendar_month_complete"])
        self.assertFalse(metrics["complete_to_cutoff"])
        self.assertEqual(metrics["rain_total_scope"], "partial_available_values_only")
        self.assertFalse(metrics["rain_total_is_complete_month_total"])
        self.assertAlmostEqual(
            metrics["rain_total_mm"], round(float(frame["rain_mm"].sum()), 2)
        )

    def test_missing_individual_values_counted_not_zero_filled(self):
        frame = self._frame("2024-01-01", 31)
        frame.loc[3, "rain_mm"] = np.nan
        frame.loc[7, "tmax_c"] = np.nan
        metrics = bmc.aggregate_month_metrics(frame, 2024, 1, "2026-12-20")
        self.assertEqual(metrics["valid_days_rain"], 30)
        self.assertEqual(metrics["missing_value_days_rain"], 1)
        self.assertEqual(metrics["valid_days_tmax"], 30)
        self.assertEqual(metrics["missing_value_days_tmax"], 1)
        self.assertEqual(metrics["rain_total_scope"], "partial_available_values_only")
        self.assertFalse(metrics["rain_total_is_complete_month_total"])
        self.assertAlmostEqual(
            metrics["rain_total_mm"],
            round(float(frame["rain_mm"].dropna().sum()), 2),
        )

    def test_zero_rain_valid_only_when_supported(self):
        frame = self._frame("2024-01-01", 31)
        frame["rain_mm"] = 0.0
        metrics = bmc.aggregate_month_metrics(frame, 2024, 1, "2026-12-20")
        self.assertEqual(metrics["rain_total_mm"], 0.0)
        self.assertEqual(metrics["rain_total_scope"], "complete_calendar_month")
        self.assertTrue(metrics["rain_total_is_complete_month_total"])
        frame.loc[0, "rain_mm"] = np.nan
        partial = bmc.aggregate_month_metrics(frame, 2024, 1, "2026-12-20")
        self.assertEqual(partial["rain_total_scope"], "partial_available_values_only")
        self.assertFalse(partial["rain_total_is_complete_month_total"])


@unittest.skipUnless(
    INPUTS_AVAILABLE,
    f"Stage 3C.2 runtime inputs not available under {PATHS.project_root}",
)
class MonthlyClimateRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monthly, cls.manifest, cls.csv_text = bmc.compute_monthly_climate(PATHS)

    def test_schema_uniqueness_chronology_order(self):
        monthly = self.monthly
        self.assertEqual(len(monthly), 360)
        self.assertEqual(monthly["farm_slug"].nunique(), 6)
        self.assertEqual(len(monthly.columns), self.manifest["table"]["columns"])
        self.assertFalse(monthly.duplicated(["farm_slug", "year", "month"]).any())
        self.assertEqual(monthly.groupby("farm_slug").size().to_dict(), {
            slug: 60 for slug in common.FARM_SLUGS
        })
        expected_order = []
        for slug in common.FARM_SLUGS:
            for year in common.YEARS:
                for month in range(1, 13):
                    expected_order.append((slug, year, month))
        actual_order = list(
            zip(monthly["farm_slug"], monthly["year"], monthly["month"])
        )
        self.assertEqual(actual_order, expected_order)
        self.assertTrue(
            (monthly["calendar_month_complete"].sum() == 354)
        )
        self.assertTrue(
            (monthly["completeness_status"] == "partial_month_complete_to_cutoff").sum()
            == 6
        )

    def test_partial_december_2026_and_labels(self):
        dec = self.monthly[self.monthly["month_key"] == "2026-12"]
        self.assertEqual(len(dec), 6)
        self.assertTrue((dec["expected_days_calendar"] == 31).all())
        self.assertTrue((dec["expected_days_to_cutoff"] == 20).all())
        self.assertTrue((dec["observed_days"] == 20).all())
        self.assertTrue((dec["post_cutoff_calendar_days"] == 11).all())
        self.assertTrue((dec["missing_dates"] == "").all())
        self.assertTrue((dec["rain_total_is_complete_month_total"] == False).all())  # noqa: E712
        self.assertTrue(
            (dec["rainfall_reporting_label"] == "December rainfall · 1–20 December").all()
        )
        self.assertTrue(
            (
                dec["year_to_date_reporting_label"]
                == "2026 year to date · 20 December 2026"
            ).all()
        )
        self.assertTrue((dec["rain_total_scope"] == "partial_to_cutoff_complete").all())

    def test_provenance_states_and_code75_propagation(self):
        provenance = self.manifest["provenance"]
        code_75 = provenance["code_75_propagation"]
        self.assertEqual(code_75["tmax_code_75_day_count"], 6)
        self.assertEqual(code_75["tmax_code_75_dates"], ["2026-12-20"])
        self.assertEqual(code_75["tavg_inherited_code_75_day_count"], 6)
        self.assertEqual(code_75["gdd_base0_inherited_code_75_day_count"], 6)
        self.assertTrue(code_75["limitation_propagated_to_tavg_and_gdd"])
        self.assertEqual(
            provenance["provenance_summary_counts"]["verified_original_contemporaneous_days"],
            10770,
        )
        self.assertEqual(
            provenance["provenance_summary_counts"]["verified_refresh_download_days"],
            120,
        )
        for key in (
            "unverified_days_any_metric",
            "unavailable_days_any_metric",
            "metadata_unknown_days_any_metric",
            "unknown_code_days_any_metric",
            "blank_code_days_any_metric",
        ):
            self.assertEqual(provenance["provenance_summary_counts"][key], 0)
        counts = provenance["daily_source_code_counts_by_variable_and_source_kind"]
        self.assertEqual(counts["tmax"]["original_contemporaneous"], {"25": 10770})
        self.assertEqual(counts["tmax"]["refresh_download"], {"25": 114, "75": 6})
        self.assertEqual(counts["rain"]["refresh_download"], {"25": 120})
        self.assertEqual(counts["tmin"]["original_contemporaneous"], {"25": 10770})
        self.assertEqual(counts["radiation"]["original_contemporaneous"], {"42": 10770})
        self.assertEqual(counts["evap_pan"]["refresh_download"], {"25": 114, "75": 6})

    def test_reconciliation_and_inputs(self):
        manifest = self.manifest
        self.assertTrue(manifest["validation"]["validation_passed"])
        self.assertTrue(manifest["reconciliation"]["monthly_vs_daily"]["passed"])
        self.assertTrue(
            manifest["reconciliation"]["monthly_vs_existing_seasonal_and_calendar"]["passed"]
        )
        self.assertEqual(
            manifest["baseline_expectations"]["actual"]["quarantine_value_changes"], 718
        )
        self.assertEqual(
            manifest["baseline_expectations"]["actual"]["quarantine_source_code_changes"], 0
        )
        self.assertEqual(manifest["baseline_expectations"]["discrepancies"], [])
        self.assertEqual(manifest["coverage_and_completeness_by_farm"]["monthly_rows"], 360)
        self.assertTrue(manifest["existing_outputs_unchanged"]["passed"])
        self.assertTrue(
            manifest["existing_outputs_unchanged"]["existing_25_tables_unchanged"]
        )
        self.assertTrue(
            manifest["existing_outputs_unchanged"]["existing_table_manifest_unchanged"]
        )
        self.assertEqual(manifest["schema_diff_from_proposed_43_columns"]["proposed_column_count"], 43)
        self.assertEqual(
            len(manifest["schema_diff_from_proposed_43_columns"]["proposed_columns"]), 43
        )
        self.assertEqual(
            manifest["schema_diff_from_proposed_43_columns"]["removed_columns"], []
        )
        self.assertEqual(
            manifest["provenance"]["official_silo_documentation"]["retrieved_date"],
            "2026-12-21",
        )
        codes = manifest["provenance"]["official_silo_documentation"]["code_definitions"]
        self.assertEqual(codes["25"]["official_wording"], "Interpolated from daily observations for that date.")
        self.assertEqual(codes["42"]["official_wording"], "Satellite radiation estimate from BoM")
        self.assertEqual(
            codes["75"]["official_wording"],
            "Interpolated from the long term averages of daily observations for that day of year.",
        )

    def test_deterministic_generation_and_written_outputs(self):
        monthly2, manifest2, csv_text2 = bmc.compute_monthly_climate(PATHS)
        self.assertEqual(csv_text2, self.csv_text)
        self.assertEqual(manifest2["table"]["sha256"], self.manifest["table"]["sha256"])
        self.assertEqual(manifest2["content_sha256"], self.manifest["content_sha256"])
        self.assertEqual(monthly2.to_csv(index=False, lineterminator="\n"), self.csv_text)
        if OUTPUTS_AVAILABLE:
            table_path = PATHS.tables_dir / "monthly_climate_farm_context.csv"
            manifest_path = PATHS.reports_dir / "monthly_climate_manifest.json"
            self.assertEqual(
                hashlib.sha256(table_path.read_bytes()).hexdigest(),
                self.manifest["table"]["sha256"],
            )
            written = pd.read_csv(table_path)
            self.assertEqual(len(written), 360)
            self.assertTrue(manifest_path.is_file())
            self.assertIn("monthly_climate_farm_context.csv", table_path.name)

    def test_existing_25_tables_and_quarantine_hashes_preserved(self):
        baseline_path = PATHS.project_root / bmc.STAGE3C2_BASELINE_RELATIVE
        if not baseline_path.is_file():
            self.skipTest("Stage 3C.2 baseline snapshot not present")
        check = bmc.verify_stage3c2_baseline(PATHS)
        self.assertTrue(check["passed"], check)
        # Existing table manifest still lists exactly the 25 original tables.
        table_manifest = common.read_json(PATHS.reports_dir / "table_manifest.json")
        names = {
            e.get("name") or e.get("file") or e.get("table")
            for e in table_manifest.get("tables", [])
        }
        self.assertEqual(len(names), 25)
        self.assertNotIn("monthly_climate_farm_context.csv", names)


if __name__ == "__main__":
    unittest.main()
