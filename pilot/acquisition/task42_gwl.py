"""Task 42 acquisition of the GWL_FCS30D 2018 tile intersecting the OBU cell.

GWL_FCS30D (Zenodo record 10068479, DOI 10.5281/zenodo.10068479) is published
as one ~2.55 GB global ZIP per year, each containing 961 5-degree x 5-degree
GeoTIFF tiles (23 annual bands per tile in the time-series distribution; the
per-year archive carries the tile for that year).  The Task 42 instruction is
to acquire **only the tile(s) intersecting the OBU pilot cell**, not a global
archive.  This module therefore reads the ZIP central directory from the
official Zenodo file endpoint with HTTP Range requests and extracts only the
single member covering the OBU cell (tile ``E005N010``: 5-10 E, 5-10 N),
verifying the member's uncompressed size and CRC-32 from the central
directory, then hashing the extracted GeoTIFF (SHA-256) and checking its
footprint, CRS, band count, dtype and class codes.

The archive-level MD5 published by Zenodo (``246332e07b6b21608e732ac1dc18812e``)
cannot be recomputed without transferring the whole 2.55 GB archive; this is
recorded explicitly in the provenance metadata rather than implied.  The
member CRC-32 is verified against the archive central directory and the
extracted tile SHA-256 is pinned for every downstream Task 42 step.

No credentials, tokens, paid services or CDSE/openEO jobs are used.
"""

from __future__ import annotations

import argparse
import binascii
import hashlib
import json
import struct
import sys
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

GWL_RECORD_ID = 10068479
GWL_CONCEPT_RECORD_ID = 10068478
GWL_DOI = "10.5281/zenodo.10068479"
GWL_TITLE = "Time-series global 30 m wetland maps from 2000 to 2022"
GWL_LICENCE = "CC BY 4.0 (Creative Commons Attribution 4.0 International)"
GWL_PUBLICATION_DATE = "2023-11-03"
GWL_CREATORS = ("Liangyun, Liu", "Xiao, Zhang")
GWL_USAGE_POLICY = (
    "Zenodo record usage policy: if the data are used in a scientific analysis paper the "
    "authors strongly recommend contacting them in advance and considering their "
    "contributions in acknowledgements or as co-authors.  The dataset is CC BY 4.0; the "
    "usage-policy request is recorded here as a scientific-blocker/courtesy note."
)
GWL_CITATION = (
    "Zhang, X., Liu, L., Zhao, T., Chen, X., Lin, S., Wang, J., Mi, J., and Liu, W.: "
    "GWL_FCS30: a global 30 m wetland map with a fine classification system using "
    "multi-sourced and time-series remote sensing imagery in 2020, Earth Syst. Sci. Data, "
    "15, 265-293, https://doi.org/10.5194/essd-15-265-2023, 2023. Time-series dataset: "
    "Liu, L. and Zhang, X., Time-series global 30 m wetland maps from 2000 to 2022, "
    "Zenodo, https://doi.org/10.5281/zenodo.10068479, 2023."
)

GWL_ARCHIVE_NAME = "GWL_FCS30_2018.zip"
GWL_ARCHIVE_URL = (
    "https://zenodo.org/api/records/10068479/files/GWL_FCS30_2018.zip/content"
)
GWL_ARCHIVE_SIZE = 2552688633
GWL_ARCHIVE_MD5 = "246332e07b6b21608e732ac1dc18812e"
GWL_YEAR = 2018

#: 5-degree tile covering the OBU cell (WGS84 bounds ~8.285-8.375 E, 6.035-6.125 N).
TARGET_TILE = "E005N010"
TARGET_TILE_LEFT_LON = 5.0
TARGET_TILE_LEFT_LAT = 10.0
TARGET_TILE_SPAN_DEG = 5.0
OBU_WGS84_BOUNDS = (8.284701181571073, 6.034685732518574, 8.375284008241072, 6.125326321230342)

