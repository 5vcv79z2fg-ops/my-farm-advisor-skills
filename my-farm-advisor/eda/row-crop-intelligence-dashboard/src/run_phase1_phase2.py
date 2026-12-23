#!/usr/bin/env python3
"""Run the Phase 1/2 data build for the Row Crop Intelligence Dashboard.

Order:
1. build_crop_history.py  (canonical workbook rules, geometry, areas)
2. build_ndvi_acquisitions.py  (per-acquisition NDVI extractor + cache)
3. build_hvvi.py  (DAS 60-day spatial HVVI, established-pasture calendar HVVI)
4. build_environment.py  (SILO climate context, SLGA/ASF soil, DSM terrain)
5. build_relationships.py  (descriptive crop summaries, exploratory associations)

Inputs (workbook + historical boundaries) must first be staged with
``prepare_inputs.py`` into the dedicated runtime namespace. Existing
data-pipeline inputs, manifests and outputs are read-only.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build_crop_history  # noqa: E402
import build_environment  # noqa: E402
import build_hvvi  # noqa: E402
import build_ndvi_acquisitions  # noqa: E402
import build_relationships  # noqa: E402
from common import (  # noqa: E402
    THRESHOLD_CONTRACT,
    add_runtime_args,
    require_runtime_inputs,
    resolve_runtime_paths,
    sha256_file,
    utc_now,
    write_json,
)


def _table_manifest(paths) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for table in sorted(paths.tables_dir.glob("*.csv")):
        # Count rows quickly without loading full tables twice.
        with table.open("r", encoding="utf-8") as handle:
            header = handle.readline().rstrip("\n")
            n_rows = sum(1 for _ in handle)
        columns = header.split(",") if header else []
        entries.append(
            {
                "table": table.name,
                "rows": int(n_rows),
                "columns": columns,
                "size_bytes": int(table.stat().st_size),
                "sha256": sha256_file(table),
            }
        )
    return entries


def run(runtime_root=None, force: bool = False) -> dict:
    paths = resolve_runtime_paths(runtime_root)
    require_runtime_inputs(paths)
    provenance = paths.inputs_dir / "provenance.json"
    if not provenance.exists() or not paths.workbook_path.exists():
        raise SystemExit(
            "runtime inputs are not staged; run prepare_inputs.py with "
            "--workbook-source and --historical-source-root first"
        )

    crop_history = build_crop_history.run(runtime_root=runtime_root)
    ndvi = build_ndvi_acquisitions.run(runtime_root=runtime_root, force=force)
    hvvi = build_hvvi.run(runtime_root=runtime_root)
    environment = build_environment.run(runtime_root=runtime_root)
    relationships = build_relationships.run(runtime_root=runtime_root)

    generated_at = utc_now()
    manifest = {
        "generated_at_utc": generated_at,
        "project_root": str(paths.project_root),
        "shared_runtime_root": str(paths.shared_root),
        "data_pipeline_root": str(paths.data_pipeline_root),
        "data_pipeline_access": "read_only",
        "workbook_provenance": str(provenance.relative_to(paths.project_root)),
        "threshold_contract": THRESHOLD_CONTRACT,
        "tables": _table_manifest(paths),
    }
    write_json(manifest, paths.reports_dir / "table_manifest.json")

    summary = {
        "generated_at_utc": generated_at,
        "phase_scope": "Phase 1 and Phase 2 data build only; no Phase 3 dashboard code",
        "project_root": str(paths.project_root),
        "data_pipeline_root": str(paths.data_pipeline_root),
        "data_pipeline_access": "read_only",
        "crop_history": crop_history,
        "ndvi_acquisitions": ndvi,
        "hvvi": hvvi,
        "environment": environment,
        "relationships": relationships,
        "outputs": {
            "tables_dir": str(paths.tables_dir),
            "cache_dir": str(paths.cache_dir),
            "reports_dir": str(paths.reports_dir),
            "table_manifest": str(paths.reports_dir / "table_manifest.json"),
            "n_tables": len(manifest["tables"]),
        },
        "no_phase3_dashboard_code_written": True,
        "no_commit_made_by_pipeline": True,
    }
    write_json(summary, paths.reports_dir / "phase1_phase2_run_summary.json")
    print(f"Phase 1/2 build complete: {len(manifest['tables'])} tables in {paths.tables_dir}")
    print(f"run summary: {paths.reports_dir / 'phase1_phase2_run_summary.json'}")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_runtime_args(parser, include_force=True)
    args = parser.parse_args(argv)
    run(runtime_root=args.runtime_root, force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
