"""CDSE catalogue request builders and response parsers.

The functions here are pure/offline: they build STAC or OData requests and parse
synthetic or saved response dictionaries. They never perform network access.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import re
from typing import Iterable, Mapping, Sequence
from urllib.parse import urlencode

from pilot.acquisition.workload import WorkloadCell

STAC_ENDPOINT = "https://stac.dataspace.copernicus.eu/v1/search"
ODATA_ENDPOINT = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"

COLLECTIONS: dict[str, tuple[str, str]] = {
    "sentinel-1-grd": ("SENTINEL-1", "GRD"),
    "sentinel-2-l2a": ("SENTINEL-2", "L2A"),
}

_TILE_IN_ID = re.compile(r"_(T\d{2}[A-Z]{3})_")
_MGRS_CODE = re.compile(r"^(?:MGRS-)?T?(\d{2}[A-Z]{3})$")


class CatalogueError(ValueError):
    """A request or catalogue record violates the approved contract."""


class ProductRevisionConflict(CatalogueError):
    """One product identifier appears with more than one revision."""


@dataclass(frozen=True)
class AssetInfo:
    name: str
    href: str
    size_bytes: int | None = None
    checksum: str | None = None

    def __post_init__(self) -> None:
        if not self.name or not self.href:
            raise CatalogueError("Every asset requires a name and an href.")
        if self.size_bytes is not None and (
            type(self.size_bytes) is not int or self.size_bytes < 0
        ):
            raise CatalogueError("Asset size must be a non-negative integer.")


@dataclass(frozen=True)
class ProductRecord:
    collection: str
    product_id: str
    acquisition_date: str
    mission: str
    product_type: str
    revision: str
    tile: str | None = None
    relative_orbit: str | None = None
    platform: str | None = None
    size_bytes: int | None = None
    assets: tuple[AssetInfo, ...] = ()

    def __post_init__(self) -> None:
        if self.collection not in COLLECTIONS:
            raise CatalogueError(f"Unsupported collection: {self.collection}")
        expected_mission, expected_type = COLLECTIONS[self.collection]
        if (self.mission, self.product_type) != (expected_mission, expected_type):
            raise CatalogueError("Mission/product type does not match the collection.")
        if not self.product_id.strip():
            raise CatalogueError("Product identifier is required.")
        try:
            date.fromisoformat(self.acquisition_date)
        except ValueError as exc:
            raise CatalogueError("Acquisition date must be ISO YYYY-MM-DD.") from exc
        if not self.revision.strip():
            raise CatalogueError("A product revision/baseline is required.")
        if self.mission == "SENTINEL-2":
            if not self.tile or not re.fullmatch(r"T\d{2}[A-Z]{3}", self.tile):
                raise CatalogueError("Sentinel-2 records require an MGRS tile.")
        if self.size_bytes is not None and (
            type(self.size_bytes) is not int or self.size_bytes < 0
        ):
            raise CatalogueError("Product size must be a non-negative integer.")


@dataclass(frozen=True)
class DuplicateGroup:
    product_id: str
    collection: str
    revisions: tuple[str, ...]
    count: int


def _bbox_list(bbox: Sequence[float]) -> list[float]:
    values = tuple(float(value) for value in bbox)
    if len(values) != 4:
        raise CatalogueError("bbox must be (west, south, east, north).")
    west, south, east, north = values
    if not (west < east and south < north):
        raise CatalogueError("bbox bounds must be ordered and non-empty.")
    return [west, south, east, north]


def stac_search_body(
    collection: str,
    bbox: Sequence[float],
    start: str,
    end: str,
    limit: int = 100,
) -> dict[str, object]:
    """Build a CDSE STAC search body. ``end`` is exclusive in the approved windows."""
    if collection not in COLLECTIONS:
        raise CatalogueError(f"Unsupported collection: {collection}")
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise CatalogueError("STAC limit must be an integer between 1 and 1000.")
    if not (start < end):
        raise CatalogueError("The start of a search window must precede its end.")
    return {
        "collections": [collection],
        "bbox": _bbox_list(bbox),
        "datetime": f"{start}/{end}",
        "limit": limit,
    }


def stac_search_request(
    collection: str, bbox: Sequence[float], start: str, end: str, limit: int = 100
) -> tuple[str, str, dict[str, object]]:
    return "POST", STAC_ENDPOINT, stac_search_body(collection, bbox, start, end, limit)


def odata_products_url(
    collection: str,
    bbox: Sequence[float],
    start: str,
    end: str,
    top: int = 100,
) -> str:
    """Build an OData Products URL with collection, time and AOI filters."""
    if collection not in COLLECTIONS:
        raise CatalogueError(f"Unsupported collection: {collection}")
    if not 1 <= top <= 1000:
        raise CatalogueError("OData top must be between 1 and 1000.")
    west, south, east, north = _bbox_list(bbox)
    collection_name = COLLECTIONS[collection][0]
    polygon = (
        f"POLYGON(({west} {south},{east} {south},{east} {north},"
        f"{west} {north},{west} {south}))"
    )
    filters = [
        f"Collection/Name eq '{collection_name}'",
        f"ContentDate/Start ge {start}",
        f"ContentDate/Start lt {end}",
        "OData.CSC.Intersects(area=geography'SRID=4326;" + polygon + "')",
    ]
    query = urlencode(
        {
            "$filter": " and ".join(filters),
            "$top": top,
            "$orderby": "ContentDate/Start asc",
            "$expand": "Attributes,Assets",
        }
    )
    return f"{ODATA_ENDPOINT}?{query}"


def _normalise_orbit(value: object) -> str | None:
    if value is None or str(value).strip() == "":
        return None
    text = str(value).strip()
    match = re.fullmatch(r"[Rr]?(\d{1,3})", text)
    if not match:
        return None
    return f"R{int(match.group(1)):03d}"


def _normalise_tile(value: object) -> str | None:
    if value is None:
        return None
    match = _MGRS_CODE.fullmatch(str(value).strip())
    return f"T{match.group(1)}" if match else None


def _tile_from_id(product_id: str) -> str | None:
    match = _TILE_IN_ID.search(product_id)
    return match.group(1) if match else None


def _date_from_value(value: object) -> str:
    text = str(value).strip()
    try:
        return date.fromisoformat(text[:10]).isoformat()
    except ValueError as exc:
        raise CatalogueError("Catalogue record has an invalid acquisition date.") from exc


def _asset_from_stac(name: str, asset: Mapping[str, object]) -> AssetInfo:
    href = str(asset.get("href", ""))
    size = asset.get("file:size", asset.get("size"))
    checksum = asset.get("checksum:multihash", asset.get("file:checksum"))
    return AssetInfo(
        name=name,
        href=href,
        size_bytes=int(size) if isinstance(size, (int, float)) else None,
        checksum=str(checksum) if checksum else None,
    )


def parse_stac_item(item: Mapping[str, object]) -> ProductRecord:
    collection = str(item.get("collection", ""))
    if collection not in COLLECTIONS:
        raise CatalogueError(f"Unsupported or missing collection: {collection!r}")
    properties = item.get("properties") or {}
    if not isinstance(properties, Mapping):
        raise CatalogueError("STAC item properties must be an object.")
    product_id = str(item.get("id", "")).strip()
    if not product_id:
        raise CatalogueError("STAC item has no identifier.")

    mission, product_type = COLLECTIONS[collection]
    baseline = (
        properties.get("processing:baseline")
        or properties.get("processingBaseline")
        or properties.get("s2:processing_baseline")
    )
    revision = str(baseline).strip() if baseline not in (None, "") else "unknown"

    raw_datetime = properties.get("datetime") or properties.get("start_datetime")
    if not raw_datetime:
        raise CatalogueError("STAC item has no acquisition datetime.")
    acquisition_date = _date_from_value(raw_datetime)

    tile = (
        _normalise_tile(properties.get("s2:mgrs_tile"))
        or _normalise_tile(properties.get("grid:code"))
        or _tile_from_id(product_id)
    )
    orbit = _normalise_orbit(
        properties.get("relativeOrbitNumber")
        or properties.get("s1:relative_orbit")
        or properties.get("orbit:relative")
    )

    assets_value = item.get("assets") or {}
    if not isinstance(assets_value, Mapping):
        raise CatalogueError("STAC assets must be an object.")
    assets = tuple(
        _asset_from_stac(str(name), asset)
        for name, asset in assets_value.items()
        if isinstance(asset, Mapping)
    )
    sizes = [asset.size_bytes for asset in assets]
    size_bytes = (
        sum(size for size in sizes if size is not None)
        if assets and all(size is not None for size in sizes)
        else None
    )

    platform = properties.get("platform") or properties.get("constellation")
    return ProductRecord(
        collection=collection,
        product_id=product_id,
        acquisition_date=acquisition_date,
        mission=mission,
        product_type=product_type,
        revision=revision,
        tile=tile if mission == "SENTINEL-2" else None,
        relative_orbit=orbit,
        platform=str(platform) if platform else None,
        size_bytes=int(size_bytes) if size_bytes is not None else None,
        assets=assets,
    )


def parse_odata_entry(entry: Mapping[str, object], collection: str) -> ProductRecord:
    if collection not in COLLECTIONS:
        raise CatalogueError(f"Unsupported collection: {collection}")
    product_id = str(entry.get("Id") or entry.get("Name") or "").strip()
    if not product_id:
        raise CatalogueError("OData entry has no identifier.")
    content_date = entry.get("ContentDate") or {}
    if not isinstance(content_date, Mapping) or not content_date.get("Start"):
        raise CatalogueError("OData entry has no ContentDate/Start.")
    acquisition_date = _date_from_value(content_date["Start"])

    attributes: dict[str, str] = {}
    for attribute in entry.get("Attributes") or ():
        if isinstance(attribute, Mapping) and "Name" in attribute:
            attributes[str(attribute["Name"]).lower()] = str(attribute.get("Value", ""))

    baseline = (
        attributes.get("processingbaseline")
        or attributes.get("processing_baseline")
        or entry.get("processingBaseline")
    )
    revision = str(baseline).strip() if baseline not in (None, "") else "unknown"

    mission, product_type = COLLECTIONS[collection]
    tile = (
        _normalise_tile(attributes.get("tileid"))
        or _normalise_tile(attributes.get("tile_id"))
        or _tile_from_id(product_id)
    )
    orbit = _normalise_orbit(
        attributes.get("relativeorbitnumber")
        or attributes.get("relative_orbit_number")
        or entry.get("relativeOrbitNumber")
    )

    assets: list[AssetInfo] = []
    for raw_asset in entry.get("Assets") or ():
        if not isinstance(raw_asset, Mapping):
            continue
        name = str(raw_asset.get("Name") or raw_asset.get("Id") or "asset")
        href = str(
            raw_asset.get("DownloadLink")
            or raw_asset.get("href")
            or f"{ODATA_ENDPOINT}({product_id})/$value"
        )
        size = raw_asset.get("Size")
        assets.append(
            AssetInfo(
                name=name,
                href=href,
                size_bytes=int(size) if isinstance(size, (int, float)) else None,
                checksum=str(raw_asset.get("Checksum")) if raw_asset.get("Checksum") else None,
            )
        )
    sizes = [asset.size_bytes for asset in assets]
    size_bytes = (
        sum(size for size in sizes if size is not None)
        if assets and all(size is not None for size in sizes)
        else None
    )

    return ProductRecord(
        collection=collection,
        product_id=product_id,
        acquisition_date=acquisition_date,
        mission=mission,
        product_type=product_type,
        revision=revision,
        tile=tile if mission == "SENTINEL-2" else None,
        relative_orbit=orbit,
        platform=str(entry.get("platform") or "") or None,
        size_bytes=int(size_bytes) if size_bytes is not None else None,
        assets=tuple(assets),
    )


def detect_duplicates(records: Iterable[ProductRecord]) -> tuple[DuplicateGroup, ...]:
    """Report repeated product identifiers, including revision conflicts."""
    grouped: dict[str, list[ProductRecord]] = {}
    for record in records:
        grouped.setdefault(record.product_id, []).append(record)
    groups = []
    for product_id, items in grouped.items():
        if len(items) > 1:
            groups.append(
                DuplicateGroup(
                    product_id=product_id,
                    collection=items[0].collection,
                    revisions=tuple(sorted({item.revision for item in items})),
                    count=len(items),
                )
            )
    return tuple(sorted(groups, key=lambda group: group.product_id))


def detect_overlaps(records: Iterable[ProductRecord]) -> tuple[tuple[ProductRecord, ...], ...]:
    """Group records that describe the same acquisition key but different products.

    The key is (collection, acquisition date, tile for S2 or relative orbit for S1).
    LOK's two S2 tiles therefore remain separate while a reprocessed duplicate of the
    same tile/date is surfaced.
    """
    grouped: dict[tuple[str, str, str | None], list[ProductRecord]] = {}
    for record in records:
        key = (record.collection, record.acquisition_date, record.tile or record.relative_orbit)
        grouped.setdefault(key, []).append(record)
    return tuple(
        tuple(items)
        for _, items in sorted(grouped.items())
        if len({item.product_id for item in items}) > 1
    )


def deduplicate(records: Iterable[ProductRecord]) -> tuple[ProductRecord, ...]:
    """Remove exact repeats but refuse to choose between conflicting revisions."""
    grouped: dict[str, list[ProductRecord]] = {}
    for record in records:
        grouped.setdefault(record.product_id, []).append(record)
    unique: list[ProductRecord] = []
    for product_id in sorted(grouped):
        items = grouped[product_id]
        revisions = {item.revision for item in items}
        if len(revisions) > 1:
            raise ProductRevisionConflict(
                f"{product_id} appears with revisions {sorted(revisions)}; "
                "pin one revision explicitly."
            )
        unique.append(items[0])
    return tuple(unique)


def records_for_cell(
    records: Iterable[ProductRecord], cell: WorkloadCell
) -> tuple[ProductRecord, ...]:
    """Select records inside the cell window and approved tile list (LOK: both)."""
    selected = []
    for record in records:
        if not (
            cell.start_date.isoformat()
            <= record.acquisition_date
            <= cell.end_date.isoformat()
        ):
            continue
        if record.mission == "SENTINEL-2" and record.tile not in cell.s2_tiles:
            continue
        selected.append(record)
    return tuple(sorted(selected, key=lambda item: (item.acquisition_date, item.product_id)))


def missing_s2_tiles(
    records: Iterable[ProductRecord], cell: WorkloadCell
) -> tuple[str, ...]:
    seen = {record.tile for record in records if record.mission == "SENTINEL-2"}
    return tuple(tile for tile in cell.s2_tiles if tile not in seen)
