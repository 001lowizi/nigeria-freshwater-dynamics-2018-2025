"""Offline tests for the Task 26 wet-season processing workflow.

No socket is opened, no imagery is read and ``sarsen`` is never imported: the
register/plan tests read the frozen Task 19 shortlist through
``manual_ingest.required_products`` and the full run is exercised against
injected stub callables in a temporary root.  The tests prove that

* the plan follows the Task 25 register exactly (11 products, S2 fallback +
  anchor S1 primary pair, 9 further S1 looks, 24 steps) and mirrors the dry
  processing methodology without changing recipes or grid;
* ``--run`` refuses before writing anything while fewer than all products are
  verified locally, and the current repository state yields 0/11 verified;
* the full stub run orders the steps correctly, carries the combined primary
  manifest and the verified dry DEM (copied, never re-acquired) into RTC, and
  stops at ``process_stack`` without any classification step;
* completed steps are skipped on resume;
* a missing dry DEM stops RTC with a clear error before ``process_rtc`` runs.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

from pilot.acquisition import manual_ingest
from pilot.acquisition.workload import AOI_BOUNDS
from pilot.processing import wet_workflow as ww

REPO_ROOT = Path(__file__).resolve().parents[1]

EXPECTED_S1 = [
    "S1_20180706",
    "S1_20180718",
    "S1_20180730",
    "S1_20180811",
    "S1_20180823",
    "S1_20180904",
    "S1_20180916",
    "S1_20180928",
    "S1_20181010",
    "S1_20181022",
]
EXPECTED_LABELS = EXPECTED_S1 + ["S2_20181027"]
OTHER_S1 = [label for label in EXPECTED_S1 if label != "S1_20180904"]


def _expected_step_ids() -> list[str]:
    ids = ["verify", "stage", "primary_manifest", "process_cell", "rtc_S1_20180904"]
    for label in OTHER_S1:
        ids.extend([f"sigma0_{label}", f"rtc_{label}"])
    ids.append("stack")
    return ids


def _real_specs() -> list[dict]:
    return manual_ingest.required_products(
        ww.CELL_ID, REPO_ROOT / ww.DEFAULT_INDEX_REL
    )


class ImportHygieneTests(unittest.TestCase):
    def test_import_does_not_load_sarsen_or_optional_engines(self) -> None:
        self.assertNotIn("sarsen", sys.modules)
        self.assertNotIn("xarray_sentinel", sys.modules)


class RegisterPlanTests(unittest.TestCase):
    """The plan must follow the frozen Task 25 register and dry methodology."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.specs = _real_specs()
        cls.plan = ww.plan_wet_processing(REPO_ROOT, specs=cls.specs)
        cls.steps = {step["id"]: step for step in cls.plan["steps"]}
        cls.wet_data_present = any(
            (REPO_ROOT / rel).exists()
            for rel in (
                ww.DOWNLOADS_REL,
                ww.VERIFICATION_REPORT_REL,
                ww.INTERIM_REL,
                ww.PROCESSED_REL,
                f"{ww.RTCW_REL}/S1_20180904",
            )
        )

    def test_register_products_and_totals(self) -> None:
        plan = self.plan
        self.assertEqual(plan["cell_id"], "PILOT-OBU-2018-WET")
        self.assertEqual(plan["aoi"], "OBU")
        self.assertEqual(plan["window"]["start_inclusive"], "2018-07-01")
        self.assertEqual(plan["window"]["end_inclusive"], "2018-10-31")
        self.assertEqual(plan["primary_optical"], "S2_20181027")
        self.assertEqual(plan["anchor_s1"], "S1_20180904")
        self.assertEqual(plan["s1_looks_chronological"], EXPECTED_S1)
        labels = [p["label"] for p in plan["products"]]
        self.assertEqual(labels, EXPECTED_LABELS)
        self.assertEqual([p["item_id"] for p in plan["products"]], [s["item_id"] for s in self.specs])
        self.assertEqual(plan["totals"]["products"], 11)
        self.assertEqual(plan["totals"]["expected_total_bytes"], 13_058_298_120)
        s1 = [p for p in plan["products"] if p["sensor"] == "S1"]
        self.assertEqual(len(s1), 10)
        self.assertEqual([p["label"] for p in s1 if p["is_anchor"]], ["S1_20180904"])
        self.assertEqual([p["label"] for p in plan["products"] if p["sensor"] == "S2"], ["S2_20181027"])
        self.assertEqual(
            sum(p["expected_total_bytes"] for p in plan["products"]),
            plan["totals"]["expected_total_bytes"],
        )
        if not self.wet_data_present:
            self.assertEqual(plan["totals"]["verified"], 0)
            self.assertEqual(plan["totals"]["staged"], 0)
            self.assertEqual(plan["workflow_status"], "waiting_for_manual_download")
            self.assertTrue(all(p["verdict"] == "not_downloaded" for p in plan["products"]))

    def test_step_sequence_matches_approved_chain(self) -> None:
        steps = self.plan["steps"]
        self.assertEqual([s["id"] for s in steps], _expected_step_ids())
        self.assertEqual([s["order"] for s in steps], list(range(1, 25)))
        self.assertEqual(self.plan["step_count"], 24)
        # Every step declares the files whose presence marks it complete.
        for step in steps:
            self.assertTrue(step["outputs"], step["id"])
            self.assertIn(step["status"], ("pending", "complete"))
            self.assertIsInstance(step["ready"], bool)
        if not self.wet_data_present:
            self.assertEqual(self.plan["steps_complete"], 0)
            self.assertTrue(self.steps["verify"]["ready"])
            self.assertEqual(self.steps["verify"]["blocked_by"], [])
            for step in steps[1:]:
                self.assertFalse(step["ready"], step["id"])
                self.assertTrue(step["blocked_by"], step["id"])

    def test_dependencies_follow_the_processing_chain(self) -> None:
        steps = self.steps
        self.assertEqual(steps["verify"]["depends_on"], [])
        self.assertEqual(steps["stage"]["depends_on"], ["verify"])
        self.assertEqual(steps["primary_manifest"]["depends_on"], ["stage"])
        self.assertEqual(steps["process_cell"]["depends_on"], ["primary_manifest"])
        self.assertEqual(steps["rtc_S1_20180904"]["depends_on"], ["process_cell"])
        for label in OTHER_S1:
            self.assertEqual(steps[f"sigma0_{label}"]["depends_on"], ["stage"])
            self.assertEqual(steps[f"rtc_{label}"]["depends_on"], [f"sigma0_{label}"])
        self.assertEqual(
            steps["stack"]["depends_on"],
            ["primary_manifest", "rtc_S1_20180904"] + [f"rtc_{label}" for label in OTHER_S1],
        )

    def test_processing_steps_reuse_frozen_chain_and_dry_dem(self) -> None:
        steps = self.steps
        self.assertEqual(steps["stage"]["outputs"], [ww.staged_manifest_rel(l) for l in EXPECTED_LABELS])
        self.assertEqual(
            steps["primary_manifest"]["inputs"],
            [ww.staged_manifest_rel("S2_20181027"), ww.staged_manifest_rel("S1_20180904")],
        )
        cell_step = steps["process_cell"]
        self.assertEqual(cell_step["call"], "pilot.processing.pipeline.process_cell")
        self.assertEqual(cell_step["acquisition_manifest"], ww.PRIMARY_ACQUISITION_MANIFEST_REL)
        self.assertEqual(cell_step["output_dir"], "data/processed/PILOT-OBU-2018-WET/primary")
        self.assertEqual(cell_step["provenance_path"], ww.PRIMARY_PROCESSING_MANIFEST_REL)
        self.assertEqual(cell_step["staging_dir"], ww.INTERIM_REL)
        self.assertIn("S1_sigma0_linear.tif", " ".join(cell_step["outputs"]))
        anchor_rtc = steps["rtc_S1_20180904"]
        self.assertEqual(anchor_rtc["acquisition_manifest"], ww.PRIMARY_ACQUISITION_MANIFEST_REL)
        self.assertEqual(anchor_rtc["output_dir"], cell_step["output_dir"])
        self.assertEqual(anchor_rtc["staging_dir"], "data/rtcw/S1_20180904")
        self.assertEqual(anchor_rtc["dem_source"], ww.DRY_DEM_REL)
        for label in OTHER_S1:
            sigma = steps[f"sigma0_{label}"]
            rtc = steps[f"rtc_{label}"]
            self.assertEqual(sigma["call"], "pilot.processing.pipeline.process_sigma0")
            self.assertEqual(sigma["acquisition_manifest"], ww.staged_manifest_rel(label))
            self.assertEqual(sigma["staging_dir"], f"{ww.INTERIM_REL}/{label}")
            self.assertEqual(sigma["output_dir"], f"data/processed/PILOT-OBU-2018-WET/{label}")
            self.assertEqual(rtc["call"], "pilot.processing.rtc.process_rtc")
            self.assertEqual(rtc["acquisition_manifest"], ww.staged_manifest_rel(label))
            self.assertEqual(rtc["staging_dir"], f"data/rtcw/{label}")
            self.assertEqual(rtc["output_dir"], sigma["output_dir"])
            self.assertEqual(rtc["dem_source"], ww.DRY_DEM_REL)
        stack_step = steps["stack"]
        self.assertEqual(stack_step["call"], "pilot.processing.stack.process_stack")
        self.assertEqual(
            stack_step["acquisition_manifests"],
            [ww.PRIMARY_ACQUISITION_MANIFEST_REL]
            + [ww.staged_manifest_rel(label) for label in OTHER_S1],
        )
        self.assertEqual(stack_step["optical_manifest"], ww.PRIMARY_PROCESSING_MANIFEST_REL)
        self.assertEqual(
            stack_step["rtc_manifests"], [ww.rtc_manifest_rel(label) for label in EXPECTED_S1]
        )
        self.assertEqual(stack_step["staging_dir"], ww.INTERIM_REL)
        self.assertEqual(stack_step["output_dir"], "data/processed/PILOT-OBU-2018-WET")
        self.assertEqual(stack_step["provenance_path"], ww.STACK_MANIFEST_REL)

    def test_workflow_stops_at_stack_and_excludes_classification(self) -> None:
        self.assertIn("verified observation stack", self.plan["stopped_at"])
        self.assertIn("separate authorised task", self.plan["classification_note"])
        self.assertIn("No classification step is included", self.plan["classification_note"])
        self.assertIn("No new DEM is acquired", self.plan["dem_policy"])
        for step in self.plan["steps"]:
            self.assertNotIn("classif", step["id"].lower())
            self.assertNotIn("fit", step["id"].lower())
        # The workflow never writes classification outputs.
        joined = " ".join(out for step in self.plan["steps"] for out in step["outputs"])
        self.assertNotIn("classification/", joined)
        self.assertNotIn("observed_", joined)

    def test_committed_plan_matches_current_plan_when_nothing_is_processed(self) -> None:
        plan_path = REPO_ROOT / "docs/datasets/task26_PILOT-OBU-2018-WET_wet_workflow_plan.json"
        self.assertTrue(plan_path.is_file())
        committed = json.loads(plan_path.read_text(encoding="utf-8"))
        if not self.wet_data_present:
            self.assertEqual(committed, self.plan)

    def test_plan_is_deterministic(self) -> None:
        again = ww.plan_wet_processing(REPO_ROOT, specs=self.specs)
        self.assertEqual(again, self.plan)


