"""Reference-sample collection workflow for the six frozen classes (Task 25).

Task 24 froze the schema (``reference_samples_v1``) and the partition rules
but collected no samples: none exist anywhere in the repository. This module
adds the **collection workflow** the protocol asks for, without touching the
frozen schema, the legend, or the grid:

* ``REFERENCE_REGISTER_SCHEMA`` - an additive superset
  (``reference_register_v1``) that carries every base field plus the fields
  collection needs: the evidence *reference date*, an explicit *uncertainty*
  value, an *inclusion/exclusion decision with reason*, and the *spatial
  partition assignment*;
* ``validate_register_rows`` - validates a register through the frozen
  ``validate_reference_samples`` first, then enforces the additive rules
  (dates, decisions, confidence/uncertainty vocabulary, model-free
  interpreter);
* ``partition_register`` - assigns train/validation/buffer by the frozen
  contiguous-block ``spatial_partition``, never by hand and never per pixel;
* ``register_summary`` - per-class counts against the frozen minimums, so
  "not enough reference evidence" is a measured statement;
* ``EVIDENCE_SOURCE_CATALOGUE`` - the independent evidence sources with
  their licensing and temporal limitations, stated before collection starts;
* ``PERMANENCE_VS_TYPE_GUIDANCE`` - the permanence-attribute versus
  ecosystem-type distinction a collector must not collapse;
* ``write_register_template`` - a **header-only** CSV template: zero rows,
  zero fabricated samples.

Hard rules encoded here (Task 25 section 5):

* no fabricated samples: this module contains no example rows, and the
  template it writes contains only a header;
* no model predictions as labels: the interpreter, evidence source and
  evidence reference are checked against the frozen forbidden-evidence
  pattern;
* train and validation are spatially separated and buffered - the frozen
  ``spatial_partition`` is the only assignment mechanism;
* every row records when its evidence is from, because a label interpreted
  from imagery of the wrong season is a wrong label.
"""

from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path
from typing import Mapping, Sequence

from pilot.classification.legend import (
    CLASS_ORDER,
    MIN_DISTINCT_SEASONS,
    PERMANENCE_NODATA,
)
from pilot.classification.samples import (
    ALLOWED_EVIDENCE_SOURCES,
    FORBIDDEN_EVIDENCE,
    REFERENCE_SAMPLE_SCHEMA,
    SAMPLING_REQUIREMENTS,
    ReferenceSample,
    spatial_partition,
    validate_reference_samples,
)

#: Narrower than the frozen ``FORBIDDEN_EVIDENCE`` (which also blocks the
#: word "classification" and would reject legitimate published-layer
#: citations): only map *products* of a modelling workflow may never appear
#: as the evidence a label rests on.
_NEVER_EVIDENCE = re.compile(
    r"(this\s*workflow|output\s*raster|engineering\s*water\s*class|"
    r"model\s+prediction|predicted\s+map|random\s*forest|\brf\b)",
    re.IGNORECASE,
)

#: The register extends the frozen schema additively; nothing is removed.
REFERENCE_REGISTER_SCHEMA: Mapping[str, object] = {
    "schema_version": "reference_register_v1",
    "extends": "reference_samples_v1",
    "description": (
        "Collection register for one pilot cell: one row per proposed "
        "reference sample, with evidence provenance, review decision and "
        "spatial partition on the frozen 20 m EPSG:6933 lattice."
    ),
    "fields": {
        **dict(REFERENCE_SAMPLE_SCHEMA["fields"]),  # type: ignore[arg-type]
        "evidence_date": (
            "YYYY-MM-DD of the evidence actually interpreted (image capture "
            "or record date); never the interpretation date"
        ),
        "uncertainty": (
            "none|low|medium|high - residual doubt about the assigned class "
            "after the evidence was weighed (interpreter uncertainty, not "
            "model confidence)"
        ),
        "inclusion_decision": (
            "include|exclude - review outcome; only include rows enter the "
            "spatial partition and any count"
        ),
        "inclusion_reason": (
            "why a row was excluded; mandatory when inclusion_decision is "
            "exclude, optional otherwise"
        ),
        "partition": (
            "train|validation|buffer|unassigned|excluded - written only by "
            "partition_register from the contiguous-block split"
        ),
    },
    "rules": list(REFERENCE_SAMPLE_SCHEMA["rules"])  # type: ignore[arg-type]
    + [
        "evidence_date must be a real date on or before interpretation_date_utc",
        "ecosystem_class 0 (withheld) rows may never be included",
        "excluded rows must state an inclusion_reason",
        "partition values other than unassigned/excluded may only come from "
        "the buffered spatial partition",
        "interpreter and evidence_reference must not name a model, "
        "prediction or this workflow's outputs",
    ],
}

