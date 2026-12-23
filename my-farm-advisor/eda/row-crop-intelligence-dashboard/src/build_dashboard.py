#!/usr/bin/env python3
"""Build the Phase 3 Row Crop Intelligence Dashboard static HTML reports.

The generator reads validated Phase 2 runtime tables/manifests and
authoritative display-only geometry, verifies Phase 2 table SHA-256 hashes and
row counts against ``reports/table_manifest.json``, builds a deterministic
payload with evidence-linked narratives, and embeds Plotly.js, CSS, JavaScript
and payload into self-contained offline HTML files.

Generated HTML, runtime caches and provenance outputs stay outside Git under
``${DATA_PIPELINE_DATA_ROOT:-~/my-farm-advisor-runtime}/row-crop-intelligence-dashboard/``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SKILL_ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from common import (  # noqa: E402
    FARM_SLUGS,
    FARM_SLUG_TO_LABEL,
    read_json,
    resolve_runtime_paths,
    sha256_file,
)
from dashboard_data import (  # noqa: E402
    build_payload,
    load_phase2_tables,
    payload_fingerprint,
    verify_phase2_integrity,
)
from dashboard_geometry import load_canonical_geometries  # noqa: E402
from dashboard_html import render_dashboard_html  # noqa: E402
from dashboard_narratives import attach_narratives  # noqa: E402

# ---------------------------------------------------------------------------
# Pinned official Plotly.js release (build-time download into runtime cache;
# never committed to Git, always inlined into generated offline HTML).
# ---------------------------------------------------------------------------

PLOTLY_VERSION = "3.3.1"
PLOTLY_JS_FILENAME = f"plotly-{PLOTLY_VERSION}.min.js"
PLOTLY_LICENSE_FILENAME = f"plotly-{PLOTLY_VERSION}.LICENSE.txt"
PLOTLY_JS_URL = f"https://cdn.plot.ly/plotly-{PLOTLY_VERSION}.min.js"
PLOTLY_LICENSE_URL = f"https://raw.githubusercontent.com/plotly/plotly.js/v{PLOTLY_VERSION}/LICENSE"
PLOTLY_JS_SHA256 = "e2b0f77ee8156ff9d525852fe4acb7bfe7d85e8a2e1da0523f6d16209b848968"
PLOTLY_LICENSE_SHA256 = "8c45d9eaf50c2f72dd9c7ab9ef440788ba58a3538484b5c51c1f17d5128752e7"

HTML_PREFIX = "row_crop_intelligence_dashboard"


def rendered_visual_accessibility_gate() -> dict[str, Any]:
    """Return the final, consistently worded visual/accessibility assurance record."""

    return {
        "status": "manual_visual_accepted_accessibility_not_assessed",
        "manual_rendered_visual_review": "accepted_2026-12-22",
        "automated_browser_regression": "completed_subject_to_final_verification",
        "comprehensive_human_accessibility_assessment": "not_performed",
        "formal_wcag_certification": "not_claimed",
        "combined_visual_accessibility_gate_fully_passed": False,
        "reason": (
            "Manual rendered visual review of the Stage 4A/4B dashboard was accepted on "
            "22 December 2026. Automated real-browser regression across all five sections "
            "and seven views (desktop and mobile) is complete, subject to final verification. "
            "A comprehensive human accessibility assessment (normal vision, protanopia, "
            "deuteranopia, tritanopia and greyscale) has not been performed and formal WCAG "
            "certification is not claimed; the combined visual/accessibility gate is therefore "
            "not fully passed."
        ),
    }


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _download_verified(url: str, destination: Path, expected_sha256: str) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "row-crop-intelligence-dashboard-build"})
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
    actual = _sha256_bytes(data)
    if actual != expected_sha256:
        raise ValueError(
            f"Downloaded asset hash mismatch for {url}: expected {expected_sha256}, got {actual}"
        )
    destination.write_bytes(data)


def ensure_plotly_assets(paths=None) -> dict[str, Any]:
    """Ensure the pinned Plotly.js bundle and licence exist in runtime cache.

    Existing cache files are verified by SHA-256.  If missing, the pinned
    official release files are downloaded at build time into the runtime cache
    and verified against the pinned hashes.  They are never written into Git.
    """

    if paths is None:
        paths = resolve_runtime_paths()
    cache_dir = paths.project_root / "inputs" / "plotly"
    js_path = cache_dir / PLOTLY_JS_FILENAME
    licence_path = cache_dir / PLOTLY_LICENSE_FILENAME

    for path, url, expected in (
        (js_path, PLOTLY_JS_URL, PLOTLY_JS_SHA256),
        (licence_path, PLOTLY_LICENSE_URL, PLOTLY_LICENSE_SHA256),
    ):
        if not path.is_file():
            _download_verified(url, path, expected)
        actual = sha256_file(path)
        if actual != expected:
            raise ValueError(
                f"Pinned Plotly asset hash mismatch for {path.name}: "
                f"expected {expected}, got {actual}"
            )

    header = js_path.read_text(encoding="utf-8", errors="ignore")[:400]
    if f"plotly.js v{PLOTLY_VERSION}" not in header:
        raise ValueError(
            f"Plotly bundle version header does not match pinned v{PLOTLY_VERSION}: {header[:120]!r}"
        )
    licence_text = licence_path.read_text(encoding="utf-8")
    if "MIT License" not in licence_text:
        raise ValueError("Plotly licence file does not contain expected MIT License text")

    return {
        "library": "plotly.js",
        "version": PLOTLY_VERSION,
        "release_url": f"https://github.com/plotly/plotly.js/releases/tag/v{PLOTLY_VERSION}",
        "js_filename": PLOTLY_JS_FILENAME,
        "js_source_url": PLOTLY_JS_URL,
        "js_sha256": PLOTLY_JS_SHA256,
        "js_size_bytes": js_path.stat().st_size,
        "license": "MIT",
        "license_filename": PLOTLY_LICENSE_FILENAME,
        "license_source_url": PLOTLY_LICENSE_URL,
        "license_sha256": PLOTLY_LICENSE_SHA256,
        "license_size_bytes": licence_path.stat().st_size,
        "delivery": "inline_embedded_offline",
        "runtime_cache_relative_path": f"inputs/plotly/{PLOTLY_JS_FILENAME}",
        "js_path": js_path,
        "license_path": licence_path,
        "js_text": js_path.read_text(encoding="utf-8"),
        "license_text": licence_text,
    }


def dashboard_filename(farm_scope: str) -> str:
    return f"{HTML_PREFIX}_{farm_scope}.html"


def build_dashboard(
    paths=None,
    farm_scope: str = "all",
    *,
    tables=None,
    geometry=None,
    integrity=None,
    plotly_assets: dict[str, Any] | None = None,
    write: bool = True,
) -> dict[str, Any]:
    """Build one deterministic dashboard HTML for ``all`` or a farm slug."""

    if paths is None:
        paths = resolve_runtime_paths()
    if farm_scope != "all" and farm_scope not in FARM_SLUGS:
        raise ValueError(f"Unsupported farm scope: {farm_scope}")
    if tables is None:
        tables = load_phase2_tables(paths)
    if integrity is None:
        integrity = verify_phase2_integrity(paths, tables)
    if geometry is None:
        geometry = load_canonical_geometries(paths, tables["crop_history_managed.csv"])
    if plotly_assets is None:
        plotly_assets = ensure_plotly_assets(paths)

    payload = build_payload(
        paths,
        farm_scope=farm_scope,
        geometry=geometry,
        tables=tables,
        integrity=integrity,
    )
    payload = attach_narratives(payload)
    if farm_scope == "all":
        narratives_by_scope: dict[str, list[dict[str, Any]]] = {}
        insights_by_scope: dict[str, dict[str, Any]] = {}
        for slug in FARM_SLUGS:
            scoped_payload = build_payload(
                paths,
                farm_scope=slug,
                geometry=geometry,
                tables=tables,
                integrity=integrity,
            )
            scoped_payload = attach_narratives(scoped_payload)
            narratives_by_scope[slug] = scoped_payload["narratives"]
            insights_by_scope[slug] = scoped_payload["insights"]
        payload["narratives_by_scope"] = narratives_by_scope
        payload["insights_by_scope"] = insights_by_scope
    fingerprint = payload_fingerprint(
        {
            key: value
            for key, value in payload.items()
            if key
            not in {
                "narratives",
                "narrative_policy",
                "narratives_by_scope",
                "insights",
                "insights_by_scope",
            }
        }
    )
    payload["meta"]["payload_fingerprint_sha256"] = fingerprint
    payload_blob = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    )
    payload_size_bytes = len(payload_blob.encode("utf-8"))
    daily_weather_payload = (payload.get("environment") or {}).get("daily_weather") or {}
    daily_weather_payload_size_bytes = len(
        json.dumps(
            daily_weather_payload,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    )
    html = render_dashboard_html(
        payload,
        plotly_assets["js_text"] if "js_text" in plotly_assets else plotly_assets["js_path"].read_text(encoding="utf-8"),
        plotly_assets["license_text"],
        PLOTLY_VERSION,
    )
    html_bytes = html.encode("utf-8")
    html_sha = _sha256_bytes(html_bytes)

    output_dir = paths.project_root / "dashboard"
    html_path = output_dir / dashboard_filename(farm_scope)
    report_path = paths.reports_dir / f"dashboard_build_report_{farm_scope}.json"
    provenance_path = paths.reports_dir / f"dashboard_provenance_{farm_scope}.json"

    report = {
        "schema_version": "phase3-dashboard-build-report-v1",
        "farm_scope": farm_scope,
        "farm_scope_label": payload["meta"]["farm_scope_label"],
        "status": "built",
        "deterministic": True,
        "wall_clock_timestamp_embedded": False,
        "html_filename": html_path.name,
        "html_relative_path": f"dashboard/{html_path.name}",
        "html_sha256": html_sha,
        "html_size_bytes": len(html_bytes),
        "payload_fingerprint_sha256": fingerprint,
        "payload_size_bytes": payload_size_bytes,
        "daily_weather_payload_size_bytes": daily_weather_payload_size_bytes,
        "cohort_summary": {
            key: payload["cohort_summary"].get(key)
            for key in (
                "total_cohorts",
                "farm_year_crop_combinations",
                "das_band_rows",
                "sown_crop_field_years",
                "data_eligible_total",
                "eligible_count",
                "qualified_count",
                "descriptive_only_count",
                "pairwise_comparison_eligible_count",
                "sparse_crops",
            )
        },
        "narrative_count": len(payload["narratives"]),
        "insight_count": {
            "primary": len((payload.get("insights") or {}).get("primary") or []),
            "secondary": len((payload.get("insights") or {}).get("secondary") or []),
            "library_size": (payload.get("insights") or {}).get("library_size"),
        },
        "section_names": [
            "Overview",
            "Crop History",
            "Crop Development",
            "Climate & Landscape",
            "Farm Insights",
        ],
        "plotly": {
            "library": "plotly.js",
            "version": PLOTLY_VERSION,
            "license": "MIT",
            "js_sha256": PLOTLY_JS_SHA256,
            "license_sha256": PLOTLY_LICENSE_SHA256,
            "delivery": "inline_embedded_offline",
        },
        "phase2_manifest_sha256": integrity.get("manifest_sha256"),
        "phase2_tables_verified": len(integrity.get("tables", {})),
        "runtime_boundary": {
            "data_pipeline_access": "read_only",
            "outputs_written_outside_git": True,
            "output_relative_paths": [
                f"dashboard/{html_path.name}",
                f"reports/{report_path.name}",
                f"reports/{provenance_path.name}",
            ],
        },
        "rendered_visual_accessibility_gate": rendered_visual_accessibility_gate(),
    }
    provenance = {
        "schema_version": "phase3-dashboard-provenance-v1",
        "farm_scope": farm_scope,
        "farm_scope_label": payload["meta"]["farm_scope_label"],
        "data_pipeline_access": "read_only",
        "project_root": str(paths.project_root),
        "inputs": {
            "phase2_tables_manifest": "reports/table_manifest.json",
            "phase2_manifest_sha256": integrity.get("manifest_sha256"),
            "phase2_tables": {
                name: {
                    "rows": entry.get("rows"),
                    "columns": entry.get("columns"),
                    "sha256": entry.get("sha256"),
                }
                for name, entry in sorted(integrity.get("tables", {}).items())
            },
            "geometry": {
                "source": "Validated Phase 2 crop_history_managed.csv field-year unit keys; authoritative Assignment 2 historical shapefiles (2022-2024) and runtime boundary field_boundaries.geojson (2025-2026)",
                "source_crs": geometry.get("source_crs"),
                "display_coordinate_system": geometry.get("display_coordinate_system"),
                "coordinate_rounding_m": geometry.get("coordinate_rounding_m"),
                "feature_count": geometry.get("feature_count"),
                "display_only": True,
                "area_metrics_source": "validated Phase 2 crop_history_managed.csv area_ha (not recalculated from display geometry)",
            },
            "plotly": {
                "library": "plotly.js",
                "version": PLOTLY_VERSION,
                "license": "MIT",
                "release_url": f"https://github.com/plotly/plotly.js/releases/tag/v{PLOTLY_VERSION}",
                "js_filename": PLOTLY_JS_FILENAME,
                "js_source_url": PLOTLY_JS_URL,
                "js_sha256": PLOTLY_JS_SHA256,
                "js_size_bytes": plotly_assets["js_path"].stat().st_size,
                "license_filename": PLOTLY_LICENSE_FILENAME,
                "license_source_url": PLOTLY_LICENSE_URL,
                "license_sha256": PLOTLY_LICENSE_SHA256,
                "license_size_bytes": plotly_assets["license_path"].stat().st_size
                if "license_path" in plotly_assets
                else None,
                "delivery": "inline_embedded_offline",
                "runtime_cache_relative_path": f"inputs/plotly/{PLOTLY_JS_FILENAME}",
            },
        },
        "outputs": {
            "html_file": f"dashboard/{html_path.name}",
            "html_sha256": html_sha,
            "html_size_bytes": len(html_bytes),
            "payload_size_bytes": payload_size_bytes,
            "daily_weather_payload_size_bytes": daily_weather_payload_size_bytes,
            "build_report": f"reports/{report_path.name}",
        },
        "determinism": {
            "payload_fingerprint_sha256": fingerprint,
            "wall_clock_timestamp_embedded": False,
        },
        "limitations": [
            "Dashboard reads validated Phase 2 runtime tables; it does not recompute HVVI, DAS, gaps, areas, climate, soil, terrain or relationship metrics.",
            "Cohort thresholds are dashboard governance safeguards, not statistically validated confidence/power thresholds.",
            "No live LLM, external API, network AI service or additional AI infrastructure is used.",
            "Climate is farm-level SILO grid context only; shared history through 2026-11-30 is preserved, only approved additive dates 2026-12-01–2026-12-20 are appended, 2026 calendar-year rows are partial at 354/365 days, historical revisions are quarantined and not applied, and new-date source-code flags are disclosed.",
            "Manual rendered visual review of the Stage 4A/4B dashboard was accepted on 22 December 2026; automated real-browser regression across all five sections and seven views (desktop and mobile) is complete, subject to final verification; comprehensive human accessibility assessment has not been performed and formal WCAG certification is not claimed.",
            "Stage 3D implements the approved final palette (navy #02163B/#20346C, mint #1FC287/#3AD49C, canvas/surface #F4F7FB/#FFFFFF) with solid fills only (no hatching, stippling or pattern fills); colour is never the sole status cue.",
            "Monthly climate context is presented from validated derived/tables/monthly_climate_farm_context.csv and reports/monthly_climate_manifest.json; partial-period labels and completeness derive from payload metadata (December 2026 partial through 2026-12-20), never from stale hardcoded dates.",
            "Soil depth profiles and farm summaries use only current audited SLGA/ASF field statistics under their disclosure policy; decision_grade=false, not ANSIS site profiles, farm summaries are unweighted means of paddock estimates (never area-weighted), and historical/split-child geometries are never attributed.",
            "Farm Insights are deterministic, evidence-linked, build-time narratives from a nine-template library with per-theme claim safeguards and progressive disclosure; no live LLM or external API is used and no filler is generated when evidence is suppressed.",
            "Satellite pixel rasters and terrain hillshade visuals remain deferred/not authorised; agricultural interpretation and management recommendations are excluded.",
        ],
        "rendered_visual_accessibility_gate": report["rendered_visual_accessibility_gate"],
    }

    if write:
        output_dir.mkdir(parents=True, exist_ok=True)
        paths.reports_dir.mkdir(parents=True, exist_ok=True)
        html_path.write_bytes(html_bytes)
        report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        provenance_path.write_text(
            json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    return {
        "farm_scope": farm_scope,
        "html_path": html_path,
        "report_path": report_path,
        "provenance_path": provenance_path,
        "report": report,
        "provenance": provenance,
        "payload": payload,
        "html": html,
    }


def build_all_views(paths=None) -> list[dict[str, Any]]:
    """Build all-farm and all six individual farm dashboards."""

    if paths is None:
        paths = resolve_runtime_paths()
    tables = load_phase2_tables(paths)
    integrity = verify_phase2_integrity(paths, tables)
    geometry = load_canonical_geometries(paths, tables["crop_history_managed.csv"])
    plotly_assets = ensure_plotly_assets(paths)
    results: list[dict[str, Any]] = []
    for scope in ["all", *FARM_SLUGS]:
        results.append(
            build_dashboard(
                paths,
                farm_scope=scope,
                tables=tables,
                geometry=geometry,
                integrity=integrity,
                plotly_assets=plotly_assets,
                write=True,
            )
        )
    write_build_manifest(paths, results)
    return results


def write_build_manifest(paths, results: list[dict[str, Any]]) -> Path:
    """Write combined machine-readable build manifest for all built views."""

    manifest_path = paths.reports_dir / "dashboard_build_report_all_views.json"
    payload = {
        "schema_version": "phase3-dashboard-build-manifest-v1",
        "status": "built",
        "deterministic": True,
        "wall_clock_timestamp_embedded": False,
        "plotly": {
            "library": "plotly.js",
            "version": PLOTLY_VERSION,
            "license": "MIT",
            "js_sha256": PLOTLY_JS_SHA256,
            "license_sha256": PLOTLY_LICENSE_SHA256,
            "delivery": "inline_embedded_offline",
        },
        "views": [
            {
                "farm_scope": r["farm_scope"],
                "farm_scope_label": r["report"]["farm_scope_label"],
                "html_filename": r["report"]["html_filename"],
                "html_sha256": r["report"]["html_sha256"],
                "html_size_bytes": r["report"]["html_size_bytes"],
                "payload_size_bytes": r["report"].get("payload_size_bytes"),
                "daily_weather_payload_size_bytes": r["report"].get(
                    "daily_weather_payload_size_bytes"
                ),
                "payload_fingerprint_sha256": r["report"]["payload_fingerprint_sha256"],
                "report_file": r["report_path"].name,
                "provenance_file": r["provenance_path"].name,
                "cohort_summary": r["report"]["cohort_summary"],
            }
            for r in results
        ],
        "rendered_visual_accessibility_gate": rendered_visual_accessibility_gate(),
        "runtime_boundary": {
            "data_pipeline_access": "read_only",
            "outputs_written_outside_git": True,
        },
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest_path


def export_submission_package(paths=None, results: list[dict[str, Any]] | None = None) -> Path:
    """Create portable submission package with self-contained HTML and provenance.

    Package contents: all-farm and individual-farm HTML files, README.md,
    SUPPLEMENTARY_DASHBOARD_INFORMATION.md, AI_USAGE.md, build_report.json,
    provenance.json, Plotly licence and SHA-256 checksum file.  No raw
    reproduction datasets or historical boundaries are copied into the package.
    """

    if paths is None:
        paths = resolve_runtime_paths()
    if results is None:
        results = build_all_views(paths)
    package_dir = paths.project_root / "submission_package"
    if package_dir.exists():
        shutil.rmtree(package_dir)
    package_dir.mkdir(parents=True, exist_ok=True)

    plotly_assets = ensure_plotly_assets(paths)
    for result in results:
        shutil.copy2(result["html_path"], package_dir / result["html_path"].name)

    # Copy canonical AI_USAGE.md and supplementary information from skill root when present.
    ai_usage_source = SKILL_ROOT / "AI_USAGE.md"
    if ai_usage_source.is_file():
        shutil.copy2(ai_usage_source, package_dir / "AI_USAGE.md")
    else:
        (package_dir / "AI_USAGE.md").write_text(
            "# AI usage\n\nNo live LLM or network AI service is used by the dashboard. "
            "See the skill root AI_USAGE.md for the canonical record.\n",
            encoding="utf-8",
        )
    supplementary_source = SKILL_ROOT / "SUPPLEMENTARY_DASHBOARD_INFORMATION.md"
    if supplementary_source.is_file():
        shutil.copy2(
            supplementary_source, package_dir / "SUPPLEMENTARY_DASHBOARD_INFORMATION.md"
        )
    else:
        (package_dir / "SUPPLEMENTARY_DASHBOARD_INFORMATION.md").write_text(
            "# Supplementary Dashboard Information\n\n"
            "See the skill root SUPPLEMENTARY_DASHBOARD_INFORMATION.md for the canonical record.\n",
            encoding="utf-8",
        )

    # Plotly licence and checksum provenance.
    shutil.copy2(plotly_assets["license_path"], package_dir / PLOTLY_LICENSE_FILENAME)
    (package_dir / "plotly-3.3.1.SHA256SUMS.txt").write_text(
        f"{PLOTLY_JS_SHA256}  {PLOTLY_JS_FILENAME}\n"
        f"{PLOTLY_LICENSE_SHA256}  {PLOTLY_LICENSE_FILENAME}\n",
        encoding="utf-8",
    )

    views = []
    for result in results:
        report = result["report"]
        views.append(
            {
                "farm_scope": report["farm_scope"],
                "farm_scope_label": report["farm_scope_label"],
                "html_filename": report["html_filename"],
                "html_sha256": report["html_sha256"],
                "html_size_bytes": report["html_size_bytes"],
                "payload_size_bytes": report.get("payload_size_bytes"),
                "daily_weather_payload_size_bytes": report.get(
                    "daily_weather_payload_size_bytes"
                ),
                "payload_fingerprint_sha256": report["payload_fingerprint_sha256"],
                "cohort_summary": report["cohort_summary"],
            }
        )

    build_report = {
        "schema_version": "phase3-dashboard-package-build-report-v1",
        "status": "built",
        "deterministic": True,
        "wall_clock_timestamp_embedded": False,
        "package_contents": sorted(
            [
                "README.md",
                "SUPPLEMENTARY_DASHBOARD_INFORMATION.md",
                "AI_USAGE.md",
                "build_report.json",
                "provenance.json",
                PLOTLY_LICENSE_FILENAME,
                "plotly-3.3.1.SHA256SUMS.txt",
                *[r["html_path"].name for r in results],
            ]
        ),
        "primary_entry_point": "row_crop_intelligence_dashboard_all.html",
        "views": views,
        "plotly": {
            "library": "plotly.js",
            "version": PLOTLY_VERSION,
            "license": "MIT",
            "js_filename": PLOTLY_JS_FILENAME,
            "js_source_url": PLOTLY_JS_URL,
            "js_sha256": PLOTLY_JS_SHA256,
            "license_filename": PLOTLY_LICENSE_FILENAME,
            "license_source_url": PLOTLY_LICENSE_URL,
            "license_sha256": PLOTLY_LICENSE_SHA256,
            "delivery": "inline_embedded_offline",
        },
        "rendered_visual_accessibility_gate": results[0]["report"]["rendered_visual_accessibility_gate"],
        "no_raw_reproduction_data_included": True,
    }
    (package_dir / "build_report.json").write_text(
        json.dumps(build_report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    provenance = {
        "schema_version": "phase3-dashboard-package-provenance-v1",
        "data_pipeline_access": "read_only",
        "source_build": "Validated Phase 2 runtime tables, manifests, provenance records and authoritative display-only boundaries",
        "views": {
            r["farm_scope"]: {
                "html_filename": r["report"]["html_filename"],
                "html_sha256": r["report"]["html_sha256"],
                "payload_fingerprint_sha256": r["report"]["payload_fingerprint_sha256"],
                "phase2_manifest_sha256": r["report"]["phase2_manifest_sha256"],
                "phase2_tables_verified": r["report"]["phase2_tables_verified"],
                "source_provenance_file": r["provenance_path"].name,
            }
            for r in results
        },
        "plotly": build_report["plotly"],
        "constraints": {
            "offline_self_contained_html": True,
            "runtime_network_dependencies": [],
            "external_fonts_tiles_cdns": False,
            "live_llm_or_network_ai": False,
            "deterministic_farm_insights_from_validated_payload": True,
            "farmer_facing_developer_content_removed": True,
            "raw_reproduction_datasets_included": False,
            "historical_boundaries_included": False,
            "rendered_visual_accessibility_gate": results[0]["report"]["rendered_visual_accessibility_gate"],
        },
        "limitations": results[0]["provenance"]["limitations"],
    }
    (package_dir / "provenance.json").write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    readme_text = f"""# Row Crop Intelligence Dashboard — submission package

