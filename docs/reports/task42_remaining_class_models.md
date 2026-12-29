# Task 42 — Remaining freshwater ecosystem classes 2–6: acquisition, candidate registers, weak exploratory models and combined assessment

**Status: `provisional_exploratory_unvalidated`.** This report does **not** claim a validated six-class map. No class has independent accepted reference labels or independent validation sites: **independent validation references = 0** for every class. The only fitted models are weak-label exploratory one-vs-rest Random Forests for **class 4 (freshwater marshes)** and **class 6 (seasonally inundated freshwater floodplains)**, plus the preserved read-only Task 41 class-1 baseline. Classes **2 (natural lakes and ponds)**, **3 (reservoirs/artificial impoundments)** and **5 (freshwater swamps/vegetated wetlands)** are **refused** with evidence-gap records.

- Task: `PILOT-OBU-2018-TASK42` (schema `task42_remaining_classes_v1`)
- Baseline commit before Task 42: `c837d5358e104f0a7840e2d6c2a972051200bb46` (Task 41 completed and pushed)
- Pipeline: `python -X utf8 -m pilot.classification.task42_remaining_classes --root .`
- Grid: EPSG:6933, 437 × 575 pixels, 20 m, transform `[20, 0, 799360, 0, -20, 779980]`; AOI 251,275 px (100.51 km²); valid support 250,241 px; withheld 1,034 px.
- Outputs: 36 tracked files under `outputs/{geotiffs,tables,reference,models,maps}/PILOT-OBU-2018-TASK42/` and `outputs/geopackage/PILOT-OBU-2018-TASK42/`, pinned by `task42_outputs_manifest.json` (sha256 `35bd33a35273662e1f018b56001b07396d55e0eaec2d169bef4abfc31bed166b`; 36 outputs, 12,915,279 B). Model provenance `task42_model_provenance.json` sha256 `1c92bcc4fddf3d937e0d777c3a961ff18da6af5ff174073cbc9a9d00f434746d`.

---

## 1. Task 41 preservation and Task 42 acquisition

### 1.1 Task 41 baseline preserved read-only

`load_context` hashes the Task 41 model, probability raster and map raster; `reproduce_task41` loads the frozen joblib artifact (`task41_random_forest_binary.joblib`, sha256 `d1a8456b97ff636a09d9fb8c5eb2d0827bedde304b9ccd4f5d04fe6fab497a09`), checks its 13-feature list, re-predicts class-1 probability on the 250,241 valid pixels and compares with the stored rasters:

- probability max abs difference vs stored = `2.956e-08` (exact within `1e-6`);
- recomputed map codes identical to stored Task 41 map: **true** (`0=228,139`, `1=22,102`, `255=1,034` px);
- Task 41 outputs were not rewritten.

Task 41 provisional labels remain **provisional AI-assisted labels**, never independent validation, and are not used as validation labels for Task 42.

### 1.2 GWL_FCS30D priority acquisition — attempted, blocked at source

Inspected `https://zenodo.org/records/10068479` (GWL_FCS30D annual 30 m wetland maps 2000–2022):

- Record files are **only annual global ZIP archives** (`GWL_FCS30_2000.zip` … `GWL_FCS30_2022.zip`, ≈2.5 GB each) plus the annual-mapping script. There are no per-tile or per-year-layer remote files. `GWL_FCS30_2018.zip` = **2,552,688,633 B**, Zenodo MD5 `246332e07b6b21608e732ac1dc18812e`, CC BY 4.0, published 2023-11-03. The Zenodo usage policy recommends contacting the authors/co-authorship before scientific paper use.
- The annual-mapping JS defines 5° × 5° tiles named like `GWL_FCS30_20002022_annualMaps_E120N35`, with 23 annual bands per tile, labels 180–187 (180 permanent water, 181 swamp, 182 marsh, 183 flooded flat, 184 saline, 185 mangrove, 186 salt marsh, 187 tidal flat). The OBU (≈8.28–8.38° E, 6.03–6.13° N) falls in tile **E005N010** (5–10° E, 5–10° N).
- A single-member remote-ZIP acquisition module was implemented at **`pilot/acquisition/task42_gwl.py`**: HTTP Range reads the ZIP central directory, supports Zip64, locates only `E005N010` / 2018, extracts one member, verifies CRC-32 and uncompressed size, computes SHA-256, inspects CRS/footprint/bands/class codes and writes acquisition metadata. It never downloads the whole global archive. It was syntax-checked and its CLI verified (`--help`), but **no member transfer succeeded**.
- **Blocking:** Zenodo returned **HTTP 403** (`Access to this resource has been restricted due to unusual traffic from your network`, 772 B HTML) for range requests to the archive throughout the session (checks from 21:40 to 23:35 UTC on 2026-12-29). The Anubis proof-of-work unblock flow was completed and `POST /unblock` submitted three times (last request 23:05 UTC; confirmation said restoration within 30 minutes, i.e. by 23:35 UTC); the target still returned **HTTP 403 at 23:35:15 UTC**. No GWL_FCS30D tile was acquired (`status = not_acquired` in provenance and `task42_evidence_gaps.json`). A 2020-only longitude-band mirror (Zenodo record 7340516, `GWL_FCS30_2020_E0_E30.zip`, 297,427,536 B, MD5 `85db57face8bb8bc977074fe13652eed`) was identified but not used because it is the wrong year and would not satisfy the 2018 priority.
- **Consequence:** GWL_FCS30D is not used by any candidate rule, predictor or model in this run. The pipeline supports an optional AOI-aligned `data/raw/task42/GWL_FCS30_2018_E005N010.tif`; if present it would be recorded only as weak supporting context on candidate rows (`gwl_2018_class_context`) and never as a predictor or independent reference. The 2018 acquisition remains an open, documented blocker, not a silently fabricated input.

