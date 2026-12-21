"""Input verification and area statistics for the Task 26 map products.

Every map is built only from inputs that already exist for
``PILOT-OBU-2018-DRY``. This module re-hashes those inputs against the Task 22
stack manifest and the Task 24 classification manifest, proves that every
raster sits on the frozen 20 m EPSG:6933 lattice, checks the observed-state
raster codes against the frozen labels, and recomputes the area statistics
from the raster so they can be compared with the Task 24 CSV. Nothing here
writes to ``data/``.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import rasterio

from pilot.acquisition.workload import AOI_BOUNDS, get_cell

CELL_ID = "PILOT-OBU-2018-DRY"
AOI_NAME = "OBU"

PROCESSED_DIR = Path("data/processed/PILOT-OBU-2018-DRY")
CLASSIFICATION_DIR = PROCESSED_DIR / "classification"
OBSERVED_RASTER = CLASSIFICATION_DIR / "observed_dry_surface_state_20m.tif"
OBSERVED_CSV = CLASSIFICATION_DIR / "observed_dry_surface_state_area_statistics.csv"
FEATURE_STACK = CLASSIFICATION_DIR / "pilot_feature_stack_20m.tif"
DECISION_JSON = CLASSIFICATION_DIR / "pilot_classification_decision.json"
CLASSIFICATION_MANIFEST = Path("docs/datasets/task24_PILOT-OBU-2018-DRY_classification.json")
STACK_MANIFEST = Path("docs/datasets/task22_PILOT-OBU-2018-DRY_stack.json")
OUTPUT_DIR = Path("outputs/maps/PILOT-OBU-2018-DRY")

PIXEL_AREA_M2 = 400.0  # 20 m x 20 m lattice cell
STATE_LAYER = "observed_dry_surface_state_20m"

#: Observed-state codes of the frozen Sentinel-1 engineering class. These are
#: observations, never ecosystem classes; the labels are copied verbatim from
#: ``pilot.classification.runner.SURFACE_STATE_LABELS`` (asserted in tests).
OBSERVED_LABELS: dict[int, str] = {
    0: "unsupported_observation",
    1: "observed_open_water",
    2: "observed_no_open_water",
    255: "outside_aoi",
}
OBSERVED_CODES: tuple[int, ...] = (0, 1, 2, 255)

#: Frozen lattice of the OBU pilot cell, recorded identically in the Task 22
#: and Task 24 manifests. The manifests are the authority; this is the
#: expected value the manifests are checked against.
FROZEN_GRID: dict[str, Any] = {
    "crs": "EPSG:6933",
    "transform": [20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0],
    "width": 437,
    "height": 575,
    "resolution_m": 20.0,
    "aoi_pixels": 251275,
}

CSV_FIELDS: tuple[str, ...] = (
    "layer",
    "code",
    "label",
    "pixels",
    "area_m2",
    "area_km2",
    "fraction_of_layer",
)

DATA_PERIOD = "2018-01-01 to 2018-03-31 (dry season, inclusive)"
DATA_WINDOW_EXCLUSIVE_END = "2018-04-01"
CELL_LABEL = "PILOT-OBU-2018-DRY (Obubra, Cross River State, Nigeria)"

#: Human-readable descriptions of the observed-state codes used on the maps.
#: The machine labels above stay the legend authority; these are glosses.
OBSERVED_DESCRIPTIONS: dict[int, str] = {
    0: "Unsupported observation (no valid observation)",
    1: "Observed open water",
    2: "Observed no open water",
    255: "Outside the pilot AOI",
}


class MapInputError(RuntimeError):
    """A map input is missing, modified, off-grid or inconsistent."""


# --------------------------------------------------------------------------
# Hashing and small helpers
# --------------------------------------------------------------------------


def sha256_file(path: str | Path) -> str:
    """SHA-256 of a file, streamed in 1 MiB chunks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _norm(path: str | Path) -> str:
    return str(path).replace("\\", "/")


def _resolve(root: Path, path: str | Path) -> Path:
    candidate = Path(_norm(path))
    return candidate if candidate.is_absolute() else root / candidate


