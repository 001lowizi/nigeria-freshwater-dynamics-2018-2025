"""Tests for the Task 25 OBU wet-season candidate inventory (offline only)."""

import json
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from pilot.acquisition.wet_candidates import (
    CELL_ID,
    DEFAULT_INDEX,
    REQUIRED_S1_ASSETS,
    REQUIRED_S2_ASSETS,
    WINDOW,
    InventoryError,
    build_inventory,
    check_against_live,
    load_cell_record,
    local_status,
    required_assets,
    write_inventory,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
ACQUISITION_MANIFESTS = sorted(REPO_ROOT.glob("docs/datasets/*PILOT*acquisition*.json"))


def _fake_manifest(records):
    return {"cell_id": "PILOT-OBU-2018-DRY", "schema_version": 1, "records": records}


class RequiredAssetTests(unittest.TestCase):
    def test_unknown_collection_refused(self):
        with self.assertRaises(InventoryError):
            required_assets("sentinel-3-synergy")

    def test_required_assets_match_recorded_dry_acquisition(self):
        """The required-asset lists are what the approved design actually staged."""
        self.assertTrue(ACQUISITION_MANIFESTS, "no acquisition manifests found")
        by_sensor = {"S1": set(), "S2": set()}
        for path in ACQUISITION_MANIFESTS:
            manifest = json.loads(path.read_text(encoding="utf-8"))
            for record in manifest.get("records", []):
                by_sensor[record["sensor"]].add(record["asset_key"])
        self.assertEqual(by_sensor["S1"], set(REQUIRED_S1_ASSETS))
        self.assertEqual(by_sensor["S2"], set(REQUIRED_S2_ASSETS))

    def test_s2_requirements_cover_the_frozen_feature_inputs(self):
        for band in ("B02_10m", "B03_10m", "B04_10m", "B08_10m", "B11_20m", "B12_20m"):
            self.assertIn(band, REQUIRED_S2_ASSETS)
        self.assertIn("SCL_20m", REQUIRED_S2_ASSETS)

    def test_s1_requirements_cover_both_polarisations_and_annotation(self):
        self.assertIn("vv", REQUIRED_S1_ASSETS)
        self.assertIn("vh", REQUIRED_S1_ASSETS)
        for schema in ("calibration", "noise", "product"):
            for pol in ("vv", "vh"):
                self.assertIn(f"schema-{schema}-{pol}", REQUIRED_S1_ASSETS)


class DiscoveryRecordTests(unittest.TestCase):
    """The approved wet window and its candidates, as recorded by Task 19."""

    @classmethod
    def setUpClass(cls):
        cls.cell = load_cell_record(REPO_ROOT / DEFAULT_INDEX)

    def test_window_is_the_approved_wet_season(self):
        self.assertEqual(self.cell["cell_id"], CELL_ID)
        self.assertEqual(dict(self.cell["window"]), WINDOW)
        self.assertEqual(self.cell["aoi"], "OBU")
        self.assertEqual(self.cell["s2_tiles_approved"], ["T32NMM"])

    def test_candidate_counts_and_collections(self):
        candidates = self.cell["candidates"]
        self.assertEqual(len(candidates), 46)
        s1 = [c for c in candidates if c["collection"] == "sentinel-1-grd"]
        s2 = [c for c in candidates if c["collection"] == "sentinel-2-l2a"]
        self.assertEqual(len(s1), 23)
        self.assertEqual(len(s2), 23)

    def test_every_candidate_carries_the_recorded_fields(self):
        for candidate in self.cell["candidates"]:
            self.assertTrue(candidate["item_id"])
            self.assertTrue(candidate["acquisition_date"])
            self.assertGreaterEqual(candidate["datetime"][:10], WINDOW["start_inclusive"])
            self.assertLessEqual(candidate["acquisition_date"], WINDOW["end_inclusive"])
            self.assertGreater(candidate["coverage_fraction"], 0.0)
            self.assertLessEqual(candidate["coverage_fraction"], 1.0)
            self.assertTrue(candidate["eligible"])
            self.assertEqual(candidate["exclusion_reasons"], [])
            if candidate["collection"] == "sentinel-2-l2a":
                self.assertEqual(candidate["tile"], "T32NMM")
                self.assertIsInstance(candidate["cloud_cover"], (int, float))
            else:
                self.assertIsNone(candidate["tile"])
                self.assertIsNone(candidate["cloud_cover"])
                self.assertEqual(candidate["polarisations"], ["VV", "VH"])

    def test_no_wet_season_scene_meets_the_planning_cloud_limit(self):
        s2 = [c for c in self.cell["candidates"] if c["collection"] == "sentinel-2-l2a"]
        self.assertEqual(s2[0]["flags"]["cloud_le_40_planning"], False)
        self.assertEqual(min(c["cloud_cover"] for c in s2), 57.97)
        self.assertEqual(self.cell["s2"]["cloud_le_40"], 0)

    def test_sentinel_1_core_look_is_ascending_orbit_30_with_full_coverage(self):
        s1 = [c for c in self.cell["candidates"] if c["collection"] == "sentinel-1-grd"]
        core = [
            c
            for c in s1
            if c["orbit_state"] == "ascending"
            and c["relative_orbit"] == 30
            and c["flags"]["full_aoi_coverage"]
        ]
        self.assertEqual(len(core), 10)
        self.assertEqual(
            sorted(c["acquisition_date"] for c in core),
            self.cell["s1"]["recommendations"]["core_look_full_coverage_dates"],
        )
        self.assertEqual(
            self.cell["s1"]["recommendations"]["anchor_sensing_date"], "2018-09-04"
        )


class InventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inventory = build_inventory(
            index_path=REPO_ROOT / DEFAULT_INDEX,
            root=REPO_ROOT,
            manifest_paths=ACQUISITION_MANIFESTS,
        )

    def test_summary_counts(self):
        summary = self.inventory["summary"]
        self.assertEqual(summary["candidates_total"], 46)
        self.assertEqual(summary["sentinel_1_candidates"], 23)
        self.assertEqual(summary["sentinel_2_candidates"], 23)
        self.assertEqual(summary["sentinel_1_core_look_full_coverage"], 10)
        self.assertEqual(summary["sentinel_2_at_or_below_40_percent_cloud"], 0)
        self.assertEqual(summary["sentinel_2_lowest_cloud_percent"], 57.97)
        self.assertEqual(summary["required_assets_missing_anywhere"], [])

    def test_no_candidate_is_claimed_as_downloaded(self):
        """No wet-season product exists locally; absence is recorded, not assumed."""
        summary = self.inventory["summary"]
        self.assertEqual(summary["downloaded_and_verified"], 0)
        for record in self.inventory["candidates"]:
            self.assertFalse(record["downloaded"])
            self.assertEqual(record["local_state"], "not_downloaded")
            self.assertIsNone(record["local_path"])

    def test_records_carry_every_required_field(self):
        for record in self.inventory["candidates"]:
            for field in (
                "item_id",
                "product_name",
                "sensor",
                "platform",
                "acquisition_date",
                "datetime",
                "coverage_fraction",
                "footprint_bbox",
                "required_assets",
                "assets_present_in_catalogue",
                "required_assets_missing_from_catalogue",
                "downloaded",
                "local_state",
            ):
                self.assertIn(field, record)
            self.assertEqual(
                record["required_assets_missing_from_catalogue"],
                [],
                f"{record['item_id']} is missing required catalogue assets",
            )
            if record["sensor"] == "S1":
                self.assertIsNotNone(record["relative_orbit"])
                self.assertIn(record["orbit_state"], ("ascending", "descending"))
                self.assertIsNone(record["cloud_cover_percent"])
                self.assertIsNone(record["cloud_planning_limit_met"])
            else:
                self.assertEqual(record["mgrs_tile"], "T32NMM")
                self.assertIsNotNone(record["cloud_cover_percent"])

    def test_s1_and_s2_are_separable_by_required_assets(self):
        for record in self.inventory["candidates"]:
            expected = REQUIRED_S1_ASSETS if record["sensor"] == "S1" else REQUIRED_S2_ASSETS
            self.assertEqual(record["required_assets"], list(expected))

    def test_source_index_digest_is_recorded(self):
        generated = self.inventory["generated_from"]
        self.assertEqual(generated["discovery_index"], str(DEFAULT_INDEX))
        self.assertEqual(
            generated["discovery_index_sha256"],
            sha256((REPO_ROOT / DEFAULT_INDEX).read_bytes()).hexdigest(),
        )

    def test_recommendation_record_is_carried_forward(self):
        record = self.inventory["recommendation_record"]
        self.assertEqual(
            record["sentinel_1_anchor_item_ids"],
            [
                "S1A_IW_GRDH_1SDV_20180904T174517_20180904T174542_023552_0290A2_6F2F_COG"
            ],
        )
        self.assertEqual(len(record["sentinel_1_core_look_full_coverage_dates"]), 10)
        self.assertEqual(
            record["sentinel_2_primary_item_id"],
            "S2A_MSIL2A_20181027T094101_N0500_R036_T32NMM_20230705T032459",
        )
        self.assertEqual(len(record["shortlist_item_ids"]), 11)

    def test_live_recheck_absent_when_not_supplied(self):
        self.assertIsNone(self.inventory["live_recheck"])


class LocalStatusTests(unittest.TestCase):
    def test_states_for_missing_verified_and_broken_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "good.bin"
            good.write_bytes(b"wet-season bytes")
            bad = root / "bad.bin"
            bad.write_bytes(b"short")
            manifests = root / "acquisition.json"
            manifests.write_text(
                json.dumps(
                    _fake_manifest(
                        [
                            {
                                "item_id": "GOOD",
                                "asset_key": "vv",
                                "output": {
                                    "path": "good.bin",
                                    "size_bytes": good.stat().st_size,
                                    "sha256": sha256(good.read_bytes()).hexdigest(),
                                },
                            },
                            {
                                "item_id": "BAD",
                                "asset_key": "vv",
                                "output": {
                                    "path": "bad.bin",
                                    "size_bytes": 99,
                                    "sha256": "0" * 64,
                                },
                            },
                            {
                                "item_id": "ABSENT",
                                "asset_key": "vv",
                                "output": {"path": "nope.bin", "size_bytes": 5, "sha256": "1" * 64},
                            },
                            {"item_id": "NEVER_STAGED", "asset_key": "vh"},
                        ]
                    )
                ),
                encoding="utf-8",
            )
            status = local_status(
                ["GOOD", "BAD", "ABSENT", "NEVER_STAGED"],
                root=root,
                manifest_paths=[manifests],
            )
            self.assertEqual(status["GOOD"]["state"], "downloaded_verified")
            self.assertEqual(status["BAD"]["state"], "size_mismatch")
            self.assertEqual(status["ABSENT"]["state"], "not_downloaded")
            self.assertEqual(status["NEVER_STAGED"]["state"], "not_downloaded")

    def test_no_evidence_means_not_downloaded(self):
        status = local_status(["ANY"], root=Path("."), manifest_paths=[])
        self.assertEqual(status["ANY"]["state"], "not_downloaded")
        self.assertEqual(status["ANY"]["evidence"], [])


class LiveCheckTests(unittest.TestCase):
    def test_unsupported_collection_is_refused_before_any_request(self):
        from pilot.acquisition.wet_candidates import fetch_live_ids

        with self.assertRaises(InventoryError):
            fetch_live_ids(collections=("sentinel-3-synergy",))

    def _inventory(self, item_ids):
        return {
            "candidates": [
                {"item_id": item_id, "collection": "sentinel-1-grd"} for item_id in item_ids
            ]
        }

    def test_identical_id_sets_are_reported_identical(self):
        ids = ["b_item", "a_item"]
        result = check_against_live(self._inventory(ids), {"sentinel-1-grd": ids})
        entry = result["sentinel-1-grd"]
        self.assertTrue(entry["identical"])
        self.assertEqual(entry["recorded_count"], 2)
        self.assertEqual(entry["only_recorded"], [])
        self.assertEqual(entry["only_live"], [])

    def test_divergence_is_reported_not_hidden(self):
        result = check_against_live(
            self._inventory(["a_item", "b_item"]), {"sentinel-1-grd": ["a_item", "c_item"]}
        )
        entry = result["sentinel-1-grd"]
        self.assertFalse(entry["identical"])
        self.assertEqual(entry["only_recorded"], ["b_item"])
        self.assertEqual(entry["only_live"], ["c_item"])


class InventoryFileTests(unittest.TestCase):
    def test_wrong_window_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cell = load_cell_record(REPO_ROOT / DEFAULT_INDEX)
            cell = dict(cell)
            cell["window"] = {
                "start_inclusive": "2018-06-01",
                "end_inclusive": "2018-09-30",
                "end_exclusive_query": "2018-10-01",
            }
            index_path = root / "index.json"
            index_path.write_text(
                json.dumps({"cells": [cell]}), encoding="utf-8", newline="\n"
            )
            with self.assertRaises(InventoryError):
                build_inventory(
                    index_path=index_path,
                    root=root,
                    manifest_paths=[],
                )

    def test_missing_cell_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            index_path = Path(tmp) / "index.json"
            index_path.write_text(json.dumps({"cells": []}), encoding="utf-8", newline="\n")
            with self.assertRaises(InventoryError):
                load_cell_record(index_path)

    def test_written_file_is_deterministic_and_lf_only(self):
        inventory = build_inventory(
            index_path=REPO_ROOT / DEFAULT_INDEX,
            root=REPO_ROOT,
            manifest_paths=ACQUISITION_MANIFESTS,
            live_recheck={
                "checked_at_utc": "2026-12-19T00:00:00Z",
                "endpoint": "https://stac.dataspace.copernicus.eu/v1/search",
            },
        )
        with tempfile.TemporaryDirectory() as tmp:
            first = write_inventory(inventory, Path(tmp) / "a.json")
            second = write_inventory(inventory, Path(tmp) / "b.json")
            self.assertEqual(first.read_bytes(), second.read_bytes())
            raw = first.read_bytes()
            self.assertNotIn(b"\r\n", raw)
            parsed = json.loads(raw.decode("utf-8"))
            self.assertEqual(parsed["cell_id"], CELL_ID)
            self.assertEqual(len(parsed["candidates"]), 46)


if __name__ == "__main__":
    unittest.main()
