"""Task 38 local processing: OBU independent context, support diagnostics and outputs.

Run from the repository root (system Python with rasterio/shapely/pyproj;
geopandas/pyogrio and matplotlib are expected in ``PYTHONPATH``):

    python -m pilot.processing.task38_products --write

The run:

1. verifies the Task 38 source manifest and the frozen Task 20-37 inputs;
2. clips/aligns independent public layers (HydroATLAS, GDW, GLWD v2, ESA
   WorldCover context) to the frozen 437 x 575 EPSG:6933 OBU lattice;
3. recomputes the Task 37 observed-window water states and adds a support /
   near-threshold ambiguity diagnostic, keeping both strictly separate from
   any six-class classification;
4. appends independent-context screening fields to the 150 frozen Task 37
   reference candidates without altering any original field or creating a
   label;
5. writes tracked tables, GeoTIFFs, a multi-layer GeoPackage, a national
   reuse configuration, maps and provenance.

No classifier is fitted and no reference label is created.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import zipfile
import zlib
from collections import Counter
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from pilot.acquisition import task38_sources as acq
from pilot.classification import observed_water, reference_frame
from pilot.processing import task37_products as t37
from pilot.processing import task38_core as core
from pilot.processing.task38_core import (
    AOI_BOUNDS_WGS84,
    CELL_ID,
    GRID_BOUNDS,
    GRID_CRS,
    GRID_HEIGHT,
    GRID_PIXELS,
    GRID_PIXEL_AREA_M2,
    GRID_RESOLUTION_M,
    GRID_TRANSFORM,
    GRID_WIDTH,
    MAP_MANIFEST_REL,
    SCHEMA,
    TARGET_NAMES,
)

# ---------------------------------------------------------------------------
# Paths and constants
# ---------------------------------------------------------------------------

SOURCE_DIR_REL = acq.SOURCE_DIR_REL
EXTRACTED_DIR_REL = "data/raw/task38/extracted"
SOURCE_MANIFEST_REL = acq.SOURCE_MANIFEST_REL
TRACKED_SOURCE_MANIFEST_REL = acq.TRACKED_MANIFEST_REL
CANDIDATES_IN_REL = t37.CANDIDATE_CSV_REL
CANDIDATES_OUT_REL = "docs/datasets/task38_PILOT-OBU-2018-WET_candidate_evidence_enriched.csv"
PROVENANCE_REL = "docs/datasets/task38_PILOT-OBU-2018-TASK38_processing.json"
NATIONAL_CONFIG_REL = "pilot/acquisition/task38_national_config.json"

OUT_TABLE_DIR_REL = "outputs/tables/PILOT-OBU-2018-TASK38"
OUT_GPKG_DIR_REL = "outputs/geopackage/PILOT-OBU-2018-TASK38"
OUT_TIF_DIR_REL = "outputs/geotiffs/PILOT-OBU-2018-TASK38"
GPKG_REL = f"{OUT_GPKG_DIR_REL}/PILOT-OBU-2018-TASK38_context.gpkg"
OUTPUT_MANIFEST_REL = f"{OUT_TABLE_DIR_REL}/task38_outputs_manifest.json"

DRY_VV_REL = "data/processed/PILOT-OBU-2018-DRY/S1_gamma0_composite_db.tif"
WET_VV_REL = "data/processed/PILOT-OBU-2018-WET/S1_gamma0_composite_db.tif"
AOI_GEOJSON_REL = "outputs/maps/PILOT-OBU-2018-DRY/PILOT-OBU-2018-DRY_aoi_boundary.geojson"
DRY_MANIFEST_REL = "docs/datasets/task22_PILOT-OBU-2018-DRY_stack.json"
WET_MANIFEST_REL = "docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json"

GLWD_EXTRACT_REL = f"{EXTRACTED_DIR_REL}/GLWD_v2_0_combined_classes_tif"
GLWD_RASTER_DIR_REL = f"{GLWD_EXTRACT_REL}/GLWD_v2_0_combined_classes"
GLWD_LEGEND_REL = f"{GLWD_EXTRACT_REL}/GLWD_Legend_v2_0.csv"
GDW_GDB_REL = f"{EXTRACTED_DIR_REL}/GDW_v1_0_gdb/GDW_v1_0.gdb"

TIF_OBSERVED_STATE = f"{OUT_TIF_DIR_REL}/observed_water_state_20m.tif"
TIF_OBSERVED_SUPPORT = f"{OUT_TIF_DIR_REL}/observed_water_support_20m.tif"
TIF_OBSERVED_MARGIN = f"{OUT_TIF_DIR_REL}/observed_water_margin_db_20m.tif"
TIF_GLWD_CLASS = f"{OUT_TIF_DIR_REL}/glwd_v2_main_class_20m.tif"
TIF_GLWD_AREA = f"{OUT_TIF_DIR_REL}/glwd_v2_area_pct_20m.tif"
TIF_RIVER_DIST = f"{OUT_TIF_DIR_REL}/riveratlas_distance_20m.tif"
TIF_RIVER_MASK = f"{OUT_TIF_DIR_REL}/riveratlas_reach_mask_20m.tif"
TIF_WORLDCOVER = f"{OUT_TIF_DIR_REL}/worldcover_2021_mode_20m.tif"

# Task 37 files at 70758b3. Their own manifests pin the remaining four products.
PINNED_AUDITS = {
    t37.WATER_PROVENANCE_REL: "16f7b0e1443b91ba82d4612f636cbff50f8e9323eebfd45f52c8a26173919592",
    t37.FRAME_PROVENANCE_REL: "5a9c12c0d3be9a7265251a427a2559a90fedefd31c82b452f2e25eec747d994e",
    t37.OPTICAL_PROVENANCE_REL: "4fa5cbac4d9a176d69d1cb0c32e67bd267843e19490f917f80e632645912e5c2",
    AOI_GEOJSON_REL: "6fa9a42e40426c2c06baeca5ccf7345db6a6e543fd53d23f697e3dae738567a9",
}

CANDIDATE_T38_FIELDS: tuple[str, ...] = (
    "t38_review_id",
    "t38_longitude",
    "t38_latitude",
    "t38_adm1_state",
    "t38_basin_hybas_id",
    "t38_river_nearest_dist_m",
    "t38_river_nearest_utm32n_m",
    "t38_river_within_20m",
    "t38_river_within_50m",
    "t38_river_within_100m",
    "t38_river_nearest_hyriv_id",
    "t38_river_nearest_ord_stra",
    "t38_river_nearest_dis_av_cms",
    "t38_river_nearest_length_km",
    "t38_river_nearest_catch_skm",
    "t38_lake_nearest_dist_m",
    "t38_lake_nearest_id",
    "t38_lake_nearest_name",
    "t38_lake_nearest_type",
    "t38_lake_intersects_aoi",
    "t38_gdw_barrier_nearest_dist_m",
    "t38_gdw_barrier_nearest_id",
    "t38_gdw_barrier_nearest_name",
    "t38_gdw_reservoir_nearest_dist_m",
    "t38_gdw_reservoir_nearest_id",
    "t38_ind_gdw_reservoir_intersect",
    "t38_gdw_impoundment_intersects_aoi",
    "t38_glwd_main_class",
    "t38_glwd_main_class_name",
    "t38_glwd_main_class_50pct",
    "t38_glwd_area_pct",
    "t38_glwd_group",
    "t38_worldcover_2021_class",
    "t38_worldcover_2021_name",
    "t38_worldcover_context_only",
    "t38_obs_dry_vv_db",
    "t38_obs_wet_vv_db",
    "t38_obs_dry_margin_db",
    "t38_obs_wet_margin_db",
    "t38_observed_state_code",
    "t38_observed_state_name",
    "t38_observed_support_code",
    "t38_observed_support_name",
    "t38_ind_riveratlas_within_50m",
    "t38_ind_glwd_riverine",
    "t38_ind_glwd_open_water",
    "t38_ind_glwd_woody_wetland",
    "t38_ind_glwd_herbaceous_wetland",
    "t38_ind_glwd_rice_paddy",
    "t38_ind_lakeatlas_intersect",
    "t38_ind_gdw_within_100m",
    "t38_any_independent_context_flag",
    "t38_context_excluding_rice",
    "t38_ind_target_context_support",
    "t38_ind_target_support_components",
    "t38_screening_outcome",
    "t38_verified_label",
    "t38_evidence_gap",
    "t38_assessment_note",
)


# ---------------------------------------------------------------------------
# Small I/O helpers
# ---------------------------------------------------------------------------


def _write_csv(path: str | Path, rows: Sequence[Mapping[str, Any]], fieldnames: Sequence[str]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: ("" if row.get(key) is None else row.get(key)) for key in fieldnames})


def _fmt(value: Any, digits: int) -> str:
    if value is None:
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if not math.isfinite(number):
        return ""
    return f"{number:.{digits}f}"


def _int_string(value: Any) -> str:
    if value is None:
        return ""
    try:
        if isinstance(value, float) and not math.isfinite(value):
            return ""
        return str(int(round(float(value))))
    except (TypeError, ValueError):
        return str(value)


def _percent(count: int, total: int) -> float:
    return float(100.0 * count / total) if total else 0.0


def _area_km2(pixels: int) -> float:
    return float(pixels * GRID_PIXEL_AREA_M2 / 1_000_000.0)


def _ensure_extracted(root: Path) -> None:
    """Reuse the cache only if its members agree with the verified archives."""
    for key in ("glwd_v2_combined_classes_tif", "gdw_v1_gdb"):
        path = root / SOURCE_DIR_REL / acq.SOURCES[key]["filename"]
        target = root / EXTRACTED_DIR_REL / path.stem
        with zipfile.ZipFile(path) as archive:
            for member in archive.infolist():
                if member.is_dir():
                    continue
                cached = target / member.filename
                if not cached.exists():
                    archive.extract(member, target)
                crc = 0
                with cached.open("rb") as handle:
                    for chunk in iter(lambda: handle.read(1 << 20), b""):
                        crc = zlib.crc32(chunk, crc)
                if member.file_size != cached.stat().st_size or member.CRC != crc:
                    raise ValueError(f"Extracted file differs from archive: {member.filename}")
    with (root / GLWD_LEGEND_REL).open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if core.glwd_name(int(row["GLWD_ID"])) != row["Class_name"]:
                raise ValueError(f"Unexpected GLWD legend: {row}")


def snapshot_obu_inputs(root: Path) -> dict[str, dict[str, Any]]:
    snapshot = t37.snapshot_inputs(root)
    expected = dict(PINNED_AUDITS)
    for rel in (t37.WATER_PROVENANCE_REL, t37.OPTICAL_PROVENANCE_REL, t37.FRAME_PROVENANCE_REL):
        audit = json.loads((root / rel).read_text(encoding="utf-8"))
        for product in audit["outputs"].values():
            expected[product["path"]] = product["sha256"]
    for rel, digest in expected.items():
        record = core.file_record(root / rel, root)
        if record["sha256"] != digest:
            raise ValueError(f"Frozen audit or product changed: {rel}")
        snapshot[Path(rel).name] = {**record, "baseline_pinned": True}
    return snapshot


def _write_geotiff(
    path: Path,
    *,
    arrays: Sequence[np.ndarray],
    dtype: str,
    nodata: float | int | None,
    descriptions: Sequence[str],
    tags: Mapping[str, str] | None = None,
) -> None:
    import rasterio
    from rasterio.transform import Affine

    path.parent.mkdir(parents=True, exist_ok=True)
    profile = {
        "driver": "GTiff",
        "width": GRID_WIDTH,
        "height": GRID_HEIGHT,
        "count": len(arrays),
        "dtype": dtype,
        "crs": GRID_CRS,
        "transform": Affine(*GRID_TRANSFORM),
        "nodata": nodata,
        "compress": "deflate",
        "tiled": True,
        "blockxsize": 256,
        "blockysize": 256,
    }
    temporary = path.with_name(path.name + ".tmp.tif")
    if temporary.exists():
        temporary.unlink()
    try:
        with rasterio.open(temporary, "w", **profile) as dst:
            for index, array in enumerate(arrays, start=1):
                if array.shape != (GRID_HEIGHT, GRID_WIDTH):
                    raise ValueError(f"Wrong array shape for {path}: {array.shape}")
                dst.write(np.asarray(array, dtype=dtype), index)
            dst.descriptions = tuple(descriptions)
            if tags:
                dst.update_tags(**dict(tags))
        temporary.replace(path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _read_vv(path: Path) -> np.ndarray:
    import rasterio

    with rasterio.open(path) as ds:
        if (ds.width, ds.height) != (GRID_WIDTH, GRID_HEIGHT):
            raise ValueError(f"Unexpected grid for {path}: {ds.width}x{ds.height}")
        if tuple(ds.descriptions) != ("VV", "VH"):
            raise ValueError(f"Unexpected bands for {path}: {ds.descriptions}")
        if str(ds.crs) != GRID_CRS or tuple(float(v) for v in ds.transform[:6]) != GRID_TRANSFORM:
            raise ValueError(f"Unexpected CRS/transform for {path}")
        return ds.read(1, masked=True).astype(np.float64).filled(np.nan)


# ---------------------------------------------------------------------------
# Raster context: GLWD v2, ESA WorldCover, RiverATLAS distance
# ---------------------------------------------------------------------------


def _glwd_grid(root: Path) -> dict[str, np.ndarray]:
    import rasterio
    from rasterio.transform import Affine
    from rasterio.warp import Resampling, reproject
    from rasterio.windows import from_bounds

    base = root / GLWD_RASTER_DIR_REL
    pad = 0.02
    result: dict[str, np.ndarray] = {}
    specs = (
        ("main_class", "GLWD_v2_0_main_class.tif", "nearest", np.uint8, 255),
        ("main_class_50pct", "GLWD_v2_0_main_class_50pct.tif", "nearest", np.uint8, 255),
        ("area_pct", "GLWD_v2_0_area_pct.tif", "average", np.float32, np.nan),
    )
    for key, filename, resampling, dtype, fill in specs:
        with rasterio.open(base / filename) as src:
            window = from_bounds(
                AOI_BOUNDS_WGS84[0] - pad,
                AOI_BOUNDS_WGS84[1] - pad,
                AOI_BOUNDS_WGS84[2] + pad,
                AOI_BOUNDS_WGS84[3] + pad,
                src.transform,
            ).round_offsets().round_lengths()
            source = src.read(1, window=window)
            destination = np.full((GRID_HEIGHT, GRID_WIDTH), fill, dtype=dtype)
            reproject(
                source=source,
                destination=destination,
                src_transform=src.window_transform(window),
                src_crs=src.crs,
                dst_transform=Affine(*GRID_TRANSFORM),
                dst_crs=GRID_CRS,
                resampling=getattr(Resampling, resampling),
                src_nodata=src.nodata,
                dst_nodata=(255 if dtype == np.uint8 else np.nan),
            )
            result[key] = destination
    return result


def _glwd_national_counts(root: Path, adm0: Any) -> dict[int, int]:
    """Coverage audit of the source's native grid, with holes/sea outside ADM0 removed."""
    import rasterio
    from rasterio.mask import raster_geometry_mask

    path = root / GLWD_RASTER_DIR_REL / "GLWD_v2_0_main_class.tif"
    with rasterio.open(path) as src:
        outside, _, window = raster_geometry_mask(src, adm0.to_crs(src.crs).geometry, crop=True)
        array = src.read(1, window=window)[~outside]  # retain 255 if there are unmapped cells
    values, counts = np.unique(array, return_counts=True)
    return {int(v): int(c) for v, c in zip(values, counts)}


