# Task 44 - Editable Word manuscript and BibTeX bibliography packaging

**Date:** 2026-12-30
**Base:** `2da61c6900a366bb9bd8c69efd824c435de2dae5` (Task 43 complete and pushed on `main`)
**Status:** Complete. Packaging only - no scientific analysis was redone, no manuscript claim was changed, no data or prior research product was modified. The Task 43 scientific readiness gate is unchanged: **internal review ready, not submission-ready, and not scientifically supported as a validated national or pilot classification**.

## 1. Deliverables

| Deliverable | Path | Size (bytes) | SHA-256 |
|---|---|---|---|
| Editable Word manuscript | `docs/manuscript/nigeria_freshwater_dynamics_2018_2025_manuscript.docx` | 5,695,447 | `a52789facb2c16c70b88d051433e866b9bf0bd99513e909b2112286ac59b5cd7` |
| BibTeX bibliography | `docs/manuscript/references.bib` | 18,057 | `fddb03b021ab0fe1183a3f58e00332937abfaa6e75b245c8d77897fd3b2eaa8d` |
| Validation tests | `tests/test_task44_word_manuscript.py` | 60,146 | `aab4719ec0a54f1a8e254649f0936c213d0cf4ab0176a3ce1b01ee70e3351659` |

The Word document was generated from the authoritative Task 43 Markdown manuscript using `python-docx 1.2.0` in a temporary dependency directory outside the repository (not committed). The test module uses only the Python standard library (`zipfile`, `xml.etree.ElementTree`, `csv`, `hashlib`, `re`, `unittest`) and files inside the repository, so it runs on the system Python without optional dependencies or network access.

## 2. Authoritative inputs left unchanged

Task 44 did not edit the Markdown manuscript or any Task 43 product. The test module pins their byte sizes, line counts and SHA-256 values:

| Task 43 product | Bytes | Lines/rows | SHA-256 | State |
|---|---|---|---|---|
| `docs/manuscript/nigeria_freshwater_dynamics_2018_2025_manuscript.md` | 107,246 | 599 lines | `5ddbd27e5ca96e2fc2d3f86c8c40d0a44b5007687ab49c7f776b1709f1f53764` | Unchanged |
| `docs/manuscript/claim_evidence_ledger.csv` | 42,623 | 87 data rows | `11738ffd915301ed23129470feb852263a2cba324cf14c7220c24858e79e3c2b` | Unchanged |
| `docs/manuscript/figure_table_register.csv` | 7,938 | 21 data rows | `4dedd9a93a239a73ae08a9e16e0630281c0206b7d3bc51c72911c1cdf2bbd927` | Unchanged |
| `docs/reports/task43_final_scientific_readiness_and_manuscript_gate.md` | 19,797 | - | `14ab051184af57769343ed998b020206bab8d1242c91bffb827ec0519e8c8cd4` | Unchanged |

No Markdown correction was necessary. The Word file is a rendering of the Markdown, not a revision of it; the Markdown remains authoritative.

## 3. Word manuscript verification

### 3.1 Package and readability

- Valid OOXML ZIP package: 30 members, `zipfile.testzip()` clean; every `.xml`/`.rels` part parses as XML; no macros (`vbaProject`) and no embedded OLE objects.
- Required parts present: `[Content_Types].xml`, `_rels/.rels`, `word/document.xml`, `word/styles.xml`, `word/_rels/document.xml.rels`, `word/header1.xml`, `word/footer1.xml`, `docProps/core.xml`.
- Independently opened with `python-docx 1.2.0`: 1 section, 288 body paragraphs, 10 tables, 11 inline shapes.
- Core properties: title equals the manuscript title; author and last-modified-by are the project name `Nigeria Freshwater Dynamics project` (no individual author invented); description records that this is an internal review draft, not submission-ready, with 0 independently accepted references and 0 independent validation sites.
- Header on every page: `Nigeria inland freshwater ecosystems (2018-2025) - manuscript` and `Internal review draft - not submission-ready`. Footer: `Page {PAGE} of {NUMPAGES}` with two well-formed `PAGE`/`NUMPAGES` fields (begin/separate/end each).

### 3.2 Page setup and typography

