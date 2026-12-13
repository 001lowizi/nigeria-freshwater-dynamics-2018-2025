"""Offline tests for public STAC discovery analysis and snapshot writing."""

import gzip
import json
from pathlib import Path
import tempfile
import unittest

from pilot.acquisition.discovery import (
    FULL_COVERAGE,
    _recommend_s2,
    _s1_groups,
    analyse_item,
    build_index,
    coverage_fraction,
    snapshot_path,
    workload_entries,
    write_index,
    write_snapshot,
)
from pilot.acquisition.workload import get_cell

OBU_DRY = get_cell("PILOT-OBU-2018-DRY")
LOK_DRY = get_cell("PILOT-LOK-2018-DRY")


def polygon(west, south, east, north):
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [west, south],
                [east, south],
                [east, north],
                [west, north],
                [west, south],
            ]
        ],
    }


def s2_item(
    *,
    tile="T32NMM",
    date="2018-01-05T09:43:59.000000Z",
    cloud=12.5,
    baseline="N0500",
    version="05.00",
    asset_checksum="1620" + "a" * 64,
    product_id=None,
):
    compact = date.replace("-", "").replace(":", "")[:15]
    product_id = product_id or f"S2B_MSIL2A_{compact}_{baseline}_R036_{tile}_TEST"
    return {
        "id": product_id,
        "collection": "sentinel-2-l2a",
        "bbox": [8.284757, 6.034714, 8.375235, 6.125283],
        "geometry": polygon(8.284757, 6.034714, 8.375235, 6.125283),
        "properties": {
            "datetime": date,
            "platform": "sentinel-2b",
            "grid:code": f"MGRS-{tile.lstrip('T')}",
            "eo:cloud_cover": cloud,
            "processing:version": version,
            "product:type": "S2MSI2A",
            "sat:relative_orbit": 36,
            "sat:orbit_state": "descending",
            "statistics": {"water": 1.0, "high_proba_clouds": 5.0},
        },
        "assets": {
            "B02_10m": {
                "href": (
                    "s3://eodata/Sentinel-2/MSI/L2A/2018/01/05/"
                    f"{product_id}.SAFE/GRANULE/B02_10m.jp2"
                ),
                "type": "image/jp2",
                "roles": ["data", "reflectance", "gsd:10m"],
                "file:size": 100,
                "file:checksum": asset_checksum,
                "gsd": 10,
                "bands": [{"name": "B02"}],
            },
            "Product": {
                "href": "https://download.dataspace.copernicus.eu/odata/v1/"
                "Products(11111111-1111-1111-1111-111111111111)/$value",
                "type": "application/zip",
                "roles": ["data", "metadata", "archive"],
                "file:size": 200,
                "file:checksum": "d501" + "b" * 36,
            },
        },
        "links": [
            {
                "rel": "self",
                "href": f"https://stac.example/collections/sentinel-2-l2a/items/{product_id}",
            },
            {
                "rel": "enclosure",
                "href": (
                    "s3://eodata/Sentinel-2/MSI/L2A/2018/01/05/"
                    f"{product_id}.SAFE/"
                ),
            },
        ],
    }


def s1_item(
    *,
    item_id,
    date="2018-01-07T17:45:09.000000Z",
    platform="sentinel-1a",
    orbit=30,
    state="ascending",
    product_type="IW_GRDH_1S",
    mode="IW",
    geometry=None,
):
    return {
        "id": item_id,
        "collection": "sentinel-1-grd",
        "bbox": [8.284757, 6.034714, 8.375235, 6.125283],
        "geometry": geometry or polygon(8.284757, 6.034714, 8.375235, 6.125283),
        "properties": {
            "datetime": date,
            "platform": platform,
            "product:type": product_type,
            "sar:instrument_mode": mode,
            "sar:polarizations": ["VV", "VH"],
            "sat:relative_orbit": orbit,
            "sat:orbit_state": state,
        },
        "assets": {
            "vv": {
                "href": (
                    "s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2018/01/07/"
                    f"{item_id}.SAFE/measurement/vv.tiff"
                ),
                "type": "image/tiff",
                "roles": ["data"],
                "file:size": 50,
                "file:checksum": "1610" + "c" * 32,
            },
            "vh": {
                "href": (
                    "s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2018/01/07/"
                    f"{item_id}.SAFE/measurement/vh.tiff"
                ),
                "type": "image/tiff",
                "roles": ["data"],
                "file:size": 40,
                "file:checksum": "1610" + "d" * 32,
            },
        },
        "links": [
            {
                "rel": "self",
                "href": f"https://stac.example/collections/sentinel-1-grd/items/{item_id}",
            },
            {
                "rel": "enclosure",
                "href": (
                    "s3://eodata/Sentinel-1/SAR/IW_GRDH_1S-COG/2018/01/07/"
                    f"{item_id}.SAFE/"
                ),
            },
        ],
    }


