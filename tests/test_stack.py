"""Tests for the Task 22 multi-acquisition observation stack.

Every test runs fully in a temporary directory against synthetic rasters: no
network socket, no real staging area, no provider credential. The fixture
reuses the approved optical chain output of ``tests.test_processing`` as the
primary date and adds synthetic Sentinel-2 dates plus gamma-nought manifests
for three Sentinel-1 looks, which is exactly the shape of the real cell stack.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import Affine

from pilot.acquisition.resources import ConcurrentJobError, SingleJobLock, hash_file
from pilot.acquisition.workload import AOI_BOUNDS
from pilot.processing import process_stack
from pilot.processing.errors import ProcessingError
from pilot.processing.grid import aoi_mask, build_target_grid
from pilot.processing.stack import (
    _composite,
    _sufficient_mask,
    _support_counts,
    half_month_bin,
)
from pilot.scoring import MIN_ACQUISITIONS, MIN_BINS

from tests.test_processing import (
    BANDS_10M,
    BANDS_20M,
    CELL_ID,
    SUB_AOI,
    run_process,
)

# Files of the primary fixture's Sentinel-2 staging area and their record keys.
S2_FILES = tuple(
    [(f"S2_{key}.jp2.tif", key, "s2_band") for key in (*BANDS_10M, *BANDS_20M)]
    + [
        ("S2_SCL_20m.jp2.tif", "SCL_20m", "s2_qa"),
        ("S2_MTD_MSIL2A.xml", "product_metadata", "s2_metadata"),
    ]
)
S1_FILES = (("S1_vv.tif", "vv", "s1_measurement"), ("S1_vh.tif", "vh", "s1_measurement"))

VV_LINEAR = 0.02  # -16.99 dB: above the -17 dB engineering water cut
VH_LINEAR = 0.005


def _record(
    asset_key: str,
    sensor: str,
    kind: str,
    path: Path,
    item_id: str,
    date_iso: str,
) -> dict:
    return {
        "asset_key": asset_key,
        "sensor": sensor,
        "kind": kind,
        "item_id": item_id,
        "product_name": item_id,
        "acquisition_date": date_iso,
        "output": {
            "path": str(path),
            "size_bytes": path.stat().st_size,
            "sha256": hash_file(path),
        },
    }


def _write_manifest(path: Path, records: list[dict]) -> Path:
    manifest = {
        "schema_version": 1,
        "cell_id": CELL_ID,
        "aoi_bounds_wgs84": list(AOI_BOUNDS["OBU"]),
        "records": records,
    }
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return path


def stage_s2(root: Path, item_id: str, date_iso: str) -> Path:
    """Copy the primary fixture's Sentinel-2 assets into a new product dir."""
    src = root / "staging"
    dst = root / f"staging_{item_id}"
    dst.mkdir(parents=True, exist_ok=True)
    records = []
    for filename, asset_key, kind in S2_FILES:
        target = dst / filename
        shutil.copy2(src / filename, target)
        records.append(_record(asset_key, "S2", kind, target, item_id, date_iso))
    return _write_manifest(dst / "acquisition.json", records)


def stage_s1(root: Path, item_id: str, date_iso: str) -> Path:
    """Copy the primary fixture's Sentinel-1 measurements into a new product dir."""
    src = root / "staging"
    dst = root / f"staging_{item_id}"
    dst.mkdir(parents=True, exist_ok=True)
    records = []
    for filename, asset_key, kind in S1_FILES:
        target = dst / filename
        shutil.copy2(src / filename, target)
        records.append(_record(asset_key, "S1", kind, target, item_id, date_iso))
    return _write_manifest(dst / "acquisition.json", records)


