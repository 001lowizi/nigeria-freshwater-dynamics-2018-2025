"""Direct CDSE openEO wet-season processing workflow for ``PILOT-OBU-2018-WET`` (Task 27).

This module processes the frozen Task 25 wet-season product set remotely on
the Copernicus Data Space Ecosystem openEO backend and exports **only**
AOI-clipped derived GeoTIFFs.  No full Sentinel scene is downloaded.  The
approved AOI boundary, frozen 20 m EPSG:6933 lattice, wet window, quality
masks, feature definitions and manifest conventions of Tasks 20-22 are
preserved; the route differences of the backend itself are recorded as
explicit limitations (see ``LIMITATIONS`` and the task report).

Workflow (eleven sequential, single-active openEO batch jobs; Task 34)::

    preflight         offline gates; with --remote also read-only GET checks
                      (account, jobs, collections, processes, formats, STAC
                      items) and non-submitting POST /validation
    s2_fallback       SENTINEL2_L2A, 2018-10-27, 8 AOI-clipped bands (reused
                      and re-validated once accepted; never resubmitted)
    s1_<yyyymmdd>     ten sequential SENTINEL1_GRD single-date jobs (one
                      pinned ascending R030 look each, [day, day+1), VV/VH)
    validate_exports  re-validate and re-hash every accepted export and gate
                      the ten-date S1 aggregate
    assemble          write the frozen wet-season observation stack + manifest

The legacy single 10-date ``s1_stack`` graph (``build_s1_graph``, canonical
SHA-256 ``b017629c...``) is kept for audit/regression only and is never
submitted; its historical state record (status failed, 4 attempts, four
job_history entries) is preserved read-only.  Per-date attempt counters start
at 0 and ``--max-attempts`` applies independently to each date step.

Commands (run from the repository root)::

    python -m pilot.processing.openeo_wet_workflow --plan
    python -m pilot.processing.openeo_wet_workflow --status
    python -m pilot.processing.openeo_wet_workflow --preflight [--remote]
    python -m pilot.processing.openeo_wet_workflow --run --approve-remote

``--run`` refuses **before any remote call** unless ``--approve-remote`` is
passed explicitly; the refusal names the exact billable operations that would
need approval (``POST /jobs``, ``POST /jobs/{id}/results`` and the result
download).  State, job ids, per-step logs and attempts persist under
``data/openeo/PILOT-OBU-2018-WET/`` so an interrupted run resumes without
creating a second job.  The workflow stops at the verified observation stack:
it does not classify the wet season and makes no accuracy, validation,
national or causal claim.  Observed water is not a validated ecosystem
classification and the six-class legend is unchanged.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import math
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

import numpy as np
import rasterio
from rasterio.transform import Affine

from pilot import scoring
from pilot.acquisition import auth, manual_ingest
from pilot.acquisition.resources import (
    PER_CELL_LIMIT_BYTES,
    AggregateLedger,
    CellStorageGuard,
    ConcurrentJobError,
    SingleJobLock,
    directory_bytes,
    hash_file,
)
from pilot.acquisition.workload import get_cell
from pilot.classification import features as classification_features
from pilot.processing import optical, pipeline, stack
from pilot.processing.grid import aoi_mask, build_target_grid

# ---------------------------------------------------------------------------
# Frozen identity, geometry and route constants
# ---------------------------------------------------------------------------

CELL_ID = "PILOT-OBU-2018-WET"
AOI = "OBU"
TASK = "Task 27 - direct CDSE openEO wet-season processing workflow"
SCHEMA_VERSION = "1.0"
#: Persistent state schema: 2.0 adds the ten per-date S1 step records while
#: keeping the legacy ``steps.s1_stack`` record unchanged (read-only history).
STATE_SCHEMA_VERSION = "2.0"

DEFAULT_INDEX_REL = "docs/datasets/task19_stac_candidate_index.json"
REGISTER_REL = "docs/datasets/task25_PILOT-OBU-2018-WET_manual_download_register.md"
DRY_STACK_MANIFEST_REL = "docs/datasets/task22_PILOT-OBU-2018-DRY_stack.json"
PLAN_REL = "docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json"
PREFLIGHT_REL = "docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json"
STACK_MANIFEST_REL = "docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json"

OPENEO_DIR_REL = f"data/openeo/{CELL_ID}"
STATE_REL = f"{OPENEO_DIR_REL}/state.json"
LOGS_REL = f"{OPENEO_DIR_REL}/logs"
EXPORTS_REL = f"{OPENEO_DIR_REL}/exports"
VALIDATION_REL = f"{OPENEO_DIR_REL}/validation.json"
PREFLIGHT_STATE_REL = f"{OPENEO_DIR_REL}/preflight.json"
PROCESSED_REL = f"data/processed/{CELL_ID}"
INTERIM_REL = f"data/interim/{CELL_ID}"
LEDGER_REL = "data/aggregate_ledger.json"
LOCK_REL = "data/single_job.lock"

CDSE_OPENEO_BACKEND_URL = "https://openeo.dataspace.copernicus.eu/openeo/1.2/"
CDSE_STAC_ITEM_URL = (
    "https://stac.dataspace.copernicus.eu/v1/collections/{collection}/items/{item}"
)
AUTH_MAX_POLL_SECONDS = 5

#: Frozen 20 m equal-area lattice of AOI OBU (Tasks 20-22, unchanged).
TARGET_CRS = "EPSG:6933"
TARGET_EPSG = 6933
RESOLUTION_M = 20
GRID_WIDTH = 437
GRID_HEIGHT = 575
GRID_TRANSFORM = (20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)
GRID_EXTENT = (799360.0, 768480.0, 808100.0, 779980.0)
AOI_PIXELS = 251275
#: Approved AOI bounds in WGS84: west, south, east, north.
AOI_WGS84 = (8.284757, 6.034714, 8.375235, 6.125283)
WINDOW_START = date(2018, 7, 1)
WINDOW_END_INCLUSIVE = date(2018, 10, 31)
WINDOW_END_EXCLUSIVE = date(2018, 11, 1)

#: Left-closed openEO temporal intervals [start, end) for the pinned products.
S2_TEMPORAL_EXTENT = ("2018-10-27", "2018-10-28")
S1_TEMPORAL_EXTENT = ("2018-07-01", "2018-11-01")
S2_EXPECTED_DATE = "2018-10-27"
S1_EXPECTED_DATES = (
    "2018-07-06",
    "2018-07-18",
    "2018-07-30",
    "2018-08-11",
    "2018-08-23",
    "2018-09-04",
    "2018-09-16",
    "2018-09-28",
    "2018-10-10",
    "2018-10-22",
)
#: Legacy single 10-date S1 step/state id, preserved read-only for provenance.
LEGACY_S1_STEP_ID = "s1_stack"


def s1_step_id(day: str) -> str:
    """Stable per-date S1 step id, e.g. ``2018-07-06`` -> ``s1_20180706``."""
    if day not in S1_EXPECTED_DATES:
        raise ValueError(f"{day!r} is not one of the ten pinned Sentinel-1 dates.")
    return "s1_" + day.replace("-", "")


def s1_date_step_map() -> dict[str, str]:
    return {day: s1_step_id(day) for day in S1_EXPECTED_DATES}


def s1_date_temporal_extent(day: str) -> list[str]:
    """Left-closed single-day openEO temporal window ``[day, day+1)``."""
    if day not in S1_EXPECTED_DATES:
        raise ValueError(f"{day!r} is not one of the ten pinned Sentinel-1 dates.")
    return [day, (date.fromisoformat(day) + timedelta(days=1)).isoformat()]


S1_DATE_STEP_IDS: tuple[str, ...] = tuple(s1_step_id(day) for day in S1_EXPECTED_DATES)
S1_DAY_BY_STEP_ID: dict[str, str] = {s1_step_id(day): day for day in S1_EXPECTED_DATES}
#: Active remote steps in submission order: S2 fallback then the ten S1 dates.
REMOTE_STEP_IDS: tuple[str, ...] = ("s2_fallback",) + S1_DATE_STEP_IDS
#: Frozen canonical SHA-256 of the S2 fallback graph (unchanged since Task 29).
S2_GRAPH_SHA256 = "5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd"
#: Frozen canonical SHA-256 of the legacy single 10-date S1 graph (audit reference only;
#: never submitted by the Task 34 per-date workflow).
LEGACY_S1_GRAPH_SHA256 = "b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f"
#: Combined accepted view of the ten per-date S1 exports (byte-identical copies).
S1_ACCEPTED_VIEW_REL = f"{EXPORTS_REL}/{LEGACY_S1_STEP_ID}/accepted"
#: Canonical file name used for each date inside the combined accepted view; the
#: embedded ISO date lets the existing 10-file validate_s1_export resolve dates.
S1_VIEW_FILENAME_TEMPLATE = "openEO_{day}Z.tif"

#: openEO collections and the exact metadata predicates pinned for each.
OPENEO_S2_COLLECTION = "SENTINEL2_L2A"
OPENEO_S1_COLLECTION = "SENTINEL1_GRD"
S2_PROPERTIES: dict[str, Any] = {
    "platform": "sentinel-2a",
    "sat:orbit_state": "descending",
    "sat:relative_orbit": 36,
    "product:type": "S2MSI2A",
    "grid:code": "MGRS-32NMM",
    "processing:version": "05.00",
}
S1_PROPERTIES: dict[str, Any] = {
    "platform": "sentinel-1a",
    "sat:orbit_state": "ascending",
    "sat:relative_orbit": 30,
    "sar:instrument_mode": "IW",
    "product:type": "IW_GRDH_1S",
    "processing:version": "01.00",
}
S2_EXPORT_BANDS = ("B02", "B03", "B04", "B08", "B11", "B12", "SCL", "valid_fraction")
S1_EXPORT_BANDS = ("VV", "VH")
S2_REFLECTANCE_COUNT = 6
S2_TOTAL_BANDS = 8
S1_TOTAL_BANDS = 2

#: Sentinel-2 L2A reflectance scaling read from the pinned product's own
#: MTD_MSIL2A.xml (item ``S2A_MSIL2A_20181027T094101_N0500_R036_T32NMM_20230705T032459``,
#: processing baseline 05.00, metadata file sha256 ``S2_MTD_SHA256``):
#: ``reflectance = (DN + BOA_ADD_OFFSET) / BOA_QUANTIFICATION_VALUE`` with
#: ``BOA_QUANTIFICATION_VALUE = 10000`` and ``BOA_ADD_OFFSET = -1000`` for
#: every band 0..12.  Dividing by 10000 alone is wrong for this product: it
#: shifts every reflectance value by +0.1 (a plain DN export is off by ~0.1
#: plus an order of magnitude).
S2_MTD_SHA256 = "c78fdd25860ac2d70becaf0aee3f2c1f7a188ab50f8f136050e8961699a28a1b"
S2_BOA_QUANTIFICATION_VALUE = 10000.0
S2_BOA_ADD_OFFSET = -1000.0
#: Offset-corrected physical-reflectance envelope enforced by export
#: validation.  DN >= 0 maps to >= -0.1, and this pinned scene's raw DN
#: range 87..10800 maps to [-0.0913, 0.98]; the bounds keep margin around
#: both while still rejecting the Task 28 failure modes: unscaled DN
#: (87..10800), a plain divide-by-10000 (max 1.08) and a sign-flipped
#: offset (min 0.1087, max 1.18).
S2_REFLECTANCE_MIN = -0.15
S2_REFLECTANCE_MAX = 1.05

#: SCL codes rejected by the frozen optical chain plus the null code (255).
#: The valid-fraction graph uses this same set so the exported fraction agrees
#: with the local ``optical.joint_support`` mask.
VALID_FRACTION_REJECTED_SCL = tuple(sorted(set(optical.REJECT_SCL) | {optical.SCL_NULL}))
GRAPH_PROCESS_IDS = (
    "load_collection",
    "apply",
    "resample_spatial",
    "filter_bbox",
    "rename_labels",
    "merge_cubes",
    "save_result",
    "add",
    "divide",
    "eq",
    "or",
    "not",
    "and",
    "is_valid",
    "if",
    "sar_backscatter",
)

#: Frozen per-product pins (Task 25 register + live STAC verification).
#: ``(label, item_id, product_uuid, expected_total_bytes, absolute_orbit)``
_S1_PIN_ROWS = (
    ("S1_20180706", "S1A_IW_GRDH_1SDV_20180706T174513_20180706T174538_022677_0274FF_A1B2_COG", "21b54513-9e0e-4103-8663-687a318978ab", 1247854547, 22677),
    ("S1_20180718", "S1A_IW_GRDH_1SDV_20180718T174514_20180718T174539_022852_027A5B_BE5B_COG", "88eea4b9-5ef5-48ee-a3c8-c45bfbae5886", 1261237985, 22852),
    ("S1_20180730", "S1A_IW_GRDH_1SDV_20180730T174515_20180730T174540_023027_027FE0_5377_COG", "6c334ac5-9f66-41e9-8e93-433d66dab537", 1250626915, 23027),
    ("S1_20180811", "S1A_IW_GRDH_1SDV_20180811T174516_20180811T174541_023202_02856C_6C55_COG", "20faac86-ae89-4c3b-9575-2c8af472f174", 1248540728, 23202),
    ("S1_20180823", "S1A_IW_GRDH_1SDV_20180823T174516_20180823T174541_023377_028B15_75F8_COG", "68e79f21-c45d-4db5-b049-1a0445a63b73", 1252352189, 23377),
    ("S1_20180904", "S1A_IW_GRDH_1SDV_20180904T174517_20180904T174542_023552_0290A2_6F2F_COG", "a139b8f1-b038-4c41-b499-025cfdae27d7", 1251472030, 23552),
    ("S1_20180916", "S1A_IW_GRDH_1SDV_20180916T174517_20180916T174542_023727_02963F_652C_COG", "e3cff257-2776-48e3-b397-ec2b667e81c0", 1249956893, 23727),
    ("S1_20180928", "S1A_IW_GRDH_1SDV_20180928T174518_20180928T174543_023902_029BEE_58AF_COG", "72b72bc1-c207-42bd-87b0-dff6e6247aa9", 1251927103, 23902),
    ("S1_20181010", "S1A_IW_GRDH_1SDV_20181010T174518_20181010T174543_024077_02A1AD_D89E_COG", "8cee5945-5666-4468-b952-a7a6cd857ba0", 1248652682, 24077),
    ("S1_20181022", "S1A_IW_GRDH_1SDV_20181022T174518_20181022T174543_024252_02A75F_A406_COG", "b0b150b5-09f7-4448-bd82-f29c3af686f1", 1245841771, 24252),
)
_S1_REQUIRED_ASSETS = ("vv", "vh", "Product", "safe_manifest")
_S2_ITEM_ID = "S2A_MSIL2A_20181027T094101_N0500_R036_T32NMM_20230705T032459"
_S2_REQUIRED_ASSETS = (
    "B02_10m",
    "B03_10m",
    "B04_10m",
    "B08_10m",
    "B11_20m",
    "B12_20m",
    "SCL_20m",
    "product_metadata",
    "safe_manifest",
)


def _s1_pins() -> list[dict[str, Any]]:
    pins: list[dict[str, Any]] = []
    for label, item_id, uuid, total_bytes, abs_orbit in _S1_PIN_ROWS:
        day = label.split("_")[1]
        iso = f"{day[0:4]}-{day[4:6]}-{day[6:8]}"
        pins.append(
            {
                "label": label,
                "sensor": "S1",
                "item_id": item_id,
                "product_name": f"{item_id}.SAFE.zip",
                "product_uuid": uuid,
                "platform": "sentinel-1a",
                "acquisition_date": iso,
                "product_type": "IW_GRDH_1S",
                "processing_version": "01.00",
                "orbit_state": "ascending",
                "relative_orbit": 30,
                "absolute_orbit": abs_orbit,
                "tile": None,
                "grid_code": None,
                "instrument_mode": "IW",
                "polarisations": ("VV", "VH"),
                "cloud_cover_percent": None,
                "expected_total_bytes": total_bytes,
                "is_anchor": label == "S1_20180904",
                "openeo_collection": OPENEO_S1_COLLECTION,
                "stac_collection": "sentinel-1-grd",
                "stac_item_url": CDSE_STAC_ITEM_URL.format(
                    collection="sentinel-1-grd", item=item_id
                ),
                "required_asset_keys": _S1_REQUIRED_ASSETS,
            }
        )
    return pins


def _s2_pin() -> dict[str, Any]:
    return {
        "label": "S2_20181027",
        "sensor": "S2",
        "item_id": _S2_ITEM_ID,
        "product_name": f"{_S2_ITEM_ID}.SAFE",
        "product_uuid": "d8c3aadf-57f0-4678-afbe-b455b9d71564",
        "platform": "sentinel-2a",
        "acquisition_date": "2018-10-27",
        "product_type": "S2MSI2A",
        "processing_version": "05.00",
        "orbit_state": "descending",
        "relative_orbit": 36,
        "absolute_orbit": 17479,
        "tile": "T32NMM",
        "grid_code": "MGRS-32NMM",
        "instrument_mode": None,
        "polarisations": (),
        "cloud_cover_percent": 57.97,
        "expected_total_bytes": 549835277,
        "is_anchor": False,
        "openeo_collection": OPENEO_S2_COLLECTION,
        "stac_collection": "sentinel-2-l2a",
        "stac_item_url": CDSE_STAC_ITEM_URL.format(
            collection="sentinel-2-l2a", item=_S2_ITEM_ID
        ),
        "required_asset_keys": _S2_REQUIRED_ASSETS,
    }


PINNED_PRODUCTS: tuple[dict[str, Any], ...] = tuple(_s1_pins()) + (_s2_pin(),)

LIMITATIONS: tuple[str, ...] = (
    "One cell in one approved window: no accuracy, validation, national or causal claim is made from this stack; observed water is not a validated ecosystem classification and the six-class legend is unchanged.",
    "The direct openEO route approximates the local valid-footprint weighting: a single accepted-SCL valid fraction (SCL resampled nearest, validity mask averaged to 20 m) is replicated across all bands, there is no per-band DN != 0 mask, and reprojection/resampling is performed by the backend.",
    "Sentinel-2 L2A reflectance scaling is executed explicitly in the graph as (DN + BOA_ADD_OFFSET) / BOA_QUANTIFICATION_VALUE with BOA_ADD_OFFSET = -1000 and BOA_QUANTIFICATION_VALUE = 10000 taken from the pinned product's own MTD_MSIL2A.xml (processing baseline 05.00); a plain divide-by-10000 would be wrong for this product and is rejected by export validation.",
    "Sentinel-1 gamma nought uses the backend sar_backscatter(gamma0-terrain, COPERNICUS_30, noise_removal=True) implementation (Orfeo Toolbox / native backend code) with the backend COPERNICUS_30 elevation model; it is not byte-identical to the local sarsen RTC chain with the Task 20 GLO-30 DEM, and its thermal-noise algorithm differs from the local per-pixel noise-removal note.",
    "Exact alignment of the backend GTiff export with the frozen 437x575 EPSG:6933 lattice is verified empirically for Sentinel-2 only (Task 30 accepted export: EPSG:6933, 437x575, transform (20, 0, 799360, 0, -20, 779980)); the Sentinel-1 graphs have requested the frozen extent in EPSG:6933 since Task 31 so the backend grid is anchored on the frozen origin by construction, but only an approved Sentinel-1 export can demonstrate it; export validation rejects any dimension, CRS, transform or band-contract mismatch and nothing is assembled in that case.",
    "Sentinel-1 is processed as ten sequential single-date jobs (one pinned acquisition per job, temporal window [day, day+1)); the legacy single 10-date s1_stack graph is kept for audit/regression only and is never submitted, and its historical state record (failed, 4 attempts) is preserved read-only with per-date attempt counters starting at 0. The memory benefit of per-date jobs is conditional on the backend's undocumented execution strategy and is not guaranteed; the Task 32 job error cause remains unresolved (out-of-memory neither established nor excluded), and peak memory depends on backend execution.",
    "The only approved optical fallback (S2A 2018-10-27) is 57.97 percent cloudy, so the G7 Sentinel-2 usable-observation floor (minimum 3 acquisitions and 2 half-month bins) is not met by this wet window; it remains a report-only flag.",
    "The engineering water class is an unfitted diagnostic (VV < -17 dB) recorded for route comparison only; it is not a validated product and is not filtered.",
    "The GLO-30 DEM deviation stays restricted to OBU and is not re-acquired here; no new DEM is introduced by the openEO route.",
    "The wet-season classification fit is not part of Task 27; existing classification and mapping modules remain dry-season pinned and are not silently re-targeted.",
    "No hard filesystem cap exists on this host; repo-side guards only (per-cell guard, aggregate ledger, single-job lock).",
)

STOPPED_AT = (
    "verified wet-season observation stack (data/processed/PILOT-OBU-2018-WET) "
    "plus its manifest; wet-season classification is not part of Task 27"
)
CLASSIFICATION_NOTE = (
    "No classification step is included. The six-class legend is unchanged, observed water is not a "
    "validated ecosystem classification, no labels or accuracy figures are fabricated, and Dynamic World "
    "is not used as ground truth. pilot/classification/features.py remains dry-season pinned; wet stack "
    "layout and manifest are compatible with the classification/mapping contract and that compatibility "
    "is verified explicitly by verify_feature_compatibility()."
)

#: Classification/mapping compatibility contract for the wet stack layout.
#: Keys mirror pilot.classification.features._FEATURE_BANDS with the wet cell.
WET_FEATURE_BANDS: dict[str, tuple[str, tuple[str, ...]]] = {
    f"{PROCESSED_REL}/S2_features_composite_20m.tif": (
        "optical composite",
        ("B02", "B03", "B04", "B08", "B11", "B12", "NDWI", "MNDWI", "NDVI"),
    ),
    f"{PROCESSED_REL}/S1_gamma0_composite_db.tif": (
        "radar composite",
        ("VV_dB", "VH_dB"),
    ),
    f"{PROCESSED_REL}/observation_support_20m.tif": (
        "observation support",
        ("optical_acquisitions", "optical_bins", "radar_acquisitions", "radar_bins"),
    ),
    f"{PROCESSED_REL}/S1_engineering_water_class_20m.tif": (
        "engineering water class",
        ("engineering_water_class",),
    ),
    f"{PROCESSED_REL}/S2_20181027/S2_quality_20m.tif": (
        "quality 2018-10-27",
        ("SCL", "dark_flag", "joint_valid", "in_aoi"),
    ),
}


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class OpenEOWetWorkflowError(RuntimeError):
    """The openEO wet-season workflow cannot proceed or an invariant failed."""


class ProductMismatchError(OpenEOWetWorkflowError):
    """The register or a STAC item disagrees with the pinned product identity."""


class RemoteApprovalRequired(OpenEOWetWorkflowError):
    """Billable remote execution was requested without explicit approval."""


class RemoteBackendError(OpenEOWetWorkflowError):
    """A remote openEO/CDSE call failed (message sanitized, no secrets)."""


class RemoteAuthError(RemoteBackendError):
    """CDSE authentication failed (message sanitized, no secrets)."""


class GraphValidationError(OpenEOWetWorkflowError):
    """The backend rejected a process graph during non-submitting validation."""


class ExportValidationError(OpenEOWetWorkflowError):
    """A downloaded export failed the frozen grid/band/date/identity contract."""


class RemoteJobFailed(OpenEOWetWorkflowError):
    """A remote batch job failed or exhausted its attempt budget."""


class JobPendingError(OpenEOWetWorkflowError):
    """A remote job is still active; state is saved and a rerun resumes it."""


class ActiveJobError(OpenEOWetWorkflowError):
    """One-active-job rule violated (local lock or remote active job)."""


class StateError(OpenEOWetWorkflowError):
    """Persistent workflow state is unreadable or inconsistent."""


#: Exact remote operations that need explicit approval before ``--run``.
BILLABLE_OPERATIONS: tuple[dict[str, str], ...] = (
    {
        "method": "POST",
        "path": "/jobs",
        "purpose": "create one openEO batch job for a remote step (s2_fallback or one per-date s1_<yyyymmdd> step; legacy s1_stack is never submitted)",
    },
    {
        "method": "POST",
        "path": "/jobs/{job_id}/results",
        "purpose": "start the created batch job (remote processing on CDSE)",
    },
    {
        "method": "GET",
        "path": "/jobs/{job_id}/results",
        "purpose": "download the AOI-clipped derived GTiff export of the finished job",
    },
)
NON_BILLABLE_REMOTE_OPERATIONS: tuple[dict[str, str], ...] = (
    {"method": "GET", "path": "/me", "purpose": "read-only account check"},
    {"method": "GET", "path": "/jobs", "purpose": "read-only single-active-job check"},
    {"method": "GET", "path": "/collections/{id}", "purpose": "read-only collection metadata check"},
    {"method": "GET", "path": "/processes", "purpose": "read-only process catalog check"},
    {"method": "GET", "path": "/file_formats", "purpose": "read-only GTiff output format check"},
    {"method": "POST", "path": "/validation", "purpose": "non-submitting process graph validation (creates no job)"},
    {"method": "GET", "path": "STAC item", "purpose": "read-only item identity verification"},
)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ascii(text: object) -> str:
    return str(text).encode("ascii", "replace").decode("ascii")


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    payload_text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(payload_text)
    temporary.replace(path)


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _rel_posix(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix().replace("\\", "/")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json_sha256(obj: Any) -> str:
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def _frozen_aoi_bounds() -> tuple[float, float, float, float]:
    cell = get_cell(CELL_ID)
    bounds = tuple(float(v) for v in cell.bbox)
    if len(bounds) != 4:
        raise OpenEOWetWorkflowError("Approved cell AOI must have four WGS84 bounds.")
    return bounds  # type: ignore[return-value]


def frozen_geometry() -> tuple[Any, Any]:
    """Build and verify the frozen grid and AOI mask; returns ``(grid, in_aoi)``."""
    cell = get_cell(CELL_ID)
    bounds = _frozen_aoi_bounds()
    if any(abs(a - b) > 1e-9 for a, b in zip(bounds, AOI_WGS84)):
        raise OpenEOWetWorkflowError(
            f"Approved AOI bounds {bounds} differ from the pinned wet AOI {AOI_WGS84}."
        )
    if (cell.start_date, cell.end_date) != (WINDOW_START, WINDOW_END_INCLUSIVE):
        raise OpenEOWetWorkflowError(
            f"Approved wet window {cell.start_date}..{cell.end_date} differs from "
            f"{WINDOW_START}..{WINDOW_END_INCLUSIVE}."
        )
    grid = build_target_grid(bounds)
    expected = {
        "crs": TARGET_CRS,
        "resolution_m": RESOLUTION_M,
        "width": GRID_WIDTH,
        "height": GRID_HEIGHT,
        "transform": list(GRID_TRANSFORM),
        "extent": list(GRID_EXTENT),
    }
    actual = grid.as_dict()
    for key, value in expected.items():
        got = actual.get(key)
        if key == "transform" or key == "extent":
            same = len(got or []) == len(value) and all(
                abs(float(a) - float(b)) <= 1e-6 for a, b in zip(got or [], value)
            )
        elif key == "resolution_m":
            same = abs(float(got) - float(value)) <= 1e-9
        else:
            same = got == value
        if not same:
            raise OpenEOWetWorkflowError(
                f"Frozen grid drift for {key}: got {got!r}, expected {value!r}."
            )
    mask = aoi_mask(grid, bounds)
    if int(mask.sum()) != AOI_PIXELS:
        raise OpenEOWetWorkflowError(
            f"AOI mask covers {int(mask.sum())} pixels, expected {AOI_PIXELS}."
        )
    if mask.shape != (GRID_HEIGHT, GRID_WIDTH) or not bool(mask.all()):
        raise OpenEOWetWorkflowError(
            "AOI mask no longer equals the frozen 437x575 all-inside grid."
        )
    return grid, mask


def _spatial_extent_wgs84() -> dict[str, Any]:
    """Approved AOI extent in WGS84 (pin/bbox coverage checks only).

    Both openEO graphs request the frozen target extent via
    ``_grid_extent_6933()`` at ``load_collection`` time since Task 31 so the
    backend anchors its layout on the frozen 20 m lattice; this WGS84 extent
    is no longer used as a load anchor.
    """
    west, south, east, north = AOI_WGS84
    return {"west": west, "south": south, "east": east, "north": north, "crs": 4326}


def _grid_extent_6933() -> dict[str, Any]:
    return {
        "west": GRID_EXTENT[0],
        "south": GRID_EXTENT[1],
        "east": GRID_EXTENT[2],
        "north": GRID_EXTENT[3],
        "crs": TARGET_EPSG,
    }


def _identity_for_pin(pin: Mapping[str, Any]) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "product_name": pin["product_name"],
        "relative_orbit": pin["relative_orbit"],
        "orbit_state": pin["orbit_state"],
        "processing_version": pin["processing_version"],
        "cloud_cover": pin.get("cloud_cover_percent"),
        "tile": pin.get("tile"),
    }
    return {key: value for key, value in fields.items() if value is not None}


def _pin_identity(pin: Mapping[str, Any]) -> dict[str, Any]:
    """Selection-relevant identity recorded in plans and the stack manifest."""
    keys = (
        "label",
        "sensor",
        "item_id",
        "product_name",
        "product_uuid",
        "platform",
        "acquisition_date",
        "product_type",
        "processing_version",
        "orbit_state",
        "relative_orbit",
        "absolute_orbit",
        "tile",
        "grid_code",
        "polarisations",
        "cloud_cover_percent",
        "expected_total_bytes",
        "openeo_collection",
        "stac_collection",
        "stac_item_url",
    )
    out: dict[str, Any] = {}
    for key in keys:
        value = pin.get(key)
        if isinstance(value, tuple):
            value = list(value)
        if value is not None:
            out[key] = value
    return out


# ---------------------------------------------------------------------------
# Pinned product selection and identity verification
# ---------------------------------------------------------------------------


def pinned_product_map() -> dict[str, dict[str, Any]]:
    return {pin["label"]: dict(pin) for pin in PINNED_PRODUCTS}


def _register_value_matches(expected: Any, actual: Any) -> bool:
    if isinstance(expected, (tuple, list)) and isinstance(actual, (tuple, list)):
        return [str(v) for v in expected] == [str(v) for v in actual]
    if isinstance(expected, float) or isinstance(actual, float):
        if expected is None or actual is None:
            return expected is None and actual is None
        try:
            return abs(float(expected) - float(actual)) <= 1e-9
        except (TypeError, ValueError):
            return False
    return expected == actual


def verify_register_products(specs: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Verify the Task 25 register specs against the frozen pins.

    Raises :class:`ProductMismatchError` on any substitution, drift, missing
    or extra product.  Returns the pins in S1 chronological order then S2.
    """
    pins = pinned_product_map()
    seen: dict[str, Mapping[str, Any]] = {}
    duplicates: list[str] = []
    for spec in specs:
        label = str(spec.get("label") or "")
        if not label:
            raise ProductMismatchError("Register product without a label.")
        if label in seen:
            duplicates.append(label)
        seen[label] = spec
    if duplicates:
        raise ProductMismatchError(
            "Register carries duplicate labels: " + ", ".join(sorted(set(duplicates)))
        )
    unexpected = sorted(set(seen) - set(pins))
    missing = sorted(set(pins) - set(seen))
    if unexpected or missing:
        raise ProductMismatchError(
            "Register product set drifted from the frozen pins; "
            f"missing={missing}, unexpected={unexpected}. Silent substitution is refused."
        )
    compare_fields = (
        "item_id",
        "sensor",
        "product_name",
        "product_uuid",
        "platform",
        "acquisition_date",
        "orbit_state",
        "relative_orbit",
        "processing_version",
        "tile",
        "polarisations",
        "cloud_cover_percent",
        "expected_total_bytes",
        "is_anchor",
    )
    mismatches: list[str] = []
    for label, pin in pins.items():
        spec = seen[label]
        for field in compare_fields:
            if not _register_value_matches(pin.get(field), spec.get(field)):
                mismatches.append(
                    f"{label}.{field}: register={spec.get(field)!r} pinned={pin.get(field)!r}"
                )
    if mismatches:
        raise ProductMismatchError(
            "Register identity disagrees with the frozen pins: " + "; ".join(mismatches)
        )
    return [dict(pins[label]) for label in sorted(pins) if pins[label]["sensor"] == "S1"] + [
        dict(pins["S2_20181027"])
    ]


