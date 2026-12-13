"""Offline catalogue request/parse tests using synthetic STAC and OData records."""

import unittest
from urllib.parse import unquote_plus

from pilot.acquisition.catalog import (
    AssetInfo,
    CatalogueError,
    ProductRecord,
    ProductRevisionConflict,
    deduplicate,
    detect_duplicates,
    detect_overlaps,
    missing_s2_tiles,
    odata_products_url,
    parse_odata_entry,
    parse_stac_item,
    records_for_cell,
    stac_search_body,
)
from pilot.acquisition.workload import get_cell

LOK_DRY = get_cell("PILOT-LOK-2018-DRY")


def s2_record(tile="T32NKP", date="2018-02-01", product_id=None, revision="N0500"):
    product_id = product_id or f"S2A_MSIL2A_20180201T100000_{revision}_R079_{tile}_TEST"
    return ProductRecord(
        collection="sentinel-2-l2a",
        product_id=product_id,
        acquisition_date=date,
        mission="SENTINEL-2",
        product_type="L2A",
        revision=revision,
        tile=tile,
        relative_orbit="R079",
        platform="sentinel-2a",
        size_bytes=150,
        assets=(
            AssetInfo("B02", "https://example.org/b02", 100),
            AssetInfo("SCL", "https://example.org/scl", 50),
        ),
    )


def stac_item(tile="T32NKP", baseline="05.00", date="2018-02-01T10:00:00Z"):
    return {
        "id": f"S2A_MSIL2A_20180201T100000_{baseline.replace('.', '')}_R079_{tile}_TEST",
        "collection": "sentinel-2-l2a",
        "properties": {
            "datetime": date,
            "platform": "sentinel-2a",
            "processing:baseline": baseline,
            "s2:mgrs_tile": tile,
            "relativeOrbitNumber": "79",
        },
        "assets": {
            "B02": {"href": "https://example.org/b02", "file:size": 100},
            "SCL": {"href": "https://example.org/scl", "file:size": 50},
        },
    }


class RequestBuilderTests(unittest.TestCase):
    def test_stac_body_uses_approved_bbox_and_half_open_window(self):
        body = stac_search_body(
            "sentinel-2-l2a", LOK_DRY.bbox, LOK_DRY.start_utc, LOK_DRY.end_utc
        )
        self.assertEqual(body["collections"], ["sentinel-2-l2a"])
        self.assertEqual(body["bbox"], list(LOK_DRY.bbox))
        self.assertEqual(
            body["datetime"], "2018-01-01T00:00:00Z/2018-04-01T00:00:00Z"
        )
        self.assertEqual(body["limit"], 100)

    def test_invalid_bbox_and_window_are_rejected(self):
        with self.assertRaises(CatalogueError):
            stac_search_body("sentinel-1-grd", (10, 5, 9, 6), "a", "b")
        with self.assertRaises(CatalogueError):
            stac_search_body(
                "sentinel-1-grd", (8, 5, 9, 6), "2018-04-01T00:00:00Z", "2018-01-01T00:00:00Z"
            )
        with self.assertRaises(CatalogueError):
            stac_search_body("unknown", (8, 5, 9, 6), "a", "b")

    def test_odata_url_encodes_collection_time_aoi_and_expansion(self):
        url = unquote_plus(
            odata_products_url(
                "sentinel-2-l2a", LOK_DRY.bbox, LOK_DRY.start_utc, LOK_DRY.end_utc
            )
        )
        self.assertIn("Collection/Name eq 'SENTINEL-2'", url)
        self.assertIn("ContentDate/Start ge 2018-01-01T00:00:00Z", url)
        self.assertIn("ContentDate/Start lt 2018-04-01T00:00:00Z", url)
        self.assertIn("OData.CSC.Intersects", url)
        self.assertIn("POLYGON((", url)
        self.assertIn("$expand=Attributes,Assets", url)


class StacParsingTests(unittest.TestCase):
    def test_parses_identity_tile_baseline_orbit_and_total_size(self):
        record = parse_stac_item(stac_item())
        self.assertEqual(record.tile, "T32NKP")
        self.assertEqual(record.revision, "05.00")
        self.assertEqual(record.relative_orbit, "R079")
        self.assertEqual(record.acquisition_date, "2018-02-01")
        self.assertEqual(record.size_bytes, 150)
        self.assertEqual(len(record.assets), 2)

    def test_mgrs_grid_code_and_id_fallback_are_supported(self):
        item = stac_item()
        item["properties"].pop("s2:mgrs_tile")
        item["properties"]["grid:code"] = "MGRS-32NKP"
        self.assertEqual(parse_stac_item(item).tile, "T32NKP")

        item = stac_item()
        item["properties"].pop("s2:mgrs_tile")
        self.assertEqual(parse_stac_item(item).tile, "T32NKP")

    def test_missing_collection_or_datetime_is_rejected(self):
        item = stac_item()
        item.pop("collection")
        with self.assertRaises(CatalogueError):
            parse_stac_item(item)
        item = stac_item()
        item["properties"].pop("datetime")
        with self.assertRaises(CatalogueError):
            parse_stac_item(item)


