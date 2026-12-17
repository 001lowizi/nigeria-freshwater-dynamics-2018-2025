"""Bounded live acquisition for one approved pilot cell (Task 20).

The driver resolves the exact asset pins from the Task 19 STAC candidate
index, validates credentials against the live endpoint with a signed HEAD,
acquires only the AOI-bounded bytes required to build small staged subsets,
and writes a credential-free provenance manifest.

Contracts enforced here:

* credentials come from a local ``.env`` file, are never printed, formatted
  or written to any output; the server is the authority for their validity
  (a live signed HEAD must return 200; 401/403 stops the run);
* a live object whose size disagrees with the pinned catalogue size stops
  the run (``PinMismatchError``) - catalogue metadata never proves object
  identity at acquisition time;
* every imagery read is a bounded set of ranges under a per-object cap and
  a cell-wide transfer budget; metadata/annotation files are read whole only
  under an explicit metadata cap and are recorded as full-object reads;
* AOI clipping happens before anything is retained: staged files are tile
  subsets covering the AOI window plus a one-tile processing margin, never
  full scenes or product archives;
* staging writes are accounted against the 20 GB per-cell guard and the
  pilot-wide aggregate ledger before they happen.

No hard filesystem cap exists on this machine (the fixed-volume option was
abandoned); that is a documented limitation recorded in the manifest, not an
enforced control. The repo guards above are the enforced controls.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import math
import re
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from pyproj import Transformer

from pilot.acquisition.bounded import (
    BoundedReadError,
    Jp2Block,
    ObjectInfo,
    S3ObjectClient,
    TiffBlock,
    UrllibRangeTransport,
    build_jp2_subset,
    build_tiff_subset,
    read_entry_value,
    read_jp2_layout,
    read_tile_table,
    read_tiff_layout,
    TAG_MODEL_TIEPOINT,
)
from pilot.acquisition.resources import (
    AggregateLedger,
    CellStorageGuard,
    SingleJobLock,
    hash_file,
)
from pilot.acquisition.s3 import (
    RangeBudgetExceeded,
    S3Credentials,
    S3Error,
    S3RevisionError,
    TransferBudget,
)
from pilot.acquisition.workload import get_cell

__all__ = [
    "AssetPin",
    "GeolocationError",
    "Jp2Georef",
    "MetadataTooLarge",
    "PinMismatchError",
    "PinResolutionError",
    "PixelWindow",
    "acquire_cell",
    "jp2_block_for_window",
    "jp2_window",
    "load_env_credentials",
    "parse_jp2_georef",
    "resolve_asset_pins",
    "resolve_item_pins",
    "s1_window_from_tiepoints",
    "tiff_block_for_window",
]

# Bounded-read budgets. These are enforced by the code, not advisory.
DEFAULT_TRANSFER_BUDGET_BYTES = 4_000_000_000
DEFAULT_PER_OBJECT_CAP_BYTES = 256_000_000
DEFAULT_METADATA_CAP_BYTES = 8_000_000

# Imagery asset keys per sensor, from the approved methodology feature set.
S2_BAND_KEYS_10M = ("B02_10m", "B03_10m", "B04_10m", "B08_10m")
S2_BAND_KEYS_20M = ("B11_20m", "B12_20m")
S2_QA_KEYS_20M = ("SCL_20m", "CLD_20m")
S2_METADATA_KEYS = ("product_metadata", "granule_metadata")
S1_MEASUREMENT_KEYS = ("vv", "vh")
S1_ANNOTATION_KEYS = (
    "schema-calibration-vv",
    "schema-calibration-vh",
    "schema-noise-vv",
    "schema-noise-vh",
    "schema-product-vv",
    "schema-product-vh",
)

_ENV_LINE = re.compile(
    r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$"
)


class PinResolutionError(S3Error):
    """The pinned asset set cannot be resolved from the Task 19 index."""


class PinMismatchError(S3RevisionError):
    """The live object disagrees with the pinned catalogue identity."""


class GeolocationError(BoundedReadError):
    """Georeferencing could not be parsed or does not fit the AOI."""


class MetadataTooLarge(BoundedReadError):
    """A whole-file metadata read would exceed the metadata cap."""


# --------------------------------------------------------------------------
# Credentials
# --------------------------------------------------------------------------


def load_env_credentials(env_path: str | Path) -> S3Credentials:
    """Load S3 keys from a local ``.env`` file into an explicit mapping.

    The values are never logged, formatted or returned anywhere except inside
    the credential object. ``CDSE_S3_EXPIRES_AT`` is deliberately ignored: the
    local expiry claim is untrusted, and the server is the authority (validated
    by a live signed HEAD before any acquisition).
    """
    path = Path(env_path)
    if not path.is_file():
        raise PinResolutionError(f"Credential file not found: {path}")
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = _ENV_LINE.match(line)
        if match:
            values[match.group(1)] = match.group(2).strip().strip('"').strip("'")
    access = values.get("CDSE_S3_ACCESS_KEY", "").strip()
    secret = values.get("CDSE_S3_SECRET_KEY", "").strip()
    if not access or not secret:
        raise PinResolutionError(
            "CDSE_S3_ACCESS_KEY/CDSE_S3_SECRET_KEY are missing from the env file."
        )
    return S3Credentials(
        access_key=access,
        secret_key=secret,
        session_token=values.get("CDSE_S3_SESSION_TOKEN", "").strip() or None,
        expires_at=None,
    )


# --------------------------------------------------------------------------
# Asset pins
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class AssetPin:
    """One exact, pinned object required for the cell."""

    asset_key: str
    uri: str
    expected_size: int
    kind: str  # s2_band | s2_qa | s2_metadata | s1_measurement | s1_annotation | safe_manifest
    sensor: str  # S2 | S1
    resolution_m: int | None
    item_id: str
    product_name: str
    acquisition_date: str
    extra: Mapping[str, object] = field(default_factory=dict)

    @property
    def is_metadata(self) -> bool:
        return self.kind in ("s2_metadata", "s1_annotation", "safe_manifest")

    @property
    def is_imagery(self) -> bool:
        return self.kind in ("s2_band", "s2_qa", "s1_measurement")


def _load_index(index_path: str | Path) -> dict:
    path = Path(index_path)
    if not path.is_file():
        raise PinResolutionError(f"Task 19 index not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _cell_entry(index: dict, cell_id: str) -> dict:
    entry = next(
        (c for c in index.get("cells", []) if c.get("cell_id") == cell_id), None
    )
    if entry is None:
        raise PinResolutionError(f"{cell_id} is not present in the index.")
    return entry


def _shortlist_item(entry: dict, item_id: str, role: str) -> dict:
    item = next(
        (i for i in entry.get("shortlist", []) if i.get("item_id") == item_id), None
    )
    if item is None:
        raise PinResolutionError(f"{role} {item_id} missing from shortlist.")
    return item


def _asset_pins_for_item(item: dict, sensor: str) -> list[AssetPin]:
    """The bounded asset set one shortlisted item contributes.

    Exactly the methodology-required keys for the sensor: the six analysis
    bands, SCL/CLD, the L2A metadata and the SAFE manifest for Sentinel-2;
    the noise/calibration/product annotations, the VV/VH measurement and the
    SAFE manifest for Sentinel-1. OData product ZIPs and thumbnails are never
    selected.
    """

    def _assets(item: dict) -> dict[str, dict]:
        raw = item.get("assets")
        if isinstance(raw, dict):
            return raw
        return {a["key"]: a for a in raw}

    def _uri(asset: dict) -> str:
        href = str(asset.get("href", ""))
        if not href.startswith("s3://"):
            raise PinResolutionError(
                f"Selected asset href is not an s3:// object: {href[:80]}"
            )
        return href

    pins: list[AssetPin] = []

    def add(item: dict, key: str, kind: str, sensor: str, res: int | None) -> None:
        assets = _assets(item)
        asset = assets.get(key)
        if asset is None:
            raise PinResolutionError(f"Asset {key!r} missing on {item.get('item_id')}")
        size = asset.get("size_bytes")
        if type(size) is not int or size <= 0:
            raise PinResolutionError(f"Asset {key!r} has no usable size_bytes.")
        pins.append(
            AssetPin(
                asset_key=key,
                uri=_uri(asset),
                expected_size=size,
                kind=kind,
                sensor=sensor,
                resolution_m=res,
                item_id=str(item.get("item_id", "")),
                product_name=str(item.get("product_name") or item.get("item_id", "")),
                acquisition_date=str(item.get("acquisition_date")
                                     or item.get("datetime", ""))[:10],
                extra={
                    k: item.get(k)
                    for k in (
                        "processing_version",
                        "baseline",
                        "tile",
                        "relative_orbit",
                        "orbit_state",
                        "polarisations",
                        "cloud_cover",
                        "product_uuid",
                        "s3_root",
                    )
                    if item.get(k) is not None
                },
            )
        )

    if sensor == "S2":
        for key in S2_BAND_KEYS_10M:
            add(item, key, "s2_band", "S2", 10)
        for key in S2_BAND_KEYS_20M:
            add(item, key, "s2_band", "S2", 20)
        for key in S2_QA_KEYS_20M:
            add(item, key, "s2_qa", "S2", 20)
        for key in S2_METADATA_KEYS:
            add(item, key, "s2_metadata", "S2", None)
        add(item, "safe_manifest", "safe_manifest", "S2", None)
    elif sensor == "S1":
        for key in S1_ANNOTATION_KEYS:
            add(item, key, "s1_annotation", "S1", None)
        for key in S1_MEASUREMENT_KEYS:
            add(item, key, "s1_measurement", "S1", None)
        add(item, "safe_manifest", "safe_manifest", "S1", None)
    else:
        raise PinResolutionError(
            f"Item {item.get('item_id')} has no recognised sensor: {sensor!r}."
        )
    return pins


def resolve_asset_pins(
    cell_id: str, index_path: str | Path
) -> tuple[AssetPin, ...]:
    """Resolve the exact bounded asset set for one approved cell.

    The S2 scene is the tile's ``primary_item_id`` recommendation and the S1
    product is the anchor datatake from the Task 19 index; only the asset keys
    required by the approved methodology are selected. OData product ZIPs and
    thumbnails are never selected.
    """
    cell = get_cell(cell_id)  # raises for anything outside the manifest
    index = _load_index(index_path)
    entry = _cell_entry(index, cell_id)

    # --- S2 primary scene ------------------------------------------------
    tile = cell.s2_tiles[0]
    rec = entry.get("s2", {}).get("recommendations", {}).get(tile, {})
    s2_item_id = rec.get("primary_item_id")
    if not s2_item_id:
        raise PinResolutionError(f"No primary S2 item for {cell_id}/{tile}.")
    s2_item = _shortlist_item(entry, s2_item_id, "Primary S2 item")

    # --- S1 anchor datatake ---------------------------------------------
    anchors = entry.get("s1", {}).get("recommendations", {}).get("anchor_item_ids", [])
    if not anchors:
        raise PinResolutionError(f"No S1 anchor datatake for {cell_id}.")
    s1_item_id = anchors[0]
    s1_item = _shortlist_item(entry, s1_item_id, "S1 anchor")

    return tuple(
        _asset_pins_for_item(s2_item, "S2") + _asset_pins_for_item(s1_item, "S1")
    )


def resolve_item_pins(
    cell_id: str, index_path: str | Path, item_id: str
) -> tuple[AssetPin, ...]:
    """Resolve the bounded asset set for one shortlisted item of one cell.

    Only items already vetted into the cell's Task 19 shortlist resolve, and
    only while they satisfy the frozen per-sensor selection rules: the
    approved S2 tile and full AOI coverage for optical, the cell's core look
    (relative orbit and direction) for radar, and sensing inside the approved
    cell window. The bounded key set is exactly the one ``resolve_asset_pins``
    uses for that sensor; a different cell's item can never resolve here.
    """
    cell = get_cell(cell_id)  # raises for anything outside the manifest
    index = _load_index(index_path)
    entry = _cell_entry(index, cell_id)
    item = _shortlist_item(entry, item_id, "Item")

    if item.get("eligible") is False:
        raise PinResolutionError(f"Item {item_id} is not eligible for {cell_id}.")
    sensing = str(item.get("acquisition_date") or item.get("datetime") or "")[:10]
    if not sensing:
        raise PinResolutionError(f"Item {item_id} has no sensing date.")
    if not (cell.start_date.isoformat() <= sensing <= cell.end_date.isoformat()):
        raise PinResolutionError(
            f"Item {item_id} sensing date {sensing} is outside the approved "
            f"{cell.start_date.isoformat()}..{cell.end_date.isoformat()} window "
            f"for {cell_id}."
        )
    coverage = item.get("coverage_fraction")
    if (
        isinstance(coverage, (int, float))
        and not isinstance(coverage, bool)
        and coverage < 1.0
    ):
        raise PinResolutionError(
            f"Item {item_id} covers only {coverage} of the AOI; full AOI "
            "coverage is required for the approved observation stack."
        )
    sensor = item.get("sensor")
    if sensor == "S2":
        tile = item.get("tile")
        if tile not in cell.s2_tiles:
            raise PinResolutionError(
                f"Item {item_id} is on tile {tile!r}, not an approved tile for "
                f"{cell_id} {cell.s2_tiles}."
            )
    elif sensor == "S1":
        core = (index.get("core_s1_look") or {}).get(cell.aoi) or {}
        orbit = item.get("relative_orbit")
        state = str(item.get("orbit_state") or "").lower()
        if core and (
            orbit != core.get("relative_orbit")
            or state != str(core.get("orbit_state") or "").lower()
        ):
            raise PinResolutionError(
                f"Item {item_id} look ({state or '?'} R{orbit}) is not the "
                f"{cell.aoi} core look ({core.get('orbit_state')} "
                f"R{core.get('relative_orbit')})."
            )
    else:
        raise PinResolutionError(
            f"Item {item_id} has no recognised sensor: {sensor!r}."
        )
    return tuple(_asset_pins_for_item(item, sensor))


# --------------------------------------------------------------------------
# Sentinel-2 georeferencing (GML in the JP2 asoc box)
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Jp2Georef:
    """Grid geometry parsed from a Sentinel-2 JP2 GML description."""

    epsg: int
    origin_x: float  # centre of pixel (0, 0)
    origin_y: float
    step_x: float  # e.g. +10
    step_y: float  # e.g. -10
    grid_width: int
    grid_height: int


def _walk_boxes(data: bytes) -> tuple[tuple[str, int, int, int], ...]:
    """Yield (type, start, length, header_size) for boxes inside ``data``."""
    boxes: list[tuple[str, int, int, int]] = []
    offset = 0
    while offset + 8 <= len(data):
        length = int.from_bytes(data[offset : offset + 4], "big")
        box_type = data[offset + 4 : offset + 8].decode("latin1")
        header = 8
        if length == 1:
            if offset + 16 > len(data):
                break
            length = int.from_bytes(data[offset + 8 : offset + 16], "big")
            header = 16
        if length == 0:
            boxes.append((box_type, offset, len(data) - offset, header))
            break
        if length < header:
            break
        boxes.append((box_type, offset, length, header))
        offset += length
    return tuple(boxes)


def parse_jp2_georef(head_boxes: bytes) -> Jp2Georef:
    """Parse the ``asoc`` GML rectified-grid description of a Sentinel-2 JP2."""
    gml = None
    for box_type, start, length, header in _walk_boxes(head_boxes):
        if box_type == "asoc":
            gml = head_boxes[start + header : start + length]
            break
    if gml is None:
        raise GeolocationError("JP2 head has no asoc box with GML georeferencing.")
    text = gml.decode("utf-8", "replace")

    m_crs = re.search(r"EPSG::(\d+)", text)
    m_pos = re.search(r"<gml:origin>.*?<gml:pos>([^<]+)</gml:pos>", text, re.S)
    offsets = re.findall(r"<gml:offsetVector[^>]*>([^<]+)</gml:offsetVector>", text)
    m_low = re.search(r"<gml:low>([^<]+)</gml:low>", text)
    m_high = re.search(r"<gml:high>([^<]+)</gml:high>", text)
    if not (m_crs and m_pos and len(offsets) >= 2 and m_low and m_high):
        raise GeolocationError("GML rectified grid is incomplete.")

    ox, oy = (float(v) for v in m_pos.group(1).split()[:2])
    # offsetVector[0] is the step along grid axis 0 (columns): (dx, dy, ...);
    # offsetVector[1] is the step along grid axis 1 (rows). Sentinel-2 writes
    # "10 0 0" and "0 -10 0", so only the off-axis terms must vanish.
    sx, sy = (float(v) for v in offsets[0].split()[:2])
    rx, ry = (float(v) for v in offsets[1].split()[:2])
    if abs(sy) > 1e-9 or abs(rx) > 1e-9:
        raise GeolocationError("Rotated GML grids are not supported.")
    if sx == 0 or ry == 0:
        raise GeolocationError("Degenerate GML grid steps.")
    low = [int(v) for v in m_low.group(1).split()]
    high = [int(v) for v in m_high.group(1).split()]
    width = high[0] - low[0] + 1
    height = high[1] - low[1] + 1
    if width <= 0 or height <= 0:
        raise GeolocationError("GML grid dimensions are invalid.")
    return Jp2Georef(
        epsg=int(m_crs.group(1)),
        origin_x=ox,
        origin_y=oy,
        step_x=sx,
        step_y=ry,
        grid_width=width,
        grid_height=height,
    )


@dataclass(frozen=True)
class PixelWindow:
    """Half-open pixel window: columns [col_min, col_max), rows [row_min, row_max)."""

    col_min: int
    row_min: int
    col_max: int
    row_max: int

    @property
    def width(self) -> int:
        return self.col_max - self.col_min

    @property
    def height(self) -> int:
        return self.row_max - self.row_min

    def as_dict(self) -> dict[str, int]:
        return {
            "col_min": self.col_min,
            "row_min": self.row_min,
            "col_max": self.col_max,
            "row_max": self.row_max,
        }


def _aoi_edge_points(
    aoi: Sequence[float], samples: int = 21
) -> tuple[list[float], list[float]]:
    """Densify the AOI rectangle edges so projection curvature is captured."""
    west, south, east, north = aoi
    lons: list[float] = []
    lats: list[float] = []
    for t in np.linspace(0.0, 1.0, samples):
        lons.extend([west + t * (east - west), west + t * (east - west)])
        lats.extend([south, north])
        lons.extend([west, east])
        lats.extend([south + t * (north - south), south + t * (north - south)])
    return lons, lats


def jp2_window(georef: Jp2Georef, aoi: Sequence[float]) -> PixelWindow:
    """Project the WGS84 AOI into the JP2 CRS and derive the pixel window."""
    transformer = Transformer.from_crs(
        "EPSG:4326", f"EPSG:{georef.epsg}", always_xy=True
    )
    lons, lats = _aoi_edge_points(aoi)
    xs, ys = transformer.transform(np.asarray(lons), np.asarray(lats))
    # Pixel centre of (col, row) is origin + (col * step_x, row * step_y);
    # +0.5 converts centre coordinates to the pixel's top-left corner frame.
    cols = (np.asarray(xs) - georef.origin_x) / georef.step_x + 0.5
    rows = (np.asarray(ys) - georef.origin_y) / georef.step_y + 0.5
    col_min = max(0, int(math.floor(float(cols.min()))))
    col_max = min(georef.grid_width, int(math.ceil(float(cols.max()))))
    row_min = max(0, int(math.floor(float(rows.min()))))
    row_max = min(georef.grid_height, int(math.ceil(float(rows.max()))))
    if col_max <= col_min or row_max <= row_min:
        raise GeolocationError(
            f"AOI does not intersect the {georef.grid_width}x{georef.grid_height} grid."
        )
    return PixelWindow(col_min, row_min, col_max, row_max)


def jp2_block_for_window(
    window: PixelWindow,
    *,
    tile_w: int,
    tile_h: int,
    grid_cols: int,
    grid_rows: int,
    margin: int = 1,
) -> Jp2Block:
    """Expand a pixel window to a tile block with a processing margin."""
    col0 = max(0, window.col_min // tile_w - margin)
    row0 = max(0, window.row_min // tile_h - margin)
    col1 = min(grid_cols, (window.col_max - 1) // tile_w + 1 + margin)
    row1 = min(grid_rows, (window.row_max - 1) // tile_h + 1 + margin)
    if col1 <= col0 or row1 <= row0:
        raise GeolocationError("AOI tile block is empty.")
    return Jp2Block(col0=col0, row0=row0, cols=col1 - col0, rows=row1 - row0)


# --------------------------------------------------------------------------
# Sentinel-1 georeferencing (geolocation tiepoint array)
# --------------------------------------------------------------------------


def s1_window_from_tiepoints(
    tiepoints: np.ndarray,
    aoi: Sequence[float],
    *,
    image_width: int,
    image_height: int,
    samples_per_edge: int = 129,
) -> tuple[PixelWindow, float]:
    """Invert the geolocation tiepoint grid to a pixel window for the AOI.

    The tiepoint array is a regular pixel/line lattice whose geographic
    coordinates are interpolated bilinearly - the same model GDAL applies to
    geolocation arrays.  The AOI boundary is sampled densely and every sample
    is inverted through that bilinear map.  A single global affine is *not*
    used: over a full Sentinel-1 slice the longitude/latitude to pixel
    relation curves by tens of pixels, and an affine window would silently
    clip the AOI.

    Returns the window and the worst forward-reprojection error of the
    inverted boundary samples, in pixels.  Raises GeolocationError when the
    lattice is irregular or folded, when a boundary sample cannot be
    inverted (the AOI falls outside the georeferenced extent), or when the
    resulting window is empty.
    """
    tp = np.asarray(tiepoints, dtype=np.float64)
    if tp.ndim != 2 or tp.shape[1] != 6 or tp.shape[0] < 4:
        raise GeolocationError("Tiepoint array has an unexpected shape.")
    px, py, _pz, lon, lat, _zz = tp.T
    px_axis = np.unique(px)
    py_axis = np.unique(py)
    nx, ny = int(px_axis.size), int(py_axis.size)
    if nx < 2 or ny < 2 or px.size != nx * ny:
        raise GeolocationError(
            "Tiepoints are not a complete rectangular pixel/line lattice."
        )
    ix = np.searchsorted(px_axis, px)
    iy = np.searchsorted(py_axis, py)
    if not (np.array_equal(px_axis[ix], px) and np.array_equal(py_axis[iy], py)):
        raise GeolocationError("Tiepoints do not sit on a regular lattice.")
    grid_lon = np.full((ny, nx), np.nan)
    grid_lat = np.full((ny, nx), np.nan)
    grid_lon[iy, ix] = lon
    grid_lat[iy, ix] = lat
    if not (np.isfinite(grid_lon).all() and np.isfinite(grid_lat).all()):
        raise GeolocationError("Tiepoint lattice has duplicate or missing nodes.")

    step_x = np.diff(px_axis)  # pixel width of each column cell
    step_y = np.diff(py_axis)  # line height of each row cell
    l00, l10 = grid_lon[:-1, :-1], grid_lon[:-1, 1:]
    l01, l11 = grid_lon[1:, :-1], grid_lon[1:, 1:]
    a00, a10 = grid_lat[:-1, :-1], grid_lat[:-1, 1:]
    a01, a11 = grid_lat[1:, :-1], grid_lat[1:, 1:]

    # A folded or degenerate grid would make the inversion meaningless.
    mid_det = (
        (0.5 * (l10 - l00) + 0.5 * (l11 - l01))
        * (0.5 * (a01 - a00) + 0.5 * (a11 - a10))
        - (0.5 * (l01 - l00) + 0.5 * (l11 - l10))
        * (0.5 * (a10 - a00) + 0.5 * (a11 - a01))
    )
    peak = float(np.abs(mid_det).max())
    if not np.isfinite(peak) or peak == 0.0:
        raise GeolocationError("The geolocation grid is degenerate.")
    meaningful = np.abs(mid_det) > peak * 1e-9
    if (mid_det[meaningful] > 0).any() and (mid_det[meaningful] < 0).any():
        raise GeolocationError("The geolocation grid folds between tiepoints.")

    # Sample the AOI boundary: between samples the bilinear image deviates by
    # far less than a pixel, and floor/ceil rounds the window outward anyway.
    west, south, east, north = aoi
    n = int(samples_per_edge)
    sample_lon = np.concatenate(
        [
            np.linspace(west, east, n),
            np.linspace(west, east, n),
            np.full(n, west),
            np.full(n, east),
        ]
    )
    sample_lat = np.concatenate(
        [
            np.full(n, south),
            np.full(n, north),
            np.linspace(south, north, n),
            np.linspace(south, north, n),
        ]
    )
    count = sample_lon.size
    cells = (ny - 1) * (nx - 1)

    # Newton solve of the bilinear map in every grid cell at once.
    u = np.full((count, ny - 1, nx - 1), 0.5)
    v = np.full_like(u, 0.5)
    tgt_lon = sample_lon[:, None, None]
    tgt_lat = sample_lat[:, None, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        for _ in range(40):
            one_u, one_v = 1.0 - u, 1.0 - v
            f_lon = one_u * one_v * l00 + u * one_v * l10 + one_u * v * l01 + u * v * l11 - tgt_lon
            f_lat = one_u * one_v * a00 + u * one_v * a10 + one_u * v * a01 + u * v * a11 - tgt_lat
            dlon_du = one_v * (l10 - l00) + v * (l11 - l01)
            dlon_dv = one_u * (l01 - l00) + u * (l11 - l10)
            dlat_du = one_v * (a10 - a00) + v * (a11 - a01)
            dlat_dv = one_u * (a01 - a00) + u * (a11 - a10)
            det = dlon_du * dlat_dv - dlon_dv * dlat_du
            du = (dlat_dv * f_lon - dlon_dv * f_lat) / det
            dv = (dlon_du * f_lat - dlat_du * f_lon) / det
            # A degenerate cell takes no step; the sample is rejected later.
            du = np.nan_to_num(du, nan=0.0, posinf=0.0, neginf=0.0)
            dv = np.nan_to_num(dv, nan=0.0, posinf=0.0, neginf=0.0)
            u = np.clip(u - du, -0.25, 1.25)
            v = np.clip(v - dv, -0.25, 1.25)
        # Residual of the converged solution, expressed in pixels.
        one_u, one_v = 1.0 - u, 1.0 - v
        f_lon = one_u * one_v * l00 + u * one_v * l10 + one_u * v * l01 + u * v * l11 - tgt_lon
        f_lat = one_u * one_v * a00 + u * one_v * a10 + one_u * v * a01 + u * v * a11 - tgt_lat
        dlon_du = one_v * (l10 - l00) + v * (l11 - l01)
        dlon_dv = one_u * (l01 - l00) + u * (l11 - l10)
        dlat_du = one_v * (a10 - a00) + v * (a11 - a01)
        dlat_dv = one_u * (a01 - a00) + u * (a11 - a10)
        det = dlon_du * dlat_dv - dlon_dv * dlat_du
        du = (dlat_dv * f_lon - dlon_dv * f_lat) / det
        dv = (dlon_du * f_lat - dlat_du * f_lon) / det
    du = np.nan_to_num(du, nan=np.inf, posinf=np.inf, neginf=np.inf)
    dv = np.nan_to_num(dv, nan=np.inf, posinf=np.inf, neginf=np.inf)
    err_px = np.maximum(
        np.abs(du) * step_x[None, None, :],
        np.abs(dv) * step_y[None, :, None],
    )
    inside = (u >= 0.0) & (u <= 1.0) & (v >= 0.0) & (v <= 1.0)
    ranked = np.where(inside & (err_px < 1e-3), err_px, np.inf).reshape(count, -1)
    rows = np.arange(count)
    pick = np.argmin(ranked, axis=1)
    worst = float(ranked[rows, pick].max())
    if not np.isfinite(worst):
        failed = int(np.count_nonzero(~np.isfinite(ranked[rows, pick])))
        raise GeolocationError(
            f"{failed} of {count} AOI boundary samples fall outside the "
            "Sentinel-1 geolocation grid."
        )
    cell_row = pick // (nx - 1)
    cell_col = pick % (nx - 1)
    u_pick = u[rows, cell_row, cell_col]
    v_pick = v[rows, cell_row, cell_col]
    sample_px = px_axis[cell_col] + u_pick * step_x[cell_col]
    sample_py = py_axis[cell_row] + v_pick * step_y[cell_row]

    col_min = max(0, int(math.floor(float(sample_px.min()))))
    col_max = min(image_width, int(math.ceil(float(sample_px.max()))))
    row_min = max(0, int(math.floor(float(sample_py.min()))))
    row_max = min(image_height, int(math.ceil(float(sample_py.max()))))
    if col_max <= col_min or row_max <= row_min:
        raise GeolocationError("AOI does not intersect the Sentinel-1 raster.")
    return PixelWindow(col_min, row_min, col_max, row_max), worst


def tiff_block_for_window(
    window: PixelWindow,
    *,
    tile_w: int,
    tile_h: int,
    grid_cols: int,
    grid_rows: int,
    margin: int = 1,
) -> TiffBlock:
    """Expand a pixel window to a TIFF tile block with a processing margin."""
    col0 = max(0, window.col_min // tile_w - margin)
    row0 = max(0, window.row_min // tile_h - margin)
    col1 = min(grid_cols, (window.col_max - 1) // tile_w + 1 + margin)
    row1 = min(grid_rows, (window.row_max - 1) // tile_h + 1 + margin)
    if col1 <= col0 or row1 <= row0:
        raise GeolocationError("AOI tile block is empty.")
    return TiffBlock(col0=col0, row0=row0, cols=col1 - col0, rows=row1 - row0)


# --------------------------------------------------------------------------
# Acquisition
# --------------------------------------------------------------------------


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _tiff_dims(layout) -> tuple[int, int, int, int]:
    """(width, height, tile_w, tile_h) from the primary IFD."""
    order = layout.byteorder

    def scalar(tag: int) -> int:
        entry = layout.entry(tag)
        return int.from_bytes(entry.payload[:4], "little" if order == "<" else "big")

    return (
        scalar(256),
        scalar(257),
        scalar(322),
        scalar(323),
    )


def _acquire_metadata(
    pin: AssetPin,
    client: S3ObjectClient,
    *,
    info: ObjectInfo,
    metadata_cap: int,
) -> tuple[str, bytes, list[list[int]], dict]:
    """Read a small ancillary file whole, under the metadata cap."""
    if info.size_bytes > metadata_cap:
        raise MetadataTooLarge(
            f"{pin.asset_key}: {info.size_bytes} bytes exceeds the "
            f"{metadata_cap}-byte metadata cap."
        )
    body = client.read(pin.uri, 0, info.size_bytes, info=info)
    if pin.kind == "safe_manifest":
        name = f"{pin.sensor}_manifest.safe"
    elif pin.sensor == "S2" and pin.asset_key == "product_metadata":
        name = "S2_MTD_MSIL2A.xml"
    elif pin.sensor == "S2" and pin.asset_key == "granule_metadata":
        name = "S2_MTD_TL.xml"
    else:
        name = f"{pin.sensor}_{pin.asset_key}.xml"
    return name, body, [[0, info.size_bytes]], {"access": "full_object_metadata"}


def _acquire_jp2(
    pin: AssetPin,
    client: S3ObjectClient,
    *,
    info: ObjectInfo,
    aoi: Sequence[float],
    per_object_cap: int,
) -> tuple[str, bytes, list[list[int]], dict]:
    """Bounded AOI subset of one Sentinel-2 JP2 band/quality layer."""
    before = client.bytes_read
    layout = read_jp2_layout(client, pin.uri, info=info)
    head_boxes = client.read(pin.uri, 0, layout.main_header_end, info=info)
    georef = parse_jp2_georef(head_boxes)
    window = jp2_window(georef, aoi)

    siz = layout.siz
    tile_w, tile_h = siz["xtsiz"], siz["ytsiz"]
    grid_cols = max(1, (siz["xsiz"] - siz["xtosiz"] + tile_w - 1) // tile_w)
    grid_rows = max(1, (siz["ysiz"] - siz["ytosiz"] + tile_h - 1) // tile_h)
    block = jp2_block_for_window(
        window, tile_w=tile_w, tile_h=tile_h, grid_cols=grid_cols, grid_rows=grid_rows
    )

    by_isot: dict[int, list] = {}
    for part in layout.tile_parts:
        by_isot.setdefault(part.isot, []).append(part)
    wanted = block.isot_list(grid_cols)
    planned = sum(
        part.length for isot in wanted for part in by_isot.get(isot, [])
    )
    if planned <= 0 or client.bytes_read - before + planned > per_object_cap:
        raise RangeBudgetExceeded(
            f"{pin.asset_key}: planned {planned} tile bytes would exceed the "
            f"{per_object_cap}-byte per-object cap."
        )

    ranges: list[list[int]] = [[0, layout.main_header_end]]
    tile_parts: dict[int, list[bytes]] = {}
    for isot in wanted:
        parts = by_isot.get(isot)
        if not parts:
            raise GeolocationError(f"Tile {isot} has no tile-parts on {pin.asset_key}.")
        blobs: list[bytes] = []
        for part in parts:
            blobs.append(client.read(pin.uri, part.start, part.length, info=info))
            ranges.append([part.start, part.length])
        tile_parts[isot] = blobs

    subset = build_jp2_subset(
        layout, block=block, head_boxes=head_boxes, tile_parts=tile_parts
    )
    meta = {
        "window": window.as_dict(),
        "block": {
            "col0": block.col0,
            "row0": block.row0,
            "cols": block.cols,
            "rows": block.rows,
        },
        "tile_count": block.tile_count,
        "grid": {"cols": grid_cols, "rows": grid_rows, "tile_w": tile_w,
                 "tile_h": tile_h},
        "georef": {
            "epsg": georef.epsg,
            "origin_x": georef.origin_x,
            "origin_y": georef.origin_y,
            "step_x": georef.step_x,
            "step_y": georef.step_y,
            "grid_width": georef.grid_width,
            "grid_height": georef.grid_height,
        },
    }
    return f"S2_{pin.asset_key}.jp2", subset, ranges, meta


def _acquire_tiff(
    pin: AssetPin,
    client: S3ObjectClient,
    *,
    info: ObjectInfo,
    aoi: Sequence[float],
    per_object_cap: int,
    tiepoint_cache: dict[str, tuple[np.ndarray, PixelWindow]],
) -> tuple[str, bytes, list[list[int]], dict]:
    """Bounded AOI subset of one Sentinel-1 measurement COG."""
    before = client.bytes_read
    layout = read_tiff_layout(client, pin.uri, info=info)

    def read(start: int, length: int) -> bytes:
        return client.read(pin.uri, start, length, info=info)

    values: dict[int, bytes] = {}
    for tag, entry in layout.entries.items():
        if not entry.inline and tag not in (324, 325):
            values[tag] = read_entry_value(read, layout, tag)

    if TAG_MODEL_TIEPOINT not in values:
        raise GeolocationError("Sentinel-1 COG has no geolocation tiepoints.")
    tiepoints = np.frombuffer(values[TAG_MODEL_TIEPOINT], dtype="<f8").reshape(-1, 6)
    width, height, tile_w, tile_h = _tiff_dims(layout)
    grid_cols = (width + tile_w - 1) // tile_w
    grid_rows = (height + tile_h - 1) // tile_h

    product = str(pin.extra.get("s3_root") or pin.item_id)
    cached = tiepoint_cache.get(product)
    if cached is None:
        window, residual = s1_window_from_tiepoints(
            tiepoints, aoi, image_width=width, image_height=height
        )
        tiepoint_cache[product] = (tiepoints, window)
    else:
        ref_tp, window = cached
        if ref_tp.shape != tiepoints.shape or not np.allclose(
            ref_tp, tiepoints, rtol=0, atol=1e-9
        ):
            raise GeolocationError(
                "Tiepoint grids differ between polarisations of the same datatake."
            )
        residual = 0.0

    block = tiff_block_for_window(
        window, tile_w=tile_w, tile_h=tile_h, grid_cols=grid_cols, grid_rows=grid_rows
    )
    offsets, counts = read_tile_table(read, layout)
    planned = sum(
        counts[row * grid_cols + col]
        for row in range(block.row0, block.row0 + block.rows)
        for col in range(block.col0, block.col0 + block.cols)
    )
    if client.bytes_read - before + planned > per_object_cap:
        raise RangeBudgetExceeded(
            f"{pin.asset_key}: planned {planned} tile bytes would exceed the "
            f"{per_object_cap}-byte per-object cap."
        )

    ranges: list[list[int]] = []
    for tag, entry in layout.entries.items():
        if not entry.inline and tag not in (324, 325):
            start = int.from_bytes(
                entry.payload, "little" if layout.byteorder == "<" else "big"
            )
            ranges.append([start, entry.value_size])
    ranges.append(
        [
            int.from_bytes(
                layout.entry(324).payload,
                "little" if layout.byteorder == "<" else "big",
            ),
            4 * grid_cols * grid_rows * 2,
        ]
    )

    tile_data: dict[int, bytes] = {}
    for index in range(block.tile_count):
        col = block.col0 + index % block.cols
        row = block.row0 + index // block.cols
        src = row * grid_cols + col
        tile_data[index] = read(offsets[src], counts[src])
        ranges.append([int(offsets[src]), int(counts[src])])

    subset = build_tiff_subset(
        layout,
        block=block,
        tile_w=tile_w,
        tile_h=tile_h,
        values=values,
        tile_data=tile_data,
    )
    meta = {
        "window": window.as_dict(),
        "block": {
            "col0": block.col0,
            "row0": block.row0,
            "cols": block.cols,
            "rows": block.rows,
        },
        "tile_count": block.tile_count,
        "grid": {"cols": grid_cols, "rows": grid_rows, "tile_w": tile_w,
                 "tile_h": tile_h},
        "tiepoint_fit_residual_px": residual,
        "image": {"width": width, "height": height},
        "georef": "radar ground-range geometry; shifted tiepoints preserved",
    }
    return f"S1_{pin.asset_key}.tif", subset, ranges, meta


def acquire_cell(
    cell_id: str,
    *,
    index_path: str | Path,
    env_path: str | Path,
    staging_dir: str | Path,
    provenance_path: str | Path,
    ledger_path: str | Path,
    aoi: Sequence[float] | None = None,
    transfer_budget_bytes: int = DEFAULT_TRANSFER_BUDGET_BYTES,
    per_object_cap_bytes: int = DEFAULT_PER_OBJECT_CAP_BYTES,
    metadata_cap_bytes: int = DEFAULT_METADATA_CAP_BYTES,
    transport=None,
    lock_path: str | Path | None = None,
    pins: tuple[AssetPin, ...] | None = None,
    guard_dir: str | Path | None = None,
) -> dict:
    """Acquire the bounded asset set for one approved cell and stage subsets.

    Returns the written manifest. Raises before any write when credentials,
    pins, identity or budgets fail; the single-job lock is always released.

    ``pins`` overrides the default primary/anchor resolution so an additional
    already-vetted product of the same cell can be staged (Task 22); the pins
    must come from ``resolve_item_pins``/``resolve_asset_pins``. ``guard_dir``
    roots the per-cell storage guard at the cell directory when staging goes
    into a per-product subdirectory, so the 20 GB ceiling keeps counting the
    whole cell instead of one subdirectory.
    """
    cell = get_cell(cell_id)
    aoi_bounds = tuple(aoi) if aoi is not None else cell.bbox
    pins = pins if pins is not None else resolve_asset_pins(cell_id, index_path)
    if not pins:
        raise PinResolutionError(f"No bounded asset pins to acquire for {cell_id}.")
    credentials = load_env_credentials(env_path)

    staging = Path(staging_dir)
    staging.mkdir(parents=True, exist_ok=True)
    provenance = Path(provenance_path)
    provenance.parent.mkdir(parents=True, exist_ok=True)

    client = S3ObjectClient(
        credentials,
        transport if transport is not None else UrllibRangeTransport(timeout=120),
        budget=TransferBudget(transfer_budget_bytes),
    )
    guard = CellStorageGuard(
        Path(guard_dir) if guard_dir is not None else staging
    )
    ledger = AggregateLedger(ledger_path)
    # One cell at a time: the lock lives above the cell directory so a second
    # cell cannot start while this one is mid-flight.
    lock = SingleJobLock(
        Path(lock_path) if lock_path is not None
        else staging.parent.parent / "single_job.lock"
    )

    with lock:
        # 1. Live credential/entitlement validation: the first signed HEAD
        #    must succeed. 401/403 raises S3RequestError and stops the run.
        client.head(pins[0].uri)
        server_validated = True

        # 2. Hold an aggregate reservation for the worst case (whole pinned
        #    objects); released down to actual staged bytes as we go.
        planned_total = sum(p.expected_size for p in pins)
        ledger.reserve(planned_total)

        records: list[dict] = []
        tiepoint_cache: dict[str, tuple[np.ndarray, PixelWindow]] = {}
        try:
            for pin in pins:
                info = client.head(pin.uri)
                if info.size_bytes != pin.expected_size:
                    raise PinMismatchError(
                        f"{pin.asset_key}: live size {info.size_bytes} != pinned "
                        f"{pin.expected_size} bytes."
                    )
                start_bytes = client.bytes_read
                if pin.is_metadata:
                    name, payload, ranges, meta = _acquire_metadata(
                        pin,
                        client,
                        info=info,
                        metadata_cap=metadata_cap_bytes,
                    )
                elif pin.sensor == "S2":
                    name, payload, ranges, meta = _acquire_jp2(
                        pin,
                        client,
                        info=info,
                        aoi=aoi_bounds,
                        per_object_cap=per_object_cap_bytes,
                    )
                else:
                    name, payload, ranges, meta = _acquire_tiff(
                        pin,
                        client,
                        info=info,
                        aoi=aoi_bounds,
                        per_object_cap=per_object_cap_bytes,
                        tiepoint_cache=tiepoint_cache,
                    )

                # Account the staged bytes BEFORE the write, then retain only
                # the AOI-bounded subset (never the full object).
                out_size = len(payload)
                guard.account(out_size)
                ledger.consume(out_size)
                out = staging / name
                out.write_bytes(payload)
                read_bytes = client.bytes_read - start_bytes
                records.append(
                    {
                        "asset_key": pin.asset_key,
                        "kind": pin.kind,
                        "sensor": pin.sensor,
                        "resolution_m": pin.resolution_m,
                        "item_id": pin.item_id,
                        "product_name": pin.product_name,
                        "acquisition_date": pin.acquisition_date,
                        "extra": dict(pin.extra),
                        "uri": pin.uri,
                        "pinned_size_bytes": pin.expected_size,
                        "live_size_bytes": info.size_bytes,
                        # Provider identity recorded opaquely: an ETag with a
                        # "-N" suffix is a multipart digest, not a plain MD5
                        # of the object.
                        "etag": info.etag,
                        "etag_is_multipart": bool(
                            info.etag and "-" in info.etag
                            and info.etag.rsplit("-", 1)[1].isdigit()
                        ),
                        "last_modified": info.last_modified,
                        "access": meta.pop(
                            "access",
                            "bounded_ranges",
                        ),
                        "ranges": ranges,
                        "bytes_read": read_bytes,
                        "read_fraction": round(read_bytes / info.size_bytes, 6),
                        "output": {
                            "path": str(out),
                            "size_bytes": out_size,
                            "sha256": hash_file(out),
                        },
                        **meta,
                    }
                )
        finally:
            # Release the unused reservation whether or not the run finished.
            if ledger.reserved_bytes:
                ledger.release(ledger.reserved_bytes)

        manifest = {
            "schema_version": 1,
            "cell_id": cell_id,
            "generated_at_utc": _now(),
            "endpoint": "https://eodata.dataspace.copernicus.eu",
            "source_index": str(index_path),
            "aoi_bounds_wgs84": list(aoi_bounds),
            "credentials": {
                "source": str(env_path),
                "server_validated": server_validated,
                "validation": "signed HEAD returned 200 before acquisition",
                "values_recorded": False,
            },
            "budgets": {
                "transfer_limit_bytes": transfer_budget_bytes,
                "transfer_used_bytes": client.budget.used_bytes,
                "per_object_cap_bytes": per_object_cap_bytes,
                "metadata_cap_bytes": metadata_cap_bytes,
                "per_cell_storage_limit_bytes": guard.limit_bytes,
                "aggregate_limit_bytes": ledger.limit_bytes,
            },
            "storage": {
                "hard_filesystem_cap_enforced": False,
                "note": (
                    "No hard filesystem cap exists on this host: the fixed-volume "
                    "option was abandoned by decision. Enforcement is repo-side "
                    "(per-cell guard, aggregate ledger, disk-free checks) only."
                ),
                "cell_used_bytes": guard.used_bytes,
                "aggregate_used_bytes": ledger.used_bytes,
                "staging_dir": str(staging),
            },
            "totals": {
                "objects": len(records),
                "bytes_read": sum(r["bytes_read"] for r in records),
                "staged_bytes": sum(r["output"]["size_bytes"] for r in records),
            },
            "records": records,
        }
        provenance.write_text(
            json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )
        return manifest