Portable, offline, self-contained Plotly.js static HTML dashboards generated
from validated runtime tables for the six farms (Brentwood, Caroleese, Kanoona,
Rio, Tullokan / Dalkeith and Woodlands) plus the all-farms view.

## Open the dashboard

**Primary entry point:** open `row_crop_intelligence_dashboard_all.html`
first. It provides the all-farms view with a sticky farm/season selector.

Open any HTML file directly in a modern browser (`file://` works; no server,
CDN, map tiles or network connection required):

- `row_crop_intelligence_dashboard_all.html` — **primary all-farms
  dashboard** with a sticky farm/season selector.
- `row_crop_intelligence_dashboard_<farm_slug>.html` — individual farm views for
  `brentwood`, `caroleese`, `kanoona`, `rio`, `tullokan`, `woodlands`.

Use the compact sticky header to change farm and season. Changes update every
section consistently without reloading the page.

## Sections

1. **Your farm at a glance** — four KPIs calculated from the selected farm and
   season (managed area, active farms, paddocks, crop types excluding pasture),
   crop-mix donut excluding historical pasture, stacked annual crop area, and
   crop-coloured interactive farm maps with paddock hover details. Farms without
   a record in the selected season are identified explicitly.
2. **Crop history** — crop area by season (hectares or percentage), colour-coded
   rotation timeline with crop legend toggling and reset, historical sowing
   calendar dot plot (crop/variety toggle, actual recorded dates), and an
   expandable searchable/filterable paddock records table. Historical pasture
   appears here and nowhere else in the farmer-facing interface.
