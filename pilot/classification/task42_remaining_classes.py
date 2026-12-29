"""Task 42 - remaining freshwater ecosystem classes 2-6 (exploratory, unvalidated).

Advances classes 2-6 beyond the Task 41 exploratory class-1 baseline using local
candidate generation, conservative evidence gating, weak-label fitting only where
the evidence gates pass, and a conflict-handled combined exploratory assessment.

Hard rules enforced here
------------------------
* Task 41 model, labels and outputs are read-only inputs and are never modified.
* Task 41 provisional labels are never independent validation.
* No target-derived or leaking field is a predictor: candidate IDs, class codes,
  evidence/context layers (GLWD, WorldCover, RiverATLAS, observed water, GWL),
  strata, support counts and channel proximity are never features.  The feature
  frame is the frozen 13 dry predictors plus one justified terrain feature
  (``tpi_m``, a 5x5 terrain position index derived from the frozen DEM band).
  Wet-window features are excluded (sparse optical support and a different
  radar processing backend than the dry frame).
* Every new label is a weak satellite-derived candidate label, never an
  interpreted reference and never independent validation.  The independent
  validation reference count remains 0.
* Classes 2, 3 and 5 are refused a model and produce evidence-gap records.
  Class 2 never treats standing-water shape as evidence of natural origin;
  class 3 never infers engineered origin from shape; class 5 is refused because
  only 2 candidate sites pass the conservative evidence gate (<30 site target).
* Class 4 and class 6 weak one-vs-rest models are exploratory, unvalidated and
  clearly labelled provisional.
"""

from __future__ import annotations

import json
import math
import platform
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.features import shapes as raster_shapes
from scipy import ndimage
from shapely.geometry import shape as shapely_shape

from pilot.classification.features import FEATURE_COLUMNS as FROZEN_FEATURE_COLUMNS
from pilot.classification.model import (
    MIN_TRAIN_SAMPLES_PER_CLASS,
    RANDOM_SEED,
    RandomForestConfig,
    fit_random_forest,
    model_manifest,
)
from pilot.classification.samples import block_id
from pilot.classification.task41_exploratory import (
    FEATURE_COLUMNS as TASK41_FEATURES,
    Grid,
    SpatialSplit,
    _write_geotiff,
    file_record,
    load_dry_frame,
    read_json,
    sha256_file,
    write_csv,
    write_json,
)
from pilot.processing.errors import ProcessingError

TASK_ID = "PILOT-OBU-2018-TASK42"
SCHEMA_VERSION = "task42_remaining_classes_v1"
STATUS = "provisional_exploratory_unvalidated"

CLASS_NAMES: dict[int, str] = {
    1: "Rivers and streams",
    2: "Natural lakes and ponds",
    3: "Reservoirs and artificial freshwater impoundments",
    4: "Freshwater marshes",
    5: "Freshwater swamps and vegetated wetlands",
    6: "Seasonally inundated freshwater floodplains",
}

#: Frozen 13 dry predictors plus one justified terrain feature.
TERRAIN_FEATURE = "tpi_m"
FEATURES: tuple[str, ...] = tuple(TASK41_FEATURES) + (TERRAIN_FEATURE,)
FORBIDDEN_FEATURE_TOKENS: tuple[str, ...] = (
    "candidate", "label", "blind", "proposed", "target", "class", "glwd",
    "worldcover", "riveratlas", "hydroatlas", "observed", "water", "support",
    "acquisition", "bin", "channel_proximity", "stratum", "strata", "arm",
    "split", "block", "row", "col", "distance", "uncertainty", "id",
)

MAP_THRESHOLD = 0.5
MARGIN_RESOLVE = 0.20
CLASS_1_CODE = 1
BACKGROUND_CODE = 0
UNSUPPORTED_EVIDENCE_CODE = 253
AMBIGUOUS_CODE = 254
WITHHELD_CODE = 255
SUPPORTED_CODES: tuple[int, ...] = (1, 4, 6)
UNSUPPORTED_CODES: tuple[int, ...] = (2, 3, 5)
TRAINABLE_CANDIDATE_CLASSES: tuple[int, ...] = (4, 6)

# Conservative gates for weak one-vs-rest fitting (project target 30 training
# and 15 independent validation references per class; independent references
# are 0 for every class and are never substituted by weak labels).
GATES: dict[str, float | int] = {
    "min_training_pixels": int(MIN_TRAIN_SAMPLES_PER_CLASS),
    "min_holdout_pixels": 15,
    "min_training_sites": 10,
    "min_holdout_sites": 3,
    "min_training_blocks": 10,
    "min_holdout_blocks": 3,
}

RF_CONFIG = RandomForestConfig(n_estimators=300, random_state=RANDOM_SEED)

# Task 38 context rasters (frozen grid) and Task 41 inputs.
T38_GEOTIFF_DIR = Path("outputs/geotiffs/PILOT-OBU-2018-TASK38")
T39_FRAME = Path("outputs/reference/PILOT-OBU-2018-TASK39/candidate_frame.csv")
T41_MODEL = Path("outputs/models/PILOT-OBU-2018-TASK41/task41_random_forest_binary.joblib")
T41_PROB = Path("outputs/geotiffs/PILOT-OBU-2018-TASK41/task41_class1_probability_20m.tif")
T41_MAP = Path("outputs/geotiffs/PILOT-OBU-2018-TASK41/task41_supported_class1_map_20m.tif")
GWL_TILE_CANDIDATES: tuple[Path, ...] = (
    Path("data/raw/task42/GWL_FCS30_2018_E005N010.tif"),
)
AOI_BOUNDARY = Path("outputs/maps/PILOT-OBU-2018-DRY/PILOT-OBU-2018-DRY_aoi_boundary.geojson")

OUT_ROOT = Path("outputs")
GEOTIFF_DIR = OUT_ROOT / "geotiffs" / TASK_ID
TABLE_DIR = OUT_ROOT / "tables" / TASK_ID
REFERENCE_DIR = OUT_ROOT / "reference" / TASK_ID
MODEL_DIR = OUT_ROOT / "models" / TASK_ID
MAP_DIR = OUT_ROOT / "maps" / TASK_ID
GPKG_DIR = OUT_ROOT / "geopackage" / TASK_ID

SOURCE_INFO: dict[str, str] = {
    "GLWD v2": "GLWD v2 combined wetland classes, static composite (Task 38 acquired; CC BY 4.0); 20 m majority resample of native raster",
    "WorldCover 2021": "ESA WorldCover 2021 v200 10 m (Task 38 acquired; CC BY 4.0); mode resampled to 20 m",
    "observed water": "Task 38 observed-water state from frozen 2018 dry and wet Sentinel-1/Sentinel-2 windows; state 3=both, 2=wet-only, 1=dry-only, 0=neither",
    "RiverATLAS v1.0": "HydroATLAS v1.0 RiverATLAS distance grid (Task 38; CC BY 4.0); 2000-2019 attributes",
    "Copernicus GLO-30": "Copernicus GLO-30 DEM 20 m on the frozen grid (Task 38/22; ellipsoidal heights)",
    "GWL_FCS30D 2018": "GWL_FCS30D annual 30 m wetland map 2018 (Zenodo 10068479; CC BY 4.0); satellite-derived weak context only, never independent reference",
    "Task 41 baseline": "Task 41 exploratory class-1-vs-background RF (read-only); provisional labels, not independent validation",
}

EVIDENCE_DATES: dict[int, str] = {
    2: "Standing-water geometry from 2018 dry/wet observation windows and WorldCover 2021 static mode; GLWD v2 static composite. Natural-origin evidence requires LakeATLAS/GDW/authoritative record: none intersects.",
    3: "No documented dam, barrier or impoundment record intersects the AOI (GDW v1.0 barriers 0, reservoirs 0; nearest barrier ~98.7 km).",
    4: "2018 dry/wet observed-water windows (Task 38), WorldCover 2021 v200 herbaceous wetland class, GLWD v2 static composite, Copernicus GLO-30 slope.",
    5: "GLWD v2 forested wetland classes (12/14/26) and WorldCover 2021 v200 tree cover mode; observed-water windows only as diagnostic.",
    6: "2018 dry/wet observed-water windows, RiverATLAS v1.0 distance to reach (<=100 m) or GLWD riverine seasonally flooded class 12, Copernicus GLO-30 slope.",
}

EXCLUSION_REASONS: dict[str, str] = {
    "observed_water_absent_or_insufficient": "no observed wet or both-window water support (state 0/1)",
    "slope_too_steep": "slope >= 5 degrees (marsh) or >= 10 degrees (floodplain)",
    "tree_canopy": "WorldCover 2021 mode is tree cover (10), so swamp/forested-wetland context applies rather than open marsh/floodplain",
    "no_woody_canopy": "WorldCover 2021 tree cover (10) is not the majority of the component; GLWD forested-wetland evidence is not corroborated as swamp/forested wetland (components with minority tree pixels remain unresolved)",
    "uncertain_origin": (
        "standing-water geometry only; LakeATLAS intersect=0, GLWD lake/pond=0 and GDW "
        "barrier/reservoir intersect=0; natural origin is not established and a small "
        "impoundment cannot be excluded; expert review only"
    ),
    "no_documented_impoundment": (
        "no documented dam/barrier/impoundment/authoritative reservoir record intersects "
        "the AOI; engineered origin is never inferred from shape"
    ),
}
@dataclass
class Context:
    grid: Grid
    frame: Any
    glwd: np.ndarray
    worldcover: np.ndarray
    state: np.ndarray
    support: np.ndarray
    river_distance: np.ndarray
    elevation: np.ndarray
    slope: np.ndarray
    tpi: np.ndarray
    valid: np.ndarray
    feature_stack: np.ndarray
    gwl: dict[str, Any]
    input_records: list[dict[str, Any]]


def _read_grid_raster(path: Path, grid: Grid, label: str) -> np.ndarray:
    if not path.exists():
        raise ProcessingError(f"Missing Task 42 input raster: {path}")
    with rasterio.open(path) as ds:
        if (
            ds.crs.to_string() != grid.crs
            or ds.width != grid.width
            or ds.height != grid.height
            or not np.allclose(tuple(ds.transform)[:6], tuple(grid.transform)[:6])
        ):
            raise ProcessingError(f"Raster {label} does not match the frozen Task 42 grid.")
        return ds.read(1)


