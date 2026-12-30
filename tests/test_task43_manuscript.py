"""Task 43 validation: manuscript completeness, source fidelity and claim gate.

These tests use only files inside the repository and no absolute paths. They
verify the delivered manuscript, claim-evidence ledger, figure/table register
and readiness gate against the committed Task 38-42 source products.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = ROOT / "docs/manuscript/nigeria_freshwater_dynamics_2018_2025_manuscript.md"
LEDGER = ROOT / "docs/manuscript/claim_evidence_ledger.csv"
REGISTER = ROOT / "docs/manuscript/figure_table_register.csv"
GATE = ROOT / "docs/reports/task43_final_scientific_readiness_and_manuscript_gate.md"

T38 = ROOT / "outputs/tables/PILOT-OBU-2018-TASK38"
T41 = ROOT / "outputs/tables/PILOT-OBU-2018-TASK41"
T42 = ROOT / "outputs/tables/PILOT-OBU-2018-TASK42"
T39_RELEASE = ROOT / "outputs/reference/PILOT-OBU-2018-TASK39/release"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def num(value: str) -> float:
    return float(value)


def uminus(text: str) -> str:
    return text.replace("-", "\u2212")


class Task43ManuscriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = MANUSCRIPT.read_text(encoding="utf-8")
        cls.lines = cls.text.splitlines()
        cls.body = cls.text.split("## References", 1)[0]
        cls.refs_block = cls.text.split("## References", 1)[1].split("## Figure captions", 1)[0]
        cls.ref_entries = [
            line.strip()
            for line in cls.refs_block.splitlines()
            if line.strip() and line.strip() != "---"
        ]
        cls.ledger = read_csv(LEDGER)
        cls.register = read_csv(REGISTER)
        cls.gate = GATE.read_text(encoding="utf-8")

    # ------------------------------------------------------------------ structure
    def test_required_sections_and_keywords(self) -> None:
        required = [
            "## Abstract",
            "**Keywords:**",
            "## 1. Introduction",
            "## 2. Study Area",
            "## 3. Data",
            "## 4. Methods",
            "## 5. Results",
            "## 6. Discussion",
            "## 7. Limitations",
            "## 8. Conclusion",
            "## Data availability",
            "## Code availability",
            "## Declarations",
            "## References",
            "## Figure captions",
        ]
        for heading in required:
            self.assertIn(heading, self.text, f"missing required section: {heading}")
        self.assertTrue(
            self.lines[0].startswith(
                "# Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland Freshwater Ecosystems in Nigeria (2018\u20132025)"
            )
        )
        for keyword in [
            "inland freshwater ecosystems",
            "Nigeria",
            "wetlands",
            "rivers and streams",
            "floodplains",
            "Sentinel-1",
            "Sentinel-2",
            "reference sampling",
            "exploratory classification",
            "reproducibility",
        ]:
            self.assertIn(keyword, self.text.split("## 1. Introduction", 1)[0])
        # Substantive first draft, not an outline.
        self.assertGreater(len(self.text), 80000)
        self.assertGreater(len(self.lines), 500)

    def test_status_and_readiness_statements(self) -> None:
        lowered = self.text.lower()
        self.assertIn("0 independently accepted references and 0 independent validation sites", self.text)
        self.assertIn("the national 2018\u20132025 objectives were not executed", lowered)
        self.assertIn("none of the three national objectives has been completed", lowered)
        self.assertIn("internal scientific review draft", lowered)
        self.assertIn("not submission-ready", lowered)
        self.assertIn("as a validated freshwater ecosystem map", lowered)
        self.assertIn("no causal or correlational pressure effect is estimated", lowered)
        self.assertIn("observed water is not an ecosystem class", lowered)
        self.assertIn("weak-label exploratory", lowered)
        self.assertIn("provisional ai-assisted labels", lowered)
        self.assertIn("public release", lowered)

    # ------------------------------------------------------- prohibited claims
    def test_no_unsupported_accuracy_national_or_causal_claims(self) -> None:
        lowered = self.text.lower()
        forbidden = [
            "96.55% accuracy",
            "96.75% accuracy",
            "accuracy of 96.55",
            "accuracy of 96.75",
            "overall accuracy of",
            "overall accuracy was",
            "validation accuracy",
            "validated accuracy",
            "achieved an accuracy",
            "accuracy of 28/28",
            "28/28 accuracy",
            "is a validated six-class map",
            "provides a validated six-class",
            "we present a validated",
            "national classification was completed",
            "completed the national 2018",
            "national 2018\u20132025 objectives were achieved",
            "we mapped nigeria",
            "national trend was",
            "caused by",
            "proves that",
            "confirmed that",
            "ground truth",
            "reference labels were obtained",
        ]
        for phrase in forbidden:
            self.assertNotIn(phrase, lowered, f"prohibited claim phrase present: {phrase}")
        # "national map was produced" may appear only in an explicit negation.
        for match in re.finditer(r"national map was produced", lowered):
            prefix = lowered[max(0, match.start() - 220):match.start()]
            self.assertIn("no national", prefix, "national map claimed as produced")
        # Every occurrence of "accuracy" must be negated, methodological, or about a cited paper.
        allowed_context = (
            "not accuracy",
            "not scientific accuracy",
            "not independent validation or accuracy",
            "no accuracy",
            "accuracy assessment",
            "accuracy and area",
            "accuracy statistic",
            "accuracy estimates",
            "valid accuracy",
            "accuracy can vary",
            "assessing accuracy",
            "accuracy of land change",
            "thematic map accuracy",
            "test accuracy",
            "model accuracy",
            "accuracy and area statements",
            "accuracy, precision",
            "overall accuracy, user's accuracy",
            "accuracy and area without bias",
            "accuracy, class areas",
            "accuracy against reality",
            "accuracy claim",
            "accuracy-assessed",
            "accuracy estimate",
            "accuracy reference",
            "scientific accuracy",
            "thematic map",
            "classification accuracy assessment",
        )
        for i, line in enumerate(self.lines, 1):
            if "accuracy" not in line.lower():
                continue
            if line.startswith(("Chaaban", "Dong", "Olofsson", "Stehman")):
                # Reference-list titles.
                continue
            context = line.lower()
            if not any(token in context for token in allowed_context):
                # Allow a sentence to carry its own negation anywhere on the line.
                if not any(
                    neg in context
                    for neg in (" not ", "no ", "cannot", "never", "without", "rather than", "only as")
                ):
                    self.fail(f"line {i} mentions accuracy without a limiting/negating context: {line[:160]}")

    def test_weak_label_agreement_labelled_as_not_accuracy(self) -> None:
        for token in ["168/174", "119/123", "96.55%", "96.75%"]:
            self.assertIn(token, self.text)
        section = self.text.split("### 5.7 Weak-label exploratory models", 1)[1].split("### 5.8", 1)[0]
        self.assertIn("weak-label agreement", section.lower())
        self.assertIn("not accuracy, not validation and not generalisation estimates", section.lower())
        table9 = self.text.split("**Table 9.", 1)[1].split("### 5.8", 1)[0]
        self.assertIn("not independent validation and not accuracy", table9.lower())
        self.assertIn("Holdout agreement with provisional labels | 28/28", self.text)
        self.assertIn("agreement check only", self.text.lower())

    # ---------------------------------------------------- v3: figures & tables
    def test_figure_register_matches_manuscript_and_disk(self) -> None:
        self.assertEqual(len(self.register), 21)
        figures = [r for r in self.register if r["item_type"] == "figure"]
        tables = [r for r in self.register if r["item_type"] == "table"]
        self.assertEqual(len(figures), 11)
        self.assertEqual(len(tables), 10)
        self.assertEqual(
            [r["label"] for r in figures],
            ["Figure 1", "Figure 2", "Figure 3", "Figure 4", "Figure 5", "Figure 6", "Figure 7", "Figure 8", "Figure 9", "Figure 10", "Figure S1"],
        )
        self.assertEqual([r["label"] for r in tables], [f"Table {i}" for i in range(1, 11)])

        for row in figures:
            label = row["label"]
            self.assertIn(f"**{label}.**", self.text, f"caption missing for {label}")
            self.assertTrue(row["asset_png"] and row["asset_pdf"], f"asset missing for {label}")
            for kind in ("png", "pdf"):
                rel = row[f"asset_{kind}"]
                self.assertFalse(Path(rel).is_absolute(), rel)
                self.assertNotIn("\\", rel)
                asset = ROOT / rel
                self.assertTrue(asset.is_file(), f"registered asset missing on disk: {rel}")
                data = asset.read_bytes()
                self.assertEqual(int(row[f"bytes_{kind}"]), len(data), f"byte size mismatch for {rel}")
                digest = hashlib.sha256(data).hexdigest()
                self.assertEqual(row[f"sha256_{kind}"], digest, f"SHA-256 mismatch for {rel}")
                # The manuscript caption links to the same relative asset.
                self.assertIn(rel, self.text, f"manuscript does not link registered asset {rel}")
            self.assertTrue(row["source_task"].startswith(("Task 26", "Task 38", "Task 41", "Task 42")), row["source_task"])

        # All Markdown links in the manuscript resolve to repository files.
        links = re.findall(r"\]\(([^)]+)\)", self.text)
        self.assertGreater(len(links), 20)
        for link in links:
            self.assertFalse(link.startswith(("http://", "https://", "#")), link)
            self.assertFalse(Path(link).is_absolute(), link)
            target = (MANUSCRIPT.parent / link).resolve()
            self.assertTrue(target.is_file(), f"broken manuscript link: {link}")

    def test_tables_present_and_registered(self) -> None:
        for i in range(1, 11):
            self.assertIn(f"**Table {i}.", self.text, f"Table {i} heading missing")
        table_rows = [r for r in self.register if r["item_type"] == "table"]
        for row in table_rows:
            self.assertIn(f"**{row['label']}.", self.text)
            self.assertTrue(row["title_or_caption"].strip())
            self.assertFalse(row["asset_png"])
            self.assertFalse(row["asset_pdf"])
        # Table 6 must report zero accepted references and zero validation sites.
        table6 = self.text.split("**Table 6.", 1)[1].split("### 5.5", 1)[0]
        self.assertIn("**0**", table6)
        self.assertIn("Independently accepted reference labels", table6)
        self.assertIn("Independent validation sites", table6)

    # --------------------------------------------------------- ledger checks
    def test_ledger_structure_and_sources(self) -> None:
        self.assertGreaterEqual(len(self.ledger), 87)
        ids = [r["claim_id"] for r in self.ledger]
        self.assertEqual(len(ids), len(set(ids)), "duplicate claim_id in ledger")
        allowed_status = {"verified_source_match", "qualitative_source_supported", "derived_arithmetic_from_source"}
        required_cols = {
            "claim_id", "manuscript_section", "item", "claim", "manuscript_value",
            "source_file", "source_locator", "source_value", "status", "notes",
        }
        self.assertEqual(set(self.ledger[0].keys()), required_cols)
        for row in self.ledger:
            self.assertIn(row["status"], allowed_status, row["claim_id"])
            self.assertTrue(row["claim"].strip(), row["claim_id"])
            self.assertTrue(row["manuscript_value"].strip(), row["claim_id"])
            self.assertTrue(row["source_locator"].strip(), row["claim_id"])
            self.assertTrue(row["source_value"].strip(), row["claim_id"])
            rel = row["source_file"]
            self.assertFalse(Path(rel).is_absolute(), rel)
            self.assertNotIn("\\", rel)
            self.assertTrue((ROOT / rel).is_file(), f"ledger source missing: {rel}")
        # Required key claims are present and flagged.
        by_id = {r["claim_id"]: r for r in self.ledger}
        for claim_id in ["S01", "S02", "R01", "R02", "R03", "O01", "O02", "O03", "W01", "W03", "W05", "P05", "P07", "C02", "C04", "C06", "M02", "M07", "M09", "X01", "I01", "I04"]:
            self.assertIn(claim_id, by_id)
        self.assertEqual(by_id["R01"]["manuscript_value"], "0 accepted labels; 0 independent validation sites")
        self.assertIn("not accuracy", by_id["P07"]["manuscript_value"].lower())
        self.assertIn("weak holdout label agreement only", by_id["M02"]["source_value"].lower())
        # Ledger values must agree with direct source reads for a set of pinned rows.
        self.assertEqual(by_id["S03"]["manuscript_value"], "912,722.24 km2")
        self.assertIn("55,833 px; 22.22%", by_id["W01"]["manuscript_value"])
        self.assertEqual(by_id["C04"]["manuscript_value"].split(";")[0].strip(), "129 / 81 / 48")
        self.assertIn("221,954/16,308/83/311/5,741/5,844/1,034", by_id["M07"]["manuscript_value"])
        self.assertIn("168/174 = 96.55%", by_id["M02"]["manuscript_value"])
        self.assertIn("119/123 = 96.75%", by_id["M02"]["manuscript_value"])

    def test_ledger_has_no_absolute_private_or_forbidden_content(self) -> None:
        checked = {
            "manuscript": self.text,
            "ledger": LEDGER.read_text(encoding="utf-8"),
            "register": REGISTER.read_text(encoding="utf-8"),
            "gate": self.gate,
        }
        for name, content in checked.items():
            self.assertIsNone(re.search(r"[A-Za-z]:\\\\", content), f"absolute Windows path in {name}")
            self.assertNotIn("/Users/", content, name)
            self.assertNotIn("/home/", content, name)
            self.assertNotIn("result-of-blind", content, name)
            self.assertNotIn(".docx", content, name)
            self.assertNotIn("R0001", content, name)
            self.assertNotIn("R0008", content, name)
            self.assertNotIn("R0019", content, name)
            self.assertNotIn("R0023", content, name)
            self.assertNotIn("data/private", content, name)

    # ---------------------------------------------- pinned source numbers
    def test_observed_water_numbers_match_source(self) -> None:
        metrics = {r["metric"]: r for r in read_csv(T38 / "observed_water_summary_metrics.csv")}
        self.assertEqual(int(metrics["grid_pixels"]["value"]), 251275)
        dry, wet = metrics["dry_water_observed"], metrics["wet_water_observed"]
        self.assertEqual((int(dry["value"]), dry["percent_of_aoi"]), (18643, "7.42"))
        self.assertEqual((int(wet["value"]), wet["percent_of_aoi"]), (21803, "8.68"))
        net = metrics["net_wet_minus_dry_pixels"]
        self.assertEqual(int(net["value"]), 3160)
        self.assertIn("+3,160", self.text)
        self.assertIn("+16.95%", self.text)
        self.assertIn(metrics["net_wet_minus_dry_percent_of_dry_water"]["percent_of_aoi"] + "%", self.text)

        states = {r["state_code"]: r for r in read_csv(T38 / "observed_water_state_counts.csv")}
        expected = {"0": "225,308", "1": "4,164", "2": "7,324", "3": "14,479"}
        for code, formatted in expected.items():
            row = states[code]
            self.assertEqual(f"{int(row['pixels']):,}", formatted)
            self.assertIn(formatted, self.text)
            self.assertIn(f"{num(row['percent_aoi']):.2f}", self.text)
            self.assertIn(f"{num(row['area_km2']):.4f}", self.text)
        self.assertIn("Insufficient radar support | 0", self.text)

        # Threshold sweep.
        sweep = {
            int(float(r["threshold_db"])): int(r["net_wet_minus_dry_pixels"])
            for r in read_csv(T38 / "observed_water_threshold_sensitivity.csv")
            if float(r["threshold_db"]).is_integer()
        }
        for threshold in (-22, -19, -18, -17, -16, -14):
            self.assertIn(threshold, sweep)
            value = sweep[threshold]
            rendered = (f"+{value:,}" if value > 0 else uminus(f"{value:,}"))
            self.assertIn(rendered, self.text, f"threshold {threshold} net value {rendered} missing")

        support = {r["support_code"]: r for r in read_csv(T38 / "observed_water_support_counts.csv")}
        near = support["5"]
        self.assertEqual((int(near["pixels"]), near["percent_aoi"], near["area_km2"]), (9475, "3.77", "3.7900"))
        self.assertIn("9,475", self.text)
        self.assertIn("3.7900", self.text)
        crosstab = {(r["observed_state_code"], r["support_code"]): r for r in read_csv(T38 / "observed_water_support_crosstab.csv")}
        self.assertEqual(crosstab[("1", "5")]["percent_of_observed_state"], "53.75")
        self.assertEqual(crosstab[("2", "5")]["percent_of_observed_state"], "23.18")
        self.assertIn("53.75%", self.text)
        self.assertIn("23.18%", self.text)

    def test_reference_status_numbers_match_source(self) -> None:
        rows = read_csv(T39_RELEASE / "class_counts.csv")
        self.assertEqual(len(rows), 6)
        self.assertEqual({int(r["class_code"]) for r in rows}, {1, 2, 3, 4, 5, 6})
        for row in rows:
            self.assertEqual(row["accepted"], "0")
            self.assertEqual(row["train"], "0")
            self.assertEqual(row["validation"], "0")
            self.assertEqual(row["minimum_met"], "False")
        quality = json.loads((T39_RELEASE / "quality_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(quality["split"], "no_accepted_records")
        self.assertEqual(quality["decisions"]["unresolved"], 150)
        self.assertEqual(quality["decisions"]["queued"], 1660)
        self.assertFalse(quality["reference_minimum_met"])
        self.assertFalse(quality["classifier_fitted"])
        self.assertIn("150 unresolved original sites and 1,660 queued sites", self.text)
        self.assertIn("0 accepted labels", self.text)
        # Local private intake: counts only, no site identifiers in Task 43 files.
        task41_report = (ROOT / "docs/reports/task41_exploratory_model_training.md").read_text(encoding="utf-8")
        self.assertIn("accepted = 0", task41_report)
        self.assertIn("unresolved = **151**", task41_report)
        self.assertIn("queued = **1,659**", task41_report)
        self.assertIn("151 sites remained unresolved and 1,659 remained queued", self.text)
        frame = read_csv(ROOT / "outputs/reference/PILOT-OBU-2018-TASK39/candidate_frame.csv")
        self.assertEqual(len(frame), 1810)
        self.assertIn("1,810", self.text)

    def test_task41_numbers_match_source(self) -> None:
        areas = {r["code"]: r for r in read_csv(T41 / "task41_class_area_summary.csv")}
        self.assertEqual(set(areas), {"1", "0", "255"})
        self.assertEqual(int(areas["1"]["pixels"]), 22102)
        self.assertEqual(areas["1"]["area_km2"], "8.840800")
        self.assertEqual(f"{num(areas['1']['fraction_of_valid_support']) * 100:.2f}%", "8.83%")
        self.assertEqual(int(areas["0"]["pixels"]), 228139)
        self.assertEqual(areas["0"]["area_km2"], "91.255600")
        self.assertEqual(int(areas["255"]["pixels"]), 1034)
        self.assertEqual(areas["255"]["area_km2"], "0.413600")
        for token in ["22,102", "8.8408", "8.83%", "228,139", "91.2556", "1,034", "0.4136"]:
            self.assertIn(token, self.text)

        split = {r["zone"]: r for r in read_csv(T41 / "task41_spatial_split_summary.csv")}
        self.assertEqual((split["train"]["total"], split["train"]["class_1_count"], split["train"]["background_count"]), ("83", "42", "41"))
        self.assertEqual((split["buffer"]["total"], split["buffer"]["class_1_count"]), ("9", "0"))
        self.assertEqual((split["holdout"]["total"], split["holdout"]["class_1_count"], split["holdout"]["background_count"]), ("28", "9", "19"))
        self.assertEqual(split["holdout"]["class_6_medium_count"], "0")
        self.assertIn("83 labels to training (42 class 1, 41 background)", self.text)
        self.assertIn("28 labels to the southern holdout (9 class 1, 19 background)", self.text)

        sens = {num(r["threshold"]): int(r["class1_pixels"]) for r in read_csv(T41 / "task41_probability_threshold_sensitivity.csv")}
        self.assertEqual([sens[t] for t in (0.5, 0.6, 0.7, 0.8, 0.9)], [22102, 21096, 20552, 19816, 17175])
        for value in [22102, 21096, 20552, 19816, 17175]:
            self.assertIn(f"{value:,}", self.text)

        importance = {r["feature"]: num(r["impurity_importance"]) for r in read_csv(T41 / "task41_feature_importance.csv")}
        self.assertEqual(max(importance, key=importance.get), "NDVI")
        self.assertEqual(importance["elevation_m"], 0.1943263083)
        self.assertEqual(importance["NDWI"], 0.1303254303)
        self.assertEqual(importance["slope_deg"], 0.1077328533)
        for token in ["NDVI (0.200285)", "elevation (0.194326)", "NDWI (0.130325)", "slope (0.107733)"]:
            self.assertIn(token, self.text)

        confidence = {r["threshold_name"]: r for r in read_csv(T41 / "task41_confidence_threshold_sensitivity.csv")}
        self.assertEqual(confidence["high_only_ge_0.90"]["total_labels"], "122")
        self.assertEqual(confidence["medium_inclusive_ge_0.70"]["total_labels"], "126")
        self.assertEqual(confidence["medium_inclusive_ge_0.70"]["class_6_labels"], "4")
        self.assertIn("High 122", self.text)
        self.assertIn("Medium 4", self.text)
        self.assertIn("53 class-1 High", self.text)
        self.assertIn("69 background High", self.text)

    def test_task41_audit_and_provenance(self) -> None:
        audit = json.loads((T41 / "task41_feature_audit.json").read_text(encoding="utf-8"))
        ff = audit["feature_frame"]
        validity = ff["validity_summary"]
        self.assertEqual(validity["grid_pixels"], 251275)
        self.assertEqual(validity["value_invalid_pixels"], 362)
        self.assertEqual(validity["support_invalid_pixels"], 691)
        self.assertEqual(validity["overlap_value_and_support_invalid_pixels"], 19)
        self.assertEqual(validity["withheld_pixels"], 1034)
        self.assertEqual(validity["combined_valid_pixels"], 250241)
        self.assertEqual(validity["optical_support_sufficient_pixels"], 250584)
        self.assertEqual(validity["radar_support_sufficient_pixels"], 251275)
        for token in ["251,275", "362", "691", "1,034", "250,241", "250,584"]:
            self.assertIn(token, self.text)
        self.assertEqual(ff["support_stats"]["optical_acquisitions"]["value_counts"], {"1": 40, "2": 651, "3": 250584})
        self.assertEqual(ff["support_stats"]["optical_bins"]["value_counts"], {"1": 628, "2": 250647})
        self.assertIn("1 acquisition at 40 px, 2 at 651 px and 3 at 250,584 px", self.text)
        self.assertIn("1 bin at 628 px and 2 at 250,647 px", self.text)
        tails = ff["radar_tails"]
        self.assertAlmostEqual(tails["VV_min_dB"], -39.31584548950195, places=6)
        self.assertAlmostEqual(tails["VV_max_dB"], 19.915996551513672, places=6)
        self.assertAlmostEqual(tails["VH_min_dB"], -104.80887603759766, places=6)
        self.assertAlmostEqual(tails["VH_max_dB"], 3.2654664516448975, places=6)
        terrain = ff["terrain"]
        self.assertAlmostEqual(terrain["elevation_min_m"], 34.30084228515625, places=6)
        self.assertAlmostEqual(terrain["elevation_max_m"], 136.38876342773438, places=6)
        self.assertAlmostEqual(terrain["slope_max_deg"], 33.077125549316406, places=6)
        for token in [uminus("39.32"), "19.92", uminus("104.81"), "3.27", "34.30", "136.39", "33.08"]:
            self.assertIn(token, self.text)
        self.assertIn("channel_proximity_m", self.text)
        self.assertEqual(ff["included_feature_count"], 13)
        self.assertNotIn("channel_proximity_m", ff["included_features"])
        prov = json.loads((ROOT / "outputs/models/PILOT-OBU-2018-TASK41/task41_model_provenance.json").read_text(encoding="utf-8"))
        self.assertEqual(prov["holdout"]["agreement"]["overall"]["agree"], 28)
        self.assertEqual(prov["holdout"]["agreement"]["overall"]["n"], 28)
        self.assertEqual(prov["holdout"]["agreement"]["class_1"]["agree"], 9)
        self.assertEqual(prov["holdout"]["agreement"]["background"]["agree"], 19)
        self.assertEqual(prov["holdout"]["confusion"]["class1_predicted_class1"], 9)
        self.assertEqual(prov["holdout"]["confusion"]["background_predicted_background"], 19)
        self.assertEqual(prov["model"]["resubstitution"]["agreement"]["agree"], 83)
        self.assertEqual(prov["model"]["resubstitution"]["agreement"]["n"], 83)
        holdout_text = json.dumps(prov["holdout"]).lower()
        self.assertIn("not independent validation", holdout_text)

    def test_wet_audit_numbers_match_source(self) -> None:
        audit = json.loads((T41 / "task41_feature_audit.json").read_text(encoding="utf-8"))
        wet = audit["wet_dry_audit"]
        self.assertFalse(wet["primary_frame_includes_wet_features"])
        s2 = wet["wet_S2_features_composite"]["bands"]
        for band in ("B02", "B03", "B04", "B08", "B11", "B12"):
            self.assertEqual(s2[band]["finite_pixels"], 55833)
        self.assertEqual(s2["NDWI"]["finite_pixels"], 55832)
        self.assertEqual(s2["MNDWI"]["finite_pixels"], 55824)
        self.assertEqual(s2["NDVI"]["finite_pixels"], 55830)
        self.assertEqual(f"{s2['B02']['finite_fraction'] * 100:.2f}%", "22.22%")
        self.assertEqual(s2["NDWI"]["outside_minus1_to_1_pixels"], 28078)
        self.assertEqual(s2["MNDWI"]["outside_minus1_to_1_pixels"], 28276)
        self.assertEqual(s2["NDVI"]["outside_minus1_to_1_pixels"], 42723)
        self.assertIn("55,833 pixels (22.22% of the grid)", self.text)
        self.assertIn("28,078 of 55,832", self.text)
        self.assertIn("28,276 of 55,824", self.text)
        self.assertIn("42,723 of 55,830", self.text)

        support = wet["wet_observation_support"]["bands"]
        self.assertEqual(support["optical_acquisitions"]["value_counts"], {"0": 195442, "1": 55833})
        self.assertEqual(support["optical_bins"]["value_counts"], {"0": 195442, "1": 55833})
        self.assertLess(support["optical_acquisitions"]["max"], 3)
        self.assertLess(support["optical_bins"]["max"], 2)
        self.assertIn("0 pixels meet the project's optical support floor", self.text)
        self.assertEqual(support["radar_acquisitions"]["min"], 5.0)
        self.assertEqual(support["radar_acquisitions"]["max"], 10.0)
        self.assertEqual(support["radar_bins"]["min"], 4.0)
        self.assertEqual(support["radar_bins"]["max"], 8.0)

        repaired = wet["repaired_wet_indices"]["bands"]
        expected = {"NDWI": ("26,570", "10.57%"), "MNDWI": ("26,221", "10.44%"), "NDVI": ("12,018", "4.78%")}
        for band, (count, pct) in expected.items():
            self.assertEqual(f"{repaired[band]['finite_pixels']:,}", count)
            self.assertEqual(f"{repaired[band]['finite_fraction'] * 100:.2f}%", pct)
            self.assertGreaterEqual(repaired[band]["min"], -1.0)
            self.assertLessEqual(repaired[band]["max"], 1.0)
            self.assertIn(count, self.text)
            self.assertIn(pct, self.text)
        chain = wet["radar_processing_chains"]
        self.assertFalse(chain["combined_in_primary_frame"])
        self.assertIn("sarsen", chain["dry"])
        self.assertIn("0.9.6", chain["dry"])
        self.assertIn("sar_backscatter", chain["wet"])
        self.assertIn("COPERNICUS_30", chain["wet"])
        self.assertIn("sarsen", self.text)
        self.assertIn("sar_backscatter", self.text)
        self.assertIn("openEO", self.text)

        s1 = wet["wet_S1_gamma0_composite"]["bands"]
        self.assertEqual(s1["VV"]["finite_pixels"], 251275)
        self.assertEqual(s1["VH"]["finite_pixels"], 251275)
        self.assertAlmostEqual(s1["VV"]["min"], -24.46930694580078, places=5)
        self.assertAlmostEqual(s1["VV"]["max"], 21.414779663085938, places=5)
        self.assertAlmostEqual(s1["VH"]["min"], -34.19319152832031, places=5)
        self.assertAlmostEqual(s1["VH"]["max"], 3.9925765991210938, places=5)
        for token in [uminus("24.47"), "21.41", uminus("34.19"), "3.99"]:
            self.assertIn(token, self.text)

    def test_task42_candidates_gates_and_weak_models_match_source(self) -> None:
        counts = {r["class_code"]: r for r in read_csv(T42 / "task42_candidate_counts.csv")}
        self.assertEqual(set(counts), {"2", "3", "4", "5", "6"})
        expected_sites = {
            "2": ("74", "0", "74", "1281", "0"),
            "3": ("0", "0", "0", "0", "0"),
            "4": ("129", "81", "48", "1425", "735"),
            "5": ("10", "0", "10", "5927", "0"),
            "6": ("59", "46", "13", "511", "481"),
        }
        for code, values in expected_sites.items():
            row = counts[code]
            self.assertEqual(
                (row["candidate_sites_total"], row["candidate_sites_included"], row["candidate_sites_excluded"], row["candidate_pixels_total"], row["candidate_pixels_included"]),
                values,
            )
            self.assertEqual(row["independently_verified_reference_sites"], "0")
            self.assertEqual(row["independent_validation_eligible_sites"], "0")
        self.assertIn("272 candidate sites", self.text)
        self.assertIn("74 standing-water components (1,281 pixels)", self.text)
        self.assertIn("129 components (1,425 pixels), of which 81 (735 pixels)", self.text)
        self.assertIn("10 GLWD forested-wetland components (5,927 pixels)", self.text)
        self.assertIn("59 components (511 pixels), of which 46 (481 pixels)", self.text)

        all_candidates = read_csv(T42 / "task42_candidates_all_classes.csv")
        self.assertEqual(len(all_candidates), 272)
        validation_flags = {r["usable_for_independent_validation"].strip().lower() for r in all_candidates}
        self.assertTrue(validation_flags <= {"false", "0", "no"}, validation_flags)

        gates = {r["class_code"]: r for r in read_csv(T42 / "task42_class_gates.csv")}
        for row in gates.values():
            self.assertEqual(row["independent_validation_references"], "0")
            self.assertEqual(row["independent_validation_target_15_met"], "False")
        for code in ("2", "3", "5"):
            self.assertEqual(gates[code]["fit_permitted"], "False")
            self.assertEqual(gates[code]["decision"], "refuse_fit_evidence_gap")
        for code in ("4", "6"):
            self.assertEqual(gates[code]["fit_permitted"], "True")
            self.assertEqual(gates[code]["decision"], "fit_weak_exploratory_one_vs_rest")
        self.assertEqual((gates["4"]["training_pixels"], gates["4"]["holdout_pixels"], gates["4"]["training_blocks"], gates["4"]["holdout_blocks"]), ("640", "58", "54", "9"))
        self.assertEqual((gates["6"]["training_pixels"], gates["6"]["holdout_pixels"], gates["6"]["training_blocks"], gates["6"]["holdout_blocks"]), ("422", "41", "33", "5"))

        agreement = {r["class_code"]: r for r in read_csv(T42 / "task42_holdout_weak_agreement.csv") if r["partition"] == "holdout_weak_agreement"}
        self.assertEqual((agreement["4"]["positive_pixels"], agreement["4"]["negative_pixels"]), ("58", "116"))
        self.assertEqual((agreement["4"]["positive_predicted_present_at_0p5"], agreement["4"]["negative_predicted_absent_at_0p5"]), ("53", "115"))
        self.assertEqual((agreement["6"]["positive_pixels"], agreement["6"]["negative_pixels"]), ("41", "82"))
        self.assertEqual((agreement["6"]["positive_predicted_present_at_0p5"], agreement["6"]["negative_predicted_absent_at_0p5"]), ("41", "78"))
        for code, expected in (("4", "96.55%"), ("6", "96.75%")):
            self.assertEqual(f"{num(agreement[code]['agreement_fraction']) * 100:.2f}%", expected)
            self.assertIn("weak holdout label agreement only", agreement[code]["role_note"].lower())
            self.assertIn("not independent validation", agreement[code]["role_note"].lower())
            self.assertIn("not scientific accuracy", agreement[code]["role_note"].lower())
        self.assertIn("168/174 (96.55%)", self.text)
        self.assertIn("119/123 (96.75%)", self.text)
        self.assertIn("1,920/1,920", self.text)
        self.assertIn("1,266/1,266", self.text)

    def test_task42_combined_map_conflicts_probabilities_and_reproduction(self) -> None:
        areas = {r["code"]: r for r in read_csv(T42 / "task42_combined_class_area_summary.csv")}
        expected = {
            "0": ("221,954", "88.7816"),
            "1": ("16,308", "6.5232"),
            "4": ("83", "0.0332"),
            "6": ("311", "0.1244"),
            "253": ("5,741", "2.2964"),
            "254": ("5,844", "2.3376"),
            "255": ("1,034", "0.4136"),
        }
        self.assertEqual(set(areas), set(expected))
        for code, (pixels, area) in expected.items():
            self.assertEqual(f"{int(areas[code]['pixels']):,}", pixels)
            self.assertEqual(f"{num(areas[code]['area_km2']):.4f}", area)
            self.assertIn(pixels, self.text)
            self.assertIn(area, self.text)
        self.assertIn("Valid support is 250,241 pixels", self.text)
        self.assertIn("5,794 class-1 pixels were removed", self.text)

        conflicts = {r["responding_classes"]: r for r in read_csv(T42 / "task42_conflict_summary.csv")}
        expected_conflicts = {
            "1+4+6": (6428, 1727, 4701),
            "1+6": (2568, 2106, 462),
            "1+4": (2156, 1642, 514),
            "4+6": (191, 24, 167),
        }
        self.assertEqual(set(conflicts), set(expected_conflicts))
        for combo, values in expected_conflicts.items():
            row = conflicts[combo]
            got = (int(row["pixels"]), int(row["resolved_by_margin_pixels"]), int(row["unresolved_ambiguous_pixels"]))
            self.assertEqual(got, values)
            for value in values:
                self.assertIn(f"{value:,}", self.text)
        self.assertIn("11,343", self.text)
        self.assertIn("5,499", self.text)

        prob = {r["class_code"]: r for r in read_csv(T42 / "task42_class_probability_summary.csv")}
        expected_prob = {
            "1": ("0.1183", "0.1955", "22,102"),
            "4": ("0.0445", "0.0813", "8,830"),
            "6": ("0.0449", "0.0912", "9,385"),
        }
        for code, (mean_p, mean_u, p_ge_05) in expected_prob.items():
            self.assertEqual(f"{num(prob[code]['mean_probability']):.4f}", mean_p)
            self.assertEqual(f"{num(prob[code]['mean_uncertainty_bits']):.4f}", mean_u)
            self.assertEqual(f"{int(prob[code]['pixels_p_ge_0.5']):,}", p_ge_05)
            for token in (mean_p, mean_u, p_ge_05):
                self.assertIn(token, self.text)
        for code in ("2", "3", "5"):
            self.assertEqual(prob[code]["model_status"], "not_fitted_evidence_gap")
            self.assertEqual(prob[code]["valid_probability_pixels"], "0")
            self.assertEqual(prob[code]["mapped_pixels"], "0")

        repro = {r["field"]: r["value"] for r in read_csv(T42 / "task42_task41_reproduction_check.csv")}
        self.assertEqual(repro["valid_pixels"], "250241")
        self.assertEqual(repro["map_codes_identical_vs_stored"], "true")
        self.assertEqual(repro["feature_list_matches"], "true")
        self.assertEqual(repro["probability_exact_within_1e-6"], "true")
        self.assertAlmostEqual(float(repro["probability_max_abs_diff_vs_stored"]), 2.95639037695139e-08, places=18)
        self.assertIn("2.956 \u00d7 10\u207b\u2078", self.text)
        self.assertIn("29 of 36", self.text)

    def test_context_co_location_numbers_match_source(self) -> None:
        glwd = {r["class_id"]: r for r in read_csv(T38 / "obu_glwd_class_counts.csv")}
        for code, name in [("33", "Rice paddies"), ("4", "Large river"), ("12", "Riverine, seasonally flooded, forested"), ("14", "Riverine, seasonally saturated, forested"), ("26", "Tropical/subtropical peatland, forested"), ("0", "Dryland (non-wetland)")]:
            self.assertIn(name.split(",")[0].split(" (")[0].lower(), glwd[code]["class_name"].lower())
        self.assertEqual((int(glwd["33"]["pixels"]), glwd["33"]["percent_aoi"]), (220050, "87.57"))
        self.assertEqual(int(glwd["4"]["pixels"]), 24755)
        self.assertEqual(int(glwd["12"]["pixels"]), 5370)
        self.assertEqual(int(glwd["14"]["pixels"]), 40)
        self.assertEqual(int(glwd["26"]["pixels"]), 540)
        self.assertEqual(int(glwd["0"]["pixels"]), 520)
        for token in ["220,050", "87.57%", "24,755", "5,370", "40", "540", "520"]:
            self.assertIn(token, self.text)
        self.assertIn("mean combined wetland percentage in those cells is 60.8%", self.text)
        self.assertIn("196,318", self.text)
        self.assertEqual(glwd["33"]["main_class_50pct_pixels"], "196318")
        self.assertAlmostEqual(num(glwd["33"]["mean_all_wetland_pct"]), 60.8, places=1)

        wc = {r["class_id"]: r for r in read_csv(T38 / "obu_worldcover_2021_class_counts.csv")}
        expected_wc = {"10": 119114, "20": 4013, "30": 58348, "40": 38838, "50": 5226, "60": 444, "80": 19738, "90": 5554}
        for code, pixels in expected_wc.items():
            self.assertEqual(int(wc[code]["pixels"]), pixels)
        self.assertEqual(wc["40"]["percent_aoi"], "15.46")
        self.assertEqual(wc["80"]["percent_aoi"], "7.86")
        self.assertEqual(wc["90"]["percent_aoi"], "2.21")
        for token in ["119,114", "58,348", "38,838 (15.46%)", "19,738 (7.86%)", "5,554 (2.21%)", "5,226", "4,013", "444"]:
            self.assertIn(token, self.text)

        overlap = read_csv(T38 / "obu_context_overlap.csv")
        code33 = {(r["worldcover_code"], r["worldcover_2021"]): int(r["grid_cells"]) for r in overlap if r["glwd_main_code"] == "33"}
        self.assertEqual(code33[("40", "Cropland")], 36039)
        self.assertEqual(code33[("10", "Tree cover")], 114065)
        self.assertEqual(code33[("30", "Grassland")], 53342)
        self.assertEqual(sum(int(r["candidate_centres"]) for r in overlap if r["glwd_main_code"] == "33" and r["worldcover_code"] == "40"), 34)
        for token in ["36,039", "114,065", "53,342", "34 of 126"]:
            self.assertIn(token, self.text)

        indicators = {r["indicator"]: r for r in read_csv(T38 / "candidate_indicator_counts.csv")}
        self.assertEqual(indicators["t38_context_excluding_rice"]["all_candidates"], "34")
        self.assertEqual(indicators["t38_ind_target_context_support"]["all_candidates"], "5")
        self.assertEqual(indicators["t38_ind_target_context_support"]["target_1"], "5")
        evidence = {r["target_class"]: r for r in read_csv(T38 / "candidate_evidence_summary.csv")}
        self.assertEqual(evidence["1"]["independent_context_match_for_review"], "5")
        self.assertEqual(evidence["1"]["candidates"], "25")
        for cls in ("2", "3", "4", "5", "6"):
            self.assertEqual(evidence[cls]["independent_context_match_for_review"], "0")
            self.assertEqual(evidence[cls]["verified_labels"], "0")
        self.assertIn("Five sites were flagged as river/stream review matches", self.text)
        self.assertIn("three were close to a mapped reach and in a coarse river or riverine cell, and two were hundreds of metres from the nearest mapped line", self.text)

    def test_national_coverage_and_hashes(self) -> None:
        cov = {r["key"]: r for r in read_csv(T38 / "national_coverage_matrix.csv")}
        self.assertIn("1 of 17", cov["worldcover_2021_n06e006"]["national_extent_in_acquired_file"])
        self.assertIn("N06E006", cov["worldcover_2021_n06e006"]["national_extent_in_acquired_file"])
        self.assertIn("1 of 17", self.text)
        self.assertIn("16 missing", self.text)
        self.assertIn("N06E006", self.text)
        self.assertIn("912,722.24", self.text)
        proc_dir = ROOT / "pilot/acquisition"
        national = (proc_dir / "task38_national_config.json").read_text(encoding="utf-8")
        self.assertIn("912722.24", national)
        coverage_doc = (ROOT / "docs/datasets/national_coverage_matrix.md").read_text(encoding="utf-8")
        self.assertIn("912,722.24", coverage_doc)
        self.assertIn("100.3144", coverage_doc)
        adm1 = {r["shapeName"]: r["overlap_km2"] for r in read_csv(T38 / "obu_adm1_intersection.csv")}
        self.assertEqual(adm1["Cross River"], "84.4844")
        self.assertEqual(adm1["Ebonyi"], "15.8300")
        self.assertIn("84.4844", self.text)
        self.assertIn("15.8300", self.text)
        proc = json.loads((ROOT / "docs/datasets/task38_PILOT-OBU-2018-TASK38_processing.json").read_text(encoding="utf-8"))
        self.assertEqual(proc["schema_version"], "task38_obu_reference_data_and_mapping_v1")

    # -------------------------------------------------- references/citations
    def test_reference_list_citations_and_lehner_disambiguation(self) -> None:
        self.assertEqual(len(self.ref_entries), 38)
        keys: set[tuple[str, str]] = set()
        for entry in self.ref_entries:
            match = re.match(r"^([A-Za-z][A-Za-z\-]+)(?:,| )", entry)
            year = re.search(r"\(([0-9]{4}[a-z]?(?:[^)]*[0-9]{4})?)\)", entry)
            self.assertIsNotNone(match, entry[:60])
            self.assertIsNotNone(year, entry[:60])
            keys.add((match.group(1), year.group(1)))
        # 38 entries; the only shared surname-year key is Lehner (2022), which is
        # a single-author HydroATLAS documentation entry plus a multi-author paper.
        self.assertEqual(len(keys), 37)
        lehner_2022 = [e for e in self.ref_entries if e.startswith("Lehner") and "(2022)" in e]
        self.assertEqual(len(lehner_2022), 2)
        self.assertTrue(any(e.startswith("Lehner, B. (2022) *HydroATLAS Technical Documentation") for e in lehner_2022))
        self.assertTrue(any(e.startswith("Lehner, B., Messager") for e in lehner_2022))
        # No duplicate author-year entries; Lehner 2025a and 2025b are distinct and cited.
        self.assertIn(("Lehner", "2025a"), keys)
        self.assertIn(("Lehner", "2025b"), keys)
        self.assertIn("Lehner et al., 2025a, 2025b", self.text)
        self.assertIn("Lehner et al., 2025a)", self.text)
        self.assertNotIn("Lehner et al., 2025)", self.text)
        # The five mandated papers and their DOIs/records are present and cited.
        for surname, year, doi in [
            ("Garba", "2023", "10.1007/s11273-023-09919-2"),
            ("Akinyemi", "2025", "10.1080/10095020.2024.2362759"),
            ("Sogno", "2024", "10.1080/01431161.2024.2412802"),
            ("Li", "2026", "10.1038/s41467-026-70480-6"),
            ("Akinpelu", "2025", "10.1016/j.ecohyd.2024.01.006"),
        ]:
            self.assertIn((surname, year), keys)
            self.assertIn(doi, self.refs_block)
            self.assertIn(surname, self.body)
        self.assertIn("bibliographic pointer", self.body)
        self.assertIn("no findings from it are used", self.body)

        # et al. and two-author citations must resolve to a reference-list entry.
        candidates: set[tuple[str, str]] = set()
        for match in re.finditer(r"([A-Za-z][A-Za-z\-]+) et al\.,?\s*\(?\s*([0-9]{4}[a-z]?)(?=\s*[,;)])", self.body):
            candidates.add((match.group(1), match.group(2)))
        for match in re.finditer(r"([A-Za-z][A-Za-z\-]+) et al\.,\s*([0-9]{4}[a-z]?),\s*([0-9]{4}[a-z]?)", self.body):
            candidates.add((match.group(1), match.group(3)))
        for match in re.finditer(r"([A-Z][A-Za-z\-]+) and (?:[A-Z][A-Za-z\-]+ )?[A-Z][A-Za-z\-]+(?:,| \()\s*([0-9]{4})", self.body):
            candidates.add((match.group(1), match.group(2)))
        self.assertGreaterEqual(len(candidates), 28)
        unresolved = sorted(c for c in candidates if c not in keys)
        self.assertEqual(unresolved, [], f"in-text citations without reference entry: {unresolved}")

        # Single-author and dataset references explicitly used in the body.
        explicit = [
            ("Small", "2011", "Small, 2011"),
            ("Stehman", "2000", "Stehman, 2000"),
            ("Copernicus", "2022", "Copernicus DEM, 2022"),
            ("Global", "2024", "Global Dam Watch, 2024"),
            ("geoBoundaries", "2026", "geoBoundaries, 2026"),
            ("USGS", "2020a", "USGS EROS, 2020a, 2020b"),
            ("USGS", "2020b", "USGS EROS, 2020a, 2020b"),
            ("OpenStreetMap", "2017\u20132018", "OpenStreetMap snapshots"),
        ]
        cited = set(candidates)
        for surname, year, literal in explicit:
            self.assertIn((surname, year), keys, f"missing reference entry for {surname} {year}")
            self.assertIn(literal, self.body, f"missing body citation: {literal}")
            cited.add((surname, year))
        uncited = sorted(k for k in keys if k not in cited)
        self.assertEqual(uncited, [], f"reference-list entries not cited in body: {uncited}")

        # DOI syntax check.
        for entry in self.ref_entries:
            for doi in re.findall(r"https://doi\.org/(\S+)", entry):
                doi = doi.rstrip(".,;)")
                self.assertRegex(doi, r"^10\.\d{4,9}/\S+$", f"malformed DOI in reference: {doi}")

    def test_glwd_names_and_legends_are_correct(self) -> None:
        self.assertIn("seasonally flooded riverine forest (12) at 5,370", self.text)
        self.assertIn("tropical/subtropical forested peatland (26) at 540", self.text)
        self.assertIn("seasonally saturated riverine forest (14) at 40", self.text)
        self.assertIn("rice paddy", self.text.lower())
        self.assertIn("not** a statement that 87.57% of the cell is rice", self.text)
        self.assertIn("class 33 (rice paddy/main wetland component) is never treated as marsh or swamp", self.text)

    # --------------------------------------------------------- gate report
    def test_gate_report_verdict_blockers_and_scope(self) -> None:
        self.assertEqual(GATE.name, "task43_final_scientific_readiness_and_manuscript_gate.md")
        self.assertIn("internal_review_ready_not_submission_ready_not_scientifically_supported_as_validated_classification", self.gate)
        for token in [
            "G1 \u2014 Internal scientific review readiness",
            "READY (pass)",
            "G2 \u2014 Submission readiness",
            "NOT READY (fail)",
            "G3 \u2014 Scientific support for a validated national or OBU classification",
            "NOT SUPPORTED (fail)",
            "0 independently accepted reference labels and 0 independent validation sites",
            "B1",
            "B11",
            "5,844",
            "22.22%",
            "0 px meet the optical support floor",
            "4.78\u201310.57%",
            "sarsen",
            "sar_backscatter",
        ]:
            self.assertIn(token, self.gate)
        for token in ["class 2", "class 3", "class 5"]:
            self.assertIn(token, self.gate.lower())
        self.assertIn("e8c17dc2821242500ba145bc092d42a6dcacb4b6", self.gate)
        self.assertIn("e8c17dc2821242500ba145bc092d42a6dcacb4b6", self.text)
        self.assertIn("task43_final_scientific_readiness_and_manuscript_gate.md", self.text)
        # No new map directory was created in Task 43.
        self.assertFalse((ROOT / "outputs/maps/PILOT-OBU-2018-TASK43").exists())
        self.assertFalse((ROOT / "outputs/tables/PILOT-OBU-2018-TASK43").exists())
        source_tasks = {r["source_task"].split(" (")[0] for r in self.register if r["item_type"] == "figure"}
        self.assertEqual(source_tasks, {"Task 26", "Task 38", "Task 41", "Task 42"})


if __name__ == "__main__":
    unittest.main()
