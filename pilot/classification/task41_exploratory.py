"""Task 41 exploratory freshwater model training and OBU classification.

Task 41 is an explicitly authorised *exploratory* fit on provisional,
AI-assisted visual screening labels.  It is **not** a validated six-class
classification, not an independent accuracy assessment and not a national
product.  The module enforces that scope in code:

* the independent reference register is untouched (zero accepted labels);
* every label in the Task 41 table is provisional and excluded from
  independent validation;
* the primary predictor frame uses only the 13 dry-window bands 0-12 of the
  frozen feature stack.  ``channel_proximity_m`` (band 13), observation
  support counts, identifiers, strata, label-derived fields and all wet
  optical/radar features are excluded;
* value validity and the frozen observation-support floor are gates, never
  imputed or used as predictors;
* only provisional class 1 (rivers and streams) has enough High-confidence
  support to train; classes 2-6 are unsupported, so the output is a clearly
  named *supported-class* map (class 1 vs exploratory background), never a
  six-class map;
* outputs are written only after label, leakage, spatial-split, sample-count
  and reproducibility gates pass.

The frozen Random Forest configuration and seed from
:mod:`pilot.classification.model` are reused unchanged.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import platform
import re
import sys
import textwrap
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import rasterio
from rasterio.transform import Affine

from pilot.classification.features import DEM_PATH
from pilot.classification.features import FEATURE_COLUMNS as FROZEN_FEATURE_COLUMNS
from pilot.classification.model import (
    MIN_TRAIN_SAMPLES_PER_CLASS,
    RANDOM_SEED,
    RandomForestConfig,
    fit_random_forest,
    model_manifest,
)
from pilot.processing.errors import ProcessingError

CELL_ID = "PILOT-OBU-2018-DRY"
TASK_ID = "PILOT-OBU-2018-TASK41"
SCHEMA_VERSION = "task41_exploratory_v1"

#: Frozen 14-band stack order; Task 41 uses the first 13 bands only.
FULL_FEATURE_COLUMNS: tuple[str, ...] = tuple(FROZEN_FEATURE_COLUMNS)
FEATURE_COLUMNS: tuple[str, ...] = FULL_FEATURE_COLUMNS[:13]
EXCLUDED_STACK_COLUMNS: tuple[str, ...] = FULL_FEATURE_COLUMNS[13:]
if EXCLUDED_STACK_COLUMNS != ("channel_proximity_m",):
    raise RuntimeError(
        "Frozen feature stack contract changed: expected channel_proximity_m "
        f"as band 13, got {EXCLUDED_STACK_COLUMNS!r}."
    )

#: Task 41 training codes.  ``-1`` is a training background role only and is
#: never an OBU class; the map uses ``0`` for the background response, ``1``
#: for provisional class 1 and ``255`` for withheld invalid/unsupported pixels.
CLASS_1_CODE = 1
BACKGROUND_TRAINING_CODE = -1
BACKGROUND_MAP_CODE = 0
WITHHELD_MAP_CODE = 255
MAP_CODES = (BACKGROUND_MAP_CODE, CLASS_1_CODE, WITHHELD_MAP_CODE)

CLASS_NAMES: dict[int, str] = {
    1: "Rivers and streams",
    2: "Natural lakes and ponds",
    3: "Reservoirs and artificial freshwater impoundments",
    4: "Freshwater marshes",
    5: "Freshwater swamps and vegetated wetlands",
    6: "Seasonally inundated freshwater floodplains",
}

#: Frozen observation-support floor used as a gate (never as predictors).
SUPPORT_COLUMNS: tuple[str, ...] = (
    "optical_acquisitions",
    "optical_bins",
    "radar_acquisitions",
    "radar_bins",
)
SUPPORT_FLOORS: dict[str, int] = {
    "optical_acquisitions": 3,
    "optical_bins": 2,
    "radar_acquisitions": 3,
    "radar_bins": 2,
}

#: Value-validity bounds for the 13 dry predictors.  Pixels outside any bound
#: are withheld, never clipped or imputed.
VALUE_BOUNDS: dict[str, tuple[float, float]] = {
    "B02": (0.0, 1.0),
    "B03": (0.0, 1.0),
    "B04": (0.0, 1.0),
    "B08": (0.0, 1.0),
    "B11": (0.0, 1.0),
    "B12": (0.0, 1.0),
    "NDWI": (-1.0, 1.0),
    "MNDWI": (-1.0, 1.0),
    "NDVI": (-1.0, 1.0),
    "VV_dB": (-40.0, 25.0),
    "VH_dB": (-40.0, 10.0),
    "elevation_m": (0.0, 1000.0),
    "slope_deg": (0.0, 90.0),
}

#: Tokens that must never appear in a Task 41 predictor column name.
FORBIDDEN_FEATURE_TOKENS: tuple[str, ...] = (
    "candidate", "label", "blind", "proposed", "target", "class",
    "confidence", "role", "stratum", "strata", "arm", "split", "block",
    "row", "col", "support", "acquisition", "bin", "channel_proximity",
    "engineering", "observed", "water_class", "osm", "glwd", "worldcover",
    "riveratlas", "hydroatlas", "distance", "uncertainty",
)

DEFAULT_THRESHOLDS: tuple[float, ...] = (0.5, 0.6, 0.7, 0.8, 0.9)
DEFAULT_MAP_THRESHOLD = 0.5

# Repository-relative input paths.
STACK_MANIFEST_PATH = Path("docs/datasets/task22_PILOT-OBU-2018-DRY_stack.json")
CLASSIFICATION_MANIFEST_PATH = Path(
    "docs/datasets/task24_PILOT-OBU-2018-DRY_classification.json"
)
FEATURE_STACK_PATH = Path(
    "data/processed/PILOT-OBU-2018-DRY/classification/pilot_feature_stack_20m.tif"
)
S2_COMPOSITE_PATH = Path("data/processed/PILOT-OBU-2018-DRY/S2_features_composite_20m.tif")
S1_COMPOSITE_PATH = Path("data/processed/PILOT-OBU-2018-DRY/S1_gamma0_composite_db.tif")
SUPPORT_RASTER_PATH = Path("data/processed/PILOT-OBU-2018-DRY/observation_support_20m.tif")
WET_S2_COMPOSITE_PATH = Path("data/processed/PILOT-OBU-2018-WET/S2_features_composite_20m.tif")
WET_S1_COMPOSITE_PATH = Path("data/processed/PILOT-OBU-2018-WET/S1_gamma0_composite_db.tif")
WET_SUPPORT_PATH = Path("data/processed/PILOT-OBU-2018-WET/observation_support_20m.tif")
WET_REPAIRED_INDICES_PATH = Path(
    "data/derived/task37/PILOT-OBU-2018-WET/S2_20181027/S2_indices_repaired_20m.tif"
)
WET_REPAIRED_VALID_PATH = Path(
    "data/derived/task37/PILOT-OBU-2018-WET/S2_20181027/"
    "S2_indices_repaired_valid_20m.tif"
)
CANDIDATE_FRAME_PATH = Path("outputs/reference/PILOT-OBU-2018-TASK39/candidate_frame.csv")
LABELS_PATH = Path("outputs/reference/PILOT-OBU-2018-TASK41/task41_provisional_labels.csv")
OUTCOMES_PATH = Path("outputs/reference/PILOT-OBU-2018-TASK41/task41_screening_outcomes.csv")
SCREENING_SUMMARY_PATH = Path(
    "outputs/reference/PILOT-OBU-2018-TASK41/task41_screening_summary.json"
)

GEOTIFF_DIR = Path("outputs/geotiffs/PILOT-OBU-2018-TASK41")
MAP_DIR = Path("outputs/maps/PILOT-OBU-2018-TASK41")
TABLE_DIR = Path("outputs/tables/PILOT-OBU-2018-TASK41")
MODEL_DIR = Path("outputs/models/PILOT-OBU-2018-TASK41")

MAP_RASTER_NAME = "task41_supported_class1_map_20m.tif"
PROBABILITY_RASTER_NAME = "task41_class1_probability_20m.tif"
UNCERTAINTY_RASTER_NAME = "task41_class1_uncertainty_20m.tif"
MODEL_ARTIFACT_NAME = "task41_random_forest_binary.joblib"
PROVENANCE_NAME = "task41_model_provenance.json"
FEATURE_AUDIT_NAME = "task41_feature_audit.json"
OUTPUTS_MANIFEST_NAME = "task41_outputs_manifest.json"

MAP_LEGEND: dict[int, tuple[str, tuple[float, float, float]]] = {
    1: (
        "Provisional class 1: Rivers and streams (exploratory model response, p >= 0.5)",
        (0.26, 0.49, 0.83),
    ),
    0: (
        "Background response, p < 0.5 (not class 1 at threshold; not an OBU class; "
        "not a negative reference)",
        (0.93, 0.91, 0.86),
    ),
    255: (
        "Withheld: value-invalid or insufficient dry observation support",
        (0.70, 0.70, 0.70),
    ),
}

EXCLUSION_RECORDS: dict[str, str] = {
    "channel_proximity_m": (
        "Frozen stack band 13. Derived from the dry-sentinel-1 engineering/observed-water "
        "diagnostic; using it would leak/circularise the river target and is excluded from "
        "Task 41 predictors."
    ),
    "optical_acquisitions/optical_bins/radar_acquisitions/radar_bins": (
        "Observation-support counts are validity gates only and are never predictors."
    ),
    "wet_optical_S2": (
        "Wet S2 feature composite has only ~22% finite coverage and invalid stored NDWI/MNDWI/NDVI "
        "values; repaired indices exist only at the same limited support. No approved wet feature "
        "frame, so wet optical features are excluded from the primary frame."
    ),
    "wet_radar_S1": (
        "Wet S1 was processed with a different backend chain (openEO sar_backscatter gamma0-terrain "
        "with COPERNICUS_30) than dry S1 (local sarsen 0.9.6 RTC with GLO-30). Dry and wet radar "
        "are not blindly combined."
    ),
    "OSM_bank_interior/selection_strata/arm": (
        "Sampling-frame / selection fields used to design the exploratory sample only; never predictors."
    ),
    "GLWD/WorldCover/RiverATLAS/HydroATLAS/GDW_context": (
        "External static context layers are not part of the frozen Sentinel/DEM feature stack for "
        "this exploratory baseline and are excluded from predictors."
    ),
    "candidate_id/blind_id/label_id/proposed_class/confidence/row/col": (
        "Identifiers and label-derived fields are never predictors; grid row/column are used only to "
        "index the raster at candidate points."
    ),
}


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _norm_rel(value: str | Path) -> str:
    return str(value).replace("\\", "/")


def _json_default(value: Any) -> Any:
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serialisable")


def write_json(path: str | Path, payload: Mapping[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=_json_default, allow_nan=False)
        + "\n",
        encoding="utf-8",
    )


def write_csv(path: str | Path, rows: Sequence[Mapping[str, Any]], fieldnames: Sequence[str]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=list(fieldnames), lineterminator="\n", extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path: str | Path) -> dict:
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def file_record(root: Path, path: Path, *, role: str | None = None) -> dict:
    path = Path(path)
    record = {
        "path": path.relative_to(root).as_posix(),
        "size_bytes": int(path.stat().st_size),
        "sha256": sha256_file(path),
    }
    if role is not None:
        record = {"role": role, **record}
    return record


def assert_feature_contract(feature_names: Sequence[str] = FEATURE_COLUMNS) -> None:
    """Raise unless the feature list is exactly the approved 13-column frame."""
    if tuple(feature_names) != FEATURE_COLUMNS:
        raise ProcessingError(
            f"Feature contract violated: expected {FEATURE_COLUMNS!r}, got {tuple(feature_names)!r}."
        )
    for name in feature_names:
        lower = name.lower()
        for token in FORBIDDEN_FEATURE_TOKENS:
            if token in lower:
                raise ProcessingError(
                    f"Feature {name!r} matches forbidden leakage token {token!r}."
                )
        if name not in VALUE_BOUNDS:
            raise ProcessingError(f"Feature {name!r} has no Task 41 value-validity bounds.")


@dataclass(frozen=True)
class Grid:
    crs: str
    transform: Affine
    width: int
    height: int

    @property
    def shape(self) -> tuple[int, int]:
        return (self.height, self.width)

    @property
    def pixel_area_m2(self) -> float:
        return float(abs(self.transform.a * self.transform.e))

    def describe(self) -> dict:
        return {
            "crs": self.crs,
            "transform": [
                self.transform.a, self.transform.b, self.transform.c,
                self.transform.d, self.transform.e, self.transform.f,
            ],
            "width": self.width,
            "height": self.height,
            "resolution_m": float(abs(self.transform.a)),
            "pixel_area_m2": self.pixel_area_m2,
        }


@dataclass(frozen=True)
class SpatialSplit:
    """A priori row-band split with a contiguous dropped buffer band."""

    holdout_start_row: int = 431
    buffer_rows: int = 20

    @property
    def buffer_start_row(self) -> int:
        return self.holdout_start_row - self.buffer_rows

    def validate(self, height: int) -> None:
        if self.buffer_rows < 1:
            raise ProcessingError("Spatial buffer must contain at least one row.")
        if self.buffer_start_row < 1:
            raise ProcessingError("Spatial split leaves no training rows.")
        if self.holdout_start_row >= height:
            raise ProcessingError(
                f"Holdout start row {self.holdout_start_row} is outside the grid height {height}."
            )

    def zone(self, row: int) -> str:
        if row < self.buffer_start_row:
            return "train"
        if row < self.holdout_start_row:
            return "buffer"
        return "holdout"

    def describe(self) -> dict:
        return {
            "design": "a priori contiguous southern holdout row band with one 20-pixel buffer band",
            "holdout_start_row": self.holdout_start_row,
            "buffer_start_row": self.buffer_start_row,
            "buffer_rows": self.buffer_rows,
            "train_rows": f"0-{self.buffer_start_row - 1}",
            "buffer_rows_range": f"{self.buffer_start_row}-{self.holdout_start_row - 1}",
            "holdout_rows": f">={self.holdout_start_row}",
        }


def _verify_grid(ds: rasterio.io.DatasetReader, grid: Grid, label: str) -> None:
    if (
        ds.crs is None
        or ds.crs.to_string() != grid.crs
        or ds.width != grid.width
        or ds.height != grid.height
        or tuple(ds.transform)[:6] != tuple(grid.transform)[:6]
    ):
        raise ProcessingError(
            f"{label} is not on the Task 41 frozen grid: got {ds.crs} "
            f"{ds.width}x{ds.height} {tuple(ds.transform)[:6]}, expected "
            f"{grid.crs} {grid.width}x{grid.height} {tuple(grid.transform)[:6]}."
        )


def _manifest_recorded_outputs(manifest: Mapping[str, Any]) -> dict[str, str]:
    recorded: dict[str, str] = {}
    for record in manifest.get("outputs", []):
        name = record.get("path") or record.get("name")
        if not name or "sha256" not in record:
            continue
        recorded[_norm_rel(name)] = record["sha256"]
    return recorded


def _checked_input(
    root: Path,
    rel: Path,
    recorded: Mapping[str, str],
    *,
    label: str,
    grid: Grid,
) -> tuple[Path, dict]:
    key = rel.as_posix()
    if key not in recorded:
        raise ProcessingError(
            f"Manifest does not record {key!r}; refusing to read an unprovenanced {label}."
        )
    path = root / rel
    if not path.exists():
        raise ProcessingError(f"{label} missing: {path}")
    actual = sha256_file(path)
    if actual != recorded[key]:
        raise ProcessingError(
            f"{label} {key} SHA-256 disagrees with the frozen manifest; refusing to use it."
        )
    with rasterio.open(path) as ds:
        _verify_grid(ds, grid, label)
    return path, {"role": label, "path": key, "size_bytes": int(path.stat().st_size), "sha256": actual}


@dataclass
class DryFrame:
    grid: Grid
    features: dict[str, np.ndarray]
    support: dict[str, np.ndarray]
    value_valid: np.ndarray
    support_valid: np.ndarray
    valid: np.ndarray
    input_records: list[dict]
    provenance: dict
    audit: dict

    def vector(self, rows: Sequence[int], cols: Sequence[int]) -> np.ndarray:
        rows_arr = np.asarray(rows, dtype=np.int64)
        cols_arr = np.asarray(cols, dtype=np.int64)
        if rows_arr.ndim != 1 or cols_arr.ndim != 1 or rows_arr.shape != cols_arr.shape:
            raise ProcessingError("Row and column sample vectors must be 1-D and aligned.")
        if rows_arr.size and (
            rows_arr.min() < 0 or cols_arr.min() < 0
            or rows_arr.max() >= self.grid.height or cols_arr.max() >= self.grid.width
        ):
            raise ProcessingError("Sample row/column index is outside the frozen grid.")
        return np.column_stack(
            [self.features[name][rows_arr, cols_arr] for name in FEATURE_COLUMNS]
        ).astype(np.float64)

    def valid_vector(self) -> np.ndarray:
        return np.column_stack(
            [self.features[name][self.valid] for name in FEATURE_COLUMNS]
        ).astype(np.float64)


def load_dry_frame(root: str | Path) -> DryFrame:
    """Load and audit the frozen dry feature stack, bands 0-12 only."""
    root = Path(root)
    assert_feature_contract()
    stack_manifest_path = root / STACK_MANIFEST_PATH
    classification_manifest_path = root / CLASSIFICATION_MANIFEST_PATH
    if not stack_manifest_path.exists():
        raise ProcessingError(f"Stack manifest missing: {stack_manifest_path}")
    if not classification_manifest_path.exists():
        raise ProcessingError(
            f"Task 24 classification manifest missing: {classification_manifest_path}"
        )
    stack_manifest = read_json(stack_manifest_path)
    classification_manifest = read_json(classification_manifest_path)
    if stack_manifest.get("cell_id") != CELL_ID:
        raise ProcessingError(
            f"Stack manifest cell_id {stack_manifest.get('cell_id')!r} is not {CELL_ID}."
        )
    if classification_manifest.get("cell_id") != CELL_ID:
        raise ProcessingError(
            "Classification manifest cell_id "
            f"{classification_manifest.get('cell_id')!r} is not {CELL_ID}."
        )
    target = stack_manifest["recipe"]["target_grid"]
    grid = Grid(
        crs=target["crs"],
        transform=Affine(*target["transform"]),
        width=int(target["width"]),
        height=int(target["height"]),
    )
    recorded22 = _manifest_recorded_outputs(stack_manifest)
    inputs: list[dict] = [
        file_record(root, stack_manifest_path, role="task22_stack_manifest"),
        file_record(root, classification_manifest_path, role="task24_classification_manifest"),
    ]
    s2_path, s2_rec = _checked_input(
        root, S2_COMPOSITE_PATH, recorded22, label="dry_S2_features_composite", grid=grid
    )
    s1_path, s1_rec = _checked_input(
        root, S1_COMPOSITE_PATH, recorded22, label="dry_S1_gamma0_composite_db", grid=grid
    )
    support_path, support_rec = _checked_input(
        root, SUPPORT_RASTER_PATH, recorded22, label="dry_observation_support", grid=grid
    )

    stack_record = None
    for candidate in classification_manifest.get("outputs", []):
        if _norm_rel(candidate.get("path", "")) == FEATURE_STACK_PATH.as_posix():
            stack_record = candidate
            break
    if stack_record is None or "sha256" not in stack_record:
        raise ProcessingError(
            f"Task 24 classification manifest does not record {FEATURE_STACK_PATH.as_posix()!r}."
        )
    stack_path = root / FEATURE_STACK_PATH
    if not stack_path.exists():
        raise ProcessingError(f"Frozen feature stack missing: {stack_path}")
    actual_stack_sha = sha256_file(stack_path)
    if actual_stack_sha != stack_record["sha256"]:
        raise ProcessingError(
            "Frozen feature stack SHA-256 disagrees with the Task 24 classification manifest."
        )
    with rasterio.open(stack_path) as ds:
        _verify_grid(ds, grid, "frozen feature stack")
        if ds.count != len(FULL_FEATURE_COLUMNS):
            raise ProcessingError(
                f"Feature stack has {ds.count} bands, expected {len(FULL_FEATURE_COLUMNS)}."
            )
        if tuple(ds.descriptions) != FULL_FEATURE_COLUMNS:
            raise ProcessingError(
                f"Feature stack band names {tuple(ds.descriptions)!r} do not match the frozen order."
            )
        stack = ds.read().astype(np.float64)
    inputs.append(
        {
            "role": "frozen_feature_stack_14band",
            "path": FEATURE_STACK_PATH.as_posix(),
            "size_bytes": int(stack_path.stat().st_size),
            "sha256": actual_stack_sha,
        }
    )

    with rasterio.open(s2_path) as ds:
        if tuple(ds.descriptions) != FULL_FEATURE_COLUMNS[:9]:
            raise ProcessingError("S2 composite band names do not match the frozen feature order.")
        s2 = ds.read().astype(np.float64)
    with rasterio.open(s1_path) as ds:
        if tuple(ds.descriptions) != ("VV", "VH"):
            raise ProcessingError("S1 composite band names are not ('VV', 'VH').")
        s1 = ds.read().astype(np.float64)
    with rasterio.open(support_path) as ds:
        if tuple(ds.descriptions) != SUPPORT_COLUMNS:
            raise ProcessingError(
                f"Support band names {tuple(ds.descriptions)!r} do not match {SUPPORT_COLUMNS!r}."
            )
        support_raw = ds.read().astype(np.int32)

    equality_checks = {
        "s2_composite_equals_stack_bands_0_to_8": bool(
            np.array_equal(stack[:9], s2, equal_nan=True)
        ),
        "s1_composite_equals_stack_bands_9_to_10": bool(
            np.array_equal(stack[9:11], s1, equal_nan=True)
        ),
        "support_raster_bands": list(SUPPORT_COLUMNS),
    }
    if not equality_checks["s2_composite_equals_stack_bands_0_to_8"]:
        raise ProcessingError("Frozen feature stack optical bands differ from the S2 composite.")
    if not equality_checks["s1_composite_equals_stack_bands_9_to_10"]:
        raise ProcessingError("Frozen feature stack radar bands differ from the S1 composite.")

    features = {name: stack[index] for index, name in enumerate(FEATURE_COLUMNS)}
    support = {name: support_raw[index] for index, name in enumerate(SUPPORT_COLUMNS)}

    feature_stats: dict[str, dict] = {}
    per_feature_valid: dict[str, np.ndarray] = {}
    value_invalid_counts: dict[str, int] = {}
    for name in FEATURE_COLUMNS:
        arr = features[name]
        finite = np.isfinite(arr)
        low, high = VALUE_BOUNDS[name]
        in_bounds = finite & (arr >= low) & (arr <= high)
        per_feature_valid[name] = in_bounds
        finite_values = arr[finite]
        invalid = int((~in_bounds).sum())
        value_invalid_counts[name] = invalid
        feature_stats[name] = {
            "bound_min": low,
            "bound_max": high,
            "finite_pixels": int(finite.sum()),
            "nonfinite_pixels": int((~finite).sum()),
            "finite_fraction": float(finite.mean()),
            "out_of_bounds_pixels": int((finite & ~in_bounds).sum()),
            "invalid_pixels": invalid,
            "valid_pixels": int(in_bounds.sum()),
            "min": float(finite_values.min()) if finite_values.size else None,
            "max": float(finite_values.max()) if finite_values.size else None,
            "mean": float(finite_values.mean()) if finite_values.size else None,
        }
    value_valid = np.logical_and.reduce([per_feature_valid[name] for name in FEATURE_COLUMNS])

    support_stats: dict[str, dict] = {}
    support_ok: list[np.ndarray] = []
    for name in SUPPORT_COLUMNS:
        arr = support[name]
        floor = SUPPORT_FLOORS[name]
        ok = arr >= floor
        support_ok.append(ok)
        values, counts = np.unique(arr, return_counts=True)
        support_stats[name] = {
            "floor": floor,
            "valid_pixels": int(ok.sum()),
            "invalid_pixels": int((~ok).sum()),
            "value_counts": {str(int(v)): int(c) for v, c in zip(values, counts)},
        }
    support_valid = np.logical_and.reduce(support_ok)
    valid = value_valid & support_valid

    vh = features["VH_dB"]
    vv = features["VV_dB"]
    finite_vh = np.isfinite(vh)
    finite_vv = np.isfinite(vv)
    radar_tails = {
        "VH_lt_minus45_pixels": int((finite_vh & (vh < -45.0)).sum()),
        "VH_lt_minus40_pixels": int((finite_vh & (vh < -40.0)).sum()),
        "VH_lt_minus35_pixels": int((finite_vh & (vh < -35.0)).sum()),
        "VH_gt_10_pixels": int((finite_vh & (vh > 10.0)).sum()),
        "VV_lt_minus40_pixels": int((finite_vv & (vv < -40.0)).sum()),
        "VV_gt_0_pixels": int((finite_vv & (vv > 0.0)).sum()),
        "VV_gt_25_pixels": int((finite_vv & (vv > 25.0)).sum()),
        "VH_min_dB": float(vh[finite_vh].min()) if finite_vh.any() else None,
        "VH_max_dB": float(vh[finite_vh].max()) if finite_vh.any() else None,
        "VV_min_dB": float(vv[finite_vv].min()) if finite_vv.any() else None,
        "VV_max_dB": float(vv[finite_vv].max()) if finite_vv.any() else None,
    }

    dem_path = root / DEM_PATH
    dem_check: dict[str, Any]
    if dem_path.exists():
        dem_sha = sha256_file(dem_path)
        manifest_hashes = {
            _norm_rel(k).lower(): v
            for k, v in (
                classification_manifest.get("feature_provenance", {})
                .get("input_sha256", {})
                .items()
            )
        }
        dem_key = _norm_rel(DEM_PATH).lower()
        expected_sha = manifest_hashes.get(dem_key)
        if expected_sha is not None and expected_sha != dem_sha:
            raise ProcessingError("Staged DEM SHA-256 disagrees with the Task 24 manifest.")
        with rasterio.open(dem_path) as ds:
            _verify_grid(ds, grid, "staged DEM")
            elevation = ds.read(1).astype(np.float64)
            nodata = ds.nodata
        if nodata is not None:
            elevation = np.where(elevation == nodata, np.nan, elevation)
        spacing = abs(grid.transform.a)
        grad_rows, grad_cols = np.gradient(elevation, spacing, spacing)
        slope = np.degrees(np.arctan(np.hypot(grad_rows, grad_cols)))
        elev_diff = float(np.nanmax(np.abs(stack[11] - elevation))) if np.isfinite(stack[11]).any() else 0.0
        slope_diff = float(np.nanmax(np.abs(stack[12] - slope))) if np.isfinite(stack[12]).any() else 0.0
        dem_check = {
            "checked": True,
            "path": DEM_PATH.as_posix(),
            "sha256": dem_sha,
            "matches_classification_manifest": bool(expected_sha == dem_sha) if expected_sha else None,
            "elevation_matches_stack_band_11": bool(np.array_equal(stack[11], elevation.astype(np.float32), equal_nan=True)),
            "elevation_max_abs_diff": elev_diff,
            "slope_matches_stack_band_12_tolerance_1e-4": bool(slope_diff <= 1e-4),
            "slope_max_abs_diff": slope_diff,
        }
        if not dem_check["elevation_matches_stack_band_11"] or not dem_check["slope_matches_stack_band_12_tolerance_1e-4"]:
            raise ProcessingError("Frozen stack terrain bands do not match the staged DEM recomputation.")
        inputs.append(
            {
                "role": "staged_copernicus_dem",
                "path": DEM_PATH.as_posix(),
                "size_bytes": int(dem_path.stat().st_size),
                "sha256": dem_sha,
            }
        )
    else:
        dem_check = {
            "checked": False,
            "reason": "Staged DEM not present; elevation_m/slope_deg read from frozen stack bands 11-12.",
        }

    value_invalid = ~value_valid
    support_invalid = ~support_valid
    validity_summary = {
        "grid_pixels": int(valid.size),
        "value_valid_pixels": int(value_valid.sum()),
        "value_invalid_pixels": int(value_invalid.sum()),
        "support_valid_pixels": int(support_valid.sum()),
        "support_invalid_pixels": int(support_invalid.sum()),
        "combined_valid_pixels": int(valid.sum()),
        "withheld_pixels": int((~valid).sum()),
        "overlap_value_and_support_invalid_pixels": int((value_invalid & support_invalid).sum()),
        "optical_support_sufficient_pixels": int(
            (support["optical_acquisitions"] >= SUPPORT_FLOORS["optical_acquisitions"])
            .__and__(support["optical_bins"] >= SUPPORT_FLOORS["optical_bins"])
            .sum()
        ),
        "radar_support_sufficient_pixels": int(
            (support["radar_acquisitions"] >= SUPPORT_FLOORS["radar_acquisitions"])
            .__and__(support["radar_bins"] >= SUPPORT_FLOORS["radar_bins"])
            .sum()
        ),
        "value_invalid_by_feature": value_invalid_counts,
    }
    provenance = {
        "cell_id": CELL_ID,
        "grid": grid.describe(),
        "stack_manifest": file_record(root, stack_manifest_path),
        "classification_manifest": file_record(root, classification_manifest_path),
        "inputs": inputs,
        "included_features": list(FEATURE_COLUMNS),
        "excluded_stack_columns": list(EXCLUDED_STACK_COLUMNS),
        "value_bounds": {name: list(VALUE_BOUNDS[name]) for name in FEATURE_COLUMNS},
        "support_floors": dict(SUPPORT_FLOORS),
        "equality_checks": equality_checks,
        "terrain_dem_check": dem_check,
    }
    audit = {
        "feature_stats": feature_stats,
        "support_stats": support_stats,
        "radar_tails": radar_tails,
        "validity_summary": validity_summary,
        "terrain": {
            "elevation_min_m": feature_stats["elevation_m"]["min"],
            "elevation_max_m": feature_stats["elevation_m"]["max"],
            "slope_min_deg": feature_stats["slope_deg"]["min"],
            "slope_max_deg": feature_stats["slope_deg"]["max"],
            "bounds": {"elevation_m": list(VALUE_BOUNDS["elevation_m"]), "slope_deg": list(VALUE_BOUNDS["slope_deg"])},
            "dem_check": dem_check,
        },
    }
    return DryFrame(
        grid=grid,
        features=features,
        support=support,
        value_valid=value_valid,
        support_valid=support_valid,
        valid=valid,
        input_records=inputs,
        provenance=provenance,
        audit=audit,
    )


def _wet_raster_audit(root: Path, rel: Path, role: str) -> tuple[dict, dict | None]:
    path = root / rel
    if not path.exists():
        return {"available": False, "path": rel.as_posix()}, None
    record = {"role": role, "path": rel.as_posix(), "size_bytes": int(path.stat().st_size), "sha256": sha256_file(path)}
    with rasterio.open(path) as ds:
        data = ds.read().astype(np.float64)
        descriptions = list(ds.descriptions)
        dtype = str(ds.dtypes[0])
    bands: dict[str, dict] = {}
    for index in range(data.shape[0]):
        name = descriptions[index] or f"band_{index}"
        values = data[index]
        finite = np.isfinite(values)
        finite_values = values[finite]
        entry = {
            "finite_pixels": int(finite.sum()),
            "finite_fraction": float(finite.mean()),
            "min": float(finite_values.min()) if finite_values.size else None,
            "max": float(finite_values.max()) if finite_values.size else None,
        }
        if name in ("NDWI", "MNDWI", "NDVI") or name.endswith("_valid"):
            if name.endswith("_valid"):
                entry["true_pixels"] = int((values > 0).sum())
            else:
                entry["in_minus1_to_1_pixels"] = int((finite & (values >= -1.0) & (values <= 1.0)).sum())
                entry["outside_minus1_to_1_pixels"] = int((finite & ~((values >= -1.0) & (values <= 1.0))).sum())
        elif name in ("B02", "B03", "B04", "B08", "B11", "B12"):
            entry["in_0_to_1_pixels"] = int((finite & (values >= 0.0) & (values <= 1.0)).sum())
            entry["outside_0_to_1_pixels"] = int((finite & ~((values >= 0.0) & (values <= 1.0))).sum())
        elif name in ("VV", "VH"):
            entry["count_lt_minus40"] = int((finite & (values < -40.0)).sum())
            entry["count_gt_0"] = int((finite & (values > 0.0)).sum())
        elif name in SUPPORT_COLUMNS:
            uniq, counts = np.unique(values, return_counts=True)
            entry["value_counts"] = {str(int(v)): int(c) for v, c in zip(uniq, counts)}
        bands[name] = entry
    return {
        "available": True,
        "path": rel.as_posix(),
        "shape": [int(data.shape[0]), int(data.shape[1]), int(data.shape[2])],
        "band_names": descriptions,
        "dtype": dtype,
        "bands": bands,
    }, record


def audit_wet_inputs(root: str | Path) -> tuple[dict, list[dict]]:
    """Audit the wet-season inputs that are excluded from the primary frame."""
    root = Path(root)
    records: list[dict] = []
    wet_s2, rec = _wet_raster_audit(root, WET_S2_COMPOSITE_PATH, "wet_S2_features_composite")
    if rec:
        records.append(rec)
    wet_s1, rec = _wet_raster_audit(root, WET_S1_COMPOSITE_PATH, "wet_S1_gamma0_composite_db")
    if rec:
        records.append(rec)
    wet_support, rec = _wet_raster_audit(root, WET_SUPPORT_PATH, "wet_observation_support")
    if rec:
        records.append(rec)
    repaired, rec = _wet_raster_audit(root, WET_REPAIRED_INDICES_PATH, "wet_repaired_indices")
    if rec:
        records.append(rec)
    repaired_valid, rec = _wet_raster_audit(root, WET_REPAIRED_VALID_PATH, "wet_repaired_index_validity")
    if rec:
        records.append(rec)
    audit = {
        "primary_frame_includes_wet_features": False,
        "wet_S2_features_composite": wet_s2,
        "wet_S1_gamma0_composite": wet_s1,
        "wet_observation_support": wet_support,
        "repaired_wet_indices": repaired,
        "repaired_wet_index_validity": repaired_valid,
        "radar_processing_chains": {
            "dry": (
                "Local sarsen 0.9.6 gamma0-terrain RTC with prepared Copernicus GLO-30 DEM, "
                "noise removal, 3 looks / 3 bins, then linear gamma0 median converted to dB."
            ),
            "wet": (
                "openEO sar_backscatter(gamma0-terrain, COPERNICUS_30, noise_removal=True) with "
                "bilinear resampling, 5-10 looks / 4-8 bins, then dB."
            ),
            "combined_in_primary_frame": False,
            "reason": (
                "Backends, DEM, looks and resampling differ; dry and wet radar are not combined "
                "in the primary exploratory feature frame."
            ),
        },
        "optical_note": (
            "The wet S2 feature composite is finite at only ~22.2% of pixels and its stored "
            "NDWI/MNDWI/NDVI include physically invalid values; repaired indices remain limited "
            "to the same support. No approved wet optical feature frame is used in Task 41."
        ),
    }
    return audit, records


REQUIRED_LABEL_FIELDS: tuple[str, ...] = (
    "label_id", "candidate_id", "blind_id", "candidate_arm", "selection_stratum",
    "osm_2018_bank_interior", "spatial_block", "row", "col", "x", "y", "longitude", "latitude",
    "label_role", "provisional", "proposed_class_code", "proposed_class_name",
    "screening_confidence", "screening_confidence_band", "screening_confidence_score",
    "confidence_reasoning", "alternative_class", "uncertainty", "uncertainty_notes",
    "evidence_image_source", "evidence_views", "image_dates", "image_resolutions_m",
    "independent_of_predictor_features", "independent_validation_eligible",
    "independent_validation_note", "provisional_exclusion_note",
    "label_screening_eligible_primary", "interpreter", "screening_date_utc", "notes",
)

PRIMARY_ROLES = {
    "exploratory_class_1_positive",
    "training_background_not_obu_class",
}
_PRIMARY_ROLE_RE = re.compile(r"^exploratory_class_([1-6])_positive$")
_CANDIDATE_ROLE_RE = re.compile(r"^candidate_class_([1-6])_(medium|low)$")


def validate_provisional_labels(rows: Sequence[Mapping[str, str]]) -> dict:
    """Validate the Task 41 provisional-label table; refuse malformed input."""
    if not rows:
        raise ProcessingError("Provisional label table is empty; refusing to train.")
    missing = [field for field in REQUIRED_LABEL_FIELDS if field not in rows[0]]
    if missing:
        raise ProcessingError(f"Provisional label table is missing columns: {missing}.")
    seen_ids: set[str] = set()
    seen_candidates: set[str] = set()
    class_counts = {
        str(code): {"high": 0, "medium": 0, "low": 0, "total": 0} for code in range(1, 7)
    }
    background_counts = {"high": 0, "medium": 0, "low": 0, "total": 0}
    primary_counts = {str(code): 0 for code in range(1, 7)}
    primary_counts["-1"] = 0
    confidence_counts = {"High": 0, "Medium": 0, "Low": 0}
    for index, row in enumerate(rows, start=2):
        ident = row.get("label_id") or f"row_{index}"
        empty = [field for field in REQUIRED_LABEL_FIELDS if not str(row.get(field, "")).strip()]
        if empty:
            raise ProcessingError(f"Label {ident} has empty required fields: {empty}.")
        if row["label_id"] in seen_ids:
            raise ProcessingError(f"Duplicate label_id {row['label_id']!r}.")
        if row["candidate_id"] in seen_candidates:
            raise ProcessingError(f"Duplicate candidate_id {row['candidate_id']!r}.")
        seen_ids.add(row["label_id"])
        seen_candidates.add(row["candidate_id"])
        if row["provisional"].strip().lower() != "true":
            raise ProcessingError(f"Label {ident} is not marked provisional=true.")
        if row["independent_validation_eligible"].strip().lower() != "false":
            raise ProcessingError(
                f"Label {ident} claims independent_validation_eligible=true; Task 41 labels must be excluded."
            )
        if row["independent_of_predictor_features"].strip().lower() not in ("true", "false"):
            raise ProcessingError(f"Label {ident} has invalid independent_of_predictor_features flag.")
        if row["label_screening_eligible_primary"].strip().lower() not in ("true", "false"):
            raise ProcessingError(f"Label {ident} has invalid label_screening_eligible_primary flag.")
        confidence = row["screening_confidence"].strip().lower()
        band = row["screening_confidence_band"].strip().lower()
        if confidence not in ("high", "medium", "low"):
            raise ProcessingError(f"Label {ident} has invalid screening confidence {confidence!r}.")
        try:
            score = float(row["screening_confidence_score"])
        except ValueError as exc:
            raise ProcessingError(f"Label {ident} has non-numeric confidence score.") from exc
        if not math.isfinite(score) or not (0.0 <= score <= 1.0):
            raise ProcessingError(f"Label {ident} confidence score {score!r} is outside [0, 1].")
        band_ok = (
            (confidence == "high" and score >= 0.90 and band.startswith("high"))
            or (confidence == "medium" and 0.70 <= score < 0.90 and band.startswith("medium"))
            or (confidence == "low" and score < 0.70 and band.startswith("low"))
        )
        if not band_ok:
            raise ProcessingError(
                f"Label {ident} confidence {confidence!r}, band {band!r} and score {score} disagree "
                "with the frozen High >=0.90 / Medium 0.70-0.89 / Low <0.70 rule."
            )
        code = row["proposed_class_code"].strip()
        role = row["label_role"].strip()
        name = row["proposed_class_name"].strip()
        primary_flag = row["label_screening_eligible_primary"].strip().lower() == "true"
        independent_flag = row["independent_of_predictor_features"].strip().lower() == "true"
        primary_re = _PRIMARY_ROLE_RE.match(role)
        candidate_re = _CANDIDATE_ROLE_RE.match(role)
        if primary_re:
            expected_code = primary_re.group(1)
            if code != expected_code or confidence != "high":
                raise ProcessingError(
                    f"Label {ident} role {role!r} requires High confidence and class {expected_code}."
                )
        elif role == "training_background_not_obu_class":
            if code != "-1" or confidence != "high":
                raise ProcessingError(
                    f"Label {ident} training background must be High confidence with code -1."
                )
            if "not an OBU class" not in name:
                raise ProcessingError(
                    f"Label {ident} background class name must state it is not an OBU class."
                )
        elif candidate_re:
            expected_code = candidate_re.group(1)
            expected_confidence = candidate_re.group(2)
            if code != expected_code or confidence != expected_confidence:
                raise ProcessingError(
                    f"Label {ident} role {role!r} requires class {expected_code} and "
                    f"{expected_confidence} confidence."
                )
        else:
            raise ProcessingError(f"Label {ident} has unknown label_role {role!r}.")
        if code in CLASS_NAMES and name != CLASS_NAMES[int(code)]:
            raise ProcessingError(
                f"Label {ident} proposed class name {name!r} does not match code {code}."
            )
        if primary_flag:
            if confidence != "high":
                raise ProcessingError(
                    f"Label {ident} is Medium/Low confidence and must not be primary-training eligible."
                )
            if role not in PRIMARY_ROLES:
                raise ProcessingError(
                    f"Label {ident} role {role!r} is not allowed as primary training evidence."
                )
            if not independent_flag:
                raise ProcessingError(
                    f"Label {ident} is not independent of predictor features and cannot be primary training."
                )
        try:
            row_i = int(row["row"])
            col_i = int(row["col"])
        except ValueError as exc:
            raise ProcessingError(f"Label {ident} has non-integer row/col.") from exc
        if row_i < 0 or col_i < 0:
            raise ProcessingError(f"Label {ident} has negative row/col.")
        confidence_counts[confidence.capitalize()] += 1
        if code == "-1":
            background_counts[confidence] += 1
            background_counts["total"] += 1
        elif code in class_counts:
            class_counts[code][confidence] += 1
            class_counts[code]["total"] += 1
        else:
            raise ProcessingError(f"Label {ident} has invalid proposed_class_code {code!r}.")
        if primary_flag:
            primary_counts[code] += 1
    return {
        "total_records": len(rows),
        "provisional_all_true": True,
        "independent_validation_eligible_records": 0,
        "confidence_distribution": confidence_counts,
        "six_class_provisional_counts": class_counts,
        "background_role_counts": background_counts,
        "primary_training_eligible_counts": primary_counts,
    }


def _label_feature_gate(frame: DryFrame, row: int, col: int) -> dict:
    value_reasons: list[str] = []
    support_reasons: list[str] = []
    feature_ok: dict[str, bool] = {}
    for name in FEATURE_COLUMNS:
        value = float(frame.features[name][row, col])
        low, high = VALUE_BOUNDS[name]
        ok = math.isfinite(value) and low <= value <= high
        feature_ok[name] = ok
        if not ok:
            if not math.isfinite(value):
                value_reasons.append(f"{name}=nonfinite")
            else:
                value_reasons.append(f"{name}={value:.6g} outside [{low:g},{high:g}]")
    for name in SUPPORT_COLUMNS:
        value = int(frame.support[name][row, col])
        floor = SUPPORT_FLOORS[name]
        if value < floor:
            support_reasons.append(f"{name}={value}<{floor}")
    return {
        "value_valid": not value_reasons,
        "value_reasons": "; ".join(value_reasons),
        "support_valid": not support_reasons,
        "support_reasons": "; ".join(support_reasons),
        "combined_valid": not value_reasons and not support_reasons,
        "feature_ok": feature_ok,
    }


def analyse_labels(frame: DryFrame, rows: Sequence[Mapping[str, str]], split: SpatialSplit) -> dict:
    """Validate provisional labels and apply confidence, value and support gates."""
    split.validate(frame.grid.height)
    validation = validate_provisional_labels(rows)
    gate_records: list[dict] = []
    for row in rows:
        row_i = int(row["row"])
        col_i = int(row["col"])
        if row_i >= frame.grid.height or col_i >= frame.grid.width:
            raise ProcessingError(
                f"Label {row['label_id']} row/col ({row_i},{col_i}) is outside the frozen grid."
            )
        gate = _label_feature_gate(frame, row_i, col_i)
        confidence = row["screening_confidence"].strip().lower()
        primary = row["label_screening_eligible_primary"].strip().lower() == "true"
        if not primary:
            zone = "excluded_confidence"
            reason = (
                f"confidence={confidence}; provisional label is excluded from primary training by rule"
            )
            included_training = False
            included_holdout = False
        elif not gate["combined_valid"]:
            zone = "excluded_feature_gate"
            reasons = [part for part in (gate["value_reasons"], gate["support_reasons"]) if part]
            reason = "; ".join(reasons)
            included_training = False
            included_holdout = False
        else:
            zone = split.zone(row_i)
            reason = ""
            included_training = zone == "train"
            included_holdout = zone == "holdout"
        gate_records.append(
            {
                "label_id": row["label_id"],
                "candidate_id": row["candidate_id"],
                "label_role": row["label_role"],
                "proposed_class_code": row["proposed_class_code"],
                "screening_confidence": row["screening_confidence"],
                "row": row_i,
                "col": col_i,
                "spatial_block": row["spatial_block"],
                "value_valid": gate["value_valid"],
                "value_reasons": gate["value_reasons"],
                "support_valid": gate["support_valid"],
                "support_reasons": gate["support_reasons"],
                "combined_valid": gate["combined_valid"],
                "primary_eligible": primary,
                "split_zone": zone,
                "included_in_training": included_training,
                "included_in_holdout": included_holdout,
                "exclusion_or_role_note": reason,
                "feature_ok": gate["feature_ok"],
            }
        )
    train = [r for r in gate_records if r["included_in_training"]]
    buffer = [r for r in gate_records if r["split_zone"] == "buffer"]
    holdout = [r for r in gate_records if r["included_in_holdout"]]
    feature_excluded = [r for r in gate_records if r["split_zone"] == "excluded_feature_gate"]
    confidence_excluded = [r for r in gate_records if r["split_zone"] == "excluded_confidence"]
    primary_pass = [r for r in gate_records if r["primary_eligible"] and r["combined_valid"]]
    return {
        "validation": validation,
        "records": gate_records,
        "primary_pass": primary_pass,
        "train": train,
        "buffer": buffer,
        "holdout": holdout,
        "feature_excluded": feature_excluded,
        "confidence_excluded": confidence_excluded,
    }


def _safe_fraction(numerator: int, denominator: int) -> float | None:
    return float(numerator / denominator) if denominator else None


def evaluate_fit_gates(frame: DryFrame, label_info: Mapping[str, Any], split: SpatialSplit) -> dict:
    """Evaluate mandatory gates; refuse to fit or write outputs if any fail."""
    assert_feature_contract()
    train = label_info["train"]
    holdout = label_info["holdout"]
    categories = {
        "class_1": [r for r in train if r["proposed_class_code"] == "1"],
        "background": [r for r in train if r["proposed_class_code"] == "-1"],
    }
    holdout_categories = {
        "class_1": [r for r in holdout if r["proposed_class_code"] == "1"],
        "background": [r for r in holdout if r["proposed_class_code"] == "-1"],
    }
    train_codes = sorted({r["proposed_class_code"] for r in train})
    unexpected_codes = [code for code in train_codes if code not in ("1", "-1")]
    train_rows = [r["row"] for r in train]
    holdout_rows = [r["row"] for r in holdout]
    train_blocks = {r["spatial_block"] for r in train}
    holdout_blocks = {r["spatial_block"] for r in holdout}
    class1_blocks = {r["spatial_block"] for r in categories["class_1"]}
    background_blocks = {r["spatial_block"] for r in categories["background"]}

    class_support: dict[str, dict] = {}
    for code in range(1, 7):
        code_str = str(code)
        all_rows = [r for r in label_info["records"] if r["proposed_class_code"] == code_str]
        primary_rows = [r for r in all_rows if r["primary_eligible"]]
        pass_rows = [r for r in primary_rows if r["combined_valid"]]
        class_support[code_str] = {
            "class_name": CLASS_NAMES[code],
            "total_labels": len(all_rows),
            "high": sum(1 for r in all_rows if r["screening_confidence"] == "high"),
            "medium": sum(1 for r in all_rows if r["screening_confidence"] == "medium"),
            "low": sum(1 for r in all_rows if r["screening_confidence"] == "low"),
            "primary_eligible": len(primary_rows),
            "feature_support_pass": len(pass_rows),
            "feature_gate_excluded": len(primary_rows) - len(pass_rows),
            "train": sum(1 for r in pass_rows if r["split_zone"] == "train"),
            "buffer": sum(1 for r in pass_rows if r["split_zone"] == "buffer"),
            "holdout": sum(1 for r in pass_rows if r["split_zone"] == "holdout"),
        }
    all_six_supported = all(
        class_support[str(code)]["train"] >= MIN_TRAIN_SAMPLES_PER_CLASS for code in range(1, 7)
    )
    gates = {
        "feature_contract_exact_13": True,
        "two_training_classes_present": sorted(train_codes) == ["-1", "1"] and not unexpected_codes,
        "class_1_train_at_least_30": len(categories["class_1"]) >= MIN_TRAIN_SAMPLES_PER_CLASS,
        "background_train_at_least_30": len(categories["background"]) >= MIN_TRAIN_SAMPLES_PER_CLASS,
        "class_1_present_in_holdout": len(holdout_categories["class_1"]) > 0,
        "background_present_in_holdout": len(holdout_categories["background"]) > 0,
        "spatial_holdout_rows_separated_by_buffer": (
            bool(train_rows) and bool(holdout_rows)
            and max(train_rows) < split.buffer_start_row
            and min(holdout_rows) >= split.holdout_start_row
        ),
        "train_and_holdout_spatial_blocks_disjoint": not (train_blocks & holdout_blocks),
        "training_labels_all_value_and_support_valid": all(r["combined_valid"] for r in train),
        "all_labels_provisional_and_excluded_from_independent_validation": True,
        "no_extra_primary_classes_for_binary_baseline": not unexpected_codes,
    }
    failed = [name for name, ok in gates.items() if not ok]
    fit_permitted = not failed
    six_class_refusal_reasons: list[str] = []
    if not all_six_supported:
        for code in range(1, 7):
            info = class_support[str(code)]
            if info["train"] < MIN_TRAIN_SAMPLES_PER_CLASS:
                six_class_refusal_reasons.append(
                    f"Class {code} ({CLASS_NAMES[code]}): {info['train']} primary training samples "
                    f"(High={info['high']}, Medium={info['medium']}, Low={info['low']}); minimum "
                    f"{MIN_TRAIN_SAMPLES_PER_CLASS} required."
                )
    result = {
        "gates": gates,
        "failed_gates": failed,
        "fit_permitted": fit_permitted,
        "refusal_reasons": failed,
        "training_counts": {
            "class_1": len(categories["class_1"]),
            "background": len(categories["background"]),
            "total": len(train),
            "training_codes": [int(code) for code in train_codes if code.lstrip("-").isdigit()],
        },
        "holdout_counts": {
            "class_1": len(holdout_categories["class_1"]),
            "background": len(holdout_categories["background"]),
            "total": len(holdout),
        },
        "buffer_count": len(label_info["buffer"]),
        "feature_gate_excluded_count": len(label_info["feature_excluded"]),
        "confidence_excluded_count": len(label_info["confidence_excluded"]),
        "block_diagnostics": {
            "train_blocks": len(train_blocks),
            "holdout_blocks": len(holdout_blocks),
            "train_holdout_shared_blocks": sorted(train_blocks & holdout_blocks),
            "class1_train_blocks": len(class1_blocks),
            "background_train_blocks": len(background_blocks),
            "class1_background_shared_training_blocks": sorted(class1_blocks & background_blocks),
        },
        "class_support": class_support,
        "all_six_classes_supported": all_six_supported,
        "six_class_fit_permitted": all_six_supported,
        "six_class_refusal_reasons": six_class_refusal_reasons,
    }
    if unexpected_codes:
        result["fit_permitted"] = False
        result["failed_gates"] = failed + ["binary_baseline_only_supports_class_1_and_background"]
        result["refusal_reasons"] = result["refusal_reasons"] + [
            "Primary training contains classes beyond provisional class 1 and training background: "
            f"{unexpected_codes}."
        ]
    return result


def _predict_class1_probability(
    model, x: np.ndarray, class1_index: int, *, chunk: int = 32_768
) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 2 or x.shape[1] != len(FEATURE_COLUMNS):
        raise ProcessingError(f"Prediction matrix has unexpected shape {x.shape}.")
    probabilities = np.empty(x.shape[0], dtype=np.float64)
    for start in range(0, x.shape[0], chunk):
        stop = min(start + chunk, x.shape[0])
        block = model.predict_proba(x[start:stop])
        probabilities[start:stop] = block[:, class1_index]
    return probabilities


def _binary_entropy_bits(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    entropy = np.zeros_like(p)
    interior = (p > 0.0) & (p < 1.0)
    q = p[interior]
    entropy[interior] = -(q * np.log2(q) + (1.0 - q) * np.log2(1.0 - q))
    return np.clip(entropy, 0.0, 1.0)


def _sha256_array(values: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(values).tobytes()).hexdigest()


def _agreement_block(records: Sequence[Mapping[str, Any]]) -> dict:
    n = len(records)
    agree = sum(1 for r in records if r["agreement"])
    return {
        "n": n,
        "agree": agree,
        "fraction": _safe_fraction(agree, n),
        "note": "provisional-label agreement only; not independent validation and not scientific accuracy",
    }


def fit_exploratory_baseline(
    frame: DryFrame,
    label_info: Mapping[str, Any],
    *,
    config: RandomForestConfig | None = None,
    verify_reproducibility: bool = True,
    map_threshold: float = DEFAULT_MAP_THRESHOLD,
) -> dict:
    """Fit the frozen binary exploratory baseline and predict the valid grid."""
    config = config or RandomForestConfig()
    assert_feature_contract()
    train_rows = label_info["train"]
    holdout_rows = label_info["holdout"]
    x_train = frame.vector(
        [r["row"] for r in train_rows], [r["col"] for r in train_rows]
    )
    y_train = np.asarray(
        [CLASS_1_CODE if r["proposed_class_code"] == "1" else BACKGROUND_TRAINING_CODE for r in train_rows],
        dtype=np.int64,
    )
    x_holdout = frame.vector(
        [r["row"] for r in holdout_rows], [r["col"] for r in holdout_rows]
    )
    y_holdout = np.asarray(
        [
            CLASS_1_CODE if r["proposed_class_code"] == "1" else BACKGROUND_TRAINING_CODE
            for r in holdout_rows
        ],
        dtype=np.int64,
    )
    x_valid = frame.valid_vector()
    if not np.isfinite(x_train).all() or not np.isfinite(x_holdout).all():
        raise ProcessingError("Training or holdout feature matrix contains non-finite values.")
    if not np.isfinite(x_valid).all():
        raise ProcessingError("Valid-pixel feature matrix contains non-finite values.")
    model = fit_random_forest(
        x_train, y_train, feature_names=FEATURE_COLUMNS, config=config
    )
    classes = [int(code) for code in model.classes_]
    if classes != [BACKGROUND_TRAINING_CODE, CLASS_1_CODE]:
        raise ProcessingError(f"Unexpected fitted class order {classes}.")
    class1_index = classes.index(CLASS_1_CODE)
    p_valid = _predict_class1_probability(model, x_valid, class1_index)

    reproducibility: dict[str, Any] = {"refit_checked": bool(verify_reproducibility)}
    if verify_reproducibility:
        model_refit = fit_random_forest(
            x_train, y_train, feature_names=FEATURE_COLUMNS, config=config
        )
        p_valid_refit = _predict_class1_probability(model_refit, x_valid, class1_index)
        max_abs_diff = float(np.max(np.abs(p_valid - p_valid_refit))) if p_valid.size else 0.0
        probability_equal = bool(np.array_equal(p_valid, p_valid_refit))
        importances_equal = bool(
            np.array_equal(model.feature_importances_, model_refit.feature_importances_)
        )
        reproducibility.update(
            {
                "first_fit_probability_sha256": _sha256_array(p_valid),
                "refit_probability_sha256": _sha256_array(p_valid_refit),
                "probability_arrays_bitwise_equal": probability_equal,
                "max_abs_probability_difference": max_abs_diff,
                "feature_importances_bitwise_equal": importances_equal,
                "reproducible": bool(probability_equal and importances_equal),
            }
        )
        if not reproducibility["reproducible"]:
            raise ProcessingError(
                "Model reproducibility gate failed: refit probabilities/importances differ."
            )
    else:
        reproducibility["first_fit_probability_sha256"] = _sha256_array(p_valid)
        reproducibility["reproducible"] = None

    height, width = frame.grid.shape
    probability_grid = np.full((height, width), np.nan, dtype=np.float64)
    probability_grid[frame.valid] = p_valid
    uncertainty_grid = np.full((height, width), np.nan, dtype=np.float64)
    uncertainty_grid[frame.valid] = _binary_entropy_bits(p_valid)
    map_grid = np.full((height, width), WITHHELD_MAP_CODE, dtype=np.uint8)
    map_grid[frame.valid] = np.where(p_valid >= map_threshold, CLASS_1_CODE, BACKGROUND_MAP_CODE).astype(np.uint8)

    valid_position = np.full((height, width), -1, dtype=np.int64)
    valid_position[frame.valid] = np.arange(p_valid.size, dtype=np.int64)

    def probabilities_at(records: Sequence[Mapping[str, Any]]) -> np.ndarray:
        positions = np.asarray([valid_position[r["row"], r["col"]] for r in records], dtype=np.int64)
        if positions.size and (positions < 0).any():
            raise ProcessingError("A selected label does not map to a valid feature pixel.")
        return p_valid[positions] if positions.size else np.empty(0, dtype=np.float64)

    holdout_probabilities = probabilities_at(holdout_rows)
    holdout_predicted = np.where(holdout_probabilities >= map_threshold, CLASS_1_CODE, BACKGROUND_TRAINING_CODE)
    holdout_export: list[dict] = []
    holdout_records_internal: list[dict] = []
    for index, record in enumerate(holdout_rows):
        observed = CLASS_1_CODE if record["proposed_class_code"] == "1" else BACKGROUND_TRAINING_CODE
        predicted = int(holdout_predicted[index])
        agree = bool(predicted == observed)
        internal = {
            "role": record["proposed_class_code"],
            "probability": float(holdout_probabilities[index]),
            "predicted": predicted,
            "observed": observed,
            "agreement": agree,
            "record": record,
        }
        holdout_records_internal.append(internal)
        holdout_export.append(
            {
                "label_id": record["label_id"],
                "candidate_id": record["candidate_id"],
                "label_role": record["label_role"],
                "row": record["row"],
                "col": record["col"],
                "probability_class_1": f"{float(holdout_probabilities[index]):.10f}",
                "predicted_training_code_at_0p5": predicted,
                "observed_provisional_code": observed,
                "agreement": "true" if agree else "false",
                "role_note": (
                    "Provisional-label holdout agreement only; not independent validation, "
                    "not scientific accuracy."
                ),
            }
        )
    holdout_summary = {
        "role": "provisional-label holdout agreement only; NOT independent validation; NOT scientific accuracy",
        "threshold": map_threshold,
        "counts": {
            "class_1": sum(1 for r in holdout_records_internal if r["observed"] == CLASS_1_CODE),
            "background": sum(1 for r in holdout_records_internal if r["observed"] == BACKGROUND_TRAINING_CODE),
            "total": len(holdout_records_internal),
        },
        "agreement": {
            "overall": _agreement_block(holdout_records_internal),
            "class_1": _agreement_block(
                [r for r in holdout_records_internal if r["observed"] == CLASS_1_CODE]
            ),
            "background": _agreement_block(
                [r for r in holdout_records_internal if r["observed"] == BACKGROUND_TRAINING_CODE]
            ),
        },
        "class1_probabilities": [float(r["probability"]) for r in holdout_records_internal],
        "predicted_training_code_counts": {
            str(code): int(count)
            for code, count in sorted(
                Counter(r["predicted"] for r in holdout_records_internal).items()
            )
        },
        "confusion": {
            "class1_predicted_class1": sum(
                1 for r in holdout_records_internal
                if r["observed"] == CLASS_1_CODE and r["predicted"] == CLASS_1_CODE
            ),
            "class1_predicted_background": sum(
                1 for r in holdout_records_internal
                if r["observed"] == CLASS_1_CODE and r["predicted"] == BACKGROUND_TRAINING_CODE
            ),
            "background_predicted_class1": sum(
                1 for r in holdout_records_internal
                if r["observed"] == BACKGROUND_TRAINING_CODE and r["predicted"] == CLASS_1_CODE
            ),
            "background_predicted_background": sum(
                1 for r in holdout_records_internal
                if r["observed"] == BACKGROUND_TRAINING_CODE and r["predicted"] == BACKGROUND_TRAINING_CODE
            ),
        },
    }

    train_probabilities = probabilities_at(train_rows)
    train_predicted = np.where(train_probabilities >= map_threshold, CLASS_1_CODE, BACKGROUND_TRAINING_CODE)
    train_internal = [
        {
            "observed": int(y_train[index]),
            "predicted": int(train_predicted[index]),
            "agreement": bool(int(train_predicted[index]) == int(y_train[index])),
        }
        for index in range(len(train_rows))
    ]

    tree_importances = np.vstack([tree.feature_importances_ for tree in model.estimators_])
    importance_mean = np.asarray(model.feature_importances_, dtype=np.float64)
    importance_std = tree_importances.std(axis=0, ddof=0)
    importance_rows = []
    order = np.argsort(-importance_mean)
    for rank, index in enumerate(order, start=1):
        name = FEATURE_COLUMNS[index]
        if name in ("elevation_m", "slope_deg"):
            note = (
                "Impurity importance is descriptive only; terrain may partly reflect sampling/design "
                "confounding between bank-interior positives and random background points."
            )
        elif name in ("VV_dB", "VH_dB"):
            note = (
                "Impurity importance is descriptive only; dry radar VH values below -40 dB are withheld "
                "by the value gate and are never imputed."
            )
        else:
            note = (
                "Mean decrease in impurity is descriptive only, biased under collinearity/scale and "
                "not a causal or accuracy measure."
            )
        importance_rows.append(
            {
                "rank": rank,
                "feature": name,
                "impurity_importance": f"{float(importance_mean[index]):.10f}",
                "importance_std_across_trees": f"{float(importance_std[index]):.10f}",
                "note": note,
            }
        )

    fitted_manifest = model_manifest(model, config, FEATURE_COLUMNS)
    fitted_manifest["note"] = (
        "Task 41 exploratory baseline fitted on provisional AI-assisted labels after Task 41 "
        "data-quality gates passed; probabilities are uncalibrated impurity-based outputs and "
        "are not a validated classification or scientific accuracy measure."
    )
    fitted_manifest["estimator_class"] = "sklearn.ensemble.RandomForestClassifier"
    fitted_manifest["sklearn_version"] = __import__("sklearn").__version__
    return {
        "model": model,
        "config": config,
        "fitted_manifest": fitted_manifest,
        "classes": classes,
        "p_valid": p_valid,
        "probability_grid": probability_grid,
        "uncertainty_grid": uncertainty_grid,
        "map_grid": map_grid,
        "valid_position": valid_position,
        "holdout_predictions": holdout_export,
        "holdout_summary": holdout_summary,
        "resubstitution": {
            "role": "training-label resubstitution only; not a performance estimate",
            "threshold": map_threshold,
            "agreement": _agreement_block(train_internal),
        },
        "feature_importance_rows": importance_rows,
        "reproducibility": reproducibility,
        "map_threshold": map_threshold,
    }


def _bool_text(value: bool) -> str:
    return "true" if value else "false"


def build_label_gate_rows(records: Sequence[Mapping[str, Any]]) -> list[dict]:
    output = []
    for record in records:
        output.append(
            {
                "label_id": record["label_id"],
                "candidate_id": record["candidate_id"],
                "label_role": record["label_role"],
                "proposed_class_code": record["proposed_class_code"],
                "screening_confidence": record["screening_confidence"],
                "row": record["row"],
                "col": record["col"],
                "spatial_block": record["spatial_block"],
                "value_valid": _bool_text(record["value_valid"]),
                "value_reasons": record["value_reasons"],
                "support_valid": _bool_text(record["support_valid"]),
                "support_reasons": record["support_reasons"],
                "combined_valid": _bool_text(record["combined_valid"]),
                "primary_eligible": _bool_text(record["primary_eligible"]),
                "split_zone": record["split_zone"],
                "included_in_training": _bool_text(record["included_in_training"]),
                "included_in_holdout": _bool_text(record["included_in_holdout"]),
                "exclusion_or_role_note": record["exclusion_or_role_note"],
            }
        )
    return output


def build_class_feature_availability(records: Sequence[Mapping[str, Any]]) -> list[dict]:
    groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for record in records:
        groups[record["proposed_class_code"]].append(record)
    order = [str(code) for code in range(1, 7)] + [str(BACKGROUND_TRAINING_CODE)]
    rows: list[dict] = []
    for code in order:
        group = groups.get(code, [])
        if not group and code not in [str(BACKGROUND_TRAINING_CODE)]:
            # Still report zero-support OBU classes explicitly.
            pass
        if code == str(BACKGROUND_TRAINING_CODE):
            class_name = "Training background (not an OBU class)"
        else:
            class_name = CLASS_NAMES[int(code)]
        row = {
            "class_code": code,
            "class_name": class_name,
            "label_role": ";".join(sorted({r["label_role"] for r in group})),
            "total_labels": len(group),
            "value_valid_all13": sum(1 for r in group if r["value_valid"]),
            "value_invalid": sum(1 for r in group if not r["value_valid"]),
            "support_valid": sum(1 for r in group if r["support_valid"]),
            "support_invalid": sum(1 for r in group if not r["support_valid"]),
            "combined_valid": sum(1 for r in group if r["combined_valid"]),
            "combined_invalid": sum(1 for r in group if not r["combined_valid"]),
        }
        for name in FEATURE_COLUMNS:
            row[f"avail_{name}"] = sum(1 for r in group if r["feature_ok"][name])
        rows.append(row)
    return rows


def build_class_support_summary(
    gates: Mapping[str, Any], records: Sequence[Mapping[str, Any]]
) -> list[dict]:
    rows: list[dict] = []
    for code in range(1, 7):
        info = gates["class_support"][str(code)]
        mapped = code == 1
        if code == 1:
            note = (
                "Only supported class: High-confidence provisional positives train the exploratory "
                "class-1-vs-background baseline and appear in the supported-class map at p>=0.5."
            )
            output_code = "1 (provisional class 1 response)"
        elif code == 6:
            note = (
                "Four Medium-confidence class-6 candidates exist but Medium/Low labels are excluded "
                "from primary training and the count is below the frozen 30-sample minimum; class 6 "
                "is not mapped."
            )
            output_code = ""
        else:
            note = "No provisional labels; class unsupported and not mapped."
            output_code = ""
        rows.append(
            {
                "class_code": str(code),
                "class_name": CLASS_NAMES[code],
                "label_role": ";".join(
                    sorted({r["label_role"] for r in records if r["proposed_class_code"] == str(code)})
                ),
                "provisional_high": info["high"],
                "provisional_medium": info["medium"],
                "provisional_low": info["low"],
                "total_provisional": info["total_labels"],
                "primary_training_eligible": info["primary_eligible"],
                "feature_support_pass": info["feature_support_pass"],
                "feature_gate_excluded": info["feature_gate_excluded"],
                "confidence_or_role_excluded": info["total_labels"] - info["primary_eligible"],
                "train_count": info["train"],
                "buffer_count": info["buffer"],
                "holdout_count": info["holdout"],
                "train_min_samples_required_30_met": _bool_text(
                    info["train"] >= MIN_TRAIN_SAMPLES_PER_CLASS
                ),
                "mapped_in_task41_output": _bool_text(mapped),
                "output_code_or_role": output_code,
                "note": note,
            }
        )
    background_records = [r for r in records if r["proposed_class_code"] == str(BACKGROUND_TRAINING_CODE)]
    bg_primary = [r for r in background_records if r["primary_eligible"]]
    bg_pass = [r for r in bg_primary if r["combined_valid"]]
    rows.append(
        {
            "class_code": str(BACKGROUND_TRAINING_CODE),
            "class_name": "Training background (not an OBU class)",
            "label_role": "training_background_not_obu_class",
            "provisional_high": sum(1 for r in background_records if r["screening_confidence"] == "high"),
            "provisional_medium": sum(1 for r in background_records if r["screening_confidence"] == "medium"),
            "provisional_low": sum(1 for r in background_records if r["screening_confidence"] == "low"),
            "total_provisional": len(background_records),
            "primary_training_eligible": len(bg_primary),
            "feature_support_pass": len(bg_pass),
            "feature_gate_excluded": len(bg_primary) - len(bg_pass),
            "confidence_or_role_excluded": len(background_records) - len(bg_primary),
            "train_count": sum(1 for r in bg_pass if r["split_zone"] == "train"),
            "buffer_count": sum(1 for r in bg_pass if r["split_zone"] == "buffer"),
            "holdout_count": sum(1 for r in bg_pass if r["split_zone"] == "holdout"),
            "train_min_samples_required_30_met": _bool_text(
                sum(1 for r in bg_pass if r["split_zone"] == "train") >= MIN_TRAIN_SAMPLES_PER_CLASS
            ),
            "mapped_in_task41_output": "true",
            "output_code_or_role": "0 (background response; not an OBU class; not a negative reference)",
            "note": (
                "Training background role only (training code -1; map code 0 at p<0.5); not an OBU "
                "class and not an independent negative reference label."
            ),
        }
    )
    return rows


def build_confidence_threshold_sensitivity(label_rows: Sequence[Mapping[str, str]]) -> list[dict]:
    rows: list[dict] = []
    settings = (
        ("high_only_ge_0.90", 0.90, "Frozen primary-training threshold: High >=0.90 only."),
        (
            "medium_inclusive_ge_0.70",
            0.70,
            "Sensitivity only: Medium scores 0.70-0.89 added for inspection, but Medium/Low labels "
            "remain excluded from primary training by rule; class 6 has only 4 candidates (<30).",
        ),
        ("all_bands_ge_0.00", 0.0, "Sensitivity only: includes every provisional label; no Low labels exist."),
    )
    for name, minimum, note in settings:
        selected = [r for r in label_rows if float(r["screening_confidence_score"]) >= minimum]
        code_counts = Counter(r["proposed_class_code"] for r in selected)
        primary_count = sum(
            1 for r in selected if r["label_screening_eligible_primary"].strip().lower() == "true"
        )
        rows.append(
            {
                "threshold_name": name,
                "min_screening_score": f"{minimum:.2f}",
                "class_1_labels": code_counts.get("1", 0),
                "classes_2_to_5_labels": sum(code_counts.get(str(c), 0) for c in range(2, 6)),
                "class_6_labels": code_counts.get("6", 0),
                "training_background_labels": code_counts.get("-1", 0),
                "total_labels": len(selected),
                "primary_training_eligible_labels": primary_count,
                "six_class_fit_possible": "false",
                "note": note,
            }
        )
    return rows


def build_probability_threshold_sensitivity(
    p_valid: np.ndarray, grid: Grid, thresholds: Sequence[float]
) -> list[dict]:
    n_valid = int(p_valid.size)
    n_grid = int(grid.width * grid.height)
    n_withheld = n_grid - n_valid
    pixel_area = grid.pixel_area_m2
    rows: list[dict] = []
    for threshold in thresholds:
        class1_px = int((p_valid >= float(threshold)).sum())
        background_px = n_valid - class1_px
        rows.append(
            {
                "threshold": f"{float(threshold):.2f}",
                "class1_pixels": class1_px,
                "class1_area_m2": f"{class1_px * pixel_area:.1f}",
                "class1_area_km2": f"{class1_px * pixel_area / 1_000_000:.6f}",
                "background_pixels": background_px,
                "background_area_km2": f"{background_px * pixel_area / 1_000_000:.6f}",
                "withheld_pixels": n_withheld,
                "valid_support_pixels": n_valid,
                "class1_fraction_of_valid_support": f"{class1_px / n_valid:.8f}" if n_valid else "",
                "class1_fraction_of_grid": f"{class1_px / n_grid:.8f}" if n_grid else "",
                "exploratory_note": (
                    "Exploratory unvalidated class-1 response; not an unbiased area estimate, not a "
                    "six-class area, and not observed water."
                ),
            }
        )
    return rows


def build_class_area_summary(map_grid: np.ndarray, grid: Grid) -> list[dict]:
    total = int(map_grid.size)
    valid_px = int((map_grid != WITHHELD_MAP_CODE).sum())
    pixel_area = grid.pixel_area_m2
    definitions = {
        CLASS_1_CODE: (
            "Provisional class 1: Rivers and streams (exploratory model response at p>=0.5)",
            "provisional class-1 response only; not a validated OBU map",
            "Exploratory unvalidated model response at the 0.5 probability threshold; not an "
            "accuracy statement and not an unbiased area estimate.",
        ),
        BACKGROUND_MAP_CODE: (
            "Background response (p<0.5; not class 1 at threshold; not an OBU class and not a "
            "negative reference)",
            "not an OBU class",
            "Task-41-only background response layer; not an OBU class, not a negative reference "
            "label and not observed water.",
        ),
        WITHHELD_MAP_CODE: (
            "Withheld: value-invalid or insufficient dry observation support",
            "not mapped",
            "No prediction is made where a predictor value or observation support fails the Task 41 "
            "validity gate; values are withheld, never imputed.",
        ),
    }
    rows: list[dict] = []
    for code in (CLASS_1_CODE, BACKGROUND_MAP_CODE, WITHHELD_MAP_CODE):
        count = int((map_grid == code).sum())
        label, role, note = definitions[code]
        rows.append(
            {
                "layer": MAP_RASTER_NAME,
                "code": code,
                "label": label,
                "pixels": count,
                "area_m2": f"{count * pixel_area:.1f}",
                "area_km2": f"{count * pixel_area / 1_000_000:.6f}",
                "fraction_of_grid": f"{count / total:.8f}" if total else "",
                "fraction_of_valid_support": (
                    f"{count / valid_px:.8f}" if valid_px and code != WITHHELD_MAP_CODE else ""
                ),
                "is_obu_class_role": role,
                "exploratory_note": note,
            }
        )
    return rows


def build_spatial_split_summary(
    records: Sequence[Mapping[str, Any]], split: SpatialSplit, grid: Grid
) -> list[dict]:
    definitions = (
        ("train", f"rows 0-{split.buffer_start_row - 1}; used for the exploratory fit"),
        ("buffer", f"rows {split.buffer_start_row}-{split.holdout_start_row - 1}; dropped from model development"),
        (
            "holdout",
            f"rows >={split.holdout_start_row}; spatial holdout for provisional-label agreement only "
            "(not independent validation, not scientific accuracy)",
        ),
        (
            "excluded_feature_gate",
            "primary-eligible labels failing value or support gates; excluded without imputation",
        ),
        (
            "excluded_confidence",
            "Medium/Low-confidence labels excluded from primary training by rule",
        ),
    )
    rows: list[dict] = []
    for zone, note in definitions:
        selected = [r for r in records if r["split_zone"] == zone]
        row_values = [r["row"] for r in selected]
        rows.append(
            {
                "zone": zone,
                "row_min": min(row_values) if row_values else "",
                "row_max": max(row_values) if row_values else "",
                "class_1_count": sum(1 for r in selected if r["proposed_class_code"] == "1"),
                "background_count": sum(1 for r in selected if r["proposed_class_code"] == "-1"),
                "class_6_medium_count": sum(1 for r in selected if r["proposed_class_code"] == "6"),
                "other_count": sum(
                    1 for r in selected if r["proposed_class_code"] not in ("1", "-1", "6")
                ),
                "total": len(selected),
                "note": note,
            }
        )
    return rows


def supported_map_legend(codes: Sequence[int]) -> list[dict]:
    """Legend rows for the Task 41 supported-class map codes."""
    rows: list[dict] = []
    for code in sorted({int(c) for c in codes}):
        if code not in MAP_LEGEND:
            raise ProcessingError(f"Map code {code} is not in the Task 41 explicit legend.")
        label, colour = MAP_LEGEND[code]
        rows.append(
            {"code": code, "label": label, "colour_rgb": [float(channel) for channel in colour]}
        )
    return rows


def _colourise_supported_map(data: np.ndarray) -> np.ndarray:
    rgb = np.ones((*data.shape, 3), dtype=np.float64)
    for code in np.unique(data):
        code_int = int(code)
        if code_int not in MAP_LEGEND:
            raise ProcessingError(f"Map code {code_int} has no Task 41 explicit legend colour.")
        rgb[data == code] = MAP_LEGEND[code_int][1]
    return rgb


def _map_path_record(path: Path, root: Path | None) -> dict:
    path = Path(path)
    record = {"path": path.relative_to(root).as_posix() if root is not None else path.as_posix()}
    record["size_bytes"] = int(path.stat().st_size)
    record["sha256"] = sha256_file(path)
    return record


def _add_north_arrow_and_scale_bar(ax, transform: Affine, width: int) -> None:
    span_m = abs(width * transform.a)
    target = span_m * 0.35
    magnitude = 10 ** np.floor(np.log10(target))
    bar_m = magnitude
    for multiple in (1, 2, 5, 10):
        if magnitude * multiple <= target:
            bar_m = magnitude * multiple
            break
    bar_fraction = (bar_m / abs(transform.a)) / width
    x0, x1 = 0.06, 0.06 + bar_fraction
    ax.plot(
        [x0, x1], [0.075, 0.075], transform=ax.transAxes, color="black",
        linewidth=2.4, solid_capstyle="butt", zorder=8,
    )
    ax.text(
        (x0 + x1) / 2, 0.095, f"{int(bar_m)} m", transform=ax.transAxes,
        ha="center", va="bottom", fontsize=8.5, zorder=8,
    )
    ax.annotate(
        "N", xy=(0.965, 0.90), xycoords="axes fraction", ha="center", va="center",
        fontsize=11, fontweight="bold",
        arrowprops=dict(arrowstyle="-|>", color="black", linewidth=1.5),
        annotation_clip=False, zorder=8,
    )


def render_supported_class1_map(
    *,
    map_path: str | Path,
    output_png: str | Path,
    output_pdf: str | Path | None = None,
    root: str | Path | None = None,
    title: str = "Exploratory supported-class map: provisional class 1 (rivers and streams)",
    notes: Sequence[str] = (),
) -> dict:
    """Render the Task 41 supported-class map with an explicit non-frozen legend."""
    map_path = Path(map_path)
    output_png = Path(output_png)
    if not map_path.exists():
        raise ProcessingError(f"Task 41 map raster missing: {map_path}")
    with rasterio.open(map_path) as ds:
        if ds.count != 1:
            raise ProcessingError(f"{map_path.name} has {ds.count} bands; expected one.")
        data = ds.read(1)
        transform = ds.transform
        crs = ds.crs
    codes = sorted(int(code) for code in np.unique(data))
    if not set(codes) <= set(MAP_CODES):
        raise ProcessingError(f"{map_path.name} carries unexpected Task 41 map codes: {codes}.")
    if CLASS_1_CODE not in codes:
        raise ProcessingError(
            f"{map_path.name} contains no provisional class-1 response; refusing to render an "
            "empty or intermediate layer as a classification map."
        )
    legend_rows = supported_map_legend(codes)

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    height, width = data.shape
    left = transform.c
    top = transform.f
    right = left + width * transform.a
    bottom = top + height * transform.e
    fig, ax = plt.subplots(figsize=(9.8, 12.4), dpi=200)
    fig.subplots_adjust(left=0.08, right=0.95, top=0.86, bottom=0.33)
    ax.imshow(
        _colourise_supported_map(data),
        extent=(left, right, bottom, top),
        origin="upper",
        interpolation="nearest",
    )
    _add_north_arrow_and_scale_bar(ax, transform, width)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_edgecolor("black")
    ax.set_title(title, fontsize=13.5, fontweight="bold", pad=10)
    fig.text(
        0.5, 0.965, "EXPLORATORY — UNVALIDATED — PROVISIONAL AI LABELS",
        ha="center", va="center", fontsize=12.0, fontweight="bold", color="#b3261e",
    )
    fig.text(
        0.5, 0.935,
        f"CRS {crs.to_string() if crs else 'unknown'} | 20 m lattice | dry window 2018-01-01 to "
        "2018-03-31 | class-1 probability threshold 0.5",
        ha="center", va="center", fontsize=8.8,
    )
    ax.legend(
        handles=[
            Patch(
                facecolor=tuple(row["colour_rgb"]), edgecolor="black", linewidth=0.6,
                label=f"{row['code']}: {row['label']}",
            )
            for row in legend_rows
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, -0.025),
        ncol=1,
        fontsize=7.8,
        frameon=True,
        facecolor="white",
        edgecolor="#999999",
        title="Task 41 map codes — supported-class map, NOT a six-class OBU classification",
        title_fontsize=8.4,
    )
    footnote = [
        "EXPLORATORY AND UNVALIDATED: trained on 83 provisional AI-assisted screening labels "
        "(42 class-1 positives, 41 background) with 13 dry-window predictors. Independent "
        "accepted reference labels: 0. Not independent validation and not scientific accuracy.",
        "Only provisional class 1 is supported and mapped. Classes 2-6 are unsupported, not "
        "trained and not mapped; this is not a validated six-class OBU classification.",
        "Code 0 is an exploratory background response at p<0.5, not an OBU class and not a "
        "negative reference label. Code 255 is withheld where a predictor value or dry "
        "observation support fails the validity gate; values are never imputed.",
        "Class-1 area is an exploratory model response, not an unbiased area estimate. The "
        "28-label spatial holdout is provisional-label agreement only, not independent validation.",
        "Independent reference status: 0 accepted labels; classes 2-5 have no provisional labels "
        "and class 6 has only 4 Medium candidates excluded from primary training.",
    ]
    footnote.extend(f"Note: {note}" for note in notes)
    wrapped_footnote = "\n".join(textwrap.fill(line, width=170) for line in footnote)
    fig.text(0.02, 0.15, wrapped_footnote, ha="left", va="bottom", fontsize=7.1)
    output_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_png, bbox_inches="tight")
    records: dict[str, Any] = {"png": _map_path_record(output_png, Path(root) if root else None)}
    if output_pdf is not None:
        output_pdf = Path(output_pdf)
        fig.savefig(output_pdf, bbox_inches="tight")
        records["pdf"] = _map_path_record(output_pdf, Path(root) if root else None)
    plt.close(fig)
    records["legend"] = legend_rows
    records["codes_present"] = codes
    records["warning_banner"] = "EXPLORATORY — UNVALIDATED — PROVISIONAL AI LABELS"
    return records


def render_training_sample_map(
    *,
    records: Sequence[Mapping[str, Any]],
    grid: Grid,
    split: SpatialSplit,
    output_png: str | Path,
    output_pdf: str | Path | None = None,
    root: str | Path | None = None,
    title: str = "Task 41 training-sample locations (provisional AI labels; exploratory)",
) -> dict:
    """Render the training/holdout/background sample-location map."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch, Rectangle

    def category(record: Mapping[str, Any]) -> str | None:
        code = record["proposed_class_code"]
        zone = record["split_zone"]
        if code == "1" and zone == "train":
            return "class1_train"
        if code == "1" and zone == "holdout":
            return "class1_holdout"
        if code == "1" and zone == "excluded_feature_gate":
            return "class1_feature_excluded"
        if code == "-1" and zone == "train":
            return "bg_train"
        if code == "-1" and zone == "holdout":
            return "bg_holdout"
        if code == "-1" and zone == "buffer":
            return "bg_buffer"
        if code == "6":
            return "class6_medium"
        return None

    grouped: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for record in records:
        key = category(record)
        if key is not None:
            grouped[key].append(record)
    styles: dict[str, dict] = {
        "class1_train": {
            "label": "Class-1 provisional positive — training",
            "marker": "o", "s": 44, "facecolor": (0.26, 0.49, 0.83), "edgecolor": "black",
            "linewidth": 0.6, "zorder": 6, "alpha": 1.0,
        },
        "class1_holdout": {
            "label": "Class-1 provisional positive — spatial holdout",
            "marker": "D", "s": 48, "facecolor": (0.52, 0.72, 0.96), "edgecolor": "black",
            "linewidth": 0.8, "zorder": 6, "alpha": 1.0,
        },
        "class1_feature_excluded": {
            "label": "Class-1 provisional positive — excluded by feature/support gate",
            "marker": "X", "s": 90, "facecolor": "#c62828", "edgecolor": "#7f0000",
            "linewidth": 0.8, "zorder": 7, "alpha": 1.0,
        },
        "bg_train": {
            "label": "Training background — training",
            "marker": "o", "s": 18, "facecolor": "#4d4d4d", "edgecolor": "white",
            "linewidth": 0.4, "zorder": 3, "alpha": 0.85,
        },
        "bg_holdout": {
            "label": "Training background — spatial holdout",
            "marker": "s", "s": 32, "facecolor": "none", "edgecolor": "#3b3b3b",
            "linewidth": 1.0, "zorder": 4, "alpha": 1.0,
        },
        "bg_buffer": {
            "label": "Training background — 20-row buffer, dropped",
            "marker": "^", "s": 36, "facecolor": "#e08a1e", "edgecolor": "black",
            "linewidth": 0.5, "zorder": 5, "alpha": 1.0,
        },
        "class6_medium": {
            "label": "Class-6 Medium candidate — excluded from primary training",
            "marker": "*", "s": 115, "facecolor": "#f2c94c", "edgecolor": "black",
            "linewidth": 0.6, "zorder": 7, "alpha": 1.0,
        },
    }
    left = grid.transform.c
    top = grid.transform.f
    right = left + grid.width * grid.transform.a
    bottom = top + grid.height * grid.transform.e
    res_x = abs(grid.transform.a)
    res_y = abs(grid.transform.e)

    fig, ax = plt.subplots(figsize=(9.8, 12.8), dpi=200)
    fig.subplots_adjust(left=0.08, right=0.95, top=0.86, bottom=0.36)
    ax.add_patch(
        Rectangle(
            (left, bottom), right - left, top - bottom,
            facecolor="#f7f7f4", edgecolor="#555555", linewidth=0.8, zorder=0,
        )
    )
    y_buffer_top = top - split.buffer_start_row * res_y
    y_buffer_bottom = top - split.holdout_start_row * res_y
    ax.add_patch(
        Rectangle(
            (left, y_buffer_bottom), right - left, y_buffer_top - y_buffer_bottom,
            facecolor="#f4c27a", alpha=0.28, edgecolor="#b7791f", linestyle="--",
            linewidth=0.9, zorder=1,
        )
    )
    ax.axhline(y_buffer_bottom, color="#b7791f", linestyle="--", linewidth=1.0, zorder=2)
    ax.text(
        0.01, 1.0 - ((split.buffer_start_row + split.holdout_start_row) / 2.0) / grid.height,
        f"{split.buffer_rows}-row buffer band (dropped from model development)",
        transform=ax.transAxes, fontsize=8.0, color="#8a5a12", va="center", zorder=8,
        bbox=dict(facecolor="white", alpha=0.72, edgecolor="none", pad=1.5),
    )
    ax.text(
        0.01, 1.0 - split.holdout_start_row / grid.height - 0.012,
        "Spatial holdout band (not used in fitting; provisional-label agreement only)",
        transform=ax.transAxes, fontsize=8.0, color="#555555", va="top", zorder=8,
        bbox=dict(facecolor="white", alpha=0.72, edgecolor="none", pad=1.5),
    )
    handles = []
    legend_counts: dict[str, int] = {}
    for key, style in styles.items():
        group = grouped.get(key, [])
        legend_counts[key] = len(group)
        if not group:
            continue
        xs = [left + (int(r["col"]) + 0.5) * res_x for r in group]
        ys = [top - (int(r["row"]) + 0.5) * res_y for r in group]
        ax.scatter(
            xs, ys, marker=style["marker"], s=style["s"], facecolors=style["facecolor"],
            edgecolors=style["edgecolor"], linewidths=style["linewidth"],
            alpha=style["alpha"], zorder=style["zorder"],
        )
        handles.append(
            Patch(
                facecolor=style["facecolor"] if style["facecolor"] != "none" else "white",
                edgecolor=style["edgecolor"], linewidth=0.8,
                label=f"{style['label']} (n={len(group)})",
            )
        )
    ax.set_xlim(left, right)
    ax.set_ylim(bottom, top)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_edgecolor("black")
    _add_north_arrow_and_scale_bar(ax, grid.transform, grid.width)
    ax.set_title(title, fontsize=13.2, fontweight="bold", pad=10)
    fig.text(
        0.5, 0.965, "NOT INDEPENDENT REFERENCE DATA — PROVISIONAL LABELS — NOT VALIDATION",
        ha="center", va="center", fontsize=11.5, fontweight="bold", color="#b3261e",
    )
    fig.text(
        0.5, 0.935,
        f"CRS {grid.crs} | 20 m lattice | dry window 2018-01-01 to 2018-03-31 | "
        "candidate-point labels, not exhaustive pixel labels",
        ha="center", va="center", fontsize=8.8,
    )
    ax.legend(
        handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.025), ncol=1,
        fontsize=7.6, frameon=True, facecolor="white", edgecolor="#999999",
        title="Candidate-point sample roles (Task 41 provisional labels)",
        title_fontsize=8.4,
    )
    footnote = [
        "Provisional AI-assisted visual screening labels only; 0 accepted independent reference "
        "labels. Not independent validation and not scientific accuracy.",
        f"Spatial split: train rows 0-{split.buffer_start_row - 1} "
        f"({sum(1 for r in records if r['split_zone'] == 'train')} labels); buffer rows "
        f"{split.buffer_start_row}-{split.holdout_start_row - 1} "
        f"({sum(1 for r in records if r['split_zone'] == 'buffer')} labels, dropped); holdout rows "
        f">={split.holdout_start_row} ({sum(1 for r in records if r['split_zone'] == 'holdout')} labels).",
        "Two class-1 labels are excluded by the feature/support gate (low optical support; VH about "
        "-103 dB); four Medium-confidence class-6 candidates are excluded from primary training.",
        "Class-1 shortlist is purposive (69 of 106 probability-arm bank-interior candidates screened; "
        "37 not adjudicated); background is a random probability-arm non-bank sample. Not a "
        "probability sample; no unbiased area estimate.",
        "No spatial block is shared between class 1 and background, or between training and holdout, "
        "in the Task 41 labels.",
    ]
    wrapped_footnote = "\n".join(textwrap.fill(line, width=170) for line in footnote)
    fig.text(0.02, 0.14, wrapped_footnote, ha="left", va="bottom", fontsize=7.1)
    output_png = Path(output_png)
    output_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_png, bbox_inches="tight")
    result: dict[str, Any] = {
        "png": _map_path_record(output_png, Path(root) if root else None),
        "legend_counts": legend_counts,
        "warning_banner": "NOT INDEPENDENT REFERENCE DATA — PROVISIONAL LABELS — NOT VALIDATION",
    }
    if output_pdf is not None:
        output_pdf = Path(output_pdf)
        fig.savefig(output_pdf, bbox_inches="tight")
        result["pdf"] = _map_path_record(output_pdf, Path(root) if root else None)
    plt.close(fig)
    return result


