"""OBU spatially balanced, unlabelled reference-candidate frame (Task 37).

The frame is a **candidate search design**, not a set of reference labels.  It
uses only independent geographic context - the existing Copernicus GLO-30 DEM
on the frozen 20 m EPSG:6933 lattice - to (a) derive terrain context and (b)
sample candidate sites for the six evidence-collection targets.  No existing
reference row, model prediction, classifier output, engineering-water diagnostic
or S1/S2 index is used to select or label a candidate.

Design summary
--------------
* AOI pixels are partitioned into a 5 x 5 grid of macro-blocks (25 spatial
  strata).
* Each of six target search strata has an explicit terrain-context eligibility
  rule grounded in the kind of evidence the class needs, not in a label.
* One candidate is drawn uniformly from the eligible pixels of each
  (target, macro-block) cell, using a fixed seed.  When a pixel has already
  been drawn for an earlier target, it is removed before the next draw, and
  the conditional inclusion probability ``1 / remaining eligible pixels`` is
  recorded for every selected candidate.
* Every row stays unlabelled: ``ecosystem_class = 0`` (withheld),
  ``label_status = unlabelled``, evidence fields empty, and
  ``inclusion_decision = pending``.
* A provisional train/validation/buffer assignment is computed with the frozen
  contiguous-block ``spatial_partition`` rule (20 px blocks, 30 % validation,
  seed 20180331, one-block buffer).  The final register partition is computed
  only after independent reference evidence is actually collected and included.

The D8 flow-accumulation channel and distance fields are terrain derivatives
used only for candidate stratification.  They are not authoritative
hydrography, are not labels, and never satisfy a class evidence requirement.
"""

from __future__ import annotations

import csv
import heapq
import math
import random
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from scipy import ndimage

from pilot.classification.legend import (
    CLASS_NODATA,
    CLASS_WITHHELD,
    EcosystemClass,
    PERMANENCE_NODATA,
)
from pilot.classification.samples import (
    ReferenceSample,
    spatial_partition,
)

FRAME_SCHEMA_VERSION = "task37_obu_spatial_sampling_frame_v1"
CANDIDATE_SCHEMA_VERSION = "task37_reference_candidate_register_v1"
CELL_ID = "PILOT-OBU-2018-WET"

GRID_WIDTH = 437
GRID_HEIGHT = 575
GRID_TRANSFORM = (20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)
PIXEL_AREA_M2 = 400.0

FRAME_SEED = 20180331
MACROBLOCK_ROWS = 5
MACROBLOCK_COLS = 5
BLOCK_SIZE = 20
VAL_FRACTION = 0.30
BUFFER_BLOCKS = 1

SMOOTH_SIGMA_PX = 8.0
DRAINAGE_ACCUMULATION_THRESHOLD = 500.0

CLASS_ORDER: tuple[int, ...] = tuple(int(cls) for cls in EcosystemClass)

