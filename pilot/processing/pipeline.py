"""Unified optical-SAR processing for one acquired pilot cell.

``process_cell`` turns the bounded, AOI-clipped staging directory written by
``pilot.acquisition.pilot_cell`` into the approved feature set on the frozen
20 m EPSG:6933 lattice:

* Sentinel-2: DN decoded to surface reflectance exactly once from the pinned
  product metadata, SCL-masked before resampling (0, 1, 3, 7-11 rejected,
  class 2 flagged), aggregated with valid-pixel weighting, joint valid support
  >= 0.80, then NDWI/MNDWI/NDVI on the jointly valid mask;
* Sentinel-1: calibrated linear sigma nought (SNAP amplitude branch) and dB in
  radar ground-range geometry, with the tiepoint geolocation preserved from
  the staged source. RTC/gamma0 with a DEM is not executed here (documented
  limitation, not a silent substitution).

Every staged input is re-verified against the acquisition manifest's SHA-256
before any output exists. Output bytes are charged to the per-cell guard and
the aggregate ledger before they are retained. The credential-free processing
manifest is written only after all outputs succeed.
"""

from __future__ import annotations

import json
import warnings
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

import numpy as np
import rasterio
from rasterio.control import GroundControlPoint
from rasterio.crs import CRS
from rasterio.errors import NotGeoreferencedWarning
from rasterio.transform import Affine

from pilot.acquisition.resources import (
    PER_CELL_LIMIT_BYTES,
    AggregateLedger,
    CellStorageGuard,
    SingleJobLock,
    StorageLimitExceeded,
    directory_bytes,
    hash_file,
)
from pilot.acquisition.workload import get_cell
from pilot.processing.errors import ProcessingError
from pilot.processing.grid import (
    TARGET_CRS,
    TargetGrid,
    aoi_mask,
    build_target_grid,
)
from pilot.processing.optical import (
    BAND_KEYS,
    DARK_SCL,
    INDEX_FORMULAS,
    KEY_TO_BAND,
    MIN_VALID_FRACTION,
    REJECT_SCL,
    SCL_NULL,
    S2Scaling,
    aggregate_band,
    compute_indices,
    joint_support,
    parse_s2_scaling,
    scl_on_band_grid,
    warp_nearest_uint8,
)
from pilot.processing.radar import (
    ABSOLUTE_CALIBRATION_CONSTANT,
    THERMAL_NOISE_SUBTRACTED,
    CalibrationGrid,
    count_noise_vectors,
    parse_calibration_xml,
    sigma0_from_dn,
)
from pilot.scoring import OPTICAL_BANDS

POLARISATIONS = ("vv", "vh")
S2_QA_KEYS = ("SCL_20m", "CLD_20m")


@dataclass(frozen=True)
class RasterLayer:
    """One decoded staged raster (single band)."""

    path: Path
    data: np.ndarray
    transform: Affine
    crs: CRS
    dtype: str

    @property
    def shape(self) -> tuple[int, int]:
        return int(self.data.shape[0]), int(self.data.shape[1])


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _record(records: list[dict], asset_key: str, sensor: str | None = None) -> dict:
    matches = [
        r
        for r in records
        if r.get("asset_key") == asset_key
        and (sensor is None or r.get("sensor") == sensor)
    ]
    if len(matches) != 1:
        raise ProcessingError(
            f"Expected exactly one staged record for {asset_key!r}, found {len(matches)}."
        )
    return matches[0]


def _staged_path(
    records: list[dict], asset_key: str, *, staging: Path, sensor: str | None = None
) -> Path:
    record = _record(records, asset_key, sensor)
    path = Path(record["output"]["path"])
    if path.is_file():
        return path
    fallback = staging / Path(record["output"]["path"]).name
    if fallback.is_file():
        return fallback
    raise ProcessingError(f"Staged input missing for {asset_key}: {record['output']['path']}")


def read_raster(path: Path) -> RasterLayer:
    """Decode one staged raster band; any driver failure stops processing."""
    try:
        with rasterio.open(path) as src:
            if src.count < 1 or src.width < 1 or src.height < 1:
                raise ProcessingError(f"{path.name} decoded to an empty raster.")
            if src.crs is None:
                raise ProcessingError(f"{path.name} has no CRS; cannot place it.")
            data = src.read(1)
            transform = src.transform
            crs = src.crs
    except ProcessingError:
        raise
    except Exception as exc:  # driver-specific error types vary by format
        raise ProcessingError(f"Cannot decode staged raster {path.name}: {exc}") from exc
    return RasterLayer(
        path=path, data=data, transform=transform, crs=crs, dtype=str(data.dtype)
    )


def _stats(values: np.ndarray, mask: np.ndarray | None = None) -> dict:
    data = values if mask is None else values[mask]
    data = np.asarray(data, dtype=np.float64)
    data = data[np.isfinite(data)]
    if data.size == 0:
        return {
            "count": 0,
            "min": None,
            "max": None,
            "mean": None,
            "std": None,
            "p50": None,
        }
    return {
        "count": int(data.size),
        "min": round(float(data.min()), 6),
        "max": round(float(data.max()), 6),
        "mean": round(float(data.mean()), 6),
        "std": round(float(data.std()), 6),
        "p50": round(float(np.percentile(data, 50)), 6),
    }


