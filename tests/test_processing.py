"""Offline tests for the unified optical-SAR processing stage.

No socket is opened and no real staging directory, provenance file or ledger is
touched: every raster, annotation and manifest is synthesised inside a
temporary directory. The only real geometry used is the approved OBU AOI, so
the lattice construction is exercised against the frozen ``GridSpec`` contract.

The synthetic Sentinel-2 product carries constant band values on purpose. A
weighted mean of a constant field must return that constant, so any index or
reflectance value that drifts indicates a resampling or scaling defect rather
than terrain.
"""

from __future__ import annotations

import json
import re
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

import numpy as np
import rasterio
from rasterio.control import GroundControlPoint
from rasterio.crs import CRS
from rasterio.errors import NotGeoreferencedWarning
from rasterio.transform import from_origin

from pilot.acquisition.resources import (
    ConcurrentJobError,
    StorageLimitExceeded,
    hash_file,
)
from pilot.acquisition.workload import AOI_BOUNDS
from pilot.processing import (
    ProcessingError,
    aoi_mask,
    build_target_grid,
    parse_calibration_xml,
    parse_s2_scaling,
    process_cell,
    sigma0_from_dn,
)
from pilot.processing.grid import TARGET_CRS
from pilot.processing.optical import (
    MIN_VALID_FRACTION,
    band_validity,
    compute_indices,
    dn_to_reflectance,
    joint_support,
    scl_on_band_grid,
)

CELL_ID = "PILOT-OBU-2018-DRY"
# Synthetic sub-AOI: mechanics only, never science (see the module docstring).
SUB_AOI = (8.3280, 6.0780, 8.3320, 6.0820)

BANDS_10M = ("B02_10m", "B03_10m", "B04_10m", "B08_10m")
BANDS_20M = ("B11_20m", "B12_20m")
DN_BY_BAND = {
    "B02_10m": 2000,
    "B03_10m": 2500,
    "B04_10m": 3000,
    "B08_10m": 4000,
    "B11_20m": 3500,
    "B12_20m": 3000,
}
QUANTIFICATION = 10000
OFFSET = -1000


# --------------------------------------------------------------------------
# synthetic product pieces
# --------------------------------------------------------------------------


def s2_product_metadata() -> str:
    """Minimal MTD_MSIL2A.xml: quantification, offsets and the id -> band map."""
    mapping = (("0", "B1"), ("1", "B2"), ("2", "B3"), ("3", "B4"),
               ("7", "B8"), ("11", "B11"), ("12", "B12"))
    spectral = "".join(
        f'<Spectral_Information bandId="{i}" physicalBand="{p}">'
        f"<RESOLUTION>10</RESOLUTION></Spectral_Information>"
        for i, p in mapping
    )
    offsets = "".join(
        f'<BOA_ADD_OFFSET band_id="{i}">{OFFSET}</BOA_ADD_OFFSET>' for i, _ in mapping
    )
    return (
        '<n1:Level-2A_User_Product xmlns:n1="urn:test:s2">'
        "<n1:General_Info><Product_Info>"
        "<PROCESSING_BASELINE>05.00</PROCESSING_BASELINE>"
        "</Product_Info><Product_Image_Characteristics>"
        "<QUANTIFICATION_VALUES_LIST>"
        f'<BOA_QUANTIFICATION_VALUE unit="none">{QUANTIFICATION}</BOA_QUANTIFICATION_VALUE>'
        "</QUANTIFICATION_VALUES_LIST>"
        f"<BOA_ADD_OFFSET_VALUES_LIST>{offsets}</BOA_ADD_OFFSET_VALUES_LIST>"
        "</Product_Image_Characteristics>"
        f"<Spectral_Information_List>{spectral}</Spectral_Information_List>"
        "</n1:General_Info></n1:Level-2A_User_Product>"
    )


