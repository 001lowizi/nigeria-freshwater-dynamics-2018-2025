"""Sentinel-1 GRD calibration to linear sigma nought and dB.

The approved radiometry for this stage is the SNAP amplitude branch:

    sigma0 = (DN / sigmaNought LUT)^2        (absolute calibration constant 1.0)
    dB     = 10 * log10(sigma0)

with bilinear interpolation of the calibration vector lattice. Thermal-noise
subtraction is deliberately *not* applied: whether the archived COG already
carries noise treatment cannot be established from the staged files, and the
approved methodology forbids a second correction to a product that already has
one. Radiometric terrain correction to gamma nought needs a DEM and an RTC
engine that this workspace does not provide; the limitation is recorded by the
processing manifest rather than worked around here.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass

import numpy as np

from pilot.processing.errors import ProcessingError

ABSOLUTE_CALIBRATION_CONSTANT = 1.0
THERMAL_NOISE_SUBTRACTED = False


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _floats(text: str, what: str) -> np.ndarray:
    try:
        values = np.array(text.split(), dtype=np.float64)
    except ValueError as exc:
        raise ProcessingError(f"Calibration {what} is not numeric.") from exc
    if values.size == 0:
        raise ProcessingError(f"Calibration {what} is empty.")
    return values


@dataclass(frozen=True)
class CalibrationGrid:
    """Bilinear sigmaNought lattice in original pixel/line coordinates."""

    lines: np.ndarray  # (L,) ascending line coordinates
    pixels: np.ndarray  # (P,) ascending pixel coordinates
    sigma: np.ndarray  # (L, P) sigmaNought values in DN (amplitude) units

    def __post_init__(self) -> None:
        lines = np.asarray(self.lines, dtype=np.float64)
        pixels = np.asarray(self.pixels, dtype=np.float64)
        sigma = np.asarray(self.sigma, dtype=np.float64)
        if lines.ndim != 1 or pixels.ndim != 1 or sigma.ndim != 2:
            raise ProcessingError("Calibration lattice must be 1-D lines/pixels.")
        if lines.size < 2 or pixels.size < 2:
            raise ProcessingError("Calibration lattice needs at least 2 x 2 nodes.")
        if sigma.shape != (lines.size, pixels.size):
            raise ProcessingError("sigmaNought values disagree with the lattice shape.")
        if not (np.isfinite(lines).all() and np.isfinite(pixels).all()):
            raise ProcessingError("Calibration lattice coordinates must be finite.")
        if np.any(np.diff(lines) <= 0) or np.any(np.diff(pixels) <= 0):
            raise ProcessingError("Calibration lattice must be strictly ascending.")
        if not np.isfinite(sigma).all() or np.any(sigma <= 0):
            raise ProcessingError("sigmaNought LUT must be finite and strictly positive.")
        object.__setattr__(self, "lines", lines)
        object.__setattr__(self, "pixels", pixels)
        object.__setattr__(self, "sigma", sigma)

    @property
    def shape(self) -> tuple[int, int]:
        return int(self.lines.size), int(self.pixels.size)

    def sample(self, pixel_coords: np.ndarray, line_coords: np.ndarray) -> np.ndarray:
        """Bilinear sample of the LUT (edge-extended outside the lattice)."""
        px = np.clip(
            np.asarray(pixel_coords, dtype=np.float64), self.pixels[0], self.pixels[-1]
        )
        py = np.clip(
            np.asarray(line_coords, dtype=np.float64), self.lines[0], self.lines[-1]
        )
        col = np.searchsorted(self.pixels, px, side="right") - 1
        row = np.searchsorted(self.lines, py, side="right") - 1
        col = np.clip(col, 0, self.pixels.size - 2)
        row = np.clip(row, 0, self.lines.size - 2)
        px0, px1 = self.pixels[col], self.pixels[col + 1]
        py0, py1 = self.lines[row], self.lines[row + 1]
        wx = (px - px0) / (px1 - px0)
        wy = (py - py0) / (py1 - py0)
        top = self.sigma[row, col] * (1.0 - wx) + self.sigma[row, col + 1] * wx
        bottom = self.sigma[row + 1, col] * (1.0 - wx) + self.sigma[
            row + 1, col + 1
        ] * wx
        return top * (1.0 - wy) + bottom * wy

    def as_dict(self) -> dict:
        return {
            "lines": self.shape[0],
            "pixels": self.shape[1],
            "line_range": [float(self.lines[0]), float(self.lines[-1])],
            "pixel_range": [float(self.pixels[0]), float(self.pixels[-1])],
            "sigma_min": float(self.sigma.min()),
            "sigma_max": float(self.sigma.max()),
            "units": "DN amplitude",
        }


def parse_calibration_xml(xml_text: str) -> CalibrationGrid:
    """Parse the pinned calibration annotation into a bilinear lattice."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ProcessingError(f"Calibration annotation is not XML: {exc}") from exc
    vectors = [el for el in root.iter() if _local(el.tag) == "calibrationVector"]
    if len(vectors) < 2:
        raise ProcessingError(
            f"Calibration annotation carries {len(vectors)} vectors; need at least 2."
        )
    rows: list[tuple[float, np.ndarray, np.ndarray]] = []
    for vector in vectors:
        line: float | None = None
        pixels: np.ndarray | None = None
        sigma: np.ndarray | None = None
        for child in vector:
            name = _local(child.tag)
            text = (child.text or "").strip()
            if name == "line" and text:
                line = float(text)
            elif name == "pixel" and text:
                pixels = _floats(text, "pixel lattice")
            elif name == "sigmaNought" and text:
                sigma = _floats(text, "sigmaNought")
        if line is None or pixels is None or sigma is None:
            raise ProcessingError(
                "A calibration vector lacks line/pixel/sigmaNought content."
            )
        rows.append((line, pixels, sigma))
    rows.sort(key=lambda row: row[0])
    lines = np.array([row[0] for row in rows], dtype=np.float64)
    if np.any(np.diff(lines) <= 0):
        raise ProcessingError("Calibration vectors have duplicate or unordered lines.")
    pixel_ref = rows[0][1]
    for _, pixels, _sigma in rows[1:]:
        if pixels.shape != pixel_ref.shape or not np.allclose(
            pixels, pixel_ref, rtol=0, atol=1e-9
        ):
            raise ProcessingError(
                "Calibration vectors do not share one pixel lattice."
            )
    sigma = np.stack([row[2] for row in rows])
    return CalibrationGrid(lines=lines, pixels=pixel_ref, sigma=sigma)


