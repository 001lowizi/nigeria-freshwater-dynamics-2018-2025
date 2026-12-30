# Task 43 — Final scientific readiness and manuscript gate

**Gate verdict: `internal_review_ready_not_submission_ready_not_scientifically_supported_as_validated_classification`.**

The first complete research manuscript — *Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland Freshwater Ecosystems in Nigeria (2018–2025)* — is delivered as an **internal scientific review draft**. The manuscript is suitable for internal review of the study design, pilot evidence, refusals and scientific limitations. It is **not submission-ready**, and it does **not** scientifically support a validated national or OBU classification: **0 independently accepted reference labels and 0 independent validation sites** exist, the national 2018–2025 objectives were not executed, and the OBU products remain descriptive or exploratory.

- Task: `PILOT-OBU-2018-TASK43` (manuscript and evidence synthesis only; no new remote sensing, model fitting, reference labels or map production)
- Baseline commit before Task 43: `e8c17dc2821242500ba145bc092d42a6dcacb4b6` (Task 42 completed and pushed)
- Branch: `main`
- Date: 30 December 2026
- Scope of Task 43: full manuscript draft, claim–evidence ledger, figure/table register, this readiness gate, manuscript validation tests, and progress/decision records. No original data, no Task 1–42 product and no map or table asset was modified or regenerated.

---

## 1. Three-level readiness gate

| Gate | Verdict | What it means | Basis |
|---|---|---|---|
| **G1 — Internal scientific review readiness** | **READY (pass)** | The draft is complete, internally consistent, source-traceable and honest about what was and was not executed; it can be circulated to internal reviewers and collaborators. | All required sections present; 10 main tables and 11 figures (Figures 1–10 and S1) captioned and registered; 87 claims traced in the ledger; tests pass; no unsupported national, accuracy or causal claim. |
| **G2 — Submission readiness** | **NOT READY (fail)** | The manuscript cannot be submitted to a journal in its current state. | **0 accepted independent reference labels; 0 independent validation sites**; no validated classification or national result; author list, CRediT contributions, funding and competing-interests statements are placeholders; no journal selected; no independent peer review; some supporting-paper metadata are incomplete and two sources were bibliographic-only or abstract-limited. |
| **G3 — Scientific support for a validated national or OBU classification** | **NOT SUPPORTED (fail)** | No map, area estimate, accuracy statistic or pressure finding from this project may be presented as a validated freshwater ecosystem classification. | National objectives unexecuted; 0 accepted references; classes 2, 3 and 5 not modelled; classes 4 and 6 weak-label exploratory only; class 1 fitted to provisional AI-assisted labels; weak-label/provisional holdout agreement is not accuracy; wet optical and radar evidence inadequate or incompatible; 5,844 unresolved conflict pixels; no causal pressure inference. |

**Overall:** the manuscript may be cited and circulated **only** with the evidential labels used in the text — internal review draft, exploratory/unvalidated pilot, descriptive observed-window diagnostic, provisional and weak labels, zero accepted independent references.

---

## 2. Delivered artifacts

| Artifact | Role | Size / count |
|---|---|---|
| `docs/manuscript/nigeria_freshwater_dynamics_2018_2025_manuscript.md` | Complete first research manuscript (not an outline) | 599 lines, 107,246 B |
| `docs/manuscript/claim_evidence_ledger.csv` | Claim-to-source ledger for numerical and interpretive claims | 87 rows; 39 distinct source files; 75 `verified_source_match`, 7 `qualitative_source_supported`, 5 `derived_arithmetic_from_source` |
| `docs/manuscript/figure_table_register.csv` | Figure/table register with relative asset paths, byte sizes and SHA-256 hashes | 21 rows: 11 figures (10 main + 1 supplementary) and 10 tables; every registered PNG/PDF exists and matches its size and hash |
| `docs/reports/task43_final_scientific_readiness_and_manuscript_gate.md` | This readiness gate and blocker register | — |
| `tests/test_task43_manuscript.py` | Automated validation of manuscript completeness, source-number fidelity, citation/reference consistency, register/ledger integrity and claim prohibitions | See Section 6. |
| `docs/reports/progress_report.md` | Task 43 status, test state and resource rows appended/updated | — |
| `docs/reports/decision_log.md` | Task 43 decisions and gate verdict recorded | — |

**Manuscript structure (verified by test):** title; abstract; keywords; Introduction (significance and evidence needs; objectives and what is reported); Study Area (national setting; OBU pilot); Data (Sentinel and terrain; public context and historical layers; reference status and blind-review intake); Methods (readiness gates, legend, observed-water diagnostic, context screening/candidates, reference frame and weak labels, Task 41 baseline, Task 42 weak models and conflict handling, wet audit, evaluation policy, unexecuted pressure framework); Results (10 subsections); Discussion (9 subsections); Limitations (12 numbered items); Conclusion; Data availability; Code availability; Declarations; References (38 entries); Figure captions (Figures 1–10 and S1).

