"""Task 44 validation: Word manuscript packaging and BibTeX bibliography.

These tests use only the Python standard library and files inside the
repository. They verify that the Word manuscript is a faithful, readable
rendering of the authoritative Task 43 Markdown manuscript, that all ten
tables and eleven registered figures are present with correct numbering and
captions, and that the 38-entry bibliography is complete, unique, DOI-checked
and consistent with every in-text citation.
"""

from __future__ import annotations

import csv
import hashlib
import re
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = ROOT / "docs/manuscript/nigeria_freshwater_dynamics_2018_2025_manuscript.md"
DOCX = ROOT / "docs/manuscript/nigeria_freshwater_dynamics_2018_2025_manuscript.docx"
BIB = ROOT / "docs/manuscript/references.bib"
LEDGER = ROOT / "docs/manuscript/claim_evidence_ledger.csv"
REGISTER = ROOT / "docs/manuscript/figure_table_register.csv"
GATE = ROOT / "docs/reports/task43_final_scientific_readiness_and_manuscript_gate.md"

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"

# Task 43 products are frozen by Task 44: path -> (sha256, bytes, lines-or-None)
FROZEN_TASK43 = {
    "docs/manuscript/nigeria_freshwater_dynamics_2018_2025_manuscript.md": (
        "5ddbd27e5ca96e2fc2d3f86c8c40d0a44b5007687ab49c7f776b1709f1f53764", 107246, 599,
    ),
    "docs/manuscript/claim_evidence_ledger.csv": (
        "11738ffd915301ed23129470feb852263a2cba324cf14c7220c24858e79e3c2b", 42623, 88,
    ),
    "docs/manuscript/figure_table_register.csv": (
        "4dedd9a93a239a73ae08a9e16e0630281c0206b7d3bc51c72911c1cdf2bbd927", 7938, 22,
    ),
    "docs/reports/task43_final_scientific_readiness_and_manuscript_gate.md": (
        "14ab051184af57769343ed998b020206bab8d1242c91bffb827ec0519e8c8cd4", 19797, None,
    ),
}

REQUIRED_H1 = [
    "Abstract",
    "1. Introduction",
    "2. Study Area",
    "3. Data",
    "4. Methods",
    "5. Results",
    "6. Discussion",
    "7. Limitations",
    "8. Conclusion",
    "Data availability",
    "Code availability",
    "Declarations",
    "References",
    "Figure captions",
]

EXPECTED_TABLE_SHAPES = [
    (6, 4), (13, 4), (7, 5), (7, 4), (7, 5),
    (12, 3), (14, 2), (6, 7), (3, 5), (9, 5),
]

EXPECTED_FIGURE_ORDER = [
    "Figure 1", "Figure 2", "Figure 6", "Figure S1", "Figure 9",
    "Figure 10", "Figure 7", "Figure 8", "Figure 3", "Figure 4", "Figure 5",
]

# key -> (entry type, year, volume, number, pages, doi, author-item count)
EXPECTED_BIB = {
    "akinyemi2025landtransformation": ("article", "2025", "28", "3", "945--965", "10.1080/10095020.2024.2362759", 2),
    "akinpelu2025riparian": ("article", "2025", "25", "1", "90--105", "10.1016/j.ecohyd.2024.01.006", 6),
    "bhaga2020climate": ("article", "2020", "12", "24", "4184", "10.3390/rs12244184", 4),
    "borisade2021riparian": ("article", "2021", "5", None, "100099", "10.1016/j.tfp.2021.100099", 5),
    "chaaban2022accuracy": ("article", "2022", "6", "2", "31", "10.1007/s41651-022-00126-w", 3),
    "copernicusdem2022glo30": ("misc", "2022", None, None, None, "10.5270/ESA-c5d3d65", 1),
    "dong2022spatialstratification": ("article", "2022", "14", "4", "865", "10.3390/rs14040865", 5),
    "du2018surfacewater": ("article", "2018", "213", None, "1--17", "10.1016/j.rse.2018.04.054", 8),
    "garba2023wetland": ("article", "2023", "31", "3", "329--345", "10.1007/s11273-023-09919-2", 5),
    "geoboundaries2026nigeria": ("misc", "2026", None, None, None, None, 1),
    "globaldamwatch2024gdw": ("misc", "2024", None, None, None, "10.6084/m9.figshare.25988293.v1", 1),
    "hargis1998landscape": ("article", "1998", "13", "3", "167--186", "10.1023/A:1007965018633", 3),
    "koko2021urban": ("article", "2021", "12", "1", "631--652", "10.1080/19475705.2021.1887940", 5),
    "lehner2022hydroatlas": ("techreport", "2022", None, None, None, None, 1),
    "lehner2025glwdpaper": ("article", "2025", "17", "6", "2277--2329", "10.5194/essd-17-2277-2025", 4),
    "lehner2025glwddataset": ("misc", "2025", None, None, None, "10.6084/m9.figshare.28519994.v1", 7),
    "lehner2024gdwpaper": ("article", "2024", "11", "1", "1069", "10.1038/s41597-024-03752-9", 7),
    "lehner2022lake": ("article", "2022", "9", "1", "351", "10.1038/s41597-022-01425-z", 4),
    "li2026africanwetland": ("article", "2026", "17", "1", "3600", "10.1038/s41467-026-70480-6", 6),
    "linke2019hydroatlas": ("article", "2019", "6", "1", "283", "10.1038/s41597-019-0300-6", 4),
    "messager2016lakevolume": ("article", "2016", "7", "1", "13603", "10.1038/ncomms13603", 5),
    "okeke2022streambank": ("article", "2022", "12", "1", "10989", "10.1038/s41598-022-15008-w", 6),
    "olofsson2014goodpractices": ("article", "2014", "148", None, "42--57", "10.1016/j.rse.2014.02.015", 6),
    "onuegbu2024landuse": ("article", "2024", "14", "1", "9384", "10.1038/s41598-024-59056-w", 2),
    "openstreetmap20172018": ("misc", "2017--2018", None, None, None, None, 1),
    "peng2023continentalwetland": ("article", "2023", "148", None, "110113", "10.1016/j.ecolind.2023.110113", 8),
    "roberts2017crossvalidation": ("article", "2017", "40", "8", "913--929", "10.1111/ecog.02881", 7),
    "shen2020chirps": ("article", "2020", "591", None, "125284", "10.1016/j.jhydrol.2020.125284", 9),
    "slagter2019wetland": ("article", "2019", "86", None, "102009", "10.1016/j.jag.2019.102009", 4),
    "small2011flatteninggamma": ("article", "2011", "49", "8", "3081--3093", "10.1109/TGRS.2011.2120616", 1),
    "sogno2024surfacewater": ("article", "2024", "45", "24", "9538--9568", "10.1080/01431161.2024.2412802", 5),
    "stehman2000designbased": ("article", "2000", "72", "1", "35--45", "10.1016/S0034-4257(99)00090-5", 1),
    "tulbure2016surfacewater": ("article", "2016", "178", None, "142--157", "10.1016/j.rse.2016.02.034", 4),
    "usgseros2020landsat7": ("misc", "2020", None, None, None, "10.5066/P9C7I13B", 1),
    "usgseros2020landsat8": ("misc", "2020", None, None, None, "10.5066/P9OGBGM6", 1),
    "venter2022global10m": ("article", "2022", "14", "16", "4101", "10.3390/rs14164101", 5),
    "wang2014fragmentation": ("article", "2014", "5", "7", "634--646", "10.1111/2041-210X.12198", 3),
    "zanaga2022worldcover": ("misc", "2022", None, None, None, "10.5281/zenodo.7254221", 4),
}