3. **Crop development** — vegetation development (NDVI) first, with farm,
   season, crop and up to three compatible paddock controls on actual satellite
   observation dates with 30-day gap breaks; then within-paddock variability
   (HVVI) for 0–59, 60–119 and 120–179 days after sowing with map, dot plot,
   availability statement and paddock table. Missing paddocks stay visible and
   are never zero-filled. Established pasture analysis is not shown in the
   farmer-facing Crop development view.
4. **Climate & landscape** — seasonal weather (growing-season or calendar-year
   rainfall, monthly rainfall and monthly temperature, with partial-period labels
   such as December 2026), a four-panel field-season hero (paddock NDVI with
   percentile band and gap/excluded-observation breaks, daily rainfall with
   cumulative rainfall on a secondary right axis, daily temperature range with
   30 °C and 0 °C reference lines, and cumulative growing degree days from
   recorded sowing with days-after-sowing hover/end context) with up to six
   threshold-based descriptive event callouts, and soil and terrain (discrete
   soil depth profiles, property-specific titles/units, farm unweighted average
   of paddock estimates alongside the selected paddock, mapped paddock soil
   estimates).
5. **Farm insights** — one prominent evidence-led feature insight plus up to
   four supporting cards, all computed from the validated embedded payload for
   the selected farm and season. Cards show a plain-English headline, actual
   figure or small chart, observed pattern, practical investigation
   consideration and a link to the relevant view. No live LLM or external AI
   service is used.

