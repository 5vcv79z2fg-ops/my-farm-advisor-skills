#!/usr/bin/env python3
"""Per-acquisition NDVI statistics for one field-year.

The pipeline's monthly NDVI stage keeps one scene per month and discards the
rest, but every downloaded scene already has its NDVI raster on disk. For a
single field-year that throws away roughly half the observations, and the ones
discarded are exactly the acquisitions that fall between the monthly picks.

This script re-reads every on-disk NDVI raster for a field and reports the
paddock statistics per acquisition, so a dashboard can plot the true sampling
density instead of implying one observation per month.

Read-only with respect to the runtime tree: it writes only where ``--out``
points. Statistics use the same polygon mask and the same masked-pixel rules as
``data-pipeline/src/scripts/au/build_au_ndvi.py``, so the subset of rows that
the monthly stage selected reproduces ``ndvi_monthly_stats.csv`` exactly.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.warp import transform_geom
from shapely.geometry import shape

CSV_COLUMNS = (
    "field_id",
    "farm_slug",
    "year",
    "month",
    "scene_date",
    "scene_id",
    "tile_cloud_cover",
    "selected_monthly",
    "ndvi_median",
    "ndvi_p10",
    "ndvi_p90",
    "n_px",
    "polygon_px",
    "valid_fraction",
    "masked_fraction",
)


def resolve_runtime_root(explicit: str | None) -> Path:
    """Locate the data-pipeline runtime tree that holds the NDVI rasters."""
    if explicit:
        return Path(explicit).expanduser().resolve()
    shared = os.environ.get("DATA_PIPELINE_DATA_ROOT", "").strip()
    if not shared:
        raise SystemExit(
            "DATA_PIPELINE_DATA_ROOT is not set; pass --data-root or export it"
        )
    return (Path(shared).expanduser() / "data-pipeline").resolve()


def load_polygon(path: Path):
    with path.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    feature = payload["features"][0] if "features" in payload else payload
    return shape(feature["geometry"])


def _mask_for(dataset: rasterio.DatasetReader, geom) -> np.ndarray:
    """Rasterise the paddock polygon onto a scene's grid."""
    projected = geom
    if dataset.crs is not None and dataset.crs.to_string() != "EPSG:4326":
        projected = shape(
            transform_geom("EPSG:4326", dataset.crs, geom.__geo_interface__)
        )
    return rasterize(
        [(projected, 1)],
        out_shape=(dataset.height, dataset.width),
        transform=dataset.transform,
        fill=0,
        all_touched=False,
        dtype="uint8",
    ).astype(bool)


def scene_stats(ndvi_path: Path, geom) -> dict[str, float | int]:
    """Paddock median/percentiles plus visible and masked fractions.

    Mirrors ``build_au_ndvi._polygon_values``: NDVI is read as a masked array,
    the SCL-masked pixels are already NaN, and the visible fraction compares the
    surviving paddock pixels with the polygon's own pixel count.
    """
    with rasterio.open(ndvi_path) as dataset:
        data = dataset.read(1, masked=True)
        mask = _mask_for(dataset, geom)
        polygon_px = int(mask.sum())
        values = np.asarray(data[mask].compressed(), dtype="float64")
        total = int(dataset.height * dataset.width)
        finite = int(np.isfinite(np.asarray(data.filled(np.nan), dtype="float64")).sum())

    values = values[np.isfinite(values)]
    masked_fraction = 1.0 - (finite / total) if total else float("nan")
    if values.size == 0:
        return {
            "ndvi_median": float("nan"),
            "ndvi_p10": float("nan"),
            "ndvi_p90": float("nan"),
            "n_px": 0,
            "polygon_px": polygon_px,
            "valid_fraction": 0.0,
            "masked_fraction": masked_fraction,
        }
    return {
        "ndvi_median": float(np.median(values)),
        "ndvi_p10": float(np.percentile(values, 10)),
        "ndvi_p90": float(np.percentile(values, 90)),
        "n_px": int(values.size),
        "polygon_px": polygon_px,
        "valid_fraction": (values.size / polygon_px) if polygon_px else 0.0,
        "masked_fraction": masked_fraction,
    }


def monthly_selection(monthly_csv: Path, field_id: str, year: int) -> dict[str, int]:
    """Scene ids the monthly stage kept for this field-year, mapped to month."""
    if not monthly_csv.exists():
        return {}
    kept: dict[str, int] = {}
    with monthly_csv.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if str(row.get("field_slug")) != field_id:
                continue
            if str(row.get("year")) != str(year):
                continue
            if str(row.get("used_in_season", "")).lower() != "true":
                continue
            scene_id = row.get("scene_id", "")
            if scene_id:
                kept[scene_id] = int(row["month"])
    return kept