#: Candidate target search stratum -> required independent evidence before a
#: row could ever become a reference sample.  These are requirements, not
#: descriptions of evidence already held.
CLASS_EVIDENCE_REQUIREMENTS: Mapping[int, Mapping[str, str]] = {
    1: {
        "target_name": "River and stream ecosystems",
        "required_independent_evidence": (
            "Independent hydrography or dated higher-resolution imagery showing "
            "a connected channel network with upstream/downstream continuity, "
            "confined banks and channel geometry."
        ),
        "minimum_source": (
            "authoritative hydrography layer, published river-network map, "
            "dated VHR imagery interpretation, or field/photo record"
        ),
        "insufficient_alone": (
            "terrain drainage proxy, engineering-water diagnostic, S1/S2 index "
            "threshold or this frame's target stratum"
        ),
    },
    2: {
        "target_name": "Natural lakes and ponds",
        "required_independent_evidence": (
            "Independent evidence of standing water in a closed natural basin "
            "plus natural origin: no dam, embankment or engineered impoundment."
        ),
        "minimum_source": (
            "published lake/pond inventory, dated VHR shoreline and basin "
            "interpretation, hydrological or geomorphological field record, "
            "or authoritative absence-of-works record"
        ),
        "insufficient_alone": (
            "standing-water spectral/radar response, terrain depression, or "
            "neighbouring reservoir absence inferred only from this workflow"
        ),
    },
    3: {
        "target_name": "Reservoirs and artificial freshwater impoundments",
        "required_independent_evidence": (
            "Independent record or image of an engineered impoundment: dam, "
            "embankment, weir or constructed basin controlling the water body."
        ),
        "minimum_source": (
            "authoritative dam/reservoir register, licensed VHR imagery of the "
            "structure, infrastructure record, or field verification"
        ),
        "insufficient_alone": (
            "standing-water or valley-floor candidate context; impoundment "
            "origin must never be inferred from water presence alone"
        ),
    },
    4: {
        "target_name": "Freshwater marshes",
        "required_independent_evidence": (
            "Independent evidence of non-forested herbaceous wetland vegetation "
            "with shallow seasonal inundation or saturated hydric soils."
        ),
        "minimum_source": (
            "authoritative wetland/land-cover map plus dated imagery, wetland "
            "vegetation plot or field/photo record"
        ),
        "insufficient_alone": (
            "wet/dry radar water signal, dry optical vegetation index, or "
            "flat-valley terrain context"
        ),
    },
    5: {
        "target_name": "Freshwater swamps and vegetated wetlands",
        "required_independent_evidence": (
            "Independent evidence of woody/forested wetland canopy over hydric "
            "soils with persistent saturation or inundation beneath canopy."
        ),
        "minimum_source": (
            "authoritative forest/wetland map, canopy-structure survey, dated "
            "VHR imagery interpretation, or field/photo record"
        ),
        "insufficient_alone": (
            "C-band radar water response, optical NDVI alone, or flat lowland "
            "terrain context"
        ),
    },
    6: {
        "target_name": "Seasonally inundated freshwater floodplains",
        "required_independent_evidence": (
            "Independent evidence of low-lying floodplain geomorphology "
            "adjacent to a drainage network together with seasonal inundation."
        ),
        "minimum_source": (
            "authoritative floodplain/geomorphology or hydrography map, "
            "multi-date dated imagery, or field/photo inundation record"
        ),
        "insufficient_alone": (
            "two-window S1 water state alone, derived drainage distance, or "
            "the proposed observed-window diagnostic"
        ),
    },
}

LICENCE_AND_RECORDING_REQUIREMENTS: Mapping[str, str] = {
    "licence": (
        "At evidence collection, record the source licence/terms and whether "
        "the interpretation may be redistributed; do not redistribute "
        "restricted imagery or attribution-only layers."
    ),
    "evidence_date": (
        "Record the actual image capture or record date (YYYY-MM-DD), not the "
        "interpretation date; a different season cannot evidence 2018 hydroperiod."
    ),
    "interpreter": (
        "Record a named person or role with a documented interpretation "
        "protocol; never a model, prediction or classifier output."
    ),
    "confidence_uncertainty": (
        "Record interpreter confidence (low|medium|high) and residual "
        "uncertainty separately from any model score."
    ),
    "exclusion": (
        "If evidence does not meet the target requirement, set exclusion "
        "reason and keep the candidate out of reference counts."
    ),
}

#: Authoritative external sources to consider at the next approved collection
#: stage.  None is downloaded or queried in Task 37; licences and access
#: terms must be checked and recorded per source before use.
RECOMMENDED_EXTERNAL_SOURCES: tuple[Mapping[str, str], ...] = (
    {
        "source": "National hydrography and hydrological records (e.g. NIHSA / OSGOF products)",
        "primary_use": "class 1 channel network and class 6 floodplain context",
        "status": "not queried or downloaded in Task 37; obtain authoritative licence/terms",
    },
    {
        "source": "HydroSHEDS / HydroRIVERS / HydroATLAS (WWF)",
        "primary_use": "coarse independent hydrography network and basin context screening",
        "status": "not queried or downloaded; coarse resolution requires dated local confirmation",
    },
    {
        "source": "Global Dam Watch database and national dam/reservoir registers",
        "primary_use": "class 3 engineered-structure and impoundment records",
        "status": "not queried or downloaded; verify completeness and licence for this AOI",
    },
    {
        "source": "Global Lakes and Wetlands Database (GLWD) / national wetland maps",
        "primary_use": "class 2 natural standing-water and classes 4-5 wetland context",
        "status": "not queried or downloaded; coarse inventory is context, never an automatic label",
    },
    {
        "source": "Copernicus Global Land Cover / ESA WorldCover",
        "primary_use": "vegetation-structure context (herbaceous vs woody) screening",
        "status": "not queried or downloaded; land-cover products are not independent reference by themselves",
    },
    {
        "source": "Licensed sub-metre to sub-3 m VHR imagery archives and field/photo records",
        "primary_use": "dated independent interpretation of all six targets",
        "status": "requires explicit acquisition approval, licensing and an interpreter protocol",
    },
)

