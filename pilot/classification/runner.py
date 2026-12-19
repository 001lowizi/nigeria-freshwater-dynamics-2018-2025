"""Pilot classification stage for one approved cell (Task 24).

Single entry point: ``run_pilot_classification``. The stage is evidence-first
by construction and always executes in this order:

1. assemble and hash-verify the feature frame on the frozen 20 m EPSG:6933
   lattice from the Task 22 observation stack and the staged DEM;
2. take the pre-fit adequacy decision (independent reference evidence and
   per-class dry-window support) and **persist it before anything is fitted**;
3. write the defensible intermediate layers that need no labels at all -
   the observed dry-window surface state (frozen Sentinel-1 engineering
   class) with area statistics, and the feature stack itself;
4. only if the decision permits the fit, train the frozen Random Forest
   configuration on a spatially separated split, write the classified
   raster, class-probability raster, class statistics and validation
   accuracy, and render the map.

When the decision refuses, no classification output of any kind is produced
and the refusal reasons travel with the outputs as
``pilot_classification_decision.json``. Nothing here may relabel an
intermediate layer as a classification.

Storage discipline mirrors the processing stage: one local job at a time
under ``SingleJobLock``, every retained byte charged to the per-cell guard
and the aggregate ledger before it is kept.
"""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np

from pilot.acquisition.resources import (
    AggregateLedger,
    CellStorageGuard,
    SingleJobLock,
    StorageLimitExceeded,
    directory_bytes,
)
from pilot.classification.adequacy import (
    REFERENCE_SAMPLES_PATH,
    AdequacyDecision,
    assess_pilot_adequacy,
)
from pilot.classification.features import (
    FEATURE_COLUMNS,
    MISSING_FEATURES,
    GridSpec,
    build_feature_frame,
)
from pilot.classification.legend import (
    CLASS_NODATA,
    CLASS_ORDER,
    CLASS_WITHHELD,
    DRY_WINDOW_LIMITATION,
    EXCLUSION_RULES,
    EcosystemClass,
    LEGEND,
)
from pilot.processing.errors import ProcessingError
from pilot.processing.pipeline import _now, _write_raster

CELL_ID = "PILOT-OBU-2018-DRY"
PIXEL_AREA_M2 = 400.0  # 20 m x 20 m lattice cell

#: Observed dry-window surface states written by this stage (never a
#: classification): codes of the frozen Sentinel-1 engineering class.
SURFACE_STATE_LABELS = {
    0: "unsupported_observation",
    1: "observed_open_water",
    2: "observed_no_open_water",
    CLASS_NODATA: "outside_aoi",
}


def _account_write(
    path: Path,
    size: int,
    previous: int,
    *,
    guard: CellStorageGuard | None,
    staging: Path | None,
    ledger: AggregateLedger | None,
) -> None:
    """Charge one retained sidecar byte set to the guard and the ledger.

    Replacement semantics mirror ``pipeline._write_raster``: the bytes of the
    file being replaced are returned to the ledger first, so usage stays a
    current-state total charged once per retained byte set.
    """
    if guard is None:
        return
    combined = (directory_bytes(staging) if staging else 0) + guard.used_bytes + size
    if combined > guard.limit_bytes:
        raise StorageLimitExceeded(
            f"Writing {size} bytes for {path.name} would take the cell to "
            f"{combined} bytes, over the {guard.limit_bytes}-byte per-cell "
            "limit."
        )
    guard.account(size)
    if ledger is not None:
        if previous:
            ledger.subtract(previous)
        ledger.account(size)


def _write_json(
    path: Path,
    payload: Mapping,
    *,
    guard: CellStorageGuard | None = None,
    staging: Path | None = None,
    ledger: AggregateLedger | None = None,
) -> dict:
    """Write a sorted, UTF-8 JSON record, charge it, return its digest record."""
    text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    return _write_text(
        path, text, guard=guard, staging=staging, ledger=ledger
    )


def _write_text(
    path: Path,
    text: str,
    *,
    guard: CellStorageGuard | None = None,
    staging: Path | None = None,
    ledger: AggregateLedger | None = None,
) -> dict:
    """Atomically write ``text``, accounting its bytes before it is retained."""
    path.parent.mkdir(parents=True, exist_ok=True)
    previous = path.stat().st_size if path.is_file() else 0
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(text, encoding="utf-8")
    _account_write(
        path, tmp.stat().st_size, previous, guard=guard, staging=staging, ledger=ledger
    )
    tmp.replace(path)
    return _file_record(path)


