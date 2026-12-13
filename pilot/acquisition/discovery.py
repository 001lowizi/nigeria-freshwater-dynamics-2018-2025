"""Public, unauthenticated CDSE STAC discovery for the frozen pilot workload.

The analysis helpers in this module are pure: they take already-fetched STAC
Item dictionaries and approved workload cells. The live runner is opt-in
(``python -m pilot.acquisition.discovery --write``) and only sends anonymous
POST requests to the public CDSE STAC search endpoint. It never reads
credentials, signs requests, touches S3, downloads products or submits jobs.

Catalogue values are recorded as catalogue metadata. An ``s3://eodata/...``
href or a ``file:size``/``file:checksum`` field from STAC is not evidence that
the object exists, matches that size or matches that digest on S3.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import time
from typing import Iterable, Mapping, Sequence
from urllib.request import Request, urlopen

from pilot.acquisition.workload import AOI_BOUNDS, WorkloadCell, WORKLOAD

STAC_SEARCH_URL = "https://stac.dataspace.copernicus.eu/v1/search"
STAC_ITEM_BASE = "https://stac.dataspace.copernicus.eu/v1/collections/{collection}/items/{item_id}"
SNAPSHOT_DIR = Path("docs/datasets/task19_stac_snapshots")
INDEX_PATH = Path("docs/datasets/task19_stac_candidate_index.json")
SCHEMA_VERSION = 1

COLLECTIONS = ("sentinel-2-l2a", "sentinel-1-grd")
SENSOR_BY_COLLECTION = {"sentinel-2-l2a": "S2", "sentinel-1-grd": "S1"}

# The fixed radar look proposed in the Task 12 methodology review.
CORE_S1_LOOK: dict[str, tuple[str, int]] = {
    "OBU": ("ascending", 30),
    "LOK": ("ascending", 30),
    "NGU": ("ascending", 59),
}

# Tile-wide cloud percentage is a planning indicator, not a pixel-validity test.
PLANNING_CLOUD_LIMIT = 40.0
FULL_COVERAGE = 0.99
COVERAGE_GRID = 21

S2_BASELINE_IN_ID = re.compile(r"_N(\d{4})_")
PRODUCT_UUID_IN_HREF = re.compile(r"Products\(([0-9a-fA-F-]{36})\)")
TILE_IN_GRID = re.compile(r"^MGRS-(T?\d{2}[A-Z]{3})$")
S1_REQUIRED_POLARISATIONS = ("VV", "VH")
MIN_REQUEST_INTERVAL_SECONDS = 4.0
_LAST_REQUEST_TIME = 0.0


class DiscoveryError(ValueError):
    """A STAC response or candidate violates the discovery contract."""


# ---------------------------------------------------------------------------
# Geometry helpers (pure Python; no third-party dependency)
# ---------------------------------------------------------------------------


def _polygon_rings(geometry: Mapping[str, object]) -> list[list[list[tuple[float, float]]]]:
    """Return polygons as lists of rings of (lon, lat) pairs."""
    kind = geometry.get("type")
    coordinates = geometry.get("coordinates")
    if kind == "Polygon" and isinstance(coordinates, list):
        return [[[(float(p[0]), float(p[1])) for p in ring] for ring in coordinates]]
    if kind == "MultiPolygon" and isinstance(coordinates, list):
        return [
            [[(float(p[0]), float(p[1])) for p in ring] for ring in polygon]
            for polygon in coordinates
        ]
    return []


def _point_in_rings(x: float, y: float, rings: Sequence[Sequence[tuple[float, float]]]) -> bool:
    """Even-odd ray casting across an outer ring and its holes."""
    inside = False
    for ring in rings:
        if len(ring) < 3:
            continue
        j = len(ring) - 1
        for i, (xi, yi) in enumerate(ring):
            xj, yj = ring[j]
            if (yi > y) != (yj > y):
                crossing = (xj - xi) * (y - yi) / (yj - yi) + xi
                if x < crossing:
                    inside = not inside
            j = i
    return inside


def coverage_fraction(
    geometry: Mapping[str, object] | None,
    bbox: Sequence[float],
    grid: int = COVERAGE_GRID,
) -> float:
    """Estimate the share of an AOI bbox covered by an item footprint.

    A regular ``grid`` x ``grid`` lattice of interior points is tested with an
    even-odd point-in-polygon rule. The result is a reproducible estimate, not
    an exact geometric intersection (no projection or geodesic correction).
    """
    if not geometry or grid < 1:
        return 0.0
    polygons = _polygon_rings(geometry)
    if not polygons:
        return 0.0
    return _union_coverage_fraction([geometry], bbox, grid=grid)


def _union_coverage_fraction(
    geometries: Sequence[Mapping[str, object]],
    bbox: Sequence[float],
    grid: int = COVERAGE_GRID,
) -> float:
    polygon_sets = [_polygon_rings(geometry) for geometry in geometries]
    polygon_sets = [polygons for polygons in polygon_sets if polygons]
    if not polygon_sets or grid < 1:
        return 0.0
    west, south, east, north = (float(value) for value in bbox)
    if not (west < east and south < north):
        raise DiscoveryError("AOI bbox bounds must be ordered and non-empty.")
    hits = 0
    for row in range(grid):
        y = south + (north - south) * (row + 0.5) / grid
        for column in range(grid):
            x = west + (east - west) * (column + 0.5) / grid
            if any(
                _point_in_rings(x, y, rings)
                for polygons in polygon_sets
                for rings in polygons
            ):
                hits += 1
    return round(hits / (grid * grid), 4)


# ---------------------------------------------------------------------------
# STAC item extraction
# ---------------------------------------------------------------------------


def _as_int(value: object) -> int | None:
    return value if type(value) is int else None


def _as_float(value: object) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def _asset_records(item: Mapping[str, object]) -> tuple[dict[str, object], ...]:
    assets = item.get("assets") or {}
    if not isinstance(assets, Mapping):
        raise DiscoveryError("STAC item assets must be an object.")
    records = []
    for key, raw in assets.items():
        if not isinstance(raw, Mapping):
            continue
        alternate = raw.get("alternate") or {}
        https = alternate.get("https") if isinstance(alternate, Mapping) else None
        bands = raw.get("bands") or ()
        records.append(
            {
                "key": str(key),
                "href": raw.get("href"),
                "media_type": raw.get("type"),
                "roles": list(raw.get("roles") or ()),
                "size_bytes": _as_int(raw.get("file:size")),
                "checksum": raw.get("file:checksum"),
                "gsd": _as_int(raw.get("gsd")),
                "bands": [
                    band.get("name")
                    for band in bands
                    if isinstance(band, Mapping) and band.get("name")
                ],
                "https_alternate": https.get("href") if isinstance(https, Mapping) else None,
                "storage_refs": list(raw.get("storage:refs") or ()),
                "auth_refs": list(raw.get("auth:refs") or ()),
                "proj_code": raw.get("proj:code"),
                "file_local_path": raw.get("file:local_path"),
            }
        )
    return tuple(sorted(records, key=lambda record: str(record["key"])))


def _item_url(item: Mapping[str, object]) -> str | None:
    for link in item.get("links") or ():
        if isinstance(link, Mapping) and link.get("rel") == "self":
            return str(link.get("href")) or None
    collection = item.get("collection")
    item_id = item.get("id")
    if collection and item_id:
        return STAC_ITEM_BASE.format(collection=collection, item_id=item_id)
    return None


def _s3_root(item: Mapping[str, object]) -> str | None:
    for link in item.get("links") or ():
        if isinstance(link, Mapping) and link.get("rel") == "enclosure":
            href = str(link.get("href") or "")
            if href.startswith("s3://"):
                return href
    for asset in _asset_records(item):
        href = str(asset.get("href") or "")
        if href.startswith("s3://eodata/"):
            prefix = href.split(".SAFE/")[0] + ".SAFE/"
            return prefix
    return None


def _product_uuid(item: Mapping[str, object]) -> str | None:
    properties = item.get("properties") or {}
    private = properties.get("_private") if isinstance(properties, Mapping) else None
    if isinstance(private, Mapping) and private.get("product_uuid"):
        return str(private["product_uuid"])
    for asset in _asset_records(item):
        href = str(asset.get("href") or "")
        match = PRODUCT_UUID_IN_HREF.search(href)
        if match:
            return match.group(1)
    return None


def _product_name(item: Mapping[str, object]) -> str | None:
    properties = item.get("properties") or {}
    private = properties.get("_private") if isinstance(properties, Mapping) else None
    if isinstance(private, Mapping) and private.get("product_name"):
        return str(private["product_name"])
    for asset in _asset_records(item):
        local_path = asset.get("file_local_path")
        if isinstance(local_path, str) and local_path:
            return local_path.split("/")[0]
    item_id = item.get("id")
    return f"{item_id}.SAFE" if item_id else None


def _s2_tile(item: Mapping[str, object]) -> str | None:
    properties = item.get("properties") or {}
    grid = properties.get("grid:code") if isinstance(properties, Mapping) else None
    if isinstance(grid, str):
        match = TILE_IN_GRID.fullmatch(grid.strip())
        if match:
            code = match.group(1)
            return code if code.startswith("T") else f"T{code}"
    item_id = str(item.get("id") or "")
    match = re.search(r"_(T\d{2}[A-Z]{3})_", item_id)
    return match.group(1) if match else None


def _s2_baseline(item: Mapping[str, object]) -> tuple[str | None, str | None]:
    item_id = str(item.get("id") or "")
    match = S2_BASELINE_IN_ID.search(item_id)
    baseline = f"N{match.group(1)}" if match else None
    properties = item.get("properties") or {}
    version = properties.get("processing:version") if isinstance(properties, Mapping) else None
    return baseline, str(version) if version not in (None, "") else None


def _checksum_shape(value: object) -> str | None:
    text = str(value or "")
    if re.fullmatch(r"[0-9a-f]{64}", text):
        return "sha256-hex"
    if re.fullmatch(r"[0-9a-f]{32}", text):
        return "md5-hex"
    if re.fullmatch(r"[0-9a-f]{40}", text):
        return "sha1-hex"
    if text:
        return "cdse-checksum-undecoded"
    return None


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 4)


@dataclass
class Candidate:
    cell_id: str
    aoi: str
    sensor: str
    collection: str
    item_id: str
    datetime: str | None
    acquisition_date: str | None
    platform: str | None
    product_name: str | None
    product_uuid: str | None
    product_type: str | None
    processing_level: str | None
    baseline: str | None
    processing_version: str | None
    tile: str | None
    relative_orbit: int | None
    orbit_state: str | None
    polarisations: list[str]
    cloud_cover: float | None
    cloud_statistics: dict[str, float] | None
    coverage_fraction: float
    footprint_type: str | None
    footprint_bbox: list[float] | None
    geometry: dict[str, object] | None
    s3_root: str | None
    item_url: str | None
    assets: list[dict[str, object]] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)
    ambiguous_fields: list[str] = field(default_factory=list)
    eligible: bool = False
    exclusion_reasons: list[str] = field(default_factory=list)
    flags: dict[str, bool] = field(default_factory=dict)

    @property
    def identity(self) -> tuple[str, int | None]:
        return (self.acquisition_date or "", self.relative_orbit)

    def to_dict(self, *, include_assets: bool = False) -> dict[str, object]:
        payload = {
            name: getattr(self, name)
            for name in (
                "cell_id",
                "aoi",
                "sensor",
                "collection",
                "item_id",
                "datetime",
                "acquisition_date",
                "platform",
                "product_name",
                "product_uuid",
                "product_type",
                "processing_level",
                "baseline",
                "processing_version",
                "tile",
                "relative_orbit",
                "orbit_state",
                "polarisations",
                "cloud_cover",
                "cloud_statistics",
                "coverage_fraction",
                "footprint_type",
                "footprint_bbox",
                "s3_root",
                "item_url",
                "missing_fields",
                "ambiguous_fields",
                "eligible",
                "exclusion_reasons",
                "flags",
            )
        }
        sizes = [asset.get("size_bytes") for asset in self.assets]
        payload["asset_count"] = len(self.assets)
        payload["asset_keys"] = [asset.get("key") for asset in self.assets]
        payload["size_complete"] = bool(self.assets) and all(
            size is not None for size in sizes
        )
        payload["total_asset_size_bytes"] = (
            sum(size for size in sizes if isinstance(size, int))
            if payload["size_complete"]
            else None
        )
        if include_assets:
            # Full asset objects (alternates, storage refs, local paths) remain in
            # the gzipped response snapshots.
            payload["assets"] = [
                {
                    key: asset.get(key)
                    for key in (
                        "key",
                        "href",
                        "media_type",
                        "roles",
                        "size_bytes",
                        "checksum",
                        "gsd",
                        "bands",
                    )
                }
                for asset in self.assets
            ]
        return payload


def analyse_item(item: Mapping[str, object], cell: WorkloadCell) -> Candidate:
    """Convert one STAC Item into a recorded candidate for an approved cell."""
    collection = str(item.get("collection") or "")
    if collection not in COLLECTIONS:
        raise DiscoveryError(f"Unsupported STAC collection: {collection!r}")
    sensor = SENSOR_BY_COLLECTION[collection]
    item_id = str(item.get("id") or "").strip()
    if not item_id:
        raise DiscoveryError("STAC item has no identifier.")
    properties = item.get("properties") or {}
    if not isinstance(properties, Mapping):
        raise DiscoveryError("STAC item properties must be an object.")

    raw_datetime = properties.get("datetime") or properties.get("start_datetime")
    datetime_text = str(raw_datetime) if raw_datetime else None
    acquisition_date = datetime_text[:10] if datetime_text else None

    assets = list(_asset_records(item))
    geometry = item.get("geometry")
    footprint_type = None
    footprint_bbox = None
    if isinstance(geometry, Mapping):
        footprint_type = str(geometry.get("type")) if geometry.get("type") else None
    raw_bbox = item.get("bbox")
    if isinstance(raw_bbox, list) and len(raw_bbox) == 4:
        footprint_bbox = [float(value) for value in raw_bbox]

    candidate = Candidate(
        cell_id=cell.cell_id,
        aoi=cell.aoi,
        sensor=sensor,
        collection=collection,
        item_id=item_id,
        datetime=datetime_text,
        acquisition_date=acquisition_date,
        platform=str(properties["platform"]) if properties.get("platform") else None,
        product_name=_product_name(item),
        product_uuid=_product_uuid(item),
        product_type=(
            str(properties["product:type"]) if properties.get("product:type") else None
        ),
        processing_level=(
            str(properties["processing:level"]) if properties.get("processing:level") else None
        ),
        baseline=None,
        processing_version=None,
        tile=None,
        relative_orbit=_as_int(properties.get("sat:relative_orbit")),
        orbit_state=(
            str(properties["sat:orbit_state"]) if properties.get("sat:orbit_state") else None
        ),
        polarisations=[
            str(value) for value in (properties.get("sar:polarizations") or ())
        ],
        cloud_cover=_as_float(properties.get("eo:cloud_cover")),
        cloud_statistics=(
            {
                str(key): float(value)
                for key, value in (properties.get("statistics") or {}).items()
                if isinstance(value, (int, float)) and not isinstance(value, bool)
            }
            if isinstance(properties.get("statistics"), Mapping)
            else None
        ),
        coverage_fraction=(
            coverage_fraction(geometry, cell.bbox) if isinstance(geometry, Mapping) else 0.0
        ),
        footprint_type=footprint_type,
        footprint_bbox=footprint_bbox,
        geometry=dict(geometry) if isinstance(geometry, Mapping) else None,
        s3_root=_s3_root(item),
        item_url=_item_url(item),
        assets=assets,
    )

    if sensor == "S2":
        candidate.tile = _s2_tile(item)
        candidate.baseline, candidate.processing_version = _s2_baseline(item)
        if candidate.tile is None:
            candidate.missing_fields.append("S2 MGRS tile (grid:code and item-id fallback)")
        if candidate.cloud_cover is None:
            candidate.missing_fields.append("eo:cloud_cover")
        if candidate.baseline is None:
            candidate.missing_fields.append("processing baseline token (Nxxxx in item id)")
        if candidate.processing_version is not None and candidate.baseline is not None:
            if candidate.baseline.lstrip("N") != candidate.processing_version.replace(".", ""):
                candidate.ambiguous_fields.append(
                    "baseline token and processing:version disagree "
                    f"({candidate.baseline} vs {candidate.processing_version})"
                )
    else:
        candidate.baseline = None
        candidate.processing_version = (
            str(properties["processing:version"])
            if properties.get("processing:version")
            else None
        )
        candidate.missing_fields.append(
            "S1 processing baseline (not exposed by STAC; requires the product manifest)"
        )
        if not candidate.polarisations:
            candidate.missing_fields.append("sar:polarizations")
        if candidate.relative_orbit is None:
            candidate.missing_fields.append("sat:relative_orbit")
        if candidate.orbit_state is None:
            candidate.missing_fields.append("sat:orbit_state")

    if candidate.datetime is None:
        candidate.missing_fields.append("datetime/start_datetime")
    if candidate.s3_root is None:
        candidate.missing_fields.append("s3://eodata/... product root")
    if candidate.item_url is None:
        candidate.missing_fields.append("STAC item self URL")
    if candidate.product_uuid is None:
        candidate.ambiguous_fields.append(
            "product UUID not in _private; parsed from Product asset href"
        )

    missing_sizes = [asset["key"] for asset in assets if asset["size_bytes"] is None]
    if missing_sizes:
        candidate.missing_fields.append(
            f"file:size absent for {len(missing_sizes)} asset(s): {', '.join(missing_sizes)}"
        )
    missing_checksums = [asset["key"] for asset in assets if not asset["checksum"]]
    if missing_checksums:
        candidate.missing_fields.append(
            f"file:checksum absent for {len(missing_checksums)} asset(s): "
            f"{', '.join(missing_checksums)}"
        )
    unreadable = sorted(
        {
            shape
            for asset in assets
            for shape in [_checksum_shape(asset["checksum"])]
            if shape == "cdse-checksum-undecoded"
        }
    )
    if unreadable:
        candidate.ambiguous_fields.append(
            "file:checksum uses an undecoded CDSE multihash-like encoding; "
            "it is not presented as sha256:<hex> or md5:<hex>"
        )

    # Eligibility for the approved workload (not a final asset pin).
    reasons = candidate.exclusion_reasons
    if acquisition_date is None:
        reasons.append("missing acquisition date")
    elif not (cell.start_date.isoformat() <= acquisition_date <= cell.end_date.isoformat()):
        reasons.append("acquisition date outside the approved inclusive window")
    if sensor == "S2":
        if candidate.tile is None or candidate.tile not in cell.s2_tiles:
            reasons.append(f"tile outside the approved list {list(cell.s2_tiles)}")
    else:
        if not (candidate.product_type or "").startswith("IW_GRDH_1S"):
            reasons.append("product:type is not an IW GRDH 1S product")
        if str(properties.get("sar:instrument_mode") or "") != "IW":
            reasons.append("sar:instrument_mode is not IW")
        if not set(S1_REQUIRED_POLARISATIONS).issubset(candidate.polarisations):
            reasons.append("VV and VH are not both listed")
    candidate.eligible = not reasons

    if sensor == "S2":
        candidate.flags["cloud_le_40_planning"] = (
            candidate.cloud_cover is not None
            and candidate.cloud_cover <= PLANNING_CLOUD_LIMIT
        )
    else:
        pass_, orbit = CORE_S1_LOOK[cell.aoi]
        candidate.flags["core_s1_look"] = (
            (candidate.platform or "").startswith("sentinel-1a")
            and candidate.orbit_state == pass_
            and candidate.relative_orbit == orbit
        )
    candidate.flags["full_aoi_coverage"] = candidate.coverage_fraction >= FULL_COVERAGE
    return candidate


# ---------------------------------------------------------------------------
# Cell-level summaries and recommendations
# ---------------------------------------------------------------------------


def _s1_groups(
    candidates: Iterable[Candidate], bbox: Sequence[float]
) -> list[dict[str, object]]:
    """Collapse S1 slices into (UTC date, relative orbit) datatake groups."""
    grouped: dict[tuple[str, int | None], list[Candidate]] = {}
    for candidate in candidates:
        if candidate.sensor != "S1":
            continue
        grouped.setdefault(candidate.identity, []).append(candidate)
    records = []
    for (sensing_date, orbit), items in sorted(grouped.items()):
        ordered = sorted(items, key=lambda item: item.datetime or "")
        geometries = [item.geometry for item in ordered if item.geometry]
        union_coverage = (
            _union_coverage_fraction(geometries, bbox) if geometries else 0.0
        )
        records.append(
            {
                "sensing_date": sensing_date,
                "relative_orbit": orbit,
                "relative_orbit_code": f"R{orbit:03d}" if orbit is not None else None,
                "orbit_state": ordered[0].orbit_state,
                "platforms": sorted({item.platform for item in ordered if item.platform}),
                "item_ids": [item.item_id for item in ordered],
                "item_count": len(ordered),
                "core_s1_look": any(item.flags.get("core_s1_look") for item in ordered),
                "full_aoi_coverage": union_coverage >= FULL_COVERAGE,
                "coverage_fraction": union_coverage,
                "max_item_coverage_fraction": max(
                    item.coverage_fraction for item in ordered
                ),
                "polarisations": sorted(
                    {pol for item in ordered for pol in item.polarisations}
                ),
            }
        )
    return records


def _recommend_s2(candidates: Iterable[Candidate], tiles: Sequence[str]) -> dict[str, object]:
    by_tile: dict[str, list[Candidate]] = {tile: [] for tile in tiles}
    for candidate in candidates:
        if candidate.sensor == "S2" and candidate.eligible and candidate.tile in by_tile:
            by_tile[candidate.tile].append(candidate)
    recommendations: dict[str, object] = {}
    for tile, items in by_tile.items():
        ordered = sorted(
            items,
            key=lambda item: (
                not item.flags.get("full_aoi_coverage"),
                item.cloud_cover is None,
                item.cloud_cover if item.cloud_cover is not None else 999.0,
                item.acquisition_date or "",
                item.item_id,
            ),
        )
        clear = [item for item in ordered if item.flags.get("cloud_le_40_planning")]
        chosen = clear[:3] if clear else ordered[:1]
        recommendations[tile] = {
            "eligible_count": len(items),
            "full_aoi_coverage_count": sum(
                1 for item in items if item.flags.get("full_aoi_coverage")
            ),
            "cloud_le_40_count": len(clear),
            "lowest_cloud_cover": (
                ordered[0].cloud_cover if ordered and ordered[0].cloud_cover is not None else None
            ),
            "basis": (
                "full-AOI-coverage scenes first, then the three lowest-cloud eligible "
                "scenes at or below the 40% planning indicator"
                if clear
                else "no eligible scene at or below 40% cloud; lowest-cloud fallback "
                "flagged, full-AOI coverage still ranked first"
            ),
            "recommended_item_ids": [item.item_id for item in chosen],
            "primary_item_id": chosen[0].item_id if chosen else None,
        }
    return recommendations


def _recommend_s1(
    candidates: Iterable[Candidate], bbox: Sequence[float], anchor_date: date
) -> dict[str, object]:
    groups = _s1_groups(candidates, bbox)
    core_full = [
        group
        for group in groups
        if group["core_s1_look"] and group["full_aoi_coverage"]
    ]
    core_partial = [
        group
        for group in groups
        if group["core_s1_look"] and not group["full_aoi_coverage"]
    ]
    other = [group for group in groups if not group["core_s1_look"]]
    preferred = core_full or core_partial
    anchor = (
        min(
            preferred,
            key=lambda group: (
                abs(date.fromisoformat(group["sensing_date"]) - anchor_date),
                group["sensing_date"],
            ),
        )
        if preferred
        else None
    )
    return {
        "distinct_date_orbit_groups": len(groups),
        "core_look_full_coverage_dates": [g["sensing_date"] for g in core_full],
        "core_look_partial_coverage_dates": [g["sensing_date"] for g in core_partial],
        "other_orbit_groups": len(other),
        "fallback_to_partial": not core_full,
        "anchor_sensing_date": anchor["sensing_date"] if anchor else None,
        "anchor_item_ids": list(anchor["item_ids"]) if anchor else [],
        "recommended_item_ids": [
            item_id for group in preferred for item_id in group["item_ids"]
        ],
        "groups": groups,
        "basis": (
            "core look = S1A IW GRDH VV+VH on the Task 12 ascending orbit; "
            "full-coverage groups are preferred; the anchor is the datatake "
            "closest to the window midpoint; partial and other-orbit groups "
            "are retained as evidence, not substitutes"
        ),
    }


def summarise_cell(cell: WorkloadCell, candidates: Sequence[Candidate]) -> dict[str, object]:
    s2 = [candidate for candidate in candidates if candidate.sensor == "S2"]
    s1 = [candidate for candidate in candidates if candidate.sensor == "S1"]
    present_tiles = sorted({candidate.tile for candidate in s2 if candidate.tile})
    missing_tiles = [tile for tile in cell.s2_tiles if tile not in present_tiles]
    s2_recommendations = _recommend_s2(s2, cell.s2_tiles)
    anchor_date = cell.start_date + (cell.end_date - cell.start_date) / 2
    s1_recommendations = _recommend_s1(s1, cell.bbox, anchor_date)
    shortlist_ids = [
        item_id
        for entry in s2_recommendations.values()
        for item_id in entry["recommended_item_ids"]
    ] + list(s1_recommendations["recommended_item_ids"])
    deduplicated_shortlist = list(dict.fromkeys(shortlist_ids))
    return {
        "cell_id": cell.cell_id,
        "aoi": cell.aoi,
        "year": cell.year,
        "season": cell.season,
        "window": {
            "start_inclusive": cell.start_date.isoformat(),
            "end_inclusive": cell.end_date.isoformat(),
            "end_exclusive_query": (cell.end_date + timedelta(days=1)).isoformat(),
        },
        "s2_tiles_approved": list(cell.s2_tiles),
        "replay_of": cell.replay_of,
        "s2": {
            "returned": len(s2),
            "eligible": sum(1 for candidate in s2 if candidate.eligible),
            "cloud_le_40": sum(1 for candidate in s2 if candidate.flags.get("cloud_le_40_planning")),
            "tiles_present": present_tiles,
            "tiles_missing": missing_tiles,
            "recommendations": s2_recommendations,
        },
        "s1": {
            "returned": len(s1),
            "eligible": sum(1 for candidate in s1 if candidate.eligible),
            "recommendations": s1_recommendations,
        },
        "shortlist_item_ids": deduplicated_shortlist,
    }


def build_index(
    cells: Sequence[WorkloadCell],
    queries: Sequence[dict[str, object]],
    candidates_by_cell: Mapping[str, Sequence[Candidate]],
) -> dict[str, object]:
    cell_summaries = []
    for cell in cells:
        candidates = candidates_by_cell.get(cell.cell_id, ())
        summary = summarise_cell(cell, candidates)
        summary["candidates"] = [
            candidate.to_dict()
            for candidate in sorted(
                candidates, key=lambda item: (item.sensor, item.acquisition_date or "", item.item_id)
            )
        ]
        by_id = {candidate.item_id: candidate for candidate in candidates}
        summary["shortlist"] = [
            by_id[item_id].to_dict(include_assets=True)
            for item_id in summary["shortlist_item_ids"]
            if item_id in by_id
        ]
        cell_summaries.append(summary)
    return {
        "schema_version": SCHEMA_VERSION,
        "endpoint": STAC_SEARCH_URL,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "access": {
            "authentication": "anonymous public STAC only",
            "s3_requests": 0,
            "downloads": 0,
            "jobs": 0,
            "credits": 0,
        },
        "planning_cloud_limit_percent": PLANNING_CLOUD_LIMIT,
        "coverage_grid": COVERAGE_GRID,
        "core_s1_look": {
            aoi: {"orbit_state": state, "relative_orbit": orbit}
            for aoi, (state, orbit) in CORE_S1_LOOK.items()
        },
        "workload": [
            {
                "cell_id": cell.cell_id,
                "aoi": cell.aoi,
                "year": cell.year,
                "season": cell.season,
                "start_inclusive": cell.start_date.isoformat(),
                "end_inclusive": cell.end_date.isoformat(),
                "s2_tiles": list(cell.s2_tiles),
                "replay_of": cell.replay_of,
            }
            for cell in cells
        ],
        "workload_entries": [
            {
                "cell_id": cell.cell_id,
                "aoi": cell.aoi,
                "year": cell.year,
                "season": cell.season,
                "replay_of": cell.replay_of,
            }
            for cell in workload_entries()
        ],
        "replays": [
            {
                "cell_id": cell.cell_id,
                "replays_cell_id": cell.replay_of,
                "same_query_as": cell.replay_of,
            }
            for cell in workload_entries()
            if cell.replay_of
        ],
        "queries": list(queries),
        "cells": cell_summaries,
        "totals": {
            "cells": len(cells),
            "queries": len(queries),
            "candidates": sum(len(value) for value in candidates_by_cell.values()),
            "shortlist_candidates": sum(len(cell["shortlist"]) for cell in cell_summaries),
            "s1_candidates": sum(
                1 for items in candidates_by_cell.values() for item in items if item.sensor == "S1"
            ),
            "s2_candidates": sum(
                1 for items in candidates_by_cell.values() for item in items if item.sensor == "S2"
            ),
        },
    }


# ---------------------------------------------------------------------------
# Live anonymous STAC queries
# ---------------------------------------------------------------------------


def search_body(cell: WorkloadCell, collection: str, limit: int = 100) -> dict[str, object]:
    if collection not in COLLECTIONS:
        raise DiscoveryError(f"Unsupported collection: {collection}")
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise DiscoveryError("STAC limit must be an integer between 1 and 1000.")
    return {
        "collections": [collection],
        "bbox": list(cell.bbox),
        "datetime": f"{cell.start_utc}/{cell.end_utc}",
        "limit": limit,
    }


def _pace_requests() -> None:
    """Keep live requests below the public WAF rate limit."""
    global _LAST_REQUEST_TIME
    wait = _LAST_REQUEST_TIME + MIN_REQUEST_INTERVAL_SECONDS - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _LAST_REQUEST_TIME = time.monotonic()


def fetch_search(
    body: Mapping[str, object], *, timeout: int = 90, attempts: int = 8
) -> tuple[dict[str, object], str | None]:
    payload = json.dumps(body).encode("utf-8")
    request = Request(
        STAC_SEARCH_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "nigeria-freshwater-dynamics/1.0 (public STAC discovery)",
        },
        method="POST",
    )
    last_error: Exception | None = None
    for attempt in range(attempts):
        _pace_requests()
        try:
            with urlopen(request, timeout=timeout) as response:  # noqa: S310 - fixed https URL
                data = json.loads(response.read().decode("utf-8"))
                return data, response.headers.get("Date")
        except Exception as error:  # pragma: no cover - live transport
            last_error = error
            if attempt + 1 < attempts:
                retry_after = 0
                headers = getattr(error, "headers", None)
                if headers is not None:
                    try:
                        retry_after = int(headers.get("Retry-After") or 0)
                    except (TypeError, ValueError):
                        retry_after = 0
                time.sleep(max(retry_after, 10 * (attempt + 1)))
    raise DiscoveryError(f"STAC search failed after {attempts} attempts: {last_error}")


def workload_entries(
    workload: Sequence[WorkloadCell] = WORKLOAD,
) -> list[WorkloadCell]:
    """All frozen workload entries, including the determinism replay."""
    return list(workload)


def unique_cells(workload: Sequence[WorkloadCell] = WORKLOAD) -> list[WorkloadCell]:
    """The 12 primary cells; the determinism replay shares its original query."""
    seen: set[tuple[str, int, str]] = set()
    cells = []
    for cell in workload:
        key = (cell.aoi, cell.year, cell.season)
        if key in seen:
            continue
        seen.add(key)
        cells.append(cell)
    return cells


def snapshot_path(
    cell: WorkloadCell, collection: str, base_dir: Path = SNAPSHOT_DIR
) -> Path:
    return base_dir / f"{cell.aoi}_{cell.year}_{cell.season}" / f"{collection}.json.gz"


def write_snapshot(
    cell: WorkloadCell,
    collection: str,
    body: Mapping[str, object],
    response: Mapping[str, object],
    response_date: str | None,
    *,
    base_dir: Path = SNAPSHOT_DIR,
) -> dict[str, object]:
    path = snapshot_path(cell, collection, base_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    features = response.get("features") or []
    if not isinstance(features, list):
        raise DiscoveryError("STAC response features must be a list.")
    ordered = sorted(
        (feature for feature in features if isinstance(feature, Mapping)),
        key=lambda feature: (
            str((feature.get("properties") or {}).get("datetime") or ""),
            str(feature.get("id") or ""),
        ),
    )
    payload = {
        "schema_version": SCHEMA_VERSION,
        "cell": {
            "cell_id": cell.cell_id,
            "aoi": cell.aoi,
            "year": cell.year,
            "season": cell.season,
            "start_inclusive": cell.start_date.isoformat(),
            "end_inclusive": cell.end_date.isoformat(),
        },
        "request": {"method": "POST", "url": STAC_SEARCH_URL, "body": dict(body)},
        "response": {
            "date_header_utc": response_date,
            "number_returned": response.get("numberReturned", len(ordered)),
            "number_matched": response.get("numberMatched"),
            "features": ordered,
        },
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    compressed = gzip.compress(raw, compresslevel=9, mtime=0)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(compressed)
    temporary.replace(path)
    return {
        "snapshot": str(path).replace("\\", "/"),
        "snapshot_bytes": len(compressed),
        "snapshot_sha256": sha256(compressed).hexdigest(),
    }


def write_index(index: Mapping[str, object], path: Path = INDEX_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(index, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)
    return path


def run_live(
    write: bool,
    *,
    snapshot_dir: Path = SNAPSHOT_DIR,
    index_path: Path = INDEX_PATH,
) -> dict[str, object]:
    cells = unique_cells()
    queries: list[dict[str, object]] = []
    candidates_by_cell: dict[str, list[Candidate]] = {cell.cell_id: [] for cell in cells}
    for cell in cells:
        for collection in COLLECTIONS:
            body = search_body(cell, collection)
            response, response_date = fetch_search(body)
            features = response.get("features") or []
            if response.get("numberReturned") == body["limit"]:
                raise DiscoveryError(
                    f"{cell.cell_id} {collection} returned the page limit; pagination is required"
                )
            query: dict[str, object] = {
                "cell_id": cell.cell_id,
                "collection": collection,
                "request": {"method": "POST", "url": STAC_SEARCH_URL, "body": body},
                "response_date_utc": response_date,
                "number_returned": len(features),
                "snapshot": str(snapshot_path(cell, collection, snapshot_dir)).replace("\\", "/"),
            }
            if write:
                query.update(
                    write_snapshot(
                        cell,
                        collection,
                        body,
                        response,
                        response_date,
                        base_dir=snapshot_dir,
                    )
                )
            queries.append(query)
            for feature in features:
                if isinstance(feature, Mapping):
                    candidates_by_cell[cell.cell_id].append(analyse_item(feature, cell))
    index = build_index(cells, queries, candidates_by_cell)
    if write:
        write_index(index, index_path)
    return index


def run_from_snapshots(
    *,
    snapshot_dir: Path = SNAPSHOT_DIR,
    index_path: Path = INDEX_PATH,
    write: bool = True,
) -> dict[str, object]:
    """Rebuild the index from saved anonymous STAC responses (no network)."""
    cells = unique_cells()
    queries: list[dict[str, object]] = []
    candidates_by_cell: dict[str, list[Candidate]] = {cell.cell_id: [] for cell in cells}
    for cell in cells:
        for collection in COLLECTIONS:
            path = snapshot_path(cell, collection, snapshot_dir)
            if not path.exists():
                raise DiscoveryError(f"Snapshot is missing: {path}")
            compressed = path.read_bytes()
            payload = json.loads(gzip.decompress(compressed).decode("utf-8"))
            response = payload["response"]
            features = response.get("features") or []
            queries.append(
                {
                    "cell_id": cell.cell_id,
                    "collection": collection,
                    "request": payload["request"],
                    "response_date_utc": response.get("date_header_utc"),
                    "number_returned": response.get("number_returned", len(features)),
                    "snapshot": str(path).replace("\\", "/"),
                    "snapshot_bytes": len(compressed),
                    "snapshot_sha256": sha256(compressed).hexdigest(),
                }
            )
            for feature in features:
                if isinstance(feature, Mapping):
                    candidates_by_cell[cell.cell_id].append(analyse_item(feature, cell))
    index = build_index(cells, queries, candidates_by_cell)
    if write:
        write_index(index, index_path)
    return index


def _print_summary(index: Mapping[str, object]) -> None:
    totals = index["totals"]
    print(
        f"cells={totals['cells']} queries={totals['queries']} "
        f"candidates={totals['candidates']} "
        f"(S2={totals['s2_candidates']}, S1={totals['s1_candidates']})"
    )
    for cell in index["cells"]:
        s2 = cell["s2"]
        s1 = cell["s1"]
        print(
            f"{cell['cell_id']}: S2 returned={s2['returned']} eligible={s2['eligible']} "
            f"cloud<=40={s2['cloud_le_40']} tiles={s2['tiles_present']} "
            f"missing={s2['tiles_missing']} | S1 returned={s1['returned']} "
            f"eligible={s1['eligible']} groups={s1['recommendations']['distinct_date_orbit_groups']} "
            f"core_full={len(s1['recommendations']['core_look_full_coverage_dates'])}"
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write",
        action="store_true",
        help="write STAC response snapshots and the candidate index",
    )
    parser.add_argument(
        "--from-snapshots",
        action="store_true",
        help="rebuild the candidate index from saved snapshots without network access",
    )
    args = parser.parse_args(argv)
    if args.from_snapshots:
        index = run_from_snapshots(write=args.write)
    else:
        index = run_live(write=args.write)
    _print_summary(index)
    if args.write:
        print(f"wrote {INDEX_PATH}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