def _gwl_layer(root: Path, grid: Grid, valid: np.ndarray) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Load the optional AOI-aligned GWL_FCS30D 2018 tile if acquisition succeeded."""
    meta: dict[str, Any] = {
        "status": "not_acquired",
        "source": SOURCE_INFO["GWL_FCS30D 2018"],
        "note": "Optional weak context only; never an independent reference label.",
    }
    records: list[dict[str, Any]] = []
    path = next((root / p for p in GWL_TILE_CANDIDATES if (root / p).exists()), None)
    if path is None:
        return meta, records
    from rasterio.warp import Resampling, reproject

    with rasterio.open(path) as src:
        src_array = src.read(1)
        nodata = src.nodata if src.nodata is not None else 0
        aligned = np.zeros(grid.shape, dtype=np.uint8)
        reproject(
            source=src_array,
            destination=aligned,
            src_transform=src.transform,
            src_crs=src.crs,
            src_nodata=nodata,
            dst_transform=grid.transform,
            dst_crs=grid.crs,
            dst_nodata=0,
            resampling=Resampling.nearest,
        )
        src_meta = {
            "crs": src.crs.to_string(),
            "width": src.width,
            "height": src.height,
            "transform": list(src.transform)[:6],
            "dtype": str(src.dtypes[0]),
            "nodata": None if src.nodata is None else float(src.nodata),
            "tile": src.tags().get("tile", "E005N010"),
        }
    meta.update(
        {
            "status": "acquired_and_aligned",
            "path": str(path.relative_to(root)).replace("\\", "/"),
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
            "source_raster": src_meta,
            "class_counts_on_valid_grid": {
                str(int(k)): int(v)
                for k, v in zip(*np.unique(aligned[valid], return_counts=True))
            },
            "excluded_classes": [184, 185, 186, 187],
        }
    )
    records.append(file_record(root, path, role="optional_gwl_fcs30d_2018_tile"))
    return {"meta": meta, "array": aligned}, records


def load_context(root: str | Path) -> Context:
    root = Path(root)
    frame = load_dry_frame(root)
    grid = frame.grid
    base = root / T38_GEOTIFF_DIR
    glwd = _read_grid_raster(base / "glwd_v2_main_class_20m.tif", grid, "glwd_v2_main_class_20m")
    worldcover = _read_grid_raster(base / "worldcover_2021_mode_20m.tif", grid, "worldcover_2021_mode_20m")
    state = _read_grid_raster(base / "observed_water_state_20m.tif", grid, "observed_water_state_20m")
    support = _read_grid_raster(base / "observed_water_support_20m.tif", grid, "observed_water_support_20m")
    river_distance = _read_grid_raster(
        base / "riveratlas_distance_20m.tif", grid, "riveratlas_distance_20m"
    ).astype(np.float64)
    river_distance = np.where(np.isfinite(river_distance), river_distance, np.inf)
    elevation = frame.features["elevation_m"].astype(np.float64)
    slope = frame.features["slope_deg"].astype(np.float64)
    elev_filled = np.where(np.isfinite(elevation), elevation, float(np.nanmean(elevation)))
    tpi = elevation - ndimage.uniform_filter(elev_filled, size=5, mode="nearest")
    tpi = np.where(np.isfinite(elevation), tpi, np.nan)
    valid = frame.valid & np.isfinite(tpi)
    feature_stack = np.stack(
        [frame.features[name] for name in TASK41_FEATURES] + [tpi], axis=0
    ).astype(np.float64)
    gwl, gwl_records = _gwl_layer(root, grid, valid)
    inputs = list(frame.input_records)
    inputs += [
        file_record(root, base / name, role="task42_context_raster")
        for name in (
            "glwd_v2_main_class_20m.tif",
            "worldcover_2021_mode_20m.tif",
            "observed_water_state_20m.tif",
            "observed_water_support_20m.tif",
            "riveratlas_distance_20m.tif",
        )
    ]
    inputs += [
        file_record(root, root / T41_MODEL, role="task41_model_read_only"),
        file_record(root, root / T41_PROB, role="task41_probability_read_only"),
        file_record(root, root / T41_MAP, role="task41_map_read_only"),
    ]
    inputs += gwl_records
    return Context(
        grid=grid,
        frame=frame,
        glwd=glwd,
        worldcover=worldcover,
        state=state,
        support=support,
        river_distance=river_distance,
        elevation=elevation,
        slope=slope,
        tpi=tpi,
        valid=valid,
        feature_stack=feature_stack,
        gwl=gwl,
        input_records=inputs,
    )


# ---------------------------------------------------------------------------
# Candidate generation (Task 42C)
# ---------------------------------------------------------------------------

def class_evidence(ctx: Context, class_code: int) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Return (footprint, inclusion, definition) for one target class.

    The candidate-evidence layers are used ONLY to define weak candidate
    labels and register attributes; they are never model predictors.
    """
    glwd, wc, state = ctx.glwd, ctx.worldcover, ctx.state
    saline_glwd = np.isin(glwd, (2, 5, 28, 29, 30, 31, 32))  # saline/coastal - excluded inland freshwater
    saline_wc = wc == 0  # no-data in WorldCover, treated as unsupported
    saline = saline_glwd | saline_wc
    rice = glwd == 33
    built = wc == 50
    open_water = wc == 80
    tree = wc == 10
    herb = wc == 90
    wet_obs = np.isin(state, (2, 3))
    both = state == 3
    near_river = ctx.river_distance <= 100.0
    if class_code == 2:
        footprint = open_water & both & (glwd != 4) & (ctx.river_distance > 100.0) & ~saline
        inclusion = np.zeros_like(footprint)
        definition = {
            "footprint_rule": "WorldCover permanent water (80) & observed both-window water (state 3) & GLWD != large river (4) & RiverATLAS distance > 100 m & non-saline",
            "inclusion_rule": "none: natural-origin evidence required and absent (LakeATLAS intersect=0, GLWD lake/pond=0, GDW barrier/reservoir intersect=0)",
            "source_classes": "WorldCover 80 permanent water; observed water state 3; GLWD main class != 4; RiverATLAS distance",
        }
    elif class_code == 3:
        footprint = np.zeros_like(glwd, dtype=bool)
        inclusion = np.zeros_like(footprint)
        definition = {
            "footprint_rule": "documented GDW barrier/reservoir or authoritative impoundment record intersecting the AOI",
            "inclusion_rule": "none: zero GDW barriers and zero GDW reservoirs intersect; engineered origin is never inferred from shape",
            "source_classes": "Global Dam Watch v1.0 barrier/reservoir records",
        }
    elif class_code == 4:
        footprint = herb & ~saline & ~built & ~open_water & ~rice
        inclusion = footprint & wet_obs & (ctx.slope < 5.0)
        definition = {
            "footprint_rule": "WorldCover 90 herbaceous wetland & non-saline & not built-up & not open water & not GLWD rice paddy (33)",
            "inclusion_rule": "footprint & observed wet or both-window water support (state 2/3) & slope < 5 degrees; site-level majority rule",
            "source_classes": "WorldCover 90 herbaceous wetland; observed water state 2/3; GLWD main class; Copernicus GLO-30 slope",
        }
    elif class_code == 5:
        footprint = np.isin(glwd, (12, 14, 26)) & ~saline & ~built & ~open_water
        inclusion = footprint & tree
        definition = {
            "footprint_rule": "GLWD v2 forested wetland classes 12/14/26 & non-saline & not built-up & not open water",
            "inclusion_rule": "footprint & WorldCover tree cover (10) & site-level majority rule",
            "source_classes": "GLWD v2 classes 12/14/26; WorldCover 10 tree cover",
        }
    elif class_code == 6:
        floodplain_context = near_river | (glwd == 12)
        footprint = floodplain_context & wet_obs & ~saline & ~built & ~open_water & ~rice
        inclusion = footprint & ~tree & (ctx.slope < 10.0)
        definition = {
            "footprint_rule": "(RiverATLAS distance <= 100 m or GLWD 12 riverine seasonally flooded) & observed wet or both-window water support (state 2/3) & non-saline & not built-up & not open water & not GLWD rice paddy (33)",
            "inclusion_rule": "footprint & not WorldCover tree cover (10) & slope < 10 degrees; site-level majority rule",
            "source_classes": "RiverATLAS distance; GLWD 12; observed water state 2/3; WorldCover 10/80; GLWD 33; slope",
        }
    else:
        raise ProcessingError(f"Unsupported candidate class {class_code}")
    return footprint, inclusion, definition


def _dominant_reason(reasons: Sequence[str]) -> str:
    if not reasons:
        return "mixed_or_ambiguous_evidence"
    return Counter(reasons).most_common(1)[0][0]


def _component_reason(ctx: Context, class_code: int, mask: np.ndarray, included: np.ndarray) -> str:
    if class_code == 2:
        return EXCLUSION_REASONS["uncertain_origin"]
    if class_code == 3:
        return EXCLUSION_REASONS["no_documented_impoundment"]
    excluded = mask & ~included
    reasons: list[str] = []
    if class_code == 4:
        if np.any(excluded & ~np.isin(ctx.state, (2, 3))):
            reasons.append(EXCLUSION_REASONS["observed_water_absent_or_insufficient"])
        if np.any(excluded & (ctx.slope >= 5.0)):
            reasons.append(EXCLUSION_REASONS["slope_too_steep"])
    elif class_code == 5:
        if np.any(excluded & (ctx.worldcover != 10)):
            reasons.append(EXCLUSION_REASONS["no_woody_canopy"])
    elif class_code == 6:
        if np.any(excluded & (ctx.worldcover == 10)):
            reasons.append(EXCLUSION_REASONS["tree_canopy"])
        if np.any(excluded & (ctx.slope >= 10.0)):
            reasons.append(EXCLUSION_REASONS["slope_too_steep"])
    if not reasons:
        return "mixed_or_ambiguous_evidence: component majority does not meet the inclusion rule"
    # Pick the reason covering most excluded pixels.
    counts: list[tuple[int, str]] = []
    if class_code == 4:
        counts = [
            (int(np.sum(excluded & ~np.isin(ctx.state, (2, 3)))), EXCLUSION_REASONS["observed_water_absent_or_insufficient"]),
            (int(np.sum(excluded & (ctx.slope >= 5.0))), EXCLUSION_REASONS["slope_too_steep"]),
        ]
    elif class_code == 5:
        counts = [(int(np.sum(excluded & (ctx.worldcover != 10))), EXCLUSION_REASONS["no_woody_canopy"])]
    elif class_code == 6:
        counts = [
            (int(np.sum(excluded & (ctx.worldcover == 10))), EXCLUSION_REASONS["tree_canopy"]),
            (int(np.sum(excluded & (ctx.slope >= 10.0))), EXCLUSION_REASONS["slope_too_steep"]),
        ]
    counts = [c for c in counts if c[0] > 0]
    if not counts:
        return "mixed_or_ambiguous_evidence: component majority does not meet the inclusion rule"
    return max(counts, key=lambda item: item[0])[1]


CANDIDATE_FIELDS: tuple[str, ...] = (
    "candidate_id", "class_code", "class_name", "source_classes", "evidence_sources",
    "evidence_dates", "source_independence", "spatial_resolution_m", "temporal_compatibility",
    "row", "col", "x_epsg6933", "y_epsg6933", "longitude", "latitude", "spatial_block",
    "n_spatial_blocks", "split_zone", "pixels_total", "pixels_included", "pixels_valid_included",
    "inclusion_status", "exclusion_or_status_reason", "confidence", "uncertainty",
    "weak_training_eligible", "usable_for_weak_training", "usable_for_expert_review",
    "usable_for_independent_validation", "gwl_2018_class_context", "notes",
)