#: Ordered columns of the collection CSV (header-only template).
REGISTER_FIELDS: tuple[str, ...] = (
    "sample_id",
    "cell_id",
    "row",
    "col",
    "x",
    "y",
    "ecosystem_class",
    "water_permanence",
    "evidence_source",
    "evidence_date",
    "evidence_reference",
    "interpreter",
    "interpretation_date_utc",
    "confidence",
    "uncertainty",
    "inclusion_decision",
    "inclusion_reason",
    "partition",
    "notes",
)

CONFIDENCE_LEVELS: tuple[str, ...] = ("low", "medium", "high")
UNCERTAINTY_LEVELS: tuple[str, ...] = ("none", "low", "medium", "high")
DECISIONS: tuple[str, ...] = ("include", "exclude")
PARTITIONS: tuple[str, ...] = ("train", "validation", "buffer", "unassigned", "excluded")

#: Independent evidence sources with what they can and cannot evidence.
#: Licensing and temporal limits are stated *before* collection so a row can
#: never be added under an assumption about either.
EVIDENCE_SOURCE_CATALOGUE: Mapping[str, Mapping[str, object]] = {
    "higher_resolution_imagery_interpretation": {
        "what_counts": (
            "Visual interpretation of sub-metre to sub-3 m imagery (e.g. "
            "commercial VHR archives, aerial photography) whose capture date "
            "is recorded per sample."
        ),
        "licensing": (
            "The imagery itself is normally viewing-only and may not be "
            "redistributed; only the interpretation (coordinates, class, "
            "citation, capture date) may be recorded. Check the provider's "
            "terms for each capture used and cite the provider + capture id."
        ),
        "temporal_limitations": (
            "Capture dates are often unknown, uneven or far from the 2018 "
            "approved windows; a capture from another season cannot evidence "
            "2018 hydroperiod and must not be used for permanence claims."
        ),
        "supports": (
            "Ecosystem type (shoreline form, channel geometry, structure, "
            "vegetation structure) when the capture is dated to the season "
            "claimed."
        ),
    },
    "published_reference_layer": {
        "what_counts": (
            "A peer-reviewed or official published layer used as evidence "
            "for a sample (e.g. JRC Global Surface Water, national wetland "
            "inventories, published flood-extent maps)."
        ),
        "licensing": (
            "Record the exact product, version, citation and licence "
            "(typically CC BY / Copernicus free use with attribution); "
            "licence terms must be captured with the citation before the "
            "layer informs a label."
        ),
        "temporal_limitations": (
            "Most products are multi-year composites or reanalyses that blur "
            "the 2018 state; resolution is often coarser than the 20 m grid, "
            "so they support unit-level context, not a pixel-precise label."
        ),
        "supports": (
            "Permanence corroboration and unit-level type context; never a "
            "sole pixel label at 20 m."
        ),
    },
    "independent_hydrography_layer": {
        "what_counts": (
            "An independently produced river/network layer (e.g. "
            "HydroSHEDS, OpenStreetMap waterways, national hydrography) used "
            "as network context for a sample."
        ),
        "licensing": (
            "HydroSHEDS: CC BY 4.0 with attribution; OpenStreetMap: ODbL "
            "share-alike for derived databases - record which layer was used "
            "and under which licence."
        ),
        "temporal_limitations": (
            "Static layers carry revision dates that rarely match 2018, and "
            "positional accuracy is commonly coarser than 20 m; they evidence "
            "connectivity context, not the water state of a pixel in a date."
        ),
        "supports": (
            "Network connectivity for the river/stream class; adjacency "
            "context for floodplains."
        ),
    },
    "field_record": {
        "what_counts": (
            "A dated, located observation made on the ground (survey point, "
            "stage/gauge record, wetland delineation note) with the observer "
            "named."
        ),
        "licensing": (
            "Own or partner data: record owner, consent and any "
            "redistribution restriction with the record id."
        ),
        "temporal_limitations": (
            f"Point-in-time evidence: it validly describes only its own "
            f"date/season, and permanence claims need evidence spanning at "
            f"least {MIN_DISTINCT_SEASONS} distinct seasons."
        ),
        "supports": "Type and, when repeated across seasons, permanence.",
    },
    "expert_photo_record": {
        "what_counts": (
            "Geotagged photographs with an exact timestamp taken by someone "
            "able to identify the freshwater setting."
        ),
        "licensing": (
            "Photographer/rights holder must be recorded; publication and "
            "redistribution terms follow the rights holder."
        ),
        "temporal_limitations": (
            "Exact timestamp but ground truth at the camera point only; the "
            "visible extent may not cover the sample pixel or its season."
        ),
        "supports": "Type at the photo point; hydroperiod only if repeated "
                    "across seasons.",
    },
}

