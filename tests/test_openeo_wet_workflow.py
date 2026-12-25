"""Offline tests for the Task 27 direct CDSE openEO wet-season workflow.

No socket is opened and the real ``openeo`` client is never imported here: the
remote backend is replaced by an injected in-process stub, and every full run
works in a temporary repository root with synthetic raster exports written by
rasterio.  The tests cover

* pinned product selection and refusal of any register/STAC substitution;
* deterministic flat process graphs, frozen grid resampling and AOI clipping;
* export validation (grid, CRS, transform, bands, value ranges, dates, hashes);
* the approval gate: ``--run`` without ``--approve-remote`` refuses with zero
  adapter calls, zero state writes and zero job creation;
* the one-active-job rule (local lock, state active job, remote active job);
* the full stub run: sequential single jobs, state/log persistence, 38 frozen
  wet stack outputs, manifest schema, classification/mapping compatibility;
* resume semantics: pending job adoption, created-but-not-started restart,
  failed-job retry, rejected-export retry and tamper detection;
* credential redaction and CLI output.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import rasterio
from rasterio.transform import Affine

from pilot.acquisition import manual_ingest
from pilot.classification import features
from pilot.processing import openeo_wet_workflow as ow
from pilot.processing import optical, stack

REPO_ROOT = Path(__file__).resolve().parents[1]
GRID_T = Affine(*ow.GRID_TRANSFORM)
SHAPE = (ow.GRID_HEIGHT, ow.GRID_WIDTH)
S2_FILENAME = "S2_20181027_openEO_export.tif"
S1_FILENAME_TEMPLATE = "openEO_S1_{date}.tif"


def _real_specs() -> list[dict]:
    return manual_ingest.required_products(ow.CELL_ID, REPO_ROOT / ow.DEFAULT_INDEX_REL)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_tif(
    path: Path,
    arrays: list[np.ndarray],
    *,
    dtype: str,
    descriptions: list[str | None] | None = None,
    crs: str | None = "EPSG:6933",
    transform: Affine = GRID_T,
    nodata: float | None = None,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    profile = {
        "driver": "GTiff",
        "height": int(arrays[0].shape[0]),
        "width": int(arrays[0].shape[1]),
        "count": len(arrays),
        "dtype": dtype,
        "transform": transform,
        "tiled": True,
        "blockxsize": 256,
        "blockysize": 256,
        "compress": "deflate",
    }
    if crs is not None:
        profile["crs"] = crs
    if nodata is not None:
        profile["nodata"] = nodata
    with rasterio.open(path, "w", **profile) as dst:
        for index, array in enumerate(arrays, start=1):
            dst.write(np.asarray(array, dtype=dtype), index)
            if descriptions is not None and index - 1 < len(descriptions) and descriptions[index - 1]:
                dst.set_band_description(index, str(descriptions[index - 1]))
    return path


def _synthetic_s2_arrays() -> dict[str, np.ndarray]:
    rng = np.random.default_rng(2701)
    base = np.array([0.06, 0.08, 0.07, 0.30, 0.20, 0.15], dtype=np.float64)
    refl = base[:, None, None] + rng.normal(0.0, 0.01, size=(6, *SHAPE))
    refl = np.clip(refl, 0.005, 0.9)
    scl = np.full(SHAPE, 4, dtype=np.uint8)
    scl[: int(SHAPE[0] * 0.3), :] = 9
    scl[int(SHAPE[0] * 0.3) : int(SHAPE[0] * 0.4), :] = 8
    scl[300:320, 0:30] = 6
    scl[320:340, 0:30] = 5
    scl[340:360, 0:30] = 2
    scl[360:380, 0:30] = 3
    scl[380:400, 0:30] = 0
    scl[400:420, 0:30] = 255
    scl[10:30, 10:30] = 7
    fraction = np.ones(SHAPE, dtype=np.float32)
    fraction[scl == 9] = 0.95
    fraction[scl == 8] = 0.5
    fraction[scl == 2] = 0.85
    fraction[scl == 6] = 1.0
    fraction[scl == 255] = 0.0
    # Reflectance is absent exactly where SCL is rejected (consistent export).
    rejected = np.isin(scl, tuple(sorted(optical.REJECT_SCL))) | (scl == optical.SCL_NULL)
    refl[:, rejected] = np.nan
    return {"reflectance": refl, "scl": scl, "fraction": fraction}


def _synthetic_s1_arrays(day_index: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(2800 + day_index)
    vv = 0.08 + rng.normal(0.0, 0.01, size=SHAPE)
    vh = 0.02 + rng.normal(0.0, 0.003, size=SHAPE)
    vv = np.clip(vv, 0.025, 0.5).astype(np.float32)
    vh = np.clip(vh, 0.006, 0.2).astype(np.float32)
    # A low-backscatter block (VV < -17 dB) yields some "water" engineering pixels.
    vv[100:160, 100:140] = 0.005
    # Some missing pixels (NaN / zero) exercise the validity masks.
    vv[200:210, 200:210] = np.nan
    vh[200:210, 200:210] = np.nan
    vv[0:3, :] = 0.0
    vh[3:6, :] = np.nan
    return vv, vh


def write_s2_export(
    directory: Path,
    *,
    descriptors: list[str] | None = None,
    write_stac: bool = True,
    stac_datetime: str = "2018-10-27T09:41:01.024000Z",
    filename: str = S2_FILENAME,
    transform: Affine = GRID_T,
    crs: str | None = "EPSG:6933",
    shape: tuple[int, int] = SHAPE,
    include_checksum: bool = True,
) -> Path:
    data = _synthetic_s2_arrays()
    arrays = [data["reflectance"][i] for i in range(6)] + [data["scl"], data["fraction"]]
    if shape != SHAPE:
        arrays = [np.asarray(a)[: shape[0], : shape[1]] for a in arrays]
    path = _write_tif(
        directory / filename,
        arrays,
        dtype="float32",
        descriptions=descriptors,
        crs=crs,
        transform=transform,
    )
    if write_stac:
        asset: dict = {"href": filename, "file:size": path.stat().st_size}
        if include_checksum:
            asset["file:checksum"] = "sha256:" + _sha256(path)
        asset["datetime"] = stac_datetime
        meta = {
            "type": "Feature",
            "id": "stub-s2-job",
            "properties": {"datetime": stac_datetime},
            "assets": {filename: asset},
        }
        (directory / "job-results.json").write_text(
            json.dumps(meta, indent=2), encoding="utf-8"
        )
    return path


def write_s1_export(
    directory: Path,
    *,
    dates: list[str] | None = None,
    descriptors: list[str] | None = None,
    write_stac: bool = True,
    filename_template: str = S1_FILENAME_TEMPLATE,
    transform: Affine = GRID_T,
    crs: str | None = "EPSG:6933",
    stac_dates: dict[str, str] | None = None,
) -> list[Path]:
    dates = list(dates or ow.S1_EXPECTED_DATES)
    paths: list[Path] = []
    assets: dict = {}
    for index, day in enumerate(dates):
        vv, vh = _synthetic_s1_arrays(index)
        name = filename_template.format(date=day)
        path = _write_tif(
            directory / name,
            [vv, vh],
            dtype="float32",
            descriptions=descriptors,
            crs=crs,
            transform=transform,
            nodata=float("nan"),
        )
        paths.append(path)
        stamp = (stac_dates or {}).get(day, f"{day}T17:45:13.000000Z")
        assets[name] = {
            "href": name,
            "file:size": path.stat().st_size,
            "file:checksum": "sha256:" + _sha256(path),
            "datetime": stamp,
        }
    if write_stac:
        meta = {"type": "Feature", "id": "stub-s1-job", "properties": {}, "assets": assets}
        (directory / "job-results.json").write_text(
            json.dumps(meta, indent=2), encoding="utf-8"
        )
    return paths


def fake_stac_item(pin: dict) -> dict:
    props: dict = {
        "platform": pin["platform"],
        "product:type": pin["product_type"],
        "processing:version": pin["processing_version"],
        "sat:orbit_state": pin["orbit_state"],
        "sat:relative_orbit": pin["relative_orbit"],
        "sat:absolute_orbit": pin["absolute_orbit"],
    }
    if pin["sensor"] == "S1":
        props["datetime"] = f"{pin['acquisition_date']}T17:45:13.000000Z"
        props["sar:instrument_mode"] = pin["instrument_mode"]
        props["sar:polarizations"] = list(pin["polarisations"])
    else:
        props["datetime"] = f"{pin['acquisition_date']}T09:41:01.024000Z"
        props["grid:code"] = pin["grid_code"]
        props["eo:cloud_cover"] = pin["cloud_cover_percent"]
    return {
        "type": "Feature",
        "id": pin["item_id"],
        "bbox": [6.17, 5.564, 8.716, 7.533],
        "properties": props,
        "assets": {key: {"href": f"https://example.invalid/{key}"} for key in pin["required_asset_keys"]},
    }


class StubAdapter(ow.RemoteAdapter):
    """In-process stand-in for the CDSE openEO backend."""

    def __init__(self, root: Path, **variants) -> None:
        self.root = root
        self.variants = dict(variants)
        self.calls: list[str] = []
        self.validated_steps: list[str] = []
        self.jobs: dict[str, dict] = {}
        self.existing_jobs: list[dict] = []
        self._next_id = 1
        self.validation_errors: dict[str, list[dict]] = {}
        self.fail_next_create = int(variants.get("fail_next_create", 0))
        self.fail_next_start = int(variants.get("fail_next_start", 0))
        self.pending_forever = bool(variants.get("pending_forever", False))
        self.pending_on_step = variants.get("pending_on_step")
        self.finish_on_resume = False
        self.max_active_jobs_seen = 0
        self.download_count = 0
        self.s2_variants: list[dict] = list(variants.get("s2_variants", []))
        self.s1_variants: list[dict] = list(variants.get("s1_variants", []))
        self.s1_variants_by_step: dict[str, list[dict]] = {
            key: list(value)
            for key, value in (variants.get("s1_variants_by_step") or {}).items()
        }
        self.remote_validate_errors: list[dict] = []
        self.account_ok = True
        self.stac_mutator = None

    @staticmethod
    def _step_for_graph(graph: dict) -> str:
        sha = ow.canonical_graph_sha256(graph)
        if sha == ow.canonical_graph_sha256(ow.build_s2_graph()):
            return "s2_fallback"
        for day in ow.S1_EXPECTED_DATES:
            step_id = ow.s1_step_id(day)
            if sha == ow.canonical_graph_sha256(ow.build_s1_date_graph(day)):
                return step_id
        return "s1_stack"

    # -- read-only ---------------------------------------------------------
    def preflight_account(self) -> dict:
        self.calls.append("preflight_account")
        if not self.account_ok:
            raise ow.RemoteAuthError("stub auth failure token=PROBE-VALUE-123")
        return {"authenticated": True, "account_field_names": ["user_id"], "has_user_id": True}

    def list_jobs(self) -> list[dict]:
        self.calls.append("list_jobs")
        out = list(self.existing_jobs)
        for job in self.jobs.values():
            out.append(
                {
                    "id": job["id"],
                    "status": job["status"],
                    "title": job["title"],
                    "description": job["description"],
                }
            )
        return out

    def describe_collection(self, collection_id: str) -> dict:
        self.calls.append(f"describe_collection:{collection_id}")
        bands = list(ow.S2_EXPORT_BANDS) if collection_id == ow.OPENEO_S2_COLLECTION else list(ow.S1_EXPORT_BANDS)
        return {
            "id": collection_id,
            "bands": bands,
            "temporal_extent": [["2015-06-27", None]],
            "has_raster_bands_summary": True,
            "summaries_keys": ["raster:bands"],
        }

    def list_process_ids(self) -> list[str]:
        self.calls.append("list_processes")
        return sorted(ow.GRAPH_PROCESS_IDS)

    def file_formats(self) -> dict:
        self.calls.append("file_formats")
        return {"output_formats": ["GTiff", "netCDF"], "gtiff_supported": True}

    def validate_graph(self, graph: dict) -> list[dict]:
        self.calls.append("validate_graph")
        step = self._step_for_graph(graph)
        self.validated_steps.append(step)
        if step in self.validation_errors:
            return list(self.validation_errors[step])
        return list(self.remote_validate_errors)

    def fetch_stac_item(self, collection: str, item_id: str) -> dict:
        self.calls.append(f"stac:{item_id}")
        pin = next(p for p in ow.PINNED_PRODUCTS if p["item_id"] == item_id)
        item = fake_stac_item(pin)
        if self.stac_mutator is not None:
            item = self.stac_mutator(item, pin)
        return item

    # -- job lifecycle -----------------------------------------------------
    def _active_count(self) -> int:
        return sum(1 for job in self.jobs.values() if job["status"] in ow.ACTIVE_JOB_STATUSES)

    def create_job(self, graph: dict, *, title: str, description: str) -> dict:
        self.calls.append("create_job")
        if self.fail_next_create > 0:
            self.fail_next_create -= 1
            raise ow.RemoteBackendError("POST /jobs failed: simulated backend error")
        step = self._step_for_graph(graph)
        job_id = f"stub-job-{self._next_id}"
        self._next_id += 1
        sticky = self.pending_forever or step == self.pending_on_step
        self.jobs[job_id] = {
            "id": job_id,
            "step": step,
            "status": "created",
            "title": title,
            "description": description,
            "graph": graph,
            "queue": ["running"] if sticky else ["running", "finished"],
            "attempt": len([j for j in self.jobs.values() if j["step"] == step]) + 1,
        }
        self.max_active_jobs_seen = max(self.max_active_jobs_seen, self._active_count())
        return {"id": job_id, "status": "created"}

    def start_job(self, job_id: str) -> dict:
        self.calls.append(f"start_job:{job_id}")
        if self.fail_next_start > 0:
            self.fail_next_start -= 1
            raise ow.RemoteBackendError(f"POST /jobs/{job_id}/results failed: simulated start error")
        job = self.jobs[job_id]
        job["status"] = "queued"
        return {"id": job_id, "status": "queued"}

    def job_status(self, job_id: str) -> dict:
        self.calls.append(f"job_status:{job_id}")
        job = self.jobs[job_id]
        if job["status"] == "created":
            return {"id": job_id, "status": "created"}
        sticky = self.pending_forever or job["step"] == self.pending_on_step
        if sticky and not self.finish_on_resume:
            job["status"] = "running"
            self.max_active_jobs_seen = max(self.max_active_jobs_seen, self._active_count())
            return {"id": job_id, "status": "running"}
        if job["queue"]:
            next_status = job["queue"].pop(0)
            if (
                next_status == "finished"
                and self.variants.get("fail_first_job_step") == job["step"]
                and job["attempt"] == 1
                and not job.get("failed_once")
            ):
                job["failed_once"] = True
                next_status = "error"
            job["status"] = next_status
        if (
            not job["queue"]
            and not self.pending_forever
            and job["step"] != self.pending_on_step
            and job["status"] in ("queued", "running")
        ):
            job["status"] = "finished"
        self.max_active_jobs_seen = max(self.max_active_jobs_seen, self._active_count())
        return {"id": job_id, "status": job["status"]}

    def job_logs(self, job_id: str) -> list[dict]:
        self.calls.append(f"job_logs:{job_id}")
        return [{"level": "info", "message": f"stub backend log for {job_id}"}]

    def download_results(self, job_id: str, target_dir) -> dict:
        self.calls.append(f"download_results:{job_id}")
        job = self.jobs[job_id]
        target = Path(target_dir)
        target.mkdir(parents=True, exist_ok=True)
        self.download_count += 1
        if job["step"] == "s2_fallback":
            variant = self.s2_variants.pop(0) if len(self.s2_variants) > 1 else (self.s2_variants[0] if self.s2_variants else {})
            write_s2_export(target, **variant)
        elif job["step"] in ow.S1_DAY_BY_STEP_ID:
            day = ow.S1_DAY_BY_STEP_ID[job["step"]]
            by_step = self.s1_variants_by_step.get(job["step"])
            if by_step:
                variant = by_step.pop(0) if len(by_step) > 1 else dict(by_step[0])
            elif self.s1_variants:
                variant = self.s1_variants.pop(0) if len(self.s1_variants) > 1 else dict(self.s1_variants[0])
            else:
                variant = {}
            variant = dict(variant)
            variant["dates"] = [day]
            write_s1_export(target, **variant)
        else:
            variant = self.s1_variants.pop(0) if len(self.s1_variants) > 1 else (self.s1_variants[0] if self.s1_variants else {})
            write_s1_export(target, **variant)
        files = sorted(p.name for p in target.iterdir() if p.suffix.lower() in (".tif", ".tiff"))
        return {"downloaded": files, "metadata_path": str(target / "job-results.json")}

    def close(self) -> None:
        self.calls.append("close")


def _make_fixture_root(base: Path, *, dry_corrupt: bool = False) -> Path:
    """Create a minimal temporary repository root for full workflow tests."""
    root = base / "repo"
    (root / "docs" / "datasets").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "reports").mkdir(parents=True, exist_ok=True)
    (root / "data").mkdir(parents=True, exist_ok=True)
    # Frozen index (read by manual_ingest.required_products) and the register path marker.
    shutil.copy2(
        REPO_ROOT / ow.DEFAULT_INDEX_REL,
        root / ow.DEFAULT_INDEX_REL,
    )
    (root / ow.REGISTER_REL).write_text("# stub wet register\n", encoding="utf-8")
    # Synthetic dry manifest + outputs for the unchanged-dry-outputs gate.
    dry_dir = root / "data/processed/PILOT-OBU-2018-DRY"
    dry_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for index in range(12):
        path = dry_dir / f"dry_{index:02d}.tif"
        path.write_bytes(f"synthetic dry output {index}\n".encode("ascii"))
        if dry_corrupt and index == 0:
            path.write_bytes(b"tampered\n")
        records.append(
            {
                "name": path.name,
                "path": f"data/processed/PILOT-OBU-2018-DRY/{path.name}",
                "sha256": _sha256(path) if not dry_corrupt else "0" * 64,
                "size_bytes": path.stat().st_size,
            }
        )
    (root / ow.DRY_STACK_MANIFEST_REL).write_text(
        json.dumps({"schema_version": 1, "outputs": records}, indent=2) + "\n",
        encoding="utf-8",
    )
    (root / ".gitignore").write_text(".env\n__pycache__/\n*.py[cod]\ndata/\n", encoding="utf-8")
    (root / ".env").write_text(
        "CDSE_REFRESH_TOKEN=stub-refresh-token-value\nCDSE_USERNAME=stub-user@example.invalid\n",
        encoding="utf-8",
    )
    (root / "data/aggregate_ledger.json").write_text(
        json.dumps({"used_bytes": 480352344}) + "\n", encoding="utf-8"
    )
    return root


class PinAndGraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.specs = _real_specs()
        cls.pins = ow.load_pinned_products(REPO_ROOT, specs=cls.specs)
        cls.plan = ow.plan_wet_processing(REPO_ROOT, specs=cls.specs, include_state=False)
        cls.steps = {step["id"]: step for step in cls.plan["steps"]}

    def test_pinned_register_products(self) -> None:
        self.assertEqual(len(self.pins), 11)
        s1 = [p for p in self.pins if p["sensor"] == "S1"]
        s2 = [p for p in self.pins if p["sensor"] == "S2"]
        self.assertEqual([p["acquisition_date"] for p in s1], list(ow.S1_EXPECTED_DATES))
        self.assertEqual([p["item_id"] for p in s2], [ow._S2_ITEM_ID])
        self.assertTrue(all(p["orbit_state"] == "ascending" and p["relative_orbit"] == 30 for p in s1))
        self.assertEqual(s2[0]["orbit_state"], "descending")
        self.assertEqual(s2[0]["relative_orbit"], 36)
        self.assertEqual(s2[0]["tile"], "T32NMM")

    def _mutated(self, label: str, **changes) -> list[dict]:
        specs = [dict(spec) for spec in self.specs]
        for spec in specs:
            if spec["label"] == label:
                spec.update(changes)
        return specs

    def test_substitution_or_drift_is_refused(self) -> None:
        cases = [
            self._mutated("S2_20181027", item_id="S2A_MSIL2A_20181027T094101_N0500_R036_T32NMM_OTHER"),
            self._mutated("S2_20181027", acquisition_date="2018-10-25"),
            self._mutated("S2_20181027", orbit_state="ascending"),
            self._mutated("S2_20181027", relative_orbit=79),
            self._mutated("S2_20181027", tile="T32NML"),
            self._mutated("S2_20181027", processing_version="04.00"),
            self._mutated("S2_20181027", product_uuid="00000000-0000-0000-0000-000000000000"),
            self._mutated("S1_20180904", platform="sentinel-1b"),
            self._mutated("S1_20180904", relative_orbit=132),
            self._mutated("S1_20180904", orbit_state="descending"),
            self._mutated("S1_20180904", polarisations=["HH", "HV"]),
            [s for s in self.specs if s["label"] != "S1_20181022"],
            self.specs + [dict(self.specs[0], label="S1_20181103")],
            self.specs + [dict(self.specs[0])],
        ]
        for specs in cases:
            with self.subTest(case=str(specs[-1].get("label") if specs else "none")):
                with self.assertRaises(ow.ProductMismatchError):
                    ow.verify_register_products(specs)
        # A copy of the real specs still verifies against the frozen pins.
        self.assertEqual(len(ow.verify_register_products([dict(s) for s in self.specs])), 11)

    def test_plan_shape_and_expected_contracts(self) -> None:
        expected_steps = ["preflight", "s2_fallback"] + [
            ow.s1_step_id(day) for day in ow.S1_EXPECTED_DATES
        ] + ["validate_exports", "assemble"]
        self.assertEqual([s["id"] for s in self.plan["steps"]], expected_steps)
        self.assertEqual(len(self.plan["steps"]), 14)
        self.assertEqual(self.plan["step_count"], 14)
        self.assertEqual(self.plan["remote_step_ids"], list(ow.REMOTE_STEP_IDS))
        self.assertEqual(len(self.plan["remote_step_ids"]), 11)
        self.assertEqual(self.plan["remote_step_ids"][0], "s2_fallback")
        self.assertNotIn("s1_stack", self.plan["remote_step_ids"])
        self.assertEqual(self.plan["frozen_grid"]["extent"], list(ow.GRID_EXTENT))
        self.assertEqual(self.plan["frozen_grid"]["aoi_pixels"], 251275)
        self.assertEqual(self.plan["expected_stack_outputs"]["raster_count"], 38)
        self.assertEqual(len(set(self.plan["expected_stack_outputs"]["files"])), 38)
        self.assertEqual(
            sorted(self.plan["expected_exports"]),
            sorted(["s2_fallback"] + list(ow.S1_DATE_STEP_IDS)),
        )
        for step_id in ow.REMOTE_STEP_IDS:
            step = self.steps[step_id]
            self.assertTrue(step["requires_remote_execution"])
            self.assertTrue(step["approval_required"])
            self.assertTrue(step["one_active_job"])
            self.assertEqual(step["outputs"], [f"{ow.EXPORTS_REL}/{step_id}"])
            self.assertEqual(step["expected_exports"]["graph_sha256"], step["graph_sha256"])
        previous = "s2_fallback"
        for day in ow.S1_EXPECTED_DATES:
            step_id = ow.s1_step_id(day)
            step = self.steps[step_id]
            self.assertEqual(step["depends_on"], [previous])
            self.assertEqual(step["expected_exports"]["acquisition_dates"], [day])
            self.assertEqual(
                step["expected_exports"]["temporal_extent"], ow.s1_date_temporal_extent(day)
            )
            self.assertEqual(step["expected_exports"]["item_ids"], [step["expected_exports"]["item_id"]])
            previous = step_id
        self.assertEqual(
            self.steps["validate_exports"]["depends_on"],
            ["s2_fallback"] + list(ow.S1_DATE_STEP_IDS),
        )
        self.assertEqual(self.steps["assemble"]["depends_on"], ["validate_exports"])
        # Legacy 10-date graph is recorded as an audit reference only.
        self.assertEqual(
            self.plan["graph_register"]["s1_stack"]["role"],
            "legacy_10_date_reference_not_submitted",
        )
        self.assertEqual(
            self.plan["graph_register"]["s1_stack"]["graph_sha256"],
            ow.LEGACY_S1_GRAPH_SHA256,
        )
        self.assertEqual(
            self.plan["legacy_s1_reference"]["graph_sha256"], ow.LEGACY_S1_GRAPH_SHA256
        )
        self.assertEqual(self.plan["approval"]["flag"], "--approve-remote")
        self.assertEqual(len(self.plan["approval"]["billable_operations"]), 3)
        self.assertFalse(self.plan["legend_unchanged"] is False)

    def test_graphs_are_deterministic_and_structurally_frozen(self) -> None:
        g1 = ow.build_graphs()
        g2 = ow.build_graphs()
        self.assertEqual(g1, g2)
        self.assertEqual(ow.canonical_graph_sha256(g1["s2_fallback"]), ow.canonical_graph_sha256(g2["s2_fallback"]))
        audit = ow.graph_audit(g1)
        self.assertEqual(sorted(audit), sorted(ow.REMOTE_STEP_IDS))
        for step_id, entry in audit.items():
            self.assertTrue(entry["passed"], entry["checks"])
            self.assertEqual(entry["graph_sha256"], self.steps[step_id]["graph_sha256"])
            self.assertEqual(entry["result_nodes"], ["save_result_" + ("s2" if step_id == "s2_fallback" else "s1")])
            self.assertTrue(entry["checks"]["load_temporal_pinned"])
        for day in ow.S1_EXPECTED_DATES:
            step_id = ow.s1_step_id(day)
            self.assertTrue(audit[step_id]["checks"]["s1_single_date_window"])
            self.assertEqual(audit[step_id]["acquisition_date"], day)
            self.assertEqual(audit[step_id]["temporal_extent"], [day, ow.s1_date_temporal_extent(day)[1]])
        # The legacy 10-date graph is audited separately and never submitted.
        legacy = ow.graph_audit({"s1_stack": ow.build_s1_graph()})["s1_stack"]
        self.assertTrue(legacy["passed"], legacy["checks"])
        self.assertTrue(legacy["checks"]["s1_legacy_full_window"])
        self.assertEqual(legacy["graph_sha256"], ow.LEGACY_S1_GRAPH_SHA256)
        self.assertNotIn("s1_stack", g1)
        s2 = g1["s2_fallback"]
        # Every load is pinned to the S2 collection, the frozen EPSG:6933
        # lattice extent (Task 29 target grid) and 2018-10-27 left-closed day.
        loads = [n for n in s2.values() if n["process_id"] == "load_collection"]
        self.assertEqual(len(loads), 4)
        for node in loads:
            args = node["arguments"]
            self.assertEqual(args["id"], "SENTINEL2_L2A")
            self.assertEqual(args["temporal_extent"], ["2018-10-27", "2018-10-28"])
            self.assertEqual(args["spatial_extent"], {"west": 799360.0, "south": 768480.0, "east": 808100.0, "north": 779980.0, "crs": 6933})
            self.assertEqual(set(args["properties"]), set(ow.S2_PROPERTIES))
        loaded = sorted({b for n in loads for b in n["arguments"]["bands"]})
        self.assertEqual(loaded, ["B02", "B03", "B04", "B08", "B11", "B12", "SCL"])
        # Every resample/clip lands on the frozen 20 m EPSG:6933 extent.
        resamples = [n for n in s2.values() if n["process_id"] == "resample_spatial"]
        clips = [n for n in s2.values() if n["process_id"] == "filter_bbox"]
        self.assertEqual(len(resamples), 4)
        self.assertEqual(len(clips), 4)
        for node in resamples:
            self.assertEqual(node["arguments"]["projection"], 6933)
            self.assertEqual(node["arguments"]["resolution"], 20)
            self.assertEqual(node["arguments"]["align"], "upper-left")
        for node in clips:
            self.assertEqual(node["arguments"]["extent"], {"west": 799360.0, "south": 768480.0, "east": 808100.0, "north": 779980.0, "crs": 6933})
        # Valid fraction rejects the frozen SCL reject set plus the null code 255.
        inner = json.dumps(s2["s2_validity_mask"]["arguments"]["process"])
        for code in sorted(ow.VALID_FRACTION_REJECTED_SCL):
            self.assertIn(f'"y": {code}', inner)
        self.assertIn('"y": 255', inner)
        self.assertEqual(set(ow.VALID_FRACTION_REJECTED_SCL), set(optical.REJECT_SCL) | {optical.SCL_NULL})
        s1 = g1[ow.s1_step_id(ow.S1_EXPECTED_DATES[0])]
        sar = [n for n in s1.values() if n["process_id"] == "sar_backscatter"]
        self.assertEqual(len(sar), 1)
        self.assertEqual(
            sar[0]["arguments"],
            {
                "data": {"from_node": "load_s1_grd"},
                "coefficient": "gamma0-terrain",
                "elevation_model": "COPERNICUS_30",
                "noise_removal": True,
            },
        )
        s1_load = s1["load_s1_grd"]["arguments"]
        self.assertEqual(s1_load["id"], "SENTINEL1_GRD")
        self.assertEqual(s1_load["temporal_extent"], [ow.S1_EXPECTED_DATES[0], "2018-07-07"])
        self.assertEqual(s1_load["bands"], ["VV", "VH"])
        self.assertEqual(set(s1_load["properties"]), set(ow.S1_PROPERTIES))
        self.assertEqual(s1_load["properties"]["processing:version"]["process_graph"]["eq1"]["arguments"]["y"], "01.00")
        self.assertEqual(s1_load["properties"]["sat:relative_orbit"]["process_graph"]["eq1"]["arguments"]["y"], 30)
        # Legacy graph keeps the full-season window and the frozen hash.
        legacy_s1 = ow.build_s1_graph()
        self.assertEqual(
            legacy_s1["load_s1_grd"]["arguments"]["temporal_extent"],
            list(ow.S1_TEMPORAL_EXTENT),
        )
        self.assertEqual(ow.canonical_graph_sha256(legacy_s1), ow.LEGACY_S1_GRAPH_SHA256)

    def test_s2_graph_explicit_target_grid_before_resampling(self) -> None:
        """Task 29 grid fix: the frozen extent+CRS is requested at load time.

        The Task 28 backend log proved the load layout is anchored at the raw
        reprojected WGS84 AOI corner (799365.3857125767, 779974.5040824267),
        which is off the frozen lattice by 0.73 px and forced the writer to
        realign to (799345.3857125767, 779994.5040824267) -> 438x576.  The
        revised graph must therefore request the already grid-aligned frozen
        extent in EPSG:6933 before any resampling, then clip exactly.
        """
        s2 = ow.build_s2_graph()
        loads = [n for n in s2.values() if n["process_id"] == "load_collection"]
        self.assertEqual(len(loads), 4)
        for node in loads:
            extent = node["arguments"]["spatial_extent"]
            self.assertEqual(extent, ow._grid_extent_6933())
            self.assertEqual(extent["crs"], ow.TARGET_EPSG)
            self.assertEqual(
                (extent["west"], extent["south"], extent["east"], extent["north"]),
                ow.GRID_EXTENT,
            )
            # The requested extent is exactly the frozen lattice: integer
            # pixel offsets at the target resolution, no reprojection residue.
            west, south, east, north = ow.GRID_EXTENT
            self.assertEqual((east - west) / ow.RESOLUTION_M, ow.GRID_WIDTH)
            self.assertEqual((north - south) / ow.RESOLUTION_M, ow.GRID_HEIGHT)
            self.assertEqual(west % ow.RESOLUTION_M, 0.0)
            self.assertEqual(north % ow.RESOLUTION_M, 0.0)
        # Exact extent filtering still runs after resample_spatial.
        resamples = [n for n in s2.values() if n["process_id"] == "resample_spatial"]
        clips = [n for n in s2.values() if n["process_id"] == "filter_bbox"]
        self.assertEqual(len(resamples), 4)
        self.assertEqual(len(clips), 4)
        for node in clips:
            self.assertEqual(node["arguments"]["extent"], ow._grid_extent_6933())
        # Frozen lattice constants are self-consistent with the transform.
        self.assertEqual((ow.GRID_TRANSFORM[0], ow.GRID_TRANSFORM[4]), (20.0, -20.0))
        self.assertEqual((ow.GRID_TRANSFORM[2], ow.GRID_TRANSFORM[5]), (ow.GRID_EXTENT[0], ow.GRID_EXTENT[3]))
        self.assertEqual(ow.GRID_WIDTH * ow.RESOLUTION_M, ow.GRID_EXTENT[2] - ow.GRID_EXTENT[0])
        self.assertEqual(ow.GRID_HEIGHT * ow.RESOLUTION_M, ow.GRID_EXTENT[3] - ow.GRID_EXTENT[1])
        self.assertEqual(ow.TARGET_CRS, "EPSG:6933")
        # The S1 graph was repaired in Task 31 (covered by
        # test_s1_graph_loads_frozen_epsg6933_extent): it requests the same
        # frozen extent, so no WGS84 load anchor remains in either graph.
        s1 = ow.build_s1_graph()
        self.assertEqual(
            s1["load_s1_grd"]["arguments"]["spatial_extent"], ow._grid_extent_6933()
        )
        self.assertNotEqual(
            s1["load_s1_grd"]["arguments"]["spatial_extent"], ow._spatial_extent_wgs84()
        )

    def test_s2_graph_metadata_scaling_chain_and_categorical_paths(self) -> None:
        """Task 29 scaling fix: (DN + BOA_ADD_OFFSET) / BOA_QUANTIFICATION_VALUE.

        Constants come from the pinned product's MTD_MSIL2A.xml (PB 05.00):
        BOA_ADD_OFFSET = -1000 for bands 0..12, BOA_QUANTIFICATION_VALUE =
        10000.  The chain must sit between the reflectance merge and the SCL
        merge so SCL codes and valid_fraction fractions stay unscaled.
        """
        s2 = ow.build_s2_graph()
        scaled = s2["s2_reflectance_scaled"]
        # The scaling is one apply() callback over the merged reflectance cube
        # (top-level add/divide on a data cube fails the CDSE dry-run
        # validator with "Datatype unknown"; see the Task 29 report).
        self.assertEqual(scaled["process_id"], "apply")
        self.assertEqual(scaled["arguments"]["data"], {"from_node": "merge_reflectance"})
        inner = scaled["arguments"]["process"]["process_graph"]
        self.assertEqual(sorted(inner), ["offset1", "scale1"])
        offset = inner["offset1"]
        divide = inner["scale1"]
        self.assertEqual(offset["process_id"], "add")
        self.assertEqual(offset["arguments"]["x"], {"from_parameter": "x"})
        self.assertEqual(offset["arguments"]["y"], ow.S2_BOA_ADD_OFFSET)
        self.assertEqual(divide["process_id"], "divide")
        self.assertEqual(divide["arguments"]["x"], {"from_node": "offset1"})
        self.assertEqual(divide["arguments"]["y"], ow.S2_BOA_QUANTIFICATION_VALUE)
        self.assertTrue(divide.get("result"))
        # No cube-level arithmetic node exists anywhere in the S2 graph.
        self.assertFalse(
            any(n.get("process_id") in ("add", "subtract", "multiply", "divide") for n in s2.values())
        )
        # Exactly two apply() nodes: the validity mask (SCL load) and scaling.
        applies = {nid: n for nid, n in s2.items() if n["process_id"] == "apply"}
        self.assertEqual(sorted(applies), ["s2_reflectance_scaled", "s2_validity_mask"])
        self.assertEqual(
            applies["s2_validity_mask"]["arguments"]["data"],
            {"from_node": "load_s2_scl_validity"},
        )
        validity_inner = applies["s2_validity_mask"]["arguments"]["process"]["process_graph"]
        self.assertFalse(
            any(
                n.get("process_id") in ("add", "subtract", "multiply", "divide")
                for n in validity_inner.values()
            )
        )
        # Only the six reflectance bands flow through the scaling node.
        self.assertEqual(s2["merge_with_scl"]["arguments"]["cube1"], {"from_node": "s2_reflectance_scaled"})
        self.assertEqual(s2["merge_with_scl"]["arguments"]["cube2"], {"from_node": "s2_scl_near_clipped"})
        self.assertEqual(
            s2["merge_with_valid_fraction"]["arguments"]["cube2"],
            {"from_node": "s2_valid_fraction_named"},
        )
        # Categorical SCL uses nearest-neighbour resampling; the fraction uses
        # average; reflectance uses average for the 10 m -> 20 m reduction.
        methods = {
            n["arguments"]["data"]["from_node"]: n["arguments"]["method"]
            for n in s2.values()
            if n["process_id"] == "resample_spatial"
        }
        self.assertEqual(
            methods,
            {
                "load_s2_reflectance_10m": "average",
                "load_s2_reflectance_20m": "average",
                "load_s2_scl_near": "near",
                "s2_validity_mask": "average",
            },
        )
        # SCL codes stay categorical: the SCL branch ends at the unscaled
        # nearest-neighbour clip and is merged after the scaling apply().
        self.assertEqual(s2["s2_scl_near_clipped"]["arguments"]["data"], {"from_node": "s2_scl_near_resampled"})
        self.assertEqual(s2["s2_scl_near_resampled"]["arguments"]["method"], "near")
        # S1 graph has no arithmetic scaling nodes at all.
        s1 = ow.build_s1_graph()
        self.assertFalse(any(n["process_id"] in ("add", "divide") for n in s1.values()))
        # The structural audit accepts the revised graphs and records new checks.
        audit = ow.graph_audit(ow.build_graphs())
        self.assertTrue(audit["s2_fallback"]["passed"], audit["s2_fallback"]["checks"])
        self.assertTrue(audit["s2_fallback"]["checks"]["s2_reflectance_scaling"])
        self.assertTrue(audit["s2_fallback"]["checks"]["s2_scl_unscaled"])
        self.assertTrue(audit["s2_fallback"]["checks"]["s2_validity_mask_categorical"])
        self.assertTrue(audit["s2_fallback"]["checks"]["s2_valid_fraction_apply"])
        for step_id in ow.S1_DATE_STEP_IDS:
            self.assertTrue(audit[step_id]["passed"], audit[step_id]["checks"])
        self.assertNotEqual(
            audit["s2_fallback"]["graph_sha256"],
            "b3d22b2bb832a2765c4d54605bfd28f0f31d6c7283beef6b0af9fbe7744c05c9",
        )
        legacy_audit = ow.graph_audit({"s1_stack": ow.build_s1_graph()})["s1_stack"]
        self.assertTrue(legacy_audit["passed"], legacy_audit["checks"])
        self.assertEqual(
            legacy_audit["graph_sha256"],
            "b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f",
        )

    def test_s1_graph_loads_frozen_epsg6933_extent(self) -> None:
        """Task 31 S1 grid fix: load_s1_grd requests the frozen EPSG:6933 extent.

        The Task 30 run showed the S1 export is 437x575 in EPSG:6933 but at the
        reprojected WGS84 AOI origin (799365.3857125767, 779974.5040824267),
        +5.3857 m east / -5.4959 m south of the frozen lattice, because the
        load anchored on the WGS84 AOI extent.  The frozen extent in the target
        CRS reprojects to itself, so requesting it makes the layout anchor
        exactly the frozen origin (799360.0, 779980.0) - as proved for S2 in
        Task 30.  All pinned S1 processing is preserved (5-node chain).
        """
        s1 = ow.build_s1_graph()
        load = s1["load_s1_grd"]
        self.assertEqual(load["process_id"], "load_collection")
        extent = load["arguments"]["spatial_extent"]
        self.assertEqual(
            extent,
            {
                "west": 799360.0,
                "south": 768480.0,
                "east": 808100.0,
                "north": 779980.0,
                "crs": 6933,
            },
        )
        self.assertEqual(extent, ow._grid_extent_6933())
        self.assertEqual(extent["crs"], ow.TARGET_EPSG)
        self.assertNotEqual(extent, ow._spatial_extent_wgs84())
        self.assertEqual(
            (extent["west"], extent["south"], extent["east"], extent["north"]),
            ow.GRID_EXTENT,
        )
        # No WGS84 extent remains as an anchor anywhere in the S1 graph.
        shown = json.dumps(s1)
        self.assertNotIn('"crs": 4326', shown)
        self.assertNotIn("8.284757", shown)
        self.assertNotIn("6.034714", shown)
        # Exact grid arithmetic: 437 x 575 at 20 m from the frozen origin.
        west, south, east, north = ow.GRID_EXTENT
        self.assertEqual((east - west) / ow.RESOLUTION_M, ow.GRID_WIDTH)
        self.assertEqual((north - south) / ow.RESOLUTION_M, ow.GRID_HEIGHT)
        self.assertEqual((ow.GRID_WIDTH, ow.GRID_HEIGHT), (437, 575))
        self.assertEqual(west % ow.RESOLUTION_M, 0.0)
        self.assertEqual(north % ow.RESOLUTION_M, 0.0)
        self.assertEqual(
            ow.GRID_TRANSFORM, (20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)
        )
        self.assertEqual(ow.TARGET_CRS, "EPSG:6933")
        # Pinned S1 chain, resample, clip and save are preserved (5 nodes).
        self.assertEqual(
            sorted(s1),
            [
                "load_s1_grd",
                "s1_clipped",
                "s1_resampled",
                "s1_sar_backscatter",
                "save_result_s1",
            ],
        )
        self.assertEqual(
            s1["s1_sar_backscatter"]["arguments"],
            {
                "data": {"from_node": "load_s1_grd"},
                "coefficient": "gamma0-terrain",
                "elevation_model": "COPERNICUS_30",
                "noise_removal": True,
            },
        )
        resample = s1["s1_resampled"]["arguments"]
        self.assertEqual(resample["projection"], 6933)
        self.assertEqual(resample["resolution"], 20)
        self.assertEqual(resample["method"], "bilinear")
        self.assertEqual(resample["align"], "upper-left")
        self.assertEqual(s1["s1_clipped"]["arguments"]["extent"], ow._grid_extent_6933())
        self.assertEqual(s1["save_result_s1"]["arguments"]["format"], "GTiff")
        self.assertTrue(s1["save_result_s1"].get("result"))
        # Pinned ten ascending R030 acquisitions, dates, constraints and bands.
        args = load["arguments"]
        self.assertEqual(args["id"], "SENTINEL1_GRD")
        self.assertEqual(args["temporal_extent"], ["2018-07-01", "2018-11-01"])
        self.assertEqual(args["bands"], ["VV", "VH"])
        self.assertEqual(args["properties"], ow._properties_graph(ow.S1_PROPERTIES))
        self.assertEqual(ow.S1_PROPERTIES["sat:orbit_state"], "ascending")
        self.assertEqual(ow.S1_PROPERTIES["sat:relative_orbit"], 30)
        s1_pins = [p for p in ow.PINNED_PRODUCTS if p["sensor"] == "S1"]
        self.assertEqual(len(s1_pins), 10)
        self.assertEqual(
            [p["acquisition_date"] for p in s1_pins],
            list(ow.S1_EXPECTED_DATES),
        )
        self.assertTrue(all(p["orbit_state"] == "ascending" for p in s1_pins))
        self.assertTrue(all(p["relative_orbit"] == 30 for p in s1_pins))
        # Structural audit: every per-date graph passes the frozen checks with
        # its own single-day window; the legacy graph keeps its frozen hash.
        audit = ow.graph_audit(ow.build_graphs())
        self.assertEqual(sorted(audit), sorted(ow.REMOTE_STEP_IDS))
        for day in ow.S1_EXPECTED_DATES:
            step_id = ow.s1_step_id(day)
            entry = audit[step_id]
            self.assertTrue(entry["passed"], entry["checks"])
            self.assertTrue(entry["checks"]["load_spatial_pinned"])
            self.assertTrue(entry["checks"]["s1_load_frozen_extent_6933"])
            self.assertTrue(entry["checks"]["s1_resample_bilinear"])
            self.assertTrue(entry["checks"]["s1_sar_backscatter_pinned"])
            self.assertTrue(entry["checks"]["clip_frozen_extent"])
            self.assertTrue(entry["checks"]["s1_single_date_window"])
            self.assertEqual(entry["temporal_extent"], [day, ow.s1_date_temporal_extent(day)[1]])
            self.assertEqual(entry["graph_sha256"], self.steps[step_id]["graph_sha256"])
        self.assertNotEqual(
            audit[ow.s1_step_id(ow.S1_EXPECTED_DATES[0])]["graph_sha256"],
            ow.LEGACY_S1_GRAPH_SHA256,
        )
        legacy_audit = ow.graph_audit({"s1_stack": ow.build_s1_graph()})["s1_stack"]
        self.assertTrue(legacy_audit["passed"], legacy_audit["checks"])
        self.assertEqual(
            legacy_audit["graph_sha256"],
            "b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f",
        )
        self.assertNotEqual(
            legacy_audit["graph_sha256"],
            "da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc",
        )
        # The Sentinel-2 graph is untouched by Task 31/34.
        self.assertEqual(
            ow.canonical_graph_sha256(ow.build_s2_graph()),
            "5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd",
        )

    def test_s2_scaling_formula_matches_product_metadata(self) -> None:
        """(DN + BOA_ADD_OFFSET) / BOA_QUANTIFICATION_VALUE from MTD_MSIL2A.xml."""
        self.assertEqual(
            ow.S2_MTD_SHA256,
            "c78fdd25860ac2d70becaf0aee3f2c1f7a188ab50f8f136050e8961699a28a1b",
        )
        self.assertEqual(ow.S2_BOA_QUANTIFICATION_VALUE, 10000.0)
        self.assertEqual(ow.S2_BOA_ADD_OFFSET, -1000.0)
        self.assertEqual(ow.S2_PROPERTIES["processing:version"], "05.00")

        def to_reflectance(dn: float) -> float:
            return (dn + ow.S2_BOA_ADD_OFFSET) / ow.S2_BOA_QUANTIFICATION_VALUE

        # Representative raw DN values observed in the rejected Task 28 export
        # (band1 min 247, scene min 87, scene max 10800) and the offset anchor.
        self.assertAlmostEqual(to_reflectance(87), -0.0913, places=4)
        self.assertAlmostEqual(to_reflectance(247), -0.0753, places=4)
        self.assertAlmostEqual(to_reflectance(1000), 0.0, places=9)
        self.assertAlmostEqual(to_reflectance(10800), 0.98, places=9)
        # The metadata-derived envelope accepts the correct conversion.
        self.assertGreaterEqual(-0.0913, ow.S2_REFLECTANCE_MIN)
        self.assertLessEqual(0.98, ow.S2_REFLECTANCE_MAX)
        # ... but rejects every plausible wrong conversion for this scene.
        unscaled_max = 10800.0
        self.assertGreater(unscaled_max, 2.0)  # Task 28 failure case 2
        self.assertGreater(10800.0 / 10000.0, ow.S2_REFLECTANCE_MAX)  # divide-by-10000 only
        self.assertGreater((10800.0 + 1000.0) / 10000.0, ow.S2_REFLECTANCE_MAX)  # flipped offset
        self.assertGreater((87.0 + 1000.0) / 10000.0, 0.0)  # flipped offset never goes negative
        self.assertLess(to_reflectance(87.0), 0.0)  # correct conversion does

    def test_task34_per_date_graphs_keep_frozen_s1_contract(self) -> None:
        """Each of the ten per-date graphs is the frozen S1 chain for one date only."""
        self.assertEqual(
            list(ow.S1_EXPECTED_DATES),
            [
                "2018-07-06", "2018-07-18", "2018-07-30", "2018-08-11", "2018-08-23",
                "2018-09-04", "2018-09-16", "2018-09-28", "2018-10-10", "2018-10-22",
            ],
        )
        self.assertEqual(len(ow.S1_DATE_STEP_IDS), 10)
        self.assertEqual(len(set(ow.S1_DATE_STEP_IDS)), 10)
        legacy = ow.build_s1_graph()
        graphs = ow.build_graphs()
        hashes: set[str] = set()
        for day in ow.S1_EXPECTED_DATES:
            step_id = ow.s1_step_id(day)
            self.assertEqual(step_id, "s1_" + day.replace("-", ""))
            self.assertEqual(ow.S1_DAY_BY_STEP_ID[step_id], day)
            self.assertEqual(ow.s1_date_step_map()[day], step_id)
            graph = graphs[step_id]
            self.assertEqual(graph, ow.build_s1_date_graph(day))
            self.assertEqual(len(graph), 5)
            self.assertEqual(
                sorted(graph),
                ["load_s1_grd", "s1_clipped", "s1_resampled", "s1_sar_backscatter", "save_result_s1"],
            )
            self.assertEqual(ow._graph_result_nodes(graph), ["save_result_s1"])
            load = graph["load_s1_grd"]["arguments"]
            self.assertEqual(load["id"], "SENTINEL1_GRD")
            # Left-closed single-day window [day, day+1).
            self.assertEqual(load["temporal_extent"], [day, ow.s1_date_temporal_extent(day)[1]])
            start, end = load["temporal_extent"]
            from datetime import date as _date, timedelta as _timedelta
            self.assertEqual(_date.fromisoformat(start), _date.fromisoformat(day))
            self.assertEqual(_date.fromisoformat(end) - _date.fromisoformat(start), _timedelta(days=1))
            # Exact ascending R030 Sentinel-1A property filters, identical to legacy.
            self.assertEqual(load["properties"], legacy["load_s1_grd"]["arguments"]["properties"])
            self.assertEqual(load["properties"], ow._properties_graph(ow.S1_PROPERTIES))
            self.assertEqual(
                ow.S1_PROPERTIES,
                {
                    "platform": "sentinel-1a",
                    "sat:orbit_state": "ascending",
                    "sat:relative_orbit": 30,
                    "sar:instrument_mode": "IW",
                    "product:type": "IW_GRDH_1S",
                    "processing:version": "01.00",
                },
            )
            self.assertEqual(load["bands"], ["VV", "VH"])
            # Exact frozen EPSG:6933 extent before RTC and resampling.
            self.assertEqual(
                load["spatial_extent"],
                {"west": 799360.0, "south": 768480.0, "east": 808100.0, "north": 779980.0, "crs": 6933},
            )
            self.assertEqual(load["spatial_extent"], ow._grid_extent_6933())
            self.assertEqual(load["spatial_extent"], legacy["load_s1_grd"]["arguments"]["spatial_extent"])
            # Identical RTC, resampling and clip nodes.
            for node_id in ("s1_sar_backscatter", "s1_resampled", "s1_clipped", "save_result_s1"):
                self.assertEqual(graph[node_id], legacy[node_id], (day, node_id))
            self.assertEqual(
                graph["s1_sar_backscatter"]["arguments"],
                {
                    "data": {"from_node": "load_s1_grd"},
                    "coefficient": "gamma0-terrain",
                    "elevation_model": "COPERNICUS_30",
                    "noise_removal": True,
                },
            )
            self.assertEqual(graph["s1_resampled"]["arguments"]["projection"], 6933)
            self.assertEqual(graph["s1_resampled"]["arguments"]["resolution"], 20)
            self.assertEqual(graph["s1_resampled"]["arguments"]["method"], "bilinear")
            self.assertEqual(graph["s1_clipped"]["arguments"]["extent"], ow._grid_extent_6933())
            self.assertEqual(graph["save_result_s1"]["arguments"]["format"], "GTiff")
            sha = ow.canonical_graph_sha256(graph)
            self.assertEqual(sha, self.steps[step_id]["graph_sha256"])
            self.assertEqual(sha, self.plan["graph_register"][step_id]["graph_sha256"])
            hashes.add(sha)
            # Graphs differ from each other and from the legacy graph only by temporal extent.
            for node_id in graph:
                if node_id == "load_s1_grd":
                    self.assertEqual(graph[node_id]["arguments"]["properties"], legacy[node_id]["arguments"]["properties"])
                else:
                    self.assertEqual(graph[node_id], legacy[node_id])
        self.assertEqual(len(hashes), 10)
        self.assertNotIn(ow.LEGACY_S1_GRAPH_SHA256, hashes)
        self.assertEqual(ow.canonical_graph_sha256(legacy), ow.LEGACY_S1_GRAPH_SHA256)
        self.assertEqual(ow.canonical_graph_sha256(graphs["s2_fallback"]), ow.S2_GRAPH_SHA256)
        # Unpinned or malformed dates are refused.
        for bad in ("2018-07-07", "2018-11-03", "2018-7-6", "", None):
            with self.assertRaises((ValueError, KeyError, TypeError)):
                ow.build_s1_date_graph(bad)  # type: ignore[arg-type]

    def test_stac_item_verification(self) -> None:
        for pin in ow.PINNED_PRODUCTS:
            report = ow.verify_stac_item(pin, fake_stac_item(pin))
            self.assertTrue(report["passed"], (pin["label"], report["failed"]))
        pin = next(p for p in ow.PINNED_PRODUCTS if p["label"] == "S2_20181027")
        for mutate, field in (
            (lambda i: i["properties"].update({"sat:orbit_state": "ascending"}), "sat:orbit_state"),
            (lambda i: i["properties"].update({"grid:code": "MGRS-32NML"}), "grid:code"),
            (lambda i: i["properties"].update({"datetime": "2018-10-25T09:41:01Z"}), "acquisition_date"),
            (lambda i: i.update({"bbox": [0, 0, 1, 1]}), "bbox_covers_aoi"),
            (lambda i: i["assets"].pop("SCL_20m"), "required_assets"),
        ):
            item = fake_stac_item(pin)
            mutate(item)
            report = ow.verify_stac_item(pin, item)
            self.assertFalse(report["passed"])
            self.assertIn(field, report["failed"])


class ExportValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_valid_s2_export_passes_with_descriptions_and_without(self) -> None:
        d1 = self.dir / "s2_desc"
        write_s2_export(d1, descriptors=list(ow.S2_EXPORT_BANDS))
        report = ow.validate_s2_export(d1)
        self.assertTrue(report["valid"])
        self.assertEqual(report["band_names_source"], "geotiff_band_descriptions")
        self.assertEqual(report["stac_metadata_file"], "job-results.json")
        self.assertEqual(report["dates"], ["2018-10-27"])
        self.assertEqual(report["files"][0]["date_source"], "stac_asset_metadata")
        self.assertEqual(report["stats"]["scl_codes"], sorted(set(_synthetic_s2_arrays()["scl"].ravel().tolist())))
        d2 = self.dir / "s2_nodesc"
        write_s2_export(d2, descriptors=None, write_stac=False)
        report2 = ow.validate_s2_export(d2)
        self.assertTrue(report2["valid"])
        self.assertEqual(report2["band_names_source"], "band_order_assumption")
        self.assertEqual(report2["files"][0]["date_source"], "filename")
        self.assertTrue(any("band descriptions absent" in w for w in report2["warnings"])
                        or any("STAC job result metadata absent" in w for w in report2["warnings"]))
        self.assertEqual(report2["stac_metadata_file"], None)

    def test_s2_export_rejections(self) -> None:
        cases: list[tuple[str, dict]] = [
            ("wrong_band_count", {"descriptors": ["B02", "B03", "B04", "B08", "B11", "B12", "SCL"]}),
            ("wrong_descriptions", {"descriptors": ["B02", "B03", "B04", "B08", "B11", "B12", "SCL", "other"]}),
            ("wrong_crs", {"crs": "EPSG:4326"}),
            ("wrong_transform", {"transform": Affine(20.0, 0.0, 799370.0, 0.0, -20.0, 779980.0)}),
            ("wrong_shape", {"shape": (ow.GRID_HEIGHT - 1, ow.GRID_WIDTH)}),
            ("wrong_date", {"stac_datetime": "2018-10-25T09:41:01.000000Z"}),
        ]
        for index, (name, kwargs) in enumerate(cases):
            with self.subTest(case=name):
                directory = self.dir / f"bad_{index}_{name}"
                write_s2_export(directory, **kwargs)
                with self.assertRaises(ow.ExportValidationError):
                    ow.validate_s2_export(directory)

    def _custom_s2(self, name: str, mutate) -> Path:
        directory = self.dir / name
        data = _synthetic_s2_arrays()
        arrays = [data["reflectance"][i] for i in range(6)] + [data["scl"].astype(np.float64), data["fraction"]]
        mutate(arrays)
        path = _write_tif(directory / S2_FILENAME, arrays, dtype="float32")
        meta = {
            "type": "Feature",
            "properties": {"datetime": "2018-10-27T09:41:01Z"},
            "assets": {S2_FILENAME: {"href": S2_FILENAME, "datetime": "2018-10-27T09:41:01Z"}},
        }
        (directory / "job-results.json").write_text(json.dumps(meta), encoding="utf-8")
        return directory

    def test_s2_value_range_and_integrity_rejections(self) -> None:
        def scale_dn(arrays):
            for i in range(6):
                arrays[i] = arrays[i] * 10000.0

        def fractional_scl(arrays):
            arrays[6] = arrays[6] + 0.4

        def scl_nan(arrays):
            arrays[6][0, 0] = np.nan

        def scl_oob(arrays):
            arrays[6][0, 0] = 42.0

        def fraction_high(arrays):
            arrays[7] = arrays[7] + 0.5

        def fraction_nan(arrays):
            arrays[7][0, 0] = np.nan

        def refl_inf(arrays):
            arrays[0][0, 0] = np.inf

        for name, mutate in (
            ("scale_dn", scale_dn),
            ("fractional_scl", fractional_scl),
            ("scl_nan", scl_nan),
            ("scl_oob", scl_oob),
            ("fraction_high", fraction_high),
            ("fraction_nan", fraction_nan),
            ("refl_inf", refl_inf),
        ):
            with self.subTest(case=name):
                directory = self._custom_s2(name, mutate)
                with self.assertRaises(ow.ExportValidationError):
                    ow.validate_s2_export(directory)

    def test_task28_grid_mismatch_failure_case_is_rejected(self) -> None:
        """Reproduce Task 28 failure case 1: the realigned 438x576 export.

        Exact geometry of both rejected attempt exports: shape 576x438 and
        transform origin (799345.3857125767, 779994.5040824267), i.e. the
        snapped grid the backend wrote when the load layout was anchored on
        the reprojected WGS84 AOI corner instead of the frozen lattice.
        """
        directory = self.dir / "task28_grid"
        bad_shape = (ow.GRID_HEIGHT + 1, ow.GRID_WIDTH + 1)
        refl = np.full((6, *bad_shape), 0.05, dtype=np.float64)
        scl = np.full(bad_shape, 4, dtype=np.float64)
        frac = np.full(bad_shape, 1.0, dtype=np.float32)
        snapped = Affine(20.0, 0.0, 799345.3857125767, 0.0, -20.0, 779994.5040824267)
        _write_tif(
            directory / "openEO_2018-10-27Z.tif",
            [refl[i] for i in range(6)] + [scl, frac],
            dtype="float32",
            transform=snapped,
        )
        with self.assertRaises(ow.ExportValidationError) as ctx:
            ow.validate_s2_export(directory)
        message = str(ctx.exception)
        self.assertIn("shape (576, 438) != frozen (575, 437)", message)
        self.assertIn("799345.3857125767", message)
        self.assertIn("779994.5040824267", message)
        self.assertIn("799360.0", message)

    def test_task28_unscaled_dn_failure_case_is_rejected(self) -> None:
        """Reproduce Task 28 failure case 2: reflectance exported as raw DN."""

        def raw_dn(arrays: list[np.ndarray]) -> None:
            for index in range(6):
                finite = np.isfinite(arrays[index])
                dn = np.clip(np.rint(arrays[index] * 10000.0 + 1000.0), 0, 10800.0)
                arrays[index] = np.where(finite, dn, np.nan)

        directory = self._custom_s2("task28_unscaled_dn", raw_dn)
        with self.assertRaises(ow.ExportValidationError) as ctx:
            ow.validate_s2_export(directory)
        self.assertIn("scaling not applied", str(ctx.exception))

    def test_offset_corrected_scaling_envelope_rejects_wrong_conversions(self) -> None:
        # (a) divide-by-10000 without the -1000 offset: the observed scene
        # peak DN 10800 gives 1.08 > 1.05 and is rejected.
        def divide_only(arrays: list[np.ndarray]) -> None:
            for index in range(6):
                finite = np.isfinite(arrays[index])
                dn = np.clip(np.rint(arrays[index] * 10000.0 + 1000.0), 0, 10800.0)
                wrong = dn / 10000.0
                coords = np.argwhere(finite)
                wrong[coords[0][0], coords[0][1]] = 10800.0 / 10000.0
                arrays[index] = np.where(finite, wrong, np.nan)

        directory = self._custom_s2("divide_only", divide_only)
        with self.assertRaises(ow.ExportValidationError) as ctx:
            ow.validate_s2_export(directory)
        self.assertIn("offset-corrected range", str(ctx.exception))

        # (b) sign-flipped offset (DN + 1000)/10000 instead of (DN - 1000):
        # the observed scene peak DN 10800 gives 1.18 > 1.05 and the water end
        # never goes negative, unlike the correct conversion.
        def flipped_offset(arrays: list[np.ndarray]) -> None:
            for index in range(6):
                finite = np.isfinite(arrays[index])
                dn = np.clip(np.rint(arrays[index] * 10000.0 + 1000.0), 0, 10800.0)
                wrong = (dn + 1000.0) / 10000.0
                coords = np.argwhere(finite)
                wrong[coords[0][0], coords[0][1]] = (10800.0 + 1000.0) / 10000.0
                arrays[index] = np.where(finite, wrong, np.nan)

        directory = self._custom_s2("flipped_offset", flipped_offset)
        with self.assertRaises(ow.ExportValidationError) as ctx:
            ow.validate_s2_export(directory)
        self.assertIn("offset-corrected range", str(ctx.exception))

        # (c) the metadata-derived conversion of the same DN round-trips into
        # the accepted envelope and passes every other check.
        def correct_offset(arrays: list[np.ndarray]) -> None:
            for index in range(6):
                finite = np.isfinite(arrays[index])
                dn = np.clip(np.rint(arrays[index] * 10000.0 + 1000.0), 0, 10800.0)
                converted = (dn + ow.S2_BOA_ADD_OFFSET) / ow.S2_BOA_QUANTIFICATION_VALUE
                arrays[index] = np.where(finite, converted, np.nan)

        directory = self._custom_s2("correct_offset", correct_offset)
        report = ow.validate_s2_export(directory)
        self.assertTrue(report["valid"])
        scaling = report["stats"]["reflectance_scaling"]
        self.assertEqual(scaling["boa_add_offset"], ow.S2_BOA_ADD_OFFSET)
        self.assertEqual(
            scaling["boa_quantification_value"], ow.S2_BOA_QUANTIFICATION_VALUE
        )

    @unittest.skipUnless(
        (REPO_ROOT / "data/openeo/PILOT-OBU-2018-WET/exports/s2_fallback").is_dir(),
        "real Task 28 rejected exports are gitignored data/",
    )
    def test_real_task28_rejected_exports_fail_validation(self) -> None:
        root = REPO_ROOT / "data/openeo/PILOT-OBU-2018-WET/exports/s2_fallback"
        seen = 0
        for attempt in ("attempt_1_rejected", "attempt_2_rejected"):
            directory = root / attempt
            if not directory.is_dir():
                continue
            seen += 1
            with self.subTest(attempt=attempt):
                with self.assertRaises(ow.ExportValidationError) as ctx:
                    ow.validate_s2_export(directory)
                message = str(ctx.exception)
                self.assertIn("shape (576, 438) != frozen (575, 437)", message)
                self.assertIn("799345.3857125767", message)
        self.assertGreaterEqual(seen, 1)

    def test_s2_extra_file_and_stac_integrity_checks(self) -> None:
        directory = self.dir / "two_tifs"
        write_s2_export(directory)
        shutil.copy2(directory / S2_FILENAME, directory / "second.tif")
        with self.assertRaises(ow.ExportValidationError):
            ow.validate_s2_export(directory)

        directory = self.dir / "size_mismatch"
        write_s2_export(directory)
        meta_path = directory / "job-results.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["assets"][S2_FILENAME]["file:size"] += 1
        meta_path.write_text(json.dumps(meta), encoding="utf-8")
        with self.assertRaises(ow.ExportValidationError):
            ow.validate_s2_export(directory)

        directory = self.dir / "checksum_mismatch"
        write_s2_export(directory)
        meta_path = directory / "job-results.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["assets"][S2_FILENAME]["file:checksum"] = "sha256:" + "0" * 64
        meta_path.write_text(json.dumps(meta), encoding="utf-8")
        with self.assertRaises(ow.ExportValidationError):
            ow.validate_s2_export(directory)

    def test_valid_s1_export_and_stac_date_source(self) -> None:
        directory = self.dir / "s1_ok"
        write_s1_export(directory, descriptors=["VV", "VH"])
        report = ow.validate_s1_export(directory)
        self.assertTrue(report["valid"])
        self.assertEqual(report["dates"], sorted(ow.S1_EXPECTED_DATES))
        self.assertEqual([f["acquisition_date"] for f in report["files"]], sorted(ow.S1_EXPECTED_DATES))
        self.assertEqual(report["band_names_source"], "geotiff_band_descriptions")
        self.assertTrue(all(f["date_source"] == "stac_asset_metadata" for f in report["files"]))
        self.assertEqual(report["stats"]["distinct_half_month_bins"], 8)
        # Without STAC metadata the date falls back to the file name.
        directory2 = self.dir / "s1_filename_dates"
        write_s1_export(directory2, write_stac=False)
        report2 = ow.validate_s1_export(directory2)
        self.assertTrue(report2["valid"])
        self.assertTrue(all(f["date_source"] == "filename" for f in report2["files"]))
        self.assertEqual(report2["band_names_source"], "band_order_assumption")

    def test_s1_export_rejections(self) -> None:
        # Missing look
        directory = self.dir / "missing_look"
        write_s1_export(directory, dates=list(ow.S1_EXPECTED_DATES[:-1]))
        with self.assertRaisesRegex(ow.ExportValidationError, "expected 10 GeoTIFFs"):
            ow.validate_s1_export(directory)
        # Extra (substituted) date
        directory = self.dir / "extra_look"
        write_s1_export(directory, dates=list(ow.S1_EXPECTED_DATES[:-1]) + ["2018-10-25"])
        with self.assertRaisesRegex(ow.ExportValidationError, "unexpected="):
            ow.validate_s1_export(directory)
        # Duplicate date (two files carrying the same pinned date) and a missing date
        directory = self.dir / "duplicate"
        write_s1_export(directory, dates=list(ow.S1_EXPECTED_DATES))
        first = directory / S1_FILENAME_TEMPLATE.format(date=ow.S1_EXPECTED_DATES[0])
        shutil.copy2(first, directory / "duplicate_copy.tif")
        meta_path = directory / "job-results.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["assets"]["duplicate_copy.tif"] = dict(meta["assets"][first.name], href="duplicate_copy.tif")
        meta_path.write_text(json.dumps(meta), encoding="utf-8")
        with self.assertRaisesRegex(ow.ExportValidationError, "duplicate"):
            ow.validate_s1_export(directory)
        # Wrong grid CRS / transform
        for name, kwargs in (
            ("wrong_crs", {"crs": "EPSG:4326"}),
            ("wrong_transform", {"transform": Affine(20.0, 0.0, 799360.0, 0.0, -20.0, 779900.0)}),
            ("wrong_descriptions", {"descriptors": ["VH", "VV"]}),
        ):
            directory = self.dir / f"s1_{name}"
            write_s1_export(directory, **kwargs)
            with self.assertRaises(ow.ExportValidationError):
                ow.validate_s1_export(directory)
        # STAC date says another day than the file name
        directory = self.dir / "s1_stac_wrong_date"
        write_s1_export(directory, stac_dates={ow.S1_EXPECTED_DATES[0]: "2018-07-07T17:45:13Z"})
        with self.assertRaisesRegex(ow.ExportValidationError, "unexpected="):
            ow.validate_s1_export(directory)
        # Non-positive / non-finite gamma nought
        directory = self.dir / "s1_zero"
        paths = write_s1_export(directory)
        vv, vh = _synthetic_s1_arrays(0)
        _write_tif(paths[0], [np.zeros(SHAPE, dtype=np.float32), vh], dtype="float32", nodata=float("nan"))
        with self.assertRaisesRegex(ow.ExportValidationError, "no finite positive"):
            ow.validate_s1_export(directory)
        directory = self.dir / "s1_inf"
        paths = write_s1_export(directory)
        vv, vh = _synthetic_s1_arrays(0)
        vv[5, 5] = np.inf
        _write_tif(paths[0], [vv, vh], dtype="float32", nodata=float("nan"))
        with self.assertRaisesRegex(ow.ExportValidationError, "inf"):
            ow.validate_s1_export(directory)


    def test_s1_single_date_export_valid_and_date_sources(self) -> None:
        day = ow.S1_EXPECTED_DATES[0]
        directory = self.dir / "s1_single_ok"
        write_s1_export(directory, dates=[day], descriptors=["VV", "VH"])
        report = ow.validate_s1_single_export(directory, day)
        self.assertTrue(report["valid"])
        self.assertEqual(report["step"], "s1_20180706")
        self.assertEqual(report["kind"], "s1_single_date_export")
        self.assertEqual(report["acquisition_date"], day)
        self.assertEqual(report["dates"], [day])
        self.assertEqual(len(report["files"]), 1)
        self.assertEqual(report["files"][0]["acquisition_date"], day)
        self.assertEqual(report["files"][0]["date_source"], "stac_asset_metadata")
        self.assertEqual(report["band_names_source"], "geotiff_band_descriptions")
        self.assertEqual(report["stats"], {"looks": 1, "dates": [day], "distinct_half_month_bins": 1})
        self.assertEqual(
            ow.validate_export_dir("s1_20180706", directory)["acquisition_date"], day
        )
        # Without STAC metadata the date resolves from the file name.
        directory2 = self.dir / "s1_single_filename"
        write_s1_export(directory2, dates=[day], write_stac=False)
        report2 = ow.validate_s1_single_export(directory2, day)
        self.assertTrue(report2["valid"])
        self.assertEqual(report2["files"][0]["date_source"], "filename")
        self.assertEqual(report2["band_names_source"], "band_order_assumption")
        self.assertIsNone(report2["stac_metadata_file"])
        self.assertTrue(any("STAC job result metadata absent" in w for w in report2["warnings"]))
        # A single-file STAC item whose top-level properties carry the date.
        directory3 = self.dir / "s1_single_top_props"
        paths = write_s1_export(directory3, dates=[day], write_stac=False)
        meta = {
            "type": "Feature",
            "id": "stub-s1-single",
            "properties": {"datetime": f"{day}T17:45:13Z"},
            "assets": {paths[0].name: {"href": paths[0].name}},
        }
        (directory3 / "job-results.json").write_text(json.dumps(meta), encoding="utf-8")
        report3 = ow.validate_s1_single_export(directory3, day)
        self.assertTrue(report3["valid"])
        self.assertEqual(report3["files"][0]["date_source"], "stac_item_properties")

    def test_s1_single_date_export_rejections(self) -> None:
        day = ow.S1_EXPECTED_DATES[0]
        # Unpinned expected date.
        directory = self.dir / "s1_single_ok_ref"
        write_s1_export(directory, dates=[day])
        with self.assertRaisesRegex(ow.ExportValidationError, "not one of the ten pinned"):
            ow.validate_s1_single_export(directory, "2018-07-07")
        # Missing file.
        empty = self.dir / "s1_single_empty"
        empty.mkdir()
        with self.assertRaisesRegex(ow.ExportValidationError, "expected exactly 1 GeoTIFF"):
            ow.validate_s1_single_export(empty, day)
        # Two files (e.g. an accidental second look) are rejected.
        two = self.dir / "s1_single_two"
        write_s1_export(two, dates=[day])
        shutil.copy2(
            two / S1_FILENAME_TEMPLATE.format(date=day),
            two / S1_FILENAME_TEMPLATE.format(date=ow.S1_EXPECTED_DATES[1]),
        )
        with self.assertRaisesRegex(ow.ExportValidationError, "expected exactly 1 GeoTIFF"):
            ow.validate_s1_single_export(two, day)
        # Substituted date: the export belongs to another pinned day.
        wrong_day = self.dir / "s1_single_wrong_day"
        write_s1_export(wrong_day, dates=[ow.S1_EXPECTED_DATES[1]])
        with self.assertRaisesRegex(ow.ExportValidationError, "!= pinned"):
            ow.validate_s1_single_export(wrong_day, day)
        # STAC date disagrees with the requested pinned date.
        stac_wrong = self.dir / "s1_single_stac_wrong"
        write_s1_export(stac_wrong, dates=[day], stac_dates={day: "2018-07-07T17:45:13Z"})
        with self.assertRaisesRegex(ow.ExportValidationError, "!= pinned"):
            ow.validate_s1_single_export(stac_wrong, day)
        # Grid / CRS / descriptors / dtype / values / STAC integrity.
        for name, kwargs in (
            ("wrong_crs", {"crs": "EPSG:4326"}),
            ("wrong_transform", {"transform": Affine(20.0, 0.0, 799370.0, 0.0, -20.0, 779980.0)}),
            ("wrong_descriptions", {"descriptors": ["VH", "VV"]}),
        ):
            directory = self.dir / f"s1_single_{name}"
            write_s1_export(directory, dates=[day], **kwargs)
            with self.assertRaises(ow.ExportValidationError):
                ow.validate_s1_single_export(directory, day)
        # Non-positive / non-finite gamma nought.
        directory = self.dir / "s1_single_zero"
        paths = write_s1_export(directory, dates=[day])
        vv, vh = _synthetic_s1_arrays(0)
        _write_tif(paths[0], [np.zeros(SHAPE, dtype=np.float32), vh], dtype="float32", nodata=float("nan"))
        with self.assertRaisesRegex(ow.ExportValidationError, "no finite positive"):
            ow.validate_s1_single_export(directory, day)
        directory = self.dir / "s1_single_inf"
        paths = write_s1_export(directory, dates=[day])
        vv, vh = _synthetic_s1_arrays(0)
        vv[5, 5] = np.inf
        _write_tif(paths[0], [vv, vh], dtype="float32", nodata=float("nan"))
        with self.assertRaisesRegex(ow.ExportValidationError, "inf"):
            ow.validate_s1_single_export(directory, day)
        # Integer dtype is not linear gamma nought float.
        directory = self.dir / "s1_single_int"
        write_s1_export(directory, dates=[day])
        paths = sorted(directory.glob("*.tif"))
        vv, vh = _synthetic_s1_arrays(0)
        _write_tif(
            paths[0],
            [
                (np.nan_to_num(np.clip(vv, 0, 1), nan=0.0) * 1000).astype(np.int16),
                (np.nan_to_num(np.clip(vh, 0, 1), nan=0.0) * 1000).astype(np.int16),
            ],
            dtype="int16",
        )
        with self.assertRaisesRegex(ow.ExportValidationError, "floating-point"):
            ow.validate_s1_single_export(directory, day)
        # STAC size and checksum mismatches are rejected.
        for field, value in (("file:size", 1), ("file:checksum", "sha256:" + "0" * 64)):
            directory = self.dir / f"s1_single_stac_{field.replace(':', '_')}"
            write_s1_export(directory, dates=[day])
            meta_path = directory / "job-results.json"
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            name = next(iter(meta["assets"]))
            meta["assets"][name][field] = value
            meta_path.write_text(json.dumps(meta), encoding="utf-8")
            with self.assertRaises(ow.ExportValidationError):
                ow.validate_s1_single_export(directory, day)
        # Unknown step ids are refused.
        with self.assertRaisesRegex(ow.ExportValidationError, "Unknown remote step id"):
            ow.validate_export_dir("s1_20180707", directory)
        # The legacy validator still requires the full ten-file set.
        with self.assertRaisesRegex(ow.ExportValidationError, "expected 10 GeoTIFFs"):
            ow.validate_s1_export(directory)


class PreflightAndApprovalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = _make_fixture_root(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_offline_preflight_gates_and_no_side_effects(self) -> None:
        out = self.root / "preflight_out.json"
        report = ow.run_preflight(self.root, remote=False, write_path=out)
        self.assertTrue(report["all_passed"], report["failed_gates"])
        self.assertTrue(report["all_offline_gates_passed"])
        self.assertIsNone(report["all_remote_gates_passed"])
        self.assertEqual(report["gates_total"], 10)
        self.assertEqual(report["jobs_created"], 0)
        self.assertFalse(report["submission_performed"])
        self.assertEqual(
            [g["id"] for g in report["gates"]],
            [
                "register_pins",
                "frozen_grid_and_window",
                "process_graphs",
                "legacy_s1_reference",
                "dry_outputs_unchanged",
                "credentials_configured_names_only",
                "gitignore_rules",
                "storage_and_lock",
                "approval_gate_self_test",
                "state_readable",
            ],
        )
        legacy_gate = next(g for g in report["gates"] if g["id"] == "legacy_s1_reference")
        self.assertTrue(legacy_gate["passed"])
        self.assertEqual(legacy_gate["detail"]["graph_sha256"], ow.LEGACY_S1_GRAPH_SHA256)
        self.assertFalse(legacy_gate["detail"]["submitted"])
        self.assertEqual(legacy_gate["detail"]["role"], "legacy_10_date_reference_not_submitted")
        graphs_gate = next(g for g in report["gates"] if g["id"] == "process_graphs")
        self.assertEqual(sorted(graphs_gate["detail"]), sorted(ow.REMOTE_STEP_IDS))
        self.assertTrue(out.is_file())
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["all_passed"], True)
        self.assertFalse((self.root / ow.OPENEO_DIR_REL).exists())
        self.assertFalse((self.root / ow.LOCK_REL).exists())
        # Credential values never appear, only variable names.
        raw = out.read_text(encoding="utf-8")
        self.assertNotIn("stub-refresh-token-value", raw)
        self.assertNotIn("stub-user@example.invalid", raw)
        cred = next(g for g in report["gates"] if g["id"] == "credentials_configured_names_only")
        self.assertEqual(
            cred["detail"]["configured_variable_names"],
            ["CDSE_REFRESH_TOKEN", "CDSE_USERNAME"],
        )

    def test_offline_preflight_detects_dry_drift_and_bad_register(self) -> None:
        other = _make_fixture_root(Path(self.tmp.name) / "corrupt", dry_corrupt=True)
        report = ow.run_preflight(other, remote=False)
        self.assertFalse(report["all_passed"])
        self.assertIn("dry_outputs_unchanged", report["failed_gates"])
        self.assertNotIn("register_pins", report["failed_gates"])
        # A substituted product spec fails the register pin gate.
        mutated = _real_specs()
        mutated[0] = dict(mutated[0], item_id="S1A_IW_GRDH_1SDV_SUBSTITUTED")
        report_bad = ow.run_preflight(self.root, remote=False, specs=mutated)
        self.assertFalse(report_bad["all_passed"])
        self.assertIn("register_pins", report_bad["failed_gates"])
        # The real pinned specs pass every offline gate.
        report_real = ow.run_preflight(self.root, remote=False, specs=_real_specs())
        self.assertTrue(report_real["all_passed"], report_real["failed_gates"])

    def test_remote_preflight_is_read_only_and_validates_active_graphs(self) -> None:
        stub = StubAdapter(self.root)
        out = self.root / ow.PREFLIGHT_REL
        report = ow.run_preflight(self.root, remote=True, adapter=stub, write_path=out)
        self.assertTrue(report["all_passed"], report["failed_gates"])
        self.assertEqual(report["mode"], "offline+remote_readonly")
        self.assertEqual(report["gates_total"], 17)
        self.assertEqual(report["remote_readonly"]["post_validation_calls"], 11)
        self.assertEqual(report["remote_readonly"]["active_graphs_validated"], list(ow.REMOTE_STEP_IDS))
        self.assertFalse(report["remote_readonly"]["legacy_s1_graph_submitted"])
        self.assertEqual(report["jobs_created"], 0)
        self.assertFalse(report["submission_performed"])
        for forbidden in ("create_job", "start_job", "download_results"):
            self.assertNotIn(forbidden, stub.calls)
        self.assertEqual(stub.calls.count("validate_graph"), 11)
        graph_gate = next(g for g in report["gates"] if g["id"] == "remote_graph_validation")
        self.assertEqual(sorted(graph_gate["detail"]["graphs"]), sorted(ow.REMOTE_STEP_IDS))
        self.assertNotIn("s1_stack", graph_gate["detail"]["graphs"])
        self.assertEqual(sum(1 for c in stub.calls if c.startswith("stac:")), 11)
        self.assertEqual(sum(1 for c in stub.calls if c.startswith("describe_collection:")), 2)
        stac_gate = next(g for g in report["gates"] if g["id"] == "remote_stac_items")
        self.assertEqual(stac_gate["detail"]["verified"], 11)
        self.assertTrue(out.is_file())
        self.assertEqual(len(stub.jobs), 0)

    def test_remote_preflight_failure_paths_never_create_jobs(self) -> None:
        stub = StubAdapter(self.root)
        stub.validation_errors = {"s2_fallback": [{"code": "Invalid", "message": "bad graph"}]}
        report = ow.run_preflight(self.root, remote=True, adapter=stub)
        self.assertFalse(report["all_passed"])
        self.assertIn("remote_graph_validation", report["failed_gates"])
        self.assertNotIn("create_job", stub.calls)
        self.assertEqual(len(stub.jobs), 0)

        stub2 = StubAdapter(self.root)
        stub2.account_ok = False
        report2 = ow.run_preflight(self.root, remote=True, adapter=stub2)
        self.assertFalse(report2["all_passed"])
        self.assertIn("remote_account", report2["failed_gates"])
        dumped = json.dumps(report2)
        self.assertNotIn("PROBE-VALUE-123", dumped)
        self.assertIn("[REDACTED]", dumped)
        self.assertEqual(
            stub2.calls,
            ["preflight_account"],
        )

        stub3 = StubAdapter(self.root)
        stub3.stac_mutator = lambda item, pin: dict(
            item, properties=dict(item["properties"], **({"sat:relative_orbit": 999}))
        ) if pin["sensor"] == "S1" else item
        report3 = ow.run_preflight(self.root, remote=True, adapter=stub3)
        self.assertIn("remote_stac_items", report3["failed_gates"])
        self.assertFalse(report3["all_passed"])
        self.assertEqual(len(stub3.jobs), 0)
        self.assertNotIn("create_job", stub3.calls)

        stub4 = StubAdapter(self.root)
        stub4.existing_jobs = [{"id": "foreign-active", "status": "running", "title": "other", "description": "other"}]
        report4 = ow.run_preflight(self.root, remote=True, adapter=stub4)
        self.assertIn("remote_single_active_job", report4["failed_gates"])
        self.assertEqual(len(stub4.jobs), 0)

    def test_run_without_approval_refuses_before_any_call_or_write(self) -> None:
        stub = StubAdapter(self.root)
        ledger_before = (self.root / ow.LEDGER_REL).read_text(encoding="utf-8")
        with self.assertRaises(ow.RemoteApprovalRequired) as ctx:
            ow.run_wet_openeo(self.root, approve_remote=False, adapter=stub)
        message = str(ctx.exception)
        self.assertIn("--approve-remote", message)
        self.assertIn("POST /jobs", message)
        self.assertIn("POST /jobs/{job_id}/results", message)
        self.assertIn("/results", message)
        self.assertEqual(stub.calls, [])
        self.assertEqual(stub.jobs, {})
        self.assertFalse((self.root / ow.STATE_REL).exists())
        self.assertFalse((self.root / ow.OPENEO_DIR_REL).exists())
        self.assertFalse((self.root / ow.LOCK_REL).exists())
        self.assertFalse((self.root / ow.PROCESSED_REL).exists())
        self.assertEqual((self.root / ow.LEDGER_REL).read_text(encoding="utf-8"), ledger_before)

    def test_cli_run_refusal_and_zero_side_effects(self) -> None:
        code, out, err = _run_cli(["--run", "--root", str(self.root)])
        self.assertEqual(code, 2)
        self.assertIn("REFUSED", out)
        self.assertIn("--approve-remote", out)
        self.assertIn("POST /jobs", out)
        out.encode("ascii")
        self.assertFalse((self.root / ow.STATE_REL).exists())
        self.assertFalse((self.root / ow.PROCESSED_REL).exists())
        self.assertEqual(err, "")


class EndToEndStubTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = _make_fixture_root(Path(cls.tmp.name))
        cls.specs = _real_specs()
        cls.dry_before = {
            path.name: _sha256(path)
            for path in sorted((cls.root / "data/processed/PILOT-OBU-2018-DRY").iterdir())
        }
        cls.stub = StubAdapter(cls.root)
        cls.result = ow.run_wet_openeo(
            cls.root,
            approve_remote=True,
            adapter=cls.stub,
            specs=cls.specs,
            poll_interval=0.0,
            sleep=lambda _s: None,
        )
        cls.state = json.loads((cls.root / ow.STATE_REL).read_text(encoding="utf-8"))
        cls.manifest = json.loads((cls.root / ow.STACK_MANIFEST_REL).read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_run_completes_sequential_single_active_jobs(self) -> None:
        self.assertTrue(self.result["ok"])
        self.assertEqual(self.stub.max_active_jobs_seen, 1)
        # One S2 job + ten sequential single-date S1 jobs.
        self.assertEqual(self.stub.calls.count("create_job"), 11)
        self.assertEqual(len(self.stub.jobs), 11)
        expected_job_ids = ["stub-job-1"] + [f"stub-job-{i}" for i in range(2, 12)]
        for job_id in expected_job_ids:
            self.assertEqual(self.stub.calls.count(f"start_job:{job_id}"), 1)
            self.assertEqual(self.stub.calls.count(f"download_results:{job_id}"), 1)
        idx = lambda c: self.stub.calls.index(c)
        self.assertLess(idx("create_job"), idx("start_job:stub-job-1"))
        self.assertLess(idx("start_job:stub-job-1"), idx("download_results:stub-job-1"))
        # Each job is created, started, downloaded and validated before the next job.
        previous_download = idx("download_results:stub-job-1")
        for i, job_id in enumerate(expected_job_ids[1:], start=1):
            created = self.stub.calls.index("create_job", previous_download + 1)
            started = idx(f"start_job:{job_id}")
            downloaded = idx(f"download_results:{job_id}")
            self.assertLess(previous_download, created)
            self.assertLess(created, started)
            self.assertLess(started, downloaded)
            previous_download = downloaded
        # Job -> step mapping: S2 first, then the ten pinned dates in order.
        jobs_by_step = {job["step"]: job_id for job_id, job in self.stub.jobs.items()}
        self.assertEqual(jobs_by_step["s2_fallback"], "stub-job-1")
        for index, day in enumerate(ow.S1_EXPECTED_DATES):
            step_id = ow.s1_step_id(day)
            self.assertEqual(jobs_by_step[step_id], f"stub-job-{index + 2}")
            self.assertEqual(self.result["steps"][step_id]["job_id"], f"stub-job-{index + 2}")
            self.assertEqual(self.stub.jobs[f"stub-job-{index + 2}"]["attempt"], 1)
            # Every per-date job carries only that date's graph and its own marker.
            job = self.stub.jobs[f"stub-job-{index + 2}"]
            self.assertEqual(job["graph"], ow.build_s1_date_graph(day))
            self.assertIn(f"task27:{ow.CELL_ID}:{step_id}:", job["description"])
            self.assertIn(ow.canonical_graph_sha256(ow.build_s1_date_graph(day))[:16], job["description"])
        self.assertEqual(self.result["steps"]["s2_fallback"]["job_id"], "stub-job-1")
        self.assertNotIn("s1_stack", self.result["steps"])
        self.assertNotIn("s1_stack", self.stub.jobs.values())
        self.assertFalse((self.root / ow.LOCK_REL).exists())
        self.assertIsNone(self.state["active_job"])
        self.assertTrue(self.state["remote_execution_approved"])
        for step_id in (
            ["preflight", "s2_fallback"]
            + [ow.s1_step_id(day) for day in ow.S1_EXPECTED_DATES]
            + ["validate_exports", "assemble"]
        ):
            self.assertEqual(self.state["steps"][step_id]["status"], "complete", step_id)
        self.assertNotIn("s1_stack", self.state["steps"])
        self.assertEqual(self.state["schema_version"], ow.STATE_SCHEMA_VERSION)
        ops = [(op["method"], op["path"]) for op in self.state["remote_operations"]]
        expected_ops: list[tuple[str, str]] = []
        for job_id in expected_job_ids:
            expected_ops.extend(
                [
                    ("POST", "/jobs"),
                    ("POST", f"/jobs/{job_id}/results"),
                    ("GET", f"/jobs/{job_id}/results"),
                ]
            )
        self.assertEqual(ops, expected_ops)
        events = [entry["event"] for entry in self.state["history"] if entry["step"] == "s2_fallback"]
        for event in ("job_created", "job_started", "export_accepted"):
            self.assertIn(event, events)
        # Per-step logs exist for every attempt and carry no credentials.
        log_steps = (
            [("preflight", 1), ("s2_fallback", 1)]
            + [(ow.s1_step_id(day), 1) for day in ow.S1_EXPECTED_DATES]
            + [("validate_exports", 1), ("assemble", 1)]
        )
        for step_id, attempt in log_steps:
            log = self.root / ow.LOGS_REL / f"{step_id}_attempt_{attempt}.log"
            self.assertTrue(log.is_file(), log)
            text = log.read_text(encoding="ascii")
            self.assertNotIn("stub-refresh-token-value", text)
            self.assertNotIn("stub-user@example.invalid", text)
            self.assertNotIn("stub-refresh-token-value", (self.root / ow.STATE_REL).read_text(encoding="utf-8"))
        self.assertIn("backend-log [info] stub backend log for stub-job-1",
                      (self.root / ow.LOGS_REL / "s2_fallback_attempt_1.log").read_text(encoding="ascii"))
        # Each date's accepted export was validated immediately and has its own validation.json.
        for day in ow.S1_EXPECTED_DATES:
            step_id = ow.s1_step_id(day)
            st = self.state["steps"][step_id]
            self.assertEqual(st["attempts"], 1)
            self.assertEqual(st["accepted_dir"], f"{ow.EXPORTS_REL}/{step_id}/attempt_1")
            accepted = self.root / st["accepted_dir"]
            self.assertTrue((accepted / "validation.json").is_file())
            self.assertEqual(st["validation"]["dates"], [day])
            self.assertEqual(len(st["validation"]["files"]), 1)
            self.assertEqual(st["job_history"][-1]["status"], "finished")
            self.assertEqual(
                st["job_history"][-1]["files"], [st["validation"]["files"][0]["name"]]
            )
            self.assertEqual(
                [h["status"] for h in st["job_history"]], ["finished"]
            )

    def test_manifest_schema_and_outputs(self) -> None:
        m = self.manifest
        self.assertEqual(m["schema_version"], 1)
        self.assertEqual(m["cell_id"], ow.CELL_ID)
        self.assertEqual(m["stage"], "observation_stack")
        self.assertEqual(
            sorted(m.keys()),
            sorted([
                "schema_version", "cell_id", "stage", "generated_at_utc", "window", "recipe",
                "sources", "observations", "per_date", "g7_assessment", "qc", "outputs",
                "storage", "limitations",
            ]),
        )
        self.assertEqual(m["window"]["start_inclusive"], "2018-07-01")
        self.assertEqual(m["window"]["end_inclusive"], "2018-10-31")
        self.assertEqual(m["window"]["end_exclusive"], "2018-11-01")
        self.assertEqual(m["recipe"]["target_grid"], JSON_GRID)
        self.assertEqual(m["recipe"]["aoi_bounds_wgs84"], list(ow.AOI_WGS84))
        self.assertEqual(len(m["outputs"]), 38)
        self.assertEqual([r["name"] for r in m["outputs"]], ow.expected_stack_outputs())
        expected_band_counts = {
            "S2_features_composite_20m.tif": 9,
            "S1_gamma0_composite_db.tif": 2,
            "observation_support_20m.tif": 4,
            "S1_engineering_water_class_20m.tif": 1,
            "S2_reflectance_20m.tif": 6,
            "S2_indices_20m.tif": 3,
            "S2_valid_fraction_20m.tif": 6,
            "S2_quality_20m.tif": 4,
            "S1_gamma0_linear.tif": 2,
            "S1_gamma0_db.tif": 2,
            "S1_gamma0_quality.tif": 4,
        }
        for rec in m["outputs"]:
            self.assertEqual(
                sorted(rec.keys()),
                sorted(["name", "path", "bands", "dtype", "size_bytes", "sha256", "crs", "transform", "gcps_carried"]),
            )
            self.assertNotIn("\\", rec["path"])
            self.assertEqual(rec["path"], f"{ow.PROCESSED_REL}/{rec['name']}")
            self.assertEqual(rec["crs"], "EPSG:6933")
            self.assertEqual(rec["transform"], list(ow.GRID_TRANSFORM))
            self.assertEqual(rec["gcps_carried"], False)
            self.assertEqual(len(rec["bands"]), expected_band_counts[Path(rec["name"]).name])
            path = self.root / rec["path"]
            self.assertTrue(path.is_file(), rec["path"])
            self.assertEqual(path.stat().st_size, rec["size_bytes"])
            self.assertEqual(_sha256(path), rec["sha256"])
            with rasterio.open(path) as ds:
                self.assertEqual((ds.height, ds.width), (ow.GRID_HEIGHT, ow.GRID_WIDTH))
                self.assertEqual(ds.crs.to_string(), "EPSG:6933")
                self.assertEqual(tuple(ds.transform)[:6], ow.GRID_TRANSFORM)
                self.assertEqual(ds.count, len(rec["bands"]))
                self.assertEqual([d for d in ds.descriptions], rec["bands"])
        top = {rec["name"]: rec for rec in m["outputs"] if "/" not in rec["name"]}
        self.assertEqual(top["S2_features_composite_20m.tif"]["bands"], list(ow.scoring.OPTICAL_FEATURES))
        self.assertEqual(top["S1_gamma0_composite_db.tif"]["bands"], ["VV", "VH"])
        self.assertEqual(top["observation_support_20m.tif"]["bands"],
                         ["optical_acquisitions", "optical_bins", "radar_acquisitions", "radar_bins"])
        self.assertEqual(top["S1_engineering_water_class_20m.tif"]["bands"], ["engineering_water_class"])
        self.assertEqual(top["S1_engineering_water_class_20m.tif"]["dtype"], "uint8")

    def test_g7_assessment_qc_provenance_and_limitations(self) -> None:
        m = self.manifest
        g7 = m["g7_assessment"]
        self.assertEqual(g7["cell_level"]["S2"], {"acquisitions": 1, "bins": 1, "sufficient": False})
        self.assertEqual(g7["cell_level"]["S1"], {"acquisitions": 10, "bins": 8, "sufficient": True})
        self.assertEqual(g7["per_pixel"]["pixels_in_aoi"], 251275)
        self.assertEqual(g7["per_pixel"]["optical_sufficient_pixels"], 0)
        self.assertGreater(g7["per_pixel"]["radar_sufficient_pixels"], 0)
        self.assertGreater(g7["per_pixel"]["radar_geometry_valid_pixels"], 0)
        self.assertFalse(g7["cell_ready_for_paired_route_comparison"])
        self.assertTrue(g7["usable_observations_floor_is_report_only"])
        self.assertEqual(
            g7["claims_made"],
            {"accuracy": False, "validation": False, "national": False, "causal": False},
        )
        eng = g7["engineering_water_class"]
        self.assertTrue(eng["performed"])
        self.assertEqual(eng["configuration_sha256"], ow.scoring.ENGINEERING_CONFIGURATION_SHA256)
        self.assertEqual(set(eng["codes"]), {"0", "1", "2", "255"})
        counts = eng["pixels_in_aoi"]
        self.assertEqual(sum(counts.values()), 251275)
        self.assertGreater(counts["water"], 0)
        self.assertGreater(counts["non_water"], 0)
        # Pixels with no valid radar look (100 + 3*437 zero-VV + 3*437 NaN-VH) are unsupported.
        self.assertEqual(counts["unsupported"], 100 + 3 * 437 + 3 * 437)
        self.assertEqual(sorted(m["observations"]["S2"]["bins_used"]), [[2018, 10, 1]])
        self.assertEqual(len(m["observations"]["S1"]["bins_used"]), 8)
        self.assertEqual(m["observations"]["S2"]["sufficient"], False)
        self.assertEqual(m["observations"]["S1"]["sufficient"], True)
        self.assertEqual(m["observations"]["S2"]["items"][0]["item_id"], ow._S2_ITEM_ID)
        for sensor in ("S2", "S1"):
            thresholds = m["observations"][sensor]["thresholds"]
            self.assertEqual(thresholds, {"min_acquisitions": 3, "min_bins": 2, "max_bins": 8})

        s2 = m["per_date"]["S2"]
        self.assertEqual(len(s2), 1)
        self.assertEqual(
            sorted(s2[0].keys()),
            sorted([
                "item_id", "acquisition_date", "bin", "source", "identity", "outputs",
                "acquisition_manifest", "acquisition_sha256", "openeo_job_id", "graph_sha256",
            ]),
        )
        self.assertEqual(s2[0]["source"], "openeo_export")
        self.assertEqual(s2[0]["acquisition_date"], "2018-10-27")
        self.assertEqual(s2[0]["bin"], [2018, 10, 1])
        self.assertEqual(s2[0]["openeo_job_id"], "stub-job-1")
        self.assertEqual(s2[0]["graph_sha256"], ow.canonical_graph_sha256(ow.build_s2_graph()))
        val_path = self.root / s2[0]["acquisition_manifest"]
        self.assertTrue(val_path.is_file())
        self.assertEqual(_sha256(val_path), s2[0]["acquisition_sha256"])
        self.assertEqual(len(s2[0]["outputs"]), 4)
        self.assertEqual(
            {rec["name"] for rec in s2[0]["outputs"]},
            {
                "S2_20181027/S2_reflectance_20m.tif",
                "S2_20181027/S2_indices_20m.tif",
                "S2_20181027/S2_valid_fraction_20m.tif",
                "S2_20181027/S2_quality_20m.tif",
            },
        )
        s1 = m["per_date"]["S1"]
        self.assertEqual(len(s1), 10)
        self.assertEqual([e["acquisition_date"] for e in s1], list(ow.S1_EXPECTED_DATES))
        per_date_graph_shas = {
            day: ow.canonical_graph_sha256(ow.build_s1_date_graph(day))
            for day in ow.S1_EXPECTED_DATES
        }
        for index, entry in enumerate(s1):
            self.assertEqual(
                sorted(entry.keys()),
                sorted([
                    "item_id", "acquisition_date", "bin", "identity",
                    "gamma_nought_manifest", "outputs_used", "acquisition_manifest",
                    "acquisition_sha256", "openeo_job_id", "graph_sha256",
                ]),
            )
            # Every look carries its own single-date job and per-date graph hash.
            self.assertEqual(entry["openeo_job_id"], f"stub-job-{index + 2}")
            self.assertEqual(entry["graph_sha256"], per_date_graph_shas[entry["acquisition_date"]])
            self.assertNotEqual(entry["graph_sha256"], ow.LEGACY_S1_GRAPH_SHA256)
            self.assertEqual(len(entry["outputs_used"]), 2)
            self.assertEqual(
                [rec["name"].split("/")[-1] for rec in entry["outputs_used"]],
                ["S1_gamma0_linear.tif", "S1_gamma0_quality.tif"],
            )
            gamma = self.root / entry["gamma_nought_manifest"]["path"]
            self.assertEqual(_sha256(gamma), entry["gamma_nought_manifest"]["sha256"])
            self.assertEqual(
                entry["acquisition_manifest"],
                f"{ow.EXPORTS_REL}/{ow.s1_step_id(entry['acquisition_date'])}/attempt_1/validation.json",
            )
            self.assertEqual(entry["gamma_nought_manifest"]["path"], entry["acquisition_manifest"])
        self.assertEqual(len({e["openeo_job_id"] for e in s1}), 10)
        self.assertEqual(len({e["graph_sha256"] for e in s1}), 10)
        # Per-date validation.json files are distinct and hash-consistent.
        self.assertEqual(len({e["acquisition_sha256"] for e in s1}), 10)

        qc = m["qc"]
        for key in (
            "input_integrity", "grid_consistency", "valid_masks", "spatial_coverage",
            "determinism", "report_only_flags", "scientific_validation", "openeo_exports",
        ):
            self.assertIn(key, qc)
        self.assertTrue(qc["input_integrity"]["all_sha256_match"])
        self.assertEqual(qc["input_integrity"]["validated_export_files"], 11)
        self.assertEqual(qc["grid_consistency"]["files_checked"], 38)
        self.assertTrue(qc["grid_consistency"]["all_on_frozen_lattice"])
        self.assertTrue(qc["determinism"]["identical"])
        self.assertTrue(qc["report_only_flags"]["usable_observations"]["flagged"])
        self.assertFalse(qc["scientific_validation"]["performed"])
        self.assertEqual(qc["openeo_exports"]["s2_job_id"], "stub-job-1")
        self.assertEqual(
            qc["openeo_exports"]["s1_job_ids"],
            {ow.s1_step_id(day): f"stub-job-{index + 2}" for index, day in enumerate(ow.S1_EXPECTED_DATES)},
        )
        self.assertEqual(
            qc["openeo_exports"]["s1_graph_sha256s"],
            {ow.s1_step_id(day): per_date_graph_shas[day] for day in ow.S1_EXPECTED_DATES},
        )
        self.assertEqual(
            qc["openeo_exports"]["s1_legacy_reference_graph_sha256"], ow.LEGACY_S1_GRAPH_SHA256
        )
        self.assertTrue(qc["openeo_exports"]["s1_jobs_sequential_single_active"])
        self.assertNotIn("s1_job_id", qc["openeo_exports"])
        self.assertEqual(
            sorted(qc["input_integrity"]["stac_metadata_files"]),
            sorted(["s2_fallback"] + list(ow.S1_DATE_STEP_IDS)),
        )
        self.assertEqual(
            sorted(qc["input_integrity"]["band_names_source"]),
            sorted(["s2_fallback"] + list(ow.S1_DATE_STEP_IDS)),
        )
        self.assertEqual(qc["valid_masks"]["pixels_in_aoi"], 251275)

        sources = m["sources"]
        self.assertEqual(sources["route"], "direct_cdse_openeo")
        self.assertEqual(sources["exports"]["s2_fallback"]["job_id"], "stub-job-1")
        self.assertEqual(len(sources["exports"]["s1_stack"]["files"]), 10)
        self.assertEqual(sources["exports"]["s1_stack"]["kind"], "aggregate_of_ten_per_date_exports")
        self.assertEqual(
            sources["exports"]["s1_stack"]["combined_view"], ow.S1_ACCEPTED_VIEW_REL
        )
        self.assertEqual(
            sources["exports"]["s1_stack"]["per_date_steps"], list(ow.S1_DATE_STEP_IDS)
        )
        self.assertEqual(
            sources["exports"]["s1_stack"]["legacy_reference_graph_sha256"],
            ow.LEGACY_S1_GRAPH_SHA256,
        )
        self.assertEqual(
            sorted(sources["exports"]["s1_per_date"]), sorted(ow.S1_DATE_STEP_IDS)
        )
        for index, day in enumerate(ow.S1_EXPECTED_DATES):
            step_id = ow.s1_step_id(day)
            entry = sources["exports"]["s1_per_date"][step_id]
            self.assertEqual(entry["job_id"], f"stub-job-{index + 2}")
            self.assertEqual(entry["attempt"], 1)
            self.assertEqual(entry["graph_sha256"], per_date_graph_shas[day])
            self.assertEqual(entry["accepted_dir"], f"{ow.EXPORTS_REL}/{step_id}/attempt_1")
            self.assertEqual(entry["files"][0]["acquisition_date"], day)
            self.assertEqual(entry["validation"]["path"], f"{ow.EXPORTS_REL}/{step_id}/attempt_1/validation.json")
            self.assertTrue((self.root / entry["validation"]["path"]).is_file())
        # Combined accepted view: ten byte-identical copies matching per-date digests.
        view = self.root / ow.S1_ACCEPTED_VIEW_REL
        view_files = sorted(view.glob("*.tif"))
        self.assertEqual(len(view_files), 10)
        validation_report = json.loads((self.root / ow.VALIDATION_REL).read_text(encoding="utf-8"))
        self.assertTrue(validation_report["all_valid"])
        self.assertTrue(validation_report["s1_aggregate"]["valid"])
        self.assertEqual(validation_report["s1_aggregate"]["looks"], 10)
        self.assertEqual(
            sorted(validation_report["s1_aggregate"]["dates"]), sorted(ow.S1_EXPECTED_DATES)
        )
        self.assertEqual(len(validation_report["s1_aggregate"]["per_date"]), 10)
        self.assertEqual(
            sorted(validation_report["steps"]),
            sorted(["s2_fallback"] + list(ow.S1_DATE_STEP_IDS)),
        )
        for item in validation_report["s1_aggregate"]["per_date"]:
            day = item["acquisition_date"]
            step_id = ow.s1_step_id(day)
            accepted_file = self.root / f"{ow.EXPORTS_REL}/{step_id}/attempt_1" / item["source_file"]
            view_file = view / item["view_file"]
            self.assertTrue(view_file.is_file())
            self.assertEqual(_sha256(view_file), item["sha256"])
            self.assertEqual(_sha256(view_file), _sha256(accepted_file))
            self.assertEqual(item["step_id"], step_id)
            self.assertEqual(item["graph_sha256"], per_date_graph_shas[day])
            self.assertEqual(
                item["job_id"], sources["exports"]["s1_per_date"][step_id]["job_id"]
            )
        storage = m["storage"]
        self.assertEqual(
            sorted(storage.keys()),
            sorted([
                "staged_bytes", "processed_bytes", "cell_total_bytes", "per_cell_limit_bytes",
                "aggregate_used_bytes", "aggregate_limit_bytes", "hard_filesystem_cap_enforced", "note",
            ]),
        )
        self.assertEqual(storage["staged_bytes"], 0)
        self.assertEqual(storage["cell_total_bytes"], storage["processed_bytes"])
        processed_bytes = sum(rec["size_bytes"] for rec in m["outputs"])
        self.assertEqual(storage["processed_bytes"], processed_bytes)
        self.assertEqual(storage["aggregate_used_bytes"], 480352344 + storage["processed_bytes"])
        self.assertEqual(storage["aggregate_limit_bytes"], 260_000_000_000)
        self.assertFalse(storage["hard_filesystem_cap_enforced"])
        limitations = "\n".join(m["limitations"])
        for phrase in (
            "not a validated ecosystem classification",
            "six-class legend is unchanged",
            "COPERNICUS_30",
            "not byte-identical",
            "57.97 percent cloudy",
            "report-only flag",
            "not part of Task 27",
        ):
            self.assertIn(phrase, limitations)
        self.assertIn("not part of Task 27", limitations)
        self.assertIn('"accuracy": false', json.dumps(m, sort_keys=True))

    def test_raster_semantics_match_frozen_quality_masks_and_composites(self) -> None:
        processed = self.root / ow.PROCESSED_REL
        s2_dir = self.root / self.state["steps"]["s2_fallback"]["accepted_dir"]
        import rasterio as _rio

        with _rio.open(s2_dir / S2_FILENAME) as ds:
            export = ds.read().astype(np.float64)
        with _rio.open(processed / "S2_20181027/S2_quality_20m.tif") as ds:
            quality = ds.read()
        with _rio.open(processed / "S2_20181027/S2_reflectance_20m.tif") as ds:
            refl = ds.read()
        with _rio.open(processed / "S2_20181027/S2_indices_20m.tif") as ds:
            indices = ds.read()
        with _rio.open(processed / "S2_20181027/S2_valid_fraction_20m.tif") as ds:
            frac = ds.read()
        scl = np.rint(export[6]).astype(np.uint8)
        fraction = np.clip(export[7], 0.0, 1.0).astype(np.float32)
        rejected = np.isin(scl, tuple(sorted(optical.REJECT_SCL))) | (scl == optical.SCL_NULL)
        joint = ~rejected & (fraction >= optical.MIN_VALID_FRACTION)
        self.assertTrue(np.array_equal(quality[0], scl))
        self.assertTrue(np.array_equal(quality[1], (scl == optical.DARK_SCL).astype(np.uint8)))
        self.assertTrue(np.array_equal(quality[2], joint.astype(np.uint8)))
        self.assertTrue(np.array_equal(quality[3], np.ones(SHAPE, dtype=np.uint8)))
        for index in range(6):
            self.assertTrue(np.array_equal(np.isfinite(refl[index]), joint))
            np.testing.assert_allclose(refl[index][joint], export[index][joint].astype(np.float32), rtol=0, atol=1e-6)
        for index in range(6):
            self.assertTrue(np.array_equal(frac[index], fraction))
        for index, name in enumerate(("NDWI", "MNDWI", "NDVI")):
            self.assertTrue(np.array_equal(np.isfinite(indices[index]), joint))
        b03, b08, b04, b11 = (export[i] for i in (1, 3, 2, 4))
        with np.errstate(divide="ignore", invalid="ignore"):
            expected_ndwi = ((b03 - b08) / (b03 + b08))[joint]
            expected_ndvi = ((b08 - b04) / (b08 + b04))[joint]
        np.testing.assert_allclose(indices[0][joint], expected_ndwi.astype(np.float32), atol=1e-5, rtol=0)
        np.testing.assert_allclose(indices[2][joint], expected_ndvi.astype(np.float32), atol=1e-5, rtol=0)

        with _rio.open(processed / "observation_support_20m.tif") as ds:
            support = ds.read()
        self.assertTrue(np.array_equal(support[0], joint.astype(np.uint8)))
        self.assertTrue(np.array_equal(support[1], joint.astype(np.uint8)))
        self.assertTrue((support[2] >= support[3]).all())
        self.assertGreaterEqual(int(support[2].max()), 10)
        self.assertEqual(int(support[3].max()), 8)
        self.assertTrue(np.array_equal(support[2] > 0, support[3] > 0))
        with _rio.open(processed / "S1_engineering_water_class_20m.tif") as ds:
            classes = ds.read(1)
            self.assertEqual(ds.nodata, 255)
        self.assertTrue((classes != 255).all())
        counts = self.manifest["g7_assessment"]["engineering_water_class"]["pixels_in_aoi"]
        self.assertEqual(int((classes == 1).sum()), counts["water"])
        self.assertEqual(int((classes == 2).sum()), counts["non_water"])
        self.assertEqual(int((classes == 0).sum()), counts["unsupported"])
        with _rio.open(processed / "S1_gamma0_composite_db.tif") as ds:
            radar_db = ds.read()
        valid_geom = (classes != 0)
        self.assertTrue(np.array_equal(np.isfinite(radar_db[0]), valid_geom))
        self.assertTrue(np.array_equal(np.isfinite(radar_db[1]), valid_geom))
        self.assertTrue((radar_db[:, valid_geom] < 0).all())
        with _rio.open(processed / "S1_20180706/S1_gamma0_quality.tif") as ds:
            s1_quality = ds.read()
        self.assertTrue(np.array_equal(s1_quality[0], np.ones(SHAPE, dtype=np.uint8)))
        self.assertTrue(np.array_equal(s1_quality[3], s1_quality[1] & s1_quality[2]))
        with _rio.open(processed / "S1_20180706/S1_gamma0_linear.tif") as ds:
            linear = ds.read()
            self.assertTrue(np.isnan(ds.nodata))
        self.assertTrue(np.array_equal(np.isfinite(linear[0]), s1_quality[3] > 0))
        self.assertTrue(np.array_equal(np.isfinite(linear[1]), s1_quality[3] > 0))
        with _rio.open(processed / "S1_20180706/S1_gamma0_db.tif") as ds:
            single_db = ds.read()
        np.testing.assert_allclose(
            single_db[:, s1_quality[3] > 0],
            (10.0 * np.log10(linear[:, s1_quality[3] > 0])).astype(np.float32),
            atol=1e-5, rtol=0,
        )
        # S2 feature composite (only one optical acquisition): equals masked reflectance + indices.
        with _rio.open(processed / "S2_features_composite_20m.tif") as ds:
            features_comp = ds.read()
        for index in range(6):
            np.testing.assert_allclose(
                features_comp[index][joint], refl[index][joint], atol=1e-6, rtol=0
            )
        for index in range(3):
            np.testing.assert_allclose(
                features_comp[6 + index][joint], indices[index][joint], atol=1e-6, rtol=0
            )
        self.assertTrue(np.array_equal(np.isfinite(features_comp), np.broadcast_to(joint, features_comp.shape)))

    def test_feature_compatibility_and_dry_outputs_unchanged(self) -> None:
        compat = self.result["feature_compatibility"]
        self.assertTrue(compat["passed"], compat["checks"])
        self.assertFalse(compat["build_feature_frame_executed"])
        self.assertEqual(compat["grid"]["aoi_pixels"], 251275)
        self.assertEqual(compat["grid"]["crs"], "EPSG:6933")
        # Dry mapping untouched after verification.
        self.assertIn("data/processed/PILOT-OBU-2018-DRY/S2_features_composite_20m.tif", features._FEATURE_BANDS)
        self.assertNotIn("data/processed/PILOT-OBU-2018-WET/S2_features_composite_20m.tif", features._FEATURE_BANDS)
        fresh = ow.verify_feature_compatibility(self.root, self.manifest)
        self.assertTrue(fresh["passed"], fresh["checks"])
        self.assertGreater(fresh["finite_ndwi_pixels_in_aoi"], 0)
        self.assertLess(fresh["finite_ndwi_pixels_in_aoi"], 251275)  # cloudy pixels remain NaN
        dry_after = {
            path.name: _sha256(path)
            for path in sorted((self.root / "data/processed/PILOT-OBU-2018-DRY").iterdir())
        }
        self.assertEqual(dry_after, self.dry_before)

    def test_rerun_is_idempotent_and_creates_no_new_job(self) -> None:
        calls_before = list(self.stub.calls)
        ledger_before = json.loads((self.root / ow.LEDGER_REL).read_text(encoding="utf-8"))["used_bytes"]
        hashes_before = {rec["name"]: rec["sha256"] for rec in self.manifest["outputs"]}
        result2 = ow.run_wet_openeo(
            self.root,
            approve_remote=True,
            adapter=self.stub,
            specs=self.specs,
            poll_interval=0.0,
            sleep=lambda _s: None,
        )
        self.assertTrue(result2["ok"])
        self.assertEqual(self.stub.calls, calls_before)  # no remote call at all
        self.assertEqual(self.stub.calls.count("create_job"), 11)
        manifest2 = json.loads((self.root / ow.STACK_MANIFEST_REL).read_text(encoding="utf-8"))
        self.assertEqual({rec["name"]: rec["sha256"] for rec in manifest2["outputs"]}, hashes_before)
        ledger_after = json.loads((self.root / ow.LEDGER_REL).read_text(encoding="utf-8"))["used_bytes"]
        self.assertEqual(ledger_after, ledger_before)
        state = json.loads((self.root / ow.STATE_REL).read_text(encoding="utf-8"))
        self.assertEqual(state["steps"]["s2_fallback"]["attempts"], 1)
        for day in ow.S1_EXPECTED_DATES:
            self.assertEqual(state["steps"][ow.s1_step_id(day)]["attempts"], 1)
        self.assertEqual(state["steps"]["assemble"]["attempts"], 2)


JSON_GRID = {
    "crs": "EPSG:6933",
    "resolution_m": 20,
    "width": 437,
    "height": 575,
    "transform": [20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0],
    "extent": [799360.0, 768480.0, 808100.0, 779980.0],
}


class ResumeAndGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = _make_fixture_root(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run(self, stub, **kwargs):
        params = dict(
            approve_remote=True,
            adapter=stub,
            poll_interval=0.0,
            sleep=lambda _s: None,
        )
        params.update(kwargs)
        return ow.run_wet_openeo(self.root, **params)

    def _state(self) -> dict:
        return json.loads((self.root / ow.STATE_REL).read_text(encoding="utf-8"))

    def test_pending_job_saves_state_then_resumes_without_new_job(self) -> None:
        stub = StubAdapter(self.root, pending_forever=True)
        with self.assertRaises(ow.JobPendingError) as ctx:
            self._run(stub, max_wait_seconds=0.01)
        self.assertIn("stub-job-1", str(ctx.exception))
        state = self._state()
        self.assertEqual(state["active_job"]["job_id"], "stub-job-1")
        self.assertEqual(state["active_job"]["step"], "s2_fallback")
        self.assertEqual(state["steps"]["s2_fallback"]["status"], "running")
        self.assertEqual(state["steps"]["s2_fallback"]["attempts"], 1)
        self.assertEqual(state["steps"][ow.s1_step_id(ow.S1_EXPECTED_DATES[0])]["status"], "pending")
        for day in ow.S1_EXPECTED_DATES:
            self.assertEqual(state["steps"][ow.s1_step_id(day)]["status"], "pending")
            self.assertEqual(state["steps"][ow.s1_step_id(day)]["attempts"], 0)
        self.assertFalse((self.root / ow.LOCK_REL).exists())
        self.assertFalse((self.root / ow.PROCESSED_REL).exists())
        self.assertEqual(stub.calls.count("create_job"), 1)
        self.assertEqual(stub.calls.count("start_job:stub-job-1"), 1)
        status = ow.status_wet_openeo(self.root, specs=_real_specs())
        self.assertFalse(status["completed"])
        self.assertEqual(status["active_job"]["job_id"], "stub-job-1")
        self.assertIn("resume", status["next_action"])
        self.assertEqual(len(status["steps"]), 14)

        # Resume: the active remote job is adopted by its description marker.
        stub.pending_forever = False
        result = self._run(stub)
        self.assertTrue(result["ok"], result)
        self.assertEqual(stub.calls.count("create_job"), 11)  # s2 adopted + ten per-date S1 jobs
        self.assertEqual(stub.calls.count("start_job:stub-job-1"), 1)
        self.assertEqual(stub.calls.count("download_results:stub-job-1"), 1)
        self.assertEqual(stub.max_active_jobs_seen, 1)
        state = self._state()
        self.assertIsNone(state["active_job"])
        self.assertTrue(state["steps"]["s2_fallback"]["adopted"])
        self.assertEqual(state["steps"]["s2_fallback"]["job_id"], "stub-job-1")
        self.assertEqual(state["steps"]["s2_fallback"]["attempts"], 1)
        for index, day in enumerate(ow.S1_EXPECTED_DATES):
            self.assertEqual(
                state["steps"][ow.s1_step_id(day)]["job_id"], f"stub-job-{index + 2}"
            )
        events = [e["event"] for e in state["history"] if e["step"] == "s2_fallback"]
        self.assertIn("adopted_active_remote_job", events)
        self.assertIn("job_created", events)
        self.assertEqual(events.count("job_created"), 1)
        self.assertTrue((self.root / ow.STACK_MANIFEST_REL).is_file())

    def test_created_but_not_started_job_is_started_on_resume(self) -> None:
        stub = StubAdapter(self.root, fail_next_start=1)
        with self.assertRaises(ow.RemoteBackendError):
            self._run(stub)
        state = self._state()
        self.assertEqual(state["steps"]["s2_fallback"]["status"], "created")
        self.assertEqual(state["steps"]["s2_fallback"]["job_id"], "stub-job-1")
        self.assertNotIn("start_requested_at_utc", state["steps"]["s2_fallback"])
        self.assertEqual(state["active_job"]["job_id"], "stub-job-1")
        self.assertFalse((self.root / ow.LOCK_REL).exists())
        self.assertEqual(stub.calls.count("create_job"), 1)
        # Resume against the same backend state: the created job is started, not recreated.
        result = self._run(stub, specs=_real_specs())
        self.assertTrue(result["ok"])
        self.assertEqual(stub.calls.count("create_job"), 11)  # s2 job kept + ten per-date jobs
        self.assertEqual(stub.calls.count("start_job:stub-job-1"), 2)  # one failed, one succeeded
        state = self._state()
        self.assertEqual(state["steps"]["s2_fallback"]["job_id"], "stub-job-1")
        self.assertEqual(state["steps"]["s2_fallback"]["attempts"], 1)
        self.assertIn("start_requested_at_utc", state["steps"]["s2_fallback"])

    def test_remote_active_foreign_job_blocks_creation(self) -> None:
        stub = StubAdapter(self.root)
        stub.existing_jobs = [
            {
                "id": "someone-elses-job",
                "status": "running",
                "title": "other work",
                "description": "task27:other:cell:step:0000",
            }
        ]
        with self.assertRaises(ow.ActiveJobError) as ctx:
            self._run(stub)
        self.assertIn("someone-elses-job", str(ctx.exception))
        self.assertEqual(stub.calls.count("create_job"), 0)
        self.assertEqual(stub.calls.count("start_job:someone-elses-job"), 0)
        state = self._state()
        self.assertIsNone(state["active_job"])
        self.assertFalse((self.root / ow.PROCESSED_REL).exists())

    def test_state_active_job_for_other_step_and_local_lock_block_run(self) -> None:
        state = ow.load_state(self.root)
        state["active_job"] = {
            "step": ow.s1_step_id(ow.S1_EXPECTED_DATES[4]),
            "job_id": "other-step-job",
            "status": "running",
        }
        ow.save_state(self.root, state)
        stub = StubAdapter(self.root)
        with self.assertRaises(ow.ActiveJobError):
            self._run(stub, specs=_real_specs())
        self.assertEqual(stub.calls, [])
        self.assertEqual(stub.calls.count("create_job"), 0)

        other = _make_fixture_root(Path(self.tmp.name) / "locked")
        (other / ow.LOCK_REL).parent.mkdir(parents=True, exist_ok=True)
        (other / ow.LOCK_REL).write_text('{"pid": 1}\n', encoding="utf-8")
        stub2 = StubAdapter(other)
        with self.assertRaises(ow.ActiveJobError) as ctx:
            ow.run_wet_openeo(other, approve_remote=True, adapter=stub2, specs=_real_specs())
        self.assertIn("single_job.lock", str(ctx.exception))
        self.assertEqual(stub2.calls, [])
        self.assertEqual(stub2.calls.count("create_job"), 0)

    def test_remote_job_error_is_retried_once_then_succeeds(self) -> None:
        stub = StubAdapter(self.root, fail_first_job_step="s2_fallback")
        result = self._run(stub, max_attempts=2)
        self.assertTrue(result["ok"], result)
        self.assertEqual(stub.calls.count("create_job"), 12)  # s2 error, s2 retry, ten per-date S1
        self.assertEqual(result["steps"]["s2_fallback"]["attempts"], 2)
        self.assertEqual(result["steps"]["s2_fallback"]["job_id"], "stub-job-2")
        self.assertEqual(
            result["steps"][ow.s1_step_id(ow.S1_EXPECTED_DATES[0])]["job_id"], "stub-job-3"
        )
        self.assertEqual(
            result["steps"][ow.s1_step_id(ow.S1_EXPECTED_DATES[-1])]["job_id"], "stub-job-12"
        )
        state = self._state()
        history = state["steps"]["s2_fallback"]["job_history"]
        self.assertEqual([h["status"] for h in history], ["error", "finished"])
        self.assertEqual(stub.max_active_jobs_seen, 1)
        # One attempt budget: the same failure stops with RemoteJobFailed.
        other = _make_fixture_root(Path(self.tmp.name) / "one_attempt")
        stub_one = StubAdapter(other, fail_first_job_step="s2_fallback")
        with self.assertRaises(ow.RemoteJobFailed):
            ow.run_wet_openeo(
                other,
                approve_remote=True,
                adapter=stub_one,
                specs=_real_specs(),
                max_attempts=1,
                poll_interval=0.0,
                sleep=lambda _s: None,
            )
        self.assertEqual(stub_one.calls.count("create_job"), 1)
        self.assertFalse((other / ow.PROCESSED_REL).exists())

    def test_rejected_export_retry_quarantine_and_tamper_detection(self) -> None:
        bad_transform = Affine(20.0, 0.0, 799370.0, 0.0, -20.0, 779980.0)
        stub = StubAdapter(self.root, s2_variants=[{"transform": bad_transform}, {}])
        result = self._run(stub, max_attempts=2)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["steps"]["s2_fallback"]["attempts"], 2)
        s2_state = self._state()["steps"]["s2_fallback"]
        self.assertEqual(s2_state["accepted_dir"], f"{ow.EXPORTS_REL}/s2_fallback/attempt_2")
        self.assertEqual(s2_state["rejected_dir"], f"{ow.EXPORTS_REL}/s2_fallback/attempt_1_rejected")
        rejected = self.root / s2_state["rejected_dir"]
        self.assertTrue(rejected.is_dir())
        self.assertEqual(stub.calls.count("create_job"), 12)  # 2 S2 attempts + ten S1 dates
        history = s2_state["job_history"]
        self.assertEqual([h["status"] for h in history], ["rejected", "finished"])
        self.assertIn("transform", history[0]["error"])
        log = (self.root / ow.LOGS_REL / "s2_fallback_attempt_1.log").read_text(encoding="ascii")
        self.assertIn("EXPORT REJECTED attempt 1", log)

        # Tampering with an accepted export is caught before any new remote call.
        accepted_file = self.root / s2_state["accepted_dir"] / S2_FILENAME
        original = accepted_file.read_bytes()
        accepted_file.write_bytes(original + b"tamper")
        calls_before = list(stub.calls)
        with self.assertRaises(ow.ExportValidationError) as ctx:
            self._run(stub, specs=_real_specs())
        self.assertIn("SHA-256", str(ctx.exception))
        self.assertEqual(stub.calls, calls_before)

    def test_rejected_export_with_exhausted_budget_stops_before_assembly(self) -> None:
        bad_crs = {"crs": "EPSG:4326"}
        stub = StubAdapter(self.root, s2_variants=[bad_crs])
        with self.assertRaises(ow.ExportValidationError):
            self._run(stub, max_attempts=1)
        state = self._state()
        self.assertEqual(state["steps"]["s2_fallback"]["status"], "failed")
        self.assertEqual(state["steps"]["s2_fallback"]["attempts"], 1)
        for day in ow.S1_EXPECTED_DATES:
            self.assertEqual(state["steps"][ow.s1_step_id(day)]["status"], "pending")
            self.assertEqual(state["steps"][ow.s1_step_id(day)]["attempts"], 0)
        rejected = self.root / ow.EXPORTS_REL / "s2_fallback" / "attempt_1_rejected"
        self.assertTrue(rejected.is_dir())
        self.assertFalse((self.root / ow.EXPORTS_REL / "s2_fallback" / "attempt_1").exists())
        self.assertFalse((self.root / ow.PROCESSED_REL).exists())
        self.assertFalse((self.root / ow.STACK_MANIFEST_REL).exists())
        self.assertIsNone(state["active_job"])
        self.assertEqual(stub.calls.count("create_job"), 1)
        self.assertEqual(stub.calls.count("download_results:stub-job-1"), 1)


def _install_legacy_state(root: Path) -> dict:
    """Write a Task 33-style state.json with the legacy failed s1_stack record."""
    legacy = {
        "status": "failed",
        "attempts": 4,
        "last_error": "remote job j-legacy-4 ended with status error",
        "job_history": [
            {"attempt": 1, "job_id": "j-legacy-1", "status": "rejected", "error": "grid mismatch"},
            {"attempt": 2, "job_id": "j-legacy-2", "status": "rejected", "error": "grid mismatch"},
            {"attempt": 3, "job_id": "j-legacy-3", "status": "rejected", "error": "grid mismatch"},
            {"attempt": 4, "job_id": "j-legacy-4", "status": "error", "error": "remote job ended with status error"},
        ],
        "rejected_dir": f"{ow.EXPORTS_REL}/s1_stack/attempt_3_rejected",
        "failed_at_utc": "2026-12-24T00:00:00Z",
    }
    for attempt in (1, 2, 3):
        directory = root / ow.EXPORTS_REL / "s1_stack" / f"attempt_{attempt}_rejected"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "legacy_marker.txt").write_text(
            f"legacy rejected attempt {attempt}\n", encoding="ascii"
        )
    state = {
        "schema_version": "1.0",
        "cell_id": ow.CELL_ID,
        "task": ow.TASK,
        "created_at_utc": "2026-12-20T00:00:00Z",
        "updated_at_utc": "2026-12-24T00:00:00Z",
        "steps": {
            "preflight": {"status": "complete", "attempts": 1},
            "s2_fallback": {"status": "pending", "attempts": 0},
            "s1_stack": legacy,
            "validate_exports": {"status": "pending", "attempts": 0},
            "assemble": {"status": "pending", "attempts": 0},
        },
        "active_job": None,
        "remote_operations": [],
        "remote_execution_approved": False,
        "history": [],
    }
    path = root / ow.STATE_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    return state


class Task34PerDateWorkflowTests(unittest.TestCase):
    """Task 34: ten sequential single-date S1 jobs with per-date state."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = _make_fixture_root(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run(self, stub, **kwargs):
        params = dict(
            approve_remote=True,
            adapter=stub,
            poll_interval=0.0,
            sleep=lambda _s: None,
        )
        params.update(kwargs)
        return ow.run_wet_openeo(self.root, **params)

    def _state(self) -> dict:
        return json.loads((self.root / ow.STATE_REL).read_text(encoding="utf-8"))

    def _install_accepted(self, state: dict, step_id: str, *, job_id: str) -> dict:
        directory = self.root / ow.EXPORTS_REL / step_id / "attempt_1"
        if step_id == "s2_fallback":
            write_s2_export(directory, descriptors=list(ow.S2_EXPORT_BANDS))
            validation = ow.validate_s2_export(directory)
        else:
            day = ow.S1_DAY_BY_STEP_ID[step_id]
            write_s1_export(directory, dates=[day], descriptors=["VV", "VH"])
            validation = ow.validate_s1_single_export(directory, day)
        validation["validation_file"] = "validation.json"
        (directory / "validation.json").write_text(
            json.dumps(validation, indent=2) + "\n", encoding="utf-8"
        )
        state["steps"][step_id].update(
            status="complete",
            attempts=1,
            attempt=1,
            job_id=job_id,
            accepted_dir=f"{ow.EXPORTS_REL}/{step_id}/attempt_1",
            export_dir=f"{ow.EXPORTS_REL}/{step_id}/attempt_1",
            validation=validation,
        )
        return validation

    def test_legacy_s1_stack_record_preserved_read_only_and_migrated(self) -> None:
        legacy_before = _install_legacy_state(self.root)["steps"]["s1_stack"]
        rejected_before = {
            path.relative_to(self.root).as_posix(): _sha256(path)
            for path in sorted((self.root / ow.EXPORTS_REL / "s1_stack").rglob("*"))
            if path.is_file()
        }
        self.assertEqual(len(rejected_before), 3)
        # Loading migrates schema 1.0 -> 2.0 in memory and adds the ten per-date
        # steps without touching the legacy record.
        migrated = ow.load_state(self.root)
        self.assertEqual(migrated["schema_version"], ow.STATE_SCHEMA_VERSION)
        self.assertEqual(migrated["migrated_from_schema_version"], "1.0")
        self.assertEqual(migrated["steps"]["s1_stack"], legacy_before)
        for step_id in ow.S1_DATE_STEP_IDS:
            self.assertEqual(migrated["steps"][step_id], {"status": "pending", "attempts": 0})
        summary = ow.legacy_s1_stack_summary(migrated)
        self.assertEqual(summary["status"], "failed")
        self.assertEqual(summary["attempts"], 4)
        self.assertEqual(summary["job_history_entries"], 4)
        self.assertTrue(summary["read_only"])
        self.assertEqual(ow.legacy_s1_stack_record(migrated), legacy_before)
        # save_state refuses any change to the legacy record.
        tampered = ow.load_state(self.root)
        tampered["steps"]["s1_stack"]["attempts"] = 5
        with self.assertRaisesRegex(ow.StateError, "read-only"):
            ow.save_state(self.root, tampered)
        removed = ow.load_state(self.root)
        del removed["steps"]["s1_stack"]
        with self.assertRaisesRegex(ow.StateError, "read-only"):
            ow.save_state(self.root, removed)
        # Offline preflight reports the legacy reference and state summary.
        pre = ow.run_preflight(self.root, remote=False)
        self.assertTrue(pre["all_passed"], pre["failed_gates"])
        legacy_gate = next(g for g in pre["gates"] if g["id"] == "legacy_s1_reference")
        self.assertTrue(legacy_gate["passed"])
        self.assertEqual(legacy_gate["detail"]["state_record"]["status"], "failed")
        self.assertEqual(legacy_gate["detail"]["state_record"]["attempts"], 4)
        self.assertEqual(legacy_gate["detail"]["state_record"]["job_history_entries"], 4)
        self.assertEqual(legacy_gate["detail"]["graph_sha256"], ow.LEGACY_S1_GRAPH_SHA256)
        # Full run: the legacy record, its rejected dirs and its graph are untouched.
        stub = StubAdapter(self.root)
        result = self._run(stub)
        self.assertTrue(result["ok"], result)
        state = self._state()
        self.assertEqual(state["schema_version"], ow.STATE_SCHEMA_VERSION)
        self.assertEqual(state["migrated_from_schema_version"], "1.0")
        self.assertEqual(state["steps"]["s1_stack"], legacy_before)
        self.assertEqual(
            sorted(
                path.relative_to(self.root).as_posix()
                for path in (self.root / ow.EXPORTS_REL / "s1_stack").rglob("*")
                if path.is_file() and "accepted" not in path.parts
            ),
            sorted(rejected_before),
        )
        rejected_after = {
            path.relative_to(self.root).as_posix(): _sha256(path)
            for path in sorted((self.root / ow.EXPORTS_REL / "s1_stack").rglob("*"))
            if path.is_file() and "accepted" not in path.parts
        }
        self.assertEqual(rejected_after, rejected_before)
        self.assertNotIn("s1_stack", stub.jobs.values())
        self.assertNotIn("s1_stack", [job["step"] for job in stub.jobs.values()])
        self.assertNotIn("s1_stack", stub.validated_steps)
        self.assertFalse(
            any(op.get("step") == "s1_stack" for op in state["remote_operations"])
        )
        self.assertEqual(len(stub.jobs), 11)
        self.assertEqual(result["legacy_s1_stack"]["status"], "failed")
        self.assertEqual(result["legacy_s1_stack"]["attempts"], 4)
        self.assertEqual(result["legacy_s1_stack"]["job_history_entries"], 4)
        status = ow.status_wet_openeo(self.root, specs=_real_specs())
        self.assertTrue(status["completed"])
        self.assertEqual(status["legacy_s1_stack"]["status"], "failed")
        self.assertEqual(status["legacy_s1_stack"]["attempts"], 4)
        self.assertEqual(status["legacy_s1_stack"]["job_history_entries"], 4)
        code, out, _ = _run_cli(["--status", "--root", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("legacy s1_stack record (read-only, never submitted)", out)
        self.assertIn("status=failed attempts=4 job_history=4", out)
        # The combined view is a new subdirectory; legacy rejected dirs stay intact.
        self.assertTrue((self.root / ow.S1_ACCEPTED_VIEW_REL).is_dir())
        self.assertEqual(
            sorted(p.name for p in (self.root / ow.EXPORTS_REL / "s1_stack").iterdir()),
            ["accepted", "attempt_1_rejected", "attempt_2_rejected", "attempt_3_rejected"],
        )
        manifest = json.loads((self.root / ow.STACK_MANIFEST_REL).read_text(encoding="utf-8"))
        self.assertNotIn("s1_stack", json.dumps(manifest["per_date"]["S1"]))
        self.assertNotIn(ow.LEGACY_S1_GRAPH_SHA256, [e["graph_sha256"] for e in manifest["per_date"]["S1"]])

    def test_middle_date_pending_adopts_and_resume_skips_accepted_dates(self) -> None:
        third_step = ow.s1_step_id(ow.S1_EXPECTED_DATES[2])
        stub = StubAdapter(self.root, pending_on_step=third_step)
        ticks = [0.0]

        def _clock() -> float:
            ticks[0] += 0.001
            return ticks[0]

        with self.assertRaises(ow.JobPendingError) as ctx:
            self._run(stub, max_wait_seconds=0.01, clock=_clock)
        self.assertIn("stub-job-4", str(ctx.exception))
        state = self._state()
        self.assertEqual(state["active_job"]["step"], third_step)
        self.assertEqual(state["active_job"]["job_id"], "stub-job-4")
        for index, day in enumerate(ow.S1_EXPECTED_DATES[:2]):
            st = state["steps"][ow.s1_step_id(day)]
            self.assertEqual(st["status"], "complete")
            self.assertEqual(st["job_id"], f"stub-job-{index + 2}")
        self.assertEqual(state["steps"][third_step]["status"], "running")
        self.assertEqual(state["steps"][third_step]["attempts"], 1)
        for day in ow.S1_EXPECTED_DATES[3:]:
            st = state["steps"][ow.s1_step_id(day)]
            self.assertEqual(st["status"], "pending")
            self.assertEqual(st["attempts"], 0)
        self.assertEqual(state["steps"]["validate_exports"]["status"], "pending")
        self.assertEqual(state["steps"]["assemble"]["status"], "pending")
        self.assertEqual(stub.calls.count("create_job"), 4)
        self.assertEqual(stub.max_active_jobs_seen, 1)
        self.assertFalse((self.root / ow.PROCESSED_REL).exists())
        self.assertFalse((self.root / ow.STACK_MANIFEST_REL).exists())
        self.assertFalse((self.root / ow.S1_ACCEPTED_VIEW_REL).exists())
        self.assertFalse((self.root / ow.VALIDATION_REL).exists())
        status = ow.status_wet_openeo(self.root, specs=_real_specs())
        self.assertFalse(status["completed"])
        self.assertIn("stub-job-4", status["next_action"])
        self.assertIn(third_step, status["next_action"])
        # Resume: adopt the running third-date job; accepted dates are skipped.
        stub.pending_on_step = None
        result = self._run(stub)
        self.assertTrue(result["ok"], result)
        self.assertEqual(stub.calls.count("create_job"), 11)
        self.assertEqual(stub.calls.count("start_job:stub-job-4"), 1)
        self.assertEqual(stub.calls.count("download_results:stub-job-4"), 1)
        self.assertEqual(stub.max_active_jobs_seen, 1)
        self.assertEqual(len(stub.jobs), 11)
        state = self._state()
        self.assertIsNone(state["active_job"])
        self.assertTrue(state["steps"][third_step]["adopted"])
        for index, day in enumerate(ow.S1_EXPECTED_DATES):
            step_id = ow.s1_step_id(day)
            st = state["steps"][step_id]
            self.assertEqual(st["status"], "complete")
            self.assertEqual(st["job_id"], f"stub-job-{index + 2}")
            self.assertEqual(st["attempts"], 1)
            self.assertEqual([h["status"] for h in st["job_history"]], ["finished"])
            self.assertEqual(sum(1 for j in stub.jobs.values() if j["step"] == step_id), 1)
        events = [e["event"] for e in state["history"] if e["step"] == third_step]
        self.assertIn("adopted_active_remote_job", events)
        self.assertEqual(events.count("job_created"), 1)
        self.assertTrue((self.root / ow.STACK_MANIFEST_REL).is_file())

    def test_immediate_export_validation_after_each_job(self) -> None:
        stub = StubAdapter(self.root)
        calls: list[tuple[str, int, str, dict]] = []
        original = ow.validate_export_dir

        def wrapped(step_id, export_dir):
            disk = json.loads((self.root / ow.STATE_REL).read_text(encoding="utf-8"))
            calls.append((step_id, len(stub.calls), Path(export_dir).name, disk))
            return original(step_id, export_dir)

        with mock.patch.object(ow, "validate_export_dir", side_effect=wrapped):
            result = self._run(stub)
        self.assertTrue(result["ok"], result)
        self.assertEqual(len(calls), 22)  # 11 immediate + 11 re-validated in validate_exports
        immediate = calls[:11]
        self.assertEqual([c[0] for c in immediate], list(ow.REMOTE_STEP_IDS))
        for index, (step_id, call_count, dirname, disk) in enumerate(immediate):
            job_id = f"stub-job-{index + 1}"
            self.assertEqual(stub.calls[call_count - 1], f"download_results:{job_id}")
            self.assertEqual(dirname, "attempt_1")
            # Validation happens right after the download, before the next job exists.
            self.assertEqual(disk["steps"][step_id]["status"], "finished")
            if index > 0:
                self.assertEqual(
                    disk["steps"][ow.REMOTE_STEP_IDS[index - 1]]["status"], "complete"
                )
            if index + 1 < len(ow.REMOTE_STEP_IDS):
                self.assertEqual(
                    disk["steps"][ow.REMOTE_STEP_IDS[index + 1]]["status"], "pending"
                )
                self.assertGreater(stub.calls.index("create_job", call_count), call_count)
        self.assertEqual([c[0] for c in calls[11:]], list(ow.REMOTE_STEP_IDS))
        last_download = max(
            i for i, c in enumerate(stub.calls) if c.startswith("download_results:")
        )
        self.assertGreater(calls[11][1], last_download)

    def test_per_date_retry_quarantine_independent_budgets_and_tamper(self) -> None:
        dates = ow.S1_EXPECTED_DATES
        retry_day = dates[2]
        retry_step = ow.s1_step_id(retry_day)
        stub = StubAdapter(
            self.root,
            s1_variants_by_step={retry_step: [{"crs": "EPSG:4326"}, {}]},
        )
        result = self._run(stub, max_attempts=2)
        self.assertTrue(result["ok"], result)
        self.assertEqual(stub.calls.count("create_job"), 12)
        self.assertEqual(stub.max_active_jobs_seen, 1)
        state = self._state()
        for day in dates:
            step_id = ow.s1_step_id(day)
            st = state["steps"][step_id]
            self.assertEqual(st["status"], "complete")
            if step_id == retry_step:
                self.assertEqual(st["attempts"], 2)
                self.assertEqual(st["attempt"], 2)
                self.assertEqual(st["accepted_dir"], f"{ow.EXPORTS_REL}/{step_id}/attempt_2")
                self.assertEqual(
                    st["rejected_dir"], f"{ow.EXPORTS_REL}/{step_id}/attempt_1_rejected"
                )
                self.assertEqual([h["status"] for h in st["job_history"]], ["rejected", "finished"])
                self.assertIn("crs", st["job_history"][0]["error"].lower())
                rejected = self.root / st["rejected_dir"]
                accepted = self.root / st["accepted_dir"]
                self.assertTrue(rejected.is_dir())
                self.assertFalse((self.root / ow.EXPORTS_REL / step_id / "attempt_1").exists())
                self.assertTrue((accepted / "validation.json").is_file())
                self.assertTrue(any(rejected.glob("*.tif")))
                self.assertTrue((rejected / "job-results.json").is_file())
                self.assertIn(
                    "EXPORT REJECTED attempt 1",
                    (self.root / ow.LOGS_REL / f"{step_id}_attempt_1.log").read_text(encoding="ascii"),
                )
            else:
                self.assertEqual(st["attempts"], 1)
                self.assertEqual(st["accepted_dir"], f"{ow.EXPORTS_REL}/{step_id}/attempt_1")
                self.assertNotIn("rejected_dir", st)
                self.assertEqual([h["status"] for h in st["job_history"]], ["finished"])
        self.assertEqual(len({state["steps"][ow.s1_step_id(d)]["job_id"] for d in dates}), 10)
        # Only the retried date consumed a second attempt; all budgets are per date.
        self.assertEqual(sum(state["steps"][ow.s1_step_id(d)]["attempts"] for d in dates), 11)
        # Tampering with one accepted per-date export is caught before any remote call.
        accepted_file = (
            self.root
            / state["steps"][retry_step]["accepted_dir"]
            / state["steps"][retry_step]["validation"]["files"][0]["name"]
        )
        accepted_file.write_bytes(accepted_file.read_bytes() + b"tamper")
        calls_before = list(stub.calls)
        with self.assertRaises(ow.ExportValidationError) as ctx:
            self._run(stub, specs=_real_specs())
        self.assertIn("SHA-256", str(ctx.exception))
        self.assertEqual(stub.calls, calls_before)

    def test_exhausted_date_stops_workflow_before_later_dates_and_assembly(self) -> None:
        dates = ow.S1_EXPECTED_DATES
        bad_day = dates[3]
        bad_step = ow.s1_step_id(bad_day)
        stub = StubAdapter(
            self.root,
            s1_variants_by_step={bad_step: [{"crs": "EPSG:4326"}]},
        )
        with self.assertRaises(ow.ExportValidationError) as ctx:
            self._run(stub, max_attempts=2)
        self.assertIn(bad_step, str(ctx.exception))
        self.assertIn("after 2 attempt(s)", str(ctx.exception))
        state = self._state()
        self.assertEqual(state["steps"]["s2_fallback"]["status"], "complete")
        for day in dates[:3]:
            self.assertEqual(state["steps"][ow.s1_step_id(day)]["status"], "complete")
        self.assertEqual(state["steps"][bad_step]["status"], "failed")
        self.assertEqual(state["steps"][bad_step]["attempts"], 2)
        self.assertEqual(
            [h["status"] for h in state["steps"][bad_step]["job_history"]],
            ["rejected", "rejected"],
        )
        self.assertIn("CRS 'EPSG:4326'", state["steps"][bad_step]["last_error"])
        for day in dates[4:]:
            st = state["steps"][ow.s1_step_id(day)]
            self.assertEqual(st["status"], "pending")
            self.assertEqual(st["attempts"], 0)
        self.assertEqual(state["steps"]["validate_exports"]["status"], "pending")
        self.assertEqual(state["steps"]["assemble"]["status"], "pending")
        self.assertIsNone(state["active_job"])
        self.assertFalse((self.root / ow.LOCK_REL).exists())
        # Exactly S2 + three accepted dates + two rejected attempts of the exhausted date.
        self.assertEqual(stub.calls.count("create_job"), 6)
        self.assertEqual(
            [job["step"] for job in stub.jobs.values()],
            ["s2_fallback"] + [ow.s1_step_id(d) for d in dates[:3]] + [bad_step, bad_step],
        )
        for day in dates[4:]:
            self.assertEqual(
                sum(1 for j in stub.jobs.values() if j["step"] == ow.s1_step_id(day)), 0
            )
        for attempt in (1, 2):
            rejected = self.root / ow.EXPORTS_REL / bad_step / f"attempt_{attempt}_rejected"
            self.assertTrue(rejected.is_dir())
            self.assertFalse(
                (self.root / ow.EXPORTS_REL / bad_step / f"attempt_{attempt}").exists()
            )
        self.assertFalse((self.root / ow.PROCESSED_REL).exists())
        self.assertFalse((self.root / ow.STACK_MANIFEST_REL).exists())
        self.assertFalse((self.root / ow.VALIDATION_REL).exists())
        self.assertFalse((self.root / ow.S1_ACCEPTED_VIEW_REL).exists())
        self.assertFalse((self.root / ow.EXPORTS_REL / "s1_stack").exists())
        # Raising the budget lets the exhausted date retry independently; later dates
        # and assembly then proceed.
        stub.s1_variants_by_step[bad_step] = [{}]
        result = self._run(stub, max_attempts=3)
        self.assertTrue(result["ok"], result)
        state = self._state()
        self.assertEqual(state["steps"][bad_step]["attempts"], 3)
        self.assertEqual(state["steps"][bad_step]["job_id"], "stub-job-7")
        self.assertEqual(stub.calls.count("create_job"), 13)  # 6 + retry + 6 later dates
        self.assertEqual(stub.max_active_jobs_seen, 1)
        self.assertTrue((self.root / ow.STACK_MANIFEST_REL).is_file())

    def test_accepted_s2_export_is_reused_without_new_submission(self) -> None:
        dates = ow.S1_EXPECTED_DATES
        first_step = ow.s1_step_id(dates[0])
        stub = StubAdapter(
            self.root,
            s1_variants_by_step={first_step: [{"crs": "EPSG:4326"}]},
        )
        with self.assertRaises(ow.ExportValidationError):
            self._run(stub, max_attempts=1)
        state1 = self._state()
        s2 = state1["steps"]["s2_fallback"]
        self.assertEqual(s2["status"], "complete")
        self.assertEqual(s2["job_id"], "stub-job-1")
        self.assertEqual(s2["attempts"], 1)
        s2_file = self.root / s2["accepted_dir"] / s2["validation"]["files"][0]["name"]
        s2_sha = _sha256(s2_file)
        s2_val_sha = _sha256(self.root / s2["accepted_dir"] / "validation.json")
        self.assertEqual(state1["steps"][first_step]["status"], "failed")
        self.assertEqual(state1["steps"][first_step]["attempts"], 1)
        for day in dates[1:]:
            self.assertEqual(state1["steps"][ow.s1_step_id(day)]["status"], "pending")
        self.assertEqual(stub.calls.count("create_job"), 2)
        self.assertEqual(stub.validated_steps, ["s2_fallback", first_step])
        calls_before = list(stub.calls)
        # Resume with a larger per-date budget: accepted S2 is reused, never resubmitted.
        stub.s1_variants_by_step[first_step] = [{}]
        result = self._run(stub, max_attempts=2)
        self.assertTrue(result["ok"], result)
        new_calls = stub.calls[len(calls_before):]
        state2 = self._state()
        self.assertEqual(state2["steps"]["s2_fallback"]["job_id"], "stub-job-1")
        self.assertEqual(state2["steps"]["s2_fallback"]["attempts"], 1)
        self.assertEqual(state2["steps"]["s2_fallback"]["accepted_dir"], s2["accepted_dir"])
        self.assertEqual([h["status"] for h in state2["steps"]["s2_fallback"]["job_history"]], ["finished"])
        self.assertEqual(_sha256(s2_file), s2_sha)
        self.assertEqual(_sha256(self.root / s2["accepted_dir"] / "validation.json"), s2_val_sha)
        # No S2 graph validation, job creation, start or download happened on resume.
        self.assertEqual(stub.validated_steps.count("s2_fallback"), 1)
        self.assertEqual(new_calls.count("validate_graph"), 10)
        self.assertEqual(new_calls.count("create_job"), 10)
        self.assertEqual(sum(1 for j in stub.jobs.values() if j["step"] == "s2_fallback"), 1)
        self.assertEqual(sum(1 for c in new_calls if c == "start_job:stub-job-1"), 0)
        self.assertEqual(sum(1 for c in new_calls if c == "download_results:stub-job-1"), 0)
        self.assertEqual(result["steps"]["s2_fallback"]["job_id"], "stub-job-1")
        self.assertEqual(state2["steps"][first_step]["attempts"], 2)
        self.assertEqual(state2["steps"][first_step]["job_id"], "stub-job-3")
        for day in dates[1:]:
            st = state2["steps"][ow.s1_step_id(day)]
            self.assertEqual(st["status"], "complete")
            self.assertEqual(st["attempts"], 1)
        self.assertEqual(
            len({state2["steps"][ow.s1_step_id(d)]["job_id"] for d in dates}), 10
        )
        self.assertEqual(stub.calls.count("create_job"), 12)
        self.assertEqual(stub.max_active_jobs_seen, 1)

    def test_created_but_not_started_date_job_recovers_on_resume(self) -> None:
        dates = ow.S1_EXPECTED_DATES
        first_step = ow.s1_step_id(dates[0])
        stub = StubAdapter(
            self.root,
            s1_variants_by_step={first_step: [{"crs": "EPSG:4326"}]},
        )
        with self.assertRaises(ow.ExportValidationError):
            self._run(stub, max_attempts=1)
        # S2 accepted; first date failed. Resume with a start failure on the retried date.
        stub.s1_variants_by_step[first_step] = [{}]
        stub.fail_next_start = 1
        with self.assertRaises(ow.RemoteBackendError):
            self._run(stub, max_attempts=2)
        state = self._state()
        st = state["steps"][first_step]
        self.assertEqual(st["status"], "created")
        self.assertEqual(st["job_id"], "stub-job-3")
        self.assertNotIn("start_requested_at_utc", st)
        self.assertEqual(state["active_job"]["step"], first_step)
        self.assertEqual(state["active_job"]["job_id"], "stub-job-3")
        self.assertEqual(stub.calls.count("create_job"), 3)
        self.assertFalse((self.root / ow.LOCK_REL).exists())
        self.assertEqual(state["steps"]["s2_fallback"]["job_id"], "stub-job-1")
        result = self._run(stub, max_attempts=2)
        self.assertTrue(result["ok"], result)
        state = self._state()
        self.assertEqual(state["steps"][first_step]["job_id"], "stub-job-3")
        self.assertEqual(state["steps"][first_step]["attempts"], 2)
        self.assertEqual(state["steps"][first_step]["status"], "complete")
        self.assertIn("start_requested_at_utc", state["steps"][first_step])
        self.assertEqual(stub.calls.count("start_job:stub-job-3"), 2)  # one failed, one succeeded
        self.assertEqual(stub.calls.count("create_job"), 12)  # S2 + date0 twice + nine dates
        self.assertEqual(
            sum(1 for j in stub.jobs.values() if j["step"] == first_step), 2
        )
        self.assertEqual(stub.max_active_jobs_seen, 1)
        self.assertEqual(state["steps"]["s2_fallback"]["job_id"], "stub-job-1")
        self.assertTrue((self.root / ow.STACK_MANIFEST_REL).is_file())

    def test_foreign_active_job_between_dates_blocks_next_creation_then_resume(self) -> None:
        dates = ow.S1_EXPECTED_DATES
        third_step = ow.s1_step_id(dates[2])
        fourth_step = ow.s1_step_id(dates[3])
        stub = StubAdapter(self.root)
        original_download = stub.download_results
        injected = {"done": False}

        def download_with_foreign_job(job_id, target_dir):
            out = original_download(job_id, target_dir)
            if stub.jobs[job_id]["step"] == third_step and not injected["done"]:
                injected["done"] = True
                stub.existing_jobs = [
                    {
                        "id": "foreign-mid-run",
                        "status": "running",
                        "title": "someone else's job",
                        "description": "task27:other:cell:step:0000",
                    }
                ]
            return out

        stub.download_results = download_with_foreign_job  # type: ignore[method-assign]
        with self.assertRaises(ow.ActiveJobError) as ctx:
            self._run(stub)
        self.assertIn("foreign-mid-run", str(ctx.exception))
        # S2 + the first three dates only; the fourth date never created a job.
        self.assertEqual(stub.calls.count("create_job"), 4)
        self.assertEqual(
            [job["step"] for job in stub.jobs.values()],
            ["s2_fallback"] + [ow.s1_step_id(d) for d in dates[:3]],
        )
        state = self._state()
        for day in dates[:3]:
            self.assertEqual(state["steps"][ow.s1_step_id(day)]["status"], "complete")
        self.assertEqual(state["steps"][fourth_step]["status"], "pending")
        self.assertEqual(state["steps"][fourth_step]["attempts"], 0)
        self.assertIsNone(state["active_job"])
        self.assertFalse((self.root / ow.LOCK_REL).exists())
        self.assertFalse((self.root / ow.STACK_MANIFEST_REL).exists())
        self.assertEqual(stub.max_active_jobs_seen, 1)
        # Once the foreign job is gone, resume without duplicating the accepted dates.
        stub.download_results = original_download  # type: ignore[method-assign]
        stub.existing_jobs = []
        result = self._run(stub)
        self.assertTrue(result["ok"], result)
        self.assertEqual(stub.calls.count("create_job"), 11)
        self.assertEqual(stub.max_active_jobs_seen, 1)
        state = self._state()
        for index, day in enumerate(dates):
            st = state["steps"][ow.s1_step_id(day)]
            self.assertEqual(st["status"], "complete")
            self.assertEqual(st["attempts"], 1)
            self.assertEqual(st["job_id"], f"stub-job-{index + 2}")
            self.assertEqual(sum(1 for j in stub.jobs.values() if j["step"] == ow.s1_step_id(day)), 1)
        self.assertTrue((self.root / ow.STACK_MANIFEST_REL).is_file())

    def test_aggregate_gate_requires_exact_ten_dates_and_combined_view_hashes(self) -> None:
        state = ow.load_state(self.root)
        self._install_accepted(state, "s2_fallback", job_id="job-s2")
        for day in ow.S1_EXPECTED_DATES[:9]:
            self._install_accepted(state, ow.s1_step_id(day), job_id=f"job-{day}")
        ow.save_state(self.root, state)
        missing_step = ow.s1_step_id(ow.S1_EXPECTED_DATES[-1])
        # Missing tenth date: aggregate validation and assembly both refuse.
        with self.assertRaises(ow.ExportValidationError) as ctx:
            ow.validate_exports_step(self.root, state)
        self.assertIn(missing_step, str(ctx.exception))
        with self.assertRaisesRegex(ow.ExportValidationError, "Assembly refused"):
            ow.assemble_wet_stack(self.root, state)
        self.assertFalse((self.root / ow.PROCESSED_REL).exists())
        self.assertFalse((self.root / ow.STACK_MANIFEST_REL).exists())
        self.assertFalse((self.root / ow.S1_ACCEPTED_VIEW_REL).exists())
        self.assertFalse((self.root / ow.VALIDATION_REL).exists())
        # Complete the tenth date: the aggregate gate passes and the combined view
        # holds byte-identical copies of the ten accepted per-date exports.
        last_day = ow.S1_EXPECTED_DATES[-1]
        self._install_accepted(state, missing_step, job_id=f"job-{last_day}")
        ow.save_state(self.root, state)
        report = ow.validate_exports_step(self.root, state)
        self.assertTrue(report["all_valid"])
        self.assertEqual(report["s1_aggregate"]["looks"], 10)
        self.assertEqual(
            sorted(report["s1_aggregate"]["dates"]), sorted(ow.S1_EXPECTED_DATES)
        )
        self.assertTrue(report["checks"]["s1_aggregate_ten_dates_exact"])
        self.assertTrue(report["checks"]["ten_single_date_s1_exports_valid"])
        view = self.root / ow.S1_ACCEPTED_VIEW_REL
        self.assertEqual(len(list(view.glob("*.tif"))), 10)
        for item in report["s1_aggregate"]["per_date"]:
            day = item["acquisition_date"]
            step_id = ow.s1_step_id(day)
            source = (
                self.root
                / f"{ow.EXPORTS_REL}/{step_id}/attempt_1"
                / item["source_file"]
            )
            destination = view / item["view_file"]
            self.assertEqual(_sha256(destination), _sha256(source))
            self.assertEqual(item["sha256"], _sha256(source))
            self.assertEqual(
                item["graph_sha256"], ow.canonical_graph_sha256(ow.build_s1_date_graph(day))
            )
            self.assertEqual(item["job_id"], f"job-{day}")
        # Duplicate/substituted date: point one date's state at another date's export.
        first_step = ow.s1_step_id(ow.S1_EXPECTED_DATES[0])
        second_step = ow.s1_step_id(ow.S1_EXPECTED_DATES[1])
        dup_state = json.loads(json.dumps(state))
        dup_state["steps"][second_step]["accepted_dir"] = dup_state["steps"][first_step]["accepted_dir"]
        dup_state["steps"][second_step]["validation"] = dup_state["steps"][first_step]["validation"]
        with self.assertRaises(ow.ExportValidationError):
            ow.validate_exports_step(self.root, dup_state)
        # Unexpected extra file in a per-date directory is rejected by the hash set check.
        extra_dir = self.root / ow.EXPORTS_REL / second_step / "attempt_2"
        write_s1_export(extra_dir, dates=[ow.S1_EXPECTED_DATES[1]])
        shutil.copy2(
            next(extra_dir.glob("*.tif")), extra_dir / "openEO_S1_2018-10-25.tif"
        )
        extra_state = json.loads(json.dumps(state))
        extra_state["steps"][second_step]["accepted_dir"] = f"{ow.EXPORTS_REL}/{second_step}/attempt_2"
        with self.assertRaises(ow.ExportValidationError):
            ow.validate_exports_step(self.root, extra_state)
        # A tampered accepted per-date file is rejected by the SHA-256 re-check.
        target = (
            self.root
            / state["steps"][first_step]["accepted_dir"]
            / state["steps"][first_step]["validation"]["files"][0]["name"]
        )
        target.write_bytes(target.read_bytes() + b"tamper")
        with self.assertRaisesRegex(ow.ExportValidationError, "SHA-256"):
            ow.validate_exports_step(self.root, state)


class RedactionAndCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = _make_fixture_root(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_sanitize_text_and_adapter_error_redaction(self) -> None:
        secrets = ow._collect_secret_values(self.root)
        self.assertIn("stub-refresh-token-value", secrets)
        self.assertIn("stub-user@example.invalid", secrets)
        redactor = ow.auth.Redactor(secrets)
        raw = (
            "auth failed for stub-user@example.invalid with stub-refresh-token-value "
            "Authorization: Bearer abc.def.ghi https://x.invalid/?access_token=leakme&sig=zzz"
        )
        cleaned = ow.sanitize_text(raw, redactor)
        for forbidden in (
            "stub-refresh-token-value",
            "stub-user@example.invalid",
            "leakme",
            "zzz",
            "abc.def.ghi",
        ):
            self.assertNotIn(forbidden, cleaned)
        self.assertIn("[REDACTED]", cleaned)
        jwt_head = "eyJ" + "hbGciOiJIUzI1NiJ9"
        jwt_text = f"token {jwt_head}.{jwt_head}.abcdefghijklmnop"
        self.assertNotIn(jwt_head, ow.sanitize_text(jwt_text))
        adapter = ow.OpenEOClientAdapter(self.root)
        message = adapter._error(
            "GET /me", RuntimeError("boom stub-refresh-token-value user@example.org ?token=abc123")
        )
        for forbidden in ("stub-refresh-token-value", "user@example.org", "abc123"):
            self.assertNotIn(forbidden, message)
        # No openeo import is triggered by constructing the adapter.
        self.assertIsNone(adapter._conn)

    def test_cli_plan_status_preflight_and_outputs(self) -> None:
        plan_out = self.root / "plan.json"
        code, out, err = _run_cli(
            ["--plan", "--root", str(self.root), "--plan-out", str(plan_out)]
        )
        self.assertEqual(code, 0, out + err)
        out.encode("ascii")
        self.assertIn("s2_fallback", out)
        self.assertIn("s1_20180706", out)
        self.assertIn("s1_20181022", out)
        self.assertIn("legacy reference (not submitted): s1_stack", out)
        self.assertEqual(err, "")
        plan = json.loads(plan_out.read_text(encoding="utf-8"))
        self.assertEqual(plan["step_count"], 14)
        self.assertEqual(len(plan["remote_step_ids"]), 11)
        self.assertEqual(plan["expected_stack_outputs"]["raster_count"], 38)
        self.assertFalse((self.root / ow.STATE_REL).exists())

        code, out_json, _ = _run_cli(["--plan", "--root", str(self.root), "--json"])
        self.assertEqual(code, 0)
        parsed = json.loads(out_json)
        self.assertEqual(parsed["cell_id"], ow.CELL_ID)
        self.assertEqual(parsed["products"]["count"], 11)
        self.assertEqual([s["status"] for s in parsed["steps"]], ["pending"] * 14)

        code, out, _ = _run_cli(["--status", "--root", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("preflight: pending", out)

        pre_out = self.root / "pre.json"
        code, out, _ = _run_cli(
            ["--preflight", "--root", str(self.root), "--preflight-out", str(pre_out)]
        )
        self.assertEqual(code, 0, out)
        out.encode("ascii")
        self.assertIn("all_passed=True", out)
        pre = json.loads(pre_out.read_text(encoding="utf-8"))
        self.assertEqual(pre["gates_total"], 10)
        self.assertTrue(pre["all_passed"])
        self.assertFalse((self.root / ow.STATE_REL).exists())

        code, out_json, _ = _run_cli(["--preflight", "--root", str(self.root), "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out_json)["gates_total"], 10)

        report = ow.status_wet_openeo(self.root, specs=_real_specs())
        self.assertEqual(report["state_file"], ow.STATE_REL)
        self.assertFalse(report["completed"])
        self.assertEqual(
            [s["id"] for s in report["steps"]],
            ["preflight", "s2_fallback"]
            + [ow.s1_step_id(day) for day in ow.S1_EXPECTED_DATES]
            + ["validate_exports", "assemble"],
        )

    def test_cli_plan_auto_detects_register_mismatch(self) -> None:
        # A root with no candidate index cannot verify the pinned products.
        empty = Path(self.tmp.name) / "empty_root"
        (empty / "docs" / "datasets").mkdir(parents=True)
        code, out, _ = _run_cli(["--plan", "--root", str(empty)])
        self.assertEqual(code, 1)
        self.assertIn("ProductMismatchError", out)
        code, out_json, _ = _run_cli(["--plan", "--root", str(empty), "--json"])
        self.assertEqual(code, 1)
        payload = json.loads(out_json)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"], "ProductMismatchError")


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = ow.main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


if __name__ == "__main__":
    unittest.main()