**Figures:** all 11 figures reuse existing Task 26, Task 38, Task 41 and Task 42 map products; **no new map or figure was generated in Task 43**. Each figure is registered with its PNG/PDF relative path, byte size and SHA-256, and every file is present on disk.

**Tables:** Tables 1–10 are manuscript-native tables separating national objectives, data sources, legend, observation support, observed-window water, reference status, Task 41 model, Task 42 candidates/gates, weak-label agreement, and the combined exploratory map.

---

## 3. Manuscript evidence status (what the manuscript is permitted to state)

| Domain | Permitted statement | Excluded statement |
|---|---|---|
| National 2018–2025 objectives | The design, coverage audit and requirements are reported; the national work was **not executed**. Only 1 of 17 intersecting WorldCover tiles was acquired (N06E006); 16 are missing. | Any national map, national area estimate, national trend, 2018–2025 time series, national fragmentation result or national pressure attribution. |
| Independent reference data | **0 independently accepted reference labels; 0 independent validation sites.** Public Task 39 release remains 150 unresolved and 1,660 queued. The local private intake (4 candidate sites represented; 0 accepted; 151 unresolved; 1,659 queued) is reported as counts only without reviewer identities. | Calling inspected sites, provisional labels, weak candidates, or any satellite-derived layer “reference”, “validation”, “accepted” or “ground truth”. |
| Task 41 class-1 baseline | Exploratory binary response fitted to 126 provisional AI-assisted labels (53 class-1 High, 69 background High, 4 class-6 Medium) with 13 dry features and 500 trees. Map: 22,102 class-1 px (8.8408 km²), 228,139 background px, 1,034 withheld px. Holdout 28/28 and training 83/83 are **agreement with provisional labels only**. | Accuracy, precision, recall, F1, kappa, unbiased area, validated class-1 map, or treating code 0 as an ecosystem class or negative reference. |
| Task 42 classes 2–6 | 272 candidates. Classes 2 (74, 0 included), 3 (0 candidates) and 5 (10, 0 included) were **not modelled**; evidence gaps recorded. Classes 4 (81 included sites; 735 px) and 6 (46; 481 px) fitted as weak-label exploratory one-vs-rest models. Weak holdout agreement 168/174 (96.55%) and 119/123 (96.75%) is **weak-label agreement only, not independent validation and not accuracy**. | A validated six-class map, class-2/3/5 responses, accuracy claims for classes 4/6, or interpreting weak agreement/generalisation. |
| Combined exploratory map (Task 42) | Codes 0/1/4/6/253/254/255 with counts 221,954 / 16,308 / 83 / 311 / 5,741 / 5,844 / 1,034 px; 11,343 multi-response px, 5,499 margin-resolved, **5,844 unresolved (code 254)**; conflicts dominated by 1+4+6 (6,428 px; 4,701 unresolved). | Treating code 254 as a class, code 253 as a modelled class, code 0 as non-freshwater or negative reference, or the map as a six-class or unbiased-area product. |
| Observed-window water (Task 37/38 diagnostic) | At VV < −17.0 dB: dry 18,643 px (7.42%), wet 21,803 px (8.68%), both 14,479, dry-only 4,164, wet-only 7,324, neither 225,308; net +3,160 px (+16.95% relative to dry), reversing to −1,858 at −16 dB; 9,475 px within ±1 dB. Descriptive and threshold-sensitive. | Flood extent, seasonal water-area change, permanence/hydroperiod, drought or climate-change attribution, or a validated water map. |
| Wet-window data quality | Wet optical finite on 55,833 px (22.22%); **0 px meet the optical support floor**; stored indices physically invalid; repaired indices 4.78–10.57% finite (NDWI 10.57%, MNDWI 10.44%, NDVI 4.78%). Dry S1 used local `sarsen` 0.9.6 RTC and wet S1 used openEO `sar_backscatter`; **not combined**. | Wet-season feature frame, seasonal radar classifier, learned floodplain dynamics or sub-canopy water from the primary frame. |
| Context co-location | Descriptive counts only, e.g. GLWD code 33 at 220,050 px (87.57%) with mean combined wetland 60.8% and 196,318 remaining under >50% wetland; 36,039 code-33 positions on WorldCover cropland; 34 of 126 legacy code-33 candidates on cropland. Layers differ in date, scale and legend. | 2018 land-cover state, rice-paddy extent (code 33 is not “87.57% rice”), pressure measurement, or wetland-conversion inference. |
| Environmental pressures | Literature-motivated pressure domains and a future design are described. | Any estimated association, causal effect, attribution or national pressure finding; the pilot pressure framework was not executed. |

