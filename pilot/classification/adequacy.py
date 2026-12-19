"""Pre-fit adequacy decision for the pilot classification (Task 24).

The protocol requires the fit/no-fit decision to be made **before** any
model is trained, from evidence rather than from optimism. This module
encodes that gate as a pure function: it takes the observed state of the
reference evidence and the legend's per-class dry-window support, and
returns a decision with its reasons. ``run_pilot_classification`` refuses to
fit unless the decision permits it.

Observed state for PILOT-OBU-2018-DRY (recorded in the decision log):

* no independent reference samples exist anywhere in the repository
  (``docs/datasets/validation_reference_assessment.md``; the only point and
  polygon assets are approved *comparison* layers that may never be used as
  reference);
* the approved window is one dry season, and the legend marks every class
  as unsupported at pixel level for that window.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Sequence

from pilot.classification.legend import (
    CLASS_ORDER,
    DRY_WINDOW_LIMITATION,
    DRY_WINDOW_PIXEL_LEVEL_SUPPORTED,
    LEGEND,
)
from pilot.classification.model import MIN_TRAIN_SAMPLES_PER_CLASS
from pilot.classification.samples import SAMPLING_REQUIREMENTS

#: Where the reference evidence would live if it existed. Absent today.
REFERENCE_SAMPLES_PATH = Path("data/reference/PILOT-OBU-2018-DRY/reference_samples.csv")

#: Independent evidence sources a reference set may draw from.
REQUIRED_REFERENCE_SOURCES = (
    "higher_resolution_imagery_interpretation",
    "published_reference_layer",
    "independent_hydrography_layer",
    "field_record",
    "expert_photo_record",
)


@dataclass(frozen=True)
class AdequacyDecision:
    """Whether a supervised fit is permitted, and exactly why (or why not)."""

    fit_permitted: bool
    missing_evidence: tuple[str, ...]
    requirements: Mapping[str, object]
    evidence: Mapping[str, object]
    notes: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict:
        return {
            "fit_permitted": self.fit_permitted,
            "missing_evidence": list(self.missing_evidence),
            "requirements": dict(self.requirements),
            "evidence": dict(self.evidence),
            "notes": list(self.notes),
            "dry_window_limitation": DRY_WINDOW_LIMITATION,
        }


def assess_pilot_adequacy(
    *,
    reference_samples_path: str | Path | None = REFERENCE_SAMPLES_PATH,
    reference_samples: Sequence[Mapping[str, object]] | None = None,
    feature_frame_ready: bool = True,
    window: str = "2018-01-01..2018-03-31 (dry season only)",
    cell_id: str = "PILOT-OBU-2018-DRY",
) -> AdequacyDecision:
    """Decide, from evidence, whether the pilot may be fitted.

    Every unmet requirement is reported; nothing is waived silently. A fit
    is permitted only when *all* of the following hold:

    1. independent reference samples exist, pass the schema validation and
       carry at least ``min_train_per_claimed_class`` training samples for
       every class to be claimed;
    2. every claimed class has pixel-level support in the observed window
       (``DRY_WINDOW_PIXEL_LEVEL_SUPPORTED``);
    3. the feature frame built from the frozen outputs is ready.
    """
    missing: list[str] = []
    evidence: dict[str, object] = {
        "cell_id": cell_id,
        "window": window,
        "legend_classes": [int(code) for code in CLASS_ORDER],
        "dry_window_supported_classes": sorted(
            int(code) for code in DRY_WINDOW_PIXEL_LEVEL_SUPPORTED
        ),
    }

    # 1. Reference evidence.
    rows: Sequence[Mapping[str, object]] | None = reference_samples
    if rows is None and reference_samples_path is not None:
        path = Path(reference_samples_path)
        if path.exists():
            import csv

            with path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
        else:
            rows = None
    if not rows:
        missing.append(
            "Independent reference samples: none exist. The repository "
            "contains no labelled reference set for the six-class legend "
            "(validation_reference_assessment.md); the only external point "
            "and polygon assets are approved comparison layers that may "
            "never serve as reference. A spatially balanced, independently "
            "interpreted sample set matching schema reference_samples_v1 "
            "is required before any supervised fit."
        )
        evidence["reference_samples"] = {
            "status": "absent",
            "path": str(REFERENCE_SAMPLES_PATH.as_posix()),
            "allowed_sources": list(REQUIRED_REFERENCE_SOURCES),
        }
    else:
        from pilot.classification.samples import validate_reference_samples

        try:
            samples = validate_reference_samples(rows)
        except ValueError as exc:
            missing.append(f"Independent reference samples: invalid ({exc}).")
            samples = []
        evidence["reference_samples"] = {
            "status": "present" if samples else "invalid",
            "count": len(samples),
        }
        if samples:
            per_class: dict[int, int] = {}
            for sample in samples:
                per_class[sample.ecosystem_class] = (
                    per_class.get(sample.ecosystem_class, 0) + 1
                )
            minimum = int(
                SAMPLING_REQUIREMENTS["min_train_per_claimed_class"]
            )
            short = {
                code: count for code, count in sorted(per_class.items())
                if code and count < minimum
            }
            evidence["reference_samples"]["per_class_counts"] = {
                str(code): count for code, count in sorted(per_class.items())
            }
            if short:
                missing.append(
                    "Independent reference samples: classes below the "
                    f"minimum of {minimum} samples per class: {short}."
                )
            represented = {code for code in per_class if code}
            if len(represented) < 2:
                missing.append(
                    "Independent reference samples: at least two classes "
                    "must be represented for a multiclass fit."
                )

    # 2. Per-class evidence in the observed window.
    unsupported = {
        str(int(code)): definition.dry_window_support
        for code, definition in sorted(LEGEND.items(), key=lambda kv: int(kv[0]))
        if code not in DRY_WINDOW_PIXEL_LEVEL_SUPPORTED
    }
    if unsupported:
        missing.append(
            "Per-class dry-window evidence: no legend class is supported at "
            "pixel level from the single approved dry-season window "
            f"({DRY_WINDOW_LIMITATION}). Unsupported classes: "
            f"{sorted(unsupported)}."
        )
        evidence["dry_window_unsupported_classes"] = unsupported

    # 3. Feature frame.
    if not feature_frame_ready:
        missing.append(
            "Feature frame: the frozen outputs could not be assembled on the "
            "20 m EPSG:6933 grid."
        )
    evidence["feature_frame_ready"] = feature_frame_ready
    evidence["min_train_samples_per_class"] = MIN_TRAIN_SAMPLES_PER_CLASS

    notes = (
        "The decision is recorded before any fit; when it refuses, only "
        "defensible intermediate layers may be produced and they must not "
        "be labelled a classification.",
        "The openEO paired-route comparison is abandoned; no openEO job is "
        "part of this gate.",
    )
    return AdequacyDecision(
        fit_permitted=not missing,
        missing_evidence=tuple(missing),
        requirements=dict(SAMPLING_REQUIREMENTS),
        evidence=evidence,
        notes=notes,
    )
