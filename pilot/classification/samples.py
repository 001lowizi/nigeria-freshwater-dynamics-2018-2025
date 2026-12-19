"""Reference-sample schema, requirements and split rules (Task 24).

No reference labels exist in this repository for the six-class legend (see
``docs/datasets/validation_reference_assessment.md``): every labelled asset
found is either an approved *comparison* layer (never reference), an
external point set whose licence/quality is unresolved, or absent. This
module therefore defines the **reproducible schema and requirements** a
future reference set must satisfy before any supervised fit is attempted,
together with validators and a spatially separated partitioner.

Hard rules encoded here (also stated in the classification methodology):

* a label may never come from a model prediction, a classifier output, the
  engineering water class or any product of this workflow - the evidence
  source must be independent of the map being validated;
* samples are split by **contiguous spatial blocks** with a buffer, never by
  random pixels, so train and validation cannot leak through autocorrelation;
* validation blocks are held out wholesale and buffered from training;
* this module never writes label files - fixtures live only inside tests.
"""

from __future__ import annotations

from dataclasses import dataclass
import random
import re
from typing import Mapping, Sequence

REFERENCE_SAMPLE_SCHEMA: Mapping[str, object] = {
    "schema_version": "reference_samples_v1",
    "description": (
        "One row per interpreted reference sample on the frozen 20 m "
        "EPSG:6933 lattice of a pilot cell."
    ),
    "fields": {
        "sample_id": "stable string id, unique within the cell",
        "cell_id": "pilot cell id, e.g. PILOT-OBU-2018-DRY",
        "row": "int grid row of the sample pixel centre",
        "col": "int grid column of the sample pixel centre",
        "x": "float EPSG:6933 easting of the pixel centre",
        "y": "float EPSG:6933 northing of the pixel centre",
        "ecosystem_class": (
            "int 1-6 from the frozen legend; 0 only when the interpreter "
            "withheld the class for insufficient evidence"
        ),
        "water_permanence": (
            "int 1-4 (permanent/seasonal/intermittent/insufficient) or 255 "
            "when the attribute does not apply"
        ),
        "evidence_source": (
            "one of ALLOWED_EVIDENCE_SOURCES; must be independent of this "
            "workflow's outputs"
        ),
        "evidence_reference": (
            "citation, image id/date or record id the interpretation used"
        ),
        "interpretation_date_utc": "YYYY-MM-DD the interpretation was made",
        "interpreter": "who or what produced the label (person/role, never a model)",
        "confidence": "low|medium|high - interpreter confidence, not model confidence",
        "notes": "free text",
    },
    "rules": [
        "row/col must index a pixel whose centre lies inside the AOI",
        "sample_id must be unique; no two samples may share a pixel",
        "ecosystem_class must be a frozen legend code (0 or 1-6)",
        "evidence_source must be independent of the classification outputs",
        "train/validation assignment is made by spatial block, not per pixel",
    ],
}

ALLOWED_EVIDENCE_SOURCES: tuple[str, ...] = (
    "higher_resolution_imagery_interpretation",
    "published_reference_layer",
    "independent_hydrography_layer",
    "field_record",
    "expert_photo_record",
)

#: Any label claiming one of these as its evidence is rejected: the map can
#: never validate itself.
FORBIDDEN_EVIDENCE = re.compile(
    r"(model|classif|random\s*forest|\brf\b|prediction|predicted|"
    r"engineering\s*water\s*class|this\s*workflow|output\s*raster)",
    re.IGNORECASE,
)

#: Sampling requirements stated as numbers so they can be checked, not just
#: aspirational prose. These are *requirements for claiming a class*, not a
#: promise that the data will meet them.
SAMPLING_REQUIREMENTS: Mapping[str, object] = {
    "design": (
        "spatially balanced probability sampling within the AOI (e.g. "
        "stratified by mapped surface state), interpreted without seeing "
        "the classification being validated"
    ),
    "min_train_per_claimed_class": 30,
    "min_validation_per_claimed_class": 15,
    "spatial_separation": (
        "contiguous block partition with a buffer of at least one block "
        "width between any training and validation sample"
    ),
    "no_pixel_splits": True,
    "independence": (
        "no label may be derived from this workflow's outputs; the "
        "engineering water class is a diagnostic, never a label"
    ),
    "dry_window_limitation": (
        "classes whose defining evidence is absent from the approved dry "
        "window (4, 5, 6 and the origin split 2 vs 3) may not be claimed "
        "from dry-window interpretation alone"
    ),
}


@dataclass(frozen=True)
class ReferenceSample:
    """One interpreted reference sample after validation."""

    sample_id: str
    row: int
    col: int
    ecosystem_class: int
    water_permanence: int
    evidence_source: str