def write_rtc(
    root: Path,
    acq_manifest: Path,
    item_id: str,
    date_iso: str,
    *,
    vv: float = VV_LINEAR,
    vh: float = VH_LINEAR,
    lattice_shift_m: float = 0.0,
) -> Path:
    """Synthesise one gamma-nought manifest plus its two on-lattice rasters."""
    grid = build_target_grid(SUB_AOI)
    transform = Affine(*grid.transform)
    if lattice_shift_m:
        transform = Affine(
            transform.a, transform.b, transform.c + lattice_shift_m,
            transform.d, transform.e, transform.f,
        )
    out = root / f"rtc_{item_id}"
    out.mkdir(parents=True, exist_ok=True)
    shape = (grid.height, grid.width)
    base = {
        "driver": "GTiff",
        "height": grid.height,
        "width": grid.width,
        "transform": transform,
        "crs": grid.crs,
        "compress": "deflate",
        "tiled": True,
        "blockxsize": 256,
        "blockysize": 256,
    }
    linear = out / "S1_gamma0_linear.tif"
    with rasterio.open(linear, "w", count=2, dtype="float32", **base) as dst:
        dst.write(np.full(shape, vv, dtype=np.float32), 1)
        dst.write(np.full(shape, vh, dtype=np.float32), 2)
        dst.set_band_description(1, "VV")
        dst.set_band_description(2, "VH")
    in_aoi = aoi_mask(grid, SUB_AOI).astype(np.uint8)
    quality = out / "S1_gamma0_quality.tif"
    with rasterio.open(quality, "w", count=4, dtype="uint8", **base) as dst:
        dst.write(in_aoi, 1)
        dst.write(np.ones(shape, dtype=np.uint8), 2)
        dst.write(np.ones(shape, dtype=np.uint8), 3)
        dst.write(in_aoi, 4)
        for index, name in enumerate(("in_aoi", "vv_valid", "vh_valid", "both_valid"), 1):
            dst.set_band_description(index, name)
    outputs = []
    for path, bands in ((linear, ("VV", "VH")), (quality, ("in_aoi", "vv_valid", "vh_valid", "both_valid"))):
        outputs.append(
            {
                "name": path.name,
                "path": str(path),
                "bands": list(bands),
                "size_bytes": path.stat().st_size,
                "sha256": hash_file(path),
            }
        )
    manifest = {
        "schema_version": 1,
        "cell_id": CELL_ID,
        "stage": "rtc_gamma0",
        "inputs": [
            {"sensor": "S1", "item_id": item_id, "acquisition_date": date_iso}
        ],
        "source_acquisition_manifest": {
            "path": str(acq_manifest),
            "sha256": hash_file(acq_manifest),
        },
        "outputs": outputs,
    }
    path = root / f"rtc_{item_id}.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return path


def build_env(
    root: Path,
    *,
    extra_s2: tuple[tuple[str, str], ...] = (
        ("S2_TEST_ITEM_B", "2018-01-05"),
        ("S2_TEST_ITEM_C", "2018-01-30"),
    ),
    extra_s1: tuple[tuple[str, str], ...] = (
        ("S1_TEST_ITEM_B", "2018-01-20"),
        ("S1_TEST_ITEM_C", "2018-03-05"),
    ),
    rtc_overrides: dict[str, dict] | None = None,
) -> dict:
    """Primary optical run plus the additional dates and gamma-nought manifests."""
    run_process(root, aoi=SUB_AOI)
    primary_acq = root / "acquisition.json"
    primary = json.loads(primary_acq.read_text(encoding="utf-8"))
    s1_records = [r for r in primary["records"] if r["sensor"] == "S1"]
    primary_s1_item = s1_records[0]["item_id"]
    primary_s1_date = s1_records[0]["acquisition_date"]

    acq_paths = [primary_acq]
    for item_id, date_iso in extra_s2:
        acq_paths.append(stage_s2(root, item_id, date_iso))
    s1_paths = {primary_s1_item: primary_acq}
    for item_id, date_iso in extra_s1:
        staged = stage_s1(root, item_id, date_iso)
        s1_paths[item_id] = staged
        acq_paths.append(staged)

    rtc_overrides = rtc_overrides or {}
    rtc_paths = []
    for item_id, acq_path in s1_paths.items():
        date_iso = (
            primary_s1_date
            if acq_path == primary_acq
            else json.loads(acq_path.read_text(encoding="utf-8"))["records"][0][
                "acquisition_date"
            ]
        )
        rtc_paths.append(
            write_rtc(root, acq_path, item_id, date_iso, **rtc_overrides.get(item_id, {}))
        )
    return {
        "acq": acq_paths,
        "rtc": rtc_paths,
        "optical": root / "processing.json",
        "staging": root / "staging",
        "output": root / "processed",
        "provenance": root / "stack.json",
        "ledger": root / "ledger.json",
        "lock": root / "single_job.lock",
        "root": root,
        "s1_items": list(s1_paths),
    }