class CoverageTests(unittest.TestCase):
    def test_full_and_partial_footprints(self):
        bbox = OBU_DRY.bbox
        self.assertEqual(coverage_fraction(polygon(*bbox), bbox), 1.0)
        west, south, east, north = bbox
        half = polygon(west, south, (west + east) / 2, north)
        self.assertGreater(coverage_fraction(half, bbox), 0.4)
        self.assertLess(coverage_fraction(half, bbox), 0.6)
        self.assertEqual(coverage_fraction(None, bbox), 0.0)


class S2CandidateTests(unittest.TestCase):
    def test_fields_and_eligibility(self):
        candidate = analyse_item(s2_item(), OBU_DRY)
        self.assertTrue(candidate.eligible)
        self.assertEqual(candidate.tile, "T32NMM")
        self.assertEqual(candidate.baseline, "N0500")
        self.assertEqual(candidate.processing_version, "05.00")
        self.assertEqual(candidate.cloud_cover, 12.5)
        self.assertTrue(candidate.flags["cloud_le_40_planning"])
        self.assertEqual(candidate.coverage_fraction, 1.0)
        self.assertEqual(len(candidate.assets), 2)
        self.assertEqual(candidate.to_dict()["total_asset_size_bytes"], 300)
        self.assertFalse(
            any("S1 processing baseline" in field for field in candidate.missing_fields)
        )

    def test_tile_outside_approved_list_is_ineligible(self):
        candidate = analyse_item(s2_item(tile="T31NHJ"), OBU_DRY)
        self.assertFalse(candidate.eligible)
        self.assertTrue(any("tile outside" in reason for reason in candidate.exclusion_reasons))

    def test_lok_requires_both_tiles_for_a_valid_pool(self):
        nkp = analyse_item(s2_item(tile="T32NKP"), LOK_DRY)
        nhj = analyse_item(s2_item(tile="T31NHJ"), LOK_DRY)
        self.assertTrue(nkp.eligible)
        self.assertTrue(nhj.eligible)

    def test_missing_cloud_cover_is_recorded(self):
        item = s2_item()
        del item["properties"]["eo:cloud_cover"]
        candidate = analyse_item(item, OBU_DRY)
        self.assertIsNone(candidate.cloud_cover)
        self.assertIn("eo:cloud_cover", candidate.missing_fields)
        self.assertFalse(candidate.flags["cloud_le_40_planning"])

    def test_partial_footprint_is_deprioritised(self):
        full = analyse_item(s2_item(date="2018-01-05T09:43:59.000000Z", cloud=30.0), OBU_DRY)
        west, south, east, north = OBU_DRY.bbox
        partial_item = s2_item(date="2018-01-10T09:43:59.000000Z", cloud=0.0)
        partial_item["geometry"] = polygon(west, south, (west + east) / 2, north)
        partial_item["bbox"] = [west, south, (west + east) / 2, north]
        partial = analyse_item(partial_item, OBU_DRY)
        self.assertLess(partial.coverage_fraction, 1.0)
        recommendations = _recommend_s2([partial, full], ("T32NMM",))
        self.assertEqual(
            recommendations["T32NMM"]["recommended_item_ids"][0], full.item_id
        )


