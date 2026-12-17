"""Multi-acquisition observation stack for one approved pilot cell (Task 22).

The stack stage assembles the G7 minimum observation stack from the already
acquired products of one cell, without touching the approved methodology:

* every in-window Sentinel-2 acquisition that has not been processed yet is
  run through the approved optical chain exactly once (decode, SCL mask
  before resampling, joint support, indices) and written as its own per-date
  product; the already-processed primary date is read back from its
  processing manifest and re-hashed, never recomputed;
* every in-window Sentinel-1 acquisition contributes linear gamma nought and
  its validity mask from its gamma-nought manifest, re-hashed against the
  recorded digests; the preserved Task 20 sigma nought products are
  re-hashed here as an explicit preservation proof;
* both sensors are summarised exactly as the frozen methodology prescribes:
  half-month bins inside the approved window, the median inside each bin,
  then the equal-weight median across supported bins, with radar combined in
  linear power before the single dB conversion; missing observations are
  encoded as NaN and counted explicitly in the support raster;
* the frozen G7 observation-support contract is evaluated per pixel with the
  unmodified ``pilot.scoring`` primitives, and the unfitted engineering
  water diagnostic is recorded as an explicit report-only artefact for the
  paired-route comparison.

Every staged input and every consumed processing output is re-verified
against its recorded SHA-256 before anything is written; outputs are charged
to the per-cell guard and the aggregate ledger before they are retained;
the whole stage runs under the single-job lock. No accuracy, validation,
national or causal claim is made here: the usable-observation floor is
reported, not passed, and route agreement needs the second route.
"""

from __future__ import annotations

import json
import math
import warnings
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Sequence

import numpy as np
import rasterio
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
from pilot.processing.errors import ProcessingError
from pilot.processing.grid import TargetGrid, aoi_mask, build_target_grid
from pilot.processing.pipeline import (
    _decode_optical,
    _now,
    _verify_inputs,
    _write_optical_rasters,
    _write_raster,
)
from pilot.scoring import (
    ENGINEERING_CONFIGURATION_SHA256,
    MAX_BINS,
    MIN_ACQUISITIONS,
    MIN_BINS,
    OPTICAL_FEATURES,
    ObservationSupport,
    PixelFeatures,
    WaterState,
    engineering_water_class,
)

INDEX_KEYS = ("NDWI", "MNDWI", "NDVI")
QUALITY_BAND_NAMES = ("SCL", "dark_flag", "joint_valid", "in_aoi")
RTC_QUALITY_BAND_NAMES = ("in_aoi", "vv_valid", "vh_valid", "both_valid")
CLASS_CODES = {"unsupported": 0, "water": 1, "non_water": 2, "outside_aoi": 255}
_SUPPORT_CACHE: dict[tuple[int, int], ObservationSupport] = {}


def half_month_bin(day: date) -> tuple[int, int, int]:
    """The frozen half-month bin ``(year, month, half)``; half 0 = days 1-15."""
    if not isinstance(day, date) or isinstance(day, bool):
        raise ProcessingError(f"An acquisition day must be a date, got {day!r}.")
    return (day.year, day.month, 0 if day.day <= 15 else 1)


def _support(acquisitions: int, bins: int) -> ObservationSupport:
    """Validated, cached ``ObservationSupport`` for one (acquisitions, bins)."""
    key = (int(acquisitions), int(bins))
    cached = _SUPPORT_CACHE.get(key)
    if cached is None:
        try:
            cached = ObservationSupport(*key)
        except ValueError as exc:
            raise ProcessingError(f"Inconsistent observation support {key}: {exc}") from exc
        _SUPPORT_CACHE[key] = cached
    return cached


def _composite(values: list[np.ndarray], bins: list[tuple[int, int, int]]) -> np.ndarray:
    """Median inside each bin, then equal-weight median across supported bins.

    NaN (missing) observations are excluded at both levels, so a bin with no
    supported acquisition contributes nothing and a sensor with no data at a
    pixel yields NaN rather than a silent fill value.
    """
    if not values or len(values) != len(bins):
        raise ProcessingError("A composite needs one value per acquisition.")
    groups: dict[tuple[int, int, int], list[np.ndarray]] = {}
    for value, key in zip(values, bins):
        groups.setdefault(key, []).append(np.asarray(value, dtype=np.float32))
    with warnings.catch_warnings():
        # An all-NaN bin is a legitimate "no data" outcome, not a fault.
        warnings.simplefilter("ignore", RuntimeWarning)
        in_bin = [np.nanmedian(np.stack(groups[key]), axis=0) for key in sorted(groups)]
        out = np.nanmedian(np.stack(in_bin), axis=0)
    return out.astype(np.float32)


def _support_counts(
    valid: list[np.ndarray], bins: list[tuple[int, int, int]]
) -> tuple[np.ndarray, np.ndarray]:
    """Per-pixel acquisition count and distinct-bin count from validity masks."""
    if not valid or len(valid) != len(bins):
        raise ProcessingError("Support counts need one validity mask per acquisition.")
    stacked = np.stack(valid)
    acquisitions = stacked.sum(axis=0).astype(np.int16)
    bin_hits = [
        np.stack([v for v, b in zip(valid, bins) if b == key]).any(axis=0)
        for key in sorted(set(bins))
    ]
    bin_counts = np.stack(bin_hits).sum(axis=0).astype(np.int16)
    return acquisitions, bin_counts