def run_stack(env: dict, **overrides: object) -> dict:
    kwargs: dict = {
        "acquisition_manifests": env["acq"],
        "optical_manifest": env["optical"],
        "rtc_manifests": env["rtc"],
        "staging_dir": env["staging"],
        "output_dir": env["output"],
        "provenance_path": env["provenance"],
        "ledger_path": env["ledger"],
        "lock_path": env["lock"],
        "aoi": SUB_AOI,
    }
    kwargs.update(overrides)
    return process_stack(CELL_ID, **kwargs)


class _StackTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)


# --------------------------------------------------------------------------
# pure helpers
# --------------------------------------------------------------------------


class HalfMonthBinTests(unittest.TestCase):
    def test_the_frozen_half_month_boundaries(self) -> None:
        self.assertEqual(half_month_bin(date(2018, 1, 1)), (2018, 1, 0))
        self.assertEqual(half_month_bin(date(2018, 1, 15)), (2018, 1, 0))
        self.assertEqual(half_month_bin(date(2018, 1, 16)), (2018, 1, 1))
        self.assertEqual(half_month_bin(date(2018, 2, 28)), (2018, 2, 1))
        self.assertEqual(half_month_bin(date(2018, 4, 1)), (2018, 4, 0))

    def test_a_non_date_is_rejected(self) -> None:
        with self.assertRaises(ProcessingError):
            half_month_bin("2018-01-15")  # type: ignore[arg-type]
        with self.assertRaises(ProcessingError):
            half_month_bin(True)  # type: ignore[arg-type]


class CompositeTests(unittest.TestCase):
    def test_bin_median_then_equal_weight_across_bin_median(self) -> None:
        first = np.array([[1.0, 2.0], [np.nan, np.nan]], dtype=np.float32)
        second = np.array([[3.0, np.nan], [np.nan, 4.0]], dtype=np.float32)
        third = np.array([[5.0, 7.0], [np.nan, 8.0]], dtype=np.float32)
        bins = [(2018, 1, 0), (2018, 1, 1), (2018, 1, 1)]
        out = _composite([first, second, third], bins)
        # bin 0 keeps [1, 2]; bin 1 medians to [4, 7]/[nan, 6]; the
        # across-bin median then yields [2.5, 4.5]/[nan, 6].
        expected = np.array([[2.5, 4.5], [np.nan, 6.0]], dtype=np.float32)
        np.testing.assert_allclose(out, expected, equal_nan=True)
        self.assertEqual(out.dtype, np.float32)

    def test_missing_observations_stay_nan(self) -> None:
        only = np.array([[np.nan, 1.0]], dtype=np.float32)
        out = _composite([only], [(2018, 1, 0)])
        np.testing.assert_allclose(out, [[np.nan, 1.0]], equal_nan=True)

    def test_support_counts_per_pixel_acquisition_and_bin_totals(self) -> None:
        valid = [
            np.array([[True, False]]),
            np.array([[False, False]]),
            np.array([[True, True]]),
        ]
        bins = [(2018, 1, 0), (2018, 1, 0), (2018, 1, 1)]
        acquisitions, bins_used = _support_counts(valid, bins)
        self.assertEqual(acquisitions.tolist(), [[2, 1]])
        self.assertEqual(bins_used.tolist(), [[2, 1]])

    def test_sufficient_mask_follows_the_frozen_g7_contract(self) -> None:
        acquisitions = np.array([[3, 2], [3, 3]])
        bins = np.array([[2, 2], [1, 3]])
        mask = _sufficient_mask(acquisitions, bins)
        np.testing.assert_array_equal(
            mask, np.array([[True, False], [False, True]])
        )


# --------------------------------------------------------------------------
# the stack
# --------------------------------------------------------------------------


