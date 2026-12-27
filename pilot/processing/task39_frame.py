"""Task 39: retain the 150 frozen sites and expand independently of their targets.

The probability arm samples cells directly, before consulting any cues. A
separate, training-only enrichment arm seeks uncommon settings. No ecosystem
codes, observation states or Sentinel-based layers are used for selection.
"""

from __future__ import annotations

import csv
import json
import random
from collections import Counter
from pathlib import Path

import numpy as np
import rasterio
import shapely
from pyproj import Transformer
from rasterio.features import rasterize
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree

from pilot.acquisition import task39_evidence as acq
from pilot.classification import reference_frame, samples
from pilot.processing import task37_products as t37
from pilot.processing import task38_core as grid
from pilot.processing import task38_products as t38

ROOT = acq.ROOT
OUT = ROOT / "outputs/reference/PILOT-OBU-2018-TASK39"
AUDIT = ROOT / "docs/datasets/task39_obu_2018_reference_audit.json"
SEED = 20180339
BLOCK = reference_frame.BLOCK_SIZE
SHAPE = (grid.GRID_HEIGHT, grid.GRID_WIDTH)
TRANSFORM = rasterio.Affine(*grid.GRID_TRANSFORM)
GRID_TO_WGS = Transformer.from_crs(6933, 4326, always_xy=True)
WGS_TO_GRID = Transformer.from_crs(4326, 6933, always_xy=True)
DOMAIN = "NGA:OBU:2018"
OSM_CREDIT = "© OpenStreetMap contributors, ODbL 1.0; historical geometry, imagery date unknown"
FROZEN = {
    t37.CANDIDATE_CSV_REL: "fdbfab5b867e97c68401a7d4680519c3cbb6a79012bc1af279454fad387b17df",
    t38.CANDIDATES_OUT_REL: "e8965b9e60910335c8a4ec824875ebe97f705077b175bf386a91968b4374098e",
    t38.OUTPUT_MANIFEST_REL: "34f9168d64436986b3bc3d8037b38751ba7bf155ab1e22a0f01158f735c14bff",
}


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def frozen_sites() -> list[dict]:
    for name, digest in FROZEN.items():
        if grid.sha256_file(ROOT / name) != digest:
            raise ValueError(f"Frozen input changed: {name}")
    original = read_csv(ROOT / t37.CANDIDATE_CSV_REL)
    screened = read_csv(ROOT / t38.CANDIDATES_OUT_REL)
    if len(original) != 150 or [{k: s[k] for k in original[0]} for s in screened] != original:
        raise ValueError("The two prior registers disagree")
    reference_frame.validate_candidate_rows(screened)
    return screened


def hydrography() -> dict:
    """Use both riverbank polygons, retaining the two mapped island holes."""
    folder = acq.RAW / "catalogue"
    before = read_json(folder / "cross_2017-12-31.json")["elements"]
    after = read_json(folder / "cross_2018-12-31.json")["elements"]
    if before != after:
        raise ValueError("OSM geometry changed between snapshots; re-examine the timeline")
    features = {obj["id"]: obj for obj in after}

    def coords(obj):
        return [WGS_TO_GRID.transform(p["lon"], p["lat"]) for p in obj["geometry"]]

    parts = features[2342812]["members"]
    outer, = [coords(p) for p in parts if p["role"] == "outer"]
    holes = [coords(p) for p in parts if p["role"] == "inner"]
    banks = shapely.union(shapely.Polygon(coords(features[30063042])), shapely.Polygon(outer, holes))
    roads = read_json(folder / "cross_roads_2018.json")["elements"]
    return {"osm_bank": banks, "osm_centreline": shapely.LineString(coords(features[79682494])),
            "osm_roads": shapely.MultiLineString([coords(r) for r in roads if "highway" in r["tags"]])}


def _read(path: str) -> np.ndarray:
    with rasterio.open(ROOT / path) as ds:
        if ds.shape != SHAPE or ds.transform != TRANSFORM or ds.crs.to_epsg() != 6933:
            raise ValueError(f"Unexpected grid in {path}")
        return ds.read(1)


