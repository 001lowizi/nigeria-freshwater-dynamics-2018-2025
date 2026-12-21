"""Build the Task 26 map products for ``PILOT-OBU-2018-DRY``.

Usage (from the repository root)::

    python -m pilot.cartography.run

The builder verifies every input against the Task 22 stack manifest and the
Task 24 classification manifest, then writes the three map sheets (PNG +
PDF), the GIS companions, the area statistics and a manifest recording every
output hash, check and limitation under ``outputs/maps/PILOT-OBU-2018-DRY/``.
It never acquires, reprocesses or reclassifies data and never writes to
``data/``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import rasterio
from rasterio.transform import Affine

from pilot.cartography import common, inputs
from pilot.cartography import location as location_mod
from pilot.cartography import observed as observed_mod
from pilot.cartography import overview as overview_mod
from pilot.cartography.inputs import (
    AOI_NAME,
    CELL_ID,
    DATA_PERIOD,
    FEATURE_STACK,
    OBSERVED_CSV,
    OBSERVED_RASTER,
    OBSERVED_LABELS,
    OUTPUT_DIR,
    PROCESSED_DIR,
    STATE_LAYER,
    MapInputError,
    compare_statistics,
    read_observed_statistics_csv,
    require_verified,
    sha256_file,
    statistics_to_csv_text,
    verify_inputs,
)

DEFAULT_GENERATED_ON = "2026-12-21"
DEFAULT_DPI = 300

MAP_FILES: dict[str, dict[str, str]] = {
    "A": {
        "png": "map_A_observed_dry_surface_water.png",
        "pdf": "map_A_observed_dry_surface_water.pdf",
        "role": "Observed 2018 dry-season surface-water distribution (Map A)",
    },
    "B": {
        "png": "map_B_surface_water_feature_overview.png",
        "pdf": "map_B_surface_water_feature_overview.pdf",
        "role": "Observed surface water plus supported-feature overview (Map B)",
    },
    "C": {
        "png": "map_C_nigeria_study_area_location.png",
        "pdf": "map_C_nigeria_study_area_location.pdf",
        "role": "Nigeria / Cross River State / Africa study-area location map (Map C)",
    },
}

OBSERVED_GEOTIFF = "observed_dry_surface_water_20m.tif"
OVERVIEW_GEOTIFF = "map_B_feature_overview_20m.tif"
AOI_GEOJSON = "PILOT-OBU-2018-DRY_aoi_boundary.geojson"
OBSERVED_CSV_OUT = "observed_dry_surface_water_area_statistics.csv"
FEATURE_SUMMARY_CSV = "map_B_feature_summary_statistics.csv"
MANIFEST_NAME = "map_products_manifest.json"

OVERVIEW_BANDS: tuple[str, ...] = (
    "observed_surface_state",
    "MNDWI",
    "NDVI",
    "VV_dB",
    "elevation_m",
    "optical_acquisitions",
)

MAP_A_TITLE = observed_mod.TITLE
MAP_A_NOTE = (
    "Observed dry-season surface water from the frozen Sentinel-1 gamma-nought engineering water class. "
    "NOT a six-class classification; no ecosystem labels, reference samples, accuracy values or national results."
)
MAP_B_NOTE = (
    "Observed surface water plus existing Task 22/24 supporting layers (MNDWI, NDVI, Sentinel-1 VV, elevation, optical "
    "support). Context only; NOT a validated classification. The Task 24 supervised fit was refused."
)
MAP_C_NOTE = (
    "Location reference only; no surface-water, observed-state or classification data are shown. "
    "Base geometry: Natural Earth v5.1.2 (public domain)."
)


class MapBuildError(RuntimeError):
    """A Task 26 output failed its post-write verification."""


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def _relative_to_root(path: str | Path, root: Path) -> str:
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(root.resolve()).as_posix()
    except ValueError:
        return resolved.as_posix()


def _output_record(path: Path, root: Path) -> dict:
    return {
        "path": _relative_to_root(path, root),
        "size_bytes": int(path.stat().st_size),
        "sha256": sha256_file(path),
    }


def _normalise_file_record(record: Mapping[str, Any], root: Path) -> dict:
    out = dict(record)
    if "path" in out:
        out["path"] = _relative_to_root(out["path"], root)
    return out


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise MapBuildError(message)


def _versions() -> dict[str, str]:
    from importlib import metadata

    result: dict[str, str] = {"python": sys.version.split()[0]}
    for package in ("numpy", "rasterio", "matplotlib", "pyproj"):
        try:
            result[package] = metadata.version(package)
        except metadata.PackageNotFoundError:  # pragma: no cover - optional at import
            result[package] = "not-installed"
    return result


# --------------------------------------------------------------------------
# Reading verified inputs
# --------------------------------------------------------------------------


def _read_observed(root: Path) -> tuple[np.ndarray, dict[str, Any]]:
    path = root / inputs.OBSERVED_RASTER
    with rasterio.open(path) as ds:
        observed = ds.read(1)
        profile = {
            "crs": ds.crs.to_string(),
            "width": int(ds.width),
            "height": int(ds.height),
            "transform": [float(v) for v in tuple(ds.transform)[:6]],
            "bounds": [float(v) for v in ds.bounds],
            "dtype": ds.dtypes[0],
            "nodata": None if ds.nodata is None else float(ds.nodata),
            "descriptions": list(ds.descriptions),
            "tags": dict(ds.tags()),
            "compress": ds.profile.get("compress"),
            "tiled": ds.profile.get("tiled"),
            "block_shapes": [list(shape) for shape in ds.block_shapes],
        }
    return observed, profile


def _read_layers(
    root: Path, observed: np.ndarray
) -> tuple[dict[str, np.ndarray], dict[str, dict], list[dict]]:
    """Read Map B layers from the verified Task 22/24 rasters.

    The feature-stack bands are cross-checked against the Task 22 composites
    they were built from so Map B cannot silently diverge from the stack.
    """
    from pilot.classification.features import FEATURE_COLUMNS

    stack_path = root / FEATURE_STACK
    with rasterio.open(stack_path) as ds:
        names = list(ds.descriptions)
        _require(
            names == list(FEATURE_COLUMNS),
            f"Feature-stack bands {names!r} != frozen FEATURE_COLUMNS.",
        )

        def band(name: str) -> np.ndarray:
            return ds.read(names.index(name) + 1).astype(np.float32)

        mndwi, ndvi, vv, elevation = band("MNDWI"), band("NDVI"), band("VV_dB"), band("elevation_m")

    layers: dict[str, np.ndarray] = {
        "observed_surface_state": observed,
        "MNDWI": mndwi,
        "NDVI": ndvi,
        "VV_dB": vv,
        "elevation_m": elevation,
    }
    sources: dict[str, dict] = {
        "observed_surface_state": {
            "path": inputs.OBSERVED_RASTER.as_posix(),
            "band": "observed_surface_state (band 1)",
            "dtype": "uint8",
            "nodata": 255,
        },
        "MNDWI": {
            "path": FEATURE_STACK.as_posix(),
            "band": f"MNDWI (band {FEATURE_COLUMNS.index('MNDWI') + 1} of 14)",
            "dtype": "float32",
        },
        "NDVI": {
            "path": FEATURE_STACK.as_posix(),
            "band": f"NDVI (band {FEATURE_COLUMNS.index('NDVI') + 1} of 14)",
            "dtype": "float32",
        },
        "VV_dB": {
            "path": FEATURE_STACK.as_posix(),
            "band": f"VV_dB (band {FEATURE_COLUMNS.index('VV_dB') + 1} of 14)",
            "dtype": "float32",
        },
        "elevation_m": {
            "path": FEATURE_STACK.as_posix(),
            "band": f"elevation_m (band {FEATURE_COLUMNS.index('elevation_m') + 1} of 14)",
            "dtype": "float32",
        },
    }

    checks: list[dict] = []

    # Cross-check (b)/(c)/(d) against the Task 22 composites they came from.
    s2_comp = root / PROCESSED_DIR / "S2_features_composite_20m.tif"
    with rasterio.open(s2_comp) as ds:
        s2_names = list(ds.descriptions)
        for index_name, layer_name in (("MNDWI", "MNDWI"), ("NDVI", "NDVI")):
            composite = ds.read(s2_names.index(index_name) + 1)
            equal = bool(np.array_equal(layers[layer_name], composite))
            checks.append(
                {
                    "name": f"feature_stack_{layer_name}_matches_S2_composite",
                    "passed": equal,
                    "detail": f"{FEATURE_STACK.as_posix()} band {layer_name} vs "
                    f"{s2_comp.relative_to(root).as_posix()} band {index_name}",
                }
            )
    s1_comp = root / PROCESSED_DIR / "S1_gamma0_composite_db.tif"
    with rasterio.open(s1_comp) as ds:
        s1_names = list(ds.descriptions)
        vv_composite = ds.read(s1_names.index("VV") + 1)
        equal = bool(np.array_equal(layers["VV_dB"], vv_composite))
        checks.append(
            {
                "name": "feature_stack_VV_dB_matches_S1_composite",
                "passed": equal,
                "detail": f"{FEATURE_STACK.as_posix()} band VV_dB vs "
                f"{s1_comp.relative_to(root).as_posix()} band VV",
            }
        )

    support_path = root / PROCESSED_DIR / "observation_support_20m.tif"
    with rasterio.open(support_path) as ds:
        support_names = list(ds.descriptions)
        _require(
            support_names and support_names[0] == "optical_acquisitions",
            f"observation_support band 1 description {support_names[:1]!r} != ['optical_acquisitions'].",
        )
        optical = ds.read(1)
    layers["optical_acquisitions"] = optical
    sources["optical_acquisitions"] = {
        "path": (PROCESSED_DIR / "observation_support_20m.tif").as_posix(),
        "band": "optical_acquisitions (band 1 of 4)",
        "dtype": "uint8",
    }

    _require(
        all(item["passed"] for item in checks),
        "Feature-stack layers do not match the Task 22 composites: "
        + ", ".join(item["name"] for item in checks if not item["passed"]),
    )
    return layers, sources, checks


# --------------------------------------------------------------------------
# GIS companions
# --------------------------------------------------------------------------


def _state_colormap() -> dict[int, tuple[int, int, int, int]]:
    from matplotlib.colors import to_rgb

    colormap: dict[int, tuple[int, int, int, int]] = {value: (0, 0, 0, 0) for value in range(256)}
    for code, colour in common.STATE_COLOURS.items():
        red, green, blue = (int(round(channel * 255.0)) for channel in to_rgb(colour))
        colormap[int(code)] = (red, green, blue, 255)
    # 255 is the nodata value: keep its RGB white but fully transparent so
    # GIS software does not paint nodata pixels.
    colormap[255] = (255, 255, 255, 0)
    return colormap


def _grid_matches(ds: Any, profile: Mapping[str, Any]) -> bool:
    return (
        ds.crs is not None
        and ds.crs.to_string() == str(profile["crs"])
        and ds.width == int(profile["width"])
        and ds.height == int(profile["height"])
        and bool(
            np.allclose(
                [float(v) for v in tuple(ds.transform)[:6]],
                [float(v) for v in profile["transform"]],
                rtol=0.0,
                atol=1e-9,
            )
        )
    )


def _write_observed_geotiff(
    path: Path, observed: np.ndarray, profile: Mapping[str, Any], *, source_sha256: str
) -> tuple[dict, list[dict]]:
    """Write the Map A companion GeoTIFF (same pixels, palette + tags)."""
    colormap = _state_colormap()
    transform = Affine(*[float(v) for v in profile["transform"]])
    tags = {
        "AREA_OR_POINT": "Area",
        "TITLE": "Observed 2018 dry-season surface water — Obubra pilot cell (OBU), Nigeria",
        "MAP_PRODUCT": "Task 26 — Map A companion raster (observed dry-season surface water)",
        "CELL_ID": CELL_ID,
        "AOI": AOI_NAME,
        "DATA_PERIOD": DATA_PERIOD,
        "LAYER": STATE_LAYER,
        "NOTE": MAP_A_NOTE,
        "SOURCE_RASTER": inputs.OBSERVED_RASTER.as_posix(),
        "SOURCE_SHA256": source_sha256,
        "LEGEND_0": "0 = unsupported_observation (0 px in this raster)",
        "LEGEND_1": "1 = observed_open_water",
        "LEGEND_2": "2 = observed_no_open_water",
        "LEGEND_255": "255 = outside_aoi (nodata; 0 px in this raster)",
        "VALUES_NOTE": "Pixel values are identical to the verified Task 24 observed-state raster; only palette and tags were added.",
        "GRID_NOTE": "437 x 575 px, 20 m x 20 m, EPSG:6933; frozen pilot lattice (Task 22).",
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    write_profile = {
        "driver": "GTiff",
        "height": int(profile["height"]),
        "width": int(profile["width"]),
        "count": 1,
        "dtype": "uint8",
        "crs": str(profile["crs"]),
        "transform": transform,
        "nodata": 255,
        "compress": "deflate",
        "tiled": False,
    }
    with rasterio.open(path, "w", **write_profile) as ds:
        ds.write(observed.astype(np.uint8), 1)
        ds.set_band_description(1, "observed_surface_state")
        ds.write_colormap(1, colormap)
        ds.update_tags(**tags)

    checks: list[dict] = []
    with rasterio.open(path) as ds:
        read_back = ds.read(1)
        checks.append(
            {
                "name": "observed_geotiff_pixels_identical_to_task24_raster",
                "passed": bool(np.array_equal(read_back, observed)),
                "detail": f"{path.name}: {int((read_back != observed).sum())} differing pixels",
            }
        )
        checks.append(
            {
                "name": "observed_geotiff_on_frozen_grid",
                "passed": _grid_matches(ds, profile),
                "detail": f"{ds.crs} {ds.width}x{ds.height} {tuple(float(v) for v in tuple(ds.transform)[:6])}",
            }
        )
        checks.append(
            {
                "name": "observed_geotiff_band_description",
                "passed": list(ds.descriptions) == ["observed_surface_state"],
                "detail": f"descriptions={list(ds.descriptions)}",
            }
        )
        stored_colormap = ds.colormap(1)
        codes_match = all(stored_colormap.get(code) == colormap[code] for code in common.STATE_COLOURS)
        checks.append(
            {
                "name": "observed_geotiff_colormap_matches_legend",
                "passed": codes_match,
                "detail": "; ".join(
                    f"{code} -> rgba{stored_colormap.get(code)}" for code in sorted(common.STATE_COLOURS)
                ),
            }
        )
        checks.append(
            {
                "name": "observed_geotiff_tags",
                "passed": ds.tags().get("SOURCE_SHA256") == source_sha256
                and "NOT a six-class classification" in ds.tags().get("NOTE", ""),
                "detail": f"tags={sorted(ds.tags())}",
            }
        )
        grid = {
            "crs": ds.crs.to_string(),
            "width": int(ds.width),
            "height": int(ds.height),
            "transform": [float(v) for v in tuple(ds.transform)[:6]],
            "bounds": [float(v) for v in ds.bounds],
            "dtype": ds.dtypes[0],
            "nodata": 255,
            "band_descriptions": list(ds.descriptions),
            "block_shapes": [list(shape) for shape in ds.block_shapes],
        }

    record = _output_record(path, Path("."))
    details = {
        "record": record,
        "grid": grid,
        "colormap": {
            "entries": {
                str(code): {
                    "rgba": list(colormap[code]),
                    "hex": common.STATE_COLOURS[code],
                    "label": OBSERVED_LABELS[code],
                }
                for code in sorted(common.STATE_COLOURS)
            },
            "note": "Codes 1 and 2 carry the Map A legend colours (opaque alpha 255); code 0 is opaque; code 255 is nodata and stored transparent (alpha 0). Unused palette entries are (0, 0, 0, 0).",
        },
        "values_identical_to_source": True,
        "source_raster": inputs.OBSERVED_RASTER.as_posix(),
        "source_sha256": source_sha256,
        "tags": tags,
    }
    return details, checks


def _write_overview_geotiff(
    path: Path, layers: Mapping[str, np.ndarray], profile: Mapping[str, Any]
) -> tuple[dict, list[dict]]:
    """Write the Map B companion multi-band GeoTIFF (float32, 6 bands)."""
    transform = Affine(*[float(v) for v in profile["transform"]])
    observed = np.asarray(layers["observed_surface_state"])
    data = np.stack(
        [
            observed.astype(np.float32),
            np.asarray(layers["MNDWI"], dtype=np.float32),
            np.asarray(layers["NDVI"], dtype=np.float32),
            np.asarray(layers["VV_dB"], dtype=np.float32),
            np.asarray(layers["elevation_m"], dtype=np.float32),
            np.asarray(layers["optical_acquisitions"], dtype=np.float32),
        ],
        axis=0,
    )
    tags = {
        "AREA_OR_POINT": "Area",
        "TITLE": "Observed surface water and supporting features — Obubra pilot cell (OBU), Nigeria",
        "MAP_PRODUCT": "Task 26 — Map B companion raster (observed surface water + supported feature overview)",
        "CELL_ID": CELL_ID,
        "AOI": AOI_NAME,
        "DATA_PERIOD": DATA_PERIOD,
        "NOTE": MAP_B_NOTE,
        "BANDS": "1 observed_surface_state | 2 MNDWI | 3 NDVI | 4 VV_dB | 5 elevation_m | 6 optical_acquisitions",
        "UNITS": "1 code (1=observed_open_water, 2=observed_no_open_water) | 2 dimensionless | 3 dimensionless | 4 dB | 5 m above ellipsoid | 6 count (1-3)",
        "SOURCE_STACK": FEATURE_STACK.as_posix(),
        "SOURCE_OBSERVED": inputs.OBSERVED_RASTER.as_posix(),
        "SOURCE_SUPPORT": (PROCESSED_DIR / "observation_support_20m.tif").as_posix(),
        "GRID_NOTE": "437 x 575 px, 20 m x 20 m, EPSG:6933; frozen pilot lattice (Task 22).",
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    write_profile = {
        "driver": "GTiff",
        "height": int(profile["height"]),
        "width": int(profile["width"]),
        "count": len(OVERVIEW_BANDS),
        "dtype": "float32",
        "crs": str(profile["crs"]),
        "transform": transform,
        "nodata": float("nan"),
        "compress": "deflate",
        "predictor": 3,
        "tiled": False,
    }
    with rasterio.open(path, "w", **write_profile) as ds:
        ds.write(data)
        for index, name in enumerate(OVERVIEW_BANDS, start=1):
            ds.set_band_description(index, name)
        ds.update_tags(**tags)

    checks: list[dict] = []
    with rasterio.open(path) as ds:
        read_back = ds.read()
        checks.append(
            {
                "name": "overview_geotiff_band_descriptions",
                "passed": list(ds.descriptions) == list(OVERVIEW_BANDS),
                "detail": f"descriptions={list(ds.descriptions)}",
            }
        )
        checks.append(
            {
                "name": "overview_geotiff_on_frozen_grid",
                "passed": _grid_matches(ds, profile),
                "detail": f"{ds.crs} {ds.width}x{ds.height} {tuple(float(v) for v in tuple(ds.transform)[:6])}",
            }
        )
        checks.append(
            {
                "name": "overview_geotiff_dtype_float32_nodata_nan",
                "passed": set(ds.dtypes) == {"float32"} and ds.nodata is not None and bool(np.isnan(ds.nodata)),
                "detail": f"dtypes={sorted(set(ds.dtypes))} nodata={ds.nodata}",
            }
        )
        same = bool(np.array_equal(read_back, data, equal_nan=True))
        checks.append(
            {
                "name": "overview_geotiff_values_identical_to_sources",
                "passed": same,
                "detail": f"{path.name}: 6 bands x {int(profile['height'])} x {int(profile['width'])}",
            }
        )
        observed_back = read_back[0]
        checks.append(
            {
                "name": "overview_geotiff_observed_band_matches_raster_codes",
                "passed": bool(np.array_equal(observed_back, observed.astype(np.float32))),
                "detail": "band 1 observed_surface_state equals the Task 24 observed-state codes",
            }
        )
        grid = {
            "crs": ds.crs.to_string(),
            "width": int(ds.width),
            "height": int(ds.height),
            "transform": [float(v) for v in tuple(ds.transform)[:6]],
            "bounds": [float(v) for v in ds.bounds],
            "dtype": "float32",
            "nodata": "NaN",
            "band_descriptions": list(ds.descriptions),
            "block_shapes": [list(shape) for shape in ds.block_shapes],
        }

    details = {
        "record": _output_record(path, Path(".")),
        "grid": grid,
        "bands": list(OVERVIEW_BANDS),
        "band_units": {
            "observed_surface_state": "code (1=observed_open_water, 2=observed_no_open_water; float32 for stacking)",
            "MNDWI": "dimensionless",
            "NDVI": "dimensionless",
            "VV_dB": "dB (gamma-nought)",
            "elevation_m": "m above ellipsoid",
            "optical_acquisitions": "count (Sentinel-2 acquisitions per pixel, 1-3)",
        },
        "values_identical_to_sources": True,
        "note": MAP_B_NOTE,
        "tags": tags,
    }
    return details, checks


def _write_aoi_geojson(
    path: Path, aoi_bounds_wgs84: Sequence[float], profile: Mapping[str, Any]
) -> tuple[dict, list[dict]]:
    """Write the approved OBU AOI rectangle as WGS 84 GeoJSON."""
    west, south, east, north = (float(v) for v in aoi_bounds_wgs84)
    ring = [
        [west, south],
        [east, south],
        [east, north],
        [west, north],
        [west, south],
    ]
    aoi_pixels = int(profile["height"]) * int(profile["width"])
    feature_collection = {
        "type": "FeatureCollection",
        "name": f"{CELL_ID}_aoi_boundary",
        "crs_note": "WGS 84 (EPSG:4326) longitude/latitude degrees; RFC 7946 GeoJSON, no projected CRS member.",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "cell_id": CELL_ID,
                    "aoi": AOI_NAME,
                    "name": "OBU approved pilot AOI (axis-aligned WGS 84 bounds)",
                    "bounds_wgs84": [west, south, east, north],
                    "area_pixels": aoi_pixels,
                    "pixel_area_m2": inputs.PIXEL_AREA_M2,
                    "area_km2": round(aoi_pixels * inputs.PIXEL_AREA_M2 / 1_000_000.0, 6),
                    "grid_crs": str(profile["crs"]),
                    "grid_transform": [float(v) for v in profile["transform"]],
                    "grid_width": int(profile["width"]),
                    "grid_height": int(profile["height"]),
                    "resolution_m": float(abs(profile["transform"][0])),
                    "data_period": DATA_PERIOD,
                    "role": "Task 26 Map A/B/C study-area boundary companion",
                    "note": (
                        "Polygon is the approved axis-aligned WGS 84 AOI bounding box of the OBU pilot cell. "
                        "In EPSG:6933 the frozen 20 m lattice of 437 x 575 px covers the same AOI. "
                        "The AOI is the extent of the delivered pilot grid (no land/water boundary or administrative status implied)."
                    ),
                },
                "geometry": {"type": "Polygon", "coordinates": [ring]},
            }
        ],
    }
    text = json.dumps(feature_collection, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")

    loaded = json.loads(path.read_text(encoding="utf-8"))
    ring_back = loaded["features"][0]["geometry"]["coordinates"][0]
    checks: list[dict] = []
    checks.append(
        {
            "name": "aoi_geojson_ring_matches_approved_bounds",
            "passed": len(ring_back) == 5 and bool(
                np.allclose(np.asarray(ring_back), np.asarray(ring), rtol=0.0, atol=1e-12)
            ),
            "detail": f"bounds_wgs84=[{west}, {south}, {east}, {north}]",
        }
    )
    checks.append(
        {
            "name": "aoi_geojson_area_and_grid_metadata",
            "passed": loaded["features"][0]["properties"]["area_pixels"] == aoi_pixels
            and abs(loaded["features"][0]["properties"]["area_km2"] - 100.51) < 1e-6,
            "detail": f"area_pixels={aoi_pixels} area_km2={loaded['features'][0]['properties']['area_km2']}",
        }
    )
    details = {
        "record": _output_record(path, Path(".")),
        "bounds_wgs84": [west, south, east, north],
        "area_km2": loaded["features"][0]["properties"]["area_km2"],
        "crs": "EPSG:4326",
        "features": len(loaded["features"]),
    }
    return details, checks


# --------------------------------------------------------------------------
# Build orchestration
# --------------------------------------------------------------------------


def _check_legends(
    report: Mapping[str, Any],
    map_a: Mapping[str, Any],
    map_b: Mapping[str, Any],
    summary_rows: Sequence[Mapping[str, Any]],
) -> list[dict]:
    checks: list[dict] = []
    statistics = report["statistics"]
    raster_codes = sorted(int(code) for code in OBSERVED_LABELS)
    present_expected = {int(row["code"]): int(row["pixels"]) > 0 for row in statistics}

    legend_a = map_a["legend"]
    ok_a = (
        [int(row["code"]) for row in legend_a] == raster_codes
        and all(str(row["label"]) == OBSERVED_LABELS[row["code"]] for row in legend_a)
        and all(bool(row["present_in_raster"]) == present_expected[row["code"]] for row in legend_a)
        and all(
            row["pixels"] == next(r["pixels"] for r in statistics if int(r["code"]) == int(row["code"]))
            for row in legend_a
        )
    )
    checks.append(
        {
            "name": "map_A_legend_codes_and_counts_match_raster_statistics",
            "passed": bool(ok_a),
            "detail": "; ".join(
                f"{row['code']}={row['label']} present={row['present_in_raster']} px={row['pixels']}"
                for row in legend_a
            ),
        }
    )

    legend_b = map_b["legend"]["observed_surface_state"]
    ok_b = (
        [int(row["code"]) for row in legend_b] == raster_codes
        and all(str(row["label"]) == OBSERVED_LABELS[row["code"]] for row in legend_b)
        and all(bool(row["present_in_raster"]) == present_expected[row["code"]] for row in legend_b)
    )
    support_counts = {int(row["acquisitions"]): int(row["pixels"]) for row in map_b["legend"]["optical_acquisitions"]}
    summary_by_key = {str(row["key"]): row for row in summary_rows}
    ok_b = ok_b and [row["acquisitions"] for row in map_b["legend"]["optical_acquisitions"]] == [1, 2, 3]
    checks.append(
        {
            "name": "map_B_legend_matches_raster_codes_and_statistics",
            "passed": bool(ok_b),
            "detail": f"observed codes={[row['code'] for row in legend_b]}; optical counts={support_counts}",
        }
    )

    row_keys = [str(row["key"]) for row in summary_rows]
    expected_keys = ["MNDWI", "NDVI", "VV_dB", "elevation_m", "optical_acquisitions"]
    optical_row = summary_by_key.get("optical_acquisitions", {})
    optical_text = str(optical_row.get("value_counts", ""))
    ok_rows = (
        row_keys == expected_keys
        and optical_text == "1=40; 2=651; 3=250584"
        and int(optical_row.get("valid_pixels", 0)) == int(report["grid"]["aoi_pixels"])
    )
    checks.append(
        {
            "name": "map_B_feature_summary_rows_match_layers",
            "passed": bool(ok_rows),
            "detail": f"rows={row_keys}; optical value_counts={optical_text!r}",
        }
    )
    return checks


def build_map_products(
    root: str | Path = ".",
    *,
    output_dir: str | Path | None = None,
    dpi: int = DEFAULT_DPI,
    generated_on: str = DEFAULT_GENERATED_ON,
) -> dict:
    """Verify inputs, render Maps A/B/C and write GIS companions + manifest."""
    root_path = Path(root)
    report = verify_inputs(root_path)
    require_verified(report)

    out_dir = Path(output_dir) if output_dir is not None else OUTPUT_DIR
    if not out_dir.is_absolute():
        out_dir = root_path / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    observed, profile = _read_observed(root_path)
    layers, layer_sources, cross_checks = _read_layers(root_path, observed)
    summary_rows, display = overview_mod.summarise_layers(layers, in_aoi=observed != 255)

    # --- GIS companions ---------------------------------------------------
    observed_sha = sha256_file(root_path / inputs.OBSERVED_RASTER)
    observed_details, observed_checks = _write_observed_geotiff(
        out_dir / OBSERVED_GEOTIFF, observed, profile, source_sha256=observed_sha
    )
    observed_details["record"]["path"] = _relative_to_root(out_dir / OBSERVED_GEOTIFF, root_path)

    overview_details, overview_checks = _write_overview_geotiff(
        out_dir / OVERVIEW_GEOTIFF, layers, profile
    )
    overview_details["record"]["path"] = _relative_to_root(out_dir / OVERVIEW_GEOTIFF, root_path)

    aoi_details, aoi_checks = _write_aoi_geojson(
        out_dir / AOI_GEOJSON, report["aoi_bounds_wgs84"], profile
    )
    aoi_details["record"]["path"] = _relative_to_root(out_dir / AOI_GEOJSON, root_path)

    statistics_csv_text = statistics_to_csv_text(report["statistics"])
    observed_csv_path = out_dir / OBSERVED_CSV_OUT
    observed_csv_path.write_text(statistics_csv_text, encoding="utf-8", newline="\n")
    new_csv_rows = read_observed_statistics_csv(observed_csv_path)
    existing_csv_rows = read_observed_statistics_csv(root_path / OBSERVED_CSV)
    csv_problems = compare_statistics(new_csv_rows, report["statistics"]) + compare_statistics(
        new_csv_rows, existing_csv_rows
    )
    checks: list[dict] = [
        {
            "name": "observed_area_statistics_csv_matches_recomputed_and_task24_values",
            "passed": not csv_problems,
            "detail": (
                f"{OBSERVED_CSV_OUT} rows={len(new_csv_rows)} layer={STATE_LAYER}; "
                + ("rows match the recomputed raster statistics and the Task 24 CSV values exactly" if not csv_problems else "; ".join(csv_problems))
            ),
        }
    ]

    summary_csv_path = out_dir / FEATURE_SUMMARY_CSV
    summary_csv_path.write_text(
        overview_mod.summary_statistics_csv_text(summary_rows), encoding="utf-8", newline="\n"
    )

    # --- Map sheets -------------------------------------------------------
    map_a = observed_mod.write_observed_map(
        observed=observed,
        profile=profile,
        statistics=report["statistics"],
        aoi_bounds_wgs84=report["aoi_bounds_wgs84"],
        output_png=out_dir / MAP_FILES["A"]["png"],
        output_pdf=out_dir / MAP_FILES["A"]["pdf"],
        dpi=dpi,
        generated_on=generated_on,
    )
    map_b = overview_mod.write_overview_map(
        layers=layers,
        profile=profile,
        aoi_bounds_wgs84=report["aoi_bounds_wgs84"],
        statistics=report["statistics"],
        output_png=out_dir / MAP_FILES["B"]["png"],
        output_pdf=out_dir / MAP_FILES["B"]["pdf"],
        dpi=dpi,
        generated_on=generated_on,
        summary_rows=summary_rows,
    )
    map_c = location_mod.write_location_map(
        aoi_bounds_wgs84=report["aoi_bounds_wgs84"],
        output_png=out_dir / MAP_FILES["C"]["png"],
        output_pdf=out_dir / MAP_FILES["C"]["pdf"],
        dpi=dpi,
        generated_on=generated_on,
    )
    for rendered in (map_a, map_b, map_c):
        rendered["png"] = _normalise_file_record(rendered["png"], root_path)
        if rendered.get("pdf"):
            rendered["pdf"] = _normalise_file_record(rendered["pdf"], root_path)

    checks.extend(cross_checks)
    checks.extend(observed_checks)
    checks.extend(overview_checks)
    checks.extend(aoi_checks)
    checks.extend(_check_legends(report, map_a, map_b, summary_rows))

    # --- Manifest ---------------------------------------------------------
    def _with_role(rendered: dict, key: str) -> dict:
        sheet = dict(rendered)
        sheet["role"] = MAP_FILES[key]["role"]
        sheet["files"] = {"png": rendered["png"], "pdf": rendered["pdf"]}
        for field in ("png", "pdf", "png_dpi"):
            sheet.pop(field, None)
        sheet["dpi"] = int(dpi)
        return sheet

    limitations = list(report.get("limitations") or [])
    limitations.extend(
        [
            "Map A shows observed 2018 dry-season surface water only; it is not a six-class ecosystem classification.",
            "Map B panels are existing observed or computed Task 22/24 layers shown as context only; the Task 24 supervised fit was refused and no validated classification, accuracy value or permanence product exists.",
            "Map C is a location reference built from Natural Earth v5.1.2 generalised geometry; boundaries and names are cartographic reference only and carry no surface-water data.",
            "Sentinel-1 geolocation co-registration uncertainty up to ±3 px (about 60 m) and C-band sub-canopy limits apply to the observed-state layer.",
            "Single-cell pilot (OBU, 100.510 km², one dry-season window): no national or regional inference is supported.",
        ]
    )

    manifest: dict[str, Any] = {
        "schema_version": "1.0",
        "task": "Task 26 — Produce the First Freshwater Research Maps",
        "cell_id": CELL_ID,
        "aoi": AOI_NAME,
        "generated_on": generated_on,
        "tool": "pilot.cartography.run",
        "software": _versions(),
        "statement": (
            "Observed 2018 dry-season surface-water map products for the OBU pilot cell. "
            "No acquisition, reprocessing or classification was performed; all inputs were re-verified by SHA-256."
        ),
        "inputs_verification": {
            "passed": bool(report["passed"]),
            "checks_passed": sum(1 for item in report["checks"] if item["passed"]),
            "checks_total": len(report["checks"]),
            "classification_manifest": {
                "path": inputs.CLASSIFICATION_MANIFEST.as_posix(),
                "sha256": report.get("task24_manifest_sha256"),
            },
            "stack_manifest": {
                "path": inputs.STACK_MANIFEST.as_posix(),
                "sha256": report.get("task22_stack_manifest_sha256"),
            },
            "inputs": report["inputs"],
            "observed_raster": {
                "path": inputs.OBSERVED_RASTER.as_posix(),
                "sha256": observed_sha,
                "size_bytes": int((root_path / inputs.OBSERVED_RASTER).stat().st_size),
            },
            "statistics_match_task24_csv": bool(report["statistics_match_task24_csv"]),
            "classification_fit_permitted": report.get("classification_fit_permitted"),
            "raster_grids_on_frozen_lattice": all(
                item["on_frozen_grid"] for item in (report.get("raster_grids") or {}).values()
            ),
        },
        "grid": {
            "crs": report["grid"]["crs"],
            "width": report["grid"]["width"],
            "height": report["grid"]["height"],
            "resolution_m": report["grid"]["resolution_m"],
            "transform": report["grid"]["transform"],
            "bounds_projected": profile["bounds"],
            "aoi_pixels": report["grid"]["aoi_pixels"],
            "aoi_area_km2": report["aoi_area_km2"],
            "pixel_area_m2": inputs.PIXEL_AREA_M2,
            "aoi_bounds_wgs84": report["aoi_bounds_wgs84"],
            "data_period": DATA_PERIOD,
        },
        "map_products": {
            "A": _with_role(map_a, "A"),
            "B": _with_role(map_b, "B"),
            "C": _with_role(map_c, "C"),
        },
        "gis_outputs": {
            "observed_surface_water_geotiff": observed_details,
            "feature_overview_geotiff": overview_details,
            "aoi_boundary_geojson": aoi_details,
            "observed_area_statistics_csv": {
                "record": _output_record(observed_csv_path, root_path),
                "layer": STATE_LAYER,
                "rows": report["statistics"],
                "schema": list(inputs.CSV_FIELDS),
                "matches_task24_csv_values": True,
                "task24_source_csv": {
                    "path": inputs.OBSERVED_CSV.as_posix(),
                    "sha256": sha256_file(root_path / inputs.OBSERVED_CSV),
                },
            },
            "map_B_feature_summary_statistics_csv": {
                "record": _output_record(summary_csv_path, root_path),
                "rows": [dict(row) for row in summary_rows],
                "value_counts_optical_acquisitions": display["optical_acquisitions"]["counts"],
            },
        },
        "observed_statistics": report["statistics"],
        "obs_counts": report["counts"],
        "layer_sources": layer_sources,
        "natural_earth": {
            "provenance_path": map_c["assets"]["provenance_path"],
            "provenance_sha256": map_c["assets"]["provenance_sha256"],
            "dataset": map_c["assets"]["dataset"],
            "version": map_c["assets"]["version"],
            "license": map_c["assets"]["license"],
            "assets": map_c["assets"]["assets"],
            "all_verified": map_c["assets"]["all_verified"],
        },
        "limitations": limitations,
        "checks": checks,
        "all_checks_passed": all(bool(item["passed"]) for item in checks),
    }
    if not manifest["all_checks_passed"]:
        failed = [item["name"] for item in checks if not item["passed"]]
        raise MapBuildError("Post-write verification failed: " + ", ".join(failed))

    manifest_path = out_dir / MANIFEST_NAME
    manifest_text = json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    manifest_path.write_text(manifest_text, encoding="utf-8", newline="\n")
    manifest["manifest_record"] = _output_record(manifest_path, root_path)
    return manifest


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build the Task 26 pilot map products (Maps A/B/C + GIS companions + manifest)."
    )
    parser.add_argument("--root", default=".", help="Repository root (default: current directory).")
    parser.add_argument(
        "--output-dir",
        default=None,
        help=f"Output directory relative to --root (default: {OUTPUT_DIR.as_posix()}).",
    )
    parser.add_argument("--dpi", type=int, default=DEFAULT_DPI, help="PNG resolution in dpi (default: 300).")
    parser.add_argument(
        "--generated-on", default=DEFAULT_GENERATED_ON, help="Map date label (default: today's task date)."
    )
    args = parser.parse_args(argv)
    try:
        manifest = build_map_products(
            args.root, output_dir=args.output_dir, dpi=args.dpi, generated_on=args.generated_on
        )
    except (MapInputError, MapBuildError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    out_dir = (Path(args.root) / (args.output_dir or OUTPUT_DIR)).resolve()
    print(f"Task 26 map products written to {out_dir}")
    for key in ("A", "B", "C"):
        sheet = manifest["map_products"][key]
        print(f"  Map {key}: {sheet['files']['png']['path']} ({sheet['files']['png']['size_bytes']:,} B)")
        print(f"         {sheet['files']['pdf']['path']} ({sheet['files']['pdf']['size_bytes']:,} B)")
    for key, value in manifest["gis_outputs"].items():
        print(f"  {key}: {value['record']['path']} ({value['record']['size_bytes']:,} B)")
    print(f"  manifest: {manifest['manifest_record']['path']}")
    print(
        f"Checks: {sum(1 for c in manifest['checks'] if c['passed'])}/{len(manifest['checks'])} passed; "
        f"input verification {manifest['inputs_verification']['checks_passed']}/"
        f"{manifest['inputs_verification']['checks_total']} passed"
    )
    for row in manifest["observed_statistics"]:
        print(
            f"  code {row['code']:>3} {row['label']}: {row['pixels']:,} px = "
            f"{row['area_km2']:.4f} km² ({row['fraction_of_layer'] * 100:.2f} %)"
        )
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI entry point
    raise SystemExit(main())
