"""Shared constants and helpers for the Row Crop Intelligence Dashboard.

This subskill reuses the existing ``data-pipeline`` runtime tree read-only. All
new inputs, caches, derived tables and reports live in the dedicated project
namespace ``${DATA_PIPELINE_DATA_ROOT}/row-crop-intelligence-dashboard`` where
``DATA_PIPELINE_DATA_ROOT`` is the shared runtime root (default
``~/my-farm-advisor-runtime``). Nothing here writes into the data-pipeline
tree itself.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Project / runtime layout
# ---------------------------------------------------------------------------

PROJECT_NAMESPACE = "row-crop-intelligence-dashboard"
DEFAULT_GROWER_SLUG = "au-grain-grower"


@dataclass(frozen=True)
class RuntimePaths:
    """Resolved paths for the project namespace and its read-only inputs."""

    shared_root: Path
    data_pipeline_root: Path
    project_root: Path
    grower_slug: str = DEFAULT_GROWER_SLUG

    @property
    def farms_root(self) -> Path:
        return self.data_pipeline_root / "growers" / self.grower_slug / "farms"

    @property
    def inputs_dir(self) -> Path:
        return self.project_root / "inputs"

    @property
    def tables_dir(self) -> Path:
        return self.project_root / "derived" / "tables"

    @property
    def cache_dir(self) -> Path:
        return self.project_root / "derived" / "cache"

    @property
    def reports_dir(self) -> Path:
        return self.project_root / "reports"

    @property
    def workbook_path(self) -> Path:
        return self.inputs_dir / "Planting dates.xlsx"

    @property
    def historical_boundaries_dir(self) -> Path:
        return self.inputs_dir / "historical_boundaries"

    def ensure_project_dirs(self) -> None:
        for path in (self.inputs_dir, self.tables_dir, self.cache_dir, self.reports_dir):
            path.mkdir(parents=True, exist_ok=True)


def _normalise_shared_root(path: str | Path) -> Path:
    resolved = Path(path).expanduser().resolve()
    # Accept either the shared runtime root (convention) or its data-pipeline
    # child if a caller points at the tree directly.
    if resolved.name == "data-pipeline":
        return resolved.parent
    return resolved


def resolve_runtime_paths(runtime_root: str | Path | None = None) -> RuntimePaths:
    """Resolve the shared runtime root and project namespace.

    Precedence: explicit ``runtime_root`` argument, then
    ``DATA_PIPELINE_DATA_ROOT``, then ``~/my-farm-advisor-runtime``.
    Nothing is hardcoded to a particular user's home directory.
    """

    if runtime_root is not None and str(runtime_root).strip():
        shared = _normalise_shared_root(runtime_root)
    else:
        env_value = os.environ.get("DATA_PIPELINE_DATA_ROOT", "").strip()
        if env_value:
            shared = _normalise_shared_root(env_value)
        else:
            shared = _normalise_shared_root(Path.home() / "my-farm-advisor-runtime")
    return RuntimePaths(
        shared_root=shared,
        data_pipeline_root=shared / "data-pipeline",
        project_root=shared / PROJECT_NAMESPACE,
    )


def add_runtime_args(parser: Any, include_force: bool = False) -> None:
    """Attach the common runtime CLI flags."""

    parser.add_argument(
        "--runtime-root",
        default=None,
        help=(
            "Shared runtime root (default: $DATA_PIPELINE_DATA_ROOT or "
            "~/my-farm-advisor-runtime)"
        ),
    )
    if include_force:
        parser.add_argument(
            "--force",
            action="store_true",
            help="Rebuild cached inputs/outputs even when an up-to-date cache exists",
        )


# ---------------------------------------------------------------------------
# Farm, year and workbook conventions
# ---------------------------------------------------------------------------

YEARS = (2022, 2023, 2024, 2025, 2026)
HISTORICAL_BOUNDARY_YEARS = (2022, 2023, 2024)

FARM_SLUGS = (
    "brentwood",
    "caroleese",
    "kanoona",
    "rio",
    "tullokan",
    "woodlands",
)

FARM_SLUG_TO_LABEL = {
    "brentwood": "Brentwood",
    "caroleese": "Caroleese",
    "kanoona": "Kanoona",
    "rio": "Rio",
    "tullokan": "Tullokan / Dalkeith",
    "woodlands": "Woodlands",
}

FARM_SLUG_TO_ZONE = {
    "brentwood": "Lease country",
    "caroleese": "Trungley Hall",
    "kanoona": "Harden",
    "rio": "Lease country",
    "tullokan": "Trungley Hall",
    "woodlands": "Lease country",
}

WORKBOOK_FARM_TO_SLUG = {
    "Brentwood": "brentwood",
    "Caroleese": "caroleese",
    "Kanoona": "kanoona",
    "Rio": "rio",
    "Tullokan / Dalkeith": "tullokan",
    "Woodlands": "woodlands",
}

SHAPEFILE_FARM_TO_SLUG = {
    "Brentwood (lease)": "brentwood",
    "Caroleese": "caroleese",
    "Kanoona": "kanoona",
    "Rio (lease)": "rio",
    "Tullokan / Dalkeith": "tullokan",
    "Woodlands (lease)": "woodlands",
}

# Historical Kanoona sub-paddocks retired in the 2025 boundary revision.
SPLITS = {
    "Copperbella Creek": "Copperbella",
    "Hayshed": "Lane Lucerne",
    "House": "Oat Paddock",
}
SPLIT_NAMES = set(SPLITS) | set(SPLITS.values())

PASTURE_LABEL = "Pasture – Annual Pasture"
ESTABLISHED_PASTURE_STATUS = "sowing_date_not_applicable_established_pasture"


def under_management(farm_slug: str, year: int) -> bool:
    """Return whether a farm is inside its management term for a year."""

    if farm_slug == "brentwood":
        return year >= 2024
    if farm_slug == "woodlands":
        return year >= 2025
    if farm_slug == "rio":
        return year <= 2025
    return 2022 <= year <= 2026


def canonical_crop_label(crop: object) -> str:
    text = "" if crop is None else str(crop).strip()
    if text == "Pasture":
        return PASTURE_LABEL
    return text


def classify_pasture(crop: object, sowing_date: object) -> str:
    text = "" if crop is None else str(crop).strip()
    has_date = pd.notna(sowing_date) and str(sowing_date).strip() not in ("", "None", "NaT")
    if text == "Pasture":
        return "sown_pasture" if has_date else "established_pasture"
    if not text:
        return "no_crop_record"
    return "sown_crop" if has_date else "missing_sowing_date"


def sowing_date_status_for(pasture_class: str) -> str:
    if pasture_class == "established_pasture":
        return ESTABLISHED_PASTURE_STATUS
    return "recorded"


def das_hvvi_exclusion_reason(pasture_class: str) -> str:
    if pasture_class == "established_pasture":
        return "established_pasture_excluded_from_DAS_HVVI"
    if pasture_class == "sown_pasture":
        return "sown_pasture_excluded_from_DAS_HVVI"
    return ""


# ---------------------------------------------------------------------------
# HVVI / quality contract
# ---------------------------------------------------------------------------

MIN_VALID_FRACTION = 0.5
MIN_VALID_PX = 250
MIN_HVVI_NDVI_MEAN = 0.1
MIN_HVVI_OBS = 3
# Approved primary DAS bands only. HVVI is never calculated at DAS >= 180.
HVVI_DAS_BANDS = (
    (0, 59, "0-59"),
    (60, 119, "60-119"),
    (120, 179, "120-179"),
)
MAX_HVVI_DAS = 179
MONTHLY_PASTURE_HVVI_ENABLED = False

THRESHOLD_CONTRACT = {
    "min_valid_fraction": MIN_VALID_FRACTION,
    "min_valid_px": MIN_VALID_PX,
    "min_hvvi_ndvi_mean": MIN_HVVI_NDVI_MEAN,
    "min_hvvi_observations": MIN_HVVI_OBS,
    "hvvi_das_bands": [label for _, _, label in HVVI_DAS_BANDS],
    "max_hvvi_das": MAX_HVVI_DAS,
    "monthly_pasture_hvvi_enabled": MONTHLY_PASTURE_HVVI_ENABLED,
}


# ---------------------------------------------------------------------------
# Boolean / CSV / hashing helpers
# ---------------------------------------------------------------------------


def as_bool(value: object) -> bool:
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if value is None:
        return False
    if isinstance(value, (int, float, np.integer, np.floating)):
        if isinstance(value, float) and math.isnan(value):
            return False
        return bool(value)
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def bool_series(series: pd.Series) -> pd.Series:
    return series.map(as_bool).astype(bool)


def write_csv(df: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, lineterminator="\n")
    return path


def write_json(payload: Any, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8",
    )
    return path


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def require_runtime_inputs(paths: RuntimePaths) -> None:
    if not paths.data_pipeline_root.is_dir():
        raise SystemExit(
            f"data-pipeline runtime tree not found at {paths.data_pipeline_root}; "
            "set DATA_PIPELINE_DATA_ROOT or pass --runtime-root"
        )
