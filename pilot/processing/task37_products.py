"""Local Task 37 audit/product builder (no network, no classifier).

Run from the repository root:

    python -m pilot.processing.task37_products --write

Without ``--write`` it only measures and prints a summary.  With ``--write``
it creates **separate derived products** under the gitignored
``data/derived/task37`` tree and the tracked provenance/candidate CSV under
``docs/datasets``.  It never writes to an original stack, manifest, raw
export or source raster, and it refuses to run if any pinned input digest
does not match the Task 36 baseline.  Every watched input is re-hashed after
the outputs are written and must be unchanged.

Nothing here fits a classifier, predicts a map, collects external evidence
or assigns an ecosystem label.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
import rasterio

from pilot.classification import observed_water, reference_frame
from pilot.classification.legend import CLASS_WITHHELD, PERMANENCE_NODATA
from pilot.classification.samples import SAMPLING_REQUIREMENTS
from pilot.processing import optical_repair
from pilot.processing.errors import ProcessingError
from pilot.processing.optical import OPTICAL_BANDS

CELL_ID = "PILOT-OBU-2018-WET"
GRID_WIDTH = 437
GRID_HEIGHT = 575
AOI_PIXELS = GRID_WIDTH * GRID_HEIGHT
INDEX_NAMES = ("NDWI", "MNDWI", "NDVI")
BAND_NAMES = ("B02", "B03", "B04", "B08", "B11", "B12")

#: Critical inputs and their Task 36 baseline SHA-256 digests.  A mismatch
#: stops the run before any output is written.
PINNED_INPUTS: Mapping[str, tuple[str, str, int | None]] = {
    "dry_stack_manifest": (
        "docs/datasets/task22_PILOT-OBU-2018-DRY_stack.json",
        "7cff3847cc6011cee7746c3f60cda9e3590ac01ee0126e9b831216ae961fcca7",
        42098,
    ),
    "wet_stack_manifest": (
        "docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json",
        "ff285ff1abbb2f498adbbefe376ccda72e1910dea0c5c4bd3fa509ac55e159e4",
        110165,
    ),
    "wet_s2_reflectance": (
        "data/processed/PILOT-OBU-2018-WET/S2_20181027/S2_reflectance_20m.tif",
        "e99dd0ab5c4a67b978ff744a583a2cab35d1e75cc50deb486e2ab677227f06d0",
        1185459,
    ),
    "wet_s2_indices": (
        "data/processed/PILOT-OBU-2018-WET/S2_20181027/S2_indices_20m.tif",
        "c574e048f5ca77f723fa17bf9de2e00a2bdee3eef603da0e46b0bcd1435d2d11",
        568898,
    ),
    "wet_s2_quality": (
        "data/processed/PILOT-OBU-2018-WET/S2_20181027/S2_quality_20m.tif",
        "837533deca7b459d02b9994717dbc7b56f214ad5fbec2b9251e036dfd8abeef2",
        29762,
    ),
    "wet_s2_valid_fraction": (
        "data/processed/PILOT-OBU-2018-WET/S2_20181027/S2_valid_fraction_20m.tif",
        "b9867f94abbc97a8bf41e2503fea11f9ad8cbfbdda250cdcb3788e7f88b86508",
        30998,
    ),
    "wet_s2_composite": (
        "data/processed/PILOT-OBU-2018-WET/S2_features_composite_20m.tif",
        "ceb28b0510b856d9b33864446c776902656f9a523f1ed4c2a9d98963acf6f128",
        1735908,
    ),
    "dry_s1_composite": (
        "data/processed/PILOT-OBU-2018-DRY/S1_gamma0_composite_db.tif",
        "6c9f171f19cd5e1b3ec95bc2ce918e2b62d25dabe9ee66151fecb5eb88c96655",
        1590079,
    ),
    "wet_s1_composite": (
        "data/processed/PILOT-OBU-2018-WET/S1_gamma0_composite_db.tif",
        "e49cba2c18096d3244266c4651a142d4a3846ed9921bcdc2e22631d0e8074149",
        1576861,
    ),
    "dry_engineering_diagnostic": (
        "data/processed/PILOT-OBU-2018-DRY/S1_engineering_water_class_20m.tif",
        "6c995ff05b451159d8af77c46b7e382ca3a6cbc99886abecd2d60fb006f52d3c",
        None,
    ),
    "wet_engineering_diagnostic": (
        "data/processed/PILOT-OBU-2018-WET/S1_engineering_water_class_20m.tif",
        "24b13afdd447ee63d001297756007db23e634e04237804b3ea716042bed247ec",
        None,
    ),
    "prepared_dem": (
        "data/interim/PILOT-OBU-2018-DRY/dem/Copernicus_DSM_COG_10_N06_00_E008_00_DEM_20m_6933_ellipsoidal.tif",
        "f9d800e6f6392018a544960e8b44074123f86d12daed25cd4f7f01ab4b65d389",
        644787,
    ),
    "raw_wet_s2_export": (
        "data/openeo/PILOT-OBU-2018-WET/exports/s2_fallback/attempt_3/openEO_2018-10-27Z.tif",
        "943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793",
        None,
    ),
    "wet_state": (
        "data/openeo/PILOT-OBU-2018-WET/state.json",
        "4aa032fec939add6671cf6f9db035c5721b645b2ba0dec3169ff8690ce4c0a08",
        73768,
    ),
    "wet_validation": (
        "data/openeo/PILOT-OBU-2018-WET/validation.json",
        "c9fe98aa86dc9eaa55bd9a757b1db9300481575bd193d17a1fe5298ea2f5e6fe",
        47729,
    ),
}

#: Additional context files watched (runtime pre/post hashes) but not pinned.
WATCHED_INPUTS: Mapping[str, str] = {
    "dry_processing_record": "docs/datasets/task21_PILOT-OBU-2018-DRY_processing.json",
    "wet_observation_support": "data/processed/PILOT-OBU-2018-WET/observation_support_20m.tif",
    "dry_observation_support": "data/processed/PILOT-OBU-2018-DRY/observation_support_20m.tif",
    "dry_feature_stack": "data/processed/PILOT-OBU-2018-DRY/classification/pilot_feature_stack_20m.tif",
    "reference_register_template": "docs/datasets/task25_reference_register_template.csv",
}

DERIVED_WET_REL = "data/derived/task37/PILOT-OBU-2018-WET"
OPTICAL_PROVENANCE_REL = (
    "docs/datasets/task37_PILOT-OBU-2018-WET_optical_repair.json"
)
WATER_PROVENANCE_REL = (
    "docs/datasets/task37_PILOT-OBU-2018-WET_observed_window_water.json"
)
FRAME_PROVENANCE_REL = (
    "docs/datasets/task37_PILOT-OBU-2018-WET_spatial_sampling_frame.json"
)
CANDIDATE_CSV_REL = (
    "docs/datasets/task37_PILOT-OBU-2018-WET_reference_candidates.csv"
)
REPAIRED_INDICES_REL = (
    f"{DERIVED_WET_REL}/S2_20181027/S2_indices_repaired_20m.tif"
)
REPAIRED_VALID_REL = (
    f"{DERIVED_WET_REL}/S2_20181027/S2_indices_repaired_valid_20m.tif"
)
OBSERVED_STATE_REL = f"{DERIVED_WET_REL}/observed_window_water_state_20m.tif"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_record(root: Path, relative: str) -> dict[str, object]:
    path = root / relative
    if not path.is_file():
        raise FileNotFoundError(relative)
    return {
        "path": relative,
        "size_bytes": int(path.stat().st_size),
        "sha256": _sha256(path),
    }


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def snapshot_inputs(root: Path) -> dict[str, dict[str, object]]:
    snapshot: dict[str, dict[str, object]] = {}
    for key, (relative, expected, expected_size) in PINNED_INPUTS.items():
        record = _file_record(root, relative)
        if record["sha256"] != expected:
            raise ProcessingError(
                f"Pinned input {key} digest changed: {record['sha256']} != {expected}"
            )
        if expected_size is not None and record["size_bytes"] != expected_size:
            raise ProcessingError(
                f"Pinned input {key} size changed: {record['size_bytes']} != {expected_size}"
            )
        record["baseline_pinned"] = True
        record["expected_sha256"] = expected
        snapshot[key] = record
    for key, relative in WATCHED_INPUTS.items():
        record = _file_record(root, relative)
        record["baseline_pinned"] = False
        snapshot[key] = record
    return snapshot


def verify_inputs_unchanged(
    root: Path, before: Mapping[str, Mapping[str, object]]
) -> dict[str, object]:
    changed: list[str] = []
    missing: list[str] = []
    observed: dict[str, dict[str, object]] = {}
    for key, record in before.items():
        path = root / str(record["path"])
        if not path.is_file():
            missing.append(key)
            continue
        after_sha = _sha256(path)
        after_size = int(path.stat().st_size)
        observed[key] = {
            "path": record["path"],
            "size_bytes": after_size,
            "sha256": after_sha,
            "baseline_pinned": bool(record["baseline_pinned"]),
        }
        if after_sha != record["sha256"] or after_size != record["size_bytes"]:
            changed.append(key)
    if changed or missing:
        raise ProcessingError(
            f"Input integrity check failed: changed={changed}, missing={missing}"
        )
    return {
        "pinned_inputs_expected_match": True,
        "inputs_checked": len(observed),
        "inputs_unchanged": True,
        "changed_inputs": [],
        "missing_inputs": [],
        "files": observed,
    }


def _quantiles(values: np.ndarray) -> dict[str, float | int | None]:
    values = np.asarray(values, dtype=np.float64)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return {"n": 0, "min": None, "p05": None, "median": None,
                "p95": None, "max": None}
    q = np.quantile(values, [0.0, 0.05, 0.5, 0.95, 1.0])
    return {
        "n": int(values.size),
        "min": float(q[0]),
        "p05": float(q[1]),
        "median": float(q[2]),
        "p95": float(q[3]),
        "max": float(q[4]),
    }


def _pct(count: int, total: int) -> float:
    return float(100.0 * count / total) if total else 0.0


def _quadrant_slices(height: int, width: int) -> dict[str, tuple[slice, slice]]:
    return {
        "NW": (slice(0, height // 2), slice(0, width // 2)),
        "NE": (slice(0, height // 2), slice(width // 2, width)),
        "SW": (slice(height // 2, height), slice(0, width // 2)),
        "SE": (slice(height // 2, height), slice(width // 2, width)),
    }


def _quadrant_mask(
    shape: tuple[int, int], slices: tuple[slice, slice]
) -> np.ndarray:
    mask = np.zeros(shape, dtype=bool)
    mask[slices] = True
    return mask


def _write_geotiff(
    path: Path,
    *,
    arrays: Sequence[np.ndarray],
    profile: Mapping[str, object],
    dtype: str,
    nodata: float | int | None,
    descriptions: Sequence[str],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out_profile = dict(profile)
    out_profile.update(
        driver="GTiff",
        count=len(arrays),
        dtype=dtype,
        nodata=nodata,
        compress="deflate",
    )
    for key in ("blockxsize", "blockysize", "tiled", "photometric"):
        out_profile.pop(key, None)
    temporary = path.with_name(path.name + ".tmp.tif")
    if temporary.exists():
        temporary.unlink()
    try:
        with rasterio.open(temporary, "w", **out_profile) as dst:
            for index, array in enumerate(arrays, start=1):
                dst.write(np.asarray(array, dtype=dtype), index)
            dst.descriptions = tuple(descriptions)
        temporary.replace(path)
    finally:
        if temporary.exists():
            temporary.unlink()


def build_optical_repair(
    root: Path, inputs: Mapping[str, Mapping[str, object]], *, write: bool
) -> dict[str, object]:
    wet_s2 = root / "data/processed/PILOT-OBU-2018-WET/S2_20181027"
    with rasterio.open(wet_s2 / "S2_reflectance_20m.tif") as ds:
        reflectance_profile = ds.profile.copy()
        reflectance = ds.read().astype(np.float64)
        reflectance_names = tuple(ds.descriptions)
        grid = {
            "width": ds.width,
            "height": ds.height,
            "crs": str(ds.crs),
            "transform": [float(v) for v in ds.transform[:6]],
            "bounds": [float(v) for v in ds.bounds],
        }
    if reflectance_names != BAND_NAMES:
        raise ProcessingError(f"Unexpected wet S2 band order: {reflectance_names}")
    with rasterio.open(wet_s2 / "S2_indices_20m.tif") as ds:
        stored = ds.read().astype(np.float64)
        stored_names = tuple(ds.descriptions)
    if stored_names != INDEX_NAMES:
        raise ProcessingError(f"Unexpected stored index order: {stored_names}")
    with rasterio.open(wet_s2 / "S2_quality_20m.tif") as ds:
        quality_names = tuple(ds.descriptions)
        scl = ds.read(1).astype(np.float64)
        dark_flag = ds.read(2).astype(np.uint8)
        joint_valid = ds.read(3).astype(np.uint8).astype(bool)
        in_aoi = ds.read(4).astype(np.uint8).astype(bool)
    if quality_names != ("SCL", "dark_flag", "joint_valid", "in_aoi"):
        raise ProcessingError(f"Unexpected quality bands: {quality_names}")
    with rasterio.open(wet_s2 / "S2_valid_fraction_20m.tif") as ds:
        valid_fraction = ds.read().astype(np.float64)
    if not np.array_equal(in_aoi, np.ones((GRID_HEIGHT, GRID_WIDTH), dtype=bool)):
        raise ProcessingError("Wet optical AOI mask does not cover the full grid.")

    raw_path = root / PINNED_INPUTS["raw_wet_s2_export"][0]
    with rasterio.open(raw_path) as ds:
        raw_descriptions = list(ds.descriptions)
        raw_values = ds.read(list(range(1, 7))).astype(np.float64)
        raw_meta = {
            "bands": raw_descriptions,
            "shape": [ds.height, ds.width],
            "crs": str(ds.crs),
            "transform": [float(v) for v in ds.transform[:6]],
            "nodata": "NaN" if ds.nodata is not None and math.isnan(float(ds.nodata)) else ds.nodata,
        }
    if tuple(raw_descriptions[:6]) != BAND_NAMES:
        raise ProcessingError("Raw wet S2 export band order mismatch.")
    raw_minus_processed_max_abs = {
        name: float(np.nanmax(np.abs(raw_values[index] - reflectance[index])))
        for index, name in enumerate(BAND_NAMES)
    }
    if any(value > 1e-6 for value in raw_minus_processed_max_abs.values()):
        raise ProcessingError(
            "Processed wet reflectance does not match the raw export scaled bands."
        )
    recovered_dn_range = {
        name: [
            float(np.nanmin(raw_values[index] * 10000.0 + 1000.0)),
            float(np.nanmax(raw_values[index] * 10000.0 + 1000.0)),
        ]
        for index, name in enumerate(BAND_NAMES)
    }

    aoi_pixels = int(in_aoi.sum())
    bands = {name: reflectance[index] for index, name in enumerate(BAND_NAMES)}
    repaired = optical_repair.compute_repaired_indices(bands, joint_valid)

    # Input diagnostics on the joint-valid mask.
    joint_pixels = int(joint_valid.sum())
    negative_counts = {
        name: int((joint_valid & (bands[name] < 0.0)).sum()) for name in BAND_NAMES
    }
    all_six_nonnegative = joint_valid & np.all(
        [(bands[name] >= 0.0) & (bands[name] <= 1.0) for name in BAND_NAMES], axis=0
    )
    scl_uniq, scl_counts = np.unique(scl, return_counts=True)
    accepted_scl = np.isin(scl, [2, 4, 5, 6])

    stored_diagnostics: dict[str, object] = {}
    repaired_summary: dict[str, object] = {}
    for position, index_name in enumerate(INDEX_NAMES):
        stored_values = stored[position]
        stored_finite = np.isfinite(stored_values)
        stored_in_range = stored_finite & (stored_values >= -1.0) & (stored_values <= 1.0)
        stored_diagnostics[index_name] = {
            "finite_pixels": int(stored_finite.sum()),
            "finite_pct_aoi": _pct(int(stored_finite.sum()), aoi_pixels),
            "finite_outside_joint_valid": int((stored_finite & ~joint_valid).sum()),
            "joint_valid_not_finite": int((joint_valid & ~stored_finite).sum()),
            "in_range_pixels": int(stored_in_range.sum()),
            "out_of_range_pixels": int((stored_finite & ~stored_in_range).sum()),
            "out_of_range_pct_finite": _pct(
                int((stored_finite & ~stored_in_range).sum()),
                int(stored_finite.sum()),
            ),
            "stats": _quantiles(stored_values[stored_finite]),
            "min": float(np.nanmin(stored_values)) if stored_finite.any() else None,
            "max": float(np.nanmax(stored_values)) if stored_finite.any() else None,
        }
        # Verify the stored index equals the unchanged formula wherever the
        # old guard admitted it (small float32 storage differences only).
        a_name, b_name = optical_repair.INDEX_INPUTS[index_name]
        a, b = bands[a_name], bands[b_name]
        denominator = a + b
        old_admitted = joint_valid & np.isfinite(denominator) & (np.abs(denominator) > 1e-6)
        with np.errstate(divide="ignore", invalid="ignore"):
            formula = np.where(old_admitted, (a - b) / denominator, np.nan)
        both = old_admitted & stored_finite
        stored_diagnostics[index_name].update(
            {
                "denominator_lt_zero_pixels": int((joint_valid & (denominator < 0.0)).sum()),
                "denominator_eq_zero_pixels": int((joint_valid & (denominator == 0.0)).sum()),
                "denominator_abs_le_epsilon_pixels": int(
                    (joint_valid & (np.abs(denominator) <= 1e-6)).sum()
                ),
                "numerator_and_denominator_negative_pixels": int(
                    (joint_valid & ((a - b) < 0.0) & (denominator < 0.0)).sum()
                ),
                "old_formula_admitted_pixels": int(old_admitted.sum()),
                "stored_vs_old_formula_both_pixels": int(both.sum()),
                "stored_vs_old_formula_max_abs": (
                    float(np.nanmax(np.abs(stored_values[both] - formula[both])))
                    if both.any()
                    else None
                ),
                "input_bands": [a_name, b_name],
                "inputs_both_nonnegative_pixels": int(
                    (joint_valid & (a >= 0.0) & (b >= 0.0)).sum()
                ),
            }
        )
        values = repaired[index_name]["values"]
        mask = repaired[index_name]["valid"]
        summary = optical_repair.index_summary(values, mask)
        selected = values[mask & np.isfinite(values)]
        summary.update(
            {
                "input_bands": [a_name, b_name],
                "pct_aoi": _pct(int(mask.sum()), aoi_pixels),
                "denominator_minimum": optical_repair.DENOMINATOR_MINIMUM,
                "fraction_negative": (
                    float((selected < 0.0).mean()) if selected.size else None
                ),
                "fraction_positive": (
                    float((selected > 0.0).mean()) if selected.size else None
                ),
                "stored_out_of_range": int(
                    (stored_finite & ~stored_in_range).sum()
                ),
                "repaired_minus_stored_max_abs_where_both_finite": (
                    float(
                        np.nanmax(
                            np.abs(
                                values[mask & stored_finite]
                                - stored_values[mask & stored_finite]
                            )
                        )
                    )
                    if (mask & stored_finite).any()
                    else None
                ),
            }
        )
        if values.dtype != np.float32:
            raise ProcessingError("Repaired values must be float32.")
        if not np.all(np.isfinite(values[mask])):
            raise ProcessingError(f"{index_name}: non-finite value inside valid mask.")
        if not np.all(np.isnan(values[~mask])):
            raise ProcessingError(f"{index_name}: non-valid pixels must be NaN.")
        if np.any((values[mask] < -1.0) | (values[mask] > 1.0)):
            raise ProcessingError(f"{index_name}: repaired value outside [-1, 1].")
        repaired_summary[index_name] = summary

    # Denominator-floor sensitivity on the same joint-valid mask.
    sensitivity: dict[str, object] = {}
    for epsilon in optical_repair.DENOMINATOR_SENSITIVITY:
        per_index: dict[str, object] = {}
        for index_name in INDEX_NAMES:
            values, mask = optical_repair.repaired_index(
                bands,
                index_name,
                joint_valid,
                denominator_minimum=epsilon,
            )
            selected = values[mask]
            per_index[index_name] = {
                "valid_pixels": int(mask.sum()),
                "pct_aoi": _pct(int(mask.sum()), aoi_pixels),
                "min": float(selected.min()) if selected.size else None,
                "max": float(selected.max()) if selected.size else None,
                "median": float(np.median(selected)) if selected.size else None,
                "negative_pixels": int((selected < 0.0).sum()),
                "positive_pixels": int((selected > 0.0).sum()),
            }
        sensitivity[f"{epsilon:g}"] = per_index

    masks = {name: repaired[name]["valid"] for name in INDEX_NAMES}
    overlap = {
        "any_index_valid": int((masks["NDWI"] | masks["MNDWI"] | masks["NDVI"]).sum()),
        "all_three_valid": int((masks["NDWI"] & masks["MNDWI"] & masks["NDVI"]).sum()),
        "no_index_valid": int((~masks["NDWI"] & ~masks["MNDWI"] & ~masks["NDVI"]).sum()),
        "by_index": {name: int(masks[name].sum()) for name in INDEX_NAMES},
    }
    quadrants: dict[str, object] = {}
    for name, slices in _quadrant_slices(GRID_HEIGHT, GRID_WIDTH).items():
        qmask = _quadrant_mask((GRID_HEIGHT, GRID_WIDTH), slices)
        quadrants[name] = {
            "aoi_pixels": int((qmask & in_aoi).sum()),
            "joint_valid_pixels": int((qmask & joint_valid).sum()),
            "joint_valid_pct": _pct(int((qmask & joint_valid).sum()), int((qmask & in_aoi).sum())),
            **{
                f"{index_name}_repaired_valid_pixels": int((qmask & masks[index_name]).sum())
                for index_name in INDEX_NAMES
            },
        }

    outputs: dict[str, object] = {}
    if write:
        total_output_profile = dict(reflectance_profile)
        arrays = [repaired[name]["values"] for name in INDEX_NAMES]
        mask_arrays = [masks[name].astype(np.uint8) for name in INDEX_NAMES]
        _write_geotiff(
            root / REPAIRED_INDICES_REL,
            arrays=arrays,
            profile=total_output_profile,
            dtype="float32",
            nodata=float("nan"),
            descriptions=INDEX_NAMES,
        )
        _write_geotiff(
            root / REPAIRED_VALID_REL,
            arrays=mask_arrays,
            profile=total_output_profile,
            dtype="uint8",
            nodata=None,
            descriptions=tuple(f"{name}_valid" for name in INDEX_NAMES),
        )
        with rasterio.open(root / REPAIRED_INDICES_REL) as ds:
            check_values = ds.read()
            check_names = tuple(ds.descriptions)
            check_meta = {
                "width": ds.width,
                "height": ds.height,
                "crs": str(ds.crs),
                "transform": [float(v) for v in ds.transform[:6]],
                "dtype": ds.dtypes[0],
                "nodata": "NaN" if math.isnan(ds.nodata) else ds.nodata,
                "bands": list(ds.descriptions),
            }
        if check_names != INDEX_NAMES:
            raise ProcessingError("Repaired index output band names mismatch.")
        if check_meta["width"] != GRID_WIDTH or check_meta["height"] != GRID_HEIGHT:
            raise ProcessingError("Repaired index output grid mismatch.")
        for position, index_name in enumerate(INDEX_NAMES):
            values = check_values[position].astype(np.float64)
            mask = masks[index_name]
            if not np.array_equal(np.isfinite(values), mask):
                raise ProcessingError(f"{index_name}: written validity mismatch.")
            if np.any((values[mask] < -1.0) | (values[mask] > 1.0)):
                raise ProcessingError(f"{index_name}: written value out of range.")
        with rasterio.open(root / REPAIRED_VALID_REL) as ds:
            check_masks = ds.read()
            check_mask_names = tuple(ds.descriptions)
            check_mask_meta = {
                "dtype": ds.dtypes[0],
                "bands": list(ds.descriptions),
                "nodata": ds.nodata,
            }
        if check_mask_names != tuple(f"{name}_valid" for name in INDEX_NAMES):
            raise ProcessingError("Repaired validity output band names mismatch.")
        for position, index_name in enumerate(INDEX_NAMES):
            if not np.array_equal(check_masks[position].astype(bool), masks[index_name]):
                raise ProcessingError(f"{index_name}: written mask mismatch.")
        outputs = {
            "repaired_indices": {
                **_file_record(root, REPAIRED_INDICES_REL),
                "grid": check_meta,
            },
            "repaired_validity": {
                **_file_record(root, REPAIRED_VALID_REL),
                "grid": check_mask_meta,
            },
        }

    return {
        "schema_version": "task37_optical_repair_audit_v1",
        "repair_schema_version": optical_repair.REPAIR_SCHEMA_VERSION,
        "cell_id": CELL_ID,
        "scope": (
            "Local, separate recomputation of wet-season NDWI/MNDWI/NDVI from "
            "existing wet reflectances only; derivative products are new files "
            "and no original stack, manifest, raw export or source raster is altered."
        ),
        "inputs": {
            "wet_s2_reflectance": inputs["wet_s2_reflectance"],
            "wet_s2_indices": inputs["wet_s2_indices"],
            "wet_s2_quality": inputs["wet_s2_quality"],
            "wet_s2_valid_fraction": inputs["wet_s2_valid_fraction"],
            "raw_wet_s2_export": inputs["raw_wet_s2_export"],
            "wet_s2_composite": inputs["wet_s2_composite"],
            "wet_observation_support": inputs["wet_observation_support"],
        },
        "grid": grid,
        "root_cause": {
            "summary": (
                "The wet S2 export was assembled with the approved offset scaling "
                "((DN + BOA_ADD_OFFSET) / BOA_QUANTIFICATION_VALUE); negative "
                "offset-corrected surface reflectances are physically valid L2A "
                "observations. The stored indices were computed by the old "
                "optical._ratio guard which only rejected denominators with "
                "abs(denominator) <= 1e-6, so negative and near-zero sums of two "
                "dark/negative reflectances produced unbounded ratios."
            ),
            "stored_index_code": (
                "pilot.processing.optical._ratio: return numerator / denominator "
                "when abs(denominator) > INDEX_DENOMINATOR_EPSILON (1e-6); no "
                "non-negativity, upper bound or reflectance range check."
            ),
            "wet_export_scaling": "(DN - 1000) / 10000 (BOA_ADD_OFFSET=-1000, BOA_QUANTIFICATION_VALUE=10000)",
            "raw_wet_export_sha256": inputs["raw_wet_s2_export"]["sha256"],
            "raw_wet_export_bands": raw_meta["bands"],
            "raw_wet_export_grid": raw_meta,
            "processed_reflectance_minus_raw_export_max_abs": raw_minus_processed_max_abs,
            "recovered_dn_range_implied_by_scaling": recovered_dn_range,
            "processed_reflectance_vs_raw_export": (
                "existing S2_reflectance_20m.tif equals the first six scaled wet "
                "export bands to float32 precision (max abs difference <= 1e-6); "
                "the scaling is not the defect"
            ),
            "scaling_is_correct": True,
            "defect_is_index_guard": True,
        },
        "rule": {
            "joint_valid_mask": "S2_quality_20m.tif band 3 (joint_valid): in AOI, accepted SCL [2,4,5,6], min six-band SCL valid fraction >= 0.80",
            "per_index_validity": (
                "joint_valid AND both input reflectances finite AND both within "
                f"[{optical_repair.REFLECTANCE_MIN}, {optical_repair.REFLECTANCE_MAX}] "
                f"AND (a + b) > {optical_repair.DENOMINATOR_MINIMUM}"
            ),
            "formula": {
                "NDWI": "(B03 - B08) / (B03 + B08)",
                "MNDWI": "(B03 - B11) / (B03 + B11)",
                "NDVI": "(B08 - B04) / (B08 + B04)",
            },
            "index_inputs": {
                name: list(optical_repair.INDEX_INPUTS[name]) for name in INDEX_NAMES
            },
            "reflectance_min": optical_repair.REFLECTANCE_MIN,
            "reflectance_max": optical_repair.REFLECTANCE_MAX,
            "denominator_minimum": optical_repair.DENOMINATOR_MINIMUM,
            "denominator_minimum_rationale": (
                "0.01 is a 0.5 % mean-reflectance floor across the two-band "
                "denominator; it removes near-zero dark-pixel ratios while "
                "retaining bounded ratios from non-negative reflectances."
            ),
            "invalid_pixels_encoding": "NaN in the repaired value raster; 0 in the validity mask raster",
            "original_products_modified": False,
            "derived_products_are_separate": True,
        },
        "original_optical_counts": {
            "aoi_pixels": aoi_pixels,
            "joint_valid_pixels": joint_pixels,
            "joint_valid_pct_aoi": _pct(joint_pixels, aoi_pixels),
            "joint_valid_all_six_reflectances_finite_pixels": int(
                (joint_valid & np.all(np.isfinite(reflectance), axis=0)).sum()
            ),
            "all_six_reflectances_nonnegative_pixels": int(all_six_nonnegative.sum()),
            "all_six_reflectances_nonnegative_pct_aoi": _pct(
                int(all_six_nonnegative.sum()), aoi_pixels
            ),
            "scl_accepted_classes": [2, 4, 5, 6],
            "scl_accepted_pixels": int(accepted_scl.sum()),
            "scl_accepted_pct_aoi": _pct(int(accepted_scl.sum()), aoi_pixels),
            "scl_rejected_pixels": int((~accepted_scl).sum()),
            "scl_rejected_pct_aoi": _pct(int((~accepted_scl).sum()), aoi_pixels),
            "scl_counts": {str(int(value)): int(count) for value, count in zip(scl_uniq, scl_counts)},
            "scl_accepted_but_min_valid_fraction_lt_080": int(
                (accepted_scl & (valid_fraction.min(axis=0) < 0.80)).sum()
            ),
            "dark_flag_pixels": int(dark_flag.astype(bool).sum()),
            "joint_valid_and_dark_flag_pixels": int(
                (joint_valid & dark_flag.astype(bool)).sum()
            ),
            "joint_valid_reflectance_negative_pixels": negative_counts,
            "joint_valid_reflectance_negative_pct_of_joint": {
                name: _pct(negative_counts[name], joint_pixels) for name in BAND_NAMES
            },
            "joint_valid_reflectance_stats": {
                name: _quantiles(bands[name][joint_valid]) for name in BAND_NAMES
            },
        },
        "stored_index_diagnostics": stored_diagnostics,
        "repaired_index_summary": repaired_summary,
        "denominator_sensitivity": sensitivity,
        "mask_overlap": overlap,
        "spatial_coverage_by_quadrant": quadrants,
        "outputs": outputs,
        "limitations": [
            "Repaired indices are derived only on the existing wet optical joint-valid mask (55,833 of 251,275 px; 22.22 % of AOI); no new optical acquisition or cloud-free support was created.",
            "The wet optical window has one acquisition (2018-10-27) with high scene cloud; spatial coverage is strongly biased by cloud/SCL and valid-fraction screening.",
            "The per-index validity masks differ because each index has its own two-band input and reflectance-range conditions; invalid does not mean no water or no vegetation.",
            "A bounded [-1, 1] ratio is a numerical validity property, not an accuracy claim or an ecosystem classification; no threshold, class or label was inferred from these indices.",
            "No corrected wet feature stack, classifier fit or prediction is produced here; this is a separate repaired optical-index product only.",
        ],
    }


def build_observed_water(
    root: Path, inputs: Mapping[str, Mapping[str, object]], *, write: bool
) -> tuple[np.ndarray, dict[str, object]]:
    with rasterio.open(root / "data/processed/PILOT-OBU-2018-DRY/S1_gamma0_composite_db.tif") as ds:
        dry_names = tuple(ds.descriptions)
        dry_profile = ds.profile.copy()
        dry = ds.read().astype(np.float64)
        grid = {
            "width": ds.width,
            "height": ds.height,
            "crs": str(ds.crs),
            "transform": [float(v) for v in ds.transform[:6]],
        }
    with rasterio.open(root / "data/processed/PILOT-OBU-2018-WET/S1_gamma0_composite_db.tif") as ds:
        wet_names = tuple(ds.descriptions)
        wet = ds.read().astype(np.float64)
    if dry_names != ("VV", "VH") or wet_names != ("VV", "VH"):
        raise ProcessingError("Unexpected S1 composite band order.")
    dry_vv, wet_vv = dry[0], wet[0]
    states = observed_water.observed_window_states(dry_vv, wet_vv)
    state_summary = states.summary()
    counts = dict(states.counts)
    aoi_pixels = GRID_WIDTH * GRID_HEIGHT
    counts["aoi_pixels"] = aoi_pixels

    with rasterio.open(root / "data/processed/PILOT-OBU-2018-DRY/S1_engineering_water_class_20m.tif") as ds:
        dry_diagnostic = ds.read(1).astype(np.uint8)
    with rasterio.open(root / "data/processed/PILOT-OBU-2018-WET/S1_engineering_water_class_20m.tif") as ds:
        wet_diagnostic = ds.read(1).astype(np.uint8)
    consistency = {
        "comparison": "existing unfitted S1 engineering-water diagnostic (class 1=water, 2=non-water, 255=unsupported) vs the same fixed -17 dB VV rule",
        "dry_mismatch_pixels": int(np.sum((dry_diagnostic == 1) != states.dry_water)),
        "wet_mismatch_pixels": int(np.sum((wet_diagnostic == 1) != states.wet_water)),
        "dry_unsupported_diagnostic_pixels": int((dry_diagnostic == 255).sum()),
        "wet_unsupported_diagnostic_pixels": int((wet_diagnostic == 255).sum()),
        "rule_reproduced_exactly": bool(
            np.array_equal(dry_diagnostic == 1, states.dry_water)
            and np.array_equal(wet_diagnostic == 1, states.wet_water)
        ),
    }
    if not consistency["rule_reproduced_exactly"]:
        raise ProcessingError("Observed-window rule did not reproduce the existing diagnostic.")

    sensitivity = observed_water.threshold_sensitivity(dry_vv, wet_vv)
    near_threshold = observed_water.near_threshold_summary(dry_vv, wet_vv)
    quadrants: dict[str, object] = {}
    for name, slices in _quadrant_slices(GRID_HEIGHT, GRID_WIDTH).items():
        qmask = _quadrant_mask((GRID_HEIGHT, GRID_WIDTH), slices)
        quadrant_counts = {
            "grid_pixels": int(qmask.sum()),
            "dry_water_observed": int((qmask & states.dry_water).sum()),
            "wet_water_observed": int((qmask & states.wet_water).sum()),
            "neither_observed": int((qmask & states.valid_both & ~states.dry_water & ~states.wet_water).sum()),
            "dry_window_only": int((qmask & states.dry_water & ~states.wet_water).sum()),
            "wet_window_only": int((qmask & ~states.dry_water & states.wet_water).sum()),
            "both_observed_windows": int((qmask & states.dry_water & states.wet_water).sum()),
            "insufficient": int((qmask & ~states.valid_both).sum()),
        }
        quadrants[name] = quadrant_counts

    outputs: dict[str, object] = {}
    state_code = np.asarray(states.state_code, dtype=np.uint8)
    if write:
        _write_geotiff(
            root / OBSERVED_STATE_REL,
            arrays=[state_code],
            profile=dry_profile,
            dtype="uint8",
            nodata=None,
            descriptions=("observed_window_water_state",),
        )
        with rasterio.open(root / OBSERVED_STATE_REL) as ds:
            check = ds.read(1)
            check_meta = {
                "width": ds.width,
                "height": ds.height,
                "crs": str(ds.crs),
                "transform": [float(v) for v in ds.transform[:6]],
                "dtype": ds.dtypes[0],
                "nodata": ds.nodata,
                "bands": list(ds.descriptions),
            }
        if not np.array_equal(check, state_code):
            raise ProcessingError("Observed-window water state raster mismatch.")
        outputs = {
            "state_raster": {
                **_file_record(root, OBSERVED_STATE_REL),
                "grid": check_meta,
            }
        }

    all_pixels = float(aoi_pixels)
    data: dict[str, object] = {
        "schema_version": "task37_observed_window_water_audit_v1",
        "observed_water_schema_version": observed_water.OBSERVED_WATER_SCHEMA_VERSION,
        "cell_id": CELL_ID,
        "scope": (
            "Descriptive, unfitted, unvalidated two-window observed-water "
            "diagnostic from existing dry and wet S1 VV gamma0 composites; "
            "kept separate from the six-class classifier."
        ),
        "inputs": {
            "dry_s1_composite": inputs["dry_s1_composite"],
            "wet_s1_composite": inputs["wet_s1_composite"],
            "dry_engineering_diagnostic": inputs["dry_engineering_diagnostic"],
            "wet_engineering_diagnostic": inputs["wet_engineering_diagnostic"],
            "dry_observation_support": inputs["dry_observation_support"],
            "wet_observation_support": inputs["wet_observation_support"],
        },
        "grid": grid,
        "rule": {
            "rule_id": observed_water.RULE_ID,
            "threshold_db": observed_water.OBSERVED_WATER_THRESHOLD_DB,
            "description": (
                "observed_water(window) = finite VV gamma0 (dB) strictly below "
                "-17.0 in that window; evaluated independently in the 2018 dry "
                "and wet windows; no fitted classifier and no independent reference"
            ),
            "state_codes": {
                "0": "neither_observed",
                "1": "dry_window_only",
                "2": "wet_window_only",
                "3": "both_observed_windows",
                "255": "insufficient",
            },
            "state_meanings": dict(observed_water.STATE_MEANINGS),
            "observed_window_dates": {
                "dry": "2018-01-01..2018-03-31 (3 S1 looks)",
                "wet": "2018-07-01..2018-10-31 (10 S1 looks)",
            },
            "wet_minus_dry_observed_water_pixels": int(
                counts["wet_water_observed"] - counts["dry_water_observed"]
            ),
            "relative_net_change_pct_of_dry_water": (
                _pct(
                    int(counts["wet_water_observed"] - counts["dry_water_observed"]),
                    int(counts["dry_water_observed"]),
                )
            ),
        },
        "counts": counts,
        "percent_of_aoi": {
            key: _pct(int(counts[key]), aoi_pixels)
            for key in (
                "valid_both_windows", "insufficient", "dry_water_observed",
                "wet_water_observed", "neither_observed", "dry_window_only",
                "wet_window_only", "both_observed_windows",
            )
        },
        "threshold_sensitivity": sensitivity,
        "near_threshold_counts": near_threshold,
        "consistency_with_existing_diagnostic": consistency,
        "spatial_distribution_by_quadrant": quadrants,
        "outputs": outputs,
        "limitations": list(state_summary["limitations"])
        + [
            "Observed-window state keys are descriptive only: neither_observed, dry_window_only, wet_window_only, both_observed_windows or insufficient.",
            "Two seasonal windows in 2018 cannot establish permanent, seasonal, intermittent or annual hydroperiod; no permanence attribute or ecosystem class was assigned.",
            "No accuracy estimate is made: no independent reference observations were collected or downloaded.",
            "Dry and wet S1 chains differ in RTC/DEM/noise-removal route, so observed changes are not an environmental-change attribution.",
            "C-band radar can miss sub-canopy or herbaceous inundation; open-water observation is not an ecosystem classification.",
            "This product is an unfitted observation diagnostic, not a validated flood map and not a classifier output.",
        ],
    }
    return state_code, data


def build_sampling_frame(
    root: Path, inputs: Mapping[str, Mapping[str, object]], *, write: bool
) -> dict[str, object]:
    with rasterio.open(
        root
        / "data/interim/PILOT-OBU-2018-DRY/dem/Copernicus_DSM_COG_10_N06_00_E008_00_DEM_20m_6933_ellipsoidal.tif"
    ) as ds:
        elevation = ds.read(1).astype(np.float64)
        dem_meta = {
            "width": ds.width,
            "height": ds.height,
            "crs": str(ds.crs),
            "transform": [float(v) for v in ds.transform[:6]],
            "bands": list(ds.descriptions),
        }
    with rasterio.open(
        root / "data/processed/PILOT-OBU-2018-WET/S2_20181027/S2_quality_20m.tif"
    ) as ds:
        in_aoi = ds.read(4).astype(np.uint8).astype(bool)
        aoi_meta = {
            "width": ds.width,
            "height": ds.height,
            "crs": str(ds.crs),
            "transform": [float(v) for v in ds.transform[:6]],
            "bands": list(ds.descriptions),
        }
    if elevation.shape != (GRID_HEIGHT, GRID_WIDTH) or in_aoi.shape != elevation.shape:
        raise ProcessingError("DEM/AOI shape differs from the frozen 437 x 575 grid.")
    if not np.isfinite(elevation).all():
        raise ProcessingError("Prepared DEM contains non-finite elevations in the AOI.")
    if int(in_aoi.sum()) != AOI_PIXELS:
        raise ProcessingError("Wet AOI mask does not cover all 251,275 pixels.")
    if dem_meta["crs"] != aoi_meta["crs"] or dem_meta["transform"] != aoi_meta["transform"]:
        raise ProcessingError("DEM and AOI grids are not aligned.")
    transform = tuple(dem_meta["transform"])  # type: ignore[arg-type]

    context = reference_frame.terrain_context(elevation)
    eligible, thresholds = reference_frame.terrain_eligibility_masks(context, in_aoi)
    rows, provenance = reference_frame.select_candidates(
        eligible,
        context,
        in_aoi,
        seed=reference_frame.FRAME_SEED,
        transform=transform,
    )
    reference_frame.validate_candidate_rows(
        rows, height=GRID_HEIGHT, width=GRID_WIDTH, in_aoi=in_aoi
    )
    separation = reference_frame.planned_partition_separation(rows)

    # Reproducibility: the same seed/inputs must yield the same candidate ids,
    # pixels, probabilities and planned partition.
    rows_repeat, provenance_repeat = reference_frame.select_candidates(
        eligible,
        context,
        in_aoi,
        seed=reference_frame.FRAME_SEED,
        transform=transform,
    )
    fields_to_compare = (
        "candidate_id", "row", "col", "candidate_target_class",
        "eligible_remaining_at_draw", "frame_inclusion_probability",
        "planned_partition", "frame_stratum",
    )
    reproducible = len(rows) == len(rows_repeat) and all(
        all(first[field] == second[field] for field in fields_to_compare)
        for first, second in zip(rows, rows_repeat)
    )
    if not reproducible:
        raise ProcessingError("Sampling-frame selection is not deterministic.")

    # All rows must remain explicitly unlabelled.
    labels_assigned = sum(
        1
        for row in rows
        if int(row["ecosystem_class"]) != CLASS_WITHHELD
        or int(row["water_permanence"]) != PERMANENCE_NODATA
        or str(row["label_status"]) != "unlabelled"
    )
    if labels_assigned:
        raise ProcessingError("Candidate rows must stay unlabelled.")

    # Counts and inclusion probability summaries.
    by_target: dict[str, int] = {}
    by_partition: dict[str, dict[str, int]] = {}
    probability_by_target: dict[str, list[float]] = {}
    for target in reference_frame.CLASS_ORDER:
        target_rows = [row for row in rows if int(row["candidate_target_class"]) == target]
        by_target[str(target)] = len(target_rows)
        probability_by_target[str(target)] = [
            float(row["frame_inclusion_probability"]) for row in target_rows
        ]
        by_partition[str(target)] = {
            label: sum(1 for row in target_rows if row["planned_partition"] == label)
            for label in ("train", "validation", "buffer")
        }
    probability_summary: dict[str, object] = {}
    all_probabilities: list[float] = []
    for target, values in probability_by_target.items():
        all_probabilities.extend(values)
        probability_summary[target] = {
            "n": len(values),
            "min": min(values),
            "median": float(np.median(values)),
            "max": max(values),
        }
    probability_summary["all"] = {
        "n": len(all_probabilities),
        "min": min(all_probabilities),
        "median": float(np.median(all_probabilities)),
        "max": max(all_probabilities),
    }

    context_stats = {
        name: _quantiles(context[name][in_aoi])
        for name in (
            "elevation_m", "slope_deg", "valley_depth_m",
            "flow_accumulation_cells", "drainage_distance_px",
        )
    }
    eligible_summary = {
        str(target): {
            "eligible_pixels": int((eligible[target] & in_aoi).sum()),
            "pct_aoi": _pct(int((eligible[target] & in_aoi).sum()), AOI_PIXELS),
            "rule": reference_frame.ELIGIBILITY_RULES[target],
        }
        for target in reference_frame.CLASS_ORDER
    }

    # Candidate register compatibility with the frozen Task 25 fields.
    from pilot.classification.reference_register import REGISTER_FIELDS

    missing_register_fields = [
        field for field in REGISTER_FIELDS if field not in reference_frame.CANDIDATE_FIELDS
    ]
    extra_candidate_fields = [
        field for field in reference_frame.CANDIDATE_FIELDS if field not in REGISTER_FIELDS
    ]

    csv_record: dict[str, object] = {}
    if write:
        candidate_path = root / CANDIDATE_CSV_REL
        reference_frame.write_candidate_register_csv(candidate_path, rows)
        with candidate_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            fieldnames = tuple(reader.fieldnames or ())
            read_rows = list(reader)
        if fieldnames != reference_frame.CANDIDATE_FIELDS:
            raise ProcessingError("Candidate CSV header does not match CANDIDATE_FIELDS.")
        if len(read_rows) != len(rows):
            raise ProcessingError("Candidate CSV row count mismatch.")
        reference_frame.validate_candidate_rows(
            read_rows, height=GRID_HEIGHT, width=GRID_WIDTH, in_aoi=in_aoi
        )
        if not np.array_equal(
            [int(row["candidate_target_class"]) for row in read_rows],
            [int(row["candidate_target_class"]) for row in rows],
        ):
            raise ProcessingError("Candidate CSV target column mismatch after write.")
        csv_record = {
            **_file_record(root, CANDIDATE_CSV_REL),
            "rows": len(read_rows),
            "columns": len(fieldnames),
            "all_rows_validated_unlabelled": True,
        }

    separation_summary = {
        key: value
        for key, value in separation.items()
        if key not in ("validation_blocks", "train_blocks", "buffer_blocks")
    }
    separation_summary.update(
        {
            "validation_block_count": len(separation["validation_blocks"]),
            "train_block_count": len(separation["train_blocks"]),
            "buffer_block_count": len(separation["buffer_blocks"]),
        }
    )

    return {
        "schema_version": reference_frame.FRAME_SCHEMA_VERSION,
        "candidate_schema_version": reference_frame.CANDIDATE_SCHEMA_VERSION,
        "generated_at_utc": None,  # filled by caller
        "cell_id": reference_frame.CELL_ID,
        "scope": (
            "Unlabelled OBU reference-candidate search frame and provisional "
            "spatial partition, using only independent Copernicus GLO-30 DEM "
            "terrain context. No classifier, S1/S2 feature, engineering-water "
            "diagnostic or model prediction was used to select or label a candidate."
        ),
        "inputs": {
            "prepared_dem": inputs["prepared_dem"],
            "wet_s2_quality": inputs["wet_s2_quality"],
            "reference_register_template": inputs["reference_register_template"],
        },
        "grid": {
            "width": GRID_WIDTH,
            "height": GRID_HEIGHT,
            "aoi_pixels": AOI_PIXELS,
            "crs": dem_meta["crs"],
            "transform": dem_meta["transform"],
            "pixel_area_m2": reference_frame.PIXEL_AREA_M2,
            "dem": dem_meta,
            "aoi_source": aoi_meta,
        },
        "design": {
            "frame_type": "spatially balanced candidate search frame (unlabelled; not a labelled reference sample)",
            "macroblock_grid_rows": reference_frame.MACROBLOCK_ROWS,
            "macroblock_grid_cols": reference_frame.MACROBLOCK_COLS,
            "macroblock_count": reference_frame.MACROBLOCK_ROWS * reference_frame.MACROBLOCK_COLS,
            "target_strata": list(reference_frame.CLASS_ORDER),
            "targets_per_macroblock": 1,
            "expected_candidates_if_all_cells_eligible": (
                reference_frame.MACROBLOCK_ROWS
                * reference_frame.MACROBLOCK_COLS
                * len(reference_frame.CLASS_ORDER)
            ),
            "seed": reference_frame.FRAME_SEED,
            "rng": "private seeded random.Random(seed)",
            "selection_rule": provenance["selection_rule"],
            "inclusion_probability_rule": provenance["inclusion_probability_rule"],
            "inclusion_probability_interpretation": (
                "conditional probability 1/eligible_remaining_at_draw given "
                "earlier sequential draws in the same macroblock; not a "
                "self-weighted equal-probability pixel sample and not intended "
                "for design-based area estimation"
            ),
            "reproducible_same_seed": reproducible,
            "all_candidates_in_aoi": True,
            "all_candidates_unique_pixels": True,
        },
        "terrain_context": {
            "source": "Copernicus GLO-30 DEM 2021 release, 20 m EPSG:6933 prepared tile (existing local Task 20/22 asset)",
            "context_only_not_evidence": True,
            "smoothing_sigma_px": reference_frame.SMOOTH_SIGMA_PX,
            "drainage_accumulation_threshold_cells": reference_frame.DRAINAGE_ACCUMULATION_THRESHOLD,
            "thresholds": thresholds,
            "stats_in_aoi": context_stats,
            "node": (
                "D8 flow-accumulation and drainage distance are terrain-derived "
                "proxies computed on this DEM only; they are not authoritative "
                "hydrography and cannot satisfy any evidence requirement."
            ),
        },
        "eligibility": {
            "rules": dict(provenance["eligibility_rules"]),
            "eligible_pixels_by_target": eligible_summary,
        },
        "class_evidence_requirements": provenance["class_evidence_requirements"],
        "licence_and_recording_requirements": provenance["licence_and_recording_requirements"],
        "recommended_external_sources": provenance["recommended_external_sources"],
        "frame_summary": {
            "rows_total": len(rows),
            "selected_by_target": by_target,
            "by_target_and_planned_partition": by_partition,
            "planned_partition_counts": provenance["partition_counts"],
            "partition_rule": provenance["partition_rule"],
            "planned_separation_verification": separation_summary,
            "inclusion_probability_by_target": probability_summary,
            "skipped_cells": provenance["skipped_cells"],
        },
        "reference_register_compatibility": {
            "register_schema": "reference_register_v1",
            "candidate_fields": list(reference_frame.CANDIDATE_FIELDS),
            "frozen_register_fields": list(REGISTER_FIELDS),
            "missing_frozen_register_fields": missing_register_fields,
            "extra_candidate_fields": extra_candidate_fields,
            "all_frozen_register_fields_present": not missing_register_fields,
            "candidate_rows_are_usable_reference_samples": False,
            "reason": (
                "All candidates are unlabelled, evidence fields are empty, "
                "inclusion_decision is pending and partition is unassigned; "
                "they are a collection frame, not reference rows."
            ),
            "reference_sample_minima": {
                "min_train_per_claimed_class": SAMPLING_REQUIREMENTS["min_train_per_claimed_class"],
                "min_validation_per_claimed_class": SAMPLING_REQUIREMENTS["min_validation_per_claimed_class"],
            },
            "verified_reference_rows_total": 0,
            "independently_verified_labels_total": 0,
            "per_class_verified_train_validation": {
                str(cls): {"train": 0, "validation": 0}
                for cls in reference_frame.CLASS_ORDER
            },
        },
        "labels": {
            "candidate_rows": len(rows),
            "candidate_target_strata": 6,
            "labels_assigned": 0,
            "independently_verified_labels": 0,
            "all_candidates_unlabelled": True,
            "candidate_target_class_is_not_an_ecosystem_label": True,
            "labels_status_counts": {"unlabelled": len(rows)},
        },
        "outputs": {
            "candidate_register_csv": csv_record,
        },
        "limitations": [
            "Candidate rows are unlabelled search sites, not reference samples and not an ecosystem classification.",
            "candidate_target_class identifies the class-specific evidence-collection stratum only; it must never be copied into ecosystem_class.",
            "Terrain context (elevation, slope, valley depth, DEM-derived drainage proxy/distance) is static independent geography for stratification only; it does not establish hydrography, impoundment origin, vegetation structure, floodplain adjacency or inundation, and cannot satisfy any class evidence requirement.",
            "The 150 candidates are 25 macro-blocks x 6 target strata; they are not a formal probability sample of all AOI pixels and no area estimate can be derived from them.",
            "Inclusion probabilities are conditional sequential-draw probabilities and vary by target/macro-block and earlier draws.",
            "The planned spatial partition is provisional; the final train/validation/buffer split must be recomputed on included, independently evidence-supported reference rows.",
            "No independent evidence was collected, no external source was downloaded or queried, no labels were assigned and no classifier was fitted or predicted.",
            "Natural Earth 50 m rivers/lakes extracts available locally had no features intersecting this AOI in exploratory checks; they were not used.",
        ],
    }


def _write_json(path: Path, payload: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def run(root: Path, *, write: bool) -> dict[str, object]:
    root = root.resolve()
    before = snapshot_inputs(root)
    optical = build_optical_repair(root, before, write=write)
    _, water = build_observed_water(root, before, write=write)
    frame = build_sampling_frame(root, before, write=write)

    # Verify all baseline inputs remain unchanged before writing provenance.
    integrity = verify_inputs_unchanged(root, before)
    timestamp = _utc_now()
    optical["generated_at_utc"] = timestamp
    optical["integrity"] = integrity
    water["generated_at_utc"] = timestamp
    water["integrity"] = integrity
    frame["generated_at_utc"] = timestamp
    frame["integrity"] = integrity

    if write:
        _write_json(root / OPTICAL_PROVENANCE_REL, optical)
        _write_json(root / WATER_PROVENANCE_REL, water)
        _write_json(root / FRAME_PROVENANCE_REL, frame)
        # Final re-hash after all provenance writes.
        verify_inputs_unchanged(root, before)
    return {"optical_repair": optical, "observed_water": water, "sampling_frame": frame}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write local derived products and provenance")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args(argv)
    try:
        result = run(args.root, write=bool(args.write))
    except (ProcessingError, FileNotFoundError, ValueError) as exc:
        print(f"Task 37 product build failed: {exc}")
        return 1
    optical = result["optical_repair"]
    water = result["observed_water"]
    frame = result["sampling_frame"]
    print(f"task37 write={bool(args.write)}")
    print("optical repaired valid: " + ", ".join(
        f"{name}={optical['repaired_index_summary'][name]['valid_pixels']}"
        for name in INDEX_NAMES
    ))
    print("observed water states: " + json.dumps(water["counts"], sort_keys=True))
    print(
        "sampling frame rows="
        f"{frame['frame_summary']['rows_total']} "
        f"targets={frame['frame_summary']['selected_by_target']} "
        f"partitions={frame['frame_summary']['planned_partition_counts']}"
    )
    print(
        "integrity: "
        f"{optical['integrity']['inputs_checked']} inputs unchanged="
        f"{optical['integrity']['inputs_unchanged']}"
    )
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI entry point
    raise SystemExit(main())
