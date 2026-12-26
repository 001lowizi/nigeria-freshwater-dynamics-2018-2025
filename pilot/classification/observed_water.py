"""Observed-window open-water diagnostic from existing S1 gamma0 composites.

This is a **descriptive, unfitted, unvalidated** two-window observation rule:
a pixel is ``observed_water`` in a window when its finite VV gamma0 (dB) is
strictly below ``DEFAULT_THRESHOLD_DB``.  It uses only the existing dry and
wet 2018 S1 composites, and it is kept separate from the six-class ecosystem
classifier.

The two-window state is named only by what was observed:

* ``both_observed_windows`` (water signature below threshold in both windows);
* ``dry_window_only`` / ``wet_window_only``;
* ``neither_observed``;
* ``insufficient`` (a non-finite VV value in at least one window).

The state names deliberately do **not** say permanent, seasonal, intermittent,
annual or any hydroperiod class.  Two seasonal windows in one year cannot
establish those attributes, and no accuracy is claimed without independent
reference observations.  Threshold sensitivity is reported alongside every
count so the arbitrary operating point is visible.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

OBSERVED_WATER_SCHEMA_VERSION = "task37_observed_window_water_v1"
RULE_ID = "task37_vv_gamma0_db_lt_threshold_v1"
OBSERVED_WATER_THRESHOLD_DB = -17.0
SENSITIVITY_THRESHOLDS_DB: tuple[float, ...] = (
    -14.0,
    -15.0,
    -16.0,
    -16.5,
    -17.0,
    -17.5,
    -18.0,
    -19.0,
    -20.0,
    -22.0,
)

OBSERVED_STATE_NEITHER = 0
OBSERVED_STATE_DRY_ONLY = 1
OBSERVED_STATE_WET_ONLY = 2
OBSERVED_STATE_BOTH = 3
OBSERVED_STATE_INSUFFICIENT = 255

STATE_KEYS: tuple[str, ...] = (
    "neither_observed",
    "dry_window_only",
    "wet_window_only",
    "both_observed_windows",
)
STATE_MEANINGS: dict[str, str] = {
    "neither_observed": "VV at or above threshold in both observed windows",
    "dry_window_only": "VV below threshold in dry window only",
    "wet_window_only": "VV below threshold in wet window only",
    "both_observed_windows": "VV below threshold in both observed windows",
}


@dataclass(frozen=True)
class ObservedWaterState:
    """Observed-window diagnostic arrays and measured pixel counts."""

    threshold_db: float
    dry_water: np.ndarray
    wet_water: np.ndarray
    valid_both: np.ndarray
    state_code: np.ndarray
    counts: dict[str, int]

    def summary(self) -> dict[str, object]:
        return {
            "schema_version": OBSERVED_WATER_SCHEMA_VERSION,
            "rule_id": RULE_ID,
            "rule": (
                "finite VV gamma0 (dB) strictly below threshold_db, evaluated "
                "independently per observed window; no fitted classifier"
            ),
            "threshold_db": float(self.threshold_db),
            "sensitivity_thresholds_db": list(SENSITIVITY_THRESHOLDS_DB),
            "state_meanings": dict(STATE_MEANINGS),
            "counts": dict(self.counts),
            "limitations": [
                "observations from two 2018 seasonal windows only",
                "not a validated water map and no accuracy figure is claimed",
                "two-window states do not establish permanence, seasonality, "
                "intermittence, annual hydroperiod or ecosystem class",
                "independent reference observations are required before any "
                "accuracy claim",
                "dry and wet S1 RTC/DEM processing chains differ",
            ],
        }


def water_observation_mask(vv_db: np.ndarray, threshold_db: float) -> np.ndarray:
    """Finite VV below threshold; the same fixed rule in every window."""
    values = np.asarray(vv_db, dtype=np.float64)
    return np.isfinite(values) & (values < float(threshold_db))


def near_threshold_mask(
    vv_db: np.ndarray, threshold_db: float, within_db: float
) -> np.ndarray:
    """Finite VV values within ``within_db`` of the operating threshold."""
    if within_db < 0.0:
        raise ValueError("within_db must be non-negative.")
    values = np.asarray(vv_db, dtype=np.float64)
    return np.isfinite(values) & (np.abs(values - float(threshold_db)) <= within_db)


def observed_window_states(
    dry_vv_db: np.ndarray,
    wet_vv_db: np.ndarray,
    *,
    threshold_db: float = OBSERVED_WATER_THRESHOLD_DB,
) -> ObservedWaterState:
    """Evaluate one fixed threshold independently in the two observed windows."""
    dry = np.asarray(dry_vv_db, dtype=np.float64)
    wet = np.asarray(wet_vv_db, dtype=np.float64)
    if dry.shape != wet.shape:
        raise ValueError("Dry and wet VV rasters must have the same shape.")
    valid_both = np.isfinite(dry) & np.isfinite(wet)
    dry_water = valid_both & (dry < float(threshold_db))
    wet_water = valid_both & (wet < float(threshold_db))
    state = np.full(dry.shape, OBSERVED_STATE_INSUFFICIENT, dtype=np.uint8)
    state[valid_both] = OBSERVED_STATE_NEITHER
    state[dry_water] = OBSERVED_STATE_DRY_ONLY
    state[wet_water] = OBSERVED_STATE_WET_ONLY
    state[dry_water & wet_water] = OBSERVED_STATE_BOTH
    counts = {
        "grid_pixels": int(dry.size),
        "valid_both_windows": int(valid_both.sum()),
        "insufficient": int((~valid_both).sum()),
        "dry_water_observed": int(dry_water.sum()),
        "wet_water_observed": int(wet_water.sum()),
        "neither_observed": int((valid_both & ~dry_water & ~wet_water).sum()),
        "dry_window_only": int((dry_water & ~wet_water).sum()),
        "wet_window_only": int((~dry_water & wet_water).sum()),
        "both_observed_windows": int((dry_water & wet_water).sum()),
    }
    return ObservedWaterState(
        threshold_db=float(threshold_db),
        dry_water=dry_water,
        wet_water=wet_water,
        valid_both=valid_both,
        state_code=state,
        counts=counts,
    )


def threshold_sensitivity(
    dry_vv_db: np.ndarray,
    wet_vv_db: np.ndarray,
    *,
    thresholds_db: Sequence[float] = SENSITIVITY_THRESHOLDS_DB,
) -> list[dict[str, object]]:
    """Counts at each threshold; sensitivity is not an accuracy estimate."""
    if not thresholds_db:
        raise ValueError("At least one sensitivity threshold is required.")
    records: list[dict[str, object]] = []
    for threshold in sorted({float(value) for value in thresholds_db}):
        state = observed_window_states(
            dry_vv_db, wet_vv_db, threshold_db=threshold
        )
        c = state.counts
        dry_count = c["dry_water_observed"]
        records.append(
            {
                "threshold_db": threshold,
                "dry_water_observed": dry_count,
                "wet_water_observed": c["wet_water_observed"],
                "neither_observed": c["neither_observed"],
                "dry_window_only": c["dry_window_only"],
                "wet_window_only": c["wet_window_only"],
                "both_observed_windows": c["both_observed_windows"],
                "insufficient": c["insufficient"],
                "net_wet_minus_dry_pixels": int(
                    c["wet_water_observed"] - dry_count
                ),
                "relative_net_change_percent": (
                    float(
                        100.0
                        * (c["wet_water_observed"] - dry_count)
                        / dry_count
                    )
                    if dry_count
                    else None
                ),
            }
        )
    return records


def near_threshold_summary(
    dry_vv_db: np.ndarray,
    wet_vv_db: np.ndarray,
    *,
    threshold_db: float = OBSERVED_WATER_THRESHOLD_DB,
) -> dict[str, int]:
    """How many pixels sit near the threshold in each window."""
    dry = np.asarray(dry_vv_db, dtype=np.float64)
    wet = np.asarray(wet_vv_db, dtype=np.float64)
    if dry.shape != wet.shape:
        raise ValueError("Dry and wet VV rasters must have the same shape.")
    result: dict[str, int] = {}
    for window, values in (("dry", dry), ("wet", wet)):
        for width in (1.0, 2.0):
            result[f"{window}_within_{width:g}db"] = int(
                near_threshold_mask(values, threshold_db, width).sum()
            )
    return result
