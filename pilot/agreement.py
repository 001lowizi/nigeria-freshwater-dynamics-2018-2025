"""Offline comparison of decoded engineering class outputs. No route or raster I/O."""

from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json
import re

from pilot.scoring import (
    ENGINEERING_CONFIGURATION_SHA256,
    ChangeState,
    WaterState,
    categorical_change,
)


_CELL_ID = re.compile(r"PILOT-(OBU|LOK|NGU)-(2018|2025)-(DRY|WET)")
_REPLAY_ID = "PILOT-LOK-2025-DRY-R2"


@dataclass(frozen=True)
class GridSpec:
    width: int
    height: int
    transform: tuple[int, int, int, int, int, int]
    extent: tuple[int, int, int, int]
    crs: str = "EPSG:6933"
    nodata: None = None

    def __post_init__(self) -> None:
        if self.crs != "EPSG:6933" or self.nodata is not None:
            raise ValueError("The decoded grid must use EPSG:6933 and null nodata.")
        if any(type(n) is not int or n <= 0 for n in (self.width, self.height)):
            raise ValueError("Grid dimensions must be positive integers.")
        transform, extent = tuple(self.transform), tuple(self.extent)
        if len(transform) != 6 or len(extent) != 4 or any(
            type(v) is not int and (type(v) is not float or not v.is_integer())
            for v in (*transform, *extent)
        ):
            raise ValueError("Transform and extent must use the exact integer-metre grid.")
        a, b, xmin, d, e, ymax = transform
        if (a, b, d, e) != (20, 0, 0, -20) or xmin % 20 or ymax % 20:
            raise ValueError("The transform must be north-up on the fixed 20 m lattice.")
        if extent != (xmin, ymax - 20 * self.height, xmin + 20 * self.width, ymax):
            raise ValueError("The extent disagrees with the transform or pixel dimensions.")
        object.__setattr__(self, "transform", tuple(map(int, transform)))
        object.__setattr__(self, "extent", tuple(map(int, extent)))


@dataclass(frozen=True, order=True)
class AssetRevision:
    product_id: str
    asset_id: str
    revision: str

    def __post_init__(self) -> None:
        identifiers = (self.product_id, self.asset_id, self.revision)
        if not all(isinstance(v, str) and v.strip() for v in identifiers):
            raise ValueError("Source provenance requires product, asset and revision identifiers.")


@dataclass(frozen=True)
class WindowContract:
    """Expected comparison metadata, pinned separately from the route outputs."""

    cell_id: str
    grid: GridSpec
    in_aoi: tuple[bool, ...]
    assets: tuple[AssetRevision, ...]
    manifest_sha256: str
    feature_recipe_sha256: str
    scorer_source_sha256: str
    configuration_sha256: str = ENGINEERING_CONFIGURATION_SHA256

    def __post_init__(self) -> None:
        if not _CELL_ID.fullmatch(self.cell_id) and self.cell_id != _REPLAY_ID:
            raise ValueError("Cell is outside the approved manifest scope.")
        mask = tuple(self.in_aoi)
        if (
            len(mask) != self.grid.width * self.grid.height
            or not all(isinstance(v, bool) for v in mask)
            or not any(mask)
        ):
            raise ValueError("The AOI mask must cover the grid dimensions and include pixels.")
        assets = tuple(self.assets)
        if not assets or not all(isinstance(asset, AssetRevision) for asset in assets):
            raise ValueError("The window must retain its source asset revisions.")
        if len(assets) != len({(asset.product_id, asset.asset_id) for asset in assets}):
            raise ValueError("Each source asset needs a single pinned revision.")
        for digest in (
            self.manifest_sha256,
            self.feature_recipe_sha256,
            self.scorer_source_sha256,
            self.configuration_sha256,
        ):
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError("Provenance SHA-256 must be 64 lowercase hexadecimal digits.")
        object.__setattr__(self, "in_aoi", mask)
        object.__setattr__(self, "assets", tuple(sorted(assets)))