### 1.3 Datasets actually acquired in Task 42 vs reused

**New acquisition in Task 42: 0 bytes** (GWL_FCS30D 2018 blocked at source; no paid service, CDSE/openEO job or whole-archive download was used). Existing Task 38 sources were reused from `data/raw/task38/sources/` (all outside Git):

| Source | Reused file | Bytes | SHA-256 | Licence / version |
|---|---|---:|---|---|
| GLWD v2 | `GLWD_v2_0_combined_classes_tif.zip` | 925,253,756 | `5003d9e6603efd5b2e97ab91ef5e4a33c7ada544c73b7fe74d22a08847d88236` | CC BY 4.0; GLWD v2 combined classes (static) |
| ESA WorldCover 2021 | `ESA_WorldCover_10m_2021_v200_N06E006_Map.tif` | 163,661,071 | `f5c33a6ab42afaffee0e96103e44dd236bf2678eb71b9e17b0a31e83dcac4630` | CC BY 4.0; v200, 10 m, tile N06E006 |
| Global Dam Watch | `GDW_v1_0_gdb.zip` | 57,476,758 | `5ebb1092e355f1833132be8a16340da7de979314d06aba00e57eb7412884f09f` | GDW v1.0 (documented barriers/reservoirs) |
| HydroATLAS LakeATLAS | `nga_lakeatlas.gpkg` | 2,043,904 | `c4cd379b6d2f95243ecf3065f7353a49f07c1cd09faced4496a8faafc6795972` | CC BY 4.0; HydroATLAS v1.0 (2000–2019 attributes) |
| HydroATLAS RiverATLAS | `nga_riveratlas.gpkg` | 55,844,864 | `7ed2a1db7a64dc3474465c295861bca39591616d189cde76b0a4863427413b73` | CC BY 4.0; HydroATLAS v1.0 |
| HydroATLAS BasinATLAS | `nga_basinatlas.gpkg` | 74,366,976 | `2044a49513eb425f6354266054e720603777e6781be18791f38359538e24f125` | CC BY 4.0; HydroATLAS v1.0 |
| Copernicus GLO-30 DEM (prepared) | `Copernicus_DSM_COG_10_N06_00_E008_00_DEM_20m_6933_ellipsoidal.tif` | 644,787 | `f9d800e6f6392018a544960e8b44074123f86d12daed25cd4f7f01ab4b65d389` | Copernicus DEM GLO-30, prepared on frozen grid |

Existing Task 38 processed rasters used as candidate evidence (never predictors): `glwd_v2_main_class_20m.tif`, `worldcover_2021_mode_20m.tif`, `observed_water_state_20m.tif`, `observed_water_support_20m.tif`, `riveratlas_distance_20m.tif`. No field records, expert photographs, restricted layers or commercial sub-3 m imagery were used or assumed. CBERS-4, Landsat and PALSAR-2 are not treated as independent validation reference sources.

---

## 2. Candidate registers for classes 2–6 (Task 42C)

