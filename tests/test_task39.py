"""Offline Task 39 audit and QC exercises. All reader opinions are synthetic,
in memory only, and deliberately use no real candidate or external record ID.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import unittest
from collections import Counter
from importlib.util import find_spec
from unittest.mock import patch

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

from pilot.acquisition import task39_evidence as acq
from pilot.classification import task39_review as qc
from pilot.processing import task39_frame as f, task39_products as p


def synthetic(number=0, *, arm="probability"):
    r, c = 20 * (number // 21) + 5, 20 * (number % 21) + 5
    x, y = 799370 + 20 * c, 779970 - 20 * r
    return dict(blind_id=f"unit{number}", domain=f.DOMAIN, year=2018, cell_id=f.grid.CELL_ID,
                sample_id=f"synthetic-{number}", arm=arm, row=r, col=c, x=x, y=y,
                spatial_block=f"{r // 20}:{c // 20}", probability_arm_pi="0.005" if arm == "probability" else "")


def submission(site, cls=1):
    key = site["blind_id"]
    a = dict(blind_id=key, proposed_class=str(cls), alternative_class="other", evidence_ids=key,
             evidence_for="Synthetic test only", counterevidence="Test counterevidence",
             criteria_observed=";".join(qc.CRITERIA[cls]), interpretation_scale="1:2500", confidence="high",
             uncertainty="low", interpreter="Test reader A", interpretation_date_utc="2021-01-02",
             decision="include", reason="Synthetic contract test")
    b = dict(a, interpreter="Test reader B")
    release = dict(blind_id=key, action="accept", cluster_id="test-feature-"+key,
                   reviewer="Test auditor C", review_date_utc="2021-01-05", rationale="Synthetic test")
    evidence = dict(domain=f.DOMAIN, blind_id=key, evidence_id=key, observation_id="test-obs-"+key,
                    source_type="field_record", source_title="Test survey", publisher_or_observer="Test observer",
                    archive_locator="test:fixture:"+key, capture_date="2018-02-03", resolution_m="2", position_error_m="4",
                    licence="Synthetic test only", citation="Test survey "+key, rights_checked="yes",
                    independent_source="yes", footprint_confirmed="yes", lineage_id="test-lineage-"+key)
    return a, b, release, evidence


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.site = synthetic()
        self.a, self.b, self.release, self.evidence = submission(self.site)

    def assess(self, **kwargs):
        inputs = dict(primary=[self.a], secondary=[self.b], releases=[self.release], evidence_rows=[self.evidence])
        return qc.assess([self.site], **(inputs | kwargs))

    def test_proposal_alone_and_unsigned_agreement_do_not_count(self):
        for overrides in ({"secondary": []}, {"releases": []}, {"evidence_rows": []},
                          {"primary": [dict(self.a, confidence="medium")]},
                          {"primary": [dict(self.a, uncertainty="high")]},
                          {"primary": [dict(self.a, criteria_observed="confined_banks")]}):
            self.assertFalse(self.assess(**overrides)["accepted"])

    def test_complete_consensus_counts_only_as_unassigned_below_minima(self):
        result = self.assess()
        self.assertEqual(len(result["accepted"]), 1)
        self.assertEqual(result["accepted"][0]["partition"], "unassigned")
        self.assertEqual(result["accepted"][0]["water_permanence"], 255)
        self.assertFalse(result["model_rows"])
        self.assertFalse(result["reference_minimum_met"])

    def test_block_wrong_year_wrong_season_incomplete_licensing_and_coarse_evidence(self):
        for change in [dict(capture_date="2019-01-10"), dict(capture_date="2018-06-15"),
                       dict(capture_date="2018-02-30"), dict(licence=""), dict(rights_checked="no"),
                       dict(position_error_m="11"), dict(resolution_m="nan"), dict(footprint_confirmed="no"),
                       dict(source_type="higher_resolution_imagery_interpretation", resolution_m="5"),
                       dict(source_type="independent_hydrography_layer"), dict(domain="NGA:NATIONAL:2018")]:
            with self.subTest(change=change):
                self.assertFalse(self.assess(evidence_rows=[self.evidence | change])["accepted"])

    def test_comparison_layers_are_not_accepted_through_a_falsely_named_field_record(self):
        for source in ("Sentinel-2", "GLWD rice", "RiverATLAS", "WorldCover", "JRC", "Landsat 8", "CBERS",
                       "PALSAR-2", "Global Surface Water", "model prediction", "Task 38", "Dynamic World"):
            with self.subTest(source=source):
                self.assertFalse(self.assess(evidence_rows=[dict(self.evidence, source_title=source)])["accepted"])

    def test_independent_persons_and_review_chronology(self):
        for name in ("  test  ReAdEr a ", "AI assistant", "ChatGPT", "unknown", ""):
            self.assertFalse(self.assess(secondary=[dict(self.b, interpreter=name)])["accepted"])
        for change in (dict(reviewer=self.a["interpreter"]), dict(review_date_utc="2020-01-03")):
            self.assertFalse(self.assess(releases=[self.release | change])["accepted"])

    def test_conflicts_need_independent_adjudication_and_agreement(self):
        self.b.update(proposed_class="2", criteria_observed=";".join(qc.CRITERIA[2]))
        self.assertEqual(self.assess()["outcomes"][0]["reason"], "independent_adjudication_required")
        self.assertFalse(self.assess(adjudication=[self.a])["accepted"])
        result = self.assess(adjudication=[dict(self.b, interpreter="Test adjudicator")])
        self.assertEqual(result["accepted"][0]["ecosystem_class"], 2)
        self.assertEqual(result["outcomes"][0]["reason"], "adjudicated")

    def test_paired_evidence_is_required_for_vegetation_and_overbank_classes(self):
        for cls in (4, 5, 6):
            self.a, self.b, self.release, self.evidence = submission(self.site, cls)
            self.assertFalse(self.assess()["accepted"])
            self.a["evidence_ids"] = self.b["evidence_ids"] = "unit0;wet"
            other = dict(self.evidence, evidence_id="wet", observation_id="visit-wet", capture_date="2018-09-12")
            self.assertEqual(len(self.assess(evidence_rows=[self.evidence, other])["accepted"]), 1)

    def test_rejection_and_zero_yield_trigger_a_source_change(self):
        self.a.update(decision="exclude", proposed_class="")
        self.b.update(decision="exclude", proposed_class="")
        self.release["action"] = "reject"
        result = self.assess()
        self.assertEqual(result["decisions"], {"rejected": 1})
        self.assertEqual(result["counts"][0]["target_review_opportunities"], "source_change_required")
        self.assertFalse(result["accepted"])

    def test_site_identity_and_geometry_are_canonical(self):
        for other in (dict(synthetic(1), x=1), dict(synthetic(1), domain="other"),
                      dict(synthetic(), blind_id="different", sample_id="dup")):
            with self.assertRaises(ValueError):
                qc.assess([self.site, other])
        with self.assertRaises(ValueError):
            self.assess(primary=[self.a, self.a])
        with self.assertRaises(ValueError):
            self.assess(secondary=[dict(self.b, blind_id="foreign")])

    def test_shared_field_observation_withholds_both_rows(self):
        second = synthetic(1)
        a, b, r, e = submission(second)
        e["observation_id"] = self.evidence["observation_id"]
        result = qc.assess([self.site, second], [self.a, a], [self.b, b], [], [self.release, r], [self.evidence, e])
        self.assertEqual(result["decisions"], {"unresolved": 2})
        self.assertEqual({s["reason"] for s in result["outcomes"]}, {"shared_ground_observation"})

    def test_buffered_split_in_memory_drops_targeted_validation_and_blocks_shared_lineage(self):
        # One invented point per block. Exercise the actual frozen partition,
        # including buffer losses, without producing any research files.
        records = []
        for n in range(525):
            site = synthetic(n)
            cls = n % 6 + 1
            a, b, r, e = submission(site, cls)
            a["evidence_ids"] = b["evidence_ids"] = f"unit{n};wet{n}"
            wet = dict(e, evidence_id=f"wet{n}", observation_id=f"wet-visit-{n}", capture_date="2018-08-01")
            records.append(qc.assess([site], [a], [b], [], [r], [e, wet])["accepted"][0])
        self.assertEqual(qc._partition(records), "buffered_split_checked")
        partitions = {r["partition"] for r in records}
        self.assertEqual(partitions, {"train", "validation", "buffer"})
        val = next(r for r in records if r["partition"] == "validation")
        train = next(r for r in records if r["partition"] == "train")
        val["arm"] = "enrichment"
        self.assertEqual(qc._partition(records), "buffered_split_checked")
        self.assertEqual(val["partition"], "excluded")
        val["arm"] = "probability"
        val["lineage_ids"] = train["lineage_ids"]
        self.assertEqual(qc._partition(records), "source_lineage_leakage")
        val["cluster_id"] = train["cluster_id"]
        self.assertEqual(qc._partition(records), "feature_cluster_leakage")


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sites = f.read_csv(f.OUT / "candidate_frame.csv")
        cls.original = f.read_csv(f.OUT / "legacy_150_assessment.csv")
        cls.audit = f.read_json(f.AUDIT)

    def test_frozen_register_preserved_and_all_six_classes_examined(self):
        frozen = f.read_csv(f.ROOT / f.t38.CANDIDATES_OUT_REL)
        self.assertEqual([{k: s[k] for k in frozen[0]} for s in self.original], frozen)
        self.assertEqual(len({s["t39_image_observation"] for s in self.original}), 150)
        self.assertTrue(all(s["t39_status"] == "unresolved" and not s["interpreter"] and s["t39_accepted"] == "0"
                            and not s["t39_proposed_class"] and s["t39_open_question"] for s in self.original))
        checks = f.read_csv(f.OUT / "six_class_review.csv")
        self.assertEqual(len(checks), 900)
        self.assertEqual({(s["candidate_id"], int(s["class_examined"])) for s in checks},
                         {(s["candidate_id"], k) for s in frozen for k in range(1, 7)})

    def test_selection_probabilities_and_physical_support(self):
        self.assertEqual(len({(r["row"], r["col"]) for r in self.sites}), 1810)
        self.assertEqual(len({r["blind_id"] for r in self.sites}), 1810)
        self.assertEqual(Counter(r["arm"] for r in self.sites), {"legacy": 150, "probability": 1276, "enrichment": 384})
        probability = [s for s in self.sites if s["arm"] == "probability"]
        self.assertEqual(set(Counter(s["spatial_block"] for s in probability).values()), {2})
        self.assertEqual(sum(float(s["probability_arm_weight"]) for s in probability), 251125)
        xy = np.array([(float(r["x"]), float(r["y"])) for r in self.sites])
        distances = cKDTree(xy).query(xy, k=2)[0][:, 1]
        for site, dist in zip(self.sites, distances):
            if site["arm"] == "enrichment":
                self.assertGreaterEqual(dist, 120)
                self.assertFalse(site["probability_arm_pi"])
                self.assertEqual(site["paired_t1"], "1")
            self.assertAlmostEqual(float(site["nearest_other_site_grid_m"]), dist, places=2)

    def test_probability_arm_redraw_including_partial_edge_blocks(self):
        occupied = np.zeros(f.SHAPE, dtype=bool)
        for s in self.original:
            occupied[int(s["row"]), int(s["col"])] = True
        drawn = f._probability(occupied, f.SEED)
        delivered = [s for s in self.sites if s["arm"] == "probability"]
        self.assertEqual([(r, c) for r, c, *_ in drawn], [(int(s["row"]), int(s["col"])) for s in delivered])
        self.assertGreater(float(delivered[-1]["probability_arm_pi"]), .005)
        self.assertTrue(all(not s["legacy_target"] for s in self.sites if s["arm"] != "legacy"))

    def test_no_prior_targets_or_diagnostics_on_blind_hand_off(self):
        blind = f.read_csv(f.OUT / "blind/interpretation_worksheet.csv")
        self.assertEqual({r["blind_id"] for r in blind}, {r["blind_id"] for r in self.sites})
        self.assertTrue(all(not r["decision"] and not r["proposed_class"] and not r["interpreter"] for r in blind))
        text = (f.OUT / "desk/records.js").read_text(encoding="utf-8")
        data = json.loads(text.removeprefix("window.OBU39=").strip().removesuffix(";"))
        self.assertEqual(sum(s["batch"] == 1 for s in data["sites"]), 150)
        self.assertEqual(len(data["images"]), 22)
        for s in (text, str(blind[0])):
            for key in ("candidate_target_class", "T37-B", "osm_bank", "t38_obs", "legacy_target", "planned_partition", "t39_issue"):
                self.assertNotIn(key, s)

    def test_native_observations_are_traceable_and_masked_values_stay_blank(self):
        rows = f.read_csv(f.OUT / "legacy_native_observations.csv")
        self.assertEqual(len(rows), 2400)
        self.assertEqual(Counter(s["capture_date"] for s in rows if s["key"] == "ALOS"), {"2018-08-01": 116, "2018-08-29": 34})
        winners = {(s["review_id"], s["key"]) for s in rows if s["role"] == "panel"}
        self.assertEqual(len(winners), 229)
        for row in rows:
            if row["role"] == "screened_out":
                self.assertTrue(not row["red_sr"] and not row["nir_sr"] and not row["swir1_sr"])
            if row["role"] == "panel":
                self.assertTrue(row["scene"].endswith("_T1"))
                self.assertIn(row["capture_date"][5:7], ("01", "02", "03", "07", "08", "09", "10"))
        self.assertEqual(sum(int(r["t39_paired_t1"]) for r in self.original), 87)

    def test_quality_rule_does_not_use_the_landsat_water_bit(self):
        bits = np.array([0, 128, 64, 192, 1, 2, 4, 8, 16, 32, 512, 32768], dtype=np.uint16)
        np.testing.assert_array_equal(acq.qa_clear(bits, True), [True] * 4 + [False] * 8)

    def test_acquisition_captures_and_integrity(self):
        sources = f.read_csv(p.SOURCES)
        self.assertTrue(all(all(r.values()) and None not in r for r in sources))
        manifest = f.read_json(p.CATALOGUE)
        self.assertEqual(len(manifest["records"]), 197)
        self.assertEqual(len([r for r in manifest["records"] if "band" in r]), 160)
        for r in manifest["records"]:
            self.assertNotIn("sig=", r["url"].lower())
            self.assertIn(r["source_id"], {s["source_id"] for s in sources})
            if "band" in r:
                self.assertEqual(sum(b - a for a, b in r["ranges_start_stop"]), r["bytes_read"])
                self.assertLessEqual(r["bytes_read"], r["object_bytes"])
        inv = f.read_csv(f.OUT / "scene_inventory.csv")
        self.assertEqual(len([s for s in inv if s["screening"] == "reject_image_quality"]), 4)
        for r in inv:
            if r["scene"].startswith("CBERS"):
                self.assertNotEqual(r["capture"][:10], r["reception_cbers"][:10])
        self.assertEqual(len(f.read_csv(f.OUT / "landsat_2018_qa.csv")), 46)

    @unittest.skipUnless((acq.RAW / "catalogue/landsat_stac.json").exists(), "native windows stay outside Git")
    def test_native_cache_hashes_and_xml_dates_offline(self):
        with patch.object(acq, "_get", side_effect=AssertionError("unexpected network")):
            # source_id is added to the published inventory as a foreign key
            # to the licence table, not written into the per-download receipts.
            inventory = f.read_json(p.CATALOGUE)["records"]
            expected = {r["local"]["path"]: {k: v for k, v in r.items() if k != "source_id"} for r in inventory}
            cached = acq.verify_cache()
            self.assertEqual(len(cached), len(expected))
            for raw in cached:
                self.assertEqual(raw, expected[raw["local"]["path"]])
            scenes = acq.cbers_items()
            self.assertEqual({b["capture"][:10] for s in scenes for b in s["bands"].values()},
                             {"2018-03-20", "2018-08-20", "2018-10-14"})
            self.assertEqual(len(acq.landsat_items()), 46)
            self.assertEqual(len(acq.osm_roads()), 31)
            banks = acq.osm_cross_river()
            self.assertEqual(banks["2018-12-31"], banks["2017-12-31"])

    def test_geopackage_and_display_images(self):
        for path, tables in ((p.GPKG, {"candidate_frame": 1810, "legacy_assessment": 150, "sampling_blocks": 638}),
                             (p.BLIND_GPKG, {"blind_centres": 1810, "sample_footprints": 1810})):
            db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
            try:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
                layers = dict(db.execute("SELECT table_name,srs_id FROM gpkg_geometry_columns"))
                self.assertEqual(set(layers.values()), {6933})
                for table, n in tables.items():
                    self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone(), (n,))
                if path == p.BLIND_GPKG:
                    self.assertEqual(set(layers), set(tables))
            finally:
                db.close()
        self.assertEqual(len(list((f.OUT / "panels").glob("plate_*.jpg"))), 15)
        for path in (f.OUT / "desk/images").glob("*.jpg"):
            with Image.open(path) as img:
                self.assertGreater(img.width, 350)
                img.verify()
            self.assertEqual(len(path.with_suffix(".jgw").read_text().splitlines()), 6)

    @unittest.skipUnless(find_spec("geopandas") and find_spec("pyogrio"), "optional vector readers")
    def test_spatial_handoff_matches_original_centres_and_cell_area(self):
        import geopandas as gpd
        for package in (p.GPKG, p.BLIND_GPKG):
            for name in gpd.list_layers(package).name:
                layer = gpd.read_file(package, layer=name)
                self.assertTrue(layer.is_valid.all() and not layer.is_empty.any())
                if name == "sample_footprints":
                    np.testing.assert_array_equal(layer.geometry.area, 400.)
                    by_id = {s["blind_id"]: s for s in self.sites}
                    for row in layer.itertuples():
                        site = by_id[row.blind_id]
                        self.assertEqual(row.geometry.centroid.coords[0], (float(site["x"]), float(site["y"])))

    def test_output_inventory_and_empty_research_release(self):
        records = self.audit["products"]
        self.assertEqual(len({r["path"] for r in records}), self.audit["product_count_excluding_self"])
        self.assertEqual(sum(r["size_bytes"] for r in records), self.audit["bytes_excluding_self"])
        for rec in records:
            data = (f.ROOT / rec["path"]).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), rec["sha256"], rec["path"])
            self.assertEqual(len(data), rec["size_bytes"])
        release = f.OUT / "release"
        summary = f.read_json(release / "quality_summary.json")
        self.assertEqual(summary["decisions"], {"unresolved": 150, "queued": 1660})
        self.assertFalse(summary["reference_minimum_met"])
        self.assertFalse(summary["classifier_fitted"])
        self.assertFalse(f.read_csv(release / "accepted_reference.csv"))
        self.assertFalse(f.read_csv(release / "model_development_validation.csv"))


if __name__ == "__main__":
    unittest.main()
