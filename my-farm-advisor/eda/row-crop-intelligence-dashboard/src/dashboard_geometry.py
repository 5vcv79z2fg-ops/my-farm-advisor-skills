#!/usr/bin/env python3
"""Display-only geometry extraction for the Phase 3 dashboard.

Geometry is read from the same authoritative Phase 2 boundary sources used by
``build_crop_history.py``:

* 2022-2024: staged Assignment 2 historical shapefiles
  (``inputs/historical_boundaries/au_shp_<year>``), including Kanoona split
  children where they exist in that season.
* 2025-2026: current runtime per-farm ``field_boundaries.geojson``.

No area, metric or crop-history calculation is performed here.  Coordinates are
only projected to EPSG:3577 and shifted to a per-farm local metre origin for
offline Plotly SVG rendering.  The source Phase 2 area values remain the
authoritative values shown in the dashboard.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from common import (  # noqa: E402
    HISTORICAL_BOUNDARY_YEARS,
    SPLITS,
    FARM_SLUGS,
    resolve_runtime_paths,
)

SHAPEFILE_FARM_TO_SLUG = {
    "Brentwood (lease)": "brentwood",
    "Caroleese": "caroleese",
    "Kanoona": "kanoona",
    "Rio (lease)": "rio",
    "Tullokan / Dalkeith": "tullokan",
    "Woodlands (lease)": "woodlands",
}


def _polygon_parts(geometry):
    """Yield Shapely polygons from a Polygon / MultiPolygon geometry."""

    if geometry is None or geometry.is_empty:
        return
    geom_type = geometry.geom_type
    if geom_type == "Polygon":
        yield geometry
    elif geom_type == "MultiPolygon":
        for part in geometry.geoms:
            if not part.is_empty:
                yield part
    elif geom_type == "GeometryCollection":
        for part in geometry.geoms:
            yield from _polygon_parts(part)


def _ring_coords(ring, origin_x: float, origin_y: float) -> list[list[float]]:
    return [
        [round(float(x) - origin_x, 2), round(float(y) - origin_y, 2)]
        for x, y in ring.coords
    ]


def load_canonical_geometries(paths, history: pd.DataFrame) -> dict[str, Any]:
    """Return local-metre display polygons keyed by farm/year/unit_key.

    Parameters
    ----------
    paths:
        Resolved runtime paths from ``common.resolve_runtime_paths``.
    history:
        Validated ``crop_history_managed.csv`` rows (164 managed field-years).
    """

    import geopandas as gpd

    required = {"farm_slug", "year", "paddock", "unit_key"}
    missing = required - set(history.columns)
    if missing:
        raise ValueError(f"history table missing columns: {sorted(missing)}")

    # ------------------------------------------------------------------
    # Historical 2022-2024 shapefiles (read-only staged runtime copies)
    # ------------------------------------------------------------------
    historical: dict[int, dict[tuple[str, str], Any]] = {}
    historical_all_geoms: list[Any] = []
    for year in HISTORICAL_BOUNDARY_YEARS:
        shp_dir = paths.historical_boundaries_dir / f"au_shp_{year}"
        shp_files = sorted(shp_dir.glob("*.shp"))
        if len(shp_files) != 1:
            raise ValueError(
                f"Expected one historical shapefile in {shp_dir}, found {len(shp_files)}"
            )
        frame = gpd.read_file(shp_files[0])
        if "property_n" not in frame.columns or "name" not in frame.columns:
            raise ValueError(f"Historical shapefile {shp_files[0]} lacks expected columns")
        frame["farm_slug"] = frame["property_n"].map(SHAPEFILE_FARM_TO_SLUG)
        if frame["farm_slug"].isna().any():
            bad = sorted(frame.loc[frame["farm_slug"].isna(), "property_n"].unique())
            raise ValueError(f"Unmapped shapefile farms in {year}: {bad}")
        if frame.crs is not None:
            frame = frame.to_crs("EPSG:3577")
        lookup: dict[tuple[str, str], Any] = {}
        for row in frame.itertuples(index=False):
            lookup[(str(row.farm_slug), str(row.name))] = row.geometry
            historical_all_geoms.append(row.geometry)
        historical[year] = lookup

    # ------------------------------------------------------------------
    # Current runtime boundaries (2025-2026 canonical merged geometry)
    # ------------------------------------------------------------------
    runtime_lookup: dict[tuple[str, str], Any] = {}
    runtime_all_geoms: list[Any] = []
    for farm_slug in FARM_SLUGS:
        farm_dir = paths.farms_root / farm_slug
        names = pd.read_csv(
            farm_dir / "manifests" / "field-names.csv", dtype={"field_id": str}
        )
        boundaries = gpd.read_file(farm_dir / "boundary" / "field_boundaries.geojson")
        boundaries["field_id"] = boundaries["field_id"].astype(str)
        if boundaries.crs is not None:
            boundaries = boundaries.to_crs("EPSG:3577")
        geoms = {str(row.field_id): row.geometry for row in boundaries.itertuples(index=False)}
        for row in names.itertuples(index=False):
            field_id = str(row.field_id)
            if field_id not in geoms:
                continue
            geom = geoms[field_id]
            runtime_lookup[(farm_slug, str(row.paddock_name))] = geom
            runtime_all_geoms.append(geom)

    # ------------------------------------------------------------------
    # Per-farm local origin (bounding-box centre across all source geometry)
    # ------------------------------------------------------------------
    origins: dict[str, dict[str, float]] = {}
    for farm_slug in FARM_SLUGS:
        xs: list[float] = []
        ys: list[float] = []
        sources = list(runtime_all_geoms)
        for year in HISTORICAL_BOUNDARY_YEARS:
            sources.extend(historical[year].values())
        # Restrict to farm using bounds via a quick temporary filter: source
        # geometries are small; use representative points from history rows.
        farm_hist = history[history["farm_slug"] == farm_slug]
        farm_geoms: list[Any] = []
        for row in farm_hist.itertuples(index=False):
            year = int(row.year)
            if year in HISTORICAL_BOUNDARY_YEARS:
                geom = historical[year].get((farm_slug, str(row.paddock)))
            else:
                source_paddock = SPLITS.get(str(row.paddock), str(row.paddock))
                geom = runtime_lookup.get((farm_slug, source_paddock))
            if geom is not None and not geom.is_empty:
                farm_geoms.append(geom)
        if not farm_geoms:
            raise ValueError(f"No display geometry found for farm {farm_slug}")
        for geom in farm_geoms:
            minx, miny, maxx, maxy = geom.bounds
            xs.extend([minx, maxx])
            ys.extend([miny, maxy])
        origins[farm_slug] = {
            "x": (min(xs) + max(xs)) / 2.0,
            "y": (min(ys) + max(ys)) / 2.0,
        }

    # ------------------------------------------------------------------
    # Extract features for every managed field-year (164 expected)
    # ------------------------------------------------------------------
    features: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    for row in history.sort_values(
        ["farm_slug", "year", "paddock"], kind="stable"
    ).itertuples(index=False):
        farm_slug = str(row.farm_slug)
        year = int(row.year)
        paddock = str(row.paddock)
        unit_key = str(row.unit_key)
        if year in HISTORICAL_BOUNDARY_YEARS:
            geom = historical[year].get((farm_slug, paddock))
            source = f"assignment2_shapefile_{year}"
        else:
            source_paddock = SPLITS.get(paddock, paddock)
            geom = runtime_lookup.get((farm_slug, source_paddock))
            source = "runtime_boundary"
        if geom is None or geom.is_empty:
            missing.append(f"{farm_slug}/{year}/{paddock}")
            continue
        origin = origins[farm_slug]
        polygons: list[list[list[list[float]]]] = []
        xs: list[float] = []
        ys: list[float] = []
        for poly in _polygon_parts(geom):
            rings: list[list[list[float]]] = []
            outer = _ring_coords(poly.exterior, origin["x"], origin["y"])
            rings.append(outer)
            xs.extend(pt[0] for pt in outer)
            ys.extend(pt[1] for pt in outer)
            for interior in poly.interiors:
                rings.append(_ring_coords(interior, origin["x"], origin["y"]))
            polygons.append(rings)
        key = f"{farm_slug}|{year}|{unit_key}"
        features[key] = {
            "key": key,
            "farm_slug": farm_slug,
            "year": year,
            "paddock": paddock,
            "unit_key": unit_key,
            "boundary_source": source,
            "display_area_ha": round(float(row.area_ha), 4)
            if hasattr(row, "area_ha")
            else None,
            "bounds_m": [
                round(min(xs), 2),
                round(min(ys), 2),
                round(max(xs), 2),
                round(max(ys), 2),
            ],
            "polygons": polygons,
        }
    if missing:
        raise ValueError(
            f"Missing canonical display geometry for {len(missing)} field-year(s): "
            + ", ".join(missing[:10])
        )
    if len(features) != len(history):
        raise ValueError(
            f"Expected {len(history)} display geometry features, built {len(features)}"
        )
    return {
        "source_crs": "EPSG:3577",
        "display_coordinate_system": "local_metres_offset_from_farm_bbox_centre",
        "coordinate_rounding_m": 0.01,
        "origins": {
            slug: {"x": round(val["x"], 2), "y": round(val["y"], 2)}
            for slug, val in origins.items()
        },
        "feature_count": len(features),
        "features": features,
    }


def build_geometry(paths=None, history: pd.DataFrame | None = None) -> dict[str, Any]:
    """Convenience loader using the runtime paths and crop-history table."""

    if paths is None:
        paths = resolve_runtime_paths()
    if history is None:
        history = pd.read_csv(
            paths.tables_dir / "crop_history_managed.csv",
            dtype={"farm_slug": str, "paddock": str, "unit_key": str},
        )
    return load_canonical_geometries(paths, history)