Candidates are connected components (8-connectivity) of class-specific evidence footprints, screened by class-specific rules. Every candidate has a unique ID (`T42-C{2..6}-NNNN`), centroid row/col and EPSG:6933 centroid coordinates plus WGS84 longitude/latitude, source classes, evidence sources and dates, source independence category, spatial resolution, temporal-compatibility note, confidence, uncertainty, inclusion/exclusion status and reason, and three explicit usability fields. **Weak labels, expert-review candidates and independent validation are kept in separate fields; `usable_for_independent_validation` is false for every row.** Registers: `outputs/reference/PILOT-OBU-2018-TASK42/task42_candidates_class_{2..6}.csv`; combined table `outputs/tables/PILOT-OBU-2018-TASK42/task42_candidates_all_classes.csv` (272 rows).

| Class | Footprint evidence rule | Candidate sites (total / included / excluded) | Pixels total / included | Included sites train / buffer / holdout | Weak-training usable sites | Independent validation sites |
|---|---|---:|---:|---|---:|---:|
| 2 Natural lakes and ponds | WorldCover 80 permanent water & observed both-window water (state 3) & GLWD ≠ large river (4) & RiverATLAS distance > 100 m & non-saline | 74 / **0** / 74 | 1,281 / 0 | 0 / 0 / 0 | 0 | 0 |
| 3 Reservoirs / artificial impoundments | Documented GDW barrier/reservoir or authoritative impoundment record intersecting AOI | **0** / 0 / 0 | 0 / 0 | 0 / 0 / 0 | 0 | 0 |
| 4 Freshwater marshes | WorldCover 90 herbaceous wetland & non-saline & not built-up & not open water & not GLWD rice paddy (33); inclusion additionally requires observed wet/both water (state 2/3) & slope < 5°; site majority rule | 129 / **81** / 48 | 1,425 / 735 | 66 / 5 / 10 | 81 | 0 |
| 5 Freshwater swamps / vegetated wetlands | GLWD v2 forested-wetland classes 12/14/26 & non-saline & not built-up & not open water; inclusion additionally requires WorldCover tree cover (10) majority; site majority rule | 10 / **0** / 10 | 5,927 / 0 | 0 / 0 / 0 | 0 | 0 |
| 6 Seasonally inundated floodplains | (RiverATLAS distance ≤ 100 m or GLWD 12 riverine seasonally flooded) & observed wet/both water (state 2/3) & non-saline & not built-up & not open water & not GLWD rice (33); inclusion additionally requires not WorldCover tree (10) & slope < 10°; site majority rule | 59 / **46** / 13 | 511 / 481 | 38 / 3 / 5 | 46 | 0 |

Class-specific exclusion reasons:

- **Class 2 (74 excluded):** standing-water geometry only; LakeATLAS intersect = 0, GLWD lake/pond = 0 and GDW barrier/reservoir intersect = 0; natural origin is not established and a small impoundment cannot be excluded; expert review only. Standing-water shape is never accepted as evidence of natural origin.
- **Class 3 (0 candidates):** zero documented GDW barriers and zero GDW reservoirs intersect the AOI (nearest GDW barrier: Obudu, GDW_ID 6612, 1996, ~98.7 km away). Engineered origin is never inferred from shape; no candidate rows were invented.
- **Class 4 exclusions (48 sites):** no observed wet/both-window water support (state 0/1) 45; slope ≥ 5° 2; mixed/majority failure 1. Rice paddies (GLWD 33), built-up, open water and saline classes are outside the footprint and flagged as exclusions; rice is managed land, not marsh.
- **Class 5 exclusions (10 sites):** WorldCover 2021 tree cover is not the majority of the component; GLWD forested-wetland evidence is not corroborated as swamp/forested wetland (components with minority tree pixels remain unresolved). Only 2 of 10 components contain any WorldCover tree pixels; ordinary forest is never equated with swamp.
- **Class 6 exclusions (13 sites):** WorldCover tree cover (10) so swamp/forested-wetland context applies 12; mixed/majority failure 1. GLWD 12 non-tree candidates are weak and overlap class-4 candidates; the conflict is mapped explicitly rather than hidden.

Source independence category on every row: *independent external satellite-derived context layers (not reference labels; weak evidence; layer errors and dates differ)*. Temporal compatibility: 2018 observed-water windows vs WorldCover 2021 static vs GLWD v2 static composite; the mismatch is acknowledged. Confidence on included candidates is **low**; uncertainty is **high**; independent validation eligibility is **false**.

---

## 3. Evidence gates and class decisions (Task 42D)