def _check_candidate_frame(root: Path, label_rows: Sequence[Mapping[str, str]]) -> dict:
    path = root / CANDIDATE_FRAME_PATH
    if not path.exists():
        raise ProcessingError(f"Task 39 candidate frame missing: {path}")
    candidates = {row["candidate_id"]: row for row in read_csv(path)}
    if not candidates:
        raise ProcessingError("Task 39 candidate frame is empty.")
    for label in label_rows:
        candidate = candidates.get(label["candidate_id"])
        if candidate is None:
            raise ProcessingError(
                f"Label {label['label_id']} references unknown candidate {label['candidate_id']}."
            )
        checks = (
            ("row", label["row"], candidate.get("row")),
            ("col", label["col"], candidate.get("col")),
            ("spatial_block", label["spatial_block"], candidate.get("spatial_block")),
            ("candidate_arm", label["candidate_arm"], candidate.get("arm")),
            ("selection_stratum", label["selection_stratum"], candidate.get("selection_stratum")),
            ("osm_2018_bank_interior", label["osm_2018_bank_interior"], candidate.get("osm_2018_bank_interior")),
        )
        for field, actual, expected in checks:
            if str(actual) != str(expected):
                raise ProcessingError(
                    f"Label {label['label_id']} field {field}={actual!r} disagrees with candidate "
                    f"frame value {expected!r}."
                )
        for field, tolerance in (("x", 1e-6), ("y", 1e-6), ("longitude", 1e-8), ("latitude", 1e-8)):
            if abs(float(label[field]) - float(candidate[field])) > tolerance:
                raise ProcessingError(
                    f"Label {label['label_id']} coordinate {field} disagrees with the candidate frame."
                )
    return file_record(root, path, role="task39_candidate_frame")


