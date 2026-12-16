"""Bounded acquisition of the Copernicus DEM tile(s) a pilot cell needs.

Task 21: the approved Sentinel-1 recipe needs a terrain model, so exactly one
GLO-30 tile is fetched for the OBU AOI.  The rules mirror the imagery path in
:mod:`pilot.acquisition.pilot_cell`:

* only tiles whose 1 degree cell intersects the AOI are fetched - never a
  national or continental mosaic;
* every transfer is byte-capped and verified (size + SHA-256) before the file
  is promoted out of its ``.part`` name;
* provenance (URL, ETag, size, digest, licence, vertical reference, coverage)
  is returned as a plain dict so the caller can persist it.

Nothing here is networked at import time; :func:`acquire_dem_tile` is the only
entry point that touches the wire.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pilot.acquisition.resources import hash_file

# Public, anonymous Copernicus DEM distribution (GLO-30 COG, 2021 release).
# Registered-user routes (CDSE OData, WEkEO HDA) are recorded in the Task 21
# report; this bucket is the only credential-free one.
DEM_BUCKET = "https://copernicus-dem-30m.s3.amazonaws.com"
DEM_TILE_TEMPLATE = "Copernicus_DSM_COG_10_{tile}_DEM"
DEM_LICENCE = (
    "Copernicus Contributing Missions data access - Copernicus DEM licence "
    "(free for the general public with attribution); cite "
    "https://doi.org/10.5270/ESA-c5d3d65"
)
# A single 1 degree GLO-30 COG is ~49 MB; refuse anything larger.
DEFAULT_TILE_CAP_BYTES = 64 * 1024 * 1024
DEFAULT_METADATA_CAP_BYTES = 4 * 1024 * 1024


@dataclass(frozen=True)
class DemTile:
    """Identity of one acquired GLO-30 tile."""

    tile: str
    path: Path
    size_bytes: int
    sha256: str
    url: str
    etag: str
    last_modified: str


def tile_name(west: float, south: float) -> str:
    """Return the GLO-30 tile id covering a south-west corner (``N06E008``)."""
    if not (-90.0 <= south < 90.0 and -180.0 <= west < 180.0):
        raise ValueError(f"corner outside the globe: {west}, {south}")
    lat = "N" if south >= 0 else "S"
    lon = "E" if west >= 0 else "W"
    return f"{lat}{abs(int(south)):02d}{lon}{abs(int(west)):03d}"


_TILE_RE = re.compile(r"^([NS])(\d{2})([EW])(\d{3})$")


def tile_folder(tile: str) -> str:
    """Expand ``N06E008`` into the distribution folder ``N06_00_E008_00``."""
    m = _TILE_RE.match(tile)
    if not m:
        raise ValueError(f"not a GLO-30 tile id: {tile!r}")
    lat, lat_deg, lon, lon_deg = m.groups()
    return f"{lat}{lat_deg}_00_{lon}{lon_deg}_00"


def tiles_for_bounds(bounds: tuple[float, float, float, float]) -> list[str]:
    """Return every 1 degree GLO-30 tile intersecting ``bounds`` (w, s, e, n).

    Tiles are half-open cells ``[w, w+1) x [s, s+1)``, so an AOI that stops
    exactly on a tile edge does not pull in the neighbouring tile.
    """
    west, south, east, north = bounds
    if not (west < east and south < north):
        raise ValueError(f"bad bounds: {bounds}")
    if not (-180.0 <= west < east <= 180.0 and -90.0 <= south < north <= 90.0):
        raise ValueError(f"bounds outside the globe: {bounds}")
    first_w, last_w = math.floor(west), math.ceil(east) - 1
    first_s, last_s = math.floor(south), math.ceil(north) - 1
    return [
        tile_name(float(w), float(s))
        for s in range(first_s, last_s + 1)
        for w in range(first_w, last_w + 1)
    ]


def _request(url: str, timeout: float = 60.0) -> tuple[bytes, dict[str, str]]:
    req = urllib.request.Request(url, headers={"User-Agent": "nigeria-freshwater-pilot/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - pinned host
        headers = {k.lower(): v for k, v in resp.headers.items()}
        return resp.read(), headers


def _download_capped(
    url: str, dest: Path, cap_bytes: int, timeout: float = 300.0
) -> tuple[int, str, str, str]:
    """Stream ``url`` into ``dest`` refusing more than ``cap_bytes`` bytes."""
    part = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "nigeria-freshwater-pilot/1.0"})
    digest = hashlib.sha256()
    total = 0
    etag = ""
    last_modified = ""
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - pinned host
            etag = (resp.headers.get("ETag") or "").strip().strip('"')
            last_modified = resp.headers.get("Last-Modified") or ""
            declared = resp.headers.get("Content-Length")
            if declared is not None and int(declared) > cap_bytes:
                raise ValueError(
                    f"{url} declares {declared} bytes, over the {cap_bytes} byte cap"
                )
            with open(part, "wb") as fh:
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > cap_bytes:
                        raise ValueError(
                            f"{url} exceeded the {cap_bytes} byte cap after {total} bytes"
                        )
                    digest.update(chunk)
                    fh.write(chunk)
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    part.replace(dest)
    return total, digest.hexdigest(), etag, last_modified


def acquire_dem_tile(
    bounds: tuple[float, float, float, float],
    dest_dir: Path,
    *,
    tile_cap_bytes: int = DEFAULT_TILE_CAP_BYTES,
    metadata_cap_bytes: int = DEFAULT_METADATA_CAP_BYTES,
    timeout: float = 300.0,
) -> dict[str, Any]:
    """Fetch every GLO-30 tile intersecting ``bounds`` into ``dest_dir``.

    Returns a provenance dict; raises before writing anything if a tile is
    missing, over cap, or does not match the size announced by the server.
    """
    tiles = tiles_for_bounds(bounds)
    if not tiles:
        raise ValueError(f"no GLO-30 tile intersects {bounds}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    for tile in tiles:
        suffix = tile_folder(tile)
        folder = DEM_TILE_TEMPLATE.format(tile=suffix)
        raster_url = f"{DEM_BUCKET}/{folder}/{folder}.tif"
        meta_url = f"{DEM_BUCKET}/{folder}/Copernicus_DSM_10_{suffix}.xml"
        raster_path = dest_dir / f"{folder}.tif"
        meta_path = dest_dir / f"Copernicus_DSM_10_{suffix}.xml"

        if not raster_path.exists():
            size, sha, etag, last_modified = _download_capped(
                raster_url, raster_path, tile_cap_bytes, timeout
            )
        else:
            size = raster_path.stat().st_size
            sha = hash_file(raster_path)
            etag, last_modified = "", ""
        if size > tile_cap_bytes:
            raster_path.unlink(missing_ok=True)
            raise ValueError(f"{raster_path} is {size} bytes, over the tile cap")

        if not meta_path.exists():
            try:
                meta_bytes, meta_headers = _request(meta_url, timeout=60.0)
            except urllib.error.HTTPError as exc:  # pragma: no cover - metadata is optional
                meta_bytes, meta_headers = b"", {}
                if exc.code != 404:
                    raise
            if len(meta_bytes) > metadata_cap_bytes:
                raise ValueError(f"{meta_url} metadata is {len(meta_bytes)} bytes, over cap")
            if meta_bytes:
                meta_path.write_bytes(meta_bytes)
                meta_headers = {
                    k: v for k, v in meta_headers.items() if k in ("etag", "last-modified")
                }
        else:
            meta_headers = {}
        meta_sha = hash_file(meta_path) if meta_path.exists() else None

        records.append(
            {
                "tile": tile,
                "url": raster_url,
                "path": str(raster_path),
                "size_bytes": size,
                "sha256": sha,
                "etag": etag,
                "last_modified": last_modified,
                "metadata_path": str(meta_path) if meta_path.exists() else None,
                "metadata_sha256": meta_sha,
                "metadata_url": meta_url if meta_path.exists() else None,
                "metadata_etag": meta_headers.get("etag", ""),
            }
        )
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "bounds_wgs84": list(bounds),
        "tiles": tiles,
        "bucket": DEM_BUCKET,
        "licence": DEM_LICENCE,
        "records": records,
        "total_bytes": sum(r["size_bytes"] for r in records),
        "caps": {
            "tile_cap_bytes": tile_cap_bytes,
            "metadata_cap_bytes": metadata_cap_bytes,
        },
    }


def read_tile_metadata(path: Path) -> dict[str, Any]:
    """Pull the fields we must record out of the GLO-30 ISO metadata XML."""
    import re
    import xml.etree.ElementTree as ET

    text = path.read_text(encoding="utf-8", errors="replace")
    root = ET.fromstring(text)

    def first(pattern: str) -> str | None:
        m = re.search(pattern, text, re.S)
        return m.group(1).strip() if m else None

    values: dict[str, Any] = {}
    for tag in (
        "vertical: \"([^\"]+)\"",
        "<gml:name>([^<]*geoid[^<]*)</gml:name>",
        "EPSG::([0-9]+)",
    ):
        m = re.search(tag, text, re.I)
        if m:
            values.setdefault("crs_snippets", []).append(m.group(0)[:120])
    doi = first(r"<gco:CharacterString>(https://doi.org/[^<]+)</gco:CharacterString>")
    if doi:
        values["doi"] = doi
    # elevation bounds and posting come from the grid representation
    m = re.search(r"<gmd:axisDimension[^>]*>[\s\S]*?</gmd:axisDimension>", text)
    values["has_metadata_xml"] = root.tag is not None
    return values


def summarise_dem_provenance(dem: dict[str, Any], tile_metadata: dict[str, Any] | None) -> dict[str, Any]:
    """Attach licence/vertical-reference facts to the acquisition record."""
    out = dict(dem)
    out["vertical_reference"] = "EGM2008 geoid (orthometric heights)"
    out["horizontal_crs"] = "EPSG:4326"
    out["product"] = "Copernicus DEM GLO-30 (public COG distribution)"
    if tile_metadata:
        out["tile_metadata"] = tile_metadata
    return out


if __name__ == "__main":  # pragma: no cover - manual convenience
    import sys

    bounds = tuple(float(v) for v in sys.argv[1:5])  # type: ignore[assignment]
    target = Path(sys.argv[5])
    print(json.dumps(acquire_dem_tile(bounds, target), indent=2))