def _file_record(path: Path) -> dict:
    """Digest record for an already-written output file."""
    return {
        "path": path.as_posix(),
        "size_bytes": path.stat().st_size,
        "sha256": sha256(path.read_bytes()).hexdigest(),
    }


def _render_map(
    *, root: Path, cell_id: str, class_path: Path, generated: str
) -> dict:
    """Render the preliminary classification map; records honest failure.

    A missing matplotlib is recorded as an unrendered map rather than being
    hidden, and the map itself is only ever produced from a real classified
    raster (``maps.write_classification_map`` enforces that).
    """
    from pilot.classification.maps import write_classification_map

    aoi_bounds = None
    stack_manifest = root / "docs" / "datasets" / "task22_PILOT-OBU-2018-DRY_stack.json"
    if stack_manifest.is_file():
        payload = json.loads(stack_manifest.read_text(encoding="utf-8"))
        aoi_bounds = payload.get("recipe", {}).get("aoi_bounds_wgs84")
    png = root / "outputs" / "figures" / f"task24_{cell_id}_classification.png"
    pdf = root / "outputs" / "figures" / f"task24_{cell_id}_classification.pdf"
    try:
        records = write_classification_map(
            class_path=class_path,
            output_png=png,
            output_pdf=pdf,
            aoi_bounds_wgs84=aoi_bounds,
            title=f"Freshwater ecosystem classification - {cell_id} (pilot)",
            data_period="2018-01-01 to 2018-03-31 (dry season)",
            notes=(
                "Preliminary pilot result: one dry-season window; water "
                "permanence resolves to INSUFFICIENT for every pixel.",
                "Coastal and saline ecosystems are excluded by the frozen "
                "protocol.",
                "Sentinel-1 geolocation (co-registration up to +/-3 pixels) "
                "and C-band sub-canopy limits apply.",
            ),
        )
    except ImportError as exc:  # matplotlib absent from this interpreter
        return {
            "rendered": False,
            "reason": f"matplotlib unavailable in this interpreter: {exc}",
            "expected_png": png.as_posix(),
            "generated_at_utc": generated,
        }
    return {"rendered": True, "generated_at_utc": generated, **records}


def _area_rows(counts: Mapping[int, int], *, layer: str) -> list[dict]:
    """Pixel counts -> area statistics rows for one raster layer."""
    total = sum(counts.values())
    rows = []
    for code in sorted(counts):
        pixels = int(counts[code])
        area_m2 = pixels * PIXEL_AREA_M2
        rows.append(
            {
                "layer": layer,
                "code": code,
                "label": SURFACE_STATE_LABELS.get(code, str(code)),
                "pixels": pixels,
                "area_m2": area_m2,
                "area_km2": area_m2 / 1_000_000.0,
                "fraction_of_layer": (pixels / total) if total else None,
            }
        )
    return rows


def _write_csv(
    path: Path,
    rows: Sequence[Mapping],
    fieldnames: Sequence[str],
    *,
    guard: CellStorageGuard | None = None,
    staging: Path | None = None,
    ledger: AggregateLedger | None = None,
) -> dict:
    import csv
    from io import StringIO

    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(fieldnames))
    writer.writeheader()
    for row in rows:
        writer.writerow({name: row.get(name) for name in fieldnames})
    return _write_text(
        path, buffer.getvalue(), guard=guard, staging=staging, ledger=ledger
    )


def _observed_surface_state(
    engineering_class: np.ndarray, in_aoi: np.ndarray
) -> tuple[np.ndarray, dict[int, int]]:
    """Map the frozen engineering class to the observed-state codes."""
    if engineering_class.shape != in_aoi.shape:
        raise ProcessingError("Engineering class and AOI mask shapes disagree.")
    state = np.full(engineering_class.shape, CLASS_NODATA, dtype=np.uint8)
    inside = in_aoi
    values = engineering_class[inside]
    if not np.isin(values, (0, 1, 2)).all():
        unexpected = sorted({int(v) for v in np.unique(values)} - {0, 1, 2})
        raise ProcessingError(
            f"Engineering water class carries unexpected codes {unexpected}."
        )
    state[inside] = values.astype(np.uint8)
    counts = {
        int(code): int((state == code).sum()) for code in (0, 1, 2, CLASS_NODATA)
    }
    return state, counts