#: The distinction a collector must keep: persistence is an attribute of
#: observed water, type is an identity of the ecosystem. Collapsing them is
#: how a register becomes unusable (persistence alone never establishes type).
PERMANENCE_VS_TYPE_GUIDANCE: Mapping[str, object] = {
    "statement": (
        "water_permanence records how often water was observed at the pixel "
        "(1 permanent, 2 seasonal, 3 intermittent, 4 insufficient, 255 not "
        "applicable); ecosystem_class records what the freshwater ecosystem "
        "is (1 river/stream, 2 lake/pond, 3 reservoir, 4 marsh, 5 swamp, 6 "
        "seasonal floodplain). The two are separate fields, separate "
        "evidence and separate claims."
    ),
    "permanence_rules": (
        f"Permanence other than 4 (insufficient) or 255 requires evidence "
        f"dated across at least {MIN_DISTINCT_SEASONS} distinct seasons - "
        "for this pilot, the 2018 dry window plus the 2018 wet window. A "
        "single season can only ever be recorded as insufficient (4) or "
        "255. Permanent means water in every valid observation; seasonal "
        "means wet-season detections with none in the dry window; "
        "intermittent means detections in some observations of both."
    ),
    "type_rules": (
        "Type requires structural or contextual evidence independent of "
        "persistence: channel connectivity for class 1, basin geomorphology "
        "for class 2, an engineered structure for class 3, vegetation "
        "structure for classes 4 and 5, and adjacency to the network plus "
        "seasonal expansion for class 6. Persistence alone never establishes "
        "type (frozen exclusion rule 3)."
    ),
    "evidence_date_requirement": (
        "evidence_date makes both claims checkable: a permanence claim must "
        "be supported by rows whose evidence_date spans both seasons; a type "
        "claim must be supported by evidence whose date is compatible with "
        "the state described."
    ),
    "seasonal_vs_intermittent": (
        "Seasonal (2) is a wet-season/dry-season pattern with a full dry "
        "phase; intermittent (3) is water present in only some observations "
        "without the clean two-season pattern. Recording either from one "
        "season is a schema violation, not an interpretation."
    ),
}


class RegisterError(ValueError):
    """A register row is incomplete, inconsistent or not independent."""


def _parse_date(value: object, field: str, errors: list[str], prefix: str) -> date | None:
    text = str(value or "").strip()
    if not text:
        errors.append(f"{prefix}: missing {field}")
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        errors.append(f"{prefix}: {field} {text!r} is not YYYY-MM-DD")
        return None