@dataclass(frozen=True)
class ClassOutput:
    """Row-major engineering water codes with decoded grid and source metadata."""

    route: str
    runtime_id: str
    window: WindowContract
    values: tuple[WaterState | None, ...]

    def __post_init__(self) -> None:
        if self.route not in ("local", "openeo") or not self.runtime_id.strip():
            raise ValueError("Identify the route and its runtime.")
        values = tuple(self.values)
        if len(values) != len(self.window.in_aoi):
            raise ValueError("Class payload size does not match the pixel dimensions.")
        for value, inside in zip(values, self.window.in_aoi):
            if value is not None and (not inside or not isinstance(value, WaterState)):
                raise ValueError("Class values must be water codes in the AOI or null nodata.")
        object.__setattr__(self, "values", values)

    @property
    def payload_sha256(self) -> str:
        payload = {"kind": "g7_engineering_class_v1", **asdict(self)}
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        return sha256(encoded.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class PairedOutputs:
    expected: WindowContract
    local: ClassOutput
    openeo: ClassOutput
    # Digests recorded at the output handoff. Do not regenerate them at comparison time.
    local_sha256: str
    openeo_sha256: str


@dataclass(frozen=True)
class Agreement:
    metric: str
    minimum_percentage: int
    compared: int
    matched: int
    local_only: int
    openeo_only: int
    neither: int
    excluded: int = 0
    purpose: str = field(default="engineering_agreement", init=False)

    @property
    def percentage(self) -> float | None:
        return 100 * self.matched / self.compared if self.compared else None

    @property
    def meets_threshold(self) -> bool | None:
        if not self.compared:
            return None
        return 100 * self.matched >= self.minimum_percentage * self.compared


@dataclass(frozen=True)
class ChangeComparison:
    local: tuple[ChangeState | None, ...]
    openeo: tuple[ChangeState | None, ...]
    agreement: Agreement


def _verify_pair(pair: PairedOutputs) -> None:
    if pair.expected.configuration_sha256 != ENGINEERING_CONFIGURATION_SHA256:
        raise ValueError("Use the unchanged engineering-only scoring configuration.")
    for name, output, digest in (
        ("local", pair.local, pair.local_sha256),
        ("openeo", pair.openeo, pair.openeo_sha256),
    ):
        if output.route != name:
            raise ValueError(f"Expected the {name} route output.")
        if output.window.grid != pair.expected.grid:
            raise ValueError(f"{name} grid differs from the pinned grid.")
        if output.window != pair.expected:
            raise ValueError(f"{name} provenance differs from the pinned window contract.")
        if output.payload_sha256 != digest:
            raise ValueError(f"{name} payload SHA-256 differs from the recorded digest.")


def _agreement(
    local: tuple[WaterState | ChangeState | None, ...],
    openeo: tuple[WaterState | ChangeState | None, ...],
    included: tuple[bool, ...],
    metric: str,
    threshold: int,
    excluded: int = 0,
) -> Agreement:
    compared = matched = local_only = openeo_only = neither = 0
    for left, right, keep in zip(local, openeo, included):
        if not keep:
            continue
        if left is not None and right is not None:
            compared += 1
            matched += left == right
        elif left is not None:
            local_only += 1
        elif right is not None:
            openeo_only += 1
        else:
            neither += 1
    return Agreement(metric, threshold, compared, matched, local_only, openeo_only, neither, excluded)


def compare_classes(pair: PairedOutputs) -> Agreement:
    """Evaluate the G7 class threshold on pixels scored by both routes."""
    _verify_pair(pair)
    return _agreement(pair.local.values, pair.openeo.values, pair.expected.in_aoi, "class", 98)


def compare_changes(
    before: PairedOutputs, after: PairedOutputs, *, comparable: tuple[bool, ...]
) -> ChangeComparison:
    """Encode and compare change on two primary, same-season cells at 2018 and 2025."""
    _verify_pair(before)
    _verify_pair(after)
    old, new = before.expected, after.expected
    old_id = _CELL_ID.fullmatch(old.cell_id)
    new_id = _CELL_ID.fullmatch(new.cell_id)
    if not old_id or not new_id or old_id.group(2) != "2018" or new_id.group(2) != "2025":
        raise ValueError("Change requires primary 2018 and 2025 cells in that order.")
    if old_id.group(1, 3) != new_id.group(1, 3):
        raise ValueError("Change requires the same AOI and season.")
    if old.grid != new.grid or old.in_aoi != new.in_aoi:
        raise ValueError("Change requires identical grid and AOI mask across years.")
    if (
        old.manifest_sha256 != new.manifest_sha256
        or old.feature_recipe_sha256 != new.feature_recipe_sha256
        or old.scorer_source_sha256 != new.scorer_source_sha256
        or before.local.runtime_id != after.local.runtime_id
        or before.openeo.runtime_id != after.openeo.runtime_id
    ):
        raise ValueError("Change requires the same manifest, feature recipe, scorer and route runtimes.")
    comparable = tuple(comparable)
    if len(comparable) != len(old.in_aoi) or not all(isinstance(v, bool) for v in comparable):
        raise ValueError("Change requires a boolean comparability mask matching the grid.")

    included = tuple(inside and valid for inside, valid in zip(old.in_aoi, comparable))
    local = tuple(
        categorical_change(left, right, comparable=valid)
        for left, right, valid in zip(before.local.values, after.local.values, included)
    )
    openeo = tuple(
        categorical_change(left, right, comparable=valid)
        for left, right, valid in zip(before.openeo.values, after.openeo.values, included)
    )
    excluded = sum(old.in_aoi) - sum(included)
    agreement = _agreement(local, openeo, included, "change", 95, excluded)
    return ChangeComparison(local, openeo, agreement)
