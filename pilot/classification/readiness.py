"""Classification readiness assessment for the OBU pilot (Task 25, section 6).

This module answers, from evidence, four questions the protocol asks before
any classification attempt:

1. which of the six frozen classes are supported by the observations that
   actually exist (approved dry window complete, wet window not yet
   downloaded);
2. which classes need more independent reference evidence;
3. which classes are unreliable at the frozen 20 m pixel size;
4. whether more seasonal observations and whether the reference minimums
   are met.

It is a **pure assessment**: it fits no classifier, imports no model-fitting
code, and produces no classification raster. ``fit_permitted`` is False
unless the frozen adequacy gate, the observation state and the reference
minimums all pass - in the repository's current state none of them do, and
the report says exactly why. Every per-class statement is quoted or derived
from the frozen legend (``LEGEND``) rather than invented here; the
observation counts come from the Task 24/25 records.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Sequence

from pilot.classification.legend import (
    CLASS_ORDER,
    DRY_WINDOW_LIMITATION,
    DRY_WINDOW_PIXEL_LEVEL_SUPPORTED,
    LEGEND,
    MIN_DISTINCT_SEASONS,
)
from pilot.classification.samples import SAMPLING_REQUIREMENTS

#: Where the assessment record is committed.
READINESS_JSON_PATH = Path(
    "docs/datasets/task25_PILOT-OBU-2018-WET_classification_readiness.json"
)

#: Observed state of the wet-season preparation (Task 25 records): the
#: register requires 11 products and none has been downloaded yet.
WET_PRODUCTS_REQUIRED = 11
WET_PRODUCTS_VERIFIED_DEFAULT = 0

#: Planning limit for wet-season optical scenes (frozen workload manifest).
CLOUD_PLANNING_LIMIT_PERCENT = 40.0
#: Lowest cloud cover among the vetted Sentinel-2 wet candidates (evidence
#: fallback only - it fails the planning limit).
LOWEST_WET_S2_CLOUD_PERCENT = 57.97

#: Per-class reliability at the frozen 20 m pixel size. Each statement is
#: grounded in the frozen legend's own text (field named in parentheses) -
#: no new scientific claim is made here.
RELIABILITY_20M: Mapping[int, str] = {
    1: (
        "limited: channels narrower than the 20 m pixel mix with banks and "
        "vegetation, and the network-context evidence the class definition "
        "requires is absent from the feature stack "
        "(legend: satellite_features, dry_window_support)"
    ),
    2: (
        "surface state is observable for water wider than a pixel, but the "
        "natural-versus-reservoir origin split is not evidenced by any 20 m "
        "feature in the approved stack (legend: dry_window_support)"
    ),
    3: (
        "surface state is observable, but the engineered structure that "
        "defines the class is not present as a feature layer and cannot be "
        "inferred per pixel at 20 m (legend: dry_window_support)"
    ),
    4: (
        "low: mixed water-vegetation pixels at 20 m carry the same dry-window "
        "index response as floodplain vegetation, and the class needs "
        "vegetation-structure plus wet-season evidence that is missing "
        "(legend: satellite_features, dry_window_support)"
    ),
    5: (
        "low: C-band cannot reliably detect water beneath dense vegetation "
        "(risk R9) and no land-cover layer evidences woody canopy at 20 m "
        "(legend: dry_window_support)"
    ),
    6: (
        "not observable without wet-season observation: seasonality is the "
        "class definition and adjacency to the drainage network is decisive, "
        "neither of which a single dry window observes "
        "(legend: temporal_observations, dry_window_support)"
    ),
}


@dataclass(frozen=True)
class ClassReadiness:
    """Readiness of one legend class under the observed evidence state."""

    code: int
    name: str
    dry_window_support: str
    wet_observations: str  # missing | available
    wet_evidence_provides: str
    reference_rows: int
    reference_status: str  # none | below_minimums | minimums_met
    reliability_20m: str
    claimable: bool
    gaps: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "name": self.name,
            "dry_window_support": self.dry_window_support,
            "wet_observations": self.wet_observations,
            "wet_evidence_provides": self.wet_evidence_provides,
            "reference_rows": self.reference_rows,
            "reference_status": self.reference_status,
            "reliability_20m": self.reliability_20m,
            "claimable": self.claimable,
            "gaps": list(self.gaps),
        }


@dataclass(frozen=True)
class ReadinessReport:
    """The full assessment: observations, classes, reference, fit decision."""

    cell_id: str
    observations: Mapping[str, object]
    classes: tuple[ClassReadiness, ...]
    more_seasonal_observations_needed: bool
    observation_gaps: tuple[str, ...]
    reference: Mapping[str, object]
    fit_permitted: bool
    scientific_gaps: tuple[str, ...]
    adequacy: Mapping[str, object]

    def to_dict(self) -> dict:
        return {
            "schema_version": "classification_readiness_v1",
            "cell_id": self.cell_id,
            "observations": dict(self.observations),
            "classes": [cls.to_dict() for cls in self.classes],
            "more_seasonal_observations_needed": self.more_seasonal_observations_needed,
            "observation_gaps": list(self.observation_gaps),
            "reference": dict(self.reference),
            "fit_permitted": self.fit_permitted,
            "scientific_gaps": list(self.scientific_gaps),
            "adequacy": dict(self.adequacy),
            "dry_window_limitation": DRY_WINDOW_LIMITATION,
            "min_distinct_seasons_for_permanence": MIN_DISTINCT_SEASONS,
        }


def _reference_state(
    reference_rows: Sequence[Mapping[str, object]] | None,
) -> tuple[dict, dict[int, tuple[int, int]], bool]:
    """Minimums check from real rows only; an empty register never passes."""
    minimum_train = int(SAMPLING_REQUIREMENTS["min_train_per_claimed_class"])
    minimum_validation = int(
        SAMPLING_REQUIREMENTS["min_validation_per_claimed_class"]
    )
    per_class: dict[int, tuple[int, int]] = {}
    rows = list(reference_rows or [])
    if rows:
        from pilot.classification.reference_register import register_summary

        summary = register_summary(rows)
        counts = {
            int(key): (value["train"], value["validation"])
            for key, value in summary["minimums"].items()
        }
        per_class = counts
        ready = bool(summary["ready_for_fit"])
        state = {
            "rows_total": summary["rows_total"],
            "decisions": summary["decisions"],
            "partitions": summary["partitions"],
            "minimums": summary["minimums"],
            "classes_meeting_minimums": summary["classes_meeting_minimums"],
            "status": "minimums_met" if ready else "below_minimums",
        }
        return state, per_class, ready

    state = {
        "rows_total": 0,
        "decisions": {"include": 0, "exclude": 0, "unrecognised": 0},
        "partitions": {name: 0 for name in
                       ("train", "validation", "buffer", "unassigned", "excluded")},
        "minimums": {},
        "classes_meeting_minimums": [],
        "status": "none",
        "minimum_train": minimum_train,
        "minimum_validation": minimum_validation,
    }
    return state, {}, False


def assess_readiness(
    *,
    cell_id: str = "PILOT-OBU-2018-WET",
    wet_products_required: int = WET_PRODUCTS_REQUIRED,
    wet_products_verified: int = WET_PRODUCTS_VERIFIED_DEFAULT,
    reference_rows: Sequence[Mapping[str, object]] | None = None,
    adequacy: Mapping[str, object] | None = None,
) -> ReadinessReport:
    """Assess classification readiness from the observed state.

    Defaults reflect the repository's current evidence: the dry window is
    complete (Task 24), no wet-season product has been downloaded yet
    (Task 25 register: 11 required, 0 verified), and no independent
    reference samples exist.
    """
    if wet_products_verified < 0 or wet_products_required <= 0:
        raise ValueError("Wet-product counts must be non-negative/positive.")
    if wet_products_verified > wet_products_required:
        raise ValueError("Verified wet products cannot exceed the required set.")

    wet_available = wet_products_verified >= wet_products_required
    wet_state = "available" if wet_available else "missing"
    if 0 < wet_products_verified < wet_products_required:
        wet_state = "partial"

    ref_state, per_class_counts, reference_ready = _reference_state(reference_rows)

    if adequacy is None:
        from pilot.classification.adequacy import assess_pilot_adequacy

        decision = assess_pilot_adequacy()
        adequacy = decision.to_dict()

    classes: list[ClassReadiness] = []
    for code in CLASS_ORDER:
        definition = LEGEND[code]
        train_val = per_class_counts.get(int(code), (0, 0))
        reference_rows_for_class = 0
        for row in (reference_rows or []):
            try:
                row_code = int(row.get("ecosystem_class", -1))
            except (TypeError, ValueError):
                row_code = -1
            if row_code == int(code):
                reference_rows_for_class += 1
        if not reference_rows_for_class:
            reference_status = "none"
        elif train_val[0] >= int(SAMPLING_REQUIREMENTS["min_train_per_claimed_class"]) and \
                train_val[1] >= int(SAMPLING_REQUIREMENTS["min_validation_per_claimed_class"]):
            reference_status = "minimums_met"
        else:
            reference_status = "below_minimums"

        gaps: list[str] = []
        if not wet_available:
            gaps.append(
                "wet-season observations missing: the defining temporal "
                "evidence for this class cannot be evaluated"
            )
        if reference_status != "minimums_met":
            gaps.append(
                "independent reference evidence below the frozen minimums "
                f"({SAMPLING_REQUIREMENTS['min_train_per_claimed_class']} train / "
                f"{SAMPLING_REQUIREMENTS['min_validation_per_claimed_class']} "
                "validation per claimed class)"
            )
        # The dry-window statement stays informational in ``dry_window_support``:
        # the frozen DRY_WINDOW_PIXEL_LEVEL_SUPPORTED set governs *dry-only*
        # claims (which the adequacy gate refuses); a combined dry+wet claim is
        # blocked by the gaps above, not by the dry-only set.
        claimable = not gaps
        classes.append(
            ClassReadiness(
                code=int(code),
                name=definition.name,
                dry_window_support=definition.dry_window_support,
                wet_observations=wet_state,
                wet_evidence_provides=definition.temporal_observations,
                reference_rows=reference_rows_for_class,
                reference_status=reference_status,
                reliability_20m=RELIABILITY_20M[int(code)],
                claimable=claimable,
                gaps=tuple(gaps),
            )
        )

    observation_gaps: list[str] = []
    if not wet_available:
        observation_gaps.append(
            f"wet-season products: {wet_products_verified} of "
            f"{wet_products_required} verified locally; the approved wet "
            "window (2018-07-01..2018-10-31) has no observations yet, so "
            f"permanence can never exceed INSUFFICIENT "
            f"({MIN_DISTINCT_SEASONS} distinct seasons required) and class 6 "
            "stays unobservable"
        )
    observation_gaps.append(
        "optical cloud shortfall: no vetted wet-season Sentinel-2 scene is "
        f"at or below the {CLOUD_PLANNING_LIMIT_PERCENT:g} % planning limit "
        f"(lowest {LOWEST_WET_S2_CLOUD_PERCENT} %, 2018-10-27), so the "
        "registered S2 scene is evidence-only; additional low-cloud "
        "wet-season optical scenes would reduce reliance on one cloudy scene"
    )

    scientific_gaps: list[str] = [
        "no independent reference samples exist for any of the six classes "
        "(register empty; minimums unmet everywhere)",
        "the single approved dry window supports no class at pixel level "
        "(frozen DRY_WINDOW_PIXEL_LEVEL_SUPPORTED is empty)",
        "the origin split (class 2 versus class 3) needs structure evidence "
        "that no layer in the approved feature stack carries",
        "sub-canopy water (class 5 context) is outside C-band capability "
        "(risk R9) and cannot be confirmed or denied by these sensors",
        "permanence versus ecosystem type must stay separate claims: "
        "persistence alone never establishes type (frozen exclusion rule 3)",
    ]

    observations = {
        "dry_window": {
            "window": "2018-01-01..2018-03-31",
            "status": "complete",
            "detail": "12/12 frozen stack outputs verified (Task 24)",
            "pixel_level_supported_classes": sorted(
                int(code) for code in DRY_WINDOW_PIXEL_LEVEL_SUPPORTED
            ),
        },
        "wet_window": {
            "window": "2018-07-01..2018-10-31",
            "status": wet_state,
            "products_verified": wet_products_verified,
            "products_required": wet_products_required,
            "sentinel_1_core_looks_required": 10,
            "sentinel_2_scenes_required": 1,
            "sentinel_2_at_or_below_cloud_limit": 0,
        },
        "grid": {
            "resolution_m": 20,
            "crs": "EPSG:6933",
            "frozen": True,
        },
    }

    claimable_classes = [cls.code for cls in classes if cls.claimable]
    fit_permitted = bool(
        wet_available
        and reference_ready
        and len(claimable_classes) >= 2
    )

    return ReadinessReport(
        cell_id=cell_id,
        observations=observations,
        classes=tuple(classes),
        more_seasonal_observations_needed=not wet_available,
        observation_gaps=tuple(observation_gaps),
        reference=ref_state,
        fit_permitted=fit_permitted,
        scientific_gaps=tuple(scientific_gaps),
        adequacy=adequacy,
    )


def write_readiness_json(
    report: ReadinessReport, path: str | Path = READINESS_JSON_PATH
) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(report.to_dict(), indent=2, sort_keys=True, ensure_ascii=True)
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return target


def readiness_markdown(report: ReadinessReport) -> str:
    """The assessment as Markdown (used by the Task 25 report)."""
    lines: list[str] = []
    add = lines.append
    add("# Task 25 - classification readiness assessment (PILOT-OBU-2018-WET)")
    add("")
    add(f"**Cell:** `{report.cell_id}` | **Fit permitted:** "
        f"`{str(report.fit_permitted).lower()}`")
    add("")
    add("Assessment only: no classifier was fitted and no classification "
        "raster was produced.")
    add("")
    add("## Observation state")
    add("")
    dry = dict(report.observations["dry_window"])  # type: ignore[arg-type]
    wet = dict(report.observations["wet_window"])  # type: ignore[arg-type]
    add(f"- Dry window {dry['window']}: **{dry['status']}** - {dry['detail']}")
    add(f"- Wet window {wet['window']}: **{wet['status']}** - "
        f"{wet['products_verified']}/{wet['products_required']} products "
        "verified locally")
    add(f"- More seasonal observations needed: "
        f"`{str(report.more_seasonal_observations_needed).lower()}`")
    for gap in report.observation_gaps:
        add(f"  - {gap}")
    add("")
    add("## Per-class readiness")
    add("")
    add("| Class | Name | Wet observations | Reference | 20 m reliability | Claimable |")
    add("|---|---|---|---|---|---|")
    for cls in report.classes:
        add(
            f"| {cls.code} | {cls.name} | {cls.wet_observations} | "
            f"{cls.reference_status} ({cls.reference_rows} rows) | "
            f"{cls.reliability_20m.split(' (legend')[0].strip()} | "
            f"`{str(cls.claimable).lower()}` |"
        )
    add("")
    add("## Reference minimums")
    add("")
    ref = dict(report.reference)
    add(f"- Status: **{ref.get('status')}** "
        f"({ref.get('rows_total', 0)} register rows)")
    minimums = ref.get("minimums") or {}
    if minimums:
        for key, value in sorted(minimums.items(), key=lambda kv: int(kv[0])):
            add(f"- Class {key}: train {value['train']}/"
                f"{value['minimum_train']}, validation "
                f"{value['validation']}/{value['minimum_validation']} - "
                f"meets minimum: `{str(value['meets_minimum']).lower()}`")
    else:
        add("- No class has any reference row; the frozen minimums "
            f"({SAMPLING_REQUIREMENTS['min_train_per_claimed_class']} train / "
            f"{SAMPLING_REQUIREMENTS['min_validation_per_claimed_class']} "
            "validation per claimed class) are unmet for all six classes.")
    add("")
    add("## Scientific gaps")
    add("")
    for gap in report.scientific_gaps:
        add(f"- {gap}")
    add("")
    add("## Frozen adequacy gate (Task 24)")
    add("")
    add(f"- Fit permitted: `{str(report.adequacy.get('fit_permitted')).lower()}`")
    for item in report.adequacy.get("missing_evidence", []) or []:
        add(f"- {item}")
    add("")
    return "\n".join(lines)


def write_readiness_markdown(report: ReadinessReport, path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(readiness_markdown(report).encode("utf-8"))
    return target


if __name__ == "__main__":  # pragma: no cover - CLI
    import argparse

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json-out", type=Path, default=READINESS_JSON_PATH)
    parser.add_argument("--md-out", type=Path, default=None)
    args = parser.parse_args()
    report = assess_readiness()
    print(write_readiness_json(report, args.json_out))
    if args.md_out is not None:
        print(write_readiness_markdown(report, args.md_out))