def validate_register_rows(
    rows: Sequence[Mapping[str, object]],
    *,
    width: int | None = None,
    height: int | None = None,
    aoi_mask: "object | None" = None,
    cell_id: str = "PILOT-OBU-2018-WET",
) -> list[dict]:
    """Validate collection rows through the frozen schema, then the extras.

    Every error is collected and reported together; a register either passes
    completely or is rejected completely. Returns normalised copies of the
    rows (all ``REGISTER_FIELDS`` present as strings) on success.
    """
    errors: list[str] = []
    # 1. Frozen base schema first: identity, geometry, class, independence.
    try:
        validate_reference_samples(
            rows, width=width, height=height, aoi_mask=aoi_mask, cell_id=cell_id
        )
    except ValueError as exc:
        for line in str(exc).splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("Reference samples"):
                continue
            errors.append(stripped[2:] if stripped.startswith("- ") else stripped)

    normalised: list[dict] = []
    for index, row in enumerate(rows):
        prefix = f"row {index}"

        def field(name: str) -> str:
            return str(row.get(name, "") or "").strip()

        # Geometry as recorded (base schema checks row/col; x/y must exist).
        for name in ("x", "y"):
            try:
                float(row[name])
            except (KeyError, TypeError, ValueError):
                errors.append(f"{prefix}: {name} must be a number")

        evidence_date = _parse_date(row.get("evidence_date"), "evidence_date",
                                    errors, prefix)
        interpretation_date = _parse_date(
            row.get("interpretation_date_utc"), "interpretation_date_utc",
            errors, prefix,
        )
        if evidence_date and interpretation_date and evidence_date > interpretation_date:
            errors.append(
                f"{prefix}: evidence_date {evidence_date} is after "
                f"interpretation_date_utc {interpretation_date}"
            )

        confidence = field("confidence")
        if confidence not in CONFIDENCE_LEVELS:
            errors.append(
                f"{prefix}: confidence {confidence!r} not in {list(CONFIDENCE_LEVELS)}"
            )
        uncertainty = field("uncertainty")
        if uncertainty not in UNCERTAINTY_LEVELS:
            errors.append(
                f"{prefix}: uncertainty {uncertainty!r} not in {list(UNCERTAINTY_LEVELS)}"
            )

        decision = field("inclusion_decision")
        if decision not in DECISIONS:
            errors.append(
                f"{prefix}: inclusion_decision {decision!r} not in {list(DECISIONS)}"
            )
        reason = field("inclusion_reason")
        if decision == "exclude" and not reason:
            errors.append(f"{prefix}: excluded rows must state inclusion_reason")
        try:
            code = int(row.get("ecosystem_class", -1))
        except (TypeError, ValueError):
            code = -1
        if decision == "include" and code == 0:
            errors.append(
                f"{prefix}: a withheld class (0) row may not be included"
            )

        partition = field("partition") or "unassigned"
        if partition not in PARTITIONS:
            errors.append(
                f"{prefix}: partition {partition!r} not in {list(PARTITIONS)}"
            )

        # Independence of the interpreter and of the evidence cited.
        interpreter = field("interpreter")
        if not interpreter:
            errors.append(f"{prefix}: missing interpreter")
        elif FORBIDDEN_EVIDENCE.search(interpreter):
            errors.append(
                f"{prefix}: interpreter {interpreter!r} is not human/role "
                "evidence independent of this workflow"
            )
        reference = field("evidence_reference")
        if reference and _NEVER_EVIDENCE.search(reference):
            errors.append(
                f"{prefix}: evidence_reference {reference!r} names a model "
                "prediction or this workflow's outputs"
            )

        normalised.append(
            {
                name: (
                    str(row.get(name, "") or "").strip()
                    if name not in ("row", "col", "x", "y", "ecosystem_class",
                                    "water_permanence")
                    else row.get(name, "")
                )
                for name in REGISTER_FIELDS
            }
            | {"partition": partition,
               "cell_id": str(row.get("cell_id", "") or "").strip() or cell_id}
        )

    if errors:
        raise RegisterError(
            "Reference register rejected:\n"
            + "\n".join(f"  - {e}" for e in errors)
        )
    return normalised


