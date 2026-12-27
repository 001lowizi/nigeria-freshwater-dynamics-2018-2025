"""Bounded acquisition of public, dated, non-Sentinel OBU evidence.

Run --quality to cache the catalogue and native 2018 QA_PIXEL windows before
choosing any dates. --images retrieves only the selected optical, pan and
L-band windows. The default action is offline verification. No full-scene
downloads, cloud processing, account credentials or signed URLs in records.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import transform_bounds
from rasterio.windows import Window, from_bounds

from pilot.processing import task38_core as grid
from pilot.processing.task38_products import CANDIDATES_OUT_REL

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/task39"
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
BB = ",".join(map(str, grid.AOI_BOUNDS_WGS84))
SEARCH = (f"{STAC}/search?collections=landsat-c2-l2&bbox={BB}"
          "&datetime=2018-01-01T00:00:00Z/2018-12-31T23:59:59Z&limit=100")
PALSAR = "N07E008_18_F02DAR_MOS"
PALSAR_ITEM = f"{STAC}/collections/alos-palsar-mosaic/items/{PALSAR}"
GCS = "https://storage.googleapis.com/gcp-public-data-landsat"
WINDOW = (8.273, 6.023, 8.387, 6.137)  # include >1 km of surrounding context
OPTICAL = ("red", "green", "blue", "nir08", "swir16", "qa_radsat")
# Frozen after the QA pass: every in-window date with at least one QA-clear
# original centre, plus two off-window checks. Tier 2 is kept separate.
L2_DATES = tuple("2018" + mmdd for mmdd in (
    "0101", "0109", "0117", "0125", "0202", "0210", "0218", "0306", "0509",
    "0704", "0720", "0914", "0922", "0930", "1227",
))
PAN_SCENES = (
    "LC08_L1TP_188056_20180109_20180119_01_T1", "LC08_L1TP_188056_20180125_20180206_01_T1",
    "LE07_L1TP_188056_20180914_20181010_01_T1", "LC08_L1TP_188056_20181227_20190129_01_T1",
)
INPE = "https://data.inpe.br/bdc/stac/v1/"
CBERS_COLLECTIONS = ("CB4-PAN5M-L2-DN-1", "CB4-PAN10M-L2-DN-1")


def _get(url: str, start: int | None = None, stop: int | None = None) -> tuple[bytes, dict]:
    """Read exactly a bounded interval, with a strict limit for metadata requests."""
    headers = {"User-Agent": "NigeriaFreshwater-OBU/Task39 (public research)", "Accept-Encoding": "identity"}
    if start is not None:
        headers["Range"] = f"bytes={start}-{stop - 1}"
    reason = "failed"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as response:
                limit = 12 << 20
                if start is not None:
                    match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
                    if response.status != 206 or not match:
                        raise ValueError("Expected HTTP byte-range response")
                    a, b, total = map(int, match.groups())
                    if a != start or b + 1 != min(stop, total):
                        raise ValueError("Incorrect response interval")
                    limit = b - a + 1
                data = response.read(limit + 1)
                if len(data) > limit or (start is not None and len(data) != limit):
                    raise ValueError("Unexpected response size")
                return data, {"etag": response.headers.get("ETag", "").strip('"'),
                              "object_bytes": total if start is not None else len(data)}
        except (OSError, ValueError) as exc:
            reason = str(getattr(exc, "code", type(exc).__name__))
            if reason in {"400", "401", "403", "404"}:
                break
            if attempt < 3:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"Request to {urllib.parse.urlsplit(url).hostname} failed: {reason}") from None


def _public_read_url(url: str) -> str:
    # The Planetary Computer's public, anonymous read service issues a
    # short-lived URL. It is never used as a file name, printed or saved.
    if urllib.parse.urlsplit(url).hostname in {"landsateuwest.blob.core.windows.net", "pceo.blob.core.windows.net"}:
        body, _ = _get("https://planetarycomputer.microsoft.com/api/sas/v1/sign?href=" + urllib.parse.quote(url, safe=""))
        return json.loads(body)["href"]
    return url


def _cached(path: Path, url: str) -> dict | None:
    record_path = path.with_name(path.name + ".record.json")
    if not record_path.exists():
        return None
    record = json.loads(record_path.read_text(encoding="utf-8"))
    if record["url"] != url or grid.file_record(path, ROOT) != record["local"]:
        raise ValueError(f"Cached evidence changed: {path.name}")
    return record


def _record(path: Path, url: str, **details) -> dict:
    record = {"url": url, "acquired_utc": grid.utc_now(), "local": grid.file_record(path, ROOT), **details}
    grid.write_json(path.with_name(path.name + ".record.json"), record)
    return record


def metadata(filename: str, url: str) -> bytes:
    path = RAW / "catalogue" / filename
    if _cached(path, url) is None:
        data, info = _get(_public_read_url(url))
        if filename.endswith(".json"):
            json.loads(data)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        _record(path, url, **info)
    return path.read_bytes()


def _window(src, bounds) -> Window:
    window = from_bounds(*transform_bounds("EPSG:4326", src.crs, *bounds), transform=src.transform)
    c, r = math.floor(window.col_off), math.floor(window.row_off)
    w = Window(c, r, math.ceil(window.col_off + window.width) - c, math.ceil(window.row_off + window.height) - r)
    if w != w.intersection(Window(0, 0, src.width, src.height)):
        raise ValueError("Source footprint does not contain the interpretation window")
    return w


def _ranges(page, window: Window) -> list[tuple[int, int]]:
    """Full-resolution tile intervals, merging adjacent tiles on each row."""
    if page.samplesperpixel != 1:
        raise ValueError("Expected a single-band GeoTIFF")
    tw, th = (page.tilewidth, page.tilelength) if page.is_tiled else (page.imagewidth, page.rowsperstrip)
    stride = math.ceil(page.imagewidth / tw)
    result = []
    for r in range(window.row_off // th, math.ceil((window.row_off + window.height) / th)):
        for c in range(window.col_off // tw, math.ceil((window.col_off + window.width) / tw)):
            i = r * stride + c
            start = page.dataoffsets[i]
            end = start + page.databytecounts[i]
            if start == end:
                continue
            if result and 0 <= start - result[-1][1] <= 32 and end - result[-1][0] <= 1048576:
                result[-1] = (result[-1][0], end)
            else:
                result.append((start, end))
    return result


def fetch_window(scene: str, band: str, url: str) -> dict:
    """Stage only native pixels, using local TIFF decoding and checked ranges."""
    import tifffile

    path = RAW / "windows" / scene / f"{band}.tif"
    old = _cached(path, url)
    if old:
        return old
    path.parent.mkdir(parents=True, exist_ok=True)
    read_url = _public_read_url(url)
    header, info = _get(read_url, 0, 262144 if scene.startswith("CBERS") else 131072)
    digest = hashlib.sha256(header)
    ranges = [(0, len(header))]
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        # Sparse staging retains original TIFF offsets. GDAL reads exactly the
        # requested native window; no overviews or interpolated substitutes.
        stage = Path(tmp) / "source.tif"
        with stage.open("wb") as out:
            out.write(header)
            out.truncate(info["object_bytes"])
        with rasterio.open(stage) as src:
            w = _window(src, WINDOW)
        with tifffile.TiffFile(io.BytesIO(header)) as tiff:
            needed = _ranges(tiff.pages[0], w)
        with stage.open("r+b") as out:
            for start, end in needed:
                start = max(start, len(header))
                if start >= end:
                    continue
                chunk, current = _get(read_url, start, end)
                if info != current:
                    raise ValueError(f"Source changed during read: {scene}/{band}")
                digest.update(chunk)
                ranges.append((start, end))
                out.seek(start)
                out.write(chunk)
        with rasterio.open(stage) as src:
            data = src.read(1, window=w)
            affine = src.window_transform(w)
            crs = src.crs
            with rasterio.open(Path(tmp) / "crop.tif", "w", driver="GTiff", count=1,
                               width=w.width, height=w.height, crs=crs, transform=affine,
                               dtype=data.dtype, nodata=src.nodata, compress="deflate") as dst:
                dst.write(data, 1)
                dst.set_band_description(1, band)
                dst.update_tags(scene=scene, source=url, role="independent review imagery only")
        (Path(tmp) / "crop.tif").replace(path)
    return _record(path, url, scene=scene, band=band, crs=str(crs), transform=list(affine[:6]),
                   native_window=list(w.flatten()), bytes_read=sum(b - a for a, b in ranges),
                   ranges_start_stop=ranges, transfer_sha256=digest.hexdigest(), **info)


def landsat_items() -> dict[str, dict]:
    d = json.loads(metadata("landsat_stac.json", SEARCH))
    if any(link["rel"] == "next" for link in d.get("links", [])):
        raise ValueError("Unexpected additional STAC page")
    items = {i["id"].split("_")[3]: i for i in d["features"]}
    if len(items) != len(d["features"]) or not all("_188056_2018" in i["id"] for i in items.values()):
        raise ValueError("Unexpected path/row, duplicate acquisition or study year")
    return items


def cbers_items() -> list[dict]:
    scenes = []
    for collection in (*CBERS_COLLECTIONS, "CB4-MUX-L2-DN-1"):
        mux = collection.startswith("CB4-MUX")
        dates = "2018-07-01T00:00:00Z/2018-10-31T23:59:59Z" if mux else "2018-01-01T00:00:00Z/2018-12-31T23:59:59Z"
        url = (INPE + "search?collections=" + collection +
               "&datetime=" + dates + "&bbox=" + BB + "&limit=10")
        catalogue = json.loads(metadata(collection + ".json", url))
        for item in catalogue["features"]:
            bands = [b for b in item["assets"] if re.fullmatch("BAND[1-8]", b)]
            scene = item["id"]
            if mux:
                metadata(scene + ".png", item["assets"]["thumbnail"]["href"])
            metadata(scene + ".json", item["assets"]["image_metadata"]["href"])
            for band in bands:
                tag = band + "_xml"
                tree = ET.fromstring(metadata(scene + "_" + tag + ".xml", item["assets"][tag]["href"]))
                capture = tree.findtext("{*}viewing/{*}center")
                reception = tree.findtext("{*}reception/{*}center")
                asset = item["assets"][band]
                if capture[:10].replace("-", "") not in asset["href"].split("/")[-1]:
                    raise ValueError(f"CBERS viewing time and image filename disagree: {scene}")
                asset.update(capture=capture, reception=reception)
            scenes.append({"id": scene, "catalogue_date": item["properties"]["datetime"],
                           "bands": {band: item["assets"][band] for band in bands}})
    return scenes


def osm_cross_river() -> dict[str, list[dict]]:
    result = {}
    for day in ("2017-12-31", "2018-12-31"):
        q = (f'[out:json][timeout:50][date:"{day}T23:59:59Z"];'
             '(way(30063042);way(79682494);rel(2342812););out geom;')
        url = "https://overpass-api.de/api/interpreter?data=" + urllib.parse.quote(q, safe="")
        response = json.loads(metadata("cross_" + day + ".json", url))
        if response.get("remark") or len(response["elements"]) != 3:
            raise ValueError("Incomplete historical OSM response")
        result[day] = response["elements"]
    return result


def osm_roads() -> list[dict]:
    q = ('[out:json][timeout:35][date:"2018-12-31T23:59:59Z"];'
         '(way[highway](6.025,8.275,6.135,8.385);way[man_made](6.025,8.275,6.135,8.385);'
         'nwr[waterway~"^(weir|dam|canal|drain)$"](6.025,8.275,6.135,8.385););out geom;')
    url = "https://overpass-api.de/api/interpreter?data=" + urllib.parse.quote(q, safe="")
    return json.loads(metadata("cross_roads_2018.json", url))["elements"]


def qa_clear(qa: np.ndarray, oli: bool) -> np.ndarray:
    # USGS C2: fill, dilation, cirrus (unused on ETM+), cloud, shadow,
    # snow and medium/high cloud confidence. The water bit is never used.
    clear = ((qa & 63) == 0) & (((qa >> 8) & 3) < 2)
    if oli:
        clear &= ((qa >> 14) & 3) < 2
    return clear


def write_table(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def acquire_quality() -> None:
    from pyproj import Transformer

    items = landsat_items()
    with (ROOT / CANDIDATES_OUT_REL).open(encoding="utf-8", newline="") as handle:
        sites = list(csv.DictReader(handle))
    x, y = Transformer.from_crs(grid.GRID_CRS, 32632, always_xy=True).transform(
        [float(s["x"]) for s in sites], [float(s["y"]) for s in sites])

    def quality(date: str) -> dict:
        i = items[date]
        rec = fetch_window(i["id"], "qa_pixel", i["assets"]["qa_pixel"]["href"])
        with rasterio.open(ROOT / rec["local"]["path"]) as src:
            if src.crs.to_epsg() != 32632 or src.res != (30, 30):
                raise ValueError("Unexpected Landsat QA grid")
            mask = qa_clear(src.read(1), i["id"].startswith("LC08"))
            rr, cc = rasterio.transform.rowcol(src.transform, x, y)
            aoi = mask[_window(src, grid.AOI_BOUNDS_WGS84).toslices()]
        return {"date_utc": i["properties"]["datetime"], "scene": i["id"],
                "tier": i["id"][-2:], "scene_cloud_pct": i["properties"]["eo:cloud_cover"],
                "obu_bbox_qa_clear_pct": round(100 * float(aoi.mean()), 3),
                "original_centres_qa_clear": int(mask[rr, cc].sum()),
                "url": rec["url"], "window_sha256": rec["local"]["sha256"]}

    with ThreadPoolExecutor(max_workers=5) as pool:
        rows = list(pool.map(quality, sorted(items)))
    write_table(RAW / "landsat_2018_qa.csv", rows)
    for r in rows:
        print(r["scene"], r["obu_bbox_qa_clear_pct"], r["original_centres_qa_clear"])


def acquire_images() -> None:
    jobs = []
    osm_cross_river()
    osm_roads()
    for scene in cbers_items():
        for band, asset in scene["bands"].items():
            jobs.append((scene["id"], band, asset["href"]))
    items = landsat_items()
    radar = json.loads(metadata("alos_stac.json", PALSAR_ITEM))
    metadata(PALSAR + ".xml", radar["assets"]["metadata"]["href"])
    for name in ("date", "mask", "HH", "HV"):
        jobs.append((PALSAR, name, radar["assets"][name]["href"]))
    for d in L2_DATES:
        item = items[d]
        for name in OPTICAL:
            jobs.append((item["id"], name, item["assets"][name]["href"]))
    for scene in PAN_SCENES:
        base = f"{GCS}/{scene[:4]}/01/188/056/{scene}/{scene}"
        mtl = metadata(f"{scene}_MTL.txt", base + "_MTL.txt").decode()
        if scene not in mtl or "GRID_CELL_SIZE_PANCHROMATIC = 15" not in mtl:
            raise ValueError(f"Unexpected pan metadata for {scene}")
        jobs.append((scene, "pan", base + "_B8.TIF"))
    with ThreadPoolExecutor(max_workers=5) as pool:
        for rec in pool.map(lambda job: fetch_window(*job), jobs):
            print(rec["scene"], rec["band"], rec["bytes_read"], flush=True)


def verify_cache() -> list[dict]:
    records = []
    for path in sorted(RAW.rglob("*.record.json")):
        rec = json.loads(path.read_text(encoding="utf-8"))
        _cached(ROOT / rec["local"]["path"], rec["url"])
        if "band" in rec:
            with rasterio.open(ROOT / rec["local"]["path"]) as src:
                if list(src.transform[:6]) != rec["transform"] or str(src.crs) != rec["crs"]:
                    raise ValueError(f"Georeferencing mismatch: {path.name}")
        records.append(rec)
    if not records:
        raise FileNotFoundError("No Task 39 acquisition records")
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quality", action="store_true")
    parser.add_argument("--images", action="store_true")
    args = parser.parse_args()
    if args.quality:
        acquire_quality()
    if args.images:
        acquire_images()
    print(f"Verified {len(verify_cache())} local records")


if __name__ == "__main__":
    main()
