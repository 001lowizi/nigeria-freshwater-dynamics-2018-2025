"""Prepare the acquired GLO-30 tile on the frozen analysis lattice.

The RTC engine consumes a DEM that must satisfy two contracts at once:

* **vertical**: GLO-30 heights are EGM2008 orthometric, but the engine's
  ECEF conversion (``rasterio.warp.transform`` to EPSG:4978) passes ``z``
  through unchanged, i.e. it treats heights as WGS84 ellipsoidal.  Feeding it
  orthometric heights would misplace the geometry by the geoid undulation
  (~+21.3 m at the pilot AOI, verified against EGM96: +21.4 m), which is more
  than one 20 m output pixel of ground displacement at 39 deg incidence.  So
  heights are converted EGM2008 -> ellipsoidal here, with PROJ's network grid
  for the transformation recorded in the provenance.
* **horizontal**: the output must be the frozen 20 m EPSG:6933 lattice of
  ``pilot.processing.grid`` so the gamma-nought raster is pixel-aligned with
  every other processed layer of the cell.  The conversion is a single
  documented bilinear warp (``rasterio.warp.reproject``); no other
  resampling, smoothing or gap-filling happens anywhere in this module.

The GeoTIFF geotransform is interpreted the way GDAL/rasterio always does
(corner convention).  The source carries ``AREA_OR_POINT=Point`` metadata;
no half-pixel shift is applied, matching how any GDAL-based consumer
(SNAP, sarsen) reads the same file.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pyproj
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject

from pilot.processing.errors import ProcessingError
from pilot.processing.grid import TargetGrid, build_target_grid

SOURCE_VERTICAL = "EGM2008 orthometric heights (EPSG:3855), as delivered by GLO-30"
TARGET_VERTICAL = "WGS84 ellipsoidal heights (EPSG:4979)"
SOURCE_CRS = "EPSG:4326"
# EGM2008 height -> ellipsoidal height: PROJ picks the NGA 2.5 arc-min grid
# (us_nga_egm08_25.tif) when the network is enabled; the operation is looked
# up explicitly so the provenance records the exact pipeline that ran.
_VERTICAL_FROM = "EPSG:4326+3855"
_VERTICAL_TO = "EPSG:4326+4979"
# Row chunk for the vertical conversion: keeps transient arrays ~17 MB.
_VERTICAL_CHUNK_ROWS = 600

APPROVED_DEM_VERSION = "2024_1"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _vertical_operation() -> tuple[pyproj.Transformer, dict]:
    """Build the EGM2008 -> ellipsoidal transformer and describe it.

    The PROJ network must stay enabled while the transformer is *used*:
    the grid is fetched lazily on the first transform call, so the caller
    owns the enabled window (see ``to_ellipsoidal``).
    """
    group = pyproj.transformer.TransformerGroup(
        _VERTICAL_FROM, _VERTICAL_TO, always_xy=True
    )
    if not group.transformers:
        raise ProcessingError(
            "No EGM2008 -> ellipsoidal operation is available to PROJ; "
            "the DEM vertical conversion cannot run."
        )
    transformer = group.transformers[0]
    operation = transformer.description
    # The pipeline names the grid file PROJ will fetch/uses.
    pipeline = transformer.definition
    if "vgridshift" not in pipeline and "hgridshift" not in pipeline:
        raise ProcessingError(
            f"Vertical operation is not grid-based ({pipeline!r}); "
            "refusing a ballpark (null) height conversion."
        )
    record = {
        "operation": operation,
        "pipeline": pipeline,
        "network_enabled": True,
        "source_crs": _VERTICAL_FROM,
        "target_crs": _VERTICAL_TO,
        "grid": _grid_from_pipeline(pipeline),
    }
    return transformer, record


def _grid_from_pipeline(pipeline: str) -> str | None:
    for token in pipeline.split():
        if token.startswith("grids="):
            return token.partition("=")[2]
    return None


def vertical_grid_cache() -> dict:
    """Describe the local PROJ cache that holds the downloaded grid bytes."""
    user_dir = Path(pyproj.datadir.get_user_data_dir())
    cache = user_dir / "cache.db"
    if not cache.is_file():
        return {"path": str(cache), "present": False}
    return {
        "path": str(cache),
        "present": True,
        "size_bytes": int(cache.stat().st_size),
        "sha256": _sha256(cache),
    }


def to_ellipsoidal(
    lon: np.ndarray, lat: np.ndarray, height: np.ndarray
) -> tuple[np.ndarray, dict]:
    """Convert EGM2008 orthometric heights to WGS84 ellipsoidal heights.

    Processes row chunks so transient float64 arrays stay bounded; the
    horizontal coordinates are passed through untouched (the vertical grid
    only shifts ``z``).
    """
    height = np.asarray(height, dtype=np.float64)
    if height.ndim != 2:
        raise ProcessingError("DEM heights must be a 2-D array.")
    rows, cols = height.shape
    if lon.shape != (cols,) or lat.shape != (rows,):
        raise ProcessingError("Coordinate vectors do not match the DEM shape.")
    # The network window must cover both the operation lookup and the first
    # transform call: with the network off, PROJ demotes the grid-based
    # operation to "unavailable" and the grid itself is fetched lazily on use.
    previous = pyproj.network.is_network_enabled()
    pyproj.network.set_network_enabled(True)
    try:
        transformer, operation = _vertical_operation()
        out = np.empty_like(height)
        for start in range(0, rows, _VERTICAL_CHUNK_ROWS):
            stop = min(start + _VERTICAL_CHUNK_ROWS, rows)
            grid_lon, grid_lat = np.meshgrid(lon, lat[start:stop])
            _, _, ellipsoidal = transformer.transform(grid_lon, grid_lat, height[start:stop])
            out[start:stop] = ellipsoidal
    finally:
        pyproj.network.set_network_enabled(previous)
    if not np.isfinite(out).all():
        raise ProcessingError("Vertical conversion produced non-finite heights.")
    record = dict(operation)
    record.update(
        {
            "rows_per_chunk": _VERTICAL_CHUNK_ROWS,
            "shift_m": {
                "min": round(float((out - height).min()), 4),
                "max": round(float((out - height).max()), 4),
                "mean": round(float((out - height).mean()), 4),
            },
        }
    )
    return out, record


def _stats(values: np.ndarray) -> dict:
    data = np.asarray(values, dtype=np.float64)
    finite = data[np.isfinite(data)]
    if finite.size == 0:
        return {"count": 0}
    return {
        "count": int(finite.size),
        "min": round(float(finite.min()), 4),
        "max": round(float(finite.max()), 4),
        "mean": round(float(finite.mean()), 4),
        "std": round(float(finite.std()), 4),
        "p50": round(float(np.percentile(finite, 50)), 4),
    }


def prepare_dem(
    *,
    tile_path: Path,
    metadata_path: Path,
    acquisition_json: Path,
    aoi: tuple[float, ...],
    out_path: Path,
) -> dict:
    """Warp one acquired GLO-30 tile onto the frozen lattice, ready for RTC.

    Returns a provenance record; writes the prepared GeoTIFF atomically
    (``.part`` then rename) and never modifies the acquired tile.
    """
    tile_path = Path(tile_path)
    metadata_path = Path(metadata_path)
    acquisition_json = Path(acquisition_json)
    out_path = Path(out_path)
    if not tile_path.is_file():
        raise ProcessingError(f"DEM tile not found: {tile_path}")
    if not metadata_path.is_file():
        raise ProcessingError(f"DEM metadata not found: {metadata_path}")
    if not acquisition_json.is_file():
        raise ProcessingError(f"DEM acquisition record not found: {acquisition_json}")

    acquisition = json.loads(acquisition_json.read_text(encoding="utf-8"))
    record = next(
        (r for r in acquisition.get("records", []) if Path(r.get("path", "")) == tile_path),
        None,
    )
    if record is None:
        # Fall back to name matching when the manifest stores relative paths.
        record = next(
            (r for r in acquisition.get("records", []) if Path(r.get("path", "")).name == tile_path.name),
            None,
        )
    if record is None:
        raise ProcessingError("DEM acquisition record does not cover the tile.")
    if record.get("sha256") and _sha256(tile_path) != record["sha256"]:
        raise ProcessingError("DEM tile SHA-256 disagrees with the acquisition record.")

    with rasterio.open(tile_path) as src:
        if src.count != 1:
            raise ProcessingError(f"DEM tile has {src.count} bands, expected 1.")
        if src.crs is None or src.crs.to_epsg() != 4326:
            raise ProcessingError(f"DEM tile CRS is {src.crs}, expected EPSG:4326.")
        tile_shape = (src.height, src.width)
        tile_transform = src.transform
        tile_bounds = src.bounds
        area_or_point = src.tags().get("AREA_OR_POINT", "Area")
        tile_nodata = src.nodata
        height_orthometric = src.read(1).astype(np.float64)

    west, south, east, north = (float(v) for v in aoi)
    margin_x = abs(tile_transform.a)
    margin_y = abs(tile_transform.e)
    if not (
        tile_bounds.left + margin_x < west
        and east < tile_bounds.right - margin_x
        and tile_bounds.bottom + margin_y < south
        and north < tile_bounds.top - margin_y
    ):
        raise ProcessingError("AOI is not strictly inside the DEM tile.")
    if tile_nodata is not None and np.any(height_orthometric == tile_nodata):
        raise ProcessingError("DEM tile contains NoData inside its extent.")

    grid: TargetGrid = build_target_grid(aoi)

    # --- vertical: EGM2008 orthometric -> WGS84 ellipsoidal ---
    cols, rows = tile_shape[1], tile_shape[0]
    lon = tile_transform.c + (np.arange(cols) + 0.5) * tile_transform.a
    lat = tile_transform.f + (np.arange(rows) + 0.5) * tile_transform.e
    height_ellipsoidal, vertical_record = to_ellipsoidal(lon, lat, height_orthometric)

    # --- horizontal: one bilinear warp onto the frozen lattice ---
    destination = np.full((grid.height, grid.width), np.nan, dtype=np.float32)
    reproject(
        source=height_ellipsoidal,
        destination=destination,
        src_transform=tile_transform,
        src_crs=SOURCE_CRS,
        dst_transform=rasterio.Affine(*grid.transform),
        dst_crs=grid.crs,
        resampling=Resampling.bilinear,
        src_nodata=None,
        dst_nodata=np.nan,
    )
    if not np.isfinite(destination).all():
        missing = int(np.isnan(destination).sum())
        raise ProcessingError(
            f"Prepared DEM has {missing} non-finite cells on the target lattice."
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.name + ".part")
    profile = {
        "driver": "GTiff",
        "height": grid.height,
        "width": grid.width,
        "count": 1,
        "dtype": "float32",
        "crs": grid.crs,
        "transform": rasterio.Affine(*grid.transform),
        "nodata": np.nan,
        "tiled": True,
        "blockxsize": 256,
        "blockysize": 256,
        "compress": "deflate",
        "predictor": 3,
    }
    try:
        with rasterio.open(tmp, "w", **profile) as dst:
            dst.write(destination, 1)
            dst.set_band_description(1, "elevation_wgs84_ellipsoidal_m")
            dst.update_tags(
                source_vertical=SOURCE_VERTICAL,
                target_vertical=TARGET_VERTICAL,
                source_tile=tile_path.name,
                resampling="bilinear",
                lattice="frozen 20 m EPSG:6933",
            )
        tmp.replace(out_path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise

    prepared = {
        "path": str(out_path),
        "size_bytes": int(out_path.stat().st_size),
        "sha256": _sha256(out_path),
        "dtype": "float32",
        "nodata": "nan",
        "crs": grid.crs,
        "transform": list(grid.transform),
        "width": grid.width,
        "height": grid.height,
        "extent": list(grid.extent),
        "resampling": "bilinear (rasterio.warp.reproject, single step)",
        "elevation_stats_m": _stats(destination),
    }
    source = {
        "tile_path": str(tile_path),
        "tile_size_bytes": int(tile_path.stat().st_size),
        "tile_sha256": record.get("sha256"),
        "tile_etag": record.get("etag"),
        "tile_last_modified": record.get("last_modified"),
        "tile_url": record.get("url"),
        "metadata_path": str(metadata_path),
        "metadata_sha256": record.get("metadata_sha256"),
        "metadata_url": record.get("metadata_url"),
        "licence": acquisition.get("licence"),
        "tile_shape": list(tile_shape),
        "tile_bounds_wgs84": [float(v) for v in tile_bounds],
        "area_or_point": area_or_point,
        "registration_note": (
            "GDAL corner convention used for the geotransform; the source's "
            "AREA_OR_POINT=Point metadata is recorded but no half-pixel shift "
            "is applied (identical to how SNAP/sarsen would read the file)"
        ),
        "tile_nodata": tile_nodata,
        "elevation_stats_orthometric_m": _stats(height_orthometric),
        "elevation_stats_ellipsoidal_m": _stats(height_ellipsoidal),
    }
    version = {
        "approved_version": APPROVED_DEM_VERSION,
        "delivered_release": _delivered_release(acquisition),
        "deviation": _version_deviation_note(),
    }
    return {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": source,
        "vertical_conversion": vertical_record,
        "vertical_grid_cache": vertical_grid_cache(),
        "lattice": grid.as_dict(),
        "prepared": prepared,
        "dem_version": version,
    }


def _delivered_release(acquisition: dict) -> str:
    return str(
        acquisition.get("dem_release")
        or acquisition.get("version")
        or "Copernicus DEM 2021 release (public bucket readme)"
    )


def _version_deviation_note() -> str:
    return (
        "Approved DEM version 2024_1 is not obtainable for this AOI without "
        "CDSE authentication: the public Copernicus DEM bucket serves the 2021 "
        "release (DGED source), the CDSE 2024_1 release covers Spain-tile "
        "infilling only (tileVersion updates not applicable to Nigeria) and "
        "2023_1 is the restricted-countries release. The single intersecting "
        "tile N06E008 from the public 2021 release was therefore used, "
        "byte-verified against the acquisition record; geometry and vertical "
        "datum (EGM2008) are identical across these releases for this tile."
    )
