"""Synthetic aligned-window fixtures. No route, raster, account or data access."""

from dataclasses import replace
from hashlib import sha256
import unittest

from pilot.agreement import (
    AssetRevision,
    ClassOutput,
    GridSpec,
    PairedOutputs,
    WindowContract,
    compare_changes,
    compare_classes,
)
from pilot.scoring import (
    FEATURE_COLUMNS,
    ChangeState,
    ObservationSupport,
    PixelFeatures,
    WaterState,
    engineering_water_class,
)


def grid(width=4, height=2, xmin=100, ymax=200):
    return GridSpec(
        width, height, (20, 0, xmin, 0, -20, ymax),
        (xmin, ymax - 20 * height, xmin + 20 * width, ymax),
    )


def fixture_hash(label):
    return sha256(label.encode("utf-8")).hexdigest()


def window(year=2018, width=4, height=2, in_aoi=None):
    return WindowContract(
        cell_id=f"PILOT-LOK-{year}-DRY",
        grid=grid(width, height),
        in_aoi=in_aoi if in_aoi is not None else (True,) * (width * height),
        assets=(
            AssetRevision(f"synthetic-{year}-S1", "VV/VH", "v1"),
            AssetRevision(f"synthetic-{year}-T32NKP", "bands/SCL", "v2"),
            AssetRevision(f"synthetic-{year}-T31NHJ", "bands/SCL", "v3"),
        ),
        manifest_sha256=fixture_hash("synthetic manifest"),
        feature_recipe_sha256=fixture_hash("synthetic feature recipe"),
        scorer_source_sha256=fixture_hash("synthetic scorer source"),
    )


def classify(vv):
    values = dict.fromkeys(FEATURE_COLUMNS)
    values.update(VV_dB=vv, VH_dB=-24.0)
    support = ObservationSupport(3, 2) if vv is not None else ObservationSupport(0, 0)
    return engineering_water_class(PixelFeatures(values, ObservationSupport(0, 0), support, True))


def outputs(contract, local_vv, openeo_vv):
    local = ClassOutput("local", "synthetic-local", contract, tuple(map(classify, local_vv)))
    openeo = ClassOutput("openeo", "synthetic-openeo", contract, tuple(map(classify, openeo_vv)))
    return PairedOutputs(contract, local, openeo, local.payload_sha256, openeo.payload_sha256)