def _fit_and_evaluate(
    *,
    columns: Mapping[str, np.ndarray],
    grid: GridSpec,
    in_aoi: np.ndarray,
    outdir: Path,
    reference_samples_path: Path,
    guard: CellStorageGuard,
    staging: Path,
    ledger: AggregateLedger | None,
) -> dict:
    """Fit the frozen forest on a spatially separated split and score it.

    Reached only when the persisted adequacy decision permits a fit. Writes
    the classified raster, the probability raster, the split report and the
    accuracy report; raises ``ProcessingError`` on any violated requirement
    before an output is retained.
    """
    import csv

    from pilot.classification.evaluation import accuracy_report
    from pilot.classification.model import (
        RandomForestConfig,
        fit_random_forest,
        model_manifest,
        predict_block,
    )
    from pilot.classification.samples import (
        partition_report,
        spatial_partition,
        validate_reference_samples,
    )

    if not reference_samples_path.exists():
        raise ProcessingError(
            f"Reference samples missing: {reference_samples_path}. The fit "
            "is not permitted without them."
        )
    with reference_samples_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        for key in ("row", "col", "ecosystem_class", "water_permanence"):
            if key in row and row[key] not in (None, ""):
                row[key] = int(row[key])
    samples = validate_reference_samples(rows, width=grid.width, height=grid.height)
    if not any(s.ecosystem_class for s in samples):
        raise ProcessingError("No labelled reference sample carries a class code.")

    assignment = spatial_partition(samples, block_size=20, val_fraction=0.3, seed=20180331)
    train = [s for s in samples if assignment[s.sample_id] == "train"]
    validation = [s for s in samples if assignment[s.sample_id] == "validation"]

    matrix = np.column_stack(
        [columns[name].ravel() for name in FEATURE_COLUMNS]
    )
    labels = np.array(
        [s.ecosystem_class for s in train], dtype=np.int64
    )
    config = RandomForestConfig()
    model = fit_random_forest(
        matrix[[s.row * grid.width + s.col for s in train]],
        labels,
        feature_names=FEATURE_COLUMNS,
        config=config,
    )

    in_flat = in_aoi.ravel()
    codes_flat = np.full(matrix.shape[0], CLASS_NODATA, dtype=np.int64)
    probability_flat = np.full(matrix.shape[0], np.nan, dtype=np.float64)
    predicted, probability = predict_block(model, matrix[in_flat])
    codes_flat[in_flat] = predicted
    probability_flat[in_flat] = probability

    class_codes = codes_flat.reshape(grid.shape).astype(np.uint8)
    class_probability = probability_flat.reshape(grid.shape).astype(np.float32)

    # Score the held-out split before any output is retained, so a split
    # failure cannot leave a half-written classification behind.
    validation_truth = [s.ecosystem_class for s in validation]
    validation_pred: list[int] = []
    for sample in validation:
        value = class_codes[sample.row, sample.col]
        if int(value) == CLASS_NODATA:
            raise ProcessingError(
                f"Validation sample {sample.sample_id} falls on a nodata pixel."
            )
        validation_pred.append(int(value))
    report = accuracy_report(
        validation_truth, validation_pred, labels=sorted(int(c) for c in CLASS_ORDER)
    )
    report["split"] = partition_report(samples, assignment)
    report["validation_design"] = (
        "contiguous block hold-out with a one-block buffer; no random pixel "
        "split; reference evidence independent of this workflow"
    )

    class_path = outdir / "pilot_ecosystem_class_20m.tif"
    _write_raster(
        class_path,
        [class_codes],
        band_names=["ecosystem_class"],
        dtype="uint8",
        crs=grid.crs,
        transform=grid.transform,
        guard=guard,
        staging=staging,
        ledger=ledger,
        nodata=CLASS_NODATA,
    )
    probability_path = outdir / "pilot_class_probability_20m.tif"
    _write_raster(
        probability_path,
        [class_probability],
        band_names=["probability_of_assigned_class"],
        dtype="float32",
        crs=grid.crs,
        transform=grid.transform,
        guard=guard,
        staging=staging,
        ledger=ledger,
        nodata=float("nan"),
    )

    accuracy_record = _write_json(
        outdir / "pilot_validation_accuracy.json",
        report,
        guard=guard,
        staging=staging,
        ledger=ledger,
    )
    split_record = _write_json(
        outdir / "pilot_reference_split.json",
        {"assignment": assignment, "report": report["split"]},
        guard=guard,
        staging=staging,
        ledger=ledger,
    )

    counts = {
        int(code): int((class_codes == code).sum())
        for code in (*[int(c) for c in CLASS_ORDER], CLASS_WITHHELD, CLASS_NODATA)
    }
    class_rows = []
    total = sum(counts.values())
    for code in sorted(counts):
        pixels = counts[code]
        if code == CLASS_NODATA:
            label, in_aoi_row = "outside_aoi", False
        elif code == CLASS_WITHHELD:
            label, in_aoi_row = "evidence_withheld", True
        else:
            label, in_aoi_row = LEGEND[EcosystemClass(code)].name, True
        class_rows.append(
            {
                "layer": "pilot_ecosystem_class_20m",
                "code": code,
                "label": label,
                "pixels": pixels,
                "area_m2": pixels * PIXEL_AREA_M2,
                "area_km2": pixels * PIXEL_AREA_M2 / 1_000_000.0,
                "fraction_of_layer": pixels / total if total else None,
                "inside_aoi": in_aoi_row,
            }
        )
    class_stats = _write_csv(
        outdir / "pilot_class_area_statistics.csv",
        class_rows,
        ("layer", "code", "label", "pixels", "area_m2", "area_km2",
         "fraction_of_layer", "inside_aoi"),
        guard=guard,
        staging=staging,
        ledger=ledger,
    )
    return {
        "fit_permitted": True,
        "model": model_manifest(model, config, FEATURE_COLUMNS),
        "outputs": {
            "classified_raster": class_path.as_posix(),
            "probability_raster": probability_path.as_posix(),
            "accuracy_report": accuracy_record,
            "reference_split": split_record,
            "class_area_statistics": class_stats,
        },
        "accuracy": report,
        "class_rows": class_rows,
    }