def load_pinned_products(
    root: str | Path = ".", specs: Sequence[Mapping[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """Load the Task 25 register (or supplied specs) and verify against pins."""
    root_path = Path(root)
    if specs is None:
        index = root_path / DEFAULT_INDEX_REL
        if not index.is_file():
            raise ProductMismatchError(
                f"Candidate index not found: {index}; cannot verify pinned products."
            )
        specs = manual_ingest.required_products(CELL_ID, index)
    return verify_register_products(specs)


def _stac_asset_keys(item: Mapping[str, Any]) -> list[str]:
    assets = item.get("assets")
    if isinstance(assets, Mapping):
        return sorted(str(k) for k in assets.keys())
    if isinstance(assets, list):
        keys: list[str] = []
        for asset in assets:
            if isinstance(asset, Mapping):
                key = asset.get("key") or asset.get("name") or asset.get("id")
                if key:
                    keys.append(str(key))
        return sorted(keys)
    return []


def verify_stac_item(pin: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """Check one STAC item against the frozen pin; returns a check report."""
    checks: list[dict[str, Any]] = []

    def check(field: str, expected: Any, actual: Any) -> None:
        ok = _register_value_matches(expected, actual)
        checks.append({"field": field, "passed": bool(ok)})

    if not isinstance(item, Mapping):
        return {
            "item_id": pin["item_id"],
            "passed": False,
            "checks": [{"field": "stac_item", "passed": False}],
            "failed": ["stac_item"],
        }
    item_id = str(item.get("id") or "")
    check("id", pin["item_id"], item_id)
    props = item.get("properties") if isinstance(item.get("properties"), Mapping) else {}
    check("platform", pin["platform"], props.get("platform"))
    check("product:type", pin["product_type"], props.get("product:type"))
    check("processing:version", pin["processing_version"], props.get("processing:version"))
    check("sat:orbit_state", pin["orbit_state"], props.get("sat:orbit_state"))
    check("sat:relative_orbit", pin["relative_orbit"], props.get("sat:relative_orbit"))
    check("sat:absolute_orbit", pin["absolute_orbit"], props.get("sat:absolute_orbit"))
    if pin["sensor"] == "S1":
        check("sar:instrument_mode", pin["instrument_mode"], props.get("sar:instrument_mode"))
        check("sar:polarizations", list(pin["polarisations"]), props.get("sar:polarizations"))
        stamp = str(props.get("start_datetime") or props.get("datetime") or "")
    else:
        check("grid:code", pin["grid_code"], props.get("grid:code"))
        check("eo:cloud_cover", pin["cloud_cover_percent"], props.get("eo:cloud_cover"))
        stamp = str(props.get("datetime") or props.get("start_datetime") or "")
    check("acquisition_date", pin["acquisition_date"], stamp[:10] if stamp else None)
    bbox = item.get("bbox")
    bbox_ok = False
    if isinstance(bbox, (list, tuple)) and len(bbox) >= 4:
        try:
            minx, miny, maxx, maxy = (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
            west, south, east, north = AOI_WGS84
            bbox_ok = minx <= west + 1e-9 and miny <= south + 1e-9 and maxx >= east - 1e-9 and maxy >= north - 1e-9
        except (TypeError, ValueError):
            bbox_ok = False
    checks.append({"field": "bbox_covers_aoi", "passed": bool(bbox_ok)})
    keys = set(_stac_asset_keys(item))
    missing_assets = [key for key in pin["required_asset_keys"] if key not in keys]
    checks.append({"field": "required_assets", "passed": not missing_assets})
    failed = [entry["field"] for entry in checks if not entry["passed"]]
    return {
        "item_id": pin["item_id"],
        "label": pin["label"],
        "passed": not failed,
        "failed": failed,
        "checks": checks,
        "asset_count": len(keys),
        "missing_assets": missing_assets,
    }


# ---------------------------------------------------------------------------
# openEO process graph builders (plain flat dicts, deterministic SHA-256)
# ---------------------------------------------------------------------------


def _eq_property(value: Any) -> dict[str, Any]:
    return {
        "process_graph": {
            "eq1": {
                "process_id": "eq",
                "arguments": {"x": {"from_parameter": "value"}, "y": value},
                "result": True,
            }
        }
    }


def _properties_graph(properties: Mapping[str, Any]) -> dict[str, Any]:
    return {key: _eq_property(value) for key, value in properties.items()}


def _from(node_id: str) -> dict[str, str]:
    return {"from_node": node_id}


def _valid_fraction_process_graph() -> dict[str, Any]:
    """apply() callback: 1.0 for valid accepted-SCL pixels, else 0.0."""
    inner: dict[str, Any] = {}
    previous: str | None = None
    for index, code in enumerate(VALID_FRACTION_REJECTED_SCL, start=1):
        node_id = f"eq{index}"
        inner[node_id] = {
            "process_id": "eq",
            "arguments": {"x": {"from_parameter": "x"}, "y": code},
        }
        if previous is None:
            previous = node_id
        else:
            combined = f"or{index}"
            inner[combined] = {
                "process_id": "or",
                "arguments": {"x": _from(previous), "y": _from(node_id)},
            }
            previous = combined
    if previous is None:  # pragma: no cover - rejected set is never empty
        raise OpenEOWetWorkflowError("Valid-fraction graph needs at least one rejected SCL code.")
    inner["is_valid1"] = {
        "process_id": "is_valid",
        "arguments": {"x": {"from_parameter": "x"}},
    }
    inner["not_rejected"] = {"process_id": "not", "arguments": {"x": _from(previous)}}
    inner["accepted"] = {
        "process_id": "and",
        "arguments": {"x": _from("is_valid1"), "y": _from("not_rejected")},
    }
    inner["if1"] = {
        "process_id": "if",
        "arguments": {"accept": 1.0, "reject": 0.0, "value": _from("accepted")},
        "result": True,
    }
    return {"process_graph": inner}


def _reflectance_scaling_process_graph() -> dict[str, Any]:
    """apply() callback: ``(DN + BOA_ADD_OFFSET) / BOA_QUANTIFICATION_VALUE``.

    Constants come from the pinned product's own MTD_MSIL2A.xml (processing
    baseline 05.00, ``S2_MTD_SHA256``): BOA_ADD_OFFSET = -1000 and
    BOA_QUANTIFICATION_VALUE = 10000 for every band.  The two nodes are kept
    as the literal formula (add offset first, then divide) inside an
    ``apply`` callback because the CDSE graph validator's dry-run rejects
    top-level ``add``/``divide`` on a data cube ("Datatype unknown"); the
    per-pixel ``apply`` path is the one the validity mask already uses.
    """
    return {
        "process_graph": {
            "offset1": {
                "process_id": "add",
                "arguments": {"x": {"from_parameter": "x"}, "y": S2_BOA_ADD_OFFSET},
            },
            "scale1": {
                "process_id": "divide",
                "arguments": {"x": _from("offset1"), "y": S2_BOA_QUANTIFICATION_VALUE},
                "result": True,
            },
        }
    }


def build_s2_graph() -> dict[str, Any]:
    """Flat process graph for the S2 fallback export (8 bands, 2018-10-27).

    Target-grid strategy (Task 29): every ``load_collection`` already
    requests the frozen 437x575 EPSG:6933 lattice extent, so the backend
    lays the cube out on the frozen grid *before* any resampling - the
    requested extent is never reprojected, which is what anchored the
    Task 28 export on the fractional origin (799345.3857, 779994.5041).
    ``resample_spatial`` then only pins projection/resolution/alignment and
    ``filter_bbox`` performs the exact extent crop on an already
    grid-aligned cube, so the writer never has to realign unaligned bounds.

    Reflectance scaling: raw DN is converted with the pinned product's own
    metadata formula ``(DN + BOA_ADD_OFFSET) / BOA_QUANTIFICATION_VALUE``
    inside one ``apply`` callback over the merged six-band reflectance cube;
    SCL and valid_fraction take no arithmetic path, and the categorical
    (nearest) / fractional (average) resampling of the Task 27 graph is
    preserved.  (The callback is required because the CDSE validator's
    dry-run rejects top-level ``add``/``divide`` on a data cube with
    "Datatype unknown"; see ``_reflectance_scaling_process_graph``.)
    """
    graph: dict[str, Any] = {}
    spatial = _grid_extent_6933()
    temporal = list(S2_TEMPORAL_EXTENT)
    properties = _properties_graph(S2_PROPERTIES)
    bbox = _grid_extent_6933()

    def load(node_id: str, bands: Sequence[str]) -> str:
        graph[node_id] = {
            "process_id": "load_collection",
            "arguments": {
                "id": OPENEO_S2_COLLECTION,
                "spatial_extent": dict(spatial),
                "temporal_extent": list(temporal),
                "bands": list(bands),
                "properties": json.loads(json.dumps(properties)),
            },
        }
        return node_id

    def resample_and_clip(prefix: str, source: str, method: str) -> str:
        resampled = f"{prefix}_resampled"
        graph[resampled] = {
            "process_id": "resample_spatial",
            "arguments": {
                "data": _from(source),
                "projection": TARGET_EPSG,
                "resolution": RESOLUTION_M,
                "method": method,
                "align": "upper-left",
            },
        }
        clipped = f"{prefix}_clipped"
        graph[clipped] = {
            "process_id": "filter_bbox",
            "arguments": {"data": _from(resampled), "extent": dict(bbox)},
        }
        return clipped

    load("load_s2_reflectance_10m", ("B02", "B03", "B04", "B08"))
    clip_10m = resample_and_clip("s2_reflectance_10m", "load_s2_reflectance_10m", "average")
    load("load_s2_reflectance_20m", ("B11", "B12"))
    clip_20m = resample_and_clip("s2_reflectance_20m", "load_s2_reflectance_20m", "average")

    load("load_s2_scl_near", ("SCL",))
    clip_scl = resample_and_clip("s2_scl_near", "load_s2_scl_near", "near")

    load("load_s2_scl_validity", ("SCL",))
    graph["s2_validity_mask"] = {
        "process_id": "apply",
        "arguments": {
            "data": _from("load_s2_scl_validity"),
            "process": _valid_fraction_process_graph(),
        },
    }
    clip_fraction = resample_and_clip("s2_valid_fraction", "s2_validity_mask", "average")
    graph["s2_valid_fraction_named"] = {
        "process_id": "rename_labels",
        "arguments": {
            "data": _from(clip_fraction),
            "dimension": "bands",
            "target": ["valid_fraction"],
            "source": ["SCL"],
        },
    }

    graph["merge_reflectance"] = {
        "process_id": "merge_cubes",
        "arguments": {"cube1": _from(clip_10m), "cube2": _from(clip_20m)},
    }
    # DN -> reflectance from the pinned MTD_MSIL2A.xml: (DN + BOA_ADD_OFFSET)
    # / BOA_QUANTIFICATION_VALUE.  Applied once, per pixel, to the six merged
    # reflectance bands only; SCL and valid_fraction bypass this node.
    graph["s2_reflectance_scaled"] = {
        "process_id": "apply",
        "arguments": {
            "data": _from("merge_reflectance"),
            "process": _reflectance_scaling_process_graph(),
        },
    }
    graph["merge_with_scl"] = {
        "process_id": "merge_cubes",
        "arguments": {"cube1": _from("s2_reflectance_scaled"), "cube2": _from(clip_scl)},
    }
    graph["merge_with_valid_fraction"] = {
        "process_id": "merge_cubes",
        "arguments": {
            "cube1": _from("merge_with_scl"),
            "cube2": _from("s2_valid_fraction_named"),
        },
    }
    graph["save_result_s2"] = {
        "process_id": "save_result",
        "arguments": {"data": _from("merge_with_valid_fraction"), "format": "GTiff"},
        "result": True,
    }
    return graph


def _s1_graph_for_temporal_extent(temporal_extent: Sequence[str]) -> dict[str, Any]:
    """The frozen five-node S1 chain for one left-closed temporal window.

    ``build_s1_graph`` passes the 10-date reference window; ``build_s1_date_graph``
    passes a single pinned acquisition day ``[day, day+1)``.  Every other node,
    argument and constant is identical.
    """
    graph: dict[str, Any] = {
        "load_s1_grd": {
            "process_id": "load_collection",
            "arguments": {
                "id": OPENEO_S1_COLLECTION,
                # Frozen target extent in EPSG:6933 (never the WGS84 AOI):
                # the requested corner is the layout anchor, so it must be
                # the frozen origin (Task 31, after the Task 30 rejection).
                "spatial_extent": _grid_extent_6933(),
                "temporal_extent": [str(day) for day in temporal_extent],
                "bands": list(S1_EXPORT_BANDS),
                "properties": _properties_graph(S1_PROPERTIES),
            },
        },
        "s1_sar_backscatter": {
            "process_id": "sar_backscatter",
            "arguments": {
                "data": _from("load_s1_grd"),
                "coefficient": "gamma0-terrain",
                "elevation_model": "COPERNICUS_30",
                "noise_removal": True,
            },
        },
        "s1_resampled": {
            "process_id": "resample_spatial",
            "arguments": {
                "data": _from("s1_sar_backscatter"),
                "projection": TARGET_EPSG,
                "resolution": RESOLUTION_M,
                "method": "bilinear",
                "align": "upper-left",
            },
        },
        "s1_clipped": {
            "process_id": "filter_bbox",
            "arguments": {"data": _from("s1_resampled"), "extent": _grid_extent_6933()},
        },
        "save_result_s1": {
            "process_id": "save_result",
            "arguments": {"data": _from("s1_clipped"), "format": "GTiff"},
            "result": True,
        },
    }
    return graph


def build_s1_graph() -> dict[str, Any]:
    """Legacy reference graph for the S1 ascending R030 stack (10 dates, VV/VH).

    Kept for audit/regression only (canonical SHA-256 ``b017629c...``): it is
    NOT submitted by the Task 34 per-date workflow and its historical state
    record is read-only.  The ten per-date graphs are built by
    :func:`build_s1_date_graph` from the same five-node chain.

    Target-grid strategy (Task 31): ``load_s1_grd`` requests the frozen
    437x575 EPSG:6933 extent (same extent as the Sentinel-2 loads), so the
    backend anchors the layout exactly on the frozen north-west corner
    ``(799360.0, 779980.0)`` by identity reprojection.  The Task 30 run
    showed that requesting the WGS84 AOI extent instead anchors the layout
    on its reprojected corner ``(799365.3857125767, 779974.5040824267)`` and
    the written export is shifted +5.3857 m east / -5.4959 m south of the
    frozen lattice.  ``sar_backscatter``, ``resample_spatial`` (bilinear,
    EPSG:6933, 20 m, upper-left) and the exact ``filter_bbox`` are unchanged;
    the ten pinned ascending R030 looks, dates, VV/VH bands and RTC
    parameters are untouched.
    """
    return _s1_graph_for_temporal_extent(S1_TEMPORAL_EXTENT)


def build_s1_date_graph(day: str) -> dict[str, Any]:
    """Single-date S1 graph: one pinned ascending R030 look, ``[day, day+1)``.

    Identical to :func:`build_s1_graph` except ``load_s1_grd.temporal_extent``
    is the left-closed single-day window ``[day, day+1)``.  The frozen
    EPSG:6933 load extent, the exact S1 property filters, VV/VH bands,
    ``sar_backscatter(gamma0-terrain, COPERNICUS_30, noise_removal=True)``,
    bilinear 20 m resampling, exact AOI clip and GTiff save are unchanged.
    Only the ten pinned dates are accepted.
    """
    if day not in S1_EXPECTED_DATES:
        raise ValueError(
            f"{day!r} is not one of the ten pinned Sentinel-1 dates; "
            "date omission or substitution is refused."
        )
    return _s1_graph_for_temporal_extent(s1_date_temporal_extent(day))


def canonical_graph_sha256(graph: Mapping[str, Any]) -> str:
    """Deterministic SHA-256 of a flat process graph."""
    return _canonical_json_sha256(graph)


def graph_process_ids(graph: Mapping[str, Any]) -> list[str]:
    """Every ``process_id`` used in a graph (including nested callback graphs)."""
    found: set[str] = set()

    def walk(obj: Any) -> None:
        if isinstance(obj, Mapping):
            pid = obj.get("process_id")
            if isinstance(pid, str):
                found.add(pid)
            for value in obj.values():
                walk(value)
        elif isinstance(obj, list):
            for value in obj:
                walk(value)

    walk(graph)
    return sorted(found)


def _graph_result_nodes(graph: Mapping[str, Any]) -> list[str]:
    return sorted(
        str(node_id)
        for node_id, node in graph.items()
        if isinstance(node, Mapping) and node.get("result") is True
    )


def build_graphs() -> dict[str, dict[str, Any]]:
    """Active remote graphs in submission order: S2 then ten per-date S1 graphs."""
    graphs: dict[str, dict[str, Any]] = {"s2_fallback": build_s2_graph()}
    for day in S1_EXPECTED_DATES:
        graphs[s1_step_id(day)] = build_s1_date_graph(day)
    return graphs


# ---------------------------------------------------------------------------
# Plan
# ---------------------------------------------------------------------------

GRID_FILENAME_BY_SUBPATH = {
    "S2_20181027": {
        "S2_reflectance_20m.tif": 6,
        "S2_indices_20m.tif": 3,
        "S2_valid_fraction_20m.tif": 6,
        "S2_quality_20m.tif": 4,
    }
}
TOP_LEVEL_OUTPUTS: tuple[tuple[str, int], ...] = (
    ("S2_features_composite_20m.tif", 9),
    ("S1_gamma0_composite_db.tif", 2),
    ("observation_support_20m.tif", 4),
    ("S1_engineering_water_class_20m.tif", 1),
)
S2_PER_DATE_OUTPUTS: tuple[tuple[str, int], ...] = (
    ("S2_reflectance_20m.tif", 6),
    ("S2_indices_20m.tif", 3),
    ("S2_valid_fraction_20m.tif", 6),
    ("S2_quality_20m.tif", 4),
)
S1_PER_LOOK_OUTPUTS: tuple[tuple[str, int], ...] = (
    ("S1_gamma0_linear.tif", 2),
    ("S1_gamma0_db.tif", 2),
    ("S1_gamma0_quality.tif", 4),
)


def expected_stack_outputs() -> list[str]:
    """Every raster the assemble step writes, relative to the processed dir."""
    outputs: list[str] = []
    for day in S1_EXPECTED_DATES:
        for name, _count in S1_PER_LOOK_OUTPUTS:
            outputs.append(f"S1_{day.replace('-', '')}/{name}")
    for name, _count in S2_PER_DATE_OUTPUTS:
        outputs.append(f"S2_20181027/{name}")
    for name, _count in TOP_LEVEL_OUTPUTS:
        outputs.append(name)
    return outputs


def parse_export_plan_date(label: str) -> date:
    """Acquisition date of an export label such as ``S1_20180706``."""
    digits = label.split("_")[-1]
    return date(int(digits[0:4]), int(digits[4:6]), int(digits[6:8]))


STEP_TITLES: dict[str, str] = {
    "preflight": "Offline gates plus read-only remote preflight (no job submission)",
    "s2_fallback": "Remote batch job: S2 fallback 2018-10-27 export (8 AOI-clipped bands)",
    "s1_stack": "Legacy reference only (not submitted): S1 ascending R030 10-date graph",
    "validate_exports": "Re-validate and re-hash every accepted export and gate the ten-date S1 aggregate",
    "assemble": "Assemble the frozen wet-season observation stack and manifest",
}
for _day in S1_EXPECTED_DATES:
    STEP_TITLES[s1_step_id(_day)] = (
        f"Remote batch job: S1 single-date export {_day} (ascending R030, VV/VH)"
    )
STEP_STAGES: dict[str, str] = {
    "preflight": "remote_preflight",
    "s2_fallback": "remote_batch_job",
    "s1_stack": "legacy_reference_not_submitted",
    "validate_exports": "local_export_validation",
    "assemble": "local_observation_stack",
}
for _day in S1_EXPECTED_DATES:
    STEP_STAGES[s1_step_id(_day)] = "remote_batch_job"


def _step_status_from_state(state: Mapping[str, Any] | None, step_id: str) -> str:
    if not state:
        return "pending"
    step = (state.get("steps") or {}).get(step_id) or {}
    raw = str(step.get("status") or "pending")
    if raw == "complete":
        return "complete"
    if raw in ("failed", "rejected"):
        return "failed"
    if raw in ("created", "queued", "running", "downloading", "in_progress"):
        return "in_progress"
    return "pending"


def _pinned_plan_products(pins: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    return {
        "S1": [_pin_identity(p) for p in pins if p["sensor"] == "S1"],
        "S2": [_pin_identity(p) for p in pins if p["sensor"] == "S2"],
        "count": len(pins),
        "register": REGISTER_REL,
        "substitution_rule": (
            "Pinned item ids, uuids, dates, platform, orbit state, relative orbit, "
            "tile, processing version and bands are frozen in the module; any drift "
            "or substitution raises ProductMismatchError before a graph is built."
        ),
    }


def plan_wet_processing(
    root: str | Path = ".",
    *,
    specs: Sequence[Mapping[str, Any]] | None = None,
    include_state: bool = True,
    generated_at_utc: str | None = None,
) -> dict[str, Any]:
    """Build the deterministic openEO wet-season processing plan (offline).

    Task 34 route: ``s2_fallback`` (reused once accepted) followed by ten
    first-class single-date S1 remote steps (``s1_20180706`` .. ``s1_20181022``),
    then local ``validate_exports`` (including the ten-date aggregate gate) and
    ``assemble``.  The legacy 10-date ``s1_stack`` graph is recorded as a
    reference hash only and is not a plan step.
    """
    root_path = Path(root)
    pins = load_pinned_products(root_path, specs=specs)
    pin_by_label = {pin["label"]: pin for pin in pins}
    grid, _mask = frozen_geometry()
    graphs = build_graphs()
    graph_shas = {name: canonical_graph_sha256(graph) for name, graph in graphs.items()}
    legacy_s1_sha = canonical_graph_sha256(build_s1_graph())
    state = None
    if include_state and (root_path / STATE_REL).is_file():
        state = load_state(root_path)

    s2_expected = {
        "step": "s2_fallback",
        "collection": OPENEO_S2_COLLECTION,
        "item_id": _S2_ITEM_ID,
        "acquisition_dates": [S2_EXPECTED_DATE],
        "raster_count": 1,
        "band_names": list(S2_EXPORT_BANDS),
        "grid": grid.as_dict(),
        "clip": "exact frozen EPSG:6933 extent (AOI boundary rectangle)",
        "common_properties": dict(S2_PROPERTIES),
        "temporal_extent": list(S2_TEMPORAL_EXTENT),
        "graph_sha256": graph_shas["s2_fallback"],
    }
    s1_backscatter = {
        "coefficient": "gamma0-terrain",
        "elevation_model": "COPERNICUS_30",
        "noise_removal": True,
        "resample": {
            "projection": TARGET_EPSG,
            "resolution": RESOLUTION_M,
            "method": "bilinear",
            "align": "upper-left",
        },
    }
    s1_date_expected: dict[str, dict[str, Any]] = {}
    for day in S1_EXPECTED_DATES:
        step_id = s1_step_id(day)
        pin = pin_by_label[f"S1_{day.replace('-', '')}"]
        s1_date_expected[step_id] = {
            "step": step_id,
            "collection": OPENEO_S1_COLLECTION,
            "item_id": pin["item_id"],
            "item_ids": [pin["item_id"]],
            "acquisition_dates": [day],
            "raster_count": 1,
            "band_names": list(S1_EXPORT_BANDS),
            "grid": grid.as_dict(),
            "clip": "exact frozen EPSG:6933 extent (AOI boundary rectangle)",
            "common_properties": dict(S1_PROPERTIES),
            "temporal_extent": s1_date_temporal_extent(day),
            "backscatter": json.loads(json.dumps(s1_backscatter)),
            "graph_sha256": graph_shas[step_id],
        }
    export_files = expected_stack_outputs()

    def remote_step(
        order: int,
        step_id: str,
        expected: Mapping[str, Any],
        description: str,
        depends_on: Sequence[str],
    ) -> dict[str, Any]:
        return {
            "order": order,
            "id": step_id,
            "title": STEP_TITLES[step_id],
            "description": description,
            "stage": STEP_STAGES[step_id],
            "kind": "remote_job",
            "depends_on": list(depends_on),
            "one_active_job": True,
            "approval_required": True,
            "requires_remote_execution": True,
            "collection": expected["collection"],
            "graph": graphs[step_id],
            "graph_sha256": graph_shas[step_id],
            "result_nodes": _graph_result_nodes(graphs[step_id]),
            "process_ids": graph_process_ids(graphs[step_id]),
            "expected_exports": dict(expected),
            "outputs": [f"{EXPORTS_REL}/{step_id}"],
            "status": _step_status_from_state(state, step_id) if include_state else "pending",
        }

    steps: list[dict[str, Any]] = [
        {
            "order": 1,
            "id": "preflight",
            "title": STEP_TITLES["preflight"],
            "description": (
                "Offline gates: pinned register vs frozen pins, frozen grid/AOI, graphs and hashes "
                "(S2 + ten per-date S1 graphs + legacy 10-date S1 reference audit), dry outputs "
                "unchanged, credential variable names present, storage guards, and a self-test "
                "that --run without --approve-remote refuses with zero remote calls. Remote gate: "
                "authenticated GET /me, GET /jobs, collection/process/file-format metadata, 11 STAC "
                "items and non-submitting POST /validation for the eleven active graphs only."
            ),
            "stage": STEP_STAGES["preflight"],
            "kind": "local_plus_readonly_remote",
            "depends_on": [],
            "requires_remote_execution": False,
            "billable": False,
            "read_only_remote_checks": list(NON_BILLABLE_REMOTE_OPERATIONS),
            "outputs": [PREFLIGHT_STATE_REL],
            "status": _step_status_from_state(state, "preflight") if include_state else "pending",
        },
        remote_step(
            2,
            "s2_fallback",
            s2_expected,
            (
                "Create and start ONE openEO batch job on SENTINEL2_L2A pinned to S2A 2018-10-27 "
                "(descending R036, tile T32NMM, product:type S2MSI2A, processing:version 05.00): "
                "B02/B03/B04/B08 averaged to 20 m, B11/B12 averaged to 20 m, SCL nearest, accepted-SCL "
                "valid fraction averaged, all clipped to the frozen EPSG:6933 extent; save_result GTiff. "
                "If already complete and re-validated, the accepted export is reused without a new "
                "submission. Requires --approve-remote (POST /jobs, POST /jobs/{id}/results, result download)."
            ),
            ["preflight"],
        ),
    ]
    previous_step = "s2_fallback"
    for index, day in enumerate(S1_EXPECTED_DATES):
        step_id = s1_step_id(day)
        pin = pin_by_label[f"S1_{day.replace('-', '')}"]
        steps.append(
            remote_step(
                3 + index,
                step_id,
                s1_date_expected[step_id],
                (
                    f"After {previous_step} is complete, create and start ONE openEO batch job on "
                    f"SENTINEL1_GRD pinned to the single ascending R030 IW_GRDH_1S look {day} "
                    f"(item {pin['item_id']}) with temporal_extent {s1_date_temporal_extent(day)} "
                    "(left-closed [day, day+1)): identical S1 property filters, VV/VH bands, "
                    "sar_backscatter gamma0-terrain with COPERNICUS_30 and noise_removal=True, bilinear "
                    "resample to 20 m EPSG:6933, exact AOI clip, save_result GTiff (one file). "
                    "The export is validated immediately; rejected attempts are quarantined as "
                    "attempt_<n>_rejected. --max-attempts applies independently to this date."
                ),
                [previous_step],
            )
        )
        previous_step = step_id
    steps.extend(
        [
            {
                "order": 3 + len(S1_EXPECTED_DATES),
                "id": "validate_exports",
                "title": STEP_TITLES["validate_exports"],
                "description": (
                    "Local: re-run the frozen export validation and re-hash the accepted S2 attempt "
                    "directory and each of the ten accepted per-date S1 attempt directories; confirm "
                    "the union covers exactly the ten pinned dates with no duplicates, missing or "
                    "unexpected dates; materialise the combined accepted view "
                    f"{S1_ACCEPTED_VIEW_REL} (byte-identical copies) and run the existing 10-file "
                    f"aggregate validate_s1_export gate; write {VALIDATION_REL}. A drift or missing "
                    "export stops the workflow before assembly."
                ),
                "stage": STEP_STAGES["validate_exports"],
                "kind": "local",
                "depends_on": ["s2_fallback"] + list(S1_DATE_STEP_IDS),
                "requires_remote_execution": False,
                "billable": False,
                "outputs": [VALIDATION_REL],
                "status": _step_status_from_state(state, "validate_exports") if include_state else "pending",
            },
            {
                "order": 4 + len(S1_EXPECTED_DATES),
                "id": "assemble",
                "title": STEP_TITLES["assemble"],
                "description": (
                    "Local: only after every one of the ten dates and the S2 export passed validation, "
                    "apply the frozen quality masks, indices, half-month-bin compositing, radar "
                    "linear-then-dB conversion, G7 support contract and unfitted engineering water class "
                    "to the validated exports; write the per-date/per-look rasters, the four top-level "
                    f"stack outputs and {STACK_MANIFEST_REL} with per-date job/graph provenance."
                ),
                "stage": STEP_STAGES["assemble"],
                "kind": "local",
                "depends_on": ["validate_exports"],
                "requires_remote_execution": False,
                "billable": False,
                "outputs": [STACK_MANIFEST_REL] + [f"{PROCESSED_REL}/{rel}" for rel in export_files],
                "status": _step_status_from_state(state, "assemble") if include_state else "pending",
            },
        ]
    )

    graph_register: dict[str, Any] = {
        "s2_fallback": {
            "role": "active_remote_graph",
            "graph_sha256": graph_shas["s2_fallback"],
            "temporal_extent": list(S2_TEMPORAL_EXTENT),
        },
    }
    for day in S1_EXPECTED_DATES:
        step_id = s1_step_id(day)
        graph_register[step_id] = {
            "role": "active_remote_graph",
            "acquisition_date": day,
            "graph_sha256": graph_shas[step_id],
            "temporal_extent": s1_date_temporal_extent(day),
        }
    graph_register[LEGACY_S1_STEP_ID] = {
        "role": "legacy_10_date_reference_not_submitted",
        "graph_sha256": legacy_s1_sha,
        "temporal_extent": list(S1_TEMPORAL_EXTENT),
    }

    window = {
        "start_inclusive": WINDOW_START.isoformat(),
        "end_inclusive": WINDOW_END_INCLUSIVE.isoformat(),
        "end_exclusive": WINDOW_END_EXCLUSIVE.isoformat(),
        "bin_rule": "half-month bins: days 1-15 (half 0) and 16-end (half 1) of each month inside the window",
    }
    plan: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "task": TASK,
        "cell_id": CELL_ID,
        "aoi": AOI,
        "generated_at_utc": generated_at_utc or _now(),
        "route": {
            "name": "direct_cdse_openeo",
            "backend_url": CDSE_OPENEO_BACKEND_URL,
            "backend": "Copernicus Data Space Ecosystem openEO API",
            "export_policy": (
                "Only AOI-clipped derived GeoTIFFs leave the backend (exact frozen EPSG:6933 "
                "extent, 437x575, 20 m); no full Sentinel scene is downloaded."
            ),
            "active_jobs": (
                "at most one remote batch job at a time; eleven sequential remote steps "
                "(s2_fallback + ten per-date s1_<yyyymmdd> steps)"
            ),
            "s1_processing": (
                "ten sequential single-date S1 jobs, one pinned acquisition per job with "
                "temporal_extent [day, day+1); the legacy 10-date s1_stack graph is never submitted"
            ),
        },
        "window": window,
        "aoi_bounds_wgs84": list(AOI_WGS84),
        "frozen_grid": {
            **grid.as_dict(),
            "aoi_pixels": AOI_PIXELS,
            "aoi_mask_rule": "pixel centre inside AOI bounds (positive-area pixels)",
        },
        "products": _pinned_plan_products(pins),
        "steps": steps,
        "step_count": len(steps),
        "remote_step_ids": list(REMOTE_STEP_IDS),
        "graph_register": graph_register,
        "approval": {
            "required": True,
            "flag": "--approve-remote",
            "billable_operations": [dict(op) for op in BILLABLE_OPERATIONS],
            "non_billable_operations": [dict(op) for op in NON_BILLABLE_REMOTE_OPERATIONS],
            "estimate_endpoint_note": (
                "Task 23 recorded that /jobs/{id}/estimate returns 501 FeatureUnsupported and no "
                "documented per-job credit ceiling exists; no cost estimation is performed here."
            ),
            "refusal_rule": (
                "--run without --approve-remote raises RemoteApprovalRequired before any network "
                "call, before any state write and before any job creation."
            ),
        },
        "expected_exports": {"s2_fallback": s2_expected, **s1_date_expected},
        "expected_stack_outputs": {
            "manifest": STACK_MANIFEST_REL,
            "root": PROCESSED_REL,
            "raster_count": len(export_files),
            "files": export_files,
        },
        "state": {
            "state_file": STATE_REL,
            "state_schema_version": STATE_SCHEMA_VERSION,
            "logs_dir": LOGS_REL,
            "exports_dir": EXPORTS_REL,
            "combined_s1_accepted_view": S1_ACCEPTED_VIEW_REL,
            "one_active_job": (
                "Enforced by state (active_job), the SingleJobLock at data/single_job.lock and a "
                "remote GET /jobs active-status check before any POST /jobs."
            ),
            "per_date_attempt_budget": (
                "--max-attempts applies independently to each per-date S1 step (and to s2_fallback); "
                "a date's attempt counter starts at 0 and is never seeded from the legacy s1_stack "
                "record. The workflow stops at the first date that exhausts its budget and does not "
                "submit later dates or assemble."
            ),
            "legacy_s1_stack_record": (
                "The existing steps.s1_stack record (status failed, attempts 4, four job_history "
                "entries for the single 10-date graph) is preserved unchanged and read-only; the "
                "ten new per-date steps s1_<yyyymmdd> are added alongside it and are not copied "
                "from it."
            ),
        },
        "legacy_s1_reference": {
            "step_id": LEGACY_S1_STEP_ID,
            "role": "legacy_10_date_reference_not_submitted",
            "graph_sha256": legacy_s1_sha,
            "temporal_extent": list(S1_TEMPORAL_EXTENT),
            "state_record": "preserved read-only (failed, attempts 4, 4-entry job_history)",
        },
        "stopped_at": STOPPED_AT,
        "classification_note": CLASSIFICATION_NOTE,
        "legend_unchanged": True,
        "limitations": list(LIMITATIONS),
    }
    return plan


# ---------------------------------------------------------------------------
# Persistent state, logs and history
# ---------------------------------------------------------------------------


def _default_state() -> dict[str, Any]:
    steps: dict[str, Any] = {
        "preflight": {"status": "pending", "attempts": 0},
        "s2_fallback": {"status": "pending", "attempts": 0},
    }
    for step_id in S1_DATE_STEP_IDS:
        steps[step_id] = {"status": "pending", "attempts": 0}
    steps["validate_exports"] = {"status": "pending", "attempts": 0}
    steps["assemble"] = {"status": "pending", "attempts": 0}
    return {
        "schema_version": STATE_SCHEMA_VERSION,
        "cell_id": CELL_ID,
        "task": TASK,
        "created_at_utc": _now(),
        "updated_at_utc": _now(),
        "steps": steps,
        "active_job": None,
        "remote_operations": [],
        "remote_execution_approved": False,
        "history": [],
    }


def state_path(root: str | Path = ".") -> Path:
    return Path(root) / STATE_REL


def legacy_s1_stack_record(state: Mapping[str, Any]) -> dict[str, Any] | None:
    """Return the preserved legacy ``steps.s1_stack`` record, if present."""
    record = (state.get("steps") or {}).get(LEGACY_S1_STEP_ID)
    return dict(record) if isinstance(record, Mapping) else None


def legacy_s1_stack_summary(state: Mapping[str, Any]) -> dict[str, Any] | None:
    record = legacy_s1_stack_record(state)
    if record is None:
        return None
    return {
        "step_id": LEGACY_S1_STEP_ID,
        "read_only": True,
        "status": record.get("status"),
        "attempts": record.get("attempts", 0),
        "job_history_entries": len(record.get("job_history") or []),
        "last_error": record.get("last_error"),
        "note": (
            "Legacy single 10-date s1_stack record preserved unchanged; never submitted, "
            "never reset, never counted toward per-date attempt budgets."
        ),
    }


def load_state(root: str | Path = ".", *, create: bool = False) -> dict[str, Any]:
    path = state_path(root)
    if not path.is_file():
        return _default_state()
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise StateError(f"Workflow state {path} is not valid JSON: {exc}") from exc
    if not isinstance(state, dict):
        raise StateError(f"Workflow state {path} is not a JSON object.")
    if state.get("cell_id") != CELL_ID:
        raise StateError(
            f"Workflow state {path} cell_id {state.get('cell_id')!r} != {CELL_ID!r}."
        )
    original_schema = state.get("schema_version")
    base = _default_state()
    for key, value in base.items():
        if key not in state:
            state[key] = value
        elif key == "steps":
            for step_id, default in value.items():
                state["steps"].setdefault(step_id, dict(default))
    if original_schema != STATE_SCHEMA_VERSION:
        state["schema_version"] = STATE_SCHEMA_VERSION
        if isinstance(original_schema, str) and original_schema:
            state.setdefault("migrated_from_schema_version", original_schema)
    return state


def save_state(root: str | Path, state: dict[str, Any]) -> dict[str, Any]:
    path = state_path(root)
    if path.is_file():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise StateError(f"Workflow state {path} is not valid JSON: {exc}") from exc
        if isinstance(existing, dict):
            existing_steps = existing.get("steps")
            new_steps = state.get("steps")
            if (
                isinstance(existing_steps, Mapping)
                and LEGACY_S1_STEP_ID in existing_steps
                and (
                    not isinstance(new_steps, Mapping)
                    or new_steps.get(LEGACY_S1_STEP_ID) != existing_steps[LEGACY_S1_STEP_ID]
                )
            ):
                raise StateError(
                    "The legacy steps.s1_stack record is read-only provenance and must be "
                    "preserved unchanged (status failed, attempts 4, four job_history entries)."
                )
    state["schema_version"] = STATE_SCHEMA_VERSION
    state["updated_at_utc"] = _now()
    _write_json(path, state)
    return state


def _history(state: dict[str, Any], step_id: str, event: str, detail: Any = None) -> None:
    entry: dict[str, Any] = {"at_utc": _now(), "step": step_id, "event": event}
    if detail is not None:
        entry["detail"] = detail
    history = state.setdefault("history", [])
    history.append(entry)
    if len(history) > 1000:
        del history[: len(history) - 1000]


def _log_line(
    root: str | Path,
    step_id: str,
    attempt: int,
    message: str,
    log: Callable[[str], None] | None = None,
) -> None:
    text = _ascii(" ".join(str(message).split()))
    line = f"{_now()} {text}"
    logs_dir = Path(root) / LOGS_REL
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / f"{step_id}_attempt_{max(int(attempt), 1)}.log"
    with log_path.open("a", encoding="ascii", errors="replace", newline="\n") as handle:
        handle.write(line + "\n")
    if log is not None:
        log(line)


def _record_remote_operation(
    state: dict[str, Any], step_id: str, method: str, path: str, job_id: str | None = None
) -> None:
    entry = {"at_utc": _now(), "step": step_id, "method": method, "path": path}
    if job_id is not None:
        entry["job_id"] = job_id
    state.setdefault("remote_operations", []).append(entry)


# ---------------------------------------------------------------------------
# Remote adapter protocol and sanitized real CDSE openEO client
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")
_BEARER_RE = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+")
_QUERY_SECRET_RE = re.compile(
    r"(?i)((?:token|access_token|refresh_token|id_token|password|secret|signature|sig|key)=)[^&\s\"']+"
)
_ENV_ASSIGN_RE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")


def _collect_secret_values(root: str | Path) -> tuple[str, ...]:
    """Collect sensitive values in memory for redaction only; never logged."""
    values: set[str] = set()
    for name in auth.SENSITIVE_NAMES:
        value = os.environ.get(name)
        if isinstance(value, str) and len(value) >= 4:
            values.add(value)
    env_path = Path(root) / ".env"
    if env_path.is_file():
        for raw_line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
            match = _ENV_ASSIGN_RE.match(raw_line)
            if not match or match.group(1) not in auth.SENSITIVE_NAMES:
                continue
            value = match.group(2).strip().strip('"').strip("'")
            if len(value) >= 4:
                values.add(value)
    return tuple(sorted(values))


def sanitize_text(value: object, redactor: auth.Redactor | None = None) -> str:
    """Remove secret values, tokens and emails from outbound text."""
    text = str(value)
    if redactor is not None:
        text = redactor.text(text)
        text = redactor.url(text)
    text = _EMAIL_RE.sub("<redacted-email>", text)
    text = _JWT_RE.sub("[REDACTED-JWT]", text)
    text = _BEARER_RE.sub(r"\1[REDACTED]", text)
    text = _QUERY_SECRET_RE.sub(r"\1[REDACTED]", text)
    text = " ".join(text.split())
    return text[:600]


class RemoteAdapter:
    """Minimal adapter interface for the CDSE openEO backend.

    Tests inject an offline stub implementing these methods; the real
    :class:`OpenEOClientAdapter` lazily imports the ``openeo`` client.
    """

    def preflight_account(self) -> dict[str, Any]:
        raise NotImplementedError

    def list_jobs(self) -> list[dict[str, Any]]:
        raise NotImplementedError

    def describe_collection(self, collection_id: str) -> dict[str, Any]:
        raise NotImplementedError

    def list_process_ids(self) -> list[str]:
        raise NotImplementedError

    def file_formats(self) -> dict[str, Any]:
        raise NotImplementedError

    def validate_graph(self, graph: Mapping[str, Any]) -> list[dict[str, str]]:
        raise NotImplementedError

    def fetch_stac_item(self, collection: str, item_id: str) -> dict[str, Any]:
        raise NotImplementedError

    def create_job(
        self, graph: Mapping[str, Any], *, title: str, description: str
    ) -> dict[str, Any]:
        raise NotImplementedError

    def start_job(self, job_id: str) -> dict[str, Any]:
        raise NotImplementedError

    def job_status(self, job_id: str) -> dict[str, Any]:
        raise NotImplementedError

    def job_logs(self, job_id: str) -> list[dict[str, str]]:
        return []

    def download_results(self, job_id: str, target_dir: str | Path) -> dict[str, Any]:
        raise NotImplementedError

    def close(self) -> None:
        return None


class OpenEOClientAdapter(RemoteAdapter):
    """Real adapter around the ``openeo`` 0.55.1 client (lazy import).

    Authentication uses the researcher's existing local OIDC refresh-token
    cache with ``authenticate_oidc(max_poll_time=5)`` so any device-code
    fallback is bounded to five seconds.  Client stdout/stderr during
    authentication is captured and discarded; every error message and log
    line passes through :func:`sanitize_text`.
    """

    def __init__(
        self,
        root: str | Path = ".",
        *,
        backend_url: str = CDSE_OPENEO_BACKEND_URL,
        auth_max_poll_seconds: int = AUTH_MAX_POLL_SECONDS,
        stac_item_url: str = CDSE_STAC_ITEM_URL,
    ) -> None:
        self.root = Path(root)
        self.backend_url = backend_url
        self.auth_max_poll_seconds = int(auth_max_poll_seconds)
        self.stac_item_url = stac_item_url
        self._conn: Any = None
        self._redactor = auth.Redactor(_collect_secret_values(self.root))

    def _clean(self, value: object) -> str:
        return sanitize_text(value, self._redactor)

    def _error(self, what: str, exc: BaseException) -> str:
        return f"{what} failed: {type(exc).__name__}: {self._clean(exc)}"

    def _capture(self) -> contextlib.AbstractContextManager[Any]:
        return contextlib.ExitStack()

    def _connect(self) -> Any:
        if self._conn is not None:
            return self._conn
        sink_out = io.StringIO()
        sink_err = io.StringIO()
        try:
            with contextlib.redirect_stdout(sink_out), contextlib.redirect_stderr(sink_err):
                import openeo  # lazy: the system interpreter has no openeo installed

                conn = openeo.connect(self.backend_url)
                conn.authenticate_oidc(max_poll_time=self.auth_max_poll_seconds)
        except Exception as exc:  # noqa: BLE001 - sanitized re-raise
            raise RemoteAuthError(self._error("CDSE openEO authentication", exc)) from exc
        finally:
            # Captured client output can contain device-code hints; discard it.
            sink_out.close()
            sink_err.close()
        self._conn = conn
        return conn

    def preflight_account(self) -> dict[str, Any]:
        try:
            conn = self._connect()
            me = conn.describe_account()
        except RemoteBackendError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise RemoteBackendError(self._error("GET /me", exc)) from exc
        if not isinstance(me, Mapping):
            me = {}
        return {
            "authenticated": True,
            "account_field_names": sorted(str(key) for key in me.keys()),
            "has_user_id": bool(me.get("user_id")),
        }

    def list_jobs(self) -> list[dict[str, Any]]:
        try:
            conn = self._connect()
            jobs = conn.list_jobs(limit=100)
        except RemoteBackendError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise RemoteBackendError(self._error("GET /jobs", exc)) from exc
        out: list[dict[str, Any]] = []
        for job in list(jobs):
            if not isinstance(job, Mapping):
                continue
            out.append(
                {
                    "id": str(job.get("id") or ""),
                    "status": str(job.get("status") or ""),
                    "title": self._clean(job.get("title") or ""),
                    "description": self._clean(job.get("description") or ""),
                }
            )
        return out

    def describe_collection(self, collection_id: str) -> dict[str, Any]:
        try:
            conn = self._connect()
            doc = conn.describe_collection(collection_id)
        except RemoteBackendError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise RemoteBackendError(
                self._error(f"GET /collections/{collection_id}", exc)
            ) from exc
        if not isinstance(doc, Mapping):
            doc = {}
        dims = doc.get("cube:dimensions") or {}
        bands_dim = dims.get("bands") if isinstance(dims, Mapping) else {}
        bands = list((bands_dim or {}).get("values") or []) if isinstance(bands_dim, Mapping) else []
        temporal_dim = dims.get("t") if isinstance(dims, Mapping) else {}
        temporal = (temporal_dim or {}).get("extent") if isinstance(temporal_dim, Mapping) else None
        summaries = doc.get("summaries") or {}
        return {
            "id": str(doc.get("id") or collection_id),
            "bands": [str(b) for b in bands],
            "temporal_extent": temporal,
            "has_raster_bands_summary": "raster:bands" in (summaries if isinstance(summaries, Mapping) else {}),
            "summaries_keys": sorted(str(k) for k in (summaries or {}).keys()) if isinstance(summaries, Mapping) else [],
        }

    def list_process_ids(self) -> list[str]:
        try:
            conn = self._connect()
            payload = conn.list_processes()
        except RemoteBackendError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise RemoteBackendError(self._error("GET /processes", exc)) from exc
        items = payload.get("processes") if isinstance(payload, Mapping) else payload
        ids: set[str] = set()
        for item in items or []:
            if isinstance(item, Mapping) and item.get("id"):
                ids.add(str(item["id"]))
        return sorted(ids)

    def file_formats(self) -> dict[str, Any]:
        try:
            conn = self._connect()
            payload = conn.list_file_formats()
        except RemoteBackendError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise RemoteBackendError(self._error("GET /file_formats", exc)) from exc
        outputs = payload.get("output") if isinstance(payload, Mapping) else {}
        keys = sorted(str(k) for k in (outputs or {}).keys()) if isinstance(outputs, Mapping) else []
        return {
            "output_formats": keys,
            "gtiff_supported": any(key.lower() == "gtiff" for key in keys),
        }

    def validate_graph(self, graph: Mapping[str, Any]) -> list[dict[str, str]]:
        try:
            conn = self._connect()
            response = conn.validate_process_graph(dict(graph))
        except RemoteBackendError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise RemoteBackendError(self._error("POST /validation", exc)) from exc
        errors: list[dict[str, str]] = []
        for item in list(response):
            if isinstance(item, Mapping):
                errors.append(
                    {
                        "code": self._clean(item.get("code") or ""),
                        "message": self._clean(item.get("message") or ""),
                    }
                )
            else:
                errors.append({"code": "", "message": self._clean(item)})
        return errors

    def fetch_stac_item(self, collection: str, item_id: str) -> dict[str, Any]:
        url = self.stac_item_url.format(
            collection=urllib.parse.quote(collection, safe=""),
            item=urllib.parse.quote(item_id, safe=""),
        )
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "nigeria-freshwater-dynamics-task27/1.0", "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - fixed STAC host
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            raise RemoteBackendError(self._error("STAC item GET", exc)) from exc
        if not isinstance(payload, dict):
            raise RemoteBackendError("STAC item GET returned a non-object payload.")
        return payload

    def create_job(
        self, graph: Mapping[str, Any], *, title: str, description: str
    ) -> dict[str, Any]:
        try:
            conn = self._connect()
            job = conn.create_job(
                dict(graph), title=title, description=description, validate=False
            )
        except RemoteBackendError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise RemoteBackendError(self._error("POST /jobs", exc)) from exc
        return {"id": str(job.job_id), "status": "created"}

    def start_job(self, job_id: str) -> dict[str, Any]:
        try:
            conn = self._connect()
            job = conn.job(job_id)
            job.start()
            described = job.describe()
        except RemoteBackendError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise RemoteBackendError(
                self._error(f"POST /jobs/{job_id}/results", exc)
            ) from exc
        status = str(described.get("status") or "queued") if isinstance(described, Mapping) else "queued"
        return {"id": str(job_id), "status": status}

    def job_status(self, job_id: str) -> dict[str, Any]:
        try:
            conn = self._connect()
            described = conn.job(job_id).describe()
        except RemoteBackendError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise RemoteBackendError(self._error(f"GET /jobs/{job_id}", exc)) from exc
        if not isinstance(described, Mapping):
            described = {}
        return {
            "id": str(described.get("id") or job_id),
            "status": str(described.get("status") or "unknown"),
        }

    def job_logs(self, job_id: str) -> list[dict[str, str]]:
        try:
            conn = self._connect()
            logs = conn.job(job_id).logs()
        except Exception as exc:  # noqa: BLE001 - logs are best-effort provenance
            return [{"level": "warning", "message": self._error(f"GET /jobs/{job_id}/logs", exc)}]
        entries: list[dict[str, str]] = []
        for item in list(logs or [])[-200:]:
            if isinstance(item, Mapping):
                level = str(item.get("level") or "info")
                message = item.get("message") or ""
            else:
                level = str(getattr(item, "level", "info"))
                message = getattr(item, "message", item)
            entries.append({"level": self._clean(level), "message": self._clean(message)})
        return entries

    def download_results(self, job_id: str, target_dir: str | Path) -> dict[str, Any]:
        target = Path(target_dir)
        try:
            target.mkdir(parents=True, exist_ok=True)
            conn = self._connect()
            job = conn.job(job_id)
            paths = job.get_results().download_files(
                target=str(target), include_stac_metadata=True
            )
        except RemoteBackendError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise RemoteBackendError(
                self._error(f"GET /jobs/{job_id}/results download", exc)
            ) from exc
        metadata_path = None
        for name in ("job-results.json", "job_results.json"):
            candidate = target / name
            if candidate.is_file():
                metadata_path = str(candidate)
                break
        return {
            "downloaded": sorted(Path(p).name for p in paths),
            "metadata_path": metadata_path,
        }

    def close(self) -> None:
        self._conn = None


# ---------------------------------------------------------------------------
# Export validation (frozen grid, band contract, value ranges, dates, hashes)
# ---------------------------------------------------------------------------

STAC_METADATA_NAMES = ("job-results.json", "job_results.json")
_ISO_DATE_FIELD_RE = re.compile(r"^\s*(\d{4})-(\d{2})-(\d{2})")
_FILENAME_DATE_RE = re.compile(r"(?<!\d)(\d{4})[-_]?(\d{2})[-_]?(\d{2})(?!\d)")
_ALLOWED_SCL_CODES = frozenset(range(0, 12)) | {int(optical.SCL_NULL)}


def _parse_date_parts(year: str, month: str, day: str) -> str | None:
    try:
        return date(int(year), int(month), int(day)).isoformat()
    except ValueError:
        return None


def _dates_from_fields(mapping: Mapping[str, Any]) -> set[str]:
    found: set[str] = set()
    for key in ("datetime", "start_datetime", "end_datetime"):
        value = mapping.get(key)
        if isinstance(value, str):
            match = _ISO_DATE_FIELD_RE.match(value)
            if match:
                parsed = _parse_date_parts(match.group(1), match.group(2), match.group(3))
                if parsed:
                    found.add(parsed)
    nested = mapping.get("properties")
    if isinstance(nested, Mapping):
        found |= _dates_from_fields(nested)
    return found


def _filename_dates(name: str) -> set[str]:
    found: set[str] = set()
    for match in _FILENAME_DATE_RE.finditer(name):
        parsed = _parse_date_parts(match.group(1), match.group(2), match.group(3))
        if parsed:
            found.add(parsed)
    return found


def _iter_stac_assets(meta: Any) -> list[tuple[str, Mapping[str, Any]]]:
    entries: list[tuple[str, Mapping[str, Any]]] = []

    def add_mapping(assets: Any, fallback_props: Mapping[str, Any] | None = None) -> None:
        if isinstance(assets, Mapping):
            for key, value in assets.items():
                if isinstance(value, Mapping):
                    merged = dict(value)
                    if fallback_props:
                        for field in ("datetime", "start_datetime", "end_datetime"):
                            if field not in merged and field in fallback_props:
                                merged[field] = fallback_props[field]
                    entries.append((str(key), merged))
        elif isinstance(assets, list):
            for value in assets:
                if isinstance(value, Mapping):
                    key = value.get("key") or value.get("name") or value.get("href") or ""
                    entries.append((Path(str(key)).name, value))

    if not isinstance(meta, Mapping):
        return entries
    add_mapping(meta.get("assets"))
    features = meta.get("features")
    if isinstance(features, list):
        for feature in features:
            if not isinstance(feature, Mapping):
                continue
            props = feature.get("properties") if isinstance(feature.get("properties"), Mapping) else None
            add_mapping(feature.get("assets"), props)
    return entries


def _match_assets(meta: Any, filename: str) -> list[Mapping[str, Any]]:
    matched: list[Mapping[str, Any]] = []
    stem = Path(filename).stem
    for key, asset in _iter_stac_assets(meta):
        href = str(asset.get("href") or "")
        href_name = urllib.parse.unquote(href.rstrip("/").split("/")[-1]) if href else ""
        if key == filename or key == stem or href_name == filename or href.endswith("/" + filename):
            matched.append(asset)
    return matched


def _load_stac_metadata(export_dir: Path) -> tuple[dict[str, Any] | None, str | None]:
    for name in STAC_METADATA_NAMES:
        path = export_dir / name
        if path.is_file():
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ExportValidationError(
                    f"STAC metadata {path.name} in {export_dir} is not valid JSON: {exc}"
                ) from exc
            if not isinstance(payload, dict):
                raise ExportValidationError(
                    f"STAC metadata {path.name} in {export_dir} is not a JSON object."
                )
            return payload, name
    return None, None


def _dates_for_file(
    filename: str,
    stac_meta: Mapping[str, Any] | None,
    *,
    single_file: bool,
) -> tuple[set[str], str]:
    """Resolve acquisition date(s) for one export file.

    Order: matching STAC asset metadata, then (single-file exports only)
    top-level STAC properties, then an ISO date in the file name.
    """
    assets = _match_assets(stac_meta, filename)
    asset_dates: set[str] = set()
    for asset in assets:
        asset_dates |= _dates_from_fields(asset)
    if asset_dates:
        return asset_dates, "stac_asset_metadata"
    if single_file and isinstance(stac_meta, Mapping):
        top_dates = _dates_from_fields(stac_meta)
        if top_dates:
            return top_dates, "stac_item_properties"
    name_dates = _filename_dates(filename)
    if name_dates:
        return name_dates, "filename"
    return set(), "none"


def _asset_integrity_checks(
    stac_meta: Mapping[str, Any] | None, filename: str, path: Path, warnings: list[str]
) -> None:
    """Verify optional backend size/checksum metadata when provided."""
    if not stac_meta:
        return
    for asset in _match_assets(stac_meta, filename):
        size = asset.get("file:size")
        if size is not None:
            try:
                expected_size = int(size)
            except (TypeError, ValueError):
                warnings.append(f"{filename}: file:size metadata is not an integer; ignored")
                expected_size = None
            if expected_size is not None and path.stat().st_size != expected_size:
                raise ExportValidationError(
                    f"{filename}: STAC file:size {expected_size} != downloaded size "
                    f"{path.stat().st_size}."
                )
        checksum = asset.get("file:checksum") or asset.get("checksum")
        if isinstance(checksum, str) and checksum:
            value = checksum.strip()
            algorithm = None
            expected_hex = None
            if value.lower().startswith("sha256:"):
                algorithm, expected_hex = "sha256", value.split(":", 1)[1].strip().lower()
            elif value.lower().startswith("md5:"):
                algorithm, expected_hex = "md5", value.split(":", 1)[1].strip().lower()
            elif re.fullmatch(r"[0-9a-fA-F]{64}", value):
                algorithm, expected_hex = "sha256", value.lower()
            elif re.fullmatch(r"[0-9a-fA-F]{32}", value):
                algorithm, expected_hex = "md5", value.lower()
            if algorithm is None or expected_hex is None:
                warnings.append(f"{filename}: backend file:checksum format not supported; SHA-256 re-hashed locally")
                continue
            actual = hash_file(path, algorithm)
            if actual != expected_hex:
                raise ExportValidationError(
                    f"{filename}: backend {algorithm} checksum mismatch "
                    f"(expected {expected_hex}, got {actual})."
                )


def read_raster_meta(path: str | Path) -> dict[str, Any]:
    """Read header metadata of one GeoTIFF export."""
    try:
        with rasterio.open(path) as ds:
            return {
                "driver": str(ds.driver),
                "width": int(ds.width),
                "height": int(ds.height),
                "count": int(ds.count),
                "crs": ds.crs.to_string() if ds.crs is not None else None,
                "transform": [float(v) for v in tuple(ds.transform)[:6]],
                "dtypes": [str(d) for d in ds.dtypes],
                "descriptions": [str(d or "") for d in ds.descriptions],
                "nodata": None if ds.nodata is None else float(ds.nodata),
            }
    except ExportValidationError:
        raise
    except Exception as exc:  # noqa: BLE001 - decoder failures reject the export
        raise ExportValidationError(f"Cannot decode STAC/GeoTIFF export {Path(path).name}: {exc}") from exc


def read_raster_array(path: str | Path) -> np.ndarray:
    try:
        with rasterio.open(path) as ds:
            return ds.read()
    except Exception as exc:  # noqa: BLE001
        raise ExportValidationError(f"Cannot read raster export {Path(path).name}: {exc}") from exc


def _check_grid_meta(meta: Mapping[str, Any], *, label: str, count: int) -> None:
    problems: list[str] = []
    if meta["driver"] != "GTiff":
        problems.append(f"driver {meta['driver']} != GTiff")
    if (meta["height"], meta["width"]) != (GRID_HEIGHT, GRID_WIDTH):
        problems.append(
            f"shape {(meta['height'], meta['width'])} != frozen {(GRID_HEIGHT, GRID_WIDTH)}"
        )
    crs = (meta.get("crs") or "").upper()
    if crs != TARGET_CRS:
        problems.append(f"CRS {meta.get('crs')!r} != {TARGET_CRS}")
    transform = meta.get("transform") or []
    if len(transform) != 6 or any(
        abs(float(a) - float(b)) > 1e-6 for a, b in zip(transform, GRID_TRANSFORM)
    ):
        problems.append(f"transform {transform} != frozen {list(GRID_TRANSFORM)}")
    if int(meta["count"]) != int(count):
        problems.append(f"band count {meta['count']} != {count}")
    if problems:
        raise ExportValidationError(f"{label}: " + "; ".join(problems))


def _band_names_source(meta: Mapping[str, Any], expected: Sequence[str], label: str) -> str:
    descriptions = [str(d).strip() for d in meta.get("descriptions") or []]
    if all(not d for d in descriptions):
        return "band_order_assumption"
    if tuple(descriptions) != tuple(expected):
        raise ExportValidationError(
            f"{label}: band descriptions {descriptions} != expected {list(expected)}."
        )
    return "geotiff_band_descriptions"


def _is_float_dtype(dtype: str) -> bool:
    return str(dtype).lower().startswith("float")


def list_export_tifs(export_dir: Path) -> list[Path]:
    if not export_dir.is_dir():
        raise ExportValidationError(f"Export directory not found: {export_dir}")
    return sorted(
        path
        for path in export_dir.iterdir()
        if path.is_file() and path.suffix.lower() in (".tif", ".tiff")
    )


def _file_record(path: Path, meta: Mapping[str, Any], export_dir: Path) -> dict[str, Any]:
    return {
        "name": path.name,
        "relative_path": f"{export_dir.name}/{path.name}",
        "sha256": hash_file(path),
        "size_bytes": int(path.stat().st_size),
        "width": meta["width"],
        "height": meta["height"],
        "count": meta["count"],
        "crs": meta["crs"],
        "transform": meta["transform"],
        "dtypes": meta["dtypes"],
        "descriptions": meta["descriptions"],
        "nodata": meta["nodata"],
    }


def validate_s2_export(
    export_dir: str | Path,
    *,
    expected_date: str = S2_EXPECTED_DATE,
) -> dict[str, Any]:
    """Validate the S2 fallback export: one 8-band AOI-clipped GTiff."""
    directory = Path(export_dir)
    tifs = list_export_tifs(directory)
    if len(tifs) != 1:
        raise ExportValidationError(
            f"S2 export {directory}: expected exactly 1 GeoTIFF, found {len(tifs)} "
            f"({[p.name for p in tifs]})."
        )
    path = tifs[0]
    label = f"S2 export {path.name}"
    meta = read_raster_meta(path)
    _check_grid_meta(meta, label=label, count=S2_TOTAL_BANDS)
    band_source = _band_names_source(meta, S2_EXPORT_BANDS, label)
    dtypes = meta["dtypes"]
    for index in list(range(S2_REFLECTANCE_COUNT)) + [S2_TOTAL_BANDS - 1]:
        if not _is_float_dtype(dtypes[index]):
            raise ExportValidationError(
                f"{label}: band {index + 1} ({S2_EXPORT_BANDS[index]}) dtype {dtypes[index]} "
                "is not floating point reflectance/fraction."
            )
    if not _is_float_dtype(dtypes[6]) and not str(dtypes[6]).lower().startswith(("uint", "int")):
        raise ExportValidationError(
            f"{label}: SCL band dtype {dtypes[6]} is not numeric."
        )
    arrays = read_raster_array(path).astype(np.float64)
    if arrays.shape != (S2_TOTAL_BANDS, GRID_HEIGHT, GRID_WIDTH):
        raise ExportValidationError(f"{label}: unexpected array shape {arrays.shape}.")
    warnings: list[str] = []
    reflectance = arrays[:S2_REFLECTANCE_COUNT]
    scl_raw = arrays[6]
    fraction = arrays[7]
    if np.isinf(reflectance).any():
        raise ExportValidationError(f"{label}: reflectance contains +/-inf values.")
    if np.isinf(scl_raw).any() or np.isnan(scl_raw).any():
        raise ExportValidationError(f"{label}: SCL band contains NaN/inf values.")
    if not np.isfinite(fraction).all():
        raise ExportValidationError(f"{label}: valid_fraction contains NaN/inf values.")
    finite_reflectance = np.isfinite(reflectance)
    if int(finite_reflectance.sum()) == 0:
        raise ExportValidationError(f"{label}: reflectance has no finite values inside the AOI.")
    finite_values = reflectance[finite_reflectance]
    if float(finite_values.min()) < -0.5 or float(finite_values.max()) > 2.0:
        raise ExportValidationError(
            f"{label}: reflectance values [{finite_values.min():.4f}, {finite_values.max():.4f}] "
            "fall outside the accepted physical range [-0.5, 2.0] (scaling not applied?)."
        )
    if (
        float(finite_values.min()) < S2_REFLECTANCE_MIN
        or float(finite_values.max()) > S2_REFLECTANCE_MAX
    ):
        raise ExportValidationError(
            f"{label}: reflectance values [{finite_values.min():.4f}, {finite_values.max():.4f}] "
            f"fall outside the metadata-derived offset-corrected range "
            f"[{S2_REFLECTANCE_MIN}, {S2_REFLECTANCE_MAX}] for "
            f"(DN + {S2_BOA_ADD_OFFSET:g}) / {S2_BOA_QUANTIFICATION_VALUE:g} "
            "(wrong DN->reflectance conversion?)."
        )
    scl_rounded = np.rint(scl_raw)
    if float(np.max(np.abs(scl_raw - scl_rounded))) > 1e-3:
        raise ExportValidationError(f"{label}: SCL band is not integer-valued.")
    codes = sorted(int(v) for v in np.unique(scl_rounded))
    unexpected_codes = [code for code in codes if code not in _ALLOWED_SCL_CODES]
    if unexpected_codes:
        raise ExportValidationError(
            f"{label}: SCL band carries unexpected codes {unexpected_codes}."
        )
    if float(fraction.min()) < -1e-4 or float(fraction.max()) > 1.0 + 1e-4:
        raise ExportValidationError(
            f"{label}: valid_fraction values [{fraction.min():.6f}, {fraction.max():.6f}] "
            "fall outside [0, 1]."
        )
    stac_meta, stac_file = _load_stac_metadata(directory)
    dates, date_source = _dates_for_file(path.name, stac_meta, single_file=True)
    if dates != {expected_date}:
        raise ExportValidationError(
            f"{label}: acquisition date(s) {sorted(dates) or 'unresolved'} (source: {date_source}) "
            f"!= pinned {expected_date!r}."
        )
    _asset_integrity_checks(stac_meta, path.name, path, warnings)
    if stac_file is None:
        warnings.append("STAC job result metadata absent; date resolved from file name")
    if band_source == "band_order_assumption":
        warnings.append("GeoTIFF band descriptions absent; frozen merge order assumed")
    scl_u8 = np.where(scl_rounded >= 0, scl_rounded, 0).astype(np.uint8)
    rejected = np.isin(scl_u8, VALID_FRACTION_REJECTED_SCL)
    record = _file_record(path, meta, directory)
    record.update(
        {
            "acquisition_dates": [expected_date],
            "date_source": date_source,
            "band_names_source": band_source,
        }
    )
    return {
        "step": "s2_fallback",
        "valid": True,
        "validated_at_utc": _now(),
        "export_dir": str(directory),
        "files": [record],
        "dates": [expected_date],
        "band_names": list(S2_EXPORT_BANDS),
        "band_names_source": band_source,
        "stac_metadata_file": stac_file,
        "checks": {
            "count": True,
            "grid": True,
            "bands": True,
            "dtypes": True,
            "value_ranges": True,
            "dates": True,
            "sha256": True,
        },
        "stats": {
            "scl_codes": codes,
            "accepted_scl_fraction_of_grid": round(float((~rejected).mean()), 6),
            "dark_flag_fraction_of_grid": round(float((scl_u8 == optical.DARK_SCL).mean()), 6),
            "valid_fraction_min": round(float(np.clip(fraction, 0.0, 1.0).min()), 6),
            "valid_fraction_max": round(float(np.clip(fraction, 0.0, 1.0).max()), 6),
            "reflectance_finite_fraction_of_grid": round(float(finite_reflectance.mean()), 6),
            "reflectance_min": round(float(finite_values.min()), 6),
            "reflectance_max": round(float(finite_values.max()), 6),
            "reflectance_scaling": {
                "formula": "(DN + BOA_ADD_OFFSET) / BOA_QUANTIFICATION_VALUE",
                "boa_add_offset": S2_BOA_ADD_OFFSET,
                "boa_quantification_value": S2_BOA_QUANTIFICATION_VALUE,
                "processing_baseline": "05.00",
                "mtd_sha256": S2_MTD_SHA256,
            },
        },
        "warnings": warnings,
    }


def _validate_s1_file(
    path: Path,
    directory: Path,
    stac_meta: Mapping[str, Any] | None,
    warnings: list[str],
    *,
    single_file: bool,
) -> tuple[dict[str, Any], str, str, str]:
    """Run the frozen per-file S1 checks (grid, VV/VH, linear gamma nought, date, hash).

    Shared by :func:`validate_s1_export` (legacy 10-file reference validator) and
    :func:`validate_s1_single_export` (per-date validator) so both apply exactly
    the same checks; only the date-resolution mode differs (``single_file``).
    """
    label = f"S1 export {path.name}"
    meta = read_raster_meta(path)
    _check_grid_meta(meta, label=label, count=S1_TOTAL_BANDS)
    band_source = _band_names_source(meta, S1_EXPORT_BANDS, label)
    dtypes = meta["dtypes"]
    if not all(_is_float_dtype(dtype) for dtype in dtypes):
        raise ExportValidationError(
            f"{label}: dtypes {dtypes} must be floating-point linear gamma nought."
        )
    arrays = read_raster_array(path).astype(np.float64)
    if arrays.shape != (S1_TOTAL_BANDS, GRID_HEIGHT, GRID_WIDTH):
        raise ExportValidationError(f"{label}: unexpected array shape {arrays.shape}.")
    if np.isinf(arrays).any():
        raise ExportValidationError(f"{label}: gamma nought contains +/-inf values.")
    valid = np.isfinite(arrays) & (arrays > 0)
    if int(valid[0].sum()) == 0 or int(valid[1].sum()) == 0:
        raise ExportValidationError(
            f"{label}: gamma nought has no finite positive value in VV or VH."
        )
    dates, date_source = _dates_for_file(path.name, stac_meta, single_file=single_file)
    if len(dates) != 1:
        raise ExportValidationError(
            f"{label}: acquisition date is unresolved or ambiguous ({sorted(dates)}, "
            f"source: {date_source}); every S1 export needs exactly one pinned look date."
        )
    day = next(iter(dates))
    _asset_integrity_checks(stac_meta, path.name, path, warnings)
    record = _file_record(path, meta, directory)
    record.update(
        {
            "acquisition_date": day,
            "date_source": date_source,
            "band_names_source": band_source,
            "valid_pixels": {
                "vv": int(valid[0].sum()),
                "vh": int(valid[1].sum()),
                "both": int((valid[0] & valid[1]).sum()),
            },
            "valid_fraction_of_grid": {
                "vv": round(float(valid[0].mean()), 6),
                "vh": round(float(valid[1].mean()), 6),
                "both": round(float((valid[0] & valid[1]).mean()), 6),
            },
        }
    )
    return record, day, date_source, band_source


def validate_s1_export(
    export_dir: str | Path,
    *,
    expected_dates: Sequence[str] = S1_EXPECTED_DATES,
) -> dict[str, Any]:
    """Validate the legacy 10-date S1 stack export: one 2-band GTiff per pinned look."""
    directory = Path(export_dir)
    tifs = list_export_tifs(directory)
    expected_list = sorted(str(d) for d in expected_dates)
    if len(tifs) != len(expected_list):
        raise ExportValidationError(
            f"S1 export {directory}: expected {len(expected_list)} GeoTIFFs (one per "
            f"pinned look), found {len(tifs)} ({[p.name for p in tifs]})."
        )
    stac_meta, stac_file = _load_stac_metadata(directory)
    warnings: list[str] = []
    by_date: dict[str, dict[str, Any]] = {}
    for path in tifs:
        record, day, _date_source, _band_source = _validate_s1_file(
            path, directory, stac_meta, warnings, single_file=False
        )
        if day in by_date:
            raise ExportValidationError(
                f"S1 export {path.name}: duplicate export for acquisition date {day} "
                f"(also {by_date[day]['name']})."
            )
        by_date[day] = record
    found = sorted(by_date)
    if found != expected_list:
        missing = sorted(set(expected_list) - set(found))
        unexpected = sorted(set(found) - set(expected_list))
        raise ExportValidationError(
            f"S1 export {directory}: acquisition dates disagree with the pinned looks; "
            f"missing={missing}, unexpected={unexpected}. Silent date substitution is refused."
        )
    files = [by_date[day] for day in expected_list]
    if stac_file is None:
        warnings.append("STAC job result metadata absent; dates resolved from file names")
    if any(rec["band_names_source"] == "band_order_assumption" for rec in files):
        warnings.append("GeoTIFF band descriptions absent; VV/VH load order assumed")
    return {
        "step": "s1_stack",
        "valid": True,
        "validated_at_utc": _now(),
        "export_dir": str(directory),
        "files": files,
        "dates": expected_list,
        "band_names": list(S1_EXPORT_BANDS),
        "band_names_source": (
            "geotiff_band_descriptions"
            if all(rec["band_names_source"] == "geotiff_band_descriptions" for rec in files)
            else "band_order_assumption"
        ),
        "stac_metadata_file": stac_file,
        "checks": {
            "count": True,
            "grid": True,
            "bands": True,
            "dtypes": True,
            "value_ranges": True,
            "dates": True,
            "sha256": True,
        },
        "stats": {
            "looks": len(files),
            "dates": expected_list,
            "distinct_half_month_bins": len(
                {stack.half_month_bin(date.fromisoformat(day)) for day in expected_list}
            ),
        },
        "warnings": warnings,
    }


def validate_s1_single_export(
    export_dir: str | Path,
    expected_date: str,
) -> dict[str, Any]:
    """Validate ONE per-date S1 export: exactly one VV/VH GTiff for ``expected_date``.

    Reuses every per-file check of :func:`validate_s1_export` (frozen EPSG:6933
    437x575 grid, transform, VV/VH band contract, float dtypes, no inf, finite
    positive VV and VH, STAC asset size/checksum, date resolution) and refuses
    any missing, extra or substituted date.
    """
    if expected_date not in S1_EXPECTED_DATES:
        raise ExportValidationError(
            f"{expected_date!r} is not one of the ten pinned Sentinel-1 dates."
        )
    directory = Path(export_dir)
    tifs = list_export_tifs(directory)
    if len(tifs) != 1:
        raise ExportValidationError(
            f"S1 single-date export {directory}: expected exactly 1 GeoTIFF for "
            f"{expected_date}, found {len(tifs)} ({[p.name for p in tifs]})."
        )
    path = tifs[0]
    stac_meta, stac_file = _load_stac_metadata(directory)
    warnings: list[str] = []
    record, day, date_source, band_source = _validate_s1_file(
        path, directory, stac_meta, warnings, single_file=True
    )
    if day != expected_date:
        raise ExportValidationError(
            f"S1 export {path.name}: acquisition date {day} (source: {date_source}) "
            f"!= pinned {expected_date!r}. Silent date substitution is refused."
        )
    if stac_file is None:
        warnings.append("STAC job result metadata absent; date resolved from file name")
    if band_source == "band_order_assumption":
        warnings.append("GeoTIFF band descriptions absent; VV/VH load order assumed")
    step_id = s1_step_id(expected_date)
    return {
        "step": step_id,
        "kind": "s1_single_date_export",
        "acquisition_date": expected_date,
        "valid": True,
        "validated_at_utc": _now(),
        "export_dir": str(directory),
        "files": [record],
        "dates": [expected_date],
        "band_names": list(S1_EXPORT_BANDS),
        "band_names_source": band_source,
        "stac_metadata_file": stac_file,
        "checks": {
            "count": True,
            "grid": True,
            "bands": True,
            "dtypes": True,
            "value_ranges": True,
            "dates": True,
            "sha256": True,
        },
        "stats": {
            "looks": 1,
            "dates": [expected_date],
            "distinct_half_month_bins": 1,
        },
        "warnings": warnings,
    }


def validate_export_dir(step_id: str, export_dir: str | Path) -> dict[str, Any]:
    if step_id == "s2_fallback":
        return validate_s2_export(export_dir)
    if step_id == LEGACY_S1_STEP_ID:
        # Legacy 10-date reference validator, kept for audit/regression only.
        return validate_s1_export(export_dir)
    if step_id in S1_DAY_BY_STEP_ID:
        return validate_s1_single_export(export_dir, S1_DAY_BY_STEP_ID[step_id])
    raise ExportValidationError(f"Unknown remote step id {step_id!r}.")


def rehash_accepted_exports(export_dir: str | Path, validation: Mapping[str, Any]) -> None:
    """Re-hash accepted export files against the recorded validation digests."""
    directory = Path(export_dir)
    recorded = {str(item["name"]): item for item in validation.get("files") or []}
    if not recorded:
        raise ExportValidationError(f"Validation record for {directory} lists no files.")
    tifs = {path.name for path in list_export_tifs(directory)}
    if tifs != set(recorded):
        raise ExportValidationError(
            f"Export directory {directory} files {sorted(tifs)} differ from the accepted "
            f"set {sorted(recorded)}."
        )
    for name, item in recorded.items():
        path = directory / name
        actual = hash_file(path)
        if actual != item.get("sha256"):
            raise ExportValidationError(
                f"{directory.name}/{name}: SHA-256 {actual} disagrees with the accepted "
                f"digest {item.get('sha256')}; refusing to use modified exports."
            )
        if int(path.stat().st_size) != int(item.get("size_bytes", -1)):
            raise ExportValidationError(
                f"{directory.name}/{name}: size changed since validation."
            )


# ---------------------------------------------------------------------------
# Preflight (offline gates + optional read-only remote gates)
# ---------------------------------------------------------------------------


def _gate(
    gates: list[dict[str, Any]],
    gate_id: str,
    category: str,
    passed: bool,
    detail: Any = None,
) -> None:
    gates.append(
        {
            "id": gate_id,
            "category": category,
            "passed": bool(passed),
            "detail": detail if detail is not None else "",
        }
    )


def verify_dry_outputs_unchanged(root: str | Path = ".") -> dict[str, Any]:
    """Re-hash every dry stack output recorded in the Task 22 manifest."""
    root_path = Path(root)
    manifest_path = root_path / DRY_STACK_MANIFEST_REL
    if not manifest_path.is_file():
        return {
            "passed": False,
            "manifest": DRY_STACK_MANIFEST_REL,
            "outputs_checked": 0,
            "outputs_matching": 0,
            "mismatches": [{"path": DRY_STACK_MANIFEST_REL, "reason": "manifest_missing"}],
        }
    try:
        doc = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {
            "passed": False,
            "manifest": DRY_STACK_MANIFEST_REL,
            "outputs_checked": 0,
            "outputs_matching": 0,
            "mismatches": [{"path": DRY_STACK_MANIFEST_REL, "reason": f"invalid_json: {exc}"}],
        }
    outputs = doc.get("outputs") or []
    mismatches: list[dict[str, Any]] = []
    matching = 0
    for rec in outputs:
        rel = str(rec.get("path") or rec.get("name") or "").replace("\\", "/")
        path = root_path / rel
        if not rel or not path.is_file():
            mismatches.append({"path": rel, "reason": "missing"})
            continue
        actual = hash_file(path)
        if actual != rec.get("sha256"):
            mismatches.append(
                {
                    "path": rel,
                    "reason": "sha256_mismatch",
                    "expected": rec.get("sha256"),
                    "actual": actual,
                }
            )
        else:
            matching += 1
    return {
        "passed": bool(outputs) and not mismatches,
        "manifest": DRY_STACK_MANIFEST_REL,
        "manifest_sha256": hash_file(manifest_path),
        "outputs_checked": len(outputs),
        "outputs_matching": matching,
        "mismatches": mismatches,
    }


def graph_audit(graphs: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Structural audit of the active graphs (and legacy S1 reference if supplied).

    Accepts the eleven active graphs (``s2_fallback`` + ten per-date
    ``s1_<yyyymmdd>``) and/or the legacy 10-date ``s1_stack`` reference graph.
    Every S1 variant runs the same frozen checks; per-date graphs additionally
    verify the single-day ``[day, day+1)`` temporal window and one load node.
    """
    report: dict[str, Any] = {}
    known = ("s2_fallback", LEGACY_S1_STEP_ID, *S1_DATE_STEP_IDS)
    unknown = sorted(set(graphs) - set(known))
    if unknown:
        raise GraphValidationError(f"graph_audit received unknown step ids: {unknown}")
    for step_id in (sid for sid in known if sid in graphs):
        graph = graphs[step_id]
        is_s2 = step_id == "s2_fallback"
        if is_s2:
            expected_collection = OPENEO_S2_COLLECTION
            expected_props = S2_PROPERTIES
            expected_bands = set(S2_EXPORT_BANDS)
            expected_temporal = list(S2_TEMPORAL_EXTENT)
        else:
            expected_collection = OPENEO_S1_COLLECTION
            expected_props = S1_PROPERTIES
            expected_bands = set(S1_EXPORT_BANDS)
            expected_temporal = (
                list(S1_TEMPORAL_EXTENT)
                if step_id == LEGACY_S1_STEP_ID
                else s1_date_temporal_extent(S1_DAY_BY_STEP_ID[step_id])
            )
        checks: dict[str, bool] = {}
        loads = [node for node in graph.values() if node.get("process_id") == "load_collection"]
        checks["load_collection_present"] = bool(loads)
        checks["load_collections_pinned"] = bool(loads) and all(
            node["arguments"].get("id") == expected_collection for node in loads
        )
        checks["load_properties_pinned"] = bool(loads) and all(
            node["arguments"].get("properties") == _properties_graph(expected_props)
            for node in loads
        )
        # Both remote graphs request the frozen EPSG:6933 target extent at
        # load time (S2 since Task 29, S1 since Task 31).  The frozen extent in
        # the target CRS reprojects to itself, so the backend layout anchor is
        # exactly the frozen north-west corner (799360, 779980); the WGS84 AOI
        # extent must never be used as a load anchor (Task 28/30 failures).
        checks["load_spatial_pinned"] = bool(loads) and all(
            node["arguments"].get("spatial_extent") == _grid_extent_6933()
            for node in loads
        )
        checks["load_temporal_pinned"] = bool(loads) and all(
            node["arguments"].get("temporal_extent") == expected_temporal
            for node in loads
        )
        loaded_bands = {
            str(band) for node in loads for band in node["arguments"].get("bands") or []
        }
        expected_loaded = expected_bands - ({"valid_fraction"} if is_s2 else set())
        checks["load_bands_pinned"] = loaded_bands == expected_loaded
        resamples = [
            node for node in graph.values() if node.get("process_id") == "resample_spatial"
        ]
        checks["resample_frozen_grid"] = bool(resamples) and all(
            node["arguments"].get("projection") == TARGET_EPSG
            and node["arguments"].get("resolution") == RESOLUTION_M
            and node["arguments"].get("align") == "upper-left"
            and node["arguments"].get("method") in ("average", "near", "bilinear")
            for node in resamples
        )
        if is_s2:
            methods = {node["arguments"].get("method") for node in resamples}
            checks["s2_resample_methods"] = methods == {"average", "near"}
            merges = [node for node in graph.values() if node.get("process_id") == "merge_cubes"]
            checks["s2_merge_chain"] = len(merges) == 3
            renames = [
                node for node in graph.values() if node.get("process_id") == "rename_labels"
            ]
            checks["s2_valid_fraction_label"] = len(renames) == 1 and renames[0][
                "arguments"
            ].get("target") == ["valid_fraction"]
            applies = [node for node in graph.values() if node.get("process_id") == "apply"]
            # apply() is used for exactly two per-pixel callbacks: the
            # accepted-SCL validity mask over the SCL load, and the
            # reflectance scaling over the merged six-band reflectance cube.
            validity_applies = [
                node
                for node in applies
                if node["arguments"].get("data") == _from("load_s2_scl_validity")
            ]
            scaling_applies = [
                node
                for node in applies
                if node["arguments"].get("data") == _from("merge_reflectance")
            ]
            checks["s2_valid_fraction_apply"] = (
                len(applies) == 2 and len(validity_applies) == 1
            )
            valid_inner = (
                validity_applies[0]["arguments"].get("process", {}).get("process_graph", {})
                if validity_applies
                else {}
            )
            checks["s2_validity_mask_categorical"] = (
                {node.get("process_id") for node in valid_inner.values()}
                <= {"eq", "or", "not", "and", "is_valid", "if"}
                and sum(1 for node in valid_inner.values() if node.get("process_id") == "eq")
                == len(VALID_FRACTION_REJECTED_SCL)
                and valid_inner.get("if1", {}).get("arguments", {}).get("accept") == 1.0
                and valid_inner.get("if1", {}).get("arguments", {}).get("reject") == 0.0
            )
            # Metadata-derived DN -> reflectance scaling: exactly one apply()
            # over the merged reflectance cube whose callback is the literal
            # MTD formula add(x, BOA_ADD_OFFSET) -> divide(offset, BOA_QUANTIFICATION_VALUE),
            # feeding merge_with_scl cube1; no top-level arithmetic node exists
            # (the CDSE dry-run validator rejects cube-level add/divide with
            # "Datatype unknown"), so SCL / valid_fraction cannot be scaled.
            merge_with_scl = graph.get("merge_with_scl", {})
            scaling_inner = (
                scaling_applies[0]["arguments"].get("process", {}).get("process_graph", {})
                if scaling_applies
                else {}
            )
            scaling_adds = [
                node for node in scaling_inner.values() if node.get("process_id") == "add"
            ]
            scaling_divides = [
                node for node in scaling_inner.values() if node.get("process_id") == "divide"
            ]
            top_level_arithmetic = [
                node
                for node in graph.values()
                if node.get("process_id") in ("add", "subtract", "multiply", "divide")
            ]
            checks["s2_reflectance_scaling"] = (
                len(scaling_applies) == 1
                and len(scaling_inner) == 2
                and len(scaling_adds) == 1
                and len(scaling_divides) == 1
                and scaling_adds[0]["arguments"].get("x") == {"from_parameter": "x"}
                and scaling_adds[0]["arguments"].get("y") == S2_BOA_ADD_OFFSET
                and scaling_divides[0]["arguments"].get("x") == _from("offset1")
                and scaling_divides[0]["arguments"].get("y") == S2_BOA_QUANTIFICATION_VALUE
                and scaling_divides[0].get("result") is True
                and not top_level_arithmetic
                and merge_with_scl.get("arguments", {}).get("cube1")
                == _from("s2_reflectance_scaled")
            )
            # Categorical/fraction contract: SCL keeps its nearest-neighbour
            # clip and joins the merge unscaled; valid_fraction keeps its
            # averaged clip and the single apply() callback.
            checks["s2_scl_unscaled"] = (
                merge_with_scl.get("arguments", {}).get("cube2")
                == _from("s2_scl_near_clipped")
            )
        else:
            methods = {node["arguments"].get("method") for node in resamples}
            checks["s1_resample_bilinear"] = methods == {"bilinear"}
            sar = [
                node for node in graph.values() if node.get("process_id") == "sar_backscatter"
            ]
            checks["s1_sar_backscatter_pinned"] = len(sar) == 1 and all(
                sar[0]["arguments"].get("coefficient") == "gamma0-terrain"
                and sar[0]["arguments"].get("elevation_model") == "COPERNICUS_30"
                and sar[0]["arguments"].get("noise_removal") is True
                for _ in (0,)
            )
            # Task 31: the single S1 load requests the frozen EPSG:6933
            # extent - never the WGS84 AOI extent - so the backend layout
            # anchor is exactly the frozen origin and the Task 30 shifted
            # transform (799365.3857125767, 779974.5040824267) cannot recur.
            s1_load = graph.get("load_s1_grd", {})
            checks["s1_load_frozen_extent_6933"] = (
                s1_load.get("process_id") == "load_collection"
                and s1_load.get("arguments", {}).get("spatial_extent")
                == _grid_extent_6933()
                and s1_load.get("arguments", {}).get("spatial_extent")
                != _spatial_extent_wgs84()
            )
            checks["s1_one_load_node"] = len(loads) == 1
            if step_id == LEGACY_S1_STEP_ID:
                checks["s1_legacy_full_window"] = (
                    s1_load.get("arguments", {}).get("temporal_extent")
                    == list(S1_TEMPORAL_EXTENT)
                )
            else:
                day = S1_DAY_BY_STEP_ID[step_id]
                checks["s1_single_date_window"] = (
                    s1_load.get("arguments", {}).get("temporal_extent")
                    == s1_date_temporal_extent(day)
                )
        clips = [node for node in graph.values() if node.get("process_id") == "filter_bbox"]
        checks["clip_frozen_extent"] = bool(clips) and all(
            node["arguments"].get("extent") == _grid_extent_6933() for node in clips
        )
        results = _graph_result_nodes(graph)
        checks["single_save_result"] = (
            len(results) == 1 and graph[results[0]].get("process_id") == "save_result"
        )
        checks["save_format_gtiff"] = checks["single_save_result"] and (
            graph[results[0]]["arguments"].get("format") == "GTiff"
        )
        unknown = sorted(set(graph_process_ids(graph)) - set(GRAPH_PROCESS_IDS))
        checks["process_ids_known"] = not unknown
        report[step_id] = {
            "passed": all(checks.values()),
            "graph_sha256": canonical_graph_sha256(graph),
            "node_count": len(graph),
            "result_nodes": results,
            "process_ids": graph_process_ids(graph),
            "unknown_process_ids": unknown,
            "temporal_extent": expected_temporal,
            "acquisition_date": (
                None
                if is_s2 or step_id == LEGACY_S1_STEP_ID
                else S1_DAY_BY_STEP_ID[step_id]
            ),
            "checks": checks,
        }
    return report


def run_preflight(
    root: str | Path = ".",
    *,
    remote: bool = False,
    adapter: RemoteAdapter | None = None,
    specs: Sequence[Mapping[str, Any]] | None = None,
    write: bool = False,
    write_path: str | Path | None = None,
    log: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Run offline gates and, optionally, read-only remote preflight.

    Remote preflight performs only GET requests and the non-submitting
    ``POST /validation``; it never creates or starts a job.
    """
    root_path = Path(root)
    gates: list[dict[str, Any]] = []
    pins: list[dict[str, Any]] = []
    graphs: dict[str, Any] = {}
    grid = None

    # 1. Pinned products vs Task 25 register
    try:
        pins = load_pinned_products(root_path, specs=specs)
        _gate(
            gates,
            "register_pins",
            "offline",
            True,
            {
                "products": len(pins),
                "s1_looks": sum(1 for p in pins if p["sensor"] == "S1"),
                "s2_scenes": sum(1 for p in pins if p["sensor"] == "S2"),
                "register": REGISTER_REL,
                "substitution_refused": True,
            },
        )
    except (ProductMismatchError, manual_ingest.IngestError) as exc:
        _gate(gates, "register_pins", "offline", False, sanitize_text(exc))

    # 2. Frozen window, AOI and grid
    try:
        grid, mask = frozen_geometry()
        all_dates = list(S1_EXPECTED_DATES) + [S2_EXPECTED_DATE]
        inside = all(WINDOW_START <= date.fromisoformat(day) < WINDOW_END_EXCLUSIVE for day in all_dates)
        s1_bins = sorted({stack.half_month_bin(date.fromisoformat(day)) for day in S1_EXPECTED_DATES})
        _gate(
            gates,
            "frozen_grid_and_window",
            "offline",
            bool(inside) and len(s1_bins) == 8,
            {
                "grid": grid.as_dict(),
                "aoi_pixels": int(mask.sum()),
                "window": [WINDOW_START.isoformat(), WINDOW_END_INCLUSIVE.isoformat()],
                "all_pinned_dates_in_window": bool(inside),
                "s1_distinct_bins": len(s1_bins),
                "s2_expected_bins": 1,
            },
        )
    except (OpenEOWetWorkflowError, ValueError) as exc:
        _gate(gates, "frozen_grid_and_window", "offline", False, sanitize_text(exc))

    # 3. Graphs and canonical hashes
    try:
        graphs = build_graphs()
        audit = graph_audit(graphs)
        passed = all(entry["passed"] for entry in audit.values())
        _gate(
            gates,
            "process_graphs",
            "offline",
            passed,
            {
                step_id: {
                    "passed": entry["passed"],
                    "graph_sha256": entry["graph_sha256"],
                    "node_count": entry["node_count"],
                    "failed_checks": [k for k, v in entry["checks"].items() if not v],
                }
                for step_id, entry in audit.items()
            },
        )
    except OpenEOWetWorkflowError as exc:
        _gate(gates, "process_graphs", "offline", False, sanitize_text(exc))

    # 3b. Legacy single 10-date S1 graph: frozen hash, never submitted, and its
    #     historical state record (if present) preserved read-only.
    try:
        legacy_audit = graph_audit({LEGACY_S1_STEP_ID: build_s1_graph()})[LEGACY_S1_STEP_ID]
        legacy_hash_ok = legacy_audit["graph_sha256"] == LEGACY_S1_GRAPH_SHA256
        try:
            legacy_summary = legacy_s1_stack_summary(load_state(root_path))
            legacy_state_error = None
        except StateError as exc:
            legacy_summary = None
            legacy_state_error = sanitize_text(exc)
        _gate(
            gates,
            "legacy_s1_reference",
            "offline",
            bool(legacy_audit["passed"] and legacy_hash_ok),
            {
                "step_id": LEGACY_S1_STEP_ID,
                "submitted": False,
                "role": "legacy_10_date_reference_not_submitted",
                "graph_sha256": legacy_audit["graph_sha256"],
                "expected_graph_sha256": LEGACY_S1_GRAPH_SHA256,
                "graph_hash_matches": legacy_hash_ok,
                "graph_audit_passed": legacy_audit["passed"],
                "failed_checks": [k for k, v in legacy_audit["checks"].items() if not v],
                "state_record": legacy_summary,
                "state_read_error": legacy_state_error,
            },
        )
    except OpenEOWetWorkflowError as exc:
        _gate(gates, "legacy_s1_reference", "offline", False, sanitize_text(exc))

    # 4. Existing dry-season outputs unchanged (Task 22 manifest)
    dry = verify_dry_outputs_unchanged(root_path)
    _gate(
        gates,
        "dry_outputs_unchanged",
        "offline",
        dry["passed"],
        {
            "manifest": dry["manifest"],
            "outputs_checked": dry["outputs_checked"],
            "outputs_matching": dry["outputs_matching"],
            "mismatches": dry["mismatches"][:5],
        },
    )

    # 5. Credential variable names present (values are never read or returned)
    try:
        env_path = root_path / ".env"
        presence = auth.presence_report([env_path], names=auth.SENSITIVE_NAMES)
        configured = sorted(name for name, present in presence.items() if present)
        _gate(
            gates,
            "credentials_configured_names_only",
            "offline",
            bool(configured),
            {
                "env_file_present": env_path.is_file(),
                "configured_variable_names": configured,
                "values_read_or_returned": False,
            },
        )
    except OSError as exc:
        _gate(gates, "credentials_configured_names_only", "offline", False, sanitize_text(exc))

    # 6. Ignore rules: .env and data/ ignored, outputs/ tracked
    try:
        gitignore = (root_path / ".gitignore").read_text(encoding="utf-8").splitlines()
        entries = {line.strip() for line in gitignore if line.strip() and not line.strip().startswith("#")}
        passed = ".env" in entries and "data/" in entries and "outputs/" not in entries
        _gate(
            gates,
            "gitignore_rules",
            "offline",
            passed,
            {"env_ignored": ".env" in entries, "data_ignored": "data/" in entries, "outputs_not_ignored": "outputs/" not in entries},
        )
    except OSError as exc:
        _gate(gates, "gitignore_rules", "offline", False, sanitize_text(exc))

    # 7. Storage guards and lock state
    try:
        ledger = AggregateLedger(root_path / LEDGER_REL)
        lock_path = root_path / LOCK_REL
        state = load_state(root_path)
        # Presence of a lock or of a saved active job is normal during a live run
        # or before a resume; those rules are enforced by --run, not by this
        # read-only preflight, so the gate only checks storage availability and
        # that the state file is readable, and reports the flags for the record.
        passed = ledger.available_bytes > 0
        _gate(
            gates,
            "storage_and_lock",
            "offline",
            passed,
            {
                "aggregate_used_bytes": ledger.used_bytes,
                "aggregate_limit_bytes": ledger.limit_bytes,
                "aggregate_available_bytes": ledger.available_bytes,
                "single_job_lock_present": lock_path.exists(),
                "state_active_job": state.get("active_job"),
                "processed_dir_bytes": directory_bytes(root_path / PROCESSED_REL),
            },
        )
    except OpenEOWetWorkflowError as exc:
        _gate(gates, "storage_and_lock", "offline", False, sanitize_text(exc))

    # 8. Approval self-test: --run refusal path raises before any remote call
    try:
        _require_remote_approval(False)
        _gate(gates, "approval_gate_self_test", "offline", False, "refusal path did not raise")
    except RemoteApprovalRequired:
        _gate(
            gates,
            "approval_gate_self_test",
            "offline",
            True,
            {
                "refuses_without_approve_remote": True,
                "operations_requiring_approval": [dict(op) for op in BILLABLE_OPERATIONS],
                "remote_calls_made_during_refusal": 0,
            },
        )
    except Exception as exc:  # noqa: BLE001
        _gate(gates, "approval_gate_self_test", "offline", False, sanitize_text(exc))

    # 9. Persistent state readable
    try:
        state = load_state(root_path)
        _gate(
            gates,
            "state_readable",
            "offline",
            True,
            {
                "state_file": STATE_REL,
                "state_exists": state_path(root_path).is_file(),
                "active_job": state.get("active_job"),
                "state_schema_version": state.get("schema_version"),
                "migrated_from_schema_version": state.get("migrated_from_schema_version"),
                "legacy_s1_stack": legacy_s1_stack_summary(state),
            },
        )
    except StateError as exc:
        _gate(gates, "state_readable", "offline", False, sanitize_text(exc))

    remote_detail: dict[str, Any] = {
        "performed": False,
        "jobs_created": 0,
        "submission_performed": False,
        "post_validation_calls": 0,
        "active_graphs_validated": [],
        "legacy_s1_graph_submitted": False,
    }
    if remote:
        remote_detail["performed"] = True
        adapter_obj = adapter
        owned = False
        if adapter_obj is None:
            adapter_obj = OpenEOClientAdapter(root_path)
            owned = True
        try:
            account_ok = False
            try:
                account = adapter_obj.preflight_account()
                account_ok = bool(account.get("authenticated"))
                _gate(
                    gates,
                    "remote_account",
                    "remote",
                    account_ok,
                    {"authenticated": account_ok, "account_field_names": account.get("account_field_names", [])},
                )
            except Exception as exc:  # noqa: BLE001
                _gate(gates, "remote_account", "remote", False, sanitize_text(exc))
            remote_detail["account_ok"] = account_ok
            if not account_ok:
                for gate_id in (
                    "remote_single_active_job",
                    "remote_collections",
                    "remote_processes",
                    "remote_file_formats",
                    "remote_graph_validation",
                    "remote_stac_items",
                ):
                    _gate(gates, gate_id, "remote", False, "skipped: remote account check failed")
            else:
                # GET /jobs: read-only single-active-job check
                try:
                    jobs = adapter_obj.list_jobs()
                    active = [
                        {"id": str(j.get("id")), "status": str(j.get("status"))}
                        for j in jobs
                        if str(j.get("status")) in ACTIVE_JOB_STATUSES
                    ]
                    _gate(
                        gates,
                        "remote_single_active_job",
                        "remote",
                        not active,
                        {
                            "total_jobs": len(jobs),
                            "active_jobs": active,
                            "jobs_created_by_preflight": 0,
                            "rule": "one active remote job at a time",
                        },
                    )
                except Exception as exc:  # noqa: BLE001
                    _gate(gates, "remote_single_active_job", "remote", False, sanitize_text(exc))

                # GET collections: required bands and coverage
                try:
                    required_bands = {
                        OPENEO_S2_COLLECTION: (S2_EXPORT_BANDS[:-1]),
                        OPENEO_S1_COLLECTION: S1_EXPORT_BANDS,
                    }
                    collection_report: dict[str, Any] = {}
                    passed = True
                    for collection_id, bands in required_bands.items():
                        info = adapter_obj.describe_collection(collection_id)
                        present = set(info.get("bands") or [])
                        missing = [band for band in bands if band not in present]
                        collection_report[collection_id] = {
                            "bands_present": len(present),
                            "missing_bands": missing,
                            "has_raster_bands_summary": bool(info.get("has_raster_bands_summary")),
                            "temporal_extent_present": info.get("temporal_extent") is not None,
                        }
                        if missing or not info.get("bands"):
                            passed = False
                    _gate(gates, "remote_collections", "remote", passed, collection_report)
                except Exception as exc:  # noqa: BLE001
                    _gate(gates, "remote_collections", "remote", False, sanitize_text(exc))

                # GET processes
                try:
                    process_ids = set(adapter_obj.list_process_ids())
                    missing_processes = [pid for pid in GRAPH_PROCESS_IDS if pid not in process_ids]
                    _gate(
                        gates,
                        "remote_processes",
                        "remote",
                        not missing_processes and bool(process_ids),
                        {"process_count": len(process_ids), "required": list(GRAPH_PROCESS_IDS), "missing": missing_processes},
                    )
                except Exception as exc:  # noqa: BLE001
                    _gate(gates, "remote_processes", "remote", False, sanitize_text(exc))

                # GET file formats
                try:
                    formats = adapter_obj.file_formats()
                    _gate(
                        gates,
                        "remote_file_formats",
                        "remote",
                        bool(formats.get("gtiff_supported")),
                        {"gtiff_supported": bool(formats.get("gtiff_supported")), "output_formats": formats.get("output_formats", [])[:20]},
                    )
                except Exception as exc:  # noqa: BLE001
                    _gate(gates, "remote_file_formats", "remote", False, sanitize_text(exc))

                # POST /validation (non-submitting, creates no job) for the eleven
                # active graphs: s2_fallback + the ten per-date S1 graphs.  The
                # legacy 10-date s1_stack graph is never validated or submitted.
                try:
                    validation_report: dict[str, Any] = {}
                    passed = bool(graphs)
                    for step_id in REMOTE_STEP_IDS:
                        errors = adapter_obj.validate_graph(graphs[step_id])
                        remote_detail["post_validation_calls"] += 1
                        remote_detail["active_graphs_validated"].append(step_id)
                        validation_report[step_id] = {"errors": errors[:5], "valid": not errors}
                        if errors:
                            passed = False
                    _gate(
                        gates,
                        "remote_graph_validation",
                        "remote",
                        passed,
                        {
                            "submitting": False,
                            "creates_job": False,
                            "graphs_validated": len(validation_report),
                            "expected_graphs": list(REMOTE_STEP_IDS),
                            "legacy_s1_graph_submitted": False,
                            "graphs": validation_report,
                        },
                    )
                except Exception as exc:  # noqa: BLE001
                    _gate(gates, "remote_graph_validation", "remote", False, sanitize_text(exc))

                # GET STAC items (identity, dates, orbit, tile, bands, coverage)
                try:
                    stac_report: list[dict[str, Any]] = []
                    for pin in pins:
                        try:
                            item = adapter_obj.fetch_stac_item(pin["stac_collection"], pin["item_id"])
                            result = verify_stac_item(pin, item)
                            stac_report.append(
                                {
                                    "label": pin["label"],
                                    "item_id": pin["item_id"],
                                    "passed": result["passed"],
                                    "failed": result.get("failed", []),
                                    "asset_count": result.get("asset_count", 0),
                                }
                            )
                        except Exception as exc:  # noqa: BLE001
                            stac_report.append(
                                {
                                    "label": pin["label"],
                                    "item_id": pin["item_id"],
                                    "passed": False,
                                    "failed": ["fetch_failed", sanitize_text(exc)],
                                    "asset_count": 0,
                                }
                            )
                    passed = bool(pins) and all(entry["passed"] for entry in stac_report)
                    _gate(
                        gates,
                        "remote_stac_items",
                        "remote",
                        passed,
                        {
                            "verified": sum(1 for entry in stac_report if entry["passed"]),
                            "total": len(stac_report),
                            "items": stac_report,
                        },
                    )
                except Exception as exc:  # noqa: BLE001
                    _gate(gates, "remote_stac_items", "remote", False, sanitize_text(exc))
            remote_detail["jobs_created"] = 0
            remote_detail["submission_performed"] = False
        finally:
            if owned:
                try:
                    adapter_obj.close()
                except Exception:  # noqa: BLE001
                    pass

    offline_gates = [g for g in gates if g["category"] == "offline"]
    remote_gates = [g for g in gates if g["category"] == "remote"]
    all_offline = all(g["passed"] for g in offline_gates)
    all_remote = all(g["passed"] for g in remote_gates) if remote else None
    all_passed = bool(all_offline and (all_remote is not False))
    failed = [g["id"] for g in gates if not g["passed"]]
    report = {
        "schema_version": SCHEMA_VERSION,
        "task": TASK,
        "cell_id": CELL_ID,
        "generated_at_utc": _now(),
        "mode": "offline+remote_readonly" if remote else "offline",
        "all_offline_gates_passed": bool(all_offline),
        "all_remote_gates_passed": all_remote,
        "all_passed": all_passed,
        "gates_total": len(gates),
        "gates_passed": sum(1 for g in gates if g["passed"]),
        "failed_gates": failed,
        "remote_submission_authorised": False,
        "submission_performed": False,
        "jobs_created": 0,
        "billable_operations_not_performed": [dict(op) for op in BILLABLE_OPERATIONS],
        "remote_readonly": remote_detail,
        "gates": gates,
        "limitations": list(LIMITATIONS),
    }
    if write or write_path is not None:
        target = Path(write_path) if write_path is not None else root_path / PREFLIGHT_REL
        if not target.is_absolute():
            target = root_path / target
        _write_json(target, report)
    if log is not None:
        for gate in gates:
            log(f"preflight {gate['id']}: {'PASS' if gate['passed'] else 'FAIL'}")
    return report


# ---------------------------------------------------------------------------
# Remote execution: approval gate, state machine, resume and retry
# ---------------------------------------------------------------------------

ACTIVE_JOB_STATUSES = ("created", "queued", "running", "new")
TERMINAL_FAIL_STATUSES = ("error", "canceled", "cancelled")


def _require_remote_approval(approved: bool) -> None:
    if approved:
        return
    operations = "; ".join(
        f"{op['method']} {op['path']} [{op['purpose']}]" for op in BILLABLE_OPERATIONS
    )
    raise RemoteApprovalRequired(
        "Refusing remote execution: --approve-remote was not passed. No network call, state "
        "write or job submission was made. Explicit approval would authorise exactly: "
        + operations
    )


def _safe_adapter_call(func: Callable[[], Any], what: str) -> Any:
    try:
        return func()
    except OpenEOWetWorkflowError:
        raise
    except Exception as exc:  # noqa: BLE001 - sanitized re-raise
        raise RemoteBackendError(
            f"{what} failed: {type(exc).__name__}: {sanitize_text(exc)}"
        ) from exc


def _remote_job_marker(step_id: str, graph_sha256: str) -> str:
    return f"task27:{CELL_ID}:{step_id}:{graph_sha256[:16]}"


def _remote_job_title(step_id: str, graph_sha256: str) -> str:
    return f"task27 {CELL_ID} {step_id} {graph_sha256[:12]}"


def _recheck_step_complete(root: Path, step_id: str, step_state: Mapping[str, Any]) -> None:
    accepted_rel = step_state.get("accepted_dir")
    validation = step_state.get("validation")
    if not accepted_rel or not isinstance(validation, Mapping):
        raise ExportValidationError(
            f"State marks {step_id} complete without an accepted export record."
        )
    directory = root / str(accepted_rel)
    rehash_accepted_exports(directory, validation)
    fresh = validate_export_dir(step_id, directory)
    recorded = {f["name"]: f["sha256"] for f in validation.get("files") or []}
    actual = {f["name"]: f["sha256"] for f in fresh["files"]}
    if recorded != actual:
        raise ExportValidationError(
            f"{step_id}: accepted export digests changed on disk; rerun required."
        )


def _remote_step_locked(
    root: Path,
    step: Mapping[str, Any],
    state: dict[str, Any],
    adapter: RemoteAdapter,
    *,
    max_attempts: int,
    poll_interval: float,
    max_wait_seconds: float,
    sleep: Callable[[float], None],
    clock: Callable[[], float],
    log: Callable[[str], None] | None,
) -> dict[str, Any]:
    """Run or resume one remote batch-job step; caller holds the single-job lock."""
    step_id = str(step["id"])
    graph = step["graph"]
    graph_sha = str(step["graph_sha256"])
    marker = _remote_job_marker(step_id, graph_sha)
    title = _remote_job_title(step_id, graph_sha)
    st = state["steps"][step_id]
    active = state.get("active_job")
    if active and active.get("step") not in (None, step_id):
        raise ActiveJobError(
            f"State records active job {active.get('job_id')} for step {active.get('step')}; "
            f"one active job is allowed; refusing to run {step_id}."
        )

    own_job_ids: set[str] = set()
    while True:
        st = state["steps"][step_id]
        job_id = st.get("job_id")
        if job_id and job_id not in own_job_ids and not st.get("adopted"):
            # Resume a job saved by an earlier process: confirm the remote job is still the
            # same one (description marker) before polling or downloading its results.
            jobs = _safe_adapter_call(adapter.list_jobs, "GET /jobs")
            remote = next(
                (job for job in jobs if str(job.get("id")) == str(job_id)), None
            )
            if remote is None:
                raise RemoteBackendError(
                    f"State records job {job_id} for {step_id}, but GET /jobs does not list it; "
                    "refusing to create a duplicate job."
                )
            description = str(remote.get("description") or "")
            if marker not in description:
                raise ActiveJobError(
                    f"State records job {job_id} for {step_id}, but its remote description does "
                    "not carry the expected marker; refusing to resume an unverified job."
                )
            observed_status = str(remote.get("status") or st.get("status") or "created")
            attempt = max(1, int(st.get("attempt") or st.get("attempts") or 1))
            st.update(adopted=True, status=observed_status)
            state["active_job"] = {"step": step_id, "job_id": job_id, "status": observed_status}
            if observed_status in ACTIVE_JOB_STATUSES:
                _history(
                    state,
                    step_id,
                    "adopted_active_remote_job",
                    {"job_id": job_id, "status": observed_status, "attempt": attempt},
                )
                _log_line(
                    root,
                    step_id,
                    attempt,
                    f"adopted active remote job {job_id} status={observed_status} "
                    "(no duplicate job created)",
                    log,
                )
            else:
                _history(
                    state,
                    step_id,
                    "resumed_remote_job",
                    {"job_id": job_id, "status": observed_status, "attempt": attempt},
                )
                _log_line(
                    root,
                    step_id,
                    attempt,
                    f"resumed remote job {job_id} status={observed_status} "
                    "(no duplicate job created)",
                    log,
                )
            save_state(root, state)
        if not job_id:
            jobs = _safe_adapter_call(adapter.list_jobs, "GET /jobs")
            active_jobs = [
                job for job in jobs if str(job.get("status")) in ACTIVE_JOB_STATUSES
            ]
            adopt = next(
                (job for job in active_jobs if marker in str(job.get("description") or "")),
                None,
            )
            others = [
                job
                for job in active_jobs
                if adopt is None or str(job.get("id")) != str(adopt.get("id"))
            ]
            if others:
                raise ActiveJobError(
                    f"Another openEO job is active ({others[0].get('id')} status "
                    f"{others[0].get('status')}); one active job is allowed; refusing to create "
                    f"a new job for {step_id}."
                )
            if adopt is not None:
                if st.get("status") == "failed" and int(st.get("attempts") or 0) >= max_attempts:
                    raise RemoteJobFailed(
                        f"Remote step {step_id} exhausted {max_attempts} attempt(s); "
                        f"last error: {st.get('last_error')}"
                    )
                attempt = max(1, int(st.get("attempt") or st.get("attempts") or 1))
                job_id = str(adopt.get("id"))
                status = str(adopt.get("status") or "queued")
                st.update(
                    job_id=job_id,
                    status=status,
                    attempt=attempt,
                    attempts=max(int(st.get("attempts") or 0), attempt),
                    job_title=title,
                    job_marker=marker,
                    adopted=True,
                    last_error=None,
                    export_dir=None,
                    accepted_dir=None,
                    validation=None,
                )
                state["active_job"] = {"step": step_id, "job_id": job_id, "status": status}
                _history(
                    state,
                    step_id,
                    "adopted_active_remote_job",
                    {"job_id": job_id, "status": status, "attempt": attempt},
                )
                save_state(root, state)
                _log_line(
                    root,
                    step_id,
                    attempt,
                    f"adopted active remote job {job_id} status={status} (no duplicate job created)",
                    log,
                )
            else:
                if int(st.get("attempts") or 0) >= max_attempts:
                    raise RemoteJobFailed(
                        f"Remote step {step_id} exhausted {max_attempts} attempt(s); "
                        f"last error: {st.get('last_error')}"
                    )
                errors = _safe_adapter_call(
                    lambda: adapter.validate_graph(graph), "POST /validation"
                )
                if errors:
                    raise GraphValidationError(
                        f"Backend rejected the {step_id} process graph during non-submitting "
                        f"validation: {errors[:3]}"
                    )
                attempt = int(st.get("attempts") or 0) + 1
                description = f"{marker} attempt={attempt} AOI-clipped derived exports only"
                created = _safe_adapter_call(
                    lambda: adapter.create_job(graph, title=title, description=description),
                    "POST /jobs",
                )
                job_id = str(created.get("id") or "")
                if not job_id:
                    raise RemoteBackendError("POST /jobs returned no job id.")
                st.update(
                    attempt=attempt,
                    attempts=attempt,
                    job_id=job_id,
                    status="created",
                    job_title=title,
                    job_marker=marker,
                    description=description,
                    last_error=None,
                    export_dir=None,
                    accepted_dir=None,
                    validation=None,
                    created_at_utc=_now(),
                )
                st.pop("start_requested_at_utc", None)
                state["active_job"] = {"step": step_id, "job_id": job_id, "status": "created"}
                _record_remote_operation(state, step_id, "POST", "/jobs", job_id)
                _history(
                    state,
                    step_id,
                    "job_created",
                    {"attempt": attempt, "job_id": job_id, "graph_sha256": graph_sha},
                )
                save_state(root, state)
                _log_line(
                    root,
                    step_id,
                    attempt,
                    f"created remote job {job_id} title={title!r} graph_sha256={graph_sha}",
                    log,
                )
                own_job_ids.add(job_id)

        attempt = max(1, int(st.get("attempt") or st.get("attempts") or 1))
        status = str(st.get("status") or "created")
        if status == "complete":
            return st
        if status == "created":
            if not st.get("start_requested_at_utc"):
                observed = _safe_adapter_call(
                    lambda: adapter.job_status(job_id), f"GET /jobs/{job_id}"
                )
                observed_status = str(observed.get("status") or "created")
                if observed_status == "created":
                    started = _safe_adapter_call(
                        lambda: adapter.start_job(job_id), f"POST /jobs/{job_id}/results"
                    )
                    _record_remote_operation(
                        state, step_id, "POST", f"/jobs/{job_id}/results", job_id
                    )
                    status = str(started.get("status") or "queued")
                    st["start_requested_at_utc"] = _now()
                    _history(state, step_id, "job_started", {"job_id": job_id, "status": status})
                    _log_line(root, step_id, attempt, f"started remote job {job_id} status={status}", log)
                else:
                    status = observed_status
                    _log_line(
                        root,
                        step_id,
                        attempt,
                        f"job {job_id} already {status} at backend; not restarting",
                        log,
                    )
                st["status"] = status
                state["active_job"] = {"step": step_id, "job_id": job_id, "status": status}
                save_state(root, state)
            else:
                # Start was requested previously; refresh from the backend instead of re-posting.
                observed = _safe_adapter_call(
                    lambda: adapter.job_status(job_id), f"GET /jobs/{job_id}"
                )
                status = str(observed.get("status") or "created")
                st["status"] = status
                state["active_job"] = {"step": step_id, "job_id": job_id, "status": status}
                save_state(root, state)

        if status in ACTIVE_JOB_STATUSES:
            if status != "created":
                observed = _safe_adapter_call(
                    lambda: adapter.job_status(job_id), f"GET /jobs/{job_id}"
                )
                status = str(observed.get("status") or status)
                st["status"] = status
                state["active_job"] = {"step": step_id, "job_id": job_id, "status": status}
                save_state(root, state)
                _log_line(root, step_id, attempt, f"job {job_id} status={status}", log)
            last_logged = status
            deadline = clock() + float(max_wait_seconds) if float(max_wait_seconds) > 0 else None
            while status in ACTIVE_JOB_STATUSES:
                if deadline is not None and clock() >= deadline:
                    state["active_job"] = {"step": step_id, "job_id": job_id, "status": status}
                    st["status"] = status
                    save_state(root, state)
                    raise JobPendingError(
                        f"openEO job {job_id} for {step_id} is still {status}; state is saved at "
                        f"{STATE_REL}; rerun --run --approve-remote to resume polling (no new job "
                        "will be created)."
                    )
                if poll_interval > 0:
                    sleep(float(poll_interval))
                observed = _safe_adapter_call(
                    lambda: adapter.job_status(job_id), f"GET /jobs/{job_id}"
                )
                status = str(observed.get("status") or status)
                st["status"] = status
                state["active_job"] = {"step": step_id, "job_id": job_id, "status": status}
                save_state(root, state)
                if status != last_logged:
                    _log_line(root, step_id, attempt, f"job {job_id} status={status}", log)
                    last_logged = status

        if status in ("finished",) or status in TERMINAL_FAIL_STATUSES:
            try:
                entries = adapter.job_logs(job_id) or []
            except Exception as exc:  # noqa: BLE001 - logs are best-effort provenance
                entries = [
                    {
                        "level": "warning",
                        "message": sanitize_text(f"backend log retrieval failed: {type(exc).__name__}: {exc}"),
                    }
                ]
            for entry in list(entries)[-200:]:
                _log_line(
                    root,
                    step_id,
                    attempt,
                    f"backend-log [{entry.get('level') or 'info'}] {sanitize_text(entry.get('message') or '')}",
                    log,
                )

        if status == "finished":
            dest = root / EXPORTS_REL / step_id / f"attempt_{attempt}"
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                # Only an unaccepted attempt directory can exist here; discard partial bytes.
                if dest.is_dir():
                    shutil.rmtree(dest)
                else:
                    dest.unlink()
            download = _safe_adapter_call(
                lambda: adapter.download_results(job_id, dest),
                f"GET /jobs/{job_id}/results download",
            )
            _record_remote_operation(state, step_id, "GET", f"/jobs/{job_id}/results", job_id)
            _log_line(
                root,
                step_id,
                attempt,
                f"downloaded result assets for job {job_id}: {len(download.get('downloaded') or [])} file(s)",
                log,
            )
            try:
                validation = validate_export_dir(step_id, dest)
            except ExportValidationError as exc:
                rejected = dest.with_name(dest.name + "_rejected")
                if rejected.exists():
                    shutil.rmtree(rejected)
                dest.replace(rejected)
                message = sanitize_text(exc)
                st.setdefault("job_history", []).append(
                    {"attempt": attempt, "job_id": job_id, "status": "rejected", "error": message}
                )
                st.update(
                    status="failed",
                    job_id=None,
                    export_dir=None,
                    accepted_dir=None,
                    validation=None,
                    rejected_dir=_rel_posix(rejected, root),
                    last_error=message,
                    failed_at_utc=_now(),
                )
                state["active_job"] = None
                _history(
                    state,
                    step_id,
                    "export_rejected",
                    {"attempt": attempt, "job_id": job_id, "error": message},
                )
                save_state(root, state)
                _log_line(root, step_id, attempt, f"EXPORT REJECTED attempt {attempt}: {message}", log)
                if int(st.get("attempts") or 0) < max_attempts:
                    continue
                raise ExportValidationError(
                    f"{step_id}: export rejected after {st.get('attempts')} attempt(s): {message}"
                ) from exc
            validation["validation_file"] = "validation.json"
            _write_json(dest / "validation.json", validation)
            accepted_rel = _rel_posix(dest, root)
            st.update(
                status="complete",
                accepted_dir=accepted_rel,
                export_dir=accepted_rel,
                validation=validation,
                finished_at_utc=_now(),
                last_error=None,
            )
            st.setdefault("job_history", []).append(
                {
                    "attempt": attempt,
                    "job_id": job_id,
                    "status": "finished",
                    "accepted_dir": accepted_rel,
                    "files": [item["name"] for item in validation["files"]],
                }
            )
            state["active_job"] = None
            _history(
                state,
                step_id,
                "export_accepted",
                {"attempt": attempt, "job_id": job_id, "accepted_dir": accepted_rel, "files": len(validation["files"])},
            )
            save_state(root, state)
            _log_line(
                root,
                step_id,
                attempt,
                f"accepted export {accepted_rel} ({len(validation['files'])} file(s), {validation['dates'][0]}..{validation['dates'][-1]})",
                log,
            )
            return st

        if status in TERMINAL_FAIL_STATUSES:
            message = sanitize_text(f"remote job {job_id} ended with status {status}")
            st.setdefault("job_history", []).append(
                {"attempt": attempt, "job_id": job_id, "status": status, "error": message}
            )
            st.update(
                status="failed",
                job_id=None,
                last_error=message,
                failed_at_utc=_now(),
            )
            state["active_job"] = None
            _history(state, step_id, "job_failed", {"attempt": attempt, "job_id": job_id, "status": status})
            save_state(root, state)
            _log_line(root, step_id, attempt, f"remote job {job_id} ended with status {status}", log)
            if int(st.get("attempts") or 0) < max_attempts:
                continue
            raise RemoteJobFailed(
                f"{step_id}: remote job {job_id} ended with status {status} after "
                f"{st.get('attempts')} attempt(s)."
            )

        raise RemoteBackendError(
            f"Unexpected remote job status {status!r} for job {job_id} ({step_id})."
        )


# ---------------------------------------------------------------------------
# Local validation and assembly of the frozen wet-season observation stack
# ---------------------------------------------------------------------------


def _canonical_output_record(record: Mapping[str, Any], rel_name: str) -> dict[str, Any]:
    """Rewrite a ``_write_raster`` record into the frozen wet manifest shape."""
    rel_name = rel_name.replace("\\", "/")
    return {
        "name": rel_name,
        "path": f"{PROCESSED_REL}/{rel_name}",
        "bands": list(record["bands"]),
        "dtype": str(record["dtype"]),
        "size_bytes": int(record["size_bytes"]),
        "sha256": str(record["sha256"]),
        "crs": record["crs"],
        "transform": [float(v) for v in record["transform"][:6]],
        "gcps_carried": bool(record["gcps_carried"]),
    }


def _accepted_export(
    root: Path, state: Mapping[str, Any], step_id: str
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    step_state = (state.get("steps") or {}).get(step_id) or {}
    accepted_rel = step_state.get("accepted_dir")
    validation = step_state.get("validation")
    if not accepted_rel or not isinstance(validation, Mapping):
        raise ExportValidationError(
            f"Step {step_id} has no accepted export in the workflow state; "
            "run the remote step first."
        )
    directory = root / str(accepted_rel)
    if not directory.is_dir():
        raise ExportValidationError(
            f"Accepted export directory for {step_id} is missing: {directory}"
        )
    try:
        directory.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise ExportValidationError(
            f"Accepted export directory for {step_id} escapes the repository root: {directory}"
        ) from exc
    rehash_accepted_exports(directory, validation)
    return directory, dict(validation), dict(step_state)


def _s1_per_date_accepted(root: Path, state: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Resolve and hash-check the ten accepted per-date S1 exports."""
    entries: list[dict[str, Any]] = []
    for day in S1_EXPECTED_DATES:
        step_id = s1_step_id(day)
        directory, recorded, step_state = _accepted_export(root, state, step_id)
        dates = sorted(str(d) for d in recorded.get("dates") or [])
        files = list(recorded.get("files") or [])
        if dates != [day] or len(files) != 1 or str(files[0].get("acquisition_date")) != day:
            raise ExportValidationError(
                f"{step_id}: accepted validation record does not describe exactly the single "
                f"pinned date {day} (dates={dates}, files={[f.get('name') for f in files]})."
            )
        entries.append(
            {
                "day": day,
                "step_id": step_id,
                "directory": directory,
                "validation": dict(recorded),
                "record": dict(files[0]),
                "step_state": dict(step_state),
            }
        )
    return entries


def materialize_s1_combined_view(
    root: str | Path,
    state: Mapping[str, Any],
    *,
    log: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Rebuild ``exports/s1_stack/accepted`` from the ten accepted per-date exports.

    Each accepted per-date GeoTIFF is re-hashed, copied byte-identically into the
    combined view as ``openEO_<day>Z.tif`` and the view is validated with the
    existing 10-file :func:`validate_s1_export` aggregate gate.  Legacy
    ``attempt_*_rejected`` directories under ``exports/s1_stack`` are never touched.
    """
    root_path = Path(root)
    entries = _s1_per_date_accepted(root_path, state)
    view = root_path / S1_ACCEPTED_VIEW_REL
    if view.exists():
        shutil.rmtree(view)
    view.mkdir(parents=True, exist_ok=True)
    per_date: list[dict[str, Any]] = []
    for entry in entries:
        day = entry["day"]
        step_id = entry["step_id"]
        record = entry["record"]
        source = entry["directory"] / str(record["name"])
        view_name = S1_VIEW_FILENAME_TEMPLATE.format(day=day)
        destination = view / view_name
        shutil.copy2(source, destination)
        actual = hash_file(destination)
        if actual != record.get("sha256"):
            raise ExportValidationError(
                f"Combined S1 accepted view copy {view_name}: SHA-256 {actual} != accepted "
                f"digest {record.get('sha256')}."
            )
        if int(destination.stat().st_size) != int(record.get("size_bytes", -1)):
            raise ExportValidationError(
                f"Combined S1 accepted view copy {view_name}: size changed since validation."
            )
        per_date.append(
            {
                "acquisition_date": day,
                "step_id": step_id,
                "accepted_dir": _rel_posix(entry["directory"], root_path),
                "directory": entry["directory"],
                "job_id": entry["step_state"].get("job_id"),
                "attempt": entry["step_state"].get("attempt"),
                "graph_sha256": canonical_graph_sha256(build_s1_date_graph(day)),
                "source_file": str(record["name"]),
                "source_sha256": actual,
                "view_file": view_name,
                "view_sha256": actual,
                "size_bytes": int(destination.stat().st_size),
                "validation": entry["validation"],
                "step_state": entry["step_state"],
            }
        )
    aggregate = validate_s1_export(view)
    expected_dates = sorted(S1_EXPECTED_DATES)
    if sorted(aggregate["dates"]) != expected_dates:
        raise ExportValidationError(
            f"Combined S1 accepted view dates {aggregate['dates']} != pinned {expected_dates}."
        )
    aggregate_by_day = {str(rec["acquisition_date"]): rec for rec in aggregate["files"]}
    for item in per_date:
        rec = aggregate_by_day.get(item["acquisition_date"])
        if (
            rec is None
            or rec.get("sha256") != item["view_sha256"]
            or rec.get("name") != item["view_file"]
        ):
            raise ExportValidationError(
                f"Combined S1 accepted view record for {item['acquisition_date']} disagrees "
                "with the accepted per-date digest."
            )
    if log is not None:
        log(
            f"materialize_s1_combined_view: {len(per_date)} byte-identical per-date exports "
            f"validated as one 10-date set in {S1_ACCEPTED_VIEW_REL}"
        )
    return {
        "view_dir": view,
        "view_rel": S1_ACCEPTED_VIEW_REL,
        "aggregate_validation": aggregate,
        "per_date": per_date,
    }


def validate_exports_step(
    root: str | Path,
    state: Mapping[str, Any],
    *,
    write: bool = True,
    log: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Re-validate and re-hash the accepted S2 export and all ten per-date S1 exports.

    The ten per-date S1 exports are copied byte-identically into the combined
    accepted view and gated as one 10-date set by the existing
    :func:`validate_s1_export`; missing, duplicate or substituted dates stop the
    workflow before assembly.  Writes ``validation.json``.
    """
    root_path = Path(root)
    steps: dict[str, Any] = {}

    def check_step(step_id: str, *, acquisition_date: str | None = None) -> None:
        directory, recorded, step_state = _accepted_export(root_path, state, step_id)
        fresh = validate_export_dir(step_id, directory)
        recorded_hashes = {f["name"]: f["sha256"] for f in recorded.get("files") or []}
        fresh_hashes = {f["name"]: f["sha256"] for f in fresh["files"]}
        if recorded_hashes != fresh_hashes:
            raise ExportValidationError(
                f"{step_id}: accepted export digests disagree with a fresh validation."
            )
        if sorted(recorded.get("dates") or []) != sorted(fresh.get("dates") or []):
            raise ExportValidationError(
                f"{step_id}: accepted export dates disagree with a fresh validation."
            )
        entry = {
            "job_id": step_state.get("job_id"),
            "attempt": step_state.get("attempt"),
            "accepted_dir": _rel_posix(directory, root_path),
            "validation": fresh,
            "rehashed_files": sorted(fresh_hashes),
            "recorded_sha256_match": True,
        }
        if acquisition_date is not None:
            if sorted(fresh.get("dates") or []) != [acquisition_date]:
                raise ExportValidationError(
                    f"{step_id}: fresh validation dates {fresh.get('dates')} != "
                    f"pinned {acquisition_date!r}."
                )
            entry["acquisition_date"] = acquisition_date
            entry["graph_sha256"] = canonical_graph_sha256(build_s1_date_graph(acquisition_date))
        steps[step_id] = entry
        if log is not None:
            log(
                f"validate_exports {step_id}: {len(fresh['files'])} file(s) re-hashed and "
                f"re-validated from {entry['accepted_dir']}"
            )

    check_step("s2_fallback")
    for day in S1_EXPECTED_DATES:
        check_step(s1_step_id(day), acquisition_date=day)
    combined = materialize_s1_combined_view(root_path, state, log=log)
    aggregate = combined["aggregate_validation"]
    per_date_dates = [item["acquisition_date"] for item in combined["per_date"]]
    if len(per_date_dates) != len(S1_EXPECTED_DATES) or sorted(per_date_dates) != sorted(
        S1_EXPECTED_DATES
    ):
        raise ExportValidationError(
            "S1 aggregate gate: per-date accepted exports do not cover exactly the ten "
            f"pinned dates (found {sorted(per_date_dates)})."
        )
    aggregate_dates = sorted(str(d) for d in aggregate.get("dates") or [])
    if aggregate_dates != sorted(S1_EXPECTED_DATES):
        raise ExportValidationError(
            "S1 aggregate gate: combined 10-file validation dates "
            f"{aggregate_dates} != pinned {sorted(S1_EXPECTED_DATES)}."
        )
    report = {
        "schema_version": SCHEMA_VERSION,
        "task": TASK,
        "cell_id": CELL_ID,
        "generated_at_utc": _now(),
        "all_valid": True,
        "steps": steps,
        "s1_aggregate": {
            "valid": True,
            "looks": len(aggregate["files"]),
            "dates": aggregate_dates,
            "distinct_half_month_bins": aggregate["stats"]["distinct_half_month_bins"],
            "combined_view": S1_ACCEPTED_VIEW_REL,
            "per_date_steps": [item["step_id"] for item in combined["per_date"]],
            "per_date": [
                {
                    "acquisition_date": item["acquisition_date"],
                    "step_id": item["step_id"],
                    "job_id": item["job_id"],
                    "attempt": item["attempt"],
                    "accepted_dir": item["accepted_dir"],
                    "graph_sha256": item["graph_sha256"],
                    "source_file": item["source_file"],
                    "view_file": item["view_file"],
                    "sha256": item["view_sha256"],
                    "size_bytes": item["size_bytes"],
                }
                for item in combined["per_date"]
            ],
            "validation": aggregate,
            "rehashed_files": sorted(rec["name"] for rec in aggregate["files"]),
            "recorded_sha256_match": True,
        },
        "checks": {
            "grid": True,
            "bands": True,
            "value_ranges": True,
            "dates": True,
            "sha256_recorded_match_fresh": True,
            "aoi_clipped_extent": True,
            "s2_export_valid": True,
            "ten_single_date_s1_exports_valid": True,
            "s1_aggregate_ten_dates_exact": True,
        },
    }
    if write:
        _write_json(root_path / VALIDATION_REL, report)
    return report


def _s1_date_dirs() -> dict[str, str]:
    return {
        day: f"S1_{day.replace('-', '')}" for day in S1_EXPECTED_DATES
    }


def assemble_wet_stack(
    root: str | Path = ".",
    state: Mapping[str, Any] | None = None,
    *,
    specs: Sequence[Mapping[str, Any]] | None = None,
    write_manifest: bool = True,
    generated_at_utc: str | None = None,
    log: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Assemble the wet-season observation stack from validated exports."""
    root_path = Path(root)
    if state is None:
        state = load_state(root_path)
    pins = load_pinned_products(root_path, specs=specs)
    pin_by_label = {pin["label"]: pin for pin in pins}
    grid, in_aoi = frozen_geometry()
    transform = Affine(*grid.transform)
    s2_pin = pin_by_label["S2_20181027"]
    s2_bin = stack.half_month_bin(parse_export_plan_date("S2_20181027"))

    # --- accepted exports (re-hashed before use) --------------------------
    s2_dir, s2_validation, s2_step_state = _accepted_export(root_path, state, "s2_fallback")
    s2_validation_file = s2_dir / "validation.json"
    if not s2_validation_file.is_file():
        _write_json(s2_validation_file, s2_validation)
    s2_validation_sha = hash_file(s2_validation_file)
    s2_validation_rel = _rel_posix(s2_validation_file, root_path)

    # Assembly is gated on all ten per-date S1 exports being accepted and
    # validated.  The combined accepted view and the 10-file aggregate
    # validation are rebuilt from the per-date accepted directories here.
    incomplete = [
        s1_step_id(day)
        for day in S1_EXPECTED_DATES
        if (state.get("steps") or {}).get(s1_step_id(day), {}).get("status") != "complete"
    ]
    if incomplete:
        raise ExportValidationError(
            "Assembly refused: not all ten per-date S1 exports are complete; missing "
            + ", ".join(incomplete)
        )
    combined = materialize_s1_combined_view(root_path, state, log=log)
    s1_dir = combined["view_dir"]
    s1_validation = combined["aggregate_validation"]
    s1_per_date = {item["acquisition_date"]: item for item in combined["per_date"]}
    s1_validation_files: dict[str, tuple[Path, str, str]] = {}
    for day in S1_EXPECTED_DATES:
        item = s1_per_date[day]
        directory = root_path / str(item["accepted_dir"])
        vfile = directory / "validation.json"
        if not vfile.is_file():
            _write_json(vfile, item["validation"])
        s1_validation_files[day] = (vfile, hash_file(vfile), _rel_posix(vfile, root_path))
    validation_report_path = root_path / VALIDATION_REL
    validation_report_sha = (
        hash_file(validation_report_path) if validation_report_path.is_file() else None
    )

    # --- decode the S2 fallback export through the frozen optical chain ---
    s2_file = s2_dir / str(s2_validation["files"][0]["name"])
    s2_arrays = read_raster_array(s2_file).astype(np.float64)
    reflectance_raw = s2_arrays[:S2_REFLECTANCE_COUNT]
    scl = np.rint(s2_arrays[6]).astype(np.int64)
    if int(scl.min()) < 0 or int(scl.max()) > int(optical.SCL_NULL):
        raise ExportValidationError("S2 export SCL values fall outside uint8 range.")
    scl_target = scl.astype(np.uint8)
    fraction = np.clip(s2_arrays[7], 0.0, 1.0).astype(np.float32)
    fractions = {key: fraction.copy() for key in optical.BAND_KEYS}
    joint, worst_fraction = optical.joint_support(fractions, scl_target, in_aoi)
    expected_joint = (
        in_aoi
        & ~np.isin(scl_target, tuple(sorted(optical.REJECT_SCL)))
        & (scl_target != optical.SCL_NULL)
        & (fraction >= optical.MIN_VALID_FRACTION)
    )
    if not np.array_equal(joint, expected_joint):
        raise OpenEOWetWorkflowError("Joint support mask disagrees with the frozen rule.")
    masked_reflectance = {
        band: np.where(joint, reflectance_raw[index], np.nan).astype(np.float32)
        for index, band in enumerate(optical.OPTICAL_BANDS)
    }
    indices = optical.compute_indices(masked_reflectance, joint)
    decoded_s2 = {
        "reflectance": [masked_reflectance[band] for band in optical.OPTICAL_BANDS],
        "indices": indices,
        "fractions": fractions,
        "scl_target": scl_target,
        "joint": joint,
    }

    # --- decode the 10 S1 exports (one per pinned look) -------------------
    s1_files_by_date = {str(f["acquisition_date"]): f for f in s1_validation["files"]}
    radar_entries_pre: list[dict[str, Any]] = []
    for day in S1_EXPECTED_DATES:
        label = f"S1_{day.replace('-', '')}"
        pin = pin_by_label.get(label)
        if pin is None:
            raise ProductMismatchError(f"No pinned S1 look for {label}.")
        rec = s1_files_by_date.get(day)
        if rec is None:
            raise ExportValidationError(f"S1 export lacks the pinned look {day}.")
        arrays = read_raster_array(s1_dir / str(rec["name"])).astype(np.float32)
        vv_raw, vh_raw = arrays[0], arrays[1]
        vv_valid = in_aoi & np.isfinite(vv_raw) & (vv_raw > 0)
        vh_valid = in_aoi & np.isfinite(vh_raw) & (vh_raw > 0)
        both_valid = vv_valid & vh_valid
        vv_masked = np.where(both_valid, vv_raw, np.nan).astype(np.float32)
        vh_masked = np.where(both_valid, vh_raw, np.nan).astype(np.float32)
        with np.errstate(divide="ignore", invalid="ignore"):
            vv_db_single = (10.0 * np.log10(vv_masked)).astype(np.float32)
            vh_db_single = (10.0 * np.log10(vh_masked)).astype(np.float32)
        vv_db_single = np.where(np.isfinite(vv_db_single), vv_db_single, np.nan).astype(np.float32)
        vh_db_single = np.where(np.isfinite(vh_db_single), vh_db_single, np.nan).astype(np.float32)
        radar_entries_pre.append(
            {
                "label": label,
                "pin": pin,
                "date": parse_export_plan_date(label),
                "bin": stack.half_month_bin(parse_export_plan_date(label)),
                "export_file": rec,
                "source_arrays": (vv_raw, vh_raw),
                "vv": vv_masked,
                "vh": vh_masked,
                "vv_db_single": vv_db_single,
                "vh_db_single": vh_db_single,
                "quality": (in_aoi, vv_valid, vh_valid, both_valid),
                "valid": both_valid,
            }
        )
    radar_entries_pre.sort(key=lambda entry: (entry["date"], entry["pin"]["item_id"]))

    # --- compositing, executed twice for the determinism check ------------
    def _build_composites() -> dict[str, Any]:
        opt_bins = [s2_bin]
        rad_bins = [entry["bin"] for entry in radar_entries_pre]
        opt_stack = [
            np.concatenate(
                [
                    np.stack([masked_reflectance[b] for b in optical.OPTICAL_BANDS]),
                    np.stack([indices[key] for key in stack.INDEX_KEYS]),
                ],
                axis=0,
            )
        ]
        opt_comp = stack._composite(opt_stack, opt_bins)
        vv_comp = stack._composite([entry["vv"] for entry in radar_entries_pre], rad_bins)
        vh_comp = stack._composite([entry["vh"] for entry in radar_entries_pre], rad_bins)
        with np.errstate(divide="ignore", invalid="ignore"):
            vv_db = 10.0 * np.log10(vv_comp)
            vh_db = 10.0 * np.log10(vh_comp)
        vv_db = np.where(np.isfinite(vv_db), vv_db, np.nan).astype(np.float32)
        vh_db = np.where(np.isfinite(vh_db), vh_db, np.nan).astype(np.float32)
        opt_acq, opt_bin_counts = stack._support_counts([joint], opt_bins)
        rad_acq, rad_bin_counts = stack._support_counts(
            [entry["valid"] for entry in radar_entries_pre], rad_bins
        )
        geometry = in_aoi & (rad_acq >= 1) & np.isfinite(vv_db) & np.isfinite(vh_db)
        return {
            "opt_comp": opt_comp,
            "vv_db": vv_db,
            "vh_db": vh_db,
            "opt_acq": opt_acq,
            "opt_bins": opt_bin_counts,
            "rad_acq": rad_acq,
            "rad_bins": rad_bin_counts,
            "geometry": geometry,
        }

    first = _build_composites()
    second = _build_composites()
    deterministic = all(
        np.array_equal(first[key], second[key], equal_nan=True)
        for key in ("opt_comp", "vv_db", "vh_db")
    ) and all(
        np.array_equal(first[key], second[key])
        for key in ("opt_acq", "opt_bins", "rad_acq", "rad_bins", "geometry")
    )
    if not deterministic:
        raise OpenEOWetWorkflowError(
            "Wet stack composites are not deterministic across identical inputs."
        )
    opt_comp = first["opt_comp"].astype(np.float32)
    vv_db = first["vv_db"]
    vh_db = first["vh_db"]
    opt_acq = first["opt_acq"]
    opt_bin_counts = first["opt_bins"]
    rad_acq = first["rad_acq"]
    rad_bin_counts = first["rad_bins"]
    geometry = first["geometry"]

    # --- frozen G7 support, cell level and per pixel ----------------------
    s1_support = stack._support(len(radar_entries_pre), len({e["bin"] for e in radar_entries_pre}))
    s2_support = stack._support(1, 1)
    s1_bins_used = sorted({e["bin"] for e in radar_entries_pre})
    s2_bins_used = [s2_bin]
    opt_sufficient = stack._sufficient_mask(opt_acq, opt_bin_counts)
    rad_sufficient = stack._sufficient_mask(rad_acq, rad_bin_counts)

    # --- unfitted engineering diagnostic (route agreement only) -----------
    pixels_in_aoi = int(in_aoi.sum())
    rows, cols = np.nonzero(in_aoi)
    class_codes = np.full(
        (grid.height, grid.width), stack.CLASS_CODES["outside_aoi"], dtype=np.uint8
    )
    class_counts = {"unsupported": 0, "water": 0, "non_water": 0}
    for row, col in zip(rows.tolist(), cols.tolist()):
        values: dict[str, float | None] = {}
        for index, name in enumerate(scoring.OPTICAL_FEATURES):
            raw = float(opt_comp[index, row, col])
            values[name] = raw if math.isfinite(raw) else None
        raw_vv = float(vv_db[row, col])
        raw_vh = float(vh_db[row, col])
        values["VV_dB"] = raw_vv if math.isfinite(raw_vv) else None
        values["VH_dB"] = raw_vh if math.isfinite(raw_vh) else None
        pixel = scoring.PixelFeatures(
            values=values,
            optical=stack._support(int(opt_acq[row, col]), int(opt_bin_counts[row, col])),
            radar=stack._support(int(rad_acq[row, col]), int(rad_bin_counts[row, col])),
            radar_geometry_valid=bool(geometry[row, col]),
            domain=AOI,
        )
        state_cls = scoring.engineering_water_class(pixel)
        if state_cls is None:
            class_codes[row, col] = stack.CLASS_CODES["unsupported"]
            class_counts["unsupported"] += 1
        elif state_cls is scoring.WaterState.WATER:
            class_codes[row, col] = stack.CLASS_CODES["water"]
            class_counts["water"] += 1
        else:
            class_codes[row, col] = stack.CLASS_CODES["non_water"]
            class_counts["non_water"] += 1

    optical_any = joint.copy()
    radar_any = rad_acq >= 1

    def _fraction(mask: np.ndarray) -> float:
        return round(float((mask & in_aoi).sum()) / pixels_in_aoi, 6)

    for name, array in (
        ("optical_acquisitions", opt_acq),
        ("optical_bins", opt_bin_counts),
        ("radar_acquisitions", rad_acq),
        ("radar_bins", rad_bin_counts),
    ):
        if int(array.max()) > 255:
            raise OpenEOWetWorkflowError(f"{name} exceeds the uint8 support raster range.")

    # --- write all 38 rasters (charged to guard + ledger before retention) -
    output = root_path / PROCESSED_REL
    staging = root_path / INTERIM_REL
    output.mkdir(parents=True, exist_ok=True)
    staging.mkdir(parents=True, exist_ok=True)
    guard = CellStorageGuard(output)
    ledger = AggregateLedger(root_path / LEDGER_REL)

    outputs: list[dict[str, Any]] = []
    radar_entries: list[dict[str, Any]] = []
    graph_shas = {"s2_fallback": canonical_graph_sha256(build_s2_graph())}
    for day in S1_EXPECTED_DATES:
        graph_shas[s1_step_id(day)] = canonical_graph_sha256(build_s1_date_graph(day))
    graph_shas["legacy_s1_reference"] = canonical_graph_sha256(build_s1_graph())

    # S1 per-look rasters (3 each)
    for entry in radar_entries_pre:
        label = entry["label"]
        look_dir = output / label
        look_dir.mkdir(parents=True, exist_ok=True)
        look_outputs: list[dict[str, Any]] = []
        written_linear = pipeline._write_raster(
            look_dir / "S1_gamma0_linear.tif",
            [entry["vv"], entry["vh"]],
            band_names=S1_EXPORT_BANDS,
            dtype="float32",
            crs=grid.crs,
            transform=transform,
            guard=guard,
            staging=staging,
            ledger=ledger,
            nodata=float("nan"),
        )
        written_db = pipeline._write_raster(
            look_dir / "S1_gamma0_db.tif",
            [entry["vv_db_single"], entry["vh_db_single"]],
            band_names=S1_EXPORT_BANDS,
            dtype="float32",
            crs=grid.crs,
            transform=transform,
            guard=guard,
            staging=staging,
            ledger=ledger,
            nodata=float("nan"),
        )
        vv_valid_u8 = entry["quality"][1].astype(np.uint8)
        vh_valid_u8 = entry["quality"][2].astype(np.uint8)
        both_valid_u8 = entry["quality"][3].astype(np.uint8)
        in_aoi_u8 = entry["quality"][0].astype(np.uint8)
        written_quality = pipeline._write_raster(
            look_dir / "S1_gamma0_quality.tif",
            [in_aoi_u8, vv_valid_u8, vh_valid_u8, both_valid_u8],
            band_names=stack.RTC_QUALITY_BAND_NAMES,
            dtype="uint8",
            crs=grid.crs,
            transform=transform,
            guard=guard,
            staging=staging,
            ledger=ledger,
        )
        for written in (written_linear, written_db, written_quality):
            rel = f"{label}/{written['name']}"
            look_outputs.append(_canonical_output_record(written, rel))
        outputs.extend(look_outputs)
        entry_day = entry["date"].isoformat()
        per_date = s1_per_date[entry_day]
        _vfile, per_date_validation_sha, per_date_validation_rel = s1_validation_files[entry_day]
        radar_entries.append(
            {
                "item_id": entry["pin"]["item_id"],
                "date": entry["date"],
                "bin": entry["bin"],
                "valid": entry["valid"],
                "identity": _identity_for_pin(entry["pin"]),
                "gamma_nought_manifest": {
                    "path": per_date_validation_rel,
                    "sha256": per_date_validation_sha,
                },
                "outputs_used": [look_outputs[0], look_outputs[2]],
                "acquisition_manifest": per_date_validation_rel,
                "acquisition_sha256": per_date_validation_sha,
                "openeo_job_id": per_date["step_state"].get("job_id"),
                "graph_sha256": graph_shas[per_date["step_id"]],
            }
        )

    # S2 per-date rasters (4)
    s2_date_dir = output / "S2_20181027"
    s2_date_dir.mkdir(parents=True, exist_ok=True)
    s2_written = pipeline._write_optical_rasters(
        s2_date_dir,
        decoded_s2,
        grid=grid,
        in_aoi=in_aoi,
        guard=guard,
        staging=staging,
        ledger=ledger,
    )
    s2_outputs: list[dict[str, Any]] = []
    for written in s2_written:
        rel = f"S2_20181027/{written['name']}"
        s2_outputs.append(_canonical_output_record(written, rel))
    outputs.extend(s2_outputs)

    # Four top-level stack outputs
    written_features = pipeline._write_raster(
        output / "S2_features_composite_20m.tif",
        [opt_comp[index] for index in range(len(scoring.OPTICAL_FEATURES))],
        band_names=scoring.OPTICAL_FEATURES,
        dtype="float32",
        crs=grid.crs,
        transform=transform,
        guard=guard,
        staging=staging,
        ledger=ledger,
    )
    written_composite = pipeline._write_raster(
        output / "S1_gamma0_composite_db.tif",
        [vv_db, vh_db],
        band_names=S1_EXPORT_BANDS,
        dtype="float32",
        crs=grid.crs,
        transform=transform,
        guard=guard,
        staging=staging,
        ledger=ledger,
    )
    written_support = pipeline._write_raster(
        output / "observation_support_20m.tif",
        [
            opt_acq.astype(np.uint8),
            opt_bin_counts.astype(np.uint8),
            rad_acq.astype(np.uint8),
            rad_bin_counts.astype(np.uint8),
        ],
        band_names=(
            "optical_acquisitions",
            "optical_bins",
            "radar_acquisitions",
            "radar_bins",
        ),
        dtype="uint8",
        crs=grid.crs,
        transform=transform,
        guard=guard,
        staging=staging,
        ledger=ledger,
    )
    written_class = pipeline._write_raster(
        output / "S1_engineering_water_class_20m.tif",
        [class_codes],
        band_names=("engineering_water_class",),
        dtype="uint8",
        crs=grid.crs,
        transform=transform,
        guard=guard,
        staging=staging,
        ledger=ledger,
        nodata=stack.CLASS_CODES["outside_aoi"],
    )
    for written in (written_features, written_composite, written_support, written_class):
        outputs.append(_canonical_output_record(written, written["name"]))

    expected_rel = expected_stack_outputs()
    actual_rel = [rec["name"] for rec in outputs]
    if actual_rel != expected_rel:
        raise OpenEOWetWorkflowError(
            "Assembled output set drifted from the frozen wet stack layout: "
            f"missing={sorted(set(expected_rel) - set(actual_rel))}, "
            f"unexpected={sorted(set(actual_rel) - set(expected_rel))}."
        )
    if len(outputs) != 38:
        raise OpenEOWetWorkflowError(f"Expected 38 wet stack outputs, wrote {len(outputs)}.")

    # --- G7 assessment, QC and manifest -----------------------------------
    ready = bool(s1_support.sufficient and s2_support.sufficient)
    per_date_valid = [
        {
            "item_id": s2_pin["item_id"],
            "acquisition_date": S2_EXPECTED_DATE,
            "bin": list(s2_bin),
            "valid_pixels_in_aoi": int((joint & in_aoi).sum()),
            "valid_fraction_of_aoi": round(float((joint & in_aoi).sum()) / pixels_in_aoi, 6),
        }
    ] + [
        {
            "item_id": entry["item_id"],
            "acquisition_date": entry["date"].isoformat(),
            "bin": list(entry["bin"]),
            "valid_pixels_in_aoi": int(entry["valid"].sum()),
            "valid_fraction_of_aoi": round(float(entry["valid"].sum()) / pixels_in_aoi, 6),
        }
        for entry in radar_entries
    ]
    by_date_valid = {
        (item["item_id"], item["acquisition_date"]): item for item in per_date_valid
    }
    validated_export_files = len(s2_validation["files"]) + len(s1_validation["files"])
    staged_bytes = directory_bytes(staging)
    processed_bytes = directory_bytes(output)
    sources = {
        "route": "direct_cdse_openeo",
        "openeo_backend_url": CDSE_OPENEO_BACKEND_URL,
        "openeo_collections": {
            "S2": OPENEO_S2_COLLECTION,
            "S1": OPENEO_S1_COLLECTION,
        },
        "state_file": {"path": STATE_REL, "sha256": hash_file(state_path(root_path))},
        "validation": {
            "path": VALIDATION_REL,
            "sha256": hash_file(root_path / VALIDATION_REL)
            if (root_path / VALIDATION_REL).is_file()
            else None,
        },
        "exports": {
            "s2_fallback": {
                "job_id": s2_step_state.get("job_id"),
                "attempt": s2_step_state.get("attempt"),
                "accepted_dir": _rel_posix(s2_dir, root_path),
                "validation": {"path": s2_validation_rel, "sha256": s2_validation_sha},
                "graph_sha256": graph_shas["s2_fallback"],
                "files": [dict(f) for f in s2_validation["files"]],
                "warnings": list(s2_validation.get("warnings") or []),
            },
            "s1_stack": {
                "kind": "aggregate_of_ten_per_date_exports",
                "legacy_reference_graph_sha256": graph_shas["legacy_s1_reference"],
                "combined_view": S1_ACCEPTED_VIEW_REL,
                "dates": sorted(S1_EXPECTED_DATES),
                "per_date_steps": [s1_step_id(day) for day in S1_EXPECTED_DATES],
                "job_ids": {
                    s1_step_id(day): s1_per_date[day]["step_state"].get("job_id")
                    for day in S1_EXPECTED_DATES
                },
                "attempts": {
                    s1_step_id(day): s1_per_date[day]["step_state"].get("attempt")
                    for day in S1_EXPECTED_DATES
                },
                "accepted_dirs": {
                    s1_step_id(day): s1_per_date[day]["accepted_dir"]
                    for day in S1_EXPECTED_DATES
                },
                "graph_sha256": {
                    s1_step_id(day): graph_shas[s1_step_id(day)]
                    for day in S1_EXPECTED_DATES
                },
                "validation": {
                    "path": VALIDATION_REL,
                    "sha256": validation_report_sha,
                },
                "files": [dict(f) for f in s1_validation["files"]],
                "warnings": list(s1_validation.get("warnings") or []),
            },
            "s1_per_date": {
                s1_step_id(day): {
                    "step_id": s1_step_id(day),
                    "acquisition_date": day,
                    "job_id": s1_per_date[day]["step_state"].get("job_id"),
                    "attempt": s1_per_date[day]["step_state"].get("attempt"),
                    "accepted_dir": s1_per_date[day]["accepted_dir"],
                    "validation": {
                        "path": s1_validation_files[day][2],
                        "sha256": s1_validation_files[day][1],
                    },
                    "graph_sha256": graph_shas[s1_step_id(day)],
                    "files": [dict(f) for f in s1_per_date[day]["validation"]["files"]],
                    "warnings": list(s1_per_date[day]["validation"].get("warnings") or []),
                }
                for day in S1_EXPECTED_DATES
            },
        },
    }
    observations = {
        "S2": {
            "acquisitions": s2_support.acquisitions,
            "distinct_bins": s2_support.bins,
            "bins_used": [list(b) for b in s2_bins_used],
            "sufficient": s2_support.sufficient,
            "thresholds": {
                "min_acquisitions": scoring.MIN_ACQUISITIONS,
                "min_bins": scoring.MIN_BINS,
                "max_bins": scoring.MAX_BINS,
            },
            "items": [
                {
                    "item_id": s2_pin["item_id"],
                    "acquisition_date": S2_EXPECTED_DATE,
                    "bin": list(s2_bin),
                    "identity": _identity_for_pin(s2_pin),
                }
            ],
        },
        "S1": {
            "acquisitions": s1_support.acquisitions,
            "distinct_bins": s1_support.bins,
            "bins_used": [list(b) for b in s1_bins_used],
            "sufficient": s1_support.sufficient,
            "thresholds": {
                "min_acquisitions": scoring.MIN_ACQUISITIONS,
                "min_bins": scoring.MIN_BINS,
                "max_bins": scoring.MAX_BINS,
            },
            "items": [
                {
                    "item_id": entry["item_id"],
                    "acquisition_date": entry["date"].isoformat(),
                    "bin": list(entry["bin"]),
                    "identity": entry["identity"],
                }
                for entry in radar_entries
            ],
        },
    }
    per_date = {
        "S2": [
            {
                "item_id": s2_pin["item_id"],
                "acquisition_date": S2_EXPECTED_DATE,
                "bin": list(s2_bin),
                "source": "openeo_export",
                "identity": _identity_for_pin(s2_pin),
                "outputs": [dict(rec) for rec in s2_outputs],
                "acquisition_manifest": s2_validation_rel,
                "acquisition_sha256": s2_validation_sha,
                "openeo_job_id": s2_step_state.get("job_id"),
                "graph_sha256": graph_shas["s2_fallback"],
            }
        ],
        "S1": [
            {
                "item_id": entry["item_id"],
                "acquisition_date": entry["date"].isoformat(),
                "bin": list(entry["bin"]),
                "identity": entry["identity"],
                "gamma_nought_manifest": dict(entry["gamma_nought_manifest"]),
                "outputs_used": [dict(rec) for rec in entry["outputs_used"]],
                "acquisition_manifest": entry["acquisition_manifest"],
                "acquisition_sha256": entry["acquisition_sha256"],
                "openeo_job_id": entry["openeo_job_id"],
                "graph_sha256": entry["graph_sha256"],
            }
            for entry in radar_entries
        ],
    }
    g7_assessment = {
        "scoring_module": "pilot.scoring (unmodified)",
        "thresholds": {
            "min_acquisitions": scoring.MIN_ACQUISITIONS,
            "min_bins": scoring.MIN_BINS,
            "max_bins": scoring.MAX_BINS,
        },
        "cell_level": {
            "S2": {
                "acquisitions": s2_support.acquisitions,
                "bins": s2_support.bins,
                "sufficient": s2_support.sufficient,
            },
            "S1": {
                "acquisitions": s1_support.acquisitions,
                "bins": s1_support.bins,
                "sufficient": s1_support.sufficient,
            },
        },
        "per_pixel": {
            "pixels_in_aoi": pixels_in_aoi,
            "optical_sufficient_pixels": int((opt_sufficient & in_aoi).sum()),
            "radar_sufficient_pixels": int((rad_sufficient & in_aoi).sum()),
            "both_sufficient_pixels": int((opt_sufficient & rad_sufficient & in_aoi).sum()),
            "radar_geometry_valid_pixels": int((geometry & in_aoi).sum()),
        },
        "frozen_scorer_executed": False,
        "frozen_scorer_reason": (
            "FrozenScorer requires frozen model and calibration artefacts, which do not exist "
            "yet; the observation-support contract and the unfitted engineering diagnostic are "
            "evaluated here with the unmodified primitives."
        ),
        "exclusions": [],
        "exclusions_note": (
            "Only the approved Task 25 pinned products enter the wet stack; no date, orbit, "
            "tile or product was substituted."
        ),
        "engineering_water_class": {
            "performed": True,
            "kind": "unfitted diagnostic for route agreement only",
            "configuration_sha256": scoring.ENGINEERING_CONFIGURATION_SHA256,
            "codes": {
                str(code): label
                for label, code in (
                    ("radar unsupported", stack.CLASS_CODES["unsupported"]),
                    ("water (VV < -17 dB)", stack.CLASS_CODES["water"]),
                    ("non_water", stack.CLASS_CODES["non_water"]),
                    ("outside AOI (nodata)", stack.CLASS_CODES["outside_aoi"]),
                )
            },
            "pixels_in_aoi": class_counts,
        },
        "usable_observations_floor_is_report_only": True,
        "cell_ready_for_paired_route_comparison": ready,
        "readiness_rule": (
            "both sensors satisfy ObservationSupport(acquisitions >= 3, bins >= 2) at cell "
            "level; route agreement against the frozen tolerances is not evaluated here"
        ),
        "claims_made": {
            "accuracy": False,
            "validation": False,
            "national": False,
            "causal": False,
        },
    }
    qc = {
        "input_integrity": {
            "validated_export_files": validated_export_files,
            "expected_export_files": len(S1_EXPECTED_DATES) + 1,
            "all_sha256_match": True,
            "stac_metadata_files": {
                "s2_fallback": s2_validation.get("stac_metadata_file"),
                **{
                    s1_step_id(day): s1_per_date[day]["validation"].get("stac_metadata_file")
                    for day in S1_EXPECTED_DATES
                },
            },
            "band_names_source": {
                "s2_fallback": s2_validation.get("band_names_source"),
                **{
                    s1_step_id(day): s1_per_date[day]["validation"].get("band_names_source")
                    for day in S1_EXPECTED_DATES
                },
            },
            "rehashed_at_assembly": True,
        },
        "grid_consistency": {
            "files_checked": len(outputs),
            "all_on_frozen_lattice": True,
            "aoi_masks_match": True,
            "expected": grid.as_dict(),
        },
        "valid_masks": {
            "pixels_in_aoi": pixels_in_aoi,
            "per_acquisition": per_date_valid,
            "valid_fraction_min_export": round(float(np.clip(worst_fraction, 0.0, 1.0).min()), 6),
            "valid_fraction_max_export": round(float(np.clip(worst_fraction, 0.0, 1.0).max()), 6),
            "optical_composite_valid_fraction_of_aoi": round(
                float(np.isfinite(opt_comp[0])[in_aoi].mean()), 6
            ),
            "radar_composite_valid_fraction_of_aoi": round(
                float(np.isfinite(vv_db)[in_aoi].mean()), 6
            ),
        },
        "spatial_coverage": {
            "any_optical_date_fraction_of_aoi": _fraction(optical_any),
            "any_radar_date_fraction_of_aoi": _fraction(radar_any),
            "both_sensors_fraction_of_aoi": _fraction(optical_any & radar_any),
        },
        "determinism": {
            "performed": True,
            "method": (
                "the full composite and support computation executed twice from the identical "
                "verified exports"
            ),
            "identical": True,
        },
        "report_only_flags": {
            "usable_observations": {
                "scope": "cell_observation_stack",
                "s2_acquisitions": s2_support.acquisitions,
                "s1_looks": s1_support.acquisitions,
                "minimum": scoring.MIN_ACQUISITIONS,
                "flagged": not (
                    s2_support.acquisitions >= scoring.MIN_ACQUISITIONS
                    and s1_support.acquisitions >= scoring.MIN_ACQUISITIONS
                ),
                "rule": "G7 usable-observation floor: report, do not pass/fail",
            }
        },
        "scientific_validation": {
            "performed": False,
            "reason": (
                "No reference labels: no accuracy, national or causal claim is made from this "
                "stack; wet classification is not part of Task 27."
            ),
        },
        "openeo_exports": {
            "route": "direct_cdse_openeo",
            "s2_job_id": s2_step_state.get("job_id"),
            "s2_graph_sha256": graph_shas["s2_fallback"],
            "s1_job_ids": {
                s1_step_id(day): s1_per_date[day]["step_state"].get("job_id")
                for day in S1_EXPECTED_DATES
            },
            "s1_graph_sha256s": {
                s1_step_id(day): graph_shas[s1_step_id(day)]
                for day in S1_EXPECTED_DATES
            },
            "s1_legacy_reference_graph_sha256": graph_shas["legacy_s1_reference"],
            "s1_jobs_sequential_single_active": True,
            "export_policy": "AOI-clipped derived GeoTIFFs only; no full scene downloaded",
            "warnings": {
                "s2_fallback": list(s2_validation.get("warnings") or []),
                "s1_per_date": {
                    s1_step_id(day): list(s1_per_date[day]["validation"].get("warnings") or [])
                    for day in S1_EXPECTED_DATES
                },
                "s1_aggregate": list(s1_validation.get("warnings") or []),
            },
        },
    }
    limitations = [
        "One cell in one approved window: no accuracy, validation, national or causal claim "
        "is made from this stack; observed water is not a validated ecosystem classification "
        "and the six-class legend is unchanged.",
        "The engineering water class is an unfitted diagnostic (VV < -17 dB) produced only "
        "for route agreement; it is not validated and is not filtered.",
        "The G7 usable-observation floor is a report-only flag here; the wet window fails the "
        "Sentinel-2 floor (1 acquisition, 1 bin) because the only approved optical fallback "
        "(S2A 2018-10-27) is 57.97 percent cloudy, and no wet-season classification is fitted.",
    ] + [item for item in LIMITATIONS if item not in (
        "One cell in one approved window: no accuracy, validation, national or causal claim is made from this stack; observed water is not a validated ecosystem classification and the six-class legend is unchanged.",
        "The engineering water class is an unfitted diagnostic (VV < -17 dB) recorded for route comparison only; it is not a validated product and is not filtered.",
        "The only approved optical fallback (S2A 2018-10-27) is 57.97 percent cloudy, so the G7 Sentinel-2 usable-observation floor (minimum 3 acquisitions and 2 half-month bins) is not met by this wet window; it remains a report-only flag.",
    )]
    manifest = {
        "schema_version": 1,
        "cell_id": CELL_ID,
        "stage": "observation_stack",
        "generated_at_utc": generated_at_utc or _now(),
        "window": {
            "start_inclusive": WINDOW_START.isoformat(),
            "end_inclusive": WINDOW_END_INCLUSIVE.isoformat(),
            "end_exclusive": WINDOW_END_EXCLUSIVE.isoformat(),
            "bin_rule": (
                "half-month bins: days 1-15 (half 0) and 16-end (half 1) of each month "
                "inside the window"
            ),
        },
        "recipe": {
            "target_grid": grid.as_dict(),
            "aoi_bounds_wgs84": list(AOI_WGS84),
            "aoi_source": (
                "docs/datasets/task25_PILOT-OBU-2018-WET_manual_download_register.md "
                "(frozen pilot AOI OBU, Tasks 20-22)"
            ),
            "aoi_mask_rule": "pixel centre inside AOI bounds (positive-area pixels)",
            "compositing": {
                "in_bin": "median of the supported acquisitions in the bin",
                "across_bins": (
                    "equal-weight median over bins with at least one supported acquisition"
                ),
                "missing": (
                    "encoded as NaN in the rasters and counted explicitly in "
                    "observation_support_20m.tif"
                ),
                "optical": "indices computed per acquisition, then summarised exactly like the bands",
                "radar": "combined in linear gamma nought and converted to dB once, at the end",
                "methodology": (
                    "docs/reports/unified_optical_sar_methodology_proposal.md sections 2, 4 and 5"
                ),
            },
            "optical": {
                "chain": (
                    "openEO export: reflectance averaged to 20 m, SCL nearest, accepted-SCL valid "
                    "fraction averaged, exact AOI clip; assembled with SCL rejected classes "
                    f"{sorted(optical.REJECT_SCL)} plus null {optical.SCL_NULL}, joint valid "
                    f"support >= {optical.MIN_VALID_FRACTION}, NDWI/MNDWI/NDVI on the jointly "
                    "valid mask"
                ),
                "primary_date_source": "openEO export s2_fallback (S2A 2018-10-27, tile T32NMM)",
                "valid_fraction_note": (
                    "a single accepted-SCL fraction is replicated across all six bands; there is "
                    "no per-band DN != 0 mask on the openEO route"
                ),
            },
            "radar": {
                "source": (
                    "openEO exports from ten sequential single-date s1_<yyyymmdd> jobs: "
                    "sar_backscatter gamma0-terrain with COPERNICUS_30 and noise_removal=True, "
                    "bilinear resample to 20 m EPSG:6933, exact AOI clip"
                ),
                "note": (
                    "the backend RTC implementation, DEM (COPERNICUS_30 v5.52, 2010-2015) and "
                    "noise-removal algorithm differ from the local sarsen/GLO-30 route"
                ),
            },
            "stop_point": STOPPED_AT,
            "classification_note": CLASSIFICATION_NOTE,
        },
        "sources": sources,
        "observations": observations,
        "per_date": per_date,
        "g7_assessment": g7_assessment,
        "qc": qc,
        "outputs": outputs,
        "storage": {
            "staged_bytes": staged_bytes,
            "processed_bytes": processed_bytes,
            "cell_total_bytes": staged_bytes + processed_bytes,
            "per_cell_limit_bytes": PER_CELL_LIMIT_BYTES,
            "aggregate_used_bytes": ledger.used_bytes,
            "aggregate_limit_bytes": ledger.limit_bytes,
            "hard_filesystem_cap_enforced": False,
            "note": (
                "No hard filesystem cap exists on this host: the fixed-volume option was "
                "abandoned by decision. Enforcement is repo-side (per-cell guard, aggregate "
                "ledger, disk-free checks) only."
            ),
        },
        "limitations": limitations,
    }
    if write_manifest:
        _write_json(root_path / STACK_MANIFEST_REL, manifest)
    if log is not None:
        log(
            f"assemble: wrote {len(outputs)} rasters to {PROCESSED_REL} and manifest "
            f"{STACK_MANIFEST_REL} ({processed_bytes} processed bytes)"
        )
    return manifest


def verify_feature_compatibility(
    root: str | Path, manifest: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Verify the wet stack against the classification/mapping stack contract.

    Reuses the unmodified ``pilot.classification.features`` helpers
    (``_stack_grid``, ``_verify_grid``, ``_read_stack_outputs``) with the wet
    band mapping.  It does **not** call ``build_feature_frame``: that function
    is dry-season pinned (hard-coded cell id, dry band mapping and DEM) and
    requires every feature to be finite inside the AOI, which the cloudy
    approved wet optical scene cannot satisfy.
    """
    root_path = Path(root)
    if manifest is None:
        manifest_path = root_path / STACK_MANIFEST_REL
        if not manifest_path.is_file():
            raise OpenEOWetWorkflowError(f"Wet stack manifest missing: {manifest_path}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("cell_id") != CELL_ID:
        raise OpenEOWetWorkflowError(
            f"Wet stack manifest cell_id {manifest.get('cell_id')!r} != {CELL_ID!r}."
        )
    spec = classification_features._stack_grid(manifest)
    grid, _mask = frozen_geometry()
    checks: dict[str, bool] = {}
    checks["crs"] = spec.crs == TARGET_CRS
    checks["width"] = spec.width == GRID_WIDTH
    checks["height"] = spec.height == GRID_HEIGHT
    checks["aoi_pixels"] = spec.aoi_pixels == AOI_PIXELS
    checks["transform"] = tuple(spec.transform)[:6] == tuple(GRID_TRANSFORM)
    # Every raster the manifest records must sit on the frozen lattice.
    lattice_ok = True
    manifest_records = {str(rec.get("path", "")).replace("\\", "/"): rec for rec in manifest.get("outputs") or []}
    if len(manifest_records) != 38:
        lattice_ok = False
    for rel, rec in manifest_records.items():
        path = root_path / rel
        try:
            classification_features._verify_grid(spec, path, rel)
        except classification_features.ProcessingError:
            lattice_ok = False
        if path.is_file():
            digest = hash_file(path)
            if digest != rec.get("sha256"):
                lattice_ok = False
    checks["all_manifest_outputs_on_frozen_lattice_and_sha256_match"] = lattice_ok
    # Read the feature contract through the unmodified reader with the wet mapping.
    original = classification_features._FEATURE_BANDS
    try:
        classification_features._FEATURE_BANDS = dict(WET_FEATURE_BANDS)
        arrays, digests = classification_features._read_stack_outputs(
            root_path, manifest, spec
        )
    finally:
        classification_features._FEATURE_BANDS = original
    expected_columns = (
        list(scoring.OPTICAL_FEATURES)
        + ["VV_dB", "VH_dB"]
        + ["optical_acquisitions", "optical_bins", "radar_acquisitions", "radar_bins"]
        + ["engineering_water_class", "SCL", "dark_flag", "joint_valid", "in_aoi"]
    )
    checks["feature_columns_present"] = all(name in arrays for name in expected_columns)
    checks["shapes_match_frozen_grid"] = all(
        tuple(array.shape) == (GRID_HEIGHT, GRID_WIDTH) for array in arrays.values()
    )
    # Band counts recorded in the manifest match the raster headers.
    band_counts_ok = True
    for rel, (_label, band_names) in WET_FEATURE_BANDS.items():
        rec = manifest_records.get(rel)
        if rec is None or len(rec.get("bands") or []) != len(band_names):
            band_counts_ok = False
            continue
        with rasterio.open(root_path / rel) as ds:
            if int(ds.count) != len(band_names):
                band_counts_ok = False
    checks["band_counts_match_contract"] = band_counts_ok
    in_aoi = arrays["in_aoi"] > 0
    checks["aoi_mask_pixels"] = int(in_aoi.sum()) == AOI_PIXELS
    checks["joint_valid_not_all_false"] = bool((arrays["joint_valid"] > 0).any())
    finite_optical = int(np.isfinite(arrays["NDWI"][in_aoi]).sum())
    return {
        "cell_id": CELL_ID,
        "passed": all(checks.values()),
        "checks": checks,
        "digests": digests,
        "grid": spec.describe(),
        "feature_columns_expected": expected_columns,
        "finite_ndwi_pixels_in_aoi": finite_optical,
        "build_feature_frame_executed": False,
        "build_feature_frame_note": (
            "pilot.classification.features.build_feature_frame is dry-season pinned and requires "
            "a dry manifest and a finite feature frame inside the entire AOI; the wet stack "
            "reuses _stack_grid/_verify_grid/_read_stack_outputs unchanged and is layout- and "
            "digest-compatible, while the cloudy wet optical scene leaves NaN pixels inside the "
            "AOI by design."
        ),
    }


# ---------------------------------------------------------------------------
# Workflow runner and status
# ---------------------------------------------------------------------------


def _step_execution_summary(step_state: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "status": step_state.get("status"),
        "attempts": step_state.get("attempts", 0),
        "attempt": step_state.get("attempt"),
        "job_id": step_state.get("job_id"),
        "accepted_dir": step_state.get("accepted_dir"),
        "rejected_dir": step_state.get("rejected_dir"),
        "last_error": step_state.get("last_error"),
    }


def run_wet_openeo(
    root: str | Path = ".",
    *,
    approve_remote: bool = False,
    adapter: RemoteAdapter | None = None,
    specs: Sequence[Mapping[str, Any]] | None = None,
    plan: Mapping[str, Any] | None = None,
    max_attempts: int = 2,
    poll_interval: float = 15.0,
    max_wait_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    log: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Run (or resume) the direct CDSE openEO wet-season workflow.

    Raises :class:`RemoteApprovalRequired` before any remote call, state write
    or job creation unless ``approve_remote=True``.  With approval, reuses an
    accepted S2 export (or submits it once if absent) and then runs the ten
    single-date S1 remote steps sequentially (one active job at a time, at most
    ``max_attempts`` independent attempts per date, stopping at the first date
    that exhausts its budget); validates the exports and the ten-date S1
    aggregate, assembles the frozen observation stack and verifies
    classification/mapping compatibility.
    """
    root_path = Path(root)
    _require_remote_approval(bool(approve_remote))
    if int(max_attempts) < 1:
        raise ValueError("max_attempts must be at least 1.")
    if (root_path / LOCK_REL).exists():
        raise ActiveJobError(
            f"Single-job lock {LOCK_REL} already exists; one active job is allowed."
        )
    # Offline gates re-run every time; they perform no remote calls and no state writes.
    preflight = run_preflight(root_path, remote=False, specs=specs)
    if not preflight["all_offline_gates_passed"]:
        raise OpenEOWetWorkflowError(
            "Offline preflight gates failed; refusing remote execution: "
            + ", ".join(preflight["failed_gates"])
        )
    pins = load_pinned_products(root_path, specs=specs)
    if not pins:  # pragma: no cover - load_pinned_products already enforces this
        raise ProductMismatchError("Pinned product list is empty.")
    if plan is None:
        plan = plan_wet_processing(root_path, specs=specs, include_state=False)
    steps_by_id = {str(step["id"]): step for step in plan["steps"]}

    state = load_state(root_path)
    state["remote_execution_approved"] = True
    pre_state = state["steps"]["preflight"]
    pre_state.update(
        status="complete",
        attempts=max(1, int(pre_state.get("attempts") or 0)),
        completed_at_utc=_now(),
        mode="offline",
        gates_total=preflight["gates_total"],
        gates_passed=preflight["gates_passed"],
        all_offline_gates_passed=True,
        failed_gates=list(preflight["failed_gates"]),
    )
    _history(
        state,
        "preflight",
        "offline_gates_passed",
        {"gates_total": preflight["gates_total"], "gates_passed": preflight["gates_passed"]},
    )
    save_state(root_path, state)
    _write_json(root_path / PREFLIGHT_STATE_REL, preflight)
    _log_line(
        root_path,
        "preflight",
        1,
        f"offline preflight passed {preflight['gates_passed']}/{preflight['gates_total']} gates; "
        "remote execution explicitly approved via --approve-remote",
        log,
    )

    owned = False
    if adapter is None:
        adapter = OpenEOClientAdapter(root_path)
        owned = True
    result: dict[str, Any] = {
        "ok": False,
        "cell_id": CELL_ID,
        "state_file": STATE_REL,
        "approval": {
            "approve_remote": True,
            "billable_operations_authorised": [dict(op) for op in BILLABLE_OPERATIONS],
        },
        "steps": {},
    }
    try:
        for step_id in REMOTE_STEP_IDS:
            step = steps_by_id[step_id]
            st = state["steps"][step_id]
            if st.get("status") == "complete":
                _recheck_step_complete(root_path, step_id, st)
                attempt = max(1, int(st.get("attempt") or 1))
                _log_line(
                    root_path,
                    step_id,
                    attempt,
                    f"step already complete: accepted export {st.get('accepted_dir')} re-validated "
                    "and re-hashed (no new remote job)",
                    log,
                )
                result["steps"][step_id] = _step_execution_summary(st)
                continue
            try:
                with SingleJobLock(root_path / LOCK_REL):
                    st = _remote_step_locked(
                        root_path,
                        step,
                        state,
                        adapter,
                        max_attempts=int(max_attempts),
                        poll_interval=float(poll_interval),
                        max_wait_seconds=float(max_wait_seconds),
                        sleep=sleep,
                        clock=clock,
                        log=log,
                    )
            except ConcurrentJobError as exc:
                raise ActiveJobError(
                    f"Single-job lock {LOCK_REL} is already held; one active job is allowed: {exc}"
                ) from exc
            result["steps"][step_id] = _step_execution_summary(st)

        # --- local step: validate_exports ----------------------------------
        val_state = state["steps"]["validate_exports"]
        val_state["attempts"] = int(val_state.get("attempts") or 0) + 1
        try:
            validation = validate_exports_step(root_path, state, write=True, log=log)
            val_state.update(
                status="complete",
                completed_at_utc=_now(),
                validation_path=VALIDATION_REL,
                validation_sha256=hash_file(root_path / VALIDATION_REL),
                last_error=None,
                steps_summary={
                    sid: {
                        "job_id": entry.get("job_id"),
                        "attempt": entry.get("attempt"),
                        "accepted_dir": entry.get("accepted_dir"),
                        "files": len(entry["validation"]["files"]),
                    }
                    for sid, entry in validation["steps"].items()
                },
            )
            _history(state, "validate_exports", "complete", val_state["steps_summary"])
            save_state(root_path, state)
            _log_line(
                root_path,
                "validate_exports",
                val_state["attempts"],
                "all 11 accepted exports (S2 + ten single-date S1) re-validated, the ten-date "
                "S1 aggregate gate passed, and " + VALIDATION_REL + " written",
                log,
            )
            result["validation"] = {
                "path": VALIDATION_REL,
                "sha256": val_state["validation_sha256"],
                "steps": val_state["steps_summary"],
            }
            result["steps"]["validate_exports"] = _step_execution_summary(val_state)
        except Exception as exc:
            val_state.update(
                status="failed",
                last_error=sanitize_text(exc),
                failed_at_utc=_now(),
            )
            _history(state, "validate_exports", "failed", {"error": val_state["last_error"]})
            save_state(root_path, state)
            _log_line(
                root_path,
                "validate_exports",
                val_state["attempts"],
                f"FAILED: {val_state['last_error']}",
                log,
            )
            raise

        # --- local step: assemble ------------------------------------------
        asm_state = state["steps"]["assemble"]
        asm_state["attempts"] = int(asm_state.get("attempts") or 0) + 1
        try:
            manifest = assemble_wet_stack(
                root_path, state, specs=specs, write_manifest=True, log=log
            )
            compatibility = verify_feature_compatibility(root_path, manifest)
            if not compatibility["passed"]:
                failed = [k for k, v in compatibility["checks"].items() if not v]
                raise OpenEOWetWorkflowError(
                    "Wet stack failed classification/mapping compatibility checks: "
                    + ", ".join(failed)
                )
            manifest_sha = hash_file(root_path / STACK_MANIFEST_REL)
            asm_state.update(
                status="complete",
                completed_at_utc=_now(),
                manifest=STACK_MANIFEST_REL,
                manifest_sha256=manifest_sha,
                outputs=len(manifest["outputs"]),
                last_error=None,
                feature_compatibility={
                    "passed": True,
                    "checks": compatibility["checks"],
                    "grid": compatibility["grid"],
                    "finite_ndwi_pixels_in_aoi": compatibility["finite_ndwi_pixels_in_aoi"],
                    "build_feature_frame_executed": False,
                },
                classification_performed=False,
            )
            _history(
                state,
                "assemble",
                "complete",
                {"manifest": STACK_MANIFEST_REL, "sha256": manifest_sha, "outputs": len(manifest["outputs"])},
            )
            save_state(root_path, state)
            _log_line(
                root_path,
                "assemble",
                asm_state["attempts"],
                f"manifest {STACK_MANIFEST_REL} written and feature compatibility verified "
                f"({len(manifest['outputs'])} outputs); wet classification not performed",
                log,
            )
            result["manifest"] = {
                "path": STACK_MANIFEST_REL,
                "sha256": manifest_sha,
                "outputs": len(manifest["outputs"]),
                "g7_cell_sufficient": {
                    sensor: manifest["observations"][sensor]["sufficient"]
                    for sensor in ("S2", "S1")
                },
                "cell_ready_for_paired_route_comparison": manifest["g7_assessment"][
                    "cell_ready_for_paired_route_comparison"
                ],
                "engineering_water_class_counts": manifest["g7_assessment"][
                    "engineering_water_class"
                ]["pixels_in_aoi"],
            }
            result["feature_compatibility"] = compatibility
            result["steps"]["assemble"] = _step_execution_summary(asm_state)
        except Exception as exc:
            asm_state.update(
                status="failed",
                last_error=sanitize_text(exc),
                failed_at_utc=_now(),
            )
            _history(state, "assemble", "failed", {"error": asm_state["last_error"]})
            save_state(root_path, state)
            _log_line(
                root_path,
                "assemble",
                asm_state["attempts"],
                f"FAILED: {asm_state['last_error']}",
                log,
            )
            raise

        result["ok"] = True
        result["stopped_at"] = STOPPED_AT
        result["active_job"] = state.get("active_job")
        result["legacy_s1_stack"] = legacy_s1_stack_summary(state)
        return result
    finally:
        if owned:
            try:
                adapter.close()
            except Exception:  # noqa: BLE001
                pass


def status_wet_openeo(
    root: str | Path = ".",
    *,
    check_remote: bool = False,
    adapter: RemoteAdapter | None = None,
    specs: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Read-only status report of the persistent workflow state."""
    root_path = Path(root)
    state = load_state(root_path)
    plan = plan_wet_processing(root_path, specs=specs, include_state=True)
    steps: list[dict[str, Any]] = []
    for step in plan["steps"]:
        step_id = str(step["id"])
        st = state["steps"].get(step_id) or {}
        steps.append(
            {
                "order": step["order"],
                "id": step_id,
                "stage": step["stage"],
                "status": _step_status_from_state(state, step_id),
                "raw_status": st.get("status", "pending"),
                "attempts": st.get("attempts", 0),
                "attempt": st.get("attempt"),
                "job_id": st.get("job_id"),
                "accepted_dir": st.get("accepted_dir"),
                "last_error": st.get("last_error"),
                "requires_remote_execution": bool(step.get("requires_remote_execution")),
                "approval_required": bool(step.get("approval_required")),
            }
        )
    completed = all(item["status"] == "complete" for item in steps)
    active = state.get("active_job")
    if completed:
        next_action = "complete: verified wet observation stack assembled; wet classification not performed"
    elif active:
        next_action = (
            f"resume: active remote job {active.get('job_id')} for {active.get('step')} "
            f"(status {active.get('status')}); rerun --run --approve-remote to adopt and poll it"
        )
    else:
        pending = [item["id"] for item in steps if item["status"] != "complete"]
        next_action = f"next pending step: {pending[0] if pending else 'none'}"
    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "task": TASK,
        "cell_id": CELL_ID,
        "state_file": STATE_REL,
        "state_exists": state_path(root_path).is_file(),
        "updated_at_utc": state.get("updated_at_utc"),
        "active_job": active,
        "legacy_s1_stack": legacy_s1_stack_summary(state),
        "completed": completed,
        "remote_execution_approved": bool(state.get("remote_execution_approved")),
        "steps": steps,
        "next_action": next_action,
        "stopped_at": STOPPED_AT,
        "remote": None,
    }
    if check_remote:
        owned = False
        owned_adapter = adapter
        if owned_adapter is None:
            owned_adapter = OpenEOClientAdapter(root_path)
            owned = True
        try:
            try:
                jobs = owned_adapter.list_jobs()
                active_remote = [
                    {"id": j.get("id"), "status": j.get("status")}
                    for j in jobs
                    if str(j.get("status")) in ACTIVE_JOB_STATUSES
                ]
                report["remote"] = {
                    "checked": True,
                    "jobs_total": len(jobs),
                    "active_jobs": active_remote,
                    "jobs": jobs[:20],
                    "read_only": True,
                }
            except Exception as exc:  # noqa: BLE001
                report["remote"] = {
                    "checked": False,
                    "error": sanitize_text(exc),
                    "read_only": True,
                }
        finally:
            if owned:
                try:
                    owned_adapter.close()
                except Exception:  # noqa: BLE001
                    pass
    return report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _print_plan_text(plan: Mapping[str, Any]) -> None:
    print(_ascii(f"Task 27 openEO wet-season workflow plan: {plan['cell_id']}"))
    print(_ascii(f"  window: {plan['window']['start_inclusive']}..{plan['window']['end_inclusive']}"))
    grid = plan["frozen_grid"]
    print(
        _ascii(
            f"  grid: {grid['crs']} {grid['width']}x{grid['height']} @ {grid['resolution_m']} m, "
            f"AOI pixels {grid['aoi_pixels']}"
        )
    )
    print(
        _ascii(
            f"  pinned products: {plan['products']['count']} "
            f"(S1 {len(plan['products']['S1'])}, S2 {len(plan['products']['S2'])})"
        )
    )
    for step in plan["steps"]:
        remote = "remote" if step.get("requires_remote_execution") else "local"
        approval = " approval=--approve-remote" if step.get("approval_required") else ""
        print(
            _ascii(
                f"  [{step['order']}] {step['id']} ({remote},{approval or ' no approval'}) "
                f"status={step['status']} sha256={step.get('graph_sha256', '-')[:12]}"
            )
        )
    legacy = plan.get("legacy_s1_reference")
    if legacy:
        print(
            _ascii(
                f"  legacy reference (not submitted): {legacy['step_id']} "
                f"sha256={legacy['graph_sha256']}"
            )
        )
    print(_ascii(f"  stopped at: {plan['stopped_at']}"))


def _print_status_text(report: Mapping[str, Any]) -> None:
    print(_ascii(f"Task 27 openEO wet-season workflow status: {report['cell_id']}"))
    print(_ascii(f"  state file: {report['state_file']} (exists={report['state_exists']})"))
    print(_ascii(f"  active job: {report['active_job']}"))
    for step in report["steps"]:
        job = f" job={step['job_id']}" if step.get("job_id") else ""
        err = f" error={step['last_error']}" if step.get("last_error") else ""
        print(
            _ascii(
                f"  [{step['order']}] {step['id']}: {step['status']} "
                f"(attempts={step['attempts']}{job}){err}"
            )
        )
    legacy = report.get("legacy_s1_stack")
    if legacy:
        print(
            _ascii(
                f"  legacy s1_stack record (read-only, never submitted): "
                f"status={legacy.get('status')} attempts={legacy.get('attempts')} "
                f"job_history={legacy.get('job_history_entries')}"
            )
        )
    if report.get("remote") is not None:
        remote = report["remote"]
        if remote.get("checked"):
            print(
                _ascii(
                    f"  remote jobs: {remote['jobs_total']} total, "
                    f"active={len(remote['active_jobs'])} (read-only)"
                )
            )
        else:
            print(_ascii(f"  remote jobs check failed: {remote.get('error')}"))
    print(_ascii(f"  next: {report['next_action']}"))


def _print_preflight_text(report: Mapping[str, Any]) -> None:
    print(_ascii(f"Task 27 openEO wet-season preflight ({report['mode']})"))
    for gate in report["gates"]:
        print(
            _ascii(
                f"  [{'PASS' if gate['passed'] else 'FAIL'}] {gate['category']}/{gate['id']}"
            )
        )
    print(
        _ascii(
            f"  gates: {report['gates_passed']}/{report['gates_total']} passed; "
            f"all_passed={report['all_passed']}; jobs_created={report['jobs_created']}; "
            f"submission_performed={report['submission_performed']}"
        )
    )
    if report["failed_gates"]:
        print(_ascii("  failed: " + ", ".join(report["failed_gates"])))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m pilot.processing.openeo_wet_workflow",
        description=(
            "Task 27: direct CDSE openEO wet-season workflow (plan/status/preflight/run). "
            "Billable remote execution requires --run --approve-remote."
        ),
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true", help="print the deterministic workflow plan")
    mode.add_argument("--status", action="store_true", help="print persistent workflow status")
    mode.add_argument(
        "--preflight",
        action="store_true",
        help="run offline gates; with --remote also read-only remote gates and POST /validation",
    )
    mode.add_argument(
        "--run",
        action="store_true",
        help="run or resume the workflow (refuses before any remote call without --approve-remote)",
    )
    parser.add_argument("--root", default=".", help="repository root (default: current directory)")
    parser.add_argument(
        "--remote",
        action="store_true",
        help="with --preflight: authenticated read-only remote checks (no job is created); with --status: read-only GET /jobs",
    )
    parser.add_argument(
        "--approve-remote",
        action="store_true",
        help="explicitly authorise the billable remote operations POST /jobs, POST /jobs/{id}/results and results download",
    )
    parser.add_argument("--json", action="store_true", help="print the machine-readable JSON document")
    parser.add_argument("--plan-out", default=None, help="write the plan JSON to this path")
    parser.add_argument("--preflight-out", default=None, help="write the preflight JSON to this path")
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=2,
        help=(
            "maximum attempts per remote step; each of the ten S1 dates and s2_fallback "
            "has its own independent budget"
        ),
    )
    parser.add_argument("--poll-seconds", type=float, default=15.0, help="job polling interval in seconds")
    parser.add_argument(
        "--max-wait-seconds",
        type=float,
        default=0.0,
        help="maximum seconds to poll per run (0 = wait until terminal); on timeout state is saved and a rerun resumes",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.root)
    try:
        if args.plan:
            plan = plan_wet_processing(root, include_state=True)
            if args.plan_out:
                target = Path(args.plan_out)
                if not target.is_absolute():
                    target = root / target
                _write_json(target, plan)
            if args.json:
                print(_ascii(json.dumps(plan, indent=2, sort_keys=True)))
            else:
                _print_plan_text(plan)
            return 0
        if args.status:
            report = status_wet_openeo(root, check_remote=bool(args.remote))
            if args.json:
                print(_ascii(json.dumps(report, indent=2, sort_keys=True)))
            else:
                _print_status_text(report)
            return 0
        if args.preflight:
            report = run_preflight(
                root,
                remote=bool(args.remote),
                write_path=args.preflight_out,
            )
            if args.json:
                print(_ascii(json.dumps(report, indent=2, sort_keys=True)))
            else:
                _print_preflight_text(report)
            return 0 if report["all_passed"] else 1
        if args.run:
            try:
                result = run_wet_openeo(
                    root,
                    approve_remote=bool(args.approve_remote),
                    max_attempts=int(args.max_attempts),
                    poll_interval=float(args.poll_seconds),
                    max_wait_seconds=float(args.max_wait_seconds),
                )
            except RemoteApprovalRequired as exc:
                print(_ascii("REFUSED: " + str(exc)))
                return 2
            except JobPendingError as exc:
                print(_ascii("PENDING: " + str(exc)))
                return 3
            if args.json:
                print(_ascii(json.dumps(result, indent=2, sort_keys=True)))
            else:
                print(_ascii(f"Task 27 openEO wet-season workflow: ok={result['ok']}"))
                for step_id, info in result["steps"].items():
                    print(
                        _ascii(
                            f"  {step_id}: {info['status']} job={info.get('job_id')} "
                            f"accepted={info.get('accepted_dir')}"
                        )
                    )
                print(_ascii(f"  manifest: {result['manifest']['path']} ({result['manifest']['outputs']} outputs)"))
                print(_ascii(f"  stopped at: {result['stopped_at']}"))
            return 0 if result.get("ok") else 1
        parser.print_usage()
        return 2
    except OpenEOWetWorkflowError as exc:
        if args.json:
            print(_ascii(json.dumps({"ok": False, "error": type(exc).__name__, "message": sanitize_text(exc)})))
        else:
            print(_ascii(f"ERROR: {type(exc).__name__}: {sanitize_text(exc)}"))
        return 1
    except (OSError, ValueError) as exc:
        if args.json:
            print(_ascii(json.dumps({"ok": False, "error": type(exc).__name__, "message": sanitize_text(exc)})))
        else:
            print(_ascii(f"ERROR: {type(exc).__name__}: {sanitize_text(exc)}"))
        return 1


__all__ = [
    "ActiveJobError",
    "BILLABLE_OPERATIONS",
    "CELL_ID",
    "ExportValidationError",
    "GraphValidationError",
    "JobPendingError",
    "OpenEOClientAdapter",
    "OpenEOWetWorkflowError",
    "PINNED_PRODUCTS",
    "ProductMismatchError",
    "RemoteAdapter",
    "RemoteApprovalRequired",
    "RemoteAuthError",
    "RemoteBackendError",
    "RemoteJobFailed",
    "StateError",
    "LEGACY_S1_GRAPH_SHA256",
    "LEGACY_S1_STEP_ID",
    "REMOTE_STEP_IDS",
    "S1_ACCEPTED_VIEW_REL",
    "S1_DATE_STEP_IDS",
    "S1_DAY_BY_STEP_ID",
    "S2_GRAPH_SHA256",
    "STATE_SCHEMA_VERSION",
    "assemble_wet_stack",
    "build_graphs",
    "build_s1_date_graph",
    "build_s1_graph",
    "build_s2_graph",
    "canonical_graph_sha256",
    "expected_stack_outputs",
    "frozen_geometry",
    "legacy_s1_stack_record",
    "legacy_s1_stack_summary",
    "load_pinned_products",
    "main",
    "materialize_s1_combined_view",
    "plan_wet_processing",
    "run_preflight",
    "run_wet_openeo",
    "s1_date_step_map",
    "s1_date_temporal_extent",
    "s1_step_id",
    "sanitize_text",
    "status_wet_openeo",
    "validate_export_dir",
    "validate_exports_step",
    "validate_s1_export",
    "validate_s1_single_export",
    "validate_s2_export",
    "verify_feature_compatibility",
    "verify_register_products",
    "verify_stac_item",
]


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())




