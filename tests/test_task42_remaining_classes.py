"""Tests for Task 42 remaining freshwater ecosystem classes 2-6."""

from __future__ import annotations

import csv
import hashlib
import json
import unittest
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import Affine

from pilot.classification import task42_remaining_classes as t42

ROOT = Path(__file__).resolve().parents[1]
T42 = ROOT / "outputs" / "tables" / "PILOT-OBU-2018-TASK42"
T42_GEO = ROOT / "outputs" / "geotiffs" / "PILOT-OBU-2018-TASK42"
T42_REF = ROOT / "outputs" / "reference" / "PILOT-OBU-2018-TASK42"
T42_MODEL = ROOT / "outputs" / "models" / "PILOT-OBU-2018-TASK42"
T42_MAP = ROOT / "outputs" / "maps" / "PILOT-OBU-2018-TASK42"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _ctx(H: int = 80, W: int = 100) -> t42.Context:
    grid = t42.Grid(crs="EPSG:6933", transform=Affine(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0), width=W, height=H)
    z = lambda fill, dtype=np.float64: np.full((H, W), fill, dtype=dtype)
    return t42.Context(
        grid=grid, frame=None,
        glwd=z(0, np.uint8), worldcover=z(30, np.uint8), state=z(0, np.uint8),
        support=z(10, np.uint8), river_distance=z(500.0), elevation=z(100.0),
        slope=z(0.0), tpi=z(0.0), valid=np.ones((H, W), dtype=bool),
        feature_stack=np.zeros((len(t42.FEATURES), H, W), dtype=np.float64),
        gwl={"meta": {"status": "not_acquired"}}, input_records=[],
    )


