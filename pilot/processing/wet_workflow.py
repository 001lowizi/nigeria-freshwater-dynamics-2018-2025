"""Wet-season processing workflow for ``PILOT-OBU-2018-WET`` (Task 26).

This module is the executable bridge between the Task 25 manual-download
register and the frozen processing chain of Tasks 20-22.  It changes none of
the approved recipes, grid, windows or storage controls: it only prepares the
exact command sequence that consumes the staged wet-season products once the
researcher has downloaded, verified and staged them.

Workflow (24 steps, all offline)::

    verify            manual_ingest.verify_downloads + write_verification
    stage             manual_ingest.stage_verified (AOI-clipped subsets only)
    primary_manifest  combine the S2 fallback (S2_20181027) and the anchor S1
                      look (S1_20180904) into one primary-pair acquisition
                      manifest, exactly as Task 20 combined its primary pair
    process_cell      optical chain + anchor S1 sigma nought -> primary/
    rtc S1_20180904   gamma nought for the anchor look -> primary/
    for each of the 9 other S1 looks (chronological):
        sigma0        process_sigma0 -> data/processed/<cell>/<label>/
        rtc           process_rtc    -> data/processed/<cell>/<label>/
    stack             process_stack -> data/processed/<cell>/

The RTC stage needs a staging directory that carries the staged S1 SAFE
subset plus ``dem/``.  No new DEM is acquired: the verified GLO-30 directory
of ``PILOT-OBU-2018-DRY`` is copied unchanged into ``data/rtcw/<label>/``.

The workflow stops at the **verified observation stack**.  It does not run
classification: the Task 24 supervised fit is refused, and the frozen
feature frame still targets the dry-season stack, so any wet-season
classification attempt is a separate authorised task.

Commands (run from the repository root so the relative paths recorded in the
manifests resolve identically to the dry-season manifests)::

    python -m pilot.processing.wet_workflow --plan
    python -m pilot.processing.wet_workflow --status
    python -m pilot.processing.wet_workflow --run

``--run`` verifies local downloads first and refuses with a clear error when
fewer than all required products are verified locally (nothing is written in
that case).  Completed steps are skipped on resume, so the workflow is
idempotent at step granularity.  All step callables can be injected through
:class:`StepCallables` for offline tests without ``sarsen`` or imagery.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from pilot.acquisition import manual_ingest
from pilot.acquisition.workload import get_cell
from pilot.processing import pipeline, rtc, stack

CELL_ID = "PILOT-OBU-2018-WET"
AOI = "OBU"
TASK = "Task 26 — wet-season processing workflow preparation"
SCHEMA_VERSION = "1.0"

DEFAULT_INDEX_REL = "docs/datasets/task19_stac_candidate_index.json"
REGISTER_REL = "docs/datasets/task25_PILOT-OBU-2018-WET_manual_download_register.md"
VERIFICATION_REPORT_REL = "docs/datasets/task25_PILOT-OBU-2018-WET_ingestion_verification.json"
#: Per-product acquisition manifests written by ``manual_ingest.stage_product``.
STAGED_MANIFEST_PREFIX = manual_ingest.MANIFEST_PREFIX
TASK26_PREFIX = "task26_PILOT-OBU-2018-WET_"
PRIMARY_ACQUISITION_MANIFEST_REL = f"docs/datasets/{TASK26_PREFIX}acquisition_primary.json"
PRIMARY_PROCESSING_MANIFEST_REL = f"docs/datasets/{TASK26_PREFIX}processing.json"
STACK_MANIFEST_REL = f"docs/datasets/{TASK26_PREFIX}stack.json"

DOWNLOADS_REL = f"data/downloads/{CELL_ID}"
INTERIM_REL = f"data/interim/{CELL_ID}"
PROCESSED_REL = f"data/processed/{CELL_ID}"
RTCW_REL = "data/rtcw"
LEDGER_REL = "data/aggregate_ledger.json"
LOCK_REL = "data/single_job.lock"
DRY_DEM_REL = "data/interim/PILOT-OBU-2018-DRY/dem"

PRIMARY_OUTPUT_DIR_REL = f"{PROCESSED_REL}/primary"

#: Staged S1 files copied into the per-look RTC working directory.
RTC_STAGED_FILES: tuple[str, ...] = (
    "S1_manifest.safe",
    "S1_schema-calibration-vv.xml",
    "S1_schema-calibration-vh.xml",
    "S1_schema-noise-vv.xml",
    "S1_schema-noise-vh.xml",
    "S1_schema-product-vv.xml",
    "S1_schema-product-vh.xml",
    "S1_vv.tif",
    "S1_vh.tif",
)

PRIMARY_RASTERS: tuple[str, ...] = (
    "S2_reflectance_20m.tif",
    "S2_indices_20m.tif",
    "S2_valid_fraction_20m.tif",
    "S2_quality_20m.tif",
    "S1_sigma0_linear.tif",
    "S1_sigma0_db.tif",
)
SIGMA0_RASTERS: tuple[str, ...] = ("S1_sigma0_linear.tif", "S1_sigma0_db.tif")
RTC_RASTERS: tuple[str, ...] = (
    "S1_gamma0_linear.tif",
    "S1_gamma0_db.tif",
    "S1_gamma0_quality.tif",
)
STACK_OUTPUTS: tuple[str, ...] = (
    "S2_features_composite_20m.tif",
    "S1_gamma0_composite_db.tif",
    "observation_support_20m.tif",
    "S1_engineering_water_class_20m.tif",
)

STOPPED_AT = (
    "verified observation stack (data/processed/PILOT-OBU-2018-WET); classification fit is "
    "not part of this workflow"
)
CLASSIFICATION_NOTE = (
    "No classification step is included. The Task 24 supervised fit is refused (no independent "
    "reference samples; no legend class supported at pixel level from the dry window alone), and "
    "pilot/classification/features.py still targets the dry-season stack manifest and cell. A "
    "wet-season classification attempt is a separate authorised task and must not be inferred "
    "from this workflow."
)


class WetWorkflowError(RuntimeError):
    """The wet-season workflow cannot proceed or an output is missing."""


@dataclass(frozen=True)
class StepCallables:
    """Step implementations; override in tests to run offline with stubs."""

    required_products: Callable[..., list] = manual_ingest.required_products
    verify_downloads: Callable[..., Mapping[str, Any]] = manual_ingest.verify_downloads
    write_verification: Callable[..., Path] = manual_ingest.write_verification
    stage_verified: Callable[..., list] = manual_ingest.stage_verified
    process_cell: Callable[..., Mapping[str, Any]] = pipeline.process_cell
    process_sigma0: Callable[..., Mapping[str, Any]] = pipeline.process_sigma0
    process_rtc: Callable[..., Mapping[str, Any]] = rtc.process_rtc
    process_stack: Callable[..., Mapping[str, Any]] = stack.process_stack


# --------------------------------------------------------------------------
# Naming helpers
# --------------------------------------------------------------------------


def staged_manifest_rel(label: str) -> str:
    return f"docs/datasets/{STAGED_MANIFEST_PREFIX}{label}.json"


def sigma0_manifest_rel(label: str) -> str:
    return f"docs/datasets/{TASK26_PREFIX}sigma0_{label}.json"


def rtc_manifest_rel(label: str) -> str:
    return f"docs/datasets/{TASK26_PREFIX}rtc_{label}.json"


def processed_dir_rel(label: str) -> str:
    return f"{PROCESSED_REL}/{label}"


def rtc_staging_dir_rel(label: str) -> str:
    return f"{RTCW_REL}/{label}"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _record_path(root: Path, rel: str | Path) -> Path:
    """Path argument relative to the current directory (repo convention)."""
    return Path(os.path.relpath(Path(root).resolve() / rel, Path.cwd().resolve()))


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _is_complete(root_path: Path, outputs: Sequence[str]) -> bool:
    return bool(outputs) and all((root_path / rel).is_file() for rel in outputs)


# --------------------------------------------------------------------------
# Register → labels
# --------------------------------------------------------------------------


def _classify_specs(specs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    if not specs:
        raise WetWorkflowError("The Task 25 register returned no wet-season products.")
    optical = [dict(s) for s in specs if s.get("sensor") == "S2"]
    s1 = sorted(
        (dict(s) for s in specs if s.get("sensor") == "S1"),
        key=lambda s: (str(s.get("acquisition_date")), str(s.get("label"))),
    )
    if len(optical) != 1:
        raise WetWorkflowError(
            f"Expected exactly one registered S2 fallback scene, found {len(optical)}."
        )
    anchors = [s for s in s1 if s.get("is_anchor")]
    if len(anchors) != 1:
        raise WetWorkflowError(
            f"Expected exactly one anchor S1 look in the register, found {len(anchors)}."
        )
    anchor = anchors[0]
    others = [s for s in s1 if s is not anchor]
    return {
        "optical": optical[0],
        "anchor": anchor,
        "s1_sorted": s1,
        "other_s1": others,
    }


# --------------------------------------------------------------------------
# Plan
# --------------------------------------------------------------------------


def plan_wet_processing(
    root: str | Path = ".", *, specs: Sequence[Mapping[str, Any]] | None = None
) -> dict[str, Any]:
    """Return the deterministic wet-season processing plan and on-disk status."""
    root_path = Path(root)
    if specs is None:
        specs = manual_ingest.required_products(CELL_ID, root_path / DEFAULT_INDEX_REL)
    specs = [dict(s) for s in specs]
    groups = _classify_specs(specs)
    optical, anchor = groups["optical"], groups["anchor"]
    other_s1 = groups["other_s1"]
    s1_sorted = groups["s1_sorted"]
    cell = get_cell(CELL_ID)

    verification_path = root_path / VERIFICATION_REPORT_REL
    verification = _read_json(verification_path) if verification_path.is_file() else None
    verdicts = {
        str(record.get("item_id")): record
        for record in (verification or {}).get("records", [])
    }

    products: list[dict[str, Any]] = []
    for spec in specs:
        label = str(spec["label"])
        item_id = str(spec["item_id"])
        record = verdicts.get(item_id, {})
        verdict = str(record.get("verdict", "not_downloaded"))
        if spec.get("sensor") == "S2":
            role = "primary optical (S2 fallback; cloudy evidence-only scene)"
        elif spec.get("is_anchor"):
            role = "anchor S1 look (paired with the S2 fallback)"
        else:
            role = "additional S1 look (sigma nought then gamma nought RTC)"
        products.append(
            {
                "label": label,
                "sensor": str(spec.get("sensor")),
                "acquisition_date": str(spec.get("acquisition_date")),
                "item_id": item_id,
                "product_name": spec.get("product_name"),
                "register_role": spec.get("role"),
                "workflow_role": role,
                "is_anchor": bool(spec.get("is_anchor")),
                "cloud_cover_percent": spec.get("cloud_cover_percent"),
                "expected_total_bytes": int(spec.get("expected_total_bytes") or 0),
                "verdict": verdict,
                "verified": verdict == "verified",
                "staged": (root_path / staged_manifest_rel(label)).is_file(),
                "download_dir": f"{DOWNLOADS_REL}/{item_id}",
                "staging_dir": f"{INTERIM_REL}/{label}",
                "staged_manifest": staged_manifest_rel(label),
            }
        )

    verified_products = sum(1 for p in products if p["verified"])
    staged_products = sum(1 for p in products if p["staged"])
    expected_bytes = sum(p["expected_total_bytes"] for p in products)

    steps: list[dict[str, Any]] = []

    def add_step(
        step_id: str,
        stage: str,
        title: str,
        description: str,
        outputs: Sequence[str],
        depends_on: Sequence[str] = (),
        **extra: Any,
    ) -> None:
        steps.append(
            {
                "order": len(steps) + 1,
                "id": step_id,
                "stage": stage,
                "title": title,
                "description": description,
                "depends_on": list(depends_on),
                "outputs": list(outputs),
                **extra,
            }
        )

    optical_label = str(optical["label"])
    anchor_label = str(anchor["label"])

    add_step(
        "verify",
        "verification",
        "Verify manual downloads",
        (
            "Run manual_ingest.verify_downloads offline over data/downloads/PILOT-OBU-2018-WET "
            "and write docs/datasets/task25_PILOT-OBU-2018-WET_ingestion_verification.json. "
            "--run refuses before any processing unless all registered products verify."
        ),
        [VERIFICATION_REPORT_REL],
        call="pilot.acquisition.manual_ingest.verify_downloads",
    )
    add_step(
        "stage",
        "staging",
        "Stage AOI-clipped subsets",
        (
            "Run manual_ingest.stage_verified for every verified product not yet staged: "
            "AOI-clipped subsets only under data/interim/PILOT-OBU-2018-WET/<label>/ and per-"
            "product acquisition manifests task25_PILOT-OBU-2018-WET_acquisition_<label>.json."
        ),
        [staged_manifest_rel(p["label"]) for p in products],
        depends_on=["verify"],
        call="pilot.acquisition.manual_ingest.stage_verified",
    )
    add_step(
        "primary_manifest",
        "manifest",
        "Build combined primary-pair acquisition manifest",
        (
            f"Merge the staged records of {optical_label} (S2 fallback) and {anchor_label} "
            "(anchor S1) unchanged into docs/datasets/task26_PILOT-OBU-2018-WET_acquisition_"
            "primary.json, mirroring the Task 20 primary-pair combined manifest."
        ),
        [PRIMARY_ACQUISITION_MANIFEST_REL],
        depends_on=["stage"],
        call="pilot.processing.wet_workflow.build_primary_acquisition_manifest",
        inputs=[staged_manifest_rel(optical_label), staged_manifest_rel(anchor_label)],
    )
    add_step(
        "process_cell",
        "optical_and_anchor_sigma0",
        "Process S2 fallback + anchor S1 sigma nought (process_cell)",
        (
            "Approved process_cell recipe on the combined primary manifest: S2 L2A reflectance, "
            "NDWI/MNDWI/NDVI and anchor S1 sigma nought into data/processed/PILOT-OBU-2018-WET/"
            "primary/."
        ),
        [PRIMARY_PROCESSING_MANIFEST_REL]
        + [f"{PRIMARY_OUTPUT_DIR_REL}/{name}" for name in PRIMARY_RASTERS],
        depends_on=["primary_manifest"],
        call="pilot.processing.pipeline.process_cell",
        acquisition_manifest=PRIMARY_ACQUISITION_MANIFEST_REL,
        staging_dir=INTERIM_REL,
        output_dir=PRIMARY_OUTPUT_DIR_REL,
        provenance_path=PRIMARY_PROCESSING_MANIFEST_REL,
    )
    add_step(
        f"rtc_{anchor_label}",
        "anchor_rtc",
        f"Gamma-nought RTC for anchor look {anchor_label}",
        (
            f"Copy the staged {anchor_label} SAFE subset and the verified dry-season DEM into "
            f"data/rtcw/{anchor_label}/, then run process_rtc on the combined primary manifest "
            "into primary/ (preserves the anchor sigma nought rasters written by process_cell)."
        ),
        [rtc_manifest_rel(anchor_label)]
        + [f"{PRIMARY_OUTPUT_DIR_REL}/{name}" for name in RTC_RASTERS],
        depends_on=["process_cell"],
        call="pilot.processing.rtc.process_rtc",
        acquisition_manifest=PRIMARY_ACQUISITION_MANIFEST_REL,
        staging_dir=rtc_staging_dir_rel(anchor_label),
        output_dir=PRIMARY_OUTPUT_DIR_REL,
        provenance_path=rtc_manifest_rel(anchor_label),
        dem_source=DRY_DEM_REL,
    )

    for spec in other_s1:
        label = str(spec["label"])
        add_step(
            f"sigma0_{label}",
            "s1_sigma0",
            f"Sigma nought for {label} (process_sigma0)",
            (
                f"Run process_sigma0 on the staged {label} manifest into "
                f"data/processed/PILOT-OBU-2018-WET/{label}/."
            ),
            [sigma0_manifest_rel(label)]
            + [f"{processed_dir_rel(label)}/{name}" for name in SIGMA0_RASTERS],
            depends_on=["stage"],
            call="pilot.processing.pipeline.process_sigma0",
            acquisition_manifest=staged_manifest_rel(label),
            staging_dir=f"{INTERIM_REL}/{label}",
            output_dir=processed_dir_rel(label),
            provenance_path=sigma0_manifest_rel(label),
        )
        add_step(
            f"rtc_{label}",
            "s1_rtc",
            f"Gamma-nought RTC for {label} (process_rtc)",
            (
                f"Copy the staged {label} SAFE subset and the verified dry-season DEM into "
                f"data/rtcw/{label}/, then run process_rtc into data/processed/"
                f"PILOT-OBU-2018-WET/{label}/."
            ),
            [rtc_manifest_rel(label)]
            + [f"{processed_dir_rel(label)}/{name}" for name in RTC_RASTERS],
            depends_on=[f"sigma0_{label}"],
            call="pilot.processing.rtc.process_rtc",
            acquisition_manifest=staged_manifest_rel(label),
            staging_dir=rtc_staging_dir_rel(label),
            output_dir=processed_dir_rel(label),
            provenance_path=rtc_manifest_rel(label),
            dem_source=DRY_DEM_REL,
        )

    add_step(
        "stack",
        "observation_stack",
        "Assemble the wet-season observation stack (process_stack)",
        (
            "Run process_stack with the combined primary manifest plus the 9 other staged S1 "
            "manifests, the primary process_cell manifest as optical_manifest and all 10 RTC "
            "manifests; writes the frozen composites/support rasters and docs/datasets/"
            "task26_PILOT-OBU-2018-WET_stack.json. This is where the workflow stops."
        ),
        [STACK_MANIFEST_REL] + [f"{PROCESSED_REL}/{name}" for name in STACK_OUTPUTS],
        depends_on=["primary_manifest", f"rtc_{anchor_label}"]
        + [f"rtc_{s['label']}" for s in other_s1],
        call="pilot.processing.stack.process_stack",
        acquisition_manifests=[PRIMARY_ACQUISITION_MANIFEST_REL]
        + [staged_manifest_rel(str(s["label"])) for s in other_s1],
        optical_manifest=PRIMARY_PROCESSING_MANIFEST_REL,
        rtc_manifests=[rtc_manifest_rel(str(s["label"])) for s in s1_sorted],
        staging_dir=INTERIM_REL,
        output_dir=PROCESSED_REL,
        provenance_path=STACK_MANIFEST_REL,
    )

    verify_complete = bool(
        verification is not None
        and products
        and all(p["verified"] for p in products)
        and verification.get("summary", {}).get("verified") == len(products)
    )
    plan = {
        "schema_version": SCHEMA_VERSION,
        "task": TASK,
        "cell_id": CELL_ID,
        "aoi": AOI,
        "workflow_status": "complete" if verify_complete else "waiting_for_manual_download",
        "window": {
            "start_inclusive": cell.start_date.isoformat(),
            "end_inclusive": cell.end_date.isoformat(),
            "bin_rule": (
                "half-month bins: days 1-15 (half 0) and 16-end (half 1) of each month "
                "inside the window (frozen process_stack rule)"
            ),
        },
        "register": REGISTER_REL,
        "verification_report": VERIFICATION_REPORT_REL,
        "primary_optical": optical_label,
        "anchor_s1": anchor_label,
        "s1_looks_chronological": [str(s["label"]) for s in s1_sorted],
        "products": products,
        "totals": {
            "products": len(products),
            "verified": verified_products,
            "not_verified": len(products) - verified_products,
            "staged": staged_products,
            "expected_total_bytes": expected_bytes,
            "verified_expected_bytes": sum(
                p["expected_total_bytes"] for p in products if p["verified"]
            ),
        },
        "steps": steps,
        "step_count": len(steps),
        "steps_complete": 0,
        "stopped_at": STOPPED_AT,
        "classification_note": CLASSIFICATION_NOTE,
        "dem_policy": (
            f"No new DEM is acquired. Each RTC step copies the verified dry-season GLO-30 "
            f"directory {DRY_DEM_REL}/ unchanged into data/rtcw/<label>/dem/."
        ),
        "storage_note": (
            "Raw downloads in data/downloads/PILOT-OBU-2018-WET/ are temporary and deleted after "
            "staging; staged subsets live in data/interim/PILOT-OBU-2018-WET/<label>/; outputs "
            "live in data/processed/PILOT-OBU-2018-WET/; RTC staging copies live in data/rtcw/. "
            "All are gitignored."
        ),
    }
    _finalise_steps(root_path, plan, verify_complete=verify_complete)
    return plan


def _finalise_steps(
    root_path: Path, plan: dict[str, Any], *, verify_complete: bool | None = None
) -> None:
    steps = plan["steps"]
    for step in steps:
        if step["id"] == "verify" and verify_complete is not None:
            complete = bool(verify_complete)
        else:
            complete = _is_complete(root_path, step["outputs"])
        step["status"] = "complete" if complete else "pending"
    by_id = {step["id"]: step for step in steps}
    for step in steps:
        blockers = [
            dep for dep in step["depends_on"] if by_id[dep]["status"] != "complete"
        ]
        step["blocked_by"] = blockers
        step["ready"] = step["status"] != "complete" and not blockers
    plan["steps_complete"] = sum(1 for step in steps if step["status"] == "complete")
    complete = plan["steps_complete"] == len(steps)
    if complete:
        plan["workflow_status"] = "complete"
    elif plan["workflow_status"] == "complete":
        plan["workflow_status"] = "in_progress"


# --------------------------------------------------------------------------
# Step implementations
# --------------------------------------------------------------------------


def build_primary_acquisition_manifest(
    root: str | Path = ".", *, specs: Sequence[Mapping[str, Any]] | None = None
) -> dict[str, Any]:
    """Merge the S2 fallback and anchor S1 staged records into one manifest."""
    root_path = Path(root)
    if specs is None:
        specs = manual_ingest.required_products(CELL_ID, root_path / DEFAULT_INDEX_REL)
    groups = _classify_specs(specs)
    optical, anchor = groups["optical"], groups["anchor"]
    cell = get_cell(CELL_ID)

    sources: dict[str, dict[str, Any]] = {}
    docs: list[dict[str, Any]] = []
    for role, spec in (("primary_optical", optical), ("anchor_s1", anchor)):
        label = str(spec["label"])
        rel = staged_manifest_rel(label)
        path = root_path / rel
        if not path.is_file():
            raise WetWorkflowError(
                f"Staged acquisition manifest missing for {label}: {rel}. "
                "Run the stage step before building the primary manifest."
            )
        doc = _read_json(path)
        if doc.get("cell_id") != CELL_ID:
            raise WetWorkflowError(
                f"{rel}: cell_id {doc.get('cell_id')!r} != {CELL_ID!r}."
            )
        aoi = tuple(float(v) for v in doc.get("aoi_bounds_wgs84", []))
        if aoi != tuple(cell.bbox):
            raise WetWorkflowError(
                f"{rel}: AOI bounds {aoi!r} differ from the approved OBU bounds."
            )
        records = list(doc.get("records") or [])
        if not records:
            raise WetWorkflowError(f"{rel}: manifest carries no records.")
        item_id = str(spec["item_id"])
        wrong = sorted({str(r.get("item_id")) for r in records if str(r.get("item_id")) != item_id})
        if wrong:
            raise WetWorkflowError(
                f"{rel}: records for unexpected items {wrong} (expected {item_id})."
            )
        docs.append(doc)
        sources[role] = {
            "label": label,
            "item_id": item_id,
            "manifest": rel,
            "sha256": manual_ingest.hash_file(path),
            "records": len(records),
        }

    records = [dict(r) for r in docs[0]["records"]] + [dict(r) for r in docs[1]["records"]]
    manifest = {
        "schema_version": 1,
        "cell_id": CELL_ID,
        "aoi_bounds_wgs84": [float(v) for v in docs[0]["aoi_bounds_wgs84"]],
        "generated_at_utc": _now(),
        "route": "manual_download_aoi_clip_combined_primary",
        "endpoint": "local_manual_download",
        "source_index": docs[0].get("source_index", DEFAULT_INDEX_REL),
        "credentials": {
            "source": "manual download by the researcher (no automated access)",
            "server_validated": False,
            "validation": "staged files already verified against pinned sizes and SHA-256",
            "values_recorded": False,
        },
        "primary_optical": {
            "label": sources["primary_optical"]["label"],
            "item_id": sources["primary_optical"]["item_id"],
            "staged_manifest": sources["primary_optical"]["manifest"],
            "staged_manifest_sha256": sources["primary_optical"]["sha256"],
        },
        "anchor_s1": {
            "label": sources["anchor_s1"]["label"],
            "item_id": sources["anchor_s1"]["item_id"],
            "staged_manifest": sources["anchor_s1"]["manifest"],
            "staged_manifest_sha256": sources["anchor_s1"]["sha256"],
        },
        "note": (
            "Combined primary-pair acquisition manifest for PILOT-OBU-2018-WET, built like the "
            "Task 20 dry-season primary-pair manifest: the S2 fallback optical records and the "
            "anchor S1 records are copied unchanged from their per-product staged manifests "
            "(their output paths already point into data/interim/PILOT-OBU-2018-WET/<label>/)."
        ),
        "totals": {
            "objects": len(records),
            "records_primary_optical": sources["primary_optical"]["records"],
            "records_anchor_s1": sources["anchor_s1"]["records"],
            "staged_bytes": sum(int(r["output"]["size_bytes"]) for r in records),
        },
        "records": records,
    }
    _write_json(root_path / PRIMARY_ACQUISITION_MANIFEST_REL, manifest)
    return {
        "manifest": PRIMARY_ACQUISITION_MANIFEST_REL,
        "records": len(records),
        "sha256": manual_ingest.hash_file(root_path / PRIMARY_ACQUISITION_MANIFEST_REL),
    }


def prepare_rtc_staging(root: str | Path, label: str) -> dict[str, Any]:
    """Copy one staged S1 subset + the verified dry DEM into ``data/rtcw/<label>/``."""
    root_path = Path(root)
    staged_dir = root_path / INTERIM_REL / label
    dest_dir = root_path / RTCW_REL / label
    dem_src = root_path / DRY_DEM_REL

    missing = [name for name in RTC_STAGED_FILES if not (staged_dir / name).is_file()]
    if missing:
        raise WetWorkflowError(
            f"Staged S1 subset for {label} is incomplete in {INTERIM_REL}/{label}: "
            f"missing {', '.join(missing)}."
        )
    if not dem_src.is_dir():
        raise WetWorkflowError(
            f"Verified dry-season DEM directory is missing: {DRY_DEM_REL}. This workflow copies "
            "the existing verified GLO-30 DEM and never acquires a new one; restore the dry "
            "interim DEM before running RTC."
        )
    dem_files = sorted(p for p in dem_src.iterdir() if p.is_file())
    names = {p.name for p in dem_files}
    if (
        "acquisition_raw.json" not in names
        or not any(name.endswith("_DEM.tif") for name in names)
        or len([name for name in names if name.startswith("Copernicus_DSM_10_") and name.endswith(".xml")]) != 1
    ):
        raise WetWorkflowError(
            f"{DRY_DEM_REL} does not look like the verified dry-season GLO-30 directory "
            "(expected exactly one *_DEM.tif, one Copernicus_DSM_10_*.xml and acquisition_raw.json)."
        )

    dest_dir.mkdir(parents=True, exist_ok=True)
    for name in RTC_STAGED_FILES:
        shutil.copy2(staged_dir / name, dest_dir / name)
    dem_dest = dest_dir / "dem"
    dem_dest.mkdir(exist_ok=True)
    for source in dem_files:
        shutil.copy2(source, dem_dest / source.name)

    return {
        "label": label,
        "rtc_staging_dir": rtc_staging_dir_rel(label),
        "staged_s1_files_copied": len(RTC_STAGED_FILES),
        "dem_source": DRY_DEM_REL,
        "dem_files_copied": len(dem_files),
    }


def _build_actions(
    root_path: Path,
    specs: Sequence[Mapping[str, Any]],
    callables: StepCallables,
    plan: Mapping[str, Any],
) -> dict[str, Callable[[], dict[str, Any]]]:
    groups = _classify_specs(specs)
    optical_label = str(groups["optical"]["label"])
    anchor_label = str(groups["anchor"]["label"])
    other_s1 = groups["other_s1"]
    s1_sorted = groups["s1_sorted"]

    index_arg = _record_path(root_path, DEFAULT_INDEX_REL)
    downloads_arg = _record_path(root_path, DOWNLOADS_REL)
    staging_root_arg = _record_path(root_path, INTERIM_REL)
    datasets_arg = _record_path(root_path, "docs/datasets")
    ledger_arg = _record_path(root_path, LEDGER_REL)
    lock_arg = _record_path(root_path, LOCK_REL)

    def _manifest_summary(result: Any) -> dict[str, Any]:
        out: dict[str, Any] = {}
        if isinstance(result, Mapping):
            for key in ("stage", "cell_id", "generated_at_utc"):
                if key in result:
                    out[key] = result[key]
            if isinstance(result.get("outputs"), list):
                out["outputs"] = [str(o.get("name")) for o in result["outputs"] if isinstance(o, Mapping)]
        return out

    def action_verify() -> dict[str, Any]:
        report = callables.verify_downloads(
            specs=list(specs),
            cell_id=CELL_ID,
            index_path=index_arg,
            download_root=downloads_arg,
        )
        summary = dict(report.get("summary") or {})
        required = len(specs)
        verified = int(summary.get("verified", 0))
        rejected = int(summary.get("rejected", 0))
        not_downloaded = int(summary.get("not_downloaded", 0))
        if verified != required or rejected != 0 or not_downloaded != 0:
            raise WetWorkflowError(
                f"refusing to run: {verified}/{required} required {CELL_ID} products are "
                f"verified locally (rejected={rejected}, not_downloaded={not_downloaded}). "
                f"Follow {REGISTER_REL} to download the missing products into "
                f"{DOWNLOADS_REL}/<item_id>/, then re-run. No processing was started."
            )
        target = callables.write_verification(
            report, _record_path(root_path, VERIFICATION_REPORT_REL)
        )
        return {"verification_report": VERIFICATION_REPORT_REL, "summary": summary, "written": str(target)}

    def action_stage() -> dict[str, Any]:
        report_path = root_path / VERIFICATION_REPORT_REL
        if not report_path.is_file():
            raise WetWorkflowError(f"Verification report missing: {VERIFICATION_REPORT_REL}.")
        report = _read_json(report_path)
        verified_records = [
            r for r in report.get("records", []) if r.get("verdict") == "verified"
        ]
        if len(verified_records) != len(specs):
            raise WetWorkflowError(
                f"Verification report holds {len(verified_records)}/{len(specs)} verified "
                "products; re-run the verify step."
            )
        pending = [
            r
            for r in verified_records
            if not (root_path / staged_manifest_rel(str(r["label"]))).is_file()
        ]
        filtered = dict(report)
        filtered["records"] = pending
        staged_now: list[str] = []
        if pending:
            manifests = callables.stage_verified(
                CELL_ID,
                index_path=index_arg,
                report=filtered,
                download_root=downloads_arg,
                staging_root=staging_root_arg,
                provenance_dir=datasets_arg,
                ledger_path=ledger_arg,
                lock_path=lock_arg,
            )
            staged_now = [
                str((m or {}).get("provenance_path") or "") for m in (manifests or [])
            ]
        missing = [
            staged_manifest_rel(str(s["label"]))
            for s in specs
            if not (root_path / staged_manifest_rel(str(s["label"]))).is_file()
        ]
        if missing:
            raise WetWorkflowError(
                "Staging finished but these per-product manifests are missing: "
                + ", ".join(missing)
            )
        return {
            "already_staged": [
                str(r["label"])
                for r in verified_records
                if (root_path / staged_manifest_rel(str(r["label"]))).is_file()
                and r not in pending
            ],
            "newly_staged_labels": [str(r["label"]) for r in pending],
            "returned_manifests": staged_now,
        }

    def action_primary_manifest() -> dict[str, Any]:
        return build_primary_acquisition_manifest(root_path, specs=specs)

    def action_process_cell() -> dict[str, Any]:
        result = callables.process_cell(
            CELL_ID,
            acquisition_manifest=_record_path(root_path, PRIMARY_ACQUISITION_MANIFEST_REL),
            staging_dir=staging_root_arg,
            output_dir=_record_path(root_path, PRIMARY_OUTPUT_DIR_REL),
            provenance_path=_record_path(root_path, PRIMARY_PROCESSING_MANIFEST_REL),
            ledger_path=ledger_arg,
            lock_path=lock_arg,
        )
        return {"provenance": PRIMARY_PROCESSING_MANIFEST_REL, **_manifest_summary(result)}

    def make_rtc_action(label: str, acquisition_rel: str, output_dir_rel: str) -> Callable[[], dict[str, Any]]:
        def action_rtc() -> dict[str, Any]:
            staging = prepare_rtc_staging(root_path, label)
            result = callables.process_rtc(
                CELL_ID,
                acquisition_manifest=_record_path(root_path, acquisition_rel),
                staging_dir=_record_path(root_path, rtc_staging_dir_rel(label)),
                output_dir=_record_path(root_path, output_dir_rel),
                provenance_path=_record_path(root_path, rtc_manifest_rel(label)),
                ledger_path=ledger_arg,
                lock_path=lock_arg,
            )
            return {
                "provenance": rtc_manifest_rel(label),
                "staging": staging,
                **_manifest_summary(result),
            }

        return action_rtc

    def make_sigma0_action(label: str) -> Callable[[], dict[str, Any]]:
        def action_sigma0() -> dict[str, Any]:
            result = callables.process_sigma0(
                CELL_ID,
                acquisition_manifest=_record_path(root_path, staged_manifest_rel(label)),
                staging_dir=_record_path(root_path, f"{INTERIM_REL}/{label}"),
                output_dir=_record_path(root_path, processed_dir_rel(label)),
                provenance_path=_record_path(root_path, sigma0_manifest_rel(label)),
                ledger_path=ledger_arg,
                lock_path=lock_arg,
            )
            return {"provenance": sigma0_manifest_rel(label), **_manifest_summary(result)}

        return action_sigma0

    def action_stack() -> dict[str, Any]:
        result = callables.process_stack(
            CELL_ID,
            acquisition_manifests=[
                _record_path(root_path, PRIMARY_ACQUISITION_MANIFEST_REL)
            ]
            + [_record_path(root_path, staged_manifest_rel(str(s["label"]))) for s in other_s1],
            optical_manifest=_record_path(root_path, PRIMARY_PROCESSING_MANIFEST_REL),
            rtc_manifests=[
                _record_path(root_path, rtc_manifest_rel(str(s["label"]))) for s in s1_sorted
            ],
            staging_dir=staging_root_arg,
            output_dir=_record_path(root_path, PROCESSED_REL),
            provenance_path=_record_path(root_path, STACK_MANIFEST_REL),
            ledger_path=ledger_arg,
            lock_path=lock_arg,
        )
        return {"provenance": STACK_MANIFEST_REL, **_manifest_summary(result)}

    actions: dict[str, Callable[[], dict[str, Any]]] = {
        "verify": action_verify,
        "stage": action_stage,
        "primary_manifest": action_primary_manifest,
        "process_cell": action_process_cell,
        f"rtc_{anchor_label}": make_rtc_action(
            anchor_label, PRIMARY_ACQUISITION_MANIFEST_REL, PRIMARY_OUTPUT_DIR_REL
        ),
    }
    for spec in other_s1:
        label = str(spec["label"])
        actions[f"sigma0_{label}"] = make_sigma0_action(label)
        actions[f"rtc_{label}"] = make_rtc_action(
            label, staged_manifest_rel(label), processed_dir_rel(label)
        )
    actions["stack"] = action_stack
    expected_ids = [step["id"] for step in plan["steps"]]
    if sorted(actions) != sorted(expected_ids):
        raise WetWorkflowError(
            "internal workflow mismatch: actions do not match planned steps "
            f"(actions={sorted(actions)}, steps={sorted(expected_ids)})."
        )
    return actions


# --------------------------------------------------------------------------
# Run
# --------------------------------------------------------------------------


def run_wet_processing(
    root: str | Path = ".",
    *,
    callables: StepCallables | None = None,
    specs: Sequence[Mapping[str, Any]] | None = None,
    log: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Verify, stage and process the wet-season cell up to the verified stack.

    Refuses with :class:`WetWorkflowError` when the manual downloads are not
    all verified; nothing is written in that case.  Completed steps are
    skipped on resume.
    """
    root_path = Path(root)
    callables = callables or StepCallables()
    if specs is None:
        specs = callables.required_products(
            CELL_ID, _record_path(root_path, DEFAULT_INDEX_REL)
        )
    specs = [dict(s) for s in specs]
    started = _now()
    plan = plan_wet_processing(root_path, specs=specs)
    actions = _build_actions(root_path, specs, callables, plan)

    executed: list[str] = []
    skipped: list[str] = []
    results: dict[str, Any] = {}
    for step in plan["steps"]:
        step_id = step["id"]
        if step["status"] == "complete":
            skipped.append(step_id)
            if log is not None:
                log(f"skip {step_id} (already complete)")
            continue
        if log is not None:
            log(f"run  {step_id}: {step['title']}")
        results[step_id] = actions[step_id]()
        executed.append(step_id)
        missing = [rel for rel in step["outputs"] if not (root_path / rel).is_file()]
        if missing:
            raise WetWorkflowError(
                f"Step {step_id!r} returned without writing its outputs: {', '.join(missing)}."
            )

    final_plan = plan_wet_processing(root_path, specs=specs)
    incomplete = [s["id"] for s in final_plan["steps"] if s["status"] != "complete"]
    if incomplete:
        raise WetWorkflowError(
            "Workflow did not complete every step: " + ", ".join(incomplete)
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "task": TASK,
        "cell_id": CELL_ID,
        "started_at_utc": started,
        "finished_at_utc": _now(),
        "status": "complete",
        "executed": executed,
        "skipped": skipped,
        "step_results": results,
        "stopped_at": STOPPED_AT,
        "plan": final_plan,
    }


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def _print_status(plan: Mapping[str, Any]) -> None:
    totals = plan["totals"]
    print(f"{plan['cell_id']} wet-season processing workflow - {plan['workflow_status']}")
    print(
        f"Products: {totals['verified']}/{totals['products']} verified, "
        f"{totals['staged']}/{totals['products']} staged "
        f"({totals['expected_total_bytes']:,} bytes required)"
    )
    print(
        f"Anchor S1: {plan['anchor_s1']} | Primary optical: {plan['primary_optical']} | "
        f"Window: {plan['window']['start_inclusive']}..{plan['window']['end_inclusive']}"
    )
    print(f"Steps: {plan['steps_complete']}/{plan['step_count']} complete")
    print(f"{'#':>3}  {'step':<24} {'stage':<26} {'status':<9} {'ready':<5} title")
    for step in plan["steps"]:
        print(
            f"{step['order']:>3}  {step['id']:<24} {step['stage']:<26} "
            f"{step['status']:<9} {('yes' if step['ready'] else 'no'):<5} {step['title']}"
        )
    print(f"Stops at: {plan['stopped_at']}")
    print(f"Classification: {plan['classification_note']}")


