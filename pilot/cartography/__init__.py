"""Task 26 cartography: publication map products from the pilot observation outputs.

This subpackage renders the three Task 26 map products for the first pilot
cell (``PILOT-OBU-2018-DRY``) and exports their GIS companions:

* Map A - observed 2018 dry-season surface-water distribution (Sentinel-1
  observed surface state; **not** a six-class ecosystem classification);
* Map B - observed surface water plus a supporting-feature overview built
  only from layers that exist and are hash-verified (no inferred labels);
* Map C - Nigeria / Cross River State / OBU study-area location map using
  pinned Natural Earth base geometry.

Nothing in this subpackage acquires, reprocesses or reclassifies data: every
input is re-hashed against the Task 22 stack manifest and the Task 24
classification manifest before a single pixel is drawn, and the recomputed
area statistics must equal the Task 24 CSV exactly.
"""

from pilot.cartography.inputs import (
    CELL_ID,
    OBSERVED_CODES,
    OBSERVED_LABELS,
    OUTPUT_DIR,
    PIXEL_AREA_M2,
    STATE_LAYER,
    MapInputError,
    compute_observed_statistics,
    read_observed_statistics_csv,
    require_verified,
    verify_inputs,
)

__all__ = [
    "CELL_ID",
    "OBSERVED_CODES",
    "OBSERVED_LABELS",
    "OUTPUT_DIR",
    "PIXEL_AREA_M2",
    "STATE_LAYER",
    "MapInputError",
    "compute_observed_statistics",
    "read_observed_statistics_csv",
    "require_verified",
    "verify_inputs",
]