Conservative gates (all required to fit, except the independent-validation target which is reported, never substituted): ≥30 training pixels, ≥15 holdout pixels, ≥10 training sites, ≥3 holdout sites, ≥10 training blocks, ≥3 holdout blocks, finite features in both partitions, and class-specific evidence adequacy. Independent validation target (15 references/class) is unmet for all classes; weak holdout labels are **not** independent validation.

| Class | Train px / sites / blocks | Holdout px / sites / blocks | Gate decision | Reason |
|---|---|---|---|---|
| 2 | 0 / 0 / 0 | 0 / 0 / 0 | **refuse_fit_evidence_gap** | No credible natural-origin evidence: LakeATLAS intersect = 0, GLWD lake/pond = 0, GDW barrier/reservoir intersect = 0; standing-water geometry alone cannot establish a natural lake or pond |
| 3 | 0 / 0 / 0 | 0 / 0 / 0 | **refuse_fit_evidence_gap** | No documented dam/barrier/impoundment/authoritative reservoir record intersects the AOI (GDW barriers 0, reservoirs 0; nearest barrier ~98.7 km); engineered origin is never inferred from shape |
| 4 | 640 / 66 / 54 | 58 / 10 / 9 | **fit_weak_exploratory_one_vs_rest** | All weak-label statistical gates pass; no independent validation (0) |
| 5 | 0 / 0 / 0 | 0 / 0 / 0 | **refuse_fit_evidence_gap** | 10 GLWD forested-wetland components exist but 0 reach the majority WorldCover tree-cover rule (only 2 contain any tree pixels; centroid zones 1 train, 1 holdout; 7 blocks), far below the 30-site training target; ordinary forest is not equated with swamp |
| 6 | 422 / 38 / 33 | 41 / 5 / 5 | **fit_weak_exploratory_one_vs_rest** | All weak-label statistical gates pass; no independent validation (0) |

Class 4 and class 6 models are therefore **weak-label exploratory, unvalidated** models. They are not scientific accuracy products. `task42_evidence_gaps.json` records the gaps for classes 2, 3 and 5 and the 0 independent-reference status.

---

## 4. Feature frame, training data and model parameters

### 4.1 Features (14 predictors, frozen 13 + 1 justified terrain feature)

`B02, B03, B04, B08, B11, B12, NDWI, MNDWI, NDVI, VV_dB, VH_dB, elevation_m, slope_deg, tpi_m`

- The first 13 are the exact Task 41 frozen dry predictors (stack bands 0–12), with the same value/support validity gates (Task 41 `DryFrame.valid`: 250,241 valid px; 1,034 withheld).
- `tpi_m` = `elevation_m` minus its 5×5 pixel local mean from the frozen Copernicus GLO-30 band (terrain position index), finite wherever elevation is valid.
- **Never predictors:** candidate IDs/classes/strata/split/block/row/col; GLWD, WorldCover, RiverATLAS, LakeATLAS, BasinATLAS, GDW, observed-water state/support, GWL context (candidate-defining evidence); observation-support counts; the frozen stack band 13 `channel_proximity_m`; wet-window layers. Wet S2 has only ~22.2% finite coverage with invalid stored indices; wet S1 was produced with a different backend (openEO `sar_backscatter(gamma0-terrain, COPERNICUS_30)`) than dry S1 (local `sarsen` 0.9.6 RTC with GLO-30), so dry/wet radar are not mixed in the primary frame. The leakage token check on all 14 predictor names passes.

### 4.2 Spatial split and weak training/holdout data

- A priori Task 41 row-band split reused unchanged: **train rows < 411, buffer rows 411–430, holdout rows ≥ 431** (20-pixel contiguous buffer). Candidate components are assigned to a zone by component centroid; training/holdout pixels are additionally restricted to their row bands, so train and holdout share **zero spatial blocks**; the buffer is never trained or evaluated.
- Positives = valid pixels inside included candidate sites. Background (one-vs-rest negatives) = valid pixels outside all class 2–6 candidate footprints (Task 41 class-1 response pixels are included as hard negatives, not protected), sampled deterministically (`numpy.random.default_rng(20180331 + 1000 + class_code)`) at 2:1 background:positive ratio from train-zone or holdout-zone rows respectively.
- Weak-label files: `outputs/reference/PILOT-OBU-2018-TASK42/task42_weak_training_labels_class_{4,6}.csv` (every row `independent_validation_eligible=false`; positives are weak satellite-derived candidate pixels, negatives are background samples, not negative references).

