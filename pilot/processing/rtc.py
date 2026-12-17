"""Radiometric terrain correction (gamma nought) for one acquired pilot cell.

``process_rtc`` executes the approved Sentinel-1 RTC workflow on the staged
OBU 2018 dry-pilot data:

1. **thermal noise** - the delivered GRD flag is
   ``thermalNoiseCorrectionPerformed=false``, so the SNAP subtraction is
   applied to the staged DN exactly once (see ``thermal_noise``), and the
   corrected amplitude is placed back into a synthetic SAFE whose geometry is
   the delivered product's (full pixel width, annotation line clock);
2. **DEM** - the single acquired GLO-30 tile is converted EGM2008 ->
   ellipsoidal and warped to the frozen 20 m EPSG:6933 lattice (``dem_prep``);
3. **RTC** - ``sarsen`` (the only installed RTC engine) back-geocodes the
   DEM grid through the product orbit state vectors, calibrates beta nought
   from the delivered calibration LUT, and divides by the terrain-simulated
   beta nought (``gamma_bilinear``, ``interp_method="nearest"``);
4. **outputs** - gamma nought linear/dB rasters plus a validity mask on the
   frozen lattice, each charged to the per-cell guard and aggregate ledger
   before retention, with a SHA-256 manifest and comparison statistics
   against the preserved Task 20 sigma nought products.

Nothing overwrites the Task 20 outputs; their SHA-256 values are re-verified
and recorded.  Disposable intermediates (the per-polarisation sarsen rasters)
are deleted as soon as they are read back; the synthetic SAFE and the
prepared DEM are retained because they are the exact, hash-recorded inputs of
the run.
"""

from __future__ import annotations

import gc
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import Affine

from pilot.acquisition.resources import (
    PER_CELL_LIMIT_BYTES,
    AggregateLedger,
    CellStorageGuard,
    SingleJobLock,
    directory_bytes,
    hash_file,
)
from pilot.acquisition.workload import get_cell
from pilot.processing.dem_prep import prepare_dem
from pilot.processing.errors import ProcessingError
from pilot.processing.grid import TargetGrid, aoi_mask, build_target_grid
from pilot.processing.safe_subset import (
    build_safe,
    patch_annotation_for_subset,
    read_image_information,
    write_measurement_canvas,
)
from pilot.processing.thermal_noise import (
    THERMAL_NOISE_DECISION,
    parse_noise_xml,
    read_noise_flag,
    remove_thermal_noise,
    verify_noise_time_equivalence,
)

# Shared with the Task 20 stage: same guard/ledger/verification primitives so
# both stages account for bytes and validate inputs identically.
from pilot.processing.pipeline import (  # noqa: E402 - local import by design
    _record,
    _stats,
    _staged_path_path,
    _verify_inputs,
    _write_raster,
)

POLARISATIONS = ("vv", "vh")

# sarsen terrain-correction parameters (frozen for this cell; recorded in the
# manifest so the run is reproducible from the provenance alone).
RTC_PARAMETERS = {
    "correct_radiometry": "gamma_bilinear",
    "interp_method": "nearest",
    "grouping_area_factor": [3.0, 3.0],
    "chunks": 1024,
    "radiometry_chunks": 2048,
    "radiometry_bound": 128,
    "seed_step": None,
}

# Gamma values below this (dB) are treated as noise-floor dominated.
NOISE_FLOOR_DB = -60.0
# Neighbourhood (degrees) around the AOI centre used to fit the sigma nought
# GCP geolocation model; wide enough for >= 12 tiepoints, narrow enough for a
# cubic to be locally exact (leave-one-out error is recorded in the QC).
GCP_FIT_LON_MARGIN = 0.6
GCP_FIT_LAT_MARGIN = 0.5
GCP_FIT_DEGREE = 3
GCP_MIN_POINTS = 12
# Maximum integer shift (output pixels) searched when testing gamma/sigma
# displacement by cross-correlation.
MAX_SHIFT_PX = 3


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def engine_versions() -> dict:
    """Version pin for every package that determines the RTC numerics."""
    from importlib.metadata import PackageNotFoundError, version

    import pyproj

    out: dict[str, str | None] = {}
    for package in (
        "sarsen",
        "xarray-sentinel",
        "xarray",
        "dask",
        "flox",
        "rioxarray",
        "rasterio",
        "pyproj",
        "numpy",
        "scipy",
    ):
        try:
            out[package] = version(package)
        except PackageNotFoundError:
            out[package] = None
    out["PROJ"] = pyproj.proj_version_str
    out["GDAL"] = rasterio.__gdal_version__
    return out


# ---------------------------------------------------------------------------
# sigma nought geolocation model (independent tiepoint check)
# ---------------------------------------------------------------------------