def _probability(excluded: np.ndarray, seed: int) -> list[tuple]:
    """Two distinct centres per 20-pixel block, conditional only on the legacy frame."""
    rng = random.Random(seed)
    draws = []
    for y in range(0, excluded.shape[0], BLOCK):
        for x in range(0, excluded.shape[1], BLOCK):
            pool = np.argwhere(~excluded[y:y + BLOCK, x:x + BLOCK])
            for i in rng.sample(range(len(pool)), min(2, len(pool))):
                r, c = pool[i]
                draws.append((int(y + r), int(x + c), "probability", "spatial_block", len(pool),
                              min(2, len(pool)) / len(pool)))
    return draws


def _enrichment_masks(hydro: dict) -> tuple[list[tuple], np.ndarray]:
    def pixels(geom, touch=False):
        return rasterize([(geom, 1)], out_shape=SHAPE, transform=TRANSFORM,
                         all_touched=touch, fill=0, dtype="uint8").astype(bool)

    dem = _read(t37.PINNED_INPUTS["prepared_dem"][0])
    terrain = reference_frame.terrain_context(dem)
    reach = _read(t38.TIF_RIVER_DIST)
    river = pixels(hydro["osm_bank"])
    bank_px = distance_transform_edt(~river)
    road_px = distance_transform_edt(~pixels(hydro["osm_roads"], True))
    gentle = terrain["slope_deg"] <= 5
    depression = terrain["valley_depth_m"] >= np.quantile(terrain["valley_depth_m"], .75)
    low = dem <= np.quantile(dem, .40)
    # These are search settings. No mask tests an observed-water response,
    # GLWD rice, a model estimate or absence from a dam inventory.
    return [
        ("road_valley_works_search", 72, ~river & gentle & (road_px <= 15) & (reach <= 300)),
        ("off_channel_basin_search", 96, (bank_px > 15) & gentle & depression & (reach > 150)),
        ("tributary_corridor_search", 48, (bank_px > 10) & (reach <= 40)),
        ("overbank_margin_search", 80, (bank_px > 0) & (bank_px <= 18) & low & gentle),
        ("low_flat_vegetation_search", 88, (bank_px > 5) & low & depression & (terrain["slope_deg"] <= 3)),
    ], dem


