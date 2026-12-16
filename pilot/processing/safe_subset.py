"""Bounded synthetic-SAFE assembly for the pilot's staged Sentinel-1 subsets.

The RTC engine (sarsen) reads a product through the SAFE convention: a
``manifest.safe`` plus the annotation/calibration/noise files and the
measurement raster at the manifest's own relative paths, with ``line``/
``pixel`` coordinates that must match the *full* product dimensions recorded
in the annotation.  The pilot's staged subsets are windows of that product,
so this module rebuilds a minimal, byte-faithful SAFE around them:

* ``manifest.safe`` is copied byte for byte (it already points at the COG
  file names);
* the product annotation is copied with exactly two documented edits - the
  ``numberOfLines``/``productLastLineUtcTime`` pair is reduced to the number
  of staged rows, because the staged subset is the *top* of the product
  (row offset 0) and the azimuth-time axis must stay on the product's line
  clock.  ``numberOfSamples`` is untouched: the measurement canvas keeps the
  full product width so ``pixel`` coordinates stay in true product frames;
* the calibration and noise annotations are copied byte for byte;
* the measurement canvas is a real float32 GeoTIFF of the full annotation
  size whose only non-zero block is the noise-corrected subset, written at
  the subset's true pixel/line offset (nodata 0 elsewhere).

Every written file is hashed; nothing in the staged directory is modified.
"""

from __future__ import annotations

import hashlib
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import Affine
from rasterio.windows import Window

from pilot.processing.errors import ProcessingError

MANIFEST_NAME = "manifest.safe"
# Bookkeeping CRS: the canvas carries one only so rioxarray's spatial_ref
# bookkeeping (dropped by xarray-sentinel) exists; the georeference of the
# product comes from the annotation, never from this raster.
CANVAS_CRS = "EPSG:4326"
CANVAS_BLOCK = 512

_REPID_TO_KIND = {
    "s1Level1ProductSchema": "annotation",
    "s1Level1CalibrationSchema": "calibration",
    "s1Level1NoiseSchema": "noise",
    "s1Level1MeasurementSchema": "measurement",
}
_POL_RE = re.compile(r"s1[abcd]-[^-]+-[^-]+-(vv|vh)-", re.I)
_NUMBER_OF_LINES_RE = re.compile(r"<numberOfLines>(\d+)</numberOfLines>")
_LAST_LINE_RE = re.compile(
    r"<productLastLineUtcTime>([^<]+)</productLastLineUtcTime>"
)


@dataclass(frozen=True)
class ImageInformation:
    """The annotation fields the subset patch and the RTC grid depend on."""

    number_of_samples: int
    number_of_lines: int
    product_first_line_utc_time: str
    product_last_line_utc_time: str
    azimuth_time_interval: float

    @property
    def subset_last_line_utc_time(self) -> str:
        """Azimuth time of the last staged row, on the product line clock."""
        first = datetime.fromisoformat(self.product_first_line_utc_time)
        last = first.timestamp() + (self.number_of_lines - 1) * self.azimuth_time_interval
        return datetime.fromtimestamp(last, tz=first.tzinfo).isoformat(timespec="microseconds")


def read_image_information(annotation_text: str) -> ImageInformation:
    """Parse the subset-relevant fields out of the product annotation."""

    def field(name: str) -> str:
        match = re.search(rf"<{name}>([^<]+)</{name}>", annotation_text)
        if match is None:
            raise ProcessingError(f"Annotation does not carry {name}.")
        return match.group(1).strip()

    try:
        return ImageInformation(
            number_of_samples=int(field("numberOfSamples")),
            number_of_lines=int(field("numberOfLines")),
            product_first_line_utc_time=field("productFirstLineUtcTime"),
            product_last_line_utc_time=field("productLastLineUtcTime"),
            azimuth_time_interval=float(field("azimuthTimeInterval")),
        )
    except ValueError as exc:
        raise ProcessingError(f"Annotation timing fields are malformed: {exc}") from exc