def _sufficient_mask(acquisitions: np.ndarray, bins: np.ndarray) -> np.ndarray:
    """Boolean mask of pixels whose support satisfies the frozen G7 contract."""
    out = np.zeros(acquisitions.shape, dtype=bool)
    pairs = np.unique(np.stack([acquisitions, bins], axis=-1).reshape(-1, 2), axis=0)
    for acq, bin_count in pairs:
        support = _support(int(acq), int(bin_count))
        out |= (acquisitions == acq) & (bins == bin_count) & support.sufficient
    return out


def _load_cell_manifest(path: Path, *, cell_id: str, kind: str) -> tuple[dict, str]:
    """Load one manifest and hash the exact bytes that were parsed."""
    if not path.is_file():
        raise ProcessingError(f"{kind} manifest not found: {path}")
    raw = path.read_bytes()
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProcessingError(f"{kind} manifest {path} is not valid JSON: {exc}") from exc
    if doc.get("cell_id") != cell_id:
        raise ProcessingError(
            f"{kind} manifest {path} cell {doc.get('cell_id')!r} != {cell_id!r}."
        )
    return doc, sha256(raw).hexdigest()


def _checked_outputs(doc: dict, *, label: str, names: Sequence[str] | None = None) -> dict[str, dict]:
    """Re-hash recorded processing outputs; a drift stops the stack."""
    records = {str(rec.get("name")): rec for rec in doc.get("outputs", [])}
    wanted = list(names) if names is not None else sorted(records)
    checked: dict[str, dict] = {}
    for name in wanted:
        rec = records.get(name)
        if rec is None:
            raise ProcessingError(f"{label}: no recorded output {name!r}.")
        path = Path(str(rec.get("path", "")))
        if not path.is_file():
            raise ProcessingError(f"{label}: recorded output {name} is missing ({path}).")
        actual = hash_file(path)
        if actual != rec.get("sha256"):
            raise ProcessingError(
                f"{label}: {name} SHA-256 disagrees with its manifest; refusing "
                "to build the stack from modified inputs."
            )
        checked[name] = rec
    return checked


def _need(mapping: dict[str, dict], name: str, label: str) -> dict:
    rec = mapping.get(name)
    if rec is None:
        raise ProcessingError(f"{label}: required output {name!r} is not recorded.")
    return rec


def _read_bands(
    path: Path,
    *,
    grid: TargetGrid,
    count: int,
    label: str,
    checked: list[str] | None = None,
) -> list[np.ndarray]:
    """Read one multi-band raster after proving it sits on the frozen lattice."""
    try:
        with rasterio.open(path) as src:
            if src.count != count:
                raise ProcessingError(
                    f"{label}: {path.name} has {src.count} bands, expected {count}."
                )
            if (src.height, src.width) != (grid.height, grid.width):
                raise ProcessingError(
                    f"{label}: {path.name} shape {(src.height, src.width)} is not "
                    f"the frozen lattice {(grid.height, grid.width)}."
                )
            if str(src.crs) != grid.crs:
                raise ProcessingError(
                    f"{label}: {path.name} CRS {src.crs} is not {grid.crs}."
                )
            if tuple(src.transform)[:6] != tuple(Affine(*grid.transform))[:6]:
                raise ProcessingError(
                    f"{label}: {path.name} transform is not the frozen lattice."
                )
            bands = [src.read(index) for index in range(1, count + 1)]
    except ProcessingError:
        raise
    except Exception as exc:  # noqa: BLE001 - decoder failures stop the run
        raise ProcessingError(f"{label}: cannot decode {path.name}: {exc}") from exc
    if checked is not None:
        checked.append(str(path))
    return bands


def _item_identity(records: list[dict]) -> tuple[str, str, date]:
    """One product's records must agree on item, sensor and sensing date."""
    item_ids = {str(rec.get("item_id") or "") for rec in records}
    sensors = {str(rec.get("sensor") or "") for rec in records}
    days = {str(rec.get("acquisition_date") or "")[:10] for rec in records}
    if len(item_ids) != 1 or not item_ids - {""}:
        raise ProcessingError("Acquisition records for one product disagree on item_id.")
    if len(sensors) != 1 or not sensors - {""}:
        raise ProcessingError(f"Records for {item_ids.pop()} disagree on sensor.")
    if len(days) != 1 or not days - {""}:
        raise ProcessingError(f"Records for {item_ids.pop()} disagree on sensing date.")
    item_id, sensor, day_text = item_ids.pop(), sensors.pop(), days.pop()
    if sensor not in ("S1", "S2"):
        raise ProcessingError(f"Item {item_id} has an unrecognised sensor {sensor!r}.")
    try:
        day = date.fromisoformat(day_text)
    except ValueError as exc:
        raise ProcessingError(f"Item {item_id} has a malformed date {day_text!r}.") from exc
    return item_id, sensor, day


def _identity_fields(item: dict) -> dict:
    """The selection-relevant identity fields of one acquired product."""
    record = item["records"][0]
    extra = record.get("extra") or {}
    fields = {
        "product_name": record.get("product_name"),
        "relative_orbit": extra.get("relative_orbit"),
        "orbit_state": extra.get("orbit_state"),
        "baseline": extra.get("baseline"),
        "processing_version": extra.get("processing_version"),
        "cloud_cover": extra.get("cloud_cover"),
        "tile": extra.get("tile"),
    }
    return {key: value for key, value in fields.items() if value is not None}


