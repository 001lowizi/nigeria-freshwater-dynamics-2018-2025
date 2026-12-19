"""Tests for the Task 24 freshwater classification stage.

Everything runs offline in a temporary directory against a synthetic
observation stack shaped exactly like the real PILOT-OBU-2018-DRY stack
(same file names, same manifest keys, same 20 m EPSG:6933 lattice): no
network, no provider credential, no real imagery. The tests pin the frozen
legend codes, the nodata contract, grid alignment, raster validity,
reproducibility, area arithmetic, the pre-fit adequacy decision and the
spatially separated split.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import rasterio
from rasterio.transform import Affine

from pilot.classification.adequacy import assess_pilot_adequacy
from pilot.classification.evaluation import accuracy_report, confusion_matrix
from pilot.classification.features import (
    FEATURE_COLUMNS,
    MISSING_FEATURES,
    build_feature_frame,
)
from pilot.classification.legend import (
    CLASS_NODATA,
    CLASS_ORDER,
    DRY_WINDOW_LIMITATION,
    DRY_WINDOW_PIXEL_LEVEL_SUPPORTED,
    EXCLUSION_RULES,
    LEGEND,
    EcosystemClass,
    WaterPermanence,
    ecosystem_class,
    is_class_code,
    permanence_from_counts,
)
from pilot.classification.model import (
    MIN_TRAIN_SAMPLES_PER_CLASS,
    RandomForestConfig,
    fit_random_forest,
    predict_block,
)
from pilot.classification.samples import (
    ALLOWED_EVIDENCE_SOURCES,
    ReferenceSample,
    block_id,
    partition_report,
    spatial_partition,
    validate_reference_samples,
)
from pilot.classification.runner import PIXEL_AREA_M2, run_pilot_classification
from pilot.processing.errors import ProcessingError

CELL_ID = "PILOT-OBU-2018-DRY"
WIDTH, HEIGHT = 160, 120
TRANSFORM = Affine(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)
CRS = "EPSG:6933"
OUTSIDE_COLUMNS = 10  # last ten columns are outside the synthetic AOI
AOI_PIXELS = (WIDTH - OUTSIDE_COLUMNS) * HEIGHT

OPTICAL_NAMES = ("B02", "B03", "B04", "B08", "B11", "B12", "NDWI", "MNDWI", "NDVI")
RADAR_NAMES = ("VV_dB", "VH_dB")
SUPPORT_NAMES = ("optical_acquisitions", "optical_bins", "radar_acquisitions", "radar_bins")
QUALITY_NAMES = ("SCL", "dark_flag", "joint_valid", "in_aoi")

DEM_REL = (
    "data/interim/PILOT-OBU-2018-DRY/dem/"
    "Copernicus_DSM_COG_10_N06_00_E008_00_DEM_20m_6933_ellipsoidal.tif"
)


def _write_raster(
    path: Path,
    arrays: list[np.ndarray],
    *,
    descriptions: tuple[str, ...],
    dtype: str,
    nodata: float | None = None,
    width: int = WIDTH,
    height: int = HEIGHT,
    transform: Affine = TRANSFORM,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    profile = {
        "driver": "GTiff",
        "width": width,
        "height": height,
        "count": len(arrays),
        "dtype": dtype,
        "crs": CRS,
        "transform": transform,
        "nodata": nodata,
        "compress": "deflate",
    }
    with rasterio.open(path, "w", **profile) as dst:
        for index, (array, name) in enumerate(zip(arrays, descriptions), start=1):
            dst.write(np.asarray(array, dtype=dtype), index)
            dst.set_band_description(index, name)


def _in_aoi(width: int = WIDTH, height: int = HEIGHT) -> np.ndarray:
    mask = np.ones((height, width), dtype=np.uint8)
    mask[:, width - OUTSIDE_COLUMNS:] = 0
    return mask


def build_fixture(root: Path) -> dict[str, str]:
    """Write a synthetic but structurally faithful observation stack."""
    shape = (HEIGHT, WIDTH)
    rows = np.arange(HEIGHT, dtype=np.float32)[:, None]
    cols = np.arange(WIDTH, dtype=np.float32)[None, :]
    in_aoi = _in_aoi()

    optical = [
        (0.08 + 0.0004 * (band + 1) + 0.00002 * cols + 0.00001 * rows)
        for band in range(6)
    ]
    optical += [
        -0.4 + 0.001 * cols,       # NDWI
        -0.5 + 0.001 * rows,       # MNDWI
        0.2 + 0.0005 * cols,       # NDVI
    ]
    radar = [
        -14.0 - 0.01 * rows + 0.005 * cols,
        -22.0 - 0.008 * rows + 0.004 * cols,
    ]
    support = [
        np.full(shape, 3, dtype=np.uint8),
        np.full(shape, 2, dtype=np.uint8),
        np.full(shape, 3, dtype=np.uint8),
        np.full(shape, 2, dtype=np.uint8),
    ]
    engineering = np.full(shape, 2, dtype=np.uint8)
    engineering[:20, :60] = 1          # a synthetic channel strip
    engineering[100:105, :5] = 0       # a small unsupported patch
    quality = [
        np.full(shape, 4, dtype=np.uint8),
        np.zeros(shape, dtype=np.uint8),
        np.ones(shape, dtype=np.uint8),
        in_aoi,
    ]
    dem = (50.0 + 0.05 * rows + 0.02 * cols).astype(np.float32)

    files: dict[str, tuple[list[np.ndarray], tuple[str, ...], str]] = {
        "data/processed/PILOT-OBU-2018-DRY/S2_features_composite_20m.tif": (
            optical, OPTICAL_NAMES, "float32"),
        "data/processed/PILOT-OBU-2018-DRY/S1_gamma0_composite_db.tif": (
            radar, RADAR_NAMES, "float32"),
        "data/processed/PILOT-OBU-2018-DRY/observation_support_20m.tif": (
            support, SUPPORT_NAMES, "uint8"),
        "data/processed/PILOT-OBU-2018-DRY/S1_engineering_water_class_20m.tif": (
            [engineering], ("engineering_water_class",), "uint8"),
        "data/processed/PILOT-OBU-2018-DRY/S2_20180105/S2_quality_20m.tif": (
            quality, QUALITY_NAMES, "uint8"),
        DEM_REL: ([dem], ("elevation",), "float32"),
    }

    from hashlib import sha256

    outputs = []
    for rel, (arrays, names, dtype) in files.items():
        path = root / rel
        _write_raster(path, arrays, descriptions=names, dtype=dtype)
        digest = sha256(path.read_bytes()).hexdigest()
        if rel != DEM_REL:
            outputs.append({"path": rel, "sha256": digest, "size_bytes": path.stat().st_size})

    manifest = {
        "cell_id": CELL_ID,
        "schema_version": "task22_stack_fixture",
        "recipe": {
            "target_grid": {
                "crs": CRS,
                "transform": [TRANSFORM.a, TRANSFORM.b, TRANSFORM.c,
                              TRANSFORM.d, TRANSFORM.e, TRANSFORM.f],
                "width": WIDTH,
                "height": HEIGHT,
                "resolution_m": 20,
            },
            "aoi_bounds_wgs84": [8.284757, 6.034714, 8.375235, 6.125283],
        },
        "g7_assessment": {"per_pixel": {"pixels_in_aoi": AOI_PIXELS}},
        "outputs": outputs,
    }
    manifest_path = root / "docs" / "datasets" / "task22_PILOT-OBU-2018-DRY_stack.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (root / "data" / "interim" / CELL_ID).mkdir(parents=True, exist_ok=True)
    return {rel: str(root / rel) for rel in files}


def make_row(sample_id: str, row: int, col: int, **overrides) -> dict:
    record = {
        "sample_id": sample_id,
        "cell_id": CELL_ID,
        "row": row,
        "col": col,
        "x": 799360.0 + col * 20.0,
        "y": 779980.0 - row * 20.0,
        "ecosystem_class": 1,
        "water_permanence": 255,
        "evidence_source": ALLOWED_EVIDENCE_SOURCES[0],
        "evidence_reference": "fixture-imagery-2018-02-01",
        "interpretation_date_utc": "2026-12-19",
        "interpreter": "schema test fixture",
        "confidence": "high",
        "notes": "",
    }
    record.update(overrides)
    return record


def make_samples(*, classes=(1, 2), per_class=120) -> list[ReferenceSample]:
    """Deterministic, spatially spread samples for split/model tests."""
    samples: list[ReferenceSample] = []
    positions = [
        (row, col)
        for row in range(0, HEIGHT, 10)
        for col in range(0, WIDTH - OUTSIDE_COLUMNS, 10)
    ]
    for position_index, (row, col) in enumerate(positions):
        class_code = classes[position_index % len(classes)]
        samples.append(
            ReferenceSample(
                sample_id=f"s{position_index:04d}",
                row=row,
                col=col,
                ecosystem_class=class_code,
                water_permanence=4,
                evidence_source=ALLOWED_EVIDENCE_SOURCES[0],
            )
        )
        if len(samples) >= per_class * len(classes):
            break
    return samples


class LegendTests(unittest.TestCase):
    def test_six_classes_with_expected_codes(self):
        self.assertEqual(
            [int(code) for code in CLASS_ORDER], [1, 2, 3, 4, 5, 6]
        )
        self.assertEqual(
            LEGEND[EcosystemClass.RIVER_STREAM].code, 1,
        )
        self.assertEqual(LEGEND[EcosystemClass.LAKE_POND].code, 2)
        self.assertEqual(LEGEND[EcosystemClass.RESERVOIR_IMPOUNDMENT].code, 3)
        self.assertEqual(LEGEND[EcosystemClass.FRESHWATER_MARSH].code, 4)
        self.assertEqual(LEGEND[EcosystemClass.FRESHWATER_SWAMP].code, 5)
        self.assertEqual(LEGEND[EcosystemClass.FLOODPLAIN_SEASONAL].code, 6)

    def test_class_names_are_unique_and_descriptive(self):
        names = [definition.name for definition in LEGEND.values()]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(names), 6)

    def test_every_class_documents_four_evidence_dimensions(self):
        for code, definition in LEGEND.items():
            with self.subTest(code=int(code)):
                for field in (
                    "definition",
                    "satellite_features",
                    "hydrological_context",
                    "temporal_observations",
                    "independent_reference",
                    "dry_window_support",
                ):
                    text = getattr(definition, field)
                    self.assertTrue(text.strip(), f"{code}: {field} is empty")

    def test_invalid_class_codes_raise(self):
        for bad in (0, 7, 255, -1, "1", 1.5, None):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    ecosystem_class(bad)

    def test_is_class_code(self):
        self.assertTrue(all(is_class_code(code) for code in (1, 2, 3, 4, 5, 6)))
        for bad in (0, 255, 7, "x", None, float("nan")):
            self.assertFalse(is_class_code(bad), bad)

    def test_dry_window_support_is_empty_for_every_class(self):
        self.assertEqual(DRY_WINDOW_PIXEL_LEVEL_SUPPORTED, frozenset())
        self.assertTrue(DRY_WINDOW_LIMITATION)

    def test_exclusions_cover_coastal_and_saline(self):
        joined = " ".join(EXCLUSION_RULES).lower()
        self.assertIn("coastal", joined)
        self.assertIn("saline", joined)

    def test_permanence_from_dry_window_only_is_insufficient(self):
        self.assertEqual(
            permanence_from_counts(
                valid_dry=3, valid_wet=0, water_dry=1, water_wet=0
            ),
            WaterPermanence.INSUFFICIENT,
        )

    def test_permanence_without_water_is_none(self):
        self.assertIsNone(
            permanence_from_counts(
                valid_dry=3, valid_wet=3, water_dry=0, water_wet=0
            )
        )

    def test_permanence_classification_with_two_seasons(self):
        self.assertEqual(
            permanence_from_counts(
                valid_dry=3, valid_wet=3, water_dry=3, water_wet=3
            ),
            WaterPermanence.PERMANENT,
        )
        self.assertEqual(
            permanence_from_counts(
                valid_dry=3, valid_wet=3, water_dry=0, water_wet=2
            ),
            WaterPermanence.SEASONAL,
        )
        self.assertEqual(
            permanence_from_counts(
                valid_dry=3, valid_wet=3, water_dry=1, water_wet=3
            ),
            WaterPermanence.INTERMITTENT,
        )

    def test_permanence_rejects_impossible_counts(self):
        with self.assertRaises(ValueError):
            permanence_from_counts(
                valid_dry=-1, valid_wet=1, water_dry=0, water_wet=0
            )
        with self.assertRaises(ValueError):
            permanence_from_counts(
                valid_dry=1, valid_wet=1, water_dry=2, water_wet=0
            )


class ReferenceSampleTests(unittest.TestCase):
    def test_valid_rows_pass(self):
        rows = [make_row("a", 1, 1), make_row("b", 2, 3, ecosystem_class=4)]
        samples = validate_reference_samples(
            rows, width=WIDTH, height=HEIGHT
        )
        self.assertEqual(len(samples), 2)
        self.assertEqual(samples[1].ecosystem_class, 4)

    def test_model_derived_evidence_is_rejected(self):
        for source in (
            "random forest prediction",
            "classifier output",
            "engineering water class",
            "model prediction",
            "map interpretation",
        ):
            with self.subTest(source=source):
                with self.assertRaises(ValueError):
                    validate_reference_samples(
                        [make_row("a", 1, 1, evidence_source=source)],
                        width=WIDTH,
                        height=HEIGHT,
                    )

    def test_unknown_evidence_source_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_reference_samples(
                [make_row("a", 1, 1, evidence_source="satellite_unspecified")],
                width=WIDTH,
                height=HEIGHT,
            )

    def test_bad_class_code_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_reference_samples(
                [make_row("a", 1, 1, ecosystem_class=9)],
                width=WIDTH,
                height=HEIGHT,
            )

    def test_duplicate_pixel_is_rejected(self):
        rows = [make_row("a", 5, 5), make_row("b", 5, 5)]
        with self.assertRaises(ValueError):
            validate_reference_samples(rows, width=WIDTH, height=HEIGHT)

    def test_out_of_grid_pixel_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_reference_samples(
                [make_row("a", HEIGHT + 1, 0)], width=WIDTH, height=HEIGHT
            )

    def test_missing_evidence_reference_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_reference_samples(
                [make_row("a", 1, 1, evidence_reference="   ")],
                width=WIDTH,
                height=HEIGHT,
            )

    def test_bad_permanence_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_reference_samples(
                [make_row("a", 1, 1, water_permanence=7)],
                width=WIDTH,
                height=HEIGHT,
            )

    def test_aoi_mask_excludes_pixels(self):
        mask = np.zeros((HEIGHT, WIDTH), dtype=bool)
        mask[0, 0] = True
        with self.assertRaises(ValueError):
            validate_reference_samples(
                [make_row("a", 5, 5)], width=WIDTH, height=HEIGHT, aoi_mask=mask
            )


class SpatialPartitionTests(unittest.TestCase):
    def test_block_id_is_stable(self):
        self.assertEqual(block_id(45, 65, block_size=20), "2:3")

    def test_partition_is_deterministic_and_disjoint(self):
        samples = make_samples()
        first = spatial_partition(samples, block_size=20, val_fraction=0.3, seed=7)
        second = spatial_partition(samples, block_size=20, val_fraction=0.3, seed=7)
        self.assertEqual(first, second)
        self.assertEqual(set(first), {s.sample_id for s in samples})
        train_blocks = {
            block_id(s.row, s.col, block_size=20)
            for s in samples
            if first[s.sample_id] == "train"
        }
        val_blocks = {
            block_id(s.row, s.col, block_size=20)
            for s in samples
            if first[s.sample_id] == "validation"
        }
        self.assertTrue(train_blocks and val_blocks)
        self.assertFalse(train_blocks & val_blocks)

    def test_buffer_separates_train_from_validation(self):
        samples = make_samples()
        assignment = spatial_partition(
            samples, block_size=20, val_fraction=0.3, seed=7, buffer_blocks=1
        )

        def coords(key: str) -> tuple[int, int]:
            row_block, col_block = key.split(":")
            return int(row_block), int(col_block)

        train_blocks = {
            coords(block_id(s.row, s.col, block_size=20))
            for s in samples
            if assignment[s.sample_id] == "train"
        }
        val_blocks = {
            coords(block_id(s.row, s.col, block_size=20))
            for s in samples
            if assignment[s.sample_id] == "validation"
        }
        for train_row, train_col in train_blocks:
            for val_row, val_col in val_blocks:
                self.assertGreater(
                    max(abs(train_row - val_row), abs(train_col - val_col)), 1,
                    "training block sits inside the validation buffer",
                )

    def test_partition_reports_counts(self):
        samples = make_samples()
        assignment = spatial_partition(samples, block_size=20, val_fraction=0.3, seed=7)
        report = partition_report(samples, assignment)
        self.assertEqual(report["n_samples"], len(samples))
        self.assertEqual(
            report["n_train"] + report["n_validation"] + report["n_buffer"],
            len(samples),
        )

    def test_single_block_partition_refused(self):
        samples = [
            ReferenceSample("a", 1, 1, 1, 4, ALLOWED_EVIDENCE_SOURCES[0]),
            ReferenceSample("b", 2, 2, 2, 4, ALLOWED_EVIDENCE_SOURCES[0]),
        ]
        with self.assertRaises(ValueError):
            spatial_partition(samples, block_size=20, val_fraction=0.5, seed=7)

    def test_class_missing_from_validation_refused(self):
        positions = [
            (row, col) for row in (1, 5, 9, 13, 17) for col in (1, 5, 9, 13, 17)
        ]
        samples = [
            ReferenceSample(f"a{index}", row, col, 1, 4, ALLOWED_EVIDENCE_SOURCES[0])
            for index, (row, col) in enumerate(positions)
        ] + [
            ReferenceSample(
                f"b{index}", row + 20, col, 2, 4, ALLOWED_EVIDENCE_SOURCES[0]
            )
            for index, (row, col) in enumerate(positions)
        ]
        with self.assertRaises(ValueError):
            spatial_partition(samples, block_size=20, val_fraction=0.3, seed=7)


class EvaluationTests(unittest.TestCase):
    def test_confusion_matrix_layout_is_reference_by_prediction(self):
        matrix = confusion_matrix([1, 1, 2, 2, 1], [1, 1, 2, 2, 2], labels=[1, 2])
        self.assertEqual(matrix.tolist(), [[2, 1], [0, 2]])

    def test_accuracy_report_numbers(self):
        report = accuracy_report([1, 1, 2, 2, 1], [1, 1, 2, 2, 2], labels=[1, 2])
        self.assertAlmostEqual(report["overall_accuracy"], 0.8)
        self.assertEqual(report["n_validated"], 5)
        first, second = report["per_class"]
        self.assertEqual(first["class_code"], 1)
        self.assertEqual(first["support"], 3)
        self.assertAlmostEqual(first["producer_accuracy_recall"], 2 / 3)
        self.assertAlmostEqual(first["user_accuracy_precision"], 1.0)
        self.assertEqual(second["class_code"], 2)
        self.assertAlmostEqual(second["producer_accuracy_recall"], 1.0)
        self.assertAlmostEqual(second["user_accuracy_precision"], 2 / 3)

    def test_label_outside_declared_list_raises(self):
        with self.assertRaises(ValueError):
            confusion_matrix([1], [3], labels=[1, 2])


class AdequacyTests(unittest.TestCase):
    def test_refuses_without_reference_and_window_support(self):
        decision = assess_pilot_adequacy(
            reference_samples_path="data/reference/definitely_absent.csv"
        )
        self.assertFalse(decision.fit_permitted)
        self.assertGreaterEqual(len(decision.missing_evidence), 2)
        joined = " ".join(decision.missing_evidence).lower()
        self.assertIn("reference", joined)
        self.assertIn("dry", joined)
        self.assertEqual(
            decision.evidence["reference_samples"]["status"], "absent"
        )

    def test_refuses_window_even_with_valid_samples(self):
        rows = [
            make_row(f"s{i}", row, col, ecosystem_class=code)
            for i, (row, col, code) in enumerate(
                [(r, c, 1 if (r + c) % 2 else 2)
                 for r in range(0, HEIGHT, 10)
                 for c in range(0, WIDTH - OUTSIDE_COLUMNS, 10)]
            )
        ]
        decision = assess_pilot_adequacy(
            reference_samples_path=None, reference_samples=rows
        )
        self.assertFalse(decision.fit_permitted)
        self.assertIn(
            "reference_samples", decision.evidence
        )
        self.assertEqual(
            decision.evidence["reference_samples"]["status"], "present"
        )
        self.assertTrue(
            any("dry-window evidence" in reason for reason in decision.missing_evidence)
        )

    def test_permits_when_samples_and_window_support_exist(self):
        rows = [
            make_row(f"s{i}", row, col, ecosystem_class=1 if i % 2 else 2)
            for i, (row, col) in enumerate(
                (r, c)
                for r in range(0, HEIGHT, 10)
                for c in range(0, WIDTH - OUTSIDE_COLUMNS, 10)
            )
        ]
        with mock.patch.object(
            pilot_adequacy_module(), "DRY_WINDOW_PIXEL_LEVEL_SUPPORTED",
            frozenset(EcosystemClass),
        ):
            decision = assess_pilot_adequacy(
                reference_samples_path=None, reference_samples=rows
            )
        self.assertTrue(decision.fit_permitted, decision.missing_evidence)

    def test_refuses_below_minimum_samples_per_class(self):
        rows = [
            make_row("a", 1, 1, ecosystem_class=1),
            make_row("b", 2, 2, ecosystem_class=2),
        ]
        decision = assess_pilot_adequacy(
            reference_samples_path=None, reference_samples=rows
        )
        self.assertFalse(decision.fit_permitted)
        self.assertTrue(
            any("minimum" in reason for reason in decision.missing_evidence)
        )

    def test_requirements_are_carried_with_the_decision(self):
        decision = assess_pilot_adequacy(
            reference_samples_path="data/reference/definitely_absent.csv"
        )
        self.assertFalse(decision.to_dict()["fit_permitted"])
        self.assertIn(
            "min_train_per_claimed_class", decision.requirements
        )
        self.assertTrue(decision.notes)


def pilot_adequacy_module():
    import pilot.classification.adequacy as module

    return module


class ModelTests(unittest.TestCase):
    @staticmethod
    def _synthetic(seed: int = 3):
        rng = np.random.default_rng(seed)
        x_a = rng.normal(0.0, 1.0, size=(40, len(FEATURE_COLUMNS)))
        x_b = rng.normal(3.0, 1.0, size=(40, len(FEATURE_COLUMNS)))
        x = np.vstack([x_a, x_b])
        y = np.array([1] * 40 + [2] * 40, dtype=np.int64)
        return x, y

    def test_fit_rejects_single_class(self):
        x, y = self._synthetic()
        with self.assertRaises(ProcessingError):
            fit_random_forest(x, np.ones_like(y), feature_names=FEATURE_COLUMNS)

    def test_fit_rejects_below_minimum_per_class(self):
        x = np.random.default_rng(0).normal(size=(2 * (MIN_TRAIN_SAMPLES_PER_CLASS - 1),
                                                  len(FEATURE_COLUMNS)))
        y = np.array(
            [1] * (MIN_TRAIN_SAMPLES_PER_CLASS - 1)
            + [2] * (MIN_TRAIN_SAMPLES_PER_CLASS - 1)
        )
        with self.assertRaises(ProcessingError):
            fit_random_forest(x, y, feature_names=FEATURE_COLUMNS)

    def test_fit_rejects_non_finite_and_shape_mismatch(self):
        x, y = self._synthetic()
        broken = x.copy()
        broken[0, 0] = np.nan
        with self.assertRaises(ProcessingError):
            fit_random_forest(broken, y, feature_names=FEATURE_COLUMNS)
        with self.assertRaises(ProcessingError):
            fit_random_forest(x, y[:-1], feature_names=FEATURE_COLUMNS)
        with self.assertRaises(ProcessingError):
            fit_random_forest(x, y, feature_names=FEATURE_COLUMNS[:-1])

    def test_fit_is_reproducible_with_frozen_seed(self):
        x, y = self._synthetic()
        config = RandomForestConfig()
        first = fit_random_forest(x, y, feature_names=FEATURE_COLUMNS, config=config)
        second = fit_random_forest(x, y, feature_names=FEATURE_COLUMNS, config=config)
        codes_a, proba_a = predict_block(first, x, chunk=17)
        codes_b, proba_b = predict_block(second, x, chunk=4096)
        np.testing.assert_array_equal(codes_a, codes_b)
        np.testing.assert_allclose(proba_a, proba_b)
        self.assertTrue(np.all((proba_a >= 0.0) & (proba_a <= 1.0)))
        self.assertEqual(config.random_state, 20180331)

    def test_fit_is_not_permitted_below_two_classes(self):
        x, y = self._synthetic()
        with self.assertRaises(ProcessingError):
            fit_random_forest(
                x, np.full_like(y, 5), feature_names=FEATURE_COLUMNS
            )


class FeatureFrameTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.paths = build_fixture(self.root)
        self.addCleanup(self._tmp.cleanup)

    def test_builds_every_feature_on_the_frozen_grid(self):
        columns, grid, provenance, context = build_feature_frame(self.root)
        self.assertEqual(tuple(columns), FEATURE_COLUMNS)
        self.assertEqual(grid.crs, CRS)
        self.assertEqual(grid.shape, (HEIGHT, WIDTH))
        self.assertEqual(tuple(grid.transform), tuple(TRANSFORM))
        self.assertEqual(grid.aoi_pixels, AOI_PIXELS)
        for name in FEATURE_COLUMNS:
            self.assertEqual(columns[name].shape, (HEIGHT, WIDTH), name)
            self.assertTrue(
                np.isfinite(columns[name][context["in_aoi"] > 0]).all(), name
            )
        self.assertEqual(provenance["aoi_pixels"], AOI_PIXELS)
        self.assertEqual(len(provenance["input_sha256"]), 6)

    def test_missing_features_are_recorded_not_imputed(self):
        _, _, provenance, _ = build_feature_frame(self.root)
        recorded = {item["feature"] for item in provenance["missing_features"]}
        for item in MISSING_FEATURES:
            self.assertIn(item["feature"], recorded)
        self.assertIn("seasonal_water_occurrence", recorded)
        self.assertIn("wet_season_floodplain_expansion", recorded)
        for item in provenance["missing_features"]:
            self.assertTrue(item["reason"])
            self.assertTrue(item["evidence_needed"])

    def test_support_counts_are_not_predictors(self):
        _, _, provenance, _ = build_feature_frame(self.root)
        excluded = set(provenance["excluded_as_predictors"])
        self.assertTrue(
            {"optical_acquisitions", "radar_acquisitions"} <= excluded
        )
        self.assertFalse(set(FEATURE_COLUMNS) & excluded)

    def test_modified_input_is_refused(self):
        path = Path(self.paths["data/processed/PILOT-OBU-2018-DRY/S1_gamma0_composite_db.tif"])
        with rasterio.open(path, "r+") as ds:
            band = ds.read(1)
            band[0, 0] = band[0, 0] + 1.0
            ds.write(band, 1)
        with self.assertRaises(ProcessingError):
            build_feature_frame(self.root)

    def test_off_grid_input_is_refused(self):
        path = Path(
            self.paths["data/processed/PILOT-OBU-2018-DRY/S1_gamma0_composite_db.tif"]
        )
        data = rasterio.open(path).read()
        _write_raster(
            path,
            [data[0], data[1]],
            descriptions=RADAR_NAMES,
            dtype="float32",
            width=WIDTH - 1,
        )
        self._refresh_manifest_digest(path)
        with self.assertRaises(ProcessingError):
            build_feature_frame(self.root)

    def test_missing_input_is_refused(self):
        path = Path(self.paths[DEM_REL])
        path.unlink()
        with self.assertRaises(ProcessingError):
            build_feature_frame(self.root)

    def test_non_finite_value_inside_aoi_is_refused(self):
        path = Path(
            self.paths["data/processed/PILOT-OBU-2018-DRY/S2_features_composite_20m.tif"]
        )
        with rasterio.open(path, "r+") as ds:
            band = ds.read(1)
            band[5, 5] = np.nan
            ds.write(band, 1)
        self._refresh_manifest_digest(path)
        with self.assertRaises(ProcessingError):
            build_feature_frame(self.root)

    def _refresh_manifest_digest(self, path: Path) -> None:
        from hashlib import sha256

        manifest_path = (
            self.root / "docs" / "datasets" / "task22_PILOT-OBU-2018-DRY_stack.json"
        )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        rel = path.relative_to(self.root).as_posix()
        for record in manifest["outputs"]:
            if record["path"] == rel:
                record["sha256"] = sha256(path.read_bytes()).hexdigest()
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


class RunnerRefusalTests(unittest.TestCase):
    """The observed state of PILOT-OBU-2018-DRY: the fit must be refused."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        build_fixture(self.root)
        self.addCleanup(self._tmp.cleanup)

    def _run(self):
        return run_pilot_classification(
            self.root,
            reference_samples_path=self.root / "data" / "reference" / "absent.csv",
            ledger_path=self.root / "data" / "aggregate_ledger.json",
            lock_path=self.root / "data" / "single_job.lock",
        )

    def test_refusal_produces_no_classification_output(self):
        manifest = self._run()
        self.assertFalse(manifest["classification"]["fit_permitted"])
        outdir = self.root / "data" / "processed" / CELL_ID / "classification"
        for name in (
            "pilot_ecosystem_class_20m.tif",
            "pilot_class_probability_20m.tif",
            "pilot_class_area_statistics.csv",
            "pilot_validation_accuracy.json",
        ):
            self.assertFalse((outdir / name).exists(), name)
        self.assertIn(
            "pilot_ecosystem_class_20m.tif",
            manifest["classification"]["withheld"],
        )
        self.assertTrue(manifest["classification"]["refusal_reasons"])

    def test_decision_is_persisted_before_any_fit(self):
        manifest = self._run()
        outdir = self.root / "data" / "processed" / CELL_ID / "classification"
        decision_path = outdir / "pilot_classification_decision.json"
        self.assertTrue(decision_path.is_file())
        payload = json.loads(decision_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["stage"], "pre_fit_decision")
        self.assertFalse(payload["decision"]["fit_permitted"])
        self.assertEqual(
            payload["legend"]["classes"]["4"]["name"],
            LEGEND[EcosystemClass.FRESHWATER_MARSH].name,
        )
        self.assertEqual(manifest["decision_record"]["path"], decision_path.as_posix())

    def test_observed_layer_and_area_statistics_are_consistent(self):
        manifest = self._run()
        outdir = self.root / "data" / "processed" / CELL_ID / "classification"
        state_path = outdir / "observed_dry_surface_state_20m.tif"
        with rasterio.open(state_path) as ds:
            self.assertEqual(ds.count, 1)
            self.assertEqual(ds.crs.to_string(), CRS)
            self.assertEqual(tuple(ds.transform), tuple(TRANSFORM))
            self.assertEqual(ds.nodata, CLASS_NODATA)
            data = ds.read(1)
        codes = set(int(code) for code in np.unique(data))
        self.assertTrue(codes <= {0, 1, 2, CLASS_NODATA}, codes)
        self.assertEqual(int(data.size), WIDTH * HEIGHT)
        self.assertEqual(
            int((data != CLASS_NODATA).sum()), AOI_PIXELS
        )
        counts = manifest["observed_surface_state"]["counts"]
        self.assertEqual(
            sum(int(value) for value in counts.values()), WIDTH * HEIGHT
        )
        rows = manifest["observed_surface_state"]["area_rows"]
        total_pixels = sum(int(row["pixels"]) for row in rows)
        self.assertEqual(total_pixels, WIDTH * HEIGHT)
        for row in rows:
            self.assertEqual(
                row["area_m2"], row["pixels"] * PIXEL_AREA_M2
            )

    def test_feature_stack_matches_grid_and_columns(self):
        self._run()
        stack_path = (
            self.root / "data" / "processed" / CELL_ID / "classification"
            / "pilot_feature_stack_20m.tif"
        )
        with rasterio.open(stack_path) as ds:
            self.assertEqual(ds.count, len(FEATURE_COLUMNS))
            self.assertEqual(ds.crs.to_string(), CRS)
            self.assertEqual(tuple(ds.transform), tuple(TRANSFORM))
            self.assertEqual((ds.height, ds.width), (HEIGHT, WIDTH))
            self.assertEqual(ds.descriptions, FEATURE_COLUMNS)
            self.assertTrue(np.isnan(ds.nodata))
            for band in range(1, ds.count + 1):
                values = ds.read(band)
                self.assertTrue(np.isfinite(values).all(), band)

    def test_manifest_records_grid_limitations_and_no_openEO(self):
        manifest = self._run()
        self.assertEqual(manifest["grid"]["width"], WIDTH)
        self.assertEqual(manifest["grid"]["height"], HEIGHT)
        self.assertEqual(manifest["grid"]["aoi_pixels"], AOI_PIXELS)
        self.assertEqual(manifest["pixel_area_m2"], PIXEL_AREA_M2)
        joined = " ".join(manifest["limitations"]).lower()
        self.assertIn("dry-season", joined)
        self.assertIn("openEO", " ".join(manifest["limitations"]))
        record = self.root / "docs" / "datasets" / f"task24_{CELL_ID}_classification.json"
        self.assertTrue(record.is_file())
        payload = json.loads(record.read_text(encoding="utf-8"))
        self.assertEqual(payload["cell_id"], CELL_ID)
        self.assertFalse(payload["classification"]["fit_permitted"])

    def test_rerun_is_reproducible_and_ledger_neutral(self):
        from pilot.acquisition.resources import directory_bytes

        first = self._run()
        stack = next(
            item for item in first["outputs"]
            if item["path"].endswith("pilot_feature_stack_20m.tif")
        )
        first_digest = stack["sha256"]
        second = self._run()
        stack_second = next(
            item for item in second["outputs"]
            if item["path"].endswith("pilot_feature_stack_20m.tif")
        )
        self.assertEqual(first_digest, stack_second["sha256"])

        outdir = self.root / "data" / "processed" / CELL_ID / "classification"
        state = outdir / "observed_dry_surface_state_20m.tif"
        self.assertEqual(
            next(
                item["sha256"] for item in second["outputs"]
                if item["path"].endswith("observed_dry_surface_state_20m.tif")
            ),
            __import__("hashlib").sha256(state.read_bytes()).hexdigest(),
        )
        ledger = json.loads(
            (self.root / "data" / "aggregate_ledger.json").read_text(encoding="utf-8")
        )
        self.assertEqual(ledger["used_bytes"], directory_bytes(outdir))

    def test_no_map_is_produced_without_a_classification(self):
        manifest = self._run()
        self.assertNotIn("map", manifest["classification"])
        figures = self.root / "outputs" / "figures"
        self.assertFalse(
            list(figures.glob("task24_*")) if figures.exists() else []
        )