def sigma0_from_dn(
    dn: np.ndarray,
    calibration: CalibrationGrid,
    *,
    origin_col: int,
    origin_row: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Calibrate DN to linear sigma nought, then to dB.

    ``origin_col``/``origin_row`` place the AOI subset inside the original
    product's pixel/line frame (block origin x tile size), so the LUT is
    interpolated at true product coordinates.
    """
    dn = np.asarray(dn)
    if dn.ndim != 2:
        raise ProcessingError("Measurement subset must be a 2-D raster.")
    if type(origin_col) is not int or type(origin_row) is not int:
        raise ProcessingError("Subset origins must be integer pixel offsets.")
    finite = dn[np.isfinite(dn)]
    if finite.size and float(finite.min()) < 0:
        raise ProcessingError(
            "Measurement subset contains negative DN; refusing to square it."
        )
    rows, cols = np.indices(dn.shape, dtype=np.float64)
    lut = calibration.sample(cols + origin_col, rows + origin_row)
    with np.errstate(divide="ignore", invalid="ignore"):
        linear = np.square(dn.astype(np.float64) / (lut * ABSOLUTE_CALIBRATION_CONSTANT))
    linear = linear.astype(np.float32)
    db = np.full(dn.shape, np.nan, dtype=np.float32)
    positive = np.isfinite(linear) & (linear > 0)
    db[positive] = (10.0 * np.log10(linear[positive])).astype(np.float32)
    linear[~np.isfinite(linear)] = np.nan
    return linear, db


def count_noise_vectors(xml_text: str) -> int:
    """Number of noise vectors staged (recorded, not applied)."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return 0
    return sum(1 for el in root.iter() if _local(el.tag) == "noiseVector")