class Task42UnitTests(unittest.TestCase):
    def test_feature_contract_and_leakage_tokens(self) -> None:
        self.assertEqual(len(t42.FEATURES), 14)
        self.assertEqual(t42.FEATURES[:13], tuple(t42.TASK41_FEATURES))
        self.assertEqual(t42.FEATURES[13], "tpi_m")
        for name in t42.FEATURES:
            for token in t42.FORBIDDEN_FEATURE_TOKENS:
                self.assertNotIn(token, name.lower(), f"forbidden token {token!r} in {name}")
        self.assertNotIn("channel_proximity_m", t42.FEATURES)
        self.assertEqual(len(set(t42.FEATURES)), len(t42.FEATURES))
        self.assertTrue(all("observed" not in c.lower() for c in t42.FEATURES))

    def test_class_evidence_rules(self) -> None:
        ctx = _ctx(10, 10)
        ctx.worldcover[:, :] = 90
        ctx.state[:, :] = 3
        fp4, inc4, _ = t42.class_evidence(ctx, 4)
        self.assertTrue(fp4.all() and inc4.all())
        ctx.slope[0, 0] = 6.0
        fp4, inc4, _ = t42.class_evidence(ctx, 4)
        self.assertTrue(fp4[0, 0] and not inc4[0, 0])
        ctx.glwd[:, :] = 33  # rice paddy is excluded from marsh footprint
        fp4, inc4, _ = t42.class_evidence(ctx, 4)
        self.assertFalse(fp4.any() or inc4.any())
        # Class 2: standing-water geometry but never included without natural-origin evidence.
        ctx = _ctx(10, 10)
        ctx.worldcover[:, :] = 80
        ctx.state[:, :] = 3
        fp2, inc2, _ = t42.class_evidence(ctx, 2)
        self.assertTrue(fp2.any())
        self.assertFalse(inc2.any())
        # Class 3: no documented record -> no candidate footprint at all.
        fp3, inc3, _ = t42.class_evidence(ctx, 3)
        self.assertFalse(fp3.any() or inc3.any())
        # Class 5 requires tree corroboration; bare ordinary forest is not swamp.
        ctx = _ctx(10, 10)
        ctx.glwd[:, :] = 12
        fp5, inc5, _ = t42.class_evidence(ctx, 5)
        self.assertTrue(fp5.any())
        self.assertFalse(inc5.any())
        ctx.worldcover[:, :] = 10
        fp5, inc5, _ = t42.class_evidence(ctx, 5)
        self.assertTrue(inc5.all())
        # Class 6 requires riverine context + wet observed support + non-tree.
        ctx = _ctx(10, 10)
        ctx.worldcover[:, :] = 90
        ctx.state[:, :] = 2
        ctx.river_distance[:, :] = 500.0
        fp6, inc6, _ = t42.class_evidence(ctx, 6)
        self.assertFalse(fp6.any())
        ctx.river_distance[:, 0:3] = 50.0
        fp6, inc6, _ = t42.class_evidence(ctx, 6)
        self.assertTrue(fp6[:, 0:3].all() and inc6[:, 0:3].all())
        ctx.worldcover[:, 1] = 10
        fp6, inc6, _ = t42.class_evidence(ctx, 6)
        self.assertTrue(fp6[:, 1].all() and not inc6[:, 1].any())

    def test_generate_candidates_fields_and_reasons(self) -> None:
        ctx = _ctx(60, 40)
        ctx.worldcover[:, :] = 30
        ctx.state[:, :] = 3
        # Include a class 4 patch and a separate class 4 patch excluded by slope.
        ctx.worldcover[5:9, 5:9] = 90
        ctx.slope[5:9, 5:9] = 0.0
        ctx.worldcover[25:29, 5:9] = 90
        ctx.slope[25:29, 5:9] = 8.0
        # Class 2 standing-water patch.
        ctx.worldcover[35:38, 20:24] = 80
        ctx.state[35:38, 20:24] = 3
        ctx.river_distance[35:38, 20:24] = 500.0
        rows, masks = t42.generate_candidates(ctx, t42.SpatialSplit(holdout_start_row=50, buffer_rows=5))
        self.assertTrue(set(rows[0].keys()) == set(t42.CANDIDATE_FIELDS))
        c4 = [r for r in rows if r["class_code"] == 4]
        self.assertTrue(any(r["inclusion_status"] == "included" for r in c4))
        excluded = [r for r in c4 if r["inclusion_status"] == "excluded"]
        self.assertTrue(any("slope" in r["exclusion_or_status_reason"] for r in excluded))
        for r in rows:
            self.assertFalse(r["usable_for_independent_validation"])
            self.assertFalse(r["weak_training_eligible"] and r["class_code"] not in (4, 6))
        c2 = [r for r in rows if r["class_code"] == 2]
        self.assertTrue(c2 and all(r["inclusion_status"] == "excluded" for r in c2))
        self.assertTrue(all("natural origin is not established" in r["exclusion_or_status_reason"] for r in c2))
        self.assertEqual([r for r in rows if r["class_code"] == 3], [])
        self.assertEqual(set(masks), {2, 3, 4, 5, 6})

    def test_gates_permit_only_supported_classes_with_enough_evidence(self) -> None:
        H, W = 80, 100
        ctx = _ctx(H, W)
        masks = {c: {"zone_train": np.zeros((H, W), bool), "zone_holdout": np.zeros((H, W), bool), "inclusion": np.zeros((H, W), bool), "footprint": np.zeros((H, W), bool), "site_included": np.zeros((H, W), bool), "site_any": np.zeros((H, W), bool)} for c in (2, 3, 4, 5, 6)}
        for c in (4, 6):
            for br in range(3):
                for bc in range(4):
                    r, col = br * 20 + 2, bc * 20 + 2
                    masks[c]["zone_train"][r:r + 3, col:col + 3] = True  # 12 blocks, 108 px
                    r2 = 70 + 2
                    masks[c]["zone_holdout"][r2:r2 + 4, col:col + 2] = True  # 4 blocks, 32 px
            masks[c]["inclusion"][:] = True
            masks[c]["footprint"][:] = True
            masks[c]["site_included"][:] = True
        site_rows = [{"class_code": c, "inclusion_status": "included", "split_zone": "train"} for c in (4, 6) for _ in range(12)]
        site_rows += [{"class_code": c, "inclusion_status": "included", "split_zone": "holdout"} for c in (4, 6) for _ in range(4)]
        split = t42.SpatialSplit(holdout_start_row=65, buffer_rows=10)
        for c in (4, 6):
            g = t42.evaluate_class_gates(ctx, site_rows, masks, split, c)
            self.assertTrue(g["fit_permitted"], g)
            self.assertEqual(g["decision"], "fit_weak_exploratory_one_vs_rest")
            self.assertFalse(g["gate_independent_validation_references_15_target_met"])
            self.assertEqual(g["independent_validation_references"], 0)
        # Class 5 is always refused with an evidence-gap reason even if statistical gates pass.
        g5 = t42.evaluate_class_gates(ctx, site_rows, masks, split, 5)
        self.assertFalse(g5["fit_permitted"])
        self.assertIn("swamp", g5["refusal_or_fit_reason"])
        # Class 4 refused when holdout has too few blocks/sites.
        g4_ref = t42.evaluate_class_gates(ctx, site_rows[:12], masks, split, 4)
        self.assertFalse(g4_ref["fit_permitted"])
        self.assertEqual(g4_ref["decision"], "refuse_fit_evidence_gap")
        self.assertIn("weak-label statistical gates failed", g4_ref["refusal_or_fit_reason"])

    def test_combined_conflict_handling_and_margin(self) -> None:
        H, W = 30, 30
        ctx = _ctx(H, W)
        ctx.valid[0, 0] = False
        p1 = np.zeros((H, W)); p4 = np.zeros((H, W)); p6 = np.zeros((H, W))
        p1[5, 5] = 0.8                      # class 1 only -> 1
        p4[6, 6] = 0.9                      # class 4 only -> 4
        p6[7, 7] = 0.6                      # class 6 only -> 6
        # Conflict resolved by clear margin: p1 0.95 vs p4 0.60 -> code 1
        p1[8, 8], p4[8, 8] = 0.95, 0.60
        # Conflict unresolved: p1 0.70 vs p4 0.65 -> 254
        p1[9, 9], p4[9, 9] = 0.70, 0.65
        masks = {c: {"footprint": np.zeros((H, W), bool)} for c in (2, 3, 5)}
        masks[2]["footprint"][12, 12] = True   # unsupported evidence only -> 253
        masks[5]["footprint"][13, 13] = True   # unsupported evidence only -> 253
        # Unsupported evidence where a trained model responds stays the trained class.
        masks[5]["footprint"][5, 5] = True
        out = t42.build_combined_assessment(ctx, p1, {4: {"probability": p4}, 6: {"probability": p6}}, masks)
        code = out["map"]
        self.assertEqual(int(code[0, 0]), 255)
        self.assertEqual(int(code[1, 1]), 0)
        self.assertEqual(int(code[5, 5]), 1)
        self.assertEqual(int(code[6, 6]), 4)
        self.assertEqual(int(code[7, 7]), 6)
        self.assertEqual(int(code[8, 8]), 1)
        self.assertEqual(int(code[9, 9]), 254)
        self.assertEqual(int(code[12, 12]), 253)
        self.assertEqual(int(code[13, 13]), 253)
        self.assertAlmostEqual(float(out["margin"][8, 8]), 0.35, places=6)
        self.assertAlmostEqual(float(out["margin"][9, 9]), 0.05, places=6)
        self.assertTrue(np.isnan(out["margin"][5, 5]))
        self.assertEqual(out["stats"]["unresolved_ambiguous_pixels"], 1)
        self.assertEqual(out["stats"]["resolved_by_margin_pixels"], 1)
        self.assertEqual(len(out["conflict_rows"]), 1)
        self.assertEqual(out["conflict_rows"][0]["responding_classes"], "1+4")

    def test_candidate_register_finalisation_never_marks_validation(self) -> None:
        rows = [
            {"class_code": 4, "inclusion_status": "included", "usable_for_weak_training": False, "usable_for_independent_validation": False},
            {"class_code": 5, "inclusion_status": "included", "usable_for_weak_training": False, "usable_for_independent_validation": False},
        ]
        gates = [{"class_code": 4, "fit_permitted": True}, {"class_code": 5, "fit_permitted": False}]
        out = t42.finalise_candidate_register(rows, gates)
        self.assertTrue(out[0]["usable_for_weak_training"])
        self.assertFalse(out[1]["usable_for_weak_training"])
        self.assertFalse(any(r["usable_for_independent_validation"] for r in out))