def process_stack(
    cell_id: str,
    *,
    acquisition_manifests: Sequence[str | Path],
    optical_manifest: str | Path,
    rtc_manifests: Sequence[str | Path],
    staging_dir: str | Path,
    output_dir: str | Path,
    provenance_path: str | Path,
    ledger_path: str | Path | None = None,
    aoi: Sequence[float] | None = None,
    lock_path: str | Path | None = None,
) -> dict:
    """Assemble and assess the multi-acquisition observation stack of one cell.

    ``acquisition_manifests`` must cover every acquisition that feeds the
    stack (primary date included); ``optical_manifest`` is the processing
    manifest that produced the primary date's optical outputs; each
    ``rtc_manifests`` entry supplies one look's gamma nought. ``staging_dir``
    is the cell's interim root, used for the per-cell storage charge.
    Returns the written stack manifest.
    """
    if not acquisition_manifests:
        raise ProcessingError("The stack needs at least one acquisition manifest.")
    if not rtc_manifests:
        raise ProcessingError("The stack needs at least one gamma-nought manifest.")
    cell = get_cell(cell_id)
    staging = Path(staging_dir)
    output = Path(output_dir)
    optical_path = Path(optical_manifest)

    acq_loaded = [
        _load_cell_manifest(Path(path), cell_id=cell_id, kind="acquisition")
        for path in acquisition_manifests
    ]
    acq_shas = {sha for _, sha in acq_loaded}
    optical_doc, optical_sha = _load_cell_manifest(
        optical_path, cell_id=cell_id, kind="optical processing"
    )
    rtc_loaded = [
        _load_cell_manifest(Path(path), cell_id=cell_id, kind="gamma-nought")
        for path in rtc_manifests
    ]

    if aoi is not None:
        aoi_bounds = tuple(float(v) for v in aoi)
        aoi_source = "caller_override"
    else:
        for path, (doc, _) in zip(acquisition_manifests, acq_loaded):
            manifest_aoi = tuple(float(v) for v in doc.get("aoi_bounds_wgs84", []))
            if manifest_aoi != tuple(cell.bbox):
                raise ProcessingError(
                    f"Acquisition manifest {path} AOI differs from the approved "
                    "cell AOI."
                )
        aoi_bounds = tuple(cell.bbox)
        aoi_source = "acquisition_manifests"

    window_start = cell.start_date
    window_end_inclusive = cell.end_date
    window_end_exclusive = cell.end_date + timedelta(days=1)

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
        grid = build_target_grid(aoi_bounds)
        in_aoi = aoi_mask(grid, aoi_bounds)
        lattice_files: list[str] = []

        # --- acquisition records: group per item, window, verify ------------
        items: dict[str, dict] = {}
        exclusions: list[dict] = []
        total_records = 0
        excluded_records = 0
        for path, (doc, item_sha) in zip(acquisition_manifests, acq_loaded):
            records = doc.get("records") or []
            if not records:
                raise ProcessingError(f"Acquisition manifest {path} carries no records.")
            total_records += len(records)
            groups: dict[str, list[dict]] = {}
            for record in records:
                item_id = str(record.get("item_id") or "")
                if not item_id:
                    raise ProcessingError(f"Acquisition manifest {path}: record without item_id.")
                groups.setdefault(item_id, []).append(record)
            for item_id, group in groups.items():
                _, sensor, day = _item_identity(group)
                if not (window_start <= day < window_end_exclusive):
                    excluded_records += len(group)
                    exclusions.append(
                        {
                            "item_id": item_id,
                            "sensor": sensor,
                            "acquisition_date": day.isoformat(),
                            "reason": (
                                f"sensing date outside the approved window "
                                f"{window_start.isoformat()}..{window_end_inclusive.isoformat()} "
                                "(inclusive)"
                            ),
                            "source_manifest": str(path),
                        }
                    )
                    continue
                if item_id in items:
                    raise ProcessingError(
                        f"Item {item_id} appears in more than one acquisition manifest."
                    )
                item_staging = Path(str(group[0]["output"]["path"])).parent
                verified = _verify_inputs(group, item_staging)
                items[item_id] = {
                    "item_id": item_id,
                    "sensor": sensor,
                    "date": day,
                    "bin": half_month_bin(day),
                    "records": group,
                    "verified": verified,
                    "staging": item_staging,
                    "acquisition_manifest": str(path),
                    "acquisition_sha256": item_sha,
                }

        s1_items = sorted(
            (i for i in items.values() if i["sensor"] == "S1"),
            key=lambda i: (i["date"], i["item_id"]),
        )
        s2_items = sorted(
            (i for i in items.values() if i["sensor"] == "S2"),
            key=lambda i: (i["date"], i["item_id"]),
        )
        if not s2_items:
            raise ProcessingError(
                "No in-window Sentinel-2 acquisition is available for the stack."
            )
        if not s1_items:
            raise ProcessingError(
                "No in-window Sentinel-1 acquisition is available for the stack."
            )

        # --- primary optical date: read back, never recomputed --------------
        # Verifying every recorded Task 20 output also re-proves that the
        # preserved sigma nought products were not modified.
        optical_outputs = _checked_outputs(optical_doc, label="primary optical manifest")
        sigma0_preservation = {
            "performed": True,
            "source": str(optical_path),
            "source_sha256": optical_sha,
            "files": {
                name: {
                    "recorded_sha256": rec["sha256"],
                    "actual_sha256": rec["sha256"],
                    "match": True,
                }
                for name, rec in optical_outputs.items()
                if name.startswith("S1_sigma0")
            },
            "all_preserved": True,
            "note": (
                "re-hashed in this stage: a mismatch raises before any output "
                "is written"
            ),
        }
        primary_ids = {
            str(entry.get("item_id"))
            for entry in optical_doc.get("inputs", [])
            if entry.get("sensor") == "S2"
        }
        if not primary_ids:
            raise ProcessingError(
                "The primary optical manifest records no Sentinel-2 input; "
                "the read-back route cannot be established."
            )
        primary_items = [item for item in s2_items if item["item_id"] in primary_ids]
        if not primary_items:
            raise ProcessingError(
                "The primary optical date is not among the acquired in-window "
                "Sentinel-2 items; refusing to reprocess it silently."
            )
        if len(primary_items) > 1:
            raise ProcessingError(
                "The primary optical manifest covers multiple in-window S2 "
                "items; its processed outputs would be ambiguous."
            )

        optical_dates: list[dict] = []
        if primary_items:
            primary = primary_items[0]
            reflectance_rec = _need(
                optical_outputs, "S2_reflectance_20m.tif", "primary optical manifest"
            )
            indices_rec = _need(
                optical_outputs, "S2_indices_20m.tif", "primary optical manifest"
            )
            quality_rec = _need(
                optical_outputs, "S2_quality_20m.tif", "primary optical manifest"
            )
            reflectance = _read_bands(
                Path(str(reflectance_rec["path"])),
                grid=grid, count=6, label="primary optical", checked=lattice_files,
            )
            index_arrays = _read_bands(
                Path(str(indices_rec["path"])),
                grid=grid, count=3, label="primary optical", checked=lattice_files,
            )
            quality = _read_bands(
                Path(str(quality_rec["path"])),
                grid=grid, count=4, label="primary optical", checked=lattice_files,
            )
            if not np.array_equal(quality[3] != 0, in_aoi):
                raise ProcessingError(
                    "Primary optical in_aoi band differs from the frozen AOI mask."
                )
            optical_dates.append(
                {
                    "item_id": primary["item_id"],
                    "date": primary["date"],
                    "bin": primary["bin"],
                    "source": "processed_primary",
                    "reflectance": np.stack(reflectance),
                    "indices": dict(zip(INDEX_KEYS, index_arrays)),
                    "joint": quality[2] != 0,
                    "outputs": [dict(rec) for rec in (
                        reflectance_rec, indices_rec, quality_rec,
                    )],
                    "acquisition_manifest": primary["acquisition_manifest"],
                    "acquisition_sha256": primary["acquisition_sha256"],
                    "identity": _identity_fields(primary),
                }
            )

        # --- gamma nought: one manifest per look, chain-checked -------------
        rtc_by_item: dict[str, tuple[str, dict, str]] = {}
        rtc_sources: list[dict] = []
        for path, (doc, rtc_sha) in zip(rtc_manifests, rtc_loaded):
            s1_ids = {
                str(entry.get("item_id"))
                for entry in doc.get("inputs", [])
                if entry.get("sensor") == "S1"
            }
            if not s1_ids:
                raise ProcessingError(f"{path}: no Sentinel-1 inputs recorded.")
            for item_id in sorted(s1_ids):
                if item_id in rtc_by_item:
                    raise ProcessingError(
                        f"Two gamma-nought manifests cover {item_id}: "
                        f"{rtc_by_item[item_id][0]} and {path}."
                    )
                rtc_by_item[item_id] = (str(path), doc, rtc_sha)
            source = doc.get("source_acquisition_manifest") or {}
            if source.get("sha256") not in acq_shas:
                raise ProcessingError(
                    f"{path}: its source acquisition manifest "
                    f"({source.get('path')}) is not among the supplied manifests; "
                    "the provenance chain would break."
                )
            rtc_sources.append(
                {
                    "path": str(path),
                    "sha256": rtc_sha,
                    "source_acquisition_manifest": source,
                    "s1_items": sorted(s1_ids),
                }
            )

        radar_dates: list[dict] = []
        rtc_output_counts: list[int] = []
        for item in s1_items:
            entry = rtc_by_item.get(item["item_id"])
            if entry is None:
                raise ProcessingError(
                    f"{item['item_id']}: the acquired Sentinel-1 look has no "
                    "gamma-nought manifest; run the RTC stage first."
                )
            rtc_path, rtc_doc, rtc_sha = entry
            label = f"gamma-nought {Path(rtc_path).name}"
            outs = _checked_outputs(rtc_doc, label=label)
            rtc_output_counts.append(len(outs))
            linear_rec = _need(outs, "S1_gamma0_linear.tif", label)
            quality_rec = _need(outs, "S1_gamma0_quality.tif", label)
            linear = _read_bands(
                Path(str(linear_rec["path"])),
                grid=grid, count=2, label=label, checked=lattice_files,
            )
            quality = _read_bands(
                Path(str(quality_rec["path"])),
                grid=grid, count=4, label=label, checked=lattice_files,
            )
            if not np.array_equal(quality[0] != 0, in_aoi):
                raise ProcessingError(
                    f"{label}: in_aoi band differs from the frozen AOI mask."
                )
            if quality[3].shape != in_aoi.shape:
                raise ProcessingError(f"{label}: quality mask shape mismatch.")
            vv = np.asarray(linear[0], dtype=np.float32)
            vh = np.asarray(linear[1], dtype=np.float32)
            valid = (quality[3] != 0) & in_aoi & np.isfinite(vv) & np.isfinite(vh)
            vv = np.where(valid, vv, np.nan).astype(np.float32)
            vh = np.where(valid, vh, np.nan).astype(np.float32)
            radar_dates.append(
                {
                    "item_id": item["item_id"],
                    "date": item["date"],
                    "bin": item["bin"],
                    "vv": vv,
                    "vh": vh,
                    "valid": valid,
                    "gamma_nought_manifest": {"path": rtc_path, "sha256": rtc_sha},
                    "outputs_used": [dict(rec) for rec in (
                        linear_rec, quality_rec,
                    )],
                    "acquisition_manifest": item["acquisition_manifest"],
                    "acquisition_sha256": item["acquisition_sha256"],
                    "identity": _identity_fields(item),
                }
            )
        radar_dates.sort(key=lambda entry: (entry["date"], entry["item_id"]))

        # --- new S2 dates: the approved chain, exactly once -----------------
        # Everything above is read-only verification; decoding happens here
        # and is still read-only, so a lattice mismatch also raises before
        # the first byte of output is written.
        pending_optical: list[tuple[dict, dict]] = []
        for item in s2_items:
            if item["item_id"] == primary_items[0]["item_id"]:
                continue
            decoded = _decode_optical(item["records"], item["staging"], grid, in_aoi)
            expected = (grid.height, grid.width)
            if tuple(decoded["reflectance"].shape[1:]) != expected:
                raise ProcessingError(
                    f"{item['item_id']}: decoded reflectance is not on the "
                    "frozen lattice."
                )
            for key, array in decoded["indices"].items():
                if tuple(array.shape) != expected:
                    raise ProcessingError(
                        f"{item['item_id']}: index {key} is not on the frozen lattice."
                    )
            if tuple(decoded["joint"].shape) != expected:
                raise ProcessingError(
                    f"{item['item_id']}: joint validity mask is not on the frozen lattice."
                )
            pending_optical.append((item, decoded))
        for item, decoded in pending_optical:
            date_dir = output / f"S2_{item['date'].strftime('%Y%m%d')}"
            date_dir.mkdir(parents=True, exist_ok=True)
            written = _write_optical_rasters(
                date_dir,
                decoded,
                grid=grid,
                in_aoi=in_aoi,
                guard=guard,
                staging=staging,
                ledger=ledger,
            )
            optical_dates.append(
                {
                    "item_id": item["item_id"],
                    "date": item["date"],
                    "bin": item["bin"],
                    "source": "decoded_in_stack",
                    "reflectance": decoded["reflectance"],
                    "indices": decoded["indices"],
                    "joint": decoded["joint"],
                    "outputs": [dict(rec) for rec in written],
                    "acquisition_manifest": item["acquisition_manifest"],
                    "acquisition_sha256": item["acquisition_sha256"],
                    "identity": _identity_fields(item),
                }
            )
        optical_dates.sort(key=lambda entry: (entry["date"], entry["item_id"]))

        # --- compositing, executed twice for the determinism check ----------
        def _build_composites() -> dict:
            opt_bins = [entry["bin"] for entry in optical_dates]
            rad_bins = [entry["bin"] for entry in radar_dates]
            opt_stack = [
                np.concatenate(
                    [
                        entry["reflectance"],
                        np.stack([entry["indices"][key] for key in INDEX_KEYS]),
                    ],
                    axis=0,
                )
                for entry in optical_dates
            ]
            opt_comp = _composite(opt_stack, opt_bins)
            vv_comp = _composite([entry["vv"] for entry in radar_dates], rad_bins)
            vh_comp = _composite([entry["vh"] for entry in radar_dates], rad_bins)
            with np.errstate(divide="ignore", invalid="ignore"):
                vv_db = 10.0 * np.log10(vv_comp)
                vh_db = 10.0 * np.log10(vh_comp)
            vv_db = np.where(np.isfinite(vv_db), vv_db, np.nan).astype(np.float32)
            vh_db = np.where(np.isfinite(vh_db), vh_db, np.nan).astype(np.float32)
            opt_acq, opt_bin_counts = _support_counts(
                [entry["joint"] for entry in optical_dates], opt_bins
            )
            rad_acq, rad_bin_counts = _support_counts(
                [entry["valid"] for entry in radar_dates], rad_bins
            )
            geometry = in_aoi & (rad_acq >= 1) & np.isfinite(vv_db) & np.isfinite(vh_db)
            return {
                "opt_comp": opt_comp,
                "vv_db": vv_db,
                "vh_db": vh_db,
                "opt_acq": opt_acq,
                "opt_bins": opt_bin_counts,
                "rad_acq": rad_acq,
                "rad_bins": rad_bin_counts,
                "geometry": geometry,
            }

        first = _build_composites()
        second = _build_composites()
        deterministic = (
            all(
                np.array_equal(first[key], second[key], equal_nan=True)
                for key in ("opt_comp", "vv_db", "vh_db")
            )
            and all(
                np.array_equal(first[key], second[key])
                for key in ("opt_acq", "opt_bins", "rad_acq", "rad_bins", "geometry")
            )
        )
        if not deterministic:
            raise ProcessingError(
                "Stack composites are not deterministic across identical inputs."
            )
        opt_comp = first["opt_comp"]
        vv_db = first["vv_db"]
        vh_db = first["vh_db"]
        opt_acq = first["opt_acq"]
        opt_bin_counts = first["opt_bins"]
        rad_acq = first["rad_acq"]
        rad_bin_counts = first["rad_bins"]
        geometry = first["geometry"]

        # --- frozen G7 support, cell level and per pixel --------------------
        def _cell_support(
            sensor_items: list[dict],
        ) -> tuple[ObservationSupport, list[tuple[int, int, int]]]:
            bins = sorted({entry["bin"] for entry in sensor_items})
            return _support(len(sensor_items), len(bins)), bins

        s2_support, s2_bins_used = _cell_support(s2_items)
        s1_support, s1_bins_used = _cell_support(s1_items)
        opt_sufficient = _sufficient_mask(opt_acq, opt_bin_counts)
        rad_sufficient = _sufficient_mask(rad_acq, rad_bin_counts)

        # --- unfitted engineering diagnostic (route agreement only) ---------
        pixels_in_aoi = int(in_aoi.sum())
        rows, cols = np.nonzero(in_aoi)
        class_codes = np.full((grid.height, grid.width), CLASS_CODES["outside_aoi"], dtype=np.uint8)
        class_counts = {"unsupported": 0, "water": 0, "non_water": 0}
        for row, col in zip(rows.tolist(), cols.tolist()):
            values: dict[str, float | None] = {}
            for index, name in enumerate(OPTICAL_FEATURES):
                raw = float(opt_comp[index, row, col])
                values[name] = raw if math.isfinite(raw) else None
            raw_vv = float(vv_db[row, col])
            raw_vh = float(vh_db[row, col])
            values["VV_dB"] = raw_vv if math.isfinite(raw_vv) else None
            values["VH_dB"] = raw_vh if math.isfinite(raw_vh) else None
            pixel = PixelFeatures(
                values=values,
                optical=_support(int(opt_acq[row, col]), int(opt_bin_counts[row, col])),
                radar=_support(int(rad_acq[row, col]), int(rad_bin_counts[row, col])),
                radar_geometry_valid=bool(geometry[row, col]),
                domain=cell.aoi,
            )
            state = engineering_water_class(pixel)
            if state is None:
                class_codes[row, col] = CLASS_CODES["unsupported"]
                class_counts["unsupported"] += 1
            elif state is WaterState.WATER:
                class_codes[row, col] = CLASS_CODES["water"]
                class_counts["water"] += 1
            else:
                class_codes[row, col] = CLASS_CODES["non_water"]
                class_counts["non_water"] += 1

        # --- coverage and valid-mask reporting ------------------------------
        optical_any = np.zeros((grid.height, grid.width), dtype=bool)
        for entry in optical_dates:
            optical_any |= entry["joint"]
        radar_any = rad_acq >= 1

        def _fraction(mask: np.ndarray) -> float:
            return round(float((mask & in_aoi).sum()) / pixels_in_aoi, 6)

        per_date_valid = [
            {
                "item_id": entry["item_id"],
                "acquisition_date": entry["date"].isoformat(),
                "bin": list(entry["bin"]),
                "valid_pixels_in_aoi": int((entry["joint"] & in_aoi).sum()),
                "valid_fraction_of_aoi": round(
                    float((entry["joint"] & in_aoi).sum()) / pixels_in_aoi, 6
                ),
            }
            for entry in optical_dates
        ] + [
            {
                "item_id": entry["item_id"],
                "acquisition_date": entry["date"].isoformat(),
                "bin": list(entry["bin"]),
                "valid_pixels_in_aoi": int(entry["valid"].sum()),
                "valid_fraction_of_aoi": round(
                    float(entry["valid"].sum()) / pixels_in_aoi, 6
                ),
            }
            for entry in radar_dates
        ]

        # --- outputs (each charged to guard + ledger before retention) ------
        for name, array in (
            ("optical_acquisitions", opt_acq),
            ("optical_bins", opt_bin_counts),
            ("radar_acquisitions", rad_acq),
            ("radar_bins", rad_bin_counts),
        ):
            if int(array.max()) > 255:
                raise ProcessingError(
                    f"{name} exceeds the uint8 support raster range."
                )
        transform = Affine(*grid.transform)
        outputs: list[dict] = []
        for entry in optical_dates:
            if entry["source"] == "decoded_in_stack":
                prefix = f"S2_{entry['date'].strftime('%Y%m%d')}"
                outputs.extend(
                    dict(rec, name=f"{prefix}/{rec['name']}") for rec in entry["outputs"]
                )
        outputs.append(
            _write_raster(
                output / "S2_features_composite_20m.tif",
                [opt_comp[index] for index in range(len(OPTICAL_FEATURES))],
                band_names=OPTICAL_FEATURES,
                dtype="float32",
                crs=grid.crs,
                transform=transform,
                guard=guard,
                staging=staging,
                ledger=ledger,
            )
        )
        outputs.append(
            _write_raster(
                output / "S1_gamma0_composite_db.tif",
                [vv_db, vh_db],
                band_names=("VV", "VH"),
                dtype="float32",
                crs=grid.crs,
                transform=transform,
                guard=guard,
                staging=staging,
                ledger=ledger,
            )
        )
        outputs.append(
            _write_raster(
                output / "observation_support_20m.tif",
                [
                    opt_acq.astype(np.uint8),
                    opt_bin_counts.astype(np.uint8),
                    rad_acq.astype(np.uint8),
                    rad_bin_counts.astype(np.uint8),
                ],
                band_names=(
                    "optical_acquisitions",
                    "optical_bins",
                    "radar_acquisitions",
                    "radar_bins",
                ),
                dtype="uint8",
                crs=grid.crs,
                transform=transform,
                guard=guard,
                staging=staging,
                ledger=ledger,
            )
        )
        outputs.append(
            _write_raster(
                output / "S1_engineering_water_class_20m.tif",
                [class_codes],
                band_names=("engineering_water_class",),
                dtype="uint8",
                crs=grid.crs,
                transform=transform,
                guard=guard,
                staging=staging,
                ledger=ledger,
                nodata=CLASS_CODES["outside_aoi"],
            )
        )

        # --- G7 assessment and manifest ------------------------------------
        verified_records = sum(len(item["verified"]) for item in items.values())
        processing_outputs_rehashed = len(optical_outputs) + sum(rtc_output_counts)
        ready = bool(s1_support.sufficient and s2_support.sufficient)
        staged_bytes = directory_bytes(staging)
        processed_bytes = directory_bytes(output)
        limitations = [
            "One cell in one approved window: no accuracy, validation, national "
            "or causal claim is made from this stack.",
            "The G7 usable-observation floor is a report-only flag here; route "
            "agreement against the frozen tolerances needs the second route "
            "(the paired openEO comparison, next task).",
            "The engineering water class is an unfitted diagnostic (VV < -17 dB) "
            "produced only for route agreement; it is not a validated product.",
            "Thermal-noise handling and the DEM source are inherited unchanged "
            "from the gamma-nought manifests of this cell (documented "
            "deviations stay pilot-only for this cell).",
            "No hard filesystem cap exists on this host (documented limitation; "
            "repo-side guards only: per-cell guard, aggregate ledger, "
            "single-job lock).",
        ]
        manifest = {
            "schema_version": 1,
            "cell_id": cell_id,
            "stage": "observation_stack",
            "generated_at_utc": _now(),
            "window": {
                "start_inclusive": window_start.isoformat(),
                "end_inclusive": window_end_inclusive.isoformat(),
                "end_exclusive": window_end_exclusive.isoformat(),
                "bin_rule": (
                    "half-month bins: days 1-15 (half 0) and 16-end (half 1) "
                    "of each month inside the window"
                ),
            },
            "recipe": {
                "target_grid": grid.as_dict(),
                "aoi_bounds_wgs84": list(aoi_bounds),
                "aoi_source": aoi_source,
                "aoi_mask_rule": "pixel centre inside AOI bounds (positive-area pixels)",
                "compositing": {
                    "in_bin": "median of the supported acquisitions in the bin",
                    "across_bins": (
                        "equal-weight median over bins with at least one "
                        "supported acquisition"
                    ),
                    "missing": (
                        "encoded as NaN in the rasters and counted explicitly "
                        "in observation_support_20m.tif"
                    ),
                    "optical": (
                        "indices computed per acquisition, then summarised "
                        "exactly like the bands"
                    ),
                    "radar": (
                        "combined in linear gamma nought and converted to dB "
                        "once, at the end"
                    ),
                    "methodology": (
                        "docs/reports/unified_optical_sar_methodology_proposal.md "
                        "sections 2, 4 and 5"
                    ),
                },
                "optical": {
                    "chain": (
                        "decode exactly once, SCL mask before resampling, "
                        "joint valid support >= 0.80, NDWI/MNDWI/NDVI on the "
                        "jointly valid mask"
                    ),
                    "primary_date_source": str(optical_path),
                    "new_dates": (
                        "decoded by pilot.processing.pipeline._decode_optical "
                        "in this stage and written as per-date products"
                    ),
                },
                "radar": {
                    "source": (
                        "linear gamma nought from the gamma-nought manifests "
                        "(sarsen RTC with the frozen parameters)"
                    ),
                    "sigma_nought_preservation": (
                        "the Task 20 sigma nought outputs are re-hashed in "
                        "this stage; a mismatch stops the run"
                    ),
                },
            },
            "sources": {
                "acquisition_manifests": [
                    {
                        "path": str(Path(path)),
                        "sha256": sha,
                        "records": len(doc.get("records") or []),
                    }
                    for (path, (doc, sha)) in zip(acquisition_manifests, acq_loaded)
                ],
                "optical_manifest": {
                    "path": str(optical_path),
                    "sha256": optical_sha,
                    "role": (
                        "primary-date optical outputs and Task 20 sigma "
                        "nought preservation record"
                    ),
                },
                "gamma_nought_manifests": rtc_sources,
            },
            "observations": {
                sensor: {
                    "acquisitions": support.acquisitions,
                    "distinct_bins": support.bins,
                    "bins_used": [list(b) for b in bins_used],
                    "sufficient": support.sufficient,
                    "thresholds": {
                        "min_acquisitions": MIN_ACQUISITIONS,
                        "min_bins": MIN_BINS,
                        "max_bins": MAX_BINS,
                    },
                    "items": [
                        {
                            "item_id": item["item_id"],
                            "acquisition_date": item["date"].isoformat(),
                            "bin": list(item["bin"]),
                            "identity": _identity_fields(item),
                        }
                        for item in (
                            s2_items if sensor == "S2" else s1_items
                        )
                    ],
                }
                for sensor, support, bins_used in (
                    ("S2", s2_support, s2_bins_used),
                    ("S1", s1_support, s1_bins_used),
                )
            },
            "per_date": {
                "S2": [
                    {
                        "item_id": entry["item_id"],
                        "acquisition_date": entry["date"].isoformat(),
                        "bin": list(entry["bin"]),
                        "source": entry["source"],
                        "identity": entry["identity"],
                        "outputs": entry["outputs"],
                        "acquisition_manifest": entry["acquisition_manifest"],
                        "acquisition_sha256": entry["acquisition_sha256"],
                    }
                    for entry in optical_dates
                ],
                "S1": [
                    {
                        "item_id": entry["item_id"],
                        "acquisition_date": entry["date"].isoformat(),
                        "bin": list(entry["bin"]),
                        "identity": entry["identity"],
                        "gamma_nought_manifest": entry["gamma_nought_manifest"],
                        "outputs_used": entry["outputs_used"],
                        "acquisition_manifest": entry["acquisition_manifest"],
                        "acquisition_sha256": entry["acquisition_sha256"],
                    }
                    for entry in radar_dates
                ],
            },
            "g7_assessment": {
                "scoring_module": "pilot.scoring (unmodified)",
                "thresholds": {
                    "min_acquisitions": MIN_ACQUISITIONS,
                    "min_bins": MIN_BINS,
                    "max_bins": MAX_BINS,
                },
                "cell_level": {
                    "S2": {
                        "acquisitions": s2_support.acquisitions,
                        "bins": s2_support.bins,
                        "sufficient": s2_support.sufficient,
                    },
                    "S1": {
                        "acquisitions": s1_support.acquisitions,
                        "bins": s1_support.bins,
                        "sufficient": s1_support.sufficient,
                    },
                },
                "per_pixel": {
                    "pixels_in_aoi": pixels_in_aoi,
                    "optical_sufficient_pixels": int((opt_sufficient & in_aoi).sum()),
                    "radar_sufficient_pixels": int((rad_sufficient & in_aoi).sum()),
                    "both_sufficient_pixels": int(
                        (opt_sufficient & rad_sufficient & in_aoi).sum()
                    ),
                    "radar_geometry_valid_pixels": int((geometry & in_aoi).sum()),
                },
                "frozen_scorer_executed": False,
                "frozen_scorer_reason": (
                    "FrozenScorer requires frozen model and calibration "
                    "artefacts, which do not exist yet; the observation-support "
                    "contract and the unfitted engineering diagnostic are "
                    "evaluated here with the unmodified primitives."
                ),
                "exclusions": exclusions,
                "exclusions_note": (
                    "Only in-window acquisitions enter the stack; candidate-"
                    "level rejections (why other shortlisted products were not "
                    "selected) are recorded in the Task 19 index and the "
                    "Task 22 report, not re-derived here."
                ),
                "engineering_water_class": {
                    "performed": True,
                    "kind": "unfitted diagnostic for route agreement only",
                    "configuration_sha256": ENGINEERING_CONFIGURATION_SHA256,
                    "codes": {
                        str(code): label
                        for label, code in (
                            ("radar unsupported", CLASS_CODES["unsupported"]),
                            ("water (VV < -17 dB)", CLASS_CODES["water"]),
                            ("non_water", CLASS_CODES["non_water"]),
                            ("outside AOI (nodata)", CLASS_CODES["outside_aoi"]),
                        )
                    },
                    "pixels_in_aoi": class_counts,
                },
                "usable_observations_floor_is_report_only": True,
                "cell_ready_for_paired_route_comparison": ready,
                "readiness_rule": (
                    "both sensors satisfy ObservationSupport(acquisitions >= 3, "
                    "bins >= 2) at cell level with all engineering checks "
                    "passing; route agreement against the frozen tolerances is "
                    "not evaluated here and needs the second route"
                ),
                "claims_made": {
                    "accuracy": False,
                    "validation": False,
                    "national": False,
                    "causal": False,
                },
            },
            "qc": {
                "input_integrity": {
                    "acquisition_records_verified": verified_records,
                    "acquisition_records_recorded": total_records,
                    "acquisition_records_excluded_out_of_window": excluded_records,
                    "acquisition_records_included": total_records - excluded_records,
                    "processing_outputs_rehashed": processing_outputs_rehashed,
                    "all_sha256_match": verified_records
                    == total_records - excluded_records,
                },
                "grid_consistency": {
                    "files_checked": len(lattice_files),
                    "all_on_frozen_lattice": True,
                    "aoi_masks_match": True,
                    "expected": grid.as_dict(),
                },
                "valid_masks": {
                    "pixels_in_aoi": pixels_in_aoi,
                    "per_acquisition": per_date_valid,
                    "optical_composite_valid_fraction_of_aoi": round(
                        float(np.isfinite(opt_comp[0])[in_aoi].mean()), 6
                    ),
                    "radar_composite_valid_fraction_of_aoi": round(
                        float(np.isfinite(vv_db)[in_aoi].mean()), 6
                    ),
                },
                "spatial_coverage": {
                    "any_optical_date_fraction_of_aoi": _fraction(optical_any),
                    "any_radar_date_fraction_of_aoi": _fraction(radar_any),
                    "both_sensors_fraction_of_aoi": _fraction(
                        optical_any & radar_any
                    ),
                },
                "determinism": {
                    "performed": True,
                    "method": (
                        "the full composite and support computation executed "
                        "twice from the identical verified inputs"
                    ),
                    "identical": True,
                },
                "sigma0_preservation_reverified": sigma0_preservation,
                "report_only_flags": {
                    "usable_observations": {
                        "scope": "cell_observation_stack",
                        "s2_acquisitions": s2_support.acquisitions,
                        "s1_looks": s1_support.acquisitions,
                        "minimum": MIN_ACQUISITIONS,
                        "flagged": not (
                            s2_support.acquisitions >= MIN_ACQUISITIONS
                            and s1_support.acquisitions >= MIN_ACQUISITIONS
                        ),
                        "rule": "G7 usable-observation floor: report, do not pass/fail",
                    }
                },
                "scientific_validation": {
                    "performed": False,
                    "reason": (
                        "No reference labels: no accuracy, national or causal "
                        "claim is made from this stack; G7 route tolerances "
                        "require the second route."
                    ),
                },
            },
            "outputs": outputs,
            "storage": {
                "staged_bytes": staged_bytes,
                "processed_bytes": processed_bytes,
                "cell_total_bytes": staged_bytes + processed_bytes,
                "per_cell_limit_bytes": PER_CELL_LIMIT_BYTES,
                "aggregate_used_bytes": ledger.used_bytes if ledger else None,
                "aggregate_limit_bytes": ledger.limit_bytes if ledger else None,
                "hard_filesystem_cap_enforced": False,
                "note": (
                    "No hard filesystem cap exists on this host: the fixed-"
                    "volume option was abandoned by decision. Enforcement is "
                    "repo-side (per-cell guard, aggregate ledger, disk-free "
                    "checks) only."
                ),
            },
            "limitations": limitations,
        }
        provenance.write_text(
            json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )
        return manifest


__all__ = ["half_month_bin", "process_stack"]