def _file_record(root: Path, path: str | Path) -> dict:
    resolved = _resolve(root, path)
    return {
        "path": _norm(path),
        "size_bytes": resolved.stat().st_size,
        "sha256": sha256_file(resolved),
    }


def _grid_equal(
    crs: object, width: int, height: int, transform: Sequence[float], grid: Mapping[str, Any]
) -> bool:
    if crs is None or str(crs) != str(grid["crs"]):
        return False
    if width != int(grid["width"]) or height != int(grid["height"]):
        return False
    if len(list(transform)) < 6:
        return False
    expected = [float(v) for v in grid["transform"]]
    actual = [float(v) for v in list(transform)[:6]]
    return bool(np.allclose(actual, expected, rtol=0.0, atol=1e-9))


# --------------------------------------------------------------------------
# Area statistics
# --------------------------------------------------------------------------


def compute_observed_statistics(
    observed: np.ndarray,
    *,
    layer: str = STATE_LAYER,
    pixel_area_m2: float = PIXEL_AREA_M2,
    labels: Mapping[int, str] = OBSERVED_LABELS,
) -> list[dict]:
    """Pixel counts and areas for every observed-state code, from a raster.

    The row order (0, 1, 2, 255), the layer name and the arithmetic match the
    Task 24 ``_area_rows`` output so the result can be compared with the
    existing CSV row for row. A code outside the frozen set is an error, never
    a silently dropped class.
    """
    observed = np.asarray(observed)
    if observed.ndim != 2:
        raise MapInputError(f"Observed-state array must be 2-D, got shape {observed.shape}.")
    unknown = sorted({int(v) for v in np.unique(observed)} - set(labels))
    if unknown:
        raise MapInputError(
            f"Observed-state raster carries unexpected code(s) {unknown}; "
            f"frozen codes are {sorted(labels)}."
        )
    total = int(observed.size)
    rows: list[dict] = []
    for code in sorted(labels):
        pixels = int((observed == code).sum())
        area_m2 = float(pixels) * float(pixel_area_m2)
        rows.append(
            {
                "layer": layer,
                "code": int(code),
                "label": str(labels[code]),
                "pixels": pixels,
                "area_m2": area_m2,
                "area_km2": area_m2 / 1_000_000.0,
                "fraction_of_layer": (pixels / total) if total else None,
            }
        )
    return rows


def read_observed_statistics_csv(path: str | Path) -> list[dict]:
    """Read the Task 24 area-statistics CSV into typed rows."""
    raw = Path(path).read_bytes().decode("utf-8")
    reader = csv.DictReader(io.StringIO(raw, newline=""))
    if tuple(reader.fieldnames or ()) != CSV_FIELDS:
        raise MapInputError(
            f"{path}: CSV header {reader.fieldnames!r} != expected {list(CSV_FIELDS)!r}."
        )
    rows: list[dict] = []
    for row in reader:
        rows.append(
            {
                "layer": row["layer"],
                "code": int(row["code"]),
                "label": row["label"],
                "pixels": int(row["pixels"]),
                "area_m2": float(row["area_m2"]),
                "area_km2": float(row["area_km2"]),
                "fraction_of_layer": float(row["fraction_of_layer"]),
            }
        )
    return rows


def compare_statistics(
    computed: Sequence[Mapping[str, Any]], existing: Sequence[Mapping[str, Any]]
) -> list[str]:
    """Differences between recomputed rows and the Task 24 CSV rows."""
    problems: list[str] = []
    if len(computed) != len(existing):
        problems.append(
            f"row count differs: recomputed {len(computed)} vs CSV {len(existing)}"
        )
    for index, (left, right) in enumerate(zip(computed, existing)):
        for key in ("layer", "code", "label", "pixels"):
            if left[key] != right[key]:
                problems.append(
                    f"row {index} {key}: recomputed {left[key]!r} != CSV {right[key]!r}"
                )
        for key in ("area_m2", "area_km2", "fraction_of_layer"):
            a, b = float(left[key]), float(right[key])
            if not np.isclose(a, b, rtol=0.0, atol=1e-12):
                problems.append(f"row {index} {key}: recomputed {a!r} != CSV {b!r}")
    return problems