def partitionable_samples(
    rows: Sequence[Mapping[str, object]], *, cell_id: str = "PILOT-OBU-2018-WET"
) -> list[ReferenceSample]:
    """Frozen-schema samples for every *included* row with a usable class."""
    included = [
        row for row in rows
        if str(row.get("inclusion_decision", "")).strip() == "include"
        and int(row.get("ecosystem_class", 0)) != 0
    ]
    if not included:
        return []
    return validate_reference_samples(included, cell_id=cell_id)


def partition_register(
    rows: Sequence[Mapping[str, object]],
    *,
    cell_id: str = "PILOT-OBU-2018-WET",
    block_size: int = 20,
    val_fraction: float = 0.3,
    seed: int = 20180331,
    buffer_blocks: int = 1,
) -> tuple[list[dict], dict[str, str]]:
    """Assign train/validation/buffer with the frozen contiguous-block split.

    Only included rows with a usable class (1-6) take part; excluded rows are
    marked ``excluded``, included-but-unassigned rows stay ``unassigned``
    until a split succeeds. The split itself is ``spatial_partition`` - a
    contiguous hold-out band with a buffer - so no random pixel split is
    possible here.
    """
    validated = validate_register_rows(rows, cell_id=cell_id)
    samples = [
        ReferenceSample(
            sample_id=str(row["sample_id"]),
            row=int(row["row"]),
            col=int(row["col"]),
            ecosystem_class=int(row["ecosystem_class"]),
            water_permanence=int(row.get("water_permanence", PERMANENCE_NODATA)),
            evidence_source=str(row["evidence_source"]),
        )
        for row in validated
        if str(row["inclusion_decision"]) == "include"
        and int(row["ecosystem_class"]) != 0
    ]
    for row in validated:
        if str(row["inclusion_decision"]) == "exclude":
            row["partition"] = "excluded"
    if not samples:
        raise RegisterError(
            "No included rows with a usable class; nothing to partition."
        )
    assignment = spatial_partition(
        samples,
        block_size=block_size,
        val_fraction=val_fraction,
        seed=seed,
        buffer_blocks=buffer_blocks,
    )
    for row in validated:
        if str(row["inclusion_decision"]) == "include":
            row["partition"] = assignment.get(
                str(row["sample_id"]), "unassigned"
            )
    return validated, assignment


def register_summary(rows: Sequence[Mapping[str, object]]) -> dict:
    """Measured counts against the frozen minimums; never optimistic."""
    minimum_train = int(SAMPLING_REQUIREMENTS["min_train_per_claimed_class"])
    minimum_validation = int(SAMPLING_REQUIREMENTS["min_validation_per_claimed_class"])

    per_class: dict[str, dict[str, int]] = {
        str(int(code)): {"train": 0, "validation": 0, "buffer": 0,
                         "included": 0, "excluded": 0}
        for code in CLASS_ORDER
    }
    decisions = {"include": 0, "exclude": 0, "unrecognised": 0}
    partitions = {name: 0 for name in PARTITIONS}
    sources = {name: 0 for name in ALLOWED_EVIDENCE_SOURCES}

    for row in rows:
        decision = str(row.get("inclusion_decision", "")).strip()
        decisions[decision if decision in decisions else "unrecognised"] += 1
        partition = str(row.get("partition", "unassigned") or "unassigned")
        partitions[partition] = partitions.get(partition, 0) + 1
        source = str(row.get("evidence_source", "")).strip()
        if source in sources:
            sources[source] += 1
        try:
            code = int(row.get("ecosystem_class", 0))
        except (TypeError, ValueError):
            continue
        key = str(code)
        if key not in per_class:
            continue
        if decision == "include":
            per_class[key]["included"] += 1
            if partition in ("train", "validation", "buffer"):
                per_class[key][partition] += 1
        elif decision == "exclude":
            per_class[key]["excluded"] += 1

    minimums = {
        key: {
            "train": counts["train"],
            "validation": counts["validation"],
            "minimum_train": minimum_train,
            "minimum_validation": minimum_validation,
            "meets_minimum": (
                counts["train"] >= minimum_train
                and counts["validation"] >= minimum_validation
            ),
        }
        for key, counts in per_class.items()
        if counts["included"] or counts["excluded"]
    }
    claimable = sorted(
        int(key) for key, value in minimums.items() if value["meets_minimum"]
    )
    return {
        "schema_version": REFERENCE_REGISTER_SCHEMA["schema_version"],
        "rows_total": len(rows),
        "decisions": decisions,
        "partitions": partitions,
        "per_class": per_class,
        "per_evidence_source": sources,
        "minimums": minimums,
        "classes_meeting_minimums": claimable,
        "ready_for_fit": len(claimable) >= 2,
        "requirements": {
            "min_train_per_claimed_class": minimum_train,
            "min_validation_per_claimed_class": minimum_validation,
            "spatial_separation": SAMPLING_REQUIREMENTS["spatial_separation"],
            "independence": SAMPLING_REQUIREMENTS["independence"],
        },
    }