class OdataParsingTests(unittest.TestCase):
    def test_parses_attributes_assets_and_tile(self):
        entry = {
            "Id": "S2A_MSIL2A_20180201T100000_N0500_R079_T32NKP_TEST",
            "ContentDate": {"Start": "2018-02-01T10:00:00.000Z"},
            "Attributes": [
                {"Name": "processingBaseline", "Value": "05.00"},
                {"Name": "relativeOrbitNumber", "Value": "79"},
            ],
            "Assets": [
                {"Name": "B02", "Size": 100, "DownloadLink": "https://example.org/b02"},
                {"Name": "SCL", "Size": 50, "DownloadLink": "https://example.org/scl"},
            ],
        }
        record = parse_odata_entry(entry, "sentinel-2-l2a")
        self.assertEqual(record.tile, "T32NKP")
        self.assertEqual(record.revision, "05.00")
        self.assertEqual(record.relative_orbit, "R079")
        self.assertEqual(record.size_bytes, 150)


class DuplicateTests(unittest.TestCase):
    def test_exact_duplicates_are_reported_and_deduplicated(self):
        first = s2_record()
        second = s2_record()
        groups = detect_duplicates([first, second])
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0].count, 2)
        self.assertEqual(len(deduplicate([first, second])), 1)

    def test_conflicting_revisions_for_one_identifier_are_refused(self):
        # A revision change re-uses the identifier only in a malformed response;
        # deduplicate must refuse to pick one rather than silently replace it.
        first = s2_record(revision="N0500")
        second = s2_record(revision="N0511", product_id=first.product_id)
        with self.assertRaises(ProductRevisionConflict):
            deduplicate([first, second])
        # A reprocessed product with a genuinely new identifier is not a
        # duplicate; the manifest verification step reports it as changed.
        reprocessed = s2_record(
            revision="N0511",
            product_id="S2A_MSIL2A_20180201T100000_N0511_R079_T32NKP_TEST",
        )
        self.assertEqual(len(deduplicate([first, reprocessed])), 2)

    def test_overlap_groups_same_tile_date_but_keeps_lok_tiles_separate(self):
        first = s2_record(product_id="PRODUCT-A")
        second = s2_record(product_id="PRODUCT-B")
        groups = detect_overlaps([first, second])
        self.assertEqual(len(groups), 1)

        other_tile = s2_record(tile="T31NHJ", product_id="PRODUCT-C")
        self.assertEqual(detect_overlaps([first, other_tile]), ())


class CellSelectionTests(unittest.TestCase):
    def test_lok_keeps_both_tiles_and_excludes_other_cells(self):
        records = [
            s2_record(tile="T32NKP", product_id="PRIMARY"),
            s2_record(tile="T31NHJ", product_id="FALLBACK"),
            s2_record(tile="T32NMM", product_id="OBU-TILE"),
            s2_record(date="2018-05-01", product_id="OUTSIDE-WINDOW"),
        ]
        selected = records_for_cell(records, LOK_DRY)
        self.assertEqual({record.product_id for record in selected}, {"PRIMARY", "FALLBACK"})
        self.assertEqual(missing_s2_tiles(selected, LOK_DRY), ())

    def test_missing_lok_tile_is_reported_not_dropped(self):
        selected = records_for_cell([s2_record(tile="T32NKP")], LOK_DRY)
        self.assertEqual(missing_s2_tiles(selected, LOK_DRY), ("T31NHJ",))

    def test_approved_inclusive_last_day_is_included_and_next_day_excluded(self):
        self.assertEqual(LOK_DRY.end_date.isoformat(), "2018-03-31")
        self.assertEqual(LOK_DRY.end_utc, "2018-04-01T00:00:00Z")
        last_day = s2_record(date="2018-03-31", product_id="LAST-DAY")
        next_day = s2_record(date="2018-04-01", product_id="NEXT-DAY")
        selected = records_for_cell([last_day, next_day], LOK_DRY)
        self.assertEqual([record.product_id for record in selected], ["LAST-DAY"])


if __name__ == "__main__":
    unittest.main()
