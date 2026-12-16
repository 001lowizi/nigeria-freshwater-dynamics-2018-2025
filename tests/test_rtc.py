"""Offline tests for the gamma-nought RTC stage (Task 21).

No socket is opened: the unit tests exercise the geolocation model, the
displacement search, the dB conversion, the sigma sampler and the frozen
RTC configuration against synthesised inputs.  The provenance tests read the
committed Task 21 manifest and re-derive its cross-references (acquisition
manifest hash, frozen lattice, Task 20 sigma nought hashes) from the
committed documents, so a drifted manifest fails even where ``data/`` is
absent.  When the processed rasters are present locally they are re-hashed
and their geometry re-checked against the frozen lattice; those tests skip
cleanly on a checkout without ``data/``.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import rasterio
from rasterio.control import GroundControlPoint
from rasterio.transform import Affine

from pilot.acquisition.resources import AggregateLedger, hash_file
from pilot.acquisition.workload import AOI_BOUNDS
from pilot.processing import ProcessingError
from pilot.processing.grid import aoi_mask, build_target_grid
from pilot.processing.rtc import (
    RTC_PARAMETERS,
    _gamma_to_db,
    engine_versions,
    fit_sigma_geolocation,
    sample_sigma_at,
    shift_search,
)
from pilot.processing.thermal_noise import THERMAL_NOISE_DECISION

REPO_ROOT = Path(__file__).resolve().parents[1]
CELL_ID = "PILOT-OBU-2018-DRY"
MANIFEST_PATH = (
    REPO_ROOT / "docs" / "datasets" / "task21_PILOT-OBU-2018-DRY_processing.json"
)
ACQUISITION_PATH = (
    REPO_ROOT / "docs" / "datasets" / "task20_PILOT-OBU-2018-DRY_acquisition.json"
)
TASK20_PROCESSING_PATH = (
    REPO_ROOT / "docs" / "datasets" / "task20_PILOT-OBU-2018-DRY_processing.json"
)
PROCESSED_DIR = REPO_ROOT / "data" / "processed" / "PILOT-OBU-2018-DRY"
GAMMA_OUTPUTS = (
    "S1_gamma0_linear.tif",
    "S1_gamma0_db.tif",
    "S1_gamma0_quality.tif",
)
HEX64 = r"^[0-9a-f]{64}$"


def load_manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


class RtcConfigTests(unittest.TestCase):
    def test_the_rtc_parameters_are_frozen_to_the_approved_recipe(self) -> None:
        self.assertEqual(
            RTC_PARAMETERS,
            {
                "correct_radiometry": "gamma_bilinear",
                "interp_method": "nearest",
                "grouping_area_factor": [3.0, 3.0],
                "chunks": 1024,
                "radiometry_chunks": 2048,
                "radiometry_bound": 128,
                "seed_step": None,
            },
        )

    def test_engine_versions_pin_every_dependency_that_determines_numerics(
        self,
    ) -> None:
        versions = engine_versions()
        for package in ("sarsen", "xarray-sentinel", "rasterio", "pyproj", "numpy"):
            self.assertIsNotNone(versions.get(package), package)
        self.assertTrue(versions["PROJ"].count(".") >= 1)
        self.assertTrue(versions["GDAL"].count(".") >= 1)

    def test_thermal_noise_decision_records_the_delivered_flag_and_operator(
        self,
    ) -> None:
        decision = THERMAL_NOISE_DECISION
        self.assertTrue(decision["applied"])
        self.assertTrue(decision["subtraction_required"])
        self.assertIn("thermalNoiseCorrectionPerformed=false", decision["delivered_flag"])
        self.assertIn("Sentinel1RemoveThermalNoiseOp", decision["algorithm"])
        self.assertIn("1daae60d572e3ad0ee98c0ce3538c61ad71d7fa1", decision["algorithm"])
        self.assertIn("MPC-0392", decision["reference"])
        self.assertEqual(decision["floor_intensity"], 1e-05)
        self.assertIn("002.84", decision["ipf_version"])

    def test_the_manifest_records_the_frozen_parameters_verbatim(self) -> None:
        manifest = load_manifest()
        self.assertEqual(manifest["recipe"]["rtc_parameters"], RTC_PARAMETERS)
        self.assertEqual(manifest["recipe"]["thermal_noise"], THERMAL_NOISE_DECISION)


class GeolocationModelTests(unittest.TestCase):
    """The sigma tiepoint model must invert the pixel <-> lon/lat map."""

    @staticmethod
    def synthetic_gcps() -> list[GroundControlPoint]:
        # exact cubic in pixel coordinates: the fitted degree-3 model must
        # recover it, so any inversion error is the model's own.  Coefficients
        # are kept small so every point stays inside the fit neighbourhood
        # (+/-0.6 deg lon, +/-0.5 deg lat around the centre).
        gcps: list[GroundControlPoint] = []
        for row in range(0, 4001, 500):
            for col in range(0, 4001, 500):
                lon = (
                    8.33
                    + 1.0e-5 * col
                    + 4.0e-6 * row
                    + 1.0e-9 * col * col
                    + 5.0e-10 * col * row
                    - 2.0e-10 * row * row
                    + 1.0e-13 * col**3
                )
                lat = (
                    6.08
                    - 4.0e-6 * col
                    + 1.2e-5 * row
                    + 3.0e-10 * col * row
                    - 1.0e-9 * row * row
                    + 2.0e-13 * row**3
                )
                gcps.append(
                    GroundControlPoint(row=row, col=col, x=lon, y=lat, id=f"{row}_{col}")
                )
        return gcps

    def test_the_model_round_trips_pixel_to_lonlat_and_back(self) -> None:
        model = fit_sigma_geolocation(
            self.synthetic_gcps(), aoi_center=(8.33, 6.08)
        )
        self.assertEqual(model["points_used"], model["points_total"])
        self.assertGreaterEqual(model["points_used"], 12)
        for key in ("node_residual_rms_px", "leave_one_out_rms_px", "leave_one_out_max_px"):
            self.assertLess(max(model[key]), 0.1, key)
        col_t = np.array([1000.0, 2500.0, 3750.0])
        row_t = np.array([750.0, 2000.0, 3300.0])
        lon, lat = model["_forward"](col_t, row_t)
        col_r, row_r = model["_invert"](lon, lat)
        np.testing.assert_allclose(col_r, col_t, atol=1e-4)
        np.testing.assert_allclose(row_r, row_t, atol=1e-4)

    def test_too_few_tiepoints_are_refused(self) -> None:
        few = self.synthetic_gcps()[:5]
        with self.assertRaises(ProcessingError):
            fit_sigma_geolocation(few, aoi_center=(8.33, 6.08))

    def test_tiepoints_far_from_the_aoi_are_refused(self) -> None:
        with self.assertRaises(ProcessingError):
            fit_sigma_geolocation(
                self.synthetic_gcps(), aoi_center=(50.0, 50.0)
            )


class ShiftSearchTests(unittest.TestCase):
    @staticmethod
    def pattern() -> np.ndarray:
        rng = np.random.default_rng(20261216)
        base = rng.normal(size=(120, 140))
        # smooth it so the correlation peak is well defined
        kernel = np.array([[1.0, 2.0, 1.0], [2.0, 4.0, 2.0], [1.0, 2.0, 1.0]])
        kernel /= kernel.sum()
        padded = np.pad(base, 1, mode="edge")
        smooth = sum(
            kernel[i, j] * padded[i : i + 120, j : j + 140]
            for i in range(3)
            for j in range(3)
        )
        return smooth

    def test_identical_fields_report_zero_shift_and_unity_correlation(self) -> None:
        field = self.pattern()
        mask = np.ones(field.shape, dtype=bool)
        result = shift_search(field, field, mask, max_shift=3)
        self.assertEqual(result["best_shift_px"], [0, 0])
        self.assertAlmostEqual(result["best_pearson"], 1.0, places=6)
        self.assertAlmostEqual(result["pearson_at_zero_shift"], 1.0, places=6)
        self.assertEqual(result["max_shift_searched_px"], 3)

    def test_a_known_integer_shift_is_recovered(self) -> None:
        field = self.pattern()
        # sigma content sits one row down and two columns left of gamma
        sigma = np.roll(np.roll(field, 1, axis=0), -2, axis=1)
        mask = np.ones(field.shape, dtype=bool)
        result = shift_search(field, sigma, mask, max_shift=3)
        # the reported shift is the one applied to sigma to match gamma:
        # undo the +1 row / -2 column displacement of the sigma content
        self.assertEqual(result["best_shift_px"], [-1, 2])
        self.assertAlmostEqual(result["best_pearson"], 1.0, places=6)
        for value in result["subpixel_shift_px"]:
            self.assertLessEqual(abs(value), 0.5)

    def test_an_empty_mask_reports_no_pairs(self) -> None:
        field = self.pattern()
        mask = np.zeros(field.shape, dtype=bool)
        result = shift_search(field, field, mask, max_shift=3)
        self.assertEqual(result["valid_pairs"], 0)


class GammaDbTests(unittest.TestCase):
    def test_linear_power_and_db_agree_exactly(self) -> None:
        linear = np.array([[1.0, 0.1, 10.0], [100.0, 0.01, 1.0]], dtype=np.float32)
        db, notes = _gamma_to_db(linear)
        np.testing.assert_allclose(db, 10.0 * np.log10(linear), rtol=1e-6)
        self.assertEqual(notes["non_positive_linear_pixels"], 0)
        self.assertEqual(notes["non_finite_linear_pixels"], 0)

    def test_non_positive_power_is_counted_and_becomes_nan(self) -> None:
        linear = np.array([[0.0, -1.0, 1.0]], dtype=np.float32)
        db, notes = _gamma_to_db(linear)
        self.assertEqual(notes["non_positive_linear_pixels"], 2)
        self.assertTrue(np.isnan(db[0, 0]))
        self.assertTrue(np.isnan(db[0, 1]))
        self.assertAlmostEqual(float(db[0, 2]), 0.0, places=5)


class SigmaSamplingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "sigma.tif"
        rows, cols = 20, 30
        values = np.arange(rows * cols, dtype=np.float32).reshape(rows, cols)
        band2 = -values
        with rasterio.open(
            self.path,
            "w",
            driver="GTiff",
            height=rows,
            width=cols,
            count=2,
            dtype="float32",
        ) as dst:
            dst.write(values, 1)
            dst.write(band2, 2)
        # identity lon/lat -> pixel mapping for the sampler's Newton input
        self.model = {
            "path": str(self.path),
            "band": 2,
            "_invert": lambda lon, lat: (np.asarray(lon), np.asarray(lat)),
        }

    def test_bilinear_sampling_reads_the_requested_band(self) -> None:
        lon = np.array([5.5, 10.25])
        lat = np.array([3.5, 7.5])
        sampled = sample_sigma_at(self.model, lon, lat)
        # band 2 is -(row * cols + col) with row = lat, col = lon
        expected = -(lat * 30.0 + lon)
        np.testing.assert_allclose(sampled, expected, rtol=1e-6)

    def test_positions_outside_the_raster_are_nan(self) -> None:
        lon = np.array([-1.0, 5.0, 100.0])
        lat = np.array([5.0, 5.0, 5.0])
        sampled = sample_sigma_at(self.model, lon, lat)
        self.assertTrue(np.isnan(sampled[0]))
        self.assertTrue(np.isnan(sampled[2]))
        self.assertTrue(np.isfinite(sampled[1]))

    def test_an_out_of_range_band_is_refused(self) -> None:
        broken = dict(self.model, band=3)
        with self.assertRaises(ProcessingError):
            sample_sigma_at(broken, np.array([5.0]), np.array([5.0]))


class LedgerReplaceTests(unittest.TestCase):
    """Replacing a retained output must not inflate the aggregate ledger."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "ledger.json"

    def test_subtract_returns_replaced_bytes_and_persists(self) -> None:
        ledger = AggregateLedger(self.path)
        ledger.add(100)
        ledger.subtract(40)
        self.assertEqual(ledger.used_bytes, 60)
        reloaded = AggregateLedger(self.path)
        self.assertEqual(reloaded.used_bytes, 60)

    def test_a_recharge_after_subtract_keeps_usage_stable(self) -> None:
        ledger = AggregateLedger(self.path)
        ledger.add(1_720_117)
        # simulate a re-run: give the old charge back, charge the new size
        ledger.subtract(1_720_117)
        ledger.add(1_720_117)
        self.assertEqual(AggregateLedger(self.path).used_bytes, 1_720_117)

    def test_subtracting_more_than_usage_is_refused(self) -> None:
        ledger = AggregateLedger(self.path)
        ledger.add(10)
        with self.assertRaises(ValueError):
            ledger.subtract(11)
        with self.assertRaises(ValueError):
            ledger.subtract(-1)
        with self.assertRaises(ValueError):
            ledger.subtract(1.5)  # type: ignore[arg-type]
        self.assertEqual(AggregateLedger(self.path).used_bytes, 10)