def _print_plan(plan: Mapping[str, Any]) -> None:
    print(f"{plan['cell_id']} wet-season processing plan (Task 26)")
    print(f"Register: {plan['register']}")
    print(
        f"Primary optical: {plan['primary_optical']} | anchor S1: {plan['anchor_s1']} | "
        f"S1 looks: {', '.join(plan['s1_looks_chronological'])}"
    )
    for step in plan["steps"]:
        print(f"[{step['order']:>2}] {step['id']} - {step['title']}")
        print(f"     {step['description']}")
        print(
            f"     depends_on={step['depends_on'] or '-'} status={step['status']} "
            f"outputs={len(step['outputs'])}"
        )
    print(f"Stops at: {plan['stopped_at']}")
    print(f"Classification: {plan['classification_note']}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Plan, inspect or run the PILOT-OBU-2018-WET processing workflow (offline)."
    )
    parser.add_argument("--root", default=".", help="Repository root (default: current directory).")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true", help="Show the full step-by-step workflow plan.")
    mode.add_argument("--status", action="store_true", help="Show current on-disk workflow status.")
    mode.add_argument(
        "--run",
        action="store_true",
        help="Verify downloads, stage and process up to the verified wet-season stack.",
    )
    parser.add_argument("--json", action="store_true", help="Print the plan as JSON.")
    parser.add_argument(
        "--plan-out",
        type=Path,
        default=None,
        help="With --plan, also write the plan JSON to this path (relative to --root).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    root_path = Path(args.root)

    if args.run:
        try:
            summary = run_wet_processing(
                root_path, log=(lambda msg: print(msg, file=sys.stderr))
            )
        except WetWorkflowError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        payload = summary if args.json else {
            key: summary[key]
            for key in ("status", "cell_id", "executed", "skipped", "stopped_at")
        }
        print(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True))
        return 0

    plan = plan_wet_processing(root_path)
    if args.plan_out is not None:
        target = args.plan_out if args.plan_out.is_absolute() else root_path / args.plan_out
        _write_json(target, plan)
    if args.json:
        print(json.dumps(plan, indent=2, sort_keys=True, ensure_ascii=True))
    elif args.plan:
        _print_plan(plan)
    else:
        _print_status(plan)
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI entry point
    raise SystemExit(main())