- A4 portrait, 21.0 x 29.7 cm, 2.2 cm margins on all sides, 1.0 cm header/footer distance; single section.
- Times New Roman throughout the body (Consolas only for the verbatim code block), 11 pt body text, justified, 1.15 line spacing.
- Style hierarchy: Title 20 pt bold black; Subtitle 12.5 pt dark gray `404040` (not italic); Heading 1 15 pt bold dark blue `1F3864` with keep-with-next; Heading 2 12.5 pt bold `1F3864` with keep-with-next; Caption 9.5 pt dark gray `262626`, not bold and not italic; Normal 11 pt Times New Roman.
- Body paragraph counts by style: Title 1, Subtitle 1, Normal 204, Heading 1 14, Heading 2 36, Caption 32.
- Page breaks isolate `References` and `Figure captions` from the preceding matter.

### 3.3 Sections and content preservation

- Front matter: title, subtitle, draft-status callout, companion links (ledger, register, gate report), Abstract, Keywords.
- Heading 1 sections in order (14): Abstract; 1. Introduction; 2. Study Area; 3. Data; 4. Methods; 5. Results; 6. Discussion; 7. Limitations; 8. Conclusion; Data availability; Code availability; Declarations; References; Figure captions.
- Heading 2 subsections (36) match the Markdown `###` headings one-for-one and in order.
- Declarations preserve every lead-in: Ethics approval and consent to participate; Consent for publication; Competing interests; Funding; Authors' contributions; Acknowledgements; Use of AI-assisted tools. Unavailable information is explicitly labelled, not invented (e.g. no project-specific funding recorded; author list and CRediT statement must be completed by the author team; desk-based public-data study).
- Content preservation: all **594** Markdown fragments (paragraphs, headings, list items, code lines and table cells) were located in the DOCX body text with **0 missing**. No raw Markdown artefacts (`**`, `](`, backticks, `## `) leak into the rendered text.
- The fenced code block commands appear verbatim in Consolas (e.g. the Task 41/42/43 test command).

### 3.4 Tables

- **10 tables** preserved, matching the 10 Markdown pipe tables cell-for-cell and in order; 84 table rows and 340 cells in total.
- Shapes (rows x columns): Table 1 6x4; Table 2 13x4; Table 3 7x5; Table 4 7x4; Table 5 7x5; Table 6 12x3; Table 7 14x2; Table 8 6x7; Table 9 3x5; Table 10 9x5.
- Formatting: numbered Caption paragraph (`Table N.`) immediately precedes each table and is kept with it; header row shaded `1F3864` with white bold text and marked to repeat across pages; alternating row shading `F2F5FA`; rows marked cannot-split; fixed table layout; borders and cell margins; total width within the 16.6 cm text column; 7.8-8.8 pt table text.
- Gate-bearing contents verified in the DOCX: Table 6 shows 0 independently accepted reference labels and 0 independent validation sites; Table 9 caption states weak-label agreement is not independent validation and not accuracy, with 168 / 174 = 96.55% and 119 / 123 = 96.75%; Table 10 retains 5,844 unresolved conflict pixels.

### 3.5 Figures

- **11 registered figures** embedded as inline PNG images; every embedded image's SHA-256 equals the registered PNG on disk; 11 internal image relationships, no external image links.
- Placement order (image followed immediately by its numbered, centred Caption paragraph, kept together, within the 16.6 x 18.5 cm frame): Figure 1, Figure 2, Figure 6, Figure S1, Figure 9, Figure 10, Figure 7, Figure 8, Figure 3, Figure 4, Figure 5. Each figure follows the body paragraph that calls it out (Figure S1 is placed with Figure 6 under their shared callout).
- The `Figure captions` section repeats all 11 captions in numeric order (Figures 1-10, Figure S1), each identical to the Markdown caption, followed by the final Task 43 provenance note.

### 3.6 Hyperlinks

- 29 external hyperlink relationships, all used and none dangling; every link target in the Markdown appears in the DOCX relationships.
- All targets are relative repository paths or https URLs; no absolute paths, no `file:` targets, no backslashes, and every relative target resolves to an existing file from `docs/manuscript/`.

## 4. BibTeX bibliography

### 4.1 Structure

- `references.bib` parses cleanly (stdlib parser in the test module; also verified with `bibtexparser 2.1.1`) to **38 entries**, 0 failed blocks, **38 unique keys** in canonical lower-case form.
- Entry types: **29 `@article`**, **8 `@misc`** (datasets and software records: Copernicus DEM, geoBoundaries, Global Dam Watch, GLWD v2 dataset, OpenStreetMap, USGS Landsat 7 and 8, ESA WorldCover) and **1 `@techreport`** (HydroATLAS technical documentation). The eight `@misc` records carry `howpublished`/publisher and/or `url`; every `@article` has a journal; the `@techreport` has an institution.
- Every entry has author, title and year. **35 entries carry a DOI** with `url = https://doi.org/<doi>`; the DOI set is unique and equals the manuscript's 35 DOIs exactly. **3 entries have no DOI** and each is flagged in its `note` for manual verification.
- 19 entries carry explanatory `note` fields documenting metadata provenance, corporate authors, online-versus-issue years, disambiguated keys and author-list completion.

