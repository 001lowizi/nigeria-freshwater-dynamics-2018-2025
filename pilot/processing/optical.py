"""Sentinel-2 L2A decoding, masking, warping and indices.

Pure array logic: every function takes arrays/paths arguments and performs no
file discovery. The approved recipe is implemented exactly:

* DN to surface reflectance once, with ``BOA_QUANTIFICATION_VALUE`` and the
  band ``BOA_ADD_OFFSET`` values decoded from the pinned product metadata;
* SCL masking *before* resampling: classes 0, 1, 3 and 7-11 rejected, class 2
  (dark/terrain shadow) retained but flagged, DN 0 treated as fill;
* valid-pixel weighted aggregation onto the target lattice with a separately
  carried valid-footprint fraction and a predeclared 0.80 minimum support;
* nearest neighbour for the categorical SCL layer;
* NDWI/MNDWI/NDVI on the jointly valid mask with an explicit denominator
  guard, missing (NaN) where inputs are invalid.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

import numpy as np
from rasterio.warp import Resampling, reproject

from pilot.processing.errors import ProcessingError
from pilot.scoring import OPTICAL_BANDS

# Asset keys pinned by the acquisition driver, in frozen feature order.
BAND_KEYS = ("B02_10m", "B03_10m", "B04_10m", "B08_10m", "B11_20m", "B12_20m")
BANDS_10M = ("B02_10m", "B03_10m", "B04_10m", "B08_10m")
BANDS_20M = ("B11_20m", "B12_20m")
KEY_TO_BAND = {key: key.split("_", 1)[0] for key in BAND_KEYS}
assert tuple(KEY_TO_BAND[k] for k in BAND_KEYS) == OPTICAL_BANDS

# Approved conservative mask: no data, saturated/defective, cloud shadow,
# unclassified, medium/high cloud, cirrus, snow/ice.
REJECT_SCL = frozenset({0, 1, 3, 7, 8, 9, 10, 11})
DARK_SCL = 2  # terrain shadow / dark pixel: flagged for review, not rejected
SCL_NULL = 255  # target pixel with no source observation
MIN_VALID_FRACTION = 0.80  # joint valid-footprint support (Task 13-14 spec)
INDEX_DENOM_EPSILON = 1e-6  # denominators at or below this are unstable
FILL_DN = 0  # DN 0 is fill in L2A JP2

INDEX_FORMULAS = {
    "NDWI": "(B03 - B08) / (B03 + B08)",
    "MNDWI": "(B03 - B11) / (B03 + B11)",
    "NDVI": "(B08 - B04) / (B08 + B04)",
}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


@dataclass(frozen=True)
class S2Scaling:
    """Decoded L2A radiometric scaling for one pinned product."""

    quantification_value: int
    offsets: dict[str, float]
    processing_baseline: str
    baseline_number: float
    offsets_applied: bool
    band_map: dict[str, str] = field(default_factory=dict)
    source: str = "BOA_QUANTIFICATION_VALUE / BOA_ADD_OFFSET / PROCESSING_BASELINE"

    def as_dict(self) -> dict:
        return {
            "quantification_value": self.quantification_value,
            "offsets": {k: self.offsets[k] for k in OPTICAL_BANDS},
            "processing_baseline": self.processing_baseline,
            "offsets_applied": self.offsets_applied,
            "band_id_map": dict(self.band_map or {}),
            "source": self.source,
            "applied_count": 1 if self.offsets_applied else 0,
        }


def _normalise_band(name: str) -> str:
    """Map the MTD's physical band spelling onto the frozen feature names."""
    upper = name.strip().upper()
    if upper == "B8A":
        return "B8A"
    if len(upper) == 2 and upper[0] == "B" and upper[1].isdigit():
        return f"B0{upper[1]}"
    return upper


def _band_id(element: ET.Element) -> str | None:
    return element.get("bandId") or element.get("band_id")