def statistics_to_csv_text(rows: Sequence[Mapping[str, Any]]) -> str:
    """Deterministic CSV text (UTF-8, LF newlines) for recomputed rows."""
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(CSV_FIELDS), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({name: row.get(name) for name in CSV_FIELDS})
    return buffer.getvalue()


# --------------------------------------------------------------------------
# Verification report
# --------------------------------------------------------------------------


class _Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, name: str, passed: bool, detail: str = "") -> bool:
        self.items.append({"name": name, "passed": bool(passed), "detail": detail})
        return bool(passed)

    @property
    def passed(self) -> bool:
        return all(item["passed"] for item in self.items)

    def failures(self) -> list[dict]:
        return [item for item in self.items if not item["passed"]]


def _recorded_hashes(
    classification: Mapping[str, Any], stack: Mapping[str, Any]
) -> dict[str, dict]:
    """Every input digest the two Task 22/24 manifests pin, keyed by path."""
    expected: dict[str, dict] = {}
    for record in classification.get("outputs") or []:
        path = _norm(record.get("path", ""))
        if path:
            expected[path] = {
                "sha256": str(record.get("sha256", "")),
                "size_bytes": record.get("size_bytes"),
                "source": "task24_classification.outputs",
            }
    decision_record = classification.get("decision_record") or {}
    decision_path = _norm(decision_record.get("path", ""))
    if decision_path:
        expected.setdefault(
            decision_path,
            {
                "sha256": str(decision_record.get("sha256", "")),
                "size_bytes": decision_record.get("size_bytes"),
                "source": "task24_classification.decision_record",
            },
        )
    for path, digest in (
        (classification.get("feature_provenance") or {}).get("input_sha256") or {}
    ).items():
        expected.setdefault(
            _norm(path),
            {"sha256": str(digest), "size_bytes": None, "source": "task24 feature_provenance"},
        )
    for record in stack.get("outputs") or []:
        path = _norm(record.get("path", ""))
        if path:
            expected.setdefault(
                path,
                {
                    "sha256": str(record.get("sha256", "")),
                    "size_bytes": record.get("size_bytes"),
                    "source": "task22_stack.outputs",
                },
            )
    return expected