def collect(
    runtime_root: Path,
    grower_slug: str,
    farm_slug: str,
    field_id: str,
    years: tuple[int, ...],
) -> list[dict[str, object]]:
    field_dir = (
        runtime_root / "growers" / grower_slug / "farms" / farm_slug / "fields" / field_id
    )
    manifest_path = field_dir / "satellite" / "sentinel" / "manifest.json"
    if not manifest_path.exists():
        raise SystemExit(f"no Sentinel manifest at {manifest_path}")

    geom = load_polygon(field_dir / "boundary" / "field_boundary.geojson")
    monthly_csv = (
        runtime_root / "growers" / grower_slug / "farms" / farm_slug
        / "derived" / "tables" / "ndvi_monthly_stats.csv"
    )

    with manifest_path.open(encoding="utf-8") as handle:
        manifest = json.load(handle)

    rows: list[dict[str, object]] = []
    for entry in manifest.get("years", []):
        year = int(entry.get("year", 0))
        if years and year not in years:
            continue
        if entry.get("status") != "complete":
            continue
        kept = monthly_selection(monthly_csv, field_id, year)
        for scene in sorted(entry.get("scenes", []), key=lambda s: s.get("scene_date", "")):
            ndvi_rel = scene.get("ndvi_tif")
            if not ndvi_rel:
                continue
            ndvi_path = runtime_root / ndvi_rel
            if not ndvi_path.exists():
                continue
            scene_date = str(scene.get("scene_date", ""))
            scene_id = str(scene.get("scene_id", ""))
            stats = scene_stats(ndvi_path, geom)
            rows.append(
                {
                    "field_id": field_id,
                    "farm_slug": farm_slug,
                    "year": year,
                    "month": int(scene_date[5:7]) if len(scene_date) >= 7 else "",
                    "scene_date": scene_date,
                    "scene_id": scene_id,
                    "tile_cloud_cover": scene.get("cloud_cover", ""),
                    "selected_monthly": scene_id in kept,
                    **stats,
                }
            )
    return rows


def format_row(row: dict[str, object]) -> dict[str, object]:
    def num(value: object, digits: int) -> object:
        if isinstance(value, float) and np.isfinite(value):
            return f"{value:.{digits}f}"
        if isinstance(value, float):
            return ""
        return value

    return {
        "field_id": row["field_id"],
        "farm_slug": row["farm_slug"],
        "year": row["year"],
        "month": row["month"],
        "scene_date": row["scene_date"],
        "scene_id": row["scene_id"],
        "tile_cloud_cover": num(float(row["tile_cloud_cover"]), 3)
        if str(row["tile_cloud_cover"]) not in ("", "None")
        else "",
        "selected_monthly": str(bool(row["selected_monthly"])).lower(),
        "ndvi_median": num(float(row["ndvi_median"]), 4),
        "ndvi_p10": num(float(row["ndvi_p10"]), 4),
        "ndvi_p90": num(float(row["ndvi_p90"]), 4),
        "n_px": row["n_px"],
        "polygon_px": row["polygon_px"],
        "valid_fraction": num(float(row["valid_fraction"]), 4),
        "masked_fraction": num(float(row["masked_fraction"]), 4),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", default=None,
                        help="runtime root holding the data-pipeline tree")
    parser.add_argument("--grower-slug", default="au-grain-grower")
    parser.add_argument("--farm-slug", required=True)
    parser.add_argument("--field-id", required=True)
    parser.add_argument("--year", action="append", type=int, default=[],
                        help="repeatable; default is every complete year")
    parser.add_argument("--out", default="-",
                        help="CSV path, or - for stdout")
    args = parser.parse_args(argv)

    runtime_root = resolve_runtime_root(args.data_root)
    rows = collect(
        runtime_root,
        args.grower_slug,
        args.farm_slug,
        args.field_id,
        tuple(sorted(set(args.year))),
    )
    if not rows:
        raise SystemExit("no NDVI rasters found for that field-year selection")

    formatted = [format_row(row) for row in rows]
    if args.out == "-":
        writer = csv.DictWriter(sys.stdout, fieldnames=CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(formatted)
        return 0

    out_path = Path(args.out).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(formatted)

    kept = sum(1 for row in rows if row["selected_monthly"])
    print(
        f"{len(rows)} acquisitions, {kept} used by the monthly stage, "
        f"{len(rows) - kept} recovered -> {out_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