def run_pilot_classification(
    root: str | Path,
    *,
    cell_id: str = CELL_ID,
    output_dir: str | Path | None = None,
    reference_samples_path: str | Path | None = REFERENCE_SAMPLES_PATH,
    ledger_path: str | Path | None = None,
    lock_path: str | Path | None = None,
) -> dict:
    """Run the evidence-first classification stage for one pilot cell.

    Returns the stage manifest (also written to
    ``docs/datasets/task24_<cell>_classification.json``). Never raises for a
    refused fit: refusal is an expected, recorded outcome. Raises
    ``ProcessingError`` only when inputs are missing, modified or off-grid.
    """
    root = Path(root)
    staging = root / "data" / "interim" / cell_id
    output = Path(output_dir) if output_dir else root / "data" / "processed" / cell_id
    outdir = output / "classification"
    outdir.mkdir(parents=True, exist_ok=True)

    guard = CellStorageGuard(output)
    ledger = AggregateLedger(
        Path(ledger_path) if ledger_path is not None
        else root / "data" / "aggregate_ledger.json"
    )
    lock = SingleJobLock(
        Path(lock_path) if lock_path is not None
        else staging.parent.parent / "single_job.lock"
    )

    with lock:
        columns, grid, feature_provenance, context = build_feature_frame(root)
        samples_path: Path | None = None
        if reference_samples_path is not None:
            samples_path = Path(reference_samples_path)
            if not samples_path.is_absolute():
                samples_path = root / samples_path
        decision: AdequacyDecision = assess_pilot_adequacy(
            reference_samples_path=samples_path,
            feature_frame_ready=True,
            cell_id=cell_id,
        )

        generated = _now()
        decision_record = _write_json(
            outdir / "pilot_classification_decision.json",
            {
                "schema_version": "classification_decision_v1",
                "cell_id": cell_id,
                "generated_at_utc": generated,
                "stage": "pre_fit_decision",
                "decision": decision.to_dict(),
                "legend": {
                    "classes": {
                        str(int(code)): {
                            "name": definition.name,
                            "dry_window_support": definition.dry_window_support,
                        }
                        for code, definition in sorted(
                            LEGEND.items(), key=lambda kv: int(kv[0])
                        )
                    },
                    "exclusions": list(EXCLUSION_RULES),
                },
            },
            guard=guard,
            staging=staging,
            ledger=ledger,
        )

        # --- observed intermediate layers (no labels, no model) ----------
        state, state_counts = _observed_surface_state(
            context["engineering_water_class"], context["in_aoi"]
        )
        state_path = outdir / "observed_dry_surface_state_20m.tif"
        _write_raster(
            state_path,
            [state],
            band_names=["observed_surface_state"],
            dtype="uint8",
            crs=grid.crs,
            transform=grid.transform,
            guard=guard,
            staging=staging,
            ledger=ledger,
            nodata=CLASS_NODATA,
        )
        state_rows = _area_rows(state_counts, layer="observed_dry_surface_state_20m")
        state_stats = _write_csv(
            outdir / "observed_dry_surface_state_area_statistics.csv",
            state_rows,
            ("layer", "code", "label", "pixels", "area_m2", "area_km2",
             "fraction_of_layer"),
            guard=guard,
            staging=staging,
            ledger=ledger,
        )

        feature_stack_path = outdir / "pilot_feature_stack_20m.tif"
        _write_raster(
            feature_stack_path,
            [columns[name].astype(np.float32) for name in FEATURE_COLUMNS],
            band_names=list(FEATURE_COLUMNS),
            dtype="float32",
            crs=grid.crs,
            transform=grid.transform,
            guard=guard,
            staging=staging,
            ledger=ledger,
            nodata=float("nan"),
        )

        # --- fit only if the persisted decision permits it ---------------
        classification: dict = {
            "fit_permitted": decision.fit_permitted,
            "outputs": {},
            "withheld": [],
        }
        if decision.fit_permitted:
            if samples_path is None:
                raise ProcessingError(
                    "The decision permitted a fit but no reference-sample "
                    "path was provided."
                )
            classification = _fit_and_evaluate(
                columns=columns,
                grid=grid,
                in_aoi=context["in_aoi"],
                outdir=outdir,
                reference_samples_path=samples_path,
                guard=guard,
                staging=staging,
                ledger=ledger,
            )
            classification["map"] = _render_map(
                root=root,
                cell_id=cell_id,
                class_path=Path(
                    classification["outputs"]["classified_raster"]
                ),
                generated=generated,
            )
        else:
            classification["withheld"] = [
                "pilot_ecosystem_class_20m.tif",
                "pilot_class_probability_20m.tif",
                "pilot_class_area_statistics.csv",
                "pilot_validation_accuracy.json",
                "preliminary classification map (PNG/PDF)",
            ]
            classification["refusal_reasons"] = list(decision.missing_evidence)

        outputs = [decision_record, state_stats]
        outputs.append(_file_record(state_path))
        outputs.append(_file_record(feature_stack_path))
        for record in classification["outputs"].values():
            if isinstance(record, dict) and "sha256" in record:
                outputs.append(record)
        map_record = classification.get("map") or {}
        if map_record.get("rendered"):
            for key in ("png", "pdf"):
                if isinstance(map_record.get(key), dict):
                    outputs.append(map_record[key])

        manifest = {
            "schema_version": "classification_stage_v1",
            "cell_id": cell_id,
            "generated_at_utc": generated,
            "stage": "task24_classification",
            "grid": grid.describe(),
            "pixel_area_m2": PIXEL_AREA_M2,
            "feature_columns": list(FEATURE_COLUMNS),
            "missing_features": [dict(item) for item in MISSING_FEATURES],
            "feature_provenance": feature_provenance,
            "decision": decision.to_dict(),
            "decision_record": decision_record,
            "observed_surface_state": {
                "counts": {str(k): v for k, v in sorted(state_counts.items())},
                "area_rows": state_rows,
                "note": (
                    "Observed dry-window surface state from the frozen "
                    "Sentinel-1 engineering class; an intermediate "
                    "observation layer, never a classification."
                ),
            },
            "classification": classification,
            "outputs": outputs,
            "storage": {
                "cell_used_bytes": guard.used_bytes,
                "aggregate_used_bytes": ledger.used_bytes if ledger else None,
                "staged_cell_bytes": directory_bytes(staging) if staging.exists() else None,
            },
            "dry_window_limitation": DRY_WINDOW_LIMITATION,
            "limitations": [
                "One dry-season window (2018-01-01..2018-03-31): permanence "
                "resolves to INSUFFICIENT for every pixel.",
                "Sentinel-1 geolocation (co-registration up to +/-3 pixels) "
                "and C-band sub-canopy limits are preserved as recorded.",
                "Coastal and saline ecosystems excluded by the frozen "
                "protocol.",
                "No openEO job is created by this stage; the paired-route "
                "comparison is abandoned.",
            ],
        }
        manifest_record = _write_json(
            root / "docs" / "datasets" / f"task24_{cell_id}_classification.json",
            manifest,
        )
        manifest["manifest_record"] = manifest_record
        return manifest