class ProcessStackTests(_StackTestCase):
    def test_the_cell_reaches_the_g7_minimum_and_writes_the_stack(self) -> None:
        env = build_env(self.root)
        manifest = run_stack(env)

        g7 = manifest["g7_assessment"]
        self.assertTrue(g7["cell_ready_for_paired_route_comparison"])
        self.assertEqual(
            g7["cell_level"]["S2"],
            {"acquisitions": 3, "bins": 3, "sufficient": True},
        )
        self.assertEqual(
            g7["cell_level"]["S1"],
            {"acquisitions": 3, "bins": 3, "sufficient": True},
        )
        self.assertEqual(g7["thresholds"]["min_acquisitions"], MIN_ACQUISITIONS)
        self.assertEqual(g7["thresholds"]["min_bins"], MIN_BINS)
        self.assertFalse(g7["frozen_scorer_executed"])
        self.assertTrue(g7["usable_observations_floor_is_report_only"])
        self.assertEqual(g7["exclusions"], [])
        self.assertEqual(
            g7["claims_made"],
            {"accuracy": False, "validation": False, "national": False, "causal": False},
        )

        qc = manifest["qc"]
        self.assertTrue(qc["input_integrity"]["all_sha256_match"])
        self.assertEqual(
            qc["input_integrity"]["acquisition_records_verified"],
            qc["input_integrity"]["acquisition_records_recorded"],
        )
        self.assertGreater(qc["input_integrity"]["processing_outputs_rehashed"], 0)
        self.assertTrue(qc["grid_consistency"]["all_on_frozen_lattice"])
        self.assertGreater(qc["grid_consistency"]["files_checked"], 0)
        self.assertTrue(qc["determinism"]["identical"])
        self.assertTrue(qc["sigma0_preservation_reverified"]["all_preserved"])
        self.assertFalse(qc["scientific_validation"]["performed"])
        self.assertFalse(qc["report_only_flags"]["usable_observations"]["flagged"])
        self.assertIn("No hard filesystem cap", manifest["storage"]["note"])
        self.assertFalse(manifest["storage"]["hard_filesystem_cap_enforced"])

        out = env["output"]
        for name, bands in (
            ("S2_features_composite_20m.tif", 9),
            ("S1_gamma0_composite_db.tif", 2),
            ("observation_support_20m.tif", 4),
            ("S1_engineering_water_class_20m.tif", 1),
        ):
            path = out / name
            self.assertTrue(path.is_file(), name)
            with rasterio.open(path) as src:
                self.assertEqual(src.count, bands, name)
        self.assertTrue((out / "S2_20180105" / "S2_reflectance_20m.tif").is_file())
        self.assertTrue((out / "S2_20180130" / "S2_quality_20m.tif").is_file())

        grid = build_target_grid(SUB_AOI)
        in_aoi = aoi_mask(grid, SUB_AOI)
        with rasterio.open(out / "S1_gamma0_composite_db.tif") as src:
            vv_db = src.read(1)
            vh_db = src.read(2)
        # All three looks carry the same linear power, so the composite - after
        # the single linear-to-dB conversion - must reproduce it exactly.
        np.testing.assert_allclose(
            vv_db[in_aoi], 10.0 * np.log10(VV_LINEAR), rtol=1e-5
        )
        np.testing.assert_allclose(
            vh_db[in_aoi], 10.0 * np.log10(VH_LINEAR), rtol=1e-5
        )

        with rasterio.open(out / "observation_support_20m.tif") as src:
            self.assertEqual(src.dtypes[0], "uint8")
            optical_acq = src.read(1)
            optical_bins = src.read(2)
            radar_acq = src.read(3)
            radar_bins = src.read(4)
        self.assertEqual(int(optical_acq.max()), 3)
        self.assertEqual(int(optical_bins.max()), 3)
        np.testing.assert_array_equal(radar_acq[in_aoi], 3)
        np.testing.assert_array_equal(radar_bins[in_aoi], 3)
        np.testing.assert_array_equal(radar_acq[~in_aoi], 0)

        with rasterio.open(out / "S1_engineering_water_class_20m.tif") as src:
            self.assertEqual(src.nodata, 255)
            codes = src.read(1)
        # VV sits above the -17 dB engineering cut, so every supported pixel
        # is NON_WATER and everything outside the AOI stays nodata.
        np.testing.assert_array_equal(codes[in_aoi], 2)
        np.testing.assert_array_equal(codes[~in_aoi], 255)

        sources = manifest["sources"]
        self.assertEqual(len(sources["acquisition_manifests"]), 5)
        self.assertEqual(len(sources["gamma_nought_manifests"]), 3)
        per_date = manifest["per_date"]
        self.assertEqual(len(per_date["S2"]), 3)
        self.assertEqual(len(per_date["S1"]), 3)
        self.assertEqual(
            {entry["source"] for entry in per_date["S2"]},
            {"processed_primary", "decoded_in_stack"},
        )
        self.assertEqual(
            manifest["window"]["end_exclusive"], "2018-04-01"
        )
        self.assertEqual(manifest["observations"]["S2"]["thresholds"]["min_acquisitions"], 3)

        # The manifest itself is the provenance record written to disk.
        on_disk = json.loads(env["provenance"].read_text(encoding="utf-8"))
        self.assertEqual(on_disk["cell_id"], CELL_ID)
        self.assertEqual(
            [entry["sha256"] for entry in on_disk["outputs"]],
            [entry["sha256"] for entry in manifest["outputs"]],
        )
        self.assertTrue(env["lock"].parent.is_dir())
        self.assertFalse(env["lock"].exists(), "the single-job lock must be released")

    def test_composites_are_byte_identical_across_runs(self) -> None:
        env = build_env(self.root)
        run_stack(env)
        second = run_stack(
            env,
            output_dir=self.root / "processed2",
            provenance_path=self.root / "stack2.json",
        )
        first_sha = {
            entry["name"]: entry["sha256"]
            for entry in json.loads(env["provenance"].read_text(encoding="utf-8"))[
                "outputs"
            ]
        }
        second_sha = {entry["name"]: entry["sha256"] for entry in second["outputs"]}
        self.assertEqual(first_sha, second_sha)
        self.assertTrue(second["qc"]["determinism"]["identical"])

    def test_engineering_diagnostic_flags_water_below_the_cut(self) -> None:
        env = build_env(
            self.root,
            rtc_overrides={
                item: {"vv": 0.001}
                for item in ("S1_TEST_ITEM", "S1_TEST_ITEM_B", "S1_TEST_ITEM_C")
            },
        )
        manifest = run_stack(env)
        self.assertTrue(
            manifest["g7_assessment"]["engineering_water_class"]["performed"]
        )
        with rasterio.open(
            env["output"] / "S1_engineering_water_class_20m.tif"
        ) as src:
            codes = src.read(1)
        in_aoi = aoi_mask(build_target_grid(SUB_AOI), SUB_AOI)
        np.testing.assert_array_equal(codes[in_aoi], 1)  # WATER
        self.assertEqual(set(np.unique(codes).tolist()), {1, 255})
        self.assertEqual(
            manifest["g7_assessment"]["engineering_water_class"]["pixels_in_aoi"][
                "water"
            ],
            int(in_aoi.sum()),
        )
        # The diagnostic stays report-only: it never flips the G7 readiness.
        self.assertTrue(manifest["g7_assessment"]["cell_ready_for_paired_route_comparison"])