def _enrich(masks, occupied: np.ndarray, good_context: np.ndarray, seed: int):
    """Keep additions 120 grid m apart, cycling blocks before reusing any."""
    rng = random.Random(seed)
    chosen, inventory = [], []
    for name, goal, mask in masks:
        eligible = mask & good_context & (distance_transform_edt(~occupied) >= 6)
        pools = {}
        for r, c in np.argwhere(eligible).tolist():
            pools.setdefault((r // BLOCK, c // BLOCK), []).append((r, c))
        for values in pools.values():
            rng.shuffle(values)
        order = sorted(pools)
        rng.shuffle(order)
        count = 0
        while order and count < goal:
            again = []
            for block in order:
                candidates = pools[block]
                while candidates:
                    r, c = candidates.pop()
                    rr, cc = np.nonzero(occupied[max(0, r-5):r+6, max(0, c-5):c+6])
                    if np.any((rr - min(5, r)) ** 2 + (cc - min(5, c)) ** 2 < 36):
                        continue
                    chosen.append((r, c, "enrichment", name, "", ""))
                    occupied[r, c] = True
                    count += 1
                    break
                if candidates:
                    again.append(block)
                if count == goal:
                    break
            order = again
        inventory.append({"search_setting": name, "eligible_before_spacing": int(mask.sum()),
                          "eligible_after_quality_and_spacing": int(eligible.sum()), "available_blocks": len(pools),
                          "requested": goal, "drawn": count, "shortfall": goal - count})
    return chosen, inventory


def expand(legacy: list[dict], good_context: np.ndarray) -> tuple[list[dict], dict, dict]:
    hydro = hydrography()
    masks, dem = _enrichment_masks(hydro)
    old = [(int(s["row"]), int(s["col"]), "legacy", s["frame_stratum"], "", "") for s in legacy]
    occupied = np.zeros(SHAPE, dtype=bool)
    for r, c, *_ in old:
        occupied[r, c] = True
    general = _probability(occupied, SEED)
    for r, c, *_ in general:
        occupied[r, c] = True
    rare, search = _enrich(masks, occupied, good_context, SEED + 1)
    draws = old + general + rare
    if len(draws) != int(occupied.sum()):
        raise ValueError("Duplicate candidate pixel")
    codes = list(range(1, len(draws) + 1))
    random.Random(SEED + 2).shuffle(codes)
    sites = []
    for i, (r, c, arm, setting, n, pi) in enumerate(draws):
        x, y = TRANSFORM * (c + .5, r + .5)
        lon, lat = GRID_TO_WGS.transform(x, y)
        if not shapely.box(*grid.AOI_BOUNDS_WGS84).contains(shapely.Point(lon, lat)):
            raise ValueError("Candidate outside approved OBU AOI")
        origin = legacy[i] if arm == "legacy" else {}
        candidate_id = origin.get("candidate_id", f"T39-{arm[0].upper()}-{r:03d}-{c:03d}")
        if origin and (x, y) != (float(origin["x"]), float(origin["y"])):
            raise ValueError("Frozen centre moved")
        sites.append({
            "domain": DOMAIN, "scope": "pilot", "country_iso3": "NGA", "year": 2018,
            "cell_id": grid.CELL_ID, "candidate_id": candidate_id, "sample_id": candidate_id,
            "blind_id": f"R{codes[i]:04d}", "t38_review_id": origin.get("t38_review_id", ""),
            "row": r, "col": c, "x": f"{x:.3f}", "y": f"{y:.3f}", "crs": grid.GRID_CRS,
            "longitude": f"{lon:.8f}", "latitude": f"{lat:.8f}",
            "spatial_block": samples.block_id(r, c, block_size=BLOCK), "arm": arm,
            "selection_stratum": setting, "legacy_target": origin.get("candidate_target_class", ""),
            "selection_seed": origin.get("frame_seed", SEED + (arm == "enrichment")),
            "remaining_block_cells": n, "probability_arm_pi": pi,
            "probability_arm_weight": 1 / pi if pi else "", "elevation_m": round(float(dem[r, c]), 2),
        })
    points = shapely.points([float(p["x"]) for p in sites], [float(p["y"]) for p in sites])
    inside = shapely.contains(hydro["osm_bank"], points)
    distance = shapely.distance(hydro["osm_bank"].boundary, points)
    near = cKDTree(shapely.get_coordinates(points)).query(shapely.get_coordinates(points), k=2)[0][:, 1]
    reach = _read(t38.TIF_RIVER_DIST)
    for i, site in enumerate(sites):
        site.update(osm_2018_bank_interior=int(inside[i]), osm_bank_edge_grid_m=round(float(distance[i]), 2),
                    riveratlas_grid_m=round(float(reach[site["row"], site["col"]]), 2),
                    nearest_other_site_grid_m=round(float(near[i]), 2))
    return sites, {
        "seed": SEED, "domain": DOMAIN, "block_size_pixels": BLOCK,
        "arms": dict(Counter(p["arm"] for p in sites)), "unique_centres": len(sites),
        "blocks": len({s["spatial_block"] for s in sites}), "search": search,
        "probability_population": int(np.prod(SHAPE) - len(old)),
        "sum_probability_weights": sum(s["probability_arm_weight"] for s in sites if s["arm"] == "probability"),
        "sites_with_neighbour_under_120_grid_m": int((near < 120).sum()),
        "legacy_osm_interiors": int(inside[:len(old)].sum()),
        "legacy_osm_edge_within_30_grid_m": int((distance[:len(old)] <= 30).sum()),
        "osm_note": OSM_CREDIT,
    }, hydro
