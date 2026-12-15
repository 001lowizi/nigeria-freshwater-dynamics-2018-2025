"""The frozen 20 m EPSG:6933 analysis lattice for one approved pilot cell.

The lattice follows the clip-safe route specification: north-up square pixels
on a fixed edge lattice with integer-metre offsets in multiples of 20 m, built
by snapping the AOI bounds outward. The resulting grid is validated against
``pilot.agreement.GridSpec`` so every processed cell satisfies the same
contract the offline comparator enforces.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

import numpy as np
from pyproj import Transformer

from pilot.agreement import GridSpec
from pilot.processing.errors import ProcessingError

TARGET_CRS = "EPSG:6933"
TARGET_EPSG = 6933
RESOLUTION_M = 20
# Samples per AOI edge. The target projection is separable (x depends only on
# longitude, y only on latitude), so a densified boundary is exact and also
# stays correct if the projection convention ever changes.
_BOUNDARY_SAMPLES = 65


def _aoi_bounds(aoi: Sequence[float]) -> tuple[float, float, float, float]:
    if aoi is None or len(aoi) != 4:
        raise ProcessingError("An AOI needs (west, south, east, north).")
    west, south, east, north = (float(v) for v in aoi)
    if not all(math.isfinite(v) for v in (west, south, east, north)):
        raise ProcessingError("AOI bounds must be finite.")
    if not (west < east and south < north):
        raise ProcessingError("AOI must satisfy west < east and south < north.")
    return west, south, east, north


def _boundary_lonlat(aoi: Sequence[float]) -> tuple[np.ndarray, np.ndarray]:
    west, south, east, north = _aoi_bounds(aoi)
    n = _BOUNDARY_SAMPLES
    lon = np.concatenate(
        [
            np.linspace(west, east, n),
            np.linspace(west, east, n),
            np.full(n, west),
            np.full(n, east),
        ]
    )
    lat = np.concatenate(
        [
            np.full(n, south),
            np.full(n, north),
            np.linspace(south, north, n),
            np.linspace(south, north, n),
        ]
    )
    return lon, lat


def _to_target(lon: np.ndarray, lat: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    transformer = Transformer.from_crs("EPSG:4326", TARGET_CRS, always_xy=True)
    x, y = transformer.transform(lon, lat)
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ProcessingError("AOI transform produced non-finite target coordinates.")
    return x, y


@dataclass(frozen=True)
class TargetGrid:
    """North-up 20 m EPSG:6933 lattice with integer-metre edges."""

    width: int
    height: int
    transform: tuple[int, int, int, int, int, int]
    extent: tuple[int, int, int, int]

    @property
    def crs(self) -> str:
        return TARGET_CRS

    @property
    def spec(self) -> GridSpec:
        """The frozen comparator contract for this grid (validates on use)."""
        return GridSpec(self.width, self.height, self.transform, self.extent)

    @property
    def x_centers(self) -> np.ndarray:
        xmin = self.transform[2]
        return xmin + (np.arange(self.width) + 0.5) * RESOLUTION_M

    @property
    def y_centers(self) -> np.ndarray:
        ymax = self.transform[5]
        return ymax - (np.arange(self.height) + 0.5) * RESOLUTION_M

    def as_dict(self) -> dict:
        return {
            "crs": self.crs,
            "resolution_m": RESOLUTION_M,
            "width": self.width,
            "height": self.height,
            "transform": list(self.transform),
            "extent": list(self.extent),
        }


def build_target_grid(aoi: Sequence[float]) -> TargetGrid:
    """Snap the AOI outward onto the fixed 20 m lattice.

    Every AOI sample is transformed to EPSG:6933, the bounding box is snapped
    outward to multiples of 20 m (float noise can only ever widen the snap,
    never clip the AOI), and the result is validated against ``GridSpec``.
    """
    lon, lat = _boundary_lonlat(aoi)
    x, y = _to_target(lon, lat)
    xmin = math.floor(float(x.min()) / RESOLUTION_M) * RESOLUTION_M
    xmax = math.ceil(float(x.max()) / RESOLUTION_M) * RESOLUTION_M
    ymin = math.floor(float(y.min()) / RESOLUTION_M) * RESOLUTION_M
    ymax = math.ceil(float(y.max()) / RESOLUTION_M) * RESOLUTION_M
    width = int(round((xmax - xmin) / RESOLUTION_M))
    height = int(round((ymax - ymin) / RESOLUTION_M))
    if width <= 0 or height <= 0:
        raise ProcessingError("AOI collapses on the target lattice.")
    grid = TargetGrid(
        width=width,
        height=height,
        transform=(RESOLUTION_M, 0, int(xmin), 0, -RESOLUTION_M, int(ymax)),
        extent=(int(xmin), int(ymin), int(xmax), int(ymax)),
    )
    try:
        grid.spec  # noqa: B018 - validation of the frozen contract
    except ValueError as exc:
        raise ProcessingError(f"Target grid violates the lattice contract: {exc}") from exc
    return grid


def aoi_mask(grid: TargetGrid, aoi: Sequence[float]) -> np.ndarray:
    """Boolean mask of pixels whose centres fall inside the AOI bounds.

    Centre containment gives every included pixel a positive-area overlap with
    the AOI and excludes the at-most-20 m snap margin the lattice adds around
    it, so no exported analysis pixel lies outside the approved AOI.
    """
    lon, lat = _boundary_lonlat(aoi)
    x, y = _to_target(lon, lat)
    x0, x1 = float(x.min()), float(x.max())
    y0, y1 = float(y.min()), float(y.max())
    inside_x = (grid.x_centers >= x0) & (grid.x_centers < x1)
    inside_y = (grid.y_centers >= y0) & (grid.y_centers < y1)
    mask = inside_y[:, None] & inside_x[None, :]
    if not mask.any():
        raise ProcessingError("AOI centre mask is empty on the target lattice.")
    return mask