class CliTests(unittest.TestCase):
    def test_status_and_plan_modes(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ww.main(["--root", str(REPO_ROOT), "--status"])
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("PILOT-OBU-2018-WET", text)
        self.assertIn("Steps:", text)
        self.assertIn("Stops at:", text)
        self.assertNotIn("\u2014", text)  # console-safe ASCII output

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ww.main(["--root", str(REPO_ROOT), "--plan", "--json"])
        self.assertEqual(code, 0)
        parsed = json.loads(out.getvalue())
        self.assertEqual(parsed["cell_id"], ww.CELL_ID)
        self.assertEqual(len(parsed["steps"]), 24)

    def test_plan_out_writes_plan_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "plan.json"
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = ww.main(
                    ["--root", str(REPO_ROOT), "--plan", "--plan-out", str(target)]
                )
            self.assertEqual(code, 0)
            written = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(written, ww.plan_wet_processing(REPO_ROOT))
            self.assertNotIn(b"\r\n", target.read_bytes())

    def test_cli_run_refuses_with_zero_verified_products(self) -> None:
        if (
            (REPO_ROOT / ww.DOWNLOADS_REL).exists()
            or (REPO_ROOT / ww.VERIFICATION_REPORT_REL).exists()
            or (REPO_ROOT / ww.INTERIM_REL).exists()
            or (REPO_ROOT / ww.PROCESSED_REL).exists()
        ):
            self.skipTest("wet-season local outputs exist; refusal path not applicable")
        stderr = io.StringIO()
        stdout = io.StringIO()
        with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(stdout):
            code = ww.main(["--root", str(REPO_ROOT), "--run"])
        self.assertEqual(code, 2)
        self.assertEqual(stdout.getvalue(), "")
        message = stderr.getvalue()
        self.assertIn("0/11 required PILOT-OBU-2018-WET products are verified", message)
        self.assertIn("No processing was started", message)
        self.assertFalse((REPO_ROOT / ww.VERIFICATION_REPORT_REL).exists())
        self.assertFalse((REPO_ROOT / ww.INTERIM_REL).exists())
        self.assertFalse((REPO_ROOT / ww.PROCESSED_REL).exists())


class _StubHarness:
    """In-memory stand-in for every workflow callable; writes only under ``root``."""

    def __init__(self, root: Path, specs: list[dict]) -> None:
        self.root = Path(root)
        self.specs = specs
        self.calls: list[tuple[str, dict]] = []
        self.processed: dict[str, dict] = {}
        self.cell_manifest: dict | None = None
        self.verify_override: dict | None = None

    # -- registration / verification -------------------------------------
    def required_products(self, *args, **kwargs):
        return [dict(s) for s in self.specs]

    def verify_downloads(self, specs=None, **kwargs):
        self.calls.append(("verify_downloads", dict(kwargs)))
        specs = list(specs or self.specs)
        if self.verify_override is not None:
            return self.verify_override
        records = []
        for spec in specs:
            records.append(
                {
                    "item_id": spec["item_id"],
                    "label": spec["label"],
                    "sensor": spec["sensor"],
                    "verdict": "verified",
                }
            )
        return self.make_report(records)

    @staticmethod
    def make_report(records):
        return {
            "cell_id": ww.CELL_ID,
            "records": records,
            "summary": {
                "required": len(records),
                "verified": sum(1 for r in records if r["verdict"] == "verified"),
                "rejected": sum(1 for r in records if r["verdict"] == "rejected"),
                "not_downloaded": sum(
                    1 for r in records if r["verdict"] == "not_downloaded"
                ),
            },
        }

    def write_verification(self, report, path):
        self.calls.append(("write_verification", {}))
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return target

    def stage_verified(
        self,
        cell_id,
        *,
        index_path=None,
        report=None,
        download_root=None,
        staging_root=None,
        provenance_dir=None,
        ledger_path=None,
        lock_path=None,
        **kwargs,
    ):
        labels = [str(r["label"]) for r in report["records"]]
        self.calls.append(
            (
                "stage_verified",
                {
                    "cell_id": cell_id,
                    "labels": labels,
                    "download_root": str(download_root),
                    "staging_root": str(staging_root),
                    "provenance_dir": str(provenance_dir),
                },
            )
        )
        self.processed["stage"] = {"labels": labels}
        by_item = {s["item_id"]: s for s in self.specs}
        returned = []
        for record in report["records"]:
            spec = by_item[record["item_id"]]
            label = spec["label"]
            staged = Path(staging_root) / label
            staged.mkdir(parents=True, exist_ok=True)
            if spec["sensor"] == "S1":
                names = list(ww.RTC_STAGED_FILES)
                records = []
                for name in names:
                    target = staged / name
                    target.write_bytes(f"{label}:{name}".encode("utf-8"))
                    records.append(
                        {
                            "asset_key": name,
                            "sensor": "S1",
                            "kind": "s1_measurement" if name.endswith(".tif") else "s1_annotation",
                            "item_id": spec["item_id"],
                            "acquisition_date": spec["acquisition_date"],
                            "product_name": spec.get("product_name"),
                            "output": {
                                "path": str(target),
                                "size_bytes": target.stat().st_size,
                                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                            },
                        }
                    )
            else:
                names = ["S2_B02_10m.jp2", "S2_manifest.safe"]
                records = []
                for name in names:
                    target = staged / name
                    target.write_bytes(f"{label}:{name}".encode("utf-8"))
                    records.append(
                        {
                            "asset_key": name,
                            "sensor": "S2",
                            "kind": "s2_band" if name.endswith(".jp2") else "safe_manifest",
                            "item_id": spec["item_id"],
                            "acquisition_date": spec["acquisition_date"],
                            "product_name": spec.get("product_name"),
                            "output": {
                                "path": str(target),
                                "size_bytes": target.stat().st_size,
                                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                            },
                        }
                    )
            manifest = {
                "schema_version": 1,
                "cell_id": ww.CELL_ID,
                "aoi_bounds_wgs84": list(AOI_BOUNDS["OBU"]),
                "source_index": ww.DEFAULT_INDEX_REL,
                "records": records,
            }
            target = Path(provenance_dir) / f"{ww.STAGED_MANIFEST_PREFIX}{label}.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
            returned.append({"provenance_path": str(target)})
        return returned

    # -- processing stubs -------------------------------------------------
    def _write_manifest(self, provenance_path, name, payload):
        self.calls.append((name, payload))
        self.processed[name] = payload
        target = Path(provenance_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps({"stage": name, "stub": True}, indent=2) + "\n", encoding="utf-8"
        )

    def process_cell(
        self,
        cell_id,
        *,
        acquisition_manifest=None,
        staging_dir=None,
        output_dir=None,
        provenance_path=None,
        **kwargs,
    ):
        payload = {
            "cell_id": cell_id,
            "acquisition_manifest": Path(acquisition_manifest).as_posix(),
            "staging_dir": Path(staging_dir).as_posix(),
            "output_dir": Path(output_dir).as_posix(),
            "provenance_path": Path(provenance_path).as_posix(),
            **kwargs,
        }
        self.cell_manifest = json.loads(
            Path(acquisition_manifest).read_text(encoding="utf-8")
        )
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        for name in ww.PRIMARY_RASTERS:
            (out / name).write_bytes(f"primary:{name}".encode("utf-8"))
        self._write_manifest(provenance_path, "process_cell", payload)
        return {"outputs": [{"name": n} for n in ww.PRIMARY_RASTERS]}

    def process_sigma0(
        self,
        cell_id,
        *,
        acquisition_manifest=None,
        staging_dir=None,
        output_dir=None,
        provenance_path=None,
        **kwargs,
    ):
        payload = {
            "cell_id": cell_id,
            "acquisition_manifest": Path(acquisition_manifest).as_posix(),
            "staging_dir": Path(staging_dir).as_posix(),
            "output_dir": Path(output_dir).as_posix(),
            "provenance_path": Path(provenance_path).as_posix(),
            **kwargs,
        }
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        for name in ww.SIGMA0_RASTERS:
            (out / name).write_bytes(f"sigma0:{name}".encode("utf-8"))
        self._write_manifest(provenance_path, "process_sigma0", payload)
        return {"outputs": [{"name": n} for n in ww.SIGMA0_RASTERS]}

    def process_rtc(
        self,
        cell_id,
        *,
        acquisition_manifest=None,
        staging_dir=None,
        output_dir=None,
        provenance_path=None,
        **kwargs,
    ):
        payload = {
            "cell_id": cell_id,
            "acquisition_manifest": Path(acquisition_manifest).as_posix(),
            "staging_dir": Path(staging_dir).as_posix(),
            "output_dir": Path(output_dir).as_posix(),
            "provenance_path": Path(provenance_path).as_posix(),
            **kwargs,
        }
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        for name in ww.RTC_RASTERS:
            (out / name).write_bytes(f"rtc:{name}".encode("utf-8"))
        self._write_manifest(provenance_path, "process_rtc", payload)
        return {"outputs": [{"name": n} for n in ww.RTC_RASTERS]}

    def process_stack(
        self,
        cell_id,
        *,
        acquisition_manifests=None,
        optical_manifest=None,
        rtc_manifests=None,
        staging_dir=None,
        output_dir=None,
        provenance_path=None,
        **kwargs,
    ):
        payload = {
            "cell_id": cell_id,
            "acquisition_manifests": [Path(p).as_posix() for p in acquisition_manifests],
            "optical_manifest": Path(optical_manifest).as_posix(),
            "rtc_manifests": [Path(p).as_posix() for p in rtc_manifests],
            "staging_dir": Path(staging_dir).as_posix(),
            "output_dir": Path(output_dir).as_posix(),
            "provenance_path": Path(provenance_path).as_posix(),
            **kwargs,
        }
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        for name in ww.STACK_OUTPUTS:
            (out / name).write_bytes(f"stack:{name}".encode("utf-8"))
        self._write_manifest(provenance_path, "process_stack", payload)
        return {"outputs": [{"name": n} for n in ww.STACK_OUTPUTS]}

    def callables(self) -> ww.StepCallables:
        return ww.StepCallables(
            required_products=self.required_products,
            verify_downloads=self.verify_downloads,
            write_verification=self.write_verification,
            stage_verified=self.stage_verified,
            process_cell=self.process_cell,
            process_sigma0=self.process_sigma0,
            process_rtc=self.process_rtc,
            process_stack=self.process_stack,
        )


class StubRunTests(unittest.TestCase):
    """Full offline run against stub callables in a temporary root."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.specs = _real_specs()
        self.harness = _StubHarness(self.root, self.specs)
        # Verified dry-season DEM directory (synthetic bytes, copied never fetched).
        self.dem_dir = self.root / ww.DRY_DEM_REL
        self.dem_dir.mkdir(parents=True)
        self.dem_files = {
            "acquisition_raw.json": b'{"dem":"stub"}\n',
            "Copernicus_DSM_10_N06_00_E008_00.xml": b"<demMeta/>\n",
            "Copernicus_DSM_COG_10_N06_00_E008_00_DEM.tif": b"RAWDEM" * 8,
            "Copernicus_DSM_COG_10_N06_00_E008_00_DEM_20m_6933_ellipsoidal.tif": b"PREPDEM" * 4,
        }
        for name, data in self.dem_files.items():
            (self.dem_dir / name).write_bytes(data)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _names(self):
        return [name for name, _ in self.harness.calls]

    def test_full_stub_run_orders_steps_and_stops_at_stack(self) -> None:
        run = ww.run_wet_processing(
            self.root, callables=self.harness.callables(), specs=self.specs
        )
        self.assertEqual(run["status"], "complete")
        self.assertEqual(len(run["executed"]), 24)
        self.assertEqual(run["skipped"], [])
        self.assertEqual(run["executed"], _expected_step_ids())

        names = self._names()
        self.assertEqual(
            names,
            [
                "verify_downloads",
                "write_verification",
                "stage_verified",
                "process_cell",
                "process_rtc",
            ]
            + ["process_sigma0", "process_rtc"] * len(OTHER_S1)
            + ["process_stack"],
        )
        self.assertEqual(len(names), 24)
        self.assertNotIn("classif", " ".join(names).lower())

        # Combined primary manifest merges S2 first then anchor S1, records unchanged.
        manifest = self.harness.cell_manifest
        self.assertIsNotNone(manifest)
        self.assertEqual(manifest["cell_id"], ww.CELL_ID)
        self.assertEqual(manifest["primary_optical"]["label"], "S2_20181027")
        self.assertEqual(manifest["anchor_s1"]["label"], "S1_20180904")
        records = manifest["records"]
        self.assertEqual(manifest["totals"]["objects"], len(records))
        s2_records = [r for r in records if r["sensor"] == "S2"]
        s1_records = [r for r in records if r["sensor"] == "S1"]
        self.assertEqual(len(s1_records), len(ww.RTC_STAGED_FILES))
        self.assertEqual(len(s2_records), 2)
        self.assertEqual(records, s2_records + s1_records)
        self.assertTrue(all("S2_20181027" in r["output"]["path"] for r in s2_records))
        self.assertTrue(all("S1_20180904" in r["output"]["path"] for r in s1_records))
        primary_manifest_path = self.root / ww.PRIMARY_ACQUISITION_MANIFEST_REL
        self.assertTrue(primary_manifest_path.is_file())
        self.assertEqual(
            json.loads(primary_manifest_path.read_text(encoding="utf-8")), manifest
        )

        # process_cell call
        cell = self.harness.processed["process_cell"]
        self.assertEqual(cell["cell_id"], ww.CELL_ID)
        self.assertTrue(cell["acquisition_manifest"].endswith(ww.PRIMARY_ACQUISITION_MANIFEST_REL))
        self.assertTrue(cell["staging_dir"].endswith(ww.INTERIM_REL))
        self.assertTrue(cell["output_dir"].endswith("data/processed/PILOT-OBU-2018-WET/primary"))
        self.assertTrue(cell["provenance_path"].endswith(ww.PRIMARY_PROCESSING_MANIFEST_REL))
        self.assertIn("ledger_path", cell)
        self.assertIn("lock_path", cell)

        # RTC calls: anchor shares process_cell output dir; others use their own dir.
        rtc_calls = [payload for name, payload in self.harness.calls if name == "process_rtc"]
        sigma_calls = [payload for name, payload in self.harness.calls if name == "process_sigma0"]
        self.assertEqual(len(rtc_calls), 10)
        self.assertEqual(len(sigma_calls), 9)
        anchor_rtc = rtc_calls[0]
        self.assertTrue(anchor_rtc["acquisition_manifest"].endswith(ww.PRIMARY_ACQUISITION_MANIFEST_REL))
        self.assertEqual(anchor_rtc["output_dir"], cell["output_dir"])
        self.assertTrue(anchor_rtc["staging_dir"].endswith("data/rtcw/S1_20180904"))
        self.assertTrue(anchor_rtc["provenance_path"].endswith(ww.rtc_manifest_rel("S1_20180904")))

        for label, sigma, rtc in zip(OTHER_S1, sigma_calls, rtc_calls[1:]):
            expected_out = f"data/processed/PILOT-OBU-2018-WET/{label}"
            self.assertTrue(sigma["acquisition_manifest"].endswith(ww.staged_manifest_rel(label)))
            self.assertTrue(sigma["staging_dir"].endswith(f"data/interim/PILOT-OBU-2018-WET/{label}"))
            self.assertTrue(sigma["output_dir"].endswith(expected_out))
            self.assertTrue(sigma["provenance_path"].endswith(ww.sigma0_manifest_rel(label)))
            self.assertTrue(rtc["acquisition_manifest"].endswith(ww.staged_manifest_rel(label)))
            self.assertTrue(rtc["staging_dir"].endswith(f"data/rtcw/{label}"))
            self.assertTrue(rtc["output_dir"].endswith(expected_out))
            self.assertTrue(rtc["provenance_path"].endswith(ww.rtc_manifest_rel(label)))

        # RTC staging directories carry copies of the staged S1 files and dry DEM.
        for label in EXPECTED_S1:
            staging = self.root / ww.RTCW_REL / label
            for name in ww.RTC_STAGED_FILES:
                self.assertEqual(
                    (staging / name).read_bytes(),
                    f"{label}:{name}".encode("utf-8"),
                    f"{label}/{name}",
                )
            for name, data in self.dem_files.items():
                self.assertEqual((staging / "dem" / name).read_bytes(), data, name)

        # Stack call gets primary + 9 staged manifests, primary optical manifest,
        # and all 10 RTC manifests in chronological order.
        stack_payload = self.harness.processed["process_stack"]
        self.assertEqual(stack_payload["cell_id"], ww.CELL_ID)
        self.assertEqual(len(stack_payload["acquisition_manifests"]), 10)
        self.assertTrue(
            stack_payload["acquisition_manifests"][0].endswith(ww.PRIMARY_ACQUISITION_MANIFEST_REL)
        )
        self.assertEqual(
            [Path(p).name for p in stack_payload["acquisition_manifests"][1:]],
            [Path(ww.staged_manifest_rel(label)).name for label in OTHER_S1],
        )
        self.assertTrue(
            stack_payload["optical_manifest"].endswith(ww.PRIMARY_PROCESSING_MANIFEST_REL)
        )
        self.assertEqual(
            [Path(p).name for p in stack_payload["rtc_manifests"]],
            [Path(ww.rtc_manifest_rel(label)).name for label in EXPECTED_S1],
        )
        self.assertTrue(stack_payload["staging_dir"].endswith(ww.INTERIM_REL))
        self.assertTrue(stack_payload["output_dir"].endswith("data/processed/PILOT-OBU-2018-WET"))
        self.assertTrue(stack_payload["provenance_path"].endswith(ww.STACK_MANIFEST_REL))
        self.assertTrue((self.root / ww.STACK_MANIFEST_REL).is_file())

        # Final plan is complete and no classification output exists.
        plan = run["plan"]
        self.assertEqual(plan["workflow_status"], "complete")
        self.assertEqual(plan["steps_complete"], 24)
        self.assertTrue(all(step["status"] == "complete" for step in plan["steps"]))
        self.assertIn("verified observation stack", run["stopped_at"])
        self.assertEqual(plan["totals"]["verified"], 11)
        self.assertEqual(plan["totals"]["staged"], 11)
        self.assertFalse((self.root / ww.PROCESSED_REL / "classification").exists())

    def test_resume_skips_every_completed_step(self) -> None:
        first = ww.run_wet_processing(
            self.root, callables=self.harness.callables(), specs=self.specs
        )
        self.assertEqual(len(first["executed"]), 24)
        self.harness.calls.clear()
        second = ww.run_wet_processing(
            self.root, callables=self.harness.callables(), specs=self.specs
        )
        self.assertEqual(second["executed"], [])
        self.assertEqual(second["skipped"], _expected_step_ids())
        self.assertEqual(self.harness.calls, [])
        self.assertEqual(second["status"], "complete")

    def test_refuses_before_writing_when_products_not_all_verified(self) -> None:
        records = []
        for index, spec in enumerate(self.specs):
            records.append(
                {
                    "item_id": spec["item_id"],
                    "label": spec["label"],
                    "sensor": spec["sensor"],
                    "verdict": "verified" if index < 5 else "not_downloaded",
                }
            )
        partial = self.harness.make_report(records)
        self.harness.verify_override = partial

        logs: list[str] = []
        with self.assertRaises(ww.WetWorkflowError) as ctx:
            ww.run_wet_processing(
                self.root,
                callables=self.harness.callables(),
                specs=self.specs,
                log=logs.append,
            )
        message = str(ctx.exception)
        self.assertIn("refusing to run: 5/11 required PILOT-OBU-2018-WET products", message)
        self.assertIn("No processing was started", message)
        self.assertEqual(self._names(), ["verify_downloads"])
        self.assertFalse((self.root / ww.VERIFICATION_REPORT_REL).exists())
        self.assertFalse((self.root / ww.INTERIM_REL).exists())
        self.assertFalse((self.root / ww.PROCESSED_REL).exists())
        plan = ww.plan_wet_processing(self.root, specs=self.specs)
        self.assertEqual(plan["workflow_status"], "waiting_for_manual_download")
        self.assertEqual(plan["steps_complete"], 0)

    def test_missing_dry_dem_stops_rtc_without_acquiring_a_dem(self) -> None:
        for path in self.dem_dir.iterdir():
            path.unlink()
        self.dem_dir.rmdir()
        with self.assertRaises(ww.WetWorkflowError) as ctx:
            ww.run_wet_processing(
                self.root, callables=self.harness.callables(), specs=self.specs
            )
        message = str(ctx.exception)
        self.assertIn("Verified dry-season DEM directory is missing", message)
        self.assertIn("never acquires a new one", message)
        names = self._names()
        # Verification, staging, the combined manifest and process_cell ran; no RTC ran.
        self.assertIn("process_cell", names)
        self.assertNotIn("process_rtc", names)
        self.assertNotIn("process_sigma0", names)
        self.assertNotIn("process_stack", names)
        self.assertFalse((self.root / ww.RTCW_REL / "S1_20180904").exists())

    def test_stage_resumes_per_product(self) -> None:
        # Pre-create the verification report and stage the first 3 products so
        # the resume path must stage only the remaining products.
        report = self.harness.verify_downloads(specs=self.specs)
        self.harness.calls.clear()
        target = self.root / ww.VERIFICATION_REPORT_REL
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report) + "\n", encoding="utf-8")

        # Stage the first three via the workflow's stage action, then delete the
        # remaining staged manifests to prove a partial stage is topped up.
        partial_report = dict(report)
        partial_report["records"] = report["records"][:3]
        self.harness.stage_verified(
            ww.CELL_ID,
            report=partial_report,
            staging_root=ww._record_path(self.root, ww.INTERIM_REL),
            provenance_dir=ww._record_path(self.root, "docs/datasets"),
        )
        self.harness.calls.clear()
        run = ww.run_wet_processing(
            self.root, callables=self.harness.callables(), specs=self.specs
        )
        self.assertEqual(run["status"], "complete")
        stage_calls = [payload for name, payload in self.harness.calls if name == "stage_verified"]
        self.assertEqual(len(stage_calls), 1)
        self.assertEqual(stage_calls[0]["labels"], [p["label"] for p in self.specs[3:]])
        self.assertEqual(self._names().count("verify_downloads"), 0)  # verify step skipped
        self.assertEqual(self._names()[0], "stage_verified")


class PrimaryManifestAndDemTests(unittest.TestCase):
    def test_build_primary_manifest_requires_staged_manifests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ww.WetWorkflowError) as ctx:
                ww.build_primary_acquisition_manifest(Path(tmp), specs=_real_specs())
            self.assertIn("Staged acquisition manifest missing", str(ctx.exception))

    def test_build_primary_manifest_rejects_wrong_aoi(self) -> None:
        specs = _real_specs()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for label in ("S2_20181027", "S1_20180904"):
                manifest = {
                    "schema_version": 1,
                    "cell_id": ww.CELL_ID,
                    "aoi_bounds_wgs84": [0.0, 0.0, 1.0, 1.0],
                    "records": [],
                }
                target = root / ww.staged_manifest_rel(label)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(ww.WetWorkflowError) as ctx:
                ww.build_primary_acquisition_manifest(root, specs=specs)
            self.assertIn("differ from the approved OBU bounds", str(ctx.exception))

    def test_prepare_rtc_staging_copies_and_validates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            staged = root / ww.INTERIM_REL / "S1_20180706"
            staged.mkdir(parents=True)
            for name in ww.RTC_STAGED_FILES:
                (staged / name).write_bytes(f"{name}-bytes".encode("utf-8"))
            with self.assertRaises(ww.WetWorkflowError) as ctx:
                ww.prepare_rtc_staging(root, "S1_20180706")
            self.assertIn("Verified dry-season DEM directory is missing", str(ctx.exception))

            dem = root / ww.DRY_DEM_REL
            dem.mkdir(parents=True)
            (dem / "acquisition_raw.json").write_bytes(b"{}")
            (dem / "Copernicus_DSM_10_N06_00_E008_00.xml").write_bytes(b"<x/>")
            (dem / "Copernicus_DSM_COG_10_N06_00_E008_00_DEM.tif").write_bytes(b"DEM")
            result = ww.prepare_rtc_staging(root, "S1_20180706")
            self.assertEqual(result["staged_s1_files_copied"], len(ww.RTC_STAGED_FILES))
            self.assertEqual(result["dem_files_copied"], 3)
            dest = root / ww.RTCW_REL / "S1_20180706"
            for name in ww.RTC_STAGED_FILES:
                self.assertEqual(
                    (dest / name).read_bytes(), f"{name}-bytes".encode("utf-8")
                )
            self.assertEqual((dest / "dem" / "acquisition_raw.json").read_bytes(), b"{}")

            (staged / "S1_vv.tif").unlink()
            with self.assertRaises(ww.WetWorkflowError) as ctx:
                ww.prepare_rtc_staging(root, "S1_20180706")
            self.assertIn("Staged S1 subset for S1_20180706 is incomplete", str(ctx.exception))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
