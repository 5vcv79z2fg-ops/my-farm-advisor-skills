#!/usr/bin/env python3
"""Build the canonical managed crop-history, geometry and area tables.

Rules (approved in Phase 0 and carried into Phase 2):

* The farmer workbook ``Planting dates.xlsx`` is authoritative for crop,
  variety and sowing date.
* Management terms apply: Brentwood from 2024, Woodlands from 2025, Rio through
  2025, all other farms 2022-2026.
* 2022-2024 use the Assignment 2 historical shapefile geometry (including the
  split Kanoona sub-paddocks). 2025-2026 use the current runtime boundary.
* The three Kanoona merged-child workbook rows in 2025-2026 are verified
  duplicates of their parent and are not counted as separate field-years.
* Areas are measured from geometry in EPSG:3577. Shapefile text ``area``
  attributes are never used for area totals.
* All pasture carries the label ``Pasture – Annual Pasture``. Established
  pasture has a null sowing date and status
  ``sowing_date_not_applicable_established_pasture``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from common import (  # noqa: E402
    ESTABLISHED_PASTURE_STATUS,
    FARM_SLUG_TO_LABEL,
    FARM_SLUG_TO_ZONE,
    FARM_SLUGS,
    HISTORICAL_BOUNDARY_YEARS,
    SPLIT_NAMES,
    SPLITS,
    WORKBOOK_FARM_TO_SLUG,
    YEARS,
    add_runtime_args,
    canonical_crop_label,
    classify_pasture,
    das_hvvi_exclusion_reason,
    read_json,
    require_runtime_inputs,
    resolve_runtime_paths,
    sha256_file,
    sowing_date_status_for,
    under_management,
    write_csv,
)


# ---------------------------------------------------------------------------
# Workbook parsing (stdlib only; openpyxl is not installed in the runtime)
# ---------------------------------------------------------------------------


def _excel_serial_to_date(value: str) -> dt.date | None:
    if value is None or str(value).strip() == "":
        return None
    return dt.date(1899, 12, 30) + dt.timedelta(days=int(float(value)))


def parse_workbook(xlsx_path: Path) -> pd.DataFrame:
    """Parse the six-farm by five-year workbook into 180 field-year cells."""

    ns = {"a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(xlsx_path) as archive:
        shared = [
            "".join(
                node.text or ""
                for node in si.iter(
                    "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"
                )
            )
            for si in ET.fromstring(archive.read("xl/sharedStrings.xml")).findall(
                "a:si", ns
            )
        ]

        def cell_value(cell: ET.Element) -> str:
            cell_type = cell.get("t")
            node = cell.find("a:v", ns)
            if node is None:
                return ""
            if cell_type == "s":
                return shared[int(node.text)]
            return node.text or ""

        root = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))

    column_groups = [
        ("D", "E", "F"),
        ("G", "H", "I"),
        ("J", "K", "L"),
        ("M", "N", "O"),
        ("P", "Q", "R"),
    ]
    records: list[dict[str, object]] = []
    rows = root.findall(".//a:sheetData/a:row", ns)[2:]
    for row in rows:
        cells = {
            "".join(ch for ch in cell.get("r", "") if ch.isalpha()): cell_value(cell)
            for cell in row.findall("a:c", ns)
        }
        for year, (date_col, crop_col, variety_col) in zip(YEARS, column_groups):
            sow_date = _excel_serial_to_date(cells.get(date_col, ""))
            records.append(
                {
                    "zone": cells.get("A", ""),
                    "farm_label": cells.get("B", ""),
                    "farm_slug": WORKBOOK_FARM_TO_SLUG.get(cells.get("B", "")),
                    "paddock": cells.get("C", ""),
                    "year": year,
                    "sowing_date": sow_date.strftime("%Y-%m-%d") if sow_date else "",
                    "crop_workbook": cells.get(crop_col, "").strip(),
                    "variety": cells.get(variety_col, "").strip(),
                }
            )
    df = pd.DataFrame(records)
    unknown = sorted(df.loc[df["farm_slug"].isna(), "farm_label"].unique())
    if unknown:
        raise ValueError(f"Unmapped workbook farm label(s): {unknown}")
    if len(df) != 180:
        raise ValueError(f"Expected 180 workbook field-year cells, parsed {len(df)}")
    return df


# ---------------------------------------------------------------------------
# Runtime fields and historical geometry
# ---------------------------------------------------------------------------


def load_runtime_fields(paths):
    """Return runtime field identity and measured areas (33 fields)."""

    import geopandas as gpd

    rows: list[dict[str, object]] = []
    for farm_slug in FARM_SLUGS:
        farm_dir = paths.farms_root / farm_slug
        names = pd.read_csv(farm_dir / "manifests" / "field-names.csv", dtype={"field_id": str})
        names["field_id"] = names["field_id"].astype(str)
        boundaries = gpd.read_file(farm_dir / "boundary" / "field_boundaries.geojson")
        boundaries["field_id"] = boundaries["field_id"].astype(str)
        if boundaries.crs is not None:
            boundaries = boundaries.to_crs("EPSG:3577")
        boundaries["area_ha_runtime"] = boundaries.geometry.area / 1e4
        merged = boundaries[["field_id", "area_ha_runtime"]].merge(
            names[["field_id", "paddock_name", "farm", "farm_slug", "region"]],
            on="field_id",
            how="left",
        )
        for row in merged.itertuples(index=False):
            rows.append(
                {
                    "farm_slug": farm_slug,
                    "farm_label": FARM_SLUG_TO_LABEL[farm_slug],
                    "zone": FARM_SLUG_TO_ZONE[farm_slug],
                    "field_id": str(row.field_id),
                    "paddock": str(row.paddock_name),
                    "area_ha_runtime": round(float(row.area_ha_runtime), 4),
                }
            )
    fields = pd.DataFrame(rows)
    if fields["field_id"].duplicated().any():
        raise ValueError("Duplicate runtime field_id across farms")
    return fields


def load_historical_boundaries(paths):
    """Measured areas and attribute areas for 2022-2025 Assignment 2 shapefiles."""

    import geopandas as gpd

    out: dict[int, pd.DataFrame] = {}
    for year in (2022, 2023, 2024, 2025):
        shp_dir = paths.historical_boundaries_dir / f"au_shp_{year}"
        shp_files = sorted(shp_dir.glob("*.shp"))
        if len(shp_files) != 1:
            raise ValueError(f"Expected one shapefile in {shp_dir}, found {len(shp_files)}")
        frame = gpd.read_file(shp_files[0])
        frame["farm_slug"] = frame["property_n"].map(
            {
                "Brentwood (lease)": "brentwood",
                "Caroleese": "caroleese",
                "Kanoona": "kanoona",
                "Rio (lease)": "rio",
                "Tullokan / Dalkeith": "tullokan",
                "Woodlands (lease)": "woodlands",
            }
        )
        if frame["farm_slug"].isna().any():
            bad = sorted(frame.loc[frame["farm_slug"].isna(), "property_n"].unique())
            raise ValueError(f"Unmapped shapefile farms in {year}: {bad}")
        if frame.crs is not None:
            frame = frame.to_crs("EPSG:3577")
        frame["area_ha_measured"] = frame.geometry.area / 1e4
        attr_text = frame["area"].astype(str).str.replace(" ha", "", regex=False)
        frame["area_ha_attribute"] = pd.to_numeric(attr_text, errors="coerce")
        out[year] = frame[["farm_slug", "name", "area_ha_measured", "area_ha_attribute"]].rename(
            columns={"name": "paddock"}
        )
    return out


# ---------------------------------------------------------------------------
# Canonical history construction
# ---------------------------------------------------------------------------


def add_scope_status(workbook: pd.DataFrame) -> pd.DataFrame:
    records = workbook.copy()
    records["under_management"] = [
        under_management(farm, int(year))
        for farm, year in zip(records["farm_slug"], records["year"])
    ]
    statuses: list[str] = []
    for row in records.itertuples(index=False):
        if not row.under_management:
            statuses.append("out_of_management_scope")
        elif (
            int(row.year) >= 2025
            and row.farm_slug == "kanoona"
            and row.paddock in SPLITS
        ):
            statuses.append("merged_child_duplicate_not_counted")
        elif (
            int(row.year) <= 2024
            and row.farm_slug == "kanoona"
            and row.paddock in SPLIT_NAMES
        ):
            statuses.append("managed_physical_record_historical_split")
        else:
            statuses.append("managed_physical_record")
    records["scope_status"] = statuses
    return records


def validate_merged_child_duplicates(workbook: pd.DataFrame) -> pd.DataFrame:
    checks: list[dict[str, object]] = []
    for child, parent in SPLITS.items():
        for year in (2025, 2026):
            child_rows = workbook[
                (workbook["farm_slug"] == "kanoona")
                & (workbook["paddock"] == child)
                & (workbook["year"] == year)
            ]
            parent_rows = workbook[
                (workbook["farm_slug"] == "kanoona")
                & (workbook["paddock"] == parent)
                & (workbook["year"] == year)
            ]
            if len(child_rows) != 1 or len(parent_rows) != 1:
                raise ValueError(
                    f"Expected one child and parent workbook row for {child}/{parent} {year}"
                )
            c = child_rows.iloc[0]
            p = parent_rows.iloc[0]
            same = (
                c["crop_workbook"] == p["crop_workbook"]
                and c["variety"] == p["variety"]
                and str(c["sowing_date"]) == str(p["sowing_date"])
            )
            if not same:
                raise ValueError(
                    f"Merged child row {child} {year} does not match parent {parent}; "
                    "refusing to treat it as a duplicate"
                )
            checks.append(
                {
                    "year": year,
                    "child_paddock": child,
                    "parent_paddock": parent,
                    "same_crop_variety_sowing_date_as_parent": same,
                    "crop_workbook": c["crop_workbook"],
                    "variety": c["variety"],
                    "sowing_date": c["sowing_date"],
                    "handling": "duplicate_not_counted_as_field_year",
                }
            )
    return pd.DataFrame(checks)


def build_managed_history(
    workbook: pd.DataFrame,
    runtime_fields: pd.DataFrame,
    historical: dict[int, pd.DataFrame],
) -> pd.DataFrame:
    physical = workbook[
        [
            under_management(farm, int(year))
            for farm, year in zip(workbook["farm_slug"], workbook["year"])
        ]
    ].copy()
    duplicate_mask = (
        (physical["year"] >= 2025)
        & (physical["farm_slug"] == "kanoona")
        & (physical["paddock"].isin(SPLITS.keys()))
    )
    physical = physical[~duplicate_mask].copy()

    runtime_lookup = {
        (row.farm_slug, row.paddock): row
        for row in runtime_fields.itertuples(index=False)
    }
    historical_lookup = {
        year: {
            (row.farm_slug, row.paddock): row
            for row in frame.itertuples(index=False)
        }
        for year, frame in historical.items()
    }

    rows: list[dict[str, object]] = []
    for row in physical.itertuples(index=False):
        year = int(row.year)
        farm_slug = str(row.farm_slug)
        paddock = str(row.paddock)
        source_paddock = SPLITS.get(paddock, paddock)
        runtime_row = runtime_lookup.get((farm_slug, source_paddock))
        if runtime_row is None:
            raise ValueError(f"No runtime field for {farm_slug}/{paddock} ({year})")

        if year in HISTORICAL_BOUNDARY_YEARS:
            hist_row = historical_lookup[year].get((farm_slug, paddock))
            if hist_row is None:
                raise ValueError(
                    f"No historical geometry for {farm_slug}/{paddock} in {year}"
                )
            area_ha = float(hist_row.area_ha_measured)
            boundary_source = f"assignment2_shapefile_{year}"
        else:
            area_ha = float(runtime_row.area_ha_runtime)
            boundary_source = "runtime_boundary"

        if (
            year <= 2024
            and farm_slug == "kanoona"
            and paddock in SPLIT_NAMES
        ):
            unit_key = f"kanoona:historical:{paddock}"
        else:
            unit_key = str(runtime_row.field_id)

        crop_workbook = "" if pd.isna(row.crop_workbook) else str(row.crop_workbook)
        sowing_date = "" if pd.isna(row.sowing_date) else str(row.sowing_date)
        pasture_class = classify_pasture(crop_workbook, sowing_date)
        rows.append(
            {
                "zone": FARM_SLUG_TO_ZONE[farm_slug],
                "farm_slug": farm_slug,
                "farm_label": FARM_SLUG_TO_LABEL[farm_slug],
                "year": year,
                "paddock": paddock,
                "unit_key": unit_key,
                "runtime_field_id": str(runtime_row.field_id),
                "area_ha": round(area_ha, 4),
                "crop_history": canonical_crop_label(crop_workbook),
                "crop_workbook": crop_workbook,
                "variety": "" if pd.isna(row.variety) else str(row.variety),
                "sowing_date": sowing_date,
                "sowing_date_status": sowing_date_status_for(pasture_class),
                "pasture_class": pasture_class,
                "das_hvvi_eligible": pasture_class == "sown_crop",
                "das_hvvi_exclusion_reason": das_hvvi_exclusion_reason(pasture_class),
                "boundary_source": boundary_source,
            }
        )
    history = pd.DataFrame(rows).sort_values(
        ["farm_slug", "year", "paddock"], kind="stable"
    ).reset_index(drop=True)
    if len(history) != 164:
        raise ValueError(f"Expected 164 managed physical field-years, got {len(history)}")
    return history


def build_area_outputs(history: pd.DataFrame, workbook_records: pd.DataFrame, historical) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    # Season area by year
    season_rows: list[dict[str, object]] = []
    for year in YEARS:
        sub = history[history["year"] == year]
        season_rows.append(
            {
                "year": year,
                "managed_farms": int(sub["farm_slug"].nunique()),
                "physical_units": int(len(sub)),
                "sown_crop_records": int((sub["pasture_class"] == "sown_crop").sum()),
                "established_pasture_records": int(
                    (sub["pasture_class"] == "established_pasture").sum()
                ),
                "sown_pasture_records": int((sub["pasture_class"] == "sown_pasture").sum()),
                "managed_area_ha": round(float(sub["area_ha"].sum()), 4),
            }
        )
    by_year = pd.DataFrame(season_rows)

    crop_rows: list[dict[str, object]] = []
    for (year, crop), group in history.groupby(["year", "crop_history"], sort=True):
        crop_rows.append(
            {
                "year": int(year),
                "crop_history": crop,
                "field_years": int(len(group)),
                "area_ha": round(float(group["area_ha"].sum()), 4),
            }
        )
    by_crop_year = pd.DataFrame(crop_rows)

    # Boundary reconnaissance checks
    recon: list[dict[str, object]] = []
    for row in by_year.itertuples(index=False):
        recon.append(
            {
                "check_type": "managed_season_area",
                "label": str(row.year),
                "n_fields": int(row.physical_units),
                "measured_area_ha": round(float(row.managed_area_ha), 2),
                "comparison_area_ha": np.nan,
                "difference_ha": np.nan,
                "note": "measured EPSG:3577 geometry; out-of-management farms excluded",
            }
        )
    for year in (2022, 2023, 2024, 2025):
        frame = historical[year]
        measured = float(frame["area_ha_measured"].sum())
        attribute = float(frame["area_ha_attribute"].sum())
        max_abs = float((frame["area_ha_measured"] - frame["area_ha_attribute"]).abs().max())
        recon.append(
            {
                "check_type": "shapefile_area_attribute",
                "label": f"AU shapefile {year}",
                "n_fields": int(len(frame)),
                "measured_area_ha": round(measured, 2),
                "comparison_area_ha": round(attribute, 2),
                "difference_ha": round(measured - attribute, 2),
                "note": (
                    f"shapefile has {len(frame)} fields; text area attribute differs "
                    f"from measured EPSG:3577 geometry (max single-field abs diff {max_abs:.2f} ha)"
                ),
            }
        )
    for parent, child in [
        ("Copperbella", "Copperbella Creek"),
        ("Lane Lucerne", "Hayshed"),
        ("Oat Paddock", "House"),
    ]:
        merged_row = history[
            (history["year"] == 2025)
            & (history["farm_slug"] == "kanoona")
            & (history["paddock"] == parent)
        ]
        old_2022 = historical[2022]
        old_sum = float(
            old_2022[
                (old_2022["farm_slug"] == "kanoona")
                & (old_2022["paddock"].isin([parent, child]))
            ]["area_ha_measured"].sum()
        )
        merged_area = float(merged_row["area_ha"].iloc[0])
        recon.append(
            {
                "check_type": "merge_geometry_change",
                "label": f"{parent} (2025-26 merged) vs 2022-24 {parent} + {child}",
                "n_fields": 2,
                "measured_area_ha": round(merged_area, 2),
                "comparison_area_ha": round(old_sum, 2),
                "difference_ha": round(merged_area - old_sum, 2),
                "note": (
                    "use historical child geometries for 2022-2024 and merged runtime "
                    "geometry for 2025-2026; count area once"
                ),
            }
        )
    dup_rows = workbook_records[
        (workbook_records["year"] >= 2025)
        & (workbook_records["farm_slug"] == "kanoona")
        & (workbook_records["paddock"].isin(SPLITS.keys()))
    ]
    recon.append(
        {
            "check_type": "merged_child_duplicate_rows",
            "label": "2025-2026 Kanoona merged children",
            "n_fields": int(len(dup_rows)),
            "measured_area_ha": np.nan,
            "comparison_area_ha": np.nan,
            "difference_ha": np.nan,
            "note": (
                "6 workbook child rows verified identical to parent crop/variety/sowing "
                "date and removed from physical field-year counts"
            ),
        }
    )
    return by_year, by_crop_year, pd.DataFrame(recon)


def build_scope_output(workbook_records: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for farm_slug in FARM_SLUGS:
        for year in YEARS:
            wb = workbook_records[
                (workbook_records["farm_slug"] == farm_slug)
                & (workbook_records["year"] == year)
            ]
            managed = history[
                (history["farm_slug"] == farm_slug) & (history["year"] == year)
            ]
            rows.append(
                {
                    "zone": FARM_SLUG_TO_ZONE[farm_slug],
                    "farm_slug": farm_slug,
                    "farm_label": FARM_SLUG_TO_LABEL[farm_slug],
                    "year": year,
                    "in_management_scope": bool(len(managed) > 0),
                    "workbook_rows": int(len(wb)),
                    "managed_physical_records": int(len(managed)),
                    "sown_crop_records": int((managed["pasture_class"] == "sown_crop").sum()),
                    "established_pasture_records": int(
                        (managed["pasture_class"] == "established_pasture").sum()
                    ),
                    "sown_pasture_records": int(
                        (managed["pasture_class"] == "sown_pasture").sum()
                    ),
                    "managed_area_ha": round(float(managed["area_ha"].sum()), 4),
                }
            )
    return pd.DataFrame(rows)


def build_crop_conflicts(paths, workbook_records: pd.DataFrame, runtime_fields: pd.DataFrame) -> pd.DataFrame:
    runtime_names = {
        (row.farm_slug, row.paddock): row.field_id
        for row in runtime_fields.itertuples(index=False)
    }
    old_frames: list[pd.DataFrame] = []
    for farm_slug in FARM_SLUGS:
        frame = pd.read_csv(
            paths.farms_root / farm_slug / "manifests" / "field-crops.csv",
            dtype={"field_id": str},
        )
        frame["farm_slug"] = farm_slug
        frame = frame[["farm_slug", "field_id", "year", "crop"]].rename(
            columns={"crop": "runtime_crop"}
        )
        old_frames.append(frame)
    old = pd.concat(old_frames, ignore_index=True)
    compare = workbook_records.copy()
    compare["field_id"] = [
        runtime_names.get((farm, paddock))
        for farm, paddock in zip(compare["farm_slug"], compare["paddock"])
    ]
    merged = compare.merge(
        old,
        on=["farm_slug", "field_id", "year"],
        how="left",
    )
    conflicts = merged[
        merged["runtime_crop"].notna()
        & (merged["crop_workbook"].fillna("") != merged["runtime_crop"].fillna(""))
    ].copy()
    out = pd.DataFrame(
        {
            "farm_slug": conflicts["farm_slug"],
            "farm_label": conflicts["farm_label"],
            "zone": conflicts["zone"],
            "year": conflicts["year"].astype(int),
            "paddock": conflicts["paddock"],
            "workbook_crop": conflicts["crop_workbook"],
            "runtime_field_crops_crop": conflicts["runtime_crop"],
            "resolution": "workbook_is_authoritative",
        }
    )
    return out.reset_index(drop=True)


def run(runtime_root=None) -> dict:
    paths = resolve_runtime_paths(runtime_root)
    require_runtime_inputs(paths)
    paths.ensure_project_dirs()

    provenance_path = paths.inputs_dir / "provenance.json"
    if provenance_path.exists():
        provenance = read_json(provenance_path)
        recorded = provenance.get("workbook", {}).get("staged_sha256")
        actual = sha256_file(paths.workbook_path)
        if recorded and recorded != actual:
            raise SystemExit(
                f"staged workbook SHA-256 mismatch: provenance {recorded}, file {actual}"
            )
    elif not paths.workbook_path.exists():
        raise SystemExit(
            f"no workbook at {paths.workbook_path}; run prepare_inputs.py first"
        )

    workbook = parse_workbook(paths.workbook_path)
    workbook_records = add_scope_status(workbook)
    duplicate_checks = validate_merged_child_duplicates(workbook)
    runtime_fields = load_runtime_fields(paths)
    historical = load_historical_boundaries(paths)
    history = build_managed_history(workbook, runtime_fields, historical)

    by_year, by_crop_year, recon = build_area_outputs(
        history, workbook_records, historical
    )
    scope = build_scope_output(workbook_records, history)
    conflicts = build_crop_conflicts(paths, workbook_records, runtime_fields)

    write_csv(history, paths.tables_dir / "crop_history_managed.csv")
    write_csv(workbook_records, paths.tables_dir / "workbook_records_all.csv")
    write_csv(scope, paths.tables_dir / "management_scope_by_farm_year.csv")
    write_csv(by_year, paths.tables_dir / "season_area_by_year.csv")
    write_csv(by_crop_year, paths.tables_dir / "season_area_by_crop_year.csv")
    write_csv(recon, paths.tables_dir / "boundary_area_reconciliation.csv")
    write_csv(conflicts, paths.tables_dir / "crop_conflicts_workbook_vs_runtime.csv")
    write_csv(
        duplicate_checks, paths.tables_dir / "merged_child_duplicate_checks.csv"
    )

    counts = history["crop_history"].value_counts().sort_index().to_dict()
    print(
        f"managed field-years: {len(history)} | "
        f"sown crop: {int((history['pasture_class'] == 'sown_crop').sum())} | "
        f"established pasture: {int((history['pasture_class'] == 'established_pasture').sum())} | "
        f"sown pasture: {int((history['pasture_class'] == 'sown_pasture').sum())}"
    )
    print(f"crops: {counts}")
    print(
        "season areas (ha): "
        + ", ".join(
            f"{int(row.year)}={row.managed_area_ha:.1f}"
            for row in by_year.itertuples(index=False)
        )
    )
    print(f"workbook vs runtime crop conflicts resolved to workbook: {len(conflicts)}")
    return {
        "managed_field_years": int(len(history)),
        "sown_crop": int((history["pasture_class"] == "sown_crop").sum()),
        "established_pasture": int((history["pasture_class"] == "established_pasture").sum()),
        "sown_pasture": int((history["pasture_class"] == "sown_pasture").sum()),
        "crop_counts": counts,
        "season_area_ha": {
            str(int(row.year)): float(row.managed_area_ha)
            for row in by_year.itertuples(index=False)
        },
        "conflicts_resolved_to_workbook": int(len(conflicts)),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_runtime_args(parser)
    args = parser.parse_args(argv)
    run(runtime_root=args.runtime_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