#: GWL_FCS30D class codes (GWL_FCS30 2020 ESSD paper and annual-mapping script).
GWL_CLASS_CODES: dict[int, str] = {
    0: "Non-wetland",
    180: "Permanent water",
    181: "Swamp",
    182: "Marsh",
    183: "Flooded flat",
    184: "Saline",
    185: "Mangrove",
    186: "Salt marsh",
    187: "Tidal flat",
}
GWL_COASTAL_OR_SALINE_CODES: tuple[int, ...] = (184, 185, 186, 187)
GWL_INLAND_FRESHWATER_CODES: tuple[int, ...] = (180, 181, 182, 183)

#: Task 42 project class mapping for GWL_FCS30D (weak evidence only, never validation).
GWL_TO_PROJECT_CLASS: dict[int, int | None] = {
    0: None,
    180: 2,  # permanent water -> standing water (natural vs artificial origin unresolved)
    181: 5,  # swamp -> freshwater swamps / vegetated wetlands (with woody+hydrology context)
    182: 4,  # marsh -> freshwater marshes (with vegetation/seasonal support and exclusions)
    183: 6,  # flooded flat -> seasonally inundated floodplains (with riverine geomorphology)
    184: None,  # saline: excluded from inland freshwater targets
    185: None,  # mangrove: coastal, excluded
    186: None, 187: None,
}


class AcquisitionError(RuntimeError):
    """Raised when a GWL_FCS30D tile cannot be acquired or verified."""


def _default_range_fetch(
    url: str, start: int, end: int, *, retries: int = 6, timeout: int = 120
) -> tuple[int, bytes, dict]:
    """Fetch ``bytes=start-end`` with retries; refuse a server that ignores Range."""
    last: Exception | None = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(
                url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "*/*",
                    "Range": f"bytes={start}-{end}",
                },
            )
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = response.read()
                headers = {k.lower(): v for k, v in response.headers.items()}
                status = response.status
            if status == 206:
                return status, data, headers
            if status == 200:
                raise AcquisitionError(
                    "Server ignored HTTP Range and returned the full resource; refusing to "
                    "download a whole global archive for one tile."
                )
            raise AcquisitionError(f"Unexpected HTTP status {status} for range {start}-{end}.")
        except AcquisitionError:
            raise
        except Exception as exc:  # pragma: no cover - network dependent
            last = exc
            if attempt + 1 < retries:
                time.sleep(min(30.0, 3.0 + 4.0 * attempt))
    raise AcquisitionError(f"HTTP Range request failed after {retries} attempts: {last}")


def parse_central_directory(data: bytes) -> list[dict[str, Any]]:
    """Parse ZIP central-directory records (including Zip64 extra fields)."""
    entries: list[dict[str, Any]] = []
    pos = 0
    while pos + 46 <= len(data):
        signature = data[pos : pos + 4]
        if signature != b"PK\x01\x02":
            raise AcquisitionError(f"Bad central-directory signature at byte {pos}: {signature!r}")
        (
            _sig, _ver_made, _ver_need, flags, method, _mtime, _mdate, crc,
            comp_size, uncomp_size, name_len, extra_len, comment_len,
            _disk_start, _int_attr, _ext_attr, local_offset,
        ) = struct.unpack_from("<4s6H3I5H2I", data, pos)
        name = data[pos + 46 : pos + 46 + name_len].decode("utf-8", errors="replace")
        extra = data[pos + 46 + name_len : pos + 46 + name_len + extra_len]
        if 0xFFFFFFFF in (comp_size, uncomp_size, local_offset) or 0xFFFF in (name_len, extra_len):
            epos = 0
            while epos + 4 <= len(extra):
                eid, esize = struct.unpack_from("<HH", extra, epos)
                edata = extra[epos + 4 : epos + 4 + esize]
                if eid == 0x0001:
                    off = 0
                    values: list[int] = []
                    while off + 8 <= len(edata):
                        values.append(struct.unpack_from("<Q", edata, off)[0])
                        off += 8
                    vi = 0
                    if uncomp_size == 0xFFFFFFFF:
                        uncomp_size = values[vi]
                        vi += 1
                    if comp_size == 0xFFFFFFFF:
                        comp_size = values[vi]
                        vi += 1
                    if local_offset == 0xFFFFFFFF:
                        local_offset = values[vi]
                        vi += 1
                epos += 4 + esize
        entries.append(
            {
                "name": name,
                "flags": int(flags),
                "method": int(method),
                "crc32": f"{int(crc):08x}",
                "compressed_size": int(comp_size),
                "uncompressed_size": int(uncomp_size),
                "local_header_offset": int(local_offset),
            }
        )
        pos += 46 + name_len + extra_len + comment_len
    return entries