CANDIDATE_FIELDS: tuple[str, ...] = (
    "sample_id",
    "candidate_id",
    "cell_id",
    "row",
    "col",
    "x",
    "y",
    "ecosystem_class",
    "water_permanence",
    "candidate_target_class",
    "candidate_target_name",
    "candidate_status",
    "label_status",
    "evidence_status",
    "required_independent_evidence",
    "independent_context_source",
    "context_elevation_m",
    "context_slope_deg",
    "context_valley_depth_m",
    "context_drainage_distance_px",
    "context_flow_accumulation_cells",
    "evidence_source",
    "evidence_date",
    "evidence_reference",
    "interpreter",
    "interpretation_date_utc",
    "confidence",
    "uncertainty",
    "inclusion_decision",
    "inclusion_reason",
    "exclusion_reason",
    "partition",
    "planned_partition",
    "partition_basis",
    "frame_stratum",
    "frame_macroblock_row",
    "frame_macroblock_col",
    "eligible_pixels_in_macroblock",
    "eligible_remaining_at_draw",
    "frame_inclusion_probability",
    "frame_seed",
    "notes",
)

#: Columns that may be populated only after independent evidence collection.
FUTURE_EVIDENCE_FIELDS: tuple[str, ...] = (
    "evidence_source",
    "evidence_date",
    "evidence_reference",
    "interpreter",
    "interpretation_date_utc",
    "confidence",
    "uncertainty",
)

EMPTY_AT_CANDIDATE_STAGE: Mapping[str, str] = {
    "evidence_source": "",
    "evidence_date": "",
    "evidence_reference": "",
    "interpreter": "",
    "interpretation_date_utc": "",
    "confidence": "",
    "uncertainty": "",
    "inclusion_reason": "",
    "exclusion_reason": "",
}

ELIGIBILITY_RULES: Mapping[int, str] = {
    1: (
        "within 2 px (40 m) of DEM-derived D8 drainage proxy "
        "(accumulation >= 500 cells) and slope <= 15 deg"
    ),
    2: (
        "local valley depth >= AOI 80th percentile, slope <= 5 deg, and more "
        "than 1 px from the DEM-derived drainage proxy"
    ),
    3: (
        "1-8 px from DEM-derived drainage proxy, slope <= 3 deg, valley depth "
        ">= AOI 50th percentile"
    ),
    4: (
        "slope <= 2 deg and valley depth >= AOI 50th percentile"
    ),
    5: (
        "slope <= 1.5 deg and valley depth >= AOI 75th percentile"
    ),
    6: (
        "within 6 px (120 m) of DEM-derived drainage proxy, slope <= 5 deg, "
        "valley depth >= AOI 30th percentile"
    ),
}


def _fill_dem(dem: np.ndarray) -> np.ndarray:
    """Priority-flood fill with a tiny deterministic gradient."""
    h, w = dem.shape
    filled = dem.astype(np.float64, copy=True)
    seen = np.zeros((h, w), dtype=bool)
    heap: list[tuple[float, int, int]] = []
    for r in range(h):
        for c in (0, w - 1):
            if not seen[r, c]:
                seen[r, c] = True
                heapq.heappush(heap, (float(filled[r, c]), r, c))
    for c in range(1, w - 1):
        for r in (0, h - 1):
            if not seen[r, c]:
                seen[r, c] = True
                heapq.heappush(heap, (float(filled[r, c]), r, c))
    while heap:
        elev, r, c = heapq.heappop(heap)
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                rr, cc = r + dr, c + dc
                if 0 <= rr < h and 0 <= cc < w and not seen[rr, cc]:
                    seen[rr, cc] = True
                    if filled[rr, cc] <= elev:
                        filled[rr, cc] = elev + 1e-4
                    heapq.heappush(
                        heap, (float(filled[rr, cc]), rr, cc)
                    )
    return filled