def patch_annotation_for_subset(annotation_text: str, *, subset_lines: int) -> str:
    """Reduce numberOfLines/productLastLineUtcTime to the staged row count.

    Refuses anything but the exact full-product values it expects: a wrong
    source file must fail loudly rather than be patched blindly.
    """
    info = read_image_information(annotation_text)
    if not (0 < subset_lines <= info.number_of_lines):
        raise ProcessingError(
            f"subset_lines={subset_lines} outside 1..{info.number_of_lines}."
        )
    if subset_lines == info.number_of_lines:
        return annotation_text
    lines_matches = _NUMBER_OF_LINES_RE.findall(annotation_text)
    last_matches = _LAST_LINE_RE.findall(annotation_text)
    if len(lines_matches) != 1 or len(last_matches) != 1:
        raise ProcessingError(
            "Annotation does not contain exactly one numberOfLines/"
            "productLastLineUtcTime pair; refusing to patch."
        )
    if int(lines_matches[0]) != info.number_of_lines:
        raise ProcessingError("numberOfLines changed between reads; refusing to patch.")
    patched = _NUMBER_OF_LINES_RE.sub(f"<numberOfLines>{subset_lines}</numberOfLines>",
                                      annotation_text, count=1)
    # Re-derive the new last-line time from the *patched* information so the
    # pair can never drift apart.
    patched_info = read_image_information(patched)
    new_last = patched_info.subset_last_line_utc_time
    patched = _LAST_LINE_RE.sub(f"<productLastLineUtcTime>{new_last}</productLastLineUtcTime>",
                                patched, count=1)
    check = read_image_information(patched)
    if check.number_of_lines != subset_lines:
        raise ProcessingError("numberOfLines patch did not apply.")
    if check.product_last_line_utc_time == info.product_last_line_utc_time:
        raise ProcessingError("productLastLineUtcTime patch did not apply.")
    if check.product_first_line_utc_time != info.product_first_line_utc_time:
        raise ProcessingError("Patch must not move productFirstLineUtcTime.")
    return patched


def manifest_entries(manifest_text: str) -> list[dict]:
    """All dataObject entries with a parseable file name, in manifest order."""
    import xml.etree.ElementTree as ET

    try:
        root = ET.fromstring(manifest_text)
    except ET.ParseError as exc:
        raise ProcessingError(f"manifest.safe is not XML: {exc}") from exc
    entries: list[dict] = []
    for data_object in root.findall(".//dataObjectSection/dataObject"):
        location = data_object.find(".//fileLocation")
        if location is None:
            continue
        href = location.attrib.get("href", "")
        rep_id = data_object.attrib.get("repID", "")
        kind = _REPID_TO_KIND.get(rep_id)
        if kind is None:
            continue  # previews, overlays: not opened by the RTC engine
        match = _POL_RE.search(Path(href).name)
        if match is None:
            raise ProcessingError(f"Cannot read polarisation from {href!r}.")
        entries.append(
            {"kind": kind, "pol": match.group(1).lower(), "rep_id": rep_id, "href": href}
        )
    if not entries:
        raise ProcessingError("manifest.safe carries no processable data objects.")
    return entries


def write_measurement_canvas(
    path: Path,
    dn: np.ndarray,
    *,
    full_samples: int,
    full_lines: int,
    col_offset: int,
    row_offset: int,
) -> dict:
    """Write the full-product-size measurement canvas holding one subset block.

    Zeros (nodata) everywhere except the subset, which is written at its true
    product offset so ``pixel``/``line`` coordinates stay in product frames.
    """
    dn = np.asarray(dn)
    if dn.ndim != 2:
        raise ProcessingError("Canvas subset must be 2-D.")
    height, width = int(dn.shape[0]), int(dn.shape[1])
    if not (0 <= row_offset and row_offset + height <= full_lines):
        raise ProcessingError("Subset rows fall outside the canvas.")
    if not (0 <= col_offset and col_offset + width <= full_samples):
        raise ProcessingError("Subset columns fall outside the canvas.")
    if not np.issubdtype(dn.dtype, np.floating):
        raise ProcessingError("Canvas subset must be floating point (noise-corrected).")

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    profile = {
        "driver": "GTiff",
        "height": full_lines,
        "width": full_samples,
        "count": 1,
        "dtype": "float32",
        "crs": CANVAS_CRS,
        "transform": Affine.identity(),
        "nodata": 0.0,
        "tiled": True,
        "blockxsize": CANVAS_BLOCK,
        "blockysize": CANVAS_BLOCK,
        "compress": "deflate",
        "predictor": 3,
    }
    try:
        with rasterio.open(tmp, "w", **profile) as dst:
            # Explicit zero fill: deterministic regardless of driver sparse
            # behaviour, and deflate makes the cost negligible.
            for row in range(0, full_lines, CANVAS_BLOCK):
                rows = min(CANVAS_BLOCK, full_lines - row)
                dst.write(
                    np.zeros((rows, full_samples), dtype=np.float32),
                    1,
                    window=Window(0, row, full_samples, rows),
                )
            dst.write(
                dn.astype(np.float32, copy=False),
                1,
                window=Window(col_offset, row_offset, width, height),
            )
        tmp.replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return {
        "path": str(path),
        "size_bytes": int(path.stat().st_size),
        "sha256": _sha256(path),
        "full_shape": [full_lines, full_samples],
        "subset_shape": [height, width],
        "subset_offset": [row_offset, col_offset],
        "dtype": "float32",
        "nodata": 0.0,
        "crs": CANVAS_CRS,
        "transform": [float(v) for v in tuple(Affine.identity())[:6]],
        "block": [CANVAS_BLOCK, CANVAS_BLOCK],
        "compress": "deflate",
        "note": (
            "Bookkeeping CRS only: xarray-sentinel drops the raster georeference "
            "and re-derives line/pixel coordinates from the annotation"
        ),
    }