## Palette and interface

Navy `#02163B` / deep navy `#20346C`, mint `#1FC287` / soft mint `#DDF5EC`,
page `#F4F7FB`, white cards `#FFFFFF`, text `#0B1B34`, secondary text
`#4A5B73`, borders `#D9E2EC`; crop colours Wheat `#20346C`, Canola `#1FC287`,
Barley `#F5B700`, Narrow Leaf Lupin `#EF8275`, Faba Bean `#8A8AC4`, historical
pasture `#B7C1CC`; rainfall `#5794D0`, temperature coral `#EF8275`. Solid fills
only, system sans-serif fonts, no external fonts/assets.

## Interpretation and limitations

- HVVI measures variation in vegetation greenness within a paddock. Greater
  variability does not necessarily mean poorer crop health.
- Mapped soil estimates provide general guidance and should be checked against
  soil sampling. Terrain and soil maps are approximate and are not a drainage or
  erosion diagnosis.
- Climate data are farm-level SILO context, not paddock measurements; the
  linked rainfall/NDVI chart does not imply causation.
- Historical sowing dates are records, not an optimal sowing window.
- Farm insights are descriptive observations for investigation; they are not
  yield, profit, crop-health or fertiliser recommendations.
- Missing or insufficient records remain visible and are never zero-filled.