class ManifestProvenanceTests(unittest.TestCase):
    """The committed Task 21 manifest must be internally and cross consistent."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load_manifest()
        cls.grid = build_target_grid(AOI_BOUNDS["OBU"])

    def test_manifest_identity_and_acquisition_link(self) -> None:
        self.assertEqual(self.manifest["schema_version"], 1)
        self.assertEqual(self.manifest["cell_id"], "PILOT-OBU-2018-DRY")
        self.assertEqual(self.manifest["stage"], "rtc_gamma0")
        link = self.manifest["source_acquisition_manifest"]
        self.assertEqual(link["sha256"], hash_file(ACQUISITION_PATH))
        self.assertEqual(len(self.manifest["inputs"]), 20)
        for record in self.manifest["inputs"]:
            self.assertRegex(record["sha256"], HEX64)
            self.assertGreater(record["size_bytes"], 0)

    def test_grid_contract_equals_the_frozen_lattice(self) -> None:
        expected = self.grid.as_dict()
        recorded = self.manifest["recipe"]["target_grid"]
        for key in ("crs", "extent", "width", "height", "transform", "resolution_m"):
            self.assertEqual(recorded[key], expected[key], key)
        contract = self.manifest["qc"]["engineering"]["grid_contract"]
        self.assertTrue(contract["passed"])
        self.assertTrue(contract["output_equals_frozen_lattice"])
        self.assertEqual(contract["width"], self.grid.width)
        self.assertEqual(contract["height"], self.grid.height)

    def test_every_output_is_hashed_typed_and_on_the_lattice(self) -> None:
        names = [record["name"] for record in self.manifest["outputs"]]
        self.assertEqual(set(names), set(GAMMA_OUTPUTS))
        for record in self.manifest["outputs"]:
            self.assertRegex(record["sha256"], HEX64)
            self.assertGreater(record["size_bytes"], 0)
            self.assertEqual(record["crs"], "EPSG:6933")
            self.assertEqual(len(record["bands"]), len(set(record["bands"])))
            self.assertFalse(record["gcps_carried"])
        by_name = {record["name"]: record for record in self.manifest["outputs"]}
        self.assertEqual(by_name["S1_gamma0_linear.tif"]["bands"], ["VV", "VH"])
        self.assertEqual(by_name["S1_gamma0_db.tif"]["bands"], ["VV", "VH"])
        self.assertEqual(
            by_name["S1_gamma0_quality.tif"]["bands"],
            ["in_aoi", "vv_valid", "vh_valid", "both_valid"],
        )
        self.assertEqual(by_name["S1_gamma0_quality.tif"]["dtype"], "uint8")
        self.assertEqual(by_name["S1_gamma0_db.tif"]["dtype"], "float32")
        for record in self.manifest["outputs"]:
            self.assertEqual(
                record["transform"],
                [float(v) for v in tuple(self.grid.transform)[:6]],
                record["name"],
            )

    def test_storage_stays_within_both_limits(self) -> None:
        storage = self.manifest["storage"]
        self.assertFalse(storage["hard_filesystem_cap_enforced"])
        self.assertLessEqual(
            storage["cell_total_bytes"], storage["per_cell_limit_bytes"]
        )
        self.assertLessEqual(
            storage["aggregate_used_bytes"], storage["aggregate_limit_bytes"]
        )
        self.assertEqual(storage["per_cell_limit_bytes"], 20_000_000_000)
        self.assertEqual(storage["aggregate_limit_bytes"], 260_000_000_000)
        self.assertGreater(storage["dem_acquisition_bytes"], 48_000_000)
        self.assertIn("No hard filesystem cap exists", storage["note"])

    def test_task20_sigma_nought_is_recorded_as_preserved(self) -> None:
        preservation = self.manifest["sigma0_preservation"]
        self.assertTrue(preservation["all_preserved"])
        task20 = json.loads(TASK20_PROCESSING_PATH.read_text(encoding="utf-8"))
        task20_hashes = {
            record["name"]: record["sha256"]
            for record in task20["outputs"]
            if record["name"].startswith("S1_sigma0")
        }
        self.assertEqual(set(task20_hashes), {"S1_sigma0_linear.tif", "S1_sigma0_db.tif"})
        for name, record in preservation["files"].items():
            self.assertTrue(record["match"], name)
            self.assertEqual(record["expected_sha256"], task20_hashes[name])
            self.assertEqual(record["actual_sha256"], task20_hashes[name])

    def test_engine_and_alternatives_are_recorded(self) -> None:
        engine = self.manifest["recipe"]["engine"]
        self.assertEqual(engine["name"], "sarsen")
        self.assertTrue(engine["chosen_because"])
        self.assertTrue(any("SNAP" in item for item in engine["rejected_alternatives"]))

    def test_resampling_is_fully_documented(self) -> None:
        resampling = self.manifest["recipe"]["resampling_documented"]
        self.assertEqual(
            sorted(resampling),
            ["dem_to_lattice", "gamma_weights", "measurement_to_lattice", "note"],
        )
        self.assertIn("nearest", resampling["measurement_to_lattice"])
        self.assertIn("bilinear", resampling["dem_to_lattice"])

    def test_dem_provenance_is_complete_and_records_the_deviation(self) -> None:
        dem = self.manifest["recipe"]["dem"]
        source = dem["source"]
        self.assertRegex(source["tile_sha256"], HEX64)
        self.assertRegex(source["metadata_sha256"], HEX64)
        self.assertTrue(source["licence"])
        self.assertTrue(source["tile_url"].startswith("https://"))
        self.assertTrue(source["registration_note"])
        version = dem["dem_version"]
        self.assertEqual(version["approved_version"], "2024_1")
        self.assertIn("2021 release", version["delivered_release"])
        self.assertIn("2024_1", version["deviation"])
        self.assertIn("2021 release", version["deviation"])
        self.assertEqual(dem["lattice"], self.grid.as_dict())
        vertical = dem["vertical_conversion"]
        self.assertEqual(vertical["grid"], "us_nga_egm08_25.tif")
        self.assertTrue(vertical["network_enabled"])
        self.assertGreater(vertical["shift_m"]["mean"], 20.0)
        self.assertLess(vertical["shift_m"]["mean"], 23.0)
        prepared = dem["prepared"]
        self.assertRegex(prepared["sha256"], HEX64)
        self.assertEqual(prepared["resampling"].split(" ")[0], "bilinear")

    def test_safe_construction_records_both_annotation_patches(self) -> None:
        safe = self.manifest["recipe"]["safe_construction"]
        self.assertRegex(safe["manifest_sha256"], HEX64)
        manifest_files = [
            record for record in safe["files"] if record["kind"] == "manifest"
        ]
        self.assertEqual(len(manifest_files), 1)
        self.assertEqual(manifest_files[0]["sha256"], safe["manifest_sha256"])
        patches = {entry["pol"]: entry for entry in safe["annotation_patches"]}
        self.assertEqual(set(patches), {"vv", "vh"})
        for entry in patches.values():
            self.assertRegex(entry["source_sha256"], HEX64)
            self.assertTrue(entry["reason"])
            self.assertTrue(entry["file"].replace("\\", "/").endswith(".xml"))
            edits = {
                edit["field"]: (edit["from"], edit["to"])
                for edit in entry["edits"]
            }
            self.assertEqual(edits["numberOfLines"], (16809, 3072))
            self.assertIn("productLastLineUtcTime", edits)

    def test_comparison_and_frame_check_are_recorded(self) -> None:
        comparison = self.manifest["qc"]["comparison"]
        self.assertTrue(comparison["performed"])
        self.assertEqual(comparison["sigma_bands"], {"vv": 1, "vh": 2})
        self.assertGreater(comparison["paired_pixels_in_aoi"], 200_000)
        for pol in ("vv", "vh"):
            self.assertIn("pearson_r", comparison["per_polarisation"][pol])
            displacement = comparison[f"displacement{'_vh' if pol == 'vh' else ''}"]
            self.assertTrue(
                all(abs(v) <= 3 for v in displacement["best_shift_px"]),
                displacement,
            )
        frame = comparison["frame_check"]
        self.assertTrue(frame["performed"])
        self.assertEqual(frame["window_origin_col_row"], [20599, 848])
        self.assertLess(abs(frame["azimuth_difference_lines"]["median"]), 1.0)
        model = frame["range_difference_height_model"]
        self.assertGreater(model["r_squared"], 0.9)
        self.assertLess(model["slope_samples_per_m"], 0.0)
        self.assertIn("SRGR", frame["attribution"])

    def test_report_only_and_scientific_validation_flags_are_honest(self) -> None:
        flags = self.manifest["qc"]["report_only_flags"]["usable_observations"]
        self.assertTrue(flags["flagged"])
        self.assertEqual(flags["s1_looks"], 1)
        self.assertLess(flags["s1_looks"], flags["minimum"])
        validation = self.manifest["qc"]["scientific_validation"]
        self.assertFalse(validation["performed"])
        self.assertTrue(validation["reason"])

    def test_limitations_cover_every_documented_deviation(self) -> None:
        joined = " ".join(self.manifest["limitations"]).lower()
        self.assertGreaterEqual(len(self.manifest["limitations"]), 6)
        self.assertIn("2024_1", joined)
        self.assertIn("thermal noise", joined)
        self.assertIn("hard filesystem cap", joined)
        self.assertIn("subset safe", joined)
        self.assertIn("usable-observation", joined)

    def test_validity_masks_and_floor_counts_are_recorded(self) -> None:
        engineering = self.manifest["qc"]["engineering"]
        masks = engineering["valid_masks"]
        self.assertEqual(masks["pixels_in_aoi"], masks["both_valid_in_aoi"])
        self.assertEqual(masks["unexpected_nodata_in_aoi"], 0)
        floors = engineering["noise_floor_pixels"]
        self.assertGreaterEqual(floors["vh"], floors["vv"])
        for pol in ("vv", "vh"):
            percentiles = engineering["db_percentiles_in_aoi"][pol]
            self.assertLess(percentiles["p50"], percentiles["p90"])
            self.assertLess(percentiles["p10"], percentiles["p99"])


@unittest.skipUnless(PROCESSED_DIR.is_dir(), "processed pilot outputs are not present")
class RecordedOutputIntegrityTests(unittest.TestCase):
    """Re-hash and re-check the real rasters when ``data/`` is available."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load_manifest()
        cls.grid = build_target_grid(AOI_BOUNDS["OBU"])

    def test_recorded_output_hashes_reverify(self) -> None:
        for record in self.manifest["outputs"]:
            path = REPO_ROOT / record["path"]
            self.assertTrue(path.is_file(), path)
            self.assertEqual(hash_file(path), record["sha256"], record["name"])
            self.assertEqual(path.stat().st_size, record["size_bytes"])

    def test_gamma_rasters_sit_exactly_on_the_frozen_lattice(self) -> None:
        expected = Affine(*self.grid.transform)
        for name in ("S1_gamma0_linear.tif", "S1_gamma0_db.tif"):
            with rasterio.open(PROCESSED_DIR / name) as src:
                self.assertEqual(src.crs.to_epsg(), 6933, name)
                self.assertEqual(src.transform, expected, name)
                self.assertEqual((src.height, src.width), (self.grid.height, self.grid.width))
                self.assertEqual(src.count, 2, name)
                self.assertEqual(src.descriptions, ("VV", "VH"), name)
                self.assertEqual(src.dtypes[0], "float32", name)
                self.assertTrue(np.isnan(src.nodata), name)
        with rasterio.open(PROCESSED_DIR / "S1_gamma0_quality.tif") as src:
            self.assertEqual(src.transform, expected)
            self.assertEqual(src.count, 4)
            self.assertEqual(
                src.descriptions, ("in_aoi", "vv_valid", "vh_valid", "both_valid")
            )
            self.assertEqual(src.dtypes[0], "uint8")

    def test_quality_band_one_is_the_aoi_mask(self) -> None:
        expected = aoi_mask(self.grid, AOI_BOUNDS["OBU"]).astype(np.uint8)
        with rasterio.open(PROCESSED_DIR / "S1_gamma0_quality.tif") as src:
            recorded = src.read(1)
        np.testing.assert_array_equal(recorded, expected)

    def test_gamma_is_finite_across_the_whole_aoi(self) -> None:
        mask = aoi_mask(self.grid, AOI_BOUNDS["OBU"])
        with rasterio.open(PROCESSED_DIR / "S1_gamma0_db.tif") as src:
            for band in (1, 2):
                values = src.read(band)
                self.assertTrue(np.isfinite(values[mask]).all(), band)

    def test_recorded_sigma_nought_hashes_still_match_task20(self) -> None:
        preservation = self.manifest["sigma0_preservation"]
        for name, record in preservation["files"].items():
            path = PROCESSED_DIR / name
            self.assertTrue(path.is_file(), path)
            self.assertEqual(hash_file(path), record["actual_sha256"], name)