def calibration_xml(*, pixels: list[int], sigma_by_pixel: list[float]) -> str:
    """Calibration annotation with a constant line axis and a varying pixel LUT."""
    pixel_text = " ".join(str(p) for p in pixels)
    sigma_text = " ".join(f"{v:g}" for v in sigma_by_pixel)
    vectors = "".join(
        f"<calibrationVector><line>{line}</line><pixel>{pixel_text}</pixel>"
        f"<sigmaNought>{sigma_text}</sigmaNought></calibrationVector>"
        for line in (0, 32, 64)
    )
    return f"<calibration><calibrationVectorList>{vectors}</calibrationVectorList></calibration>"


def default_calibration() -> str:
    pixels = list(range(0, 96, 8))
    return calibration_xml(pixels=pixels, sigma_by_pixel=[50.0 + 5.0 * j for j in range(len(pixels))])


def constant_calibration() -> str:
    """A flat LUT, so the end-to-end dB expectation is a single number."""
    pixels = list(range(0, 96, 8))
    return calibration_xml(pixels=pixels, sigma_by_pixel=[50.0] * len(pixels))


def write_array(path: Path, data: np.ndarray, *, transform, crs: str | None) -> None:
    profile = {
        "driver": "GTiff",
        "height": int(data.shape[0]),
        "width": int(data.shape[1]),
        "count": 1,
        "dtype": str(data.dtype),
        "transform": transform,
    }
    if crs is not None:
        profile["crs"] = crs
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", NotGeoreferencedWarning)
        with rasterio.open(path, "w", **profile) as dst:
            dst.write(data, 1)


def s1_geolocation_gcps() -> list[GroundControlPoint]:
    """A regular lattice bracketing the whole staged subset in EPSG:4326."""
    lon0, lat0, dlon, dlat = 8.3240, 6.0860, 0.0001, 0.00015
    gcps: list[GroundControlPoint] = []
    for row in (0, 24, 48, 72):
        for col in (0, 24, 48, 72, 96):
            gcps.append(
                GroundControlPoint(
                    row=row,
                    col=col,
                    x=lon0 + col * dlon,
                    y=lat0 - row * dlat,
                    z=0.0,
                    id=f"{row}-{col}",
                    info="",
                )
            )
    return gcps


def build_fixture(root: Path) -> dict[str, Path]:
    """Create a synthetic staging directory plus its acquisition manifest."""
    staging = root / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []

    def record(asset_key: str, sensor: str, kind: str, path: Path, **extra: object) -> None:
        entry = {
            "asset_key": asset_key,
            "sensor": sensor,
            "kind": kind,
            "item_id": f"{sensor}_TEST_ITEM",
            "product_name": f"{sensor}_TEST_PRODUCT",
            "acquisition_date": "2018-02-10",
            "output": {
                "path": str(path),
                "size_bytes": path.stat().st_size,
                "sha256": hash_file(path),
            },
        }
        entry.update(extra)
        records.append(entry)

    origin_lon, origin_lat = 8.3270, 6.0830
    transform_10 = from_origin(origin_lon, origin_lat, 0.0001, 0.0001)
    transform_20 = from_origin(origin_lon, origin_lat, 0.0002, 0.0002)

    # 10 m bands: constant DN, with a fill block inside the sub-AOI.
    for key in BANDS_10M:
        data = np.full((60, 60), DN_BY_BAND[key], dtype=np.uint16)
        if key == "B02_10m":
            data[20:25, 30:35] = 0  # DN 0 is fill, inside SUB_AOI
        path = staging / f"S2_{key}.jp2.tif"
        write_array(path, data, transform=transform_10, crs="EPSG:4326")
        record(key, "S2", "s2_band", path)

    # 20 m bands: constant DN everywhere.
    for key in BANDS_20M:
        path = staging / f"S2_{key}.jp2.tif"
        write_array(
            path,
            np.full((30, 30), DN_BY_BAND[key], dtype=np.uint16),
            transform=transform_20,
            crs="EPSG:4326",
        )
        record(key, "S2", "s2_band", path)

    # SCL: vegetation, a cloud strip and a dark strip, both inside SUB_AOI.
    scl = np.full((30, 30), 5, dtype=np.uint8)
    scl[8:13, :] = 8  # medium cloud -> rejected
    scl[15:18, 10:15] = 2  # dark / terrain shadow -> kept and flagged
    scl_path = staging / "S2_SCL_20m.jp2.tif"
    write_array(scl_path, scl, transform=transform_20, crs="EPSG:4326")
    record("SCL_20m", "S2", "s2_qa", scl_path)

    metadata_path = staging / "S2_MTD_MSIL2A.xml"
    metadata_path.write_text(s2_product_metadata(), encoding="utf-8")
    record("product_metadata", "S2", "s2_metadata", metadata_path)

    # Sentinel-1: a tile-granular subset whose acquisition window is inside it.
    s1_profile = {
        "driver": "GTiff",
        "height": 64,
        "width": 96,
        "count": 1,
        "dtype": "uint16",
        "transform": from_origin(0, 0, 1, 1),
    }
    window = {"col_min": 16, "col_max": 96, "row_min": 8, "row_max": 64}
    block = {"col0": 0, "row0": 0, "cols": 3, "rows": 2}
    grid = {"tile_w": 32, "tile_h": 32, "cols": 3, "rows": 2}
    for pol in ("vv", "vh"):
        tif = staging / f"S1_{pol}.tif"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", NotGeoreferencedWarning)
            with rasterio.open(tif, "w", **s1_profile) as dst:
                dst.write(np.full((64, 96), 300, dtype=np.uint16), 1)
                dst.gcps = (s1_geolocation_gcps(), CRS.from_epsg(4326))
        record(
            pol,
            "S1",
            "s1_measurement",
            tif,
            window=window,
            block=block,
            grid=grid,
        )
        calibration = staging / f"S1_schema-calibration-{pol}.xml"
        calibration.write_text(constant_calibration(), encoding="utf-8")
        record(
            f"schema-calibration-{pol}",
            "S1",
            "s1_annotation",
            calibration,
        )

    manifest = {
        "schema_version": 1,
        "cell_id": CELL_ID,
        "aoi_bounds_wgs84": list(AOI_BOUNDS["OBU"]),
        "records": records,
    }
    manifest_path = root / "acquisition.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"staging": staging, "manifest": manifest_path, "root": root}