def write_register_template(path: str | Path) -> Path:
    """Write the header-only collection template: zero fabricated rows."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(REGISTER_FIELDS)
    return target


def collection_workflow_document() -> str:
    """The collection workflow as Markdown (single source of truth)."""
    lines = [
        "# Reference-sample collection workflow (schema `reference_register_v1`)",
        "",
        "## Purpose",
        "",
        REFERENCE_REGISTER_SCHEMA["description"],  # type: ignore[union-attr]
        "",
        "## Fields",
        "",
    ]
    fields = REFERENCE_REGISTER_SCHEMA["fields"]
    assert isinstance(fields, dict)
    for name, description in fields.items():
        lines.append(f"- `{name}`: {description}")
    lines += ["", "## Rules", ""]
    rules = REFERENCE_REGISTER_SCHEMA["rules"]
    assert isinstance(rules, list)
    for rule in rules:
        lines.append(f"- {rule}")

    lines += ["", "## Independent evidence sources (licence and time limits)", ""]
    for name, entry in EVIDENCE_SOURCE_CATALOGUE.items():
        lines.append(f"### `{name}`")
        lines.append("")
        for key in ("what_counts", "licensing", "temporal_limitations", "supports"):
            lines.append(f"- {key.replace('_', ' ')}: {entry[key]}")
        lines.append("")

    lines += ["## Permanence versus ecosystem type", ""]
    for key in ("statement", "permanence_rules", "type_rules",
                "evidence_date_requirement", "seasonal_vs_intermittent"):
        lines.append(f"- {key.replace('_', ' ')}: {PERMANENCE_VS_TYPE_GUIDANCE[key]}")
        lines.append("")

    lines += [
        "## Steps",
        "",
        "1. Draw a spatially balanced proposal set over the AOI on the frozen",
        "   20 m EPSG:6933 grid (row/col of the pixel centre); never sample",
        "   from this workflow's own outputs.",
        "2. Interpret each proposal against an independent source from the",
        "   catalogue above, recording `evidence_date` of that source and the",
        "   citation in `evidence_reference`.",
        "3. Record `interpreter`, `interpretation_date_utc`, `confidence` and",
        "   `uncertainty` for every row; withhold the class (0) rather than",
        "   guess when the evidence is insufficient.",
        "4. Review each row into `include`/`exclude` with a reason; excluded",
        "   rows stay in the register for audit but never enter a count.",
        "5. Run `partition_register` once per register freeze: it assigns",
        "   train/validation/buffer by contiguous blocks with a buffer.",
        "6. Check `register_summary`: a class may only be claimed when both",
        f"   minimums ({SAMPLING_REQUIREMENTS['min_train_per_claimed_class']} train /",
        f"   {SAMPLING_REQUIREMENTS['min_validation_per_claimed_class']} validation) are met with spatially separated samples.",
        "",
        "No row may be created by a model, a prediction or this workflow's",
        "outputs; fixtures for tests live only inside the test module.",
        "",
    ]
    return "\n".join(lines)


def write_workflow_document(path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    text = collection_workflow_document().replace("\r\n", "\n")
    target.write_bytes(text.encode("utf-8"))
    return target
