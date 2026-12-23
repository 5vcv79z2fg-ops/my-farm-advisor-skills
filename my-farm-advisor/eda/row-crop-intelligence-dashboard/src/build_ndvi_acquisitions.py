#!/usr/bin/env python3
"""Per-acquisition Sentinel-2 NDVI extraction and cache.

Every on-disk NDVI raster for each managed physical field-year is re-read and
summarised over the paddock polygon. The NDVI rasters are the data-pipeline's
SCL cloud/shadow-masked products; this script preserves the valid pixel count,
valid fraction, masked fraction, spatial statistics and per-acquisition
quality flags without interpolating or hiding acquisition gaps.

Geometry follows the approved canonical rules:

* 2022-2024 use the Assignment 2 historical shapefile geometry for the physical
  record (including the Kanoona split sub-paddocks).
* 2025-2026 use the current runtime boundary geometry (merged fields count once).

Statistics use the same polygon mask (``all_touched=False``) and masked-pixel
rules as the existing pipeline/Phase 0 audit so counts reconcile exactly. Per
physical unit-year results are cached under the project runtime namespace.
Nothing in the data-pipeline tree is modified.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.warp import transform_geom
from shapely.geometry import mapping, shape

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from common import (  # noqa: E402
    HVVI_DAS_BANDS,
    MAX_HVVI_DAS,
    MIN_HVVI_NDVI_MEAN,
    MIN_VALID_FRACTION,
    MIN_VALID_PX,
    THRESHOLD_CONTRACT,
    add_runtime_args,
    require_runtime_inputs,
    resolve_runtime_paths,
    utc_now,
    write_csv,
    write_json,
)

CACHE_VERSION = "phase1-ndvi-acquisitions-v1"
CACHE_SUBDIR = "ndvi_acquisitions"
SOURCE_CRS = "EPSG:4326"

CACHE_COLUMNS = (
    "scene_id",
    "scene_date",
    "cloud_cover",
    "scene_status",
    "ndvi_tif",
    "raster_crs",
    "raster_width",
    "raster_height",
    "expected_px",
    "n_px",
    "valid_fraction",
    "masked_fraction",
    "ndvi_mean",
    "ndvi_sd",
    "ndvi_cv_pct",
    "ndvi_p10",
    "ndvi_p50",
    "ndvi_p90",
    "valid_fraction_pass",
    "n_px_pass",
    "ndvi_mean_pass",
    "valid_base",
    "hvvi_eligible",
    "quality_flag",
    "hvvi_exclusion_reason",
)


def _safe_name(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text)


def _mask_for_raster(ds, geom, geom_crs: str | None):
    if geom_crs and ds.crs is not None and str(ds.crs) != str(geom_crs):
        transformed = transform_geom(
            geom_crs,
            ds.crs.to_string(),
            mapping(geom),
            precision=-1,
        )
        geom_for_mask = shape(transformed)
    else:
        geom_for_mask = geom
    return rasterize(
        [(geom_for_mask, 1)],
        out_shape=(ds.height, ds.width),
        transform=ds.transform,
        fill=0,
        all_touched=False,
        dtype="uint8",
    ).astype(bool)


def stats_for_raster(raster_path: Path, geom, geom_crs: str | None) -> dict[str, object]:
    """Spatial NDVI statistics over the intersection of polygon and valid pixels."""

    with rasterio.open(raster_path) as ds:
        arr = ds.read(1, masked=True)
        mask = _mask_for_raster(ds, geom, geom_crs)
        vals = np.asarray(arr[mask].compressed(), dtype="float64")
        vals = vals[np.isfinite(vals)]
        total = int(ds.height * ds.width)
        finite = int(
            np.isfinite(np.asarray(arr.filled(np.nan), dtype="float64")).sum()
        )
        expected = int(mask.sum())
        raster_crs = str(ds.crs) if ds.crs is not None else ""
        raster_width = int(ds.width)
        raster_height = int(ds.height)

    if vals.size == 0:
        return {
            "raster_crs": raster_crs,
            "raster_width": raster_width,
            "raster_height": raster_height,
            "expected_px": expected,
            "n_px": 0,
            "valid_fraction": 0.0,
            "masked_fraction": float(1.0 - finite / total) if total else np.nan,
            "ndvi_mean": np.nan,
            "ndvi_sd": np.nan,
            "ndvi_cv_pct": np.nan,
            "ndvi_p10": np.nan,
            "ndvi_p50": np.nan,
            "ndvi_p90": np.nan,
        }
    mean = float(vals.mean())
    sd = float(vals.std(ddof=1)) if vals.size > 1 else np.nan
    cv = (
        float(sd / mean * 100.0)
        if (np.isfinite(sd) and mean > 0)
        else np.nan
    )
    return {
        "raster_crs": raster_crs,
        "raster_width": raster_width,
        "raster_height": raster_height,
        "expected_px": expected,
        "n_px": int(vals.size),
        "valid_fraction": float(vals.size / expected) if expected else 0.0,
        "masked_fraction": float(1.0 - finite / total) if total else np.nan,
        "ndvi_mean": mean,
        "ndvi_sd": sd,
        "ndvi_cv_pct": cv,
        "ndvi_p10": float(np.percentile(vals, 10)),
        "ndvi_p50": float(np.median(vals)),
        "ndvi_p90": float(np.percentile(vals, 90)),
    }


def apply_quality_flags(stats: dict[str, object]) -> dict[str, object]:
    """Apply the approved base-valid and HVVI-eligibility thresholds."""

    n_px = int(stats.get("n_px", 0) or 0)
    valid_fraction = float(stats.get("valid_fraction", 0.0) or 0.0)
    mean = stats.get("ndvi_mean", np.nan)
    mean_val = float(mean) if mean is not None and pd.notna(mean) else np.nan
    valid_fraction_pass = bool(valid_fraction >= MIN_VALID_FRACTION)
    n_px_pass = bool(n_px >= MIN_VALID_PX)
    ndvi_mean_pass = bool(np.isfinite(mean_val) and mean_val >= MIN_HVVI_NDVI_MEAN)
    valid_base = bool(valid_fraction_pass and n_px_pass)
    hvvi_eligible = bool(valid_base and ndvi_mean_pass)

    if n_px == 0:
        quality_flag = "zero_valid_pixels"
    elif not valid_fraction_pass:
        quality_flag = "excluded_valid_fraction_below_0.5"
    elif not n_px_pass:
        quality_flag = "excluded_n_valid_px_below_250"
    elif not ndvi_mean_pass:
        quality_flag = "base_valid_low_green_excluded_from_hvvi"
    else:
        quality_flag = "hvvi_eligible"
    exclusion_reason = "" if quality_flag == "hvvi_eligible" else quality_flag
    return {
        "valid_fraction_pass": valid_fraction_pass,
        "n_px_pass": n_px_pass,
        "ndvi_mean_pass": ndvi_mean_pass,
        "valid_base": valid_base,
        "hvvi_eligible": hvvi_eligible,
        "quality_flag": quality_flag,
        "hvvi_exclusion_reason": exclusion_reason,
    }


def das_band_for(das: float | int | None) -> str:
    if das is None or (isinstance(das, float) and not np.isfinite(das)):
        return ""
    value = int(das)
    if value < 0 or value > MAX_HVVI_DAS:
        return ""
    for start, end, label in HVVI_DAS_BANDS:
        if start <= value <= end:
            return label
    return ""


class GeometryStore:
    """Geometry lookup for canonical historical and runtime boundaries."""

    def __init__(self, paths):
        self.paths = paths
        self._runtime: dict[str, tuple[object, str]] = {}
        self._historical: dict[int, dict[tuple[str, str], tuple[object, str]]] = {}

    def runtime_geometry(self, farm_slug: str, field_id: str):
        key = f"{farm_slug}:{field_id}"
        if key not in self._runtime:
            import geopandas as gpd

            boundary_path = (
                self.paths.farms_root
                / farm_slug
                / "boundary"
                / "field_boundaries.geojson"
            )
            frame = gpd.read_file(boundary_path)
            frame["field_id"] = frame["field_id"].astype(str)
            crs = str(frame.crs or SOURCE_CRS)
            match = frame[frame["field_id"] == str(field_id)]
            if match.empty:
                raise ValueError(
                    f"Runtime boundary missing for {farm_slug}/{field_id} at {boundary_path}"
                )
            self._runtime[key] = (match.geometry.iloc[0], crs)
        return self._runtime[key]

    def historical_geometry(self, year: int, farm_slug: str, paddock: str):
        if year not in self._historical:
            import geopandas as gpd

            shp_dir = self.paths.historical_boundaries_dir / f"au_shp_{year}"
            shp_files = sorted(shp_dir.glob("*.shp"))
            if len(shp_files) != 1:
                raise ValueError(f"Expected one shapefile in {shp_dir}")
            frame = gpd.read_file(shp_files[0])
            farm_map = {
                "Brentwood (lease)": "brentwood",
                "Caroleese": "caroleese",
                "Kanoona": "kanoona",
                "Rio (lease)": "rio",
                "Tullokan / Dalkeith": "tullokan",
                "Woodlands (lease)": "woodlands",
            }
            crs = str(frame.crs or SOURCE_CRS)
            index: dict[tuple[str, str], tuple[object, str]] = {}
            for row in frame.itertuples(index=False):
                slug = farm_map.get(str(row.property_n))
                if slug:
                    index[(slug, str(row.name))] = (row.geometry, crs)
            self._historical[year] = index
        key = (farm_slug, paddock)
        if key not in self._historical[year]:
            raise ValueError(
                f"Historical boundary missing for {farm_slug}/{paddock} in {year}"
            )
        return self._historical[year][key]

    def geometry_for(self, record):
        year = int(record.year)
        if int(year) in (2022, 2023, 2024):
            return self.historical_geometry(year, str(record.farm_slug), str(record.paddock))
        return self.runtime_geometry(str(record.farm_slug), str(record.runtime_field_id))


def _geometry_sha256(geom, geom_crs: str) -> str:
    digest = hashlib.sha256()
    digest.update(str(geom_crs).encode("utf-8"))
    digest.update(b"\n")
    digest.update(bytes(geom.wkb))
    return digest.hexdigest()


def _manifest_scenes(manifest_doc: dict, year: int) -> list[dict[str, object]]:
    for year_block in manifest_doc.get("years", []):
        if int(year_block.get("year", -1)) != int(year):
            continue
        if year_block.get("status") != "complete":
            return []
        return [dict(scene) for scene in year_block.get("scenes", [])]
    return []


def run(runtime_root=None, force: bool = False) -> dict:
    paths = resolve_runtime_paths(runtime_root)
    require_runtime_inputs(paths)
    paths.ensure_project_dirs()

    history_path = paths.tables_dir / "crop_history_managed.csv"
    if not history_path.exists():
        raise SystemExit(
            f"missing {history_path}; run build_crop_history.py before build_ndvi_acquisitions.py"
        )
    history = pd.read_csv(
        history_path,
        dtype={
            "unit_key": str,
            "runtime_field_id": str,
            "farm_slug": str,
            "paddock": str,
            "sowing_date": str,
        },
    )
    if len(history) != 164:
        raise SystemExit(
            f"expected 164 managed physical field-years in {history_path}, found {len(history)}"
        )

    cache_root = paths.cache_dir / CACHE_SUBDIR
    cache_root.mkdir(parents=True, exist_ok=True)
    manifest_path = cache_root / "manifest.json"
    cache_manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {}
    )
    reuse_manifest = bool(
        not force
        and cache_manifest.get("cache_version") == CACHE_VERSION
        and cache_manifest.get("thresholds") == THRESHOLD_CONTRACT
    )
    prior_units = (
        cache_manifest.get("units", {}) if reuse_manifest else {}
    )

    geometries = GeometryStore(paths)
    manifest_docs: dict[tuple[str, str], dict] = {}
    new_units: dict[str, dict] = {}

    acquisition_frames: list[pd.DataFrame] = []
    cache_hits = 0
    cache_rebuilds = 0

    for record in history.itertuples(index=False):
        farm_slug = str(record.farm_slug)
        field_id = str(record.runtime_field_id)
        year = int(record.year)
        unit_key = str(record.unit_key)
        paddock = str(record.paddock)
        manifest_key = (farm_slug, field_id)
        if manifest_key not in manifest_docs:
            mf_path = (
                paths.farms_root
                / farm_slug
                / "fields"
                / field_id
                / "satellite"
                / "sentinel"
                / "manifest.json"
            )
            manifest_docs[manifest_key] = (
                json.loads(mf_path.read_text(encoding="utf-8"))
                if mf_path.exists()
                else {}
            )
        scenes_raw = _manifest_scenes(manifest_docs[manifest_key], year)
        scene_inputs: list[dict[str, object]] = []
        for scene in scenes_raw:
            ndvi_rel = scene.get("ndvi_tif")
            if not ndvi_rel:
                continue
            raster_path = paths.data_pipeline_root / str(ndvi_rel)
            if not raster_path.exists():
                continue
            stat = raster_path.stat()
            scene_inputs.append(
                {
                    "scene_id": str(scene.get("scene_id", "")),
                    "scene_date": str(scene.get("scene_date", "")),
                    "cloud_cover": scene.get("cloud_cover"),
                    "scene_status": str(scene.get("status", "")),
                    "ndvi_tif": str(ndvi_rel),
                    "size_bytes": int(stat.st_size),
                }
            )

        geom, geom_crs = geometries.geometry_for(record)
        geom_hash = _geometry_sha256(geom, geom_crs)
        entry_key = f"{unit_key}::{year}"
        cache_file = cache_root / f"{_safe_name(unit_key)}__{year}.csv"
        entry = prior_units.get(entry_key, {})
        expected_signature = [
            {k: item[k] for k in ("scene_id", "scene_date", "ndvi_tif", "size_bytes")}
            for item in scene_inputs
        ]
        can_reuse = bool(
            reuse_manifest
            and entry
            and cache_file.exists()
            and entry.get("geometry_sha256") == geom_hash
            and entry.get("boundary_source") == str(record.boundary_source)
            and entry.get("scene_signature") == expected_signature
        )

        if can_reuse:
            cached = pd.read_csv(
                cache_file,
                dtype={"scene_id": str, "ndvi_tif": str},
                keep_default_na=False,
                na_values=[""],
            )
            # Restore numeric/boolean dtypes needed downstream.
            numeric_cols = [
                "cloud_cover",
                "expected_px",
                "n_px",
                "valid_fraction",
                "masked_fraction",
                "ndvi_mean",
                "ndvi_sd",
                "ndvi_cv_pct",
                "ndvi_p10",
                "ndvi_p50",
                "ndvi_p90",
                "raster_width",
                "raster_height",
            ]
            for col in numeric_cols:
                if col in cached.columns:
                    cached[col] = pd.to_numeric(cached[col], errors="coerce")
            for col in (
                "valid_fraction_pass",
                "n_px_pass",
                "ndvi_mean_pass",
                "valid_base",
                "hvvi_eligible",
            ):
                cached[col] = cached[col].map(
                    lambda v: str(v).strip().lower() in {"true", "1", "yes"}
                )
            cache_hits += 1
        else:
            rows: list[dict[str, object]] = []
            for item in scene_inputs:
                scene = next(
                    (
                        raw
                        for raw in scenes_raw
                        if str(raw.get("ndvi_tif", "")) == item["ndvi_tif"]
                        and str(raw.get("scene_id", "")) == item["scene_id"]
                    ),
                    {},
                )
                stats = stats_for_raster(
                    paths.data_pipeline_root / str(item["ndvi_tif"]), geom, geom_crs
                )
                flags = apply_quality_flags(stats)
                rows.append(
                    {
                        "scene_id": item["scene_id"],
                        "scene_date": item["scene_date"],
                        "cloud_cover": scene.get("cloud_cover"),
                        "scene_status": item["scene_status"],
                        "ndvi_tif": item["ndvi_tif"],
                        **stats,
                        **flags,
                    }
                )
            cached = pd.DataFrame(rows, columns=list(CACHE_COLUMNS))
            write_csv(cached, cache_file)
            cache_rebuilds += 1

        new_units[entry_key] = {
            "unit_key": unit_key,
            "year": year,
            "farm_slug": farm_slug,
            "paddock": paddock,
            "runtime_field_id": field_id,
            "boundary_source": str(record.boundary_source),
            "geometry_sha256": geom_hash,
            "geometry_crs": geom_crs,
            "cache_file": str(cache_file.relative_to(paths.project_root)),
            "scene_signature": expected_signature,
            "n_scenes": int(len(cached)),
        }

        # Join back to crop history and derive DAS / approved band fields.
        frame = cached.copy()
        frame.insert(0, "zone", record.zone)
        frame.insert(1, "farm_slug", farm_slug)
        frame.insert(2, "farm_label", record.farm_label)
        frame.insert(3, "year", year)
        frame.insert(4, "paddock", paddock)
        frame.insert(5, "unit_key", unit_key)
        frame.insert(6, "runtime_field_id", field_id)
        frame.insert(7, "area_ha", float(record.area_ha))
        frame.insert(8, "crop_history", record.crop_history)
        frame.insert(9, "crop_workbook", record.crop_workbook)
        frame.insert(10, "variety", "" if pd.isna(record.variety) else record.variety)
        frame.insert(
            11,
            "sowing_date",
            "" if pd.isna(record.sowing_date) else str(record.sowing_date),
        )
        frame.insert(12, "sowing_date_status", record.sowing_date_status)
        frame.insert(13, "pasture_class", record.pasture_class)
        frame.insert(14, "das_hvvi_eligible", bool(record.das_hvvi_eligible))
        frame.insert(15, "das_hvvi_exclusion_reason", record.das_hvvi_exclusion_reason)
        frame.insert(16, "boundary_source", record.boundary_source)
        frame.insert(17, "interpolation_applied", False)
        frame.insert(
            18,
            "series_granularity",
            "per_acquisition_calendar_date_no_interpolation",
        )
        frame = frame.reset_index(drop=True)
        sowing = pd.to_datetime(frame["sowing_date"], errors="coerce")
        scene_dates = pd.to_datetime(frame["scene_date"], errors="coerce")
        das = (scene_dates - sowing).dt.days
        frame["das"] = das.astype("Float64")
        bands = [
            das_band_for(value) if frame.at[idx, "pasture_class"] == "sown_crop" else ""
            for idx, value in das.items()
        ]
        frame["das_hvvi_band"] = bands
        frame["in_das_hvvi_window"] = [
            bool(band)
            for band in bands
        ]
        frame["das_hvvi_observation"] = [
            bool(band) and bool(frame.at[idx, "pasture_class"] == "sown_crop") and bool(frame.at[idx, "hvvi_eligible"])
            for idx, band in zip(frame.index, bands)
        ]
        acquisition_frames.append(frame)

    acquisitions = pd.concat(acquisition_frames, ignore_index=True)

    # Stable sort by field-year, acquisition date, scene id.
    acquisitions["_date_sort"] = pd.to_datetime(
        acquisitions["scene_date"], errors="coerce"
    )
    acquisitions = acquisitions.sort_values(
        [
            "farm_slug",
            "year",
            "paddock",
            "scene_date",
            "scene_id",
        ],
        kind="stable",
    ).drop(columns=["_date_sort"]).reset_index(drop=True)

    write_csv(acquisitions, paths.tables_dir / "ndvi_acquisitions_all.csv")

    coverage = build_coverage(history, acquisitions)
    write_csv(coverage, paths.tables_dir / "ndvi_field_year_coverage.csv")

    cache_manifest_payload = {
        "cache_version": CACHE_VERSION,
        "generated_at_utc": utc_now(),
        "thresholds": THRESHOLD_CONTRACT,
        "geometry_policy": {
            "historical_years": [2022, 2023, 2024],
            "historical_source": "inputs/historical_boundaries/au_shp_YYYY",
            "runtime_years": [2025, 2026],
            "runtime_source": "data-pipeline grower field_boundaries.geojson",
        },
        "masking": {
            "polygon_rasterize_all_touched": False,
            "ndvi_source": "SCL cloud/shadow-masked NDVI rasters from field manifests",
            "spatial_sd_ddof": 1,
        },
        "n_units": len(new_units),
        "units": dict(sorted(new_units.items())),
    }
    write_json(cache_manifest_payload, manifest_path)

    quality_counts = (
        acquisitions["quality_flag"].value_counts().sort_index().to_dict()
    )
    base_valid = int(acquisitions["valid_base"].sum())
    hvvi_eligible = int(acquisitions["hvvi_eligible"].sum())
    report = {
        "generated_at_utc": utc_now(),
        "cache_version": CACHE_VERSION,
        "cache_hits": cache_hits,
        "cache_rebuilds": cache_rebuilds,
        "n_managed_field_years": int(len(history)),
        "n_acquisitions": int(len(acquisitions)),
        "quality_flag_counts": {str(k): int(v) for k, v in quality_counts.items()},
        "n_valid_base": base_valid,
        "n_hvvi_eligible": hvvi_eligible,
        "n_base_valid_low_green": int(
            (acquisitions["quality_flag"] == "base_valid_low_green_excluded_from_hvvi").sum()
        ),
        "n_zero_valid": int(
            (acquisitions["quality_flag"] == "zero_valid_pixels").sum()
        ),
        "thresholds": THRESHOLD_CONTRACT,
        "interpolation_applied": False,
        "raster_cache_manifest": str(manifest_path.relative_to(paths.project_root)),
    }
    write_json(report, paths.reports_dir / "ndvi_acquisition_build_report.json")

    print(
        f"acquisitions: {len(acquisitions)} across {len(history)} managed field-years "
        f"(cache hits {cache_hits}, rebuilt {cache_rebuilds})"
    )
    print(
        f"valid_base={base_valid} | hvvi_eligible={hvvi_eligible} | "
        f"quality flags={quality_counts}"
    )
    print(
        f"field-year coverage: {len(coverage)} rows; "
        f"no-obs HVVI field-years={int((coverage['n_hvvi_eligible'] == 0).sum())}"
    )
    return report


def _gap_stats(dates: pd.Series) -> dict[str, float]:
    values = pd.to_datetime(dates.dropna(), errors="coerce")
    unique = pd.Series(sorted(values.unique()))
    if len(unique) < 2:
        return {
            "median_gap_days": np.nan,
            "max_gap_days": np.nan,
            "n_gaps_over_30d": 0,
        }
    gaps = unique.diff().dropna().dt.days.astype(float)
    return {
        "median_gap_days": float(gaps.median()),
        "max_gap_days": float(gaps.max()),
        "n_gaps_over_30d": int((gaps > 30).sum()),
    }


def build_coverage(history: pd.DataFrame, acquisitions: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    grouped = {
        (str(k[0]), int(k[1]), str(k[2])): g
        for k, g in acquisitions.groupby(["farm_slug", "year", "paddock"], sort=False)
    }
    for record in history.itertuples(index=False):
        key = (str(record.farm_slug), int(record.year), str(record.paddock))
        g = grouped.get(key)
        if g is None:
            g = pd.DataFrame(columns=acquisitions.columns)
        base = g[g["valid_base"].astype(bool)] if len(g) else g
        hvvi = g[g["hvvi_eligible"].astype(bool)] if len(g) else g
        q = (
            g["quality_flag"].value_counts().to_dict()
            if len(g)
            else {}
        )
        all_gap = _gap_stats(g["scene_date"]) if len(g) else _gap_stats(pd.Series([]))
        base_gap = _gap_stats(base["scene_date"]) if len(base) else _gap_stats(pd.Series([]))
        hvvi_gap = _gap_stats(hvvi["scene_date"]) if len(hvvi) else _gap_stats(pd.Series([]))
        das_values = pd.to_numeric(g["das"], errors="coerce").dropna() if len(g) and "das" in g else pd.Series([])

        def _date_min(frame, col):
            if not len(frame):
                return ""
            vals = frame[col].dropna()
            return str(vals.min()) if len(vals) else ""

        def _date_max(frame, col):
            if not len(frame):
                return ""
            vals = frame[col].dropna()
            return str(vals.max()) if len(vals) else ""

        rows.append(
            {
                "zone": record.zone,
                "farm_slug": record.farm_slug,
                "farm_label": record.farm_label,
                "year": int(record.year),
                "paddock": record.paddock,
                "unit_key": record.unit_key,
                "runtime_field_id": str(record.runtime_field_id),
                "area_ha": float(record.area_ha),
                "crop_history": record.crop_history,
                "crop_workbook": record.crop_workbook,
                "variety": "" if pd.isna(record.variety) else record.variety,
                "sowing_date": "" if pd.isna(record.sowing_date) else record.sowing_date,
                "sowing_date_status": record.sowing_date_status,
                "pasture_class": record.pasture_class,
                "das_hvvi_eligible": bool(record.das_hvvi_eligible),
                "das_hvvi_exclusion_reason": record.das_hvvi_exclusion_reason,
                "boundary_source": record.boundary_source,
                "n_scenes": int(len(g)),
                "n_distinct_scene_dates": int(
                    pd.to_datetime(g["scene_date"]).nunique() if len(g) else 0
                ),
                "n_base_valid": int(len(base)),
                "n_hvvi_eligible": int(len(hvvi)),
                "n_zero_valid_pixels": int(q.get("zero_valid_pixels", 0)),
                "n_excluded_valid_fraction_below_0.5": int(
                    q.get("excluded_valid_fraction_below_0.5", 0)
                ),
                "n_excluded_n_valid_px_below_250": int(
                    q.get("excluded_n_valid_px_below_250", 0)
                ),
                "n_base_valid_low_green_excluded_from_hvvi": int(
                    q.get("base_valid_low_green_excluded_from_hvvi", 0)
                ),
                "first_scene_date": _date_min(g, "scene_date"),
                "last_scene_date": _date_max(g, "scene_date"),
                "first_base_valid_date": _date_min(base, "scene_date"),
                "last_base_valid_date": _date_max(base, "scene_date"),
                "first_hvvi_eligible_date": _date_min(hvvi, "scene_date"),
                "last_hvvi_eligible_date": _date_max(hvvi, "scene_date"),
                "median_gap_days_all_scenes": all_gap["median_gap_days"],
                "max_gap_days_all_scenes": all_gap["max_gap_days"],
                "n_gaps_over_30d_all_scenes": all_gap["n_gaps_over_30d"],
                "median_gap_days_base_valid": base_gap["median_gap_days"],
                "max_gap_days_base_valid": base_gap["max_gap_days"],
                "n_gaps_over_30d_base_valid": base_gap["n_gaps_over_30d"],
                "median_gap_days_hvvi_eligible": hvvi_gap["median_gap_days"],
                "max_gap_days_hvvi_eligible": hvvi_gap["max_gap_days"],
                "n_gaps_over_30d_hvvi_eligible": hvvi_gap["n_gaps_over_30d"],
                "median_n_px_base_valid": float(base["n_px"].median()) if len(base) else np.nan,
                "min_n_px_base_valid": float(base["n_px"].min()) if len(base) else np.nan,
                "max_n_px_base_valid": float(base["n_px"].max()) if len(base) else np.nan,
                "median_valid_fraction_base_valid": float(base["valid_fraction"].median()) if len(base) else np.nan,
                "min_valid_fraction_base_valid": float(base["valid_fraction"].min()) if len(base) else np.nan,
                "median_masked_fraction_all_scenes": float(g["masked_fraction"].median()) if len(g) else np.nan,
                "median_ndvi_mean_hvvi_eligible": float(hvvi["ndvi_mean"].median()) if len(hvvi) else np.nan,
                "median_spatial_cv_pct_hvvi_eligible": float(hvvi["ndvi_cv_pct"].median()) if len(hvvi) else np.nan,
                "das_min": float(das_values.min()) if len(das_values) else np.nan,
                "das_max": float(das_values.max()) if len(das_values) else np.nan,
                "interpolation_applied": False,
                "series_granularity": "per_acquisition_calendar_date_no_interpolation",
            }
        )
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_runtime_args(parser, include_force=True)
    args = parser.parse_args(argv)
    run(runtime_root=args.runtime_root, force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