def parse_s2_scaling(xml_text: str) -> S2Scaling:
    """Decode quantification, BOA offsets and baseline from MTD_MSIL2A.xml.

    The MTD identifies offset entries by numeric ``band_id`` and resolves those
    ids to physical bands through the ``Spectral_Information`` list, so the
    mapping is read from the product itself rather than assumed. Offsets are
    applied only where the processing baseline documents them (PB >= 04.00); a
    baseline that predates offsets but carries them (or the reverse) is refused
    rather than guessed, so the offset can never be applied twice or silently
    dropped.
    """
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ProcessingError(f"Product metadata is not well-formed XML: {exc}") from exc

    quant: int | None = None
    baseline: str | None = None
    offsets: dict[str, float] = {}
    id_to_band: dict[str, str] = {}
    for element in root.iter():
        name = _local(element.tag)
        text = (element.text or "").strip()
        if name == "BOA_QUANTIFICATION_VALUE" and quant is None and text:
            quant = int(text)
        elif name == "PROCESSING_BASELINE" and baseline is None and text:
            baseline = text
        elif name == "Spectral_Information":
            band_id = _band_id(element)
            physical = element.get("physicalBand") or element.get("physical_band")
            if band_id is not None and physical:
                id_to_band[band_id] = _normalise_band(physical)
        elif name == "BOA_ADD_OFFSET" and text:
            band_id = _band_id(element)
            if band_id is None:
                raise ProcessingError(
                    "A BOA_ADD_OFFSET entry carries no band identifier; "
                    "refusing to guess which band it scales."
                )
            offsets[band_id] = float(text)

    if quant is None or quant <= 0:
        raise ProcessingError("BOA_QUANTIFICATION_VALUE is missing or not positive.")
    if baseline is None:
        raise ProcessingError("PROCESSING_BASELINE is missing from the product metadata.")
    try:
        baseline_number = float(baseline)
    except ValueError as exc:
        raise ProcessingError(f"Unusable processing baseline {baseline!r}.") from exc

    if offsets and not id_to_band:
        raise ProcessingError(
            "BOA_ADD_OFFSET entries are keyed by band id but the product "
            "carries no Spectral_Information mapping; refusing to guess."
        )
    resolved_by_band: dict[str, float] = {}
    for band_id, value in offsets.items():
        band = id_to_band.get(band_id, band_id if band_id in OPTICAL_BANDS else None)
        if band is None:
            raise ProcessingError(
                f"BOA_ADD_OFFSET band id {band_id!r} is not resolvable to a band."
            )
        resolved_by_band[band] = value

    if baseline_number >= 4.0:
        missing = [band for band in OPTICAL_BANDS if band not in resolved_by_band]
        if missing:
            raise ProcessingError(
                f"PB {baseline} documents BOA offsets but {missing} are absent; "
                "refusing to guess the scaling."
            )
        applied = True
    else:
        present = [band for band in OPTICAL_BANDS if band in resolved_by_band]
        if present:
            raise ProcessingError(
                f"PB {baseline} predates BOA offsets yet the metadata carries "
                f"{present}; refusing to guess whether they were applied."
            )
        applied = False

    resolved = {
        band: (resolved_by_band[band] if applied else 0.0) for band in OPTICAL_BANDS
    }
    return S2Scaling(
        quantification_value=quant,
        offsets=resolved,
        processing_baseline=baseline,
        baseline_number=baseline_number,
        offsets_applied=applied,
        band_map=dict(sorted(id_to_band.items())),
    )


def dn_to_reflectance(dn: np.ndarray, scaling: S2Scaling, band: str) -> np.ndarray:
    """Surface reflectance: (DN + BOA_ADD_OFFSET) / QUANTIFICATION_VALUE.

    Applied exactly once from the decoded metadata. Real zeros and valid
    negative reflectance are preserved; DN 0 (fill) is excluded by the caller
    through the validity mask, never by clamping the value.
    """
    if band not in scaling.offsets:
        raise ProcessingError(f"No decoded scaling entry for band {band}.")
    return (
        dn.astype(np.float32) + np.float32(scaling.offsets[band])
    ) / np.float32(scaling.quantification_value)


def _northup(transform, who: str) -> tuple[float, float, float, float]:
    a, b, _c, d, e, _f = tuple(transform)[:6]
    if b != 0 or d != 0 or a <= 0 or e >= 0:
        raise ProcessingError(f"{who} grid must be north-up and axis-aligned.")
    return float(a), float(_c), float(e), float(_f)


def scl_on_band_grid(
    scl: np.ndarray,
    scl_transform,
    band_transform,
    band_shape: tuple[int, int],
) -> np.ndarray:
    """SCL class covering each band pixel (the containing SCL pixel).

    Sentinel-2 grids are axis-aligned and co-registered, so the containing
    pixel is the exact nearest lookup; band pixels outside the SCL footprint
    receive class 0 (NO_DATA), which the approved mask rejects.
    """
    if tuple(scl.shape) == tuple(band_shape) and tuple(scl_transform) == tuple(
        band_transform
    ):
        return scl
    band_a, band_c, band_e, band_f = _northup(band_transform, "band")
    src_a, src_c, src_e, src_f = _northup(scl_transform, "SCL")
    cols = (np.arange(band_shape[1]) + 0.5) * band_a + band_c
    rows = (np.arange(band_shape[0]) + 0.5) * band_e + band_f
    xx, yy = np.meshgrid(cols, rows)
    src_col = np.floor((xx - src_c) / src_a).astype(np.int64)
    src_row = np.floor((yy - src_f) / src_e).astype(np.int64)
    inside = (
        (src_row >= 0)
        & (src_row < scl.shape[0])
        & (src_col >= 0)
        & (src_col < scl.shape[1])
    )
    out = np.zeros(band_shape, dtype=scl.dtype)
    out[inside] = scl[src_row[inside], src_col[inside]]
    return out


def band_validity(dn: np.ndarray, scl_on_band: np.ndarray) -> np.ndarray:
    """Approved pixel validity: non-fill DN and an accepted SCL class."""
    return (dn != FILL_DN) & ~np.isin(scl_on_band, tuple(sorted(REJECT_SCL)))