def _d8_accumulation(filled: np.ndarray) -> np.ndarray:
    """D8 flow accumulation (cells, including self) on a filled DEM."""
    h, w = filled.shape
    flat = filled.ravel()
    receivers = np.full(h * w, -1, dtype=np.int64)
    for r in range(h):
        for c in range(w):
            best_drop = 0.0
            receiver = -1
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < h and 0 <= cc < w:
                        distance = math.hypot(dr, dc)
                        drop = (
                            flat[r * w + c] - flat[rr * w + cc]
                        ) / distance
                        if drop > best_drop:
                            best_drop = drop
                            receiver = rr * w + cc
            receivers[r * w + c] = receiver
    order = np.argsort(flat)[::-1]
    accumulation = np.ones(h * w, dtype=np.float64)
    for index in order:
        receiver = receivers[index]
        if receiver >= 0:
            accumulation[receiver] += accumulation[index]
    return accumulation.reshape(h, w)


def terrain_context(
    elevation_m: np.ndarray,
    *,
    resolution_m: float = 20.0,
    smooth_sigma_px: float = SMOOTH_SIGMA_PX,
    drainage_accumulation_threshold: float = DRAINAGE_ACCUMULATION_THRESHOLD,
) -> dict[str, np.ndarray]:
    """DEM-only terrain context used for candidate stratification."""
    elev = np.asarray(elevation_m, dtype=np.float64)
    if elev.ndim != 2 or elev.size == 0:
        raise ValueError("elevation_m must be a non-empty 2-D array.")
    if not np.isfinite(elev).all():
        raise ValueError("elevation_m must be finite on the AOI lattice.")
    if resolution_m <= 0.0 or smooth_sigma_px <= 0.0:
        raise ValueError("resolution and smoothing scale must be positive.")
    gy, gx = np.gradient(elev, resolution_m, resolution_m)
    slope_deg = np.degrees(np.arctan(np.hypot(gx, gy)))
    smooth = ndimage.gaussian_filter(elev, sigma=smooth_sigma_px)
    valley_depth_m = smooth - elev
    filled = _fill_dem(elev)
    flow_accumulation = _d8_accumulation(filled)
    channel = flow_accumulation >= float(drainage_accumulation_threshold)
    drainage_distance_px = ndimage.distance_transform_edt(~channel)
    return {
        "elevation_m": elev,
        "slope_deg": slope_deg,
        "valley_depth_m": valley_depth_m,
        "flow_accumulation_cells": flow_accumulation,
        "drainage_channel_mask": channel,
        "drainage_distance_px": drainage_distance_px,
    }


def terrain_eligibility_masks(
    context: Mapping[str, np.ndarray],
    in_aoi: np.ndarray,
) -> tuple[dict[int, np.ndarray], dict[str, float]]:
    """Six target search strata from terrain context; never labels."""
    aoi = np.asarray(in_aoi, dtype=bool)
    slope = context["slope_deg"]
    valley = context["valley_depth_m"]
    distance = context["drainage_distance_px"]
    if not (aoi.shape == slope.shape == valley.shape == distance.shape):
        raise ValueError("Terrain context arrays and AOI mask must share a shape.")
    if not np.isfinite(slope).all() or not np.isfinite(valley).all():
        raise ValueError("Terrain slope and valley depth must be finite.")
    q = {
        "valley_depth_p30_m": float(np.quantile(valley, 0.30)),
        "valley_depth_p50_m": float(np.quantile(valley, 0.50)),
        "valley_depth_p75_m": float(np.quantile(valley, 0.75)),
        "valley_depth_p80_m": float(np.quantile(valley, 0.80)),
    }
    masks = {
        1: aoi & (distance <= 2.0) & (slope <= 15.0),
        2: (
            aoi
            & (valley >= q["valley_depth_p80_m"])
            & (slope <= 5.0)
            & (distance > 1.0)
        ),
        3: (
            aoi
            & (distance > 1.0)
            & (distance <= 8.0)
            & (slope <= 3.0)
            & (valley >= q["valley_depth_p50_m"])
        ),
        4: (
            aoi
            & (slope <= 2.0)
            & (valley >= q["valley_depth_p50_m"])
        ),
        5: (
            aoi
            & (slope <= 1.5)
            & (valley >= q["valley_depth_p75_m"])
        ),
        6: (
            aoi
            & (distance <= 6.0)
            & (slope <= 5.0)
            & (valley >= q["valley_depth_p30_m"])
        ),
    }
    return masks, q


def _macroblock_edges(height: int, width: int) -> tuple[list[int], list[int]]:
    row_edges = np.linspace(0, height, MACROBLOCK_ROWS + 1).astype(int)
    col_edges = np.linspace(0, width, MACROBLOCK_COLS + 1).astype(int)
    return [int(v) for v in row_edges], [int(v) for v in col_edges]


