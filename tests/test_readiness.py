"""Offline tests for the Task 25 classification readiness assessment.

The assessment is pure: no model is fitted, no raster is produced, and no
observation is invented. The tests prove that

* the default state matches the repository's evidence (dry complete, wet
  0/11, zero reference rows) and never permits a fit;
* each class carries its frozen legend support text plus a 20 m reliability
  statement grounded in the legend;
* a complete wet window and a sufficient reference register are each
  necessary but not sufficient on their own;
* the JSON record round-trips and the Markdown report states the gaps.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from pilot.classification.readiness import (
    LOWEST_WET_S2_CLOUD_PERCENT,
    READINESS_JSON_PATH,
    RELIABILITY_20M,
    WET_PRODUCTS_REQUIRED,
    assess_readiness,
    readiness_markdown,
    write_readiness_json,
    write_readiness_markdown,
)
from pilot.classification.legend import CLASS_ORDER, LEGEND


def _row(index: int, row: int, col: int, cls: int, *, partition: str,
         decision: str = "include") -> dict:
    return {
        "sample_id": f"S{index:05d}",
        "cell_id": "PILOT-OBU-2018-WET",
        "row": row,
        "col": col,
        "x": 800000.0 + col * 20,
        "y": 780000.0 - row * 20,
        "ecosystem_class": cls,
        "water_permanence": 4,
        "evidence_source": "field_record",
        "evidence_date": "2018-09-15",
        "evidence_reference": f"survey point {index}",
        "interpreter": "hydrologist A",
        "interpretation_date_utc": "2026-01-05",
        "confidence": "medium",
        "uncertainty": "low",
        "inclusion_decision": decision,
        "inclusion_reason": "",
        "partition": partition,
        "notes": "",
    }


def _register_for(classes=(1, 2), *, train_per_class: int, val_per_class: int,
                  block: int = 0) -> list[dict]:
    """A register that already satisfies the frozen minimums for ``classes``."""
    rows: list[dict] = []
    index = 0
    for cls in classes:
        for split, count in (("train", train_per_class),
                             ("validation", val_per_class)):
            for k in range(count):
                rows.append(
                    _row(
                        index,
                        row=block * 40 + (k // 10) + 1 + (100 if split == "validation" else 0),
                        col=block * 40 + (k % 10) + 1 + cls,
                        cls=cls,
                        partition=split,
                    )
                )
                index += 1
    return rows


class DefaultStateTests(unittest.TestCase):
    def test_default_report_matches_the_repository_evidence(self) -> None:
        report = assess_readiness()
        self.assertFalse(report.fit_permitted)
        self.assertTrue(report.more_seasonal_observations_needed)
        wet = report.observations["wet_window"]
        self.assertEqual(wet["products_required"], WET_PRODUCTS_REQUIRED)
        self.assertEqual(wet["products_verified"], 0)
        self.assertEqual(wet["status"], "missing")
        dry = report.observations["dry_window"]
        self.assertEqual(dry["status"], "complete")
        self.assertEqual(dry["pixel_level_supported_classes"], [])
        self.assertEqual(report.reference["status"], "none")
        self.assertEqual(report.reference["rows_total"], 0)

    def test_every_class_is_reported_and_none_is_claimable(self) -> None:
        report = assess_readiness()
        self.assertEqual([cls.code for cls in report.classes],
                         [int(c) for c in CLASS_ORDER])
        for cls in report.classes:
            self.assertFalse(cls.claimable)
            self.assertEqual(cls.wet_observations, "missing")
            self.assertEqual(cls.reference_status, "none")
            self.assertEqual(cls.reference_rows, 0)
            self.assertTrue(cls.gaps)
            self.assertEqual(cls.name, LEGEND[cls.code].name)
            self.assertEqual(cls.dry_window_support,
                             LEGEND[cls.code].dry_window_support)
            self.assertEqual(cls.wet_evidence_provides,
                             LEGEND[cls.code].temporal_observations)

    def test_reliability_statements_are_grounded_in_the_legend(self) -> None:
        self.assertEqual(set(RELIABILITY_20M),
                         set(int(c) for c in CLASS_ORDER))
        for code, statement in RELIABILITY_20M.items():
            self.assertIn("legend:", statement)
            self.assertIn("(legend:", statement)

    def test_observation_gaps_state_both_the_missing_wet_window_and_cloud(
        self,
    ) -> None:
        report = assess_readiness()
        text = " ".join(report.observation_gaps)
        self.assertIn("0 of 11", text)
        self.assertIn("INSUFFICIENT", text)
        self.assertIn(str(LOWEST_WET_S2_CLOUD_PERCENT), text)
        self.assertIn("40 %", text)
        self.assertTrue(report.more_seasonal_observations_needed)

    def test_scientific_gaps_cover_reference_origin_canopy_and_permanence(
        self,
    ) -> None:
        report = assess_readiness()
        text = " ".join(report.scientific_gaps)
        self.assertIn("reference", text)
        self.assertIn("origin split", text)
        self.assertIn("C-band", text)
        self.assertIn("persistence alone never establishes type", text)


class PartialStateTests(unittest.TestCase):
    def test_partial_wet_window_is_partial_not_available(self) -> None:
        report = assess_readiness(wet_products_verified=4)
        self.assertEqual(report.observations["wet_window"]["status"], "partial")
        self.assertTrue(report.more_seasonal_observations_needed)
        self.assertFalse(report.fit_permitted)

    def test_impossible_counts_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            assess_readiness(wet_products_verified=12)
        with self.assertRaises(ValueError):
            assess_readiness(wet_products_verified=-1)

    def test_complete_wet_window_alone_still_refuses_the_fit(self) -> None:
        report = assess_readiness(wet_products_verified=WET_PRODUCTS_REQUIRED)
        self.assertFalse(report.more_seasonal_observations_needed)
        self.assertEqual(report.observations["wet_window"]["status"], "available")
        self.assertFalse(report.fit_permitted)
        for cls in report.classes:
            self.assertEqual(cls.wet_observations, "available")
            self.assertFalse(cls.claimable)
            self.assertTrue(
                any("reference" in gap for gap in cls.gaps)
            )


class ReferenceStateTests(unittest.TestCase):
    def test_sufficient_reference_alone_still_refuses_the_fit(self) -> None:
        rows = _register_for(train_per_class=35, val_per_class=20)
        report = assess_readiness(reference_rows=rows)
        self.assertFalse(report.fit_permitted)
        self.assertTrue(report.more_seasonal_observations_needed)
        self.assertEqual(report.reference["status"], "minimums_met")
        self.assertEqual(report.reference["classes_meeting_minimums"], [1, 2])
        for cls in report.classes:
            if cls.code in (1, 2):
                self.assertEqual(cls.reference_status, "minimums_met")
                self.assertFalse(cls.claimable)  # wet window still missing
            else:
                self.assertEqual(cls.reference_status, "none")

    def test_below_minimum_reference_is_reported_per_class(self) -> None:
        rows = _register_for(classes=(1,), train_per_class=5, val_per_class=3)
        report = assess_readiness(reference_rows=rows,
                                  wet_products_verified=WET_PRODUCTS_REQUIRED)
        self.assertFalse(report.fit_permitted)
        self.assertEqual(report.reference["status"], "below_minimums")
        cls1 = next(c for c in report.classes if c.code == 1)
        self.assertEqual(cls1.reference_status, "below_minimums")
        self.assertFalse(cls1.claimable)

    def test_complete_state_permits_the_fit_only_with_two_claimable_classes(
        self,
    ) -> None:
        rows = _register_for(classes=(1, 2), train_per_class=35,
                             val_per_class=20)
        report = assess_readiness(reference_rows=rows,
                                  wet_products_verified=WET_PRODUCTS_REQUIRED)
        self.assertTrue(report.fit_permitted)
        claimable = [c.code for c in report.classes if c.claimable]
        self.assertEqual(claimable, [1, 2])


class OutputTests(unittest.TestCase):
    def test_json_record_round_trips(self) -> None:
        report = assess_readiness()
        with tempfile.TemporaryDirectory() as tmp:
            path = write_readiness_json(report, Path(tmp) / "readiness.json")
            payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema_version"], "classification_readiness_v1")
        self.assertFalse(payload["fit_permitted"])
        self.assertEqual(len(payload["classes"]), 6)
        self.assertIn("dry_window_limitation", payload)
        self.assertEqual(payload["min_distinct_seasons_for_permanence"], 2)
        self.assertTrue(payload["scientific_gaps"])

    def test_markdown_states_the_decision_and_the_gaps(self) -> None:
        report = assess_readiness()
        text = readiness_markdown(report)
        self.assertIn("Fit permitted: `false`", text)
        self.assertIn("no classifier was fitted", text)
        self.assertIn("Per-class readiness", text)
        self.assertIn("Reference minimums", text)
        self.assertIn("Scientific gaps", text)
        self.assertIn("12/12", text)

    def test_markdown_writer_produces_the_default_record(self) -> None:
        report = assess_readiness()
        with tempfile.TemporaryDirectory() as tmp:
            path = write_readiness_markdown(report, Path(tmp) / "readiness.md")
            raw = path.read_bytes()
        self.assertNotIn(b"\r\n", raw)
        self.assertTrue(raw.startswith(b"# Task 25"))

    def test_default_json_path_is_the_committed_record(self) -> None:
        self.assertEqual(
            READINESS_JSON_PATH.as_posix(),
            "docs/datasets/task25_PILOT-OBU-2018-WET_classification_readiness.json",
        )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
