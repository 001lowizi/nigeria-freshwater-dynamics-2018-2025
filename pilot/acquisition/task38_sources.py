"""Task 38 public-source registry, resumable parallel download and verification.

The downloads are public, freely accessible geospatial datasets authorised by
the Task 38 user instruction.  This module:

* defines every source URL, version, publisher, licence and citation in one
  place so national/OBU processing is reproducible;
* downloads each original file into the gitignored
  ``data/raw/task38/sources`` tree with chunked HTTP range requests (several
  connections per file, because single connections to these providers are
  throttled to tens of KB/s), per-chunk verification and retries, an atomic
  final rename and resume of already-complete chunks;
* measures size, SHA-256 and MD5, compares published size/MD5 where the
  provider publishes one, and records the acquisition date;
* verifies ZIP CRCs, GeoPackage SQLite integrity and layers, GeoTIFF headers
  and GeoJSON feature counts before any extraction.

No credentials, tokens or paid services are used.  Nothing here overwrites an
original Task 20-37 product, and nothing here fits a classifier or creates a
reference label.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import shutil
import sqlite3
import subprocess
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

SOURCE_DIR_REL = "data/raw/task38/sources"
CHUNK_DIR_REL = "data/raw/task38/chunks"
SOURCE_MANIFEST_REL = "data/raw/task38/source_manifest.json"
TRACKED_MANIFEST_REL = "docs/datasets/task38_source_manifest.json"
HYDROATLAS_LICENCE = (
    "CC BY 4.0 collective database; individual attributes CC BY 4.0 or ODbL 1.0 "
    "per HydroATLAS technical documentation v1.0.1, section 4.1 and attribute catalogues"
)
GDW_ATTRIBUTION = "This product incorporates data from the GDW database © Global Dam Watch (2024)."
WORLDCOVER_ATTRIBUTION = (
    "© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) "
    "processed by ESA WorldCover consortium"
)

#: Public sources acquired for Task 38.  ``expected_size`` comes from the
#: provider's API/HTTP metadata at acquisition time; ``published_md5`` is only
#: set where the provider publishes one (figshare).  A mismatch fails
#: verification instead of being silently accepted.
SOURCES: dict[str, dict[str, Any]] = {
    "nigeria_adm0": {
        "filename": "geoBoundaries-NGA-ADM0.geojson",
        "url": (
            "https://www.geoboundaries.org/data/snapshots/"
            "1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/"
            "gbOpen/NGA/ADM0/geoBoundaries-NGA-ADM0.geojson"
        ),
        "expected_size": 311634,
        "dataset": "geoBoundaries Nigeria ADM0 (country boundary)",
        "publisher": "geoBoundaries (William & Mary geoLab); source GRID3",
        "version": "NGA-ADM0-39225661; boundaryYear 2022; buildDate 2026-11-02",
        "licence": "Creative Commons Attribution 4.0 International (CC BY 4.0)",
        "citation": (
            "geoBoundaries. 2026. geoBoundaries Nigeria ADM0, boundaryID "
            "NGA-ADM0-39225661 (source GRID3, boundaryYear 2022), buildDate "
            "2026-11-02. https://www.geoboundaries.org/"
        ),
        "role": "Nigeria national clip boundary and OBU location context",
        "coverage": "Nigeria national (ADM0)",
        "derived_from_sentinel": False,
    },
    "nigeria_adm1": {
        "filename": "geoBoundaries-NGA-ADM1.geojson",
        "url": (
            "https://www.geoboundaries.org/data/snapshots/"
            "1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/"
            "gbOpen/NGA/ADM1/geoBoundaries-NGA-ADM1.geojson"
        ),
        "expected_size": 2301348,
        "dataset": "geoBoundaries Nigeria ADM1 (36 states and FCT)",
        "publisher": "geoBoundaries (William & Mary geoLab); source GRID3",
        "version": "NGA-ADM1-27671186; boundaryYear 2022; buildDate 2026-11-02",
        "licence": "Creative Commons Attribution 4.0 International (CC BY 4.0)",
        "citation": (
            "geoBoundaries. 2026. geoBoundaries Nigeria ADM1, boundaryID "
            "NGA-ADM1-27671186 (source GRID3, boundaryYear 2022), buildDate "
            "2026-11-02. https://www.geoboundaries.org/"
        ),
        "role": "National administrative context and reusable national-clip template",
        "coverage": "Nigeria national (ADM1)",
        "derived_from_sentinel": False,
    },
    "hydroatlas_nga_lakeatlas": {
        "filename": "nga_lakeatlas.gpkg",
        "url": (
            "https://data.humdata.org/dataset/133ed255-5559-45db-a92a-"
            "a67b15d9ac5f/resource/9d60a473-b308-44f1-90bd-8d4efffa5449/"
            "download/nga_lakeatlas.gpkg"
        ),
        "expected_size": 2043904,
        "dataset": "HydroATLAS Nigeria - LakeATLAS (lake polygons)",
        "publisher": "HydroSHEDS / McGill University (HDX package hydroatlas-nga)",
        "version": "HydroATLAS v1.0; HDX package hydroatlas-nga; attributes 2000-2019",
        "licence": HYDROATLAS_LICENCE,
        "citation": (
            "Lehner, B., Messager, M.L., Korver, M.C., Linke, S. 2022. Global "
            "hydro-environmental lake characteristics at high spatial resolution. "
            "Scientific Data 9: 351. https://doi.org/10.1038/s41597-022-01425-z; "
            "HydroLAKES: Messager et al. 2016. https://doi.org/10.1038/ncomms13603; "
            "HDX Nigeria - HydroATLAS Rivers, Lakes and Sub-Basins package "
            "hydroatlas-nga. https://data.humdata.org/dataset/hydroatlas-nga"
        ),
        "role": (
            "Independent mapped lake/reservoir polygons for Nigeria (LakeATLAS "
            "subset of HydroLAKES v1.0; national coverage)"
        ),
        "coverage": "Nigeria national (HydroATLAS clip)",
        "derived_from_sentinel": False,
    },
    "hydroatlas_nga_riveratlas": {
        "filename": "nga_riveratlas.gpkg",
        "url": (
            "https://data.humdata.org/dataset/133ed255-5559-45db-a92a-"
            "a67b15d9ac5f/resource/39dc402a-e9a2-474b-b882-04ff9a1d4ec8/"
            "download/nga_riveratlas.gpkg"
        ),
        "expected_size": 55844864,
        "dataset": "HydroATLAS Nigeria - RiverATLAS (river reach lines)",
        "publisher": "HydroSHEDS / McGill University (HDX package hydroatlas-nga)",
        "version": "HydroATLAS v1.0; HDX package hydroatlas-nga; attributes 2000-2019",
        "licence": HYDROATLAS_LICENCE,
        "citation": (
            "Linke, S., Lehner, B., Ouellet Dallaire, C., et al. 2019. Global "
            "hydro-environmental sub-basin and river reach characteristics at "
            "high spatial resolution. Scientific Data 6: 283. "
            "https://doi.org/10.1038/s41597-019-0300-6; Lehner et al. 2022. "
            "HydroATLAS v1.0. https://www.hydrosheds.org/products/hydroatlas; "
            "HDX package hydroatlas-nga. https://data.humdata.org/dataset/hydroatlas-nga"
        ),
        "role": (
            "Independent mapped river network for Nigeria (RiverATLAS subset "
            "of HydroRIVERS v1.0; national coverage)"
        ),
        "coverage": "Nigeria national (HydroATLAS clip)",
        "derived_from_sentinel": False,
    },
    "hydroatlas_nga_basinatlas": {
        "filename": "nga_basinatlas.gpkg",
        "url": (
            "https://data.humdata.org/dataset/133ed255-5559-45db-a92a-"
            "a67b15d9ac5f/resource/e4d6e6e9-c603-474c-8e7b-a10f04b34b13/"
            "download/nga_basinatlas.gpkg"
        ),
        "expected_size": 74366976,
        "dataset": "HydroATLAS Nigeria - BasinATLAS (sub-basin polygons)",
        "publisher": "HydroSHEDS / McGill University (HDX package hydroatlas-nga)",
        "version": "HydroATLAS v1.0; HDX package hydroatlas-nga; attributes 2000-2019",
        "licence": HYDROATLAS_LICENCE,
        "citation": (
            "Linke, S., Lehner, B., Ouellet Dallaire, C., et al. 2019. Global "
            "hydro-environmental sub-basin and river reach characteristics at "
            "high spatial resolution. Scientific Data 6: 283. "
            "https://doi.org/10.1038/s41597-019-0300-6; Lehner et al. 2022. "
            "HydroATLAS v1.0. https://www.hydrosheds.org/products/hydroatlas; "
            "HDX package hydroatlas-nga. https://data.humdata.org/dataset/hydroatlas-nga"
        ),
        "role": "Independent sub-basin/drainage context and national basin summary",
        "coverage": "Nigeria national (HydroATLAS clip)",
        "derived_from_sentinel": False,
    },
    "hydroatlas_techdoc": {
        "filename": "HydroATLAS_TechDoc_v10_1.pdf",
        "url": (
            "https://data.humdata.org/dataset/133ed255-5559-45db-a92a-"
            "a67b15d9ac5f/resource/34b68458-763e-42bb-bf93-ee2accb5ed95/"
            "download/hydroatlas_techdoc_v10_1.pdf"
        ),
        "expected_size": 3656999,
        "dataset": "HydroATLAS technical documentation v1.0.1",
        "publisher": "HydroSHEDS / McGill University (HDX package hydroatlas-nga)",
        "version": "v1.0.1",
        "licence": "HDX package CC BY; database terms in section 4.1. Documentation retained for reference.",
        "citation": "Lehner, B. 2022. HydroATLAS Technical Documentation v1.0.1.",
        "role": "Source technical documentation; preserved with raw files",
        "coverage": "Global method documentation",
        "derived_from_sentinel": False,
    },
    "gdw_techdoc": {
        "filename": "GDW_TechDoc_v1_0.pdf",
        "url": "https://ndownloader.figshare.com/files/47913739",
        "expected_size": 716288,
        "published_md5": "5b2fc93c384f674414fa711b657bef5e",
        "dataset": "Global Dam Watch v1.0 technical documentation",
        "publisher": "Global Dam Watch consortium (figshare)",
        "version": "v1.0; published 2024-07-25; figshare file 47913739",
        "licence": "Database CC BY 4.0 (section 4.1); no separate PDF licence stated. Reference only.",
        "citation": "Global Dam Watch. GDW_TechDoc_v1_0.pdf. figshare file 47913739.",
        "role": "Source technical documentation; preserved with raw files",
        "coverage": "Global method documentation",
        "derived_from_sentinel": False,
    },
    "gdw_v1_gdb": {
        "filename": "GDW_v1_0_gdb.zip",
        "url": "https://ndownloader.figshare.com/files/47913742",
        "expected_size": 57476758,
        "published_md5": "410d1ed16312ac613975fd092c193c65",
        "dataset": "Global Dam Watch database version 1.0 (barriers and reservoirs)",
        "publisher": "Global Dam Watch consortium (figshare)",
        "version": "v1.0; published 2024-07-25; DOI 10.6084/m9.figshare.25988293.v1",
        "licence": "CC BY 4.0 (GDW technical documentation sections 4.1, 4.5). " + GDW_ATTRIBUTION,
        "citation": (
            "Lehner, B., Beames, P., Mulligan, M., Zarfl, C., De Felice, L., "
            "van Soesbergen, A., et al. 2024. Global Dam Watch database "
            "version 1.0. figshare. https://doi.org/10.6084/m9.figshare.25988293.v1; "
            "Lehner et al. 2024. Scientific Data. "
            "https://doi.org/10.1038/s41597-024-03752-9"
        ),
        "role": "Independent mapped dam/barrier points and reservoir polygons",
        "coverage": "Global source; Nigeria COUNTRY attributes and OBU spatial intersections",
        "derived_from_sentinel": False,
    },
    "glwd_techdoc": {
        "filename": "GLWD_TechDoc_v2_0.pdf",
        "url": "https://ndownloader.figshare.com/files/54001697",
        "expected_size": 2495028,
        "published_md5": "3fbf94b5b6c175dc0cd795eecb4b9ee5",
        "dataset": "Global Lakes and Wetlands Database version 2.0 technical documentation",
        "publisher": "HydroSHEDS / McGill University (figshare)",
        "version": "v2.0; published 2025-05-23; figshare file 54001697",
        "licence": "Database CC BY 4.0 (section 4.1); no separate PDF licence stated. Reference only.",
        "citation": (
            "Lehner, B., Anand, M., Fluet-Chouinard, E., et al. 2025. "
            "GLWD_TechDoc_v2_0.pdf. figshare file 54001697."
        ),
        "role": "Source technical documentation; preserved with raw files",
        "coverage": "Global method documentation",
        "derived_from_sentinel": False,
    },
    "glwd_v2_combined_classes_tif": {
        "filename": "GLWD_v2_0_combined_classes_tif.zip",
        "url": "https://ndownloader.figshare.com/files/54001814",
        "expected_size": 925253756,
        "published_md5": "aea80ff46211b349ffbaa871442fd0ed",
        "dataset": "Global Lakes and Wetlands Database (GLWD) v2.0 combined classes GeoTIFF",
        "publisher": "HydroSHEDS / McGill University (figshare)",
        "version": (
            "v2.0; published 2025-05-23; DOI 10.6084/m9.figshare.28519994.v1; "
            "15 arc-second, static 1984-2020 composite"
        ),
        "licence": (
            "Creative Commons Attribution 4.0 International (CC BY 4.0), "
            "as stated on https://www.hydrosheds.org/products/glwd"
        ),
        "citation": (
            "Lehner, B., Anand, M., Fluet-Chouinard, E., Tan, F., Aires, F., "
            "Allen, G.H., et al. 2025. Global Lakes and Wetlands Database "
            "(GLWD) version 2.0. figshare. "
            "https://doi.org/10.6084/m9.figshare.28519994.v1; Lehner et al. "
            "2025. Earth System Science Data 17: 2277-2329. "
            "https://doi.org/10.5194/essd-17-2277-2025"
        ),
        "role": (
            "Independent mapped wetland/lake typology context at 15 arc-second; "
            "authoritative wetland spatial record used because the Ramsar RSIS "
            "endpoint returned HTTP 403 to automated requests. Static composite, "
            "never annual change or validation evidence for 2018."
        ),
        "coverage": "Global source; clipped to Nigeria/OBU for Task 38",
        "derived_from_sentinel": False,
    },
    "worldcover_2021_n06e006": {
        "filename": "ESA_WorldCover_10m_2021_v200_N06E006_Map.tif",
        "url": (
            "https://esa-worldcover.s3.eu-central-1.amazonaws.com/"
            "v200/2021/map/ESA_WorldCover_10m_2021_v200_N06E006_Map.tif"
        ),
        "expected_size": 163661071,
        "dataset": "ESA WorldCover 10 m 2021 v200 map tile N06E006",
        "publisher": "European Space Agency (ESA) WorldCover project",
        "version": "2021 v200; tile N06E006 (6-9E, 6-9N); 10 m",
        "licence": "Creative Commons Attribution 4.0 International (CC BY 4.0)",
        "citation": (
            "Zanaga, D., Van De Kerchove, R., Daems, D., et al. 2022. ESA "
            "WorldCover 10 m 2021 v200. Zenodo. "
            "https://doi.org/10.5281/zenodo.7254221. " + WORLDCOVER_ATTRIBUTION
        ),
        "role": (
            "Land-cover context only (Sentinel-1/2-derived, so never independent "
            "validation of Sentinel observations); OBU tile only"
        ),
        "coverage": "OBU tile N06E006 (6-9E, 6-9N); single tile does not cover Nigeria",
        "derived_from_sentinel": True,
    },
}

#: Sources considered but deliberately not acquired for Task 38, with reasons.
NOT_ACQUIRED: tuple[dict[str, Any], ...] = (
    {
        "dataset": "HydroLAKES v1.0 global polygons shapefile/geodatabase",
        "urls_checked": [
            "https://data.hydrosheds.org/file/hydrolakes/HydroLAKES_polys_v10_shp.zip",
            "https://data.hydrosheds.org/file/hydrolakes/HydroLAKES_polys_v10.gdb.zip",
        ],
        "sizes_checked_bytes": [820295132, 762519774],
        "reason": (
            "820 MB / 763 MB global archive; the HDX hydroatlas-nga "
            "nga_lakeatlas.gpkg is the authoritative HydroATLAS LakeATLAS "
            "subset (derived from HydroLAKES v1.0) covering Nigeria and was "
            "acquired instead (2.0 MB)."
        ),
    },
)

#: Endpoints attempted for the Ramsar component.  They were unreachable to
#: automated public requests on 2026-12-26 (HTTP 403), so no Ramsar geometry
#: was acquired or invented.  GLWD v2 provides the independent wetland
#: spatial record; this failed-access record is reported transparently.
RAMSAR_ATTEMPTS: tuple[dict[str, Any], ...] = (
    {
        "url": "https://rsis.ramsar.org/",
        "purpose": "Ramsar Sites Information Service home / site export entry",
        "outcome": "HTTP 403 Forbidden (HEAD and GET; browser-like headers; 2026-12-26)",
    },
    {
        "url": "https://rsis.ramsar.org/RIS/app/export/",
        "purpose": "RSIS export endpoint probe",
        "outcome": "HTTP 403 Forbidden (2026-12-26)",
    },
    {
        "url": "https://www.ramsar.org/",
        "purpose": "Ramsar Convention site / document access",
        "outcome": "HTTP 403 Forbidden (2026-12-26)",
    },
)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _checksums(path: Path) -> tuple[str, str]:
    sha = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            sha.update(chunk)
            md5.update(chunk)
    return sha.hexdigest(), md5.hexdigest()


def _curl_chunk(
    url: str,
    start: int,
    end: int,
    chunk_path: Path,
    *,
    attempts: int = 24,
    timeout: int = 180,
) -> tuple[int, int]:
    """Download one inclusive byte range, resuming with a fresh curl per attempt."""
    expected = end - start + 1
    if chunk_path.exists() and chunk_path.stat().st_size == expected:
        return start, expected
    temp = chunk_path.with_name(chunk_path.name + ".tmp")
    last_error = ""
    for attempt in range(1, attempts + 1):
        if temp.exists():
            temp.unlink()
        command = [
            shutil.which("curl.exe") or "curl",
            "-L",
            "-s",
            "-S",
            "-f",
            "--connect-timeout",
            "25",
            "--max-time",
            str(timeout),
            "-r",
            f"{start}-{end}",
            "-o",
            str(temp),
            url,
        ]
        completed = subprocess.run(command, capture_output=True, text=True)
        if (
            completed.returncode == 0
            and temp.exists()
            and temp.stat().st_size == expected
        ):
            temp.replace(chunk_path)
            return start, expected
        last_error = (
            f"rc={completed.returncode} size="
            f"{temp.stat().st_size if temp.exists() else 0}/{expected} "
            f"stderr={completed.stderr.strip()[:160]}"
        )
        time.sleep(min(2 * attempt, 20))
    raise RuntimeError(
        f"chunk {start}-{end} failed after {attempts} attempts: {last_error}"
    )


def download_parallel(
    url: str,
    destination: Path,
    total_size: int,
    chunk_root: Path,
    *,
    workers: int = 6,
    chunk_size: int = 1_048_576,
    label: str = "",
) -> dict[str, Any]:
    """Download one file via parallel range requests and assemble atomically."""
    if min(total_size, workers, chunk_size) <= 0:
        raise ValueError("Size, chunk size and worker count must be positive")
    chunk_dir = chunk_root / destination.name
    chunk_dir.mkdir(parents=True, exist_ok=True)
    ranges = [
        (start, min(start + chunk_size - 1, total_size - 1))
        for start in range(0, total_size, chunk_size)
    ]
    pending: list[tuple[int, int]] = []
    for start, end in ranges:
        chunk_path = chunk_dir / f"{start:012d}.chunk"
        if not chunk_path.exists() or chunk_path.stat().st_size != end - start + 1:
            pending.append((start, end))
    completed_chunks = len(ranges) - len(pending)

    def _task(span: tuple[int, int]) -> tuple[int, int]:
        start, end = span
        return _curl_chunk(url, start, end, chunk_dir / f"{start:012d}.chunk")

    started = time.time()
    if pending:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            done_bytes = total_size - sum(end - start + 1 for start, end in pending)
            futures = [pool.submit(_task, span) for span in pending]
            next_report = time.time() + 15
            for index, future in enumerate(concurrent.futures.as_completed(futures), 1):
                _, size = future.result()
                done_bytes += size
                completed_chunks += 1
                if time.time() >= next_report or index == len(pending):
                    elapsed = max(time.time() - started, 0.01)
                    print(
                        f"[{label}] chunks {completed_chunks}/{len(ranges)} "
                        f"({done_bytes / 1e6:.1f}/{total_size / 1e6:.1f} MB) "
                        f"elapsed={elapsed:.0f}s "
                        f"rate={done_bytes / elapsed / 1024:.0f} KB/s",
                        flush=True,
                    )
                    next_report = time.time() + 15

    part = destination.with_suffix(destination.suffix + ".part")
    with part.open("wb") as out:
        for start, end in ranges:
            chunk_path = chunk_dir / f"{start:012d}.chunk"
            expected = end - start + 1
            if not chunk_path.exists() or chunk_path.stat().st_size != expected:
                raise RuntimeError(f"missing or short chunk {chunk_path}")
            with chunk_path.open("rb") as source:
                shutil.copyfileobj(source, out, length=8 * 1024 * 1024)
    if part.stat().st_size != total_size:
        raise RuntimeError(
            f"assembled size {part.stat().st_size} != expected {total_size}"
        )
    part.replace(destination)
    shutil.rmtree(chunk_dir, ignore_errors=True)
    return {
        "bytes": total_size,
        "chunks": len(ranges),
        "transfer_seconds": round(time.time() - started, 1),
    }


def inspect_file(path: Path) -> dict[str, Any]:
    """Container inspection after checksum verification."""
    suffix = path.suffix.lower()
    info: dict[str, Any] = {"kind": None, "valid_container": None}
    if suffix == ".zip":
        info["kind"] = "zip"
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            info["members"] = names[:60]
            info["member_count"] = len(names)
            bad = archive.testzip()
            info["crc_failure_member"] = bad
            info["valid_container"] = bad is None
    elif suffix == ".tif":
        import rasterio

        info["kind"] = "geotiff"
        with rasterio.open(path) as src:
            info.update(
                {
                    "valid_container": True,
                    "width": src.width,
                    "height": src.height,
                    "count": src.count,
                    "dtype": src.dtypes[0],
                    "crs": str(src.crs),
                    "transform": [float(v) for v in src.transform[:6]],
                    "bounds": [float(v) for v in src.bounds],
                    "nodata": src.nodata,
                    "descriptions": list(src.descriptions),
                }
            )
    elif suffix == ".gpkg":
        info["kind"] = "geopackage"
        with path.open("rb") as handle:
            magic = handle.read(16)
        info["sqlite_header_ok"] = magic == b"SQLite format 3\x00"
        connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
        try:
            quick = connection.execute("PRAGMA quick_check").fetchone()[0]
            layers = []
            for table, data_type, identifier, srs_id in connection.execute(
                "SELECT table_name, data_type, identifier, srs_id "
                "FROM gpkg_contents ORDER BY table_name"
            ):
                try:
                    count = connection.execute(
                        f'SELECT COUNT(*) FROM "{table}"'
                    ).fetchone()[0]
                except sqlite3.Error:
                    count = None
                layers.append(
                    {
                        "table": table,
                        "data_type": data_type,
                        "identifier": identifier,
                        "srs_id": srs_id,
                        "feature_count": count,
                    }
                )
            info["quick_check"] = quick
            info["layers"] = layers
            info["valid_container"] = (
                info["sqlite_header_ok"] and quick == "ok" and len(layers) > 0
            )
        finally:
            connection.close()
    elif suffix == ".geojson" or suffix == ".json":
        info["kind"] = "geojson"
        payload = json.loads(path.read_text(encoding="utf-8"))
        features = payload.get("features", [])
        info["valid_container"] = isinstance(features, list) and len(features) > 0
        info["feature_count"] = len(features)
        info["geometry_types"] = sorted(
            {
                str((feature.get("geometry") or {}).get("type"))
                for feature in features
            }
        )
        info["property_names"] = (
            sorted(features[0].get("properties", {}).keys()) if features else []
        )
    elif suffix == ".pdf":
        info["kind"] = "pdf"
        info["valid_container"] = path.read_bytes()[:5] == b"%PDF-"
    return info


def _file_record(key: str, root: Path, destination: Path, spec: Mapping[str, Any]) -> dict[str, Any]:
    sha256, md5 = _checksums(destination)
    return {
        "key": key,
        "path": destination.relative_to(root).as_posix(),
        "bytes": destination.stat().st_size,
        "sha256": sha256,
        "md5": md5,
        "source_url": spec["url"],
    }


def _verify_record(root: Path, key: str, record: Mapping[str, Any], *, inspect: bool) -> None:
    spec = SOURCES[key]
    path = root / SOURCE_DIR_REL / spec["filename"]
    if not path.is_file():
        raise FileNotFoundError(f"Missing source: {path}")
    if path.stat().st_size != spec["expected_size"]:
        raise ValueError(f"Source size mismatch: {key}")
    actual = _file_record(key, root, path, spec)
    for field, value in actual.items():
        if record.get(field) != value:
            raise ValueError(f"Source {field} mismatch: {key}")
    if spec.get("published_md5") and actual["md5"] != spec["published_md5"]:
        raise ValueError(f"Published MD5 mismatch: {key}")
    if not record.get("downloaded_utc") or not record.get("inspection", {}).get("valid_container"):
        raise ValueError(f"Incomplete or invalid acquisition record: {key}")
    if inspect:
        fresh = inspect_file(path)
        if not fresh["valid_container"] or fresh != record["inspection"]:
            raise ValueError(f"Container inspection mismatch: {key}")


def verify_sources(root: Path, *, inspect: bool = False) -> dict[str, Any]:
    """Check the complete local acquisition without downloading or rewriting it."""
    root = Path(root).resolve()
    manifest = json.loads((root / SOURCE_MANIFEST_REL).read_text(encoding="utf-8"))
    if manifest.get("schema_version") != "task38_source_manifest_v2":
        raise ValueError("Unexpected Task 38 source manifest schema")
    if set(manifest.get("registry", {})) != set(SOURCES) or set(manifest.get("files", {})) != set(SOURCES):
        raise ValueError("Task 38 requires the complete registered source set")
    tracked = root / TRACKED_MANIFEST_REL
    pins = json.loads(tracked.read_text(encoding="utf-8"))["files"] if tracked.exists() else {}
    for key, spec in SOURCES.items():
        for field in ("filename", "url", "expected_size", "published_md5"):
            if manifest["registry"][key].get(field) != spec.get(field):
                raise ValueError(f"Source registry {field} mismatch: {key}")
        record = manifest["files"][key]
        if pins and record["sha256"] != pins[key]["sha256"]:
            raise ValueError(f"Source differs from published Task 38 inventory: {key}")
        _verify_record(root, key, record, inspect=inspect)
    # Retain acquisition records intact. Use the reviewed attribution and coverage
    # text for the published inventory, including per-attribute licence caveats.
    manifest["registry"] = SOURCES
    return manifest


def download_sources(
    root: Path,
    *,
    keys: Sequence[str] | None = None,
    skip_existing: bool = True,
    workers: int = 6,
    chunk_size: int = 1_048_576,
    force: bool = False,
) -> dict[str, Any]:
    """Download and verify registered Task 38 sources and write the manifest."""
    root = Path(root).resolve()
    source_dir = root / SOURCE_DIR_REL
    chunk_root = root / CHUNK_DIR_REL
    source_dir.mkdir(parents=True, exist_ok=True)
    selected = list(keys) if keys else list(SOURCES)
    unknown = [key for key in selected if key not in SOURCES]
    if unknown:
        raise KeyError(f"Unknown source keys: {unknown}")

    manifest_path = root / SOURCE_MANIFEST_REL
    manifest: dict[str, Any] = {
        "schema_version": "task38_source_manifest_v2",
        "scope": (
            "Task 38 public-source downloads; no credentials or paid services. "
            "A SHA-256 is recorded for every original file; published MD5s are "
            "checked where the provider supplies them."
        ),
        "downloader": {
            "tool": "pilot.acquisition.task38_sources",
            "transport": "curl HTTP Range chunks reassembled in order",
            "workers": workers,
            "chunk_size_bytes": chunk_size,
        },
        "registry": {key: dict(spec) for key, spec in SOURCES.items()},
        "not_acquired": list(NOT_ACQUIRED),
        "ramsar_access_attempts": list(RAMSAR_ATTEMPTS),
        "files": {},
    }
    if manifest_path.exists():
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"].update(old.get("files", {}))

    for key in selected:
        spec = SOURCES[key]
        destination = source_dir / spec["filename"]
        if destination.exists() and skip_existing and not force:
            record = manifest["files"].get(key, {})
            # Do not assign a fresh timestamp or bless drifted bytes on resume.
            _verify_record(root, key, record, inspect=False)
            print(f"verified existing {key}: {record['bytes']:,} B", flush=True)
            continue

        print(
            f"downloading {key} ({spec['expected_size'] / 1e6:.1f} MB) -> {destination.name}",
            flush=True,
        )
        transfer = download_parallel(
            spec["url"],
            destination,
            int(spec["expected_size"]),
            chunk_root,
            workers=workers,
            chunk_size=chunk_size,
            label=key,
        )
        record = _file_record(key, root, destination, spec)
        record.update(
            {
                "downloaded_utc": utc_now(),
                "transfer": transfer,
            }
        )
        record["inspection"] = inspect_file(destination)
        _verify_record(root, key, record, inspect=False)
        manifest["files"][key] = record
        manifest["updated_utc"] = utc_now()
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        print(
            f"downloaded {key}: {record['bytes']:,} B sha256={record['sha256']} "
            f"md5={record['md5']} valid={record['inspection'].get('valid_container')}",
            flush=True,
        )

    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--only", nargs="*", default=None)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--chunk-size", type=int, default=1_048_576)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    if args.verify_only:
        manifest = verify_sources(Path(args.root), inspect=True)
        print(f"verified {len(manifest['files'])} files: {', '.join(manifest['files'])}")
        return 0
    manifest = download_sources(
        Path(args.root),
        keys=args.only,
        skip_existing=True,
        workers=args.workers,
        chunk_size=args.chunk_size,
        force=args.force,
    )
    for key, record in manifest["files"].items():
        inspection = record.get("inspection", {})
        print(
            f"{key}: {record['bytes']:,} B sha256={record['sha256']} "
            f"md5={record['md5']} container={inspection.get('kind')} "
            f"valid={inspection.get('valid_container')}"
        )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