def locate_remote_zip(
    url: str,
    *,
    range_fetch: Callable[..., tuple[int, bytes, dict]] = _default_range_fetch,
) -> tuple[int, list[dict[str, Any]], dict[str, Any]]:
    """Read the central directory of a remote ZIP using Range requests."""
    status, _first, headers = range_fetch(url, 0, 0)
    if status != 206 or "content-range" not in headers or "/" not in headers["content-range"]:
        raise AcquisitionError(f"No total size in Content-Range header: {headers}")
    total = int(headers["content-range"].rsplit("/", 1)[1])
    tail_len = min(total, 1_048_576)
    tail_start = total - tail_len
    _status, tail, _headers = range_fetch(url, tail_start, total - 1)
    eocd_pos = tail.rfind(b"PK\x05\x06")
    if eocd_pos < 0:
        raise AcquisitionError("End-of-central-directory record not found in archive tail.")
    (
        _sig, _disk_no, _cd_disk, _entries_disk, entries_total, cd_size, cd_offset, _comment_len,
    ) = struct.unpack_from("<4s4H2IH", tail, eocd_pos)
    zip64: dict[str, Any] | None = None
    loc_pos = tail.rfind(b"PK\x06\x07", 0, eocd_pos)
    if loc_pos >= 0:
        sig, _disk_with_z64, z64_offset, _total_disks = struct.unpack_from("<4sIQI", tail, loc_pos)
        if sig == b"PK\x06\x07":
            if z64_offset >= tail_start:
                record = tail[z64_offset - tail_start : z64_offset - tail_start + 56]
            else:
                _status, record, _headers = range_fetch(url, z64_offset, z64_offset + 55)
            (
                sig64, size64, _ver_made, _ver_need, _disk_no64, _cd_disk64,
                _entries_disk64, entries_total64, cd_size64, cd_offset64,
            ) = struct.unpack_from("<4sQ2H2I4Q", record, 0)
            if sig64 != b"PK\x06\x06":
                raise AcquisitionError("Bad Zip64 end-of-central-directory signature.")
            entries_total, cd_size, cd_offset = entries_total64, cd_size64, cd_offset64
            zip64 = {"zip64_eocd_offset": int(z64_offset), "zip64_eocd_size": int(size64)}
    if cd_size > 64_000_000:
        raise AcquisitionError(f"Central directory unexpectedly large ({cd_size} bytes).")
    cd_start, cd_end = int(cd_offset), int(cd_offset + cd_size - 1)
    if cd_start >= tail_start and cd_end < total:
        directory = tail[cd_start - tail_start : cd_end - tail_start + 1]
    else:
        _status, directory, _headers = range_fetch(url, cd_start, cd_end)
    entries = parse_central_directory(directory)
    if len(entries) != int(entries_total):
        raise AcquisitionError(
            f"Central directory parsed {len(entries)} entries but EOCD reports {entries_total}."
        )
    meta = {
        "url": url,
        "total_size_bytes": int(total),
        "entries_total": len(entries),
        "central_directory_offset": cd_start,
        "central_directory_size": int(cd_size),
        "zip64": zip64,
        "member_names_sample": [e["name"] for e in entries[:5]],
    }
    return int(total), entries, meta


def select_tile_member(entries: Sequence[Mapping[str, Any]], tile: str = TARGET_TILE) -> dict[str, Any]:
    """Return the single ZIP member whose filename carries ``tile``."""
    matches = [dict(e) for e in entries if tile.lower() in str(e["name"]).lower()]
    if not matches:
        raise AcquisitionError(
            f"No archive member name contains tile {tile!r}; first members: "
            f"{[e['name'] for e in entries[:5]]}"
        )
    tifs = [e for e in matches if str(e["name"]).lower().endswith(".tif")]
    if len(tifs) == 1:
        return tifs[0]
    if len(matches) == 1:
        return matches[0]
    raise AcquisitionError(
        f"Ambiguous archive members for tile {tile!r}: {[e['name'] for e in matches]}"
    )