def _grid_xy(row: int, col: int, transform: Sequence[float]) -> tuple[float, float]:
    a, _b, c, _d, e, f = transform[:6]
    return float(c + (col + 0.5) * a), float(f + (row + 0.5) * e)


def plan_spatial_partition(
    rows: Sequence[Mapping[str, object]],
    *,
    block_size: int = BLOCK_SIZE,
    val_fraction: float = VAL_FRACTION,
    seed: int = FRAME_SEED,
    buffer_blocks: int = BUFFER_BLOCKS,
) -> dict[str, str]:
    """Provisional split using the frozen contiguous-block partitioner.

    Candidate target strata are passed only as stand-ins for the split's
    class-completeness check; no candidate is labelled as an ecosystem class.
    """
    stand_ins = [
        ReferenceSample(
            sample_id=str(row["candidate_id"]),
            row=int(row["row"]),
            col=int(row["col"]),
            ecosystem_class=int(row["candidate_target_class"]),
            water_permanence=int(PERMANENCE_NODATA),
            evidence_source="field_record",
        )
        for row in rows
    ]
    return spatial_partition(
        stand_ins,
        block_size=block_size,
        val_fraction=val_fraction,
        seed=seed,
        buffer_blocks=buffer_blocks,
    )


def select_candidates(
    eligible: Mapping[int, np.ndarray],
    context: Mapping[str, np.ndarray],
    in_aoi: np.ndarray,
    *,
    seed: int = FRAME_SEED,
    transform: Sequence[float] = GRID_TRANSFORM,
    cell_id: str = CELL_ID,
) -> tuple[list[dict[str, object]], dict[str, object]]:
    """Draw one unlabelled candidate per target stratum and macro-block."""
    aoi = np.asarray(in_aoi, dtype=bool)
    height, width = aoi.shape
    elevation = context["elevation_m"]
    slope = context["slope_deg"]
    valley = context["valley_depth_m"]
    distance = context["drainage_distance_px"]
    accumulation = context["flow_accumulation_cells"]
    row_edges, col_edges = _macroblock_edges(height, width)
    rng = random.Random(seed)
    used = np.zeros(aoi.shape, dtype=bool)
    rows: list[dict[str, object]] = []
    skipped: list[dict[str, int]] = []
    for target in CLASS_ORDER:
        mask = np.asarray(eligible[target], dtype=bool) & aoi
        if mask.shape != aoi.shape:
            raise ValueError("Eligibility masks must match the AOI grid.")
        requirement = CLASS_EVIDENCE_REQUIREMENTS[target]
        for br in range(MACROBLOCK_ROWS):
            r0, r1 = row_edges[br], row_edges[br + 1]
            for bc in range(MACROBLOCK_COLS):
                c0, c1 = col_edges[bc], col_edges[bc + 1]
                block_eligible = mask[r0:r1, c0:c1]
                initial = int(block_eligible.sum())
                available = block_eligible & ~used[r0:r1, c0:c1]
                coords = np.argwhere(available)
                if len(coords) == 0:
                    skipped.append(
                        {"target": target, "macroblock_row": br,
                         "macroblock_col": bc, "initial_eligible": initial}
                    )
                    continue
                chosen = coords[rng.randrange(len(coords))]
                row = int(r0 + chosen[0])
                col = int(c0 + chosen[1])
                used[row, col] = True
                x, y = _grid_xy(row, col, transform)
                candidate_id = f"T37-B{br}{bc}-T{target}"
                row_dict: dict[str, object] = {field: "" for field in CANDIDATE_FIELDS}
                row_dict.update(
                    {
                        "sample_id": candidate_id,
                        "candidate_id": candidate_id,
                        "cell_id": cell_id,
                        "row": row,
                        "col": col,
                        "x": f"{x:.3f}",
                        "y": f"{y:.3f}",
                        "ecosystem_class": CLASS_WITHHELD,
                        "water_permanence": PERMANENCE_NODATA,
                        "candidate_target_class": target,
                        "candidate_target_name": requirement["target_name"],
                        "candidate_status": "unlabelled_candidate_pending_evidence",
                        "label_status": "unlabelled",
                        "evidence_status": "not_collected",
                        "required_independent_evidence": requirement[
                            "required_independent_evidence"
                        ],
                        "independent_context_source": (
                            "Copernicus GLO-30 DEM 20 m terrain context "
                            "(Task 37 frame; not hydrography and not evidence)"
                        ),
                        "context_elevation_m": f"{float(elevation[row, col]):.3f}",
                        "context_slope_deg": f"{float(slope[row, col]):.3f}",
                        "context_valley_depth_m": f"{float(valley[row, col]):.3f}",
                        "context_drainage_distance_px": f"{float(distance[row, col]):.3f}",
                        "context_flow_accumulation_cells": f"{float(accumulation[row, col]):.3f}",
                        "inclusion_decision": "pending",
                        "partition": "unassigned",
                        "frame_stratum": f"B{br}{bc}",
                        "frame_macroblock_row": br,
                        "frame_macroblock_col": bc,
                        "eligible_pixels_in_macroblock": initial,
                        "eligible_remaining_at_draw": int(len(coords)),
                        "frame_inclusion_probability": f"{1.0 / len(coords):.12f}",
                        "frame_seed": seed,
                        "notes": (
                            "Unlabelled candidate site only. candidate_target_class "
                            "is the evidence-collection target stratum, not an "
                            "ecosystem label. No evidence has been collected."
                        ),
                    }
                )
                for field, blank in EMPTY_AT_CANDIDATE_STAGE.items():
                    row_dict[field] = blank
                rows.append(row_dict)
    if not rows:
        raise ValueError("No candidate sites were selected.")
    try:
        assignment = plan_spatial_partition(rows)
    except ValueError as exc:
        raise ValueError(
            f"Provisional spatial partition failed for the frame: {exc}"
        ) from exc
    basis = (
        f"provisional frozen spatial_partition: block_size={BLOCK_SIZE}, "
        f"val_fraction={VAL_FRACTION}, seed={FRAME_SEED}, "
        f"buffer_blocks={BUFFER_BLOCKS}; final partition is recomputed on "
        "included labelled reference rows"
    )
    for row in rows:
        row["planned_partition"] = assignment[str(row["candidate_id"])]
        row["partition_basis"] = basis
    provenance: dict[str, object] = {
        "schema_version": FRAME_SCHEMA_VERSION,
        "candidate_schema_version": CANDIDATE_SCHEMA_VERSION,
        "cell_id": cell_id,
        "grid": {
            "width": width,
            "height": height,
            "transform": list(transform),
            "pixel_area_m2": PIXEL_AREA_M2,
        },
        "seed": seed,
        "macroblock_grid": [MACROBLOCK_ROWS, MACROBLOCK_COLS],
        "targets": list(CLASS_ORDER),
        "eligible_pixels_by_target": {
            str(t): int((np.asarray(eligible[t], bool) & aoi).sum())
            for t in CLASS_ORDER
        },
        "selected_by_target": {
            str(t): sum(1 for r in rows if int(r["candidate_target_class"]) == t)
            for t in CLASS_ORDER
        },
        "skipped_cells": skipped,
        "rows_total": len(rows),
        "partition_counts": {
            label: sum(1 for r in rows if r["planned_partition"] == label)
            for label in ("train", "validation", "buffer")
        },
        "partition_rule": basis,
        "inclusion_probability_rule": (
            "conditional uniform draw from eligible pixels remaining in the "
            "macro-block after earlier target draws; p = 1 / "
            "eligible_remaining_at_draw"
        ),
        "selection_rule": (
            "one candidate per target x macro-block; classes drawn in order "
            "1..6, macro-blocks row-major; private seeded Random(20180331)"
        ),
        "eligibility_rules": {str(k): v for k, v in ELIGIBILITY_RULES.items()},
        "class_evidence_requirements": {
            str(k): dict(v) for k, v in CLASS_EVIDENCE_REQUIREMENTS.items()
        },
        "licence_and_recording_requirements": dict(
            LICENCE_AND_RECORDING_REQUIREMENTS
        ),
        "recommended_external_sources": [dict(v) for v in RECOMMENDED_EXTERNAL_SOURCES],
        "labels_assigned": 0,
        "notes": [
            "All candidate rows are unlabelled and are not reference samples.",
            "No classifier/model/prediction, engineering-water diagnostic, S1/S2 "
            "index or workflow output was used to choose a candidate.",
            "Terrain context is independent static geography and cannot satisfy "
            "any ecosystem-class evidence requirement.",
            "Natural Earth 50 m rivers/lakes layers had no feature intersecting "
            "the OBU AOI in Task 37 and were not used.",
        ],
    }
    return rows, provenance