| Class | Train positives | Train background | Train blocks | Buffer sites / px | Holdout positives | Holdout background | Holdout blocks |
|---|---:|---:|---:|---|---:|---:|---:|
| 4 | 640 px (66 sites) | 1,280 px | 54 | 5 sites / 17 px (3 blocks) | 58 px (10 sites) | 116 px | 9 |
| 6 | 422 px (38 sites) | 844 px | 33 | 3 sites / 14 px (2 blocks) | 41 px (5 sites) | 82 px | 5 |

Model parameters (frozen, not tuned): `sklearn.ensemble.RandomForestClassifier(n_estimators=300, criterion="gini", max_depth=None, min_samples_leaf=1, max_features="sqrt", bootstrap=True, n_jobs=1, random_state=20180331)`, sklearn 1.10.0. Fitted one-vs-rest on classes `[0, 1]`, positive probability column 1; map threshold 0.5. No hyperparameter search, no calibration.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `outputs/models/PILOT-OBU-2018-TASK42/task42_class4_random_forest_onevsrest.joblib` | 4,536,010 | `bc380c33edd2e622a03b473141ef776839918cfd937787645ead2ff4ba149bb5` |
| `outputs/models/PILOT-OBU-2018-TASK42/task42_class6_random_forest_onevsrest.joblib` | 3,060,314 | `0835adcd8de4b0c5ba68fe418d3ab9f3abb1711516da8d6ac3f1316524b4311f` |

Top impurity importances (uncalibrated, weak labels, not causal): class 4 — `elevation_m` 0.1974, `NDVI` 0.1861, `NDWI` 0.1294, `VH_dB` 0.0916; class 6 — `NDVI` 0.1943, `elevation_m` 0.1811, `VH_dB` 0.1336, `NDWI` 0.0986.

**Weak holdout agreement (NOT independent validation, NOT scientific accuracy):**

| Class | Holdout positives predicted present (p ≥ 0.5) | Holdout background predicted absent (p < 0.5) | Weak agreement | Train resubstitution (weak labels) |
|---|---:|---:|---:|---:|
| 4 | 53 / 58 | 115 / 116 | 168 / 174 = **0.9655** | 1,920 / 1,920 = 1.0000 |
| 6 | 41 / 41 | 78 / 82 | 119 / 123 = **0.9675** | 1,266 / 1,266 = 1.0000 |

Resubstitution is reported only as a label-fit check; the weak holdout agreement is inflated by spatial autocorrelation and easy background sampling and must never be read as class accuracy.

---

## 5. Combined exploratory assessment and conflict handling (Task 42E)

`task42_combined_exploratory_map_20m.tif` (uint8, EPSG:6933, frozen grid) uses the trained models only: Task 41 class-1 probability (read-only re-prediction) and the new class-4 and class-6 weak models. Classes 2, 3 and 5 have **no model** and therefore no probabilities (their bands are NaN).

Rules (threshold 0.5, margin resolve 0.20):

1. Pixels outside valid support → **255** withheld.
2. Exactly one trained model responds (p ≥ 0.5) → that class code (**1, 4 or 6**).
3. Two or three trained models respond → conflict. The top class is assigned only if `top1 − top2 ≥ 0.20` (margin recorded in `task42_combined_probability_margin_20m.tif`); otherwise the pixel is **254 ambiguous/unresolved**. This is conflict handling, not simple probability stacking or raw highest-probability assignment.
4. No trained model responds: if the pixel lies in the candidate-evidence footprint of an unsupported class (class 2 standing-water footprint or class 5 forested-wetland footprint; class 3 has none) → **253 unsupported-class candidate evidence (no model fitted)**; otherwise → **0 background response**. Code 0 is never an ecosystem class, never an OBU class and never a negative reference; code 253 is evidence only, not a class response.

### 5.1 Combined map areas

| Code | Meaning | Pixels | Area (km²) | Fraction of valid support |
|---:|---|---:|---:|---:|
| 0 | Background response (p < 0.5; not an ecosystem class) | 221,954 | 88.7816 | 88.696% |
| 1 | Class 1 Rivers and streams (Task 41 baseline, provisional) | 16,308 | 6.5232 | 6.517% |
| 4 | Class 4 Freshwater marshes (new weak model, provisional) | 83 | 0.0332 | 0.033% |
| 6 | Class 6 Seasonally inundated floodplains (new weak model, provisional) | 311 | 0.1244 | 0.124% |
| 253 | Candidate evidence for unsupported classes 2/3/5 (no model) | 5,741 | 2.2964 | 2.294% |
| 254 | Ambiguous / conflicting model responses | 5,844 | 2.3376 | 2.335% |
| 255 | Withheld: value-invalid or insufficient dry observation support | 1,034 | 0.4136 | 0.413% (of grid) |