def _decode_member(entry: Mapping[str, Any], compressed: bytes) -> bytes:
    if len(compressed) != int(entry["compressed_size"]):
        raise AcquisitionError(
            f"Short read for {entry['name']}: {len(compressed)} != {entry['compressed_size']}"
        )
    method = int(entry["method"])
    if method == 0:
        raw = compressed
    elif method == 8:
        raw = zlib.decompress(compressed, -15)
    else:
        raise AcquisitionError(f"Unsupported ZIP compression method {method}.")
    if len(raw) != int(entry["uncompressed_size"]):
        raise AcquisitionError(
            f"Uncompressed size mismatch for {entry['name']}: "
            f"{len(raw)} != {entry['uncompressed_size']}"
        )
    crc = binascii.crc32(raw) & 0xFFFFFFFF
    if f"{crc:08x}" != str(entry["crc32"]).lower():
        raise AcquisitionError(
            f"CRC-32 mismatch for {entry['name']}: {crc:08x} != {entry['crc32']}"
        )
    return raw


def extract_remote_member(
    url: str,
    entry: Mapping[str, Any],
    destination: str | Path,
    total_size: int,
    *,
    range_fetch: Callable[..., tuple[int, bytes, dict]] = _default_range_fetch,
    chunk_bytes: int = 8 * 1024 * 1024,
) -> dict[str, Any]:
    """Transfer, decompress and CRC-verify one member of a remote ZIP."""
    destination = Path(destination)
    offset = int(entry["local_header_offset"])
    _status, prefix, _headers = range_fetch(url, offset, min(offset + 4095, total_size - 1))
    if prefix[:4] != b"PK\x03\x04":
        raise AcquisitionError(f"Bad local file header at offset {offset}: {prefix[:4]!r}")
    name_len, extra_len = struct.unpack_from("<HH", prefix, 26)
    data_start = offset + 30 + name_len + extra_len
    comp_size = int(entry["compressed_size"])
    data_end = data_start + comp_size - 1
    chunks: list[bytes] = []
    pos = data_start
    while pos <= data_end:
        stop = min(pos + chunk_bytes - 1, data_end)
        _status, part, _headers = range_fetch(url, pos, stop)
        chunks.append(part)
        pos = stop + 1
    raw = _decode_member(entry, b"".join(chunks))
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(destination.suffix + ".part")
    tmp.write_bytes(raw)
    tmp.replace(destination)
    return {
        "member_name": entry["name"],
        "destination": destination.as_posix(),
        "size_bytes": len(raw),
        "crc32": str(entry["crc32"]).lower(),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "compression_method": int(entry["method"]),
        "compressed_size": comp_size,
        "bytes_transferred": int(comp_size + 4096 + 46),
    }