**Literature and bibliography:** the five mandated papers (Garba et al., 2023; Akinyemi & Ifejika Speranza, 2025; Sogno et al., 2024; Li et al., 2026; Akinpelu et al., 2025) anchor the background. Akinpelu et al. (2025) is used as a bibliographic pointer only; no findings are attributed to it. Other scholarly claims come from the literature matrix; dataset/software references come from the Task 38–42 provenance and platform records. The 38 reference-list entries (35 with DOIs) are a bibliography, not independent reference data — the reference-label count remains **0**.

---

## 4. Blockers to lifting the gate

| # | Blocker | Current evidence | What is required to lift it |
|---|---|---|---|
| B1 | **Zero independent accepted references / validation sites** | 0 accepted across all classes; public release 150 unresolved / 1,660 queued; private intake 0 accepted; weak and provisional labels are not independent. All six classes are below the 30 training + 15 validation minimum. | Two independent documented human interpretations (plus adjudication where needed) per site with dated, licensed evidence and positive class evidence; complete governance and rights; accept records into the reference release; re-partition for independent validation. Satellite-derived products, including GWL_FCS30D, cannot substitute. |
| B2 | **Class 2 natural-origin evidence absent** | 74 standing-water candidates, 0 included; LakeATLAS intersects 0, GLWD lake/pond 0, GDW barrier/reservoir 0; small impoundments cannot be excluded. | Authoritative lake/pond inventory or expert evidence establishing natural basin origin. |
| B3 | **Class 3 documented impoundment record absent** | 0 GDW barriers/reservoirs intersect the AOI; nearest mapped barrier Obudu ~98.7 km away; 0 candidates. | Documented dam, weir, embankment or reservoir records intersecting the AOI. |
| B4 | **Class 5 swamp corroboration insufficient** | 10 GLWD forested-wetland components; 0 meet the WorldCover tree-cover majority rule; only 2 contain any tree pixels. | Corroborated woody-canopy-over-hydric-soil evidence and spatially distinct candidate sites; ordinary forest must not be equated with swamp. |
| B5 | **Class 4/6/1 separability weak** | 5,844 unresolved conflict px; only 83 class-4 and 311 class-6 px survive as mapped classes from 8,830 and 9,385 responses; weak labels derive from layers with mismatched dates. | Harmonised seasonal evidence, stronger inundation/geomorphology evidence and independent references; validated conflict rule rather than a fixed 0.20 heuristic. |
| B6 | **Wet optical inadequate** | 1 scene (2018-10-27, 57.97% cloud), 22.22% finite, 0 px meet the 3-acquisition/2-bin floor; stored wet indices invalid; repaired indices 4.78–10.57%. | Wet-season Sentinel-2 acquisitions meeting the support floor and cloud criteria, with validated scaling and index computation. |
| B7 | **Dry/wet Sentinel-1 processing incomparable** | Dry: local `sarsen` 0.9.6 RTC, GLO-30, 3 looks; wet: openEO `sar_backscatter(gamma0-terrain, COPERNICUS_30, noise removal, bilinear)`, 5–10 looks. | Single harmonised RTC chain, DEM/resampling and look design for both windows, with a comparability audit. |
| B8 | **National coverage not acquired** | 1 of 17 intersecting WorldCover tiles (N06E006) acquired; 16 missing; national template never executed. | Complete national tile coverage and seasonal observation design for all primary sources; no national inference from one 100.31 km² cell. |
| B9 | **GWL_FCS30D 2018 tile unacquired** | Zenodo HTTP 403 blocked tile E005N010 at source; the source is optional weak context only. | Successful acquisition if still required; even then it is weak context/comparison, never validation. |
| B10 | **No pressure analysis** | Context layers coexist with different dates/legends; no temporal sequence, covariates or identification strategy. | A separately approved pressure design with temporally matched covariates, spatial/hydrological dependence handling and identification strategy, only after validated state/class products exist. |
| B11 | **Submission formalities incomplete** | Author list, CRediT contributions, funding, competing interests and target journal are not finalised; some supporting-paper volume/page metadata are absent from the matrix and were not invented; two cited papers had abstract-only retrieval and Akinpelu et al. (2025) is bibliographic-only; Akinpelu first-online day is unverified (issue year 2025 used). | Author-team completion of declarations; journal selection and formatting; full-text verification of any claim or metadata currently taken from abstracts; independent peer review. |