class ClassAgreementTests(unittest.TestCase):
    def test_disagreements_and_missing_values_have_separate_counts(self):
        contract = window(in_aoi=(True,) * 7 + (False,))
        pair = outputs(
            contract,
            (-22, -10, -22, None, -17, None, -14, None),
            (-24, -10, -10, -11, None, None, -15, None),
        )
        result = compare_classes(pair)
        self.assertEqual(result.purpose, "engineering_agreement")
        self.assertEqual(result.metric, "class")
        self.assertEqual((result.compared, result.matched), (4, 3))
        self.assertEqual((result.local_only, result.openeo_only, result.neither), (1, 1, 1))
        self.assertEqual(result.percentage, 75)
        self.assertFalse(result.meets_threshold)

    def test_empty_class_intersection_is_not_estimable(self):
        pair = outputs(window(width=2, height=1), (-22, None), (None, -10))
        result = compare_classes(pair)
        self.assertEqual((result.compared, result.local_only, result.openeo_only), (0, 1, 1))
        self.assertIsNone(result.percentage)
        self.assertIsNone(result.meets_threshold)

    def test_class_minimum_passes_at_98_percent_and_fails_below(self):
        contract = window(width=50, height=1)
        local_vv = (-20,) * 50
        at_limit = outputs(contract, local_vv, (-20,) * 49 + (-10,))
        below_limit = outputs(contract, local_vv, (-20,) * 48 + (-10, -10))
        self.assertEqual(compare_classes(at_limit).percentage, 98)
        self.assertTrue(compare_classes(at_limit).meets_threshold)
        self.assertFalse(compare_classes(below_limit).meets_threshold)

    def test_wrong_grid_is_rejected_even_if_both_routes_agree(self):
        expected = window()
        for mismatch in (grid(xmin=120), grid(width=2, height=4)):
            with self.subTest(grid=mismatch):
                actual = replace(expected, grid=mismatch)
                pair = outputs(actual, (-20,) * 8, (-20,) * 8)
                with self.assertRaisesRegex(ValueError, "grid differs"):
                    compare_classes(replace(pair, expected=expected))

    def test_nonmatching_extent_transform_pixel_size_and_crs_are_rejected(self):
        good = grid()
        examples = (
            ({"extent": (100, 140, 180, 200)}, "extent disagrees"),
            ({"width": 5}, "extent disagrees"),
            ({"height": 0}, "dimensions must be positive"),
            ({"transform": (20, 0, 101, 0, -20, 200)}, "20 m lattice"),
            ({"transform": (20, 1, 100, 0, -20, 200)}, "20 m lattice"),
            ({"transform": (10, 0, 100, 0, -10, 200)}, "20 m lattice"),
            ({"transform": (20, 0, 100.01, 0, -20, 200)}, "integer-metre grid"),
            ({"crs": "EPSG:4326"}, "EPSG:6933"),
            ({"nodata": -9999}, "null nodata"),
        )
        for kwargs, message in examples:
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ValueError, message):
                replace(good, **kwargs)

    def test_payload_size_raw_nodata_and_outside_aoi_values_fail(self):
        contract = window(width=2, height=1, in_aoi=(True, False))
        pair = outputs(contract, (-20, None), (-15, None))
        with self.assertRaisesRegex(ValueError, "payload size"):
            replace(pair.local, values=(WaterState.WATER,))
        for raw_code in (-9999, 0, float("nan"), "water"):
            with self.subTest(raw_code=raw_code), self.assertRaisesRegex(ValueError, "null nodata"):
                replace(pair.local, values=(raw_code, None))
        with self.assertRaisesRegex(ValueError, "in the AOI"):
            replace(pair.local, values=(WaterState.WATER, WaterState.WATER))

    def test_checksum_detects_changed_payload_or_runtime(self):
        pair = outputs(window(width=1, height=1), (-20,), (-20,))
        for change in ({"values": (WaterState.NON_WATER,)}, {"runtime_id": "changed-runtime"}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "payload SHA-256"):
                compare_classes(replace(pair, local=replace(pair.local, **change)))

    def test_recorded_hash_does_not_replace_pinned_asset_and_recipe_verification(self):
        expected = window(width=1, height=1)
        revision_change = replace(expected.assets[0], revision="unapproved-revision")
        examples = (
            {"assets": (revision_change,) + expected.assets[1:]},
            {"assets": tuple(asset for asset in expected.assets if not asset.product_id.endswith("T31NHJ"))},
            {"assets": tuple(asset for asset in expected.assets if not asset.product_id.endswith("T32NKP"))},
            {"feature_recipe_sha256": fixture_hash("different feature recipe")},
            {"scorer_source_sha256": fixture_hash("different scorer source")},
            {"manifest_sha256": fixture_hash("different manifest")},
            {"configuration_sha256": fixture_hash("different configuration")},
        )
        for change in examples:
            with self.subTest(change=change):
                pair = outputs(replace(expected, **change), (-20,), (-20,))
                with self.assertRaisesRegex(ValueError, "provenance differs"):
                    compare_classes(replace(pair, expected=expected))
        wrong_configuration = replace(expected, configuration_sha256=fixture_hash("another model"))
        pair = outputs(wrong_configuration, (-20,), (-20,))
        with self.assertRaisesRegex(ValueError, "unchanged engineering-only"):
            compare_classes(pair)
        with self.assertRaisesRegex(ValueError, "single pinned revision"):
            replace(expected, assets=expected.assets + (revision_change,))

    def test_matching_route_masks_cannot_hide_a_pinned_aoi_pixel(self):
        expected = window(width=2, height=1)
        narrowed = replace(expected, in_aoi=(True, False))
        pair = outputs(narrowed, (-20, None), (-20, None))
        with self.assertRaisesRegex(ValueError, "provenance differs"):
            compare_classes(replace(pair, expected=expected))

    def test_route_identity_and_frozen_manifest_scope_are_checked(self):
        pair = outputs(window(width=1, height=1), (-20,), (-20,))
        with self.assertRaisesRegex(ValueError, "Expected the openeo route output"):
            compare_classes(replace(pair, openeo=pair.local, openeo_sha256=pair.local_sha256))
        for cell in ("PILOT-LOK-2024-DRY", "PILOT-OBU-2025-DRY-R2"):
            with self.subTest(cell=cell), self.assertRaisesRegex(ValueError, "approved manifest scope"):
                replace(pair.expected, cell_id=cell)

    def test_digests_and_results_repeat_with_canonical_asset_order_and_grid_numbers(self):
        contract = window()
        pair = outputs(contract, (-20,) * 8, (-10,) * 8)
        equivalent = replace(
            contract,
            assets=tuple(reversed(contract.assets)),
            grid=replace(contract.grid, transform=tuple(map(float, contract.grid.transform))),
        )
        replay = outputs(equivalent, (-20,) * 8, (-10,) * 8)
        self.assertEqual(pair.local_sha256, replay.local_sha256)
        self.assertEqual(pair.openeo_sha256, replay.openeo_sha256)
        self.assertEqual(compare_classes(pair), compare_classes(replay))


