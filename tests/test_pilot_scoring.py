"""Synthetic scalar inputs; no imagery, service or fitted model is used."""

from dataclasses import FrozenInstanceError, replace
from hashlib import sha256
import math
import unittest

from pilot.scoring import (
    CLASS_ORDER,
    ENGINEERING_CONFIGURATION_SHA256,
    FEATURE_COLUMNS,
    OPTICAL_FEATURES,
    ChangeState,
    FrozenModelConfig,
    FrozenScorer,
    ObservationSupport,
    PixelFeatures,
    SurfaceState,
    WaterState,
    categorical_change,
    engineering_water_class,
    water_class,
)


MODEL = b"synthetic model fixture"
CALIBRATION = b"synthetic calibration fixture"
CONFIG = FrozenModelConfig(sha256(MODEL).hexdigest(), sha256(CALIBRATION).hexdigest(), "fixture")
SUPPORTED = ObservationSupport(3, 2)


def pixel(**overrides):
    synthetic_values = (0.0, 0.2, -0.01, 0.4, 0.5, 0.6, None, 0.1, 0.7, -20.0, -24.0)
    values = dict(zip(FEATURE_COLUMNS, synthetic_values))
    row = PixelFeatures(values, SUPPORTED, SUPPORTED, True, "fixture-domain")
    return replace(row, **overrides)


class FrozenScoringTests(unittest.TestCase):
    def scorer(self, probabilities=(0.8, 0.1, 0.1), config=CONFIG):
        self.inputs = []

        def loader(model, calibration):
            self.assertEqual((model, calibration), (MODEL, CALIBRATION))

            def predict(vector):
                self.inputs.append(vector)
                return probabilities

            return predict

        return FrozenScorer(config, MODEL, CALIBRATION, loader)

    def test_fused_uses_fixed_dense_order_and_preserves_real_zero(self):
        scorer = self.scorer((0.1, 0.8, 0.1))
        original = pixel()
        values = dict(reversed(tuple(original.values.items())))
        values["VV_dB"] = 0.0
        prediction = scorer.score(pixel(values=values))

        self.assertEqual(prediction.state, SurfaceState.VEGETATED_INUNDATION)
        self.assertEqual(prediction.confidence, 0.8)
        self.assertEqual(prediction.regime, "fused")
        vector = self.inputs[0]
        self.assertEqual(vector[:6], (0.0, 0.2, -0.01, 0.4, 0.5, 0.6))
        self.assertTrue(math.isnan(vector[6]))
        self.assertEqual(vector[-2:], (0.0, -24.0))

    def test_radar_only_masks_whole_optical_group_and_uses_same_scorer(self):
        config = replace(CONFIG, radar_only_releases=(("fixture-domain", SurfaceState.OPEN_WATER),))
        scorer = self.scorer(config=config)
        self.assertEqual(scorer.score(pixel()).regime, "fused")
        for support in (ObservationSupport(2, 2), ObservationSupport(4, 1)):
            with self.subTest(support=support):
                result = scorer.score(pixel(optical=support))
                self.assertEqual(result.state, SurfaceState.OPEN_WATER)
                self.assertEqual(result.regime, "radar_only")
                self.assertTrue(all(math.isnan(x) for x in self.inputs[-1][:len(OPTICAL_FEATURES)]))
                self.assertEqual(self.inputs[-1][-2:], (-20.0, -24.0))

    def test_missing_band_with_adequate_counts_is_not_a_fused_observation(self):
        scorer = self.scorer()
        values = dict(pixel().values, B02=math.nan)
        result = scorer.score(pixel(values=values))
        self.assertEqual(result.regime, "radar_only")
        self.assertEqual(result.reason, "radar_class_unreleased")

    def test_radar_release_is_specific_to_domain_and_class(self):
        config = replace(CONFIG, radar_only_releases=(("fixture-domain", SurfaceState.OPEN_WATER),))
        scorer = self.scorer((0.1, 0.85, 0.05), config=config)
        no_optical = ObservationSupport(0, 0)
        disallowed_class = scorer.score(pixel(optical=no_optical))
        self.assertEqual(disallowed_class.state, SurfaceState.INDETERMINATE)
        self.assertEqual(disallowed_class.reason, "radar_class_unreleased")
        scorer = self.scorer(config=config)
        self.assertEqual(
            scorer.score(pixel(optical=no_optical, domain="another-domain")).state,
            SurfaceState.INDETERMINATE,
        )

    def test_inadequate_radar_or_geometry_abstains_before_inference(self):
        scorer = self.scorer()
        rows = (
            pixel(radar=ObservationSupport(2, 2)),
            pixel(radar=ObservationSupport(5, 1)),
            pixel(radar_geometry_valid=False),
            pixel(values=dict(pixel().values, VH_dB=None)),
        )
        for row in rows:
            self.assertEqual(scorer.score(row).state, SurfaceState.INDETERMINATE)
        self.assertEqual(self.inputs, [])

    def test_low_confidence_is_unclassified(self):
        result = self.scorer((0.79, 0.20, 0.01)).score(pixel())
        self.assertEqual(result.state, SurfaceState.INDETERMINATE)
        self.assertEqual(result.reason, "low_confidence")
        self.assertEqual(result.confidence, 0.79)

    def test_malformed_calibrated_probabilities_fail(self):
        invalid = (
            (0.9, 0.1), (0.9, 0.1, 0.1), (-0.1, 0.9, 0.2),
            (math.nan, 0.1, 0.9), (True, 0.0, 0.0),
        )
        for probabilities in invalid:
            with self.subTest(probabilities=probabilities):
                with self.assertRaisesRegex(ValueError, "normalised probabilities"):
                    self.scorer(probabilities).score(pixel())

    def test_schema_and_nonfinite_values_fail(self):
        scorer = self.scorer()
        missing = dict(pixel().values)
        del missing["B02"]
        for values in (missing, dict(pixel().values, extra=1), dict(pixel().values, B02=math.inf)):
            with self.assertRaises(ValueError):
                scorer.score(pixel(values=values))

    def test_bad_support_counts_are_rejected(self):
        for counts in ((-1, 0), (2, 3), (1, 0), (9, 9), (True, 1), (3, 2.0)):
            with self.subTest(counts=counts), self.assertRaises(ValueError):
                ObservationSupport(*counts)

    def test_checksum_mismatch_prevents_loading(self):
        def loader(*_):
            self.fail("Invalid artifacts must not reach the adapter.")

        with self.assertRaisesRegex(ValueError, "Model SHA-256"):
            FrozenScorer(CONFIG, b"changed model", CALIBRATION, loader)
        with self.assertRaisesRegex(ValueError, "Calibration SHA-256"):
            FrozenScorer(CONFIG, MODEL, b"changed calibration", loader)

    def test_configuration_is_frozen_and_identifies_artifacts_and_release_rules(self):
        original = self.scorer()
        with self.assertRaises(FrozenInstanceError):
            original.config = replace(CONFIG, runtime_id="other-runtime")
        releases = (("second", CLASS_ORDER[1]), ("first", CLASS_ORDER[0]))
        config = replace(CONFIG, radar_only_releases=releases)
        reordered = replace(CONFIG, radar_only_releases=releases[::-1])
        self.assertEqual(config.configuration_sha256, reordered.configuration_sha256)
        for change in (
            replace(CONFIG, runtime_id="other-runtime"),
            replace(CONFIG, model_sha256="0" * 64),
            replace(CONFIG, calibration_sha256="1" * 64),
            config,
        ):
            self.assertNotEqual(CONFIG.configuration_sha256, change.configuration_sha256)
        self.assertEqual(original.score(pixel()), self.scorer().score(pixel()))