Until B1–B5 are resolved with independent evidence, neither the national 2018–2025 objectives nor a validated OBU six-class classification can be claimed. Until B6–B8 and B10 are resolved, national dynamics and pressure objectives remain unexecuted. B9 is an optional context gap, not a validation blocker by itself. B11 is administrative/editorial and cannot be satisfied by drafting alone.

---

## 5. Internal consistency and integrity checks performed

- **Claim-to-source ledger:** 87 rows covering scope/coverage, data inventory, reference status, observed water, wet audit, Task 41 baseline, Task 42 candidates/gates/models/combined map, context co-location and evaluation-limit claims. Every referenced `source_file` exists in the repository; source locators name the specific table rows, columns, JSON keys or report sections used.
- **Figure/table register:** 21 rows; all 11 figures have existing PNG and PDF assets whose file size and SHA-256 match the register; all 10 main tables appear in the manuscript with matching labels and captions.
- **Pinned numbers:** manuscript numbers for the grid, observation support, wet audit, observed water, reference frame, Task 41 and Task 42 are checked in `tests/test_task43_manuscript.py` against the committed Task 38, Task 39, Task 41 and Task 42 source tables/JSON and reports.
- **Reference/citation consistency:** every in-text author-year citation maps to a reference-list entry, every scholarly reference-list entry is cited, duplicate Lehner et al. (2025) entries are disambiguated as `2025a` (ESSD paper) and `2025b` (figshare dataset), and all reference-list DOIs are valid DOI strings. Dataset and software references are permitted without in-text author-year citations where Table 2 or Data availability cites them.
- **Claim prohibitions:** tests reject unqualified occurrences of accuracy/validation claims for the provisional/weak holdout figures, reject any statement that the national objectives were completed, reject any claim that observed water is an ecosystem classification or that pressures were causally estimated, and require the explicit zero-reference and zero-validation-site statements.
- **Privacy and staging:** no reviewer names or private submission content appear in Task 43 files; the untracked local blind-review folder, the unrelated groundwater formatting document, `.env`, `data/`, logs and temporary files are not staged or committed.
- **Prior products:** Task 1–42 outputs and manifests were not modified in Task 43; the source hashes and prior-task test suites were left intact.

---

## 6. Tests

- Targeted Task 43 tests: `python -X utf8 -m unittest tests.test_task43_manuscript -v` — **20/20 passed** (0.13 s).
- Full repository suite: `python -u -X utf8 -m unittest discover -s tests -v` — **608 tests, 599 passed, 9 skipped, 0 failed** (490.675 s), exit 0. Prior baseline at Task 42 was 588 tests, 579 passed, 9 skipped, 0 failed; the 20 new Task 43 tests account for the increase.
- Prior-task integrity re-verified before commit: Task 22 dry stack 12/12, Task 27 wet openEO stack 38/38, Task 38 outputs manifest 40/40, Task 41 outputs 19/19 and Task 42 outputs 36/36 matched pinned sizes and SHA-256 values; no Task 1–42 product was modified.
- Full-suite failure of any pre-existing test is a gate failure until resolved; no Task 43 test requires network access or absolute paths.

---

## 7. Git and reproducibility state

- Base commit: `e8c17dc2821242500ba145bc092d42a6dcacb4b6` (`main`, equals `origin/main` before Task 43).
- Task 43 changes are limited to: `docs/manuscript/nigeria_freshwater_dynamics_2018_2025_manuscript.md`, `docs/manuscript/claim_evidence_ledger.csv`, `docs/manuscript/figure_table_register.csv`, `docs/reports/task43_final_scientific_readiness_and_manuscript_gate.md`, `tests/test_task43_manuscript.py`, `docs/reports/progress_report.md` and `docs/reports/decision_log.md`.
- Ledger/register generation was performed by a temporary script outside the repository; the committed CSV files are self-contained and are reproduced/validated by the tests against repository sources.
- No new downloads, CDSE/openEO jobs, paid services, model fits or rasters were produced in Task 43.

---

## 8. Final gate statement

**Internal scientific review:** ready. The manuscript is a complete, reproducible, source-traceable first draft that accurately reports the national design, the bounded OBU 2018 pilot, the exploratory models, the refusals and the evidence gaps.

**Submission:** not ready. The manuscript requires an author-team completion of declarations and metadata, journal selection, and — above all — independent reference data and validation before any classification or national result can be submitted as a scientific finding.

**Scientific claim of a validated national or pilot classification:** not supported. **0 independently accepted references and 0 independent validation sites** remain the controlling fact. The OBU maps and numbers are exploratory, provisional or descriptive only, and the national 2018–2025 objectives remain unexecuted.
