"""Pure Task 38 helpers: support/ambiguity states, class dictionaries and evidence screening.

Nothing in this module performs I/O beyond small manifest/JSON helpers.  The
functions are deterministic and deliberately free of geopandas/rasterio so the
test suite can exercise them without the optional mapping dependencies.

Terminology is important:

* ``observed support state`` flags whether the fixed Task 37 observed-water
  threshold sits in a clear or near-threshold part of each window.  It is a
  diagnostic, never an accuracy estimate or a flood label.
* ``independent context support`` is a screening flag derived from public
  static layers (HydroATLAS, GDW, GLWD).  It is **not** a reference label and
  never changes the frozen Task 37 register fields.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from pilot.classification import observed_water

SCHEMA = "task38_obu_reference_data_and_mapping_v1"
SUPPORT_SCHEMA = "task38_observed_water_support_v1"

CELL_ID = "PILOT-OBU-2018-WET"
OUT_MAP_DIR_REL = "outputs/maps/PILOT-OBU-2018-TASK38"
MAP_MANIFEST_REL = f"{OUT_MAP_DIR_REL}/map_products_manifest.json"
GRID_WIDTH = 437
GRID_HEIGHT = 575
GRID_PIXELS = GRID_WIDTH * GRID_HEIGHT
GRID_RESOLUTION_M = 20.0
GRID_PIXEL_AREA_M2 = 400.0
GRID_CRS = "EPSG:6933"
LOCAL_DISTANCE_CRS = "EPSG:32632"  # OBU only; compare distance distortion on the equal-area lattice.
GRID_TRANSFORM = (20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)
GRID_BOUNDS = (799360.0, 768480.0, 808100.0, 779980.0)
AOI_BOUNDS_WGS84 = (8.284757, 6.034714, 8.375235, 6.125283)

THRESHOLD_DB = observed_water.OBSERVED_WATER_THRESHOLD_DB
NEAR_WINDOW_DB = 1.0

#: Support-state codes.  Values 10-13 mean both windows are clear of the
#: +/-1 dB band; 5 includes both band edges, even if the other window is clear.
SUPPORT_INSUFFICIENT = 255
SUPPORT_AMBIGUOUS_NEAR_THRESHOLD = 5
SUPPORT_CLEAR_BOTH_WATER = 10
SUPPORT_CLEAR_DRY_ONLY = 11
SUPPORT_CLEAR_WET_ONLY = 12
SUPPORT_CLEAR_NEITHER = 13

SUPPORT_NAMES: dict[int, str] = {
    SUPPORT_CLEAR_BOTH_WATER: "clear_water_both_windows",
    SUPPORT_CLEAR_DRY_ONLY: "clear_water_dry_window_only",
    SUPPORT_CLEAR_WET_ONLY: "clear_water_wet_window_only",
    SUPPORT_CLEAR_NEITHER: "clear_non_water_both_windows",
    SUPPORT_AMBIGUOUS_NEAR_THRESHOLD: "near_threshold_ambiguous",
    SUPPORT_INSUFFICIENT: "insufficient_observation",
}
SUPPORT_DESCRIPTIONS: dict[int, str] = {
    SUPPORT_CLEAR_BOTH_WATER: "VV < -18 dB in both windows (clear water signature)",
    SUPPORT_CLEAR_DRY_ONLY: "dry VV < -18 dB and wet VV > -16 dB (clear dry-only)",
    SUPPORT_CLEAR_WET_ONLY: "wet VV < -18 dB and dry VV > -16 dB (clear wet-only)",
    SUPPORT_CLEAR_NEITHER: "VV > -16 dB in both windows (clear non-water)",
    SUPPORT_AMBIGUOUS_NEAR_THRESHOLD: "VV within +/-1 dB of -17 dB in at least one window",
    SUPPORT_INSUFFICIENT: "non-finite VV in at least one window",
}
SUPPORT_COLOURS: dict[int, str] = {
    SUPPORT_CLEAR_BOTH_WATER: "#1d5b9e",
    SUPPORT_CLEAR_DRY_ONLY: "#57a7d9",
    SUPPORT_CLEAR_WET_ONLY: "#7b4fa3",
    SUPPORT_CLEAR_NEITHER: "#e8e3d5",
    SUPPORT_AMBIGUOUS_NEAR_THRESHOLD: "#f2b134",
    SUPPORT_INSUFFICIENT: "#ffffff",
}

OBSERVED_STATE_NAMES: dict[int, str] = {
    0: "neither_observed",
    1: "dry_window_only",
    2: "wet_window_only",
    3: "both_observed_windows",
    255: "insufficient",
}

GLWD_NAMES: dict[int, str] = {
    0: "Dryland (non-wetland)",
    1: "Freshwater lake",
    2: "Saline lake",
    3: "Reservoir",
    4: "Large river",
    5: "Large estuarine river",
    6: "Other permanent waterbody",
    7: "Small streams",
    8: "Lacustrine, forested",
    9: "Lacustrine, non-forested",
    10: "Riverine, regularly flooded, forested",
    11: "Riverine, regularly flooded, non-forested",
    12: "Riverine, seasonally flooded, forested",
    13: "Riverine, seasonally flooded, non-forested",
    14: "Riverine, seasonally saturated, forested",
    15: "Riverine, seasonally saturated, non-forested",
    16: "Palustrine, regularly flooded, forested",
    17: "Palustrine, regularly flooded, non-forested",
    18: "Palustrine, seasonally saturated, forested",
    19: "Palustrine, seasonally saturated, non-forested",
    20: "Ephemeral, forested",
    21: "Ephemeral, non-forested",
    22: "Arctic/boreal peatland, forested",
    23: "Arctic/boreal peatland, non-forested",
    24: "Temperate peatland, forested",
    25: "Temperate peatland, non-forested",
    26: "Tropical/subtropical peatland, forested",
    27: "Tropical/subtropical peatland, non-forested",
    28: "Mangrove",
    29: "Saltmarsh",
    30: "Large river delta",
    31: "Other coastal wetland",
    32: "Salt pan, saline/brackish wetland",
    33: "Rice paddies",
    255: "No data / outside mapped land",
}

GLWD_GROUPS: dict[str, set[int]] = {
    "dryland": {0},
    "open_water": {1, 2, 3, 6},
    "river": {4, 5, 7, 30},
    "lacustrine_wetland": {8, 9},
    "riverine_wetland": {10, 11, 12, 13, 14, 15},
    "palustrine_wetland": {16, 17, 18, 19},
    "ephemeral_wetland": {20, 21},
    "peatland": {22, 23, 24, 25, 26, 27},
    "coastal_wetland": {28, 29, 31, 32},
    "rice_paddy": {33},
    "no_data": {255},
}

#: Screening sets.  They are broad contextual classes, never label rules.
RIVER_CLASSES = {4, 7}  # Exclude estuarine/delta classes from freshwater target matches.
RIVERINE_FLOODPLAIN_CLASSES = GLWD_GROUPS["riverine_wetland"]
WOODY_WETLAND_CLASSES = {8, 10, 12, 14, 16, 18, 20, 22, 24, 26}
HERBACEOUS_WETLAND_CLASSES = {9, 11, 13, 15, 17, 19, 21, 23, 25, 27}
STANDING_OPEN_WATER_CLASSES = {1, 6}
RESERVOIR_CLASSES = {3}
RICE_PADDY_CLASSES = {33}

WORLDCOVER_NAMES: dict[int, str] = {
    0: "No data",
    10: "Tree cover",
    20: "Shrubland",
    30: "Grassland",
    40: "Cropland",
    50: "Built-up",
    60: "Bare / sparse vegetation",
    70: "Snow and ice",
    80: "Permanent water bodies",
    90: "Herbaceous wetland",
    95: "Mangroves",
    100: "Moss and lichen",
}

TARGET_NAMES: dict[int, str] = {
    1: "River and stream ecosystems",
    2: "Natural lakes and ponds",
    3: "Reservoirs and artificial freshwater impoundments",
    4: "Freshwater marshes",
    5: "Freshwater swamps and vegetated wetlands",
    6: "Seasonally inundated freshwater floodplains",
}

TARGET_MINIMUM_TRAIN = 30
TARGET_MINIMUM_VALIDATION = 15


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_record(path: str | Path, root: str | Path | None = None) -> dict[str, Any]:
    p = Path(path)
    record: dict[str, Any] = {
        "size_bytes": int(p.stat().st_size),
        "sha256": sha256_file(p),
    }
    if root is not None:
        try:
            record["path"] = p.resolve().relative_to(Path(root).resolve()).as_posix()
        except ValueError:
            record["path"] = p.as_posix()
    else:
        record["path"] = p.as_posix()
    return record


def write_json(path: str | Path, payload: Mapping[str, Any]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def glwd_group(class_id: int) -> str:
    value = int(class_id)
    for group, members in GLWD_GROUPS.items():
        if value in members:
            return group
    return "unmapped"


def glwd_name(class_id: int) -> str:
    return GLWD_NAMES.get(int(class_id), f"Unknown GLWD class {int(class_id)}")


def worldcover_name(class_id: int) -> str:
    return WORLDCOVER_NAMES.get(int(class_id), f"Unknown WorldCover class {int(class_id)}")


@dataclass(frozen=True)
class ObservedSupportState:
    """Support-state diagnostic around the fixed Task 37 observed-water rule."""

    threshold_db: float
    near_window_db: float
    dry_margin_db: np.ndarray
    wet_margin_db: np.ndarray
    support_code: np.ndarray
    counts: dict[str, int]
    crosstab: dict[int, dict[int, int]]

    def summary(self) -> dict[str, Any]:
        return {
            "schema_version": SUPPORT_SCHEMA,
            "threshold_db": float(self.threshold_db),
            "near_window_db": float(self.near_window_db),
            "definitions": {
                "margin_db": "VV gamma0 (dB) minus threshold_db; negative values are below threshold",
                "clear_water": "margin_db < -near_window_db",
                "clear_non_water": "margin_db > +near_window_db",
                "near_threshold": "abs(margin_db) <= near_window_db in at least one window",
                "precedence": (
                    "insufficient_observation > near_threshold_ambiguous > "
                    "clear water/non-water states"
                ),
            },
            "support_state_codes": {
                str(code): {"name": SUPPORT_NAMES[code], "description": SUPPORT_DESCRIPTIONS[code]}
                for code in sorted(SUPPORT_NAMES)
            },
            "counts": dict(self.counts),
            "crosstab_observed_state_by_support_code": {
                str(obs): {str(sup): int(v) for sup, v in row.items()}
                for obs, row in self.crosstab.items()
            },
            "limitations": [
                "Support is a sensitivity diagnostic around an arbitrary unfitted threshold, not accuracy.",
                "The near-threshold band includes both endpoints. It flags sensitivity, not error.",
                "Observed states and support do not establish permanence, seasonality, hydroperiod or ecosystem class.",
                "Dry and wet S1 RTC/DEM processing chains differ.",
            ],
        }


def observed_support_states(
    dry_vv_db: np.ndarray,
    wet_vv_db: np.ndarray,
    *,
    threshold_db: float = THRESHOLD_DB,
    near_window_db: float = NEAR_WINDOW_DB,
) -> ObservedSupportState:
    """Classify each pixel as clear water/non-water or near-threshold ambiguous."""
    dry = np.asarray(dry_vv_db, dtype=np.float64)
    wet = np.asarray(wet_vv_db, dtype=np.float64)
    if dry.shape != wet.shape:
        raise ValueError("Dry and wet VV rasters must have the same shape.")
    if not np.isfinite(threshold_db) or not np.isfinite(near_window_db) or near_window_db < 0.0:
        raise ValueError("Use a finite threshold and a finite non-negative band width.")
    with np.errstate(invalid="ignore"):
        dry_margin = dry - float(threshold_db)
        wet_margin = wet - float(threshold_db)
    valid = np.isfinite(dry_margin) & np.isfinite(wet_margin)
    near = valid & (
        (np.abs(dry_margin) <= near_window_db) | (np.abs(wet_margin) <= near_window_db)
    )
    dry_clear_water = valid & (dry_margin < -near_window_db)
    wet_clear_water = valid & (wet_margin < -near_window_db)
    dry_clear_nonwater = valid & (dry_margin > near_window_db)
    wet_clear_nonwater = valid & (wet_margin > near_window_db)
    code = np.full(dry.shape, SUPPORT_INSUFFICIENT, dtype=np.uint8)
    code[valid] = SUPPORT_CLEAR_NEITHER
    code[dry_clear_water & wet_clear_water] = SUPPORT_CLEAR_BOTH_WATER
    code[dry_clear_water & wet_clear_nonwater] = SUPPORT_CLEAR_DRY_ONLY
    code[dry_clear_nonwater & wet_clear_water] = SUPPORT_CLEAR_WET_ONLY
    code[near] = SUPPORT_AMBIGUOUS_NEAR_THRESHOLD
    counts: dict[str, int] = {
        "grid_pixels": int(dry.size),
        "insufficient_observation": int((~valid).sum()),
    }
    for state_code in (
        SUPPORT_CLEAR_BOTH_WATER,
        SUPPORT_CLEAR_DRY_ONLY,
        SUPPORT_CLEAR_WET_ONLY,
        SUPPORT_CLEAR_NEITHER,
        SUPPORT_AMBIGUOUS_NEAR_THRESHOLD,
    ):
        counts[SUPPORT_NAMES[state_code]] = int((code == state_code).sum())
    observed = observed_water.observed_window_states(
        dry, wet, threshold_db=float(threshold_db)
    )
    crosstab: dict[int, dict[int, int]] = {}
    for obs_code in (0, 1, 2, 3, 255):
        mask = observed.state_code == obs_code
        if not mask.any():
            continue
        row: dict[int, int] = {}
        for sup_code in sorted(SUPPORT_NAMES):
            count = int((mask & (code == sup_code)).sum())
            if count:
                row[sup_code] = count
        crosstab[int(obs_code)] = row
    return ObservedSupportState(
        threshold_db=float(threshold_db),
        near_window_db=float(near_window_db),
        dry_margin_db=dry_margin.astype(np.float32),
        wet_margin_db=wet_margin.astype(np.float32),
        support_code=code,
        counts=counts,
        crosstab=crosstab,
    )


def target_context_components(
    target_class: int,
    *,
    river_within_50m: bool,
    river_within_100m: bool,
    glwd_class: int,
    lakeatlas_intersects: bool,
    lakeatlas_reservoir_intersects: bool,
    gdw_within_100m: bool,
    gdw_reservoir_intersects: bool = False,
) -> list[str]:
    """Independent context components relevant to one candidate target stratum.

    These are screening matches for human review only.  No component is a
    verified label; for example, river proximity does not prove a confined
    channel, and GLWD rice paddies are excluded from natural-marsh support.
    """
    t = int(target_class)
    c = int(glwd_class)
    components: list[str] = []
    if t == 1:
        if river_within_50m:
            components.append("riveratlas_le_50m")
        if c in (RIVER_CLASSES | RIVERINE_FLOODPLAIN_CLASSES):
            components.append("glwd_river_or_riverine_wetland")
    elif t == 2:
        if not (lakeatlas_reservoir_intersects or gdw_reservoir_intersects):
            if lakeatlas_intersects:
                components.append("lakeatlas_standing_water")
            if c in STANDING_OPEN_WATER_CLASSES:
                components.append("glwd_standing_open_water")
    elif t == 3:
        if gdw_within_100m:
            components.append("gdw_barrier_le_100m")
        if gdw_reservoir_intersects:
            components.append("gdw_reservoir_polygon")
        if lakeatlas_reservoir_intersects:
            components.append("lakeatlas_reservoir")
        if c in RESERVOIR_CLASSES:
            components.append("glwd_reservoir")
    elif t == 4:
        if c in HERBACEOUS_WETLAND_CLASSES:
            components.append("glwd_herbaceous_wetland")
    elif t == 5:
        if c in WOODY_WETLAND_CLASSES:
            components.append("glwd_woody_wetland")
    elif t == 6:
        if river_within_100m and c in RIVERINE_FLOODPLAIN_CLASSES:
            components.append("riveratlas_le_100m_and_glwd_riverine_floodplain")
    else:
        raise ValueError(f"Unknown Task 37 target stratum: {t}")
    return components


def screening_outcome(components: Sequence[str]) -> str:
    return (
        "independent_context_match_for_review"
        if components
        else "no_independent_context_match"
    )


EVIDENCE_GAPS = {
    1: "Generalised lines and coarse wetland cells cannot resolve confined banks or 2018 channel continuity.",
    2: "No dated closed-basin or natural-origin evidence. Inventory absence cannot exclude small ponds or works.",
    3: "No dated structure or impoundment record at this site. Small structures may be unmapped.",
    4: "No site-scale evidence of herbaceous cover with hydric soils or shallow inundation. Rice is managed land.",
    5: "No site-scale evidence of woody canopy over saturated soil or sub-canopy inundation.",
    6: "No dated floodplain landform and inundation sequence. Proximity cannot establish floodplain connectivity.",
}


def source_inventory_rows(source_manifest: Mapping[str, Any]) -> list[dict[str, Any]]:
    """One deterministic inventory row per verified source in the acquisition manifest."""
    registry = source_manifest.get("registry") or {}
    files = source_manifest.get("files") or {}
    rows: list[dict[str, Any]] = []
    for key in sorted(registry):
        spec = registry[key]
        acquired = files.get(key) or {}
        inspection = acquired.get("inspection") or {}
        rows.append(
            {
                "key": key,
                "dataset": spec.get("dataset"),
                "publisher": spec.get("publisher"),
                "version": spec.get("version"),
                "licence": spec.get("licence"),
                "role": spec.get("role"),
                "coverage": spec.get("coverage"),
                "derived_from_sentinel": bool(spec.get("derived_from_sentinel")),
                "filename": spec.get("filename"),
                "url": spec.get("url"),
                "downloaded_utc": acquired.get("downloaded_utc"),
                "size_bytes": acquired.get("bytes"),
                "expected_size_bytes": spec.get("expected_size"),
                "size_matches": acquired.get("bytes") == spec.get("expected_size"),
                "sha256": acquired.get("sha256"),
                "md5": acquired.get("md5"),
                "published_md5": spec.get("published_md5"),
                "published_md5_matches": (
                    acquired.get("md5") == spec.get("published_md5")
                    if spec.get("published_md5")
                    else None
                ),
                "valid_container": bool(inspection.get("valid_container")),
                "inspection_kind": inspection.get("kind"),
                "citation": spec.get("citation"),
            }
        )
    return rows


def manifest_output_checks(
    root: str | Path, manifest_relative: str
) -> dict[str, Any]:
    """Re-hash every output listed in a frozen Task 22/27 stack manifest."""
    root = Path(root)
    manifest_path = root / manifest_relative
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    outputs = manifest.get("outputs") or []
    checked = 0
    matched = 0
    total_bytes = 0
    mismatches: list[dict[str, Any]] = []
    missing: list[str] = []
    for item in outputs:
        checked += 1
        rel = str(item.get("path", "")).replace("\\", "/")
        path = root / rel
        if not path.is_file():
            missing.append(rel)
            continue
        size = int(path.stat().st_size)
        sha = sha256_file(path)
        total_bytes += size
        if size == int(item.get("size_bytes", -1)) and sha == item.get("sha256"):
            matched += 1
        else:
            mismatches.append(
                {
                    "path": rel,
                    "expected_size_bytes": item.get("size_bytes"),
                    "actual_size_bytes": size,
                    "expected_sha256": item.get("sha256"),
                    "actual_sha256": sha,
                }
            )
    return {
        "manifest": manifest_relative,
        "manifest_sha256": sha256_file(manifest_path),
        "manifest_size_bytes": int(manifest_path.stat().st_size),
        "outputs_expected": checked,
        "outputs_matched": matched,
        "total_bytes": total_bytes,
        "missing": missing,
        "mismatches": mismatches,
        "all_unchanged": checked > 0 and matched == checked and not missing,
    }
