"""Offline Sentinel-1 staging comparison and peak-scratch tests."""

import unittest

from pilot.acquisition.staging import (
    PER_CELL_LIMIT_BYTES,
    ROUTE_ODATA_ZIP,
    ROUTE_S3_PREFIX,
    ROUTE_S3_RANGES,
    StagingAssumptions,
    compare_staging,
    illustrative_assumptions,
    peak_estimate,
    recommend_sentinel1,
)


class EstimateTests(unittest.TestCase):
    def test_routes_have_distinct_and_ordered_peaks(self):
        assumptions = illustrative_assumptions()
        zip_peak = peak_estimate(ROUTE_ODATA_ZIP, assumptions)
        prefix_peak = peak_estimate(ROUTE_S3_PREFIX, assumptions)
        range_peak = peak_estimate(ROUTE_S3_RANGES, assumptions)
        self.assertGreater(zip_peak, prefix_peak)
        self.assertGreater(prefix_peak, range_peak)
        self.assertLess(range_peak, PER_CELL_LIMIT_BYTES)

    def test_safety_factor_and_common_terms_are_applied(self):
        assumptions = StagingAssumptions(
            archive_bytes=100,
            unpacked_product_bytes=200,
            needed_object_bytes=200,
            range_read_bytes=50,
            clipped_output_bytes=10,
            working_bytes=20,
            dem_bytes=30,
            orbit_bytes=5,
            safety_factor=1.5,
        )
        self.assertEqual(
            peak_estimate(ROUTE_ODATA_ZIP, assumptions), 548
        )
        self.assertEqual(
            peak_estimate(ROUTE_S3_PREFIX, assumptions), 398
        )
        self.assertEqual(
            peak_estimate(ROUTE_S3_RANGES, assumptions), 173
        )

    def test_invalid_assumptions_are_refused(self):
        with self.assertRaises(ValueError):
            StagingAssumptions(
                archive_bytes=-1,
                unpacked_product_bytes=1,
                needed_object_bytes=1,
                range_read_bytes=0,
                clipped_output_bytes=0,
                working_bytes=0,
                dem_bytes=0,
                orbit_bytes=0,
            )
        with self.assertRaises(ValueError):
            StagingAssumptions(
                archive_bytes=1,
                unpacked_product_bytes=1,
                needed_object_bytes=1,
                range_read_bytes=0,
                clipped_output_bytes=0,
                working_bytes=0,
                dem_bytes=0,
                orbit_bytes=0,
                safety_factor=0.9,
            )

    def test_compare_marks_full_product_routes_explicitly(self):
        options = {item.route: item for item in compare_staging(illustrative_assumptions())}
        self.assertTrue(options[ROUTE_ODATA_ZIP].full_product_download)
        self.assertTrue(options[ROUTE_S3_PREFIX].full_product_download)
        self.assertFalse(options[ROUTE_S3_RANGES].full_product_download)
        self.assertTrue(options[ROUTE_S3_RANGES].bounded_aoi_reads)


class RecommendationTests(unittest.TestCase):
    def test_recommends_ranges_only_when_all_prerequisites_are_qualified(self):
        decision = recommend_sentinel1(
            illustrative_assumptions(),
            signed_range_reader=True,
            cog_safe_available=True,
            rtc_engine_available=True,
            dem_available=True,
        )
        self.assertFalse(decision.blocked)
        self.assertEqual(decision.recommended_route, ROUTE_S3_RANGES)
        self.assertFalse(decision.requires_full_product_download)
        self.assertTrue(decision.bounded_aoi_reads)

    def test_missing_rtc_blocks_and_does_not_default_to_a_zip(self):
        decision = recommend_sentinel1(
            illustrative_assumptions(),
            signed_range_reader=True,
            cog_safe_available=True,
            rtc_engine_available=False,
            dem_available=True,
        )
        self.assertTrue(decision.blocked)
        self.assertEqual(decision.recommended_route, ROUTE_ODATA_ZIP)
        self.assertTrue(decision.requires_full_product_download)
        self.assertIn("no qualified local RTC engine", decision.blockers)
        self.assertIn("separate explicit approval", " ".join(decision.blockers))

    def test_an_over_limit_plan_blocks_without_a_recommendation(self):
        huge = StagingAssumptions(
            archive_bytes=30_000_000_000,
            unpacked_product_bytes=60_000_000_000,
            needed_object_bytes=30_000_000_000,
            range_read_bytes=10_000_000_000,
            clipped_output_bytes=5_000_000_000,
            working_bytes=5_000_000_000,
            dem_bytes=1_000_000_000,
            orbit_bytes=100_000_000,
        )
        decision = recommend_sentinel1(
            huge,
            signed_range_reader=True,
            cog_safe_available=True,
            rtc_engine_available=True,
            dem_available=True,
        )
        self.assertTrue(decision.blocked)
        self.assertIsNone(decision.recommended_route)
        self.assertIsNone(decision.peak_bytes)


if __name__ == "__main__":
    unittest.main()