def _worldcover_grid(root: Path) -> np.ndarray:
    import rasterio
    from rasterio.transform import Affine
    from rasterio.warp import Resampling, reproject
    from rasterio.windows import from_bounds

    path = root / SOURCE_DIR_REL / acq.SOURCES["worldcover_2021_n06e006"]["filename"]
    pad = 0.01
    with rasterio.open(path) as src:
        window = from_bounds(
            AOI_BOUNDS_WGS84[0] - pad,
            AOI_BOUNDS_WGS84[1] - pad,
            AOI_BOUNDS_WGS84[2] + pad,
            AOI_BOUNDS_WGS84[3] + pad,
            src.transform,
        ).round_offsets().round_lengths()
        source = src.read(1, window=window)
        destination = np.zeros((GRID_HEIGHT, GRID_WIDTH), dtype=np.uint8)
        reproject(
            source=source,
            destination=destination,
            src_transform=src.window_transform(window),
            src_crs=src.crs,
            dst_transform=Affine(*GRID_TRANSFORM),
            dst_crs=GRID_CRS,
            resampling=Resampling.mode,
            src_nodata=0,
            dst_nodata=0,
        )
    return destination


def _river_distance_grid(river_lines_6933: Any) -> tuple[np.ndarray, np.ndarray]:
    """Line-touch mask plus exact centre-to-line grid distances (including off-grid reaches)."""
    import rasterio.features
    import shapely
    from rasterio.transform import Affine

    transform = Affine(*GRID_TRANSFORM)
    geoms = river_lines_6933.geometry.to_numpy()
    mask = rasterio.features.rasterize(
        ((g, 1) for g in geoms),
        out_shape=(GRID_HEIGHT, GRID_WIDTH),
        transform=transform,
        fill=0,
        all_touched=True,
        dtype=np.uint8,
    )
    rows, cols = np.indices(mask.shape)
    x, y = transform * (cols.ravel() + 0.5, rows.ravel() + 0.5)
    centres = shapely.points(x, y)
    indices = shapely.STRtree(geoms).nearest(centres)
    distances = shapely.distance(centres, geoms[indices]).reshape(mask.shape)
    return mask, distances.astype(np.float32)


# ---------------------------------------------------------------------------
# Data acquisition from verified local sources into frozen-grid arrays/vectors
# ---------------------------------------------------------------------------


