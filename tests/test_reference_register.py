"""Offline tests for the Task 25 reference-sample collection workflow.

Nothing here creates a real reference row: fixtures are built inside the
test module (as the frozen schema requires) and the template file written by
``write_register_template`` must contain a header and nothing else. The
tests prove that

* the register schema extends ``reference_samples_v1`` additively;
* validation rejects incomplete, inconsistent or non-independent rows and
  passes complete ones;
* partitioning uses only the frozen contiguous-block split with a buffer;
* the summary reports measured counts against the frozen minimums and never
  claims readiness from an empty register;
* the evidence catalogue states licensing and temporal limits for every
  allowed source, and the permanence/type guidance keeps the two apart.
"""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from pilot.classification.reference_register import (
    EVIDENCE_SOURCE_CATALOGUE,
    PARTITIONS,
    PERMANENCE_VS_TYPE_GUIDANCE,
    REGISTER_FIELDS,
    REFERENCE_REGISTER_SCHEMA,
    RegisterError,
    collection_workflow_document,
    partition_register,
    partitionable_samples,
    register_summary,
    validate_register_rows,
    write_register_template,
    write_workflow_document,
)
from pilot.classification.samples import (
    ALLOWED_EVIDENCE_SOURCES,
    REFERENCE_SAMPLE_SCHEMA,
    SAMPLING_REQUIREMENTS,
)

CELL = "PILOT-OBU-2018-WET"


def make_row(
    index: int,
    *,
    row: int,
    col: int,
    ecosystem_class: int = 1,
    decision: str = "include",
    reason: str = "",
    evidence_date: str = "2018-09-15",
    interpretation_date: str = "2026-01-05",
    confidence: str = "medium",
    uncertainty: str = "low",
    interpreter: str = "hydrologist A",
    evidence_reference: str = "VHR capture 2018-09-15 id XYZ",
    partition: str = "unassigned",
) -> dict:
    return {
        "sample_id": f"S{index:05d}",
        "cell_id": CELL,
        "row": row,
        "col": col,
        "x": 800000.0 + col * 20,
        "y": 780000.0 - row * 20,
        "ecosystem_class": ecosystem_class,
        "water_permanence": 4,
        "evidence_source": "higher_resolution_imagery_interpretation",
        "evidence_date": evidence_date,
        "evidence_reference": evidence_reference,
        "interpreter": interpreter,
        "interpretation_date_utc": interpretation_date,
        "confidence": confidence,
        "uncertainty": uncertainty,
        "inclusion_decision": decision,
        "inclusion_reason": reason,
        "partition": partition,
        "notes": "",
    }