def validate_candidate_rows(
    rows: Sequence[Mapping[str, object]],
    *,
    height: int = GRID_HEIGHT,
    width: int = GRID_WIDTH,
    in_aoi: np.ndarray | None = None,
    cell_id: str = CELL_ID,
) -> None:
    """Reject labelled, duplicate, out-of-grid or incomplete candidate rows."""
    if not rows:
        raise ValueError("Candidate register has no rows.")
    required = set(CANDIDATE_FIELDS)
    seen_ids: set[str] = set()
    seen_pixels: set[tuple[int, int]] = set()
    errors: list[str] = []
    for index, row in enumerate(rows):
        prefix = f"row {index}"
        missing_fields = required - set(row)
        if missing_fields:
            errors.append(f"{prefix}: missing fields {sorted(missing_fields)}")
            continue
        candidate_id = str(row["candidate_id"]).strip()
        if not candidate_id:
            errors.append(f"{prefix}: missing candidate_id")
        elif candidate_id in seen_ids:
            errors.append(f"{prefix}: duplicate candidate_id {candidate_id!r}")
        seen_ids.add(candidate_id)
        if str(row["sample_id"]) != candidate_id:
            errors.append(f"{prefix}: sample_id must equal candidate_id")
        if str(row["cell_id"]) != cell_id:
            errors.append(f"{prefix}: wrong cell_id {row['cell_id']!r}")
        try:
            target = int(row["candidate_target_class"])
            r = int(row["row"])
            c = int(row["col"])
            code = int(row["ecosystem_class"])
            permanence = int(row["water_permanence"])
        except (TypeError, ValueError):
            errors.append(f"{prefix}: row/col/class fields must be integers")
            continue
        if target not in CLASS_ORDER:
            errors.append(f"{prefix}: invalid candidate_target_class {target}")
            continue
        if not (0 <= r < height and 0 <= c < width):
            errors.append(f"{prefix}: pixel ({r}, {c}) outside grid")
            continue
        if (r, c) in seen_pixels:
            errors.append(f"{prefix}: duplicate candidate pixel ({r}, {c})")
        seen_pixels.add((r, c))
        if in_aoi is not None and not bool(np.asarray(in_aoi, bool)[r, c]):
            errors.append(f"{prefix}: pixel ({r}, {c}) outside AOI")
        if code != CLASS_WITHHELD:
            errors.append(f"{prefix}: candidate must be unlabelled ecosystem_class=0")
        if permanence != PERMANENCE_NODATA:
            errors.append(f"{prefix}: candidate water_permanence must be 255")
        if str(row["label_status"]) != "unlabelled":
            errors.append(f"{prefix}: label_status must be unlabelled")
        if str(row["candidate_status"]) != "unlabelled_candidate_pending_evidence":
            errors.append(f"{prefix}: wrong candidate_status")
        if str(row["evidence_status"]) != "not_collected":
            errors.append(f"{prefix}: evidence_status must be not_collected")
        for field in FUTURE_EVIDENCE_FIELDS:
            if str(row[field]).strip():
                errors.append(f"{prefix}: {field} must be empty for a candidate")
        if str(row["inclusion_decision"]) != "pending":
            errors.append(f"{prefix}: inclusion_decision must be pending")
        if str(row["partition"]) != "unassigned":
            errors.append(f"{prefix}: partition must remain unassigned")
        planned = str(row["planned_partition"])
        if planned not in ("train", "validation", "buffer"):
            errors.append(f"{prefix}: invalid planned_partition {planned!r}")
        try:
            probability = float(row["frame_inclusion_probability"])
            remaining = int(row["eligible_remaining_at_draw"])
        except (TypeError, ValueError):
            errors.append(f"{prefix}: inclusion probability/remaining invalid")
            continue
        if remaining <= 0 or abs(probability - 1.0 / remaining) > 1e-9:
            errors.append(
                f"{prefix}: inclusion probability != 1/eligible_remaining_at_draw"
            )
        if not str(row["required_independent_evidence"]).strip():
            errors.append(f"{prefix}: missing required_independent_evidence")
        if int(row["eligible_pixels_in_macroblock"]) < remaining:
            errors.append(f"{prefix}: eligible_pixels_in_macroblock below remaining")
    if not any(int(row["candidate_target_class"]) == t for t in CLASS_ORDER):
        errors.append("Candidate register lacks six-target coverage.")
    for target in CLASS_ORDER:
        if not any(int(row["candidate_target_class"]) == target for row in rows):
            errors.append(f"No candidates for target stratum {target}.")
    if errors:
        raise ValueError("Candidate register rejected:\n" + "\n".join(
            f"  - {e}" for e in errors[:50]
        ))