def extract_from_local_zip(
    archive_path: str | Path,
    destination: str | Path,
    tile: str = TARGET_TILE,
) -> dict[str, Any]:
    """Fallback: extract the tile member from a complete local archive after CRC check."""
    archive_path = Path(archive_path)
    destination = Path(destination)
    with zipfile.ZipFile(archive_path) as archive:
        infos = archive.infolist()
        entries = [
            {
                "name": info.filename,
                "method": info.compress_type,
                "crc32": f"{info.CRC:08x}",
                "compressed_size": info.compress_size,
                "uncompressed_size": info.file_size,
                "local_header_offset": info.header_offset,
            }
            for info in infos
        ]
        entry = select_tile_member(entries, tile)
        raw = archive.read(entry["name"])
    if len(raw) != int(entry["uncompressed_size"]):
        raise AcquisitionError("Local archive member size mismatch.")
    if f"{binascii.crc32(raw) & 0xFFFFFFFF:08x}" != str(entry["crc32"]).lower():
        raise AcquisitionError("Local archive member CRC-32 mismatch.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(destination.suffix + ".part")
    tmp.write_bytes(raw)
    tmp.replace(destination)
    return {
        "member_name": entry["name"],
        "destination": destination.as_posix(),
        "size_bytes": len(raw),
        "crc32": str(entry["crc32"]).lower(),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "compression_method": int(entry["method"]),
        "compressed_size": int(entry["compressed_size"]),
        "bytes_transferred": int(destination.stat().st_size),
        "source_mode": "local_archive",
        "archive_sha256": _sha256_file(archive_path),
        "archive_md5": _md5_file(archive_path),
    }


def _sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _md5_file(path: str | Path) -> str:
    digest = hashlib.md5()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_tile(path: str | Path, *, tile: str = TARGET_TILE) -> dict[str, Any]:
    """Verify the extracted GeoTIFF footprint, CRS, band count, dtype and class codes."""
    import numpy as np
    import rasterio

    path = Path(path)
    if not path.exists():
        raise AcquisitionError(f"Extracted GWL tile missing: {path}")
    with rasterio.open(path) as ds:
        if ds.crs is None or ds.crs.to_epsg() != 4326:
            raise AcquisitionError(f"GWL tile CRS is {ds.crs}; expected EPSG:4326.")
        bounds = tuple(float(v) for v in ds.bounds)
        expected = (
            TARGET_TILE_LEFT_LON,
            TARGET_TILE_LEFT_LAT - TARGET_TILE_SPAN_DEG,
            TARGET_TILE_LEFT_LON + TARGET_TILE_SPAN_DEG,
            TARGET_TILE_LEFT_LAT,
        )
        tolerance = 0.01
        if any(abs(a - b) > tolerance for a, b in zip(bounds, expected)):
            raise AcquisitionError(
                f"GWL tile {tile} bounds {bounds} do not match expected 5x5 degree footprint {expected}."
            )
        lon_min, lat_min, lon_max, lat_max = OBU_WGS84_BOUNDS
        if not (
            bounds[0] <= lon_min and bounds[1] <= lat_min
            and bounds[2] >= lon_max and bounds[3] >= lat_max
        ):
            raise AcquisitionError(f"GWL tile {tile} does not cover the OBU cell bounds.")
        descriptions = [d or "" for d in ds.descriptions]
        dtype = str(ds.dtypes[0])
        count = int(ds.count)
        transform = [float(v) for v in tuple(ds.transform)[:6]]
        width, height = int(ds.width), int(ds.height)
        nodata = ds.nodata
        data = ds.read(1)
        tags = {str(k): str(v) for k, v in (ds.tags() or {}).items()}
    unique, counts = np.unique(data, return_counts=True)
    value_counts = {str(int(v)): int(c) for v, c in zip(unique, counts)}
    unknown = sorted(set(int(v) for v in unique) - set(GWL_CLASS_CODES))
    if unknown:
        raise AcquisitionError(f"GWL tile contains class codes outside the documented set: {unknown}")
    return {
        "path": path.as_posix(),
        "tile": tile,
        "crs": "EPSG:4326",
        "bounds_wgs84": list(bounds),
        "expected_bounds_wgs84": list(expected),
        "width": width,
        "height": height,
        "band_count": count,
        "band_descriptions": descriptions,
        "dtype": dtype,
        "nodata": None if nodata is None else float(nodata),
        "transform": transform,
        "value_counts": value_counts,
        "documented_class_codes": {str(k): v for k, v in GWL_CLASS_CODES.items()},
        "unknown_codes": unknown,
        "tags": tags,
        "sha256": _sha256_file(path),
        "size_bytes": int(path.stat().st_size),
    }


def acquire_gwl_tile(
    destination: str | Path,
    meta_out: str | Path | None = None,
    *,
    archive_zip: str | Path | None = None,
    url: str = GWL_ARCHIVE_URL,
    tile: str = TARGET_TILE,
    range_fetch: Callable[..., tuple[int, bytes, dict]] = _default_range_fetch,
    acquired_at_utc: str | None = None,
) -> dict[str, Any]:
    """Acquire, verify and describe the OBU-intersecting GWL_FCS30D 2018 tile."""
    destination = Path(destination)
    acquired = acquired_at_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if archive_zip is not None:
        extraction = extract_from_local_zip(archive_zip, destination, tile=tile)
        archive_meta: dict[str, Any] = {
            "mode": "local_archive",
            "path": Path(archive_zip).as_posix(),
        }
    else:
        total, entries, directory_meta = locate_remote_zip(url, range_fetch=range_fetch)
        if total != GWL_ARCHIVE_SIZE:
            raise AcquisitionError(
                f"Remote archive size {total} differs from published Zenodo size {GWL_ARCHIVE_SIZE}."
            )
        entry = select_tile_member(entries, tile)
        extraction = extract_remote_member(url, entry, destination, total, range_fetch=range_fetch)
        extraction["source_mode"] = "http_range_single_member"
        archive_meta = {
            "mode": "http_range_single_member",
            **directory_meta,
            "published_archive_size_bytes": GWL_ARCHIVE_SIZE,
            "published_archive_md5": GWL_ARCHIVE_MD5,
            "archive_level_md5_recomputed": False,
            "archive_level_md5_note": (
                "Only the single intersecting tile member was transferred via HTTP Range; the "
                "whole 2.55 GB archive was deliberately not downloaded, so the archive-level "
                "MD5 published by Zenodo is recorded from metadata but not recomputed. The "
                "member CRC-32 from the archive central directory and the extracted SHA-256 "
                "are verified locally."
            ),
        }
    inspection = inspect_tile(destination, tile=tile)
    metadata = {
        "schema_version": "task42_gwl_source_v1",
        "dataset": "GWL_FCS30D time-series global 30 m wetland maps 2000-2022",
        "year": GWL_YEAR,
        "record_id": GWL_RECORD_ID,
        "concept_record_id": GWL_CONCEPT_RECORD_ID,
        "doi": GWL_DOI,
        "title": GWL_TITLE,
        "creators": list(GWL_CREATORS),
        "licence": GWL_LICENCE,
        "publication_date": GWL_PUBLICATION_DATE,
        "citation": GWL_CITATION,
        "usage_policy": GWL_USAGE_POLICY,
        "archive": {
            "filename": GWL_ARCHIVE_NAME,
            "url": url,
            "published_size_bytes": GWL_ARCHIVE_SIZE,
            "published_md5": GWL_ARCHIVE_MD5,
            **archive_meta,
        },
        "tile": {
            "name": tile,
            "left_lon": TARGET_TILE_LEFT_LON,
            "left_lat": TARGET_TILE_LEFT_LAT,
            "span_deg": TARGET_TILE_SPAN_DEG,
            "footprint_wgs84": [
                TARGET_TILE_LEFT_LON,
                TARGET_TILE_LEFT_LAT - TARGET_TILE_SPAN_DEG,
                TARGET_TILE_LEFT_LON + TARGET_TILE_SPAN_DEG,
                TARGET_TILE_LEFT_LAT,
            ],
            "covers_obu_wgs84_bounds": list(OBU_WGS84_BOUNDS),
            "selection_reason": (
                "OBU WGS84 bounds (~8.285-8.375 E, 6.035-6.125 N) fall inside the single 5x5 "
                "degree tile 5-10 E, 5-10 N (E005N010); no other tile intersects the cell."
            ),
        },
        "extraction": extraction,
        "inspection": inspection,
        "acquired_at_utc": acquired,
        "role": (
            "Satellite-derived annual wetland weak-evidence / candidate-generation layer and "
            "comparison only; NEVER independent reference validation."
        ),
        "independent_validation_eligible": False,
    }
    if meta_out is not None:
        meta_path = Path(meta_out)
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        meta_path.write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
            encoding="utf-8",
        )
    return metadata


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Acquire the OBU-intersecting GWL_FCS30D 2018 tile via HTTP Range."
    )
    parser.add_argument("--out", default="data/raw/task42/GWL_FCS30_2018_E005N010.tif")
    parser.add_argument("--meta-out", default="data/raw/task42/GWL_FCS30_2018_E005N010_meta.json")
    parser.add_argument("--archive-zip", default=None, help="Optional local complete archive fallback.")
    parser.add_argument("--url", default=GWL_ARCHIVE_URL)
    args = parser.parse_args(argv)
    metadata = acquire_gwl_tile(
        args.out, args.meta_out, archive_zip=args.archive_zip, url=args.url
    )
    print(json.dumps({k: metadata[k] for k in ("doi", "licence", "tile", "extraction", "inspection")}, indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