def grid_rows(*, classes=(1, 2), blocks_rows: int = 4, blocks_cols: int = 5,
              per_block: int = 4) -> list[dict]:
    """Samples on a block grid, both classes present in every block."""
    rows: list[dict] = []
    index = 0
    for block_r in range(blocks_rows):
        for block_c in range(blocks_cols):
            for k in range(per_block):
                rows.append(
                    make_row(
                        index,
                        row=block_r * 20 + (k % 4) * 4 + 1,
                        col=block_c * 20 + (k // 4) * 4 + 1 + k,
                        ecosystem_class=classes[index % len(classes)],
                    )
                )
                index += 1
    return rows


class SchemaTests(unittest.TestCase):
    def test_schema_extends_the_frozen_one_additively(self) -> None:
        self.assertEqual(REFERENCE_REGISTER_SCHEMA["schema_version"],
                         "reference_register_v1")
        self.assertEqual(REFERENCE_REGISTER_SCHEMA["extends"],
                         REFERENCE_SAMPLE_SCHEMA["schema_version"])
        base_fields = set(REFERENCE_SAMPLE_SCHEMA["fields"])  # type: ignore[arg-type]
        register_fields = set(REFERENCE_REGISTER_SCHEMA["fields"])  # type: ignore[arg-type]
        self.assertTrue(base_fields <= register_fields)
        added = register_fields - base_fields
        self.assertEqual(
            added,
            {"evidence_date", "uncertainty", "inclusion_decision",
             "inclusion_reason", "partition"},
        )

    def test_register_fields_cover_every_schema_field(self) -> None:
        schema_fields = set(REFERENCE_REGISTER_SCHEMA["fields"])  # type: ignore[arg-type]
        self.assertEqual(set(REGISTER_FIELDS), schema_fields)

    def test_catalogue_covers_every_allowed_source(self) -> None:
        self.assertEqual(set(EVIDENCE_SOURCE_CATALOGUE),
                         set(ALLOWED_EVIDENCE_SOURCES))
        for name, entry in EVIDENCE_SOURCE_CATALOGUE.items():
            for key in ("what_counts", "licensing", "temporal_limitations",
                        "supports"):
                self.assertIn(key, entry, name)
                self.assertTrue(str(entry[key]).strip(), f"{name}.{key}")

    def test_permanence_guidance_keeps_attribute_and_type_apart(self) -> None:
        statement = str(PERMANENCE_VS_TYPE_GUIDANCE["statement"])
        self.assertIn("permanent", statement)
        self.assertIn("seasonal", statement)
        self.assertIn("intermittent", statement)
        self.assertIn("ecosystem_class", statement)
        self.assertIn("2 distinct seasons",
                      str(PERMANENCE_VS_TYPE_GUIDANCE["permanence_rules"]))
        self.assertIn("Persistence alone never establishes",
                      str(PERMANENCE_VS_TYPE_GUIDANCE["type_rules"]))


class ValidationTests(unittest.TestCase):
    def test_complete_rows_pass_and_are_normalised(self) -> None:
        rows = [make_row(0, row=10, col=10)]
        validated = validate_register_rows(rows, cell_id=CELL)
        self.assertEqual(len(validated), 1)
        self.assertEqual(validated[0]["partition"], "unassigned")
        self.assertEqual(validated[0]["cell_id"], CELL)
        self.assertEqual(validated[0]["sample_id"], "S00000")

    def test_missing_evidence_date_is_rejected(self) -> None:
        row = make_row(0, row=10, col=10, evidence_date="")
        with self.assertRaises(RegisterError) as ctx:
            validate_register_rows([row], cell_id=CELL)
        self.assertIn("missing evidence_date", str(ctx.exception))

    def test_evidence_after_interpretation_is_rejected(self) -> None:
        row = make_row(0, row=10, col=10,
                       evidence_date="2026-02-01",
                       interpretation_date="2026-01-05")
        with self.assertRaises(RegisterError) as ctx:
            validate_register_rows([row], cell_id=CELL)
        self.assertIn("after interpretation_date_utc", str(ctx.exception))

    def test_bad_confidence_or_uncertainty_is_rejected(self) -> None:
        row = make_row(0, row=10, col=10, confidence="certain")
        with self.assertRaises(RegisterError):
            validate_register_rows([row], cell_id=CELL)
        row = make_row(1, row=11, col=11, uncertainty="guessing")
        with self.assertRaises(RegisterError):
            validate_register_rows([row], cell_id=CELL)

    def test_excluded_row_must_state_a_reason(self) -> None:
        row = make_row(0, row=10, col=10, decision="exclude", reason="")
        with self.assertRaises(RegisterError) as ctx:
            validate_register_rows([row], cell_id=CELL)
        self.assertIn("inclusion_reason", str(ctx.exception))

    def test_withheld_class_may_not_be_included(self) -> None:
        row = make_row(0, row=10, col=10, ecosystem_class=0,
                       decision="include")
        with self.assertRaises(RegisterError) as ctx:
            validate_register_rows([row], cell_id=CELL)
        self.assertIn("withheld class", str(ctx.exception))

    def test_model_interpreter_is_rejected(self) -> None:
        row = make_row(0, row=10, col=10,
                       interpreter="random forest prediction")
        with self.assertRaises(RegisterError) as ctx:
            validate_register_rows([row], cell_id=CELL)
        self.assertIn("interpreter", str(ctx.exception))

    def test_workflow_output_as_evidence_is_rejected(self) -> None:
        row = make_row(0, row=10, col=10,
                       evidence_reference="output raster of this workflow")
        with self.assertRaises(RegisterError) as ctx:
            validate_register_rows([row], cell_id=CELL)
        self.assertIn("evidence_reference", str(ctx.exception))

    def test_published_layer_title_with_classification_is_allowed(self) -> None:
        row = make_row(
            0, row=10, col=10,
            evidence_reference="Global surface water classification layer "
                               "(Pekel et al., 2016)",
        )
        validated = validate_register_rows([row], cell_id=CELL)
        self.assertEqual(len(validated), 1)

    def test_base_schema_violations_still_apply(self) -> None:
        rows = [make_row(0, row=10, col=10), make_row(1, row=10, col=10)]
        with self.assertRaises(RegisterError) as ctx:
            validate_register_rows(rows, cell_id=CELL)
        self.assertIn("already used", str(ctx.exception))

    def test_wrong_cell_id_is_rejected(self) -> None:
        row = make_row(0, row=10, col=10)
        row["cell_id"] = "PILOT-ELSEWHERE"
        with self.assertRaises(RegisterError):
            validate_register_rows([row], cell_id=CELL)


class PartitionTests(unittest.TestCase):
    def test_partition_uses_contiguous_blocks_with_buffer(self) -> None:
        rows = grid_rows()
        partitioned, assignment = partition_register(rows, cell_id=CELL)
        self.assertEqual(len(assignment), len(rows))
        labels = set(assignment.values())
        self.assertTrue(labels <= {"train", "validation", "buffer"})
        self.assertIn("validation", labels)
        self.assertIn("train", labels)
        self.assertIn("buffer", labels)
        by_id = {r["sample_id"]: r for r in partitioned}
        for sample_id, label in assignment.items():
            self.assertEqual(by_id[sample_id]["partition"], label)

    def test_partition_is_deterministic_for_a_seed(self) -> None:
        # A 6x6 block grid so any contiguous hold-out + buffer leaves training
        # blocks on every seed (the frozen splitter refuses impossible splits).
        _, first = partition_register(grid_rows(blocks_rows=6, blocks_cols=6),
                                      cell_id=CELL, seed=7)
        _, second = partition_register(grid_rows(blocks_rows=6, blocks_cols=6),
                                       cell_id=CELL, seed=7)
        self.assertEqual(first, second)
        _, other = partition_register(grid_rows(blocks_rows=6, blocks_cols=6),
                                      cell_id=CELL, seed=11)
        self.assertEqual(set(first), set(other))

    def test_excluded_rows_are_marked_and_never_partitioned(self) -> None:
        rows = grid_rows()
        rows[0]["inclusion_decision"] = "exclude"
        rows[0]["inclusion_reason"] = "cloud over sample"
        partitioned, assignment = partition_register(rows, cell_id=CELL)
        excluded = next(r for r in partitioned if r["sample_id"] == rows[0]["sample_id"])
        self.assertEqual(excluded["partition"], "excluded")
        self.assertNotIn(rows[0]["sample_id"], assignment)

    def test_single_block_cannot_be_partitioned(self) -> None:
        rows = [make_row(i, row=5 + i, col=5) for i in range(10)]
        with self.assertRaises(ValueError):
            partition_register(rows, cell_id=CELL)

    def test_no_included_rows_is_a_register_error(self) -> None:
        rows = [make_row(0, row=10, col=10, decision="exclude", reason="bad")]
        with self.assertRaises(RegisterError):
            partition_register(rows, cell_id=CELL)

    def test_partitionable_samples_only_takes_included_usable_rows(self) -> None:
        rows = [
            make_row(0, row=10, col=10, decision="include"),
            make_row(1, row=11, col=11, decision="exclude", reason="bad"),
            make_row(2, row=12, col=12, ecosystem_class=0, decision="exclude",
                    reason="withheld"),
        ]
        samples = partitionable_samples(rows, cell_id=CELL)
        self.assertEqual([s.sample_id for s in samples], ["S00000"])


class SummaryTests(unittest.TestCase):
    def test_empty_register_is_never_ready(self) -> None:
        summary = register_summary([])
        self.assertEqual(summary["rows_total"], 0)
        self.assertEqual(summary["classes_meeting_minimums"], [])
        self.assertFalse(summary["ready_for_fit"])
        self.assertEqual(summary["minimums"], {})

    def test_counts_and_minimums_are_measured(self) -> None:
        rows = grid_rows(classes=(1, 2), blocks_rows=6, blocks_cols=8,
                         per_block=4)
        # Exclude enough rows that the minimums are not met.
        for row in rows[:20]:
            row["inclusion_decision"] = "exclude"
            row["inclusion_reason"] = "uncertain evidence"
        summary = register_summary(rows)
        self.assertEqual(summary["rows_total"], len(rows))
        self.assertEqual(summary["decisions"]["exclude"], 20)
        self.assertEqual(summary["decisions"]["include"], len(rows) - 20)
        self.assertFalse(summary["ready_for_fit"])
        self.assertEqual(summary["classes_meeting_minimums"], [])

    def test_minimums_met_for_two_classes_reports_ready(self) -> None:
        minimum_train = int(SAMPLING_REQUIREMENTS["min_train_per_claimed_class"])
        minimum_validation = int(
            SAMPLING_REQUIREMENTS["min_validation_per_claimed_class"]
        )
        rows: list[dict] = []
        index = 0
        # Two classes, each with >= train and validation counts, spread over
        # enough blocks that a contiguous split keeps both classes on both
        # sides (every block carries both classes).
        per_split_train = minimum_train
        per_split_val = minimum_validation
        for block_r in range(6):
            for block_c in range(6):
                for k in range(per_split_train + per_split_val):
                    rows.append(
                        make_row(
                            index,
                            row=block_r * 20 + (k % 10) + 1,
                            col=block_c * 20 + (k // 10) + 1,
                            ecosystem_class=1 + (index % 2),
                        )
                    )
                    index += 1
        partitioned, _ = partition_register(rows, cell_id=CELL)
        summary = register_summary(partitioned)
        self.assertTrue(summary["ready_for_fit"])
        self.assertEqual(summary["classes_meeting_minimums"], [1, 2])
        for entry in summary["minimums"].values():
            self.assertGreaterEqual(entry["train"], minimum_train)
            self.assertGreaterEqual(entry["validation"], minimum_validation)


class TemplateTests(unittest.TestCase):
    def test_template_is_header_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = write_register_template(Path(tmp) / "template.csv")
            with path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.reader(handle))
        self.assertEqual(rows, [list(REGISTER_FIELDS)])

    def test_workflow_document_states_the_collection_rules(self) -> None:
        text = collection_workflow_document()
        self.assertIn("reference_register_v1", text)
        self.assertIn("evidence_date", text)
        self.assertIn("spatially balanced", text)
        self.assertIn("inclusion_decision", text)
        self.assertIn("licensing", text)
        self.assertIn("2 distinct seasons", text)
        self.assertIn(str(SAMPLING_REQUIREMENTS["min_train_per_claimed_class"]),
                      text)

    def test_workflow_document_writes_lf_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = write_workflow_document(Path(tmp) / "workflow.md")
            raw = path.read_bytes()
        self.assertNotIn(b"\r\n", raw)
        self.assertTrue(raw.startswith(b"# Reference-sample collection"))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