def run_process(root: Path, *, aoi=SUB_AOI, rebuild: bool = True, **overrides: object) -> dict:
    fixture = build_fixture(root) if rebuild else {
        "staging": root / "staging",
        "manifest": root / "acquisition.json",
        "root": root,
    }
    kwargs = {
        "acquisition_manifest": fixture["manifest"],
        "staging_dir": fixture["staging"],
        "output_dir": root / "processed",
        "provenance_path": root / "processing.json",
        "ledger_path": root / "ledger.json",
        "lock_path": root / "single_job.lock",
        "aoi": aoi,
    }
    kwargs.update(overrides)
    return process_cell(CELL_ID, **kwargs)


# --------------------------------------------------------------------------
# lattice
# --------------------------------------------------------------------------


class TargetGridTests(unittest.TestCase):
    def test_the_lattice_snaps_outward_and_stays_on_integer_20m_edges(self) -> None:
        grid = build_target_grid(SUB_AOI)
        xmin, ymin, xmax, ymax = grid.extent
        self.assertEqual(xmin % 20, 0)
        self.assertEqual(ymin % 20, 0)
        self.assertEqual(xmax % 20, 0)
        self.assertEqual(ymax % 20, 0)
        self.assertEqual(grid.width, (xmax - xmin) // 20)
        self.assertEqual(grid.height, (ymax - ymin) // 20)
        self.assertEqual(grid.transform, (20, 0, xmin, 0, -20, ymax))
        # The AOI must fit inside the snapped extent.
        from pyproj import Transformer

        transformer = Transformer.from_crs("EPSG:4326", TARGET_CRS, always_xy=True)
        xs, ys = transformer.transform(
            [SUB_AOI[0], SUB_AOI[2]], [SUB_AOI[1], SUB_AOI[3]]
        )
        self.assertLessEqual(xmin, min(xs))
        self.assertGreaterEqual(xmax, max(xs))
        self.assertLessEqual(ymin, min(ys))
        self.assertGreaterEqual(ymax, max(ys))

    def test_the_lattice_satisfies_the_frozen_gridspec_contract(self) -> None:
        grid = build_target_grid(SUB_AOI)
        spec = grid.spec  # constructing it validates the contract
        self.assertEqual(spec.crs, "EPSG:6933")
        self.assertEqual(spec.nodata, None)
        self.assertEqual(spec.width, grid.width)
        self.assertEqual(spec.extent, grid.extent)

    def test_the_aoi_mask_keeps_only_pixels_with_centres_inside(self) -> None:
        grid = build_target_grid(SUB_AOI)
        mask = aoi_mask(grid, SUB_AOI)
        self.assertEqual(mask.shape, (grid.height, grid.width))
        self.assertTrue(mask.any())
        self.assertFalse(mask.all())  # the snap margin is excluded
        inside = mask.sum()
        # Every kept pixel centre must be inside the AOI on the ground.
        from pyproj import Transformer

        transformer = Transformer.from_crs("EPSG:6933", "EPSG:4326", always_xy=True)
        rows, cols = np.nonzero(mask)
        lon, lat = transformer.transform(
            grid.x_centers[cols], grid.y_centers[rows]
        )
        self.assertTrue(np.all(lon >= SUB_AOI[0]) and np.all(lon <= SUB_AOI[2]))
        self.assertTrue(np.all(lat >= SUB_AOI[1]) and np.all(lat <= SUB_AOI[3]))
        self.assertEqual(int(inside), int(mask.sum()))

    def test_an_inverted_aoi_is_refused(self) -> None:
        with self.assertRaises(ProcessingError):
            build_target_grid((8.3320, 6.0780, 8.3280, 6.0820))


# --------------------------------------------------------------------------
# Sentinel-2 scaling, masking and indices
# --------------------------------------------------------------------------


class ScalingTests(unittest.TestCase):
    def test_offsets_are_resolved_through_the_product_band_id_map(self) -> None:
        scaling = parse_s2_scaling(s2_product_metadata())
        self.assertEqual(scaling.quantification_value, QUANTIFICATION)
        self.assertTrue(scaling.offsets_applied)
        self.assertEqual(scaling.processing_baseline, "05.00")
        self.assertEqual(scaling.offsets["B02"], float(OFFSET))
        self.assertEqual(scaling.offsets["B12"], float(OFFSET))
        self.assertEqual(scaling.band_map["1"], "B02")
        self.assertEqual(scaling.band_map["7"], "B08")
        self.assertEqual(scaling.as_dict()["applied_count"], 1)

    def test_reflectance_applies_the_offset_exactly_once(self) -> None:
        scaling = parse_s2_scaling(s2_product_metadata())
        # 11000 -> 1.0, 1000 -> 0.0: the offset moves the DN, not the divisor.
        dn = np.array([[QUANTIFICATION - OFFSET, -OFFSET]], dtype=np.uint16)
        reflectance = dn_to_reflectance(dn, scaling, "B02")
        self.assertAlmostEqual(float(reflectance[0, 0]), 1.0, places=6)
        self.assertAlmostEqual(float(reflectance[0, 1]), 0.0, places=6)

    def test_offsets_that_cannot_be_mapped_are_refused(self) -> None:
        xml = s2_product_metadata().replace(
            '<BOA_ADD_OFFSET band_id="11">', '<BOA_ADD_OFFSET band_id="99">'
        )
        with self.assertRaises(ProcessingError):
            parse_s2_scaling(xml)

    def test_a_modern_baseline_without_offsets_is_refused(self) -> None:
        xml = re.sub(r"<BOA_ADD_OFFSET\b[^>]*>[^<]*</BOA_ADD_OFFSET>", "", s2_product_metadata())
        self.assertNotIn("BOA_ADD_OFFSET band_id", xml)
        with self.assertRaises(ProcessingError):
            parse_s2_scaling(xml)

    def test_a_legacy_baseline_that_carries_offsets_is_refused(self) -> None:
        xml = s2_product_metadata().replace("05.00", "02.06")
        with self.assertRaises(ProcessingError):
            parse_s2_scaling(xml)

    def test_a_missing_quantification_is_refused(self) -> None:
        xml = s2_product_metadata().replace(
            f'<BOA_QUANTIFICATION_VALUE unit="none">{QUANTIFICATION}</BOA_QUANTIFICATION_VALUE>',
            "",
        )
        with self.assertRaises(ProcessingError):
            parse_s2_scaling(xml)


class MaskingTests(unittest.TestCase):
    def test_scl_classes_are_read_from_the_containing_scl_pixel(self) -> None:
        scl = np.array([[4, 5], [8, 2]], dtype=np.uint8)
        scl_transform = from_origin(0.0, 10.0, 10.0, 10.0)
        band_transform = from_origin(0.0, 10.0, 5.0, 5.0)
        mapped = scl_on_band_grid(scl, scl_transform, band_transform, (4, 4))
        self.assertEqual(mapped.shape, (4, 4))
        # Top-left band pixel falls in the SCL pixel holding class 4.
        self.assertEqual(int(mapped[0, 0]), 4)
        # The bottom-right band pixel falls in the SCL pixel holding class 2.
        self.assertEqual(int(mapped[3, 3]), 2)

    def test_band_pixels_outside_the_scl_footprint_become_rejected(self) -> None:
        scl = np.array([[4]], dtype=np.uint8)
        mapped = scl_on_band_grid(
            scl, from_origin(0.0, 10.0, 10.0, 10.0), from_origin(0.0, 10.0, 5.0, 5.0), (4, 4)
        )
        # The single SCL pixel covers the top-left quadrant only; everything
        # beyond it becomes class 0 (NO_DATA), which the approved mask rejects.
        self.assertEqual(int(mapped[0, 0]), 4)
        self.assertEqual(int(mapped[1, 1]), 4)
        self.assertTrue((mapped[2, :] == 0).all())
        self.assertTrue((mapped[:, 2] == 0).all())

    def test_validity_rejects_fill_and_masked_classes_but_keeps_dark_pixels(self) -> None:
        dn = np.array([[0, 100], [100, 100]], dtype=np.uint16)
        scl = np.array([[5, 8], [2, 7]], dtype=np.uint8)
        valid = band_validity(dn, scl)
        self.assertFalse(valid[0, 0])  # fill DN
        self.assertFalse(valid[0, 1])  # medium cloud
        self.assertTrue(valid[1, 0])  # dark: flagged, not rejected
        self.assertFalse(valid[1, 1])  # unclassified

    def test_joint_support_applies_the_support_floor_and_the_aoi_mask(self) -> None:
        fractions = {key: np.full((3, 3), 1.0, dtype=np.float32) for key in
                     ("B02_10m", "B03_10m", "B04_10m", "B08_10m", "B11_20m", "B12_20m")}
        fractions["B11_20m"][0, 0] = MIN_VALID_FRACTION - 0.01
        scl = np.full((3, 3), 5, dtype=np.uint8)
        scl[2, 2] = 8
        in_aoi = np.ones((3, 3), dtype=bool)
        in_aoi[1, :] = False
        joint, worst = joint_support(fractions, scl, in_aoi)
        self.assertFalse(joint[0, 0])  # support below the floor
        self.assertFalse(joint[1, 1])  # outside the AOI
        self.assertFalse(joint[2, 2])  # cloud
        self.assertTrue(joint[0, 1])
        self.assertAlmostEqual(float(worst[0, 0]), MIN_VALID_FRACTION - 0.01, places=5)

    def test_indices_are_nan_where_the_denominator_is_unstable(self) -> None:
        bands = {
            "B02": np.ones((2, 2), dtype=np.float32),
            "B03": np.zeros((2, 2), dtype=np.float32),
            "B04": np.zeros((2, 2), dtype=np.float32),
            "B08": np.zeros((2, 2), dtype=np.float32),
            "B11": np.zeros((2, 2), dtype=np.float32),
            "B12": np.zeros((2, 2), dtype=np.float32),
        }
        valid = np.ones((2, 2), dtype=bool)
        indices = compute_indices(bands, valid)
        self.assertTrue(np.isnan(indices["NDWI"]).all())
        self.assertTrue(np.isnan(indices["MNDWI"]).all())
        self.assertTrue(np.isnan(indices["NDVI"]).all())

    def test_indices_use_the_joint_mask(self) -> None:
        bands = {
            "B02": np.ones((2, 2), dtype=np.float32),
            "B03": np.full((2, 2), 0.2, dtype=np.float32),
            "B04": np.full((2, 2), 0.1, dtype=np.float32),
            "B08": np.full((2, 2), 0.4, dtype=np.float32),
            "B11": np.full((2, 2), 0.3, dtype=np.float32),
            "B12": np.ones((2, 2), dtype=np.float32),
        }
        valid = np.array([[True, False], [True, True]])
        indices = compute_indices(bands, valid)
        expected = (0.2 - 0.4) / (0.2 + 0.4)
        self.assertAlmostEqual(float(indices["NDWI"][0, 0]), expected, places=6)
        self.assertTrue(np.isnan(indices["NDWI"][0, 1]))


# --------------------------------------------------------------------------
# Sentinel-1 calibration
# --------------------------------------------------------------------------


class RadarTests(unittest.TestCase):
    def test_the_calibration_lattice_is_parsed_and_bilinear(self) -> None:
        grid = parse_calibration_xml(default_calibration())
        self.assertEqual(grid.shape, (3, 12))
        self.assertEqual(float(grid.pixels[0]), 0.0)
        self.assertEqual(float(grid.pixels[-1]), 88.0)
        # Halfway between pixel 0 (50) and pixel 8 (55).
        self.assertAlmostEqual(float(grid.sample(np.array([4.0]), np.array([0.0]))[0]), 52.5, places=6)

    def test_calibration_is_sampled_in_product_coordinates_after_the_offset(self) -> None:
        calibration = parse_calibration_xml(default_calibration())
        dn = np.full((2, 2), 100, dtype=np.uint16)
        at_origin, _ = sigma0_from_dn(dn, calibration, origin_col=0, origin_row=0)
        shifted, _ = sigma0_from_dn(dn, calibration, origin_col=40, origin_row=0)
        # pixel 0 -> LUT 50  => (100/50)^2 = 4
        self.assertAlmostEqual(float(at_origin[0, 0]), 4.0, places=5)
        # pixel 40 -> LUT 75 => (100/75)^2
        self.assertAlmostEqual(float(shifted[0, 0]), (100.0 / 75.0) ** 2, places=5)
        self.assertLess(float(shifted[0, 0]), float(at_origin[0, 0]))

    def test_linear_power_and_db_agree(self) -> None:
        calibration = parse_calibration_xml(default_calibration())
        dn = np.full((2, 2), 100, dtype=np.uint16)
        linear, db = sigma0_from_dn(dn, calibration, origin_col=0, origin_row=0)
        self.assertTrue(np.allclose(db, 10.0 * np.log10(linear)))

    def test_negative_dn_is_refused(self) -> None:
        calibration = parse_calibration_xml(default_calibration())
        with self.assertRaises(ProcessingError):
            sigma0_from_dn(
                np.full((2, 2), -1, dtype=np.int16), calibration, origin_col=0, origin_row=0
            )

    def test_a_lattice_that_is_not_ascending_is_refused(self) -> None:
        pixels = list(range(0, 96, 8))
        xml = calibration_xml(pixels=pixels, sigma_by_pixel=[50.0] * len(pixels))
        xml = xml.replace("<line>32</line>", "<line>0</line>")
        with self.assertRaises(ProcessingError):
            parse_calibration_xml(xml)


# --------------------------------------------------------------------------
# end-to-end pipeline
# --------------------------------------------------------------------------


class PipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_the_cell_processes_end_to_end_on_synthetic_staging(self) -> None:
        manifest = run_process(self.root)
        output = self.root / "processed"
        names = {entry["name"]: entry for entry in manifest["outputs"]}
        self.assertEqual(
            sorted(names),
            [
                "S1_sigma0_db.tif",
                "S1_sigma0_linear.tif",
                "S2_indices_20m.tif",
                "S2_quality_20m.tif",
                "S2_reflectance_20m.tif",
                "S2_valid_fraction_20m.tif",
            ],
        )
        for entry in manifest["outputs"]:
            path = Path(entry["path"])
            self.assertTrue(path.is_file(), path)
            self.assertEqual(entry["size_bytes"], path.stat().st_size)
            self.assertEqual(entry["sha256"], hash_file(path))

        self.assertEqual(manifest["qc"]["engineering"]["provenance_completeness_pct"], 100.0)
        self.assertTrue(manifest["qc"]["engineering"]["input_integrity"]["all_sha256_match"])
        self.assertEqual(manifest["recipe"]["aoi_source"], "caller_override")
        self.assertFalse(manifest["storage"]["hard_filesystem_cap_enforced"])
        self.assertEqual(
            manifest["storage"]["cell_total_bytes"],
            manifest["storage"]["staged_bytes"] + manifest["storage"]["processed_bytes"],
        )

    def test_the_optical_outputs_land_on_the_frozen_lattice(self) -> None:
        manifest = run_process(self.root)
        grid = manifest["recipe"]["target_grid"]
        self.assertEqual(grid["crs"], "EPSG:6933")
        self.assertEqual(grid["resolution_m"], 20)
        self.assertEqual(grid["transform"][0], 20)
        self.assertEqual(grid["transform"][4], -20)
        with rasterio.open(self.root / "processed" / "S2_reflectance_20m.tif") as src:
            self.assertEqual(str(src.crs), "EPSG:6933")
            self.assertEqual((src.height, src.width), (grid["height"], grid["width"]))
            self.assertEqual(src.descriptions, ("B02", "B03", "B04", "B08", "B11", "B12"))

    def test_constant_bands_produce_the_expected_index(self) -> None:
        run_process(self.root)
        with rasterio.open(self.root / "processed" / "S2_indices_20m.tif") as src:
            ndwi = src.read(1)
        b03 = (DN_BY_BAND["B03_10m"] + OFFSET) / QUANTIFICATION
        b08 = (DN_BY_BAND["B08_10m"] + OFFSET) / QUANTIFICATION
        expected = (b03 - b08) / (b03 + b08)
        finite = ndwi[np.isfinite(ndwi)]
        self.assertGreater(finite.size, 0)
        self.assertTrue(np.allclose(finite, expected, atol=1e-5))

    def test_rejected_scl_classes_never_reach_the_joint_mask(self) -> None:
        manifest = run_process(self.root)
        qc = manifest["qc"]["engineering"]
        histogram = qc["masking"]["scl_histogram_in_aoi"]
        self.assertIn("8", histogram)  # the cloud strip is inside the AOI
        self.assertIn("2", histogram)  # the dark strip is retained
        self.assertNotIn("0", histogram)
        self.assertGreater(qc["support"]["joint_valid_pixels"], 0)
        self.assertLess(
            qc["support"]["joint_valid_fraction_of_aoi"], 1.0, "cloud must exclude pixels"
        )
        with rasterio.open(self.root / "processed" / "S2_quality_20m.tif") as src:
            scl, dark, joint, in_aoi = (src.read(i) for i in (1, 2, 3, 4))
        self.assertTrue((joint[scl == 8] == 0).all())
        self.assertTrue((joint[in_aoi == 0] == 0).all())
        self.assertTrue((dark[scl == 2] == 1).any())

    def test_fill_dn_reduces_the_support_fraction(self) -> None:
        manifest = run_process(self.root)
        support = manifest["qc"]["engineering"]["support"]
        self.assertGreater(support["pixels_in_aoi"], 0)
        # The synthetic fill block sits inside the AOI, so at least one pixel
        # must lose support rather than silently report full coverage. The
        # cloud strip is excluded from this counter by construction.
        self.assertGreater(support["support_below_threshold_pixels"], 0)
        self.assertLess(support["joint_valid_fraction_of_aoi"], 1.0)

    def test_sentinel1_is_clipped_to_the_acquisition_window(self) -> None:
        manifest = run_process(self.root)
        for pol in ("vv", "vh"):
            entry = manifest["qc"]["engineering"]["s1_calibration"][pol]
            self.assertEqual(entry["subset_shape"], [56, 80])
            self.assertEqual(entry["aoi_clip"]["col_off"], 16)
            self.assertEqual(entry["aoi_clip"]["row_off"], 8)
            self.assertEqual(entry["aoi_clip"]["staged_shape"], [64, 96])
            self.assertTrue(entry["tiepoint_origin_consistent"])
        with rasterio.open(self.root / "processed" / "S1_sigma0_db.tif") as src:
            self.assertEqual((src.height, src.width), (56, 80))
            self.assertIsNone(src.crs)
            self.assertEqual(len(src.gcps[0]), 20)
            self.assertEqual(src.gcps[1], CRS.from_epsg(4326))
            self.assertEqual(src.descriptions, ("VV", "VH"))
        # Constant DN with a constant LUT must give one constant dB value.
        with rasterio.open(self.root / "processed" / "S1_sigma0_db.tif") as src:
            vv = src.read(1)
        expected = 10.0 * np.log10((300.0 / 50.0) ** 2)
        self.assertTrue(np.allclose(vv, expected, atol=1e-3))

    def test_the_processing_manifest_records_the_declared_limitations(self) -> None:
        manifest = run_process(self.root)
        blob = json.dumps(manifest["limitations"])
        self.assertIn("terrain correction", blob)
        self.assertIn("Thermal-noise", blob)
        self.assertIn("hard filesystem cap", blob)
        flags = manifest["qc"]["report_only_flags"]["usable_observations"]
        self.assertTrue(flags["flagged"])
        self.assertEqual(flags["minimum"], 3)
        self.assertIn("report-only flag", json.dumps(manifest["limitations"]))
        self.assertFalse(manifest["qc"]["scientific_validation"]["performed"])
        self.assertEqual(manifest["recipe"]["s1"]["thermal_noise_subtracted"], False)
        self.assertEqual(manifest["recipe"]["s1"]["absolute_calibration_constant"], 1.0)
        provenance = json.loads(
            (self.root / "processing.json").read_text(encoding="utf-8")
        )
        self.assertEqual(provenance["cell_id"], CELL_ID)
        self.assertTrue(all("sha256" in entry for entry in provenance["inputs"]))

    def test_modified_staging_is_refused_before_any_output(self) -> None:
        build_fixture(self.root)
        victim = next((self.root / "staging").glob("S2_B03_10m*"))
        payload = bytearray(victim.read_bytes())
        payload[len(payload) // 2] ^= 0xFF  # same size, different digest
        victim.write_bytes(bytes(payload))
        with self.assertRaises(ProcessingError) as ctx:
            run_process(self.root, rebuild=False)
        self.assertIn("SHA-256", str(ctx.exception))
        self.assertFalse((self.root / "processing.json").exists())
        self.assertEqual(list((self.root / "processed").glob("*.tif")), [])

    def test_a_manifest_for_another_cell_is_refused(self) -> None:
        fixture = build_fixture(self.root)
        payload = json.loads(fixture["manifest"].read_text(encoding="utf-8"))
        payload["cell_id"] = "PILOT-LOK-2018-DRY"
        fixture["manifest"].write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(ProcessingError):
            run_process(self.root, rebuild=False)

    def test_an_unapproved_aoi_in_the_manifest_is_refused_without_an_override(self) -> None:
        fixture = build_fixture(self.root)
        payload = json.loads(fixture["manifest"].read_text(encoding="utf-8"))
        payload["aoi_bounds_wgs84"] = list(AOI_BOUNDS["LOK"])
        fixture["manifest"].write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(ProcessingError):
            run_process(self.root, aoi=None, rebuild=False)

    def test_writes_beyond_the_per_cell_ceiling_are_refused(self) -> None:
        with mock.patch("pilot.processing.pipeline.PER_CELL_LIMIT_BYTES", 1024):
            with self.assertRaises(StorageLimitExceeded):
                run_process(self.root)
        self.assertFalse((self.root / "processing.json").exists())
        self.assertEqual(list((self.root / "processed").glob("*")), [])

    def test_a_stale_job_lock_is_reported(self) -> None:
        build_fixture(self.root)
        (self.root / "single_job.lock").write_text("pid=1\n", encoding="ascii")
        with self.assertRaises(ConcurrentJobError):
            run_process(self.root)
        self.assertFalse((self.root / "processing.json").exists())


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