class AgreementEncodingTests(unittest.TestCase):
    def test_engineering_diagnostic_is_fixed_and_unsupported_pixels_stay_missing(self):
        original = pixel()
        self.assertEqual(engineering_water_class(original), WaterState.WATER)
        self.assertIsNone(engineering_water_class(pixel(radar=ObservationSupport(2, 2))))
        self.assertIsNone(engineering_water_class(pixel(radar_geometry_valid=False)))
        self.assertIsNone(engineering_water_class(pixel(values=dict(original.values, VH_dB=math.nan))))
        missing_optical = pixel(optical=ObservationSupport(0, 0))
        self.assertEqual(engineering_water_class(original), engineering_water_class(missing_optical))
        threshold_value = dict(original.values, VV_dB=-17.0)
        self.assertEqual(engineering_water_class(pixel(values=threshold_value)), WaterState.NON_WATER)
        self.assertNotEqual(ENGINEERING_CONFIGURATION_SHA256, CONFIG.configuration_sha256)
        self.assertEqual(
            ENGINEERING_CONFIGURATION_SHA256,
            "c072ee6532ded06b20f4fb7a1f0063ccaefd9c74234ea55f36b4b75e56d8f191",
        )

    def test_surface_to_water_crosswalk(self):
        self.assertEqual(water_class(SurfaceState.OPEN_WATER), WaterState.WATER)
        self.assertEqual(water_class(SurfaceState.VEGETATED_INUNDATION), WaterState.WATER)
        self.assertEqual(water_class(SurfaceState.NO_DETECTED_INUNDATION), WaterState.NON_WATER)
        self.assertIsNone(water_class(SurfaceState.INDETERMINATE))

    def test_all_four_change_states(self):
        water, land = WaterState.WATER, WaterState.NON_WATER
        for before, after, state in (
            (land, water, ChangeState.GAIN),
            (water, land, ChangeState.LOSS),
            (water, water, ChangeState.STABLE_WATER),
            (land, land, ChangeState.STABLE_NON_WATER),
        ):
            with self.subTest(before=before, after=after):
                self.assertEqual(categorical_change(before, after, comparable=True), state)

    def test_missing_or_incomparable_pairs_never_become_stable(self):
        water = WaterState.WATER
        for before, after in ((None, None), (None, water), (water, None)):
            self.assertIsNone(categorical_change(before, after, comparable=True))
        self.assertIsNone(categorical_change(water, water, comparable=False))
        with self.assertRaisesRegex(ValueError, "Comparability must be a boolean"):
            categorical_change(water, water, comparable="false")