def planned_partition_separation(
    rows: Sequence[Mapping[str, object]], *, block_size: int = BLOCK_SIZE
) -> dict[str, object]:
    """Check the provisional hold-out is a buffered contiguous block band.

    The frozen partitioner holds out one contiguous band of blocks along a
    single axis (block rows or block columns) and removes the adjacent band
    on that same axis from training as the buffer.  Separation is therefore
    measured on the band axis only, exactly as ``spatial_partition`` defines
    it.
    """
    if not rows:
        raise ValueError("No rows for planned partition separation check.")
    by_id = {str(row["candidate_id"]): row for row in rows}
    block_coords = {
        candidate_id: (int(row["row"]) // block_size, int(row["col"]) // block_size)
        for candidate_id, row in by_id.items()
    }
    partitions: dict[str, set[tuple[int, int]]] = {
        "train": set(),
        "validation": set(),
        "buffer": set(),
    }
    for candidate_id, block in block_coords.items():
        label = str(by_id[candidate_id]["planned_partition"])
        if label not in partitions:
            raise ValueError(f"Unknown planned partition {label!r}.")
        partitions[label].add(block)
    val_blocks = partitions["validation"]
    train_blocks = partitions["train"]
    buffer_blocks = partitions["buffer"]
    if not val_blocks or not train_blocks:
        raise ValueError("Planned partition lacks training or validation rows.")
    all_blocks = val_blocks | train_blocks | buffer_blocks

    def axis_band(axis: int) -> tuple[int, int] | None:
        values = {block[axis] for block in val_blocks}
        start, end = min(values), max(values)
        if values != set(range(start, end + 1)):
            return None
        for block in train_blocks | buffer_blocks:
            if start <= block[axis] <= end:
                return None
        return start, end

    col_range = axis_band(1)
    row_range = axis_band(0)
    if (col_range is None) == (row_range is None):
        raise ValueError(
            "Validation blocks do not form a contiguous single-axis band."
        )
    if col_range is not None:
        orientation = "columns"
        band_start, band_end = col_range

        def axis_coord(block: tuple[int, int]) -> int:
            return block[1]
    else:
        orientation = "rows"
        assert row_range is not None
        band_start, band_end = row_range

        def axis_coord(block: tuple[int, int]) -> int:
            return block[0]
    val_rows = {block[0] for block in val_blocks}
    val_cols = {block[1] for block in val_blocks}
    span_rows = max(val_rows) - min(val_rows) + 1
    span_cols = max(val_cols) - min(val_cols) + 1
    expected_buffer = {
        block
        for block in all_blocks
        if axis_coord(block) in (band_start - BUFFER_BLOCKS, band_end + BUFFER_BLOCKS)
    } - val_blocks
    if buffer_blocks != expected_buffer:
        raise ValueError(
            "Buffer blocks are not exactly the blocks adjacent to the "
            "validation band."
        )
    val_axis_coords = {axis_coord(block) for block in val_blocks}
    if val_axis_coords != set(range(band_start, band_end + 1)):
        raise ValueError("Validation band is not contiguous on its axis.")
    violations = [
        (train_block, val_block)
        for train_block in train_blocks
        for val_block in val_blocks
        if abs(axis_coord(train_block) - axis_coord(val_block)) <= BUFFER_BLOCKS
    ]
    if violations:
        raise ValueError(
            f"Planned partition has {len(violations)} training-validation "
            "block pairs inside or on the buffer boundary."
        )
    return {
        "validation_blocks": sorted(val_blocks),
        "train_blocks": sorted(train_blocks),
        "buffer_blocks": sorted(buffer_blocks),
        "orientation": orientation,
        "validation_row_span": span_rows,
        "validation_col_span": span_cols,
        "buffer_blocks_required": BUFFER_BLOCKS,
        "train_validation_violations": 0,
        "separation_verified": True,
    }

def write_candidate_register_csv(
    path: str | Path, rows: Sequence[Mapping[str, object]]
) -> None:
    """Write the candidate register with the fixed ordered schema."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=list(CANDIDATE_FIELDS), lineterminator="\n"
        )
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in CANDIDATE_FIELDS})