def warp_sum(
    source: np.ndarray,
    src_transform,
    src_crs,
    dst_transform,
    dst_crs,
    dst_shape: tuple[int, int],
) -> np.ndarray:
    """Sum of the source pixels contributing to each target pixel.

    Reprojected with GDAL's sum kernel and no nodata semantics: callers pass
    values already zeroed outside their validity mask, so the result is the
    valid-pixel weighted numerator (or the weight itself when given 0/1 data).
    """
    destination = np.zeros(dst_shape, dtype=np.float32)
    reproject(
        source=np.asarray(source, dtype=np.float32),
        destination=destination,
        src_transform=src_transform,
        src_crs=src_crs,
        dst_transform=dst_transform,
        dst_crs=dst_crs,
        resampling=Resampling.sum,
    )
    return destination


def warp_nearest_uint8(
    source: np.ndarray,
    src_transform,
    src_crs,
    dst_transform,
    dst_crs,
    dst_shape: tuple[int, int],
    *,
    null: int = SCL_NULL,
) -> np.ndarray:
    """Nearest-neighbour warp for categorical codes (never interpolated)."""
    destination = np.full(dst_shape, null, dtype=np.uint8)
    reproject(
        source=np.asarray(source, dtype=np.uint8),
        destination=destination,
        src_transform=src_transform,
        src_crs=src_crs,
        dst_transform=dst_transform,
        dst_crs=dst_crs,
        resampling=Resampling.nearest,
        dst_nodata=null,
    )
    return destination


def aggregate_band(
    dn: np.ndarray,
    scl_on_band: np.ndarray,
    scaling: S2Scaling,
    band_key: str,
    *,
    src_transform,
    src_crs,
    dst_transform,
    dst_crs,
    dst_shape: tuple[int, int],
) -> tuple[np.ndarray, np.ndarray]:
    """Mask, decode and warp one band; returns (reflectance, valid fraction).

    Masking happens before resampling: invalid pixels contribute neither value
    nor weight, and the returned fraction is the valid footprint share of each
    target pixel (the predeclared >= 0.80 support is applied later, jointly).
    """
    valid = band_validity(dn, scl_on_band)
    reflectance = dn_to_reflectance(dn, scaling, KEY_TO_BAND[band_key])
    values = np.where(valid, reflectance, 0.0).astype(np.float32)
    weights = valid.astype(np.float32)
    ones = np.ones(valid.shape, dtype=np.float32)
    num = warp_sum(values, src_transform, src_crs, dst_transform, dst_crs, dst_shape)
    den = warp_sum(weights, src_transform, src_crs, dst_transform, dst_crs, dst_shape)
    total = warp_sum(ones, src_transform, src_crs, dst_transform, dst_crs, dst_shape)
    with np.errstate(invalid="ignore", divide="ignore"):
        fraction = np.where(total > 0, den / np.where(total > 0, total, 1.0), 0.0)
        warped = np.where(den > 0, num / np.where(den > 0, den, 1.0), np.nan)
    return warped.astype(np.float32), np.clip(fraction, 0.0, 1.0).astype(np.float32)


def _ratio(
    numerator: np.ndarray, denominator: np.ndarray, valid: np.ndarray
) -> np.ndarray:
    out = np.full(numerator.shape, np.nan, dtype=np.float32)
    usable = (
        valid
        & np.isfinite(numerator)
        & np.isfinite(denominator)
        & (np.abs(denominator) > INDEX_DENOM_EPSILON)
    )
    np.divide(numerator, denominator, out=out, where=usable)
    return out


def compute_indices(
    bands: dict[str, np.ndarray], valid: np.ndarray
) -> dict[str, np.ndarray]:
    """NDWI/MNDWI/NDVI on the jointly valid mask, NaN where unsupported."""
    missing = [name for name in OPTICAL_BANDS if name not in bands]
    if missing:
        raise ProcessingError(f"Index inputs missing bands: {missing}.")
    b02, b03, b04, b08, b11, b12 = (bands[name] for name in OPTICAL_BANDS)
    return {
        "NDWI": _ratio(b03 - b08, b03 + b08, valid),
        "MNDWI": _ratio(b03 - b11, b03 + b11, valid),
        "NDVI": _ratio(b08 - b04, b08 + b04, valid),
    }


def joint_support(
    fractions: dict[str, np.ndarray],
    scl_target: np.ndarray,
    in_aoi: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Joint valid mask and its worst per-pixel valid-footprint fraction.

    A pixel is jointly valid when it lies inside the AOI, its target SCL class
    is accepted, and every band contributes at least ``MIN_VALID_FRACTION``
    valid source footprint.
    """
    missing = [key for key in BAND_KEYS if key not in fractions]
    if missing:
        raise ProcessingError(f"Valid fractions missing bands: {missing}.")
    stack = np.stack([fractions[key] for key in BAND_KEYS])
    worst = stack.min(axis=0).astype(np.float32)
    rejected = np.isin(scl_target, tuple(sorted(REJECT_SCL))) | (
        scl_target == SCL_NULL
    )
    joint = in_aoi & ~rejected & (worst >= MIN_VALID_FRACTION)
    return joint, worst