### 4.2 DOI metadata verification

All 35 DOI-bearing entries were checked on 2026-12-30 against external metadata: OpenAlex for the journal articles; Crossref for Copernicus DEM, Peng et al. (2023) and Shen et al. (2020); DataCite for the two USGS Landsat records; figshare for Global Dam Watch and the GLWD v2 dataset; Zenodo for ESA WorldCover. The DOI, title, year, volume, issue, pages/article number and author list agree with the registered metadata, with the expected differences below recorded in `note` fields rather than silently changed:

| Entry | Verified metadata position | Action |
|---|---|---|
| `akinpelu2025riparian` | Bibliographic pointer only; abstract/full text not retrieved; published online 2024, issue year 2025; exact first-online day unverified | Issue year 2025 used; note flags online 2024 and unverified day |
| `akinyemi2025landtransformation` | Published online 2024; issue year 2025, 28(3), 945-965 | Issue year 2025 used; note records online 2024 |
| `copernicusdem2022glo30` | DOI record is a dataset published by the European Space Agency (with Airbus); record title "Copernicus DEM"; GLO-30 in description | Corporate author and fuller manuscript title retained; note flags the difference |
| `globaldamwatch2024gdw` | Figshare v1 dataset; corporate author Global Dam Watch; associated paper Lehner et al. (2024) | Corporate author retained; note records the association |
| `usgseros2020landsat7`, `usgseros2020landsat8` | DataCite publication year 2020 (OpenAlex shows 1999/2013) | Year 2020 per DataCite and manuscript; note records the discrepancy |
| `lehner2025glwdpaper`, `lehner2025glwddataset` | Distinct works sharing author and year | Disambiguated as `2025a` (ESSD paper) and `2025b` (figshare dataset); both cited |
| `lehner2022hydroatlas`, `lehner2022lake` | Distinct works sharing first author and year | Separate keys; see Section 5 |
| `du2018surfacewater`, `peng2023continentalwetland`, `shen2020chirps` | DOI metadata lists 8, 8 and 9 authors; the manuscript reference list names the first six without "et al." | Full author lists completed from DOI metadata; notes flag "verify before submission" |
| `lehner2025glwdpaper`, `lehner2025glwddataset`, `lehner2024gdwpaper`, `linke2019hydroatlas`, `roberts2017crossvalidation`, `zanaga2022worldcover` | Long author lists abbreviated with `and others` as in the manuscript | Notes flag the abbreviation |
| `shen2020chirps` | OpenAlex gave "Hong, Y. E."; Crossref confirms "Hong, Y." (9 authors) | Crossref-verified form used |

### 4.3 Missing or incomplete references for manual verification

- **No DOI (3):** `geoboundaries2026nigeria` (geoBoundaries NGA ADM0, release NGA-ADM0-39225661), `lehner2022hydroatlas` (HydroATLAS Technical Documentation v1.0.1), `openstreetmap20172018` (OpenStreetMap contributors, 2017-2018 snapshots, ODbL). Each note states "No DOI" and recommends manual verification.
- **Bibliographic-only source (1):** Akinpelu et al. (2025) - abstract and full text not retrieved; no findings attributed to it.
- **Abstract-only retrieval (2):** recorded in the Task 43 gate report blocker B11; metadata were verified from DOI records but the full texts were not used beyond abstract-level framing.
- **Supporting-paper volume/page metadata:** where the literature matrix lacked volume/page details they were not invented; verified values were added only from DOI metadata (e.g. Borisade et al. 2021 vol 5 art 100099; Koko et al. 2021 12(1) 631-652; Du et al. 2018 vol 213 pp 1-17; Shen et al. 2020 vol 591 art 125284).
- **Author-list completion (3):** Du et al. (2018), Peng et al. (2023) and Shen et al. (2020) - completed from DOI metadata; flagged "verify before submission".
- **Online-versus-issue year (2):** Akinyemi and Ifejika Speranza (2025) and Akinpelu et al. (2025) - issue year 2025 used; online 2024 recorded.

## 5. Citation consistency