Valid support = 250,241 px. Note that Task 41's standalone map has 22,102 class-1 px; in the combined assessment 5,794 of those are removed from class 1 by conflicts/ambiguities, leaving 16,308 class-1 px. Class 4 and class 6 have 8,830 and 9,385 pixels at p ≥ 0.5 respectively, but most of those responses fall inside multi-model conflicts, so only 83 and 311 pixels win as class 4 / class 6. This dominance of conflicts is a key honest result: at this evidence level the new weak models often cannot be separated from the Task 41 river baseline or from each other.

### 5.2 Conflicts

11,343 pixels had ≥2 trained models responding (4.53% of valid support): 5,499 resolved by the 0.20 margin rule, **5,844 unresolved (code 254)**.

| Responding classes | Pixels | Resolved by margin (≥0.20) | Unresolved ambiguous (254) |
|---|---:|---:|---:|
| 1 + 4 + 6 | 6,428 | 1,727 | 4,701 |
| 1 + 6 | 2,568 | 2,106 | 462 |
| 1 + 4 | 2,156 | 1,642 | 514 |
| 4 + 6 | 191 | 24 | 167 |

### 5.3 Per-class mapped area and probability / uncertainty summary

Probability raster `task42_probability_6class_20m.tif` (6 bands, float32, NaN outside valid support or for unfitted classes); uncertainty raster `task42_uncertainty_6class_20m.tif` (6 bands, binary entropy in bits, float32; NaN for unfitted classes and outside valid support). All fitted-class probability values are finite on valid support and within [0, 1]; uncertainty lies in [0, 1] bit.

| Class | Model status | Mapped px / km² | Mean p | Median p | p10 / p90 | Mean uncertainty (bits) | px p≥0.5 / ≥0.9 |
|---|---|---:|---:|---:|---|---:|---|
| 1 Rivers and streams | Task 41 baseline read-only (unvalidated) | 16,308 / 6.5232 | 0.118266 | 0.018 | 0.0 / 0.266 | 0.195527 | 22,102 / 17,175 |
| 2 Natural lakes and ponds | Not fitted (evidence gap) | 0 / 0 | — | — | — | — | 0 / 0 (band NaN) |
| 3 Reservoirs/impoundments | Not fitted (evidence gap) | 0 / 0 | — | — | — | — | 0 / 0 (band NaN) |
| 4 Freshwater marshes | Fitted weak exploratory (unvalidated) | 83 / 0.0332 | 0.044488 | 0.0 | 0.0 / 0.043333 | 0.081339 | 8,830 / 2,395 |
| 5 Freshwater swamps | Not fitted (evidence gap) | 0 / 0 | — | — | — | — | 0 / 0 (band NaN) |
| 6 Seasonally inundated floodplains | Fitted weak exploratory (unvalidated) | 311 / 0.1244 | 0.044858 | 0.0 | 0.0 / 0.063333 | 0.091209 | 9,385 / 1,759 |

Threshold sensitivity per fitted class: see `task42_class_probability_summary.csv` (class 4: 8,830 / 6,523 / 5,000 / 3,659 / 2,395 px for p ≥ 0.5/0.6/0.7/0.8/0.9; class 6: 9,385 / 7,336 / 5,317 / 3,498 / 1,759 px). These are full-grid response counts before conflict resolution, not class areas.

---

## 6. Output files and locations

### 6.1 GeoTIFFs — `outputs/geotiffs/PILOT-OBU-2018-TASK42/`

- `task42_combined_exploratory_map_20m.tif` — uint8 codes {0, 1, 4, 6, 253, 254, 255}; nodata 255; 10,072 B.
- `task42_probability_6class_20m.tif` — 6 bands (class 1…6), float32, NaN for unfitted classes/invalid; 927,808 B.
- `task42_uncertainty_6class_20m.tif` — 6 bands binary entropy bits, float32, NaN for unfitted classes/invalid; 922,146 B.
- `task42_combined_probability_margin_20m.tif` — top1−top2 margin where ≥2 trained responses, else NaN; 55,186 B.
- `task42_observation_support_20m.tif` — Task 38 observed-water support category context (never a predictor); 17,889 B.
- `task42_unsupported_candidate_mask_20m.tif` — bitmask 1 = class 2 standing-water candidate evidence, 2 = class 3 record (none), 4 = class 5 forested-wetland candidate evidence; 4,280 B.