@unittest.skipUnless(
    (REPO_ROOT / "data" / "interim" / "PILOT-OBU-2018-DRY" / "rtc_safe").is_dir(),
    "staged rtc SAFE is not present",
)
class StagedSafeIntegrityTests(unittest.TestCase):
    """The synthetic SAFE must match the hashes recorded in the manifest."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load_manifest()
        cls.safe = cls.manifest["recipe"]["safe_construction"]
        cls.stage = REPO_ROOT / "data" / "interim" / "PILOT-OBU-2018-DRY"

    def test_every_recorded_safe_file_rehashes(self) -> None:
        for record in self.safe["files"]:
            path = REPO_ROOT / record["path"]
            self.assertTrue(path.is_file(), path)
            self.assertEqual(hash_file(path), record["sha256"], record["name"])
            self.assertEqual(path.stat().st_size, record["size_bytes"])

    def test_annotation_sources_are_the_unpatched_staged_products(self) -> None:
        # the pre-patch annotation is the staged product annotation; the patch
        # must have been applied only in rtc_safe, never to the staged input
        for entry in self.safe["annotation_patches"]:
            staged = self.stage / f"S1_schema-product-{entry['pol']}.xml"
            self.assertTrue(staged.is_file(), staged)
            self.assertEqual(hash_file(staged), entry["source_sha256"], entry["pol"])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