def generate_candidates(ctx: Context, split: SpatialSplit) -> tuple[list[dict[str, Any]], dict[int, dict[str, np.ndarray]]]:
    """Build a separately keyed candidate register for each class 2-6."""
    split.validate(ctx.grid.height)
    H, W = ctx.grid.shape
    to_wgs84 = Transformer.from_crs(ctx.grid.crs, "EPSG:4326", always_xy=True)
    rows: list[dict[str, Any]] = []
    masks: dict[int, dict[str, np.ndarray]] = {}
    gwl_arr = ctx.gwl.get("array") if isinstance(ctx.gwl, dict) else None
    gwl_status = ctx.gwl.get("meta", ctx.gwl).get("status", "not_acquired")
    for class_code in (2, 3, 4, 5, 6):
        footprint, inclusion, definition = class_evidence(ctx, class_code)
        evidence_included = inclusion & ctx.valid
        labels, n_components = ndimage.label(footprint, structure=np.ones((3, 3), dtype=int))
        site_included_mask = np.zeros((H, W), dtype=bool)
        site_mask_any = np.zeros((H, W), dtype=bool)
        zone_train = np.zeros((H, W), dtype=bool)
        zone_holdout = np.zeros((H, W), dtype=bool)
        seq = 0
        for comp in range(1, n_components + 1):
            comp_mask = labels == comp
            rr, cc = np.nonzero(comp_mask)
            total_px = int(rr.size)
            inc_px = int(np.sum(comp_mask & inclusion))
            valid_inc_px = int(np.sum(comp_mask & evidence_included))
            majority_included = (class_code in TRAINABLE_CANDIDATE_CLASSES) and (inc_px * 2 >= total_px) and (valid_inc_px > 0)
            row_f = float(rr.mean())
            col_f = float(cc.mean())
            row_i = int(round(row_f))
            col_i = int(round(col_f))
            zone = split.zone(row_i)
            cx = ctx.grid.transform.c + (col_f + 0.5) * ctx.grid.transform.a
            cy = ctx.grid.transform.f + (row_f + 0.5) * ctx.grid.transform.e
            lon, lat = to_wgs84.transform(cx, cy)
            block_ids = {(int(r) // 20, int(c) // 20) for r, c in zip(rr.tolist(), cc.tolist())}
            primary_block = block_id(row_i, col_i, block_size=20)
            if majority_included:
                seq += 1
                status = "included"
                reason = "passes class-specific weak-label evidence rule (site majority); weak satellite-derived candidate only"
                site_included_mask |= comp_mask
                if zone == "train":
                    zone_train |= comp_mask
                elif zone == "holdout":
                    zone_holdout |= comp_mask
            else:
                status = "excluded"
                reason = _component_reason(ctx, class_code, comp_mask, inclusion)
            site_mask_any |= comp_mask
            if gwl_arr is not None:
                vals = gwl_arr[comp_mask]
                vals = vals[vals > 0]
                gwl_ctx = (
                    f"{int(Counter(vals.tolist()).most_common(1)[0][0])} (dominant GWL_FCS30D 2018 code)"
                    if vals.size else "0/nodata"
                )
            else:
                gwl_ctx = "not_acquired"
            candidate_id = f"T42-C{class_code}-{comp + 1:04d}"
            rows.append(
                {
                    "candidate_id": candidate_id,
                    "class_code": class_code,
                    "class_name": CLASS_NAMES[class_code],
                    "source_classes": definition["source_classes"],
                    "evidence_sources": "; ".join(
                        SOURCE_INFO[k] for k in (
                            {"2": ("WorldCover 2021", "observed water", "RiverATLAS v1.0", "GLWD v2"),
                             "3": ("GLWD v2",),
                             "4": ("WorldCover 2021", "observed water", "GLWD v2", "Copernicus GLO-30"),
                             "5": ("GLWD v2", "WorldCover 2021", "observed water"),
                             "6": ("observed water", "RiverATLAS v1.0", "GLWD v2", "WorldCover 2021", "Copernicus GLO-30")}[str(class_code)]
                        )
                    ),
                    "evidence_dates": EVIDENCE_DATES[class_code],
                    "source_independence": "independent external satellite-derived context layers (not reference labels; weak evidence; layer errors and dates differ)",
                    "spatial_resolution_m": "20 m analysis grid (sources: WorldCover 10 m, GLWD v2/LakeATLAS/RiverATLAS/GDW/observed-water 20-30 m)",
                    "temporal_compatibility": "2018 observed-water windows vs WorldCover 2021 static vs GLWD v2 static composite; temporal mismatch acknowledged, no exact-year agreement assumed",
                    "row": row_i,
                    "col": col_i,
                    "x_epsg6933": round(cx, 3),
                    "y_epsg6933": round(cy, 3),
                    "longitude": round(lon, 7),
                    "latitude": round(lat, 7),
                    "spatial_block": primary_block,
                    "n_spatial_blocks": len(block_ids),
                    "split_zone": zone,
                    "pixels_total": total_px,
                    "pixels_included": inc_px,
                    "pixels_valid_included": valid_inc_px,
                    "inclusion_status": status,
                    "exclusion_or_status_reason": reason,
                    "confidence": "low (weak satellite-derived candidate; no independent reference)" if status == "included" else "not_applicable_excluded",
                    "uncertainty": "high: weak satellite-derived evidence, mixed source dates, no independent validation site",
                    "weak_training_eligible": bool(status == "included" and class_code in TRAINABLE_CANDIDATE_CLASSES),
                    "usable_for_weak_training": False,  # filled after model gates
                    "usable_for_expert_review": True,
                    "usable_for_independent_validation": False,
                    "gwl_2018_class_context": gwl_ctx,
                    "notes": definition["inclusion_rule"] if status == "included" else definition["footprint_rule"],
                }
            )
        masks[class_code] = {
            "footprint": footprint,
            "inclusion": evidence_included,
            "site_included": site_included_mask,
            "site_any": site_mask_any,
            "zone_train": zone_train,
            "zone_holdout": zone_holdout,
        }
    return rows, masks
def _block_count(mask: np.ndarray, block: int = 20) -> int:
    rr, cc = np.nonzero(mask)
    return len({(int(r) // block, int(c) // block) for r, c in zip(rr.tolist(), cc.tolist())})


def summarise_candidates(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for class_code in (2, 3, 4, 5, 6):
        crows = [r for r in rows if int(r["class_code"]) == class_code]
        inc = [r for r in crows if r["inclusion_status"] == "included"]
        exc = [r for r in crows if r["inclusion_status"] == "excluded"]
        zones = Counter(r["split_zone"] for r in inc)
        out.append(
            {
                "class_code": class_code,
                "class_name": CLASS_NAMES[class_code],
                "candidate_sites_total": len(crows),
                "candidate_sites_included": len(inc),
                "candidate_sites_excluded": len(exc),
                "candidate_pixels_total": int(sum(int(r["pixels_total"]) for r in crows)),
                "candidate_pixels_included": int(sum(int(r["pixels_included"]) for r in inc)),
                "included_sites_train": int(zones.get("train", 0)),
                "included_sites_buffer": int(zones.get("buffer", 0)),
                "included_sites_holdout": int(zones.get("holdout", 0)),
                "usable_for_weak_training_sites": int(sum(1 for r in inc if r["usable_for_weak_training"])),
                "usable_for_expert_review_sites": len(crows),
                "independently_verified_reference_sites": 0,
                "independent_validation_eligible_sites": 0,
                "exclusion_reasons": "; ".join(
                    f"{k}: {v}" for k, v in Counter(r["exclusion_or_status_reason"] for r in exc).most_common()
                ),
            }
        )
    return out


CANDIDATE_SUMMARY_FIELDS: tuple[str, ...] = tuple(
    summarise_candidates([{"class_code": c, "inclusion_status": "x", "split_zone": "train", "pixels_total": 0, "pixels_included": 0, "usable_for_weak_training": False, "exclusion_or_status_reason": "x"} for c in (2, 3, 4, 5, 6)])[0].keys()
)


def evaluate_class_gates(
    ctx: Context,
    rows: Sequence[Mapping[str, Any]],
    masks: Mapping[int, Mapping[str, np.ndarray]],
    split: SpatialSplit,
    class_code: int,
) -> dict[str, Any]:
    crows = [r for r in rows if int(r["class_code"]) == class_code]
    inc = [r for r in crows if r["inclusion_status"] == "included"]
    train_sites = [r for r in inc if r["split_zone"] == "train"]
    hold_sites = [r for r in inc if r["split_zone"] == "holdout"]
    m = masks[class_code]
    row_idx = np.arange(ctx.grid.height)[:, None]
    row_train = np.broadcast_to(row_idx < split.buffer_start_row, ctx.grid.shape)
    row_hold = np.broadcast_to(row_idx >= split.holdout_start_row, ctx.grid.shape)
    train_mask = m["zone_train"] & m["inclusion"] & ctx.valid & row_train
    hold_mask = m["zone_holdout"] & m["inclusion"] & ctx.valid & row_hold
    train_px = int(train_mask.sum())
    hold_px = int(hold_mask.sum())
    train_blocks = _block_count(train_mask)
    hold_blocks = _block_count(hold_mask)
    train_features_finite = bool(
        train_px > 0 and np.isfinite(ctx.feature_stack[:, train_mask]).all()
    )
    hold_features_finite = bool(
        hold_px > 0 and np.isfinite(ctx.feature_stack[:, hold_mask]).all()
    )
    checks = {
        "min_training_pixels_30": train_px >= int(GATES["min_training_pixels"]),
        "min_holdout_pixels_15": hold_px >= int(GATES["min_holdout_pixels"]),
        "min_training_sites_10": len(train_sites) >= int(GATES["min_training_sites"]),
        "min_holdout_sites_3": len(hold_sites) >= int(GATES["min_holdout_sites"]),
        "min_training_blocks_10": train_blocks >= int(GATES["min_training_blocks"]),
        "min_holdout_blocks_3": hold_blocks >= int(GATES["min_holdout_blocks"]),
        "features_finite_train": train_features_finite,
        "features_finite_holdout": hold_features_finite,
        "independent_validation_references_15_target_met": False,
    }
    fit_permitted = all(
        bool(checks[k]) for k in checks if k != "independent_validation_references_15_target_met"
    ) and class_code in TRAINABLE_CANDIDATE_CLASSES
    # Evidence-specific refusals override weak-statistical gates where relevant.
    evidence_blocker = {
        2: "no credible natural-origin evidence: LakeATLAS intersect=0, GLWD lake/pond=0, GDW barrier/reservoir intersect=0; standing-water geometry alone cannot establish a natural lake or pond",
        3: "no documented dam/barrier/impoundment/authoritative reservoir record intersects the AOI (GDW barriers 0, reservoirs 0; nearest barrier ~98.7 km); engineered origin is never inferred from shape",
        5: "woody swamp candidates are not corroborated: 10 GLWD forested-wetland components exist but 0 reach the majority WorldCover tree-cover rule (only 2 contain any tree pixels; centroid zones 1 train, 1 holdout; 7 blocks), far below the 30-site training target; ordinary forest is not equated with swamp",
        4: "",
        6: "",
    }[class_code]
    failed = [k for k, v in checks.items() if (not v) and k != "independent_validation_references_15_target_met"]
    if class_code in TRAINABLE_CANDIDATE_CLASSES:
        reason = "" if fit_permitted else "weak-label statistical gates failed: " + ", ".join(failed)
    else:
        reason = evidence_blocker
    return {
        "class_code": class_code,
        "class_name": CLASS_NAMES[class_code],
        "candidate_sites_total": len(crows),
        "included_sites_total": len(inc),
        "included_sites_train": len(train_sites),
        "included_sites_buffer": sum(1 for r in inc if r["split_zone"] == "buffer"),
        "included_sites_holdout": len(hold_sites),
        "training_pixels": train_px,
        "holdout_pixels": hold_px,
        "training_blocks": train_blocks,
        "holdout_blocks": hold_blocks,
        "features_finite_train": train_features_finite,
        "features_finite_holdout": hold_features_finite,
        "independent_validation_references": 0,
        "independent_validation_target_15_met": False,
        "fit_permitted": bool(fit_permitted),
        "decision": "fit_weak_exploratory_one_vs_rest" if fit_permitted else "refuse_fit_evidence_gap",
        "refusal_or_fit_reason": reason,
        **{f"gate_{k}": bool(v) for k, v in checks.items()},
    }


GATE_FIELDS: tuple[str, ...] = tuple(
    evaluate_class_gates(
        type(
            "C", (),
            {
                "valid": np.zeros((4, 4), bool),
                "feature_stack": np.zeros((1, 4, 4)),
                "grid": Grid(crs="EPSG:6933", transform=None, width=4, height=4),
            },
        )(),
        [], {c: {"zone_train": np.zeros((4, 4), bool), "zone_holdout": np.zeros((4, 4), bool), "inclusion": np.zeros((4, 4), bool)} for c in (2, 3, 4, 5, 6)},
        SpatialSplit(holdout_start_row=2, buffer_rows=1), 4,
    ).keys()
)


def finalise_candidate_register(
    rows: Sequence[Mapping[str, Any]], gate_rows: Sequence[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    fitted = {int(g["class_code"]) for g in gate_rows if g["fit_permitted"]}
    out: list[dict[str, Any]] = []
    for row in rows:
        r = dict(row)
        r["usable_for_weak_training"] = bool(
            r["inclusion_status"] == "included" and int(r["class_code"]) in fitted
        )
        # Independent validation is never populated from weak satellite candidates.
        r["usable_for_independent_validation"] = False
        out.append(r)
    return out


def reproduce_task41(ctx: Context, root: str | Path) -> tuple[np.ndarray, dict[str, Any]]:
    """Re-predict the frozen Task 41 baseline on the 13 dry predictors and verify it."""
    import joblib

    root = Path(root)
    artifact = joblib.load(root / T41_MODEL)
    if list(artifact["feature_names"]) != list(TASK41_FEATURES):
        raise ProcessingError("Task 41 model feature list changed; refusing to re-predict.")
    model = artifact["model"]
    rr, cc = np.nonzero(ctx.valid)
    x = ctx.frame.vector(rr, cc)
    out = np.full(ctx.grid.shape, np.nan, dtype=np.float64)
    for start in range(0, x.shape[0], 65536):
        stop = min(start + 65536, x.shape[0])
        p = model.predict_proba(x[start:stop])
        col = list(model.classes_).index(1)
        out[rr[start:stop], cc[start:stop]] = p[:, col]
    with rasterio.open(root / T41_PROB) as ds:
        stored = ds.read(1).astype(np.float64)
    with rasterio.open(root / T41_MAP) as ds:
        stored_map = ds.read(1)
    valid = ctx.valid
    diff = np.abs(out[valid] - stored[valid])
    recomputed_map = np.full(ctx.grid.shape, WITHHELD_CODE, dtype=np.uint8)
    recomputed_map[valid & (out >= 0.5)] = 1
    recomputed_map[valid & (out < 0.5)] = 0
    info = {
        "task41_model_sha256": sha256_file(root / T41_MODEL),
        "task41_probability_sha256": sha256_file(root / T41_PROB),
        "task41_map_sha256": sha256_file(root / T41_MAP),
        "feature_list_matches": list(artifact["feature_names"]) == list(TASK41_FEATURES),
        "valid_pixels": int(valid.sum()),
        "probability_max_abs_diff_vs_stored": float(diff.max()) if diff.size else None,
        "probability_exact_within_1e-6": bool(diff.size and diff.max() <= 1e-6),
        "map_codes_identical_vs_stored": bool(np.array_equal(recomputed_map, stored_map)),
        "stored_map_codes": {str(int(k)): int(v) for k, v in zip(*np.unique(stored_map, return_counts=True))},
        "note": "Read-only re-prediction check; Task 41 outputs were not modified.",
    }
    if not info["probability_exact_within_1e-6"] or not info["map_codes_identical_vs_stored"]:
        raise ProcessingError("Task 41 baseline re-prediction does not match stored Task 41 outputs.")
    return out, info


def _binary_entropy_bits(p: np.ndarray) -> np.ndarray:
    q = np.clip(p, 1e-12, 1.0 - 1e-12)
    return -(q * np.log2(q) + (1.0 - q) * np.log2(1.0 - q))


def build_weak_training_data(
    ctx: Context,
    class_code: int,
    rows: Sequence[Mapping[str, Any]],
    masks: Mapping[int, Mapping[str, np.ndarray]],
    split: SpatialSplit,
    p1: np.ndarray,
) -> dict[str, Any]:
    """Positive weak-label pixels and spatially separated background samples."""
    H, W = ctx.grid.shape
    m = masks[class_code]
    row_idx = np.arange(H)[:, None]
    row_train = np.broadcast_to(row_idx < split.buffer_start_row, (H, W))
    row_hold = np.broadcast_to(row_idx >= split.holdout_start_row, (H, W))
    pos_train = m["zone_train"] & m["inclusion"] & ctx.valid & row_train
    pos_hold = m["zone_holdout"] & m["inclusion"] & ctx.valid & row_hold
    union_any = np.zeros((H, W), dtype=bool)
    for c in (2, 3, 4, 5, 6):
        union_any |= masks[c]["footprint"]
    # One-vs-rest background: every valid pixel outside all class 2-6 candidate
    # footprints, INCLUDING Task 41 class-1 response pixels (rivers are hard
    # negatives for classes 4/6, not a protected class).  Candidate-positive
    # pixels overlapping the Task 41 class-1 response remain a mapped conflict.
    background = ctx.valid & ~union_any
    rng = np.random.default_rng(RANDOM_SEED + 1000 + class_code)
    parts: dict[str, Any] = {}
    for zone, pos_mask, zone_mask in (
        ("train", pos_train, row_train),
        ("holdout", pos_hold, row_hold),
    ):
        pr, pc = np.nonzero(pos_mask)
        n_pos = int(pr.size)
        avail = np.flatnonzero(background & zone_mask)
        n_neg = int(min(avail.size, max(2 * n_pos, 60)))
        if n_neg > 0:
            pick = np.sort(rng.choice(avail, size=n_neg, replace=False))
            nr, nc = np.unravel_index(pick, (H, W))
        else:
            nr = nc = np.array([], dtype=np.int64)
        rr = np.concatenate([pr, nr]).astype(np.int64)
        cc = np.concatenate([pc, nc]).astype(np.int64)
        xx = ctx.feature_stack[:, rr, cc].T.astype(np.float64)
        yy = np.concatenate([np.ones(n_pos, dtype=np.int64), np.zeros(n_neg, dtype=np.int64)])
        parts[zone] = {
            "rows": rr, "cols": cc, "x": xx, "y": yy,
            "n_positive": n_pos, "n_negative": n_neg,
            "positive_rows": pr, "positive_cols": pc,
            "background_available": int(avail.size),
        }
    return parts


def fit_weak_model(
    ctx: Context,
    class_code: int,
    data: Mapping[str, Any],
    root: str | Path,
) -> dict[str, Any]:
    """Fit one weak one-vs-rest exploratory model and predict the full grid."""
    import joblib
    import sklearn

    root = Path(root)
    tr = data["train"]
    ho = data["holdout"]
    model = fit_random_forest(
        tr["x"], tr["y"], feature_names=FEATURES, config=RF_CONFIG
    )
    prob = np.full(ctx.grid.shape, np.nan, dtype=np.float64)
    rr, cc = np.nonzero(ctx.valid)
    x_valid = ctx.feature_stack[:, rr, cc].T.astype(np.float64)
    col = list(model.classes_).index(1)
    for start in range(0, x_valid.shape[0], 65536):
        stop = min(start + 65536, x_valid.shape[0])
        prob[rr[start:stop], cc[start:stop]] = model.predict_proba(x_valid[start:stop])[:, col]
    uncertainty = np.full(ctx.grid.shape, np.nan, dtype=np.float64)
    uncertainty[ctx.valid] = _binary_entropy_bits(prob[ctx.valid])
    model_path = root / MODEL_DIR / f"task42_class{class_code}_random_forest_onevsrest.joblib"
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "task": f"Task 42 weak one-vs-rest class {class_code} ({CLASS_NAMES[class_code]})",
            "status": "exploratory_unvalidated_weak_satellite_labels",
            "class_code": class_code,
            "model": model,
            "feature_names": list(FEATURES),
            "classes": [int(c) for c in model.classes_],
            "map_threshold": MAP_THRESHOLD,
            "random_seed": RANDOM_SEED,
            "note": (
                "Trained on weak satellite-derived candidate pixels (positives) vs "
                "deterministic background within the train row zone; never validated "
                "against independent references; not a scientific accuracy product."
            ),
        },
        model_path,
    )
    importance = np.asarray(model.feature_importances_, dtype=np.float64)
    order = np.argsort(-importance)
    importance_rows = [
        {
            "class_code": class_code,
            "rank": rank + 1,
            "feature": FEATURES[idx],
            "impurity_importance": float(importance[idx]),
            "note": "impurity-based, uncalibrated; weak labels; not causal",
        }
        for rank, idx in enumerate(order.tolist())
    ]

    def _agreement(part: Mapping[str, Any]) -> dict[str, Any]:
        xx = part["x"]
        yy = part["y"]
        pred = np.empty(yy.shape[0], dtype=np.int64)
        for start in range(0, xx.shape[0], 65536):
            stop = min(start + 65536, xx.shape[0])
            pred[start:stop] = (model.predict_proba(xx[start:stop])[:, col] >= MAP_THRESHOLD).astype(np.int64)
        pos = yy == 1
        return {
            "positive_pixels": int(pos.sum()),
            "negative_pixels": int((~pos).sum()),
            "positive_predicted_present_at_0p5": int(np.sum(pred[pos] == 1)) if pos.any() else 0,
            "negative_predicted_absent_at_0p5": int(np.sum(pred[~pos] == 0)) if (~pos).any() else 0,
            "agreement_fraction": float(np.mean(pred == yy)) if yy.size else None,
        }

    holdout_agreement = _agreement(ho)
    resubstitution = _agreement(tr)
    return {
        "class_code": class_code,
        "class_name": CLASS_NAMES[class_code],
        "status": STATUS,
        "artifact_path": str(MODEL_DIR / model_path.name).replace("\\", "/"),
        "artifact_sha256": sha256_file(model_path),
        "artifact_bytes": model_path.stat().st_size,
        "config": RF_CONFIG.to_dict(),
        "fitted_manifest": model_manifest(model, RF_CONFIG, FEATURES),
        "feature_names": list(FEATURES),
        "probability": prob,
        "uncertainty": uncertainty,
        "training_agreement_weak": resubstitution,
        "holdout_agreement_weak": holdout_agreement,
        "holdout_role_note": "weak holdout label agreement only; NOT independent validation and NOT scientific accuracy",
        "training_counts": {
            "positive_pixels": tr["n_positive"],
            "background_pixels": tr["n_negative"],
            "background_available": tr["background_available"],
        },
        "holdout_counts": {
            "positive_pixels": ho["n_positive"],
            "background_pixels": ho["n_negative"],
            "background_available": ho["background_available"],
        },
        "feature_importance": importance_rows,
        "environment": {"sklearn": sklearn.__version__, "python": platform.python_version()},
    }
COMBINED_LEGEND: dict[int, tuple[str, tuple[float, float, float]]] = {
    0: ("Background response (no model response at p >= 0.5; not an ecosystems class; not a negative reference)", (0.93, 0.91, 0.86)),
    1: ("Class 1 Rivers and streams (Task 41 baseline, p >= 0.5; provisional)", (0.26, 0.49, 0.83)),
    4: ("Class 4 Freshwater marshes (new weak exploratory model, p >= 0.5; provisional)", (0.18, 0.65, 0.52)),
    6: ("Class 6 Seasonally inundated floodplains (new weak exploratory model, p >= 0.5; provisional)", (0.95, 0.62, 0.18)),
    253: ("Candidate evidence for unsupported classes 2/3/5 (no model fitted; unresolved)", (0.58, 0.40, 0.74)),
    254: ("Ambiguous / conflicting model responses (unresolved conflict)", (0.84, 0.25, 0.55)),
    255: ("Withheld: value-invalid or insufficient dry observation support", (0.70, 0.70, 0.70)),
}


def build_combined_assessment(
    ctx: Context,
    p1: np.ndarray,
    model_outputs: Mapping[int, Mapping[str, Any]],
    masks: Mapping[int, Mapping[str, np.ndarray]],
) -> dict[str, Any]:
    """Conflict-handled combined exploratory map from the trained models only."""
    H, W = ctx.grid.shape
    valid = ctx.valid
    prob_map: dict[int, np.ndarray] = {1: p1}
    for c, out in model_outputs.items():
        prob_map[int(c)] = out["probability"]
    available = [c for c in (1, 4, 6) if c in prob_map]
    P = np.stack([prob_map[c] for c in available], axis=-1).astype(np.float64)
    finite = np.isfinite(P)
    resp = finite & (P >= MAP_THRESHOLD)
    n_resp = resp.sum(axis=-1)
    # Top-1 and top-2 probabilities (only finite entries considered).
    P_filled = np.where(finite, P, -np.inf)
    order = np.argsort(-P_filled, axis=-1)
    top1_idx = order[..., 0]
    top2_idx = order[..., 1] if len(available) > 1 else order[..., 0]
    top1 = np.take_along_axis(P, top1_idx[..., None], axis=-1)[..., 0]
    top2 = np.take_along_axis(P, top2_idx[..., None], axis=-1)[..., 0]
    top1_cls = np.asarray(available, dtype=np.uint8)[top1_idx]
    margin = np.where(valid & (n_resp >= 2), top1 - top2, np.nan).astype(np.float32)

    unsupported_bits = np.zeros((H, W), dtype=np.uint8)
    if 2 in masks:
        unsupported_bits |= np.where(masks[2]["footprint"], np.uint8(1), np.uint8(0))
    if 3 in masks:
        unsupported_bits |= np.where(masks[3]["footprint"], np.uint8(2), np.uint8(0))
    if 5 in masks:
        unsupported_bits |= np.where(masks[5]["footprint"], np.uint8(4), np.uint8(0))

    code = np.full((H, W), WITHHELD_CODE, dtype=np.uint8)
    one = valid & (n_resp == 1)
    code[one] = BACKGROUND_CODE
    for i, c in enumerate(available):
        code[one & resp[..., i]] = c
    multi = valid & (n_resp >= 2)
    resolved = multi & (top1 - top2 >= MARGIN_RESOLVE)
    unresolved = multi & ~resolved
    code[resolved] = top1_cls[resolved]
    code[unresolved] = AMBIGUOUS_CODE
    none = valid & (n_resp == 0)
    code[none & (unsupported_bits > 0)] = UNSUPPORTED_EVIDENCE_CODE
    code[none & (unsupported_bits == 0)] = BACKGROUND_CODE

    # Conflict cross-tab: which classes responded together.
    conflict_rows: list[dict[str, Any]] = []
    combo = np.zeros((H, W), dtype=np.uint8)
    for i in range(len(available)):
        combo |= np.where(resp[..., i], np.uint8(1 << i), np.uint8(0))
    if multi.any():
        for bits, count in zip(*np.unique(combo[multi], return_counts=True)):
            classes = [available[i] for i in range(len(available)) if int(bits) & (1 << i)]
            sel = multi & (combo == bits)
            conflict_rows.append(
                {
                    "responding_classes": "+".join(str(c) for c in classes),
                    "pixels": int(count),
                    "resolved_by_margin_pixels": int(np.sum(sel & resolved)),
                    "unresolved_ambiguous_pixels": int(np.sum(sel & unresolved)),
                    "margin_rule": f"top1-top2 >= {MARGIN_RESOLVE} resolves to the top class; otherwise code {AMBIGUOUS_CODE}",
                    "note": "independent one-vs-rest responses conflict; not simply stacked",
                }
            )
    if not conflict_rows:
        conflict_rows.append(
            {
                "responding_classes": "none",
                "pixels": 0,
                "resolved_by_margin_pixels": 0,
                "unresolved_ambiguous_pixels": 0,
                "margin_rule": f"top1-top2 >= {MARGIN_RESOLVE} resolves to the top class; otherwise code {AMBIGUOUS_CODE}",
                "note": "no multi-class conflicts in this run",
            }
        )
    conflict_rows.sort(key=lambda r: (-int(r["pixels"]), str(r["responding_classes"])))
    return {
        "map": code,
        "margin": margin,
        "unsupported_bits": unsupported_bits,
        "conflict_rows": conflict_rows,
        "prob_map": prob_map,
        "available_classes": available,
        "stats": {
            "pixels": {str(int(k)): int(v) for k, v in zip(*np.unique(code, return_counts=True))},
            "multi_response_pixels": int(multi.sum()),
            "resolved_by_margin_pixels": int(resolved.sum()),
            "unresolved_ambiguous_pixels": int(unresolved.sum()),
            "unsupported_evidence_code_pixels": int((code == UNSUPPORTED_EVIDENCE_CODE).sum()),
            "margin_rule": MARGIN_RESOLVE,
            "threshold": MAP_THRESHOLD,
        },
    }


def build_class_area_summary(map_arr: np.ndarray, grid: Grid) -> list[dict[str, Any]]:
    valid_support = int(np.sum(map_arr != WITHHELD_CODE))
    total = int(map_arr.size)
    px_area = grid.pixel_area_m2
    rows: list[dict[str, Any]] = []
    for code, (label, _colour) in COMBINED_LEGEND.items():
        n = int(np.sum(map_arr == code))
        rows.append(
            {
                "layer": "combined_exploratory_map",
                "code": code,
                "label": label,
                "pixels": n,
                "area_m2": n * px_area,
                "area_km2": round(n * px_area / 1e6, 6),
                "fraction_of_grid": round(n / total, 6),
                "fraction_of_valid_support": round(n / valid_support, 6) if valid_support else "",
                "is_obu_class_role": code in (1, 4, 6),
                "exploratory_note": (
                    "provisional exploratory class response, unvalidated; code 0 is background only"
                    if code in (1, 4, 6) else
                    "background is not an ecosystem class and not a negative reference" if code == 0 else
                    "explicit non-class code; see legend"
                ),
            }
        )
    return rows


def build_class_probability_summary(
    combined: Mapping[str, Any], model_outputs: Mapping[int, Mapping[str, Any]], grid: Grid
) -> list[dict[str, Any]]:
    px_area = grid.pixel_area_m2
    map_arr = combined["map"]
    rows: list[dict[str, Any]] = []
    for c in (1, 2, 3, 4, 5, 6):
        if c in combined["prob_map"]:
            p = combined["prob_map"][c]
            finite = np.isfinite(p)
            vals = p[finite]
            unc = None
            if c == 1:
                unc = np.full(grid.shape, np.nan, dtype=np.float64)
                unc[finite] = _binary_entropy_bits(vals)
            else:
                unc = model_outputs[c]["uncertainty"]
            uvals = unc[np.isfinite(unc)]
            mapped = int(np.sum(map_arr == c))
            row = {
                "class_code": c,
                "class_name": CLASS_NAMES[c],
                "model_status": "fitted_weak_exploratory_unvalidated" if c != 1 else "task41_baseline_read_only_unvalidated",
                "mapped_pixels": mapped,
                "mapped_area_km2": round(mapped * px_area / 1e6, 6),
                "valid_probability_pixels": int(vals.size),
                "mean_probability": round(float(vals.mean()), 6),
                "median_probability": round(float(np.median(vals)), 6),
                "p10_probability": round(float(np.percentile(vals, 10)), 6),
                "p90_probability": round(float(np.percentile(vals, 90)), 6),
                "mean_uncertainty_bits": round(float(uvals.mean()), 6),
                "pixels_p_ge_0.5": int(np.sum(vals >= 0.5)),
                "pixels_p_ge_0.6": int(np.sum(vals >= 0.6)),
                "pixels_p_ge_0.7": int(np.sum(vals >= 0.7)),
                "pixels_p_ge_0.8": int(np.sum(vals >= 0.8)),
                "pixels_p_ge_0.9": int(np.sum(vals >= 0.9)),
                "note": (
                    "Task 41 baseline re-predicted read-only; provisional labels, weak and unvalidated"
                    if c == 1 else
                    "weak-label exploratory one-vs-rest RF; holdout agreement is provisional only, not independent validation"
                ),
            }
        else:
            row = {
                "class_code": c, "class_name": CLASS_NAMES[c],
                "model_status": "not_fitted_evidence_gap", "mapped_pixels": 0,
                "mapped_area_km2": 0.0, "valid_probability_pixels": 0,
                "mean_probability": "", "median_probability": "", "p10_probability": "",
                "p90_probability": "", "mean_uncertainty_bits": "",
                "pixels_p_ge_0.5": 0, "pixels_p_ge_0.6": 0, "pixels_p_ge_0.7": 0,
                "pixels_p_ge_0.8": 0, "pixels_p_ge_0.9": 0,
                "note": "refused: insufficient defensible evidence; probability/uncertainty bands are NaN",
            }
        rows.append(row)
    return rows


PROBABILITY_SUMMARY_FIELDS: tuple[str, ...] = (
    "class_code", "class_name", "model_status", "mapped_pixels", "mapped_area_km2",
    "valid_probability_pixels", "mean_probability", "median_probability", "p10_probability",
    "p90_probability", "mean_uncertainty_bits", "pixels_p_ge_0.5", "pixels_p_ge_0.6",
    "pixels_p_ge_0.7", "pixels_p_ge_0.8", "pixels_p_ge_0.9", "note",
)
AREA_FIELDS: tuple[str, ...] = (
    "layer", "code", "label", "pixels", "area_m2", "area_km2", "fraction_of_grid",
    "fraction_of_valid_support", "is_obu_class_role", "exploratory_note",
)
CONFLICT_FIELDS: tuple[str, ...] = (
    "responding_classes", "pixels", "resolved_by_margin_pixels", "unresolved_ambiguous_pixels",
    "margin_rule", "note",
)
HOLDOUT_FIELDS: tuple[str, ...] = (
    "class_code", "partition", "positive_pixels", "negative_pixels",
    "positive_predicted_present_at_0p5", "negative_predicted_absent_at_0p5",
    "agreement_fraction", "role_note",
)
IMPORTANCE_FIELDS: tuple[str, ...] = (
    "class_code", "rank", "feature", "impurity_importance", "note",
)
SPLIT_FIELDS: tuple[str, ...] = (
    "class_code", "zone", "sites", "pixels", "spatial_blocks", "note",
)
WEAK_LABEL_FIELDS: tuple[str, ...] = (
    "class_code", "sample_id", "row", "col", "spatial_block", "split_zone",
    "weak_label", "label_origin", "independent_validation_eligible",
)
def _write_stack_geotiff(
    path: Path,
    arrays: Sequence[np.ndarray],
    *,
    grid: Grid,
    nodata: float | int,
    band_names: Sequence[str],
    tags: Mapping[str, str],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    dtype = "float32" if isinstance(nodata, float) else "uint8"
    profile = {
        "driver": "GTiff", "width": grid.width, "height": grid.height,
        "count": len(arrays), "dtype": dtype, "crs": grid.crs,
        "transform": grid.transform, "nodata": nodata, "compress": "deflate",
    }
    with rasterio.open(path, "w", **profile) as dst:
        for i, arr in enumerate(arrays, start=1):
            dst.write(np.asarray(arr, dtype=dtype), i)
            dst.set_band_description(i, band_names[i - 1])
        dst.update_tags(**{str(k): str(v) for k, v in tags.items()})


def write_geopackage(
    root: Path,
    rows: Sequence[Mapping[str, Any]],
    combined: Mapping[str, Any],
    ctx: Context,
) -> Path:
    import geopandas as gpd
    import pandas as pd
    from shapely.geometry import Point

    path = root / GPKG_DIR / f"{TASK_ID}_exploratory.gpkg"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    keep = [
        "candidate_id", "class_code", "class_name", "source_classes", "evidence_dates",
        "inclusion_status", "exclusion_or_status_reason", "split_zone", "spatial_block",
        "pixels_total", "pixels_included", "confidence", "usable_for_weak_training",
        "usable_for_expert_review", "usable_for_independent_validation",
    ]
    df = pd.DataFrame([{k: r[k] for k in keep} for r in rows])
    gdf = gpd.GeoDataFrame(
        df,
        geometry=[Point(float(r["x_epsg6933"]), float(r["y_epsg6933"])) for r in rows],
        crs="EPSG:6933",
    )
    gdf.to_file(path, layer="candidates_all_classes", driver="GPKG", engine="pyogrio")
    # Combined map polygons dissolved by code.
    map_arr = combined["map"]
    geoms: dict[int, list[Any]] = {}
    for geom, value in raster_shapes(map_arr.astype(np.int32), mask=np.ones(map_arr.shape, bool), transform=ctx.grid.transform):
        geoms.setdefault(int(value), []).append(shapely_shape(geom))
    from shapely.ops import unary_union

    poly_rows = []
    for code, parts in sorted(geoms.items()):
        u = unary_union(parts)
        poly_rows.append(
            {
                "code": int(code), "label": COMBINED_LEGEND[int(code)][0],
                "pixels": int(np.sum(map_arr == code)),
                "area_km2": round(int(np.sum(map_arr == code)) * ctx.grid.pixel_area_m2 / 1e6, 6),
                "geometry": u,
            }
        )
    gpd.GeoDataFrame(poly_rows, geometry="geometry", crs="EPSG:6933").to_file(
        path, layer="combined_map_polygons", driver="GPKG", engine="pyogrio", append=True
    )
    # Ambiguous/conflict polygons (code 254).
    conflict_parts = geoms.get(AMBIGUOUS_CODE, [])
    if conflict_parts:
        conflict_gdf = gpd.GeoDataFrame(
            [{"code": AMBIGUOUS_CODE, "label": COMBINED_LEGEND[AMBIGUOUS_CODE][0], "geometry": unary_union(conflict_parts)}],
            geometry="geometry", crs="EPSG:6933",
        )
    else:
        conflict_gdf = gpd.GeoDataFrame(
            [{"code": AMBIGUOUS_CODE, "label": "no ambiguous pixels", "geometry": Point(0, 0)}],
            geometry="geometry", crs="EPSG:6933",
        )
    conflict_gdf.to_file(path, layer="ambiguous_conflict_polygons", driver="GPKG", engine="pyogrio", append=True)
    # Unsupported-class candidate-evidence polygons.
    bits = combined["unsupported_bits"]
    unsupported_parts: dict[int, list[Any]] = {}
    for geom, value in raster_shapes(bits.astype(np.int32), mask=bits > 0, transform=ctx.grid.transform):
        unsupported_parts.setdefault(int(value), []).append(shapely_shape(geom))
    bit_labels = {1: "class 2 standing-water candidate evidence (origin uncertain)", 2: "class 3 impoundment record (none)", 4: "class 5 forested-wetland candidate evidence (insufficient sites)", 5: "class 2 + class 5 evidence overlap", 3: "class 2 + class 3", 6: "class 5 + class 3", 7: "class 2 + class 3 + class 5"}
    if unsupported_parts:
        ugdf = gpd.GeoDataFrame(
            [{"bitmask": b, "label": bit_labels.get(b, str(b)), "geometry": unary_union(parts)} for b, parts in sorted(unsupported_parts.items())],
            geometry="geometry", crs="EPSG:6933",
        )
    else:
        ugdf = gpd.GeoDataFrame(
            [{"bitmask": 0, "label": "none", "geometry": Point(0, 0)}],
            geometry="geometry", crs="EPSG:6933",
        )
    ugdf.to_file(path, layer="unsupported_candidate_evidence_polygons", driver="GPKG", engine="pyogrio", append=True)
    return path


def render_maps(
    root: Path,
    ctx: Context,
    combined: Mapping[str, Any],
    model_outputs: Mapping[int, Mapping[str, Any]],
) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import BoundaryNorm, ListedColormap
    from matplotlib.patches import Patch

    map_dir = root / MAP_DIR
    map_dir.mkdir(parents=True, exist_ok=True)
    H, W = ctx.grid.shape
    t = ctx.grid.transform
    extent = (t.c, t.c + t.a * W, t.f + t.e * H, t.f)
    aoi_geoms = []
    aoi_path = root / AOI_BOUNDARY
    if aoi_path.exists():
        gj = json.loads(aoi_path.read_text(encoding="utf-8"))
        feats = gj.get("features", [gj])
        for feat in feats:
            geom = feat.get("geometry", feat)
            if geom and geom.get("type") in ("Polygon", "MultiPolygon"):
                aoi_geoms.append(shapely_shape(geom))
    written: list[Path] = []

    def _decorate(ax, title: str, subtitle: str):
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.text(0.5, 1.005, subtitle, transform=ax.transAxes, ha="center", va="bottom", fontsize=7.5, color="#8b0000")
        for g in aoi_geoms:
            polys = list(g.geoms) if g.geom_type == "MultiPolygon" else [g]
            for poly in polys:
                x, y = poly.exterior.xy
                ax.plot(x, y, color="black", lw=0.7)
        ax.set_xlim(extent[0], extent[1])
        ax.set_ylim(extent[2], extent[3])
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.annotate("N", xy=(0.95, 0.96), xytext=(0.95, 0.86), xycoords="axes fraction",
                    ha="center", va="center", fontsize=9, fontweight="bold",
                    arrowprops=dict(facecolor="black", width=2.0, headwidth=7, headlength=8))
        x0 = extent[0] + (extent[1] - extent[0]) * 0.05
        y0 = extent[2] + (extent[3] - extent[2]) * 0.055
        ax.plot([x0, x0 + 5000.0], [y0, y0], color="black", lw=3.0, solid_capstyle="butt")
        ax.text(x0 + 2500.0, y0 + (extent[3] - extent[2]) * 0.012, "5 km", ha="center", va="bottom", fontsize=8)

    def _save(fig, stem: str):
        for ext in ("png", "pdf"):
            p = map_dir / f"{stem}.{ext}"
            fig.savefig(p, dpi=200, bbox_inches="tight")
            written.append(p)

    # 1. Combined exploratory map.
    codes = [0, 1, 4, 6, 253, 254, 255]
    colours = [COMBINED_LEGEND[c][1] for c in codes]
    index = {c: i for i, c in enumerate(codes)}
    arr_idx = np.full((H, W), np.nan)
    for c, i in index.items():
        arr_idx[combined["map"] == c] = i
    fig, ax = plt.subplots(figsize=(8.2, 9.8))
    cmap = ListedColormap(colours)
    cmap.set_bad((1, 1, 1, 0))
    ax.imshow(np.ma.masked_invalid(arr_idx), extent=extent, cmap=cmap, vmin=-0.5,
              vmax=len(codes) - 0.5, interpolation="nearest", origin="upper")
    _decorate(ax, "Task 42 combined exploratory freshwater ecosystem assessment (OBU 2018)",
              "PROVISIONAL — EXPLORATORY / UNVALIDATED. Classes 1 (Task 41 baseline), 4 and 6 (weak-label RF); classes 2, 3 and 5 unsupported (no model).")
    handles = [Patch(facecolor=COMBINED_LEGEND[c][1], edgecolor="#333333", label=f"{c}: {COMBINED_LEGEND[c][0]}") for c in codes]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.015), fontsize=6.6, frameon=True, ncol=1)
    _save(fig, "task42_combined_exploratory_map")
    plt.close(fig)

    # 2/3. Probability maps for newly fitted classes 4 and 6.
    for c in (4, 6):
        if c not in combined["prob_map"]:
            continue
        fig, ax = plt.subplots(figsize=(8.2, 9.8))
        p = np.ma.masked_invalid(combined["prob_map"][c])
        im = ax.imshow(p, extent=extent, cmap="viridis", vmin=0.0, vmax=1.0, interpolation="nearest", origin="upper")
        _decorate(ax, f"Task 42 class {c} {CLASS_NAMES[c]} — weak exploratory probability",
                  "PROVISIONAL — EXPLORATORY / UNVALIDATED weak satellite-derived labels; not independent validation; p >= 0.5 response threshold; NaN outside valid support.")
        cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02)
        cb.set_label("Uncalibrated RF probability (weak labels; exploratory only)", fontsize=8)
        _save(fig, f"task42_class{c}_probability_map")
        plt.close(fig)

    # 4. Unsupported classes 2/3/5 candidate evidence.
    bits = combined["unsupported_bits"]
    ev_idx = np.full((H, W), 0, dtype=np.float64)
    ev_idx[(bits & 1) > 0] = 1
    ev_idx[(bits & 4) > 0] = 2
    ev_idx[((bits & 1) > 0) & ((bits & 4) > 0)] = 3
    fig, ax = plt.subplots(figsize=(8.2, 9.8))
    ev_colours = [(0.93, 0.91, 0.86), (0.58, 0.40, 0.74), (0.18, 0.52, 0.32), (0.30, 0.30, 0.30)]
    ax.imshow(ev_idx, extent=extent, cmap=ListedColormap(ev_colours), vmin=-0.5, vmax=3.5, interpolation="nearest", origin="upper")
    _decorate(ax, "Task 42 unsupported classes 2, 3 and 5 — candidate evidence only (NO MODEL FITTED)",
              "PROVISIONAL — EXPLORATORY / UNVALIDATED. Class 2 standing-water geometry lacks natural-origin evidence; class 3 has no documented barrier; class 5 has only 2 sites (below gate).")
    handles = [
        Patch(facecolor=ev_colours[0], edgecolor="#333333", label="No unsupported-class candidate evidence"),
        Patch(facecolor=ev_colours[1], edgecolor="#333333", label="Class 2 standing-water geometry candidate (natural origin NOT established; expert review only)"),
        Patch(facecolor=ev_colours[2], edgecolor="#333333", label="Class 5 forested-wetland footprint (insufficient corroborated sites; expert review only)"),
        Patch(facecolor=ev_colours[3], edgecolor="#333333", label="Class 2 + class 5 candidate evidence overlap"),
    ]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.015), fontsize=6.8, frameon=True)
    _save(fig, "task42_unsupported_candidate_evidence")
    plt.close(fig)
    return written
def _model_provenance_record(out: Mapping[str, Any]) -> dict[str, Any]:
    keys = (
        "class_code", "class_name", "status", "artifact_path", "artifact_sha256",
        "artifact_bytes", "config", "fitted_manifest", "feature_names",
        "training_agreement_weak", "holdout_agreement_weak", "holdout_role_note",
        "training_counts", "holdout_counts", "feature_importance", "environment",
    )
    return {k: out[k] for k in keys}


def run_task42(
    root: str | Path = ".",
    *,
    write: bool = True,
    render: bool = True,
    geopackage: bool = True,
) -> dict[str, Any]:
    root = Path(root).resolve()
    for d in (GEOTIFF_DIR, TABLE_DIR, REFERENCE_DIR, MODEL_DIR, MAP_DIR, GPKG_DIR):
        (root / d).mkdir(parents=True, exist_ok=True)
    ctx = load_context(root)
    split = SpatialSplit()
    split.validate(ctx.grid.height)
    rows, masks = generate_candidates(ctx, split)
    gate_rows = [evaluate_class_gates(ctx, rows, masks, split, c) for c in (2, 3, 4, 5, 6)]
    fitted_classes = tuple(int(g["class_code"]) for g in gate_rows if g["fit_permitted"])
    rows = finalise_candidate_register(rows, gate_rows)
    p1, t41_info = reproduce_task41(ctx, root)

    model_outputs: dict[int, dict[str, Any]] = {}
    weak_labels: dict[int, dict[str, Any]] = {}
    for gate in gate_rows:
        c = int(gate["class_code"])
        if not gate["fit_permitted"]:
            continue
        data = build_weak_training_data(ctx, c, rows, masks, split, p1)
        fit = fit_weak_model(ctx, c, data, root)
        model_outputs[c] = fit
        weak_labels[c] = data

    combined = build_combined_assessment(ctx, p1, model_outputs, masks)
    area_rows = build_class_area_summary(combined["map"], ctx.grid)
    prob_rows = build_class_probability_summary(combined, model_outputs, ctx.grid)
    cand_summary = summarise_candidates(rows)
    split_rows: list[dict[str, Any]] = []
    for c in (2, 3, 4, 5, 6):
        inc_rows = [r for r in rows if int(r["class_code"]) == c and r["inclusion_status"] == "included"]
        buf_px = masks[c]["site_included"] & masks[c]["inclusion"] & ctx.valid & ~masks[c]["zone_train"] & ~masks[c]["zone_holdout"]
        for zone in ("train", "buffer", "holdout"):
            if zone == "train":
                zm = masks[c]["zone_train"] & masks[c]["inclusion"] & ctx.valid
            elif zone == "holdout":
                zm = masks[c]["zone_holdout"] & masks[c]["inclusion"] & ctx.valid
            else:
                zm = buf_px
            split_rows.append(
                {
                    "class_code": c, "zone": zone,
                    "sites": sum(1 for r in inc_rows if r["split_zone"] == zone),
                    "pixels": int(zm.sum()), "spatial_blocks": _block_count(zm),
                    "note": "a priori row bands: train rows <411, buffer 411-430, holdout rows >=431; buffer never trained or evaluated",
                }
            )
    holdout_rows: list[dict[str, Any]] = []
    importance_rows: list[dict[str, Any]] = []
    for c, out in model_outputs.items():
        for part_name, part_key, note in (
            ("train_resubstitution", "training_agreement_weak", "resubstitution on weak training labels only; NOT accuracy or validation"),
            ("holdout_weak_agreement", "holdout_agreement_weak", "weak holdout label agreement only; NOT independent validation and NOT scientific accuracy"),
        ):
            rec = out[part_key]
            holdout_rows.append({"class_code": c, "partition": part_name, **rec, "role_note": note})
        importance_rows.extend(out["feature_importance"])

    if not write:
        return {
            "rows": rows, "gates": gate_rows, "combined": combined,
            "model_outputs": model_outputs, "t41_info": t41_info, "ctx": ctx,
            "masks": masks, "weak_labels": weak_labels,
        }

    geotiff_records: list[dict[str, Any]] = []
    tags = {"task": TASK_ID, "status": STATUS, "note": "Provisional exploratory product; NOT validated; independent validation references = 0"}

    def _gt(path: Path, arrays, nodata, names):
        _write_stack_geotiff(path, arrays, grid=ctx.grid, nodata=nodata, band_names=names, tags=tags)

    # Raster outputs.
    map_path = root / GEOTIFF_DIR / "task42_combined_exploratory_map_20m.tif"
    _write_geotiff(
        map_path, combined["map"], grid=ctx.grid, dtype="uint8", nodata=WITHHELD_CODE,
        band_name="combined_exploratory_code",
        tags={**tags, "legend": json.dumps({str(k): v[0] for k, v in COMBINED_LEGEND.items()})},
    )
    prob_stack = []
    unc_stack = []
    for c in (1, 2, 3, 4, 5, 6):
        if c in combined["prob_map"]:
            prob_stack.append(np.asarray(combined["prob_map"][c], dtype=np.float32))
            if c == 1:
                u = np.full(ctx.grid.shape, np.nan, dtype=np.float32)
                mask = np.isfinite(combined["prob_map"][c])
                u[mask] = _binary_entropy_bits(np.asarray(combined["prob_map"][c])[mask])
                unc_stack.append(u)
            else:
                unc_stack.append(np.asarray(model_outputs[c]["uncertainty"], dtype=np.float32))
        else:
            prob_stack.append(np.full(ctx.grid.shape, np.nan, dtype=np.float32))
            unc_stack.append(np.full(ctx.grid.shape, np.nan, dtype=np.float32))
    _gt(root / GEOTIFF_DIR / "task42_probability_6class_20m.tif", prob_stack, float("nan"),
        [f"class_{c}_probability" for c in range(1, 7)])
    _gt(root / GEOTIFF_DIR / "task42_uncertainty_6class_20m.tif", unc_stack, float("nan"),
        [f"class_{c}_binary_entropy_bits" for c in range(1, 7)])
    _write_geotiff(
        root / GEOTIFF_DIR / "task42_combined_probability_margin_20m.tif", combined["margin"],
        grid=ctx.grid, dtype="float32", nodata=float("nan"), band_name="top1_minus_top2_probability_margin",
        tags={**tags, "note": "Defined only where >=2 trained models respond at p>=0.5; NaN otherwise  [margin rule top1-top2 >= 0.20 resolves]"},
    )
    _write_geotiff(
        root / GEOTIFF_DIR / "task42_observation_support_20m.tif", ctx.support.astype(np.uint8),
        grid=ctx.grid, dtype="uint8", nodata=0, band_name="observed_water_support_category_task38",
        tags={**tags, "note": "Task 38 observed-water support category copied as observation-support context; never a predictor"},
    )
    _write_geotiff(
        root / GEOTIFF_DIR / "task42_unsupported_candidate_mask_20m.tif", combined["unsupported_bits"],
        grid=ctx.grid, dtype="uint8", nodata=0, band_name="unsupported_class_candidate_bitmask",
        tags={**tags, "bitmask": "1=class2 standing-water candidate; 2=class3 impoundment record (none); 4=class5 forested-wetland candidate"},
    )

    # Tables and reference registers.
    write_csv(root / TABLE_DIR / "task42_candidates_all_classes.csv", rows, CANDIDATE_FIELDS)
    write_csv(root / TABLE_DIR / "task42_candidate_counts.csv", cand_summary, CANDIDATE_SUMMARY_FIELDS)
    write_csv(root / TABLE_DIR / "task42_class_gates.csv", gate_rows, GATE_FIELDS)
    write_csv(root / TABLE_DIR / "task42_combined_class_area_summary.csv", area_rows, AREA_FIELDS)
    write_csv(root / TABLE_DIR / "task42_class_probability_summary.csv", prob_rows, PROBABILITY_SUMMARY_FIELDS)
    write_csv(root / TABLE_DIR / "task42_conflict_summary.csv", combined["conflict_rows"], CONFLICT_FIELDS)
    write_csv(root / TABLE_DIR / "task42_holdout_weak_agreement.csv", holdout_rows, HOLDOUT_FIELDS)
    write_csv(root / TABLE_DIR / "task42_feature_importance.csv", importance_rows, IMPORTANCE_FIELDS)
    write_csv(root / TABLE_DIR / "task42_spatial_split_summary.csv", split_rows, SPLIT_FIELDS)
    repro_rows = [{"field": k, "value": json.dumps(v) if isinstance(v, (dict, list, bool)) or v is None else v} for k, v in t41_info.items()]
    write_csv(root / TABLE_DIR / "task42_task41_reproduction_check.csv", repro_rows, ("field", "value"))
    for c in (2, 3, 4, 5, 6):
        write_csv(
            root / REFERENCE_DIR / f"task42_candidates_class_{c}.csv",
            [r for r in rows if int(r["class_code"]) == c], CANDIDATE_FIELDS,
        )
    for c, data in weak_labels.items():
        lab_rows: list[dict[str, Any]] = []
        for zone in ("train", "holdout"):
            part = data[zone]
            for i, (r, col_, y) in enumerate(zip(part["rows"].tolist(), part["cols"].tolist(), part["y"].tolist())):
                lab_rows.append(
                    {
                        "class_code": c,
                        "sample_id": f"T42-L{c}-{zone.upper()}-{i + 1:05d}",
                        "row": int(r), "col": int(col_),
                        "spatial_block": block_id(int(r), int(col_), block_size=20),
                        "split_zone": zone,
                        "weak_label": int(y),
                        "label_origin": (
                            "weak satellite-derived candidate pixel (not interpreted reference)"
                            if int(y) == 1 else
                            "deterministic background sample (outside candidate footprints and Task 41 class-1 response; not a negative reference)"
                        ),
                        "independent_validation_eligible": False,
                    }
                )
        write_csv(root / REFERENCE_DIR / f"task42_weak_training_labels_class_{c}.csv", lab_rows, WEAK_LABEL_FIELDS)

    evidence_gaps = {
        "schema_version": "task42_evidence_gaps_v1",
        "task": TASK_ID,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "independent_validation_references_accepted": 0,
        "statement": "No class has independent accepted reference labels or independent validation sites. Weak satellite-derived candidates are not independent validation.",
        "gwl_fcs30d_acquisition": ctx.gwl["meta"] if "meta" in ctx.gwl else ctx.gwl,
        "gaps": [
            {
                "class_code": int(g["class_code"]),
                "class_name": g["class_name"],
                "decision": g["decision"],
                "blocker": g["refusal_or_fit_reason"],
                "candidate_sites_total": g["candidate_sites_total"],
                "included_sites": g["included_sites_total"],
                "training_pixels_if_forced": g["training_pixels"],
                "holdout_pixels_if_forced": g["holdout_pixels"],
                "independent_validation_references": 0,
                "evidence_layers_inspected": ["GLWD v2", "WorldCover 2021 v200", "Task 38 observed water", "RiverATLAS v1.0", "LakeATLAS v1.0", "Global Dam Watch v1.0", "Copernicus GLO-30 DEM", "GWL_FCS30D 2018 (optional; see acquisition status)"],
                "what_would_be_needed": [
                    "independent accepted reference labels or authoritative class-specific inventory records",
                    "for class 2: natural-origin evidence (authoritative lake/pond inventory, basin/geomorphic evidence) and exclusion of small impoundments",
                    "for class 3: documented dam/barrier/impoundment record or authoritative reservoir inventory",
                    "for class 5: corroborated woody-canopy-over-hydric-soil evidence with enough spatially distinct sites (>=30 training site target and >=15 independent validation references)",
                ],
            }
            for g in gate_rows if not g["fit_permitted"]
        ],
    }
    write_json(root / REFERENCE_DIR / "task42_evidence_gaps.json", evidence_gaps)

    # Provenance record.
    provenance = {
        "schema_version": SCHEMA_VERSION,
        "task": "Task 42 - remaining freshwater ecosystem classes 2-6 (exploratory, unvalidated)",
        "status": STATUS,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scope_statement": (
            "Task 41 exploratory class-1 baseline preserved read-only. Classes 2-6 advanced via local "
            "candidate generation and conservative evidence gates. Weak one-vs-rest RF fitted only for "
            "classes 4 and 6; classes 2, 3 and 5 refused with evidence-gap records. Combined map is "
            "provisional, exploratory and unvalidated; no independent validation exists."
        ),
        "independent_validation": {
            "accepted_reference_labels": 0,
            "independent_validation_sites": 0,
            "weak_satellite_candidates_treated_as_validation": False,
            "statement": "No weak label, provisional Task 41 label or satellite-derived candidate is independent validation.",
        },
        "acquisition": ctx.gwl["meta"] if "meta" in ctx.gwl else ctx.gwl,
        "inputs": ctx.input_records,
        "grid": ctx.grid.describe(),
        "feature_frame": {
            "predictors": list(FEATURES),
            "count": len(FEATURES),
            "frozen_task41_predictors": list(TASK41_FEATURES),
            "added_terrain_feature": TERRAIN_FEATURE,
            "terrain_feature_definition": "elevation_m minus 5x5 pixel local mean of elevation_m (Copernicus GLO-30 band 12); terrain position only",
            "excluded_from_predictors": {
                "channel_proximity_m": "frozen stack band 13; target-leaking engineering diagnostic",
                "GLWD/WorldCover/RiverATLAS/observed-water/support/GWL": "candidate-defining evidence or validity context; never predictors",
                "candidate/class/stratum/ID/split fields": "identifiers or label-derived fields",
                "wet-window S1/S2": "wet S2 only ~22% finite coverage with invalid stored indices; wet S1 processed with a different backend (openEO gamma0-terrain) than dry S1 (local sarsen 0.9.6); excluded to avoid cross-backend mixing",
            },
            "forbidden_tokens": list(FORBIDDEN_FEATURE_TOKENS),
            "leakage_check_passed": all(
                not any(tok in name.lower() for tok in FORBIDDEN_FEATURE_TOKENS) for name in FEATURES
            ),
        },
        "candidate_methods": {
            str(c): class_evidence(ctx, c)[2] for c in (2, 3, 4, 5, 6)
        },
        "gates": gate_rows,
        "fitted_classes": list(fitted_classes),
        "refused_classes": [int(g["class_code"]) for g in gate_rows if not g["fit_permitted"]],
        "models": {str(c): _model_provenance_record(out) for c, out in model_outputs.items()},
        "task41_baseline_reproduction": t41_info,
        "combined_map": {
            "legend": {str(k): {"label": v[0], "rgb": list(v[1])} for k, v in COMBINED_LEGEND.items()},
            "threshold": MAP_THRESHOLD,
            "margin_resolve_threshold": MARGIN_RESOLVE,
            "conflict_handling": "independent model responses at p>=0.5; >=2 responses resolved to top class only when top1-top2>=0.20, otherwise code 254 ambiguous; no simple probability stacking",
            "stats": combined["stats"],
            "conflicts": combined["conflict_rows"],
        },
        "limitations": [
            "All class 4 and class 6 labels are weak satellite-derived candidates from layers with mixed dates (2018 windows, WorldCover 2021, GLWD v2 static); not independent reference labels.",
            "Holdout agreement is spatial weak-label agreement only; no independent validation; not scientific accuracy.",
            "GLWD riverine seasonally flooded forested (12) and WorldCover non-tree / herbaceous classes disagree in places; class 4 and class 6 candidates overlap and conflicts are mapped explicitly.",
            "Classes 2, 3 and 5 are unresolved; code 253 only shows candidate evidence and is not an ecosystem class response.",
            "Small unmapped ponds/impoundments cannot be excluded from the AOI.",
            "GWL_FCS30D 2018 is optional weak context only and does not substitute for independent validation; see acquisition status.",
        ],
    }
    provenance_path = root / MODEL_DIR / "task42_model_provenance.json"
    write_json(provenance_path, provenance)

    map_paths: list[str] = []
    if render:
        map_paths = [str(p.relative_to(root)).replace("\\", "/") for p in render_maps(root, ctx, combined, model_outputs)]
    gpkg_rel = ""
    if geopackage:
        gpkg_rel = str(write_geopackage(root, rows, combined, ctx).relative_to(root)).replace("\\", "/")

    # Outputs manifest pins every Task 42 output (excluding the manifest itself).
    manifest_path = root / TABLE_DIR / "task42_outputs_manifest.json"
    outputs: list[dict[str, Any]] = []
    for d, role in (
        (GEOTIFF_DIR, "geotiff"), (TABLE_DIR, "table"), (REFERENCE_DIR, "reference"),
        (MODEL_DIR, "model_or_provenance"), (MAP_DIR, "map"), (GPKG_DIR, "geopackage"),
    ):
        for p in sorted((root / d).glob("*")):
            if p.is_file() and p.resolve() != manifest_path.resolve():
                rec = {"role": role, **file_record(root, p)}
                outputs.append(rec)
    manifest = {
        "schema_version": "task42_outputs_manifest_v1",
        "task": TASK_ID,
        "status": STATUS,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": "All listed outputs are exploratory/unvalidated; independent validation references = 0. Raw acquisitions and temp files are not tracked.",
        "inputs": ctx.input_records,
        "task41_baseline_reproduction": t41_info,
        "fitted_classes": list(fitted_classes),
        "refused_classes": [int(g["class_code"]) for g in gate_rows if not g["fit_permitted"]],
        "combined_stats": combined["stats"],
        "outputs": outputs,
        "outputs_count": len(outputs),
    }
    write_json(manifest_path, manifest)
    return {
        "status": STATUS,
        "grid": ctx.grid.describe(),
        "fitted_classes": list(fitted_classes),
        "refused_classes": [int(g["class_code"]) for g in gate_rows if not g["fit_permitted"]],
        "candidate_summary": cand_summary,
        "gates": gate_rows,
        "combined_stats": combined["stats"],
        "task41_reproduction": t41_info,
        "models": {str(c): _model_provenance_record(out) for c, out in model_outputs.items()},
        "area_summary": area_rows,
        "probability_summary": prob_rows,
        "maps": map_paths,
        "geopackage": gpkg_rel,
        "provenance_path": str(provenance_path.relative_to(root)).replace("\\", "/"),
        "manifest_path": str(manifest_path.relative_to(root)).replace("\\", "/"),
        "outputs_count": len(outputs),
    }


def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Task 42 remaining classes 2-6 exploratory pipeline")
    parser.add_argument("--root", default=".")
    parser.add_argument("--skip-render", action="store_true")
    parser.add_argument("--skip-geopackage", action="store_true")
    args = parser.parse_args(argv)
    result = run_task42(
        args.root, render=not args.skip_render, geopackage=not args.skip_geopackage
    )
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())





