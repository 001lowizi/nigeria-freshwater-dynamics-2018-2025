"""Separate, validity-gated repair of derived wet-season optical indices.

The wet-season Sentinel-2 export was assembled with the approved physical
scaling ``(DN + BOA_ADD_OFFSET) / BOA_QUANTIFICATION_VALUE``.  That scaling is
correct, but the existing index rule only guards ``abs(denominator) > 1e-6``.
Where the physical surface reflectance is negative (or both inputs are very
dark / near zero), the ratio can leave the physical ``[-1, 1]`` range by
orders of magnitude.

This module does **not** overwrite or alter the stored reflectance or index
rasters.  It defines a separately written corrected-index product:

* a pixel is eligible for an index only when it is inside the existing joint
  valid mask, both input reflectances are finite, each lies in ``[0, 1]``,
  and their positive denominator exceeds ``DENOMINATOR_MINIMUM``;
* the index formula is the unchanged NDWI/MNDWI/NDVI formula;
* every other pixel is NaN in the corrected index and 0 in the validity mask.

The rule is intentionally conservative: negative surface reflectance is a
valid physical observation of the L2A atmospheric correction, not an error to
clip away; it simply cannot support a bounded two-band ratio.  The 0.01
denominator floor (0.5 % mean reflectance across the pair) avoids dividing by
near-zero dark-pixel noise.  Sensitivity at 1e-6, 1e-4, 1e-3, 1e-2 and 5e-2 is
reported by the Task 37 audit.
"""

from __future__ import annotations

from typing import Mapping

import numpy as np

from pilot.processing.errors import ProcessingError
from pilot.processing.optical import OPTICAL_BANDS

REPAIR_SCHEMA_VERSION = "wet_optical_index_repair_v1"

#: Index name -> the two reflectance bands used by the unchanged formula.
INDEX_INPUTS: Mapping[str, tuple[str, str]] = {
    "NDWI": ("B03", "B08"),
    "MNDWI": ("B03", "B11"),
    "NDVI": ("B08", "B04"),
}
INDEX_ORDER: tuple[str, ...] = ("NDWI", "MNDWI", "NDVI")

#: Surface-reflectance envelope accepted as physically usable for a ratio.
REFLECTANCE_MIN = 0.0
REFLECTANCE_MAX = 1.0

#: Positive denominator floor (sum of the two reflectances).
DENOMINATOR_MINIMUM = 0.01

#: Values used only for the published sensitivity assessment.
DENOMINATOR_SENSITIVITY: tuple[float, ...] = (1e-6, 1e-4, 1e-3, 1e-2, 5e-2)


def _validate_options(
    *, reflectance_min: float, reflectance_max: float, denominator_minimum: float
) -> None:
    if not (0.0 <= reflectance_min < reflectance_max):
        raise ValueError("reflectance bounds must satisfy 0 <= min < max.")
    if reflectance_min < 0.0:
        raise ValueError("reflectance_min must be non-negative.")
    if not denominator_minimum > 0.0:
        raise ValueError("denominator_minimum must be positive.")


def index_validity_mask(
    bands: Mapping[str, np.ndarray],
    index: str,
    joint_valid: np.ndarray,
    *,
    reflectance_min: float = REFLECTANCE_MIN,
    reflectance_max: float = REFLECTANCE_MAX,
    denominator_minimum: float = DENOMINATOR_MINIMUM,
) -> np.ndarray:
    """Boolean mask where an index is bounded, finite and physically usable."""
    if index not in INDEX_INPUTS:
        raise ValueError(f"Unknown optical index {index!r}.")
    _validate_options(
        reflectance_min=reflectance_min,
        reflectance_max=reflectance_max,
        denominator_minimum=denominator_minimum,
    )
    a_name, b_name = INDEX_INPUTS[index]
    if a_name not in bands or b_name not in bands:
        raise ProcessingError(
            f"{index} requires reflectance bands {a_name} and {b_name}."
        )
    a = np.asarray(bands[a_name], dtype=np.float64)
    b = np.asarray(bands[b_name], dtype=np.float64)
    joint = np.asarray(joint_valid, dtype=bool)
    if a.shape != joint.shape or b.shape != joint.shape:
        raise ProcessingError("Index inputs and joint valid mask shapes differ.")
    in_bounds = (
        np.isfinite(a)
        & np.isfinite(b)
        & (a >= reflectance_min)
        & (a <= reflectance_max)
        & (b >= reflectance_min)
        & (b <= reflectance_max)
    )
    denominator = a + b
    return joint & in_bounds & (denominator > denominator_minimum)


