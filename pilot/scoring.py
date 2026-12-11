"""Frozen scoring and G7 encodings. This module has no asset or job access."""

from dataclasses import dataclass
from enum import Enum
from hashlib import sha256
import json
import math
from numbers import Integral, Real
import re
from typing import Callable, Mapping, Sequence


OPTICAL_BANDS = ("B02", "B03", "B04", "B08", "B11", "B12")
OPTICAL_FEATURES = OPTICAL_BANDS + ("NDWI", "MNDWI", "NDVI")
FEATURE_COLUMNS = OPTICAL_FEATURES + ("VV_dB", "VH_dB")
MIN_ACQUISITIONS = 3
MIN_BINS = 2
MAX_BINS = 8
CONFIDENCE_FLOOR = 0.80
ENGINEERING_VV_CUT_DB = -17.0


class SurfaceState(str, Enum):
    OPEN_WATER = "open_surface_water"
    VEGETATED_INUNDATION = "detectable_vegetated_inundation"
    NO_DETECTED_INUNDATION = "observed_no_detected_inundation"
    INDETERMINATE = "indeterminate"


CLASS_ORDER = (
    SurfaceState.OPEN_WATER,
    SurfaceState.VEGETATED_INUNDATION,
    SurfaceState.NO_DETECTED_INUNDATION,
)


class WaterState(str, Enum):
    WATER = "water"
    NON_WATER = "non_water"


class ChangeState(str, Enum):
    GAIN = "gain"
    LOSS = "loss"
    STABLE_WATER = "stable_water"
    STABLE_NON_WATER = "stable_non_water"


_WATER_CROSSWALK = {
    SurfaceState.OPEN_WATER: WaterState.WATER,
    SurfaceState.VEGETATED_INUNDATION: WaterState.WATER,
    SurfaceState.NO_DETECTED_INUNDATION: WaterState.NON_WATER,
    SurfaceState.INDETERMINATE: None,
}
_CHANGE_CODES = {
    (WaterState.NON_WATER, WaterState.WATER): ChangeState.GAIN,
    (WaterState.WATER, WaterState.NON_WATER): ChangeState.LOSS,
    (WaterState.WATER, WaterState.WATER): ChangeState.STABLE_WATER,
    (WaterState.NON_WATER, WaterState.NON_WATER): ChangeState.STABLE_NON_WATER,
}


def water_class(state: SurfaceState) -> WaterState | None:
    """Project observable states onto the proposed G7 binary encoding."""
    return _WATER_CROSSWALK[state]


def categorical_change(
    before: WaterState | None, after: WaterState | None, *, comparable: bool
) -> ChangeState | None:
    """Encode a paired pixel; the caller supplies the joint comparability mask."""
    if not isinstance(comparable, bool):
        raise ValueError("Comparability must be a boolean.")
    if not comparable or before is None or after is None:
        return None
    return _CHANGE_CODES[before, after]


@dataclass(frozen=True)
class ObservationSupport:
    acquisitions: int
    bins: int

    def __post_init__(self) -> None:
        for count in (self.acquisitions, self.bins):
            if isinstance(count, bool) or not isinstance(count, Integral) or count < 0:
                raise ValueError("Observation counts must be nonnegative integers.")
        if self.bins > min(self.acquisitions, MAX_BINS) or (
            self.acquisitions > 0 and self.bins == 0
        ):
            raise ValueError("Bin count is inconsistent with acquisition count or window size.")

    @property
    def sufficient(self) -> bool:
        return self.acquisitions >= MIN_ACQUISITIONS and self.bins >= MIN_BINS


@dataclass(frozen=True)
class PixelFeatures:
    """One aligned pixel/window. Upstream masks must already be applied."""

    values: Mapping[str, float | None]
    optical: ObservationSupport
    radar: ObservationSupport
    radar_geometry_valid: bool
    domain: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.radar_geometry_valid, bool):
            raise ValueError("Radar geometry validity must be a boolean.")


@dataclass(frozen=True)
class Prediction:
    state: SurfaceState
    confidence: float | None
    regime: str
    reason: str | None = None


def _dense_features(pixel: PixelFeatures) -> tuple[float, ...]:
    if pixel.values.keys() != set(FEATURE_COLUMNS):
        raise ValueError("Provide exactly the frozen feature columns, including null columns.")
    values = []
    for name in FEATURE_COLUMNS:
        value = pixel.values[name]
        if value is None:
            values.append(math.nan)
            continue
        if isinstance(value, bool) or not isinstance(value, Real) or math.isinf(value):
            raise ValueError(f"{name} must be numeric or null; infinity is invalid.")
        values.append(float(value))
    return tuple(values)


def _radar_supported(pixel: PixelFeatures, values: tuple[float, ...]) -> bool:
    return (
        pixel.radar_geometry_valid
        and pixel.radar.sufficient
        and all(math.isfinite(value) for value in values[len(OPTICAL_FEATURES):])
    )