NO_DOI_KEYS = {"geoboundaries2026nigeria", "lehner2022hydroatlas", "openstreetmap20172018"}

# (surname, year) -> BibTeX key for every author-year citation in the body.
CITATION_TO_KEY = {
    ("Akinyemi", "2025"): "akinyemi2025landtransformation",
    ("Akinpelu", "2025"): "akinpelu2025riparian",
    ("Bhaga", "2020"): "bhaga2020climate",
    ("Borisade", "2021"): "borisade2021riparian",
    ("Chaaban", "2022"): "chaaban2022accuracy",
    ("Copernicus", "2022"): "copernicusdem2022glo30",
    ("Dong", "2022"): "dong2022spatialstratification",
    ("Du", "2018"): "du2018surfacewater",
    ("Garba", "2023"): "garba2023wetland",
    ("geoBoundaries", "2026"): "geoboundaries2026nigeria",
    ("Global", "2024"): "globaldamwatch2024gdw",
    ("Hargis", "1998"): "hargis1998landscape",
    ("Koko", "2021"): "koko2021urban",
    ("Lehner", "2022"): "lehner2022lake",
    ("Lehner", "2024"): "lehner2024gdwpaper",
    ("Lehner", "2025a"): "lehner2025glwdpaper",
    ("Lehner", "2025b"): "lehner2025glwddataset",
    ("Li", "2026"): "li2026africanwetland",
    ("Linke", "2019"): "linke2019hydroatlas",
    ("Messager", "2016"): "messager2016lakevolume",
    ("Okeke", "2022"): "okeke2022streambank",
    ("Olofsson", "2014"): "olofsson2014goodpractices",
    ("Onuegbu", "2024"): "onuegbu2024landuse",
    ("OpenStreetMap", "2017\u20132018"): "openstreetmap20172018",
    ("Peng", "2023"): "peng2023continentalwetland",
    ("Roberts", "2017"): "roberts2017crossvalidation",
    ("Shen", "2020"): "shen2020chirps",
    ("Slagter", "2019"): "slagter2019wetland",
    ("Small", "2011"): "small2011flatteninggamma",
    ("Sogno", "2024"): "sogno2024surfacewater",
    ("Stehman", "2000"): "stehman2000designbased",
    ("Tulbure", "2016"): "tulbure2016surfacewater",
    ("USGS", "2020a"): "usgseros2020landsat7",
    ("USGS", "2020b"): "usgseros2020landsat8",
    ("Venter", "2022"): "venter2022global10m",
    ("Wang", "2014"): "wang2014fragmentation",
    ("Zanaga", "2022"): "zanaga2022worldcover",
}

# Citations that are not captured by the author-year regexes.
EXPLICIT_CITATIONS = [
    ("Small", "2011", "Small, 2011"),
    ("Stehman", "2000", "Stehman, 2000"),
    ("Copernicus", "2022", "Copernicus DEM, 2022"),
    ("Global", "2024", "Global Dam Watch, 2024"),
    ("geoBoundaries", "2026", "geoBoundaries, 2026"),
    ("USGS", "2020a", "USGS EROS, 2020a, 2020b"),
    ("USGS", "2020b", "USGS EROS, 2020a, 2020b"),
    ("OpenStreetMap", "2017\u20132018", "OpenStreetMap snapshots"),
]

INLINE_RE = re.compile(r"(\*\*.+?\*\*|\*[^*]+?\*|`[^`]+?`|\[[^\]]+\]\([^)]+\))")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\u00a0", " ").replace("\u2011", "-")).strip()


def alpha_norm(text: str) -> str:
    text = text.replace("\\&", "and").lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def strip_md(text: str) -> str:
    out: list[str] = []
    pos = 0
    for match in INLINE_RE.finditer(text):
        out.append(text[pos:match.start()])
        token = match.group(0)
        if token.startswith("**") and token.endswith("**") and len(token) >= 4:
            out.append(strip_md(token[2:-2]))
        elif token.startswith("`") and token.endswith("`") and len(token) >= 2:
            out.append(token[1:-1])
        elif token.startswith("["):
            link = re.match(r"\[([^\]]+)\]\(([^)]+)\)", token)
            out.append(link.group(1) if link else token)
        elif token.startswith("*") and token.endswith("*") and len(token) >= 2:
            out.append(strip_md(token[1:-1]))
        else:
            out.append(token)
        pos = match.end()
    out.append(text[pos:])
    return "".join(out)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_bib(text: str) -> list[dict]:
    """Minimal BibTeX parser for the entry/field syntax used in references.bib."""
    entries: list[dict] = []
    i, n = 0, len(text)
    while i < n:
        at = text.find("@", i)
        if at < 0:
            break
        j = at + 1
        while j < n and text[j].isalpha():
            j += 1
        entry_type = text[at + 1:j].strip().lower()
        while j < n and text[j] in " \t\r\n":
            j += 1
        if j >= n or text[j] not in "{(":
            i = at + 1
            continue
        close_ch = "}" if text[j] == "{" else ")"
        j += 1
        k = text.find(",", j)
        key = text[j:k].strip()
        j = k + 1
        fields: dict[str, str] = {}
        while j < n:
            while j < n and text[j] in " \t\r\n,":
                j += 1
            if j < n and text[j] == close_ch:
                j += 1
                break
            k = j
            while k < n and text[k] not in "= \t\r\n":
                k += 1
            name = text[j:k].strip().lower()
            while k < n and text[k] != "=":
                k += 1
            k += 1
            while k < n and text[k] in " \t\r\n":
                k += 1
            if k < n and text[k] == "{":
                depth, m = 0, k
                while m < n:
                    if text[m] == "{":
                        depth += 1
                    elif text[m] == "}":
                        depth -= 1
                        if depth == 0:
                            break
                    m += 1
                value = text[k + 1:m]
                j = m + 1
            elif k < n and text[k] == '"':
                m = text.find('"', k + 1)
                value = text[k + 1:m]
                j = m + 1
            else:
                m = k
                while m < n and text[m] not in ",\r\n}":
                    m += 1
                value = text[k:m].strip()
                j = m
            fields[name] = value
        entries.append({"type": entry_type, "key": key, "fields": fields})
        i = j
    return entries


