"""Checks for the Task 26 pilot map products (Maps A/B/C + GIS companions).

The map products are committed under ``outputs/maps/PILOT-OBU-2018-DRY/`` so
most checks run on any checkout.  Rendering needs ``matplotlib``; on an
interpreter without it (the system Python) the suite reports a clean skip and
the rendered-output checks are exercised by the project virtualenv instead.
Checks that compare against the processed inputs under the gitignored
``data/`` directory skip cleanly when that directory is absent.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import Affine

from pilot.cartography import inputs as carto_inputs
from pilot.cartography import run as carto_run

try:  # pragma: no cover - environment dependent
    import matplotlib  # noqa: F401

    HAVE_MATPLOTLIB = True
except Exception:  # pragma: no cover - environment dependent
    HAVE_MATPLOTLIB = False

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / carto_inputs.OUTPUT_DIR
MANIFEST_PATH = OUT_DIR / carto_run.MANIFEST_NAME
HAVE_OUTPUTS = MANIFEST_PATH.is_file()
OBSERVED_SOURCE = REPO_ROOT / carto_inputs.OBSERVED_RASTER
OBSERVED_CSV_SOURCE = REPO_ROOT / carto_inputs.OBSERVED_CSV
FEATURE_STACK_SOURCE = REPO_ROOT / carto_inputs.FEATURE_STACK
SUPPORT_SOURCE = REPO_ROOT / "data/processed/PILOT-OBU-2018-DRY/observation_support_20m.tif"
HAVE_DATA = (
    OBSERVED_SOURCE.is_file()
    and OBSERVED_CSV_SOURCE.is_file()
    and FEATURE_STACK_SOURCE.is_file()
)

FROZEN_TRANSFORM = (20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)
FROZEN_BOUNDS = (799360.0, 768480.0, 808100.0, 779980.0)
AOI_BOUNDS_WGS84 = [8.284757, 6.034714, 8.375235, 6.125283]
EXPECTED_COUNTS = {1: 18643, 2: 232632}
EXPECTED_PIXELS = {0: 0, 1: 18643, 2: 232632, 255: 0}
EXPECTED_LABELS = {
    0: "unsupported_observation",
    1: "observed_open_water",
    2: "observed_no_open_water",
    255: "outside_aoi",
}
EXPECTED_COLOURS = {
    0: (200, 85, 61, 255),
    1: (31, 111, 180, 255),
    2: (230, 224, 205, 255),
    255: (255, 255, 255, 0),
}
EXPECTED_FILES = {
    "map_A_observed_dry_surface_water.png",
    "map_A_observed_dry_surface_water.pdf",
    "map_B_surface_water_feature_overview.png",
    "map_B_surface_water_feature_overview.pdf",
    "map_B_feature_overview_20m.tif",
    "map_C_nigeria_study_area_location.png",
    "map_C_nigeria_study_area_location.pdf",
    "observed_dry_surface_water_20m.tif",
    "PILOT-OBU-2018-DRY_aoi_boundary.geojson",
    "observed_dry_surface_water_area_statistics.csv",
    "map_B_feature_summary_statistics.csv",
    "map_products_manifest.json",
}
EXPECTED_PNG_SIZES = {
    "A": (3780, 3120),
    "B": (4440, 3720),
    "C": (4200, 3060),
}
REQUIRED_CHECKS = {
    "observed_geotiff_on_frozen_grid",
    "observed_geotiff_pixels_identical_to_task24_raster",
    "observed_geotiff_colormap_matches_legend",
    "overview_geotiff_on_frozen_grid",
    "overview_geotiff_values_identical_to_sources",
    "overview_geotiff_observed_band_matches_raster_codes",
    "aoi_geojson_ring_matches_approved_bounds",
    "map_A_legend_codes_and_counts_match_raster_statistics",
    "map_B_legend_matches_raster_codes_and_statistics",
    "map_B_feature_summary_rows_match_layers",
    "observed_area_statistics_csv_matches_recomputed_and_task24_values",
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _png_header(path: Path) -> tuple[int, int, float]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise AssertionError(f"{path.name} is not a PNG file")
    width, height = struct.unpack(">II", data[16:24])
    index = data.find(b"pHYs")
    dpi = 0.0
    if index > 0:
        ppm_x, _ppm_y, _unit = struct.unpack(">IIB", data[index + 4 : index + 13])
        dpi = ppm_x * 0.0254
    return width, height, dpi


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@unittest.skipUnless(HAVE_OUTPUTS, "Task 26 map products have not been generated")
class OutputPresenceTests(unittest.TestCase):
    def test_all_map_products_exist_and_are_non_empty(self) -> None:
        names = {p.name for p in OUT_DIR.iterdir() if p.is_file()}
        self.assertEqual(names, EXPECTED_FILES)
        for name in sorted(EXPECTED_FILES):
            self.assertGreater((OUT_DIR / name).stat().st_size, 100, name)

    def test_manifest_records_every_output_hash_and_size(self) -> None:
        manifest = _load_manifest()
        self.assertEqual(manifest["schema_version"], "1.0")
        self.assertEqual(manifest["cell_id"], "PILOT-OBU-2018-DRY")
        self.assertEqual(manifest["aoi"], "OBU")
        self.assertEqual(manifest["tool"], "pilot.cartography.run")
        self.assertEqual(manifest["generated_on"], carto_run.DEFAULT_GENERATED_ON)
        self.assertRegex(manifest["generated_on"], r"^\d{4}-\d{2}-\d{2}$")

        recorded: set[str] = set()
        for key in ("A", "B", "C"):
            sheet = manifest["map_products"][key]
            for kind in ("png", "pdf"):
                record = sheet["files"][kind]
                path = REPO_ROOT / record["path"]
                self.assertEqual(path.parent.resolve(), OUT_DIR.resolve())
                self.assertTrue(path.is_file(), record["path"])
                self.assertEqual(path.stat().st_size, record["size_bytes"])
                self.assertEqual(_sha256(path), record["sha256"])
                recorded.add(path.name)
        for name, item in manifest["gis_outputs"].items():
            record = item["record"]
            path = REPO_ROOT / record["path"]
            self.assertEqual(path.parent.resolve(), OUT_DIR.resolve())
            self.assertTrue(path.is_file(), name)
            self.assertEqual(path.stat().st_size, record["size_bytes"], name)
            self.assertEqual(_sha256(path), record["sha256"], name)
            recorded.add(path.name)
        self.assertEqual(recorded, EXPECTED_FILES - {"map_products_manifest.json"})

    def test_manifest_checks_all_pass(self) -> None:
        manifest = _load_manifest()
        self.assertIs(manifest["all_checks_passed"], True)
        checks = manifest["checks"]
        self.assertGreaterEqual(len(checks), 19)
        for check in checks:
            self.assertIs(check["passed"], True, check["name"])
            self.assertTrue(check["name"])
        names = {check["name"] for check in checks}
        self.assertTrue(REQUIRED_CHECKS.issubset(names), sorted(REQUIRED_CHECKS - names))
        verification = manifest["inputs_verification"]
        self.assertIs(verification["passed"], True)
        self.assertEqual(verification["checks_passed"], verification["checks_total"])
        self.assertEqual(verification["checks_passed"], 45)
        self.assertIs(verification["statistics_match_task24_csv"], True)
        self.assertIs(verification["classification_fit_permitted"], False)
        self.assertIs(verification["raster_grids_on_frozen_lattice"], True)


@unittest.skipUnless(HAVE_OUTPUTS, "Task 26 map products have not been generated")
class MapSheetTests(unittest.TestCase):
    def test_png_resolution_and_dpi(self) -> None:
        manifest = _load_manifest()
        for key, expected_size in EXPECTED_PNG_SIZES.items():
            sheet = manifest["map_products"][key]
            self.assertEqual(sheet["dpi"], 300)
            path = REPO_ROOT / sheet["files"]["png"]["path"]
            width, height, dpi = _png_header(path)
            self.assertEqual((width, height), expected_size, key)
            self.assertAlmostEqual(dpi, 300.0, delta=0.2, msg=key)

    def test_pdf_files_are_real_pdf_documents(self) -> None:
        manifest = _load_manifest()
        for key in ("A", "B", "C"):
            sheet = manifest["map_products"][key]
            path = REPO_ROOT / sheet["files"]["pdf"]["path"]
            data = path.read_bytes()
            self.assertTrue(data.startswith(b"%PDF-"), key)
            self.assertIn(b"%%EOF", data[-64:], key)
            self.assertGreater(len(data), 10_000, key)

    def test_titles_and_labels_carry_the_required_qualifications(self) -> None:
        manifest = _load_manifest()
        a, b, c = (manifest["map_products"][k] for k in ("A", "B", "C"))
        self.assertIn("Observed dry-season surface water", a["title"])
        self.assertIn("NOT A SIX-CLASS CLASSIFICATION", a["kicker"])
        self.assertIn("data period 2018-01-01 to 2018-03-31", a["subtitle"])
        self.assertIn("20 m grid, EPSG:6933", a["subtitle"])
        self.assertIs(a["north_arrow"], True)
        self.assertEqual(a["scale_bar"]["label"], "2 km")
        self.assertEqual(a["scale_bar"]["kind"], "projected_metres")
        self.assertEqual(a["crs"], "EPSG:6933")
        self.assertEqual(a["extent_projected"], list(FROZEN_BOUNDS))
        self.assertEqual(a["extent_wgs84"], AOI_BOUNDS_WGS84)
        self.assertEqual(a["data_period"], "2018-01-01 to 2018-03-31 (dry season, inclusive)")
        self.assertTrue(any("not a six-class" in note.lower() for note in a["notes"]))

        self.assertIn("Observed surface water", b["title"])
        self.assertIn("SUPPORTED DATA ONLY", b["kicker"])
        self.assertIn("not a classification", b["subtitle"])
        self.assertIs(b["north_arrow"], True)
        self.assertEqual(b["scale_bar"]["label"], "2 km")
        self.assertEqual(
            b["panels"],
            ["observed_surface_state", "MNDWI", "NDVI", "VV_dB", "elevation_m", "optical_acquisitions"],
        )

        self.assertIn("Study-area location", c["title"])
        self.assertIn("LOCATION REFERENCE ONLY", c["kicker"])
        self.assertIs(c["location_reference_only"], True)
        self.assertIs(c["surface_water_data_shown"], False)
        self.assertIsNone(c["data_period"])
        self.assertEqual(c["crs"], "EPSG:4326")
        self.assertEqual(c["aoi_bounds_wgs84"], AOI_BOUNDS_WGS84)
        self.assertEqual(
            set(c["panels"]), {"africa", "nigeria", "cross_river"}
        )
        for panel in c["panels"].values():
            self.assertIs(panel["north_arrow"], True)
            self.assertIn("scale_bar", panel)
            self.assertIn("graticule", panel)

    def test_limitations_state_scope_and_data_limits(self) -> None:
        manifest = _load_manifest()
        joined = " ".join(manifest["limitations"])
        for phrase in (
            "not a six-class ecosystem classification",
            "no validated classification",
            "location reference",
            "100.510 km",
            "no national or regional inference",
        ):
            self.assertIn(phrase, joined)

    def test_map_a_legend_matches_raster_codes_exactly(self) -> None:
        manifest = _load_manifest()
        legend = manifest["map_products"]["A"]["legend"]
        self.assertEqual([entry["code"] for entry in legend], [0, 1, 2, 255])
        with rasterio.open(OUT_DIR / carto_run.OBSERVED_GEOTIFF) as ds:
            data = ds.read(1)
            colormap = ds.colormap(1)
        for entry in legend:
            code = entry["code"]
            self.assertEqual(entry["label"], EXPECTED_LABELS[code])
            self.assertEqual(int(entry["pixels"]), EXPECTED_PIXELS[code])
            self.assertEqual(int(entry["pixels"]), int(np.count_nonzero(data == code)))
            expected_present = EXPECTED_PIXELS[code] > 0
            self.assertIs(entry["present_in_raster"], expected_present)
            self.assertEqual(tuple(colormap[code]), EXPECTED_COLOURS[code])
            self.assertEqual(entry["colour_hex"], "#%02x%02x%02x" % EXPECTED_COLOURS[code][:3])
        statistics = manifest["observed_statistics"]
        self.assertEqual([row["code"] for row in statistics], [0, 1, 2, 255])
        self.assertEqual(manifest["obs_counts"], {str(k): v for k, v in EXPECTED_PIXELS.items()})
        self.assertTrue(any("not a six-class" in note.lower() for note in manifest["map_products"]["A"]["notes"]))

    def test_map_b_legend_matches_raster_codes_exactly(self) -> None:
        manifest = _load_manifest()
        legend = manifest["map_products"]["B"]["legend"]
        stated = legend["observed_surface_state"]
        self.assertEqual([entry["code"] for entry in stated], [0, 1, 2, 255])
        for entry in stated:
            code = entry["code"]
            self.assertEqual(entry["label"], EXPECTED_LABELS[code])
            self.assertEqual(int(entry["pixels"]), EXPECTED_PIXELS[code])
            self.assertEqual(
                entry["colour_hex"],
                "#%02x%02x%02x" % EXPECTED_COLOURS[code][:3],
            )
        continuous = legend["continuous"]
        self.assertEqual(set(continuous), {"MNDWI", "NDVI", "VV_dB", "elevation_m"})
        for key, entry in continuous.items():
            self.assertLess(entry["vmin_display"], entry["vmax_display"], key)
            self.assertIn(entry["stretch"], ("robust", "full"), key)
            self.assertTrue(entry["cmap"], key)
        optical = legend["optical_acquisitions"]
        self.assertEqual(
            [(entry["acquisitions"], entry["pixels"]) for entry in optical],
            [(1, 40), (2, 651), (3, 250_584)],
        )
        for entry in optical:
            self.assertRegex(entry["colour_hex"], r"^#[0-9a-f]{6}$")


@unittest.skipUnless(HAVE_OUTPUTS, "Task 26 map products have not been generated")
class GeoTiffAndGeoJsonTests(unittest.TestCase):
    def test_observed_geotiff_is_on_the_frozen_grid_with_exact_codes(self) -> None:
        manifest = _load_manifest()
        path = OUT_DIR / carto_run.OBSERVED_GEOTIFF
        with rasterio.open(path) as ds:
            self.assertEqual(ds.crs.to_epsg(), 6933)
            self.assertEqual((ds.width, ds.height), (437, 575))
            self.assertEqual(tuple(ds.transform)[:6], FROZEN_TRANSFORM)
            self.assertEqual(tuple(ds.bounds), FROZEN_BOUNDS)
            self.assertEqual(ds.count, 1)
            self.assertEqual(ds.dtypes, ("uint8",))
            self.assertEqual(ds.nodata, 255)
            self.assertEqual(ds.descriptions, ("observed_surface_state",))
            self.assertEqual(ds.tags()["LAYER"], carto_inputs.STATE_LAYER)
            self.assertEqual(ds.tags()["CELL_ID"], "PILOT-OBU-2018-DRY")
            self.assertIn("NOT a six-class classification", ds.tags()["NOTE"])
            self.assertIn("observed dry-season surface water", ds.tags()["MAP_PRODUCT"])
            self.assertEqual(ds.tags()["SOURCE_SHA256"], manifest["gis_outputs"]["observed_surface_water_geotiff"]["source_sha256"])
            colormap = ds.colormap(1)
            for code, rgba in EXPECTED_COLOURS.items():
                self.assertEqual(tuple(colormap[code]), rgba, code)
            data = ds.read(1)
        codes, counts = np.unique(data, return_counts=True)
        self.assertEqual(dict(zip(codes.tolist(), counts.tolist())), EXPECTED_COUNTS)
        self.assertEqual(int(data.size), 251_275)
        self.assertIs(manifest["gis_outputs"]["observed_surface_water_geotiff"]["values_identical_to_source"], True)

        if OBSERVED_SOURCE.is_file():
            with rasterio.open(OBSERVED_SOURCE) as source:
                source_data = source.read(1)
                self.assertEqual(source.crs.to_epsg(), 6933)
                self.assertEqual(tuple(source.transform)[:6], FROZEN_TRANSFORM)
            self.assertTrue(np.array_equal(data, source_data))
            self.assertEqual(
                manifest["gis_outputs"]["observed_surface_water_geotiff"]["source_sha256"],
                _sha256(OBSERVED_SOURCE),
            )

    def test_feature_overview_geotiff_bands_and_grid(self) -> None:
        manifest = _load_manifest()
        path = OUT_DIR / carto_run.OVERVIEW_GEOTIFF
        expected_bands = list(carto_run.OVERVIEW_BANDS)
        with rasterio.open(path) as ds:
            self.assertEqual(ds.crs.to_epsg(), 6933)
            self.assertEqual((ds.width, ds.height), (437, 575))
            self.assertEqual(tuple(ds.transform)[:6], FROZEN_TRANSFORM)
            self.assertEqual(tuple(ds.bounds), FROZEN_BOUNDS)
            self.assertEqual(ds.count, len(expected_bands))
            self.assertEqual(list(ds.descriptions), expected_bands)
            self.assertEqual(set(ds.dtypes), {"float32"})
            self.assertTrue(math.isnan(ds.nodata))
            self.assertIn("NOT a validated classification", ds.tags()["NOTE"])
            self.assertEqual(ds.tags()["CELL_ID"], "PILOT-OBU-2018-DRY")
            bands = ds.read()
            self.assertTrue(np.isfinite(bands).all())
            observed_band = bands[0]
            self.assertTrue(np.array_equal(observed_band, observed_band.astype(np.int32).astype(np.float32)))
            values, counts = np.unique(observed_band, return_counts=True)
            self.assertEqual(
                {int(k): int(v) for k, v in zip(values, counts)}, EXPECTED_COUNTS
            )
            optical_band = bands[expected_bands.index("optical_acquisitions")]
            opt_values, opt_counts = np.unique(optical_band, return_counts=True)
            self.assertEqual(
                {int(round(k)): int(v) for k, v in zip(opt_values, opt_counts)},
                {1: 40, 2: 651, 3: 250_584},
            )
        self.assertIs(manifest["gis_outputs"]["feature_overview_geotiff"]["values_identical_to_sources"], True)
        for band_name, stats in (
            ("MNDWI", (-0.6194, 0.2110, -0.3720)),
            ("NDVI", (-0.1051, 0.5917, 0.3261)),
            ("VV_dB", (-39.3158, 19.9160, -10.8885)),
            ("elevation_m", (34.3008, 136.3888, 53.3217)),
        ):
            row = next(r for r in manifest["map_products"]["B"]["feature_summary_rows"] if r["key"] == band_name)
            self.assertAlmostEqual(row["min"], stats[0], places=4)
            self.assertAlmostEqual(row["max"], stats[1], places=4)
            self.assertAlmostEqual(row["mean"], stats[2], places=4)
            self.assertEqual(row["valid_pixels"], 251_275)

        if FEATURE_STACK_SOURCE.is_file():
            from pilot.classification.features import FEATURE_COLUMNS

            with rasterio.open(FEATURE_STACK_SOURCE) as stack_ds:
                stack = stack_ds.read()
            for band_name in ("MNDWI", "NDVI", "VV_dB", "elevation_m"):
                index = list(FEATURE_COLUMNS).index(band_name)
                self.assertTrue(
                    np.array_equal(bands[expected_bands.index(band_name)], stack[index]),
                    band_name,
                )
        if SUPPORT_SOURCE.is_file():
            with rasterio.open(SUPPORT_SOURCE) as support_ds:
                self.assertTrue(np.array_equal(optical_band, support_ds.read(1)))

    def test_aoi_boundary_geojson(self) -> None:
        path = OUT_DIR / carto_run.AOI_GEOJSON
        doc = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(doc["type"], "FeatureCollection")
        self.assertEqual(len(doc["features"]), 1)
        feature = doc["features"][0]
        self.assertEqual(feature["type"], "Feature")
        geometry = feature["geometry"]
        self.assertEqual(geometry["type"], "Polygon")
        rings = geometry["coordinates"]
        self.assertEqual(len(rings), 1)
        ring = rings[0]
        self.assertEqual(len(ring), 5)
        self.assertEqual(ring[0], ring[-1])
        xs = [pt[0] for pt in ring]
        ys = [pt[1] for pt in ring]
        self.assertEqual([min(xs), min(ys), max(xs), max(ys)], AOI_BOUNDS_WGS84)
        props = feature["properties"]
        self.assertEqual(props["aoi"], "OBU")
        self.assertEqual(props["cell_id"], "PILOT-OBU-2018-DRY")
        self.assertEqual(props["area_pixels"], 251_275)
        self.assertEqual(props["area_km2"], 100.51)
        self.assertEqual(props["grid_width"], 437)
        self.assertEqual(props["grid_height"], 575)
        self.assertEqual(props["grid_transform"], list(FROZEN_TRANSFORM))
        self.assertEqual(props["bounds_wgs84"], AOI_BOUNDS_WGS84)
        self.assertNotIn("crs", doc)  # RFC 7946: WGS 84 is implicit


@unittest.skipUnless(HAVE_OUTPUTS, "Task 26 map products have not been generated")
class StatisticsTests(unittest.TestCase):
    def test_observed_area_statistics_csv(self) -> None:
        manifest = _load_manifest()
        path = OUT_DIR / carto_run.OBSERVED_CSV_OUT
        raw = path.read_bytes()
        self.assertNotIn(b"\r\n", raw)
        self.assertTrue(raw.endswith(b"\n"))
        rows = _read_csv_rows(path)
        self.assertEqual(
            list(rows[0].keys()),
            ["layer", "code", "label", "pixels", "area_m2", "area_km2", "fraction_of_layer"],
        )
        self.assertEqual([int(r["code"]) for r in rows], [0, 1, 2, 255])
        total_pixels = sum(int(r["pixels"]) for r in rows)
        self.assertEqual(total_pixels, 251_275)
        for row in rows:
            code = int(row["code"])
            self.assertEqual(row["layer"], carto_inputs.STATE_LAYER)
            self.assertEqual(row["label"], EXPECTED_LABELS[code])
            pixels = int(row["pixels"])
            self.assertEqual(pixels, EXPECTED_PIXELS[code])
            area_m2 = float(row["area_m2"])
            area_km2 = float(row["area_km2"])
            fraction = float(row["fraction_of_layer"])
            self.assertAlmostEqual(area_m2, pixels * 400.0, places=6)
            self.assertAlmostEqual(area_km2, area_m2 / 1_000_000.0, places=9)
            self.assertAlmostEqual(fraction, pixels / total_pixels, places=12)
        by_code = {int(r["code"]): r for r in rows}
        self.assertAlmostEqual(float(by_code[1]["area_km2"]), 7.4572, places=6)
        self.assertAlmostEqual(float(by_code[2]["area_km2"]), 93.0528, places=6)
        self.assertAlmostEqual(
            float(by_code[1]["fraction_of_layer"]) + float(by_code[2]["fraction_of_layer"]),
            1.0,
            places=12,
        )
        self.assertAlmostEqual(
            float(by_code[1]["area_km2"]) + float(by_code[2]["area_km2"]), 100.51, places=6
        )
        manifest_rows = manifest["gis_outputs"]["observed_area_statistics_csv"]["rows"]
        self.assertEqual(len(manifest_rows), 4)
        for row, mrow in zip(rows, manifest_rows):
            self.assertEqual(int(row["code"]), mrow["code"])
            self.assertEqual(int(row["pixels"]), mrow["pixels"])
            self.assertEqual(row["label"], mrow["label"])

        # Recompute from the delivered GeoTIFF itself.
        with rasterio.open(OUT_DIR / carto_run.OBSERVED_GEOTIFF) as ds:
            data = ds.read(1)
        for row in rows:
            self.assertEqual(int(row["pixels"]), int(np.count_nonzero(data == int(row["code"]))))

        if OBSERVED_CSV_SOURCE.is_file():
            new_rows = carto_inputs.read_observed_statistics_csv(path)
            source_rows = carto_inputs.read_observed_statistics_csv(OBSERVED_CSV_SOURCE)
            self.assertEqual(new_rows, source_rows)
            self.assertEqual(carto_inputs.compare_statistics(new_rows, source_rows), [])
            self.assertIs(manifest["gis_outputs"]["observed_area_statistics_csv"]["matches_task24_csv_values"], True)

    def test_feature_summary_statistics_csv(self) -> None:
        manifest = _load_manifest()
        path = OUT_DIR / carto_run.FEATURE_SUMMARY_CSV
        raw = path.read_bytes()
        self.assertNotIn(b"\r\n", raw)
        rows = _read_csv_rows(path)
        self.assertEqual(
            list(rows[0].keys()),
            [
                "key",
                "band",
                "units",
                "source_layer",
                "displayed_as",
                "stretch",
                "min",
                "p02",
                "median",
                "p98",
                "max",
                "mean",
                "valid_pixels",
                "value_counts",
            ],
        )
        self.assertEqual(
            [r["key"] for r in rows],
            ["MNDWI", "NDVI", "VV_dB", "elevation_m", "optical_acquisitions"],
        )
        for row in rows:
            self.assertEqual(int(row["valid_pixels"]), 251_275)
            values = [float(row[k]) for k in ("min", "p02", "median", "p98", "max")]
            self.assertEqual(values, sorted(values), row["key"])
            self.assertLessEqual(float(row["min"]), float(row["mean"]), row["key"])
            self.assertLessEqual(float(row["mean"]), float(row["max"]), row["key"])
        optical = rows[-1]
        self.assertEqual(optical["value_counts"], "1=40; 2=651; 3=250584")
        manifest_rows = manifest["gis_outputs"]["map_B_feature_summary_statistics_csv"]["rows"]
        self.assertEqual(len(manifest_rows), len(rows))
        for row, mrow in zip(rows, manifest_rows):
            self.assertEqual(row["key"], mrow["key"])
            self.assertEqual(row["value_counts"], mrow["value_counts"])
            for key in ("min", "p02", "median", "p98", "max", "mean"):
                self.assertAlmostEqual(float(row[key]), mrow[key], places=6)
        self.assertEqual(
            manifest["gis_outputs"]["map_B_feature_summary_statistics_csv"]["value_counts_optical_acquisitions"],
            {"1": 40, "2": 651, "3": 250584},
        )


@unittest.skipUnless(HAVE_DATA, "processed inputs under data/ are not present in this checkout")
class InputVerificationTests(unittest.TestCase):
    def test_verify_inputs_passes_and_matches_manifest(self) -> None:
        report = carto_inputs.verify_inputs(REPO_ROOT)
        self.assertIs(report["passed"], True)
        self.assertEqual(len(report["checks"]), 45)
        self.assertTrue(all(item["passed"] for item in report["checks"]))
        self.assertIs(report["statistics_match_task24_csv"], True)
        self.assertIs(report["classification_fit_permitted"], False)
        self.assertEqual(report["aoi_bounds_wgs84"], AOI_BOUNDS_WGS84)
        self.assertEqual(report["counts"], {"0": 0, "1": 18643, "2": 232632, "255": 0})
        carto_inputs.require_verified(report)
        if HAVE_OUTPUTS:
            manifest = _load_manifest()
            verification = manifest["inputs_verification"]
            self.assertEqual(verification["checks_total"], len(report["checks"]))
            self.assertEqual(verification["checks_passed"], 45)
            observed = manifest["gis_outputs"]["observed_surface_water_geotiff"]
            self.assertEqual(observed["source_sha256"], _sha256(OBSERVED_SOURCE))
            self.assertEqual(
                manifest["gis_outputs"]["observed_area_statistics_csv"]["task24_source_csv"]["sha256"],
                _sha256(OBSERVED_CSV_SOURCE),
            )

    def test_natural_earth_assets_are_verified_and_pinned(self) -> None:
        provenance_path = (
            REPO_ROOT / "pilot/cartography/assets/natural_earth/PROVENANCE.json"
        )
        provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
        self.assertEqual(provenance["version"], "v5.1.2")
        self.assertIn("public domain", provenance["license"].lower())
        for key in (
            "download_base",
            "extract_rules",
            "extracts",
            "license",
            "raw_downloads",
            "retrieved_utc",
            "source",
            "version",
        ):
            self.assertIn(key, provenance)
        self.assertEqual(
            sorted(provenance["raw_downloads"]),
            ["countries_110m", "countries_50m", "lakes_50m", "rivers_50m", "states_10m"],
        )
        if HAVE_OUTPUTS:
            manifest = _load_manifest()
            self.assertIs(manifest["natural_earth"]["all_verified"], True)
            self.assertEqual(manifest["natural_earth"]["version"], "v5.1.2")
            for asset in manifest["natural_earth"]["assets"]:
                path = REPO_ROOT / asset["path"]
                self.assertTrue(path.is_file(), asset["name"])
                self.assertEqual(_sha256(path), asset["sha256"], asset["name"])
                self.assertIs(asset["pinned_in_provenance"], True)


class InputRefusalTests(unittest.TestCase):
    def test_missing_inputs_are_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report = carto_inputs.verify_inputs(tmp)
            self.assertIs(report["passed"], False)
            self.assertTrue(any(not item["passed"] for item in report["checks"]))
            self.assertIn("task24_manifest_present", [c["name"] for c in report["checks"]])
            with self.assertRaises(carto_inputs.MapInputError):
                carto_inputs.require_verified(report)


@unittest.skipUnless(HAVE_DATA, "processed inputs under data/ are not present in this checkout")
@unittest.skipUnless(HAVE_OUTPUTS, "Task 26 map products have not been generated")
@unittest.skipUnless(HAVE_MATPLOTLIB, "matplotlib is not installed in this interpreter")
class RebuildTests(unittest.TestCase):
    def test_rebuild_into_temporary_directory_reproduces_committed_products(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "maps"
            manifest = carto_run.build_map_products(
                REPO_ROOT, output_dir=out_dir, dpi=300, generated_on=carto_run.DEFAULT_GENERATED_ON
            )
            self.assertIs(manifest["all_checks_passed"], True)
            self.assertEqual(
                sum(1 for c in manifest["checks"] if c["passed"]), len(manifest["checks"])
            )
            rebuilt = {p.name for p in out_dir.iterdir() if p.is_file()}
            self.assertEqual(rebuilt, EXPECTED_FILES)
            # Rasters, vector boundary, CSVs and PNG sheets are byte-reproducible;
            # PDFs embed a creation timestamp so only their structure is checked.
            for name in (
                carto_run.OBSERVED_GEOTIFF,
                carto_run.OVERVIEW_GEOTIFF,
                carto_run.AOI_GEOJSON,
                carto_run.OBSERVED_CSV_OUT,
                carto_run.FEATURE_SUMMARY_CSV,
                carto_run.MAP_FILES["A"]["png"],
                carto_run.MAP_FILES["B"]["png"],
                carto_run.MAP_FILES["C"]["png"],
            ):
                self.assertEqual(
                    hashlib.sha256((out_dir / name).read_bytes()).hexdigest(),
                    hashlib.sha256((OUT_DIR / name).read_bytes()).hexdigest(),
                    name,
                )
            for key in ("A", "B", "C"):
                pdf = out_dir / carto_run.MAP_FILES[key]["pdf"]
                self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))
            committed = _load_manifest()
            self.assertEqual(
                [c["name"] for c in manifest["checks"]],
                [c["name"] for c in committed["checks"]],
            )
            self.assertTrue(all(c["passed"] for c in manifest["checks"]))
            self.assertEqual(manifest["observed_statistics"], committed["observed_statistics"])
            self.assertEqual(manifest["obs_counts"], committed["obs_counts"])
            self.assertEqual(manifest["limitations"], committed["limitations"])

if __name__ == "__main__":  # pragma: no cover
    unittest.main()