def _histogram(values: np.ndarray, mask: np.ndarray) -> dict[str, int]:
    codes, counts = np.unique(values[mask], return_counts=True)
    return {str(int(code)): int(count) for code, count in zip(codes, counts)}


def _charge(guard: CellStorageGuard, staging: Path, size: int) -> None:
    """Account staged + processed bytes against the per-cell ceiling first."""
    combined = directory_bytes(staging) + guard.used_bytes + size
    if combined > PER_CELL_LIMIT_BYTES:
        raise StorageLimitExceeded(
            f"Writing {size} bytes would take the cell to {combined} bytes, over "
            f"the {PER_CELL_LIMIT_BYTES}-byte per-cell limit."
        )
    guard.account(size)


def _write_raster(
    path: Path,
    arrays: list[np.ndarray],
    *,
    band_names: Sequence[str],
    dtype: str,
    crs: str | None,
    transform: Affine,
    guard: CellStorageGuard,
    staging: Path,
    ledger: AggregateLedger | None,
    gcps: list | None = None,
    gcp_crs: str | None = None,
    nodata: float | None = None,
) -> dict:
    """Write one GeoTIFF, charging its bytes before it is retained."""
    if len(arrays) != len(band_names):
        raise ProcessingError(f"{path.name}: bands and names disagree.")
    shape = arrays[0].shape
    if any(array.shape != shape for array in arrays):
        raise ProcessingError(f"{path.name}: band shapes disagree.")
    tmp = path.with_name(path.name + ".part")
    profile: dict = {
        "driver": "GTiff",
        "height": int(shape[0]),
        "width": int(shape[1]),
        "count": len(arrays),
        "dtype": dtype,
        "transform": transform,
        "tiled": True,
        "blockxsize": 256,
        "blockysize": 256,
        "compress": "deflate",
    }
    if crs is not None:
        profile["crs"] = crs
    if nodata is not None:
        profile["nodata"] = nodata
    if dtype == "float32":
        profile["predictor"] = 3
    gcps_carried = False
    try:
        # Radar-geometry outputs deliberately carry no geotransform: GDAL warns
        # about the identity matrix, but "no geotransform + GCPs" is exactly the
        # intended representation of ground-range pixels.
        with warnings.catch_warnings():
            if crs is None:
                warnings.simplefilter("ignore", NotGeoreferencedWarning)
            with rasterio.open(tmp, "w", **profile) as dst:
                for index, (array, name) in enumerate(zip(arrays, band_names), start=1):
                    dst.write(np.asarray(array, dtype=dtype), index)
                    dst.set_band_description(index, name)
                if gcps:
                    try:
                        dst.gcps = (gcps, CRS.from_user_input(gcp_crs) if gcp_crs else None)
                        gcps_carried = True
                    except Exception:  # noqa: BLE001 - fall back to manifest georeference
                        gcps_carried = False
        size = tmp.stat().st_size
        _charge(guard, staging, size)
        if ledger is not None:
            # Replacing a retained output must not inflate the ledger: give
            # the previous bytes back first so usage stays a current-state
            # total (charged once per retained byte set, not once per run).
            if path.is_file():
                previous = path.stat().st_size
                if previous:
                    ledger.subtract(previous)
            ledger.account(size)
        tmp.replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return {
        "name": path.name,
        "path": str(path),
        "bands": list(band_names),
        "dtype": dtype,
        "size_bytes": int(size),
        "sha256": hash_file(path),
        "crs": crs,
        "transform": [float(v) for v in tuple(transform)[:6]],
        "gcps_carried": bool(gcps_carried),
    }


def _verify_inputs(records: list[dict], staging: Path) -> list[dict]:
    """Re-hash every staged subset against the acquisition manifest."""
    if not records:
        raise ProcessingError("Acquisition manifest carries no records.")
    verified: list[dict] = []
    for record in records:
        asset_key = record.get("asset_key", "<unknown>")
        path = _staged_path_path(record, staging)
        expected_size = record["output"]["size_bytes"]
        actual_size = path.stat().st_size
        if actual_size != expected_size:
            raise ProcessingError(
                f"{asset_key}: staged size {actual_size} != recorded {expected_size}."
            )
        digest = hash_file(path)
        if digest != record["output"]["sha256"]:
            raise ProcessingError(
                f"{asset_key}: staged SHA-256 disagrees with the acquisition "
                "manifest; refusing to process modified inputs."
            )
        verified.append(
            {
                "asset_key": asset_key,
                "sensor": record.get("sensor"),
                "kind": record.get("kind"),
                "product_name": record.get("product_name"),
                "item_id": record.get("item_id"),
                "acquisition_date": record.get("acquisition_date"),
                "uri": record.get("uri"),
                "path": str(path),
                "size_bytes": int(actual_size),
                "sha256": digest,
            }
        )
    return verified