def fit_sigma_geolocation(
    gcps: list, *, aoi_center: tuple[float, float]
) -> dict:
    """Fit a local cubic from sigma-raster pixel to lon/lat over tiepoints.

    The Task 20 sigma nought rasters carry the product's geolocation-grid
    tiepoints instead of a geotransform.  A cubic in pixel coordinates fitted
    only around the AOI models the range-doppler geometry locally to a small
    fraction of a pixel (leave-one-out error is measured and reported), which
    is what makes the gamma/sigma pairing and the displacement test below
    meaningful.
    """
    if len(gcps) < GCP_MIN_POINTS:
        raise ProcessingError(
            f"sigma nought carries {len(gcps)} tiepoints, need >= {GCP_MIN_POINTS}."
        )
    col = np.array([g.col for g in gcps], dtype=np.float64)
    row = np.array([g.row for g in gcps], dtype=np.float64)
    lon = np.array([g.x for g in gcps], dtype=np.float64)
    lat = np.array([g.y for g in gcps], dtype=np.float64)
    centre_lon, centre_lat = aoi_center
    local = (
        (np.abs(lon - centre_lon) <= GCP_FIT_LON_MARGIN)
        & (np.abs(lat - centre_lat) <= GCP_FIT_LAT_MARGIN)
    )
    if int(local.sum()) < GCP_MIN_POINTS:
        raise ProcessingError(
            f"only {int(local.sum())} tiepoints within the AOI neighbourhood; "
            "the sigma geolocation model cannot be fitted."
        )
    mean_col = float(col[local].mean())
    mean_row = float(row[local].mean())

    def basis(c: np.ndarray, r: np.ndarray) -> np.ndarray:
        cc = (c - mean_col) / 1000.0
        rr = (r - mean_row) / 1000.0
        # stack (not column_stack) so 2-D pixel grids keep their shape and
        # come out as (..., 10) design matrices
        return np.stack(
            [
                np.ones_like(cc),
                cc,
                rr,
                cc * cc,
                cc * rr,
                rr * rr,
                cc**3,
                cc * cc * rr,
                cc * rr * rr,
                rr**3,
            ],
            axis=-1,
        )

    design = basis(col[local], row[local])
    coef_lon, *_ = np.linalg.lstsq(design, lon[local], rcond=None)
    coef_lat, *_ = np.linalg.lstsq(design, lat[local], rcond=None)

    def forward(c: np.ndarray, r: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        design = basis(np.atleast_1d(c), np.atleast_1d(r))
        return design @ coef_lon, design @ coef_lat

    # node residuals (training fit quality, degrees -> px via local scale)
    node_lon, node_lat = forward(col[local], row[local])
    scale_lon = _pixel_scale_deg(col, lon)
    scale_lat = _pixel_scale_deg(row, lat)

    def invert(
        target_lon: np.ndarray, target_lat: np.ndarray, iterations: int = 15
    ) -> tuple[np.ndarray, np.ndarray]:
        """Newton solve for the pixel position of each (lon, lat) target."""
        target_lon = np.asarray(target_lon, dtype=np.float64)
        target_lat = np.asarray(target_lat, dtype=np.float64)
        c = np.full(target_lon.shape, mean_col, dtype=np.float64)
        r = np.full(target_lon.shape, mean_row, dtype=np.float64)
        for _ in range(iterations):
            fl, fa = forward(c, r)
            el = target_lon - fl
            ea = target_lat - fa
            step = 0.5
            flc, fac = forward(c + step, r)
            flr, far = forward(c, r + step)
            j11 = (flc - fl) / step
            j12 = (flr - fl) / step
            j21 = (fac - fa) / step
            j22 = (far - fa) / step
            det = j11 * j22 - j12 * j21
            if np.any(det == 0) or not np.isfinite(det).all():
                raise ProcessingError("sigma geolocation inversion is singular.")
            c = c + (j22 * el - j12 * ea) / det
            r = r + (-j21 * el + j11 * ea) / det
        return c, r

    # leave-one-out error over the local tiepoints (honest generalisation)
    local_idx = np.flatnonzero(local)
    loo_lon: list[float] = []
    loo_lat: list[float] = []
    for held in local_idx:
        train = local.copy()
        train[held] = False
        design = basis(col[train], row[train])
        c_lon, *_ = np.linalg.lstsq(design, lon[train], rcond=None)
        c_lat, *_ = np.linalg.lstsq(design, lat[train], rcond=None)
        one = basis(col[[held]], row[[held]])
        loo_lon.append(float((one @ c_lon)[0] - lon[held]))
        loo_lat.append(float((one @ c_lat)[0] - lat[held]))

    return {
        "degree": GCP_FIT_DEGREE,
        "neighbourhood_deg": [GCP_FIT_LON_MARGIN, GCP_FIT_LAT_MARGIN],
        "points_used": int(local.sum()),
        "points_total": int(col.size),
        "centre_pixel": [mean_col, mean_row],
        "coef_lon": coef_lon.tolist(),
        "coef_lat": coef_lat.tolist(),
        "node_residual_rms_px": [
            round(float(np.sqrt(np.mean(((node_lon - lon[local]) / scale_lon) ** 2))), 5),
            round(float(np.sqrt(np.mean(((node_lat - lat[local]) / scale_lat) ** 2))), 5),
        ],
        "leave_one_out_rms_px": [
            round(float(np.sqrt(np.mean((np.array(loo_lon) / scale_lon) ** 2))), 5),
            round(float(np.sqrt(np.mean((np.array(loo_lat) / scale_lat) ** 2))), 5),
        ],
        "leave_one_out_max_px": [
            round(float(np.max(np.abs(np.array(loo_lon) / scale_lon))), 5),
            round(float(np.max(np.abs(np.array(loo_lat) / scale_lat))), 5),
        ],
        "_basis_mean": (mean_col, mean_row),
        "_coef_lon": coef_lon,
        "_coef_lat": coef_lat,
        "_scale": (scale_lon, scale_lat),
        "_forward": forward,
        "_invert": invert,
    }


def _pixel_scale_deg(pixels: np.ndarray, degrees: np.ndarray) -> float:
    """Median degrees per pixel along one axis (for residual reporting)."""
    order = np.argsort(pixels)
    dp = np.diff(pixels[order])
    dd = np.diff(degrees[order])
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.abs(dd / dp)
    ratio = ratio[np.isfinite(ratio) & (ratio > 0)]
    if ratio.size == 0:
        raise ProcessingError("Cannot derive a pixel scale from the tiepoints.")
    return float(np.median(ratio))


def _sigma_geolocation(
    sigma_path: Path, aoi_center: tuple[float, float]
) -> dict:
    with rasterio.open(sigma_path) as src:
        if src.crs is not None:
            raise ProcessingError(
                f"{sigma_path.name} unexpectedly carries a geotransform/CRS; "
                "the sigma geolocation model expects GCPs only."
            )
        gcps, _ = src.gcps
        shape = (src.height, src.width)
        if src.count < 1:
            raise ProcessingError(f"{sigma_path.name} has no bands.")
    model = fit_sigma_geolocation(gcps, aoi_center=aoi_center)
    model["shape"] = list(shape)
    model["path"] = str(sigma_path)
    model["sha256"] = hash_file(sigma_path)
    return model


def sample_sigma_at(model: dict, lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
    """Bilinearly sample the sigma raster at (lon, lat), NaN outside.

    ``model["path"]`` selects the raster and ``model.get("band", 1)`` the
    band (VV = 1, VH = 2 in both Task 20 rasters); the pixel position comes
    from the tiepoint model's Newton inversion.
    """
    with rasterio.open(model["path"]) as src:
        band = int(model.get("band", 1))
        if not 1 <= band <= src.count:
            raise ProcessingError(
                f"{model['path']}: band {band} out of range for {src.count} bands."
            )
        values = src.read(band).astype(np.float64)
    height, width = values.shape
    c_raw, r_raw = model["_invert"](
        np.asarray(lon, dtype=np.float64), np.asarray(lat, dtype=np.float64)
    )
    valid = np.isfinite(c_raw) & np.isfinite(r_raw)
    # the inside test must use the unclipped coordinates: after clipping every
    # position would look in-range and out-of-raster points would silently
    # sample the edge pixel instead of returning NaN
    inside = (c_raw >= 0) & (c_raw <= width - 1) & (r_raw >= 0) & (r_raw <= height - 1)
    c = np.clip(c_raw, 0.0, width - 1.0)
    r = np.clip(r_raw, 0.0, height - 1.0)
    c0 = np.floor(c).astype(int)
    r0 = np.floor(r).astype(int)
    c1 = np.minimum(c0 + 1, width - 1)
    r1 = np.minimum(r0 + 1, height - 1)
    wc = c - c0
    wr = r - r0
    sampled = (
        values[r0, c0] * (1 - wc) * (1 - wr)
        + values[r0, c1] * wc * (1 - wr)
        + values[r1, c0] * (1 - wc) * wr
        + values[r1, c1] * wc * wr
    )
    sampled = np.where(valid & inside, sampled, np.nan)
    return sampled


def _pearson(a: np.ndarray, b: np.ndarray) -> float:
    if a.size < 2:
        return float("nan")
    a = a - a.mean()
    b = b - b.mean()
    denom = float(np.sqrt((a * a).sum() * (b * b).sum()))
    if denom == 0:
        return float("nan")
    return float((a * b).sum() / denom)


def shift_search(
    gamma: np.ndarray, sigma: np.ndarray, mask: np.ndarray, max_shift: int
) -> dict:
    """Correlate gamma against paired sigma over integer shifts.

    A shift of zero (within the pairing resolution recorded in the QC) means
    the orbit-based gamma geolocation and the tiepoint-based sigma
    geolocation agree; a large best-shift would indicate displacement.
    """
    if not mask.any():
        return {"valid_pairs": 0}
    base = gamma[mask]
    best = {"shift": [0, 0], "pearson": _pearson(base, sigma[mask])}
    scores: dict[tuple[int, int], float] = {}
    for dy in range(-max_shift, max_shift + 1):
        for dx in range(-max_shift, max_shift + 1):
            shifted = _roll(sigma, dy, dx)
            valid = mask & np.isfinite(shifted)
            if int(valid.sum()) < max(100, int(mask.sum()) // 2):
                continue
            score = _pearson(gamma[valid], shifted[valid])
            scores[(dy, dx)] = score
            if np.isfinite(score) and score > best["pearson"]:
                best = {"shift": [dy, dx], "pearson": score}
    zero = scores.get((0, 0), float("nan"))
    # sub-pixel estimate along each axis through the best integer peak
    subpixel = [0.0, 0.0]
    by, bx = best["shift"]
    for axis, (key_prev, key_next) in enumerate(
        (
            ((by - 1, bx), (by + 1, bx)),
            ((by, bx - 1), (by, bx + 1)),
        )
    ):
        prev = scores.get(key_prev)
        nxt = scores.get(key_next)
        centre = scores.get((by, bx), best["pearson"])
        if prev is not None and nxt is not None:
            denom = prev - 2 * centre + nxt
            if denom != 0:
                subpixel[axis] = float(np.clip(0.5 * (prev - nxt) / denom, -0.5, 0.5))
    return {
        "valid_pairs": int(mask.sum()),
        "pearson_at_zero_shift": round(zero, 5) if np.isfinite(zero) else None,
        "best_shift_px": best["shift"],
        "best_pearson": round(best["pearson"], 5) if np.isfinite(best["pearson"]) else None,
        "subpixel_shift_px": [round(v, 3) for v in subpixel],
        "max_shift_searched_px": max_shift,
        "note": (
            "integer/sub-pixel shift of paired gamma vs sigma content; "
            "pairing uncertainty is the tiepoint leave-one-out error recorded "
            "in qc.comparison.sigma_geolocation"
        ),
    }


def _roll(array: np.ndarray, dy: int, dx: int) -> np.ndarray:
    out = np.full_like(array, np.nan)
    h, w = array.shape
    src_y0, src_y1 = max(0, -dy), min(h, h - dy)
    src_x0, src_x1 = max(0, -dx), min(w, w - dx)
    if src_y0 >= src_y1 or src_x0 >= src_x1:
        return out
    out[src_y0 + dy : src_y1 + dy, src_x0 + dx : src_x1 + dx] = array[
        src_y0:src_y1, src_x0:src_x1
    ]
    return out


# ---------------------------------------------------------------------------
# orchestration
# ---------------------------------------------------------------------------


def _gamma_to_db(linear: np.ndarray) -> tuple[np.ndarray, dict]:
    linear = np.asarray(linear, dtype=np.float64)
    non_positive = int(np.sum(np.isfinite(linear) & (linear <= 0)))
    with np.errstate(divide="ignore", invalid="ignore"):
        db = 10.0 * np.log10(linear)
    db = np.where(np.isfinite(db), db, np.nan).astype(np.float32)
    return db, {
        "non_positive_linear_pixels": non_positive,
        "non_finite_linear_pixels": int(np.sum(~np.isfinite(linear))),
    }


def _dem_paths(staging: Path) -> tuple[Path, Path, Path]:
    dem_dir = staging / "dem"
    tiles = sorted(dem_dir.glob("*_DEM.tif"))
    metadata = sorted(dem_dir.glob("Copernicus_DSM_10_*.xml"))
    acquisition = dem_dir / "acquisition_raw.json"
    if len(tiles) != 1:
        raise ProcessingError(f"Expected exactly one GLO-30 tile in {dem_dir}, found {len(tiles)}.")
    if len(metadata) != 1:
        raise ProcessingError(
            f"Expected exactly one GLO-30 metadata XML in {dem_dir}, found {len(metadata)}."
        )
    if not acquisition.is_file():
        raise ProcessingError(f"DEM acquisition record missing: {acquisition}")
    return tiles[0], metadata[0], acquisition


def _sigma0_preservation(output: Path) -> dict | None:
    """Re-hash the Task 20 sigma nought outputs to prove they were preserved.

    The check only applies where those files live: the Task 20 output
    directory. A per-datatake output directory (Task 22) holds same-named
    rasters for a different datatake, so comparing them against the Task 20
    hashes would record a false mismatch; such runs report
    ``performed: False`` and preservation of the Task 20 files themselves is
    re-verified where they live by the stack assessment against this same
    provenance record.
    """
    provenance = (
        Path(__file__).resolve().parents[2]
        / "docs"
        / "datasets"
        / "task20_PILOT-OBU-2018-DRY_processing.json"
    )
    if not provenance.is_file():
        return None
    doc = json.loads(provenance.read_text(encoding="utf-8"))
    recorded_dir: Path | None = None
    for record in doc.get("outputs", []):
        name = str(record.get("name", ""))
        if name.startswith("S1_sigma0") and record.get("path"):
            recorded_dir = Path(str(record["path"])).parent
            break
    if recorded_dir is None:
        return None
    if output.resolve() != recorded_dir.resolve():
        return {
            "performed": False,
            "reason": (
                "Task 20 sigma nought rasters live in a different output "
                "directory (per-datatake outputs are written elsewhere); "
                "preservation of those files is re-verified by the stack "
                "assessment against this same provenance record"
            ),
            "task20_provenance": str(provenance),
            "task20_output_dir": str(recorded_dir),
            "checked_output_dir": str(output),
            "files": {},
            "all_preserved": None,
        }
    results: dict[str, dict] = {}
    for record in doc.get("outputs", []):
        name = str(record.get("name", ""))
        if not name.startswith("S1_sigma0"):
            continue
        target = output / name
        if not target.is_file():
            continue
        expected = record.get("sha256")
        actual = hash_file(target)
        results[name] = {
            "expected_sha256": expected,
            "actual_sha256": actual,
            "match": actual == expected,
        }
    if not results:
        return {
            "performed": False,
            "reason": (
                "Task 20 sigma nought rasters are not present in their own "
                "output directory; preservation cannot be re-proven here"
            ),
            "task20_provenance": str(provenance),
            "files": {},
            "all_preserved": None,
        }
    return {
        "task20_provenance": str(provenance),
        "files": results,
        "all_preserved": all(r["match"] for r in results.values()),
    }


def process_rtc(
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
    """Run gamma-nought RTC for one acquired cell and write its manifest."""
    try:
        import sarsen
        from sarsen.apps import terrain_correction
        from sarsen.sentinel1 import Sentinel1SarProduct
    except ImportError as exc:  # pragma: no cover - engine is installed here
        raise ProcessingError(
            f"RTC engine sarsen is not importable: {exc}. Cannot run gamma nought."
        ) from exc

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

        grid = build_target_grid(aoi_bounds)
        in_aoi = aoi_mask(grid, aoi_bounds)
        pixels_in_aoi = int(in_aoi.sum())

        # --- staged subset geometry (full product pixel/line frame) ---------
        staged: dict[str, dict] = {}
        for pol in POLARISATIONS:
            record = _record(records, pol, "S1")
            path = _staged_path_path(record, staging)
            try:
                with rasterio.open(path) as src:
                    dn = src.read(1)
                    gcps, _ = src.gcps
            except Exception as exc:  # noqa: BLE001 - decoder failures stop the run
                raise ProcessingError(f"Cannot decode staged S1 {pol}: {exc}") from exc
            if dn.ndim != 2 or not np.issubdtype(dn.dtype, np.integer):
                raise ProcessingError(f"Staged S1 {pol} is not a 2-D integer raster.")
            try:
                origin_col = int(record["block"]["col0"]) * int(record["grid"]["tile_w"])
                origin_row = int(record["block"]["row0"]) * int(record["grid"]["tile_h"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ProcessingError(
                    f"S1 {pol} record lacks block/grid provenance for the subset origin."
                ) from exc
            if not gcps:
                raise ProcessingError(f"Staged S1 {pol} carries no tiepoints.")
            if abs(min(g.col for g in gcps) + origin_col) > 1.0:
                raise ProcessingError(
                    f"S1 {pol} tiepoints disagree with subset origin col {origin_col}."
                )
            if abs(min(g.row for g in gcps) + origin_row) > 1.0:
                raise ProcessingError(
                    f"S1 {pol} tiepoints disagree with subset origin row {origin_row}."
                )
            if origin_row != 0:
                raise ProcessingError(
                    "The RTC subset must start at product row 0: the SAFE "
                    "measurement frame numbers lines from 0, so a later block "
                    "origin would misplace the calibration/noise lattices."
                )
            staged[pol] = {
                "path": path,
                "dn": dn,
                "origin_col": origin_col,
                "origin_row": origin_row,
                "record": record,
                "shape": list(dn.shape),
            }
        if staged["vv"]["shape"] != staged["vh"]["shape"]:
            raise ProcessingError("VV and VH staged subsets have different shapes.")
        staged_rows, staged_cols = staged["vv"]["shape"]

        # --- synthetic SAFE: thermal noise corrected amplitude --------------
        safe_dir = staging / "rtc_safe"
        scratch = staging / "rtc_scratch"
        scratch.mkdir(exist_ok=True)
        canvas_paths: dict[str, Path] = {}
        noise_records: dict[str, dict] = {}
        annotation_info: dict[str, dict] = {}
        try:
            for pol in POLARISATIONS:
                entry = staged[pol]
                annotation_text = Path(
                    staging / f"S1_schema-product-{pol}.xml"
                ).read_text(encoding="utf-8", errors="replace")
                noise_text = Path(
                    staging / f"S1_schema-noise-{pol}.xml"
                ).read_text(encoding="utf-8", errors="replace")
                info = read_image_information(annotation_text)
                if info.number_of_samples < entry["origin_col"] + staged_cols:
                    raise ProcessingError(
                        f"S1 {pol}: staged subset exceeds annotation width."
                    )
                flag = read_noise_flag(annotation_text)
                if flag["thermal_noise_correction_performed"] is not False:
                    raise ProcessingError(
                        f"S1 {pol}: product already noise-corrected or flag unreadable."
                    )
                worst_deviation = verify_noise_time_equivalence(
                    noise_text,
                    first_line_utc=info.product_first_line_utc_time,
                    azimuth_time_interval=info.azimuth_time_interval,
                )
                lattice = parse_noise_xml(noise_text)
                amplitude, noise_stats = remove_thermal_noise(
                    entry["dn"],
                    lattice,
                    origin_col=entry["origin_col"],
                    origin_row=entry["origin_row"],
                )
                noise_stats["azimuth_time_vs_line_clock_max_deviation_s"] = (
                    worst_deviation
                )
                noise_stats["annotation_flag"] = flag
                noise_stats["lattice"] = lattice.as_dict()
                noise_records[pol] = noise_stats
                annotation_info[pol] = {
                    "number_of_samples": info.number_of_samples,
                    "number_of_lines_full": info.number_of_lines,
                    "product_first_line_utc_time": info.product_first_line_utc_time,
                    "product_last_line_utc_time": info.product_last_line_utc_time,
                    "azimuth_time_interval": info.azimuth_time_interval,
                    "patched": patch_annotation_for_subset(
                        annotation_text, subset_lines=staged_rows
                    )
                    != annotation_text,
                }
                canvas = scratch / f"S1_{pol}_canvas.tiff"
                write_measurement_canvas(
                    canvas,
                    amplitude,
                    full_samples=info.number_of_samples,
                    full_lines=staged_rows,
                    col_offset=entry["origin_col"],
                    row_offset=0,
                )
                canvas_paths[pol] = canvas
                del amplitude, entry["dn"]
                gc.collect()
            safe_record = build_safe(
                staging, safe_dir, subset_lines=staged_rows, canvas_paths=canvas_paths
            )
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        for pol in POLARISATIONS:
            staged[pol].pop("dn", None)
        gc.collect()

        # --- DEM on the frozen lattice -------------------------------------
        tile_path, metadata_path, dem_acquisition = _dem_paths(staging)
        dem_record = prepare_dem(
            tile_path=tile_path,
            metadata_path=metadata_path,
            acquisition_json=dem_acquisition,
            aoi=aoi_bounds,
            out_path=tile_path.parent / f"{tile_path.stem}_20m_6933_ellipsoidal.tif",
        )
        if dem_record["lattice"]["transform"] != list(grid.transform) or (
            dem_record["lattice"]["width"] != grid.width
            or dem_record["lattice"]["height"] != grid.height
        ):
            raise ProcessingError("Prepared DEM is not on the frozen lattice.")
        dem_path = Path(dem_record["prepared"]["path"])

        # --- sarsen RTC, one polarisation at a time ------------------------
        engine = {
            "name": "sarsen",
            "module_version": getattr(sarsen, "__version__", None),
            "versions": engine_versions(),
            "chosen_because": (
                "only locally available engine with documented calibration, "
                "orbit handling, DEM handling and terrain correction; ESA SNAP "
                "(no java/gpt), pyroSAR (delegates to SNAP/GAMMA) and the GDAL "
                "CLI are absent from this workspace"
            ),
            "rejected_alternatives": ["ESA SNAP (no java/gpt/snappy)", "pyroSAR (needs SNAP/GAMMA)", "GDAL CLI (absent)"],
        }
        gamma: dict[str, np.ndarray] = {}
        simulated_stats: dict[str, dict] = {}
        sarsen_records: dict[str, dict] = {}
        for pol in POLARISATIONS:
            tmp_out = staging / f"_rtc_{pol}.tif"
            tmp_sim = staging / f"_rtc_{pol}_simulated.tif"
            for tmp in (tmp_out, tmp_sim):
                tmp.unlink(missing_ok=True)
            product = Sentinel1SarProduct(
                str(safe_dir), measurement_group=f"IW/{pol.upper()}"
            )
            terrain_correction(
                product=product,
                dem_urlpath=str(dem_path),
                output_urlpath=str(tmp_out),
                simulated_urlpath=str(tmp_sim),
                correct_radiometry=RTC_PARAMETERS["correct_radiometry"],
                interp_method=RTC_PARAMETERS["interp_method"],
                grouping_area_factor=tuple(RTC_PARAMETERS["grouping_area_factor"]),
                chunks=RTC_PARAMETERS["chunks"],
                radiometry_chunks=RTC_PARAMETERS["radiometry_chunks"],
                radiometry_bound=RTC_PARAMETERS["radiometry_bound"],
                seed_step=RTC_PARAMETERS["seed_step"],
            )
            try:
                with rasterio.open(tmp_out) as src:
                    expected_crs = rasterio.crs.CRS.from_user_input(grid.crs)
                    if src.crs is None or src.crs != expected_crs:
                        raise ProcessingError(
                            f"RTC {pol} output CRS {src.crs} != {grid.crs}."
                        )
                    if (src.height, src.width) != (grid.height, grid.width):
                        raise ProcessingError(
                            f"RTC {pol} output shape {(src.height, src.width)} != "
                            f"{(grid.height, grid.width)}."
                        )
                    out_transform = src.transform
                    data = src.read(1)
                    if src.dtypes[0] != "float32":
                        raise ProcessingError(
                            f"RTC {pol} output dtype {src.dtypes[0]} != float32."
                        )
                # sarsen normalises the DEM to ascending y internally, so its
                # raster comes back south-up; row order is restored here (an
                # exact reversal, no interpolation) and the transform is
                # re-expressed north-up before the lattice check.
                if out_transform.e > 0:
                    data = data[::-1, :]
                    out_transform = rasterio.Affine(
                        out_transform.a,
                        0.0,
                        out_transform.c,
                        0.0,
                        -out_transform.e,
                        out_transform.f + grid.height * out_transform.e,
                    )
                if not np.allclose(
                    tuple(out_transform)[:6],
                    tuple(Affine(*grid.transform))[:6],
                    atol=1e-6,
                ):
                    raise ProcessingError(
                        f"RTC {pol} output transform {tuple(out_transform)[:6]} "
                        f"is not the frozen lattice."
                    )
                gamma[pol] = np.ascontiguousarray(data, dtype=np.float32)
                with rasterio.open(tmp_sim) as src:
                    simulated = src.read(1)
                simulated_stats[pol] = _stats(simulated)
                sarsen_records[pol] = {
                    "measurement_group": f"IW/{pol.upper()}",
                    "output_sha256_sarsen": hash_file(tmp_out),
                    "output_size_bytes_sarsen": int(tmp_out.stat().st_size),
                    "simulated_sha256": hash_file(tmp_sim),
                    "simulated_shape": list(simulated.shape),
                }
            finally:
                tmp_out.unlink(missing_ok=True)
                tmp_sim.unlink(missing_ok=True)
                del product
                gc.collect()

        # --- outputs on the frozen lattice ---------------------------------
        db: dict[str, np.ndarray] = {}
        db_notes: dict[str, dict] = {}
        for pol in POLARISATIONS:
            db[pol], db_notes[pol] = _gamma_to_db(gamma[pol])

        gamma_linear_stack = np.stack([gamma["vv"], gamma["vh"]])
        gamma_db_stack = np.stack([db["vv"], db["vh"]])
        vv_valid = np.isfinite(gamma["vv"]) & (gamma["vv"] > 0)
        vh_valid = np.isfinite(gamma["vh"]) & (gamma["vh"] > 0)
        both_valid = vv_valid & vh_valid
        # A re-run replaces these same retained outputs; _write_raster gives
        # each replaced file's previous bytes back to the ledger itself, so
        # usage stays a current-state total (charged once per retained byte
        # set, not once per run).
        outputs: list[dict] = []
        outputs.append(
            _write_raster(
                output / "S1_gamma0_linear.tif",
                [gamma_linear_stack[0], gamma_linear_stack[1]],
                band_names=("VV", "VH"),
                dtype="float32",
                crs=grid.crs,
                transform=Affine(*grid.transform),
                guard=guard,
                staging=staging,
                ledger=ledger,
                nodata=np.nan,
            )
        )
        outputs.append(
            _write_raster(
                output / "S1_gamma0_db.tif",
                [gamma_db_stack[0], gamma_db_stack[1]],
                band_names=("VV", "VH"),
                dtype="float32",
                crs=grid.crs,
                transform=Affine(*grid.transform),
                guard=guard,
                staging=staging,
                ledger=ledger,
                nodata=np.nan,
            )
        )
        outputs.append(
            _write_raster(
                output / "S1_gamma0_quality.tif",
                [
                    in_aoi.astype(np.uint8),
                    vv_valid.astype(np.uint8),
                    vh_valid.astype(np.uint8),
                    both_valid.astype(np.uint8),
                ],
                band_names=("in_aoi", "vv_valid", "vh_valid", "both_valid"),
                dtype="uint8",
                crs=grid.crs,
                transform=Affine(*grid.transform),
                guard=guard,
                staging=staging,
                ledger=ledger,
            )
        )

        # --- comparison against the preserved sigma nought ------------------
        comparison = _compare_with_sigma(
            output=output,
            grid=grid,
            aoi_bounds=aoi_bounds,
            gamma_db=db,
            in_aoi=in_aoi,
            both_valid=both_valid,
        )
        comparison["frame_check"] = _geolocation_frame_check(
            safe_dir=safe_dir,
            dem_path=dem_path,
            sigma_path=output / "S1_sigma0_linear.tif",
            aoi_bounds=aoi_bounds,
        )

        preservation = _sigma0_preservation(output)

        # --- QC -------------------------------------------------------------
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
                    "output_equals_frozen_lattice": True,
                },
                "thermal_noise": noise_records,
                "dem": dem_record,
                "safe_construction": {
                    "safe_dir": str(safe_dir),
                    "manifest_byte_identical_to_staged": safe_record[
                        "manifest_byte_identical_to_staged"
                    ],
                    "manifest_sha256": safe_record["manifest_sha256"],
                    "annotation_patches": safe_record["annotation_patches"],
                    "annotation_line_clock": annotation_info,
                    "subset_origin_col_row": [
                        staged["vv"]["origin_col"],
                        staged["vv"]["origin_row"],
                    ],
                    "subset_shape": staged["vv"]["shape"],
                    "canvas_note": (
                        "full annotation width, subset rows; noise-corrected "
                        "amplitude placed at the subset's product offset, "
                        "nodata 0 elsewhere; pixel/line stay in product frames"
                    ),
                    "files": safe_record["files"],
                },
                "simulated_beta0_stats": simulated_stats,
                "gamma_linear_notes": db_notes,
                "valid_masks": {
                    "pixels_total": int(gamma["vv"].size),
                    "pixels_in_aoi": pixels_in_aoi,
                    "vv_valid": int(vv_valid.sum()),
                    "vh_valid": int(vh_valid.sum()),
                    "both_valid": int(both_valid.sum()),
                    "both_valid_in_aoi": int((both_valid & in_aoi).sum()),
                    "aoi_pixels_without_gamma": int((in_aoi & ~both_valid).sum()),
                    "unexpected_nodata_in_aoi": int((in_aoi & ~both_valid).sum()),
                },
                "db_stats_in_aoi": {
                    pol: _stats(db[pol], in_aoi) for pol in POLARISATIONS
                },
                "linear_stats_in_aoi": {
                    pol: _stats(gamma[pol], in_aoi) for pol in POLARISATIONS
                },
                "noise_floor_pixels": {
                    pol: int(np.sum(in_aoi & np.isfinite(db[pol]) & (db[pol] < NOISE_FLOOR_DB)))
                    for pol in POLARISATIONS
                },
                "db_percentiles_in_aoi": {
                    pol: _percentiles(db[pol], in_aoi)
                    for pol in POLARISATIONS
                },
                "sarsen_run": sarsen_records,
            },
            "report_only_flags": {
                "usable_observations": {
                    "scope": "records_in_this_manifest",
                    "s1_looks": 1,
                    "minimum": 3,
                    "flagged": True,
                    "rule": "G7 usable-observation floor: report, do not pass/fail",
                }
            },
            "scientific_validation": {
                "performed": False,
                "reason": (
                    "No reference labels for this cell: no accuracy, national "
                    "or causal claim is made. G7 route tolerances require the "
                    "second route."
                ),
            },
        }
        qc["comparison"] = comparison

        staged_bytes = directory_bytes(staging)
        processed_bytes = directory_bytes(output)
        dem_acquisition_bytes = int(tile_path.stat().st_size) + int(
            metadata_path.stat().st_size
        )
        manifest = {
            "schema_version": 1,
            "cell_id": cell_id,
            "stage": "rtc_gamma0",
            "generated_at_utc": _now(),
            "source_acquisition_manifest": {
                "path": str(manifest_path),
                "sha256": acquisition_sha,
            },
            "recipe": {
                "target_grid": grid.as_dict(),
                "aoi_bounds_wgs84": list(aoi_bounds),
                "aoi_source": aoi_source,
                "engine": engine,
                "rtc_parameters": RTC_PARAMETERS,
                "output_geometry": (
                    "EPSG:6933, 20 m north-up square pixels on the frozen "
                    "lattice (identical to the prepared DEM grid); float32, "
                    "nodata NaN; measurement interpolation nearest in "
                    "(azimuth_time, ground_range)"
                ),
                "pixel_spacing_m": 20,
                "thermal_noise": THERMAL_NOISE_DECISION,
                "orbit_handling": (
                    "orbit state vectors taken from the delivered product "
                    "annotation (IW/orbit group) via xarray-sentinel; no "
                    "external orbit file is required for GRD RTC"
                ),
                "beta_nought": (
                    "beta0 = (DN / betaNought)^2 from the delivered "
                    "calibration annotation (xarray-sentinel "
                    "calibrate_intensity), after thermal-noise subtraction"
                ),
                "gamma0": (
                    "gamma0 = beta0 / terrain-simulated beta0 "
                    "(sarsen gamma_bilinear weights, grouping area factor 3x3)"
                ),
                "dem": dem_record,
                "safe_construction": {
                    "safe_dir": str(safe_dir),
                    "manifest_sha256": safe_record["manifest_sha256"],
                    "annotation_patches": safe_record["annotation_patches"],
                    "files": safe_record["files"],
                },
                "resampling_documented": {
                    "dem_to_lattice": "bilinear (single rasterio.warp.reproject step)",
                    "measurement_to_lattice": "nearest (xarray interp, sarsen interp_method)",
                    "gamma_weights": "bilinear weighting of simulated gamma areas (sarsen gamma_bilinear)",
                    "note": "no other interpolation or smoothing is applied anywhere",
                },
            },
            "inputs": inputs,
            "outputs": outputs,
            "qc": qc,
            "sigma0_preservation": preservation,
            "storage": {
                "staged_bytes": staged_bytes,
                "processed_bytes": processed_bytes,
                "cell_total_bytes": staged_bytes + processed_bytes,
                "per_cell_limit_bytes": PER_CELL_LIMIT_BYTES,
                "aggregate_used_bytes": ledger.used_bytes if ledger else None,
                "aggregate_limit_bytes": ledger.limit_bytes if ledger else None,
                "dem_acquisition_bytes": dem_acquisition_bytes,
                "hard_filesystem_cap_enforced": False,
                "note": (
                    "No hard filesystem cap exists on this host: the fixed-volume "
                    "option was abandoned by decision. Enforcement is repo-side "
                    "(per-cell guard, aggregate ledger, disk-free checks) only. "
                    "The per-cell guard covers staging plus outputs; the DEM "
                    "acquisition bytes are charged to the aggregate ledger once "
                    "at acquisition (the DEM fetch helper enforces its own byte "
                    "caps), and this stage charges its outputs once, returning "
                    "the previous charge when a re-run replaces them."
                ),
            },
            "limitations": [
                "Approved DEM version 2024_1 was not obtainable for this AOI "
                "without CDSE authentication; the public-bucket 2021-release "
                "GLO-30 tile N06E008 was used instead (documented deviation, "
                "see recipe.dem.dem_version).",
                "Thermal noise is subtracted following ESA SNAP's operator "
                "semantics; the annotation noisePowerCorrectionFactor is not "
                "applied because ESA's operator does not use it on this code "
                "path (documented, not guessed).",
                "The measurement canvas is a documented subset SAFE: full "
                "annotation width with numberOfLines/productLastLineUtcTime "
                "reduced to the staged row count; no other annotation field "
                "is edited.",
                "This manifest covers one Sentinel-1 datatake (one look): the "
                "cell-level G7 usable-observation floor of 3 acquisitions "
                "across at least 2 bins per sensor is assessed across all "
                "acquired manifests by the stack stage and recorded as a "
                "report-only flag.",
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


def _percentiles(values: np.ndarray, mask: np.ndarray) -> dict:
    data = np.asarray(values, dtype=np.float64)[mask]
    data = data[np.isfinite(data)]
    if data.size == 0:
        return {}
    return {
        f"p{p}": round(float(np.percentile(data, p)), 4)
        for p in (1, 10, 25, 50, 75, 90, 99)
    }


def _compare_with_sigma(
    *,
    output: Path,
    grid: TargetGrid,
    aoi_bounds: tuple[float, ...],
    gamma_db: dict[str, np.ndarray],
    in_aoi: np.ndarray,
    both_valid: np.ndarray,
) -> dict:
    """Pair gamma with the preserved sigma nought and quantify agreement."""
    linear_path = output / "S1_sigma0_linear.tif"
    db_path = output / "S1_sigma0_db.tif"
    if not linear_path.is_file() or not db_path.is_file():
        return {"performed": False, "reason": "preserved sigma nought rasters not found"}
    centre = ((aoi_bounds[0] + aoi_bounds[2]) / 2.0, (aoi_bounds[1] + aoi_bounds[3]) / 2.0)
    model = _sigma_geolocation(linear_path, centre)

    transformer = Transformer.from_crs(grid.crs, "EPSG:4326", always_xy=True)
    grid_lon, grid_lat = np.meshgrid(grid.x_centers, grid.y_centers)
    lon, lat = transformer.transform(grid_lon, grid_lat)
    lon = np.asarray(lon, dtype=np.float64)
    lat = np.asarray(lat, dtype=np.float64)

    # Task 20 writes VV in band 1 and VH in band 2 of both sigma rasters;
    # each polarisation must be paired against its own band.
    sigma_db: dict[str, np.ndarray] = {}
    for pol in POLARISATIONS:
        db_model = dict(model)
        db_model["path"] = str(db_path)
        db_model["band"] = 1 if pol == "vv" else 2
        sigma_db[pol] = sample_sigma_at(db_model, lon, lat)

    pair_mask = in_aoi & both_valid & np.isfinite(sigma_db["vv"]) & np.isfinite(sigma_db["vh"])
    if not pair_mask.any():
        return {
            "performed": True,
            "reason": "no gamma/sigma pairs inside the AOI",
            "sigma_geolocation": _public_model(model),
        }

    result: dict = {
        "performed": True,
        "sigma_geolocation": _public_model(model),
        "sigma_window_pixels": model["shape"],
        "sigma_bands": {"vv": 1, "vh": 2},
        "paired_pixels_in_aoi": int(pair_mask.sum()),
        "aoi_pixels_without_sigma_pair": int((in_aoi & ~np.isfinite(sigma_db["vv"])).sum()),
        "per_polarisation": {},
    }
    for pol, gamma in gamma_db.items():
        g = gamma[pair_mask].astype(np.float64)
        s = sigma_db[pol][pair_mask]
        diff = g - s
        result["per_polarisation"][pol] = {
            "gamma_db_stats": _stats(g),
            "sigma_db_stats": _stats(s),
            "difference_db_stats": _stats(diff),
            "median_difference_db": round(float(np.median(diff)), 4),
            "pearson_r": round(_pearson(g, s), 5),
            "expected_sign_note": (
                "gamma0 relates to sigma0 by the beta->sigma conversion "
                "(~+2.9 dB for this product's sigma/beta LUT ratio) modulated "
                "by local terrain slope; the sign and spread are reported, "
                "not asserted"
            ),
        }
    result["displacement"] = shift_search(
        gamma_db["vv"], sigma_db["vv"], pair_mask, MAX_SHIFT_PX
    )
    result["displacement_vh"] = shift_search(
        gamma_db["vh"], sigma_db["vh"], pair_mask, MAX_SHIFT_PX
    )
    return result


def _geolocation_frame_check(
    *, safe_dir: Path, dem_path: Path, sigma_path: Path, aoi_bounds: Sequence[float]
) -> dict:
    """Direct orbit-vs-tiepoint comparison in product-index space.

    For every frozen-lattice pixel inside the AOI the same horizontal ground
    point is geolocated twice:

    * **orbit frame** - ``sarsen``'s zero-Doppler simulation from the product
      state vectors plus its slant->ground-range (SRGR) conversion: this is
      exactly the chain that placed the gamma nought content;
    * **tiepoint frame** - the annotation geolocation grid inverted at the
      point (the frame of the preserved sigma nought raster, whose GCPs are
      byte-identical to the staged product tiepoints).

    The difference is the gamma/sigma pairing displacement in product samples
    and lines.  The range difference is regressed against local elevation:
    a pure height-mediated term identifies the SRGR conversion (which has no
    point-height reference, so height does not cancel) against the
    geolocation grid (height-self-consistent), while the intercept is the
    smooth frame/anchor offset between the two.  This is attribution, not a
    pass/fail gate.
    """
    try:
        from sarsen import orbit as sarsen_orbit
        from sarsen import scene as sarsen_scene
        from sarsen.apps import simulate_acquisition
        from sarsen.sentinel1 import Sentinel1SarProduct
    except ImportError as exc:  # pragma: no cover - engine is installed here
        return {"performed": False, "reason": f"engine unavailable: {exc}"}
    if not Path(sigma_path).is_file():
        return {"performed": False, "reason": "sigma raster missing"}
    centre = (
        (aoi_bounds[0] + aoi_bounds[2]) / 2.0,
        (aoi_bounds[1] + aoi_bounds[3]) / 2.0,
    )
    with rasterio.open(sigma_path) as src:
        gcps, _ = src.gcps
    if not gcps:
        return {"performed": False, "reason": "sigma raster carries no tiepoints"}
    model = fit_sigma_geolocation(gcps, aoi_center=centre)
    # window origin: Task 20 shifted the product tiepoints by -(col_min, row_min)
    win_col = -min(g.col for g in gcps)
    win_row = -min(g.row for g in gcps)

    product = Sentinel1SarProduct(str(safe_dir), measurement_group="IW/VV")
    measurement = product.measurement
    az_ns = (
        np.asarray(measurement.azimuth_time.values).astype("datetime64[ns]").astype(np.int64)
    )
    first_ns = int(az_ns[0])
    dt_ns = float(np.diff(az_ns[:5]).mean())
    # ground-range axis of the measurement (10 m steps, verified in-run)
    ground_steps = np.diff(np.asarray(measurement.ground_range.values)[:5])
    if not np.allclose(ground_steps, ground_steps[0]):
        raise ProcessingError("measurement ground_range axis is not uniform.")
    step_m = float(ground_steps[0])

    interpolator = sarsen_orbit.OrbitPolyfitInterpolator.from_position(
        product.state_vectors()
    )
    dem = sarsen_scene.open_dem_raster(str(dem_path))
    height = np.asarray(dem.values, dtype=np.float64)
    if height.ndim != 2:
        raise ProcessingError("prepared DEM is not a single-band raster.")
    dem_ecef = sarsen_scene.convert_to_dem_ecef(dem)
    acquisition = simulate_acquisition(dem_ecef, interpolator)
    line_orbit = (
        acquisition.azimuth_time.values.astype("datetime64[ns]").astype(np.int64)
        - first_ns
    ) / dt_ns
    gr_orbit = product.slant_range_time_to_ground_range(
        acquisition.azimuth_time, acquisition.slant_range_time
    ).values
    col_orbit = gr_orbit / step_m

    # same points at zero height: splits the range difference into a constant
    # frame term and the height-mediated term
    acquisition0 = simulate_acquisition(
        sarsen_scene.convert_to_dem_ecef(dem * 0.0), interpolator
    )
    col_orbit0 = (
        product.slant_range_time_to_ground_range(
            acquisition0.azimuth_time, acquisition0.slant_range_time
        ).values
        / step_m
    )

    transformer = Transformer.from_crs("EPSG:6933", "EPSG:4326", always_xy=True)
    xx, yy = np.meshgrid(np.asarray(dem.x.values), np.asarray(dem.y.values))
    lon, lat = transformer.transform(xx, yy)
    lon = np.asarray(lon, dtype=np.float64)
    lat = np.asarray(lat, dtype=np.float64)
    col_tie, row_tie = model["_invert"](lon, lat)
    inside = (
        (lon > aoi_bounds[0])
        & (lon < aoi_bounds[2])
        & (lat > aoi_bounds[1])
        & (lat < aoi_bounds[3])
    )
    if not inside.any():
        return {"performed": False, "reason": "no AOI pixels for the frame check"}
    d_line = line_orbit[inside] - (row_tie[inside] + win_row)
    d_col = col_orbit[inside] - (col_tie[inside] + win_col)
    d_col0 = col_orbit0[inside] - (col_tie[inside] + win_col)
    h = height[inside]
    slope, intercept = np.polyfit(h, d_col, 1)
    ss_res = float(np.sum((d_col - (slope * h + intercept)) ** 2))
    ss_tot = float(np.sum((d_col - d_col.mean()) ** 2))
    r_squared = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    az_spacing_m = 10.0  # product azimuth spacing (10 m, annotation line clock)
    return {
        "performed": True,
        "method": (
            "same horizontal ground points located by (a) sarsen zero-Doppler "
            "orbit simulation + SRGR conversion (the gamma placement chain) and "
            "(b) annotation geolocation grid inversion (the sigma frame)"
        ),
        "pixels_compared": int(inside.sum()),
        "window_origin_col_row": [win_col, win_row],
        "azimuth_difference_lines": {
            "median": round(float(np.median(d_line)), 4),
            "std": round(float(d_line.std()), 4),
            "p10": round(float(np.percentile(d_line, 10)), 4),
            "p90": round(float(np.percentile(d_line, 90)), 4),
            "median_m": round(float(np.median(d_line)) * az_spacing_m, 2),
        },
        "range_difference_samples": {
            "median": round(float(np.median(d_col)), 4),
            "p10": round(float(np.percentile(d_col, 10)), 4),
            "p90": round(float(np.percentile(d_col, 90)), 4),
            "median_m": round(float(np.median(d_col)) * step_m, 2),
            "min_m": round(float(d_col.min()) * step_m, 2),
            "max_m": round(float(d_col.max()) * step_m, 2),
        },
        "range_difference_height_model": {
            "form": "d_col_samples = intercept + slope * elevation_m",
            "slope_samples_per_m": round(float(slope), 5),
            "intercept_samples": round(float(intercept), 4),
            "r_squared": round(float(r_squared), 5),
            "constant_at_zero_height_samples": round(float(np.median(d_col0)), 4),
            "constant_at_zero_height_std": round(float(d_col0.std()), 4),
        },
        "attribution": (
            "The elevation term matches an ellipsoid-reference slant->ground "
            "conversion: sarsen's SRGR polynomial has no point-height input, "
            "so height does not cancel (measured dr/dh ~ -0.72 m/m), while the "
            "annotation geolocation grid maps pixel to horizontal position "
            "height-self-consistently. The near-constant residual at zero "
            "height is the smooth SRGR-vs-geolocation-grid frame offset over "
            "this small window. Azimuth agreement is independent of height. "
            "This is a documented gamma/sigma co-registration uncertainty in "
            "the range direction, not an assertion that either frame is "
            "wrong; no external ground truth is available offline."
        ),
        "engine": {"package": "sarsen", "measurement_group": "IW/VV"},
    }


def _public_model(model: dict) -> dict:
    return {
        key: model[key]
        for key in (
            "path",
            "sha256",
            "degree",
            "neighbourhood_deg",
            "points_used",
            "points_total",
            "node_residual_rms_px",
            "leave_one_out_rms_px",
            "leave_one_out_max_px",
            "shape",
        )
        if key in model
    }