class ProcessStackGuardTests(_StackTestCase):
    def test_a_tampered_staged_input_stops_before_any_write(self) -> None:
        env = build_env(self.root)
        victim = self.root / "staging_S2_TEST_ITEM_B" / "S2_B02_10m.jp2.tif"
        with victim.open("ab") as handle:
            handle.write(b"tamper")
        with self.assertRaises(ProcessingError):
            run_stack(env)
        self.assertFalse((env["output"] / "S2_features_composite_20m.tif").exists())
        self.assertFalse(env["provenance"].exists())

    def test_a_tampered_primary_processing_output_stops_before_any_write(self) -> None:
        env = build_env(self.root)
        victim = env["output"] / "S2_indices_20m.tif"
        with victim.open("ab") as handle:
            handle.write(b"tamper")
        with self.assertRaises(ProcessingError):
            run_stack(env)
        self.assertFalse((env["output"] / "S2_features_composite_20m.tif").exists())
        self.assertFalse(env["provenance"].exists())

    def test_an_acquired_look_without_gamma_nought_manifest_is_rejected(self) -> None:
        env = build_env(self.root)
        env["rtc"] = env["rtc"][:1]
        with self.assertRaisesRegex(ProcessingError, "no gamma-nought manifest"):
            run_stack(env)
        self.assertFalse(env["provenance"].exists())

    def test_out_of_window_acquisitions_are_excluded_and_recorded(self) -> None:
        env = build_env(
            self.root,
            extra_s2=(
                ("S2_TEST_ITEM_B", "2018-01-05"),
                ("S2_TEST_ITEM_D", "2018-04-10"),
            ),
        )
        manifest = run_stack(env)
        g7 = manifest["g7_assessment"]
        self.assertFalse(g7["cell_ready_for_paired_route_comparison"])
        self.assertEqual(g7["cell_level"]["S2"]["acquisitions"], 2)
        self.assertEqual(len(g7["exclusions"]), 1)
        exclusion = g7["exclusions"][0]
        self.assertEqual(exclusion["item_id"], "S2_TEST_ITEM_D")
        self.assertIn("outside the approved window", exclusion["reason"])
        self.assertEqual(
            manifest["qc"]["input_integrity"]["acquisition_records_excluded_out_of_window"],
            len(S2_FILES),
        )
        self.assertTrue(
            manifest["qc"]["input_integrity"]["all_sha256_match"],
            "excluded records are counted separately, not as verified inputs",
        )

    def test_two_gamma_nought_manifests_covering_one_look_are_rejected(self) -> None:
        env = build_env(self.root)
        duplicate = json.loads(env["rtc"][0].read_text(encoding="utf-8"))
        duplicate["inputs"] = [
            {"sensor": "S1", "item_id": item, "acquisition_date": "2018-02-10"}
            for item in env["s1_items"]
        ]
        duplicate_path = self.root / "rtc_duplicate.json"
        duplicate_path.write_text(
            json.dumps(duplicate, indent=2) + "\n", encoding="utf-8"
        )
        env["rtc"] = [*env["rtc"], duplicate_path]
        with self.assertRaisesRegex(ProcessingError, "Two gamma-nought manifests"):
            run_stack(env)
        self.assertFalse(env["provenance"].exists())

    def test_a_broken_provenance_chain_is_rejected(self) -> None:
        env = build_env(self.root)
        broken = json.loads(env["rtc"][1].read_text(encoding="utf-8"))
        broken["source_acquisition_manifest"]["sha256"] = "0" * 64
        broken_path = self.root / "rtc_broken.json"
        broken_path.write_text(json.dumps(broken, indent=2) + "\n", encoding="utf-8")
        env["rtc"] = [env["rtc"][0], broken_path, env["rtc"][2]]
        with self.assertRaisesRegex(ProcessingError, "provenance chain"):
            run_stack(env)
        self.assertFalse(env["provenance"].exists())

    def test_a_gamma_nought_raster_off_the_frozen_lattice_is_rejected(self) -> None:
        env = build_env(
            self.root,
            rtc_overrides={
                "S1_TEST_ITEM_B": {"lattice_shift_m": 10.0},
            },
        )
        with self.assertRaisesRegex(ProcessingError, "frozen lattice"):
            run_stack(env)
        self.assertFalse((env["output"] / "S2_features_composite_20m.tif").exists())
        self.assertFalse(env["provenance"].exists())

    def test_the_single_job_lock_is_respected(self) -> None:
        env = build_env(self.root)
        holder = SingleJobLock(env["lock"])
        holder.acquire()
        try:
            with self.assertRaises(ConcurrentJobError):
                run_stack(env)
        finally:
            holder.release()
        self.assertFalse(env["provenance"].exists())

    def test_an_unknown_cell_is_rejected(self) -> None:
        env = build_env(self.root)
        with self.assertRaises(Exception):
            process_stack(
                "PILOT-DOES-NOT-EXIST",
                acquisition_manifests=env["acq"],
                optical_manifest=env["optical"],
                rtc_manifests=env["rtc"],
                staging_dir=env["staging"],
                output_dir=env["output"],
                provenance_path=env["provenance"],
                ledger_path=env["ledger"],
                lock_path=env["lock"],
                aoi=SUB_AOI,
            )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