def _staged_path_path(record: dict, staging: Path) -> Path:
    path = Path(record["output"]["path"])
    if path.is_file():
        return path
    fallback = staging / Path(record["output"]["path"]).name
    if fallback.is_file():
        return fallback
    raise ProcessingError(
        f"Staged input missing for {record.get('asset_key')}: {record['output']['path']}"
    )


def _subset_aoi_window(record: dict, staged_shape: tuple[int, int]) -> tuple[int, int, int, int]:
    """AOI window of one S1 subset, expressed in staged-subset pixel offsets.

    The acquisition window is recorded in original-product pixel coordinates;
    subtracting the tile-block origin places it inside the staged subset, and
    the result must fit the decoded array exactly.
    """
    try:
        window = record["window"]
        block = record["block"]
        grid = record["grid"]
        col_min = int(window["col_min"])
        col_max = int(window["col_max"])
        row_min = int(window["row_min"])
        row_max = int(window["row_max"])
        col_off = col_min - int(block["col0"]) * int(grid["tile_w"])
        row_off = row_min - int(block["row0"]) * int(grid["tile_h"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ProcessingError(
            f"Missing or malformed window/block/grid provenance for "
            f"{record.get('asset_key')}."
        ) from exc
    width = col_max - col_min
    height = row_max - row_min
    if width <= 0 or height <= 0:
        raise ProcessingError("Acquisition window has no extent.")
    if col_off < 0 or row_off < 0:
        raise ProcessingError("Acquisition window falls outside the staged subset.")
    if col_off + width > staged_shape[1] or row_off + height > staged_shape[0]:
        raise ProcessingError(
            "Acquisition window does not fit the staged subset; refusing to clip."
        )
    return col_off, row_off, width, height


def _tiepoint_consistent(entry: dict) -> bool:
    """Subset GCP frame must line up with the calibration LUT origin.

    The staged subset carries the source product's tiepoints shifted by
    the block origin, so the smallest GCP column plus the block's pixel
    offset must return to (approximately) the product's first column.
    """
    if not entry["gcps"]:
        return False
    min_col = min(g.col for g in entry["gcps"])
    return abs(min_col + entry["origin_col"]) <= 1.0


def _decode_optical(
    records: list[dict], staging: Path, grid: TargetGrid, in_aoi: np.ndarray
) -> dict:
    """The approved optical chain for one acquired Sentinel-2 acquisition.

    Scaling is decoded exactly once from the pinned MTD, SCL is masked before
    resampling, the six analysis bands are aggregated onto the frozen lattice
    with their valid-footprint fractions, joint support is evaluated at the
    predeclared 0.80 minimum, and NDWI/MNDWI/NDVI are computed on the jointly
    valid mask. Pure decode: nothing is written here.
    """
    dst_shape = (grid.height, grid.width)

    # --- Sentinel-2 scaling, decoded exactly once from the pinned MTD ---
    scaling_path = _staged_path(records, "product_metadata", staging=staging)
    scaling: S2Scaling = parse_s2_scaling(
        scaling_path.read_text(encoding="utf-8", errors="replace")
    )

    # --- optical: mask, decode, warp, joint support, indices ---
    scl_layer = read_raster(_staged_path(records, "SCL_20m", staging=staging))
    if scl_layer.dtype != "uint8":
        raise ProcessingError(f"SCL layer is {scl_layer.dtype}, expected uint8.")
    scl_target = warp_nearest_uint8(
        scl_layer.data,
        scl_layer.transform,
        scl_layer.crs,
        grid.transform,
        TARGET_CRS,
        dst_shape,
    )
    warped: dict[str, np.ndarray] = {}
    fractions: dict[str, np.ndarray] = {}
    band_decoded: dict[str, dict] = {}
    for key in BAND_KEYS:
        layer = read_raster(_staged_path(records, key, staging=staging))
        if not np.issubdtype(layer.data.dtype, np.integer):
            raise ProcessingError(
                f"{key} decoded as {layer.data.dtype}; integer DN expected."
            )
        scl_on_band = scl_on_band_grid(
            scl_layer.data, scl_layer.transform, layer.transform, layer.shape
        )
        warped[key], fractions[key] = aggregate_band(
            layer.data,
            scl_on_band,
            scaling,
            key,
            src_transform=layer.transform,
            src_crs=layer.crs,
            dst_transform=grid.transform,
            dst_crs=TARGET_CRS,
            dst_shape=dst_shape,
        )
        band_decoded[key] = {
            "path": str(layer.path),
            "dtype": layer.dtype,
            "shape": list(layer.shape),
            "crs": str(layer.crs),
        }
    joint, worst_fraction = joint_support(fractions, scl_target, in_aoi)
    bands_on_target = {KEY_TO_BAND[key]: warped[key] for key in BAND_KEYS}
    reflectance = np.stack(
        [
            np.where(joint, bands_on_target[name], np.nan).astype(np.float32)
            for name in OPTICAL_BANDS
        ]
    )
    indices = compute_indices(bands_on_target, joint)
    return {
        "scaling": scaling,
        "scl_target": scl_target,
        "warped": warped,
        "fractions": fractions,
        "band_decoded": band_decoded,
        "joint": joint,
        "worst_fraction": worst_fraction,
        "reflectance": reflectance,
        "indices": indices,
    }


def _write_optical_rasters(
    output: Path,
    decoded: dict,
    *,
    grid: TargetGrid,
    in_aoi: np.ndarray,
    guard: CellStorageGuard,
    staging: Path,
    ledger: AggregateLedger | None,
) -> list[dict]:
    """Write the four optical rasters of one acquisition, each charged first."""
    reflectance = decoded["reflectance"]
    indices = decoded["indices"]
    fractions = decoded["fractions"]
    scl_target = decoded["scl_target"]
    joint = decoded["joint"]
    outputs: list[dict] = []
    outputs.append(
        _write_raster(
            output / "S2_reflectance_20m.tif",
            [reflectance[index] for index in range(len(OPTICAL_BANDS))],
            band_names=OPTICAL_BANDS,
            dtype="float32",
            crs=TARGET_CRS,
            transform=Affine(*grid.transform),
            guard=guard,
            staging=staging,
            ledger=ledger,
        )
    )
    outputs.append(
        _write_raster(
            output / "S2_indices_20m.tif",
            [indices[name] for name in ("NDWI", "MNDWI", "NDVI")],
            band_names=("NDWI", "MNDWI", "NDVI"),
            dtype="float32",
            crs=TARGET_CRS,
            transform=Affine(*grid.transform),
            guard=guard,
            staging=staging,
            ledger=ledger,
        )
    )
    outputs.append(
        _write_raster(
            output / "S2_valid_fraction_20m.tif",
            [fractions[key] for key in BAND_KEYS],
            band_names=OPTICAL_BANDS,
            dtype="float32",
            crs=TARGET_CRS,
            transform=Affine(*grid.transform),
            guard=guard,
            staging=staging,
            ledger=ledger,
        )
    )
    outputs.append(
        _write_raster(
            output / "S2_quality_20m.tif",
            [
                scl_target,
                (scl_target == DARK_SCL).astype(np.uint8),
                joint.astype(np.uint8),
                in_aoi.astype(np.uint8),
            ],
            band_names=("SCL", "dark_flag", "joint_valid", "in_aoi"),
            dtype="uint8",
            crs=TARGET_CRS,
            transform=Affine(*grid.transform),
            guard=guard,
            staging=staging,
            ledger=ledger,
        )
    )
    return outputs


def _decode_sigma0(records: list[dict], staging: Path) -> dict:
    """Calibration LUT -> linear power -> dB in radar geometry for one look.

    The staged subset is tile-granular (it keeps whole 1024 px tiles plus
    a processing margin), so it is clipped back to the acquisition window
    that covers the approved AOI before anything is retained; the carried
    tiepoints are re-expressed in the cropped frame.
    """
    radar: dict[str, dict] = {}
    for pol in POLARISATIONS:
        record = _record(records, pol, "S1")
        layer_path = _staged_path_path(record, staging)
        try:
            with rasterio.open(layer_path) as src:
                dn = src.read(1)
                gcps, gcp_crs = src.gcps
        except Exception as exc:  # noqa: BLE001 - decoder failures stop the run
            raise ProcessingError(f"Cannot decode S1 {pol}: {exc}") from exc
        calibration = parse_calibration_xml(
            _staged_path(
                records, f"schema-calibration-{pol}", staging=staging, sensor="S1"
            ).read_text(encoding="utf-8", errors="replace")
        )
        col_off, row_off, crop_w, crop_h = _subset_aoi_window(record, dn.shape)
        staged_shape = [int(dn.shape[0]), int(dn.shape[1])]
        dn = dn[row_off : row_off + crop_h, col_off : col_off + crop_w]
        gcps = [
            GroundControlPoint(
                row=g.row - row_off,
                col=g.col - col_off,
                x=g.x,
                y=g.y,
                z=g.z,
                id=g.id,
                info=g.info,
            )
            for g in gcps
        ]
        origin_col = (
            int(record["block"]["col0"]) * int(record["grid"]["tile_w"]) + col_off
        )
        origin_row = (
            int(record["block"]["row0"]) * int(record["grid"]["tile_h"]) + row_off
        )
        linear, db = sigma0_from_dn(
            dn, calibration, origin_col=origin_col, origin_row=origin_row
        )
        radar[pol] = {
            "dn_shape": list(dn.shape),
            "linear": linear,
            "db": db,
            "gcps": list(gcps),
            "gcrs": str(gcp_crs) if gcp_crs else None,
            "calibration": calibration,
            "origin_col": origin_col,
            "origin_row": origin_row,
            "aoi_clip": {
                "staged_shape": staged_shape,
                "col_off": col_off,
                "row_off": row_off,
                "width": crop_w,
                "height": crop_h,
            },
            "record": record,
        }
    if radar["vv"]["dn_shape"] != radar["vh"]["dn_shape"]:
        raise ProcessingError("VV and VH subsets have different shapes.")
    return radar


def _write_sigma0_rasters(
    output: Path,
    radar: dict,
    *,
    guard: CellStorageGuard,
    staging: Path,
    ledger: AggregateLedger | None,
) -> list[dict]:
    """Write the preserved sigma nought rasters (radar geometry, GCPs)."""
    first = radar["vv"]
    linear_stack = np.stack([radar["vv"]["linear"], radar["vh"]["linear"]])
    db_stack = np.stack([radar["vv"]["db"], radar["vh"]["db"]])
    identity = Affine.identity()
    outputs: list[dict] = []
    outputs.append(
        _write_raster(
            output / "S1_sigma0_linear.tif",
            [linear_stack[0], linear_stack[1]],
            band_names=("VV", "VH"),
            dtype="float32",
            crs=None,
            transform=identity,
            guard=guard,
            staging=staging,
            ledger=ledger,
            gcps=first["gcps"],
            gcp_crs=first["gcrs"],
        )
    )
    outputs.append(
        _write_raster(
            output / "S1_sigma0_db.tif",
            [db_stack[0], db_stack[1]],
            band_names=("VV", "VH"),
            dtype="float32",
            crs=None,
            transform=identity,
            guard=guard,
            staging=staging,
            ledger=ledger,
            gcps=first["gcps"],
            gcp_crs=first["gcrs"],
        )
    )
    return outputs


def process_cell(
    cell_id: str,
    *,
    acquisition_manifest: str | Path,
    staging_dir: str | Path,
    output_dir: str | Path,
    provenance_path: str | Path,
    ledger_path: str | Path | None = None,
    aoi: Sequence[float] | None = None,
    lock_path: str | Path | None = None,
) -> dict:
    """Process one acquired cell into unified features + a processing manifest.

    ``aoi`` overrides the manifest bounds only when the caller explicitly
    vouches for a sub-AOI (tests, approved sub-AOI work); the default path
    requires the manifest AOI to equal the approved cell bbox.
    """
    cell = get_cell(cell_id)
    staging = Path(staging_dir)
    output = Path(output_dir)
    manifest_path = Path(acquisition_manifest)
    if not manifest_path.is_file():
        raise ProcessingError(f"Acquisition manifest not found: {manifest_path}")
    acquisition = json.loads(manifest_path.read_text(encoding="utf-8"))
    if acquisition.get("cell_id") != cell_id:
        raise ProcessingError(
            f"Manifest cell {acquisition.get('cell_id')!r} != {cell_id!r}."
        )
    records = acquisition.get("records") or []

    if aoi is not None:
        aoi_bounds = tuple(float(v) for v in aoi)
        aoi_source = "caller_override"
    else:
        manifest_aoi = tuple(float(v) for v in acquisition.get("aoi_bounds_wgs84", []))
        if manifest_aoi != tuple(cell.bbox):
            raise ProcessingError(
                "Acquisition manifest AOI differs from the approved cell AOI."
            )
        aoi_bounds = manifest_aoi
        aoi_source = "acquisition_manifest"

    output.mkdir(parents=True, exist_ok=True)
    provenance = Path(provenance_path)
    provenance.parent.mkdir(parents=True, exist_ok=True)
    guard = CellStorageGuard(output)
    ledger = AggregateLedger(ledger_path) if ledger_path is not None else None
    lock = SingleJobLock(
        Path(lock_path) if lock_path is not None else staging.parent.parent / "single_job.lock"
    )

    with lock:
        inputs = _verify_inputs(records, staging)
        acquisition_sha = hash_file(manifest_path)

        # --- frozen target lattice and AOI mask ---
        grid = build_target_grid(aoi_bounds)
        in_aoi = aoi_mask(grid, aoi_bounds)

        # --- optical: scaling decoded once, mask, decode, warp, indices ---
        optical = _decode_optical(records, staging, grid, in_aoi)
        scaling = optical["scaling"]
        scl_target = optical["scl_target"]
        joint = optical["joint"]
        worst_fraction = optical["worst_fraction"]
        reflectance = optical["reflectance"]
        indices = optical["indices"]
        band_decoded = optical["band_decoded"]

        # --- radar: calibration LUT -> linear power -> dB (radar geometry) ---
        radar = _decode_sigma0(records, staging)

        # --- outputs (each charged to guard + ledger before retention) ---
        outputs: list[dict] = []
        outputs.extend(
            _write_optical_rasters(
                output,
                optical,
                grid=grid,
                in_aoi=in_aoi,
                guard=guard,
                staging=staging,
                ledger=ledger,
            )
        )
        outputs.extend(
            _write_sigma0_rasters(
                output,
                radar,
                guard=guard,
                staging=staging,
                ledger=ledger,
            )
        )

        # --- QC -------------------------------------------------------------
        pixels_in_aoi = int(in_aoi.sum())
        joint_pixels = int(joint.sum())
        rejected_pixels = int((in_aoi & np.isin(scl_target, tuple(sorted(REJECT_SCL)))).sum())
        support_short = int(
            (in_aoi
             & ~np.isin(scl_target, tuple(sorted(REJECT_SCL)))
             & (scl_target != SCL_NULL)
             & (worst_fraction < MIN_VALID_FRACTION)).sum()
        )
        s2_dates = sorted(
            {
                r.get("acquisition_date", "")
                for r in records
                if r.get("sensor") == "S2" and r.get("kind") == "s2_band"
            }
        )
        s1_items = sorted(
            {
                r.get("item_id", "")
                for r in records
                if r.get("sensor") == "S1" and r.get("kind") == "s1_measurement"
            }
        )
        complete = sum(
            1 for o in outputs if o.get("sha256") and o.get("size_bytes") and o.get("bands")
        )
        qc = {
            "engineering": {
                "input_integrity": {
                    "verified_files": len(inputs),
                    "recorded_files": len(records),
                    "all_sha256_match": len(inputs) == len(records),
                    "acquisition_manifest_sha256": acquisition_sha,
                },
                "grid_contract": {
                    "passed": True,
                    "crs": grid.crs,
                    "resolution_m": 20,
                    "lattice": "integer-metre 20 m edges validated by GridSpec",
                    "width": grid.width,
                    "height": grid.height,
                    "extent": list(grid.extent),
                },
                "scaling_applied_once": scaling.as_dict(),
                "masking": {
                    "reject_classes": sorted(REJECT_SCL),
                    "dark_class_flagged": DARK_SCL,
                    "scl_resampling": "nearest (categorical)",
                    "scl_histogram_in_aoi": _histogram(scl_target, in_aoi),
                    "rejected_pixels_in_aoi": rejected_pixels,
                },
                "support": {
                    "min_valid_fraction": MIN_VALID_FRACTION,
                    "pixels_in_aoi": pixels_in_aoi,
                    "joint_valid_pixels": joint_pixels,
                    "joint_valid_fraction_of_aoi": round(
                        joint_pixels / pixels_in_aoi, 6
                    )
                    if pixels_in_aoi
                    else 0.0,
                    "support_below_threshold_pixels": support_short,
                    "worst_fraction_stats": _stats(worst_fraction, in_aoi),
                },
                "band_stats_on_joint_valid": {
                    name: _stats(reflectance[index], joint)
                    for index, name in enumerate(OPTICAL_BANDS)
                },
                "index_stats": {name: _stats(values) for name, values in indices.items()},
                "s1_calibration": {
                    pol: {
                        "lattice": radar[pol]["calibration"].as_dict(),
                        "origin_col": radar[pol]["origin_col"],
                        "origin_row": radar[pol]["origin_row"],
                        "subset_shape": radar[pol]["dn_shape"],
                        "aoi_clip": radar[pol]["aoi_clip"],
                        "linear_stats": _stats(radar[pol]["linear"]),
                        "db_stats": _stats(radar[pol]["db"]),
                        "tiepoint_origin_consistent": _tiepoint_consistent(radar[pol]),
                    }
                    for pol in POLARISATIONS
                },
                "provenance_completeness_pct": round(100.0 * complete / len(outputs), 3)
                if outputs
                else 0.0,
                "outputs_written": len(outputs),
            },
            "report_only_flags": {
                "usable_observations": {
                    "s2_acquisitions": len(s2_dates),
                    "s1_looks": len(s1_items),
                    "minimum": 3,
                    "flagged": len(s2_dates) < 3 or len(s1_items) < 3,
                    "rule": "G7 usable-observation floor: report, do not pass/fail",
                }
            },
            "scientific_validation": {
                "performed": False,
                "reason": (
                    "One cell with one S2 scene and one S1 look, no reference "
                    "labels: no accuracy, national or causal claim is made. "
                    "G7 route tolerances require the second route."
                ),
            },
        }

        staged_bytes = directory_bytes(staging)
        processed_bytes = directory_bytes(output)
        manifest = {
            "schema_version": 1,
            "cell_id": cell_id,
            "generated_at_utc": _now(),
            "source_acquisition_manifest": {
                "path": str(manifest_path),
                "sha256": acquisition_sha,
            },
            "recipe": {
                "target_grid": grid.as_dict(),
                "aoi_bounds_wgs84": list(aoi_bounds),
                "aoi_source": aoi_source,
                "aoi_mask_rule": "pixel centre inside AOI bounds (positive-area pixels)",
                "aoi_mask_pixels": pixels_in_aoi,
                "s2_scaling": scaling.as_dict(),
                "scl": {
                    "reject_classes": sorted(REJECT_SCL),
                    "dark_class_flagged": DARK_SCL,
                    "note": "SCL governs pixel validity; scene cloud percent and the staged CLD layer are planning indicators only",
                },
                "support": {
                    "min_valid_fraction": MIN_VALID_FRACTION,
                    "aggregation": "valid-pixel weighted sum over contributing source pixels",
                },
                "indices": dict(INDEX_FORMULAS),
                "s1": {
                    "formula": "sigma0 = (DN / sigmaNought)^2 ; dB = 10*log10(sigma0)",
                    "absolute_calibration_constant": ABSOLUTE_CALIBRATION_CONSTANT,
                    "lattice_sampling": "bilinear over the calibration vector grid",
                    "thermal_noise_subtracted": THERMAL_NOISE_SUBTRACTED,
                    "thermal_noise_note": (
                        "Noise annotations are staged but not applied: whether the "
                        "archived COG already carries noise treatment is not "
                        "established, and a second correction is forbidden"
                    ),
                    "rtc_gamma0": "not executed (no RTC engine or DEM in this workspace)",
                    "output_geometry": "radar ground-range; tiepoints preserved in staged source",
                    "aoi_clip": (
                        "the tile-granular staged subset is cropped to the "
                        "acquisition window covering the approved AOI, and the "
                        "carried tiepoints are re-expressed in the cropped frame"
                    ),
                },
            },
            "inputs": inputs,
            "decoded_bands": band_decoded,
            "outputs": outputs,
            "qc": qc,
            "storage": {
                "staged_bytes": staged_bytes,
                "processed_bytes": processed_bytes,
                "cell_total_bytes": staged_bytes + processed_bytes,
                "per_cell_limit_bytes": PER_CELL_LIMIT_BYTES,
                "aggregate_used_bytes": ledger.used_bytes if ledger else None,
                "aggregate_limit_bytes": ledger.limit_bytes if ledger else None,
                "hard_filesystem_cap_enforced": False,
                "note": (
                    "No hard filesystem cap exists on this host: the fixed-volume "
                    "option was abandoned by decision. Enforcement is repo-side "
                    "(per-cell guard, aggregate ledger, disk-free checks) only."
                ),
            },
            "limitations": [
                "Radiometric terrain correction (gamma nought) with the pinned "
                "GLO-30 2024_1 DEM was not executed: no RTC engine or DEM is "
                "available in this workspace. Sentinel-1 features are calibrated "
                "linear sigma nought in dB in radar ground-range geometry.",
                "Thermal-noise subtraction was not applied (noise annotations "
                "staged): double-correction risk is unresolved for this product.",
                "One S2 scene and one S1 look: below the G7 usable-observation "
                "floor of 3, recorded as a report-only flag.",
                "A single cell cannot support national accuracy, trend or "
                "causal claims; scientific validation awaits reference labels "
                "and the second route.",
                "No hard filesystem cap exists on this host (documented "
                "limitation; repo-side guards only).",
            ],
        }
        provenance.write_text(
            json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )
        return manifest


def process_sigma0(
    cell_id: str,
    *,
    acquisition_manifest: str | Path,
    staging_dir: str | Path,
    output_dir: str | Path,
    provenance_path: str | Path,
    ledger_path: str | Path | None = None,
    aoi: Sequence[float] | None = None,
    lock_path: str | Path | None = None,
) -> dict:
    """Process one acquired Sentinel-1 look into preserved sigma nought.

    The radar half of ``process_cell`` as its own entry point (Task 22): the
    same staged-input verification, calibration recipe, acquisition-window
    clip and storage controls, writing only the VV/VH linear and dB sigma
    nought rasters plus a radar-only processing manifest. The gamma-nought
    stage consumes these rasters exactly as it consumed the Task 20 outputs,
    so every acquired datatake keeps the full sigma -> gamma provenance chain.
    """
    cell = get_cell(cell_id)
    staging = Path(staging_dir)
    output = Path(output_dir)
    manifest_path = Path(acquisition_manifest)
    if not manifest_path.is_file():
        raise ProcessingError(f"Acquisition manifest not found: {manifest_path}")
    acquisition = json.loads(manifest_path.read_text(encoding="utf-8"))
    if acquisition.get("cell_id") != cell_id:
        raise ProcessingError(
            f"Manifest cell {acquisition.get('cell_id')!r} != {cell_id!r}."
        )
    records = acquisition.get("records") or []

    if aoi is not None:
        aoi_bounds = tuple(float(v) for v in aoi)
        aoi_source = "caller_override"
    else:
        manifest_aoi = tuple(float(v) for v in acquisition.get("aoi_bounds_wgs84", []))
        if manifest_aoi != tuple(cell.bbox):
            raise ProcessingError(
                "Acquisition manifest AOI differs from the approved cell AOI."
            )
        aoi_bounds = manifest_aoi
        aoi_source = "acquisition_manifest"

    output.mkdir(parents=True, exist_ok=True)
    provenance = Path(provenance_path)
    provenance.parent.mkdir(parents=True, exist_ok=True)
    guard = CellStorageGuard(output)
    ledger = AggregateLedger(ledger_path) if ledger_path is not None else None
    lock = SingleJobLock(
        Path(lock_path) if lock_path is not None
        else staging.parent.parent / "single_job.lock"
    )

    with lock:
        inputs = _verify_inputs(records, staging)
        acquisition_sha = hash_file(manifest_path)

        grid = build_target_grid(aoi_bounds)
        in_aoi = aoi_mask(grid, aoi_bounds)

        radar = _decode_sigma0(records, staging)
        outputs = _write_sigma0_rasters(
            output, radar, guard=guard, staging=staging, ledger=ledger
        )

        s1_items = sorted(
            {
                r.get("item_id", "")
                for r in records
                if r.get("sensor") == "S1" and r.get("kind") == "s1_measurement"
            }
        )
        complete = sum(
            1 for o in outputs if o.get("sha256") and o.get("size_bytes") and o.get("bands")
        )
        qc = {
            "engineering": {
                "input_integrity": {
                    "verified_files": len(inputs),
                    "recorded_files": len(records),
                    "all_sha256_match": len(inputs) == len(records),
                    "acquisition_manifest_sha256": acquisition_sha,
                },
                "grid_contract": {
                    "passed": True,
                    "crs": grid.crs,
                    "resolution_m": 20,
                    "lattice": "integer-metre 20 m edges validated by GridSpec",
                    "width": grid.width,
                    "height": grid.height,
                    "extent": list(grid.extent),
                },
                "s1_calibration": {
                    pol: {
                        "lattice": radar[pol]["calibration"].as_dict(),
                        "origin_col": radar[pol]["origin_col"],
                        "origin_row": radar[pol]["origin_row"],
                        "subset_shape": radar[pol]["dn_shape"],
                        "aoi_clip": radar[pol]["aoi_clip"],
                        "linear_stats": _stats(radar[pol]["linear"]),
                        "db_stats": _stats(radar[pol]["db"]),
                        "tiepoint_origin_consistent": _tiepoint_consistent(radar[pol]),
                    }
                    for pol in POLARISATIONS
                },
                "provenance_completeness_pct": round(100.0 * complete / len(outputs), 3)
                if outputs
                else 0.0,
                "outputs_written": len(outputs),
            },
            "report_only_flags": {
                "usable_observations": {
                    "scope": "records_in_this_manifest",
                    "s2_acquisitions": 0,
                    "s1_looks": len(s1_items),
                    "minimum": 3,
                    "flagged": len(s1_items) < 3,
                    "rule": "G7 usable-observation floor: report, do not pass/fail",
                }
            },
            "scientific_validation": {
                "performed": False,
                "reason": (
                    "No reference labels: no accuracy, national or causal claim "
                    "is made from this radar-only stage; G7 route tolerances "
                    "require the second route."
                ),
            },
        }

        staged_bytes = directory_bytes(staging)
        processed_bytes = directory_bytes(output)
        manifest = {
            "schema_version": 1,
            "cell_id": cell_id,
            "stage": "sigma0",
            "generated_at_utc": _now(),
            "source_acquisition_manifest": {
                "path": str(manifest_path),
                "sha256": acquisition_sha,
            },
            "recipe": {
                "target_grid": grid.as_dict(),
                "aoi_bounds_wgs84": list(aoi_bounds),
                "aoi_source": aoi_source,
                "aoi_mask_rule": "pixel centre inside AOI bounds (positive-area pixels)",
                "s1": {
                    "formula": "sigma0 = (DN / sigmaNought)^2 ; dB = 10*log10(sigma0)",
                    "absolute_calibration_constant": ABSOLUTE_CALIBRATION_CONSTANT,
                    "lattice_sampling": "bilinear over the calibration vector grid",
                    "thermal_noise_subtracted": THERMAL_NOISE_SUBTRACTED,
                    "thermal_noise_note": (
                        "Noise annotations are staged but not applied: whether the "
                        "archived COG already carries noise treatment is not "
                        "established, and a second correction is forbidden"
                    ),
                    "output_geometry": (
                        "radar ground-range; tiepoints preserved in staged source"
                    ),
                    "aoi_clip": (
                        "the tile-granular staged subset is cropped to the "
                        "acquisition window covering the approved AOI, and the "
                        "carried tiepoints are re-expressed in the cropped frame"
                    ),
                    "rtc_gamma0": (
                        "executed by the separate gamma-nought stage "
                        "(pilot.processing.rtc.process_rtc) against these "
                        "preserved outputs"
                    ),
                },
            },
            "inputs": inputs,
            "outputs": outputs,
            "qc": qc,
            "storage": {
                "staged_bytes": staged_bytes,
                "processed_bytes": processed_bytes,
                "cell_total_bytes": staged_bytes + processed_bytes,
                "per_cell_limit_bytes": PER_CELL_LIMIT_BYTES,
                "aggregate_used_bytes": ledger.used_bytes if ledger else None,
                "aggregate_limit_bytes": ledger.limit_bytes if ledger else None,
                "hard_filesystem_cap_enforced": False,
                "note": (
                    "No hard filesystem cap exists on this host: the fixed-volume "
                    "option was abandoned by decision. Enforcement is repo-side "
                    "(per-cell guard, aggregate ledger, disk-free checks) only."
                ),
            },
            "limitations": [
                "Radar-only stage: no optical products are written here; the "
                "optical chain lives in process_cell and the stack stage.",
                "Thermal-noise subtraction was not applied (noise annotations "
                "staged): double-correction risk is unresolved for this product.",
                "This manifest covers a single Sentinel-1 datatake: the cell-"
                "level G7 usable-observation floor of 3 acquisitions across at "
                "least 2 bins per sensor is assessed across all acquired "
                "manifests by the stack stage and reported, not passed here.",
                "A single cell cannot support national accuracy, trend or "
                "causal claims; scientific validation awaits reference labels "
                "and the second route.",
                "No hard filesystem cap exists on this host (documented "
                "limitation; repo-side guards only).",
            ],
        }
        provenance.write_text(
            json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )
        return manifest