def load_docx(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None, "corrupt DOCX zip member"
        files = {name: archive.read(name) for name in archive.namelist()}

    document = ET.fromstring(files["word/document.xml"])
    body = document.find(W + "body")
    items: list[dict] = []
    for child in body:
        if child.tag == W + "p":
            ppr = child.find(W + "pPr")
            style, jc, keep_next = "Normal", None, False
            if ppr is not None:
                ps = ppr.find(W + "pStyle")
                if ps is not None:
                    style = ps.get(W + "val")
                j = ppr.find(W + "jc")
                if j is not None:
                    jc = j.get(W + "val")
                keep_next = ppr.find(W + "keepNext") is not None
            extents = []
            for drawing in child.iter(W + "drawing"):
                extent = drawing.find(".//" + WP + "extent")
                if extent is not None:
                    extents.append((int(extent.get("cx")), int(extent.get("cy"))))
            hyperlink_ids = [h.get(R + "id") for h in child.findall(W + "hyperlink")]
            items.append({
                "kind": "p",
                "style": style,
                "text": "".join(t.text or "" for t in child.iter(W + "t")),
                "jc": jc,
                "keep_next": keep_next,
                "drawings": extents,
                "page_break": any(br.get(W + "type") == "page" for br in child.iter(W + "br")),
                "hyperlink_ids": hyperlink_ids,
            })
        elif child.tag == W + "tbl":
            grid = [int(g.get(W + "w")) for g in child.findall(W + "tblGrid/" + W + "gridCol")]
            rows = []
            for tr in child.findall(W + "tr"):
                trpr = tr.find(W + "trPr")
                cells = []
                for tc in tr.findall(W + "tc"):
                    tcpr = tc.find(W + "tcPr")
                    fill, width = None, None
                    if tcpr is not None:
                        shd = tcpr.find(W + "shd")
                        if shd is not None:
                            fill = shd.get(W + "fill")
                        tw = tcpr.find(W + "tcW")
                        if tw is not None:
                            width = int(tw.get(W + "w"))
                    colors = [c.get(W + "val") for c in tc.iter(W + "color")]
                    text = " ".join(
                        "".join(t.text or "" for t in p.iter(W + "t")) for p in tc.findall(W + "p")
                    )
                    cells.append({"text": text, "fill": fill, "width": width, "colors": colors})
                rows.append({
                    "cells": cells,
                    "header": trpr is not None and trpr.find(W + "tblHeader") is not None,
                    "cant_split": trpr is not None and trpr.find(W + "cantSplit") is not None,
                })
            items.append({"kind": "tbl", "rows": rows, "grid": grid})

    rels_root = ET.fromstring(files["word/_rels/document.xml.rels"])
    rels = {
        rel.get("Id"): {
            "type": rel.get("Type", ""),
            "target": rel.get("Target", ""),
            "mode": rel.get("TargetMode", ""),
        }
        for rel in rels_root
    }

    styles_root = ET.fromstring(files["word/styles.xml"])
    styles: dict[str, dict] = {}
    for style in styles_root.findall(W + "style"):
        sid = style.get(W + "styleId")
        name_el = style.find(W + "name")
        rpr, ppr = style.find(W + "rPr"), style.find(W + "pPr")
        info: dict = {"name": name_el.get(W + "val") if name_el is not None else sid}
        if rpr is not None:
            rfonts = rpr.find(W + "rFonts")
            info["font"] = rfonts.get(W + "ascii") if rfonts is not None else None
            sz = rpr.find(W + "sz")
            info["size"] = int(sz.get(W + "val")) if sz is not None else None
            for flag in ("b", "i"):
                node = rpr.find(W + flag)
                info[flag] = node is not None and node.get(W + "val") not in ("0", "false", "off")
            color = rpr.find(W + "color")
            info["color"] = color.get(W + "val") if color is not None else None
        if ppr is not None:
            jc = ppr.find(W + "jc")
            info["jc"] = jc.get(W + "val") if jc is not None else None
            info["keep_next"] = ppr.find(W + "keepNext") is not None
        styles[sid] = info

    sect = body.find(W + "sectPr")
    pgsz = sect.find(W + "pgSz")
    pgmar = sect.find(W + "pgMar")
    header_names = sorted(n for n in files if re.fullmatch(r"word/header\d+\.xml", n))
    footer_names = sorted(n for n in files if re.fullmatch(r"word/footer\d+\.xml", n))
    header_text, footer_text, footer_instr = [], [], []
    for name in header_names:
        root = ET.fromstring(files[name])
        header_text.append("".join(t.text or "" for t in root.iter(W + "t")))
    for name in footer_names:
        root = ET.fromstring(files[name])
        footer_text.append("".join(t.text or "" for t in root.iter(W + "t")))
        footer_instr.extend(t.text or "" for t in root.iter(W + "instrText"))

    core = ET.fromstring(files["docProps/core.xml"])
    core_props = {child.tag.split("}")[-1]: (child.text or "") for child in core}
    media = {name: files[name] for name in files if name.startswith("word/media/")}
    return {
        "files": files,
        "names": sorted(files),
        "items": items,
        "rels": rels,
        "styles": styles,
        "page": {k.split("}")[-1]: int(v) for k, v in pgsz.attrib.items()},
        "margins": {k.split("}")[-1]: int(v) for k, v in pgmar.attrib.items()},
        "header_text": header_text,
        "footer_text": footer_text,
        "footer_instr": footer_instr,
        "core": core_props,
        "media": media,
        "media_hashes": {sha256(data): name for name, data in media.items()},
        "document": document,
    }


def markdown_tables(text: str) -> list[list[list[str]]]:
    tables, current = [], []
    for line in text.splitlines():
        if line.startswith("|"):
            current.append([strip_md(c.strip()) for c in line.strip().strip("|").split("|")])
        elif current:
            tables.append(current)
            current = []
    if current:
        tables.append(current)
    result = []
    for rows in tables:
        body = [r for r in rows if not all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in r)]
        result.append(body)
    return result


def markdown_figure_captions(text: str) -> dict[str, str]:
    block = text.split("## Figure captions", 1)[1]
    captions: dict[str, str] = {}
    for line in block.splitlines():
        match = re.match(r"^\*\*(Figure (?:S1|\d+))\.\*\*", line.strip())
        if match:
            captions[match.group(1)] = norm(strip_md(line.strip()))
    return captions