All rasters share CRS EPSG:6933, width 437, height 575, transform `[20, 0, 799360, 0, -20, 779980]` (checked in tests).

### 6.2 Tables — `outputs/tables/PILOT-OBU-2018-TASK42/`

`task42_combined_class_area_summary.csv`, `task42_class_probability_summary.csv`, `task42_conflict_summary.csv`, `task42_candidate_counts.csv`, `task42_candidates_all_classes.csv`, `task42_class_gates.csv`, `task42_spatial_split_summary.csv`, `task42_holdout_weak_agreement.csv`, `task42_feature_importance.csv`, `task42_task41_reproduction_check.csv`, `task42_outputs_manifest.json` (36 outputs pinned + 12 input records).

### 6.3 Reference registers and evidence gaps — `outputs/reference/PILOT-OBU-2018-TASK42/`

`task42_candidates_class_2.csv` (74 rows), `task42_candidates_class_3.csv` (header only, 0 rows), `task42_candidates_class_4.csv` (129), `task42_candidates_class_5.csv` (10), `task42_candidates_class_6.csv` (59), `task42_weak_training_labels_class_4.csv`, `task42_weak_training_labels_class_6.csv`, `task42_evidence_gaps.json`.

### 6.4 Models — `outputs/models/PILOT-OBU-2018-TASK42/`

`task42_class4_random_forest_onevsrest.joblib`, `task42_class6_random_forest_onevsrest.joblib`, `task42_model_provenance.json` (feature list, gates, parameters, hashes, training/holdout counts, weak agreement, combined rules, limitations).

### 6.5 Maps (PNG + PDF) — `outputs/maps/PILOT-OBU-2018-TASK42/`

- `task42_combined_exploratory_map.png/.pdf` — combined map with explicit legend and prominent "PROVISIONAL — EXPLORATORY / UNVALIDATED" subtitle.
- `task42_class4_probability_map.png/.pdf` — class 4 weak probability map.
- `task42_class6_probability_map.png/.pdf` — class 6 weak probability map.
- `task42_unsupported_candidate_evidence.png/.pdf` — class 2/3/5 evidence-only map, "NO MODEL FITTED".

### 6.6 GeoPackage — `outputs/geopackage/PILOT-OBU-2018-TASK42/PILOT-OBU-2018-TASK42_exploratory.gpkg`

EPSG:6933 layers: `candidates_all_classes` (272 Point features), `combined_map_polygons` (7 MultiPolygon features, one per code), `ambiguous_conflict_polygons` (1 MultiPolygon), `unsupported_candidate_evidence_polygons` (2 MultiPolygon).

---

## 7. Scientific checks and original-product integrity (Task 42F)

- Source/derived alignment: all context rasters verified against the frozen grid CRS, width, height and transform before use; GWL tile absent, so no unaligned source was used.
- No-data handling: 1,034 withheld pixels equal Task 41's withheld set; probability/uncertainty/margin are NaN outside valid support; unfitted class bands are entirely NaN.
- Probability range [0, 1] and uncertainty range [0, 1] on valid support: checked in `tests/test_task42_remaining_classes.py`.
- Class-mask consistency: every pixel mapped to trained class 1, 4 or 6 has its own model probability ≥ 0.5; every code-254 pixel has ≥ 2 trained model responses; every code-0 or code-253 pixel has zero trained model responses; every code-253 pixel has unsupported-class evidence bits > 0; code-254 margin ≤ 0.20 (+float32 tolerance). Checked in tests.
- Spatial separation: train rows < 411, buffer 411–430, holdout rows ≥ 431; 0 shared 20-pixel spatial blocks between train and holdout (54 train vs 9 holdout blocks for class 4; 33 vs 5 for class 6); buffer excluded from both fitting and evaluation.
- Reproducibility: deterministic seeds (`RANDOM_SEED = 20180331`, per-class background RNG `20180331 + 1000 + class_code`), frozen parameters, pinned output hashes. A second full run reproduced **29 of 36 outputs byte-for-byte** (all 6 GeoTIFFs, all 10 CSVs, all 7 non-timestamped reference CSVs, both model joblibs and all 4 PNG maps); the 7 differing files differ only in embedded generation timestamps (2 JSONs, 4 PDFs, 1 GeoPackage metadata timestamp).
- No target leakage: 14-predictor list contains no candidate/context/evidence/support/channel-proximity/ID/stratum field; leakage token check passes; excluded fields documented in provenance.
- No weak labels as independent validation: every weak label row/register row has `independent_validation_eligible=false` / `usable_for_independent_validation=false`; provenance independent validation counts are 0; holdout rows explicitly state "NOT independent validation".
- **Original Task 20–41 products unchanged** (hash checks against pinned manifests):
  - Task 22 dry stack manifest: **12/12** outputs match;
  - Task 24 dry classification manifest: **4/4** outputs match;
  - Task 27 wet openEO stack manifest: **38/38** outputs match;
  - Task 38 processing manifest: **39/39** outputs match; Task 38 outputs manifest: **40/40** outputs match;
  - Task 41 outputs manifest: **19/19** outputs match;
  - Task 41 re-prediction matches stored probability (max abs diff 2.956e-08) and map codes exactly.
  - No Task 20–41 file was modified by this task.