def repaired_index(
    bands: Mapping[str, np.ndarray],
    index: str,
    joint_valid: np.ndarray,
    *,
    reflectance_min: float = REFLECTANCE_MIN,
    reflectance_max: float = REFLECTANCE_MAX,
    denominator_minimum: float = DENOMINATOR_MINIMUM,
) -> tuple[np.ndarray, np.ndarray]:
    """Return ``(index_float32, valid_mask)`` for one optical index."""
    a_name, b_name = INDEX_INPUTS[index]
    if a_name not in bands or b_name not in bands:
        raise ProcessingError(
            f"{index} requires reflectance bands {a_name} and {b_name}."
        )
    a = np.asarray(bands[a_name], dtype=np.float64)
    b = np.asarray(bands[b_name], dtype=np.float64)
    valid = index_validity_mask(
        bands,
        index,
        joint_valid,
        reflectance_min=reflectance_min,
        reflectance_max=reflectance_max,
        denominator_minimum=denominator_minimum,
    )
    out = np.full(valid.shape, np.nan, dtype=np.float32)
    if valid.any():
        a_valid = a[valid]
        b_valid = b[valid]
        values = (a_valid - b_valid) / (a_valid + b_valid)
        # Non-negative bounded inputs and positive denominator guarantee this;
        # check instead of silently clipping if the contract is violated.
        if not np.all(np.isfinite(values)):
            raise ProcessingError(f"{index}: non-finite value inside valid mask.")
        if np.any((values < -1.0) | (values > 1.0)):
            raise ProcessingError(f"{index}: value outside [-1, 1] inside mask.")
        out[valid] = values.astype(np.float32)
    return out, valid


def compute_repaired_indices(
    bands: Mapping[str, np.ndarray],
    joint_valid: np.ndarray,
    *,
    reflectance_min: float = REFLECTANCE_MIN,
    reflectance_max: float = REFLECTANCE_MAX,
    denominator_minimum: float = DENOMINATOR_MINIMUM,
) -> dict[str, dict[str, np.ndarray]]:
    """Compute the three repaired indices, each on its own validity mask."""
    missing = [name for name in OPTICAL_BANDS if name not in bands]
    if missing:
        raise ProcessingError(f"Index inputs missing bands: {missing}.")
    result: dict[str, dict[str, np.ndarray]] = {}
    for index in INDEX_ORDER:
        values, valid = repaired_index(
            bands,
            index,
            joint_valid,
            reflectance_min=reflectance_min,
            reflectance_max=reflectance_max,
            denominator_minimum=denominator_minimum,
        )
        result[index] = {"values": values, "valid": valid}
    return result


def index_summary(values: np.ndarray, valid: np.ndarray) -> dict[str, object]:
    """Counts and quantiles of a repaired index; no accuracy claim."""
    values = np.asarray(values, dtype=np.float64)
    mask = np.asarray(valid, dtype=bool)
    finite = np.isfinite(values)
    selected = values[mask & finite]
    summary: dict[str, object] = {
        "valid_pixels": int(mask.sum()),
        "finite_pixels": int(finite.sum()),
        "finite_outside_valid_mask": int((finite & ~mask).sum()),
        "invalid_mask_pixels_not_nan": int((~mask & finite).sum()),
    }
    if selected.size:
        quantiles = np.quantile(selected, [0.0, 0.05, 0.5, 0.95, 1.0])
        summary.update(
            {
                "min": float(quantiles[0]),
                "p05": float(quantiles[1]),
                "median": float(quantiles[2]),
                "p95": float(quantiles[3]),
                "max": float(quantiles[4]),
                "out_of_range": int(
                    ((selected < -1.0) | (selected > 1.0)).sum()
                ),
                "negative_pixels": int((selected < 0.0).sum()),
                "positive_pixels": int((selected > 0.0).sum()),
            }
        )
    else:
        summary.update({"min": None, "p05": None, "median": None,
                        "p95": None, "max": None, "out_of_range": 0,
                        "negative_pixels": 0, "positive_pixels": 0})
    return summary
