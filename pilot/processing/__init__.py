"""Unified optical-SAR processing for acquired pilot cells.

The package implements the approved clip-safe route on the frozen 20 m
EPSG:6933 lattice:

* ``grid``   - AOI lattice construction and the ``GridSpec`` contract check;
* ``optical``- Sentinel-2 DN decoding (exactly once), SCL masking before
               resampling, valid-pixel weighted aggregation and the water
               indices;
* ``radar``  - Sentinel-1 GRD calibration to linear sigma nought and dB;
* ``pipeline`` - ``process_cell``, the single entry point that re-verifies
               staged inputs against the acquisition manifest, writes the
               feature rasters under the storage controls and records the
               processing manifest.

No module here performs network access or resolves credentials.
"""

from pilot.processing.errors import ProcessingError
from pilot.processing.grid import TargetGrid, aoi_mask, build_target_grid
from pilot.processing.optical import (
    INDEX_FORMULAS,
    MIN_VALID_FRACTION,
    REJECT_SCL,
    S2Scaling,
    aggregate_band,
    compute_indices,
    dn_to_reflectance,
    joint_support,
    parse_s2_scaling,
)
from pilot.processing.pipeline import RasterLayer, process_cell, read_raster
from pilot.processing.radar import CalibrationGrid, parse_calibration_xml, sigma0_from_dn

__all__ = [
    "CalibrationGrid",
    "INDEX_FORMULAS",
    "MIN_VALID_FRACTION",
    "ProcessingError",
    "RasterLayer",
    "REJECT_SCL",
    "S2Scaling",
    "TargetGrid",
    "aggregate_band",
    "aoi_mask",
    "build_target_grid",
    "compute_indices",
    "dn_to_reflectance",
    "joint_support",
    "parse_calibration_xml",
    "parse_s2_scaling",
    "process_cell",
    "read_raster",
    "sigma0_from_dn",
]