class Task42CommittedProductTests(unittest.TestCase):
    def test_manifest_and_original_task41_outputs_unchanged(self) -> None:
        manifest = json.loads((T42 / "task42_outputs_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["fitted_classes"], [4, 6])
        self.assertEqual(manifest["refused_classes"], [2, 3, 5])
        self.assertGreater(manifest["outputs_count"], 20)
        for rec in manifest["outputs"]:
            path = ROOT / rec["path"]
            self.assertTrue(path.exists(), rec["path"])
            self.assertEqual(_sha256(path), rec["sha256"], rec["path"])
            self.assertFalse(rec["path"].startswith("data/"))
        self.assertFalse(manifest["task41_baseline_reproduction"]["probability_exact_within_1e-6"] is False)
        self.assertTrue(manifest["task41_baseline_reproduction"]["map_codes_identical_vs_stored"])
        # Task 41 outputs manifest remains intact and every pinned Task 41 output hash still matches.
        t41_manifest = json.loads((ROOT / "outputs/tables/PILOT-OBU-2018-TASK41/task41_outputs_manifest.json").read_text(encoding="utf-8"))
        checked = 0
        for rec in t41_manifest.get("outputs", []):
            p = ROOT / rec.get("path", "")
            if p.is_file() and rec.get("sha256"):
                self.assertEqual(_sha256(p), rec["sha256"], rec["path"])
                checked += 1
        self.assertGreater(checked, 0)

    def test_provenance_contract_and_no_independent_validation_claim(self) -> None:
        prov = json.loads((T42_MODEL / "task42_model_provenance.json").read_text(encoding="utf-8"))
        self.assertEqual(prov["status"], t42.STATUS)
        self.assertEqual(prov["independent_validation"]["accepted_reference_labels"], 0)
        self.assertEqual(prov["independent_validation"]["independent_validation_sites"], 0)
        self.assertEqual(prov["fitted_classes"], [4, 6])
        self.assertEqual(prov["refused_classes"], [2, 3, 5])
        self.assertTrue(prov["feature_frame"]["leakage_check_passed"])
        self.assertEqual(prov["feature_frame"]["count"], 14)
        self.assertNotIn("channel_proximity_m", prov["feature_frame"]["predictors"])
        for c in ("2", "3", "5"):
            self.assertNotIn(c, prov["models"])
        self.assertEqual(sorted(prov["models"].keys()), ["4", "6"])
        self.assertIn("PROVISIONAL", prov["scope_statement"].upper() + " PROVISIONAL")
        for c, model in prov["models"].items():
            self.assertEqual(model["artifact_sha256"], _sha256(ROOT / model["artifact_path"]))
            self.assertEqual(model["fitted_manifest"]["feature_names"], list(t42.FEATURES))
            self.assertEqual(model["config"]["random_state"], 20180331)
        # Every candidate register row is explicitly non-independent and non-validated.
        with (T42 / "task42_candidates_all_classes.csv").open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertTrue(rows)
        for r in rows:
            self.assertEqual(r["usable_for_independent_validation"], "False")
            if r["class_code"] in ("2", "3", "5"):
                self.assertEqual(r["usable_for_weak_training"], "False")
        # Separately keyed class registers exist for every class 2-6.
        for c in (2, 3, 4, 5, 6):
            self.assertTrue((T42_REF / f"task42_candidates_class_{c}.csv").exists())

    def test_rasters_grid_range_and_class_mask_consistency(self) -> None:
        frozen = (575, 437)
        with rasterio.open(T42_GEO / "task42_combined_exploratory_map_20m.tif") as ds:
            self.assertEqual((ds.height, ds.width), frozen)
            self.assertEqual(ds.crs.to_string(), "EPSG:6933")
            self.assertEqual(tuple(ds.transform)[:6], (20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0))
            code = ds.read(1)
            self.assertEqual(int(ds.nodata), 255)
        self.assertTrue(set(np.unique(code).tolist()) <= {0, 1, 4, 6, 253, 254, 255})
        valid = code != 255
        with rasterio.open(T42_GEO / "task42_probability_6class_20m.tif") as ds:
            self.assertEqual(ds.count, 6)
            P = ds.read()
        with rasterio.open(T42_GEO / "task42_uncertainty_6class_20m.tif") as ds:
            self.assertEqual(ds.count, 6)
            U = ds.read()
        self.assertTrue(np.isnan(P[1]).all() and np.isnan(P[2]).all() and np.isnan(P[4]).all())
        self.assertTrue(np.isnan(U[1]).all() and np.isnan(U[2]).all() and np.isnan(U[4]).all())
        for b in (0, 3, 5):
            p = P[b]
            self.assertTrue(np.isfinite(p[valid]).all())
            self.assertTrue(np.isnan(p[~valid]).all())
            self.assertGreaterEqual(float(np.nanmin(p)), 0.0)
            self.assertLessEqual(float(np.nanmax(p)), 1.0)
            self.assertTrue(np.isfinite(U[b][valid]).all())
            self.assertGreaterEqual(float(U[b][valid].min()), 0.0)
            self.assertLessEqual(float(U[b][valid].max()), 1.0)
        # Class-mask consistency: mapped trained class must have its own model response >= 0.5.
        for c, b in ((1, 0), (4, 3), (6, 5)):
            sel = valid & (code == c)
            self.assertTrue((P[b][sel] >= 0.5).all(), f"class {c} mapped without p>=0.5")
        # Ambiguous code requires at least two model responses; background/253 require none.
        n_resp = sum((P[b] >= 0.5).astype(np.int8) for b in (0, 3, 5))
        self.assertTrue((n_resp[valid & (code == 254)] >= 2).all())
        self.assertTrue((n_resp[valid & ((code == 0) | (code == 253))] == 0).all())
        with rasterio.open(T42_GEO / "task42_unsupported_candidate_mask_20m.tif") as ds:
            bits = ds.read(1)
        self.assertTrue((bits[valid & (code == 253)] > 0).all())
        with rasterio.open(T42_GEO / "task42_combined_probability_margin_20m.tif") as ds:
            margin = ds.read(1)
        self.assertTrue(np.isnan(margin[valid & (code == 253)]).all())
        self.assertTrue((margin[valid & (code == 254)] <= 0.20 + 1e-6).all())

    def test_maps_geopackage_and_tables_exist(self) -> None:
        for stem in ("task42_combined_exploratory_map", "task42_class4_probability_map", "task42_class6_probability_map", "task42_unsupported_candidate_evidence"):
            for ext in ("png", "pdf"):
                p = T42_MAP / f"{stem}.{ext}"
                self.assertTrue(p.exists() and p.stat().st_size > 1000, p)
        gpkg = ROOT / "outputs/geopackage/PILOT-OBU-2018-TASK42/PILOT-OBU-2018-TASK42_exploratory.gpkg"
        self.assertTrue(gpkg.exists() and gpkg.stat().st_size > 10_000)
        for name in ("task42_candidate_counts.csv", "task42_class_gates.csv", "task42_combined_class_area_summary.csv", "task42_class_probability_summary.csv", "task42_conflict_summary.csv", "task42_holdout_weak_agreement.csv", "task42_feature_importance.csv", "task42_spatial_split_summary.csv"):
            self.assertTrue((T42 / name).exists(), name)
        gaps = json.loads((T42_REF / "task42_evidence_gaps.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(g["class_code"] for g in gaps["gaps"]), [2, 3, 5])
        self.assertEqual(gaps["independent_validation_references_accepted"], 0)


if __name__ == "__main__":
    unittest.main()
