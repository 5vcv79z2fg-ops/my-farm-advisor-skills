#!/usr/bin/env python3
"""Controlled, additive-only SILO climate refresh for the dashboard.

This is the only dashboard module that talks to the SILO API. It follows the
existing ``eda-field-comparison/src/fetch_weather.py`` request conventions:

* endpoint: SILO DataDrillDataset.php
* product/variables: ``RXNJE`` (rain, max temp, min temp, radiation, evap pan)
* one snapped 0.05 degree SILO grid point per existing farm location
* caller identity from ``SILO_EMAIL`` in memory only; never written, logged
  or embedded in reports/manifests
* no alternative climate source and no estimated/interpolated observations

The refresh stages raw responses under the dashboard runtime namespace, validates
schema/location/product/units/continuity/duplicates/future dates/six-farm
coverage, compares all overlapping history through 2026-11-30 with the original
read-only SILO cache, quarantines any historical revisions (never applies them)
and promotes only approved new dates (strictly after the base history) into a
dashboard-managed overlay:

    derived/weather_refresh/weather_daily_overlay.csv
    derived/weather_refresh/manifest.json

Original shared ``au-paddocks/`` and ``data-pipeline/`` inputs are read-only and
never modified. A recoverable baseline snapshot must exist under
``stage3b2/baseline/`` before this tool will run.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from common import (  # noqa: E402
    FARM_SLUGS,
    resolve_runtime_paths,
    sha256_file,
    utc_now,
    write_csv,
    write_json,
)

API = "https://www.longpaddock.qld.gov.au/cgi-bin/silo/DataDrillDataset.php"
PRODUCT = "RXNJE"
START_DATE = "2022-01-01"
HISTORY_END = "2026-11-30"
REFRESH_START = "2026-12-01"
VARIABLES = ("rain", "tmax", "tmin", "radiation", "evap_pan")
RAW_VARIABLES = ("daily_rain", "max_temp", "min_temp", "radiation", "evap_pan")
EXPECTED_RAW_COLUMNS = (
    "latitude",
    "longitude",
    "YYYY-MM-DD",
    "daily_rain",
    "daily_rain_source",
    "max_temp",
    "max_temp_source",
    "min_temp",
    "min_temp_source",
    "radiation",
    "radiation_source",
    "evap_pan",
    "evap_pan_source",
    "metadata",
)
CANONICAL_DAILY_COLUMNS = (
    "date",
    "tmax_c",
    "tmin_c",
    "rain_mm",
    "tavg_c",
    "gdd_base_0",
)
OVERLAY_COLUMNS = ("farm_slug",) + CANONICAL_DAILY_COLUMNS

# Existing cache filename stems correspond to the canonical data-pipeline farm
# names used by au_weather.cache_path / fetch_weather.py.
FARM_CACHE_STEMS = {
    "brentwood": "Brentwood_(lease)",
    "caroleese": "Caroleese",
    "kanoona": "Kanoona",
    "rio": "Rio_(lease)",
    "tullokan": "Tullokan_-_Dalkeith",
    "woodlands": "Woodlands_(lease)",
}

OVERLAY_RELATIVE = Path("derived") / "weather_refresh" / "weather_daily_overlay.csv"
OVERLAY_MANIFEST_RELATIVE = Path("derived") / "weather_refresh" / "manifest.json"
BASELINE_MANIFEST_RELATIVE = (
    Path("stage3b2") / "baseline" / "baseline_manifest.json"
)


def _redact(text: str, email: str) -> str:
    safe = str(text)
    if email:
        safe = safe.replace(email, "<redacted>")
    safe = re.sub(r"(username=)[^&\s\"']+", r"\1<redacted>", safe)
    safe = re.sub(r"(password=)[^&\s\"']+", r"\1<redacted>", safe)
    return safe


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _read_email() -> str:
    email = os.environ.get("SILO_EMAIL", "").strip()
    if not email or "@" not in email:
        raise SystemExit(
            "SILO_EMAIL is not set; export the existing SILO caller address for "
            "this process only (never written to a file)."
        )
    return email


def _build_request_url(
    lat: float, lon: float, email: str, start: str, finish: str
) -> str:
    params = {
        "lat": f"{lat:.2f}",
        "lon": f"{lon:.2f}",
        "start": start,
        "finish": finish,
        "format": "csv",
        "comment": PRODUCT,
        "username": email,
        "password": "apirequest",
    }
    return API + "?" + urllib.parse.urlencode(params)


def _fetch_one(url: str, email: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "farm-eda/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            raw = response.read()
            encoding = response.headers.get_content_charset() or "utf-8"
            text = raw.decode(encoding, errors="replace")
    except urllib.error.HTTPError as exc:
        reason = _redact(str(exc.reason), email)
        raise RuntimeError(f"SILO HTTP error {exc.code}: {reason}") from None
    except Exception as exc:  # noqa: BLE001 - sanitize before surfacing
        message = _redact(f"{type(exc).__name__}: {exc}", email)
        raise RuntimeError(f"SILO request failed: {message}") from None
    if not text.strip():
        raise RuntimeError("SILO returned an empty response")
    return text


def _parse_silo_text(text: str) -> pd.DataFrame:
    lines = [line for line in text.splitlines() if line.strip()]
    header_idx = next(
        (
            i
            for i, line in enumerate(lines)
            if "yyyy-mm-dd" in line.lower()
            or line.lower().replace(" ", "").startswith("latitude,longitude,date")
        ),
        None,
    )
    if header_idx is None:
        raise ValueError("no SILO header row found")
    frame = pd.read_csv(
        io.StringIO("\n".join(lines[header_idx:])), skipinitialspace=True
    )
    frame.columns = [str(c).strip() for c in frame.columns]
    lowered = {c.lower(): c for c in frame.columns}
    required_map = {
        "latitude": "latitude",
        "longitude": "longitude",
        "YYYY-MM-DD": "date",
        "daily_rain": "rain",
        "daily_rain_source": "rain_source",
        "max_temp": "tmax",
        "max_temp_source": "tmax_source",
        "min_temp": "tmin",
        "min_temp_source": "tmin_source",
        "radiation": "radiation",
        "radiation_source": "radiation_source",
        "evap_pan": "evap_pan",
        "evap_pan_source": "evap_pan_source",
        "metadata": "metadata",
    }
    missing = [
        name for name in required_map if name.lower() not in lowered
    ]
    if missing:
        raise ValueError(f"SILO response missing columns: {missing}")

    out = pd.DataFrame()
    out["date"] = pd.to_datetime(
        frame[lowered["yyyy-mm-dd"]].astype(str).str.strip(), errors="coerce"
    ).dt.normalize()
    out["latitude"] = pd.to_numeric(
        frame[lowered["latitude"]].astype(str).str.strip(), errors="coerce"
    )
    out["longitude"] = pd.to_numeric(
        frame[lowered["longitude"]].astype(str).str.strip(), errors="coerce"
    )
    for name, canonical in (
        ("daily_rain", "rain"),
        ("max_temp", "tmax"),
        ("min_temp", "tmin"),
        ("radiation", "radiation"),
        ("evap_pan", "evap_pan"),
    ):
        out[canonical] = pd.to_numeric(
            frame[lowered[name]].astype(str).str.strip(), errors="coerce"
        )
        out[f"{canonical}_source"] = pd.to_numeric(
            frame[lowered[f"{name}_source"]].astype(str).str.strip(),
            errors="coerce",
        )
    out["metadata"] = frame[lowered["metadata"]].fillna("").astype(str)
    out = out.sort_values("date", kind="stable").reset_index(drop=True)
    return out


def _metadata_tokens(frame: pd.DataFrame) -> list[str]:
    tokens: set[str] = set()
    for value in frame["metadata"].fillna("").astype(str):
        for token in value.split("|"):
            token = token.strip()
            if token:
                tokens.add(token)
    return sorted(tokens)


def _metadata_value(tokens: list[str], key: str) -> str:
    prefix = f"{key}="
    values = [token[len(prefix) :].strip() for token in tokens if token.startswith(prefix)]
    return ";".join(sorted(set(values)))


def _parse_grid_from_filename(path: Path, stem: str) -> tuple[float, float]:
    match = re.match(
        rf"^{re.escape(stem)}_(-?\d+(?:\.\d+)?)_(-?\d+(?:\.\d+)?)$", path.stem
    )
    if not match:
        raise ValueError(f"cannot parse SILO grid point from {path.name}")
    return float(match.group(1)), float(match.group(2))


def _existing_farm_points(raw_dir: Path) -> dict[str, dict[str, Any]]:
    points: dict[str, dict[str, Any]] = {}
    for farm_slug in FARM_SLUGS:
        stem = FARM_CACHE_STEMS[farm_slug]
        matches = sorted(
            path
            for path in raw_dir.glob(f"{stem}_*.csv")
            if not path.name.startswith("test_")
        )
        if len(matches) != 1:
            raise ValueError(
                f"expected one existing SILO cache for {farm_slug}, found {len(matches)}"
            )
        source = matches[0]
        lat, lon = _parse_grid_from_filename(source, stem)
        # SILO grid is 0.05 degree; existing locations must already be snapped.
        if abs(lat - round(lat / 0.05) * 0.05) > 1e-6 or abs(
            lon - round(lon / 0.05) * 0.05
        ) > 1e-6:
            raise ValueError(f"existing SILO location for {farm_slug} is off-grid")
        points[farm_slug] = {
            "lat": round(lat, 2),
            "lon": round(lon, 2),
            "cache_path": source,
            "cache_filename": source.name,
        }
    return points


def _expected_dates(start: str, end: str) -> list[str]:
    start_date = datetime.strptime(start, "%Y-%m-%d").date()
    end_date = datetime.strptime(end, "%Y-%m-%d").date()
    return [
        (start_date + timedelta(days=offset)).isoformat()
        for offset in range((end_date - start_date).days + 1)
    ]


def verify_baseline(paths) -> dict[str, Any]:
    """Verify the recoverable baseline exists and matches the current inputs."""
    manifest_path = paths.project_root / BASELINE_MANIFEST_RELATIVE
    if not manifest_path.is_file():
        raise RuntimeError(
            f"recoverable baseline manifest missing at {manifest_path}; "
            "create the baseline before refreshing runtime data"
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    baseline_dir = manifest_path.parent
    errors: list[str] = []
    checked = 0
    for entry in manifest.get("files", []):
        rel = entry["baseline_path"]
        source_path = Path(entry["source_path"])
        copied_path = baseline_dir / rel
        if not copied_path.is_file():
            errors.append(f"baseline copy missing: {rel}")
            continue
        if sha256_file(copied_path) != entry["baseline_sha256"]:
            errors.append(f"baseline copy changed: {rel}")
        if not source_path.is_file():
            errors.append(f"source missing: {source_path}")
            continue
        if sha256_file(source_path) != entry["sha256"]:
            errors.append(f"source changed since baseline: {source_path}")
        checked += 1
    if errors:
        raise RuntimeError(
            "baseline verification failed (runtime inputs changed before refresh): "
            + "; ".join(errors[:10])
        )
    return {
        "manifest_path": str(manifest_path),
        "manifest_sha256": sha256_file(manifest_path),
        "baseline_dir": str(baseline_dir),
        "files_verified": checked,
    }


def _manifest_entries_for(paths) -> dict[str, dict[str, Any]]:
    manifest_path = paths.project_root / BASELINE_MANIFEST_RELATIVE
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return {entry["source_path"]: entry for entry in manifest["files"]}


def _check_shared_read_only(paths) -> dict[str, str]:
    """Confirm every shared read-only input copied at baseline is unchanged.

    Only the shared ``au-paddocks/`` SILO cache and ``data-pipeline/`` farm
    tables are checked; the dashboard's own project namespace is excluded.
    """
    entries = _manifest_entries_for(paths)
    shared_root = paths.shared_root
    errors = []
    checked = 0
    for source_path, entry in entries.items():
        try:
            relative = Path(source_path).resolve().relative_to(shared_root.resolve())
        except ValueError:
            continue
        if not relative.parts or relative.parts[0] not in {
            "au-paddocks",
            "data-pipeline",
        }:
            continue
        path = Path(source_path)
        if not path.is_file() or sha256_file(path) != entry["sha256"]:
            errors.append(str(path))
        checked += 1
    if errors:
        raise RuntimeError(
            "shared runtime inputs changed since baseline: " + ", ".join(errors[:10])
        )
    return {"shared_files_verified": checked}


def stage_raw_responses(
    paths,
    points: dict[str, dict[str, Any]],
    refresh_date: str,
    refresh_id: str,
    email: str,
    reuse_staged: bool = False,
) -> tuple[Path, dict[str, Any]]:
    raw_dir = (
        paths.project_root
        / "derived"
        / "cache"
        / "silo_refresh"
        / refresh_id
        / "raw"
    )
    raw_dir.mkdir(parents=True, exist_ok=True)
    expected_files = {
        slug: raw_dir / info["cache_filename"] for slug, info in points.items()
    }
    if reuse_staged:
        missing = [str(path) for path in expected_files.values() if not path.is_file()]
        if missing:
            raise RuntimeError(f"staged response missing: {missing}")
        reuse = True
    else:
        existing = [path for path in expected_files.values() if path.exists()]
        if existing:
            raise RuntimeError(
                "staged responses already exist; use --reuse-stage or a new refresh id: "
                + ", ".join(str(path) for path in existing)
            )
        reuse = False

    stage_meta: dict[str, Any] = {}
    for slug in FARM_SLUGS:
        info = points[slug]
        dest = expected_files[slug]
        if not reuse:
            url = _build_request_url(
                info["lat"],
                info["lon"],
                email,
                START_DATE.replace("-", ""),
                refresh_date.replace("-", ""),
            )
            text = _fetch_one(url, email)
            if email and email in text:
                raise RuntimeError(
                    "refusing to persist a SILO response containing caller address"
                )
            dest.write_text(text, encoding="utf-8")
            fetched_at = utc_now()
            time.sleep(1.0)
        else:
            text = dest.read_text(encoding="utf-8")
            fetched_at = None
        stage_meta[slug] = {
            "farm_slug": slug,
            "lat": info["lat"],
            "lon": info["lon"],
            "cache_filename": info["cache_filename"],
            "raw_relative_path": str(dest.relative_to(paths.project_root)),
            "raw_bytes": dest.stat().st_size,
            "raw_sha256": sha256_file(dest),
            "fetched_at_utc": fetched_at,
            "reused_existing_stage": reuse,
        }
    stage_manifest = {
        "schema_version": "silo-refresh-stage-v1",
        "refresh_id": refresh_id,
        "refresh_date": refresh_date,
        "created_at_utc": utc_now(),
        "request": {
            "endpoint": API,
            "method": "GET",
            "query_parameters": {
                "lat": "existing snapped farm grid point (0.05 degree)",
                "lon": "existing snapped farm grid point (0.05 degree)",
                "start": START_DATE.replace("-", ""),
                "finish": refresh_date.replace("-", ""),
                "format": "csv",
                "comment": PRODUCT,
                "password": "apirequest",
                "username": "<from SILO_EMAIL environment; never stored>",
            },
            "caller_identity": "SILO_EMAIL read in memory; not written to any file",
            "variables": list(RAW_VARIABLES),
            "product": PRODUCT,
        },
        "farms": stage_meta,
    }
    stage_path = raw_dir.parent / "stage_manifest.json"
    write_json(stage_manifest, stage_path)
    return raw_dir, stage_manifest


def _validate_parsed_frame(
    farm_slug: str,
    point: dict[str, Any],
    frame: pd.DataFrame,
    refresh_date: str,
    request_start: str,
    history_end: str,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    tokens = _metadata_tokens(frame)
    reference = _metadata_value(tokens, "reference")
    dataset = _metadata_value(tokens, "dataset")
    extracted = _metadata_value(tokens, "extracted")
    elevation = _metadata_value(tokens, "elevation")

    if reference != PRODUCT:
        errors.append(f"product reference={reference!r}, expected {PRODUCT}")
    if not dataset:
        errors.append("metadata missing dataset")
    if not extracted:
        errors.append("metadata missing extracted")
    else:
        for token in extracted.split(";"):
            if not re.fullmatch(r"\d{8}", token):
                errors.append(f"unparseable extracted token {token!r}")
                continue
            extracted_date = datetime.strptime(token, "%Y%m%d").date().isoformat()
            if extracted_date > refresh_date:
                errors.append(
                    f"metadata extracted={token} is beyond refresh date {refresh_date}"
                )

    if frame["date"].isna().any():
        errors.append("unparseable/blank dates present")
    dates = frame["date"].dropna().dt.strftime("%Y-%m-%d")
    duplicate_dates = sorted(dates[dates.duplicated()].unique().tolist())
    if duplicate_dates:
        errors.append(f"duplicate dates: {duplicate_dates[:10]}")

    # Location checks: the response must be for the existing snapped farm point.
    lat_values = frame["latitude"].dropna()
    lon_values = frame["longitude"].dropna()
    if len(lat_values) != len(frame) or len(lon_values) != len(frame):
        errors.append("missing latitude/longitude on one or more rows")
    elif not (
        np.allclose(lat_values.astype(float), float(point["lat"]), atol=1e-4)
        and np.allclose(lon_values.astype(float), float(point["lon"]), atol=1e-4)
    ):
        errors.append(
            f"response coordinates ({lat_values.min()},{lon_values.min()}) do not "
            f"match existing farm point ({point['lat']},{point['lon']})"
        )

    # Chronological continuity across the entire requested history.
    unique_dates = sorted(dates.unique().tolist())
    if not unique_dates:
        errors.append("no observation dates")
        min_date = max_date = ""
    else:
        min_date, max_date = unique_dates[0], unique_dates[-1]
        if min_date != request_start:
            errors.append(f"first date {min_date} != requested start {request_start}")
        if max_date > refresh_date:
            errors.append(f"observation date {max_date} is beyond current date {refresh_date}")
        if max_date < history_end:
            errors.append(f"no observations after history cutoff {history_end}")
        expected = _expected_dates(min_date, max_date)
        missing = sorted(set(expected) - set(unique_dates))
        if missing:
            errors.append(
                f"missing {len(missing)} expected date(s): {missing[:12]}"
            )
        new_expected = _expected_dates(
            (datetime.strptime(history_end, "%Y-%m-%d").date() + timedelta(days=1)).isoformat(),
            max_date,
        )
        new_present = [d for d in unique_dates if d > history_end]
        new_missing = sorted(set(new_expected) - set(new_present))
        if new_missing:
            errors.append(
                f"new-period missing expected date(s): {new_missing[:12]}"
            )
        if not new_present:
            errors.append("no new dates after history cutoff")

    # Values/units/conventions: finite numeric values in plausible physical ranges.
    null_counts = {}
    range_problems = []
    for col in ("rain", "tmax", "tmin", "radiation", "evap_pan"):
        series = frame[col]
        n_null = int(series.isna().sum())
        null_counts[col] = n_null
        if n_null:
            errors.append(f"null/non-numeric values in {col}: {n_null}")
            continue
        if col == "rain" and (series < 0).any():
            range_problems.append("daily_rain < 0")
        if col in ("radiation", "evap_pan") and (series < 0).any():
            range_problems.append(f"{col} < 0")
        if col in ("tmax", "tmin") and ((series < -60) | (series > 60)).any():
            range_problems.append(f"{col} outside [-60, 60] C")
    if not frame.empty and not frame[["tmax", "tmin"]].isna().any().any():
        bad_order = int((frame["tmax"] < frame["tmin"] - 1e-9).sum())
        if bad_order:
            range_problems.append(f"tmax < tmin on {bad_order} row(s)")
    if range_problems:
        errors.append("value/unit sanity failure: " + "; ".join(range_problems))

    new_frame = frame[frame["date"] > pd.Timestamp(history_end)].copy()
    if new_frame.empty:
        new_range_problems = []
    else:
        new_range_problems = []
        if (new_frame["tmax"] < new_frame["tmin"] - 1e-9).any():
            new_range_problems.append("tmax < tmin in new dates")
    if new_range_problems:
        errors.append("; ".join(new_range_problems))

    source_summary: dict[str, Any] = {}
    source_change_dates: dict[str, list[str]] = {}
    for col in ("rain", "tmax", "tmin", "radiation", "evap_pan"):
        src_col = f"{col}_source"
        old_mask = frame["date"] <= pd.Timestamp(history_end)
        hist_counts = (
            frame.loc[old_mask, src_col].dropna().astype(int).value_counts().sort_index().to_dict()
        )
        new_counts = (
            frame.loc[~old_mask, src_col].dropna().astype(int).value_counts().sort_index().to_dict()
        )
        common_hist = set(hist_counts)
        if new_counts and not set(new_counts).issubset(common_hist):
            change_dates = frame.loc[
                (~old_mask) & (~frame[src_col].isin(common_hist)), "date"
            ].dt.strftime("%Y-%m-%d").tolist()
            source_change_dates[col] = change_dates
        source_summary[col] = {
            "historical_all_dates_counts": {str(k): int(v) for k, v in hist_counts.items()},
            "new_dates_counts": {str(k): int(v) for k, v in new_counts.items()},
            "new_code_not_in_historical_counts": sorted(
                str(int(v)) for v in set(new_counts) - common_hist
            ),
        }
    for col, dates in source_change_dates.items():
        unseen = source_summary[col]["new_code_not_in_historical_counts"]
        warnings.append(
            f"{col} source code(s) {', '.join(unseen)} on {len(dates)} new date(s) "
            f"({dates[0]}..{dates[-1]}); preserved as delivered and disclosed"
        )

    return {
        "farm_slug": farm_slug,
        "lat": point["lat"],
        "lon": point["lon"],
        "row_count": int(len(frame)),
        "min_date": min_date,
        "max_date": max_date,
        "duplicate_dates": duplicate_dates,
        "metadata_tokens": tokens,
        "product_reference": reference,
        "dataset": dataset,
        "extracted": extracted,
        "elevation": elevation,
        "null_counts": null_counts,
        "source_code_summary": source_summary,
        "new_rows_with_unseen_source_code": source_change_dates,
        "errors": errors,
        "warnings": warnings,
    }


def _diff_historical(
    farm_slug: str,
    baseline_frame: pd.DataFrame,
    refreshed_frame: pd.DataFrame,
    history_end: str,
) -> dict[str, Any]:
    old = baseline_frame[baseline_frame["date"] <= pd.Timestamp(history_end)].copy()
    new = refreshed_frame[refreshed_frame["date"] <= pd.Timestamp(history_end)].copy()
    old_by_date = {d.strftime("%Y-%m-%d"): row for d, row in zip(old["date"], old.to_dict("records"))}
    new_by_date = {d.strftime("%Y-%m-%d"): row for d, row in zip(new["date"], new.to_dict("records"))}
    baseline_dates = set(old_by_date)
    refreshed_dates = set(new_by_date)
    missing_dates = sorted(baseline_dates - refreshed_dates)
    extra_dates = sorted(refreshed_dates - baseline_dates)

    changes: list[dict[str, Any]] = []
    affected_dates: set[str] = set()
    affected_variables: set[str] = set()
    value_change_count = 0
    source_change_count = 0
    for date_str in sorted(baseline_dates & refreshed_dates):
        a = old_by_date[date_str]
        b = new_by_date[date_str]
        for col in ("rain", "tmax", "tmin", "radiation", "evap_pan"):
            av, bv = a.get(col), b.get(col)
            same = False
            if pd.isna(av) and pd.isna(bv):
                same = True
            elif not pd.isna(av) and not pd.isna(bv):
                same = bool(abs(float(av) - float(bv)) <= 1e-9)
            if not same:
                changes.append(
                    {
                        "farm_slug": farm_slug,
                        "date": date_str,
                        "field": col,
                        "change_type": "value",
                        "baseline_value": av,
                        "refreshed_value": bv,
                    }
                )
                affected_dates.add(date_str)
                affected_variables.add(col)
                value_change_count += 1
            src = f"{col}_source"
            asv, bsv = a.get(src), b.get(src)
            same_src = (pd.isna(asv) and pd.isna(bsv)) or (
                not pd.isna(asv)
                and not pd.isna(bsv)
                and float(asv) == float(bsv)
            )
            if not same_src:
                changes.append(
                    {
                        "farm_slug": farm_slug,
                        "date": date_str,
                        "field": src,
                        "change_type": "source_code",
                        "baseline_value": asv,
                        "refreshed_value": bsv,
                    }
                )
                affected_dates.add(date_str)
                affected_variables.add(src)
                source_change_count += 1
    return {
        "farm_slug": farm_slug,
        "baseline_historical_rows": int(len(old)),
        "refreshed_historical_rows": int(len(new)),
        "historical_missing_dates": missing_dates,
        "historical_extra_dates": extra_dates,
        "changes": changes,
        "affected_dates": sorted(affected_dates),
        "affected_variables": sorted(affected_variables),
        "value_change_count": value_change_count,
        "source_code_change_count": source_change_count,
    }


def _to_canonical_daily(frame: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(
        {
            "date": frame["date"].dt.strftime("%Y-%m-%d"),
            "tmax_c": frame["tmax"].astype(float),
            "tmin_c": frame["tmin"].astype(float),
            "rain_mm": frame["rain"].astype(float),
            "tavg_c": (frame["tmax"].astype(float) + frame["tmin"].astype(float)) / 2.0,
        }
    )
    out["gdd_base_0"] = np.maximum(0.0, out["tavg_c"])
    return out[list(CANONICAL_DAILY_COLUMNS)]


def _load_baseline_weather_by_farm(paths) -> dict[str, Path]:
    result: dict[str, Path] = {}
    root = paths.farms_root
    for slug in FARM_SLUGS:
        path = root / slug / "derived" / "tables" / "weather_daily.csv"
        if not path.is_file():
            raise RuntimeError(f"base weather table missing: {path}")
        result[slug] = path
    return result


def validate_staged_responses(
    paths,
    points: dict[str, dict[str, Any]],
    raw_dir: Path,
    refresh_date: str,
    refresh_id: str,
) -> dict[str, Any]:
    baseline_info = verify_baseline(paths)
    shared_info = _check_shared_read_only(paths)
    shared_raw_dir = paths.shared_root / "au-paddocks" / "weather" / "raw"
    errors: list[str] = []
    warnings: list[str] = []

    stage_manifest_path = raw_dir.parent / "stage_manifest.json"
    stage_manifest = json.loads(stage_manifest_path.read_text(encoding="utf-8"))

    farm_reports: dict[str, Any] = {}
    frames: dict[str, pd.DataFrame] = {}
    baseline_frames: dict[str, pd.DataFrame] = {}
    historical_changes: list[dict[str, Any]] = []
    quarantine_rows: list[dict[str, Any]] = []

    all_dataset_values: set[str] = set()
    all_reference_values: set[str] = set()
    all_baseline_dataset_values: set[str] = set()
    all_baseline_reference_values: set[str] = set()

    for slug in FARM_SLUGS:
        info = points[slug]
        staged_path = raw_dir / info["cache_filename"]
        baseline_raw_path = info["cache_path"]
        if not staged_path.is_file():
            errors.append(f"{slug}: staged raw response missing")
            continue
        if not baseline_raw_path.is_file():
            errors.append(f"{slug}: baseline raw cache missing")
            continue
        new_text = staged_path.read_text(encoding="utf-8")
        old_text = baseline_raw_path.read_text(encoding="utf-8")
        try:
            new_frame = _parse_silo_text(new_text)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{slug}: cannot parse staged response: {exc}")
            continue
        try:
            old_frame = _parse_silo_text(old_text)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{slug}: cannot parse baseline cache: {exc}")
            continue
        frames[slug] = new_frame
        baseline_frames[slug] = old_frame

        report = _validate_parsed_frame(
            slug,
            info,
            new_frame,
            refresh_date=refresh_date,
            request_start=START_DATE,
            history_end=HISTORY_END,
        )
        # Verify staged file hash matches stage manifest.
        stage_entry = stage_manifest.get("farms", {}).get(slug, {})
        actual_hash = sha256_file(staged_path)
        if stage_entry.get("raw_sha256") != actual_hash:
            report["errors"].append("staged raw sha256 differs from stage manifest")
        report["raw_sha256"] = actual_hash
        report["raw_relative_path"] = str(staged_path.relative_to(paths.project_root))
        report["baseline_raw_sha256"] = sha256_file(baseline_raw_path)
        report["baseline_rows"] = int(len(old_frame))
        all_dataset_values.add(report.get("dataset", ""))
        all_reference_values.add(report.get("product_reference", ""))
        old_tokens = _metadata_tokens(old_frame)
        baseline_dataset = _metadata_value(old_tokens, "dataset")
        baseline_reference = _metadata_value(old_tokens, "reference")
        all_baseline_dataset_values.add(baseline_dataset)
        all_baseline_reference_values.add(baseline_reference)
        report["baseline_product_reference"] = baseline_reference
        report["baseline_dataset"] = baseline_dataset
        if baseline_reference != report.get("product_reference"):
            report["errors"].append(
                f"product reference differs from baseline cache "
                f"({baseline_reference!r} -> {report.get('product_reference')!r})"
            )
        if baseline_dataset != report.get("dataset"):
            report["errors"].append(
                f"dataset metadata differs from baseline cache "
                f"({baseline_dataset!r} -> {report.get('dataset')!r})"
            )

        diff = _diff_historical(slug, old_frame, new_frame, HISTORY_END)
        report["historical_diff"] = {
            "baseline_historical_rows": diff["baseline_historical_rows"],
            "refreshed_historical_rows": diff["refreshed_historical_rows"],
            "historical_missing_dates": diff["historical_missing_dates"],
            "historical_extra_dates": diff["historical_extra_dates"],
            "value_change_count": diff["value_change_count"],
            "source_code_change_count": diff["source_code_change_count"],
            "affected_dates": diff["affected_dates"],
            "affected_variables": diff["affected_variables"],
        }
        historical_changes.extend(diff["changes"])
        if diff["historical_missing_dates"]:
            warnings.append(
                f"{slug}: refreshed response lacks {len(diff['historical_missing_dates'])} "
                "baseline historical dates (not applied; base history preserved)"
            )
        if diff["historical_extra_dates"]:
            warnings.append(
                f"{slug}: refreshed response adds unexpected historical dates: "
                f"{diff['historical_extra_dates'][:10]}"
            )
        if diff["changes"]:
            changed_row_dates = set(diff["affected_dates"])
            for row in new_frame[
                new_frame["date"].isin(pd.to_datetime(sorted(changed_row_dates)))
            ].itertuples(index=False):
                quarantine_rows.append(
                    {
                        "farm_slug": slug,
                        "date": row.date.strftime("%Y-%m-%d"),
                        "latitude": row.latitude,
                        "longitude": row.longitude,
                        "rain": row.rain,
                        "rain_source": row.rain_source,
                        "tmax": row.tmax,
                        "tmax_source": row.tmax_source,
                        "tmin": row.tmin,
                        "tmin_source": row.tmin_source,
                        "radiation": row.radiation,
                        "radiation_source": row.radiation_source,
                        "evap_pan": row.evap_pan,
                        "evap_pan_source": row.evap_pan_source,
                        "metadata": row.metadata,
                    }
                )
            warnings.append(
                f"{slug}: {diff['value_change_count']} historical value change(s) and "
                f"{diff['source_code_change_count']} source-code change(s) on "
                f"{len(diff['affected_dates'])} date(s); quarantined, not applied"
            )
        for err in report["errors"]:
            errors.append(f"{slug}: {err}")
        warnings.extend(f"{slug}: {w}" for w in report["warnings"])
        farm_reports[slug] = report

    # Cross-farm consistency checks.
    if len(farm_reports) != len(FARM_SLUGS):
        errors.append(
            f"expected coverage for {len(FARM_SLUGS)} farms, validated {len(farm_reports)}"
        )
    if len(all_reference_values) != 1 or PRODUCT not in all_reference_values:
        errors.append(
            f"inconsistent SILO product references across farms: {sorted(all_reference_values)}"
        )
    if len(all_dataset_values) != 1 or "" in all_dataset_values:
        errors.append(
            f"inconsistent SILO dataset metadata across farms: {sorted(all_dataset_values)}"
        )
    if len(all_baseline_reference_values) != 1 or PRODUCT not in all_baseline_reference_values:
        errors.append(
            f"baseline SILO product reference inconsistent: "
            f"{sorted(all_baseline_reference_values)}"
        )
    if len(all_baseline_dataset_values) != 1 or "" in all_baseline_dataset_values:
        errors.append(
            f"baseline SILO dataset metadata inconsistent: "
            f"{sorted(all_baseline_dataset_values)}"
        )

    # New-date coverage, duplicates, continuity and common reporting cutoff.
    new_date_ranges: dict[str, dict[str, Any]] = {}
    new_rows_by_farm: dict[str, pd.DataFrame] = {}
    for slug, frame in frames.items():
        new = frame[frame["date"] > pd.Timestamp(HISTORY_END)].copy()
        new_rows_by_farm[slug] = new
        dates = sorted(new["date"].dt.strftime("%Y-%m-%d").unique().tolist())
        new_date_ranges[slug] = {
            "rows": int(len(new)),
            "min_date": dates[0] if dates else "",
            "max_date": dates[-1] if dates else "",
            "unique_dates": len(dates),
            "duplicate_dates": sorted(
                set(
                    new["date"]
                    .dt.strftime("%Y-%m-%d")
                    .loc[new["date"].dt.strftime("%Y-%m-%d").duplicated()]
                )
            ),
        }
    if len(new_rows_by_farm) == len(FARM_SLUGS):
        max_dates = [new_date_ranges[s]["max_date"] for s in FARM_SLUGS]
        min_dates = [new_date_ranges[s]["min_date"] for s in FARM_SLUGS]
        common_cutoff = min(d for d in max_dates if d) if all(max_dates) else ""
        coverage_equal = len(set(max_dates)) == 1 and len(set(min_dates)) == 1
        if common_cutoff and not coverage_equal:
            warnings.append(
                "per-farm SILO coverage differs "
                f"(min={ {s: new_date_ranges[s]['min_date'] for s in FARM_SLUGS} }, "
                f"max={ {s: new_date_ranges[s]['max_date'] for s in FARM_SLUGS} }); "
                f"overlay will be capped at common reporting cutoff {common_cutoff}"
            )
        for slug in FARM_SLUGS:
            if not new_date_ranges[slug]["rows"]:
                errors.append(f"{slug}: no new observations after {HISTORY_END}")
            if new_date_ranges[slug]["duplicate_dates"]:
                errors.append(
                    f"{slug}: duplicate new dates {new_date_ranges[slug]['duplicate_dates']}"
                )
            if new_date_ranges[slug]["max_date"] > refresh_date:
                errors.append(
                    f"{slug}: new date beyond current date {refresh_date}"
                )
    else:
        common_cutoff = ""
        coverage_equal = False
        max_dates = []
        min_dates = []

    # Historical preservation structural check (overlay will only contain new dates).
    # Base tables/raw cache already verified against baseline hashes.
    history_check = {
        "baseline_snapshot": baseline_info,
        "shared_inputs": shared_info,
        "history_preserved_through": HISTORY_END,
        "base_weather_files_sha256": {
            slug: sha256_file(path)
            for slug, path in _load_baseline_weather_by_farm(paths).items()
        },
        "historical_revisions_found": bool(historical_changes),
        "historical_revisions_applied": False,
        "historical_value_changes": sum(
            1 for row in historical_changes if row["change_type"] == "value"
        ),
        "historical_source_code_changes": sum(
            1 for row in historical_changes if row["change_type"] == "source_code"
        ),
    }

    validation_passed = len(errors) == 0
    report = {
        "schema_version": "silo-refresh-validation-v1",
        "refresh_id": refresh_id,
        "refresh_date": refresh_date,
        "validated_at_utc": utc_now(),
        "requested_start": START_DATE,
        "refresh_start": REFRESH_START,
        "history_preserved_through": HISTORY_END,
        "product": PRODUCT,
        "variables": list(RAW_VARIABLES),
        "validation_passed": validation_passed,
        "errors": errors,
        "warnings": warnings,
        "six_farm_coverage": len(farm_reports) == len(FARM_SLUGS),
        "farms": farm_reports,
        "new_date_ranges": new_date_ranges,
        "common_reporting_cutoff": common_cutoff,
        "coverage_equal_across_farms": coverage_equal,
        "per_farm_max_dates": {slug: new_date_ranges[slug]["max_date"] for slug in new_date_ranges},
        "historical_check": history_check,
        "historical_changes": historical_changes,
    }
    return {
        "report": report,
        "frames": frames,
        "baseline_frames": baseline_frames,
        "new_rows_by_farm": new_rows_by_farm,
        "historical_changes": historical_changes,
        "quarantine_rows": quarantine_rows,
    }


def promote_overlay(
    paths,
    points: dict[str, dict[str, Any]],
    validation: dict[str, Any],
    refresh_date: str,
    refresh_id: str,
) -> dict[str, Any]:
    report = validation["report"]
    if not report["validation_passed"]:
        raise RuntimeError(
            "refusing to promote overlay because validation failed: "
            + "; ".join(report["errors"][:10])
        )
    # Re-verify shared inputs and baseline before writing anything.
    verify_baseline(paths)
    _check_shared_read_only(paths)

    common_cutoff = report.get("common_reporting_cutoff", "")
    if not common_cutoff:
        raise RuntimeError("no common reporting cutoff available for promotion")
    overlay_parts: list[pd.DataFrame] = []
    per_farm: dict[str, Any] = {}
    base_dates: dict[str, Any] = {}
    overlay_min_max: list[tuple[str, str]] = []
    for slug in FARM_SLUGS:
        staged_new_frame = validation["new_rows_by_farm"][slug]
        if staged_new_frame.empty:
            raise RuntimeError(f"{slug}: no approved new rows to promote")
        if (staged_new_frame["date"] <= pd.Timestamp(HISTORY_END)).any():
            raise RuntimeError(f"{slug}: overlay would contain historical rows")
        withheld = staged_new_frame[
            staged_new_frame["date"] > pd.Timestamp(common_cutoff)
        ]
        new_frame = staged_new_frame[
            staged_new_frame["date"] <= pd.Timestamp(common_cutoff)
        ].copy()
        if new_frame.empty:
            raise RuntimeError(
                f"{slug}: no new rows on or before common cutoff {common_cutoff}"
            )
        canonical = _to_canonical_daily(new_frame)
        canonical.insert(0, "farm_slug", slug)
        overlay_parts.append(canonical)
        overlay_min_max.append((canonical["date"].min(), canonical["date"].max()))

        base_weather = pd.read_csv(_load_baseline_weather_by_farm(paths)[slug])
        base_weather["date"] = pd.to_datetime(base_weather["date"], errors="coerce")
        base_min = base_weather["date"].min().strftime("%Y-%m-%d")
        base_max = base_weather["date"].max().strftime("%Y-%m-%d")
        base_dates[slug] = {"min": base_min, "max": base_max, "rows": int(len(base_weather))}
        # Prove the newly approved dates start the day after base history.
        expected_first = (
            datetime.strptime(base_max, "%Y-%m-%d").date() + timedelta(days=1)
        ).isoformat()
        first_new = canonical["date"].min()
        if first_new != expected_first:
            raise RuntimeError(
                f"{slug}: first approved overlay date {first_new} != expected {expected_first}"
            )
        if canonical["date"].max() != common_cutoff:
            raise RuntimeError(
                f"{slug}: approved overlay max date {canonical['date'].max()} "
                f"!= common cutoff {common_cutoff}"
            )
        per_farm[slug] = {
            **points[slug],
            "raw_relative_path": report["farms"][slug]["raw_relative_path"],
            "raw_sha256": report["farms"][slug]["raw_sha256"],
            "baseline_raw_sha256": report["farms"][slug]["baseline_raw_sha256"],
            "baseline_weather_sha256": sha256_file(_load_baseline_weather_by_farm(paths)[slug]),
            "base_weather": base_dates[slug],
            "staged_latest_date": report["new_date_ranges"][slug]["max_date"],
            "withheld_after_common_cutoff_rows": int(len(withheld)),
            "approved_overlay": {
                "rows": int(len(canonical)),
                "min_date": canonical["date"].min(),
                "max_date": canonical["date"].max(),
            },
            "input_weather_date_min": base_min,
            "input_weather_date_max": canonical["date"].max(),
            "source_code_summary": report["farms"][slug]["source_code_summary"],
            "new_rows_with_unseen_source_code": report["farms"][slug][
                "new_rows_with_unseen_source_code"
            ],
            "historical_diff": report["farms"][slug]["historical_diff"],
        }

    unique_ranges = set(overlay_min_max)
    if len(unique_ranges) != 1:
        raise RuntimeError(
            f"approved overlay periods differ across farms: {sorted(unique_ranges)}"
        )

    overlay = pd.concat(overlay_parts, ignore_index=True)
    overlay = overlay[list(OVERLAY_COLUMNS)]
    # Duplicate / ordering validation before write.
    dup = overlay.duplicated(subset=["farm_slug", "date"], keep=False)
    if dup.any():
        raise RuntimeError("overlay has duplicate farm/date rows")
    if set(overlay["farm_slug"].unique()) != set(FARM_SLUGS):
        raise RuntimeError("overlay does not cover all six farms")
    if (pd.to_datetime(overlay["date"]) > pd.Timestamp(refresh_date)).any():
        raise RuntimeError("overlay contains future observations")
    if (pd.to_datetime(overlay["date"]) <= pd.Timestamp(HISTORY_END)).any():
        raise RuntimeError("overlay contains historical observations")
    if overlay[list(CANONICAL_DAILY_COLUMNS)].isna().any().any():
        raise RuntimeError("overlay contains null values")

    overlay_path = paths.project_root / OVERLAY_RELATIVE
    manifest_path = paths.project_root / OVERLAY_MANIFEST_RELATIVE
    write_csv(overlay.sort_values(["farm_slug", "date"], kind="stable"), overlay_path)

    manifest = {
        "schema_version": "silo-additive-refresh-v1",
        "refresh_id": refresh_id,
        "approved_at_utc": utc_now(),
        "mode": "additive_only_after_history_cutoff",
        "product": PRODUCT,
        "variables": list(RAW_VARIABLES),
        "units": {
            "tmax_c": "degC",
            "tmin_c": "degC",
            "rain_mm": "mm",
            "tavg_c": "degC",
            "gdd_base_0": "degC-days (base 0 degC, max(0, tavg))",
        },
        "conventions": {
            "daily_aggregation": "SILO daily 0.05 degree grid point per farm",
            "date_window": "requested 2022-01-01 to refresh date; promote only dates after 2026-11-30",
            "tavg_c": "(tmax_c + tmin_c) / 2",
            "gdd_base_0": "max(0, tavg_c)",
            "spatial_scale": "farm_level_silo_grid_context_not_paddock",
            "interpolation_or_estimation": False,
        },
        "requested_history_start": START_DATE,
        "refresh_start": REFRESH_START,
        "refresh_date": refresh_date,
        "history_preserved_through": HISTORY_END,
        "common_reporting_cutoff": report["common_reporting_cutoff"],
        "coverage_equal_across_farms": report["coverage_equal_across_farms"],
        "per_farm_max_dates": report["per_farm_max_dates"],
        "withheld_after_common_cutoff_rows_total": int(
            sum(
                info.get("withheld_after_common_cutoff_rows", 0)
                for info in per_farm.values()
            )
        ),
        "base_input_policy": {
            "shared_runtime_modified": False,
            "base_weather_path_template": "data-pipeline/growers/au-grain-grower/farms/<farm_slug>/derived/tables/weather_daily.csv",
            "base_history_preserved": True,
        },
        "overlay": {
            "relative_path": str(OVERLAY_RELATIVE),
            "sha256": sha256_file(overlay_path),
            "rows": int(len(overlay)),
            "size_bytes": overlay_path.stat().st_size,
            "columns": list(OVERLAY_COLUMNS),
        },
        "farms": per_farm,
        "historical_revisions": {
            "detected": bool(report["historical_changes"]),
            "applied": False,
            "value_changes": report["historical_check"]["historical_value_changes"],
            "source_code_changes": report["historical_check"]["historical_source_code_changes"],
            "affected_dates": sorted(
                {row["date"] for row in report["historical_changes"]}
            ),
            "affected_farms": sorted(
                {row["farm_slug"] for row in report["historical_changes"]}
            ),
            "affected_variables": sorted(
                {row["field"] for row in report["historical_changes"]}
            ),
            "quarantine_csv": str(
                Path("stage3b2") / "refresh" / refresh_id / "quarantine" / "historical_revisions.csv"
            ),
            "quarantine_raw_csv": str(
                Path("stage3b2") / "refresh" / refresh_id / "quarantine" / "historical_revised_rows.csv"
            ),
        },
        "validation": {
            "passed": bool(report["validation_passed"]),
            "report": str(
                Path("stage3b2") / "refresh" / refresh_id / "validation_report.json"
            ),
            "six_farm_coverage": report["six_farm_coverage"],
            "warnings": report["warnings"],
        },
        "privacy": {
            "caller_identity": "SILO_EMAIL read in memory only",
            "email_persisted": False,
            "request_url_with_identity_persisted": False,
        },
    }
    write_json(manifest, manifest_path)
    return {"manifest": manifest, "overlay_path": overlay_path, "manifest_path": manifest_path}


def write_refresh_evidence(
    paths,
    refresh_id: str,
    validation: dict[str, Any],
    promotion: dict[str, Any] | None,
) -> dict[str, str]:
    stage_dir = paths.project_root / "stage3b2" / "refresh" / refresh_id
    quarantine_dir = stage_dir / "quarantine"
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    revision_columns = [
        "farm_slug",
        "date",
        "field",
        "change_type",
        "baseline_value",
        "refreshed_value",
    ]
    changes = validation["historical_changes"]
    rev_path = quarantine_dir / "historical_revisions.csv"
    write_csv(pd.DataFrame(changes, columns=revision_columns), rev_path)
    raw_columns = [
        "farm_slug",
        "date",
        "latitude",
        "longitude",
        "rain",
        "rain_source",
        "tmax",
        "tmax_source",
        "tmin",
        "tmin_source",
        "radiation",
        "radiation_source",
        "evap_pan",
        "evap_pan_source",
        "metadata",
    ]
    raw_rows = validation["quarantine_rows"]
    raw_quarantine_path = quarantine_dir / "historical_revised_rows.csv"
    write_csv(pd.DataFrame(raw_rows, columns=raw_columns), raw_quarantine_path)
    report_path = stage_dir / "validation_report.json"
    write_json(validation["report"], report_path)
    summary_path = stage_dir / "quarantine_summary.json"
    write_json(
        {
            "refresh_id": refresh_id,
            "historical_revisions_detected": bool(changes),
            "historical_revisions_applied": False,
            "value_changes": sum(1 for r in changes if r["change_type"] == "value"),
            "source_code_changes": sum(
                1 for r in changes if r["change_type"] == "source_code"
            ),
            "affected_farms": sorted({r["farm_slug"] for r in changes}),
            "affected_dates": sorted({r["date"] for r in changes}),
            "affected_variables": sorted({r["field"] for r in changes}),
            "quarantine_csv": rev_path.name,
            "quarantine_raw_csv": raw_quarantine_path.name,
        },
        summary_path,
    )
    out = {
        "stage_dir": str(stage_dir),
        "validation_report": str(report_path),
        "quarantine_summary": str(summary_path),
        "quarantine_csv": str(rev_path),
        "quarantine_raw_csv": str(raw_quarantine_path),
    }
    if promotion is not None:
        out["overlay_path"] = str(promotion["overlay_path"])
        out["overlay_manifest"] = str(promotion["manifest_path"])
    return out


def run(
    runtime_root=None,
    refresh_date: str | None = None,
    refresh_id: str | None = None,
    reuse_stage: bool = False,
    stage_only: bool = False,
) -> dict[str, Any]:
    paths = resolve_runtime_paths(runtime_root)
    refresh_date = refresh_date or date.today().isoformat()
    refresh_id = refresh_id or date.today().strftime("%Y%m%d")
    verify_baseline(paths)
    _check_shared_read_only(paths)
    points = _existing_farm_points(
        paths.shared_root / "au-paddocks" / "weather" / "raw"
    )
    email = _read_email() if not reuse_stage else os.environ.get("SILO_EMAIL", "").strip()
    if not email and not reuse_stage:
        # _read_email exits; kept defensive for clarity.
        raise SystemExit("SILO_EMAIL is required for a network refresh")

    raw_dir, stage_manifest = stage_raw_responses(
        paths,
        points,
        refresh_date=refresh_date,
        refresh_id=refresh_id,
        email=email,
        reuse_staged=reuse_stage,
    )
    validation = validate_staged_responses(
        paths,
        points,
        raw_dir=raw_dir,
        refresh_date=refresh_date,
        refresh_id=refresh_id,
    )
    report = validation["report"]
    promotion = None
    if not stage_only:
        if report["validation_passed"]:
            promotion = promote_overlay(
                paths, points, validation, refresh_date, refresh_id
            )
        # Even when validation fails we still write the evidence/quarantine for review.
    evidence = write_refresh_evidence(paths, refresh_id, validation, promotion)
    return {
        "refresh_id": refresh_id,
        "refresh_date": refresh_date,
        "validation_passed": report["validation_passed"],
        "errors": report["errors"],
        "warnings": report["warnings"],
        "historical_revisions_detected": bool(report["historical_changes"]),
        "common_reporting_cutoff": report["common_reporting_cutoff"],
        "coverage_equal_across_farms": report["coverage_equal_across_farms"],
        "promoted": promotion is not None,
        "stage_manifest": str(raw_dir.parent / "stage_manifest.json"),
        "evidence": evidence,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-root", default=None)
    parser.add_argument("--refresh-date", default=None, help="YYYY-MM-DD (default: today)")
    parser.add_argument("--refresh-id", default=None, help="stage directory name (default: YYYYMMDD)")
    parser.add_argument(
        "--reuse-stage",
        action="store_true",
        help="Validate existing staged raw responses without network requests",
    )
    parser.add_argument(
        "--stage-only",
        action="store_true",
        help="Fetch/validate and write evidence without promoting the overlay",
    )
    args = parser.parse_args(argv)
    result = run(
        runtime_root=args.runtime_root,
        refresh_date=args.refresh_date,
        refresh_id=args.refresh_id,
        reuse_stage=args.reuse_stage,
        stage_only=args.stage_only,
    )
    print(f"refresh_id: {result['refresh_id']}")
    print(f"validation_passed: {result['validation_passed']}")
    print(f"promoted: {result['promoted']}")
    print(f"historical_revisions_detected: {result['historical_revisions_detected']}")
    print(f"common_reporting_cutoff: {result['common_reporting_cutoff']}")
    print(f"coverage_equal_across_farms: {result['coverage_equal_across_farms']}")
    if result["warnings"]:
        for warning in result["warnings"]:
            print(f"warning: {warning}")
    if result["errors"]:
        for error in result["errors"]:
            print(f"error: {error}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