class Task44WordManuscriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = MANUSCRIPT.read_text(encoding="utf-8")
        cls.lines = cls.text.splitlines()
        cls.body = cls.text.split("## References", 1)[0]
        cls.refs_block = cls.text.split("## References", 1)[1].split("## Figure captions", 1)[0]
        cls.ref_entries = [
            line.strip() for line in cls.refs_block.splitlines()
            if line.strip() and line.strip() != "---"
        ]
        cls.bib_text = BIB.read_text(encoding="utf-8")
        cls.bib = parse_bib(cls.bib_text)
        cls.bib_by_key = {e["key"]: e for e in cls.bib}
        cls.docx = load_docx(DOCX)
        cls.items = cls.docx["items"]
        cls.body_text = norm(" ".join(
            item["text"] if item["kind"] == "p" else " ".join(
                cell["text"] for row in item["rows"] for cell in row["cells"]
            )
            for item in cls.items
        ))
        with REGISTER.open(encoding="utf-8", newline="") as handle:
            cls.register = list(csv.DictReader(handle))
        cls.figures = {r["label"]: r for r in cls.register if r["item_type"] == "figure"}

    # ------------------------------------------------------------- deliverables
    def test_deliverables_exist_and_docx_is_readable_package(self) -> None:
        self.assertEqual(DOCX.relative_to(ROOT).as_posix(), "docs/manuscript/nigeria_freshwater_dynamics_2018_2025_manuscript.docx")
        self.assertEqual(BIB.relative_to(ROOT).as_posix(), "docs/manuscript/references.bib")
        self.assertTrue(DOCX.is_file(), "Word manuscript missing")
        self.assertTrue(BIB.is_file(), "BibTeX bibliography missing")
        self.assertGreater(DOCX.stat().st_size, 1_000_000, "DOCX unexpectedly small (figures missing?)")
        self.assertGreater(BIB.stat().st_size, 10_000, "BibTeX file unexpectedly small")

        names = set(self.docx["names"])
        for required in [
            "[Content_Types].xml", "_rels/.rels", "word/document.xml", "word/styles.xml",
            "word/_rels/document.xml.rels", "word/header1.xml", "word/footer1.xml",
            "docProps/core.xml",
        ]:
            self.assertIn(required, names, f"missing OOXML part: {required}")
        self.assertFalse(any("vbaProject" in n for n in names), "macro-enabled content present")
        self.assertFalse(any("embeddings/" in n for n in names), "unexpected embedded object")
        # Every XML part parses.
        for name, data in self.docx["files"].items():
            if name.endswith((".xml", ".rels")):
                ET.fromstring(data)
        # Core properties carry no invented person or submission claim.
        core = self.docx["core"]
        self.assertEqual(norm(core["title"]), norm(strip_md(self.lines[0].lstrip("# "))))
        self.assertEqual(core["creator"], "Nigeria Freshwater Dynamics project")
        self.assertEqual(core["lastModifiedBy"], "Nigeria Freshwater Dynamics project")
        self.assertIn("internal review draft", core["description"].lower())
        self.assertIn("not submission-ready", core["description"].lower())
        self.assertIn("0 independently accepted references and 0 independent validation sites", core["description"])

    def test_authoritative_markdown_and_task43_products_unchanged(self) -> None:
        for rel, (digest, size, line_count) in FROZEN_TASK43.items():
            path = ROOT / rel
            data = path.read_bytes()
            self.assertEqual(len(data), size, f"byte size changed: {rel}")
            self.assertEqual(sha256(data), digest, f"SHA-256 changed: {rel}")
            if line_count is not None:
                self.assertEqual(len(data.decode("utf-8").splitlines()), line_count, rel)
        self.assertEqual(len(self.ref_entries), 38)
        self.assertEqual(len(self.register), 21)

    # ------------------------------------------------------------- DOCX layout
    def test_docx_sections_front_matter_and_declarations(self) -> None:
        h1 = [i for i in self.items if i["kind"] == "p" and i["style"] == "Heading1"]
        h2 = [i for i in self.items if i["kind"] == "p" and i["style"] == "Heading2"]
        self.assertEqual([norm(i["text"]) for i in h1], REQUIRED_H1)
        md_h2 = [norm(strip_md(line[4:].strip())) for line in self.lines if line.startswith("### ")]
        self.assertEqual(len(md_h2), 36)
        self.assertEqual([norm(i["text"]) for i in h2], md_h2)

        title_items = [i for i in self.items if i["kind"] == "p" and i["style"] == "Title"]
        self.assertEqual(len(title_items), 1)
        self.assertEqual(norm(title_items[0]["text"]), norm(strip_md(self.lines[0].lstrip("# "))))
        self.assertEqual(self.items[0]["style"], "Title")
        self.assertEqual(self.items[1]["style"], "Subtitle")
        self.assertIn("First research manuscript", self.items[1]["text"])
        self.assertIn("Draft status: Complete first draft (Task 43)", self.body_text)
        self.assertIn("Internal scientific review draft", self.body_text)
        self.assertIn("Not validated for submission", self.body_text)

        abstract_idx = next(i for i, x in enumerate(self.items) if x["kind"] == "p" and x["text"] == "Abstract")
        keywords_idx = next(i for i, x in enumerate(self.items) if x["kind"] == "p" and x["text"].startswith("Keywords:"))
        self.assertGreater(keywords_idx, abstract_idx)
        keywords = self.items[keywords_idx]["text"]
        for keyword in [
            "inland freshwater ecosystems", "Nigeria", "wetlands", "rivers and streams",
            "floodplains", "Sentinel-1", "Sentinel-2", "reference sampling",
            "exploratory classification", "reproducibility",
        ]:
            self.assertIn(keyword, keywords)

        for lead_in in [
            "Ethics approval and consent to participate.",
            "Consent for publication.",
            "Competing interests.",
            "Funding.",
            "Authors' contributions.",
            "Acknowledgements.",
            "Use of AI-assisted tools.",
        ]:
            self.assertIn(lead_in, self.body_text, f"declaration lead-in missing: {lead_in}")
        # Unavailable information is explicitly labelled, not invented.
        self.assertIn("No project-specific funding information is recorded in the repository", self.body_text)
        self.assertIn("must be confirmed by all authors before submission", self.body_text)
        self.assertIn("The author list and CRediT contribution statement must be completed by the author team", self.body_text)
        self.assertIn("This study is a desk-based remote-sensing and public-data analysis", self.body_text)

    def test_docx_preserves_all_markdown_content(self) -> None:
        checked, missing = 0, []
        in_code = False
        for number, line in enumerate(self.lines, 1):
            stripped = line.strip()
            if stripped.startswith("```"):
                in_code = not in_code
                continue
            if not stripped or stripped == "---":
                continue
            if stripped.startswith("|"):
                if re.fullmatch(r"\|[\s:|-]+\|?", stripped):
                    continue
                for cell in stripped.strip("|").split("|"):
                    fragment = norm(strip_md(cell.strip()))
                    checked += 1
                    if fragment and fragment not in self.body_text:
                        missing.append((number, "cell", fragment[:100]))
                continue
            if in_code:
                fragment = norm(stripped)
            elif stripped.startswith("#"):
                fragment = norm(strip_md(re.sub(r"^#+\s*", "", stripped)))
            elif re.match(r"^\d+\.\s+", stripped):
                fragment = norm(strip_md(re.sub(r"^\d+\.\s+", "", stripped)))
            elif stripped.startswith("- "):
                fragment = norm(strip_md(stripped[2:]))
            else:
                fragment = norm(strip_md(stripped))
            checked += 1
            if fragment and fragment not in self.body_text:
                missing.append((number, "line", fragment[:100]))
        self.assertEqual(missing, [], f"Markdown content missing from DOCX: {missing[:10]}")
        self.assertGreaterEqual(checked, 590)
        # No raw Markdown artefacts leaked into the rendered text.
        self.assertNotIn("**", self.body_text)
        self.assertNotIn("](", self.body_text)
        self.assertNotIn("`", self.body_text)
        self.assertNotIn("## ", self.body_text)
        # Code block commands are rendered verbatim in a monospace font.
        code_paragraphs = [
            item for item in self.items
            if item["kind"] == "p" and "python -X utf8 -m pilot.classification.task41_exploratory --root ." in item["text"]
        ]
        self.assertEqual(len(code_paragraphs), 1)
        code_runs = [
            r for p in self.docx["document"].iter(W + "p")
            if "task41_exploratory --root ." in "".join(t.text or "" for t in p.iter(W + "t"))
            for r in p.iter(W + "r")
        ]
        self.assertTrue(code_runs)
        self.assertTrue(all(r.find(W + "rPr/" + W + "rFonts").get(W + "ascii") == "Consolas" for r in code_runs))
        self.assertIn("python -X utf8 -m unittest tests.test_task41_exploratory tests.test_task42_remaining_classes tests.test_task43_manuscript -v", self.body_text)

    def test_docx_tables_formatting_and_numbering(self) -> None:
        tables = [item for item in self.items if item["kind"] == "tbl"]
        self.assertEqual(len(tables), 10)
        md_tables = markdown_tables(self.text)
        self.assertEqual(len(md_tables), 10)
        self.assertEqual([(len(t["rows"]), len(t["rows"][0]["cells"])) for t in tables], EXPECTED_TABLE_SHAPES)

        for number, (table, md_rows) in enumerate(zip(tables, md_tables), 1):
            self.assertEqual(len(table["rows"]), len(md_rows), f"Table {number} row count")
            self.assertEqual(len(table["rows"][0]["cells"]), len(md_rows[0]), f"Table {number} column count")
            for r, (row, md_row) in enumerate(zip(table["rows"], md_rows), 1):
                self.assertEqual(len(row["cells"]), len(md_row), f"Table {number} row {r} width")
                for c, (cell, md_cell) in enumerate(zip(row["cells"], md_row), 1):
                    self.assertEqual(norm(cell["text"]), norm(md_cell), f"Table {number} cell {r},{c} text differs")
                self.assertTrue(row["cant_split"], f"Table {number} row {r} may split across pages")
            # Header row: repeated on page breaks, dark blue shading, white text.
            header = table["rows"][0]
            self.assertTrue(header["header"], f"Table {number} header row not marked to repeat")
            for cell in header["cells"]:
                self.assertEqual(cell["fill"], "1F3864", f"Table {number} header shading")
                self.assertIn("FFFFFF", cell["colors"], f"Table {number} header text colour")
            # Fixed layout and widths within the 16.6 cm text column.
            self.assertLessEqual(sum(table["grid"]), 9450, f"Table {number} grid wider than text column")
            self.assertTrue(all(500 <= w <= 6000 for w in table["grid"]), f"Table {number} implausible column width")
            tblpr = None
            for candidate in self.docx["document"].iter(W + "tbl"):
                if len(candidate.findall(W + "tblGrid/" + W + "gridCol")) == len(table["grid"]):
                    tblpr = candidate.find(W + "tblPr")
                    if [int(g.get(W + "w")) for g in candidate.findall(W + "tblGrid/" + W + "gridCol")] == table["grid"]:
                        break
            self.assertIsNotNone(tblpr)
            self.assertIsNotNone(tblpr.find(W + "tblLayout"), f"Table {number} lacks fixed layout")
            self.assertEqual(tblpr.find(W + "tblLayout").get(W + "type"), "fixed")
            # The numbered caption immediately precedes the table and stays with it.
            idx = next(i for i, item in enumerate(self.items) if item is table)
            prev = self.items[idx - 1]
            self.assertEqual(prev["kind"], "p")
            self.assertEqual(prev["style"], "Caption")
            self.assertTrue(prev["text"].startswith(f"Table {number}."), f"Table {number} caption not directly before table")
            self.assertTrue(prev["keep_next"], f"Table {number} caption not kept with table")
            self.assertIn(f"**Table {number}.", self.text)

        # Captions 1-10 appear once each in the body, in order.
        body_captions = [i["text"] for i in self.items if i["kind"] == "p" and i["style"] == "Caption" and i["text"].startswith("Table ")]
        self.assertEqual([c.split(".")[0] for c in body_captions], [f"Table {n}" for n in range(1, 11)])

        # Key gate-bearing table contents.
        table6 = norm(" ".join(c["text"] for row in tables[5]["rows"] for c in row["cells"]))
        self.assertIn("Independently accepted reference labels", table6)
        self.assertIn("Independent validation sites", table6)
        self.assertIn("0", table6)
        table9_caption = self.items[next(i for i, x in enumerate(self.items) if x["kind"] == "p" and x["text"].startswith("Table 9."))]["text"]
        self.assertIn("not independent validation and not accuracy", table9_caption.lower())
        table9 = norm(" ".join(c["text"] for row in tables[8]["rows"] for c in row["cells"]))
        self.assertIn("168 / 174 = 96.55%", table9)
        self.assertIn("119 / 123 = 96.75%", table9)
        table10 = norm(" ".join(c["text"] for row in tables[9]["rows"] for c in row["cells"]))
        self.assertIn("5,844", table10)
        self.assertIn("unresolved", table10.lower())

    def test_docx_figures_embedded_and_captions_correct(self) -> None:
        media = self.docx["media"]
        self.assertEqual(len(media), 11, "expected 11 embedded figure images")
        registered_hashes = {row["sha256_png"]: label for label, row in self.figures.items()}
        self.assertEqual(set(self.docx["media_hashes"]), set(registered_hashes), "embedded images do not match registered PNGs")
        for digest, name in self.docx["media_hashes"].items():
            self.assertTrue(name.endswith(".png"))
            self.assertEqual(registered_hashes[digest], self.figures[registered_hashes[digest]]["label"])
        image_rels = [r for r in self.docx["rels"].values() if r["type"].endswith("/image")]
        self.assertEqual(len(image_rels), 11)
        self.assertTrue(all(r["mode"] != "External" for r in image_rels), "image relationship must be internal")
        for rel in image_rels:
            self.assertIn("word/" + rel["target"], self.docx["files"])

        md_captions = markdown_figure_captions(self.text)
        self.assertEqual(list(md_captions), [f"Figure {i}" for i in range(1, 11)] + ["Figure S1"])

        # Figures are inline pictures followed immediately by their captions.
        placed: list[tuple[str, str]] = []
        for i, item in enumerate(self.items):
            if item["kind"] == "p" and item["drawings"]:
                self.assertEqual(len(item["drawings"]), 1)
                self.assertEqual(item["jc"], "center", "figure image not centred")
                self.assertTrue(item["keep_next"], "figure image not kept with caption")
                cx, cy = item["drawings"][0]
                self.assertLessEqual(cx, int(16.6 * 360000), "figure wider than text column")
                self.assertLessEqual(cy, int(18.5 * 360000), "figure too tall for page")
                caption = self.items[i + 1]
                self.assertEqual(caption["kind"], "p")
                self.assertEqual(caption["style"], "Caption")
                match = re.match(r"^(Figure (?:S1|\d+))\.", caption["text"])
                self.assertIsNotNone(match, f"caption missing after figure: {caption['text'][:60]}")
                placed.append((match.group(1), norm(caption["text"])))
        self.assertEqual([label for label, _ in placed], EXPECTED_FIGURE_ORDER)
        for label, caption_text in placed:
            self.assertEqual(caption_text, md_captions[label], f"caption text differs for {label}")
        # Each placed figure follows the paragraph that calls it out; supplementary
        # Figure S1 is placed with Figure 6 and shares that callout paragraph.
        drawing_indices = [j for j, x in enumerate(self.items) if x["kind"] == "p" and x["drawings"]]
        for (label, _), i in zip(placed, drawing_indices):
            j = i - 1
            while j >= 0 and self.items[j]["kind"] == "p" and (
                self.items[j]["drawings"] or self.items[j]["style"] == "Caption"
            ):
                j -= 1
            self.assertGreaterEqual(j, 0)
            self.assertEqual(self.items[j]["kind"], "p")
            callout = self.items[j]["text"]
            if label in callout:
                continue
            # Plural callouts such as "Figures 9 and 10" or "Figures 3-5".
            number = label.split(" ", 1)[1]
            mentioned = False
            for plural in re.finditer(r"Figures?\s+([0-9S][0-9S\u2013\-, and]*)", callout):
                segment = plural.group(1)
                tokens = re.findall(r"S?\d+", segment)
                if number in tokens:
                    mentioned = True
                if number.isdigit():
                    for low, high in re.findall(r"(\d+)[\u2013\-](\d+)", segment):
                        if int(low) <= int(number) <= int(high):
                            mentioned = True
            self.assertTrue(mentioned, f"{label} placed without a preceding callout")

        # Figure captions section repeats all 11 captions in numeric order.
        cap_start = next(i for i, x in enumerate(self.items) if x["kind"] == "p" and x["text"] == "Figure captions")
        tail_captions = [x for x in self.items[cap_start + 1:] if x["kind"] == "p" and x["style"] == "Caption"]
        self.assertEqual(len(tail_captions), 11)
        self.assertEqual([re.match(r"^(Figure (?:S1|\d+))\.", x["text"]).group(1) for x in tail_captions],
                         [f"Figure {i}" for i in range(1, 11)] + ["Figure S1"])
        for x in tail_captions:
            label = re.match(r"^(Figure (?:S1|\d+))\.", x["text"]).group(1)
            self.assertEqual(norm(x["text"]), md_captions[label], f"caption-list text differs for {label}")
        # The final provenance note from the Markdown follows the caption list.
        tail_notes = [x["text"] for x in self.items[cap_start + 1:] if x["kind"] == "p" and x["style"] == "Normal" and x["text"].strip()]
        self.assertEqual(len(tail_notes), 1)
        self.assertIn("Manuscript drafted as Task 43.", tail_notes[0])
        self.assertIn("Scientific status: internal review draft; not submission-ready pending independent reference data and validation.", tail_notes[0])
        self.assertIn("task43_final_scientific_readiness_and_manuscript_gate.md", tail_notes[0])

    def test_docx_page_setup_header_footer_and_page_numbers(self) -> None:
        page = self.docx["page"]
        self.assertEqual((page["w"], page["h"]), (11906, 16838), "page size is not A4")
        margins = self.docx["margins"]
        for side in ("top", "right", "bottom", "left"):
            self.assertEqual(margins[side], 1247, f"margin {side} not 2.2 cm")
        self.assertEqual(margins["header"], 567)
        self.assertEqual(margins["footer"], 567)
        self.assertEqual(len(self.docx["header_text"]), 1)
        self.assertEqual(len(self.docx["footer_text"]), 1)
        header = norm(self.docx["header_text"][0])
        self.assertIn("Nigeria inland freshwater ecosystems (2018\u20132025) \u2014 manuscript", header)
        self.assertIn("Internal review draft \u2014 not submission-ready", header)
        footer_instr = [i.strip() for i in self.docx["footer_instr"]]
        self.assertEqual(footer_instr, ["PAGE", "NUMPAGES"], "footer lacks PAGE/NUMPAGES fields")
        footer_root = ET.fromstring(self.docx["files"]["word/footer1.xml"])
        field_types = [f.get(W + "fldCharType") for f in footer_root.iter(W + "fldChar")]
        self.assertEqual(field_types.count("begin"), 2)
        self.assertEqual(field_types.count("separate"), 2)
        self.assertEqual(field_types.count("end"), 2)
        self.assertIn("Page", self.docx["footer_text"][0])

        # Page breaks isolate the References and Figure captions sections.
        for heading in ("References", "Figure captions"):
            idx = next(i for i, x in enumerate(self.items) if x["kind"] == "p" and x["text"] == heading and x["style"] == "Heading1")
            prev = self.items[idx - 1]
            self.assertEqual(prev["kind"], "p")
            self.assertTrue(prev["page_break"], f"no page break before {heading}")

        # Professional, consistent typography.
        styles = self.docx["styles"]
        self.assertEqual(styles["Normal"]["font"], "Times New Roman")
        self.assertEqual(styles["Normal"]["size"], 22)
        self.assertEqual(styles["Normal"]["jc"], "both")
        self.assertEqual(styles["Title"]["size"], 40)
        self.assertTrue(styles["Title"]["b"])
        self.assertEqual(styles["Heading1"]["font"], "Times New Roman")
        self.assertEqual(styles["Heading1"]["size"], 30)
        self.assertEqual(styles["Heading1"]["color"], "1F3864")
        self.assertTrue(styles["Heading1"]["keep_next"])
        self.assertEqual(styles["Heading2"]["size"], 25)
        self.assertEqual(styles["Heading2"]["color"], "1F3864")
        self.assertTrue(styles["Heading2"]["keep_next"])
        self.assertEqual(styles["Caption"]["size"], 19)
        self.assertFalse(styles["Caption"]["b"])
        self.assertFalse(styles["Caption"]["i"])
        fonts = set()
        for run in self.docx["document"].iter(W + "r"):
            rfonts = run.find(W + "rPr/" + W + "rFonts")
            if rfonts is not None:
                fonts.add(rfonts.get(W + "ascii"))
        self.assertLessEqual(fonts, {"Times New Roman", "Consolas"})

    def test_docx_hyperlinks_are_relative_and_resolve(self) -> None:
        rels = self.docx["rels"]
        hyperlink_rels = {rid: r for rid, r in rels.items() if r["type"].endswith("/hyperlink")}
        self.assertGreaterEqual(len(hyperlink_rels), 29)
        self.assertTrue(all(r["mode"] == "External" for r in hyperlink_rels.values()))
        used_ids = {rid for item in self.items if item["kind"] == "p" for rid in item["hyperlink_ids"]}
        self.assertEqual(used_ids, set(hyperlink_rels), "hyperlink relationship unused or dangling")
        targets = {r["target"] for r in hyperlink_rels.values()}
        for target in targets:
            self.assertFalse(Path(target).is_absolute(), f"absolute hyperlink target: {target}")
            self.assertNotRegex(target, r"^[A-Za-z]:[\\/]")
            self.assertNotIn("\\", target)
            self.assertFalse(target.startswith(("file:", "http://", "https://")), target)
            self.assertTrue((DOCX.parent / target).resolve().is_file(), f"broken relative hyperlink: {target}")
        # Every link target in the Markdown appears in the DOCX relationships.
        md_links = set(re.findall(r"\]\(([^)]+)\)", self.text))
        self.assertEqual(md_links, targets)

    # ----------------------------------------------------------- bibliography
    def test_bibliography_structure_types_and_dois(self) -> None:
        self.assertEqual(len(self.bib), 38, "expected 38 BibTeX entries")
        self.assertEqual(len(self.bib_by_key), 38, "duplicate BibTeX keys")
        self.assertEqual(set(self.bib_by_key), set(EXPECTED_BIB))
        self.assertGreaterEqual(self.bib_text.count("@"), 38)
        for key in self.bib_by_key:
            self.assertRegex(key, r"^[a-z][a-z0-9]+$", f"non-canonical key: {key}")
        types = {e["type"] for e in self.bib}
        self.assertLessEqual(types, {"article", "misc", "techreport"})
        self.assertEqual(sum(e["type"] == "article" for e in self.bib), 29)
        self.assertEqual(sum(e["type"] == "misc" for e in self.bib), 8)
        self.assertEqual(sum(e["type"] == "techreport" for e in self.bib), 1)

        dois, titles = [], []
        for key, expected in EXPECTED_BIB.items():
            entry = self.bib_by_key[key]
            fields = entry["fields"]
            etype, year, volume, number, pages, doi, authors = expected
            self.assertEqual(entry["type"], etype, key)
            self.assertEqual(fields.get("year"), year, key)
            self.assertEqual(fields.get("volume"), volume, key)
            self.assertEqual(fields.get("number"), number, key)
            self.assertEqual(fields.get("pages"), pages, key)
            self.assertEqual(fields.get("doi"), doi, key)
            for required in ("author", "title", "year"):
                self.assertTrue(fields.get(required, "").strip(), f"{key} missing {required}")
            if etype == "article":
                self.assertTrue(fields.get("journal", "").strip(), f"{key} missing journal")
            if etype == "techreport":
                self.assertTrue(fields.get("institution", "").strip(), f"{key} missing institution")
            if etype == "misc":
                self.assertTrue(fields.get("howpublished", "").strip() or fields.get("url", "").strip(), f"{key} missing publisher/url")
            author_field = fields["author"]
            self.assertEqual(author_field.count(" and ") + 1, authors, f"{key} author list length")
            if doi:
                self.assertRegex(doi, r"^10\.\d{4,9}/\S+$", f"malformed DOI: {doi}")
                self.assertEqual(fields.get("url"), f"https://doi.org/{doi}", f"{key} URL must be the DOI URL")
                dois.append(doi.lower())
            else:
                self.assertIn(key, NO_DOI_KEYS, f"{key} unexpectedly lacks a DOI")
                self.assertIn("no doi", fields.get("note", "").lower(), f"{key} must flag the missing DOI")
            titles.append(alpha_norm(fields["title"]))
        self.assertEqual(len(dois), 35)
        self.assertEqual(len(set(dois)), 35, "duplicate DOIs in bibliography")
        self.assertEqual(len(set(titles)), 38, "duplicate titles in bibliography")
        self.assertEqual({k for k, e in self.bib_by_key.items() if not e["fields"].get("doi")}, NO_DOI_KEYS)
        # The three DOI-less entries are flagged for manual verification.
        self.assertIn("manual verification", self.bib_by_key["lehner2022hydroatlas"]["fields"]["note"].lower())
        self.assertIn("no doi", self.bib_by_key["geoboundaries2026nigeria"]["fields"]["note"].lower())
        self.assertIn("no doi", self.bib_by_key["openstreetmap20172018"]["fields"]["note"].lower())
        # DOI set matches the manuscript reference list exactly.
        md_dois = {d.rstrip(".,;)").lower() for d in re.findall(r"https://doi\.org/(\S+)", self.refs_block)}
        self.assertEqual(set(dois), md_dois)
        # No entry is labelled "further reading" or left unverified.
        self.assertNotIn("further reading", self.bib_text.lower())

    def test_bibliography_notes_and_metadata_flags(self) -> None:
        notes = {k: e["fields"].get("note", "") for k, e in self.bib_by_key.items()}
        self.assertIn("Bibliographic record only", notes["akinpelu2025riparian"])
        self.assertIn("no findings used", notes["akinpelu2025riparian"])
        self.assertIn("published online 2024", notes["akinyemi2025landtransformation"].lower())
        self.assertIn("online 2024", notes["akinpelu2025riparian"].lower())
        self.assertIn("issue year 2025", notes["akinpelu2025riparian"].lower())
        self.assertIn("corporate author", notes["copernicusdem2022glo30"])
        self.assertIn("Copernicus DEM", notes["copernicusdem2022glo30"])
        self.assertIn("corporate author", notes["globaldamwatch2024gdw"])
        self.assertIn("Lehner et al. (2024)", notes["globaldamwatch2024gdw"])
        self.assertIn("NGA-ADM0-39225661", notes["geoboundaries2026nigeria"])
        self.assertIn("2017", notes["openstreetmap20172018"])
        self.assertIn("2018", notes["openstreetmap20172018"])
        self.assertIn("Open Database License", notes["openstreetmap20172018"])
        self.assertIn("2020a", notes["usgseros2020landsat7"])
        self.assertIn("2020b", notes["usgseros2020landsat8"])
        self.assertIn("DataCite publication year 2020", notes["usgseros2020landsat7"])
        self.assertIn("DataCite publication year 2020", notes["usgseros2020landsat8"])
        self.assertIn("HydroATLAS technical documentation v1.0.1", notes["lehner2022hydroatlas"])
        self.assertIn("not by author-year", notes["lehner2022hydroatlas"])
        self.assertIn("lehner2022hydroatlas", notes["lehner2022lake"])
        self.assertIn("Lehner et al. (2022)", notes["lehner2022lake"])
        for key in ("du2018surfacewater", "peng2023continentalwetland", "shen2020chirps"):
            self.assertIn("Author list completed from DOI metadata", notes[key], key)
            self.assertIn("first six authors", notes[key], key)
        for key in ("lehner2025glwdpaper", "lehner2025glwddataset", "lehner2024gdwpaper", "linke2019hydroatlas", "roberts2017crossvalidation", "zanaga2022worldcover"):
            self.assertIn("abbreviated with et al.", notes[key], key)
            self.assertIn("and others", self.bib_by_key[key]["fields"]["author"], key)
        # Verified metadata added where the manuscript list omitted it.
        self.assertEqual(self.bib_by_key["borisade2021riparian"]["fields"]["volume"], "5")
        self.assertEqual(self.bib_by_key["borisade2021riparian"]["fields"]["pages"], "100099")
        self.assertEqual(self.bib_by_key["koko2021urban"]["fields"]["number"], "1")
        self.assertEqual(self.bib_by_key["koko2021urban"]["fields"]["pages"], "631--652")
        self.assertEqual(self.bib_by_key["du2018surfacewater"]["fields"]["volume"], "213")
        self.assertEqual(self.bib_by_key["du2018surfacewater"]["fields"]["pages"], "1--17")
        self.assertEqual(self.bib_by_key["shen2020chirps"]["fields"]["volume"], "591")
        self.assertEqual(self.bib_by_key["shen2020chirps"]["fields"]["pages"], "125284")

    def test_every_reference_entry_maps_to_exactly_one_bib_entry(self) -> None:
        self.assertEqual(len(self.ref_entries), 38)
        seen_keys: list[str] = []
        for entry in self.ref_entries:
            doi_match = re.search(r"https://doi\.org/(\S+)", entry)
            if doi_match:
                doi = doi_match.group(1).rstrip(".,;)").lower()
                matches = [k for k, e in self.bib_by_key.items() if e["fields"].get("doi", "").lower() == doi]
                self.assertEqual(len(matches), 1, f"manuscript entry DOI {doi} maps to {matches}")
                key = matches[0]
            else:
                if entry.startswith("geoBoundaries (2026)"):
                    key = "geoboundaries2026nigeria"
                elif entry.startswith("Lehner, B. (2022) *HydroATLAS Technical Documentation"):
                    key = "lehner2022hydroatlas"
                elif entry.startswith("OpenStreetMap contributors (2017\u20132018)"):
                    key = "openstreetmap20172018"
                else:
                    self.fail(f"DOI-less manuscript reference not mapped: {entry[:80]}")
            seen_keys.append(key)
            fields = self.bib_by_key[key]["fields"]
            # Author-year label in the manuscript entry is preserved in the bib.
            md_surname = re.match(r"^([A-Za-z][A-Za-z\-]+)", entry).group(1)
            md_year = re.search(r"\(([0-9]{4}[a-z]?(?:[^)]*[0-9]{4})?)\)", entry).group(1)
            self.assertIn(md_surname, fields["author"], key)
            self.assertTrue(fields["year"].startswith(md_year[:4]), f"{key} year {fields['year']} vs {md_year}")
            if key == "openstreetmap20172018":
                self.assertEqual(fields["year"], "2017--2018")
            # The opening title words of the bib entry appear in the manuscript entry.
            if key == "openstreetmap20172018":
                self.assertIn("openstreetmap", alpha_norm(entry))
            else:
                title_tokens = alpha_norm(fields["title"]).split()
                self.assertGreaterEqual(len(title_tokens), 5, key)
                self.assertIn(" ".join(title_tokens[:6]), alpha_norm(entry), f"{key} title differs from manuscript reference")
        self.assertEqual(len(seen_keys), 38)
        self.assertEqual(set(seen_keys), set(self.bib_by_key), "reference entries and bib keys diverge")
        # Dataset/report reference types.
        for key in ("copernicusdem2022glo30", "geoboundaries2026nigeria", "globaldamwatch2024gdw",
                    "lehner2025glwddataset", "openstreetmap20172018", "usgseros2020landsat7",
                    "usgseros2020landsat8", "zanaga2022worldcover"):
            self.assertEqual(self.bib_by_key[key]["type"], "misc", key)
        self.assertEqual(self.bib_by_key["lehner2022hydroatlas"]["type"], "techreport")

    def test_citation_consistency_every_citation_and_every_entry(self) -> None:
        candidates: set[tuple[str, str]] = set()
        for match in re.finditer(r"([A-Za-z][A-Za-z\-]+) et al\.,?\s*\(?\s*([0-9]{4}[a-z]?)(?=\s*[,;)])", self.body):
            candidates.add((match.group(1), match.group(2)))
        for match in re.finditer(r"([A-Za-z][A-Za-z\-]+) et al\.,\s*([0-9]{4}[a-z]?),\s*([0-9]{4}[a-z]?)", self.body):
            candidates.add((match.group(1), match.group(3)))
        for match in re.finditer(r"([A-Z][A-Za-z\-]+) and (?:[A-Z][A-Za-z\-]+ )?[A-Z][A-Za-z\-]+(?:,| \()\s*([0-9]{4})", self.body):
            candidates.add((match.group(1), match.group(2)))
        self.assertGreaterEqual(len(candidates), 28)
        unresolved = sorted(c for c in candidates if c not in CITATION_TO_KEY)
        self.assertEqual(unresolved, [], f"in-text citations without a BibTeX entry: {unresolved}")

        cited_keys = {CITATION_TO_KEY[c] for c in candidates}
        for surname, year, literal in EXPLICIT_CITATIONS:
            self.assertIn((surname, year), CITATION_TO_KEY)
            self.assertIn(literal, self.body, f"explicit body citation missing: {literal}")
            cited_keys.add(CITATION_TO_KEY[(surname, year)])

        # Lehner (2022) disambiguation: author-year citations use the multi-author
        # lake paper; the single-author HydroATLAS documentation is cited by its
        # title/version in Data availability (not as further reading).
        self.assertIn(("Lehner", "2022"), candidates)
        self.assertIn("HydroATLAS technical documentation v1.0.1", self.body)
        self.assertIn("HydroATLAS Technical Documentation v1.0.1", self.refs_block)
        self.assertIn("Lehner et al. (2022)", self.body)
        self.assertIn("not by author-year", self.bib_by_key["lehner2022hydroatlas"]["fields"]["note"])
        self.assertEqual(self.bib_by_key["lehner2022lake"]["fields"]["author"].count(" and "), 3)
        self.assertEqual(self.bib_by_key["lehner2022hydroatlas"]["fields"]["author"], "Lehner, B.")
        cited_keys.add("lehner2022hydroatlas")

        # Lehner 2025a (paper) and 2025b (dataset) are both cited.
        self.assertIn("Lehner et al., 2025a, 2025b", self.body)
        self.assertIn(("Lehner", "2025a"), candidates)
        self.assertIn(("Lehner", "2025b"), candidates)
        self.assertNotIn("Lehner et al., 2025)", self.body)

        self.assertEqual(cited_keys, set(self.bib_by_key), "uncited or unmatched bibliography entries")
        self.assertEqual(len(cited_keys), 38)
        # Author-year keys are unique; 37 labels cover the 38 entries because the
        # single-author HydroATLAS documentation shares "Lehner (2022)" with the
        # lake paper and is cited by documentation title instead.
        self.assertEqual(len(set(CITATION_TO_KEY.values())), 37)
        self.assertEqual(len(CITATION_TO_KEY), 37)
        self.assertNotIn("lehner2022hydroatlas", CITATION_TO_KEY.values())

    # ---------------------------------------------------- gate and safety
    def test_scientific_gate_statements_preserved_in_docx(self) -> None:
        text = self.body_text
        preserved = [
            "0 independently accepted references and 0 independent validation sites",
            "The national 2018\u20132025 objectives were not executed",
            "None of the three national objectives has been completed",
            "Internal scientific review draft",
            "Not validated for submission",
            "not submission-ready",
            "as a validated freshwater ecosystem map",
            "No causal or correlational pressure effect is estimated",
            "observed water is not an ecosystem class",
            "weak-label exploratory",
            "weak-label holdout agreement",
            "not independent validation and not accuracy",
            "not accuracy, not validation and not generalisation estimates",
            "provisional AI-assisted labels",
            "96.55%",
            "96.75%",
            "168/174 (96.55%)",
            "119/123 (96.75%)",
            "5,844",
            "unresolved conflict",
            "Task 41",
            "Task 42",
            "classes 2, 3 and 5",
            "Three of six classes were not modelled",
            "Natural lakes and ponds",
            "Reservoirs and artificial impoundments",
            "Freshwater swamps and vegetated wetlands",
            "Not modelled",
            "55,833 pixels (22.22% of the grid)",
            "0 pixels meet the project's optical support floor",
            "sarsen",
            "sar_backscatter",
            "were not combined",
            "was not combined with dry radar",
            "hydroperiod were not learned or mapped",
            "Task 39",
            "0 accepted labels",
            "150 unresolved original sites and 1,660 queued sites",
            "151 sites remained unresolved and 1,659 remained queued",
            "public release",
            "Confidential human-review submissions and reviewer identities are not public",
        ]
        for phrase in preserved:
            self.assertIn(phrase, text, f"required Task 43 statement missing from DOCX: {phrase}")
        lowered = text.lower()
        forbidden = [
            "96.55% accuracy", "96.75% accuracy", "accuracy of 96.55", "accuracy of 96.75",
            "overall accuracy of", "overall accuracy was", "validation accuracy",
            "validated accuracy", "achieved an accuracy", "accuracy of 28/28", "28/28 accuracy",
            "is a validated six-class map", "provides a validated six-class", "we present a validated",
            "national classification was completed", "completed the national 2018",
            "national 2018\u20132025 objectives were achieved", "we mapped nigeria",
            "national trend was", "caused by", "proves that", "confirmed that", "ground truth",
            "reference labels were obtained",
        ]
        for phrase in forbidden:
            self.assertNotIn(phrase, lowered, f"prohibited claim phrase present in DOCX: {phrase}")

    def test_no_private_absolute_or_reference_document_content(self) -> None:
        checked = {
            "docx body": self.body_text,
            "bib": self.bib_text,
        }
        for name, content in checked.items():
            self.assertIsNone(re.search(r"[A-Za-z]:\\", content), f"absolute Windows path in {name}")
            self.assertNotIn("/Users/", content, name)
            self.assertNotIn("/home/", content, name)
            self.assertNotIn("result-of-blind", content, name)
            self.assertNotIn("data/private", content, name)
            self.assertNotIn("R0001", content, name)
            self.assertNotIn("R0008", content, name)
            self.assertNotIn("R0019", content, name)
            self.assertNotIn("R0023", content, name)
        # The groundwater presentation reference must not have contributed content.
        for term in ("groundwater", "hydrogeology", "aquifer", "prospective zone", "Maitumbi"):
            self.assertNotIn(term, self.body_text, f"unrelated reference-document content leaked into DOCX: {term}")
            self.assertNotIn(term, self.bib_text.lower(), f"unrelated content in bibliography: {term}")
        # DOCX relationships contain no local absolute paths.
        for rel in self.docx["rels"].values():
            self.assertNotIn("file:", rel["target"].lower())
            self.assertNotRegex(rel["target"], r"^[A-Za-z]:[\\/]")
            self.assertNotIn("\\", rel["target"])
            if rel["type"].endswith(("/hyperlink", "/image")):
                self.assertNotIn("result-of-blind", rel["target"])


if __name__ == "__main__":
    unittest.main()