## Package contents

- Seven self-contained HTML dashboards (primary all-farms view plus six farm
  views).
- `README.md` (this file), `SUPPLEMENTARY_DASHBOARD_INFORMATION.md` and
  `AI_USAGE.md`.
- `build_report.json` — build manifest, primary entry point, view SHA-256
  hashes and Plotly.js provenance.
- `provenance.json` — source summary, hashes and constraints.
- `{PLOTLY_LICENSE_FILENAME}` and `plotly-3.3.1.SHA256SUMS.txt` — pinned
  Plotly.js v{PLOTLY_VERSION} MIT licence and SHA-256 (embedded JS SHA-256
  `{PLOTLY_JS_SHA256}`).

No raw reproduction datasets or historical boundaries are included. Full
derived tables, caches, reports and geometry caches remain in the runtime
namespace outside Git. Source, analytical and dashboard tests are recorded in
the skill documentation. **Assurance status:** manual rendered visual review of
the Stage 4A/4B dashboard was accepted on 22 December 2026; automated
real-browser regression across all five sections and seven views (desktop and
mobile) is complete, subject to final verification; a comprehensive human
accessibility assessment has not been performed and formal WCAG certification
is not claimed, so the combined visual/accessibility gate is not fully passed.
"""
    (package_dir / "README.md").write_text(readme_text, encoding="utf-8")
    return package_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-root", default=None, help="Shared runtime root (optional)")
    parser.add_argument(
        "--farm",
        default="all",
        choices=["all", *FARM_SLUGS],
        help="Farm scope to build: all farms or one farm slug (default: all)",
    )
    parser.add_argument(
        "--build-all-views",
        action="store_true",
        help="Build all-farm and all six individual farm HTML views",
    )
    parser.add_argument(
        "--export-package",
        action="store_true",
        help="Build all views and export the portable submission package",
    )
    args = parser.parse_args(argv)
    paths = resolve_runtime_paths(args.runtime_root)

    if args.export_package:
        results = build_all_views(paths)
        package_dir = export_submission_package(paths, results)
        print(f"Built {len(results)} dashboard views")
        for result in results:
            report = result["report"]
            print(
                f"  {report['html_relative_path']}  {report['html_size_bytes']} bytes  "
                f"sha256={report['html_sha256']}"
            )
        print(f"Submission package: {package_dir}")
        return 0
    if args.build_all_views:
        results = build_all_views(paths)
        print(f"Built {len(results)} dashboard views")
        for result in results:
            report = result["report"]
            print(
                f"  {report['html_relative_path']}  {report['html_size_bytes']} bytes  "
                f"sha256={report['html_sha256']}"
            )
        return 0

    result = build_dashboard(paths, farm_scope=args.farm)
    report = result["report"]
    print(
        f"Built {report['html_relative_path']}  {report['html_size_bytes']} bytes  "
        f"sha256={report['html_sha256']}"
    )
    print(f"Report: {result['report_path']}")
    print(f"Provenance: {result['provenance_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