def verify_inputs(root: str | Path = ".") -> dict:
    """Verify every Task 26 input and recompute the observed-state statistics.

    Returns a JSON-serialisable report. ``report["passed"]`` is true only when
    every hash, grid, value, statistics and provenance check holds; use
    ``require_verified`` to raise on failure.
    """
    root = Path(root)
    checks = _Checks()
    report: dict[str, Any] = {
        "cell_id": CELL_ID,
        "aoi": AOI_NAME,
        "generated_from": {
            "classification_manifest": CLASSIFICATION_MANIFEST.as_posix(),
            "stack_manifest": STACK_MANIFEST.as_posix(),
        },
        "checks": checks.items,
        "inputs": [],
        "grid": None,
        "aoi_bounds_wgs84": None,
        "data_period": DATA_PERIOD,
        "counts": {},
        "statistics": [],
        "statistics_match_task24_csv": False,
        "limitations": [],
    }

    manifest_path = root / CLASSIFICATION_MANIFEST
    stack_path = root / STACK_MANIFEST
    if not checks.add(
        "task24_manifest_present", manifest_path.is_file(), manifest_path.as_posix()
    ):
        report["passed"] = False
        return report
    if not checks.add("task22_stack_manifest_present", stack_path.is_file(), stack_path.as_posix()):
        report["passed"] = False
        return report

    classification = json.loads(manifest_path.read_text(encoding="utf-8"))
    stack = json.loads(stack_path.read_text(encoding="utf-8"))
    report["task24_manifest_sha256"] = sha256_file(manifest_path)
    report["task22_stack_manifest_sha256"] = sha256_file(stack_path)

    checks.add(
        "task24_manifest_cell",
        classification.get("cell_id") == CELL_ID,
        f"cell_id={classification.get('cell_id')!r}",
    )
    checks.add(
        "task22_stack_manifest_cell",
        stack.get("cell_id") == CELL_ID,
        f"cell_id={stack.get('cell_id')!r}",
    )

    # --- grid contract ---------------------------------------------------
    grid = classification.get("grid") or {}
    stack_grid = (stack.get("recipe") or {}).get("target_grid") or {}
    grid_ok = (
        grid.get("crs") == FROZEN_GRID["crs"]
        and grid.get("width") == FROZEN_GRID["width"]
        and grid.get("height") == FROZEN_GRID["height"]
        and grid.get("aoi_pixels") == FROZEN_GRID["aoi_pixels"]
        and np.allclose(
            [float(v) for v in grid.get("transform") or []],
            FROZEN_GRID["transform"],
            rtol=0.0,
            atol=1e-9,
        )
    )
    checks.add(
        "frozen_grid_task24",
        grid_ok,
        f"crs={grid.get('crs')} {grid.get('width')}x{grid.get('height')} "
        f"transform={grid.get('transform')} aoi_pixels={grid.get('aoi_pixels')}",
    )
    stack_grid_ok = (
        stack_grid.get("crs") == grid.get("crs")
        and stack_grid.get("width") == grid.get("width")
        and stack_grid.get("height") == grid.get("height")
        and np.allclose(
            [float(v) for v in stack_grid.get("transform") or []],
            [float(v) for v in grid.get("transform") or []],
            rtol=0.0,
            atol=1e-9,
        )
    )
    checks.add(
        "frozen_grid_task22_stack_matches_task24",
        stack_grid_ok,
        f"stack grid {stack_grid.get('crs')} {stack_grid.get('width')}x"
        f"{stack_grid.get('height')} {stack_grid.get('transform')}",
    )
    frozen = {
        "crs": str(grid.get("crs")),
        "transform": [float(v) for v in grid.get("transform") or []],
        "width": int(grid.get("width") or 0),
        "height": int(grid.get("height") or 0),
        "resolution_m": float(grid.get("resolution_m") or 0.0),
        "aoi_pixels": int(grid.get("aoi_pixels") or 0),
    }
    frozen_grid_spec = {
        "crs": frozen["crs"],
        "transform": frozen["transform"],
        "width": frozen["width"],
        "height": frozen["height"],
    }
    report["grid"] = frozen

    # --- AOI bounds ------------------------------------------------------
    stack_aoi = [float(v) for v in (stack.get("recipe") or {}).get("aoi_bounds_wgs84") or []]
    approved_aoi = [float(v) for v in AOI_BOUNDS[AOI_NAME]]
    checks.add(
        "aoi_bounds_match_approved_obu",
        len(stack_aoi) == 4 and np.allclose(stack_aoi, approved_aoi, rtol=0.0, atol=1e-9),
        f"stack aoi_bounds_wgs84={stack_aoi} approved OBU={approved_aoi}",
    )
    report["aoi_bounds_wgs84"] = approved_aoi
    report["aoi_area_km2"] = (
        frozen["aoi_pixels"] * PIXEL_AREA_M2 / 1_000_000.0
    )

    # --- input digests ---------------------------------------------------
    expected = _recorded_hashes(classification, stack)
    for path, pin in sorted(expected.items()):
        resolved = _resolve(root, path)
        if not resolved.is_file():
            checks.add(f"input_present:{path}", False, f"missing: {resolved.as_posix()}")
            report["inputs"].append(
                {"path": path, "present": False, "expected_sha256": pin["sha256"],
                 "actual_sha256": None, "match": False, "source": pin["source"]}
            )
            continue
        actual = sha256_file(resolved)
        match = actual == pin["sha256"]
        checks.add(
            f"input_sha256:{path}",
            match,
            f"sha256={actual} expected={pin['sha256']} ({pin['source']})",
        )
        report["inputs"].append(
            {
                "path": path,
                "present": True,
                "size_bytes": resolved.stat().st_size,
                "expected_sha256": pin["sha256"],
                "actual_sha256": actual,
                "match": match,
                "source": pin["source"],
            }
        )

    # --- observed raster, its values and the CSV -------------------------
    observed_path = root / OBSERVED_RASTER
    csv_path = root / OBSERVED_CSV
    if not checks.add("observed_raster_present", observed_path.is_file(), OBSERVED_RASTER.as_posix()):
        report["passed"] = False
        return report
    if not checks.add("observed_csv_present", csv_path.is_file(), OBSERVED_CSV.as_posix()):
        report["passed"] = False
        return report

    with rasterio.open(observed_path) as ds:
        observed = ds.read(1)
        observed_profile = {
            "crs": str(ds.crs) if ds.crs else None,
            "width": ds.width,
            "height": ds.height,
            "count": ds.count,
            "dtype": ds.dtypes[0],
            "nodata": None if ds.nodata is None else float(ds.nodata),
            "transform": [float(v) for v in tuple(ds.transform)[:6]],
            "bounds": [float(v) for v in ds.bounds],
            "band_descriptions": list(ds.descriptions),
            "tags": dict(ds.tags()),
        }
        observed_dtype = ds.dtypes[0]
        observed_nodata = ds.nodata
        observed_count = ds.count
        observed_block = tuple(ds.block_shapes[0])

    checks.add(
        "observed_raster_on_frozen_grid",
        _grid_equal(
            observed_profile["crs"], observed_profile["width"], observed_profile["height"],
            observed_profile["transform"], frozen_grid_spec,
        ),
        f"{observed_profile['crs']} {observed_profile['width']}x{observed_profile['height']} "
        f"{observed_profile['transform']}",
    )
    checks.add(
        "observed_raster_single_band_uint8_nodata_255",
        observed_count == 1
        and observed_dtype == "uint8"
        and observed_nodata is not None
        and float(observed_nodata) == 255.0,
        f"bands={observed_count} dtype={observed_dtype} nodata={observed_nodata}",
    )
    checks.add(
        "observed_raster_band_description",
        observed_profile["band_descriptions"] == ["observed_surface_state"],
        f"descriptions={observed_profile['band_descriptions']}",
    )
    unknown = sorted({int(v) for v in np.unique(observed)} - set(OBSERVED_LABELS))
    checks.add(
        "observed_raster_values_in_frozen_code_set",
        not unknown,
        f"codes present={sorted(int(v) for v in np.unique(observed))} unexpected={unknown}",
    )
    counts = {int(code): int((observed == code).sum()) for code in sorted(OBSERVED_LABELS)}
    report["counts"] = {str(code): value for code, value in counts.items()}
    report["observed_profile"] = observed_profile

    recorded_counts = (classification.get("observed_surface_state") or {}).get("counts") or {}
    recorded_counts_norm = {str(k): int(v) for k, v in recorded_counts.items()}
    checks.add(
        "counts_match_task24_manifest",
        recorded_counts_norm == report["counts"],
        f"raster counts={report['counts']} manifest={recorded_counts_norm}",
    )
    inside = int(observed.size - counts[255])
    checks.add(
        "aoi_pixels_match_frozen_grid",
        inside == frozen["aoi_pixels"],
        f"pixels inside AOI={inside} expected={frozen['aoi_pixels']}",
    )

    statistics: list[dict] = []
    try:
        statistics = compute_observed_statistics(observed)
        problems = compare_statistics(
            statistics, read_observed_statistics_csv(csv_path)
        )
        checks.add(
            "recomputed_statistics_match_task24_csv",
            not problems,
            "rows match" if not problems else "; ".join(problems),
        )
        report["statistics_match_task24_csv"] = not problems
    except MapInputError as exc:
        checks.add("recomputed_statistics_match_task24_csv", False, str(exc))
    report["statistics"] = statistics
    report["layer"] = STATE_LAYER
    report["pixel_area_m2"] = PIXEL_AREA_M2

    # --- AOI mask cross-check from the decoded Task 22 quality band --------
    quality_path = root / PROCESSED_DIR / "S2_20180105" / "S2_quality_20m.tif"
    if quality_path.is_file():
        with rasterio.open(quality_path) as ds:
            in_aoi = ds.read(4) > 0
        checks.add(
            "observed_raster_matches_task22_aoi_mask",
            in_aoi.shape == observed.shape
            and bool(np.array_equal(observed != 255, in_aoi)),
            f"in_aoi pixels={int(in_aoi.sum())} observed inside={inside}",
        )
    else:  # pragma: no cover - pinned input already checked above
        checks.add("observed_raster_matches_task22_aoi_mask", False, "quality raster missing")

    # --- every raster input on the frozen lattice --------------------------
    raster_inputs = [
        OBSERVED_RASTER,
        FEATURE_STACK,
        PROCESSED_DIR / "S2_features_composite_20m.tif",
        PROCESSED_DIR / "S1_gamma0_composite_db.tif",
        PROCESSED_DIR / "observation_support_20m.tif",
        PROCESSED_DIR / "S1_engineering_water_class_20m.tif",
        PROCESSED_DIR / "S2_20180105" / "S2_quality_20m.tif",
    ]
    dem_keys = [
        path for path in expected if path.lower().endswith(".tif") and "/dem/" in path.lower()
    ]
    raster_inputs.extend(Path(path) for path in dem_keys)
    grid_details: dict[str, dict] = {}
    for rel in raster_inputs:
        path = root / rel
        key = f"grid:{_norm(rel)}"
        if not path.is_file():
            checks.add(key, False, f"missing: {path.as_posix()}")
            continue
        with rasterio.open(path) as ds:
            ok = _grid_equal(ds.crs, ds.width, ds.height, tuple(ds.transform), frozen_grid_spec)
            grid_details[_norm(rel)] = {
                "crs": str(ds.crs) if ds.crs else None,
                "width": ds.width,
                "height": ds.height,
                "transform": [float(v) for v in tuple(ds.transform)[:6]],
                "on_frozen_grid": ok,
            }
        checks.add(
            key,
            ok,
            f"{grid_details[_norm(rel)]['crs']} {grid_details[_norm(rel)]['width']}x"
            f"{grid_details[_norm(rel)]['height']} {grid_details[_norm(rel)]['transform']}",
        )
    report["raster_grids"] = grid_details

    # --- feature stack contract (Map B source) -----------------------------
    from pilot.classification.features import FEATURE_COLUMNS

    stack_path_full = root / FEATURE_STACK
    if stack_path_full.is_file():
        with rasterio.open(stack_path_full) as ds:
            descriptions = list(ds.descriptions)
            stack_data = ds.read()
            stack_dtype = ds.dtypes[0]
        finite = bool(np.isfinite(stack_data).all())
        checks.add(
            "feature_stack_bands_match_frozen_feature_columns",
            descriptions == list(FEATURE_COLUMNS) and stack_data.shape[0] == len(FEATURE_COLUMNS),
            f"bands={stack_data.shape[0]} descriptions={descriptions}",
        )
        checks.add(
            "feature_stack_float32_all_finite",
            stack_dtype == "float32" and finite,
            f"dtype={stack_dtype} all_finite={finite}",
        )
    else:  # pragma: no cover - pinned input already checked above
        checks.add("feature_stack_bands_match_frozen_feature_columns", False, "stack missing")

    # --- decision context (must remain a refusal) --------------------------
    decision_path = root / DECISION_JSON
    if decision_path.is_file():
        decision_doc = json.loads(decision_path.read_text(encoding="utf-8"))
        decision = decision_doc.get("decision") or {}
        checks.add(
            "task24_fit_still_refused",
            decision.get("fit_permitted") is False,
            f"fit_permitted={decision.get('fit_permitted')!r}",
        )
        report["classification_fit_permitted"] = decision.get("fit_permitted")
    else:  # pragma: no cover - pinned input already checked above
        checks.add("task24_fit_still_refused", False, "decision record missing")

    report["limitations"] = list(classification.get("limitations") or [])
    report["observed_note"] = (classification.get("observed_surface_state") or {}).get("note")
    report["passed"] = checks.passed
    return report


def require_verified(report: Mapping[str, Any]) -> None:
    """Raise ``MapInputError`` when a verification report records a failure."""
    if report.get("passed"):
        return
    failed = [item for item in report.get("checks", []) if not item.get("passed")]
    lines = [f"{item['name']}: {item['detail']}" for item in failed] or ["unknown failure"]
    raise MapInputError(
        "Task 26 map input verification failed:\n  - " + "\n  - ".join(lines)
    )