---

## 8. Tests

- Targeted: `tests/test_task42_remaining_classes.py` — **10 tests, all OK** (unit tests for feature/leakage contract, class evidence rules, candidate generation/finalisation, gates, combined conflict/margin handling; committed-product tests for manifest hashes, Task 41 integrity, provenance contract, raster grid/range/class-mask consistency, maps/GPKG/tables/evidence gaps).
- Full repository suite (`python -u -X utf8 -m unittest discover -s tests -v`, system Python 3.12): **588 tests, 579 passed, 9 skipped, 0 failed**, 540.469 s, exit 0 (baseline before Task 42: 578 tests, 569 passed, 9 skipped).

---

## 9. Remaining scientific blockers before a defensible six-class map and manuscript

1. **Zero independent accepted reference labels / validation sites (all classes).** Blind-review intake found 0 accepted records; no human positive opinions; independent validation remains 0. Weak satellite-derived candidates, Task 41 provisional labels and any satellite layer (including GWL_FCS30D) cannot fill this gap. Independent field/expert-verified or authoritative inventory references with documented provenance are required.
2. **Class 2 natural-origin evidence absent.** Standing-water geometry exists (74 candidate sites, 1,281 px) but LakeATLAS intersects 0, GLWD has no lake/pond class here and GDW records 0 barriers/reservoirs; small impoundments cannot be excluded. Needs authoritative lake/pond inventory, natural-origin evidence or expert review.
3. **Class 3 documented impoundment record absent.** Zero GDW barriers/reservoirs intersect the AOI (nearest barrier ~98.7 km); engineered origin cannot be inferred from shape. Needs documented dam/barrier/reservoir records or authoritative inventory.
4. **Class 5 swamp corroboration insufficient.** Only 10 GLWD forested-wetland components, 0 reaching the majority WorldCover tree-cover rule (2 contain any tree pixels); far below the 30-site target and spatially clustered. Needs corroborated woody-canopy-over-hydric-soil evidence and more spatially distinct candidate sites.
5. **Class 4 vs class 6 vs class 1 separability is weak.** 97% of class-4 and 94% of class-6 weak positive pixels overlap the Task 41 class-1 response; the new models produce 11,343 conflicting multi-response pixels (5,844 unresolved ambiguous code 254). Weak labels come from layers with mismatched dates (2018 observed windows, WorldCover 2021 static, GLWD v2 composite). Stronger seasonal inundation/geomorphology evidence and independent references are needed to separate channels, marshes and floodplains; conflict code 254 must not be interpreted as any ecosystem class.
6. **GWL_FCS30D 2018 not acquired.** Zenodo HTTP 403 unusual-traffic block persisted through 23:35 UTC despite three Anubis unblock submissions; the optional E005N010 tile extractor is ready but untested against the real archive. Even if acquired, GWL_FCS30D is a satellite-derived map and would be weak context/comparison only, never independent validation.
7. **Wet-window radar/optical features excluded from the primary frame.** Wet S2 is only ~22.2% finite with invalid stored indices; wet S1 uses a different processing backend than dry S1. A harmonised reprocessing would be needed before using seasonal radar features in a primary predictor frame.
8. **No statistical adequacy claim.** Holdout weak-label agreement (96.6% / 96.7%) is not independent validation or scientific accuracy. Target counts of 30 training / 15 independent validation references per class are project targets, not proof of adequacy; independent validation is 0 for every class.

Until blockers 1–5 are addressed with independent evidence, the outputs of Task 42 must be described only as a **provisional, exploratory, unvalidated six-class assessment with three unsupported classes and a dominant conflict class**, not as a validated six-class map or manuscript-ready product.