def _write_geotiff(
    path: Path,
    array: np.ndarray,
    *,
    grid: Grid,
    dtype: str,
    nodata: float | int | None,
    band_name: str,
    tags: Mapping[str, str],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    profile = {
        "driver": "GTiff",
        "width": grid.width,
        "height": grid.height,
        "count": 1,
        "dtype": dtype,
        "crs": grid.crs,
        "transform": grid.transform,
        "nodata": nodata,
        "compress": "deflate",
    }
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(np.asarray(array, dtype=dtype), 1)
        dst.set_band_description(1, band_name)
        dst.update_tags(**{str(k): str(v) for k, v in tags.items()})


CSV_FIELDS: dict[str, tuple[str, ...]] = {
    "task41_class_area_summary.csv": (
        "layer", "code", "label", "pixels", "area_m2", "area_km2", "fraction_of_grid",
        "fraction_of_valid_support", "is_obu_class_role", "exploratory_note",
    ),
    "task41_probability_threshold_sensitivity.csv": (
        "threshold", "class1_pixels", "class1_area_m2", "class1_area_km2", "background_pixels",
        "background_area_km2", "withheld_pixels", "valid_support_pixels",
        "class1_fraction_of_valid_support", "class1_fraction_of_grid", "exploratory_note",
    ),
    "task41_confidence_threshold_sensitivity.csv": (
        "threshold_name", "min_screening_score", "class_1_labels", "classes_2_to_5_labels",
        "class_6_labels", "training_background_labels", "total_labels",
        "primary_training_eligible_labels", "six_class_fit_possible", "note",
    ),
    "task41_class_support_summary.csv": (
        "class_code", "class_name", "label_role", "provisional_high", "provisional_medium",
        "provisional_low", "total_provisional", "primary_training_eligible",
        "feature_support_pass", "feature_gate_excluded", "confidence_or_role_excluded",
        "train_count", "buffer_count", "holdout_count", "train_min_samples_required_30_met",
        "mapped_in_task41_output", "output_code_or_role", "note",
    ),
    "task41_class_feature_availability.csv": (
        "class_code", "class_name", "label_role", "total_labels", "value_valid_all13",
        "value_invalid", "support_valid", "support_invalid", "combined_valid", "combined_invalid",
        "avail_B02", "avail_B03", "avail_B04", "avail_B08", "avail_B11", "avail_B12",
        "avail_NDWI", "avail_MNDWI", "avail_NDVI", "avail_VV_dB", "avail_VH_dB",
        "avail_elevation_m", "avail_slope_deg",
    ),
    "task41_feature_importance.csv": (
        "rank", "feature", "impurity_importance", "importance_std_across_trees", "note",
    ),
    "task41_label_feature_gate.csv": (
        "label_id", "candidate_id", "label_role", "proposed_class_code", "screening_confidence",
        "row", "col", "spatial_block", "value_valid", "value_reasons", "support_valid",
        "support_reasons", "combined_valid", "primary_eligible", "split_zone",
        "included_in_training", "included_in_holdout", "exclusion_or_role_note",
    ),
    "task41_spatial_split_summary.csv": (
        "zone", "row_min", "row_max", "class_1_count", "background_count",
        "class_6_medium_count", "other_count", "total", "note",
    ),
    "task41_holdout_predictions.csv": (
        "label_id", "candidate_id", "label_role", "row", "col", "probability_class_1",
        "predicted_training_code_at_0p5", "observed_provisional_code", "agreement", "role_note",
    ),
}


def run_task41(
    root: str | Path,
    *,
    labels_path: str | Path | None = None,
    split: SpatialSplit | None = None,
    config: RandomForestConfig | None = None,
    verify_reproducibility: bool = True,
    render_maps: bool = True,
    thresholds: Sequence[float] = DEFAULT_THRESHOLDS,
    generated_at_utc: str | None = None,
) -> dict:
    """Run Task 41 end to end; write outputs only after every gate passes."""
    root = Path(root).resolve()
    split = split or SpatialSplit()
    config = config or RandomForestConfig()
    generated = generated_at_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    labels_path = Path(labels_path).resolve() if labels_path else root / LABELS_PATH
    if not labels_path.exists():
        raise ProcessingError(f"Task 41 provisional label table missing: {labels_path}")

    frame = load_dry_frame(root)
    split.validate(frame.grid.height)
    label_rows = read_csv(labels_path)
    candidate_record = _check_candidate_frame(root, label_rows)
    label_info = analyse_labels(frame, label_rows, split)
    gates = evaluate_fit_gates(frame, label_info, split)
    if not gates["fit_permitted"]:
        raise ProcessingError(
            "Task 41 data-quality gates failed; refusing to fit or write outputs: "
            + "; ".join(gates["refusal_reasons"])
        )
    if gates["six_class_fit_permitted"]:
        raise ProcessingError(
            "All six classes unexpectedly met the support floor, but this Task 41 module implements "
            "only the supported class-1-vs-background exploratory baseline; refusing an unreviewed "
            "six-class fit."
        )

    fit = fit_exploratory_baseline(
        frame,
        label_info,
        config=config,
        verify_reproducibility=verify_reproducibility,
        map_threshold=DEFAULT_MAP_THRESHOLD,
    )
    wet_audit, wet_records = audit_wet_inputs(root)

    # Build all tables in memory before writing anything.
    label_gate_rows = build_label_gate_rows(label_info["records"])
    class_availability_rows = build_class_feature_availability(label_info["records"])
    class_support_rows = build_class_support_summary(gates, label_info["records"])
    confidence_sensitivity_rows = build_confidence_threshold_sensitivity(label_rows)
    probability_sensitivity_rows = build_probability_threshold_sensitivity(
        fit["p_valid"], frame.grid, thresholds
    )
    class_area_rows = build_class_area_summary(fit["map_grid"], frame.grid)
    split_summary_rows = build_spatial_split_summary(label_info["records"], split, frame.grid)

    inputs = list(frame.input_records)
    inputs.append(candidate_record)
    inputs.append(file_record(root, labels_path, role="task41_provisional_labels"))
    for optional_path, role in (
        (OUTCOMES_PATH, "task41_screening_outcomes"),
        (SCREENING_SUMMARY_PATH, "task41_screening_summary"),
    ):
        optional = root / optional_path
        if optional.exists():
            inputs.append(file_record(root, optional, role=role))
    inputs.extend(wet_records)

    feature_audit = {
        "schema_version": "task41_feature_audit_v1",
        "task": "Task 41",
        "status": "exploratory_unvalidated",
        "cell_id": CELL_ID,
        "generated_at_utc": generated,
        "grid": frame.grid.describe(),
        "input_records": inputs,
        "feature_frame": {
            "source": "frozen dry feature stack bands 0-12 of pilot_feature_stack_20m.tif",
            "included_features": list(FEATURE_COLUMNS),
            "included_feature_count": len(FEATURE_COLUMNS),
            "stack_band_count": len(FULL_FEATURE_COLUMNS),
            "used_stack_band_indices": list(range(13)),
            "excluded_stack_columns": list(EXCLUDED_STACK_COLUMNS),
            "excluded_columns_and_reasons": EXCLUSION_RECORDS,
            "value_bounds": {name: list(VALUE_BOUNDS[name]) for name in FEATURE_COLUMNS},
            "support_floors": dict(SUPPORT_FLOORS),
            "equality_checks": frame.provenance["equality_checks"],
            "feature_stats": frame.audit["feature_stats"],
            "support_stats": frame.audit["support_stats"],
            "radar_tails": frame.audit["radar_tails"],
            "validity_summary": frame.audit["validity_summary"],
            "terrain": frame.audit["terrain"],
        },
        "wet_dry_audit": wet_audit,
        "excluded_features_and_context": EXCLUSION_RECORDS,
        "observed_water_separation": (
            "No observed-water diagnostic (dry or wet) is used as a predictor or presented as an "
            "OBU classification. Frozen band 13 channel_proximity_m, derived from the dry S1 "
            "observed-water/engineering diagnostic, is excluded."
        ),
        "hydrography_and_context": {
            "osm_bank_interior": "Candidate-frame selection field only; never a predictor.",
            "GLWD_v2": "Static wetland context; not in the frozen Sentinel/DEM feature stack; not a predictor.",
            "ESA_WorldCover_2021": "Static land-cover context; not in the frozen feature stack; not a predictor.",
            "RiverATLAS_HydroATLAS": "Static hydrography context; not in the frozen feature stack; not a predictor.",
            "GDW": "Static dam context; not in the frozen feature stack; not a predictor.",
            "channel_proximity_m": EXCLUSION_RECORDS["channel_proximity_m"],
        },
    }

    # --- every gate has passed; writes begin here ---------------------------
    geotiff_dir = root / GEOTIFF_DIR
    map_dir = root / MAP_DIR
    table_dir = root / TABLE_DIR
    model_dir = root / MODEL_DIR
    for directory in (geotiff_dir, map_dir, table_dir, model_dir):
        directory.mkdir(parents=True, exist_ok=True)

    map_path = geotiff_dir / MAP_RASTER_NAME
    probability_path = geotiff_dir / PROBABILITY_RASTER_NAME
    uncertainty_path = geotiff_dir / UNCERTAINTY_RASTER_NAME
    _write_geotiff(
        map_path,
        fit["map_grid"],
        grid=frame.grid,
        dtype="uint8",
        nodata=WITHHELD_MAP_CODE,
        band_name="task41_map_code",
        tags={
            "TASK": "Task 41 exploratory model training",
            "STATUS": "EXPLORATORY_UNVALIDATED_PROVISIONAL_AI_LABELS",
            "MAP_TYPE": "supported_class_map_provisional_class_1_only_NOT_six_class_OBU",
            "MAP_CODES": (
                "1=provisional class 1 exploratory response at p>=0.5; "
                "0=background response at p<0.5 (not class 1, not an OBU class, not a negative "
                "reference); 255=withheld value-invalid or insufficient dry support"
            ),
            "INDEPENDENT_ACCEPTED_REFERENCE_LABELS": "0",
            "HOLDOUT_ROLE": "provisional-label agreement only; not independent validation",
        },
    )
    _write_geotiff(
        probability_path,
        np.where(frame.valid, fit["probability_grid"], np.nan).astype(np.float32),
        grid=frame.grid,
        dtype="float32",
        nodata=float("nan"),
        band_name="task41_class1_probability_uncalibrated",
        tags={
            "TASK": "Task 41 exploratory model training",
            "STATUS": "EXPLORATORY_UNVALIDATED_PROVISIONAL_AI_LABELS",
            "UNITS": "uncalibrated Random Forest class-1 mean probability in [0,1]; NaN where withheld",
            "NOT": "not a calibrated probability, not scientific accuracy, not observed water",
        },
    )
    _write_geotiff(
        uncertainty_path,
        np.where(frame.valid, fit["uncertainty_grid"], np.nan).astype(np.float32),
        grid=frame.grid,
        dtype="float32",
        nodata=float("nan"),
        band_name="task41_class1_binary_entropy_bits",
        tags={
            "TASK": "Task 41 exploratory model training",
            "STATUS": "EXPLORATORY_UNVALIDATED_PROVISIONAL_AI_LABELS",
            "UNITS": "binary entropy in bits of uncalibrated class-1 probability (0=confident, 1=max uncertainty); NaN where withheld",
            "NOT": "not calibrated uncertainty and not independent validation",
        },
    )

    tables = {
        "task41_class_area_summary.csv": class_area_rows,
        "task41_probability_threshold_sensitivity.csv": probability_sensitivity_rows,
        "task41_confidence_threshold_sensitivity.csv": confidence_sensitivity_rows,
        "task41_class_support_summary.csv": class_support_rows,
        "task41_class_feature_availability.csv": class_availability_rows,
        "task41_feature_importance.csv": fit["feature_importance_rows"],
        "task41_label_feature_gate.csv": label_gate_rows,
        "task41_spatial_split_summary.csv": split_summary_rows,
        "task41_holdout_predictions.csv": fit["holdout_predictions"],
    }
    written_outputs: list[Path] = [map_path, probability_path, uncertainty_path]
    for name, rows in tables.items():
        path = table_dir / name
        write_csv(path, rows, CSV_FIELDS[name])
        written_outputs.append(path)
    feature_audit_path = table_dir / FEATURE_AUDIT_NAME
    write_json(feature_audit_path, feature_audit)
    written_outputs.append(feature_audit_path)

    import joblib
    import sklearn

    artifact_path = model_dir / MODEL_ARTIFACT_NAME
    joblib.dump(
        {
            "task": "Task 41 exploratory baseline",
            "status": "exploratory_unvalidated_provisional_ai_labels",
            "model": fit["model"],
            "feature_names": list(FEATURE_COLUMNS),
            "classes": fit["classes"],
            "map_threshold": fit["map_threshold"],
            "random_seed": RANDOM_SEED,
            "note": (
                "Trained on provisional AI-assisted labels (class 1 vs training background) with "
                "13 dry predictors; not a validated six-class classifier and not independent "
                "validation. Background training code -1 maps to response code 0 at p<0.5."
            ),
        },
        artifact_path,
        compress=3,
    )
    written_outputs.append(artifact_path)
    artifact_record = file_record(root, artifact_path)

    map_records: dict[str, Any] = {"rendered": bool(render_maps)}
    if render_maps:
        map_records["supported_class1_map"] = render_supported_class1_map(
            map_path=map_path,
            output_png=map_dir / "task41_supported_class1_map_exploratory.png",
            output_pdf=map_dir / "task41_supported_class1_map_exploratory.pdf",
            root=root,
        )
        map_records["training_sample_locations"] = render_training_sample_map(
            records=label_info["records"],
            grid=frame.grid,
            split=split,
            output_png=map_dir / "task41_training_sample_locations.png",
            output_pdf=map_dir / "task41_training_sample_locations.pdf",
            root=root,
        )
        written_outputs.extend(
            [
                map_dir / "task41_supported_class1_map_exploratory.png",
                map_dir / "task41_supported_class1_map_exploratory.pdf",
                map_dir / "task41_training_sample_locations.png",
                map_dir / "task41_training_sample_locations.pdf",
            ]
        )

    split_counts = {
        "train": len(label_info["train"]),
        "buffer": len(label_info["buffer"]),
        "holdout": len(label_info["holdout"]),
        "excluded_feature_gate": len(label_info["feature_excluded"]),
        "excluded_confidence": len(label_info["confidence_excluded"]),
    }
    provenance = {
        "schema_version": "task41_model_provenance_v1",
        "task": "Task 41 - first exploratory freshwater model training and OBU classification",
        "status": "exploratory_unvalidated",
        "cell_id": CELL_ID,
        "generated_at_utc": generated,
        "scope_statement": (
            "Local exploratory baseline on provisional AI-assisted visual screening labels only. "
            "Not a validated six-class classification, not an independent accuracy assessment, "
            "not an unbiased area estimate, not observed water and not a national product."
        ),
        "independent_validation": {
            "accepted_independent_reference_labels": 0,
            "independent_validation_sites": 0,
            "task39_reference_register_status": "untouched; 0 accepted labels",
            "task41_labels_excluded_from_independent_validation": True,
            "holdout_role": (
                "provisional-label holdout agreement only; NOT independent validation and NOT "
                "scientific accuracy"
            ),
            "non_qualifying_sources_note": (
                "CBERS-4, Landsat and PALSAR-2 displays used for provisional visual screening are "
                "independent of the Sentinel predictor features but do not qualify as independent "
                "validation reference sources under Task 39 rules; nothing from those source types "
                "is assumed or invented."
            ),
        },
        "inputs": inputs,
        "grid": frame.grid.describe(),
        "feature_frame": {
            "included_features": list(FEATURE_COLUMNS),
            "stack_band_count": len(FULL_FEATURE_COLUMNS),
            "excluded_stack_columns": list(EXCLUDED_STACK_COLUMNS),
            "excluded_columns_and_reasons": EXCLUSION_RECORDS,
            "value_bounds": {name: list(VALUE_BOUNDS[name]) for name in FEATURE_COLUMNS},
            "support_floors": dict(SUPPORT_FLOORS),
            "wet_features_included": False,
            "feature_audit_path": (TABLE_DIR / FEATURE_AUDIT_NAME).as_posix(),
        },
        "labels": {
            "source": file_record(root, labels_path, role="task41_provisional_labels"),
            "validation": label_info["validation"],
            "screening_confidence_threshold_sensitivity": confidence_sensitivity_rows,
            "total_rows_including_training_background": len(label_rows),
            "background_is_not_an_obu_class": True,
            "note": (
                "High-confidence provisional class-1 positives and High-confidence provisional "
                "training background observations only; Medium/Low labels are excluded from primary "
                "training by rule."
            ),
        },
        "spatial_split": {
            **split.describe(),
            "counts": split_counts,
            "block_diagnostics": gates["block_diagnostics"],
            "rule": (
                "Fixed a priori row bands: training rows <=410, 20-row buffer 411-430 dropped, "
                "holdout rows >=431; no shared spatial blocks between training and holdout."
                if split == SpatialSplit()
                else "Fixed a priori row bands with a dropped buffer; no shared spatial blocks between training and holdout."
            ),
        },
        "model_gates": gates,
        "model": {
            "estimator": "sklearn.ensemble.RandomForestClassifier",
            "config": config.to_dict(),
            "random_seed": RANDOM_SEED,
            "minimum_train_samples_per_class": MIN_TRAIN_SAMPLES_PER_CLASS,
            "fitted_manifest": fit["fitted_manifest"],
            "classes": fit["classes"],
            "class_1_probability_column_index": fit["classes"].index(CLASS_1_CODE),
            "predictor_count": len(FEATURE_COLUMNS),
            "map_probability_threshold": fit["map_threshold"],
            "probability_thresholds_sensitivity": list(float(t) for t in thresholds),
            "training_counts": gates["training_counts"],
            "resubstitution": fit["resubstitution"],
            "feature_importance": fit["feature_importance_rows"],
            "note": (
                "Random Forest is the frozen baseline; one seed, no tuning loop. Probabilities are "
                "uncalibrated impurity-based outputs and are not scientific confidence."
            ),
        },
        "holdout": fit["holdout_summary"],
        "all_six_classes_trained": False,
        "all_six_classes_supported": gates["all_six_classes_supported"],
        "six_class_fit_permitted": gates["six_class_fit_permitted"],
        "six_class_fit_refused": not gates["six_class_fit_permitted"],
        "six_class_refusal_reasons": gates["six_class_refusal_reasons"],
        "mapped_classes": [CLASS_1_CODE],
        "unsupported_classes": [2, 3, 4, 5, 6],
        "class_support": gates["class_support"],
        "reproducibility": fit["reproducibility"],
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "numpy": np.__version__,
            "sklearn": sklearn.__version__,
            "rasterio": rasterio.__version__,
            "joblib": joblib.__version__,
        },
        "map_semantics": {
            "output_layer": MAP_RASTER_NAME,
            "map_type": "supported-class map: provisional class 1 vs exploratory background; NOT a six-class OBU map",
            "six_class_map_produced": False,
            "codes": {
                str(CLASS_1_CODE): "provisional class 1 (Rivers and streams) exploratory model response at probability >= 0.5; not a validated OBU label",
                str(BACKGROUND_MAP_CODE): "exploratory background response at probability < 0.5; not class 1 at threshold; not an OBU class; not a negative reference label",
                str(WITHHELD_MAP_CODE): "withheld: value-invalid or insufficient dry observation support; never imputed",
            },
            "legend": supported_map_legend(MAP_CODES),
            "frozen_legend_note": (
                "Task 41 uses an explicit non-frozen legend; frozen maps.py legend code 0 meant "
                "'evidence withheld' and is NOT reused for Task 41 background."
            ),
            "probability_raster": PROBABILITY_RASTER_NAME,
            "uncertainty_raster": UNCERTAINTY_RASTER_NAME,
            "uncertainty_definition": "binary entropy (bits) of uncalibrated class-1 probability",
        },
        "artifact": artifact_record,
        "maps": map_records,
        "limitations": [
            "Provisional AI-assisted visual labels only; 0 accepted independent reference labels; no independent human validation.",
            "Only provisional class 1 (rivers and streams) has sufficient High-confidence evidence; classes 2-5 have no labels and class 6 has only 4 Medium candidates (excluded, below 30).",
            "Six-class fit and six-class map are refused as unsupported; the output is a clearly named supported-class map for provisional class 1 vs exploratory background.",
            "Class-1 shortlist is purposive (69 of 106 probability-arm bank-interior candidates screened; 37 not adjudicated), and background is a random probability-arm non-bank sample; selection is not a probability sample and class-1 area is not an unbiased area estimate.",
            "Holdout agreement is agreement with provisional AI labels, not independent validation and not scientific accuracy.",
            "Terrain and other impurity importances are descriptive and may reflect sampling design/confounding and collinearity; they are not causal.",
            "Dry and wet radar chains are incompatible; wet optical coverage/indices are unusable for the primary frame; wet-season floodplain dynamics cannot be learned here.",
            "CBERS-4, Landsat and PALSAR-2 displays do not qualify as independent validation reference sources under the project's open-source rules.",
            "Predictions cover the dry-window 2018 pilot cell at 20 m only; no national classification was run.",
        ],
    }
    provenance_path = model_dir / PROVENANCE_NAME
    write_json(provenance_path, provenance)
    written_outputs.append(provenance_path)

    output_records = []
    for path in written_outputs:
        output_records.append(file_record(root, path))
    output_records.sort(key=lambda record: record["path"])
    manifest = {
        "schema_version": "task41_outputs_manifest_v1",
        "task": "Task 41 exploratory model training",
        "status": "exploratory_unvalidated",
        "cell_id": CELL_ID,
        "generated_at_utc": generated,
        "independent_validation_accepted_labels": 0,
        "inputs": inputs,
        "outputs": output_records,
        "manifest_path": (TABLE_DIR / OUTPUTS_MANIFEST_NAME).as_posix(),
        "manifest_note": "This manifest pins every Task 41 output except itself; input hashes are also recorded here and in model provenance.",
        "summary": {
            "training_counts": gates["training_counts"],
            "holdout_counts": gates["holdout_counts"],
            "buffer_count": gates["buffer_count"],
            "feature_gate_excluded_count": gates["feature_gate_excluded_count"],
            "confidence_excluded_count": gates["confidence_excluded_count"],
            "valid_support_pixels": frame.audit["validity_summary"]["combined_valid_pixels"],
            "withheld_pixels": frame.audit["validity_summary"]["withheld_pixels"],
            "mapped_classes": [CLASS_1_CODE],
            "all_six_classes_trained": False,
        },
    }
    manifest_path = table_dir / OUTPUTS_MANIFEST_NAME
    write_json(manifest_path, manifest)

    return {
        "status": "exploratory_unvalidated",
        "root": str(root),
        "labels": len(label_rows),
        "training_counts": gates["training_counts"],
        "holdout_counts": gates["holdout_counts"],
        "buffer_count": gates["buffer_count"],
        "feature_gate_excluded_count": gates["feature_gate_excluded_count"],
        "confidence_excluded_count": gates["confidence_excluded_count"],
        "valid_support_pixels": frame.audit["validity_summary"]["combined_valid_pixels"],
        "withheld_pixels": frame.audit["validity_summary"]["withheld_pixels"],
        "holdout_agreement": fit["holdout_summary"]["agreement"]["overall"],
        "all_six_classes_trained": False,
        "map_rendered": bool(render_maps),
        "outputs": [record["path"] for record in output_records],
        "manifest": manifest_path.relative_to(root).as_posix(),
        "reproducible": fit["reproducibility"].get("reproducible"),
    }


def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Run Task 41 exploratory class-1-vs-background baseline (provisional AI labels)."
    )
    parser.add_argument("--root", default=".", help="Repository root (default: current directory).")
    parser.add_argument(
        "--no-maps", action="store_true", help="Skip map PNG/PDF rendering (requires matplotlib otherwise)."
    )
    parser.add_argument(
        "--skip-reproducibility",
        action="store_true",
        help="Skip the second refit reproducibility check (not recommended).",
    )
    args = parser.parse_args(argv)
    summary = run_task41(
        args.root,
        render_maps=not args.no_maps,
        verify_reproducibility=not args.skip_reproducibility,
    )
    print(json.dumps(summary, indent=2, default=_json_default))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