class ChangeAgreementTests(unittest.TestCase):
    def test_all_four_codes_with_missing_and_incomparable_pixels(self):
        inside = (True,) * 7 + (False,)
        earlier = (-10, -20, -20, -10, -20, None, -20, None)
        before = outputs(window(in_aoi=inside), earlier, earlier)
        later_local = (-20, -10, -20, -10, None, -10, -20, None)
        later_open = (-20, -10, -20, -10, -20, -10, -20, None)
        after = outputs(window(2025, in_aoi=inside), later_local, later_open)
        comparable = (True,) * 6 + (False, True)

        result = compare_changes(before, after, comparable=comparable)
        expected = (
            ChangeState.GAIN, ChangeState.LOSS, ChangeState.STABLE_WATER, ChangeState.STABLE_NON_WATER,
        )
        self.assertEqual(result.local, expected + (None,) * 4)
        self.assertEqual(result.openeo, expected + (ChangeState.STABLE_WATER,) + (None,) * 3)
        self.assertEqual(result.agreement.metric, "change")
        self.assertEqual((result.agreement.compared, result.agreement.matched), (4, 4))
        counts = (result.agreement.openeo_only, result.agreement.neither, result.agreement.excluded)
        self.assertEqual(counts, (1, 1, 1))
        self.assertEqual(result, compare_changes(before, after, comparable=comparable))

    def test_change_minimum_passes_at_95_percent_and_fails_below(self):
        before = outputs(window(width=20, height=1), (-10,) * 20, (-10,) * 20)
        at_limit = outputs(window(2025, width=20, height=1), (-20,) * 20, (-20,) * 19 + (-10,))
        below_limit = outputs(window(2025, width=20, height=1), (-20,) * 20, (-20,) * 18 + (-10, -10))
        comparable = (True,) * 20
        self.assertEqual(compare_changes(before, at_limit, comparable=comparable).agreement.percentage, 95)
        self.assertTrue(compare_changes(before, at_limit, comparable=comparable).agreement.meets_threshold)
        self.assertFalse(compare_changes(before, below_limit, comparable=comparable).agreement.meets_threshold)

    def test_no_common_change_is_not_estimable(self):
        before = outputs(window(width=2, height=1), (-10, None), (None, -20))
        after = outputs(window(2025, width=2, height=1), (-20, -10), (-10, -20))
        result = compare_changes(before, after, comparable=(True, True))
        self.assertEqual(result.local, (ChangeState.GAIN, None))
        self.assertEqual(result.openeo, (None, ChangeState.STABLE_WATER))
        self.assertEqual((result.agreement.local_only, result.agreement.openeo_only), (1, 1))
        self.assertIsNone(result.agreement.percentage)
        self.assertIsNone(result.agreement.meets_threshold)

    def test_change_rejects_wrong_window_grid_recipe_or_mask(self):
        before = outputs(window(width=1, height=1), (-10,), (-10,))
        base = window(2025, width=1, height=1)
        for change, message in (
            ({"cell_id": "PILOT-LOK-2025-DRY-R2"}, "primary 2018 and 2025"),
            ({"cell_id": "PILOT-LOK-2025-WET"}, "same AOI and season"),
            ({"grid": grid(1, 1, xmin=120)}, "identical grid and AOI mask"),
            ({"feature_recipe_sha256": fixture_hash("new recipe")}, "same manifest, feature recipe"),
        ):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                after = outputs(replace(base, **change), (-20,), (-20,))
                compare_changes(before, after, comparable=(True,))

        after = outputs(base, (-20,), (-20,))
        for mask in ((), (1,)):
            with self.subTest(mask=mask), self.assertRaisesRegex(ValueError, "boolean comparability mask"):
                compare_changes(before, after, comparable=mask)