def _configuration_checksum(kind: str, **settings: object) -> str:
    config = {
        "version": 1,
        "kind": kind,
        "feature_columns": FEATURE_COLUMNS,
        "class_order": CLASS_ORDER,
        "minimum_acquisitions": MIN_ACQUISITIONS,
        "minimum_bins": MIN_BINS,
        "maximum_bins": MAX_BINS,
        "water_crosswalk": _WATER_CROSSWALK,
        "change_codes": [(*pair, code) for pair, code in _CHANGE_CODES.items()],
        **settings,
    }
    payload = json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class FrozenModelConfig:
    model_sha256: str
    calibration_sha256: str
    runtime_id: str
    radar_only_releases: tuple[tuple[str, SurfaceState], ...] = ()

    def __post_init__(self) -> None:
        for digest in (self.model_sha256, self.calibration_sha256):
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError("Artifact SHA-256 must be 64 lowercase hexadecimal digits.")
        if not self.runtime_id.strip():
            raise ValueError("Identify the frozen runtime and adapter.")
        releases = tuple(self.radar_only_releases)
        for domain, state in releases:
            if not domain.strip() or not isinstance(state, SurfaceState) or state not in CLASS_ORDER:
                raise ValueError("A radar-only release requires a domain and an observable class.")
        object.__setattr__(self, "radar_only_releases", tuple(sorted(set(releases))))

    @property
    def configuration_sha256(self) -> str:
        return _configuration_checksum(
            "frozen_model",
            model_sha256=self.model_sha256,
            calibration_sha256=self.calibration_sha256,
            runtime_id=self.runtime_id,
            radar_only_releases=self.radar_only_releases,
            confidence_floor=CONFIDENCE_FLOOR,
        )


ProbabilityPredictor = Callable[[tuple[float, ...]], Sequence[float]]
PredictorLoader = Callable[[bytes, bytes], ProbabilityPredictor]


@dataclass(frozen=True, init=False)
class FrozenScorer:
    """Apply one checksum-verified model and calibrated probability adapter."""

    config: FrozenModelConfig
    _predict_probabilities: ProbabilityPredictor

    def __init__(
        self,
        config: FrozenModelConfig,
        model: bytes,
        calibration: bytes,
        load_predictor: PredictorLoader,
    ) -> None:
        if not isinstance(model, bytes) or not isinstance(calibration, bytes):
            raise TypeError("Model and calibration artifacts must be immutable bytes.")
        if sha256(model).hexdigest() != config.model_sha256:
            raise ValueError("Model SHA-256 differs from frozen configuration.")
        if sha256(calibration).hexdigest() != config.calibration_sha256:
            raise ValueError("Calibration SHA-256 differs from frozen configuration.")
        object.__setattr__(self, "config", config)
        object.__setattr__(self, "_predict_probabilities", load_predictor(model, calibration))

    def score(self, pixel: PixelFeatures) -> Prediction:
        values = _dense_features(pixel)
        if not _radar_supported(pixel, values):
            reason = "radar_support" if pixel.radar_geometry_valid else "radar_geometry"
            return Prediction(SurfaceState.INDETERMINATE, None, "unsupported", reason)

        optical_supported = pixel.optical.sufficient and all(
            math.isfinite(value) for value in values[:len(OPTICAL_BANDS)]
        )
        regime = "fused" if optical_supported else "radar_only"
        if not optical_supported:
            values = (math.nan,) * len(OPTICAL_FEATURES) + values[len(OPTICAL_FEATURES):]

        probabilities = tuple(self._predict_probabilities(values))
        if len(probabilities) != len(CLASS_ORDER) or any(
            isinstance(p, bool) or not isinstance(p, Real) or not 0 <= p <= 1
            for p in probabilities
        ) or not math.isclose(sum(probabilities), 1.0, rel_tol=0, abs_tol=1e-6):
            raise ValueError("The adapter must return normalised probabilities in CLASS_ORDER.")

        best = max(range(len(CLASS_ORDER)), key=probabilities.__getitem__)
        state = CLASS_ORDER[best]
        confidence = float(probabilities[best])
        if confidence < CONFIDENCE_FLOOR:
            return Prediction(SurfaceState.INDETERMINATE, confidence, regime, "low_confidence")
        if not optical_supported and (pixel.domain, state) not in self.config.radar_only_releases:
            return Prediction(SurfaceState.INDETERMINATE, confidence, regime, "radar_class_unreleased")
        return Prediction(state, confidence, regime)


ENGINEERING_CONFIGURATION_SHA256 = _configuration_checksum(
    "engineering_only", model_sha256=None, vv_cut_db=ENGINEERING_VV_CUT_DB, comparison="strict_lt"
)


def engineering_water_class(pixel: PixelFeatures) -> WaterState | None:
    """Explicit, unfitted binary diagnostic for route agreement only."""
    values = _dense_features(pixel)
    if not _radar_supported(pixel, values):
        return None
    vv_db = values[len(OPTICAL_FEATURES)]
    if vv_db < ENGINEERING_VV_CUT_DB:
        return WaterState.WATER
    return WaterState.NON_WATER