class RunnerFitTests(unittest.TestCase):
    """The permitted branch: samples present and window support granted."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        build_fixture(self.root)
        self.addCleanup(self._tmp.cleanup)
        samples_path = self.root / "data" / "reference" / "reference_samples.csv"
        samples_path.parent.mkdir(parents=True, exist_ok=True)
        rows = [
            make_row(f"s{i}", row, col, ecosystem_class=1 if i % 2 else 2)
            for i, (row, col) in enumerate(
                (r, c)
                for r in range(0, HEIGHT, 10)
                for c in range(0, WIDTH - OUTSIDE_COLUMNS, 10)
            )
        ]
        import csv

        with samples_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        self.samples_path = samples_path

    def _run(self):
        with mock.patch.object(
            pilot_adequacy_module(), "DRY_WINDOW_PIXEL_LEVEL_SUPPORTED",
            frozenset(EcosystemClass),
        ):
            return run_pilot_classification(
                self.root,
                reference_samples_path=self.samples_path,
                ledger_path=self.root / "data" / "aggregate_ledger.json",
                lock_path=self.root / "data" / "single_job.lock",
            )

    def test_fit_produces_classified_raster_probability_and_accuracy(self):
        manifest = self._run()
        self.assertTrue(manifest["classification"]["fit_permitted"])
        outdir = self.root / "data" / "processed" / CELL_ID / "classification"
        class_path = outdir / "pilot_ecosystem_class_20m.tif"
        probability_path = outdir / "pilot_class_probability_20m.tif"
        self.assertTrue(class_path.is_file())
        self.assertTrue(probability_path.is_file())
        with rasterio.open(class_path) as ds:
            self.assertEqual(ds.crs.to_string(), CRS)
            self.assertEqual(tuple(ds.transform), tuple(TRANSFORM))
            self.assertEqual(ds.nodata, CLASS_NODATA)
            codes = ds.read(1)
        inside = codes[codes != CLASS_NODATA]
        self.assertTrue(
            set(int(c) for c in np.unique(inside)) <= {1, 2},
            np.unique(inside),
        )
        with rasterio.open(probability_path) as ds:
            probabilities = ds.read(1)
        finite = probabilities[np.isfinite(probabilities)]
        self.assertTrue((finite >= 0.0).all() and (finite <= 1.0).all())

    def test_accuracy_report_and_class_statistics_written(self):
        manifest = self._run()
        outdir = self.root / "data" / "processed" / CELL_ID / "classification"
        accuracy = json.loads(
            (outdir / "pilot_validation_accuracy.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(accuracy["confusion_matrix"]), len(CLASS_ORDER))
        self.assertEqual(
            len(accuracy["confusion_matrix"][0]), len(CLASS_ORDER)
        )
        self.assertGreater(accuracy["n_validated"], 0)
        self.assertIsNotNone(accuracy["overall_accuracy"])
        self.assertIn("block hold-out", accuracy["validation_design"])
        self.assertIn("no random pixel split", accuracy["validation_design"])
        self.assertTrue(accuracy["split"]["n_train"] > 0)
        self.assertTrue(accuracy["split"]["n_validation"] > 0)
        self.assertTrue(accuracy["split"]["n_buffer"] > 0)

        stats = manifest["classification"]["outputs"]["class_area_statistics"]
        self.assertTrue(Path(stats["path"]).is_file())
        self.assertEqual(
            stats["sha256"],
            __import__("hashlib").sha256(Path(stats["path"]).read_bytes()).hexdigest(),
        )
        self.assertTrue(manifest["classification"]["outputs"]["probability_raster"])

    def test_map_record_is_present_and_flagged_honestly(self):
        manifest = self._run()
        map_record = manifest["classification"].get("map")
        self.assertIsNotNone(map_record)
        self.assertIn("rendered", map_record)
        if map_record["rendered"]:
            self.assertTrue(Path(map_record["png"]["path"]).is_file())
            self.assertTrue(Path(map_record["pdf"]["path"]).is_file())
        else:
            self.assertIn("matplotlib", map_record["reason"])


class MapTests(unittest.TestCase):
    try:
        import matplotlib  # noqa: F401

        HAVE_MATPLOTLIB = True
    except ImportError:
        HAVE_MATPLOTLIB = False

    def setUp(self):
        if not self.HAVE_MATPLOTLIB:
            self.skipTest("matplotlib is not installed in this interpreter")
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def _class_raster(self, codes: np.ndarray) -> Path:
        path = self.root / "class.tif"
        _write_raster(
            path, [codes.astype(np.uint8)],
            descriptions=("ecosystem_class",), dtype="uint8",
            nodata=CLASS_NODATA,
            width=codes.shape[1], height=codes.shape[0],
        )
        return path

    def test_renders_png_and_pdf_with_all_six_classes(self):
        from pilot.classification.maps import write_classification_map

        codes = np.full((60, 60), CLASS_NODATA, dtype=np.uint8)
        for index, code in enumerate(range(1, 7)):
            codes[index * 10:index * 10 + 8, :] = code
        records = write_classification_map(
            class_path=self._class_raster(codes),
            output_png=self.root / "map.png",
            output_pdf=self.root / "map.pdf",
            aoi_bounds_wgs84=[8.284757, 6.034714, 8.375235, 6.125283],
        )
        self.assertTrue(Path(records["png"]["path"]).is_file())
        self.assertTrue(Path(records["pdf"]["path"]).is_file())
        self.assertEqual(len(records["legend"]), 6)

    def test_refuses_raster_without_legend_class(self):
        from pilot.classification.maps import write_classification_map

        codes = np.full((60, 60), CLASS_NODATA, dtype=np.uint8)
        with self.assertRaises(ProcessingError):
            write_classification_map(
                class_path=self._class_raster(codes),
                output_png=self.root / "map.png",
            )

    def test_refuses_unknown_class_code(self):
        from pilot.classification.maps import write_classification_map

        codes = np.full((60, 60), 9, dtype=np.uint8)
        with self.assertRaises(ProcessingError):
            write_classification_map(
                class_path=self._class_raster(codes),
                output_png=self.root / "map.png",
            )

    def test_refuses_multiband_input(self):
        from pilot.classification.maps import write_classification_map

        path = self.root / "two_band.tif"
        _write_raster(
            path,
            [np.ones((60, 60), dtype=np.uint8), np.ones((60, 60), dtype=np.uint8)],
            descriptions=("a", "b"),
            dtype="uint8",
            width=60,
            height=60,
        )
        with self.assertRaises(ProcessingError):
            write_classification_map(class_path=path, output_png=self.root / "m.png")


if __name__ == "__main__":
    unittest.main()