class S1CandidateTests(unittest.TestCase):
    def test_iw_grdh_b_suffix_is_eligible_and_core_look(self):
        item = s1_item(
            item_id="S1B_IW_GRDH_1SDV_20180107T174409_TEST",
            date="2018-01-07T17:44:09.000000Z",
            platform="sentinel-1b",
            product_type="IW_GRDH_1S_B",
        )
        candidate = analyse_item(item, OBU_DRY)
        self.assertTrue(candidate.eligible)
        self.assertFalse(candidate.flags["core_s1_look"])  # S1B is not the frozen S1A look
        self.assertTrue(any("processing baseline" in field for field in candidate.missing_fields))

    def test_sm_mode_is_ineligible(self):
        item = s1_item(
            item_id="S1B_S1_GRDH_1SDV_20180709T172151_TEST",
            product_type="S1_GRDH_1S_B",
            mode="SM",
            orbit=161,
        )
        candidate = analyse_item(item, OBU_DRY)
        self.assertFalse(candidate.eligible)
        self.assertTrue(any("not IW" in reason for reason in candidate.exclusion_reasons))

    def test_core_look_requires_s1a_and_proposed_orbit(self):
        candidate = analyse_item(
            s1_item(item_id="S1A_IW_GRDH_1SDV_20180107T174509_TEST"), OBU_DRY
        )
        self.assertTrue(candidate.flags["core_s1_look"])
        self.assertTrue(candidate.flags["full_aoi_coverage"])

    def test_datatake_slices_are_grouped_and_union_coverage_used(self):
        west, south, east, north = OBU_DRY.bbox
        midpoint = (west + east) / 2
        first = analyse_item(
            s1_item(
                item_id="S1A_IW_GRDH_1SDV_20180107T174509_1_TEST",
                geometry=polygon(west, south, midpoint, north),
            ),
            OBU_DRY,
        )
        second = analyse_item(
            s1_item(
                item_id="S1A_IW_GRDH_1SDV_20180107T174509_2_TEST",
                geometry=polygon(midpoint, south, east, north),
            ),
            OBU_DRY,
        )
        groups = _s1_groups([first, second], OBU_DRY.bbox)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["item_count"], 2)
        self.assertGreaterEqual(groups[0]["coverage_fraction"], FULL_COVERAGE)
        self.assertTrue(groups[0]["full_aoi_coverage"])


class SnapshotTests(unittest.TestCase):
    def test_snapshot_is_gzipped_and_round_trips(self):
        body = {"collections": ["sentinel-2-l2a"], "limit": 100}
        response = {"numberReturned": 1, "numberMatched": None, "features": [s2_item()]}
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            metadata = write_snapshot(
                OBU_DRY,
                "sentinel-2-l2a",
                body,
                response,
                "Sun, 13 Dec 2026 00:00:00 GMT",
                base_dir=base,
            )
            path = snapshot_path(OBU_DRY, "sentinel-2-l2a", base)
            self.assertTrue(path.name.endswith(".json.gz"))
            payload = json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))
            self.assertEqual(payload["response"]["features"][0]["id"], s2_item()["id"])
            self.assertEqual(payload["request"]["body"], body)
            self.assertEqual(metadata["snapshot_bytes"], path.stat().st_size)
            self.assertEqual(len(metadata["snapshot_sha256"]), 64)

    def test_index_writer_and_totals(self):
        candidates = [analyse_item(s2_item(), OBU_DRY)]
        index = build_index(
            [OBU_DRY],
            [{"cell_id": OBU_DRY.cell_id, "collection": "sentinel-2-l2a"}],
            {OBU_DRY.cell_id: candidates},
        )
        self.assertEqual(index["totals"]["candidates"], 1)
        self.assertEqual(index["totals"]["s2_candidates"], 1)
        self.assertEqual(index["cells"][0]["s2"]["tiles_present"], ["T32NMM"])
        self.assertTrue(index["cells"][0]["shortlist_item_ids"])
        self.assertEqual(len(index["workload_entries"]), 13)
        self.assertEqual(
            index["replays"],
            [
                {
                    "cell_id": "PILOT-LOK-2025-DRY-R2",
                    "replays_cell_id": "PILOT-LOK-2025-DRY",
                    "same_query_as": "PILOT-LOK-2025-DRY",
                }
            ],
        )
        self.assertEqual(len(workload_entries()), 13)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "index.json"
            write_index(index, path)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["schema_version"], 1)


if __name__ == "__main__":
    unittest.main()
