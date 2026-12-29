"""Tests for Task 41 exploratory class-1-vs-background baseline.

The synthetic tests build a self-contained miniature repository (manifests,
rasters, candidate frame and provisional labels) and exercise loading,
leakage refusal, label validation, invalid-pixel gating, spatial splitting,
fitting, grid prediction, provenance and output integrity.  Tests against
the committed Task 41 products run whenever those products are present.
Rendering tests additionally require matplotlib.
"""

from __future__ import annotations

import copy
import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import Affine

from pilot.classification import task41_exploratory as t41
from pilot.classification.model import RandomForestConfig
from pilot.processing.errors import ProcessingError

try:  # pragma: no cover - environment dependent
    import matplotlib  # noqa: F401

    HAVE_MATPLOTLIB = True
except Exception:  # pragma: no cover - environment dependent
    HAVE_MATPLOTLIB = False

ROOT = Path(__file__).resolve().parents[1]
HAVE_OUTPUTS = (ROOT / t41.TABLE_DIR / t41.OUTPUTS_MANIFEST_NAME).is_file()
HAVE_LABELS = (ROOT / t41.LABELS_PATH).is_file()

# Miniature synthetic grid: 90 rows x 40 columns, 20 m pixels.
H = 90
W = 40
GRID = t41.Grid(
    crs="EPSG:6933",
    transform=Affine(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0),
    width=W,
    height=H,
)
TEST_SPLIT = t41.SpatialSplit(holdout_start_row=70, buffer_rows=10)
TEST_CONFIG = RandomForestConfig(n_estimators=20)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_raster(
    path: Path,
    data: np.ndarray,
    descriptions: list[str],
    *,
    dtype: str = "float32",
    nodata: float | int | None = np.nan,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    array = np.asarray(data, dtype=dtype)
    if array.ndim == 2:
        array = array[None, ...]
    profile = {
        "driver": "GTiff",
        "width": GRID.width,
        "height": GRID.height,
        "count": array.shape[0],
        "dtype": dtype,
        "crs": GRID.crs,
        "transform": GRID.transform,
        "nodata": nodata,
        "compress": "deflate",
    }
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(array)
        for index, name in enumerate(descriptions, start=1):
            dst.set_band_description(index, name)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _feature_arrays() -> dict[str, np.ndarray]:
    rows, cols = np.mgrid[0:H, 0:W]
    arrays = {
        "B02": 0.05 + 0.002 * cols,
        "B03": 0.08 + 0.002 * cols,
        "B04": 0.06 + 0.0015 * cols,
        "B08": 0.30 + 0.003 * cols,
        "B11": 0.15 + 0.001 * cols,
        "B12": 0.10 + 0.001 * cols,
        "NDWI": np.where(cols <= 4, 0.55, -0.35) - 0.0005 * rows,
        "MNDWI": np.where(cols <= 4, 0.45, -0.30) - 0.0004 * rows,
        "NDVI": np.where(cols <= 4, -0.15, 0.55) + 0.0003 * rows,
        "VV_dB": np.where(cols <= 4, -22.0, -13.0) - 0.01 * cols,
        "VH_dB": np.where(cols <= 4, -26.0, -17.5) - 0.02 * cols,
        "elevation_m": 45.0 + 0.25 * rows + 0.05 * cols,
        "slope_deg": 1.0 + 0.08 * rows - 0.02 * cols,
        "channel_proximity_m": 20.0 + 4.0 * cols,
    }
    return {key: value.astype(np.float32) for key, value in arrays.items()}


def _write_synthetic_inputs(root: Path) -> dict:
    arrays = _feature_arrays()
    # Two withheld pixels that are not labels: one radar-value invalid, one
    # with insufficient optical support.
    arrays["VH_dB"][50, 30] = np.float32(-60.0)
    support = {
        "optical_acquisitions": np.full((H, W), 3, dtype=np.int32),
        "optical_bins": np.full((H, W), 2, dtype=np.int32),
        "radar_acquisitions": np.full((H, W), 3, dtype=np.int32),
        "radar_bins": np.full((H, W), 3, dtype=np.int32),
    }
    # Feature-gated primary labels: row 7 col 7 has insufficient support and
    # row 8 col 8 has an out-of-bounds VH value.
    support["optical_acquisitions"][7, 7] = 2
    support["optical_bins"][7, 7] = 1
    arrays["VH_dB"][8, 8] = np.float32(-50.0)
    support["optical_acquisitions"][55, 35] = 1

    processed = root / "data/processed/PILOT-OBU-2018-DRY"
    stack = np.stack([arrays[name] for name in t41.FULL_FEATURE_COLUMNS], axis=0)
    stack_path = processed / "classification/pilot_feature_stack_20m.tif"
    _write_raster(stack_path, stack, list(t41.FULL_FEATURE_COLUMNS))
    s2_path = processed / "S2_features_composite_20m.tif"
    _write_raster(s2_path, stack[:9], list(t41.FULL_FEATURE_COLUMNS[:9]))
    s1_path = processed / "S1_gamma0_composite_db.tif"
    _write_raster(s1_path, stack[9:11], ["VV", "VH"])
    support_path = processed / "observation_support_20m.tif"
    _write_raster(
        support_path,
        np.stack([support[name] for name in t41.SUPPORT_COLUMNS], axis=0),
        list(t41.SUPPORT_COLUMNS),
        dtype="int32",
        nodata=None,
    )

    def record(path: Path, rel: Path) -> dict:
        return {
            "path": rel.as_posix(),
            "size_bytes": int(path.stat().st_size),
            "sha256": _sha256(path),
        }

    stack_manifest = {
        "cell_id": t41.CELL_ID,
        "recipe": {
            "target_grid": {
                "crs": GRID.crs,
                "transform": [
                    GRID.transform.a, GRID.transform.b, GRID.transform.c,
                    GRID.transform.d, GRID.transform.e, GRID.transform.f,
                ],
                "width": GRID.width,
                "height": GRID.height,
            }
        },
        "outputs": [
            record(s2_path, t41.S2_COMPOSITE_PATH),
            record(s1_path, t41.S1_COMPOSITE_PATH),
            record(support_path, t41.SUPPORT_RASTER_PATH),
        ],
    }
    _write_json(root / t41.STACK_MANIFEST_PATH, stack_manifest)
    classification_manifest = {
        "cell_id": t41.CELL_ID,
        "outputs": [record(stack_path, t41.FEATURE_STACK_PATH)],
        "feature_provenance": {"input_sha256": {}},
    }
    _write_json(root / t41.CLASSIFICATION_MANIFEST_PATH, classification_manifest)
    return {"arrays": arrays, "support": support}


def _make_labels(
    *, class1_train: int = 30, class1_holdout: int = 3
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    specs: list[tuple[str, str, int, int]] = []
    for index in range(class1_train):
        specs.append(("class1", "1", 2 + index, 1))
    for index in range(30):
        specs.append(("background", "-1", 2 + index, 10))
    for index in range(class1_holdout):
        specs.append(("class1", "1", 72 + index, 1))
    for index in range(3):
        specs.append(("background", "-1", 75 + index, 10))
    for row in (61, 62):
        specs.append(("background", "-1", row, 10))
    specs.append(("class1_gate_support", "1", 7, 7))
    specs.append(("class1_gate_value", "1", 8, 8))
    specs.append(("class6_medium", "6", 9, 20))

    label_rows: list[dict[str, str]] = []
    candidate_rows: list[dict[str, str]] = []
    for number, (kind, code, row, col) in enumerate(specs, start=1):
        candidate_id = f"T39-P-{row:03d}-{col:03d}"
        label_id = f"T41-L-{number:03d}"
        block = f"blk_{number:03d}"
        is_class1 = kind.startswith("class1")
        is_medium = kind == "class6_medium"
        confidence = "Medium" if is_medium else "High"
        score = "0.80" if is_medium else "0.95"
        band = "Medium 0.70-0.89" if is_medium else "High >=0.90"
        if is_medium:
            role = "candidate_class_6_medium"
            name = t41.CLASS_NAMES[6]
            primary = "false"
            arm = "enrichment"
        elif code == "1":
            role = "exploratory_class_1_positive"
            name = t41.CLASS_NAMES[1]
            primary = "true"
            arm = "probability"
        else:
            role = "training_background_not_obu_class"
            name = "Training background (not an OBU class)"
            primary = "true"
            arm = "probability"
        x = GRID.transform.c + (col + 0.5) * GRID.transform.a
        y = GRID.transform.f + (row + 0.5) * GRID.transform.e
        label_rows.append(
            {
                "label_id": label_id,
                "candidate_id": candidate_id,
                "blind_id": f"B-{number:03d}",
                "candidate_arm": arm,
                "selection_stratum": "synthetic_stratum",
                "osm_2018_bank_interior": "1" if code == "1" else "0",
                "spatial_block": block,
                "row": str(row),
                "col": str(col),
                "x": f"{x:.6f}",
                "y": f"{y:.6f}",
                "longitude": "8.30000000",
                "latitude": "6.08000000",
                "label_role": role,
                "provisional": "true",
                "proposed_class_code": code,
                "proposed_class_name": name,
                "screening_confidence": confidence,
                "screening_confidence_band": band,
                "screening_confidence_score": score,
                "confidence_reasoning": "Synthetic visual-evidence test label.",
                "alternative_class": "2" if code == "1" else "none",
                "uncertainty": "low",
                "uncertainty_notes": "Synthetic test; not real evidence.",
                "evidence_image_source": "synthetic test display",
                "evidence_views": "dry_synthetic",
                "image_dates": "2018-02-01",
                "image_resolutions_m": "10",
                "independent_of_predictor_features": "true",
                "independent_validation_eligible": "false",
                "independent_validation_note": "Provisional label excluded from independent validation.",
                "provisional_exclusion_note": "Provisional AI-assisted label; excluded from validation.",
                "label_screening_eligible_primary": primary,
                "interpreter": "synthetic_test",
                "screening_date_utc": "2026-12-29T00:00:00Z",
                "notes": "Synthetic unit-test record; not field evidence.",
            }
        )
        candidate_rows.append(
            {
                "candidate_id": candidate_id,
                "row": str(row),
                "col": str(col),
                "spatial_block": block,
                "arm": arm,
                "selection_stratum": "synthetic_stratum",
                "osm_2018_bank_interior": "1" if code == "1" else "0",
                "x": f"{x:.6f}",
                "y": f"{y:.6f}",
                "longitude": "8.30000000",
                "latitude": "6.08000000",
            }
        )
    return label_rows, candidate_rows


def _build_repo(root: Path, **label_kwargs) -> dict:
    inputs = _write_synthetic_inputs(root)
    label_rows, candidate_rows = _make_labels(**label_kwargs)
    t41.write_csv(
        root / t41.CANDIDATE_FRAME_PATH,
        candidate_rows,
        [
            "candidate_id", "row", "col", "spatial_block", "arm",
            "selection_stratum", "osm_2018_bank_interior", "x", "y",
            "longitude", "latitude",
        ],
    )
    t41.write_csv(root / t41.LABELS_PATH, label_rows, list(t41.REQUIRED_LABEL_FIELDS))
    inputs["labels"] = label_rows
    return inputs


class FeatureContractTests(unittest.TestCase):
    def test_exact_feature_frame_and_leakage_denylist(self) -> None:
        t41.assert_feature_contract()
        self.assertEqual(len(t41.FEATURE_COLUMNS), 13)
        self.assertNotIn("channel_proximity_m", t41.FEATURE_COLUMNS)
        self.assertNotIn("radar_acquisitions", t41.FEATURE_COLUMNS)
        refused = (
            t41.FEATURE_COLUMNS + ("channel_proximity_m",),
            t41.FEATURE_COLUMNS[:-1] + ("candidate_id",),
            t41.FEATURE_COLUMNS[:-1] + ("proposed_class_code",),
            t41.FEATURE_COLUMNS[:-1] + ("optical_acquisitions",),
            t41.FEATURE_COLUMNS[:-1] + ("spatial_block",),
            tuple(reversed(t41.FEATURE_COLUMNS)),
        )
        for columns in refused:
            with self.subTest(columns=columns):
                with self.assertRaises(ProcessingError):
                    t41.assert_feature_contract(columns)

    def test_default_model_is_frozen_baseline_configuration(self) -> None:
        config = RandomForestConfig()
        self.assertEqual(config.n_estimators, 500)
        self.assertEqual(config.random_state, 20180331)
        self.assertEqual(t41.RANDOM_SEED, 20180331)
        self.assertEqual(t41.MIN_TRAIN_SAMPLES_PER_CLASS, 30)


class SyntheticRepoCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class LoadingAndLabelTests(SyntheticRepoCase):
    def test_dry_frame_checks_hashes_and_withholds_invalid_pixels(self) -> None:
        _build_repo(self.root)
        frame = t41.load_dry_frame(self.root)
        self.assertEqual(list(frame.features), list(t41.FEATURE_COLUMNS))
        self.assertNotIn("channel_proximity_m", frame.features)
        self.assertEqual(frame.grid, GRID)
        # Two feature-gated labels plus two non-label invalid pixels.
        self.assertEqual(int((~frame.value_valid).sum()), 2)
        self.assertEqual(int((~frame.support_valid).sum()), 2)
        self.assertEqual(int((~frame.valid).sum()), 4)
        self.assertEqual(int(frame.valid.sum()), H * W - 4)
        self.assertFalse(bool(frame.value_valid[8, 8]))
        self.assertTrue(bool(frame.value_valid[50, 30]) is False)
        self.assertFalse(bool(frame.support_valid[7, 7]))
        self.assertFalse(bool(frame.valid[7, 7]))
        self.assertEqual(frame.audit["radar_tails"]["VH_min_dB"], -60.0)
        self.assertFalse(frame.provenance["terrain_dem_check"]["checked"])
        vector = frame.vector([2, 72], [1, 1])
        self.assertEqual(vector.shape, (2, 13))
        expected = np.array(
            [frame.features[name][[2, 72], [1, 1]] for name in t41.FEATURE_COLUMNS]
        ).T
        np.testing.assert_array_equal(vector, expected)

        with rasterio.open(
            self.root / "data/processed/PILOT-OBU-2018-DRY/classification/"
            "pilot_feature_stack_20m.tif", "r+"
        ) as ds:
            band = ds.read(14)
            band[0, 0] = 999.0
            ds.write(band, 14)
        with self.assertRaises(ProcessingError):
            t41.load_dry_frame(self.root)

    def test_label_validation_rules_refuse_bad_or_leaky_records(self) -> None:
        _build_repo(self.root)
        rows = t41.read_csv(self.root / t41.LABELS_PATH)
        summary = t41.validate_provisional_labels(rows)
        self.assertEqual(summary["total_records"], len(rows))
        self.assertEqual(summary["independent_validation_eligible_records"], 0)
        self.assertTrue(summary["provisional_all_true"])

        def mutated(**changes):
            copy_rows = copy.deepcopy(rows)
            copy_rows[0].update(changes)
            return copy_rows

        bad_cases = [
            mutated(independent_validation_eligible="true"),
            mutated(provisional="false"),
            mutated(screening_confidence_score="0.50"),
            mutated(screening_confidence="Medium", screening_confidence_score="0.95"),
            mutated(label_screening_eligible_primary="false", label_role="candidate_class_1_low"),
            mutated(notes=""),
            copy.deepcopy(rows) + [copy.deepcopy(rows[0])],
        ]
        for bad in bad_cases:
            with self.assertRaises(ProcessingError):
                t41.validate_provisional_labels(bad)

        medium = next(row for row in rows if row["proposed_class_code"] == "6")
        bad_medium = copy.deepcopy(rows)
        bad_medium[rows.index(medium)] = dict(medium, label_screening_eligible_primary="true")
        with self.assertRaises(ProcessingError):
            t41.validate_provisional_labels(bad_medium)

    def test_spatial_split_and_label_gate_counts(self) -> None:
        _build_repo(self.root)
        frame = t41.load_dry_frame(self.root)
        rows = t41.read_csv(self.root / t41.LABELS_PATH)
        info = t41.analyse_labels(frame, rows, TEST_SPLIT)
        self.assertEqual(len(info["train"]), 60)
        self.assertEqual(len(info["buffer"]), 2)
        self.assertEqual(len(info["holdout"]), 6)
        self.assertEqual(len(info["feature_excluded"]), 2)
        self.assertEqual(len(info["confidence_excluded"]), 1)
        self.assertEqual(
            {r["candidate_id"] for r in info["feature_excluded"]},
            {"T39-P-007-007", "T39-P-008-008"},
        )
        gates = t41.evaluate_fit_gates(frame, info, TEST_SPLIT)
        self.assertTrue(gates["fit_permitted"], gates["refusal_reasons"])
        self.assertEqual(gates["training_counts"]["class_1"], 30)
        self.assertEqual(gates["training_counts"]["background"], 30)
        self.assertFalse(gates["all_six_classes_supported"])
        self.assertFalse(gates["six_class_fit_permitted"])
        self.assertEqual(len(gates["six_class_refusal_reasons"]), 5)
        self.assertEqual(gates["block_diagnostics"]["train_holdout_shared_blocks"], [])


class SyntheticRunTests(SyntheticRepoCase):
    def test_end_to_end_run_gates_invalid_pixels_and_is_reproducible(self) -> None:
        _build_repo(self.root)
        summary = t41.run_task41(
            self.root,
            split=TEST_SPLIT,
            config=TEST_CONFIG,
            verify_reproducibility=True,
            render_maps=False,
            generated_at_utc="2026-12-29T00:00:00Z",
        )
        self.assertEqual(summary["status"], "exploratory_unvalidated")
        self.assertTrue(summary["reproducible"])
        self.assertFalse(summary["all_six_classes_trained"])
        self.assertEqual(summary["labels"], 71)
        self.assertEqual(summary["training_counts"]["class_1"], 30)
        self.assertEqual(summary["training_counts"]["background"], 30)
        self.assertEqual(summary["holdout_counts"], {"class_1": 3, "background": 3, "total": 6})
        self.assertEqual(summary["buffer_count"], 2)
        self.assertEqual(summary["feature_gate_excluded_count"], 2)
        self.assertEqual(summary["confidence_excluded_count"], 1)
        self.assertEqual(summary["valid_support_pixels"], H * W - 4)
        self.assertEqual(summary["withheld_pixels"], 4)

        map_path = self.root / t41.GEOTIFF_DIR / t41.MAP_RASTER_NAME
        prob_path = self.root / t41.GEOTIFF_DIR / t41.PROBABILITY_RASTER_NAME
        unc_path = self.root / t41.GEOTIFF_DIR / t41.UNCERTAINTY_RASTER_NAME
        with rasterio.open(map_path) as ds:
            codes = ds.read(1)
            self.assertEqual(ds.nodata, 255)
            self.assertEqual(ds.descriptions, ("task41_map_code",))
            self.assertEqual(ds.crs.to_string(), "EPSG:6933")
            self.assertEqual(tuple(ds.transform)[:6], tuple(GRID.transform)[:6])
            self.assertIn("EXPLORATORY", ds.tags()["STATUS"])
            self.assertIn("NOT_six_class_OBU", ds.tags()["MAP_TYPE"])
        with rasterio.open(prob_path) as ds:
            probability = ds.read(1)
        with rasterio.open(unc_path) as ds:
            uncertainty = ds.read(1)
        withheld = codes == t41.WITHHELD_MAP_CODE
        self.assertEqual(int(withheld.sum()), 4)
        for row, col in ((7, 7), (8, 8), (50, 30), (55, 35)):
            self.assertTrue(bool(withheld[row, col]), (row, col))
            self.assertTrue(np.isnan(probability[row, col]))
            self.assertTrue(np.isnan(uncertainty[row, col]))
        valid = ~withheld
        self.assertTrue(np.isfinite(probability[valid]).all())
        self.assertGreaterEqual(float(probability[valid].min()), 0.0)
        self.assertLessEqual(float(probability[valid].max()), 1.0)
        np.testing.assert_array_equal(
            codes[valid],
            np.where(probability[valid] >= 0.5, 1, 0).astype(codes.dtype),
        )
        np.testing.assert_allclose(
            uncertainty[valid], t41._binary_entropy_bits(probability[valid].astype(np.float64)),
            atol=1e-6,
        )

        provenance = t41.read_json(
            self.root / t41.MODEL_DIR / t41.PROVENANCE_NAME
        )
        self.assertEqual(provenance["status"], "exploratory_unvalidated")
        self.assertEqual(provenance["independent_validation"]["accepted_independent_reference_labels"], 0)
        self.assertFalse(provenance["all_six_classes_trained"])
        self.assertTrue(provenance["six_class_fit_refused"])
        self.assertEqual(provenance["model"]["classes"], [-1, 1])
        self.assertNotIn("channel_proximity_m", provenance["feature_frame"]["included_features"])
        self.assertEqual(
            provenance["feature_frame"]["included_features"], list(t41.FEATURE_COLUMNS)
        )
        self.assertFalse(provenance["feature_frame"]["wet_features_included"])
        self.assertTrue(provenance["reproducibility"]["probability_arrays_bitwise_equal"])
        self.assertFalse(provenance["model_gates"]["all_six_classes_supported"])
        self.assertEqual(len(provenance["six_class_refusal_reasons"]), 5)
        self.assertEqual(provenance["holdout"]["role"].split(";")[0], "provisional-label holdout agreement only")
        self.assertEqual(provenance["maps"]["rendered"], False)

        artifact = self.root / provenance["artifact"]["path"]
        self.assertTrue(artifact.is_file())
        self.assertEqual(t41.sha256_file(artifact), provenance["artifact"]["sha256"])
        import joblib

        bundle = joblib.load(artifact)
        self.assertEqual(bundle["feature_names"], list(t41.FEATURE_COLUMNS))
        self.assertEqual(bundle["classes"], [-1, 1])
        self.assertEqual(bundle["model"].classes_.tolist(), [-1, 1])

        manifest = t41.read_json(self.root / t41.TABLE_DIR / t41.OUTPUTS_MANIFEST_NAME)
        self.assertFalse(any("maps/" in record["path"] for record in manifest["outputs"]))
        for record in manifest["outputs"]:
            path = self.root / record["path"]
            self.assertTrue(path.is_file())
            self.assertEqual(path.stat().st_size, record["size_bytes"])
            self.assertEqual(_sha256(path), record["sha256"])

        gate_rows = t41.read_csv(self.root / t41.TABLE_DIR / "task41_label_feature_gate.csv")
        self.assertEqual(len(gate_rows), 71)
        excluded = {row["candidate_id"] for row in gate_rows if row["split_zone"] == "excluded_feature_gate"}
        self.assertEqual(excluded, {"T39-P-007-007", "T39-P-008-008"})
        support_rows = t41.read_csv(self.root / t41.TABLE_DIR / "task41_class_support_summary.csv")
        class1 = next(row for row in support_rows if row["class_code"] == "1")
        self.assertEqual(class1["train_count"], "30")
        self.assertEqual(class1["feature_gate_excluded"], "2")
        confidence_rows = t41.read_csv(
            self.root / t41.TABLE_DIR / "task41_confidence_threshold_sensitivity.csv"
        )
        self.assertTrue(all(row["six_class_fit_possible"] == "false" for row in confidence_rows))

    def test_gate_failure_refuses_fit_and_writes_no_outputs(self) -> None:
        _build_repo(self.root, class1_train=20)
        with self.assertRaises(ProcessingError) as context:
            t41.run_task41(
                self.root,
                split=TEST_SPLIT,
                config=TEST_CONFIG,
                verify_reproducibility=False,
                render_maps=False,
            )
        self.assertIn("gates failed", str(context.exception).lower())
        self.assertFalse((self.root / t41.GEOTIFF_DIR).exists())
        self.assertFalse((self.root / t41.TABLE_DIR).exists())
        self.assertFalse((self.root / t41.MODEL_DIR).exists())


class LegendAndRasterGuardTests(unittest.TestCase):
    def test_task41_legend_is_explicit_and_not_frozen_zero_semantics(self) -> None:
        legend = t41.supported_map_legend([0, 1, 255])
        by_code = {row["code"]: row for row in legend}
        self.assertEqual(set(by_code), {0, 1, 255})
        self.assertIn("not an OBU class", by_code[0]["label"])
        self.assertIn("not a negative reference", by_code[0]["label"])
        self.assertNotIn("Evidence withheld", by_code[0]["label"])
        self.assertIn("Rivers and streams", by_code[1]["label"])
        self.assertIn("Withheld", by_code[255]["label"])
        with self.assertRaises(ProcessingError):
            t41.supported_map_legend([2])

    def test_colour_mapping_and_map_guards(self) -> None:
        data = np.array([[0, 1, 255]], dtype=np.uint8)
        rgb = t41._colourise_supported_map(data)
        self.assertEqual(rgb.shape, (1, 3, 3))
        self.assertEqual(tuple(rgb[0, 0]), t41.MAP_LEGEND[0][1])
        self.assertEqual(tuple(rgb[0, 1]), t41.MAP_LEGEND[1][1])
        self.assertEqual(tuple(rgb[0, 2]), t41.MAP_LEGEND[255][1])
        with self.assertRaises(ProcessingError):
            t41._colourise_supported_map(np.array([[7]], dtype=np.uint8))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad = root / "bad_code.tif"
            t41._write_geotiff(
                bad, np.array([[2]], dtype=np.uint8), grid=t41.Grid("EPSG:6933", GRID.transform, 1, 1),
                dtype="uint8", nodata=255, band_name="code", tags={},
            )
            with self.assertRaises(ProcessingError):
                t41.render_supported_class1_map(map_path=bad, output_png=root / "x.png")
            empty = root / "no_class1.tif"
            t41._write_geotiff(
                empty, np.array([[0, 0]], dtype=np.uint8), grid=t41.Grid("EPSG:6933", GRID.transform, 2, 1),
                dtype="uint8", nodata=255, band_name="code", tags={},
            )
            with self.assertRaises(ProcessingError):
                t41.render_supported_class1_map(map_path=empty, output_png=root / "x.png")


@unittest.skipUnless(HAVE_OUTPUTS and HAVE_LABELS, "Task 41 products have not been generated")
class CommittedOutputIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = t41.read_json(ROOT / t41.TABLE_DIR / t41.OUTPUTS_MANIFEST_NAME)
        cls.provenance = t41.read_json(ROOT / t41.MODEL_DIR / t41.PROVENANCE_NAME)
        cls.audit = t41.read_json(ROOT / t41.TABLE_DIR / t41.FEATURE_AUDIT_NAME)
        cls.map_path = ROOT / t41.GEOTIFF_DIR / t41.MAP_RASTER_NAME
        cls.prob_path = ROOT / t41.GEOTIFF_DIR / t41.PROBABILITY_RASTER_NAME
        cls.unc_path = ROOT / t41.GEOTIFF_DIR / t41.UNCERTAINTY_RASTER_NAME

    def test_manifest_pins_all_outputs_and_required_assets(self) -> None:
        expected = {
            f"outputs/geotiffs/PILOT-OBU-2018-TASK41/{t41.MAP_RASTER_NAME}",
            f"outputs/geotiffs/PILOT-OBU-2018-TASK41/{t41.PROBABILITY_RASTER_NAME}",
            f"outputs/geotiffs/PILOT-OBU-2018-TASK41/{t41.UNCERTAINTY_RASTER_NAME}",
            "outputs/maps/PILOT-OBU-2018-TASK41/task41_supported_class1_map_exploratory.png",
            "outputs/maps/PILOT-OBU-2018-TASK41/task41_supported_class1_map_exploratory.pdf",
            "outputs/maps/PILOT-OBU-2018-TASK41/task41_training_sample_locations.png",
            "outputs/maps/PILOT-OBU-2018-TASK41/task41_training_sample_locations.pdf",
            "outputs/models/PILOT-OBU-2018-TASK41/task41_random_forest_binary.joblib",
            "outputs/models/PILOT-OBU-2018-TASK41/task41_model_provenance.json",
            "outputs/tables/PILOT-OBU-2018-TASK41/task41_feature_audit.json",
        }
        recorded = {record["path"]: record for record in self.manifest["outputs"]}
        self.assertTrue(expected <= set(recorded))
        self.assertNotIn(self.manifest["manifest_path"], recorded)
        for path, record in recorded.items():
            full = ROOT / path
            self.assertTrue(full.is_file(), path)
            self.assertEqual(full.stat().st_size, record["size_bytes"], path)
            self.assertEqual(_sha256(full), record["sha256"], path)
        for name in (t41.LABELS_PATH, t41.OUTCOMES_PATH, t41.SCREENING_SUMMARY_PATH):
            self.assertIn(name.as_posix(), {item["path"] for item in self.manifest["inputs"]})
        self.assertEqual(self.manifest["summary"]["mapped_classes"], [1])
        self.assertFalse(self.manifest["summary"]["all_six_classes_trained"])

    def test_rasters_are_aligned_and_probability_matches_map_and_legend(self) -> None:
        with rasterio.open(self.map_path) as ds:
            codes = ds.read(1)
            self.assertEqual(ds.count, 1)
            self.assertEqual(ds.dtypes, ("uint8",))
            self.assertEqual(ds.nodata, 255)
            self.assertEqual(ds.width, 437)
            self.assertEqual(ds.height, 575)
            self.assertEqual(ds.crs.to_string(), "EPSG:6933")
            self.assertEqual(tuple(ds.transform)[:6], (20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0))
            self.assertEqual(ds.descriptions, ("task41_map_code",))
            tags = ds.tags()
            self.assertIn("EXPLORATORY_UNVALIDATED", tags["STATUS"])
            self.assertIn("NOT_six_class_OBU", tags["MAP_TYPE"])
            self.assertEqual(tags["INDEPENDENT_ACCEPTED_REFERENCE_LABELS"], "0")
        map_transform = None
        with rasterio.open(self.map_path) as ds:
            map_transform = tuple(ds.transform)[:6]
        with rasterio.open(self.prob_path) as ds:
            probability = ds.read(1)
            self.assertEqual(ds.count, 1)
            self.assertEqual(ds.dtypes, ("float32",))
            self.assertEqual((ds.width, ds.height), (437, 575))
            self.assertEqual(tuple(ds.transform)[:6], map_transform)
            self.assertEqual(ds.crs.to_string(), "EPSG:6933")
        with rasterio.open(self.unc_path) as ds:
            uncertainty = ds.read(1)
            self.assertEqual(ds.count, 1)
            self.assertEqual(ds.dtypes, ("float32",))
            self.assertEqual((ds.width, ds.height), (437, 575))
            self.assertEqual(tuple(ds.transform)[:6], map_transform)
            self.assertEqual(ds.crs.to_string(), "EPSG:6933")

        present, counts = np.unique(codes, return_counts=True)
        count_map = {int(code): int(count) for code, count in zip(present, counts)}
        self.assertEqual(set(count_map), {0, 1, 255})
        self.assertEqual(count_map, {0: 228139, 1: 22102, 255: 1034})
        self.assertEqual(int(np.isfinite(probability).sum()), 250241)
        self.assertEqual(int(np.isnan(probability).sum()), 1034)
        self.assertTrue(np.array_equal(np.isnan(probability), np.isnan(uncertainty)))
        self.assertTrue(np.array_equal(np.isnan(probability), codes == 255))
        valid = np.isfinite(probability)
        self.assertTrue(np.array_equal(codes[valid], np.where(probability[valid] >= 0.5, 1, 0).astype(np.uint8)))
        self.assertGreaterEqual(float(probability[valid].min()), 0.0)
        self.assertLessEqual(float(probability[valid].max()), 1.0)
        expected_entropy = t41._binary_entropy_bits(probability[valid].astype(np.float64))
        np.testing.assert_allclose(uncertainty[valid], expected_entropy, atol=1e-6)
        np.testing.assert_array_equal(codes == 255, ~valid)
        self.assertEqual(t41.supported_map_legend([int(v) for v in present])[1]["code"], 1)

    def test_area_threshold_tables_match_rasters_and_audit(self) -> None:
        with rasterio.open(self.map_path) as ds:
            codes = ds.read(1)
        area_rows = t41.read_csv(ROOT / t41.TABLE_DIR / "task41_class_area_summary.csv")
        by_code = {int(row["code"]): row for row in area_rows}
        self.assertEqual(set(by_code), {0, 1, 255})
        for code, row in by_code.items():
            expected = int((codes == code).sum())
            self.assertEqual(int(row["pixels"]), expected, code)
            self.assertAlmostEqual(float(row["area_km2"]), expected * 400.0 / 1_000_000, places=6)
        self.assertEqual(int(by_code[1]["pixels"]), 22102)
        self.assertEqual(int(by_code[255]["pixels"]), 1034)
        self.assertAlmostEqual(float(by_code[1]["fraction_of_valid_support"]), 22102 / 250241, places=7)
        self.assertEqual(by_code[0]["is_obu_class_role"], "not an OBU class")
        self.assertEqual(by_code[255]["is_obu_class_role"], "not mapped")

        thresholds = t41.read_csv(
            ROOT / t41.TABLE_DIR / "task41_probability_threshold_sensitivity.csv"
        )
        self.assertEqual([row["threshold"] for row in thresholds], ["0.50", "0.60", "0.70", "0.80", "0.90"])
        self.assertEqual([int(row["class1_pixels"]) for row in thresholds], [22102, 21096, 20552, 19816, 17175])
        for row in thresholds:
            self.assertEqual(int(row["withheld_pixels"]), 1034)
            self.assertEqual(int(row["valid_support_pixels"]), 250241)

        confidence = t41.read_csv(
            ROOT / t41.TABLE_DIR / "task41_confidence_threshold_sensitivity.csv"
        )
        high, medium, all_bands = confidence
        self.assertEqual((high["class_1_labels"], high["class_6_labels"], high["total_labels"]), ("53", "0", "122"))
        self.assertEqual((medium["class_1_labels"], medium["class_6_labels"], medium["total_labels"]), ("53", "4", "126"))
        self.assertEqual(medium["primary_training_eligible_labels"], "122")
        self.assertTrue(all(row["six_class_fit_possible"] == "false" for row in confidence))

        validity = self.audit["feature_frame"]["validity_summary"]
        self.assertEqual(validity["grid_pixels"], 251275)
        self.assertEqual(validity["combined_valid_pixels"], 250241)
        self.assertEqual(validity["withheld_pixels"], 1034)
        self.assertEqual(validity["support_invalid_pixels"], 691)
        self.assertEqual(validity["value_invalid_pixels"], 362)
        self.assertEqual(self.audit["feature_frame"]["radar_tails"]["VH_lt_minus40_pixels"], 362)
        self.assertEqual(self.audit["feature_frame"]["feature_stats"]["VH_dB"]["min"], -104.80887603759766)

    def test_labels_split_gates_holdout_and_provenance(self) -> None:
        rows = t41.read_csv(ROOT / t41.LABELS_PATH)
        self.assertEqual(len(rows), 126)
        self.assertTrue(all(row["provisional"] == "true" for row in rows))
        self.assertTrue(all(row["independent_validation_eligible"] == "false" for row in rows))
        summary = t41.validate_provisional_labels(rows)
        self.assertEqual(summary["confidence_distribution"], {"High": 122, "Medium": 4, "Low": 0})
        self.assertEqual(summary["six_class_provisional_counts"]["1"]["total"], 53)
        self.assertEqual(summary["six_class_provisional_counts"]["6"]["medium"], 4)
        for code in ("2", "3", "4", "5"):
            self.assertEqual(summary["six_class_provisional_counts"][code]["total"], 0)
        self.assertEqual(summary["background_role_counts"]["total"], 69)

        gate_rows = t41.read_csv(ROOT / t41.TABLE_DIR / "task41_label_feature_gate.csv")
        self.assertEqual(len(gate_rows), 126)
        zones = {}
        for row in gate_rows:
            zones.setdefault(row["split_zone"], []).append(row)
        self.assertEqual(len(zones["train"]), 83)
        self.assertEqual(len(zones["buffer"]), 9)
        self.assertEqual(len(zones["holdout"]), 28)
        self.assertEqual(len(zones["excluded_feature_gate"]), 2)
        self.assertEqual(len(zones["excluded_confidence"]), 4)
        excluded = {row["candidate_id"]: row for row in zones["excluded_feature_gate"]}
        self.assertEqual(set(excluded), {"T39-P-124-130", "T39-P-472-017"})
        self.assertIn("optical_acquisitions=2<3", excluded["T39-P-124-130"]["support_reasons"])
        self.assertIn("VH_dB=-103.362", excluded["T39-P-472-017"]["value_reasons"])

        support_rows = {
            row["class_code"]: row
            for row in t41.read_csv(ROOT / t41.TABLE_DIR / "task41_class_support_summary.csv")
        }
        self.assertEqual((support_rows["1"]["train_count"], support_rows["1"]["holdout_count"]), ("42", "9"))
        self.assertEqual(
            (support_rows["-1"]["train_count"], support_rows["-1"]["buffer_count"], support_rows["-1"]["holdout_count"]),
            ("41", "9", "19"),
        )
        self.assertEqual(support_rows["6"]["total_provisional"], "4")
        self.assertEqual(support_rows["6"]["train_count"], "0")
        for code in ("2", "3", "4", "5", "6"):
            self.assertEqual(support_rows[code]["mapped_in_task41_output"], "false")

        holdout = t41.read_csv(ROOT / t41.TABLE_DIR / "task41_holdout_predictions.csv")
        self.assertEqual(len(holdout), 28)
        self.assertTrue(all(row["agreement"] == "true" for row in holdout))
        self.assertTrue(all("not independent validation" in row["role_note"] for row in holdout))

        prov = self.provenance
        self.assertEqual(prov["status"], "exploratory_unvalidated")
        self.assertEqual(prov["independent_validation"]["accepted_independent_reference_labels"], 0)
        self.assertEqual(prov["independent_validation"]["independent_validation_sites"], 0)
        self.assertFalse(prov["all_six_classes_trained"])
        self.assertFalse(prov["all_six_classes_supported"])
        self.assertFalse(prov["six_class_fit_permitted"])
        self.assertTrue(prov["six_class_fit_refused"])
        self.assertEqual(len(prov["six_class_refusal_reasons"]), 5)
        self.assertEqual(prov["mapped_classes"], [1])
        self.assertEqual(prov["unsupported_classes"], [2, 3, 4, 5, 6])
        self.assertEqual(prov["model"]["classes"], [-1, 1])
        self.assertEqual(prov["model"]["class_1_probability_column_index"], 1)
        self.assertEqual(prov["model"]["config"]["n_estimators"], 500)
        self.assertEqual(prov["model"]["config"]["random_state"], 20180331)
        self.assertEqual(prov["model"]["predictor_count"], 13)
        self.assertEqual(prov["feature_frame"]["included_features"], list(t41.FEATURE_COLUMNS))
        self.assertFalse(prov["feature_frame"]["wet_features_included"])
        self.assertTrue(prov["reproducibility"]["reproducible"])
        self.assertEqual(
            prov["reproducibility"]["first_fit_probability_sha256"],
            prov["reproducibility"]["refit_probability_sha256"],
        )
        self.assertEqual(prov["holdout"]["agreement"]["overall"]["agree"], 28)
        self.assertFalse(prov["holdout"]["role"].startswith("independent validation"))
        self.assertEqual(prov["spatial_split"]["counts"]["train"], 83)
        self.assertEqual(prov["spatial_split"]["counts"]["buffer"], 9)
        self.assertEqual(prov["spatial_split"]["counts"]["holdout"], 28)
        self.assertEqual(prov["spatial_split"]["block_diagnostics"]["train_holdout_shared_blocks"], [])
        banner = prov["maps"]["training_sample_locations"]["warning_banner"]
        self.assertIn("NOT INDEPENDENT", banner)
        self.assertIn("PROVISIONAL", banner)
        self.assertIn("NOT VALIDATION", banner)

        artifact = ROOT / prov["artifact"]["path"]
        self.assertTrue(artifact.is_file())
        self.assertEqual(artifact.stat().st_size, prov["artifact"]["size_bytes"])
        self.assertEqual(_sha256(artifact), prov["artifact"]["sha256"])
        import joblib

        bundle = joblib.load(artifact)
        self.assertEqual(bundle["feature_names"], list(t41.FEATURE_COLUMNS))
        self.assertEqual(bundle["classes"], [-1, 1])
        self.assertEqual(bundle["model"].n_estimators, 500)

    def test_wet_and_dry_audit_and_map_product_files(self) -> None:
        wet = self.audit["wet_dry_audit"]
        self.assertFalse(wet["primary_frame_includes_wet_features"])
        self.assertFalse(wet["radar_processing_chains"]["combined_in_primary_frame"])
        self.assertNotEqual(wet["radar_processing_chains"]["dry"], wet["radar_processing_chains"]["wet"])
        wet_s2 = wet["wet_S2_features_composite"]["bands"]
        self.assertEqual(wet_s2["B02"]["finite_pixels"], 55833)
        self.assertGreater(wet_s2["NDWI"]["outside_minus1_to_1_pixels"], 0)
        self.assertGreater(wet_s2["MNDWI"]["outside_minus1_to_1_pixels"], 0)
        self.assertGreater(wet_s2["NDVI"]["outside_minus1_to_1_pixels"], 0)
        repaired = wet["repaired_wet_indices"]["bands"]
        self.assertEqual(repaired["NDWI"]["finite_pixels"], 26570)
        self.assertEqual(repaired["MNDWI"]["finite_pixels"], 26221)
        self.assertEqual(repaired["NDVI"]["finite_pixels"], 12018)
        self.assertEqual(repaired["NDWI"]["outside_minus1_to_1_pixels"], 0)
        self.assertEqual(repaired["NDVI"]["outside_minus1_to_1_pixels"], 0)
        self.assertIn("wet_optical_S2", self.audit["excluded_features_and_context"])
        self.assertIn("channel_proximity_m", self.audit["excluded_features_and_context"])
        self.assertIn("No observed-water diagnostic", self.audit["observed_water_separation"])
        self.assertEqual(self.audit["feature_frame"]["included_feature_count"], 13)
        self.assertEqual(self.audit["feature_frame"]["excluded_stack_columns"], ["channel_proximity_m"])
        self.assertEqual(self.audit["feature_frame"]["used_stack_band_indices"], list(range(13)))

        map_dir = ROOT / t41.MAP_DIR
        for name in (
            "task41_supported_class1_map_exploratory.png",
            "task41_supported_class1_map_exploratory.pdf",
            "task41_training_sample_locations.png",
            "task41_training_sample_locations.pdf",
        ):
            path = map_dir / name
            self.assertTrue(path.is_file(), name)
            self.assertGreater(path.stat().st_size, 5000, name)
        for name in (
            "task41_supported_class1_map_exploratory.png",
            "task41_training_sample_locations.png",
        ):
            header = (map_dir / name).read_bytes()[:8]
            self.assertEqual(header, b"\x89PNG\r\n\x1a\n")
        for name in (
            "task41_supported_class1_map_exploratory.pdf",
            "task41_training_sample_locations.pdf",
        ):
            self.assertTrue((map_dir / name).read_bytes()[:4] == b"%PDF")


@unittest.skipUnless(
    HAVE_OUTPUTS and HAVE_MATPLOTLIB, "Task 41 products or matplotlib not available"
)
class RendererTests(unittest.TestCase):
    def test_renderers_align_legend_and_sample_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            result = t41.render_supported_class1_map(
                map_path=ROOT / t41.GEOTIFF_DIR / t41.MAP_RASTER_NAME,
                output_png=out / "map.png",
                output_pdf=out / "map.pdf",
            )
            self.assertEqual([row["code"] for row in result["legend"]], [0, 1, 255])
            self.assertEqual(result["codes_present"], [0, 1, 255])
            self.assertIn("EXPLORATORY", result["warning_banner"])
            self.assertEqual((out / "map.png").read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual((out / "map.pdf").read_bytes()[:4], b"%PDF")
            self.assertGreater(result["png"]["size_bytes"], 5000)

            gate_rows = t41.read_csv(ROOT / t41.TABLE_DIR / "task41_label_feature_gate.csv")
            records = [
                {
                    "proposed_class_code": row["proposed_class_code"],
                    "split_zone": row["split_zone"],
                    "row": int(row["row"]),
                    "col": int(row["col"]),
                }
                for row in gate_rows
            ]
            sample = t41.render_training_sample_map(
                records=records,
                grid=t41.Grid(
                    crs="EPSG:6933",
                    transform=Affine(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0),
                    width=437,
                    height=575,
                ),
                split=t41.SpatialSplit(),
                output_png=out / "samples.png",
                output_pdf=out / "samples.pdf",
            )
            self.assertEqual(sample["legend_counts"]["class1_train"], 42)
            self.assertEqual(sample["legend_counts"]["class1_holdout"], 9)
            self.assertEqual(sample["legend_counts"]["class1_feature_excluded"], 2)
            self.assertEqual(sample["legend_counts"]["bg_train"], 41)
            self.assertEqual(sample["legend_counts"]["bg_holdout"], 19)
            self.assertEqual(sample["legend_counts"]["bg_buffer"], 9)
            self.assertEqual(sample["legend_counts"]["class6_medium"], 4)
            self.assertIn("NOT INDEPENDENT", sample["warning_banner"])
            self.assertEqual((out / "samples.png").read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual((out / "samples.pdf").read_bytes()[:4], b"%PDF")


if __name__ == "__main__":
    unittest.main()
