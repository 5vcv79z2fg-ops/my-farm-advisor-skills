#!/usr/bin/env python3
"""Phase 3 dashboard tests: input integrity, payload fidelity, cohort/peer
governance, missingness, geometry, farm-specific generation, determinism,
narrative/query restrictions, offline portability and Phase 2 preservation.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

SKILL_ROOT = Path(__file__).resolve().parent.parent
SRC = SKILL_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import build_dashboard  # noqa: E402
import common  # noqa: E402
import dashboard_data as dd  # noqa: E402
import dashboard_geometry as dg  # noqa: E402
import dashboard_html as dh  # noqa: E402
import dashboard_narratives as dn  # noqa: E402

PATHS = common.resolve_runtime_paths()
REQUIRED_TABLES = dd.REQUIRED_TABLES
OUTPUTS_AVAILABLE = all((PATHS.tables_dir / name).is_file() for name in REQUIRED_TABLES) and (
    PATHS.reports_dir / "table_manifest.json"
).is_file()

PHASE2_BASELINE_SHA256 = {
    "src/common.py": "fd179d0a41ebcc4a680b190b2d62be7e590959fd996d850de03611fca4d9e890",
    "src/build_crop_history.py": "05fe11b56a3e40dedb62bc8cb1c946a36341f452ac709d6724a2e9376fe71143",
    "src/build_environment.py": "f771a04ee5122911348277a08d3743388798253be0edb696a116082f15020bd6",
    "src/silo_refresh.py": "0c051c995309df2c1c5580c2c56d71e72607580d841fc34824f9cfff6d265036",
    "src/build_hvvi.py": "16791fab561b1a28ef15ddb241f07a679b857f0a74ab0c25a97abb7d4e0a9d10",
    "src/build_ndvi_acquisitions.py": "ae4b20eea0c01d8996f87dadf1ebe5cd381e2cb210afb27b71a192a121962156",
    "src/build_relationships.py": "27b82390f6ba0f26e48bc69f3bfec9c88db32f66bf232a8bb084cd4b91529ffd",
    "src/run_phase1_phase2.py": "064729a7f719c3c7374f38d03b427630d27a2c1dee48d1e19f6baa36559426cb",
    "src/export_review_samples.py": "76ec0fff908b36a4777b1097a41aa37c1ba4a3509ca57c76143a1b4cd1f5bd59",
    "src/prepare_inputs.py": "5795e5972ba89fc4e6ce5f84806eeeb291e0e1331529b59115ff7f86484cf36f",
    "docs/phase-0-data-audit.md": "95bb3ab6c22ecb7ae356bbe03bafdc4bb8ea69bc7cf88942d1b01a927434043f",
    "docs/phase-2-methodology.md": "afbc3870f91b21a6bec592179e63597585dfbc1b2ca27b3a2fbf6060b24fee18",
    "docs/phase-2-review.md": "510f0281bf975f406c72ce1797aadcbfb7eb9baa089cab9b2c7fbbeaa67b8950",
}


class TempPaths:
    """Runtime paths shim pointing outputs at a temp directory, inputs read-only."""

    def __init__(self, root: str | Path, base: common.RuntimePaths):
        self.root = Path(root)
        self._base = base
        self.shared_root = base.shared_root
        self.data_pipeline_root = base.data_pipeline_root
        self.project_root = self.root

    @property
    def tables_dir(self) -> Path:
        return self._base.tables_dir

    @property
    def inputs_dir(self) -> Path:
        return self._base.inputs_dir

    @property
    def historical_boundaries_dir(self) -> Path:
        return self._base.historical_boundaries_dir

    @property
    def farms_root(self) -> Path:
        return self._base.farms_root

    @property
    def reports_dir(self) -> Path:
        return self.root / "reports"


@unittest.skipUnless(
    OUTPUTS_AVAILABLE,
    f"Phase 1/2 runtime outputs not built at {PATHS.tables_dir}",
)
class Phase3DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = dd.load_phase2_tables(PATHS)
        cls.integrity = dd.verify_phase2_integrity(PATHS, cls.tables)
        cls.plotly_assets = build_dashboard.ensure_plotly_assets(PATHS)
        cls.geometry = dg.load_canonical_geometries(
            PATHS, cls.tables["crop_history_managed.csv"]
        )
        cls.all_build = build_dashboard.build_dashboard(
            PATHS,
            "all",
            tables=cls.tables,
            geometry=cls.geometry,
            integrity=cls.integrity,
            plotly_assets=cls.plotly_assets,
            write=False,
        )
        cls.all_payload = cls.all_build["payload"]

        # Temp runtime for generation/determinism/package tests.
        cls._tmp = tempfile.TemporaryDirectory()
        cls.temp_paths = TempPaths(cls._tmp.name, PATHS)
        temp_plotly = Path(cls._tmp.name) / "inputs" / "plotly"
        temp_plotly.mkdir(parents=True, exist_ok=True)
        plotly_source = PATHS.project_root / "inputs" / "plotly"
        for name in (
            build_dashboard.PLOTLY_JS_FILENAME,
            build_dashboard.PLOTLY_LICENSE_FILENAME,
        ):
            shutil.copy2(plotly_source / name, temp_plotly / name)
        temp_reports = Path(cls._tmp.name) / "reports"
        temp_reports.mkdir(parents=True, exist_ok=True)
        for name in (
            "table_manifest.json",
            "phase1_phase2_run_summary.json",
            "monthly_climate_manifest.json",
        ):
            source = PATHS.reports_dir / name
            if source.is_file():
                shutil.copy2(source, temp_reports / name)
        # Copy the approved additive weather overlay into the temp runtime so
        # deterministic rebuilds use the same read-only inputs as PATHS.
        overlay_source = PATHS.project_root / "derived" / "weather_refresh"
        if overlay_source.is_dir():
            overlay_target = Path(cls._tmp.name) / "derived" / "weather_refresh"
            overlay_target.mkdir(parents=True, exist_ok=True)
            for name in ("weather_daily_overlay.csv", "manifest.json"):
                source = overlay_source / name
                if source.is_file():
                    shutil.copy2(source, overlay_target / name)
        cls.all_results = build_dashboard.build_all_views(cls.temp_paths)
        cls.addClassCleanup(cls._tmp.cleanup)

    # ------------------------------------------------------------------
    # Input integrity and payload fidelity
    # ------------------------------------------------------------------
    def test_input_integrity_and_manifest(self):
        self.assertEqual(len(self.integrity["tables"]), 25)
        manifest = json.loads(
            (PATHS.reports_dir / "table_manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["data_pipeline_access"], "read_only")
        self.assertEqual(
            self.integrity["manifest_sha256"],
            common.sha256_file(PATHS.reports_dir / "table_manifest.json"),
        )
        for name, entry in self.integrity["tables"].items():
            self.assertEqual(entry["rows"], len(self.tables[name]))
            self.assertEqual(
                entry["sha256"], common.sha256_file(PATHS.tables_dir / name)
            )
        self.assertEqual(self.integrity["run_summary"].get("data_pipeline_access"), "read_only")

    def test_payload_fidelity_to_validated_phase2_tables(self):
        self.assertEqual(self.all_payload["meta"]["schema_version"], "phase3-dashboard-payload-v2")
        self.assertEqual(self.all_payload["meta"]["farm_scope"], "all")
        summary = self.all_payload["cohort_summary"]
        self.assertEqual(summary["total_cohorts"], 117)
        self.assertEqual(summary["farm_year_crop_combinations"], 39)
        self.assertEqual(summary["das_band_rows"], 447)
        self.assertEqual(summary["sown_crop_field_years"], 149)
        self.assertEqual(summary["eligible_count"], 4)
        self.assertEqual(summary["qualified_count"], 0)
        self.assertEqual(summary["descriptive_only_count"], 113)
        self.assertEqual(summary["pairwise_comparison_eligible_count"], 0)
        self.assertEqual(
            sorted(summary["sparse_crops"]), ["Barley", "Faba Bean", "Narrow Leaf Lupin"]
        )

        # Every validated band-summary row is represented once across cohorts,
        # with N/n/status/coverage counts reconciled to the runtime CSV.
        cohorts = self.all_payload["cohorts"]
        self.assertEqual(sum(c["N"] for c in cohorts), 447)
        self.assertEqual(sum(c["n_computed"] for c in cohorts), 388)
        self.assertEqual(sum(c["n_insufficient_observations"] for c in cohorts), 55)
        self.assertEqual(sum(c["n_no_observations"] for c in cohorts), 4)
        band_csv = self.tables["hvvi_das_band_summary.csv"]
        self.assertEqual(len(band_csv), 447)
        self.assertEqual(int((band_csv["hvvi_status"] == "computed").sum()), 388)

        # Worked example fidelity.
        k = next(c for c in cohorts if c["key"] == "kanoona|2023|Canola|0-59")
        self.assertEqual((k["N"], k["n_computed"], k["coverage_pct"]), (10, 9, 90.0))
        self.assertEqual(k["data_status"], "descriptive_only")
        self.assertEqual(
            k["cohort_status_badge"],
            "Cohort status: Descriptive only — not eligible for cohort comparison "
            "(fewer than 10 computed records)",
        )
        self.assertEqual(k["missing_records_count"], 1)
        far = k["missing_records"][0]
        self.assertEqual(far["paddock"], "Far Manning")
        self.assertEqual(far["missing_reason"], "insufficient observations (2 of 3 required)")
        self.assertTrue(far["retained_in_coverage"])
        self.assertIn("not zero-filled", far["missing_message"])
        self.assertIn("Numeric comparison is unavailable", far["missing_message"])
        far_row = next(p for p in k["paddocks"] if p["paddock"] == "Far Manning")
        self.assertFalse(far_row["is_computed"])
        self.assertIsNone(far_row["hvvi_median_spatial_cv_pct"])
        self.assertEqual(far_row["neutral_order"], [p["paddock"] for p in k["paddocks"]].index("Far Manning") + 1)
        # Paddock order is neutral alphabetical, not HVVI sorted.
        names = [p["paddock"] for p in k["paddocks"]]
        self.assertEqual(names, sorted(names, key=str.casefold))

        # Primary metrics match runtime CSV values exactly for computed rows.
        computed_sample = next(p for p in k["paddocks"] if p["is_computed"])
        csv_row = band_csv[
            (band_csv["farm_slug"] == "kanoona")
            & (band_csv["year"] == 2023)
            & (band_csv["crop_history"] == "Canola")
            & (band_csv["das_band"] == "0-59")
            & (band_csv["paddock"] == computed_sample["paddock"])
        ].iloc[0]
        self.assertAlmostEqual(
            computed_sample["hvvi_median_spatial_cv_pct"],
            float(csv_row["hvvi_median_spatial_cv_pct"]),
            places=10,
        )

        # Validated Phase 2 metadata tables are carried through unchanged.
        veg = self.all_payload["vegetation"]
        self.assertEqual(len(veg["hvvi_das_band_summary"]), 447)
        self.assertEqual(len(veg["ndvi_coverage"]), 164)
        self.assertEqual(len(veg["ndvi_acquisitions"]), 2611)
        self.assertEqual(len(veg["pasture_established_summary"]), 10)
        self.assertEqual(len(veg["pasture_scope"]), 15)
        self.assertEqual(len(self.all_payload["environment"]["climate"]), 60)
        self.assertEqual(len(self.all_payload["environment"]["soil_field_context"]), 33)
        self.assertEqual(len(self.all_payload["environment"]["terrain_field_context"]), 33)
        self.assertEqual(len(self.all_payload["relationships"]["by_crop_descriptive"]), 15)
        self.assertEqual(len(self.all_payload["relationships"]["environment_associations"]), 24)

    # ------------------------------------------------------------------
    # Cohort eligibility and peer matching
    # ------------------------------------------------------------------
    def test_cohort_eligibility_thresholds_and_sparse_suppression(self):
        sparse = {"Barley": 7, "Faba Bean": 3, "Narrow Leaf Lupin": 7}
        cases = [
            # (n_computed, N, crop, expected_status)
            (10, 10, "Wheat", "eligible"),
            (16, 20, "Wheat", "eligible"),  # exactly 80%
            (14, 20, "Wheat", "qualified"),  # 70% inclusive
            (15, 20, "Wheat", "qualified"),  # 75%
            (18, 22, "Wheat", "eligible"),  # 81.8%
            (9, 10, "Wheat", "descriptive_only"),  # fewer than 10 computed
            (12, 20, "Wheat", "descriptive_only"),  # 60% < 70%
            (0, 0, "Wheat", "descriptive_only"),
            (10, 10, "Barley", "descriptive_only"),  # sparse crop suppression
            (20, 20, "Barley", "descriptive_only"),  # sparse crop overrides full coverage
        ]
        for n_computed, n_total, crop, expected in cases:
            with self.subTest(n_computed=n_computed, n_total=n_total, crop=crop):
                result = dd.classify_cohort(n_computed, n_total, crop, sparse)
                self.assertEqual(result["data_status"], expected)
                if expected == "descriptive_only":
                    self.assertTrue(result["reason_labels"])
                    self.assertIn(
                        "Cohort status: Descriptive only — not eligible for cohort comparison",
                        result["cohort_status_badge"],
                    )
                elif expected == "qualified":
                    self.assertIn("coverage caution", result["data_line"])
                else:
                    self.assertEqual(result["cohort_status_badge"], "Cohort status: Data eligible — Eligible")
        self.assertEqual(
            dd.sparse_crops_from_history(self.tables["crop_history_managed.csv"]),
            {"Barley": 7, "Faba Bean": 3, "Narrow Leaf Lupin": 7},
        )

    def test_peer_matching_scope_and_no_synthetic_peers(self):
        def cohort(key, farm="kanoona", status="eligible", **overrides):
            base = {
                "key": key,
                "farm_slug": farm,
                "year": 2024,
                "crop_history": "Wheat",
                "das_band": "0-59",
                "domain": "sown_crop",
                "comparison_metric": "spatial_cv_median_pct",
                "cohort_scope": "farm_year_crop_das_band",
                "data_status": status,
            }
            base.update(overrides)
            return base

        base = cohort("kanoona|2024|Wheat|0-59")
        all_cohorts = [
            base,
            cohort("brentwood|2024|Wheat|0-59", farm="brentwood", status="eligible"),
            cohort("rio|2024|Wheat|0-59", farm="rio", status="qualified"),
            cohort("kanoona|2024|Wheat|0-59", farm="brentwood", status="descriptive_only"),
            cohort("kanoona|2024|Wheat|60-119", farm="brentwood", das_band="60-119"),
            cohort("kanoona|2024|Barley|0-59", farm="brentwood", crop_history="Barley"),
            cohort("kanoona|2024|Wheat|0-59", farm="brentwood", domain="established_pasture"),
            cohort("kanoona|2024|Wheat|0-59", farm="brentwood", cohort_scope="pooled_multi_season"),
            cohort("kanoona|2024|Wheat|0-59", farm="brentwood", comparison_metric="other_metric"),
        ]
        peers = dd.find_peer_cohorts(base, all_cohorts)
        self.assertEqual([p["farm_slug"] for p in peers], ["brentwood", "rio"])
        self.assertTrue(all(p["data_status"] in {"eligible", "qualified"} for p in peers))

        # Actual payload: four Eligible cohorts, zero pairwise-comparison-eligible.
        eligible = [c for c in self.all_payload["cohorts"] if c["data_status"] == "eligible"]
        self.assertEqual(len(eligible), 4)
        for c in eligible:
            self.assertEqual(c["comparison_status"], "unavailable_no_eligible_peer")
            self.assertEqual(c["comparison_badge"], "Comparison status: Comparison unavailable — no eligible peer")
            self.assertFalse(c["comparison_available"])
            self.assertEqual(c["comparison_peer_count"], 0)
            self.assertEqual(c["comparison_peers"], [])
        # Descriptive-only cohorts keep separate comparison status and paddock exploration.
        desc = next(c for c in self.all_payload["cohorts"] if c["key"] == "kanoona|2023|Canola|0-59")
        self.assertEqual(desc["comparison_status"], "unavailable_descriptive_only")
        self.assertEqual(
            desc["comparison_badge"],
            "Comparison status: Comparison unavailable — descriptive-only cohort",
        )
        self.assertTrue(desc["exploration_available"])
        self.assertEqual(desc["n_computed"], 9)

    # ------------------------------------------------------------------
    # Farm-specific generation, determinism and geometry
    # ------------------------------------------------------------------
    def test_farm_specific_generation_determinism_and_package(self):
        self.assertEqual(
            [r["farm_scope"] for r in self.all_results],
            ["all", *common.FARM_SLUGS],
        )
        for result in self.all_results:
            scope = result["farm_scope"]
            html_path = result["html_path"]
            report_path = result["report_path"]
            provenance_path = result["provenance_path"]
            self.assertTrue(html_path.is_file())
            self.assertTrue(report_path.is_file())
            self.assertTrue(provenance_path.is_file())
            self.assertEqual(html_path.name, f"row_crop_intelligence_dashboard_{scope}.html")
            report = result["report"]
            self.assertEqual(report["status"], "built")
            self.assertTrue(report["deterministic"])
            self.assertFalse(report["wall_clock_timestamp_embedded"])
            self.assertEqual(
                report["html_sha256"],
                hashlib.sha256(html_path.read_bytes()).hexdigest(),
            )
            self.assertEqual(report["phase2_tables_verified"], 25)
            gate = report["rendered_visual_accessibility_gate"]
            self.assertEqual(
                gate["status"],
                "manual_visual_accepted_accessibility_not_assessed",
            )
            self.assertEqual(gate["manual_rendered_visual_review"], "accepted_2026-12-22")
            self.assertEqual(
                gate["automated_browser_regression"],
                "completed_subject_to_final_verification",
            )
            self.assertEqual(
                gate["comprehensive_human_accessibility_assessment"], "not_performed"
            )
            self.assertEqual(gate["formal_wcag_certification"], "not_claimed")
            self.assertFalse(gate["combined_visual_accessibility_gate_fully_passed"])
            # Generated file lives outside the skill tree (in temp runtime here).
            self.assertNotIn(str(SKILL_ROOT), str(html_path))

            payload = result["payload"]
            self.assertEqual(payload["meta"]["farm_scope"], scope)
            scoped_slugs = {
                c["farm_slug"] for c in payload["cohorts"]
            } | {
                r["farm_slug"] for r in payload["history"]["managed_field_years"]
            } | {
                f["farm_slug"] for f in payload["geometry"]["features"].values()
            }
            if scope == "all":
                self.assertEqual(scoped_slugs, set(common.FARM_SLUGS))
                self.assertEqual(len(payload["overview"]["farm_profiles"]), 6)
                self.assertEqual(len(payload["history"]["managed_field_years"]), 164)
                self.assertEqual(len(payload["cohorts"]), 117)
            else:
                self.assertEqual(scoped_slugs, {scope})
                self.assertEqual(len(payload["overview"]["farm_profiles"]), 1)
                self.assertEqual(payload["overview"]["farm_profiles"][0]["farm_slug"], scope)
                self.assertTrue(all(c["farm_slug"] == scope for c in payload["cohorts"]))
                self.assertEqual(
                    payload["overview"]["season_area_by_crop_year_scope"],
                    "aggregated_from_crop_history_managed_rows_for_farm",
                )
                self.assertTrue(
                    all(
                        r["farm_slug"] == scope
                        for r in payload["relationships"]["environment_dataset"]
                    )
                )
        # Kanoona-specific pasture and field counts.
        kanoona = next(r for r in self.all_results if r["farm_scope"] == "kanoona")
        kp = kanoona["payload"]
        self.assertEqual(len(kp["history"]["managed_field_years"]), 89)
        self.assertEqual(kp["overview"]["farm_profiles"][0]["sown_crop_field_years"], 74)
        self.assertEqual(kp["overview"]["farm_profiles"][0]["established_pasture_field_years"], 10)
        self.assertEqual(kp["overview"]["farm_profiles"][0]["sown_pasture_field_years"], 5)
        self.assertEqual(len(kp["vegetation"]["pasture_established_summary"]), 10)
        self.assertEqual(len(kp["vegetation"]["pasture_scope"]), 15)
        brentwood = next(r for r in self.all_results if r["farm_scope"] == "brentwood")
        self.assertEqual(len(brentwood["payload"]["vegetation"]["pasture_scope"]), 0)

        # Determinism: repeat build yields identical bytes/report hashes.
        repeat = build_dashboard.build_dashboard(
            PATHS,
            "all",
            tables=self.tables,
            geometry=self.geometry,
            integrity=self.integrity,
            plotly_assets=self.plotly_assets,
            write=False,
        )
        self.assertEqual(repeat["html"], self.all_build["html"])
        self.assertEqual(
            repeat["html"].encode("utf-8"),
            self.all_results[0]["html_path"].read_bytes(),
        )
        self.assertEqual(
            repeat["report"]["payload_fingerprint_sha256"],
            self.all_results[0]["report"]["payload_fingerprint_sha256"],
        )
        # Combined build manifest written.
        manifest_path = self.temp_paths.reports_dir / "dashboard_build_report_all_views.json"
        self.assertTrue(manifest_path.is_file())
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["views"]), 7)
        self.assertEqual(manifest["plotly"]["version"], build_dashboard.PLOTLY_VERSION)

        # Portable submission package export.
        package_dir = build_dashboard.export_submission_package(self.temp_paths, self.all_results)
        self.assertTrue((package_dir / "README.md").is_file())
        self.assertTrue((package_dir / "SUPPLEMENTARY_DASHBOARD_INFORMATION.md").is_file())
        self.assertTrue((package_dir / "AI_USAGE.md").is_file())
        self.assertTrue((package_dir / "build_report.json").is_file())
        self.assertTrue((package_dir / "provenance.json").is_file())
        self.assertTrue((package_dir / build_dashboard.PLOTLY_LICENSE_FILENAME).is_file())
        self.assertTrue((package_dir / "plotly-3.3.1.SHA256SUMS.txt").is_file())
        for result in self.all_results:
            self.assertTrue((package_dir / result["html_path"].name).is_file())
        package_report = json.loads((package_dir / "build_report.json").read_text(encoding="utf-8"))
        self.assertEqual(len(package_report["views"]), 7)
        self.assertEqual(
            package_report["primary_entry_point"],
            "row_crop_intelligence_dashboard_all.html",
        )
        self.assertIn(
            "SUPPLEMENTARY_DASHBOARD_INFORMATION.md", package_report["package_contents"]
        )
        self.assertTrue(package_report["no_raw_reproduction_data_included"])
        package_readme = (package_dir / "README.md").read_text(encoding="utf-8")
        normalized_package_readme = " ".join(package_readme.split())
        self.assertIn("Primary entry point", package_readme)
        self.assertIn("row_crop_intelligence_dashboard_all.html", package_readme)
        self.assertIn("SUPPLEMENTARY_DASHBOARD_INFORMATION.md", package_readme)
        self.assertIn("22 December 2026", package_readme)
        self.assertIn(
            "comprehensive human accessibility assessment has not been performed",
            normalized_package_readme,
        )
        self.assertEqual(
            package_report["plotly"]["js_sha256"], build_dashboard.PLOTLY_JS_SHA256
        )
        self.assertEqual(
            package_report["plotly"]["license_sha256"],
            build_dashboard.PLOTLY_LICENSE_SHA256,
        )
        # No raw CSV/GeoJSON/Shapefile production datasets copied into package.
        for item in package_dir.iterdir():
            self.assertNotIn(item.suffix.lower(), {".csv", ".geojson", ".shp", ".dbf", ".tif"})

    def test_geometry_contract_local_metres_display_only(self):
        geo = self.geometry
        self.assertEqual(geo["source_crs"], "EPSG:3577")
        self.assertEqual(
            geo["display_coordinate_system"], "local_metres_offset_from_farm_bbox_centre"
        )
        self.assertEqual(geo["feature_count"], 164)
        self.assertEqual(len(geo["features"]), 164)
        history = self.tables["crop_history_managed.csv"]
        self.assertEqual(len(history), 164)

        def ring_area(ring):
            total = 0.0
            for i in range(len(ring) - 1):
                x1, y1 = ring[i]
                x2, y2 = ring[i + 1]
                total += x1 * y2 - x2 * y1
            return abs(total) / 2.0 / 10000.0

        max_rel_error = 0.0
        for row in history.itertuples(index=False):
            key = f"{row.farm_slug}|{int(row.year)}|{row.unit_key}"
            self.assertIn(key, geo["features"])
            feature = geo["features"][key]
            self.assertEqual(feature["farm_slug"], row.farm_slug)
            self.assertEqual(feature["paddock"], row.paddock)
            self.assertTrue(feature["polygons"])
            for polygon in feature["polygons"]:
                self.assertGreaterEqual(len(polygon), 1)
                self.assertGreaterEqual(len(polygon[0]), 4)
                for x, y in polygon[0]:
                    self.assertLess(abs(x), 200000)
                    self.assertLess(abs(y), 200000)
            area = sum(
                ring_area(poly[0]) - sum(ring_area(r) for r in poly[1:])
                for poly in feature["polygons"]
            )
            rel = abs(area - float(row.area_ha)) / float(row.area_ha)
            max_rel_error = max(max_rel_error, rel)
        self.assertLess(max_rel_error, 0.001)
        kanoona_features = [
            f for f in geo["features"].values() if f["farm_slug"] == "kanoona"
        ]
        self.assertEqual(len(kanoona_features), 89)
        self.assertEqual(
            len(
                next(r for r in self.all_results if r["farm_scope"] == "kanoona")[
                    "payload"
                ]["geometry"]["features"]
            ),
            89,
        )

    # ------------------------------------------------------------------
    # Missingness/coverage and pasture separation
    # ------------------------------------------------------------------
    def test_missingness_and_pasture_separation(self):
        cohorts = self.all_payload["cohorts"]
        self.assertEqual(sum(c["N"] for c in cohorts), 447)
        self.assertEqual(sum(c["n_computed"] for c in cohorts), 388)
        self.assertEqual(sum(c["n_insufficient_observations"] for c in cohorts), 55)
        self.assertEqual(sum(c["n_no_observations"] for c in cohorts), 4)
        metric_columns = (
            "hvvi_median_spatial_cv_pct",
            "hvvi_q1_spatial_cv_pct",
            "hvvi_q3_spatial_cv_pct",
            "hvvi_iqr_spatial_cv_pct",
            "hvvi_mean_spatial_cv_pct",
            "hvvi_sd_spatial_cv_pct",
            "hvvi_min_spatial_cv_pct",
            "hvvi_max_spatial_cv_pct",
        )
        for cohort in cohorts:
            paddocks = cohort["paddocks"]
            self.assertEqual(len(paddocks), cohort["N"])
            computed = [p for p in paddocks if p["is_computed"]]
            missing = [p for p in paddocks if not p["is_computed"]]
            self.assertEqual(len(computed), cohort["n_computed"])
            self.assertEqual(len(missing), cohort["missing_records_count"])
            self.assertEqual(len(cohort["missing_records"]), len(missing))
            for p in missing:
                self.assertEqual(p["hvvi_status"] in {"insufficient_observations", "no_observations"}, True)
                self.assertTrue(p["retained_in_coverage"])
                for col in metric_columns:
                    self.assertIsNone(p[col], f"non-computed {col} must be null, not zero-filled")
                self.assertTrue(p["missing_reason"])
            if missing:
                self.assertTrue(cohort["missingness_message"])
                self.assertIn("not zero-filled", cohort["missingness_message"])
            if cohort["n_computed"] < cohort["N"]:
                self.assertTrue(cohort["missingness_warning"])
                self.assertIn("not zero-filled", cohort["missingness_warning"])

        # 2026 calendar-year climate rows flagged incomplete; no anomaly/percentile claim.
        incomplete = [
            r for r in self.all_payload["environment"]["climate"] if not r["period_complete"]
        ]
        self.assertEqual(len(incomplete), 6)
        self.assertTrue(
            all(r["year"] == 2026 and r["period"] == "calendar_year" for r in incomplete)
        )
        self.assertTrue(all(r["observed_days"] == 354 for r in incomplete))
        for row in self.all_payload["environment"]["climate"]:
            self.assertFalse(row["long_term_baseline_available"])
            self.assertFalse(row["anomaly_calculated"])
            self.assertFalse(row["rain_percentile_calculated"])
            self.assertTrue(row["weather_overlay_applied"])
            self.assertEqual(row["weather_overlay_refresh_id"], "20261221")
            self.assertEqual(row["common_reporting_cutoff"], "2026-12-20")
            self.assertEqual(row["history_preserved_through"], "2026-11-30")
            self.assertTrue(row["coverage_equal_across_farms"])
            self.assertEqual(row["input_weather_date_max"], "2026-12-20")
            self.assertIn("quarantined and not applied", row["limitations"])
            self.assertIn("source-code flags on new dates", row["limitations"])
        for row in incomplete:
            self.assertIn("354 of 365", row["limitations"])
            self.assertIn("2026-12-20", row["limitations"])

        # Soil/terrain limitations preserved.
        for row in self.all_payload["environment"]["soil_field_context"]:
            self.assertFalse(row["decision_grade"])
            self.assertTrue(row["not_ansis_site_profiles"])
        for row in self.all_payload["environment"]["terrain_field_context"]:
            self.assertFalse(row["decision_grade"])
            self.assertEqual(row["terrain_surface_type"], "DSM")
            self.assertTrue(row["terrain_dsm_fallback"])

        # Pasture: excluded from crop DAS HVVI, separate calendar-window context, no monthly HVVI.
        scope_rows = self.all_payload["vegetation"]["pasture_scope"]
        self.assertEqual(len(scope_rows), 15)
        established_scope = [r for r in scope_rows if r["pasture_class"] == "established_pasture"]
        sown_scope = [r for r in scope_rows if r["pasture_class"] == "sown_pasture"]
        self.assertEqual(len(established_scope), 10)
        self.assertEqual(len(sown_scope), 5)
        for row in scope_rows:
            self.assertFalse(row["das_hvvi_applied"])
            self.assertFalse(row["monthly_hvvi_applied"])
            self.assertFalse(row["comparable_to_crop_das_hvvi"])
            self.assertFalse(row["ranked_with_crop_das_hvvi"])
        for row in established_scope:
            self.assertTrue(row["calendar_hvvi_applied"])
            self.assertEqual(row["calendar_hvvi_window"], "apr_nov")
        for row in sown_scope:
            self.assertFalse(row["calendar_hvvi_applied"])
            self.assertFalse(row["monthly_hvvi_enabled"])
        est_summary = self.all_payload["vegetation"]["pasture_established_summary"]
        self.assertEqual(len(est_summary), 10)
        self.assertEqual(sum(int(r["n_hvvi_observations"]) for r in est_summary), 152)
        for row in est_summary:
            self.assertFalse(row["comparable_to_crop_das_hvvi"])
            self.assertFalse(row["ranked_with_crop_das_hvvi"])
            self.assertEqual(row["calendar_window_start"][5:], "04-01")
            self.assertEqual(row["calendar_window_end"][5:], "11-30")
        est_obs = self.all_payload["vegetation"]["pasture_established_observations"]
        self.assertEqual(len(est_obs), 152)
        for row in est_obs:
            self.assertFalse(row["comparable_to_crop_das_hvvi"])
            self.assertEqual(row["calendar_window_start"][5:], "04-01")
            self.assertEqual(row["calendar_window_end"][5:], "11-30")

    # ------------------------------------------------------------------
    # Narrative and query restrictions
    # ------------------------------------------------------------------
    def test_narratives_and_queries_are_deterministic_and_restricted(self):
        self.assertGreaterEqual(len(self.all_payload["narratives"]), 8)
        self.assertTrue(self.all_payload["narrative_policy"]["deterministic"])
        self.assertTrue(self.all_payload["narrative_policy"]["evidence_linked"])
        self.assertFalse(self.all_payload["narrative_policy"]["live_llm_or_api_used"])
        self.assertIn("No live LLM", self.all_payload["meta"]["narrative_query_policy"])
        self.assertIn("deterministic", self.all_payload["meta"]["narrative_query_policy"].lower())
        for narrative in self.all_payload["narratives"]:
            self.assertTrue(narrative["id"])
            self.assertTrue(narrative["section"])
            self.assertTrue(narrative["text"])
            self.assertTrue(narrative["evidence"])
            for evidence in narrative["evidence"]:
                self.assertIn(evidence["table"], REQUIRED_TABLES)
            self.assertEqual(dn.find_prohibited_claims(narrative["text"]), [])

        # All-farm builds embed per-farm narrative sets for the active farm
        # scope; each set matches the standalone scoped farm payload and stays
        # deterministic, evidence-linked and free of prohibited claims.
        by_scope = self.all_payload.get("narratives_by_scope")
        self.assertIsInstance(by_scope, dict)
        self.assertEqual(sorted(by_scope), sorted(common.FARM_SLUGS))
        scoped_by_slug = {
            result["farm_scope"]: result["payload"] for result in self.all_results
        }
        for slug, narratives in by_scope.items():
            scoped_payload = scoped_by_slug[slug]
            self.assertNotIn("narratives_by_scope", scoped_payload)
            self.assertEqual(narratives, scoped_payload["narratives"])
            self.assertGreaterEqual(len(narratives), 1)
            for narrative in narratives:
                self.assertTrue(narrative["id"])
                self.assertTrue(narrative["text"])
                self.assertTrue(narrative["evidence"])
                self.assertEqual(dn.find_prohibited_claims(narrative["text"]), [])
                for evidence in narrative["evidence"]:
                    self.assertIn(evidence["table"], REQUIRED_TABLES)

        # Prohibited claim detector catches unsupported language but permits disclaimers.
        for bad in (
            "Paddock X is the best performer.",
            "This is a statistically significant result.",
            "Higher HVVI causes higher yield.",
            "We recommend changing the rotation.",
            "Top paddock benchmark.",
        ):
            self.assertTrue(dn.find_prohibited_claims(bad), bad)
        for allowed in (
            "HVVI is not a crop performance, soil health or quality score.",
            "Differences are descriptive and not statistically tested.",
            "Cohort comparisons, rankings and benchmarks are unavailable.",
            "No inferential tests, p-values, causal claims or prescriptions are supported.",
        ):
            self.assertEqual(dn.find_prohibited_claims(allowed), [], allowed)

        intents = {item["intent"] for item in dn.query_catalog()}
        self.assertEqual(
            intents,
            {
                "cohort_status",
                "paddock_records",
                "compare_paddocks",
                "climate_context",
                "pasture_scope",
                "thresholds_policy",
                "missingness",
            },
        )

        # Refreshed climate metadata is disclosed in the build-time climate narrative.
        climate_narrative = next(
            n for n in self.all_payload["narratives"] if n["id"] == "climate_context"
        )
        self.assertIn("354 of 365 days", climate_narrative["text"])
        self.assertIn("reported through 2026-12-20", climate_narrative["text"])
        self.assertIn(
            "Approved additive SILO refresh 20261221", climate_narrative["text"]
        )
        self.assertIn("preserved base history through 2026-11-30", climate_narrative["text"])
        self.assertIn("Historical revisions are quarantined and not applied.", climate_narrative["text"])

    # ------------------------------------------------------------------
    # Offline portability, assets and Phase 2/Assignment 3 preservation
    # ------------------------------------------------------------------
    def test_offline_portability_and_pinned_assets(self):
        html = self.all_build["html"]
        self.assertNotIn("__PAYLOAD_JSON__", html)
        self.assertNotIn("__PLOTLY_JS__", html)
        self.assertNotIn("__DASHBOARD_CSS__", html)
        self.assertNotIn("__DASHBOARD_CORE_JS__", html)
        self.assertNotIn("__DASHBOARD_APP_JS__", html)
        self.assertNotIn("__TITLE__", html)
        self.assertNotIn(str(PATHS.project_root), html)
        self.assertNotIn(str(PATHS.shared_root), html)
        # Our template/assets never reference a CDN or network URL.
        template_src = (SRC / "dashboard_assets" / "template.html").read_text(encoding="utf-8")
        self.assertNotIn("https://cdn.plot.ly", template_src)
        self.assertNotRegex(html, r"<script[^>]+src=")
        self.assertNotRegex(html, r"<link[^>]+href=")
        self.assertNotRegex(html, r"<img[^>]+src=")
        self.assertNotRegex(html, r"<iframe")
        self.assertNotIn("@import", html)
        self.assertNotIn("fonts.googleapis", html)
        self.assertNotIn("https://cdn.plot.ly/plotly-3.3.1", html)
        self.assertIn("plotly.js v3.3.1", html)
        self.assertIn("MIT License", html)
        self.assertIn('id="dashboard-payload"', html)
        for heading in (
            "Your farm at a glance",
            "Crop history",
            "Crop development",
            "Climate &amp; landscape",
            "Farm insights",
        ):
            self.assertIn(f">{heading}</h2>", html)
        for intro in (
            "Explore cropping history, seasonal conditions and paddock development.",
            "Explore how cropping has changed across seasons and paddocks.",
            "Follow vegetation development and explore variation within your paddocks.",
            "Explore the seasonal conditions and landscape characteristics of your farm.",
            "What your farm records reveal and what to investigate next.",
        ):
            self.assertIn(f'<p class="section-intro">{intro}</p>', html)
        self.assertNotRegex(html, r"<h2[^>]*>\s*[1-5]\.")
        self.assertNotIn("AI Farm Intelligence", html)
        self.assertNotIn("2026 calendar-year metrics are partial through 2026-11-30", html)
        self.assertIn("354 of 365", html)
        self.assertIn("reported through 2026-12-20", html)
        self.assertIn("Approved additive SILO refresh 20261221", html)
        self.assertIn("historical revisions are quarantined", html.lower())
        self.assertIn("source-code flags on new dates", html)
        self.assertIn("December rainfall · 1–20 December", html)
        self.assertIn("2026 year to date · 20 December 2026", html)
        self.assertIn(
            "HVVI measures variation in vegetation greenness within a paddock. "
            "Greater variability does not necessarily mean poorer crop health.",
            html,
        )
        # Farmer-facing palette, crop colours and solid-fill encoding rules.
        for token in (
            "#02163B",
            "#20346C",
            "#1FC287",
            "#DDF5EC",
            "#F4F7FB",
            "#FFFFFF",
            "#0B1B34",
            "#4A5B73",
            "#D9E2EC",
            "#F5B700",
            "#8A8AC4",
            "#B7C1CC",
            "#5794D0",
            "#167C80",
            "#EF8275",
            "#B08968",
        ):
            self.assertIn(token.lower(), html.lower(), token)
        app_js_text = (SRC / "dashboard_assets" / "dashboard_app.js").read_text(encoding="utf-8")
        self.assertNotIn("repeating-linear-gradient", html)
        self.assertNotIn("fillpattern", app_js_text.lower())
        # Payload embedded as valid JSON with escaped HTML-sensitive characters.
        match = re.search(
            r'<script type="application/json" id="dashboard-payload">(.*?)</script>',
            html,
            flags=re.S,
        )
        self.assertIsNotNone(match)
        embedded = json.loads(match.group(1))
        self.assertEqual(embedded["meta"]["schema_version"], "phase3-dashboard-payload-v2")
        self.assertEqual(embedded["meta"]["stage"], "4B")
        self.assertEqual(len(embedded["cohorts"]), 117)
        # Stage 4A palette ramps and farm identity colours are embedded as data.
        palette = embedded["palette"]
        self.assertEqual(
            palette["hvvi_ramp"],
            ["#DCEAF5", "#B8D8E9", "#8AB5D1", "#578EB6", "#2473A8", "#20346C", "#02163B"],
        )
        self.assertEqual(
            palette["soil_ramp"], ["#EEE0CB", "#DCC3A5", "#C4A17D", "#A6805F", "#8D6346"]
        )
        self.assertEqual(
            palette["farm_identity"],
            {
                "brentwood": "#315A96",
                "caroleese": "#168A83",
                "kanoona": "#D47732",
                "rio": "#8664A8",
                "tullokan": "#B74F75",
                "woodlands": "#657F39",
            },
        )
        self.assertEqual(palette["accumulated_heat"], "#8A8AC4")
        self.assertEqual(palette["ui"]["rainfall"], "#5794D0")
        self.assertEqual(palette["ui"]["temperature"], "#EF8275")
        self.assertEqual(palette["ui"]["vegetation"], "#167C80")
        # No external network APIs in our CSS/HTML/JS assets.
        css = (SRC / "dashboard_assets" / "dashboard.css").read_text(encoding="utf-8")
        template = (SRC / "dashboard_assets" / "template.html").read_text(encoding="utf-8")
        core_js = (SRC / "dashboard_assets" / "dashboard_core.js").read_text(encoding="utf-8")
        app_js = (SRC / "dashboard_assets" / "dashboard_app.js").read_text(encoding="utf-8")
        self.assertNotIn("@import", css)
        self.assertNotIn("url(", css)
        self.assertNotIn("http://", css)
        self.assertNotIn("https://", css)
        self.assertNotIn("http://", template)
        self.assertNotIn("https://", template)
        for js in (core_js, app_js):
            for forbidden in ("fetch(", "XMLHttpRequest", "WebSocket", "sendBeacon", "http://", "https://"):
                self.assertNotIn(forbidden, js)

        # Plotly asset provenance is pinned to official release + SHA-256 + MIT licence.
        self.assertEqual(build_dashboard.PLOTLY_VERSION, "3.3.1")
        self.assertEqual(
            common.sha256_file(self.plotly_assets["js_path"]),
            build_dashboard.PLOTLY_JS_SHA256,
        )
        self.assertEqual(
            common.sha256_file(self.plotly_assets["license_path"]),
            build_dashboard.PLOTLY_LICENSE_SHA256,
        )
        self.assertEqual(self.plotly_assets["license"], "MIT")
        self.assertIn("plotly.js v3.3.1", self.plotly_assets["js_text"][:400])
        # Build-time network downloader is guarded by pinned hash verification.
        source = (SRC / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn(build_dashboard.PLOTLY_JS_SHA256, source)
        self.assertIn(build_dashboard.PLOTLY_LICENSE_SHA256, source)
        self.assertIn("actual != expected_sha256", source)

    # ------------------------------------------------------------------
    # Stage 3D/3E presentation payload, monthly climate, soil, insights
    # ------------------------------------------------------------------
    def test_stage3d_monthly_climate_partial_labels_and_limitations(self):
        self.assertEqual(self.all_payload["meta"]["stage"], "4B")
        monthly = self.all_payload["environment"]["monthly_climate"]
        self.assertEqual(len(monthly), 360)
        self.assertEqual(len({r["farm_slug"] for r in monthly}), 6)
        complete = [r for r in monthly if r["completeness_status"] == "complete_calendar_month"]
        partial = [r for r in monthly if r["completeness_status"] != "complete_calendar_month"]
        self.assertEqual(len(complete), 354)
        self.assertEqual(len(partial), 6)
        self.assertEqual({r["month_key"] for r in partial}, {"2026-12"})
        for row in partial:
            self.assertEqual(row["completeness_status"], "partial_month_complete_to_cutoff")
            self.assertFalse(row["calendar_month_complete"])
            self.assertTrue(row["partial_month_to_cutoff"])
            self.assertTrue(row["complete_to_cutoff"])
            self.assertEqual(row["month_start"], "2026-12-01")
            self.assertEqual(row["month_end_calendar"], "2026-12-31")
            self.assertEqual(row["period_end_effective"], "2026-12-20")
            self.assertEqual(row["expected_days_calendar"], 31)
            self.assertEqual(row["expected_days_to_cutoff"], 20)
            self.assertEqual(row["observed_days"], 20)
            self.assertEqual(row["rain_total_scope"], "partial_to_cutoff_complete")
            self.assertFalse(row["rain_total_is_complete_month_total"])
            self.assertEqual(row["rainfall_reporting_label"], "December rainfall · 1–20 December")
            self.assertEqual(
                row["year_to_date_reporting_label"], "2026 year to date · 20 December 2026"
            )
            self.assertEqual(row["common_reporting_cutoff"], "2026-12-20")
            self.assertEqual(row["history_preserved_through"], "2026-11-30")
            self.assertEqual(row["weather_overlay_refresh_id"], "20261221")
            self.assertTrue(row["weather_overlay_applied"])
        prov = self.all_payload["environment"]["monthly_climate_provenance"]
        self.assertEqual(prov["table"]["rows"], 360)
        self.assertEqual(prov["table"]["columns"], 125)
        self.assertEqual(
            prov["table"]["sha256"],
            "51a405f04d7fd45507c318b8e40eb23804e167a39d20dba74c7b3ff60d4869e2",
        )
        self.assertEqual(
            prov["content_sha256"],
            "e694c490b2dfdc20add9df6e75f6e7075928d22f2990e3b557f814d5b36e0b3f",
        )
        self.assertEqual(
            prov["partial_labels"],
            {
                "december_2026_rainfall": "December rainfall · 1–20 December",
                "year_to_date_2026": "2026 year to date · 20 December 2026",
            },
        )
        self.assertTrue(prov["validation"]["validation_passed"])
        quarantine = prov["quarantine_preservation"]
        self.assertFalse(quarantine["historical_revisions_applied"])
        self.assertFalse(quarantine["historical_dates_contaminated_into_monthly"])
        self.assertEqual(quarantine["recomputed_value_changes"], 718)
        self.assertEqual(quarantine["recomputed_source_code_changes"], 0)
        self.assertEqual(quarantine["affected_date_count"], 151)
        # Climate limitation HTML derives monthly metadata from payload
        # (never hardcoded stale dates), keeps legacy refresh/quarantine copy.
        limitations = dh._climate_limitations_html(self.all_payload)
        self.assertIn(
            "Validated monthly farm-level climate context covers 6 farm(s) and 360 "
            "farm-month rows (354 complete calendar months, 6 partial period(s) "
            "complete to the common reporting cutoff 2026-12-20).",
            limitations,
        )
        self.assertIn("“December rainfall · 1–20 December”", limitations)
        self.assertIn("“2026 year to date · 20 December 2026”", limitations)
        self.assertIn("never presented as complete monthly totals", limitations)
        self.assertIn("after the common reporting cutoff are not treated as missing", limitations)

    def test_stage4b_daily_weather_payload_thresholds_and_build_sizes(self):
        self.assertEqual(self.all_payload["meta"]["stage"], "4B")
        thresholds = self.all_payload["thresholds"]["field_season_events"]
        self.assertEqual(thresholds, dd.FIELD_SEASON_EVENT_THRESHOLDS)
        self.assertEqual(thresholds["heavy_rain_mm"], 15.0)
        self.assertEqual(thresholds["low_rain_max_mm"], 1.0)
        self.assertEqual(thresholds["low_rain_min_days"], 14)
        self.assertEqual(thresholds["heat_tmax_c"], 30.0)
        self.assertEqual(thresholds["frost_tmin_c"], 0.0)
        self.assertEqual(thresholds["ndvi_rise_delta"], 0.10)
        self.assertEqual(thresholds["ndvi_fall_delta"], -0.15)
        self.assertEqual(thresholds["max_gap_days"], 30)
        self.assertTrue(thresholds["break_on_excluded_observations"])
        self.assertEqual(thresholds["max_annotations"], 6)
        self.assertEqual(
            thresholds["event_families"],
            ["ndvi_rise", "ndvi_fall", "low_rain", "heavy_rain", "heat", "frost"],
        )
        self.assertEqual(
            thresholds["selection_policy"],
            "one_annotation_per_event_family_selected_by_severity_capped_at_six",
        )
        self.assertTrue(thresholds["no_causal_claims"])
        self.assertTrue(thresholds["no_stage_inference"])
        self.assertTrue(thresholds["stage_ribbon_omitted"])
        self.assertEqual(
            thresholds["das_basis"],
            "recorded_sowing_date_only_days_after_sowing",
        )

        daily = self.all_payload["environment"]["daily_weather"]
        self.assertEqual(daily["schema_version"], "phase3-dashboard-daily-weather-v1")
        self.assertEqual(daily["schema_version"], dd.DAILY_WEATHER_SCHEMA_VERSION)
        self.assertEqual(daily["farm_scope"], "all")
        self.assertEqual(len(daily["dates"]), 1815)
        self.assertEqual(daily["dates"][0], "2022-01-01")
        self.assertEqual(daily["dates"][-1], "2026-12-20")
        self.assertEqual(len(set(daily["dates"])), len(daily["dates"]))
        self.assertEqual(sorted(daily["dates"]), daily["dates"])
        self.assertEqual(set(daily["farms"]), set(common.FARM_SLUGS))
        for slug in common.FARM_SLUGS:
            arrays = daily["farms"][slug]
            self.assertEqual(
                list(arrays.keys()),
                ["rain_mm", "tmax_c", "tmin_c", "tavg_c", "gdd_base_0"],
            )
            for column in dd.DAILY_WEATHER_COLUMNS:
                values = arrays[column]
                self.assertEqual(len(values), len(daily["dates"]), f"{slug} {column}")
                self.assertTrue(all(isinstance(v, (int, float)) and v == v and abs(v) < 1e9 for v in values))
            for i in range(0, len(daily["dates"]), 97):
                tmax, tmin, tavg = arrays["tmax_c"][i], arrays["tmin_c"][i], arrays["tavg_c"][i]
                self.assertLessEqual(abs(tavg - (tmax + tmin) / 2), 0.02)
                self.assertLessEqual(abs(arrays["gdd_base_0"][i] - max(0.0, tavg)), 0.02)

        prov = daily["provenance"]
        self.assertEqual(prov["schema_version"], "phase3-dashboard-daily-weather-v1")
        self.assertTrue(prov["farm_level_only"])
        self.assertEqual(prov["spatial_scale"], "farm_level_silo_grid_context_not_paddock")
        self.assertEqual(prov["date_min"], "2022-01-01")
        self.assertEqual(prov["date_max"], "2026-12-20")
        self.assertEqual(prov["days"], 1815)
        self.assertEqual(prov["per_farm_rows"], {slug: 1815 for slug in common.FARM_SLUGS})
        self.assertTrue(prov["coverage_equal_across_farms"])
        self.assertEqual(prov["history_preserved_through"], "2026-11-30")
        self.assertEqual(prov["common_reporting_cutoff"], "2026-12-20")
        self.assertEqual(prov["base_weather_rows"], {slug: 1795 for slug in common.FARM_SLUGS})
        for slug in common.FARM_SLUGS:
            self.assertRegex(prov["base_weather_sha256"][slug], r"^[0-9a-f]{64}$")
        overlay = prov["overlay"]
        self.assertTrue(overlay["applied"])
        self.assertEqual(overlay["refresh_id"], "20261221")
        self.assertEqual(overlay["refresh_date"], "2026-12-21")
        self.assertEqual(
            overlay["relative_path"],
            "derived/weather_refresh/weather_daily_overlay.csv",
        )
        self.assertEqual(
            overlay["manifest_relative_path"],
            "derived/weather_refresh/manifest.json",
        )
        self.assertRegex(overlay["sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(overlay["manifest_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(overlay["rows"], 120)
        self.assertEqual(overlay["per_farm_rows"], {slug: 20 for slug in common.FARM_SLUGS})
        self.assertEqual(overlay["date_min"], "2026-12-01")
        self.assertEqual(overlay["date_max"], "2026-12-20")
        revisions = prov["historical_revisions"]
        self.assertTrue(revisions["detected"])
        self.assertFalse(revisions["applied"])
        self.assertEqual(revisions["value_changes"], 718)
        self.assertEqual(revisions["source_code_changes"], 0)
        self.assertEqual(revisions["affected_date_count"], 151)
        self.assertEqual(revisions["affected_date_min"], "2025-12-20")
        self.assertEqual(revisions["affected_date_max"], "2026-11-29")
        self.assertEqual(len(revisions["affected_dates"]), 151)
        self.assertEqual(
            sorted(revisions["affected_farms"]), sorted(common.FARM_SLUGS)
        )
        self.assertEqual(
            revisions["affected_variables"],
            ["evap_pan", "rain", "tmax", "tmin"],
        )
        self.assertEqual(
            revisions["quarantine_csv"],
            "stage3b2/refresh/20261221/quarantine/historical_revisions.csv",
        )
        self.assertIsInstance(prov["new_source_code_flags"], dict)
        self.assertTrue(prov["no_stage_inference"])
        self.assertTrue(prov["no_causal_claims"])
        self.assertTrue(prov["no_interpolation_or_imputation"])
        self.assertFalse(prov["interpolation_or_estimation"])
        self.assertEqual(
            prov["das_basis"], "recorded_sowing_date_only_days_after_sowing"
        )
        self.assertEqual(
            prov["value_rounding"], "rounded_to_2_decimals_for_presentation_payload"
        )
        self.assertTrue(prov["relative_paths_only"])

        # No absolute paths leak into the embedded daily-weather payload.
        blob = json.dumps(daily, ensure_ascii=False)
        for bad in (
            str(PATHS.shared_root),
            str(PATHS.data_pipeline_root),
            str(PATHS.project_root),
            "/home/",
            "/Users/",
            "/tmp/",
        ):
            self.assertNotIn(bad, blob)
        for path_value in (
            overlay["relative_path"],
            overlay["manifest_relative_path"],
            revisions["quarantine_csv"],
        ):
            self.assertTrue(path_value)
            self.assertFalse(path_value.startswith("/"))
            self.assertNotIn("..", path_value)

        # Farm-scoped payload embeds only that farm's arrays and relative paths.
        brentwood_result = next(
            r for r in self.all_results if r["farm_scope"] == "brentwood"
        )
        bt_daily = brentwood_result["payload"]["environment"]["daily_weather"]
        self.assertEqual(bt_daily["farm_scope"], "brentwood")
        self.assertEqual(set(bt_daily["farms"]), {"brentwood"})
        bt_prov = bt_daily["provenance"]
        self.assertEqual(set(bt_prov["per_farm_rows"]), {"brentwood"})
        self.assertEqual(set(bt_prov["base_weather_rows"]), {"brentwood"})
        self.assertEqual(set(bt_prov["base_weather_sha256"]), {"brentwood"})
        self.assertEqual(set(bt_prov["overlay"]["per_farm_rows"]), {"brentwood"})
        self.assertNotIn(str(PATHS.project_root), json.dumps(bt_daily))

        # Base-only path (temp runtime without the overlay) remains additive and
        # clearly marks no overlay applied through 2026-11-30.
        with tempfile.TemporaryDirectory() as no_overlay_root:
            no_overlay_paths = TempPaths(no_overlay_root, PATHS)
            base_only = dd.load_daily_weather(no_overlay_paths, "brentwood")
            self.assertEqual(base_only["dates"][-1], "2026-11-30")
            self.assertEqual(len(base_only["dates"]), 1795)
            base_prov = base_only["provenance"]
            self.assertFalse(base_prov["overlay"]["applied"])
            self.assertEqual(base_prov["overlay"]["relative_path"], "")
            self.assertEqual(base_prov["overlay"]["manifest_relative_path"], "")
            self.assertEqual(base_prov["overlay"]["rows"], 0)
            self.assertEqual(base_prov["overlay"]["per_farm_rows"], {"brentwood": 0})
            self.assertEqual(base_prov["common_reporting_cutoff"], "2026-11-30")
            self.assertFalse(base_prov["historical_revisions"]["detected"])
            self.assertFalse(base_prov["historical_revisions"]["applied"])
            self.assertEqual(
                base_prov["historical_revisions"]["affected_dates"], []
            )
            self.assertEqual(
                base_prov["historical_revisions"]["quarantine_csv"], ""
            )
            self.assertTrue(base_prov["relative_paths_only"])

        # Payload-size metadata is reported consistently across build reports,
        # provenance, build manifest and submission package views.
        manifest = json.loads(
            (self.temp_paths.reports_dir / "dashboard_build_report_all_views.json").read_text(
                encoding="utf-8"
            )
        )
        package_report = json.loads(
            (
                self.temp_paths.project_root
                / "submission_package"
                / "build_report.json"
            ).read_text(encoding="utf-8")
        )
        manifest_views = {v["farm_scope"]: v for v in manifest["views"]}
        package_views = {v["farm_scope"]: v for v in package_report["views"]}
        for result in self.all_results:
            scope = result["farm_scope"]
            report = result["report"]
            provenance_out = result["provenance"]
            payload = result["payload"]
            expected_payload_size = len(
                json.dumps(
                    payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True
                ).encode("utf-8")
            )
            expected_daily_size = len(
                json.dumps(
                    payload["environment"]["daily_weather"],
                    ensure_ascii=False,
                    separators=(",", ":"),
                    sort_keys=True,
                ).encode("utf-8")
            )
            self.assertEqual(report["payload_size_bytes"], expected_payload_size)
            self.assertEqual(
                report["daily_weather_payload_size_bytes"], expected_daily_size
            )
            self.assertEqual(
                provenance_out["outputs"]["payload_size_bytes"],
                expected_payload_size,
            )
            self.assertEqual(
                provenance_out["outputs"]["daily_weather_payload_size_bytes"],
                expected_daily_size,
            )
            self.assertEqual(
                manifest_views[scope]["payload_size_bytes"], expected_payload_size
            )
            self.assertEqual(
                manifest_views[scope]["daily_weather_payload_size_bytes"],
                expected_daily_size,
            )
            self.assertEqual(
                package_views[scope]["payload_size_bytes"], expected_payload_size
            )
            self.assertEqual(
                package_views[scope]["daily_weather_payload_size_bytes"],
                expected_daily_size,
            )
            self.assertGreater(report["payload_size_bytes"], 0)
            self.assertGreater(report["daily_weather_payload_size_bytes"], 0)
            self.assertLess(
                report["daily_weather_payload_size_bytes"],
                report["payload_size_bytes"],
            )

    def test_stage3d_soil_depth_profiles_and_geometry_attribution(self):
        soil = self.all_payload["environment"]["soil_depth"]
        self.assertFalse(soil["decision_grade"])
        self.assertTrue(soil["not_ansis_site_profiles"])
        self.assertEqual(
            soil["summary_scope"],
            "category_b_unweighted_mean_of_paddock_estimates_not_area_weighted",
        )
        self.assertIn("Historical and split-child geometries", soil["historical_geometry_policy"])
        self.assertEqual(
            [p["property"] for p in soil["properties"]],
            ["BULKDENSITY", "CARBON", "CEC", "CLAY", "PHCALCIUMCHLORIDE", "SAND", "SILT"],
        )
        self.assertEqual(
            [d["depth"] for d in soil["depths"]],
            ["0-5cm", "5-15cm", "15-30cm", "30-60cm", "60-100cm"],
        )
        profiles = soil["paddock_profiles"]
        self.assertEqual(len(profiles), 1155)
        field_ids = {str(r["field_id"]) for r in profiles}
        self.assertEqual(len(field_ids), 33)
        soil_context = self.all_payload["environment"]["soil_field_context"]
        self.assertEqual(field_ids, {str(r["field_id"]) for r in soil_context})
        current_by_farm: dict[str, set[str]] = {}
        for row in profiles:
            self.assertTrue(row["decision_grade"] is False)
            self.assertTrue(row["not_ansis_site_profiles"])
            self.assertEqual(row["source"], "slga_asf")
            self.assertTrue(str(row["doi"]).startswith("https://doi.org/"))
            self.assertGreater(int(row["n_pixels"]), 0)
            self.assertLessEqual(float(row["min"]), float(row["mean"]))
            self.assertLessEqual(float(row["mean"]), float(row["max"]))
            current_by_farm.setdefault(row["farm_slug"], set()).add(str(row["field_id"]))
            # Historical/split-child keys never receive soil profiles.
            self.assertNotIn("historical", str(row["field_id"]).lower())
            self.assertNotIn(":", str(row["field_id"]))
        self.assertEqual(
            {slug: len(ids) for slug, ids in current_by_farm.items()},
            {"brentwood": 2, "caroleese": 5, "kanoona": 16, "rio": 3, "tullokan": 6, "woodlands": 1},
        )
        # Every profile field id maps to a current runtime field-year with the same farm.
        history = self.all_payload["history"]["managed_field_years"]
        current_pairs = {
            (str(r["farm_slug"]), str(r["runtime_field_id"]))
            for r in history
            if r.get("boundary_source") == "runtime_boundary"
            and r.get("runtime_field_id") is not None
        }
        context_pairs = {
            (str(r["farm_slug"]), str(r["field_id"])) for r in soil_context
        }
        self.assertEqual(context_pairs, {(r["farm_slug"], str(r["field_id"])) for r in profiles})
        self.assertEqual(context_pairs, current_pairs)

        # Stage 4A: explicit current/audited geometry compatibility. Every soil
        # row carries the exact highest-year runtime-boundary geometry key;
        # historical/split-child geometries are never selected.
        compat = self.all_payload["environment"]["soil_geometry_compatibility"]
        self.assertEqual(compat["checked_field_count"], 33)
        self.assertEqual(compat["compatible_field_count"], 33)
        self.assertEqual(compat["incompatible_field_count"], 0)
        self.assertTrue(compat["all_compatible"])
        self.assertEqual(compat["current_geometry_years"], [2025, 2026])
        self.assertEqual(compat["excluded_incompatible_fields"], [])
        geometry_features = self.all_payload["geometry"]["features"]
        runtime_best: dict[tuple[str, str], int] = {}
        for feature in geometry_features.values():
            if feature.get("boundary_source") != "runtime_boundary":
                continue
            pair = (str(feature["farm_slug"]), str(feature["unit_key"]))
            runtime_best[pair] = max(runtime_best.get(pair, 0), int(feature["year"]))
        for row in soil_context:
            self.assertTrue(row["current_geometry_compatible"])
            key = row["current_geometry_key"]
            self.assertTrue(key)
            self.assertIn(key, geometry_features)
            feature = geometry_features[key]
            self.assertEqual(feature["boundary_source"], "runtime_boundary")
            self.assertEqual(str(feature["farm_slug"]), str(row["farm_slug"]))
            self.assertEqual(str(feature["unit_key"]), str(row["field_id"]))
            self.assertEqual(int(feature["year"]), int(row["current_geometry_year"]))
            self.assertEqual(
                int(row["current_geometry_year"]),
                runtime_best[(str(row["farm_slug"]), str(row["field_id"]))],
            )
        summaries = soil["farm_summary"]
        self.assertEqual(len(summaries), 210)
        self.assertEqual(len({r["farm_slug"] for r in summaries}), 6)
        for row in summaries:
            self.assertFalse(row["decision_grade"])
            self.assertTrue(row["not_ansis_site_profiles"])
            self.assertEqual(
                row["aggregation_method"],
                "unweighted_mean_of_paddock_estimates_category_b",
            )
            self.assertEqual(row["paddock_count"], len(current_by_farm[row["farm_slug"]]))
            self.assertLessEqual(
                row["min_of_paddock_estimates"], row["unweighted_mean_of_paddock_estimates"]
            )
            self.assertLessEqual(
                row["unweighted_mean_of_paddock_estimates"], row["max_of_paddock_estimates"]
            )
        woodlands = [r for r in summaries if r["farm_slug"] == "woodlands"]
        self.assertTrue(woodlands and all(r["one_paddock_farm"] for r in woodlands))
        self.assertTrue(all(r["paddock_count"] == 1 for r in woodlands))
        # Farm summary equals the unweighted mean of paddock estimates (never area weighted).
        for slug in ("brentwood", "kanoona", "woodlands"):
            for prop in soil["properties"]:
                for depth in soil["depths"]:
                    summary = next(
                        r
                        for r in summaries
                        if r["farm_slug"] == slug
                        and r["property"] == prop["property"]
                        and r["depth"] == depth["depth"]
                    )
                    values = [
                        float(r["mean"])
                        for r in profiles
                        if r["farm_slug"] == slug
                        and r["property"] == prop["property"]
                        and r["depth"] == depth["depth"]
                    ]
                    self.assertEqual(len(values), summary["paddock_count"])
                    self.assertAlmostEqual(
                        summary["unweighted_mean_of_paddock_estimates"],
                        sum(values) / len(values),
                        places=10,
                    )

    def test_stage3d_rotation_transitions_and_kanoona_identity_safeguards(self):
        history = self.all_payload["history"]
        summary = history["rotation_transitions_summary"]
        self.assertEqual(summary["scope"], "all")
        self.assertEqual(summary["supported_transition_count"], 113)
        self.assertEqual(summary["same_crop_transition_count"], 17)
        self.assertEqual(summary["crop_change_transition_count"], 96)
        self.assertEqual(summary["historical_split_identity_rows"], 18)
        self.assertIn("split-child", summary["excluded_identity_note"])
        self.assertIn("no transitions are inferred across merges, splits", summary["excluded_identity_note"].lower())
        self.assertIn("not double-counted", summary["excluded_identity_note"].lower())
        transitions = summary["transitions"]
        self.assertEqual(len(transitions), 113)
        self.assertEqual(
            summary["same_crop_transition_count"] + summary["crop_change_transition_count"],
            113,
        )
        seen = set()
        for row in transitions:
            key = (row["farm_slug"], row["unit_key"], row["from_year"], row["to_year"])
            self.assertNotIn(key, seen, "no transition double counting")
            seen.add(key)
            self.assertEqual(row["to_year"], row["from_year"] + 1)
            self.assertTrue(str(row["unit_key"]).strip())
            self.assertNotIn("historical", str(row["unit_key"]).lower())
            self.assertFalse(str(row["unit_key"]).startswith(":"))
            self.assertNotIn(":", str(row["unit_key"]))
            self.assertTrue(row["paddock"])
            self.assertTrue(row["from_crop"])
            self.assertTrue(row["to_crop"])
            self.assertTrue(row["from_boundary_source"])
            self.assertTrue(row["to_boundary_source"])
            self.assertEqual(
                row["physical_continuity"],
                "same_farm_same_unit_key_consecutive_year",
            )
            self.assertEqual(row["same_crop"], row["from_crop"] == row["to_crop"])
            self.assertEqual(row["from_pasture"], row["from_crop"] == "Pasture – Annual Pasture")
            self.assertEqual(row["to_pasture"], row["to_crop"] == "Pasture – Annual Pasture")
        # All 18 Kanoona historical split-child rows are in managed history but
        # excluded from transitions.
        split_rows = [
            r
            for r in history["managed_field_years"]
            if "historical" in str(r.get("unit_key", "")).lower()
        ]
        self.assertEqual(len(split_rows), 18)
        self.assertTrue(all(str(r["unit_key"]).startswith("kanoona:historical:") for r in split_rows))
        self.assertFalse(any(r["farm_slug"] == "kanoona" and "historical" in str(r["unit_key"]).lower() for r in transitions))

    def test_stage3d_insights_library_scope_embedding_and_suppression(self):
        insights = self.all_payload["insights"]
        self.assertEqual(insights["library_size"], 9)
        self.assertEqual(len(insights["templates"]), 9)
        self.assertEqual(len({t["theme"] for t in insights["templates"]}), 9)
        self.assertTrue(all(t["claim_safeguard"] for t in insights["templates"]))
        self.assertEqual(len(insights["primary"]), 5)
        self.assertEqual(len(insights["secondary"]), 4)
        self.assertEqual(
            [i["role"] for i in insights["primary"]],
            ["feature", "supporting", "supporting", "supporting", "supporting"],
        )
        self.assertTrue(all(i["role"] == "secondary_progressive_disclosure" for i in insights["secondary"]))
        self.assertTrue(insights["deterministic"])
        self.assertTrue(insights["evidence_linked"])
        self.assertFalse(insights["live_llm_or_api_used"])
        self.assertIn("No filler is generated to reach a quota.", insights["selection_policy"])
        for item in insights["primary"] + insights["secondary"]:
            self.assertTrue(item["title"] and item["text"])
            self.assertTrue(item["consideration"])
            self.assertEqual(
                item["consideration_type"], "non_prescriptive_investigation_prompt"
            )
            self.assertTrue(item["evidence"])
            for evidence in item["evidence"]:
                self.assertIn(
                    evidence["table"],
                    set(REQUIRED_TABLES) | {"monthly_climate_farm_context.csv"},
                )
                self.assertIn("rows", evidence)
            combined = f"{item['title']}. {item['text']} {item['consideration']}"
            self.assertEqual(dn.find_prohibited_claims(combined), [], item["theme"])
        # All-farm embeds per-farm insight sets matching standalone scoped builds.
        by_scope = self.all_payload["insights_by_scope"]
        self.assertEqual(sorted(by_scope), sorted(common.FARM_SLUGS))
        scoped_by_slug = {
            result["farm_scope"]: result["payload"] for result in self.all_results
        }
        for slug, scoped_insights in by_scope.items():
            scoped_payload = scoped_by_slug[slug]
            self.assertNotIn("insights_by_scope", scoped_payload)
            self.assertEqual(scoped_insights, scoped_payload["insights"])
            self.assertEqual(scoped_insights["scope"], slug)
            self.assertEqual(scoped_insights["library_size"], 9)
            self.assertLessEqual(len(scoped_insights["primary"]), 5)
        # Unsupported themes are suppressed with explicit reasons, never filler.
        sparse_payload = {
            "meta": {"farm_scope": "brentwood", "farm_scope_label": "Brentwood"},
            "history": {"managed_field_years": [], "rotation_transitions_summary": {}},
            "environment": {
                "climate": [],
                "monthly_climate": [],
                "monthly_climate_provenance": {},
                "soil_depth": {},
                "soil_field_context": [],
                "terrain_field_context": [],
            },
            "vegetation": {
                "ndvi_coverage": [],
                "ndvi_acquisitions": [],
                "hvvi_das_band_summary": [],
            },
            "overview": {"farm_profiles": [], "season_area_by_year": []},
        }
        empty = dn.build_insights(sparse_payload)
        self.assertEqual(empty["primary"], [])
        self.assertEqual(empty["secondary"], [])
        self.assertEqual(len(empty["templates"]), 9)
        for template in empty["templates"]:
            self.assertFalse(template["supported"])
            self.assertTrue(template["suppression_reason"])
        self.assertEqual(sum(1 for t in empty["templates"] if t["supported"]), 0)

    def test_stage3d_required_dom_controls_and_report_metadata(self):
        html = self.all_build["html"]
        for element_id in (
            "farm-select",
            "season-select",
            "section-overview",
            "section-history",
            "section-vegetation",
            "section-climate",
            "section-intelligence",
            "overview-kpis",
            "chart-crop-mix",
            "chart-crop-area-year",
            "overview-map-host",
            "overview-map-absence",
            "history-farm",
            "history-year-from",
            "history-year-to",
            "chart-history-area",
            "history-area-mode",
            "rotation-timeline-wrap",
            "rotation-timeline-legend",
            "rotation-reset",
            "chart-history-sowing",
            "sowing-mode",
            "history-search",
            "history-crop-filter",
            "history-table-wrap",
            "chart-ndvi-series",
            "ndvi-farm",
            "ndvi-season",
            "ndvi-crop",
            "ndvi-paddock",
            "ndvi-paddock-2",
            "ndvi-paddock-3",
            "chart-paddock-map",
            "hvvi-map-legend",
            "chart-paddock-dot",
            "paddock-table-wrap",
            "hvvi-band",
            "hvvi-availability",
            "climate-farm",
            "climate-season",
            "climate-period",
            "chart-climate-rain",
            "chart-climate-monthly-rain",
            "chart-climate-monthly-temp",
            "chart-climate-ndvi-rain",
            "climate-ndvi-field",
            "climate-linked-caption",
            "climate-linked-note",
            "climate-field-season-note",
            "climate-monthly-note",
            "soil-property-select",
            "soil-depth-farm",
            "soil-depth-paddock",
            "chart-soil-depth-farm",
            "chart-soil-depth-paddock",
            "chart-soil-map",
            "soil-map-legend",
            "soil-map-compatibility",
            "soil-farm-summary",
            "soil-paddock-summary",
            "insights-wrap",
        ):
            self.assertIn(f'id="{element_id}"', html, element_id)
        # Removed developer-only sections and raw technical tables stay absent.
        for removed_id in (
            "query-form",
            "narrative-list",
            "history-transitions-disclosure",
            "climate-monthly-table-wrap",
            "insights-library-disclosure",
            "explore-data",
            "pasture-panel",
        ):
            self.assertNotIn(f'id="{removed_id}"', html, removed_id)
        report = self.all_build["report"]
        self.assertEqual(
            report["section_names"],
            ["Overview", "Crop History", "Crop Development", "Climate & Landscape", "Farm Insights"],
        )
        self.assertEqual(report["insight_count"]["library_size"], 9)
        self.assertEqual(report["insight_count"]["primary"], 5)
        self.assertEqual(report["insight_count"]["secondary"], 4)
        gate = report["rendered_visual_accessibility_gate"]
        self.assertEqual(gate["status"], "manual_visual_accepted_accessibility_not_assessed")
        self.assertEqual(gate["manual_rendered_visual_review"], "accepted_2026-12-22")
        self.assertEqual(
            gate["automated_browser_regression"], "completed_subject_to_final_verification"
        )
        self.assertEqual(gate["comprehensive_human_accessibility_assessment"], "not_performed")
        self.assertEqual(gate["formal_wcag_certification"], "not_claimed")
        self.assertFalse(gate["combined_visual_accessibility_gate_fully_passed"])

    def test_phase2_sources_docs_and_runtime_tables_unchanged(self):
        for relative, expected in PHASE2_BASELINE_SHA256.items():
            path = SKILL_ROOT / relative
            self.assertTrue(path.is_file(), relative)
            self.assertEqual(common.sha256_file(path), expected, f"{relative} was modified")
        # Runtime Phase 2 tables still match their manifest hashes (no rewrite).
        manifest = json.loads(
            (PATHS.reports_dir / "table_manifest.json").read_text(encoding="utf-8")
        )
        for entry in manifest["tables"]:
            path = PATHS.tables_dir / entry["table"]
            if path.is_file():
                self.assertEqual(common.sha256_file(path), entry["sha256"], entry["table"])
        # No tracked modifications outside the pre-existing INDEX.md modification;
        # Assignment 3 committed paths are unchanged.
        repo_root = SKILL_ROOT.parents[2]
        result = subprocess.run(
            ["git", "status", "--short"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=True,
        )
        tracked_mods = [
            line[3:].strip()
            for line in result.stdout.splitlines()
            if line.strip() and not line.startswith("??")
        ]
        # Only allowed tracked modification is the eda INDEX.md already present.
        for path in tracked_mods:
            self.assertIn(path, {"my-farm-advisor/eda/INDEX.md"})
        diff = subprocess.run(
            [
                "git",
                "diff",
                "--name-only",
                "HEAD",
                "--",
                "my-farm-advisor/eda/eda-field-season-dashboard",
                "my-farm-advisor/eda/eda-field-comparison",
                "my-farm-advisor/eda/eda-compare",
                "my-farm-advisor/eda/eda-correlate",
                "my-farm-advisor/eda/eda-explore",
                "my-farm-advisor/eda/eda-time-series",
                "my-farm-advisor/eda/eda-visualize",
            ],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(diff.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
