"""Offline tests for Task 37 feature-quality repair and candidate frame.

All fixtures are synthetic arrays built in the test module.  No real output is
read or written, no network is used, and no label is created.  The tests pin:

* the repaired-index validity rule, bounded [-1, 1] range and NaN invalid mask;
* the observed-window water rule, state counts and descriptive-only limits;
* DEM terrain context and eligibility-mask subset rules for six target strata;
* spatially balanced candidate selection determinism, one draw per target per
  macro-block, conditional inclusion probabilities and provisional contiguous
  block partition separation;
* unlabelled candidate invariants, additive compatibility with the frozen
  19-column reference-register fields, and rejection of tampered/labelled rows.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

from pilot.classification.legend import CLASS_WITHHELD, PERMANENCE_NODATA
from pilot.classification.observed_water import (
    OBSERVED_STATE_BOTH,
    OBSERVED_STATE_DRY_ONLY,
    OBSERVED_STATE_INSUFFICIENT,
    OBSERVED_STATE_NEITHER,
    OBSERVED_STATE_WET_ONLY,
    OBSERVED_WATER_THRESHOLD_DB,
    SENSITIVITY_THRESHOLDS_DB,
    STATE_KEYS,
    STATE_MEANINGS,
    near_threshold_mask,
    near_threshold_summary,
    observed_window_states,
    threshold_sensitivity,
    water_observation_mask,
)
from pilot.classification.reference_frame import (
    CANDIDATE_FIELDS,
    CLASS_EVIDENCE_REQUIREMENTS,
    CLASS_ORDER,
    CLASS_WITHHELD as FRAME_CLASS_WITHHELD,
    ELIGIBILITY_RULES,
    EMPTY_AT_CANDIDATE_STAGE,
    FRAME_SEED,
    FUTURE_EVIDENCE_FIELDS,
    MACROBLOCK_COLS,
    MACROBLOCK_ROWS,
    PERMANENCE_NODATA as FRAME_PERMANENCE_NODATA,
    RECOMMENDED_EXTERNAL_SOURCES,
    planned_partition_separation,
    select_candidates,
    terrain_context,
    terrain_eligibility_masks,
    validate_candidate_rows,
    write_candidate_register_csv,
)
from pilot.classification.reference_register import REGISTER_FIELDS
from pilot.processing.errors import ProcessingError
from pilot.processing.optical_repair import (
    DENOMINATOR_MINIMUM,
    DENOMINATOR_SENSITIVITY,
    INDEX_INPUTS,
    INDEX_ORDER,
    REFLECTANCE_MAX,
    REFLECTANCE_MIN,
    compute_repaired_indices,
    index_summary,
    index_validity_mask,
    repaired_index,
)


def ramp_bands(height: int = 6, width: int = 7) -> dict[str, np.ndarray]:
    """Six non-negative reflectance bands, some dark/zero/negative."""
    shape = (height, width)
    base = np.linspace(0.05, 0.75, height * width, dtype=np.float64).reshape(shape)
    bands = {
        "B02": base.copy(),
        "B03": np.clip(base * 0.8, 0.0, 1.0),
        "B04": np.clip(base * 0.5, 0.0, 1.0),
        "B08": np.clip(base * 1.05, 0.0, 1.0),
        "B11": np.clip(base * 0.9, 0.0, 1.0),
        "B12": np.clip(base * 0.7, 0.0, 1.0),
    }
    # A zero / near-zero pair in one pixel (must be excluded by denominator floor).
    bands["B03"][0, 0] = 0.0
    bands["B08"][0, 0] = 0.0
    # Negative reflectance in another (physically possible L2A offset, invalid for ratio).
    bands["B03"][0, 1] = -0.02
    bands["B08"][0, 1] = 0.10
    # Above-unit value in another.
    bands["B03"][0, 2] = 1.10
    bands["B08"][0, 2] = 0.20
    # Non-finite value in another.
    bands["B04"][0, 3] = np.nan
    bands["B08"][0, 3] = 0.20
    return bands


class OpticalRepairTests(unittest.TestCase):
    def test_index_inputs_match_unchanged_formula_bands(self) -> None:
        self.assertEqual(INDEX_ORDER, ("NDWI", "MNDWI", "NDVI"))
        self.assertEqual(INDEX_INPUTS["NDWI"], ("B03", "B08"))
        self.assertEqual(INDEX_INPUTS["MNDWI"], ("B03", "B11"))
        self.assertEqual(INDEX_INPUTS["NDVI"], ("B08", "B04"))
        self.assertEqual(REFLECTANCE_MIN, 0.0)
        self.assertEqual(REFLECTANCE_MAX, 1.0)
        self.assertEqual(DENOMINATOR_MINIMUM, 0.01)
        self.assertIn(1e-6, DENOMINATOR_SENSITIVITY)
        self.assertIn(DENOMINATOR_MINIMUM, DENOMINATOR_SENSITIVITY)

    def test_repaired_index_bounded_and_nan_outside_valid_mask(self) -> None:
        bands = {
            "B03": np.array([[0.30, 0.20, 0.01, -0.1, np.nan]]),
            "B08": np.array([[0.10, 0.60, 0.005, 0.2, 0.2]]),
            "B04": np.array([[0.10, 0.10, 0.10, 0.10, 0.10]]),
            "B11": np.array([[0.50, 0.40, 0.01, 0.20, 0.20]]),
        }
        joint = np.ones((1, 5), dtype=bool)
        joint[0, 1] = False  # even a valid pair is rejected if not jointly valid
        values, valid = repaired_index(bands, "NDWI", joint)
        self.assertEqual(values.dtype, np.float32)
        self.assertEqual(valid.dtype, bool)
        self.assertTrue(valid[0, 0])
        self.assertFalse(valid[0, 1])
        self.assertFalse(valid[0, 3])  # negative reflectance
        self.assertFalse(valid[0, 4])  # non-finite reflectance
        self.assertAlmostEqual(float(values[0, 0]), (0.30 - 0.10) / 0.40, places=6)
        self.assertTrue(np.isnan(values[0, 1]))
        # Pixel 2 has denominator 0.015 > 0.01, so it is valid and in [-1, 1].
        self.assertTrue(valid[0, 2])
        self.assertGreaterEqual(float(values[0, 2]), -1.0)
        self.assertLessEqual(float(values[0, 2]), 1.0)
        for position in (1, 3, 4):
            self.assertTrue(np.isnan(values[0, position]))

    def test_negative_and_near_zero_denominators_are_excluded(self) -> None:
        bands = {
            "B03": np.array([[0.10, 0.005, 0.10]]),
            "B08": np.array([[-0.20, 0.005, 0.20]]),
            "B04": np.array([[0.10, 0.10, 0.10]]),
            "B11": np.array([[0.20, 0.20, 0.20]]),
        }
        joint = np.ones((1, 3), dtype=bool)
        mask = index_validity_mask(bands, "NDWI", joint)
        # Pixel 0 denominator = -0.10 (negative), pixel 1 sum = 0.01 (not > floor).
        self.assertFalse(mask[0, 0])
        self.assertFalse(mask[0, 1])
        self.assertTrue(mask[0, 2])
        bands_neg = {
            "B03": np.array([[0.02]]),
            "B08": np.array([[-0.05]]),
            "B04": np.array([[0.1]]),
            "B11": np.array([[0.1]]),
        }
        with np.errstate(divide="ignore", invalid="ignore"):
            bad_ratio = (0.02 - -0.05) / (0.02 + -0.05)
        self.assertGreater(abs(float(bad_ratio)), 1.0)
        values, valid = repaired_index(bands_neg, "NDWI", np.ones((1, 1), dtype=bool))
        self.assertFalse(valid[0, 0])
        self.assertTrue(np.isnan(values[0, 0]))

    def test_denominator_floor_is_strict_and_sensitivity_only_changes_counts(self) -> None:
        bands = {
            "B03": np.array([[0.006, 0.005, 0.004]]),
            "B08": np.array([[0.004, 0.005, 0.006]]),
            "B04": np.array([[0.10, 0.10, 0.10]]),
            "B11": np.array([[0.20, 0.20, 0.20]]),
        }
        joint = np.ones((1, 3), dtype=bool)
        self.assertFalse(index_validity_mask(bands, "NDWI", joint, denominator_minimum=0.01)[0, 0])
        self.assertTrue(index_validity_mask(bands, "NDWI", joint, denominator_minimum=1e-3)[0, 0])
        self.assertTrue(index_validity_mask(bands, "NDWI", joint, denominator_minimum=1e-6)[0, 0])
        for epsilon in DENOMINATOR_SENSITIVITY:
            values, valid = repaired_index(
                bands, "NDWI", joint, denominator_minimum=epsilon
            )
            selected = values[valid]
            self.assertTrue(np.all(np.isfinite(selected)))
            self.assertTrue(np.all((selected >= -1.0) & (selected <= 1.0)))
            self.assertTrue(np.all(np.isnan(values[~valid])))

    def test_compute_repaired_indices_and_summary(self) -> None:
        bands = ramp_bands()
        joint = np.ones((6, 7), dtype=bool)
        joint[5, 6] = False
        result = compute_repaired_indices(bands, joint)
        self.assertEqual(set(result), set(INDEX_ORDER))
        for index in INDEX_ORDER:
            values = result[index]["values"]
            valid = result[index]["valid"]
            if index == "NDWI":
                self.assertFalse(valid[0, 0])  # B03 = 0 and B08 = 0
                self.assertFalse(valid[0, 1])  # negative B03
                self.assertFalse(valid[0, 2])  # B03 > 1
            if index == "MNDWI":
                # B03=0 with B11=0.045 is non-negative and above the floor.
                self.assertTrue(valid[0, 0])
                self.assertFalse(valid[0, 1])  # negative B03
                self.assertFalse(valid[0, 2])  # B03 > 1
            if index == "NDVI":
                self.assertFalse(valid[0, 3])  # NaN B04
            self.assertFalse(valid[5, 6])
            self.assertTrue(np.all(np.isnan(values[~valid])))
            self.assertFalse(np.any(np.isnan(values[valid])))
            summary = index_summary(values, valid)
            self.assertEqual(summary["valid_pixels"], int(valid.sum()))
            self.assertEqual(summary["finite_pixels"], int(valid.sum()))
            self.assertEqual(summary["out_of_range"], 0)
            self.assertEqual(summary["invalid_mask_pixels_not_nan"], 0)
            self.assertEqual(summary["finite_outside_valid_mask"], 0)
            self.assertGreaterEqual(float(summary["min"]), -1.0)
            self.assertLessEqual(float(summary["max"]), 1.0)
        # NDVI with non-finite B04 is invalid.
        self.assertFalse(result["NDVI"]["valid"][0, 3])

    def test_error_contracts(self) -> None:
        bands = ramp_bands()
        joint = np.ones((6, 7), dtype=bool)
        with self.assertRaises(ValueError):
            index_validity_mask(bands, "UNKNOWN", joint)
        with self.assertRaises(ProcessingError):
            index_validity_mask({"B03": bands["B03"]}, "NDWI", joint)
        with self.assertRaises(ProcessingError):
            index_validity_mask(
                bands, "NDWI", np.ones((5, 7), dtype=bool)
            )
        with self.assertRaises(ValueError):
            index_validity_mask(bands, "NDWI", joint, reflectance_min=-0.1)
        with self.assertRaises(ValueError):
            index_validity_mask(
                bands, "NDWI", joint, reflectance_min=0.5, reflectance_max=0.5
            )
        with self.assertRaises(ValueError):
            index_validity_mask(bands, "NDWI", joint, denominator_minimum=0.0)
        with self.assertRaises(ProcessingError):
            compute_repaired_indices({"B02": bands["B02"]}, joint)
        empty = index_summary(
            np.full((2, 2), np.nan), np.zeros((2, 2), dtype=bool)
        )
        self.assertEqual(empty["valid_pixels"], 0)
        self.assertIsNone(empty["min"])
        self.assertEqual(empty["out_of_range"], 0)


class ObservedWaterTests(unittest.TestCase):
    def test_point_water_and_near_threshold_masks(self) -> None:
        values = np.array([-20.0, -17.0, -16.999, -10.0, np.nan, np.inf])
        mask = water_observation_mask(values, -17.0)
        self.assertEqual(mask.tolist(), [True, False, False, False, False, False])
        near = near_threshold_mask(values, -17.0, 1.0)
        self.assertEqual(near.tolist(), [False, True, True, False, False, False])
        with self.assertRaises(ValueError):
            near_threshold_mask(values, -17.0, -1.0)

    def test_observed_window_state_codes_and_counts(self) -> None:
        dry = np.array(
            [
                [-20.0, -20.0, -10.0, -10.0, np.nan],
                [-18.0, -16.0, -22.0, np.nan, -12.0],
            ]
        )
        wet = np.array(
            [
                [-22.0, -10.0, -19.0, -12.0, -20.0],
                [-18.0, -16.0, -14.0, -15.0, np.nan],
            ]
        )
        state = observed_window_states(dry, wet, threshold_db=-17.0)
        self.assertEqual(state.state_code.dtype, np.uint8)
        self.assertEqual(
            state.state_code.tolist(),
            [
                [OBSERVED_STATE_BOTH, OBSERVED_STATE_DRY_ONLY,
                 OBSERVED_STATE_WET_ONLY, OBSERVED_STATE_NEITHER,
                 OBSERVED_STATE_INSUFFICIENT],
                [OBSERVED_STATE_BOTH, OBSERVED_STATE_NEITHER,
                 OBSERVED_STATE_DRY_ONLY, OBSERVED_STATE_INSUFFICIENT,
                 OBSERVED_STATE_INSUFFICIENT],
            ],
        )
        counts = state.counts
        self.assertEqual(counts["grid_pixels"], 10)
        self.assertEqual(counts["valid_both_windows"], 7)
        self.assertEqual(counts["insufficient"], 3)
        self.assertEqual(counts["dry_water_observed"], 4)
        self.assertEqual(counts["wet_water_observed"], 3)
        self.assertEqual(counts["both_observed_windows"], 2)
        self.assertEqual(counts["dry_window_only"], 2)
        self.assertEqual(counts["wet_window_only"], 1)
        self.assertEqual(counts["neither_observed"], 2)
        self.assertEqual(
            sum(
                counts[key]
                for key in (
                    "both_observed_windows", "dry_window_only",
                    "wet_window_only", "neither_observed", "insufficient",
                )
            ),
            counts["grid_pixels"],
        )
        summary = state.summary()
        self.assertEqual(summary["threshold_db"], -17.0)
        self.assertEqual(summary["rule_id"], "task37_vv_gamma0_db_lt_threshold_v1")
        self.assertEqual(summary["counts"], counts)
        self.assertTrue(any("not a validated" in item or "not a validated" in str(item)
                            for item in summary["limitations"]))
        self.assertTrue(any("permanence" in str(item) for item in summary["limitations"]))

    def test_state_meanings_are_observed_only_not_hydroperiod_classes(self) -> None:
        self.assertEqual(len(STATE_KEYS), 4)
        for key in ("neither_observed", "dry_window_only", "wet_window_only",
                    "both_observed_windows"):
            self.assertIn(key, STATE_MEANINGS)
        for forbidden in ("permanent", "seasonal", "intermittent", "annual", "hydroperiod"):
            for meaning in STATE_MEANINGS.values():
                self.assertNotIn(forbidden, meaning.lower())
        self.assertNotIn("permanent", " ".join(STATE_KEYS))

    def test_threshold_sensitivity_and_near_threshold_summary(self) -> None:
        dry = np.array([[-20.0, -17.0, -14.0, -10.0, np.nan]])
        wet = np.array([[-22.0, -18.0, -16.0, -10.0, -12.0]])
        rows = threshold_sensitivity(
            dry, wet, thresholds_db=[-17.0, -17.0, -15.0, -19.0]
        )
        self.assertEqual([row["threshold_db"] for row in rows], [-19.0, -17.0, -15.0])
        by_threshold = {row["threshold_db"]: row for row in rows}
        self.assertEqual(by_threshold[-17.0]["dry_water_observed"], 1)
        self.assertEqual(by_threshold[-17.0]["wet_water_observed"], 2)
        self.assertEqual(by_threshold[-17.0]["dry_window_only"], 0)
        self.assertEqual(by_threshold[-17.0]["wet_window_only"], 1)
        self.assertEqual(by_threshold[-17.0]["both_observed_windows"], 1)
        self.assertEqual(by_threshold[-17.0]["neither_observed"], 2)
        self.assertEqual(by_threshold[-17.0]["insufficient"], 1)
        self.assertEqual(by_threshold[-17.0]["net_wet_minus_dry_pixels"], 1)
        self.assertAlmostEqual(
            float(by_threshold[-17.0]["relative_net_change_percent"]), 100.0
        )
        self.assertIn(-17.0, SENSITIVITY_THRESHOLDS_DB)
        near = near_threshold_summary(dry, wet, threshold_db=-17.0)
        self.assertEqual(near["dry_within_1db"], 1)
        self.assertEqual(near["dry_within_2db"], 1)
        self.assertEqual(near["wet_within_1db"], 2)
        self.assertEqual(near["wet_within_2db"], 2)
        with self.assertRaises(ValueError):
            threshold_sensitivity(dry, wet, thresholds_db=[])
        with self.assertRaises(ValueError):
            observed_window_states(dry, wet[:, :2])
        with self.assertRaises(ValueError):
            near_threshold_summary(dry, wet[:, :2])


def synthetic_dem(height: int = 100, width: int = 100) -> np.ndarray:
    """A deterministic sloping V-valley with a clear drainage line."""
    rows, cols = np.mgrid[0:height, 0:width].astype(np.float64)
    return 100.0 + 0.02 * np.abs(cols - width / 2.0) + 0.01 * rows


class ReferenceFrameTests(unittest.TestCase):
    def test_terrain_context_and_eligibility_masks(self) -> None:
        dem = synthetic_dem(100, 100)
        context = terrain_context(dem, resolution_m=20.0)
        for name in (
            "elevation_m", "slope_deg", "valley_depth_m",
            "flow_accumulation_cells", "drainage_channel_mask",
            "drainage_distance_px",
        ):
            self.assertIn(name, context)
            self.assertEqual(context[name].shape, dem.shape)
        self.assertTrue(np.isfinite(context["slope_deg"]).all())
        self.assertTrue(np.isfinite(context["drainage_distance_px"]).all())
        self.assertGreaterEqual(float(context["flow_accumulation_cells"].min()), 1.0)
        self.assertTrue(context["drainage_channel_mask"].any())
        self.assertGreater(float(context["drainage_distance_px"].max()), 0.0)

        aoi = np.ones_like(dem, dtype=bool)
        aoi[0, 0] = False
        masks, thresholds = terrain_eligibility_masks(context, aoi)
        self.assertEqual(set(masks), set(CLASS_ORDER))
        self.assertEqual(
            set(thresholds),
            {
                "valley_depth_p30_m", "valley_depth_p50_m",
                "valley_depth_p75_m", "valley_depth_p80_m",
            },
        )
        for target, mask in masks.items():
            self.assertEqual(mask.dtype, bool)
            self.assertEqual(mask.shape, dem.shape)
            self.assertFalse(bool((mask & ~aoi).any()), target)
        self.assertFalse(bool(masks[1][0, 0]))
        # Every eligible class-1 pixel satisfies the documented terrain rule.
        class1 = masks[1]
        if class1.any():
            self.assertTrue(bool(np.all(context["slope_deg"][class1] <= 15.0)))
            self.assertTrue(bool(np.all(context["drainage_distance_px"][class1] <= 2.0)))
        # Class 2 explicitly excludes the immediate drainage line (distance > 1).
        if masks[2].any():
            self.assertTrue(bool(np.all(context["drainage_distance_px"][masks[2]] > 1.0)))

    def test_terrain_context_input_validation(self) -> None:
        with self.assertRaises(ValueError):
            terrain_context(np.ones(10))
        with self.assertRaises(ValueError):
            terrain_context(np.array([[1.0, np.nan], [2.0, 3.0]]))
        with self.assertRaises(ValueError):
            terrain_context(np.ones((4, 4)), resolution_m=0.0)
        with self.assertRaises(ValueError):
            terrain_context(np.ones((4, 4)), smooth_sigma_px=0.0)
        context = terrain_context(synthetic_dem(30, 30))
        with self.assertRaises(ValueError):
            terrain_eligibility_masks(context, np.ones((29, 30), dtype=bool))

    def _select_full_masks(self):
        height, width = 100, 100
        dem = synthetic_dem(height, width)
        context = terrain_context(dem)
        aoi = np.ones((height, width), dtype=bool)
        masks = {target: aoi.copy() for target in CLASS_ORDER}
        rows, provenance = select_candidates(masks, context, aoi, seed=FRAME_SEED)
        return rows, provenance, context, aoi

    def test_selection_is_spatially_balanced_and_reproducible(self) -> None:
        rows, provenance, _, _ = self._select_full_masks()
        expected_rows = MACROBLOCK_ROWS * MACROBLOCK_COLS * len(CLASS_ORDER)
        self.assertEqual(len(rows), expected_rows)
        self.assertEqual(provenance["rows_total"], expected_rows)
        self.assertEqual(provenance["skipped_cells"], [])
        for target in CLASS_ORDER:
            target_rows = [r for r in rows if int(r["candidate_target_class"]) == target]
            self.assertEqual(len(target_rows), MACROBLOCK_ROWS * MACROBLOCK_COLS)
            strata = {str(r["frame_stratum"]) for r in target_rows}
            self.assertEqual(len(strata), MACROBLOCK_ROWS * MACROBLOCK_COLS)
        pixels = {(int(r["row"]), int(r["col"])) for r in rows}
        self.assertEqual(len(pixels), expected_rows)
        self.assertEqual(
            len({str(r["candidate_id"]) for r in rows}), expected_rows
        )
        # Candidate target strata are represented in both provisional train/val.
        partition_counts = provenance["partition_counts"]
        self.assertGreater(partition_counts["train"], 0)
        self.assertGreater(partition_counts["validation"], 0)
        self.assertGreater(partition_counts["buffer"], 0)
        self.assertEqual(sum(partition_counts.values()), expected_rows)
        for row in rows:
            # Each macro-block has 20 x 20 = 400 eligible pixels; sequential
            # target draws remove one used pixel per earlier target.
            remaining = int(row["eligible_remaining_at_draw"])
            target = int(row["candidate_target_class"])
            self.assertEqual(int(row["eligible_pixels_in_macroblock"]), 400)
            self.assertEqual(remaining, 400 - (target - 1))
            self.assertAlmostEqual(
                float(row["frame_inclusion_probability"]), 1.0 / remaining, places=12
            )
        self.assertEqual(
            sorted({int(r["eligible_remaining_at_draw"]) for r in rows}),
            [395, 396, 397, 398, 399, 400],
        )
        # Repeating with the same seed gives identical selections.
        again, provenance_again, _, _ = self._select_full_masks()
        fields = (
            "candidate_id", "row", "col", "candidate_target_class",
            "frame_stratum", "eligible_remaining_at_draw",
            "frame_inclusion_probability", "planned_partition",
        )
        self.assertEqual(
            [[r[f] for f in fields] for r in rows],
            [[r[f] for f in fields] for r in again],
        )
        self.assertEqual(provenance["partition_counts"], provenance_again["partition_counts"])

    def test_candidates_are_unlabelled_and_never_carry_evidence(self) -> None:
        rows, _, _, _ = self._select_full_masks()
        for row in rows:
            self.assertEqual(int(row["ecosystem_class"]), CLASS_WITHHELD)
            self.assertEqual(FRAME_CLASS_WITHHELD, 0)
            self.assertEqual(int(row["water_permanence"]), PERMANENCE_NODATA)
            self.assertEqual(FRAME_PERMANENCE_NODATA, 255)
            self.assertEqual(row["label_status"], "unlabelled")
            self.assertEqual(row["candidate_status"], "unlabelled_candidate_pending_evidence")
            self.assertEqual(row["evidence_status"], "not_collected")
            self.assertEqual(row["inclusion_decision"], "pending")
            self.assertEqual(row["partition"], "unassigned")
            self.assertIn(row["planned_partition"], ("train", "validation", "buffer"))
            self.assertIn(int(row["candidate_target_class"]), CLASS_ORDER)
            self.assertTrue(str(row["required_independent_evidence"]).strip())
            for field in FUTURE_EVIDENCE_FIELDS:
                self.assertEqual(row[field], "", field)
            for field in EMPTY_AT_CANDIDATE_STAGE:
                self.assertEqual(row[field], "", field)
        self.assertEqual(provenance_labels(rows), 0)

    def test_any_labelled_or_tampered_candidate_is_rejected(self) -> None:
        rows, _, _, _ = self._select_full_masks()
        validate_candidate_rows(rows)
        tamper_cases = {
            "labelled class": ("ecosystem_class", 2),
            "permanence assigned": ("water_permanence", 2),
            "label_status": ("label_status", "labelled"),
            "evidence_source": ("evidence_source", "field_record"),
            "evidence_reference": ("evidence_reference", "VHR image 1"),
            "interpreter": ("interpreter", "hydrologist"),
            "confidence": ("confidence", "high"),
            "inclusion_decision": ("inclusion_decision", "include"),
            "partition": ("partition", "train"),
            "bad planned partition": ("planned_partition", "test"),
            "wrong probability": ("frame_inclusion_probability", "0.5"),
            "zero remaining": ("eligible_remaining_at_draw", 0),
            "bad target": ("candidate_target_class", 7),
            "missing evidence": ("required_independent_evidence", ""),
        }
        for name, (field, value) in tamper_cases.items():
            with self.subTest(name=name):
                bad = [dict(row) for row in rows]
                bad[0][field] = value
                with self.assertRaises(ValueError):
                    validate_candidate_rows(bad)
        duplicate_id = [dict(row) for row in rows]
        duplicate_id[1]["candidate_id"] = duplicate_id[0]["candidate_id"]
        duplicate_id[1]["sample_id"] = duplicate_id[0]["candidate_id"]
        with self.assertRaises(ValueError):
            validate_candidate_rows(duplicate_id)
        duplicate_pixel = [dict(row) for row in rows]
        duplicate_pixel[1]["row"] = duplicate_pixel[0]["row"]
        duplicate_pixel[1]["col"] = duplicate_pixel[0]["col"]
        with self.assertRaises(ValueError):
            validate_candidate_rows(duplicate_pixel)
        out_aoi = [dict(row) for row in rows]
        out_aoi[0]["row"] = 1
        out_aoi[0]["col"] = 1
        with self.assertRaises(ValueError):
            validate_candidate_rows(out_aoi, in_aoi=np.zeros((100, 100), dtype=bool))
        missing_target = [dict(row) for row in rows if int(row["candidate_target_class"]) != 6]
        with self.assertRaises(ValueError):
            validate_candidate_rows(missing_target)
        with self.assertRaises(ValueError):
            validate_candidate_rows([])

    def test_planned_partition_is_contiguous_and_buffered(self) -> None:
        rows, _, _, _ = self._select_full_masks()
        separation = planned_partition_separation(rows)
        self.assertTrue(separation["separation_verified"])
        self.assertEqual(separation["train_validation_violations"], 0)
        self.assertIn(separation["orientation"], ("rows", "columns"))
        self.assertEqual(separation["buffer_blocks_required"], 1)
        self.assertGreater(len(separation["validation_blocks"]), 0)
        self.assertGreater(len(separation["buffer_blocks"]), 0)
        # Removing the buffer (reassigning it to training) breaks separation.
        tampered = [dict(row) for row in rows]
        for row in tampered:
            if row["planned_partition"] == "buffer":
                row["planned_partition"] = "train"
        with self.assertRaises(ValueError):
            planned_partition_separation(tampered)
        # Moving one far training row into validation creates a non-band.
        tampered = [dict(row) for row in rows]
        for row in tampered:
            if row["planned_partition"] == "train":
                row["planned_partition"] = "validation"
                break
        with self.assertRaises(ValueError):
            planned_partition_separation(tampered)

    def test_candidate_csv_is_additive_to_frozen_register_schema(self) -> None:
        rows, _, _, aoi = self._select_full_masks()
        register_fields = set(REGISTER_FIELDS)
        self.assertTrue(register_fields <= set(CANDIDATE_FIELDS))
        added = [f for f in CANDIDATE_FIELDS if f not in register_fields]
        self.assertTrue(added)
        self.assertEqual(len(REGISTER_FIELDS), 19)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "candidates.csv"
            write_candidate_register_csv(path, rows)
            with path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                self.assertEqual(tuple(reader.fieldnames or ()), CANDIDATE_FIELDS)
                read_rows = list(reader)
            self.assertEqual(len(read_rows), len(rows))
            validate_candidate_rows(read_rows, in_aoi=aoi)
            for field in FUTURE_EVIDENCE_FIELDS:
                self.assertTrue(all(row[field] == "" for row in read_rows))
            # All frozen register columns exist and stay unlabelled.
            for row in read_rows:
                for field in REGISTER_FIELDS:
                    self.assertIn(field, row)
                self.assertEqual(row["ecosystem_class"], "0")
                self.assertEqual(row["water_permanence"], "255")

    def test_requirements_and_sources_cover_all_six_targets(self) -> None:
        self.assertEqual(set(CLASS_EVIDENCE_REQUIREMENTS), set(CLASS_ORDER))
        self.assertEqual(set(ELIGIBILITY_RULES), set(CLASS_ORDER))
        for target, requirement in CLASS_EVIDENCE_REQUIREMENTS.items():
            for key in (
                "target_name", "required_independent_evidence",
                "minimum_source", "insufficient_alone",
            ):
                self.assertTrue(str(requirement[key]).strip(), f"{target}.{key}")
        self.assertEqual(len(CLASS_EVIDENCE_REQUIREMENTS), 6)
        self.assertIn("channel", CLASS_EVIDENCE_REQUIREMENTS[1]["required_independent_evidence"].lower())
        self.assertIn("impoundment", CLASS_EVIDENCE_REQUIREMENTS[3]["required_independent_evidence"].lower())
        self.assertIn("herbaceous", CLASS_EVIDENCE_REQUIREMENTS[4]["required_independent_evidence"].lower())
        self.assertIn("woody", CLASS_EVIDENCE_REQUIREMENTS[5]["required_independent_evidence"].lower())
        self.assertIn("floodplain", CLASS_EVIDENCE_REQUIREMENTS[6]["required_independent_evidence"].lower())
        self.assertGreaterEqual(len(RECOMMENDED_EXTERNAL_SOURCES), 4)
        for source in RECOMMENDED_EXTERNAL_SOURCES:
            self.assertTrue(str(source["source"]).strip())
            self.assertTrue(str(source["primary_use"]).strip())


def provenance_labels(rows: list[dict[str, object]]) -> int:
    """Count rows carrying any assigned class label (must remain zero)."""
    return sum(
        1 for row in rows
        if int(row["ecosystem_class"]) != 0 or row["label_status"] != "unlabelled"
    )


REPO_ROOT = Path(__file__).resolve().parents[1]
TASK37_DATASETS = REPO_ROOT / "docs" / "datasets"
TASK37_PREFIX = "task37_PILOT-OBU-2018-WET_"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_task37_json(name: str) -> dict:
    return json.loads((TASK37_DATASETS / name).read_text(encoding="utf-8"))


class GeneratedTask37AssetTests(unittest.TestCase):
    """Check the committed Task 37 provenance/candidate assets, offline.

    These tests read only tracked files.  Derived rasters under ``data/`` are
    gitignored and are verified opportunistically when present.
    """

    def test_candidate_register_assets_are_unlabelled_and_complete(self) -> None:
        frame = _load_task37_json(
            TASK37_PREFIX + "spatial_sampling_frame.json"
        )
        csv_path = TASK37_DATASETS / (
            TASK37_PREFIX + "reference_candidates.csv"
        )
        record = frame["outputs"]["candidate_register_csv"]
        self.assertEqual(record["path"], "docs/datasets/" + csv_path.name)
        self.assertEqual(record["size_bytes"], csv_path.stat().st_size)
        self.assertEqual(record["sha256"], _sha256(csv_path))
        self.assertEqual(record["rows"], 150)
        self.assertEqual(record["columns"], len(CANDIDATE_FIELDS))
        self.assertEqual(record["all_rows_validated_unlabelled"], True)

        with csv_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(tuple(reader.fieldnames or ()), CANDIDATE_FIELDS)
            rows = list(reader)
        self.assertEqual(len(rows), 150)
        validate_candidate_rows(rows)
        self.assertEqual(len({row["candidate_id"] for row in rows}), 150)
        self.assertEqual(len({(row["row"], row["col"]) for row in rows}), 150)
        self.assertTrue(set(REGISTER_FIELDS) <= set(CANDIDATE_FIELDS))
        for target in CLASS_ORDER:
            target_rows = [
                row for row in rows
                if int(row["candidate_target_class"]) == target
            ]
            self.assertEqual(len(target_rows), 25)
            self.assertEqual(len({row["frame_stratum"] for row in target_rows}), 25)
        for row in rows:
            self.assertEqual(row["cell_id"], "PILOT-OBU-2018-WET")
            self.assertEqual(row["ecosystem_class"], "0")
            self.assertEqual(row["water_permanence"], "255")
            self.assertEqual(row["label_status"], "unlabelled")
            self.assertEqual(row["evidence_status"], "not_collected")
            self.assertEqual(row["inclusion_decision"], "pending")
            self.assertEqual(row["partition"], "unassigned")
            for field in FUTURE_EVIDENCE_FIELDS:
                self.assertEqual(row[field], "", field)
            for field in ("inclusion_reason", "exclusion_reason"):
                self.assertEqual(row[field], "", field)
            self.assertAlmostEqual(
                float(row["frame_inclusion_probability"]),
                1.0 / int(row["eligible_remaining_at_draw"]),
                places=10,
            )
        separation = planned_partition_separation(rows)
        self.assertTrue(separation["separation_verified"])
        self.assertEqual(separation["train_validation_violations"], 0)
        self.assertEqual(frame["frame_summary"]["planned_partition_counts"], {
            "train": 98, "validation": 45, "buffer": 7,
        })
        self.assertEqual(frame["labels"]["labels_assigned"], 0)
        self.assertEqual(frame["reference_register_compatibility"]
                         ["independently_verified_labels_total"], 0)
        self.assertEqual(frame["reference_register_compatibility"]
                         ["missing_frozen_register_fields"], [])
        self.assertEqual(frame["design"]["seed"], 20180331)
        self.assertTrue(frame["design"]["reproducible_same_seed"])
        self.assertTrue(frame["terrain_context"]["context_only_not_evidence"])

    def test_optical_repair_provenance_is_bounded_and_separate(self) -> None:
        optical = _load_task37_json(TASK37_PREFIX + "optical_repair.json")
        self.assertTrue(optical["root_cause"]["scaling_is_correct"])
        self.assertTrue(optical["root_cause"]["defect_is_index_guard"])
        self.assertEqual(optical["rule"]["denominator_minimum"], 0.01)
        self.assertFalse(optical["rule"]["original_products_modified"])
        self.assertTrue(optical["rule"]["derived_products_are_separate"])
        aoi = optical["original_optical_counts"]["aoi_pixels"]
        self.assertEqual(aoi, 437 * 575)
        self.assertEqual(aoi, 251275)
        self.assertEqual(
            optical["original_optical_counts"]["joint_valid_pixels"], 55833
        )
        for name in ("NDWI", "MNDWI", "NDVI"):
            summary = optical["repaired_index_summary"][name]
            self.assertEqual(summary["out_of_range"], 0)
            self.assertEqual(summary["finite_outside_valid_mask"], 0)
            self.assertGreaterEqual(summary["min"], -1.0)
            self.assertLessEqual(summary["max"], 1.0)
            self.assertEqual(
                summary["valid_pixels"], optical["mask_overlap"]["by_index"][name]
            )
            stored = optical["stored_index_diagnostics"][name]
            self.assertGreater(stored["out_of_range_pixels"], 0)
            self.assertLess(stored["min"], -1.0)
            self.assertGreater(stored["max"], 1.0)
        self.assertEqual(
            optical["denominator_sensitivity"]["0.01"]["NDWI"]["valid_pixels"],
            optical["repaired_index_summary"]["NDWI"]["valid_pixels"],
        )
        for epsilon, per_index in optical["denominator_sensitivity"].items():
            for name, record in per_index.items():
                self.assertGreaterEqual(record["min"], -1.0, f"{epsilon}/{name}")
                self.assertLessEqual(record["max"], 1.0, f"{epsilon}/{name}")
        repaired_path = REPO_ROOT / optical["outputs"]["repaired_indices"]["path"]
        if repaired_path.is_file():
            self.assertTrue(
                optical["outputs"]["repaired_indices"]["path"].startswith(
                    "data/derived/task37/"
                )
            )
            self.assertEqual(
                optical["outputs"]["repaired_indices"]["sha256"],
                _sha256(repaired_path),
            )
            valid_path = REPO_ROOT / optical["outputs"]["repaired_validity"]["path"]
            self.assertEqual(
                optical["outputs"]["repaired_validity"]["sha256"],
                _sha256(valid_path),
            )

    def test_observed_window_provenance_matches_chosen_threshold(self) -> None:
        water = _load_task37_json(TASK37_PREFIX + "observed_window_water.json")
        self.assertEqual(water["rule"]["threshold_db"], -17.0)
        self.assertTrue(
            water["consistency_with_existing_diagnostic"]["rule_reproduced_exactly"]
        )
        counts = water["counts"]
        self.assertEqual(counts["aoi_pixels"], 437 * 575)
        self.assertEqual(
            sum(counts[key] for key in (
                "both_observed_windows", "dry_window_only",
                "wet_window_only", "neither_observed", "insufficient",
            )),
            counts["aoi_pixels"],
        )
        self.assertAlmostEqual(
            sum(
                water["percent_of_aoi"][key]
                for key in (
                    "both_observed_windows", "dry_window_only",
                    "wet_window_only", "neither_observed", "insufficient",
                )
            ),
            100.0,
            places=9,
        )
        chosen = [
            row for row in water["threshold_sensitivity"]
            if row["threshold_db"] == -17.0
        ]
        self.assertEqual(len(chosen), 1)
        self.assertEqual(chosen[0]["dry_water_observed"], counts["dry_water_observed"])
        self.assertEqual(chosen[0]["wet_water_observed"], counts["wet_water_observed"])
        self.assertEqual(chosen[0]["both_observed_windows"],
                         counts["both_observed_windows"])
        self.assertEqual(len(water["threshold_sensitivity"]), 10)
        self.assertTrue(any(
            "not a validated water map" in item.lower()
            for item in water["limitations"]
        ))
        self.assertTrue(any("permanence" in item for item in water["limitations"]))
        state_path = REPO_ROOT / water["outputs"]["state_raster"]["path"]
        if state_path.is_file():
            self.assertTrue(
                water["outputs"]["state_raster"]["path"].startswith(
                    "data/derived/task37/"
                )
            )
            self.assertEqual(
                water["outputs"]["state_raster"]["sha256"], _sha256(state_path)
            )

    def test_manifest_inputs_match_pinned_baseline(self) -> None:
        from pilot.processing.task37_products import PINNED_INPUTS
        for key in ("dry_stack_manifest", "wet_stack_manifest",
                    "wet_s2_reflectance", "wet_s2_indices",
                    "dry_s1_composite", "wet_s1_composite", "prepared_dem"):
            relative, expected, _size = PINNED_INPUTS[key]
            path = REPO_ROOT / relative
            if path.is_file():
                self.assertEqual(_sha256(path), expected, key)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