def validate_reference_samples(
    rows: Sequence[Mapping[str, object]],
    *,
    width: int | None = None,
    height: int | None = None,
    aoi_mask: "object | None" = None,
    cell_id: str = "PILOT-OBU-2018-DRY",
) -> list[ReferenceSample]:
    """Validate raw rows against the schema; return samples or raise ValueError.

    ``width``/``height`` are the frozen grid shape; when given, every sample
    pixel must index inside it. ``aoi_mask`` is an optional boolean array of
    the frozen AOI; when given, every sample pixel must fall inside it.
    """
    if (width is None) != (height is None):
        raise ValueError("width and height must be given together.")
    errors: list[str] = []
    samples: list[ReferenceSample] = []
    seen_pixels: set[tuple[int, int]] = set()
    seen_ids: set[str] = set()
    from pilot.classification.legend import (  # local import: avoid cycles
        PERMANENCE_NODATA,
        ecosystem_class,
    )

    for index, row in enumerate(rows):
        prefix = f"row {index}"
        sample_id = str(row.get("sample_id", "")).strip()
        if not sample_id:
            errors.append(f"{prefix}: missing sample_id")
            sample_id = f"<row{index}>"
        elif sample_id in seen_ids:
            errors.append(f"{prefix}: duplicate sample_id {sample_id!r}")
        seen_ids.add(sample_id)

        if str(row.get("cell_id", cell_id)) != cell_id:
            errors.append(f"{prefix}: cell_id {row.get('cell_id')!r} != {cell_id!r}")

        try:
            r, c = int(row["row"]), int(row["col"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"{prefix}: row/col must be integers")
            continue
        if width is not None and not (0 <= r < height and 0 <= c < width):
            errors.append(f"{prefix}: pixel ({r}, {c}) outside the {width}x{height} grid")
            continue
        if (r, c) in seen_pixels:
            errors.append(f"{prefix}: pixel ({r}, {c}) already used by another sample")
        seen_pixels.add((r, c))
        if aoi_mask is not None and not bool(aoi_mask[r, c]):
            errors.append(f"{prefix}: pixel ({r}, {c}) lies outside the AOI mask")

        try:
            code = int(row["ecosystem_class"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"{prefix}: ecosystem_class must be an integer")
            continue
        try:
            if code != 0:
                ecosystem_class(code)
        except ValueError as exc:
            errors.append(f"{prefix}: {exc}")
            continue

        try:
            permanence = int(row.get("water_permanence", PERMANENCE_NODATA))
        except (TypeError, ValueError):
            errors.append(f"{prefix}: water_permanence must be an integer")
            continue
        if permanence != PERMANENCE_NODATA and permanence not in (1, 2, 3, 4):
            errors.append(f"{prefix}: water_permanence {permanence} is not 1-4 or 255")

        source = str(row.get("evidence_source", "")).strip()
        if source not in ALLOWED_EVIDENCE_SOURCES:
            errors.append(
                f"{prefix}: evidence_source {source!r} not in "
                f"{list(ALLOWED_EVIDENCE_SOURCES)}"
            )
        elif FORBIDDEN_EVIDENCE.search(source):
            errors.append(f"{prefix}: evidence_source {source!r} is not independent")
        if not str(row.get("evidence_reference", "")).strip():
            errors.append(f"{prefix}: missing evidence_reference")

        samples.append(
            ReferenceSample(
                sample_id=sample_id,
                row=r,
                col=c,
                ecosystem_class=code,
                water_permanence=permanence,
                evidence_source=source,
            )
        )

    if errors:
        raise ValueError(
            "Reference samples rejected:\n" + "\n".join(f"  - {e}" for e in errors)
        )
    return samples


def block_id(row: int, col: int, *, block_size: int) -> str:
    """Contiguous block key for a pixel; blocks are the unit of splitting."""
    if type(block_size) is not int or block_size <= 0:
        raise ValueError("block_size must be a positive int.")
    return f"{row // block_size}:{col // block_size}"


def spatial_partition(
    samples: Sequence[ReferenceSample],
    *,
    block_size: int = 20,
    val_fraction: float = 0.3,
    seed: int = 20180331,
    buffer_blocks: int = 1,
) -> dict[str, str]:
    """Assign samples to train/validation by a contiguous block region.

    The hold-out is one **contiguous band of blocks** (rows or columns of
    the block grid, orientation and start chosen from ``seed``) sized to
    reach ``val_fraction`` of the samples, with every block touching the
    band (within ``buffer_blocks``, same axis) removed from training and
    returned as ``buffer``. A contiguous region - not scattered blocks -
    is what keeps the validation pixels spatially separated from training
    without buffering the whole map away.

    Returns ``sample_id -> train|validation|buffer``. Raises ``ValueError``
    if the hold-out consumes every block, leaves no training sample, or
    leaves a training class absent from validation (a class that cannot be
    evaluated must not be silently trained either - the caller decides).
    """
    if not samples:
        raise ValueError("No samples to partition.")
    if not 0.0 < val_fraction < 1.0:
        raise ValueError("val_fraction must be in (0, 1).")
    if type(buffer_blocks) is not int or buffer_blocks < 0:
        raise ValueError("buffer_blocks must be a non-negative int.")

    blocks: dict[str, list[ReferenceSample]] = {}
    for sample in samples:
        blocks.setdefault(
            block_id(sample.row, sample.col, block_size=block_size), []
        ).append(sample)

    def parse(key: str) -> tuple[int, int]:
        row_block, col_block = key.split(":")
        return int(row_block), int(col_block)

    coordinates = {key: parse(key) for key in blocks}
    unique_rows = sorted({row for row, _ in coordinates.values()})
    unique_cols = sorted({col for _, col in coordinates.values()})

    rng = random.Random(seed)
    orientation = "rows" if rng.random() < 0.5 else "columns"
    axis = unique_rows if orientation == "rows" else unique_cols

    def samples_along(value: int) -> int:
        return sum(
            len(blocks[key])
            for key, (row, col) in coordinates.items()
            if (row if orientation == "rows" else col) == value
        )

    target = val_fraction * len(samples)
    start = rng.randrange(len(axis))
    run: list[int] = []
    counted = 0
    for index in range(start, len(axis)):
        run.append(axis[index])
        counted += samples_along(axis[index])
        if counted >= target:
            break
    if counted < target:
        for index in range(start - 1, -1, -1):
            run.append(axis[index])
            counted += samples_along(axis[index])
            if counted >= target:
                break
    run_set = set(run)
    if len(run_set) == len(axis):
        raise ValueError(
            "Spatial hold-out consumed every block; add samples or reduce "
            "val_fraction."
        )

    validation_keys = {
        key
        for key, (row, col) in coordinates.items()
        if (row if orientation == "rows" else col) in run_set
    }
    edges = {min(run_set) - buffer_blocks, max(run_set) + buffer_blocks}
    available = set(axis)
    buffer_keys = {
        key
        for key, (row, col) in coordinates.items()
        if (row if orientation == "rows" else col) in (edges & available)
    } - validation_keys
    train_keys = set(blocks) - validation_keys - buffer_keys
    if not train_keys:
        raise ValueError(
            "Buffered partition left no training samples."
        )

    assignment: dict[str, str] = {}
    for key in blocks:
        label = (
            "validation" if key in validation_keys
            else "train" if key in train_keys
            else "buffer"
        )
        for sample in blocks[key]:
            assignment[sample.sample_id] = label

    train_classes = {
        s.ecosystem_class for s in samples if assignment[s.sample_id] == "train"
    }
    val_classes = {
        s.ecosystem_class for s in samples if assignment[s.sample_id] == "validation"
    }
    if not train_classes:
        raise ValueError("Buffered partition left no training samples.")
    missing = sorted(train_classes - val_classes)
    if missing:
        raise ValueError(
            f"Classes {missing} appear in training but not in the held-out "
            "validation set; the split cannot score them."
        )
    return assignment


def partition_report(
    samples: Sequence[ReferenceSample], assignment: Mapping[str, str]
) -> dict[str, object]:
    """Per-class train/validation counts and separation summary for a split."""
    counts: dict[str, dict[str, int]] = {}
    for sample in samples:
        split = assignment.get(sample.sample_id, "unassigned")
        bucket = counts.setdefault(str(sample.ecosystem_class), {"train": 0, "validation": 0, "buffer": 0})
        bucket[split] = bucket.get(split, 0) + 1
    return {
        "n_samples": len(samples),
        "n_train": sum(1 for v in assignment.values() if v == "train"),
        "n_validation": sum(1 for v in assignment.values() if v == "validation"),
        "n_buffer": sum(1 for v in assignment.values() if v == "buffer"),
        "per_class": dict(sorted(counts.items())),
    }


def requirements_document() -> str:
    """The sampling-requirements section as Markdown (single source of truth)."""
    lines = [
        "## Reference-sample requirements (schema `reference_samples_v1`)",
        "",
        f"- Design: {SAMPLING_REQUIREMENTS['design']}",
        f"- Minimum training samples per claimed class: "
        f"{SAMPLING_REQUIREMENTS['min_train_per_claimed_class']}",
        f"- Minimum validation samples per claimed class: "
        f"{SAMPLING_REQUIREMENTS['min_validation_per_claimed_class']}",
        f"- Spatial separation: {SAMPLING_REQUIREMENTS['spatial_separation']}",
        f"- No random pixel splits: {SAMPLING_REQUIREMENTS['no_pixel_splits']}",
        f"- Independence: {SAMPLING_REQUIREMENTS['independence']}",
        f"- Dry-window limitation: {SAMPLING_REQUIREMENTS['dry_window_limitation']}",
        "",
        "Fields:",
        "",
    ]
    fields = REFERENCE_SAMPLE_SCHEMA["fields"]
    assert isinstance(fields, dict)
    for name, description in fields.items():
        lines.append(f"- `{name}`: {description}")
    lines.append("")
    lines.append("Rules:")
    lines.append("")
    for rule in REFERENCE_SAMPLE_SCHEMA["rules"]:
        assert isinstance(rule, str)
        lines.append(f"- {rule}")
    return "\n".join(lines) + "\n"
