#!/usr/bin/env python3
"""Stage the authoritative workbook and historical boundaries into runtime.

The farmer workbook and the Assignment 2 historical shapefiles are copied into
the project namespace under ``${DATA_PIPELINE_DATA_ROOT}/row-crop-intelligence-dashboard/inputs``
(outside Git). Originals are never modified. A SHA-256 record and source
provenance are written to ``inputs/provenance.json``.

Existing data-pipeline inputs, manifests and outputs are referenced read-only;
this script never writes inside the data-pipeline tree.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from common import (  # noqa: E402
    add_runtime_args,
    read_json,
    require_runtime_inputs,
    resolve_runtime_paths,
    sha256_file,
    utc_now,
    write_json,
)

BOUNDARY_YEARS = (2022, 2023, 2024, 2025)
BOUNDARY_SUFFIXES = {".shp", ".shx", ".dbf", ".prj", ".cpg", ".sbn", ".sbx", ".qix"}


def _sha_map(directory: Path) -> dict[str, dict[str, object]]:
    files: dict[str, dict[str, object]] = {}
    for item in sorted(directory.iterdir()):
        if item.is_file() and item.suffix.lower() in BOUNDARY_SUFFIXES:
            files[item.name] = {
                "sha256": sha256_file(item),
                "size_bytes": item.stat().st_size,
            }
    return files


def stage_workbook(
    paths,
    source: str | Path | None,
    provenance: dict,
    force: bool = False,
) -> dict:
    dest = paths.workbook_path
    existing = provenance.get("workbook")
    if source is None:
        if not dest.exists():
            raise SystemExit(
                f"no staged workbook at {dest}; pass --workbook-source to stage it"
            )
        digest = sha256_file(dest)
        if existing:
            if existing.get("staged_sha256") != digest:
                raise SystemExit(
                    f"staged workbook hash mismatch at {dest}; re-stage with --workbook-source --force"
                )
            return existing
        record = {
            "staged_path": "inputs/Planting dates.xlsx",
            "source_path": None,
            "source_sha256": digest,
            "staged_sha256": digest,
            "size_bytes": dest.stat().st_size,
            "staged_at_utc": utc_now(),
            "note": "Workbook was already staged; source path not supplied in this run.",
        }
        provenance["workbook"] = record
        return record

    src = Path(source).expanduser().resolve()
    if not src.is_file():
        raise SystemExit(f"workbook source not found: {src}")
    source_hash = sha256_file(src)
    if dest.exists() and not force:
        if sha256_file(dest) != source_hash:
            raise SystemExit(
                f"staged workbook at {dest} differs from {src}; pass --force to replace it"
            )
        staged_hash = sha256_file(dest)
        staged_at = existing.get("staged_at_utc") if existing else utc_now()
        action = "reused_existing_copy_hash_matches"
    else:
        paths.inputs_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        staged_hash = sha256_file(dest)
        if staged_hash != source_hash:
            raise SystemExit("copy verification failed for workbook")
        staged_at = utc_now()
        action = "copied"

    # The original is never written or modified.
    if sha256_file(src) != source_hash:
        raise SystemExit("workbook original changed during staging")
    record = {
        "staged_path": "inputs/Planting dates.xlsx",
        "source_path": str(src),
        "source_sha256": source_hash,
        "staged_sha256": staged_hash,
        "size_bytes": dest.stat().st_size,
        "staged_at_utc": staged_at,
        "original_modified": False,
        "action": action,
        "note": (
            "Authoritative farmer-supplied workbook copied read-only into the "
            "runtime project namespace; original left untouched."
        ),
    }
    provenance["workbook"] = record
    return record


def stage_historical_boundaries(
    paths,
    source_root: str | Path | None,
    provenance: dict,
    force: bool = False,
) -> dict:
    dest_root = paths.historical_boundaries_dir
    existing = provenance.get("historical_boundaries", {})
    src_root = Path(source_root).expanduser().resolve() if source_root else None
    if src_root is not None and not src_root.is_dir():
        raise SystemExit(f"historical source root not found: {src_root}")

    records: dict[str, dict] = {}
    for year in BOUNDARY_YEARS:
        year_name = f"au_shp_{year}"
        dest_dir = dest_root / year_name
        src_dir = (src_root / year_name) if src_root is not None else None
        if src_dir is not None:
            if not src_dir.is_dir():
                raise SystemExit(f"historical boundary directory not found: {src_dir}")
            source_files = _sha_map(src_dir)
            if not any(name.endswith(".shp") for name in source_files):
                raise SystemExit(f"no shapefile found in {src_dir}")
            dest_exists = dest_dir.is_dir() and _sha_map(dest_dir) == source_files
            if dest_exists and not force:
                action = "reused_existing_copy_hash_matches"
            else:
                if dest_dir.exists():
                    shutil.rmtree(dest_dir)
                dest_dir.mkdir(parents=True, exist_ok=True)
                for item in sorted(src_dir.iterdir()):
                    if item.is_file() and item.suffix.lower() in BOUNDARY_SUFFIXES:
                        shutil.copy2(item, dest_dir / item.name)
                action = "copied"
            staged_files = _sha_map(dest_dir)
            if staged_files != source_files:
                raise SystemExit(f"boundary copy verification failed for {year_name}")
            records[year_name] = {
                "source_dir": str(src_dir),
                "staged_dir": f"inputs/historical_boundaries/{year_name}",
                "files": staged_files,
                "staged_at_utc": utc_now(),
                "action": action,
                "original_modified": False,
            }
        else:
            if not dest_dir.is_dir():
                raise SystemExit(
                    f"no staged historical boundaries for {year_name} at {dest_dir}; "
                    "pass --historical-source-root to stage them"
                )
            staged_files = _sha_map(dest_dir)
            if not any(name.endswith(".shp") for name in staged_files):
                raise SystemExit(f"no shapefile found in staged {dest_dir}")
            prior = existing.get(year_name, {})
            if prior.get("files") and prior.get("files") != staged_files:
                raise SystemExit(
                    f"staged boundary hashes for {year_name} do not match provenance"
                )
            records[year_name] = {
                "source_dir": prior.get("source_dir"),
                "staged_dir": f"inputs/historical_boundaries/{year_name}",
                "files": staged_files,
                "staged_at_utc": prior.get("staged_at_utc") or utc_now(),
                "action": "reused_existing_copy",
                "original_modified": False,
            }

    provenance["historical_boundaries"] = records
    return records


def run(runtime_root=None, workbook_source=None, historical_source_root=None, force=False) -> dict:
    paths = resolve_runtime_paths(runtime_root)
    require_runtime_inputs(paths)
    paths.ensure_project_dirs()
    provenance_path = paths.inputs_dir / "provenance.json"
    provenance = read_json(provenance_path) if provenance_path.exists() else {}
    provenance["project_namespace"] = str(paths.project_root)
    provenance["shared_runtime_root"] = str(paths.shared_root)
    provenance["data_pipeline_reference"] = {
        "path": str(paths.farms_root),
        "access": "read_only",
        "note": (
            "Existing data-pipeline grower inputs, manifests and derived outputs "
            "are read but never modified by this subskill."
        ),
    }
    workbook_record = stage_workbook(paths, workbook_source, provenance, force=force)
    boundaries_record = stage_historical_boundaries(
        paths, historical_source_root, provenance, force=force
    )
    provenance["updated_at_utc"] = utc_now()
    write_json(provenance, provenance_path)
    print(
        f"workbook: {workbook_record['staged_path']} "
        f"sha256={workbook_record['staged_sha256']} ({workbook_record.get('action')})"
    )
    print(
        "historical boundaries: "
        + ", ".join(sorted(boundaries_record))
        + f" -> {paths.historical_boundaries_dir}"
    )
    return provenance


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_runtime_args(parser, include_force=True)
    parser.add_argument(
        "--workbook-source",
        default=None,
        help="Path to the authoritative 'Planting dates.xlsx' if staging is needed",
    )
    parser.add_argument(
        "--historical-source-root",
        default=None,
        help="Directory containing au_shp_2022 ... au_shp_2025 shapefile folders",
    )
    args = parser.parse_args(argv)
    run(
        runtime_root=args.runtime_root,
        workbook_source=args.workbook_source,
        historical_source_root=args.historical_source_root,
        force=args.force,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