- Author-year citations in the manuscript body (29 `et al.`/two-author candidates plus explicit citations such as `Small, 2011`, `Stehman, 2000`, `Copernicus DEM, 2022`, `Global Dam Watch, 2024`, `geoBoundaries, 2026`, `USGS EROS, 2020a, 2020b` and `OpenStreetMap snapshots`) all map to a BibTeX key; **0 unresolved citations**.
- Every one of the 38 reference-list entries maps to exactly one BibTeX entry by DOI (35) or by author-year/title (3 without DOI).
- **All 38 BibTeX entries are cited; 0 uncited entries; 0 entries labelled "further reading".**
- Lehner (2022) disambiguation: author-year citations `Lehner et al. (2022)` / `Lehner et al., 2022` map to the multi-author lake paper `lehner2022lake`; the single-author `lehner2022hydroatlas` technical documentation is cited as data-source documentation ("HydroATLAS technical documentation v1.0.1") in Data availability and Table 2, not by author-year, and its `note` says so. It is a data-source/documentation citation, not further reading.
- Lehner et al. (2025) is disambiguated as `2025a` (ESSD paper) and `2025b` (figshare dataset); both are cited and the un-suffixed form does not occur.
- Keys are unique and consistent; the 37 author-year labels cover the 38 entries because the HydroATLAS documentation shares "Lehner (2022)" with the lake paper and is cited by title/version.

## 6. Scientific gate and boundaries preserved in the DOCX

The test module checks that the rendered Word text preserves, among others:

- 0 independently accepted references and 0 independent validation sites; Task 39 public release 0 accepted labels, 150 unresolved original sites and 1,660 queued sites; local private intake counts only (151 unresolved, 1,659 queued), with confidential submissions and reviewer identities not public.
- The national 2018-2025 objectives were not executed and none of the three national objectives has been completed; the OBU 2018 cell is a bounded pilot.
- Task 41 is exploratory with provisional AI-assisted labels; Task 42 classes 4 and 6 are weak-label exploratory; classes 2, 3 and 5 were not modelled (three of six classes not modelled); natural lakes and ponds, reservoirs and artificial impoundments, and freshwater swamps and vegetated wetlands are listed as not modelled.
- 96.55% and 96.75% are weak-label holdout agreement, not independent validation and not accuracy; 28/28 is provisional-label agreement only.
- Observed water is not an ecosystem class; no causal or correlational pressure effect is estimated; the 5,844 unresolved conflict pixels are retained; wet optical support is sparse (55,833 pixels, 22.22% of the grid; 0 pixels meet the optical support floor; repaired indices 4.78-10.57%); dry and wet Sentinel-1 chains (`sarsen` 0.9.6 vs openEO `sar_backscatter`) were not combined; hydroperiod was not learned or mapped.
- Prohibited phrases (e.g. "96.55% accuracy", "validated accuracy", "national classification was completed", "we mapped Nigeria", "ground truth", "caused by", "proves that") are absent.

## 7. Privacy and boundaries

- No absolute Windows/POSIX paths, `result-of-blind`, `data/private` or reviewer/site identifiers appear in the DOCX text or the bibliography.
- The unrelated groundwater presentation `.docx` was used only as a layout/style reference; none of its scientific content (groundwater, hydrogeology, aquifer, prospective zone, Maitumbi) appears in the Word manuscript or bibliography, and the file itself remains untracked and uncommitted.
- The untracked `result-of-blind review/` folder was not inspected, staged or committed. No original data, `.env`, temporary logs or prior research products were staged or modified.

## 8. Tests and results

- Targeted Task 44 suite: `python -X utf8 -m unittest tests.test_task44_word_manuscript -v` - **14/14 passed** (deliverables/package validity, frozen Task 43 hashes, sections/front matter/declarations, 594-fragment content preservation, tables formatting/numbering, figures/captions/placement, page setup/header/footer/page fields/styles, hyperlinks, bibliography structure/types/DOIs, bibliography notes/metadata flags, reference-to-bib mapping, citation consistency, scientific gate statements/prohibited claims, privacy/no reference-document content).
- Targeted Task 43 suite: `python -X utf8 -m unittest tests.test_task43_manuscript -v` - **20/20 passed**, confirming the authoritative Markdown, ledger, register and gate report are unchanged and the Task 43 conclusions hold.
- Full suite: `python -u -X utf8 -m unittest discover -s tests -v` on system Python 3.12 - **622 tests, 613 passed, 9 skipped, 0 failed** (483.334 s), exit 0. This adds the 14 Task 44 tests to the Task 43 baseline of 608 tests (599 passed, 9 skipped).
- Only intended Task 44 files are staged by explicit path. Commit message: `docs: complete Word manuscript and bibliography packaging (Task 44)`; pushed to `origin/main` with `HEAD == origin/main`.
