"""Offline acceptance tests for Task 38 evidence, source integrity and GIS products."""

from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
import tempfile
import unittest
from collections import Counter
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.features import rasterize
from shapely.geometry import box, shape

from pilot.acquisition import task38_sources as sources
from pilot.classification import reference_frame, reference_register
from pilot.processing import task37_products as t37
from pilot.processing import task38_core as core
from pilot.processing import task38_products as products

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / products.OUT_TABLE_DIR_REL
GRID = rasterio.Affine(*core.GRID_TRANSFORM)


def load_json(path):
    return (json.loads((ROOT / path).read_text(encoding="utf-8")))


def load_csv(path):
    with (ROOT / path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def band(path, index=1):
    with rasterio.open(ROOT / path) as dataset:
        return dataset.read(index)


class RuleTests(unittest.TestCase):
    def test_insufficient_overrides_band_and_band_includes_both_edges(self):
        result = core.observed_support_states(
            np.array([np.nan, -17, -18, -16, -17, -20, -21, -15, -11]),
            np.array([-17, np.inf, -20, -16, -14, -21, -14, -22, -13]),
        )
        np.testing.assert_array_equal(result.support_code, [255, 255, 5, 5, 5, 10, 11, 12, 13])
        self.assertEqual(result.crosstab[255], {255: 2})
        self.assertEqual(result.crosstab[0], {5: 2, 13: 1})
        self.assertEqual(result.crosstab[3], {5: 1, 10: 1})
        self.assertEqual(result.counts["near_threshold_ambiguous"], 3)

    def test_invalid_sensitivity_inputs_are_rejected(self):
        a = np.zeros((1, 2))
        with self.assertRaises(ValueError):
            core.observed_support_states(a, a.T)
        for options in ({"near_window_db": -1}, {"near_window_db": np.nan}, {"threshold_db": np.inf}):
            with self.assertRaises(ValueError):
                core.observed_support_states(a, a, **options)

    @staticmethod
    def screen(target, glwd, **evidence):
        flags = dict(river_within_50m=False, river_within_100m=False, lakeatlas_intersects=False,
                     lakeatlas_reservoir_intersects=False, gdw_within_100m=False)
        return core.target_context_components(target, glwd_class=glwd, **(flags | evidence))

    def test_rice_saline_coastal_and_missing_are_not_freshwater_matches(self):
        for code in (0, 2, 5, 28, 29, 30, 31, 32, 33, 255):
            for target in range(1, 7):
                self.assertEqual(self.screen(target, code), [])

    def test_inventory_origin_and_floodplain_screening(self):
        self.assertTrue(self.screen(2, 0, lakeatlas_intersects=True))
        engineered = dict(lakeatlas_intersects=True, lakeatlas_reservoir_intersects=True)
        self.assertFalse(self.screen(2, 1, **engineered))
        self.assertTrue(self.screen(3, 0, **engineered))
        self.assertTrue(self.screen(3, 0, gdw_reservoir_intersects=True))
        self.assertFalse(self.screen(6, 12))
        self.assertFalse(self.screen(6, 4, river_within_100m=True))
        self.assertTrue(self.screen(6, 12, river_within_100m=True))


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = load_csv(products.CANDIDATES_IN_REL)
        cls.rows = load_csv(products.CANDIDATES_OUT_REL)

    def test_frozen_inputs_survive_enrichment_and_are_not_eligible_references(self):
        keys = list(self.original[0])
        self.assertEqual(len(keys), 42)
        self.assertEqual(len(self.rows), 150)
        self.assertEqual(list(self.rows[0]), keys + list(products.CANDIDATE_T38_FIELDS))
        self.assertEqual([{k: r[k] for k in keys} for r in self.rows], self.original)
        reference_frame.validate_candidate_rows(self.rows)
        self.assertEqual(reference_register.partitionable_samples(self.rows), [])
        with self.assertRaises(reference_register.RegisterError):
            reference_register.validate_register_rows(self.rows)
        self.assertTrue(all(r["t38_verified_label"] == "0" and r["t38_evidence_gap"] for r in self.rows))
        self.assertEqual(Counter(r["planned_partition"] for r in self.rows), {"train": 98, "validation": 45, "buffer": 7})

    def test_matches_are_screening_only_and_independent_of_sentinel_fields(self):
        hits = set()
        for r in self.rows:
            components = core.target_context_components(
                int(r["candidate_target_class"]), glwd_class=int(r["t38_glwd_main_class"]),
                river_within_50m=float(r["t38_river_nearest_dist_m"]) <= 50,
                river_within_100m=float(r["t38_river_nearest_dist_m"]) <= 100,
                lakeatlas_intersects=float(r["t38_lake_nearest_dist_m"]) == 0,
                lakeatlas_reservoir_intersects=False,
                gdw_within_100m=float(r["t38_gdw_barrier_nearest_dist_m"]) <= 100,
                gdw_reservoir_intersects=float(r["t38_gdw_reservoir_nearest_dist_m"]) == 0,
            )
            self.assertEqual(r["t38_ind_target_support_components"], ";".join(components))
            self.assertEqual(bool(components), r["t38_ind_target_context_support"] == "1")
            self.assertEqual(r["t38_worldcover_context_only"], "1")
            if components:
                hits.add(r["sample_id"])
        self.assertEqual(hits, {f"T37-B{b}-T1" for b in ("01", "10", "12", "13", "20")})
        evidence = load_csv(TABLES / "candidate_evidence_summary.csv")
        self.assertEqual([int(r["independent_context_match_for_review"]) for r in evidence], [5, 0, 0, 0, 0, 0])
        self.assertTrue(all(r["verified_labels"] == "0" and r["reference_minimum_met"] == "no" for r in evidence))

    def test_indicator_tables_and_distance_sensitivity(self):
        for r in load_csv(TABLES / "candidate_indicator_counts.csv"):
            counts = Counter(s["candidate_target_class"] for s in self.rows if s[r["indicator"]] == "1")
            self.assertEqual(sum(counts.values()), int(r["all_candidates"]))
            for t in range(1, 7):
                self.assertEqual(counts[str(t)], int(r[f"target_{t}"]))
        for field, expected in [("t38_river_nearest_dist_m", [5, 9, 19]), ("t38_river_nearest_utm32n_m", [5, 8, 16])]:
            self.assertEqual([sum(float(r[field]) <= d for r in self.rows) for d in [20, 50, 100]], expected)
        self.assertEqual(sum(int(r["t38_context_excluding_rice"]) for r in self.rows), 34)

    def test_blind_handoff_has_only_neutral_ids_and_correct_centres(self):
        worksheet = load_csv(TABLES / "blind_review_worksheet.csv")
        by_id = {r["t38_review_id"]: r for r in self.rows}
        self.assertEqual(len(worksheet), 150)
        self.assertEqual(len(by_id), 150)
        self.assertEqual([r["review_id"] for r in worksheet], sorted(by_id))
        project = Transformer.from_crs(4326, 6933, always_xy=True)
        for row in worksheet:
            self.assertRegex(row["review_id"], r"^OBU-\d{3}$")
            self.assertEqual({k for k, v in row.items() if v}, {"review_id", "longitude_wgs84", "latitude_wgs84"})
            point = by_id[row["review_id"]]
            xy = project.transform(float(row["longitude_wgs84"]), float(row["latitude_wgs84"]))
            np.testing.assert_allclose(xy, (float(point["x"]), float(point["y"])), atol=.01, rtol=0)


class InventoryTests(unittest.TestCase):
    def test_resume_rejects_same_size_substitution_without_rewriting_audit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            path = root / sources.SOURCE_DIR_REL / "test.pdf"
            path.parent.mkdir(parents=True)
            path.write_bytes(b"%PDF-1.7")
            spec = {"filename": path.name, "url": "https://example.org/test.pdf", "expected_size": 8}
            record = sources._file_record("test", root, path, spec)
            record.update(inspection=sources.inspect_file(path), downloaded_utc="2026-12-26T00:00:00Z")
            audit = root / sources.SOURCE_MANIFEST_REL
            payload = json.dumps({"files": {"test": record}})
            audit.write_text(payload, encoding="utf-8")
            path.write_bytes(b"%PDF-1.4")
            with patch.dict(sources.SOURCES, {"test": spec}), patch.object(sources, "download_parallel") as network:
                with self.assertRaisesRegex(ValueError, "sha256"):
                    sources.download_sources(root, keys=["test"])
                network.assert_not_called()
            self.assertEqual(audit.read_text(encoding="utf-8"), payload)

    def test_source_inventory_covers_all_acquisitions_and_terms(self):
        audit = load_json(sources.TRACKED_MANIFEST_REL)
        rows = load_csv(TABLES / "source_inventory.csv")
        self.assertEqual(len(rows), 11)
        self.assertEqual(sum(int(r["size_bytes"]) for r in rows), 1288128626)
        self.assertEqual(audit["registry"], sources.SOURCES)
        self.assertEqual({r["key"] for r in rows}, set(sources.SOURCES))
        self.assertEqual(sum(bool(r["published_md5"]) for r in rows), 4)
        for row in rows:
            item = audit["files"][row["key"]]
            self.assertEqual(row["sha256"], item["sha256"])
            self.assertRegex(row["sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(row["url"], item["source_url"])
            self.assertEqual(int(row["expected_size_bytes"]), item["bytes"])
            self.assertTrue(item["inspection"]["valid_container"])
            self.assertTrue(all(row[k] for k in ("licence", "publisher", "version", "citation", "downloaded_utc")))
            if row["published_md5"]:
                self.assertEqual(item["md5"], row["published_md5"])

    def test_inventory_hashes_every_delivered_file_and_ties_to_provenance(self):
        index = load_json(products.OUTPUT_MANIFEST_REL)
        results = {item["path"]: item for item in index["outputs"]}
        self.assertEqual(len(results), index["file_count"])
        self.assertEqual(sum(r["size_bytes"] for r in results.values()), index["total_bytes"])
        for rel, item in results.items():
            path = ROOT / rel
            self.assertIn(Path(rel).parts[0], ("docs", "pilot", "outputs"))
            self.assertEqual(path.stat().st_size, item["size_bytes"], rel)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), item["sha256"], rel)
        for directory in (core.OUT_MAP_DIR_REL, products.OUT_TABLE_DIR_REL, products.OUT_TIF_DIR_REL, products.OUT_GPKG_DIR_REL):
            files = {p.relative_to(ROOT).as_posix() for p in (ROOT / directory).iterdir() if p.is_file()}
            files.discard(products.OUTPUT_MANIFEST_REL)
            self.assertEqual(files, {rel for rel in results if rel.startswith(directory + "/")})
        audit = load_json(products.PROVENANCE_REL)
        results.pop(products.PROVENANCE_REL)
        self.assertEqual(results, {item["path"]: item for item in audit["outputs"]})
        self.assertFalse(audit["summary"]["candidate_assessment"]["fit_permitted"])
        self.assertEqual(audit["inputs"]["frozen_stack_inputs"]["inputs_checked"], 28)
        for key, count in [("dry_manifest_checks", 12), ("wet_manifest_checks", 38)]:
            checks = audit["inputs"][key]
            self.assertEqual(checks["before"], checks["after"])
            self.assertEqual(checks["after"]["outputs_matched"], count)
            self.assertTrue(checks["after"]["all_unchanged"])

    def test_coverage_configuration_is_not_a_national_model(self):
        cfg = load_json(products.NATIONAL_CONFIG_REL)
        coverage = cfg["worldcover_2021_v200_tiles"]
        tiles = {t["tile"] for t in coverage["required_for_nigeria"]}
        self.assertEqual(len(tiles), 17)
        self.assertEqual(coverage["acquired"], ["N06E006"])
        self.assertEqual(tiles - set(coverage["acquired"]), set(coverage["missing"]))
        self.assertTrue({"N03E000", "N03E012", "N12E000"}.isdisjoint(tiles))
        adm0 = ROOT / sources.SOURCE_DIR_REL / sources.SOURCES["nigeria_adm0"]["filename"]
        if adm0.is_file():
            country = shape(load_json(adm0)["features"][0]["geometry"])
            actual = {f"N{y:02d}E{x:03d}" for x in range(0, 15, 3) for y in range(3, 15, 3)
                      if country.intersection(box(x, y, x + 3, y + 3)).area > 0}
            self.assertEqual(tiles, actual)
        self.assertEqual(sum(cfg["glwd_v2"]["main_class_pixel_counts"].values()), 4333313)
        readiness = cfg["processing_readiness"]
        self.assertFalse(readiness["six_class_ecosystem_classification"]["ready"])
        self.assertFalse(readiness["observed_window_water"]["national_run_executed"])
        self.assertEqual(readiness["national_classification_run"], {"authorised": False, "executed": False})


class SpatialProductTests(unittest.TestCase):
    def test_frozen_layout_and_physical_ranges(self):
        rasters = list((ROOT / products.OUT_TIF_DIR_REL).glob("*.tif"))
        self.assertEqual(len(rasters), 8)
        for path in rasters:
            with rasterio.open(path) as ds:
                self.assertEqual(ds.shape, (575, 437))
                self.assertEqual(ds.transform, GRID)
                self.assertEqual(ds.crs.to_epsg(), 6933)
                self.assertEqual(ds.count, 2 if path.name == Path(products.TIF_OBSERVED_MARGIN).name else 1)
                self.assertTrue(all(ds.descriptions))
                self.assertEqual(ds.tags()["cell_id"], core.CELL_ID)
                self.assertTrue(np.isfinite(ds.read()).all())
        area = band(products.TIF_GLWD_AREA)
        self.assertTrue(((area >= 0) & (area <= 100)).all())
        distances = band(products.TIF_RIVER_DIST)
        mask = band(products.TIF_RIVER_MASK)
        self.assertEqual(set(np.unique(mask)), {0, 1})
        self.assertGreaterEqual(distances.min(), 0)
        self.assertLessEqual(distances[mask == 1].max(), 20 / np.sqrt(2) + .001)

    def test_observed_baseline_state_and_sensitivity_account_for_every_pixel(self):
        prior = load_json(t37.WATER_PROVENANCE_REL)
        audit = load_json(products.PROVENANCE_REL)["observed_water"]
        self.assertEqual(audit["threshold_sensitivity"], prior["threshold_sensitivity"])
        self.assertEqual(audit["near_threshold_counts"], prior["near_threshold_counts"])
        state, support = band(products.TIF_OBSERVED_STATE), band(products.TIF_OBSERVED_SUPPORT)
        for code, key in core.OBSERVED_STATE_NAMES.items():
            self.assertEqual(int((state == code).sum()), prior["counts"][key])
        if (ROOT / t37.OBSERVED_STATE_REL).exists():
            np.testing.assert_array_equal(state, band(t37.OBSERVED_STATE_REL))
        dry, wet = [band(products.TIF_OBSERVED_MARGIN, i) for i in (1, 2)]
        np.testing.assert_array_equal((dry < 0).astype("uint8") + 2 * (wet < 0), state)
        np.testing.assert_array_equal(np.minimum(abs(dry), abs(wet)) <= 1, support == 5)
        expected = {(0, 5): 4130, (0, 13): 221178, (1, 5): 2238, (1, 11): 1926,
                    (2, 5): 1698, (2, 12): 5626, (3, 5): 1409, (3, 10): 13070}
        rows = load_csv(TABLES / "observed_water_support_crosstab.csv")
        self.assertEqual({(int(r["observed_state_code"]), int(r["support_code"])): int(r["pixels"]) for r in rows}, expected)
        for (obs, sup), count in expected.items():
            self.assertEqual(int(((state == obs) & (support == sup)).sum()), count)

    def test_candidate_points_sample_the_delivered_rasters(self):
        rows = load_csv(products.CANDIDATES_OUT_REL)
        rc = tuple(np.array([int(r[k]) for r in rows]) for k in ("row", "col"))
        for rel, field in [(products.TIF_GLWD_CLASS, "t38_glwd_main_class"),
                           (products.TIF_WORLDCOVER, "t38_worldcover_2021_class"),
                           (products.TIF_OBSERVED_SUPPORT, "t38_observed_support_code"),
                           (products.TIF_OBSERVED_STATE, "t38_observed_state_code"),
                           (products.TIF_RIVER_DIST, "t38_river_nearest_dist_m")]:
            np.testing.assert_allclose(band(rel)[rc], [float(r[field]) for r in rows], atol=.001, rtol=0)
        overlap = load_csv(TABLES / "obu_context_overlap.csv")
        self.assertEqual(sum(int(r["grid_cells"]) for r in overlap), 251275)
        self.assertEqual(sum(int(r["candidate_centres"]) for r in overlap), 150)
        self.assertEqual(sum(int(r["candidate_centres"]) for r in overlap if r["glwd_main_code"] == "33"), 126)

    def test_geopackage_tables_and_reference_flags(self):
        db = sqlite3.connect((ROOT / products.GPKG_REL).as_uri() + "?mode=ro", uri=True)
        try:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            layers = dict(db.execute("SELECT table_name, srs_id FROM gpkg_geometry_columns"))
            self.assertEqual(set(layers), set(load_json(products.PROVENANCE_REL)["gpkg_layers"]))
            self.assertEqual(set(layers.values()), {6933})
            self.assertEqual(db.execute("SELECT count(*), sum(t38_verified_label), sum(t38_ind_target_context_support) "
                                        "FROM candidates_enriched_context_only").fetchone(), (150, 0, 5))
            self.assertEqual(db.execute("SELECT count(*) FROM riveratlas_obu").fetchone(), (28,))
            self.assertEqual(db.execute("SELECT count(*) FROM basinatlas_lev12_obu").fetchone(), (5,))
        finally:
            db.close()

    @unittest.skipUnless(find_spec("geopandas") and find_spec("pyogrio"), "optional vector readers not installed")
    def test_valid_geometry_and_lossless_polygon_roundtrip(self):
        import geopandas as gpd

        polygon_sources = {
            "glwd_v2_obu_main_class": (products.TIF_GLWD_CLASS, "class_id"),
            "worldcover_2021_obu_mode": (products.TIF_WORLDCOVER, "class_id"),
            "observed_water_state_polygons": (products.TIF_OBSERVED_STATE, "state_code"),
            "observed_water_support_polygons": (products.TIF_OBSERVED_SUPPORT, "support_code"),
        }
        for name in load_json(products.PROVENANCE_REL)["gpkg_layers"]:
            layer = gpd.read_file(ROOT / products.GPKG_REL, layer=name, engine="pyogrio")
            self.assertTrue(layer.is_valid.all() and not layer.is_empty.any(), name)
            self.assertEqual(layer.crs.to_epsg(), 6933)
            if name in polygon_sources:
                rel, column = polygon_sources[name]
                source = band(rel)
                restored = rasterize(zip(layer.geometry, layer[column]), out_shape=source.shape,
                                     transform=GRID, fill=254, dtype="uint8")
                np.testing.assert_array_equal(source, restored)
                np.testing.assert_array_equal(layer.area, layer["pixels"] * 400)

    def test_maps_are_four_full_size_png_pdf_pairs(self):
        audit = load_json(products.MAP_MANIFEST_REL)
        self.assertEqual({k[:5] for k in audit["maps"]}, {"map_A", "map_B", "map_C", "map_D"})
        self.assertFalse(audit["six_class_map_produced"])
        self.assertEqual(audit["labels_created"], 0)
        for sheet in audit["maps"].values():
            with Image.open(ROOT / sheet["png"]["path"]) as image:
                self.assertEqual(image.size, (4800, 3000))
                np.testing.assert_allclose(image.info["dpi"], (300, 300), atol=.01)
                image.verify()
            pdf = (ROOT / sheet["pdf"]["path"]).read_bytes()
            self.assertTrue(pdf.startswith(b"%PDF-") and pdf.rstrip().endswith(b"%%EOF"))


if __name__ == "__main__":
    unittest.main()