def build_safe(
    staging: Path,
    safe_dir: Path,
    *,
    subset_lines: int,
    canvas_paths: dict[str, Path],
) -> dict:
    """Assemble the synthetic SAFE from staged files (copies only).

    ``canvas_paths`` maps polarisation -> already-written measurement canvas,
    which is *moved* into the SAFE (it is a disposable intermediate).
    """
    # The pilot's staged copy is named S1_manifest.safe; the SAFE convention
    # requires the canonical name inside the assembled product.
    manifest_src = staging / "S1_manifest.safe"
    if not manifest_src.is_file():
        manifest_src = staging / MANIFEST_NAME
    if not manifest_src.is_file():
        raise ProcessingError(f"Staged manifest not found: {manifest_src}")
    manifest_text = manifest_src.read_text(encoding="utf-8", errors="strict")
    entries = manifest_entries(manifest_text)
    expected = {"annotation", "calibration", "noise", "measurement"}
    seen: set[tuple[str, str]] = set()
    for entry in entries:
        seen.add((entry["kind"], entry["pol"]))
    missing = [
        (kind, pol)
        for kind in expected
        for pol in ("vv", "vh")
        if (kind, pol) not in seen
    ]
    if missing:
        raise ProcessingError(f"Manifest is missing data objects: {missing}")
    if set(canvas_paths) != {"vv", "vh"}:
        raise ProcessingError(f"Need canvases for both polarisations, got {sorted(canvas_paths)}")

    if safe_dir.exists():
        shutil.rmtree(safe_dir)
    safe_dir.mkdir(parents=True)

    staged_by_kind_pol = {
        "annotation": "S1_schema-product-{pol}.xml",
        "calibration": "S1_schema-calibration-{pol}.xml",
        "noise": "S1_schema-noise-{pol}.xml",
    }
    written: list[dict] = []
    patch_records: list[dict] = []

    (safe_dir / MANIFEST_NAME).write_bytes(manifest_src.read_bytes())
    written.append(_record(safe_dir / MANIFEST_NAME, "manifest", None))

    for entry in entries:
        kind, pol = entry["kind"], entry["pol"]
        dest = safe_dir / entry["href"].lstrip("./")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if kind == "measurement":
            source = canvas_paths[pol]
            if not source.is_file():
                raise ProcessingError(f"Canvas for {pol} missing: {source}")
            shutil.move(str(source), str(dest))
            written.append(_record(dest, kind, pol))
            continue
        source = staging / staged_by_kind_pol[kind].format(pol=pol)
        if not source.is_file():
            raise ProcessingError(f"Staged {kind} for {pol} missing: {source}")
        # Bytes in, bytes out: the staged XML keeps whatever line endings it
        # has, and only the two documented fields may change.
        raw = source.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        if kind == "annotation":
            info = read_image_information(text)
            patched = patch_annotation_for_subset(text, subset_lines=subset_lines)
            if patched != text:
                dest.write_bytes(patched.encode("utf-8"))
                patch_records.append(
                    {
                        "pol": pol,
                        "file": str(dest),
                        "edits": [
                            {
                                "field": "numberOfLines",
                                "from": info.number_of_lines,
                                "to": subset_lines,
                            },
                            {
                                "field": "productLastLineUtcTime",
                                "from": info.product_last_line_utc_time,
                                "to": read_image_information(patched).product_last_line_utc_time,
                            },
                        ],
                        "reason": (
                            "staged subset is the top of the product; the azimuth "
                            "time axis must stay on the product line clock while "
                            "matching the canvas row count"
                        ),
                        "source_sha256": _sha256(source),
                    }
                )
            else:
                shutil.copyfile(source, dest)
        else:
            shutil.copyfile(source, dest)
        written.append(_record(dest, kind, pol))

    return {
        "safe_dir": str(safe_dir),
        "files": written,
        "annotation_patches": patch_records,
        "manifest_sha256": _sha256(safe_dir / MANIFEST_NAME),
        "manifest_byte_identical_to_staged": (
            (safe_dir / MANIFEST_NAME).read_bytes() == manifest_src.read_bytes()
        ),
        "subset_lines": subset_lines,
    }


def _record(path: Path, kind: str, pol: str | None) -> dict:
    return {
        "kind": kind,
        "pol": pol,
        "path": str(path),
        "name": path.name,
        "size_bytes": int(path.stat().st_size),
        "sha256": _sha256(path),
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()