def collect_data(root: Path, source_manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Load verified sources and derive OBU context arrays, layers and enrichment."""
    import geopandas as gpd
    import pandas as pd
    import rasterio
    from shapely.geometry import Point, box, shape

    root = Path(root)
    _ensure_extracted(root)

    # ---- frozen S1 arrays and observed-water diagnostics -----------------
    dry_vv = _read_vv(root / DRY_VV_REL)
    wet_vv = _read_vv(root / WET_VV_REL)
    observed = observed_water.observed_window_states(dry_vv, wet_vv)
    baseline = json.loads((root / t37.WATER_PROVENANCE_REL).read_text(encoding="utf-8"))
    with rasterio.open(root / t37.OBSERVED_STATE_REL) as src:
        mismatches = int(np.count_nonzero(observed.state_code != src.read(1)))
    if mismatches or any(baseline["counts"][k] != v for k, v in observed.counts.items()):
        raise RuntimeError(f"Task 37 observed-water baseline changed ({mismatches} pixel mismatches)")
    support = core.observed_support_states(dry_vv, wet_vv)
    sensitivity = observed_water.threshold_sensitivity(dry_vv, wet_vv)
    near_threshold = observed_water.near_threshold_summary(dry_vv, wet_vv)
    if sensitivity != baseline["threshold_sensitivity"] or near_threshold != baseline["near_threshold_counts"]:
        raise RuntimeError("Task 37 threshold sensitivity or near-threshold counts changed")

    # ---- administrative and reference geometry ---------------------------
    aoi_json = json.loads((root / AOI_GEOJSON_REL).read_text(encoding="utf-8"))
    aoi_wgs = shape(aoi_json["features"][0]["geometry"])
    if not aoi_wgs.equals(box(*AOI_BOUNDS_WGS84)):
        raise ValueError("Unexpected OBU boundary")
    aoi_6933 = gpd.GeoSeries([aoi_wgs], crs="EPSG:4326").to_crs(GRID_CRS).iloc[0]
    adm0 = gpd.read_file(root / SOURCE_DIR_REL / acq.SOURCES["nigeria_adm0"]["filename"])
    adm1 = gpd.read_file(root / SOURCE_DIR_REL / acq.SOURCES["nigeria_adm1"]["filename"])
    adm0_6933 = adm0.to_crs(GRID_CRS)
    adm1_6933 = adm1.to_crs(GRID_CRS)
    if not adm0_6933.geometry.union_all().covers(aoi_6933):
        raise ValueError("OBU AOI falls outside the Nigeria boundary")
    adm1_intersect = adm1_6933[adm1_6933.intersects(aoi_6933)].copy()
    adm1_intersect["overlap_km2"] = adm1_intersect.geometry.intersection(aoi_6933).area / 1e6
    adm0_bounds_wgs = tuple(float(v) for v in adm0.total_bounds)
    nigeria_area_km2 = float(adm0_6933.area.sum() / 1e6)

    # ---- HydroATLAS LakeATLAS -------------------------------------------
    lake_cols = [
        "Hylak_id", "Lake_name", "Lake_type", "Grand_id", "Lake_area",
        "Vol_total", "Vol_res", "Depth_avg", "Dis_avg", "Poly_src",
    ]
    lakes = gpd.read_file(
        root / SOURCE_DIR_REL / acq.SOURCES["hydroatlas_nga_lakeatlas"]["filename"],
        layer="LakeATLAS_v10_pol",
        columns=lake_cols,
    ).to_crs(GRID_CRS)
    lakes["lake_intersects_aoi"] = lakes.intersects(aoi_6933)
    lake_obu = lakes[lakes["lake_intersects_aoi"]].copy()
    lake_dist_aoi = lakes.geometry.distance(aoi_6933)
    lake_nearest_idx = lake_dist_aoi.idxmin()
    lake_nearest = lakes.loc[[lake_nearest_idx]].copy()
    lake_nearest["dist_to_aoi_m"] = float(lake_dist_aoi.loc[lake_nearest_idx])
    lake_nearest["dist_to_aoi_centroid_m"] = float(
        lakes.loc[lake_nearest_idx, "geometry"].distance(aoi_6933.centroid)
    )
    reservoir_ids = set(
        lakes.loc[(lakes["Grand_id"].fillna(0) > 0) | lakes["Lake_type"].isin([2, 3]), "Hylak_id"].tolist()
    )

    # ---- HydroATLAS RiverATLAS ------------------------------------------
    aoi_buffer_wgs = aoi_wgs.buffer(0.3)
    river_cols = [
        "HYRIV_ID", "NEXT_DOWN", "MAIN_RIV", "LENGTH_KM", "DIST_DN_KM",
        "DIST_UP_KM", "CATCH_SKM", "DIS_AV_CMS", "ORD_STRA", "ORD_CLAS",
        "ORD_FLOW",
    ]
    river_near = gpd.read_file(
        root / SOURCE_DIR_REL / acq.SOURCES["hydroatlas_nga_riveratlas"]["filename"],
        layer="RiverATLAS_v10",
        bbox=tuple(aoi_buffer_wgs.bounds),
        columns=river_cols,
    ).to_crs(GRID_CRS)
    river_obu = river_near[river_near.intersects(aoi_6933)].copy()
    river_obu["len_in_aoi_m"] = river_obu.geometry.intersection(aoi_6933).length
    river_obu["geometry"] = river_obu.geometry.intersection(aoi_6933)
    river_mask, river_distance = _river_distance_grid(river_near)

    # ---- HydroATLAS BasinATLAS lev12 ------------------------------------
    basin_cols = [
        "HYBAS_ID", "NEXT_DOWN", "MAIN_BAS", "SUB_AREA", "UP_AREA", "ENDO",
        "COAST", "ORDER_",
    ]
    basins_near = gpd.read_file(
        root / SOURCE_DIR_REL / acq.SOURCES["hydroatlas_nga_basinatlas"]["filename"],
        layer="BasinATLAS_v10_lev12",
        bbox=tuple(aoi_wgs.buffer(0.25).bounds),
        columns=basin_cols,
    ).to_crs(GRID_CRS)
    basins_obu = basins_near[basins_near.intersects(aoi_6933)].copy()
    basins_obu["overlap_km2"] = basins_obu.geometry.intersection(aoi_6933).area / 1e6
    basins_obu["geometry"] = basins_obu.geometry.intersection(aoi_6933)
    for col in ("HYBAS_ID", "NEXT_DOWN", "MAIN_BAS"):
        basins_obu[col] = pd.to_numeric(basins_obu[col], errors="coerce").astype("Int64")

    # ---- Global Dam Watch -----------------------------------------------
    gdb_path = root / GDW_GDB_REL
    gdw_cols = [
        "GDW_ID", "DAM_NAME", "RES_NAME", "COUNTRY", "YEAR_DAM", "DAM_TYPE",
        "AREA_SKM", "CAP_MCM", "HYRIV_ID",
    ]
    gdw_bounds = tuple(aoi_wgs.buffer(2.0).bounds)
    barriers = gpd.read_file(
        gdb_path, layer="GDW_barriers_v1_0", bbox=gdw_bounds, columns=gdw_cols
    ).to_crs(GRID_CRS)
    barriers["intersects_aoi"] = barriers.intersects(aoi_6933)
    barriers_obu = barriers[barriers["intersects_aoi"]].copy()
    barrier_dist = barriers.geometry.distance(aoi_6933)
    barrier_nearest_idx = barrier_dist.idxmin()
    barrier_nearest = barriers.loc[[barrier_nearest_idx]].copy()
    barrier_nearest["dist_to_aoi_m"] = float(barrier_dist.loc[barrier_nearest_idx])
    barrier_nearest["dist_to_aoi_centroid_m"] = float(
        barriers.loc[barrier_nearest_idx, "geometry"].distance(aoi_6933.centroid)
    )
    reservoirs_near = gpd.read_file(
        gdb_path,
        layer="GDW_reservoirs_v1_0",
        bbox=gdw_bounds,
        columns=gdw_cols + ["POLY_SRC"],
    ).to_crs(GRID_CRS)
    reservoirs_obu = reservoirs_near[reservoirs_near.intersects(aoi_6933)].copy()
    reservoir_dist = reservoirs_near.geometry.distance(aoi_6933)
    reservoir_nearest_idx = reservoir_dist.idxmin()
    reservoir_nearest = reservoirs_near.loc[[reservoir_nearest_idx]].copy()
    reservoir_nearest["dist_to_aoi_m"] = float(reservoir_dist.loc[reservoir_nearest_idx])
    reservoir_nearest["dist_to_aoi_centroid_m"] = float(reservoir_nearest.geometry.iloc[0].distance(aoi_6933.centroid))
    # EPSG:6933 preserves areas but distorts distances. Preserve lattice-based
    # screening and quantify sensitivity using the local UTM zone as well.
    aoi_local = gpd.GeoSeries([aoi_wgs], crs=4326).to_crs(core.LOCAL_DISTANCE_CRS).iloc[0]
    river_obu["len_in_aoi_utm32n_m"] = river_obu.to_crs(core.LOCAL_DISTANCE_CRS).length
    for nearest in (lake_nearest, barrier_nearest, reservoir_nearest):
        nearest["dist_to_aoi_utm32n_m"] = nearest.to_crs(core.LOCAL_DISTANCE_CRS).distance(aoi_local)
    gdw_national_counts: dict[str, int] = {}
    for layer, key in (("GDW_barriers_v1_0", "barriers"), ("GDW_reservoirs_v1_0", "reservoirs")):
        table = gpd.read_file(gdb_path, layer=layer, columns=["GDW_ID", "COUNTRY"], ignore_geometry=True)
        gdw_national_counts[key] = int(
            table["COUNTRY"].astype(str).str.contains("Nigeria", case=False, na=False).sum()
        )
        gdw_national_counts[f"{key}_global_total"] = int(len(table))

    # ---- GLWD v2 and ESA WorldCover rasters -----------------------------
    glwd = _glwd_grid(root)
    glwd_national = _glwd_national_counts(root, adm0)
    worldcover = _worldcover_grid(root)

    # ---- national WorldCover tile requirement ---------------------------
    required_tiles: list[dict[str, Any]] = []
    lon_start = int(math.floor(adm0_bounds_wgs[0] / 3.0) * 3)
    lon_end = int(math.floor(adm0_bounds_wgs[2] / 3.0) * 3)
    lat_start = int(math.floor(adm0_bounds_wgs[1] / 3.0) * 3)
    lat_end = int(math.floor(adm0_bounds_wgs[3] / 3.0) * 3)
    nigeria_geom = adm0.geometry.union_all()
    for lat in range(lat_start, lat_end + 1, 3):
        for lon in range(lon_start, lon_end + 1, 3):
            tile = f"N{lat:02d}E{lon:03d}"
            if nigeria_geom.intersection(box(lon, lat, lon + 3, lat + 3)).area == 0:
                continue
            filename = f"ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"
            required_tiles.append(
                {
                    "tile": tile,
                    "bounds_wgs84": [lon, lat, lon + 3, lat + 3],
                    "filename": filename,
                    "url": (
                        "https://esa-worldcover.s3.eu-central-1.amazonaws.com/"
                        f"v200/2021/map/{filename}"
                    ),
                    "acquired_for_task38": filename == acq.SOURCES["worldcover_2021_n06e006"]["filename"],
                }
            )

    # ---- Task 37 candidates and independent-context screening -----------
    with (root / CANDIDATES_IN_REL).open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        original_fields = list(reader.fieldnames or [])
        original_rows = list(reader)
    reference_frame.validate_candidate_rows(original_rows)
    strata = Counter(int(row["candidate_target_class"]) for row in original_rows)
    if len(original_fields) != 42 or strata != {t: 25 for t in TARGET_NAMES}:
        raise RuntimeError("Task 37 candidate register shape or stratum counts changed")
    candidate_points = [
        Point(float(row["x"]), float(row["y"])) for row in original_rows
    ]
    candidates_gdf = gpd.GeoDataFrame(
        {"sample_id": [row["sample_id"] for row in original_rows]},
        geometry=candidate_points,
        crs=GRID_CRS,
    )
    lonlat = candidates_gdf.to_crs(4326).geometry.tolist()
    # Randomised hand-off IDs keep target and provisional split out of the
    # interpreter's worksheet. Retain the crosswalk here for later intake.
    review_ids = [f"OBU-{n:03d}" for n in range(1, len(candidate_points) + 1)]
    random.Random(reference_frame.FRAME_SEED).shuffle(review_ids)

    # Administrative state (a point on a shared boundary records both names).
    state_join = gpd.sjoin(
        candidates_gdf,
        adm1_6933[["shapeName", "geometry"]],
        how="left",
        predicate="intersects",
    )
    state_map: dict[str, str] = {}
    for sample_id, group in state_join.groupby("sample_id"):
        names = sorted({str(v) for v in group["shapeName"].dropna().tolist()})
        state_map[str(sample_id)] = "+".join(names)

    river_join = gpd.sjoin_nearest(
        candidates_gdf,
        river_near[["HYRIV_ID", "ORD_STRA", "DIS_AV_CMS", "LENGTH_KM", "CATCH_SKM", "geometry"]],
        how="left",
        distance_col="dist_m",
    ).sort_values(["sample_id", "dist_m", "HYRIV_ID"])
    river_join = river_join.drop_duplicates("sample_id").set_index("sample_id")
    river_local = gpd.sjoin_nearest(
        candidates_gdf.to_crs(core.LOCAL_DISTANCE_CRS),
        river_near[["geometry"]].to_crs(core.LOCAL_DISTANCE_CRS),
        how="left", distance_col="dist_m",
    ).groupby("sample_id")["dist_m"].min()

    lake_join = gpd.sjoin_nearest(
        candidates_gdf,
        lakes[["Hylak_id", "Lake_name", "Lake_type", "geometry"]],
        how="left",
        distance_col="dist_m",
    ).sort_values(["sample_id", "dist_m", "Hylak_id"])
    lake_join = lake_join.drop_duplicates("sample_id").set_index("sample_id")

    barrier_join = gpd.sjoin_nearest(
        candidates_gdf,
        barriers[["GDW_ID", "DAM_NAME", "RES_NAME", "geometry"]],
        how="left",
        distance_col="dist_m",
    ).sort_values(["sample_id", "dist_m", "GDW_ID"])
    barrier_join = barrier_join.drop_duplicates("sample_id").set_index("sample_id")
    reservoir_join = gpd.sjoin_nearest(
        candidates_gdf, reservoirs_near[["GDW_ID", "geometry"]], how="left", distance_col="dist_m",
    ).sort_values(["sample_id", "dist_m", "GDW_ID"]).drop_duplicates("sample_id").set_index("sample_id")

    basin_join = gpd.sjoin(
        candidates_gdf,
        basins_obu[["HYBAS_ID", "geometry"]],
        how="left",
        predicate="intersects",
    ).sort_values(["sample_id", "HYBAS_ID"]).drop_duplicates("sample_id").set_index("sample_id")

    rows_idx = np.array([int(row["row"]) for row in original_rows], dtype=int)
    cols_idx = np.array([int(row["col"]) for row in original_rows], dtype=int)
    xs, ys = rasterio.transform.xy(rasterio.Affine(*GRID_TRANSFORM), rows_idx, cols_idx)
    if not (np.array_equal(xs, candidates_gdf.geometry.x) and np.array_equal(ys, candidates_gdf.geometry.y)):
        raise ValueError("Candidate map coordinates and frozen pixel centres disagree")
    if not np.allclose(river_distance[rows_idx, cols_idx], river_join.loc[candidates_gdf.sample_id, "dist_m"], atol=0.001):
        raise ValueError("Candidate reach distances disagree with the grid")

    enriched_rows: list[dict[str, Any]] = []
    for position, original in enumerate(original_rows):
        sample_id = original["sample_id"]
        r_idx = int(rows_idx[position])
        c_idx = int(cols_idx[position])
        river_row = river_join.loc[sample_id]
        lake_row = lake_join.loc[sample_id]
        barrier_row = barrier_join.loc[sample_id]
        reservoir_row = reservoir_join.loc[sample_id]
        basin_row = basin_join.loc[sample_id]
        river_dist = float(river_row["dist_m"])
        lake_dist = float(lake_row["dist_m"])
        barrier_dist_m = float(barrier_row["dist_m"])
        glwd_class = int(glwd["main_class"][r_idx, c_idx])
        glwd_class_50 = int(glwd["main_class_50pct"][r_idx, c_idx])
        glwd_area = float(glwd["area_pct"][r_idx, c_idx])
        wc_class = int(worldcover[r_idx, c_idx])
        dry_val = float(dry_vv[r_idx, c_idx])
        wet_val = float(wet_vv[r_idx, c_idx])
        obs_code = int(observed.state_code[r_idx, c_idx])
        sup_code = int(support.support_code[r_idx, c_idx])
        lake_id = int(lake_row["Hylak_id"])
        lake_hit = bool(lake_dist <= 1e-9)
        lake_reservoir_hit = bool(lake_hit and lake_id in reservoir_ids)
        gdw_hit = bool(barrier_dist_m <= 100.0)
        reservoir_hit = bool(reservoir_row["dist_m"] <= 1e-9)
        target_class = int(original["candidate_target_class"])
        components = core.target_context_components(
            target_class,
            river_within_50m=river_dist <= 50.0,
            river_within_100m=river_dist <= 100.0,
            glwd_class=glwd_class,
            lakeatlas_intersects=lake_hit,
            lakeatlas_reservoir_intersects=lake_reservoir_hit,
            gdw_within_100m=gdw_hit,
            gdw_reservoir_intersects=reservoir_hit,
        )
        riverine_flag = glwd_class in (core.RIVER_CLASSES | core.RIVERINE_FLOODPLAIN_CLASSES)
        open_water_flag = glwd_class in core.GLWD_GROUPS["open_water"]
        woody_flag = glwd_class in core.WOODY_WETLAND_CLASSES
        herbaceous_flag = glwd_class in core.HERBACEOUS_WETLAND_CLASSES
        rice_flag = glwd_class in core.RICE_PADDY_CLASSES
        nonrice_flag = any(
            (
                river_dist <= 100.0,
                riverine_flag,
                open_water_flag,
                woody_flag,
                herbaceous_flag,
                lake_hit,
                gdw_hit,
                reservoir_hit,
            )
        )
        extra = {
            "t38_review_id": review_ids[position],
            "t38_longitude": _fmt(lonlat[position].x, 7),
            "t38_latitude": _fmt(lonlat[position].y, 7),
            "t38_adm1_state": state_map.get(sample_id, ""),
            "t38_basin_hybas_id": _int_string(basin_row.get("HYBAS_ID")),
            "t38_river_nearest_dist_m": _fmt(river_dist, 3),
            "t38_river_nearest_utm32n_m": _fmt(river_local.loc[sample_id], 3),
            "t38_river_within_20m": int(river_dist <= 20.0),
            "t38_river_within_50m": int(river_dist <= 50.0),
            "t38_river_within_100m": int(river_dist <= 100.0),
            "t38_river_nearest_hyriv_id": _int_string(river_row.get("HYRIV_ID")),
            "t38_river_nearest_ord_stra": _fmt(river_row.get("ORD_STRA"), 0),
            "t38_river_nearest_dis_av_cms": _fmt(river_row.get("DIS_AV_CMS"), 2),
            "t38_river_nearest_length_km": _fmt(river_row.get("LENGTH_KM"), 2),
            "t38_river_nearest_catch_skm": _fmt(river_row.get("CATCH_SKM"), 2),
            "t38_lake_nearest_dist_m": _fmt(lake_dist, 2),
            "t38_lake_nearest_id": _int_string(lake_row.get("Hylak_id")),
            "t38_lake_nearest_name": str(lake_row.get("Lake_name") or ""),
            "t38_lake_nearest_type": _fmt(lake_row.get("Lake_type"), 0),
            "t38_lake_intersects_aoi": int(len(lake_obu) > 0),
            "t38_gdw_barrier_nearest_dist_m": _fmt(barrier_dist_m, 2),
            "t38_gdw_barrier_nearest_id": _int_string(barrier_row.get("GDW_ID")),
            "t38_gdw_barrier_nearest_name": str(
                barrier_row.get("DAM_NAME") or barrier_row.get("RES_NAME") or ""
            ),
            "t38_gdw_reservoir_nearest_dist_m": _fmt(reservoir_row["dist_m"], 2),
            "t38_gdw_reservoir_nearest_id": _int_string(reservoir_row["GDW_ID"]),
            "t38_ind_gdw_reservoir_intersect": int(reservoir_hit),
            "t38_gdw_impoundment_intersects_aoi": int(
                len(barriers_obu) > 0 or len(reservoirs_obu) > 0
            ),
            "t38_glwd_main_class": glwd_class,
            "t38_glwd_main_class_name": core.glwd_name(glwd_class),
            "t38_glwd_main_class_50pct": glwd_class_50,
            "t38_glwd_area_pct": _fmt(glwd_area, 1),
            "t38_glwd_group": core.glwd_group(glwd_class),
            "t38_worldcover_2021_class": wc_class,
            "t38_worldcover_2021_name": core.worldcover_name(wc_class),
            "t38_worldcover_context_only": 1,
            "t38_obs_dry_vv_db": _fmt(dry_val, 3),
            "t38_obs_wet_vv_db": _fmt(wet_val, 3),
            "t38_obs_dry_margin_db": _fmt(support.dry_margin_db[r_idx, c_idx], 3),
            "t38_obs_wet_margin_db": _fmt(support.wet_margin_db[r_idx, c_idx], 3),
            "t38_observed_state_code": obs_code,
            "t38_observed_state_name": core.OBSERVED_STATE_NAMES.get(obs_code, str(obs_code)),
            "t38_observed_support_code": sup_code,
            "t38_observed_support_name": core.SUPPORT_NAMES.get(sup_code, str(sup_code)),
            "t38_ind_riveratlas_within_50m": int(river_dist <= 50.0),
            "t38_ind_glwd_riverine": int(riverine_flag),
            "t38_ind_glwd_open_water": int(open_water_flag),
            "t38_ind_glwd_woody_wetland": int(woody_flag),
            "t38_ind_glwd_herbaceous_wetland": int(herbaceous_flag),
            "t38_ind_glwd_rice_paddy": int(rice_flag),
            "t38_ind_lakeatlas_intersect": int(lake_hit),
            "t38_ind_gdw_within_100m": int(gdw_hit),
            "t38_any_independent_context_flag": int(nonrice_flag or rice_flag),
            "t38_context_excluding_rice": int(nonrice_flag),
            "t38_ind_target_context_support": int(bool(components)),
            "t38_ind_target_support_components": ";".join(components),
            "t38_screening_outcome": core.screening_outcome(components),
            "t38_verified_label": 0,
            "t38_evidence_gap": core.EVIDENCE_GAPS[target_class],
            "t38_assessment_note": (
                "Static context for review only. No eligible dated interpretation. "
                "See task38_source_manifest.json for sources and terms."
            ),
        }
        merged = dict(original)
        merged.update(extra)
        enriched_rows.append(merged)

    return {
        "source_manifest": source_manifest,
        "dry_vv": dry_vv,
        "wet_vv": wet_vv,
        "observed": observed,
        "support": support,
        "sensitivity": sensitivity,
        "near_threshold": near_threshold,
        "task37_state_mismatches": mismatches,
        "observed_window_dates": baseline["rule"]["observed_window_dates"],
        "aoi_wgs": aoi_wgs,
        "aoi_6933": aoi_6933,
        "adm0": adm0,
        "adm1": adm1,
        "adm0_6933": adm0_6933,
        "adm1_intersect": adm1_intersect,
        "adm0_bounds_wgs": adm0_bounds_wgs,
        "nigeria_area_km2": nigeria_area_km2,
        "lakes": lakes,
        "lake_obu": lake_obu,
        "lake_nearest": lake_nearest,
        "river_near": river_near,
        "river_obu": river_obu,
        "river_mask": river_mask,
        "river_distance": river_distance,
        "basins_obu": basins_obu,
        "barriers": barriers,
        "barriers_obu": barriers_obu,
        "barrier_nearest": barrier_nearest,
        "reservoirs_near": reservoirs_near,
        "reservoirs_obu": reservoirs_obu,
        "reservoir_nearest": reservoir_nearest,
        "gdw_national_counts": gdw_national_counts,
        "glwd": glwd,
        "glwd_national": glwd_national,
        "worldcover": worldcover,
        "worldcover_required_tiles": required_tiles,
        "original_fields": original_fields,
        "original_rows": original_rows,
        "enriched_rows": enriched_rows,
        "candidates_gdf": gpd.GeoDataFrame(
            enriched_rows,
            geometry=candidate_points,
            crs=GRID_CRS,
        ),
    }


# ---------------------------------------------------------------------------
# Table row builders
# ---------------------------------------------------------------------------


def _layer_count(manifest: Mapping[str, Any], key: str, table: str) -> int | None:
    inspection = ((manifest.get("files") or {}).get(key) or {}).get("inspection") or {}
    for layer in inspection.get("layers") or []:
        if layer.get("table") == table or layer.get("name") == table:
            value = layer.get("feature_count")
            return int(value) if value is not None else None
    return None


def _observed_tables(state: Mapping[str, Any]) -> dict[str, tuple[list[dict[str, Any]], list[str]]]:
    observed = state["observed"]
    support = state["support"]
    c = observed.counts
    total = int(c["grid_pixels"])
    state_definitions = {
        0: "VV >= -17 dB in both observed windows",
        1: "VV < -17 dB in dry window only",
        2: "VV < -17 dB in wet window only",
        3: "VV < -17 dB in both observed windows",
        255: "non-finite VV in at least one window",
    }
    state_rows = []
    for code in (0, 1, 2, 3, 255):
        key = core.OBSERVED_STATE_NAMES[code]
        pixels = int(c[key])
        state_rows.append(
            {
                "state_code": code,
                "state_name": key,
                "pixels": pixels,
                "percent_aoi": f"{_percent(pixels, total):.4f}".rstrip("0").rstrip("."),
                "area_km2": _fmt(_area_km2(pixels), 4),
                "definition": state_definitions[code],
            }
        )
    net = int(c["wet_water_observed"]) - int(c["dry_water_observed"])
    metric_rows = [
        ("grid_pixels", total, "AOI grid pixels (437 x 575 at 20 m)"),
        ("valid_both_windows", int(c["valid_both_windows"]), "finite VV in both windows"),
        ("insufficient", int(c["insufficient"]), "non-finite VV in at least one window"),
        ("dry_water_observed", int(c["dry_water_observed"]), "dry VV < -17 dB"),
        ("wet_water_observed", int(c["wet_water_observed"]), "wet VV < -17 dB"),
        ("net_wet_minus_dry_pixels", net, "descriptive observed-window difference; not change attribution"),
        (
            "net_wet_minus_dry_percent_of_dry_water",
            float(100.0 * net / int(c["dry_water_observed"])),
            "relative difference; not accuracy or flood extent",
        ),
    ]
    metric_table = []
    for metric, value, note in metric_rows:
        pixels = int(value) if metric != "net_wet_minus_dry_percent_of_dry_water" else None
        metric_table.append(
            {
                "metric": metric,
                "value": (
                    f"{float(value):.2f}" if isinstance(value, float) else int(value)
                ),
                "percent_of_aoi": (
                    f"{_percent(pixels, total):.2f}" if pixels is not None else ""
                ),
                "notes": note,
            }
        )
    support_rows = []
    sc = support.counts
    for code in sorted(core.SUPPORT_NAMES):
        key = core.SUPPORT_NAMES[code]
        pixels = int(sc[key])
        support_rows.append(
            {
                "support_code": code,
                "support_name": key,
                "pixels": pixels,
                "percent_aoi": f"{_percent(pixels, total):.2f}",
                "area_km2": _fmt(_area_km2(pixels), 4),
                "description": core.SUPPORT_DESCRIPTIONS[code],
            }
        )
    crosstab_rows = []
    for obs_code in (0, 1, 2, 3, 255):
        row = support.crosstab.get(obs_code) or {}
        if not row:
            continue
        for sup_code in sorted(row):
            crosstab_rows.append(
                {
                    "observed_state_code": obs_code,
                    "observed_state_name": core.OBSERVED_STATE_NAMES[obs_code],
                    "support_code": sup_code,
                    "support_name": core.SUPPORT_NAMES[sup_code],
                    "pixels": int(row[sup_code]),
                    "percent_of_observed_state": f"{_percent(int(row[sup_code]), int(c[core.OBSERVED_STATE_NAMES[obs_code]])):.2f}",
                }
            )
    sensitivity_rows = []
    for row in state["sensitivity"]:
        item = dict(row)
        item["note"] = "threshold sensitivity of an unfitted rule; not accuracy"
        sensitivity_rows.append(item)
    near_rows = []
    for key, pixels in state["near_threshold"].items():
        window, rest = key.split("_within_", 1)
        width = rest.replace("db", "")
        near_rows.append(
            {
                "window": window,
                "within_db": width,
                "pixels": int(pixels),
                "percent_aoi": f"{_percent(int(pixels), total):.2f}",
                "note": "finite VV within +/- width of -17 dB",
            }
        )
    return {
        "observed_water_state_counts.csv": (
            state_rows,
            ["state_code", "state_name", "pixels", "percent_aoi", "area_km2", "definition"],
        ),
        "observed_water_summary_metrics.csv": (
            metric_table,
            ["metric", "value", "percent_of_aoi", "notes"],
        ),
        "observed_water_support_counts.csv": (
            support_rows,
            ["support_code", "support_name", "pixels", "percent_aoi", "area_km2", "description"],
        ),
        "observed_water_support_crosstab.csv": (
            crosstab_rows,
            [
                "observed_state_code", "observed_state_name", "support_code",
                "support_name", "pixels", "percent_of_observed_state",
            ],
        ),
        "observed_water_threshold_sensitivity.csv": (
            sensitivity_rows,
            list(sensitivity_rows[0].keys()),
        ),
        "observed_water_near_threshold.csv": (
            near_rows,
            ["window", "within_db", "pixels", "percent_aoi", "note"],
        ),
    }


def _class_table(
    array: np.ndarray,
    name_lookup: Any,
    *,
    extra_by_class: Mapping[int, Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    values, counts_array = np.unique(array, return_counts=True)
    rows: list[dict[str, Any]] = []
    for value, count in zip(values.tolist(), counts_array.tolist()):
        cid = int(value)
        row: dict[str, Any] = {
            "class_id": cid,
            "class_name": name_lookup(cid),
            "pixels": int(count),
            "percent_aoi": f"{_percent(int(count), GRID_PIXELS):.2f}",
            "area_ha": _fmt(int(count) * 0.04, 1),
        }
        if extra_by_class and cid in extra_by_class:
            row.update(extra_by_class[cid])
        rows.append(row)
    return rows


def _candidate_summaries(state: Mapping[str, Any]) -> dict[str, tuple[list[dict[str, Any]], list[str]]]:
    rows = state["enriched_rows"]
    by_target: list[dict[str, Any]] = []
    verified_rows: list[dict[str, Any]] = []
    for target in range(1, 7):
        subset = [r for r in rows if int(r["candidate_target_class"]) == target]
        supported = sum(1 for r in subset if int(r["t38_ind_target_context_support"]) == 1)
        verified = sum(int(r["t38_verified_label"]) for r in subset)
        if verified:
            raise ValueError("The static context screen cannot create a verified label")
        components: Counter[str] = Counter()
        glwd_groups: Counter[str] = Counter()
        observed_states: Counter[str] = Counter()
        for row in subset:
            for comp in str(row["t38_ind_target_support_components"]).split(";"):
                if comp:
                    components[comp] += 1
            glwd_groups[str(row["t38_glwd_group"])] += 1
            observed_states[str(row["t38_observed_state_name"])] += 1
        by_target.append(
            {
                "target_class": target,
                "target_name": TARGET_NAMES[target],
                "candidates": len(subset),
                "independent_context_match_for_review": supported,
                "no_independent_context_match": len(subset) - supported,
                "verified_labels": verified,
                "verified_train": 0,
                "verified_validation": 0,
                "minimum_train_required": core.TARGET_MINIMUM_TRAIN,
                "minimum_validation_required": core.TARGET_MINIMUM_VALIDATION,
                "reference_minimum_met": "no",
                "target_support_components": "; ".join(
                    f"{k}={v}" for k, v in sorted(components.items())
                ),
                "glwd_groups_present": "; ".join(
                    f"{k}={v}" for k, v in sorted(glwd_groups.items())
                ),
                "observed_states_present": "; ".join(
                    f"{k}={v}" for k, v in sorted(observed_states.items())
                ),
                "evidence_gap": core.EVIDENCE_GAPS[target],
                "next_evidence_required": subset[0]["required_independent_evidence"],
            }
        )
        verified_rows.append(
            {
                "target_class": target,
                "target_name": TARGET_NAMES[target],
                "candidates": len(subset),
                "verified_labels": verified,
                "verified_train": 0,
                "verified_validation": 0,
                "minimum_train_required": core.TARGET_MINIMUM_TRAIN,
                "minimum_validation_required": core.TARGET_MINIMUM_VALIDATION,
                "minimum_met": "no",
                "register_eligible": 0,
                "status": "not_met_zero_independently_verified_labels",
            }
        )

    indicator_specs = [
        ("t38_river_within_20m", "RiverATLAS reach within 20 m of candidate pixel centre"),
        ("t38_river_within_50m", "RiverATLAS reach within 50 m of candidate pixel centre"),
        ("t38_river_within_100m", "RiverATLAS reach within 100 m of candidate pixel centre"),
        ("t38_ind_glwd_riverine", "GLWD v2 main class is a river or riverine wetland class"),
        ("t38_ind_glwd_open_water", "GLWD v2 main class is standing open water (1,2,3,6)"),
        ("t38_ind_glwd_woody_wetland", "GLWD v2 main class is a woody wetland class"),
        ("t38_ind_glwd_herbaceous_wetland", "GLWD v2 main class is non-forested inland wetland context (herbaceous proxy; excludes rice)"),
        ("t38_ind_glwd_rice_paddy", "GLWD v2 main class is rice paddies (managed; not natural-wetland evidence)"),
        ("t38_ind_lakeatlas_intersect", "LakeATLAS polygon intersects the candidate point"),
        ("t38_ind_gdw_within_100m", "GDW barrier within 100 m of candidate pixel centre"),
        ("t38_ind_gdw_reservoir_intersect", "GDW reservoir polygon intersects candidate point"),
        ("t38_any_independent_context_flag", "Any public-layer context flag (including rice paddy context only)"),
        ("t38_context_excluding_rice", "River within 100 grid metres or non-rice GLWD / LakeATLAS / GDW context"),
        ("t38_ind_target_context_support", "Target-specific independent-context screening match for review"),
    ]
    indicator_rows: list[dict[str, Any]] = []
    for column, interpretation in indicator_specs:
        row: dict[str, Any] = {"indicator": column, "interpretation": interpretation}
        for target in range(1, 7):
            subset = [r for r in rows if int(r["candidate_target_class"]) == target]
            row[f"target_{target}"] = sum(int(r[column]) for r in subset)
        row["all_candidates"] = sum(int(row[f"target_{t}"]) for t in range(1, 7))
        indicator_rows.append(row)
    indicator_fields = ["indicator", "interpretation", "all_candidates"] + [
        f"target_{t}" for t in range(1, 7)
    ]

    summary_fields = list(by_target[0].keys())
    verified_fields = list(verified_rows[0].keys())
    review_fields = ["review_id", "longitude_wgs84", "latitude_wgs84", "source", "source_terms",
                     "capture_or_record_date", "evidence_reference", "interpreter", "interpretation_date_utc",
                     "interpretation", "confidence", "uncertainty", "inclusion_decision", "reason"]
    review_rows = [
        {"review_id": r["t38_review_id"], "longitude_wgs84": r["t38_longitude"],
         "latitude_wgs84": r["t38_latitude"]}
        for r in sorted(rows, key=lambda row: row["t38_review_id"])
    ]
    return {
        "candidate_evidence_summary.csv": (by_target, summary_fields),
        "candidate_indicator_counts.csv": (indicator_rows, indicator_fields),
        "verified_labels_summary.csv": (verified_rows, verified_fields),
        "blind_review_worksheet.csv": (review_rows, review_fields),
    }


def build_national_config(state: Mapping[str, Any]) -> dict[str, Any]:
    manifest = state["source_manifest"]
    tiles = state["worldcover_required_tiles"]
    missing_tiles = [t["tile"] for t in tiles if not t["acquired_for_task38"]]
    sources_block: list[dict[str, Any]] = []
    for key, spec in acq.SOURCES.items():
        acquired = (manifest.get("files") or {}).get(key) or {}
        national_ready = key != "worldcover_2021_n06e006" and not key.endswith("techdoc")
        if key == "worldcover_2021_n06e006":
            national_ready = False
            acquisition_status = "partial_tile_only"
            national_note = (
                f"Only tile N06E006 (covering the OBU AOI) is acquired; "
                f"{len(missing_tiles)} of {len(tiles)} Nigeria-required tiles remain to be fetched."
            )
        elif key in {"nigeria_adm0", "nigeria_adm1"}:
            acquisition_status = "acquired_national"
            national_note = "Nigeria national extent covered by the acquired file."
        elif key.startswith("hydroatlas_nga_"):
            acquisition_status = "acquired_national"
            national_note = "HDX hydroatlas-nga subset covers Nigeria nationally."
        elif key in {"gdw_v1_gdb", "glwd_v2_combined_classes_tif"}:
            acquisition_status = "acquired_global_full_file"
            national_note = "Global source acquired in full; clip to Nigeria ADM0 during national processing."
        else:
            acquisition_status = "acquired_documentation"
            national_note = "Documentation only."
        sources_block.append(
            {
                "key": key,
                "dataset": spec["dataset"],
                "publisher": spec["publisher"],
                "version": spec["version"],
                "licence": spec["licence"],
                "url": spec["url"],
                "downloaded_utc": acquired["downloaded_utc"],
                "filename": spec["filename"],
                "size_bytes": acquired.get("bytes"),
                "sha256": acquired.get("sha256"),
                "role": spec["role"],
                "coverage": spec["coverage"],
                "derived_from_sentinel": bool(spec["derived_from_sentinel"]),
                "acquisition_status": acquisition_status,
                "national_extent_ready_in_acquired_file": national_ready,
                "national_note": national_note,
            }
        )
    return {
        "schema_version": "task38_national_reuse_config_v1",
        "generated_utc": core.utc_now(),
        "status": "configuration_only_national_processing_not_run",
        "statement": (
            "Reusable national-scale acquisition and grid configuration derived from "
            "the Task 38 OBU pilot. No national classification, observed-water map or "
            "reference labelling was executed. National rollout requires separate approval."
        ),
        "national_domain": {
            "boundary_source": "geoBoundaries NGA ADM0 (CC BY 4.0; source GRID3)",
            "bounds_wgs84": [float(v) for v in state["adm0_bounds_wgs"]],
            "area_km2_epsg6933": round(float(state["nigeria_area_km2"]), 2),
            "adm1_count": int(len(state["adm1"])),
            "adm0_sha256": ((manifest.get("files") or {}).get("nigeria_adm0") or {}).get("sha256"),
            "adm1_sha256": ((manifest.get("files") or {}).get("nigeria_adm1") or {}).get("sha256"),
        },
        "grid_template": {
            "crs": GRID_CRS,
            "resolution_m": GRID_RESOLUTION_M,
            "pixel_area_m2": GRID_PIXEL_AREA_M2,
            "pilot_grid": {
                "width": GRID_WIDTH,
                "height": GRID_HEIGHT,
                "transform": list(GRID_TRANSFORM),
                "bounds": list(GRID_BOUNDS),
                "aoi_bounds_wgs84": list(AOI_BOUNDS_WGS84),
            },
            "national_tiling": {
                "scheme": "Proposed EPSG:6933 equal-area 100 km x 100 km tiles snapped to multiples of 100,000 m",
                "tile_size_m": 100000,
                "snap_origin_m": [0, 0],
                "aoi_buffer_m": 2000,
                "note": (
                    "Select tiles by positive ADM0 overlap. Calculate context with a halo, enlarge it if "
                    "the nearest distance exceeds the halo, then trim to the unique tile core and ADM0. "
                    "Use a local metric CRS to audit distance distortion in each region."
                ),
            },
            "resampling": {"glwd_main_class": "nearest", "glwd_area_pct": "average",
                           "worldcover": "mode", "river_mask": "all_touched"},
            "pilot_diagnostic": {"window_dates": state["observed_window_dates"],
                                 "vv_db_strictly_below": core.THRESHOLD_DB,
                                 "near_band_db_inclusive": core.NEAR_WINDOW_DB,
                                 "calibrated_for_national_use": False},
        },
        "sources": sources_block,
        "worldcover_2021_v200_tiles": {
            "product": "ESA WorldCover 10 m 2021 v200 (CC BY 4.0; Sentinel-1/2-derived context only)",
            "required_for_nigeria": tiles,
            "required_count": len(tiles),
            "acquired": [t["tile"] for t in tiles if t["acquired_for_task38"]],
            "missing": missing_tiles,
            "note": "WorldCover is land-cover context, never independent validation of Sentinel observations.",
        },
        "glwd_v2": {
            "national_window_bounds_wgs84": [float(v) for v in state["adm0_bounds_wgs"]],
            "window_note": "Native 15 arc-second cell centres inside ADM0; 0 dryland, 255 no data. Counts are not areas.",
            "main_class_pixel_counts": {
                str(k): int(v) for k, v in sorted(state["glwd_national"].items())
            },
            "national_extent_ready": True,
        },
        "gdw_v1": {
            "nigeria_country_attribute_counts": dict(state["gdw_national_counts"]),
            "note": "Counts use the GDW COUNTRY attribute containing 'Nigeria'; national spatial clip is deferred.",
        },
        "hydrosheds_national_subsets": {
            "lakeatlas_polygons": int(len(state["lakes"])),
            "riveratlas_reaches": _layer_count(manifest, "hydroatlas_nga_riveratlas", "RiverATLAS_v10"),
            "basinatlas_lev12_polygons": _layer_count(manifest, "hydroatlas_nga_basinatlas", "BasinATLAS_v10_lev12"),
            "note": "HDX hydroatlas-nga national subsets used in place of global HydroLAKES/HydroRIVERS downloads.",
        },
        "ramsar": {
            "status": "blocked_http_403_to_automated_requests",
            "attempts": list(acq.RAMSAR_ATTEMPTS),
            "substitute": "GLWD v2 static wetland composite used as independent wetland spatial context, with coarse-resolution caveat.",
        },
        "not_acquired": list(acq.NOT_ACQUIRED),
        "processing_readiness": {
            "independent_context_mapping": {
                "ready": True,
                "scope": "OBU processed; national configuration reusable after fetching missing WorldCover tiles for land-cover context only.",
            },
            "observed_window_water": {
                "pilot_status": "conditionally_ready",
                "national_ready": False,
                "national_run_executed": False,
                "scope": "Rule frozen for 2018 OBU; national use requires per-tile 2018 dry/wet S1 composites and separate approval.",
            },
            "six_class_ecosystem_classification": {
                "ready": False,
                "scope": "Not ready: 0 independently verified reference labels; origin/structure/canopy evidence unresolved; no classifier fit authorised.",
            },
            "national_classification_run": {"authorised": False, "executed": False},
        },
        "reuse_commands": [
            "python -m pilot.acquisition.task38_sources --verify-only",
            "python -m pilot.processing.task38_products --write",
        ],
        "limitations": [
            "GLWD v2 is a 15 arc-second static 1984-2020 composite. Its main wetland code is not a land-cover fraction or 2018 observation.",
            "ESA WorldCover is Sentinel-1/2-derived context only and never independent validation.",
            "Ramsar RSIS geometry was not acquired (HTTP 403); no site boundary was invented.",
            "GDW covers documented dams/reservoirs only; absence does not exclude small unmapped impoundments.",
            f"National land-cover context needs {len(missing_tiles)} additional WorldCover tiles. National radar diagnostics need independent per-tile seasonal composites.",
        ],
    }


def _national_coverage_rows(state: Mapping[str, Any]) -> list[dict[str, Any]]:
    manifest = state["source_manifest"]
    lakes = state["lakes"]
    n_reaches = _layer_count(manifest, "hydroatlas_nga_riveratlas", "RiverATLAS_v10")
    n_basins = _layer_count(manifest, "hydroatlas_nga_basinatlas", "BasinATLAS_v10_lev12")
    n_levels = len(manifest["files"]["hydroatlas_nga_basinatlas"]["inspection"]["layers"])
    glwd_national = state["glwd_national"]
    glwd_total = int(state["glwd"]["main_class"].size)
    dominant_id, dominant_count = max(
        ((int(v), int(c)) for v, c in zip(*np.unique(state["glwd"]["main_class"], return_counts=True))),
        key=lambda item: item[1],
    )
    tiles = state["worldcover_required_tiles"]
    acquired = sum(t["acquired_for_task38"] for t in tiles)
    rows = [
        {
            "key": "nigeria_adm0",
            "dataset": "geoBoundaries Nigeria ADM0",
            "role": "National clip boundary and OBU location context",
            "national_extent_in_acquired_file": f"yes ({len(state['adm0'])} feature)",
            "national_statistic": f"area {state['nigeria_area_km2']:.1f} km2 EPSG:6933",
            "obu_covered": "yes (AOI inside Nigeria)",
            "obu_statistic": f"AOI intersection {state['aoi_6933'].area / 1e6:.3f} km2",
            "resolution": "vector",
            "licence": acq.SOURCES["nigeria_adm0"]["licence"],
            "derived_from_sentinel": 0,
            "notes": "CC BY 4.0; source GRID3; snapshot buildDate 2026-11-02.",
        },
        {
            "key": "nigeria_adm1",
            "dataset": "geoBoundaries Nigeria ADM1",
            "role": "National administrative context and OBU overlap",
            "national_extent_in_acquired_file": f"yes ({len(state['adm1'])} features)",
            "national_statistic": "36 states + FCT",
            "obu_covered": "yes",
            "obu_statistic": "; ".join(
                f"{row.shapeName}={row.overlap_km2:.2f} km2" for row in state["adm1_intersect"].itertuples()
            ),
            "resolution": "vector",
            "licence": acq.SOURCES["nigeria_adm1"]["licence"],
            "derived_from_sentinel": 0,
            "notes": "AOI straddles Cross River and Ebonyi state polygons.",
        },
        {
            "key": "hydroatlas_nga_lakeatlas",
            "dataset": "HydroATLAS Nigeria LakeATLAS v1.0",
            "role": "Independent mapped lake/reservoir polygons",
            "national_extent_in_acquired_file": f"yes ({len(lakes)} polygons)",
            "national_statistic": f"{len(lakes)} polygons; {(lakes['Grand_id'] > 0).sum()} GRanD-linked; "
                                  f"{_layer_count(manifest, 'hydroatlas_nga_lakeatlas', 'LakeATLAS_v10_pnt')} points",
            "obu_covered": "yes (national inventory)",
            "obu_statistic": (
                f"{len(state['lake_obu'])}/{len(lakes)} intersect AOI; nearest lake polygon {state['lake_nearest'].iloc[0]['dist_to_aoi_m']:.1f} grid m "
                f"from AOI boundary (Hylak_id {int(state['lake_nearest'].iloc[0]['Hylak_id'])}, "
                f"lake area {state['lake_nearest'].iloc[0]['Lake_area']:.2f} km2)"
            ),
            "resolution": "vector",
            "licence": acq.SOURCES["hydroatlas_nga_lakeatlas"]["licence"],
            "derived_from_sentinel": 0,
            "notes": "No standing lake polygon intersects the OBU pilot cell; natural-lake candidates lack LakeATLAS support.",
        },
        {
            "key": "hydroatlas_nga_riveratlas",
            "dataset": "HydroATLAS Nigeria RiverATLAS v1.0",
            "role": "Independent mapped river network and reach attributes",
            "national_extent_in_acquired_file": "yes (HDX Nigeria subset)",
            "national_statistic": f"{n_reaches:,} RiverATLAS_v10 reach lines",
            "obu_covered": "yes",
            "obu_statistic": (
                f"{len(state['river_obu'])} reaches intersect AOI; "
                f"{state['river_obu']['len_in_aoi_m'].sum() / 1000.0:.2f} grid km, "
                f"{state['river_obu']['len_in_aoi_utm32n_m'].sum() / 1000.0:.2f} UTM 32N km within AOI"
            ),
            "resolution": "vector (generalised 15 arc-second derived)",
            "licence": acq.SOURCES["hydroatlas_nga_riveratlas"]["licence"],
            "derived_from_sentinel": 0,
            "notes": "Reach centreline generalisation; not proof of confined channel or 2018 water presence.",
        },
        {
            "key": "hydroatlas_nga_basinatlas",
            "dataset": "HydroATLAS Nigeria BasinATLAS v1.0 level 12",
            "role": "Independent sub-basin/drainage context",
            "national_extent_in_acquired_file": "yes (HDX Nigeria subset)",
            "national_statistic": f"{n_levels} levels; lev12 = {n_basins:,} polygons",
            "obu_covered": "yes",
            "obu_statistic": f"{len(state['basins_obu'])} lev12 sub-basins intersect AOI",
            "resolution": "vector",
            "licence": acq.SOURCES["hydroatlas_nga_basinatlas"]["licence"],
            "derived_from_sentinel": 0,
            "notes": "Overlap sum equals AOI area; used as basin context only.",
        },
        {
            "key": "gdw_v1_gdb",
            "dataset": "Global Dam Watch v1.0 barriers and reservoirs",
            "role": "Independent mapped dam/barrier points and reservoir polygons",
            "national_extent_in_acquired_file": "yes (global file acquired in full)",
            "national_statistic": (
                f"COUNTRY attribute contains Nigeria: {state['gdw_national_counts'].get('barriers', 0)} barriers, "
                f"{state['gdw_national_counts'].get('reservoirs', 0)} reservoirs "
                f"(global {state['gdw_national_counts'].get('barriers_global_total', 0)} / "
                f"{state['gdw_national_counts'].get('reservoirs_global_total', 0)})"
            ),
            "obu_covered": "yes (global)",
            "obu_statistic": (
                f"{len(state['barriers_obu'])} barriers / {len(state['reservoirs_obu'])} reservoirs intersect AOI; nearest barrier "
                f"{state['barrier_nearest'].iloc[0]['DAM_NAME']} (GDW_ID {int(state['barrier_nearest'].iloc[0]['GDW_ID'])}, "
                f"{state['barrier_nearest'].iloc[0]['YEAR_DAM']}) at "
                f"{state['barrier_nearest'].iloc[0]['dist_to_aoi_m'] / 1000.0:.1f} grid km from AOI boundary"
            ),
            "resolution": "vector",
            "licence": acq.SOURCES["gdw_v1_gdb"]["licence"],
            "derived_from_sentinel": 0,
            "notes": "Small unmapped impoundments cannot be excluded. " + acq.GDW_ATTRIBUTION,
        },
        {
            "key": "glwd_v2_combined_classes_tif",
            "dataset": "GLWD v2 combined classes (main class, 50pct, area_pct)",
            "role": "Independent mapped wetland/lake typology context (static 1984-2020 composite)",
            "national_extent_in_acquired_file": "yes (global files acquired in full)",
            "national_statistic": (
                f"ADM0 mask: {sum(glwd_national.values()):,} native cells; "
                f"{len(set(glwd_national) - {0, 255})} wetland codes; "
                f"{glwd_national.get(0, 0):,} dryland; {glwd_national.get(255, 0):,} no data"
            ),
            "obu_covered": "yes (raster covers AOI)",
            "obu_statistic": (
                f"dominant class {dominant_id} {core.glwd_name(dominant_id)} = {dominant_count:,} px "
                f"({100.0 * dominant_count / glwd_total:.1f}% of grid codes, not area cover); see obu_glwd_class_counts.csv"
            ),
            "resolution": "15 arc-second (~450 m at equator); resampled to 20 m grid for alignment",
            "licence": acq.SOURCES["glwd_v2_combined_classes_tif"]["licence"],
            "derived_from_sentinel": 0,
            "notes": "Main class ranks only wetland fractions. Its footprint is not comparable to area in WorldCover cropland.",
        },
        {
            "key": "worldcover_2021_n06e006",
            "dataset": "ESA WorldCover 10 m 2021 v200 tile N06E006",
            "role": "Land-cover context only (Sentinel-1/2-derived; never validation)",
            "national_extent_in_acquired_file": f"partial: {acquired} of {len(tiles)} Nigeria-intersecting tiles (N06E006 only)",
            "national_statistic": (
                f"{len(tiles)} tiles required for Nigeria: "
                + ", ".join(t["tile"] for t in tiles)
            ),
            "obu_covered": "yes (AOI lies just inside N06E006: lat >= 6.0 N)",
            "obu_statistic": f"{len(np.unique(state['worldcover']))} WorldCover classes on OBU grid; see obu_worldcover_2021_class_counts.csv",
            "resolution": "10 m source; mode-resampled to 20 m grid",
            "licence": acq.SOURCES["worldcover_2021_n06e006"]["licence"],
            "derived_from_sentinel": 1,
            "notes": f"Sentinel-derived context; excluded from independent evidence. {len(tiles) - acquired} additional tiles required for national land-cover context.",
        },
    ]
    return rows


# ---------------------------------------------------------------------------
# GeoPackage
# ---------------------------------------------------------------------------


def _dissolved_class_layer(
    array: np.ndarray,
    allowed: Sequence[int],
    attributes: Mapping[int, Mapping[str, Any]],
) -> Any:
    import geopandas as gpd
    from rasterio.features import shapes
    from rasterio.transform import Affine
    from shapely.geometry import MultiPolygon, shape

    int_array = np.asarray(array, dtype=np.int32)
    mask = np.isin(int_array, list(allowed))
    grouped: dict[int, list[Any]] = {}
    for geojson, value in shapes(int_array, mask=mask, transform=Affine(*GRID_TRANSFORM), connectivity=4):
        # Four-connected components share no edges. Split self-touching rings
        # at pixel corners without simplifying any of the pixel boundaries.
        geom = shape(geojson)
        if not geom.is_valid:
            geom = geom.buffer(0)
        grouped.setdefault(int(value), []).extend(geom.geoms if geom.geom_type == "MultiPolygon" else [geom])
    rows: list[dict[str, Any]] = []
    geoms: list[Any] = []
    for value in sorted(grouped):
        geom = MultiPolygon(grouped[value])
        expected_area = int(attributes[value]["pixels"]) * GRID_PIXEL_AREA_M2
        if not geom.is_valid or geom.area != expected_area:
            raise ValueError(f"Polygon topology or pixel area mismatch for code {value}")
        rows.append(dict(attributes[value]))
        geoms.append(geom)
    if not rows:
        return gpd.GeoDataFrame({"class_id": []}, geometry=[], crs=GRID_CRS)
    return gpd.GeoDataFrame(rows, geometry=geoms, crs=GRID_CRS)


def _write_gpkg(root: Path, state: Mapping[str, Any]) -> list[str]:
    import geopandas as gpd
    import pandas as pd

    destination = root / GPKG_REL
    path = destination.with_suffix(".tmp.gpkg")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    layers_written: list[str] = []

    def _write(layer: str, gdf: Any) -> None:
        if gdf is None or len(gdf) == 0:
            return
        gdf = gdf.to_crs(GRID_CRS)
        if gdf.geometry.isna().any() or gdf.is_empty.any() or not gdf.is_valid.all():
            raise ValueError(f"Invalid output geometry in {layer}")
        gdf.to_file(
            path,
            layer=layer,
            driver="GPKG",
            engine="pyogrio",
            mode="w" if not layers_written else "a",
        )
        layers_written.append(layer)

    aoi = gpd.GeoDataFrame(
        {
            "aoi": ["OBU"],
            "cell_id": [CELL_ID],
            "area_km2": [float(state["aoi_6933"].area / 1e6)],
            "grid_pixels": [GRID_PIXELS],
            "crs_note": ["Approved WGS84 AOI projected to EPSG:6933. Raster footprint extends to snapped grid edges."],
        },
        geometry=[state["aoi_6933"]],
        crs=GRID_CRS,
    )
    _write("aoi_boundary", aoi)
    adm1_intersect = state["adm1_intersect"][["shapeName", "shapeID", "overlap_km2", "geometry"]].copy()
    _write("adm1_states_intersecting_aoi", adm1_intersect)
    _write("basinatlas_lev12_obu", state["basins_obu"])
    _write(
        "riveratlas_obu",
        state["river_obu"][
            [
                "HYRIV_ID", "NEXT_DOWN", "MAIN_RIV", "LENGTH_KM", "DIST_DN_KM",
                "DIST_UP_KM", "CATCH_SKM", "DIS_AV_CMS", "ORD_STRA", "ORD_CLAS",
                "ORD_FLOW", "len_in_aoi_m", "len_in_aoi_utm32n_m", "geometry",
            ]
        ].copy(),
    )
    _write("lakeatlas_nearest_context", state["lake_nearest"])
    _write("gdw_nearest_barrier", state["barrier_nearest"])
    _write("gdw_nearest_reservoir", state["reservoir_nearest"])

    glwd_attrs: dict[int, dict[str, Any]] = {}
    glwd_values, glwd_counts = np.unique(state["glwd"]["main_class"], return_counts=True)
    for value, count in zip(glwd_values.tolist(), glwd_counts.tolist()):
        cid = int(value)
        glwd_attrs[cid] = {
            "class_id": cid,
            "class_name": core.glwd_name(cid),
            "group": core.glwd_group(cid),
            "pixels": int(count),
            "percent_aoi": float(_percent(int(count), GRID_PIXELS)),
        }
    glwd_layer = _dissolved_class_layer(
        state["glwd"]["main_class"], [int(v) for v in glwd_values], glwd_attrs
    )
    _write("glwd_v2_obu_main_class", glwd_layer)

    wc_attrs: dict[int, dict[str, Any]] = {}
    wc_values, wc_counts = np.unique(state["worldcover"], return_counts=True)
    for value, count in zip(wc_values.tolist(), wc_counts.tolist()):
        cid = int(value)
        wc_attrs[cid] = {
            "class_id": cid,
            "class_name": core.worldcover_name(cid),
            "pixels": int(count),
            "percent_aoi": float(_percent(int(count), GRID_PIXELS)),
            "context_only": 1,
        }
    _write(
        "worldcover_2021_obu_mode",
        _dissolved_class_layer(state["worldcover"], [int(v) for v in wc_values], wc_attrs),
    )

    water_states = tuple(core.OBSERVED_STATE_NAMES)
    water_attrs: dict[int, dict[str, Any]] = {}
    state_array = state["observed"].state_code
    for code in water_states:
        pixels = int((state_array == code).sum())
        water_attrs[code] = {
            "state_code": code,
            "state_name": core.OBSERVED_STATE_NAMES[code],
            "pixels": pixels,
            "area_km2": float(_area_km2(pixels)),
        }
    _write(
        "observed_water_state_polygons",
        _dissolved_class_layer(state_array, water_states, water_attrs),
    )

    support_states = tuple(core.SUPPORT_NAMES)
    support_attrs: dict[int, dict[str, Any]] = {}
    support_array = state["support"].support_code
    for code in support_states:
        pixels = int((support_array == code).sum())
        support_attrs[code] = {
            "support_code": code,
            "support_name": core.SUPPORT_NAMES[code],
            "pixels": pixels,
            "area_km2": float(_area_km2(pixels)),
            "description": core.SUPPORT_DESCRIPTIONS[code],
        }
    _write(
        "observed_water_support_polygons",
        _dissolved_class_layer(support_array, support_states, support_attrs),
    )

    candidates = state["candidates_gdf"].copy()
    for name in CANDIDATE_T38_FIELDS:
        if name.endswith(("_m", "_db", "_km", "_cms", "_skm", "_pct", "_latitude", "_longitude")):
            candidates[name] = pd.to_numeric(candidates[name], errors="raise")
    _write("candidates_enriched_context_only", candidates)
    path.replace(destination)
    return layers_written


# ---------------------------------------------------------------------------
# Data product writing
# ---------------------------------------------------------------------------


def write_data_products(root: Path, state: Mapping[str, Any]) -> dict[str, Any]:
    """Write tables, GeoTIFFs, GeoPackage, tracked assets and national config."""
    root = Path(root)
    table_dir = root / OUT_TABLE_DIR_REL
    table_dir.mkdir(parents=True, exist_ok=True)
    core.write_json(root / TRACKED_SOURCE_MANIFEST_REL, state["source_manifest"])

    source_rows = core.source_inventory_rows(state["source_manifest"])
    source_fields = list(source_rows[0].keys())
    _write_csv(table_dir / "source_inventory.csv", source_rows, source_fields)

    # ---- independent vector context summary ------------------------------
    lake_nearest = state["lake_nearest"].iloc[0]
    barrier_nearest = state["barrier_nearest"].iloc[0]
    reservoir_nearest = state["reservoir_nearest"].iloc[0] if len(state["reservoir_nearest"]) else None
    lake_count = _layer_count(state["source_manifest"], "hydroatlas_nga_lakeatlas", "LakeATLAS_v10_pol") or len(state["lakes"])
    river_total = _layer_count(state["source_manifest"], "hydroatlas_nga_riveratlas", "RiverATLAS_v10") or len(state["river_near"])
    basin_total = _layer_count(state["source_manifest"], "hydroatlas_nga_basinatlas", "BasinATLAS_v10_lev12")
    context_rows = [
        {
            "layer": "adm1_states", "dataset": "geoBoundaries Nigeria ADM1",
            "features_total": len(state["adm1"]), "features_intersecting_obu": len(state["adm1_intersect"]),
            "obu_measure": "overlap_area_km2",
            "obu_measure_value": _fmt(float(state["adm1_intersect"]["overlap_km2"].sum()), 3),
            "nearest_feature_distance_m": "0.0",
            "nearest_feature": "; ".join(str(n) for n in state["adm1_intersect"]["shapeName"]),
            "notes": "AOI straddles Cross River and Ebonyi state polygons.",
        },
        {
            "layer": "LakeATLAS_v10_pol", "dataset": "HydroATLAS Nigeria LakeATLAS v1.0",
            "features_total": lake_count, "features_intersecting_obu": len(state["lake_obu"]),
            "obu_measure": "intersect_polygon_count", "obu_measure_value": len(state["lake_obu"]),
            "nearest_feature_distance_m": _fmt(float(lake_nearest["dist_to_aoi_m"]), 1),
            "nearest_feature": (
                f"Hylak_id {int(lake_nearest['Hylak_id'])} "
                f"({lake_nearest['Lake_name'] or 'unnamed'}, Lake_type {int(lake_nearest['Lake_type'])}, "
                f"{lake_nearest['Lake_area']:.2f} km2)"
            ),
            "notes": (
                "No lake polygon intersects the AOI. Nearest polygon is "
                f"{float(lake_nearest['dist_to_aoi_m']) / 1000.0:.2f} km from the AOI boundary "
                f"and {float(lake_nearest['dist_to_aoi_centroid_m']) / 1000.0:.2f} km from its centroid."
            ),
        },
        {
            "layer": "RiverATLAS_v10", "dataset": "HydroATLAS Nigeria RiverATLAS v1.0",
            "features_total": river_total, "features_intersecting_obu": len(state["river_obu"]),
            "obu_measure": "total_reach_length_in_obu_km",
            "obu_measure_value": _fmt(float(state["river_obu"]["len_in_aoi_m"].sum() / 1000.0), 2),
            "nearest_feature_distance_m": "0.0",
            "nearest_feature": "multiple intersecting reaches",
            "notes": "Generalised centrelines intersect the AOI; linework does not map channel width.",
        },
        {
            "layer": "BasinATLAS_v10_lev12", "dataset": "HydroATLAS Nigeria BasinATLAS v1.0 level 12",
            "features_total": basin_total, "features_intersecting_obu": len(state["basins_obu"]),
            "obu_measure": "overlap_area_km2",
            "obu_measure_value": _fmt(float(state["basins_obu"]["overlap_km2"].sum()), 3),
            "nearest_feature_distance_m": "0.0",
            "nearest_feature": "; ".join(str(int(v)) for v in state["basins_obu"]["HYBAS_ID"].tolist()),
            "notes": "Level-12 sub-basins clipped to the AOI polygon.",
        },
        {
            "layer": "GDW_barriers_v1_0", "dataset": "Global Dam Watch v1.0 barrier points",
            "features_total": state["gdw_national_counts"]["barriers_global_total"],
            "features_intersecting_obu": len(state["barriers_obu"]),
            "obu_measure": "intersect_point_count", "obu_measure_value": len(state["barriers_obu"]),
            "nearest_feature_distance_m": _fmt(float(barrier_nearest["dist_to_aoi_m"]), 1),
            "nearest_feature": (
                f"{barrier_nearest['DAM_NAME']} (GDW_ID {int(barrier_nearest['GDW_ID'])}, "
                f"{barrier_nearest['YEAR_DAM']}, {barrier_nearest['DAM_TYPE']})"
            ),
            "notes": (
                "No GDW barrier inside AOI; nearest mapped barrier is Obudu at "
                f"{float(barrier_nearest['dist_to_aoi_m']) / 1000.0:.1f} km from the AOI boundary."
            ),
        },
        {
            "layer": "GDW_reservoirs_v1_0", "dataset": "Global Dam Watch v1.0 reservoir polygons",
            "features_total": state["gdw_national_counts"]["reservoirs_global_total"],
            "features_intersecting_obu": len(state["reservoirs_obu"]),
            "obu_measure": "intersect_polygon_count", "obu_measure_value": len(state["reservoirs_obu"]),
            "nearest_feature_distance_m": (
                _fmt(float(reservoir_nearest["dist_to_aoi_m"]), 1) if reservoir_nearest is not None else ""
            ),
            "nearest_feature": (
                f"{reservoir_nearest['DAM_NAME']} (GDW_ID {int(reservoir_nearest['GDW_ID'])}, "
                f"{reservoir_nearest['AREA_SKM']} km2)"
                if reservoir_nearest is not None else ""
            ),
            "notes": (
                "No GDW reservoir polygon intersects the AOI; small unmapped farm ponds or culverts cannot be excluded."
            ),
        },
    ]
    for row, nearest in zip(context_rows, (None, lake_nearest, None, None, barrier_nearest, reservoir_nearest)):
        row["measure_crs"] = GRID_CRS
        row["nearest_feature_distance_utm32n_m"] = (
            _fmt(nearest["dist_to_aoi_utm32n_m"], 1) if nearest is not None else "0.0"
        )
    context_fields = list(context_rows[0].keys())
    _write_csv(table_dir / "obu_independent_context_summary.csv", context_rows, context_fields)

    # ---- class tables -----------------------------------------------------
    glwd = state["glwd"]
    main50_counts = {
        int(v): int(c) for v, c in zip(*np.unique(glwd["main_class_50pct"], return_counts=True))
    }
    glwd_rows = []
    values, counts = np.unique(glwd["main_class"], return_counts=True)
    for value, count in zip(values.tolist(), counts.tolist()):
        cid = int(value)
        mask = glwd["main_class"] == cid
        mean_area = float(np.nanmean(glwd["area_pct"][mask])) if mask.any() else float("nan")
        glwd_rows.append(
            {
                "class_id": cid,
                "class_name": core.glwd_name(cid),
                "group": core.glwd_group(cid),
                "pixels": int(count),
                "percent_aoi": _fmt(_percent(int(count), GRID_PIXELS), 2),
                "main_code_footprint_ha": _fmt(int(count) * 0.04, 1),
                "mean_all_wetland_pct": _fmt(mean_area, 1),
                "main_class_50pct_pixels": int(main50_counts.get(cid, 0)),
            }
        )
    _write_csv(
        table_dir / "obu_glwd_class_counts.csv", glwd_rows,
        ["class_id", "class_name", "group", "pixels", "percent_aoi", "main_code_footprint_ha", "mean_all_wetland_pct", "main_class_50pct_pixels"],
    )
    national_glwd_total = sum(int(v) for v in state["glwd_national"].values())
    national_glwd_rows = [
        {
            "class_id": cid,
            "class_name": core.glwd_name(cid),
            "native_cells_in_adm0": count,
            "percent_of_adm0_cells": _fmt(_percent(count, national_glwd_total), 4),
        }
        for cid, count in sorted(state["glwd_national"].items())
    ]
    _write_csv(
        table_dir / "glwd_national_main_class_counts.csv", national_glwd_rows,
        ["class_id", "class_name", "native_cells_in_adm0", "percent_of_adm0_cells"],
    )
    wc_rows = _class_table(
        state["worldcover"], core.worldcover_name,
        extra_by_class={int(v): {"context_only": 1, "note": "Sentinel-derived context; never validation"} for v in np.unique(state["worldcover"])},
    )
    _write_csv(
        table_dir / "obu_worldcover_2021_class_counts.csv", wc_rows,
        ["class_id", "class_name", "pixels", "percent_aoi", "area_ha", "context_only", "note"],
    )
    # The source dates and legends differ. Count co-locations without treating
    # either product as a reference (no confusion matrix or accuracy metric).
    site_pairs = Counter((r["t38_glwd_main_class"], r["t38_worldcover_2021_class"]) for r in state["enriched_rows"])
    overlap_rows = []
    for glwd_id in values.tolist():
        ids, frequencies = np.unique(state["worldcover"][glwd["main_class"] == glwd_id], return_counts=True)
        for wc_id, freq in zip(ids.tolist(), frequencies.tolist()):
            overlap_rows.append({
                "glwd_main_code": glwd_id, "glwd_main_wetland": core.glwd_name(glwd_id),
                "worldcover_code": wc_id, "worldcover_2021": core.worldcover_name(wc_id),
                "grid_cells": freq, "candidate_centres": site_pairs[glwd_id, wc_id],
            })
    _write_csv(table_dir / "obu_context_overlap.csv", overlap_rows, list(overlap_rows[0]))

    # ---- observed-water tables -------------------------------------------
    observed_tables = _observed_tables(state)
    for filename, (rows, fields) in observed_tables.items():
        _write_csv(table_dir / filename, rows, fields)

    # ---- candidate enrichment and summaries ------------------------------
    candidate_fields = list(state["original_fields"]) + list(CANDIDATE_T38_FIELDS)
    _write_csv(root / CANDIDATES_OUT_REL, state["enriched_rows"], candidate_fields)
    summary_tables = _candidate_summaries(state)
    for filename, (rows, fields) in summary_tables.items():
        _write_csv(table_dir / filename, rows, fields)

    adm1_rows = [
        {
            "shapeName": row.shapeName,
            "shapeID": row.shapeID,
            "overlap_km2": _fmt(row.overlap_km2, 4),
        }
        for row in state["adm1_intersect"].itertuples()
    ]
    _write_csv(table_dir / "obu_adm1_intersection.csv", adm1_rows, ["shapeName", "shapeID", "overlap_km2"])

    coverage_rows = _national_coverage_rows(state)
    _write_csv(table_dir / "national_coverage_matrix.csv", coverage_rows, list(coverage_rows[0].keys()))

    # ---- GeoTIFFs ---------------------------------------------------------
    common_tags = {"task": "Task 38", "cell_id": CELL_ID, "grid": "frozen 20 m EPSG:6933 437x575",
                   "role": "Descriptive context or diagnostic; no independent labels or ecosystem classification"}
    _write_geotiff(
        root / TIF_OBSERVED_STATE,
        arrays=[state["observed"].state_code],
        dtype="uint8", nodata=None,
        descriptions=["observed_window_water_state"],
        tags={**common_tags, "rule": "task37_vv_gamma0_db_lt_threshold_v1; threshold -17.0 dB",
              "legend": json.dumps(core.OBSERVED_STATE_NAMES), "dates": json.dumps(state["observed_window_dates"])},
    )
    _write_geotiff(
        root / TIF_OBSERVED_SUPPORT,
        arrays=[state["support"].support_code],
        dtype="uint8", nodata=None,
        descriptions=["observed_water_support_state"],
        tags={**common_tags, "rule": "within +/-1 dB of -17 dB in either window, inclusive; diagnostic only",
              "legend": json.dumps(core.SUPPORT_NAMES)},
    )
    _write_geotiff(
        root / TIF_OBSERVED_MARGIN,
        arrays=[state["support"].dry_margin_db, state["support"].wet_margin_db],
        dtype="float32", nodata=float("nan"),
        descriptions=["dry_vv_minus_threshold_db", "wet_vv_minus_threshold_db"],
        tags={**common_tags, "rule": "VV gamma0 dB minus -17.0 dB; negative = below threshold"},
    )
    _write_geotiff(
        root / TIF_GLWD_CLASS,
        arrays=[glwd["main_class"]],
        dtype="uint8", nodata=255,
        descriptions=["glwd_v2_main_class"],
        tags={**common_tags, "source": "GLWD v2.0 (CC BY 4.0); 15 arc-second nearest resampled; static 1984-2020",
              "warning": "Dominant among wetland fractions, not actual land-cover area", "legend": json.dumps(core.GLWD_NAMES)},
    )
    _write_geotiff(
        root / TIF_GLWD_AREA,
        arrays=[glwd["area_pct"]],
        dtype="float32", nodata=float("nan"),
        descriptions=["glwd_v2_area_pct"],
        tags={**common_tags, "source": "GLWD v2.0 area_pct; all wetland classes combined, percent; average resampled"},
    )
    _write_geotiff(
        root / TIF_RIVER_DIST,
        arrays=[state["river_distance"]],
        dtype="float32", nodata=float("nan"),
        descriptions=["riveratlas_distance_m"],
        tags={**common_tags, "source": "HydroATLAS Nigeria RiverATLAS v1.0; pixel centre to nearest vector reach, Euclidean EPSG:6933 grid metres"},
    )
    _write_geotiff(
        root / TIF_RIVER_MASK,
        arrays=[state["river_mask"]],
        dtype="uint8", nodata=None,
        descriptions=["riveratlas_reach_mask"],
        tags={**common_tags, "source": "HydroATLAS Nigeria RiverATLAS v1.0; all_touched rasterised reach cells"},
    )
    _write_geotiff(
        root / TIF_WORLDCOVER,
        arrays=[state["worldcover"]],
        dtype="uint8", nodata=0,
        descriptions=["worldcover_2021_mode_class"],
        tags={**common_tags, "source": "ESA WorldCover 10 m 2021 v200 N06E006 (CC BY 4.0); mode resampled",
              "attribution": acq.WORLDCOVER_ATTRIBUTION,
              "legend": json.dumps(core.WORLDCOVER_NAMES), "warning": "Sentinel-derived land-cover context only; never independent validation"},
    )

    # ---- GeoPackage and national config ----------------------------------
    layers_written = _write_gpkg(root, state)
    config = build_national_config(state)
    core.write_json(root / NATIONAL_CONFIG_REL, config)
    tables = ["source_inventory.csv", "obu_independent_context_summary.csv", "obu_glwd_class_counts.csv",
              "glwd_national_main_class_counts.csv", "obu_worldcover_2021_class_counts.csv",
              "obu_adm1_intersection.csv", "national_coverage_matrix.csv", "obu_context_overlap.csv",
              *observed_tables, *summary_tables]
    paths = [TRACKED_SOURCE_MANIFEST_REL, CANDIDATES_OUT_REL, NATIONAL_CONFIG_REL, GPKG_REL,
             TIF_OBSERVED_STATE, TIF_OBSERVED_SUPPORT, TIF_OBSERVED_MARGIN, TIF_GLWD_CLASS,
             TIF_GLWD_AREA, TIF_RIVER_DIST, TIF_RIVER_MASK, TIF_WORLDCOVER,
             *(f"{OUT_TABLE_DIR_REL}/{name}" for name in tables)]
    return {"gpkg_layers": layers_written, "national_config": config, "paths": paths}


# ---------------------------------------------------------------------------
# Provenance, output manifest and orchestration
# ---------------------------------------------------------------------------


def _collect_file_records(root: Path, paths: Sequence[str]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for rel in paths:
        path = root / rel
        if not path.is_file():
            raise FileNotFoundError(rel)
        records.append(core.file_record(path, root))
    return records


def run(root: str | Path, *, write: bool = False, maps: bool = True) -> dict[str, Any]:
    root = Path(root).resolve()
    source_manifest = acq.verify_sources(root)
    inputs_before = snapshot_obu_inputs(root)
    dry_before = core.manifest_output_checks(root, DRY_MANIFEST_REL)
    wet_before = core.manifest_output_checks(root, WET_MANIFEST_REL)
    if not dry_before["all_unchanged"] or not wet_before["all_unchanged"]:
        raise RuntimeError("Frozen dry/wet stack manifest outputs are not intact before Task 38 run")
    if not write:
        return {
            "write": False,
            "source_files_verified": len(source_manifest.get("files") or {}),
            "dry_manifest_outputs": f"{dry_before['outputs_matched']}/{dry_before['outputs_expected']}",
            "wet_manifest_outputs": f"{wet_before['outputs_matched']}/{wet_before['outputs_expected']}",
        }

    state = collect_data(root, source_manifest)
    data_meta = write_data_products(root, state)
    state["national_config"] = data_meta["national_config"]

    map_result: dict[str, Any] | None = None
    if maps:
        from pilot.cartography import task38_maps

        map_result = task38_maps.build_task38_maps(root, state)

    inputs_after = t37.verify_inputs_unchanged(root, inputs_before)
    dry_after = core.manifest_output_checks(root, DRY_MANIFEST_REL)
    wet_after = core.manifest_output_checks(root, WET_MANIFEST_REL)
    if not dry_after["all_unchanged"] or not wet_after["all_unchanged"]:
        raise RuntimeError("Frozen dry/wet stack manifest outputs changed during Task 38 run")

    # Check the delivered CSV, including row and column order, after serialization.
    with (root / CANDIDATES_OUT_REL).open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != state["original_fields"] + list(CANDIDATE_T38_FIELDS):
            raise RuntimeError("Unexpected enriched CSV schema")
        delivered = list(reader)
    reference_frame.validate_candidate_rows(delivered)
    preserved = [{k: row[k] for k in state["original_fields"]} for row in delivered] == state["original_rows"]
    if not preserved:
        raise RuntimeError("Original Task 37 candidate fields were altered")

    enriched = state["enriched_rows"]
    candidate_counts = {
        "original_rows": len(state["original_rows"]),
        "original_columns": len(state["original_fields"]),
        "enriched_rows": len(enriched),
        "appended_columns": len(CANDIDATE_T38_FIELDS),
        "enriched_total_columns": len(state["original_fields"]) + len(CANDIDATE_T38_FIELDS),
        "original_fields_preserved": preserved,
        "verified_labels_created": sum(int(r["t38_verified_label"]) for r in enriched),
        "target_context_support_counts": {
            str(t): sum(
                1 for r in enriched
                if int(r["candidate_target_class"]) == t and int(r["t38_ind_target_context_support"]) == 1
            )
            for t in range(1, 7)
        },
        "screening_outcome_counts": dict(Counter(str(r["t38_screening_outcome"]) for r in enriched)),
        "any_independent_context_flag_count": sum(
            1 for r in enriched if int(r["t38_any_independent_context_flag"]) == 1
        ),
        "nonrice_context_count": sum(r["t38_context_excluding_rice"] for r in enriched),
        "river_distance_sensitivity": {
            crs: {str(d): sum(float(r[field]) <= d for r in enriched) for d in (20, 50, 100)}
            for crs, field in [(GRID_CRS, "t38_river_nearest_dist_m"),
                               (core.LOCAL_DISTANCE_CRS, "t38_river_nearest_utm32n_m")]
        },
        "glwd_main_class_counts": dict(Counter(str(r["t38_glwd_main_class"]) for r in enriched)),
        "observed_state_counts": dict(Counter(str(r["t38_observed_state_name"]) for r in enriched)),
        "verified_labels_by_class": {str(t): 0 for t in range(1, 7)},
        "register_eligible_rows": 0,
        "fit_permitted": False,
    }

    # Only inventory this invocation's products (not stale maps or GIS sidecars).
    data_files = data_meta["paths"]
    if map_result:
        data_files.extend([MAP_MANIFEST_REL, *(r["path"] for r in map_result["files"])])
    data_records = _collect_file_records(root, sorted(data_files))
    state_summary = {
        "grid_pixels": GRID_PIXELS,
        "observed_state_counts": dict(state["observed"].counts),
        "support_counts": dict(state["support"].counts),
        "support_crosstab": {
            str(k): {str(s): int(v) for s, v in row.items()}
            for k, row in state["support"].crosstab.items()
        },
        "near_threshold_counts": dict(state["near_threshold"]),
        "threshold_sensitivity": state["sensitivity"],
        "task37_baseline_reproduced": True,
        "vector_context": {
            "adm1_intersections": [
                {"shapeName": r.shapeName, "overlap_km2": float(r.overlap_km2)}
                for r in state["adm1_intersect"].itertuples()
            ],
            "riveratlas_reaches_in_obu": len(state["river_obu"]),
            "riveratlas_length_in_obu_km": float(state["river_obu"]["len_in_aoi_m"].sum() / 1000.0),
            "riveratlas_length_in_obu_utm32n_km": float(state["river_obu"]["len_in_aoi_utm32n_m"].sum() / 1000.0),
            "lakeatlas_polygons_in_obu": len(state["lake_obu"]),
            "gdw_barriers_in_obu": len(state["barriers_obu"]),
            "gdw_reservoirs_in_obu": len(state["reservoirs_obu"]),
            "basinatlas_lev12_in_obu": len(state["basins_obu"]),
            "glwd_main_class_counts": {
                str(int(v)): int(c)
                for v, c in zip(*np.unique(state["glwd"]["main_class"], return_counts=True))
            },
            "worldcover_mode_class_counts": {
                str(int(v)): int(c)
                for v, c in zip(*np.unique(state["worldcover"], return_counts=True))
            },
        },
        "candidate_assessment": candidate_counts,
        "national_config_status": data_meta["national_config"]["status"],
    }
    provenance = {
        "schema_version": SCHEMA,
        "generated_at_utc": core.utc_now(),
        "cell_id": CELL_ID,
        "grid": {
            "width": GRID_WIDTH,
            "height": GRID_HEIGHT,
            "resolution_m": GRID_RESOLUTION_M,
            "crs": GRID_CRS,
            "transform": list(GRID_TRANSFORM),
            "bounds_epsg6933": list(GRID_BOUNDS),
            "aoi_bounds_wgs84": list(AOI_BOUNDS_WGS84),
            "pixels": GRID_PIXELS,
            "pixel_area_m2": GRID_PIXEL_AREA_M2,
            "grid_area_km2": _area_km2(GRID_PIXELS),
            "aoi_polygon_area_km2": float(state["aoi_6933"].area / 1e6),
            "distance_note": "Distances and lengths are EPSG:6933 grid units unless marked UTM 32N (EPSG:32632).",
        },
        "inputs": {
            "frozen_stack_inputs": inputs_after,
            "dry_manifest_checks": {"before": dry_before, "after": dry_after},
            "wet_manifest_checks": {"before": wet_before, "after": wet_after},
            "source_manifest": {
                "reviewed_inventory": TRACKED_SOURCE_MANIFEST_REL,
                "inventory_sha256": core.sha256_file(root / TRACKED_SOURCE_MANIFEST_REL),
                "source_path": SOURCE_MANIFEST_REL,
                "sha256": core.sha256_file(root / SOURCE_MANIFEST_REL),
                "files_verified": len(state["source_manifest"].get("files") or {}),
                "published_md5_checks_passed": True,
                "published_md5_count": sum("published_md5" in spec for spec in acq.SOURCES.values()),
                "extracted_archive_member_crcs_checked": True,
            },
        },
        "observed_water": {
            "observed_rule": state["observed"].summary(),
            "windows": state["observed_window_dates"],
            "task37_state_pixel_mismatches": state["task37_state_mismatches"],
            "support_diagnostic": state["support"].summary(),
            "threshold_sensitivity": state["sensitivity"],
            "near_threshold_counts": state["near_threshold"],
            "task37_baseline_reproduced": True,
            "separation_from_six_class": (
                "Observed-window and support products are descriptive diagnostics only; "
                "no six-class map or classifier exists."
            ),
        },
        "summary": state_summary,
        "attribution": [acq.GDW_ATTRIBUTION, acq.WORLDCOVER_ATTRIBUTION],
        "gpkg_layers": data_meta["gpkg_layers"],
        "national_config": NATIONAL_CONFIG_REL,
        "map_manifest": MAP_MANIFEST_REL if map_result else None,
        "outputs": data_records,
        "limitations": [
            "0 independently verified reference labels; all 150 frozen candidates remain unlabelled/pending and candidate_target_class is only a sampling stratum.",
            "Independent-context screening hits are not labels: HydroATLAS is generalised static hydrography, GDW maps only documented dams/reservoirs, and GLWD v2 is a coarse 15 arc-second static 1984-2020 composite.",
            "GLWD main class is the dominant wetland fraction at source scale. Its rice footprint is not paddy area and is not directly comparable to WorldCover cropland.",
            "ESA WorldCover is Sentinel-1/2-derived context only and is never independent validation of the Sentinel observations.",
            "Ramsar RSIS geometry was blocked (HTTP 403) and not acquired or invented; GLWD v2 is the independent wetland spatial substitute.",
            "Observed-water thresholds are unfitted and unvalidated; +/-1 dB near-threshold support flags ambiguity, not error.",
            "Dry and wet S1 RTC/DEM chains differ; two 2018 windows do not establish permanence, hydroperiod or ecosystem class.",
            "No national classification or national observed-water map was produced; the national config is configuration only.",
        ],
    }
    core.write_json(root / PROVENANCE_REL, provenance)

    # Top-level output manifest: every generated file except the manifest itself.
    manifest_records = sorted(
        [*data_records, core.file_record(root / PROVENANCE_REL, root)], key=lambda r: r["path"]
    )
    output_manifest = {
        "schema_version": "task38_outputs_manifest_v1",
        "generated_at_utc": core.utc_now(),
        "cell_id": CELL_ID,
        "scope": (
            "Task 38 OBU independent-context, observed-water support diagnostic, "
            "candidate evidence enrichment, maps, GeoPackage and GeoTIFFs. "
            "No six-class classification and no verified reference label."
        ),
        "file_count": len(manifest_records),
        "total_bytes": sum(int(r["size_bytes"]) for r in manifest_records),
        "outputs": manifest_records,
        "excluded_self": OUTPUT_MANIFEST_REL,
    }
    core.write_json(root / OUTPUT_MANIFEST_REL, output_manifest)
    return {
        "write": True,
        "provenance": PROVENANCE_REL,
        "output_manifest": OUTPUT_MANIFEST_REL,
        "file_count": len(manifest_records),
        "gpkg_layers": data_meta["gpkg_layers"],
        "candidate_assessment": candidate_counts,
        "observed_support_counts": dict(state["support"].counts),
        "dry_manifest_after": f"{dry_after['outputs_matched']}/{dry_after['outputs_expected']}",
        "wet_manifest_after": f"{wet_after['outputs_matched']}/{wet_after['outputs_expected']}",
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Task 38 OBU processing (no classifier fit).")
    parser.add_argument("--write", action="store_true", help="write Task 38 outputs")
    parser.add_argument("--no-maps", action="store_true", help="skip map rendering")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[2]
    result = run(root, write=bool(args.write), maps=not args.no_maps)
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
