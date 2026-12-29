# Task 41 — First exploratory freshwater model training and OBU classification

**Date:** 2026-12-29 · **Cell:** `PILOT-OBU-2018-DRY` (`NGA:OBU:2018`) · **Status:** exploratory and unvalidated

> **EXPLORATORY — UNVALIDATED — PROVISIONAL AI LABELS.** This task fits a local baseline on AI-assisted visual screening labels. It does **not** produce a validated six-class OBU classification, an independent accuracy assessment, an unbiased area estimate, an observed-water map or a national product. Independent accepted reference labels remain **0**.

**Key deliverables:** [supported-class map PNG](../../outputs/maps/PILOT-OBU-2018-TASK41/task41_supported_class1_map_exploratory.png) · [map PDF](../../outputs/maps/PILOT-OBU-2018-TASK41/task41_supported_class1_map_exploratory.pdf) · [training-sample map PNG](../../outputs/maps/PILOT-OBU-2018-TASK41/task41_training_sample_locations.png) · [provisional labels](../../outputs/reference/PILOT-OBU-2018-TASK41/task41_provisional_labels.csv) · [model provenance](../../outputs/models/PILOT-OBU-2018-TASK41/task41_model_provenance.json) · [feature/validity audit](../../outputs/tables/PILOT-OBU-2018-TASK41/task41_feature_audit.json) · [output manifest](../../outputs/tables/PILOT-OBU-2018-TASK41/task41_outputs_manifest.json) · [module](../../pilot/classification/task41_exploratory.py) · [tests](../../tests/test_task41_exploratory.py)

## 1. Scope and headline result

- **One supported class only.** Provisional class 1 (Rivers and streams) has 53 High-confidence labels; classes 2–5 have none; class 6 has four Medium-confidence candidates only. A six-class fit is refused in code as unsupported. The map is a **supported-class map for provisional class 1 versus an exploratory background response**, not a six-class map.
- **Binary exploratory baseline.** A frozen Random Forest (500 trees, seed `20180331`) was fitted on 83 training labels: 42 High-confidence provisional class-1 positives and 41 High-confidence provisional training-background points. Training codes are `1` (provisional class 1) and `-1` (background role only, not an OBU class). The map uses `1` = provisional class-1 response at p >= 0.5, `0` = background response at p < 0.5 (not class 1, not an OBU class, not a negative reference), and `255` = withheld invalid/unsupported pixel.
- **No independent validation.** The 28-label spatial holdout is **provisional-label holdout agreement only (28/28 agree at p >= 0.5); it is not independent validation and not scientific accuracy.** Training resubstitution (83/83) is not a performance estimate either.
- **Independent reference count unchanged: 0 accepted labels; 0 independent validation sites.** The latest blind-review submissions were run through the official Task 39 intake and produced **0 accepted**, 151 unresolved and 1,659 queued (section 8).
- **Outputs gated.** No GeoTIFF, table, model, map or manifest is written until label, leakage, spatial-split, sample-count, validity/support and reproducibility gates pass. A synthetic test confirms a failed gate writes nothing.

## 2. Labels, imagery and usable sites

### 2.1 Candidate frame and screening throughput

The frozen Task 39 candidate frame has **1,810 candidates**: 150 legacy sites + 1,276 probability draws + 384 spatially spaced enrichment sites. The frame records 1,607 dry Tier-1 sites, 1,350 wet Tier-1 sites and 1,225 centres with paired optical support. These are candidate counts, not labels.

Task 41 visually screened **186 candidate sites** using the dated historical displays compiled in Task 39:

| Screening group | Screened | Retained | Excluded / unresolved |
|---|---:|---:|---:|
| Class-1 shortlist (probability arm, OSM bank interior) | 69 | 53 class-1 High | 16 |
| Background sample (random probability arm, non-bank) | 96 | 69 background High | 27 |
| Seasonal close-check (enrichment arm) | 21 | 4 class-6 Medium | 17 |
| **Total** | **186** | **126 provisional labels** | **60** |

**Usable-imagery site count:** **186 sites** had screenable dated historical displays and were visually screened in Task 41 (69 class-1 shortlist + 96 background + 21 seasonal close-check); 126 yielded retained provisional labels and 60 were excluded or unresolved. These are drawn from the 1,810-candidate frame, of which 1,607 have dry Tier-1 support, 1,350 wet Tier-1 support and 1,225 paired support; the full frame was not screened in Task 41.

The class-1 shortlist is a purposive subset of the 106 probability-arm OSM bank-interior candidates: **37 were not adjudicated** in Task 41. The background sample is a random probability-arm non-bank sample. Selection was label-agnostic to Sentinel features but is **not a probability sample**; no unbiased area estimate or accuracy claim follows. All 126 retained table rows have `provisional=true` and `independent_validation_eligible=false`.

### 2.2 Provisional label counts by class and screening confidence

Legend classes are frozen: 1 Rivers and streams; 2 Natural lakes and ponds; 3 Reservoirs and artificial freshwater impoundments; 4 Freshwater marshes; 5 Freshwater swamps and vegetated wetlands; 6 Seasonally inundated freshwater floodplains.

| Code | Class or role | High | Medium | Low | Total | Primary-training eligible | Train / buffer / holdout | Feature-gate excluded |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Rivers and streams | 53 | 0 | 0 | 53 | 53 | 42 / 0 / 9 | 2 |
| 2 | Natural lakes and ponds | 0 | 0 | 0 | 0 | 0 | 0 / 0 / 0 | 0 |
| 3 | Reservoirs and artificial freshwater impoundments | 0 | 0 | 0 | 0 | 0 | 0 / 0 / 0 | 0 |
| 4 | Freshwater marshes | 0 | 0 | 0 | 0 | 0 | 0 / 0 / 0 | 0 |
| 5 | Freshwater swamps and vegetated wetlands | 0 | 0 | 0 | 0 | 0 | 0 / 0 / 0 | 0 |
| 6 | Seasonally inundated freshwater floodplains | 0 | 4 | 0 | 4 | 0 | 0 / 0 / 0 | 0 |
| -1 | Training background (not an OBU class; not a negative reference) | 69 | 0 | 0 | 69 | 69 | 41 / 9 / 19 | 0 |
| **Total** | | **122** | **4** | **0** | **126** | **122** | **83 / 9 / 28** | **2** |

**Confidence distribution (all 126 provisional rows):** High **122**, Medium **4**, Low **0**. Screening confidence is a bounded visual judgement: High >= 0.90, Medium 0.70–0.89, Low < 0.70; it is **not a calibrated probability**.

**Screening-threshold sensitivity:** High-only (>= 0.90) = 53 class-1 + 69 background + 0 class-6 = 122 records. Medium-inclusive (>= 0.70) adds only the four class-6 Medium candidates (4 < 30 minimum; still refused). All-bands (>= 0.00) is identical because no Low labels exist. **No threshold yields a six-class fit**; Medium/Low labels remain excluded from primary training by rule.

### 2.3 Label provenance and independent evidence per class

Every provisional label records candidate ID, blind ID, arm, selection stratum, OSM selection flag, spatial block, row/column/coordinates, proposed class and name, screening confidence/band/score, confidence reasoning, alternative class, uncertainty and notes, evidence image source/views/dates/resolutions, independence flag, independent-validation eligibility flag, exclusion note, interpreter field, screening date and notes. All required fields are non-empty in the 126 rows. Fields used only for sample design or labelling (IDs, arms, strata, proposed class, confidence) are **never predictors**.

The visual evidence base is the Task 39 historical display set: CBERS-4 PAN5M (5 m) / PAN10M (10 m) of 20 March 2018, Landsat 7/8 Tier 1 dry/wet views (30 m) and Landsat 8 pan (15 m) context, and ALOS-2 PALSAR-2 L-band HH/HV mosaic (25 m; local cell dates 1 or 29 August 2018). All 126 labels are AI-assisted documentary screening interpretations (no field records, expert photographs, named independent human readers or commercial sub-3 m imagery).

| Class | Independent evidence available for Task 41 screening | Provisional count | Independent validation status |
|---:|---|---:|---|
| 1 | March 5/10 m CBERS channel texture in bank interior, Landsat dry/wet context, PALSAR-2 structural context; metri-scale CBERS registration uncertainty remains | 53 High | 0 accepted; all provisional and excluded |
| 2 | No credible open display evidence at screened points | 0 | 0 accepted; unsupported |
| 3 | No engineered-origin/structure evidence | 0 | 0 accepted; unsupported |
| 4 | No wet-season fine optical or vegetation-structure evidence | 0 | 0 accepted; unsupported |
| 5 | No canopy/vegetation-structure evidence | 0 | 0 accepted; unsupported |
| 6 | Four seasonal contrasts where dry/wet 30 m Landsat plus CBERS context suggest possible overbank inundation, but wet-pixel mixing and channel-margin alternatives remain | 4 Medium (excluded) | 0 accepted; unsupported for training |

**Source qualification:** CBERS-4, Landsat and PALSAR-2 displays are separate from the Sentinel-2/Sentinel-1 predictor features, so the labels are recorded as independent of predictor features. They **do not qualify as independent validation reference sources** under the project's Task 39 rules and open-source-only evidence requirement (source-resolution/independence limits and no independent human readers). Nothing is assumed or invented for those source types. The label note on every row states this exclusion.

## 3. Predictor feature audit and gates

### 3.1 Exact primary feature frame (13 dry-window bands)

The primary frame reads only bands 0–12 of the frozen 14-band dry feature stack `data/processed/PILOT-OBU-2018-DRY/classification/pilot_feature_stack_20m.tif` (EPSG:6933, 437 x 575, 20 m, transform `(20, 0, 799360, 0, -20, 779980)`, SHA-256 `ef9a934a51a976a64bfe94aa0be04a513f61e88da53f6d4f25ee8873e40c920e`):

`B02, B03, B04, B08, B11, B12, NDWI, MNDWI, NDVI, VV_dB, VH_dB, elevation_m, slope_deg`

The module verifies the Task 22 and Task 24 manifests, the S2 composite, S1 composite, support raster and stack SHA-256s, and equality of stack bands 0–8 with the S2 composite and bands 9–10 with the S1 composite. Terrain bands 11–12 match the staged Copernicus GLO-30 DEM (`f9d800e6...`): elevation exact, slope maximum absolute difference `9.84e-7` degrees.

**Excluded from predictors (and why):**

- `channel_proximity_m` (stack band 13): derived from the dry Sentinel-1 observed-water/engineering diagnostic; using it would be circular/leaky for a river target.
- Observation-support counts (`optical_acquisitions`, `optical_bins`, `radar_acquisitions`, `radar_bins`): validity gates only.
- Candidate IDs, blind IDs, labels, proposed class, confidence, arm, stratum, row/column, spatial block and all label-derived fields.
- OSM bank interior, GLWD v2, ESA WorldCover 2021, RiverATLAS/HydroATLAS, Global Dam Watch and other external context layers (not in the frozen Sentinel/DEM feature stack).
- All wet-season optical and radar features (section 3.3).
- No observed-water diagnostic (dry or wet) is a predictor or presented as a classification.

`assert_feature_contract()` enforces the exact ordered 13-column tuple and rejects forbidden leakage tokens; tests exercise rejection of reordered, expanded and leaked frames.

### 3.2 Value validity, support and coverage

Value-validity bounds are applied as **gates, never predictors or imputation**: optical reflectances in [0, 1]; NDWI/MNDWI/NDVI in [-1, 1]; `VV_dB` in [-40, 25]; `VH_dB` in [-40, 10]; elevation in [0, 1000] m; slope in [0, 90] degrees. Support floors are the frozen G7 minima: optical acquisitions >= 3, optical bins >= 2, radar acquisitions >= 3, radar bins >= 2.

| Feature / gate | Finite pixels | Value/support valid | Invalid | Observed range | Coverage note |
|---|---:|---:|---:|---|---|
| B02 | 251,275 | 251,275 | 0 | 0.0692–0.1633 | 100% |
| B03 | 251,275 | 251,275 | 0 | 0.0848–0.2063 | 100% |
| B04 | 251,275 | 251,275 | 0 | 0.0803–0.2633 | 100% |
| B08 | 251,275 | 251,275 | 0 | 0.0897–0.3684 | 100% |
| B11 | 251,275 | 251,275 | 0 | 0.0739–0.8313 | 100% |
| B12 | 251,275 | 251,275 | 0 | 0.0528–0.8769 | 100% |
| NDWI | 251,275 | 251,275 | 0 | -0.5676–0.0809 | 100% |
| MNDWI | 251,275 | 251,275 | 0 | -0.6194–0.2110 | 100% |
| NDVI | 251,275 | 251,275 | 0 | -0.1051–0.5917 | 100% |
| VV_dB | 251,275 | 251,275 | 0 | -39.3158–19.9160 | 100%; 272 px > 0 dB allowed within bound |
| VH_dB | 251,275 | 250,913 | **362** | -104.8089–3.2655 | 99.856%; 362 px below -40 dB withheld (247 < -45 dB; 891 < -35 dB) |
| elevation_m | 251,275 | 251,275 | 0 | 34.3008–136.3888 m | 100% |
| slope_deg | 251,275 | 251,275 | 0 | 0.0001–33.0771° | 100% |

Support counts (whole AOI 251,275 px): optical acquisitions {1: 40, 2: 651, 3: 250,584}; optical bins {1: 628, 2: 250,647}; radar acquisitions {3: 251,275}; radar bins {3: 251,275}. Optical support is sufficient at **250,584 px (99.725%)**, radar at **251,275 px (100%)**, both at **250,584 px**. Combined value-and-support validity: **250,241 px (99.588%) valid; 1,034 px (0.4115%) withheld** = 362 radar-value invalid + 691 optical-support invalid - 19 overlap. Withheld pixels are encoded `255` in the map and NaN in probability/uncertainty rasters; they are never imputed.

**Feature-gated provisional labels:** `T39-P-124-130` (row 124, col 130; `optical_acquisitions=2<3`, `optical_bins=1<2`) and `T39-P-472-017` (row 472, col 17; `VH_dB=-103.362` outside [-40, 10]) are excluded before training and holdout assignment. Both are class-1 High labels (51 of 53 remain feature-valid; 42 train / 9 holdout). All 69 background labels pass the gates at their pixels. Class-specific availability: class 1 has all 13 features available at 53 pixels except VH at 52 (optical support valid at 52, combined at 51); background 69/69 all features; four class-6 Medium labels have all 13 values and support but are confidence-excluded.

### 3.3 Wet-season audit — excluded from the primary frame

- **Wet optical S2** (`data/processed/PILOT-OBU-2018-WET/S2_features_composite_20m.tif`, SHA `ceb28b05...`): only **55,833 px = 22.2199%** have finite reflectance; stored indices are physically invalid: NDWI finite 55,832 with **28,078 out of [-1, 1]** (range -1221.02–607.00), MNDWI finite 55,824 with **28,276 out of range** (-675.01–1037.02), NDVI finite 55,830 with **42,723 out of range** (-1558.97–832.99). Wet reflectance is negative on many finite pixels. Wet support optical acquisitions/bins take only 0/1 (55,833 px with 1; 195,442 with 0), so **0 pixels meet the optical floor**.
- **Repaired wet indices** (`data/derived/task37/.../S2_indices_repaired_20m.tif`, SHA `54022702...`): numerically bounded to [-1, 1], but finite coverage is only NDWI **26,570 px (10.5741%)**, MNDWI **26,221 px (10.4352%)**, NDVI **12,018 px (4.7828%)**. No approved wet feature frame exists; these repaired indices are audit evidence only and are not used as primary predictors.
- **Wet radar S1** (`.../S1_gamma0_composite_db.tif`, SHA `e49cba2c...`): 100% finite (VV -24.4693–21.4148 dB; VH -34.1932–3.9926 dB), 5–10 acquisitions / 4–8 bins, but generated with the openEO `sar_backscatter(gamma0-terrain, COPERNICUS_30, noise_removal=True)` + bilinear-resampling chain, whereas dry S1 uses local `sarsen` 0.9.6 RTC with the prepared GLO-30 DEM and 3 looks / 3 bins. Backends, DEM, looks and resampling differ, so **dry and wet radar are not combined** in the primary frame.
- **Consequence:** wet-season floodplain dynamics, canopy/sub-canopy water and seasonal class 6 cannot be learned from this primary frame; class 6 is not mapped.

## 4. Spatial split and training records

A fixed, a priori southern holdout row band with a one-block (20-row) dropped buffer was defined on lattice rows before fitting:

- **Training:** rows 0–410 (83 labels: 42 class 1, 41 background).
- **Buffer (dropped from model development):** rows 411–430 (9 labels, all background).
- **Spatial holdout:** rows >= 431 (28 labels: 9 class 1, 19 background).

Across all 126 provisional labels, class-1 labels occupy 37 spatial blocks (16 hold 2 labels; these are the 53 class-1 labels before feature gating) and background labels occupy 69 blocks (all unique); **no spatial block is shared between class 1 and background**. Among the 83 training labels specifically, class 1 occupies 30 blocks (12 hold 2) and background 41 blocks (all unique); among the 28 holdout labels, class 1 occupies 7 blocks (5 hold 1, 2 hold 2) and background 19 blocks (all unique); there are **no shared blocks between training and holdout**. No block is shared across any pair of split zones. The rule is spatial blocking of candidate points, not an exhaustive pixel-level train/test partition; labels are point samples only. Holdout rows range 433–572, training rows 29–406; buffer rows 413–430, confirming the 20-row separation. All training and holdout feature vectors are finite after the value/support gates. The 83/28 split and gates are recorded in `task41_spatial_split_summary.csv`, `task41_label_feature_gate.csv` and provenance.

## 5. Model configuration, fit and reproducibility

- **Estimator:** frozen `sklearn.ensemble.RandomForestClassifier` via `pilot.classification.model.fit_random_forest`; no tuning loop. Hyperparameters: `n_estimators=500`, `criterion='gini'`, `max_depth=None`, `min_samples_leaf=1`, `max_features='sqrt'`, `bootstrap=True`, `n_jobs=1`, `random_state=20180331`. Minimum training samples per class = 30 (frozen).
- **Training target:** provisional class 1 = `1`; provisional training background = `-1`. `classes_` verifies `[-1, 1]`; class-1 probability is `predict_proba(...)[:, index(classes_ == 1)]` (column 1).
- **Prediction:** probabilities are uncalibrated mean forest class probabilities. Uncertainty raster is binary entropy in bits, `-(p log2 p + (1-p) log2(1-p))`, range 0–1; it is a relative uncalibrated uncertainty diagnostic, not a calibrated confidence interval.
- **Reproducibility gate:** a second full fit with the same seed on the same training matrix produced **bitwise-identical** full-grid probabilities (`SHA-256 2c88697c75f8417c3584a3818c90ee21649ded79301724428b2d66bdd7f155c1` for both fits; max absolute difference 0.0) and bitwise-identical feature importances. Python 3.12.10, scikit-learn 1.10.0, NumPy 2.5.5, rasterio 1.5.2, joblib 1.6.0.
- **Artifact:** `task41_random_forest_binary.joblib` (60,675 bytes; SHA-256 `d1a8456b97ff636a09d9fb8c5eb2d0827bedde304b9ccd4f5d04fe6fab497a09`), bundled with feature names, class list, threshold, seed and exploratory note.
- **Gates passed:** exact 13-feature contract; two training classes present (`-1`, `1`); class 1 and background each >= 30 training samples; both present in holdout; holdout rows separated from training by the buffer; disjoint train/holdout blocks; all training labels value/support valid; all labels provisional and excluded from independent validation; no extra primary classes. Six-class fit remains refused (classes 2–5 have 0 primary training samples; class 6 has 4 Medium candidates excluded and 0 primary samples; minimum 30).

## 6. Exploratory results

### 6.1 Fit and holdout diagnostics (not accuracy)

- Training-label resubstitution at p >= 0.5: 83/83 agree (42/42 class 1, 41/41 background). This is in-sample resubstitution, **not a performance estimate**.
- Spatial holdout at p >= 0.5: **28/28 agree** (9/9 class-1 provisional positives, 19/19 background provisional labels). Holdout class-1 probabilities are 1.0, 0.98, 1.0, 1.0, 1.0, 0.808, 0.996, 0.996, 1.0; holdout background probabilities range 0.0–0.15. These are **agreement with provisional AI labels only — not independent validation and not scientific accuracy**. The holdout labels are provisional and were themselves visually screened; high agreement is expected and cannot be reported as ecosystem-map accuracy.
- All 28 holdout predictions and probabilities are in `task41_holdout_predictions.csv` with the explicit non-validation role note.

### 6.2 Supported-class map and class-area summary

| Map code | Meaning | Pixels | Area (km²) | Fraction of grid | Fraction of valid support |
|---:|---|---:|---:|---:|---:|
| 1 | Provisional class 1: Rivers and streams (exploratory model response, p >= 0.5) | 22,102 | 8.8408 | 8.795941% | 8.832286% |
| 0 | Background response p < 0.5 (not class 1; not an OBU class; not a negative reference) | 228,139 | 91.2556 | 90.792558% | 91.167714% |
| 255 | Withheld: value-invalid or insufficient dry observation support | 1,034 | 0.4136 | 0.411501% | — |
| **Total** | 437 x 575 grid, 20 m pixels | **251,275** | **100.5100** | 100% | — |

A 0.5 probability threshold was fixed for the displayed map. Threshold sensitivity is exploratory only:

| Probability threshold | Class-1 pixels | Class-1 area (km²) | Background pixels | Withheld pixels |
|---:|---:|---:|---:|---:|
| 0.50 | 22,102 | 8.8408 | 228,139 | 1,034 |
| 0.60 | 21,096 | 8.4384 | 229,145 | 1,034 |
| 0.70 | 20,552 | 8.2208 | 229,689 | 1,034 |
| 0.80 | 19,816 | 7.9264 | 230,425 | 1,034 |
| 0.90 | 17,175 | 6.8700 | 233,066 | 1,034 |

These areas describe the model response to provisional labels, **not an unbiased area estimate**, not observed water and not six-class ecosystem area. The map visually follows the main Cross River channel and nearby water-like features; this is a consistency check, not accuracy.

### 6.3 Feature-importance diagnostics

Mean decrease in impurity (descriptive only; may reflect sampling design, collinearity and random forest bootstrap variance, not causality or scientific importance):

| Rank | Feature | Impurity importance | Across-tree std |
|---:|---|---:|---:|
| 1 | NDVI | 0.200285 | 0.376301 |
| 2 | elevation_m | 0.194326 | 0.375692 |
| 3 | NDWI | 0.130325 | 0.310056 |
| 4 | slope_deg | 0.107733 | 0.273691 |
| 5 | MNDWI | 0.092548 | 0.259671 |
| 6 | VH_dB | 0.083777 | 0.249282 |
| 7 | B11 | 0.049780 | 0.190747 |
| 8 | VV_dB | 0.049278 | 0.191011 |
| 9 | B08 | 0.036979 | 0.161718 |
| 10 | B12 | 0.027846 | 0.130816 |
| 11 | B03 | 0.009290 | 0.027203 |
| 12 | B02 | 0.008942 | 0.027559 |
| 13 | B04 | 0.008889 | 0.028885 |

The prominence of elevation and slope is a warning: bank-interior class-1 positives and random non-bank background points differ in terrain/sampling context, so the forest may learn a terrain/position shortcut as well as water spectral/radar signatures. NDVI/NDWI/MNDWI are strongly collinear. Importances are descriptive and are not used for feature selection or causal claims.

**All six classes trained? No.** Classes 2–5 have zero provisional labels and zero training samples; class 6 has four Medium candidates excluded from primary training (and only 4 < 30 even if inspected). The map contains only class 1 and exploratory background; classes 2–6 are unsupported and unmapped.

## 7. Outputs and raster/legend integrity

All Task 41 outputs are pinned by `task41_outputs_manifest.json` (manifest SHA-256 `bc0f066dfd8fc4e450207fa8a8c500815720e52a1ecfccd2746dbb541bd70370`; 19 outputs listed, excluding the manifest itself). The manifest records size and SHA-256 for every output and input. Key assets:

- **GeoTIFFs** (`outputs/geotiffs/PILOT-OBU-2018-TASK41/`): `task41_supported_class1_map_20m.tif` (uint8, nodata 255, SHA `47a8d155...`), `task41_class1_probability_20m.tif` (float32, NaN outside valid support, SHA `b2de4ec4...`), `task41_class1_uncertainty_20m.tif` (float32 binary entropy, NaN outside valid support, SHA `61982860...`). All are on the frozen grid and carry explicit exploratory/status tags.
- **Maps** (`outputs/maps/PILOT-OBU-2018-TASK41/`): `task41_supported_class1_map_exploratory.png` and `.pdf`; `task41_training_sample_locations.png` and `.pdf`. Both carry prominent red warning banners and footnotes; the map uses a Task-41-specific legend, not the frozen `maps.py` renderer whose code 0 means “evidence withheld”.
- **Model/provenance** (`outputs/models/PILOT-OBU-2018-TASK41/`): `task41_random_forest_binary.joblib`; `task41_model_provenance.json` (SHA `c8c7f6e7...`; model config, inputs, gates, split, holdout role, refusal reasons, limitations, environment).
- **Tables** (`outputs/tables/PILOT-OBU-2018-TASK41/`): `task41_class_area_summary.csv`, `task41_probability_threshold_sensitivity.csv`, `task41_confidence_threshold_sensitivity.csv`, `task41_class_support_summary.csv`, `task41_class_feature_availability.csv`, `task41_feature_importance.csv`, `task41_label_feature_gate.csv`, `task41_spatial_split_summary.csv`, `task41_holdout_predictions.csv`, `task41_feature_audit.json` (SHA `a8ae7f91...`).
- **Provisional label products** (`outputs/reference/PILOT-OBU-2018-TASK41/`): `task41_provisional_labels.csv` (126 rows x 36 fields; SHA `3d5e81a0faf9b9b250781e1289630c536b9c650b60000c440c576f02cb71a34c`), `task41_screening_outcomes.csv` (186 rows, SHA `329afcae...`), `task41_screening_summary.json` (SHA `b867d91b...`).

**Legend/raster alignment:** map codes present are exactly `{0, 1, 255}`; counts from the raster equal the legend/area table and the probability/uncertainty rasters. Probability is finite on exactly 250,241 px and NaN on exactly the 1,034 withheld px; `map[valid]` equals `1 where p >= 0.5 else 0`; map `255` equals `~finite(probability)`; uncertainty equals binary entropy of p within 1e-6. The rendered map title/legend explicitly say “supported-class map, NOT a six-class OBU classification”; code 0 is labelled background (not an OBU class, not a negative reference), code 255 labelled withheld. No observed-water diagnostic is rendered as a classification.

## 8. Independent reference status and blind-review intake

**Independent accepted reference labels: 0. Independent validation sites: 0. All six classes: 0 accepted / 0 independent train / 0 independent validation.** The Task 39 reference register, public release tables and prior products remain untouched. Task 41 provisional labels are excluded from independent validation by schema and code.

**Blind-review submissions checked (2026-12-29).** A repo-root local folder `result-of-blind review/` (untracked, not committed) was inspected and passed through the official Task 39 intake (`python -X utf8 -m pilot.classification.task39_review`) using private copies under gitignored `data/private/task39/submissions/`. The folder contained primary rows for R0008 and R0019; secondary rows for R0001 and R0008; an adjudication row for R0023; a duplicate primary file repeating R0008; and matching JSON exports. All submitted entries had **blank proposed class, low confidence and high uncertainty**, with no positive human class opinion and no evidence/release rows.

Intake result (`data/private/task39/checked/quality_summary.json`, gitignored; not committed):

- `split = no_accepted_records`; `reference_minimum_met = false`; `classifier_fitted = false`.
- **accepted = 0**; unresolved = **151**; queued = **1,659** (decisions `{unresolved: 151, queued: 1659}`).
- `two_reads_entered = 0`; decision reasons: `awaiting_two_independent_human_reads: 151`, `new_site_awaiting_first_read: 1659`.
- All six classes: accepted 0, train 0, validation 0, minimum not met. R0001, R0008, R0019 and R0023 remain unresolved.
- The 151 unresolved reflects all unaccepted frame sites (including R0001 outside the first 150); no site became accepted from this batch.

This blind-review check is independent of Task 41 model fitting and does not supply labels for training. No private submissions, private checked outputs or reviewer identities are committed.

## 9. Scientific limitations and interpretation

1. **Provisional AI labels only.** The 126 labels are AI-assisted visual screening judgements, not independent human interpretations, field records, expert photographs or accepted reference samples. Zero accepted independent labels means no accuracy, precision, recall, IoU, kappa or validated class-area statistic can be reported.
2. **Only class 1 is credibly supported.** Classes 2–5 have zero screened evidence; class 6 has four Medium candidates only. A six-class fit and six-class map are refused as unsupported rather than forced.
3. **Non-probability sample and selection bias.** The class-1 shortlist is purposive (69 of 106 bank-interior probability-arm candidates screened; 37 unadjudicated), and the background sample is a random non-bank subset. Class prevalence, map areas and all threshold sensitivity values are exploratory responses, not unbiased estimates.
4. **Holdout is not validation.** Holdout agreement is agreement with provisional AI labels in a southern spatial band (28 labels), not independent validation and not scientific accuracy; dividing by class/site design was not a probability sample.
5. **Terrain/sampling shortcut risk.** NDVI and terrain rank highest in impurity importance, likely partly reflecting bank-interior versus non-bank sampling and collinearity, so the model may not generalise on ecological grounds.
6. **Wet-season evidence unusable/incompatible.** Wet optical coverage is ~22.2% and stored indices are invalid; repaired indices cover 4.8–10.6%; wet radar uses a different RTC chain and looks than dry radar. Wet-season floodplain dynamics, canopy/sub-canopy water and seasonal classes cannot be learned or mapped; observed-water diagnostics are not class labels.
7. **Open-source-only evidence limits.** CBERS-4, Landsat and PALSAR-2 displays do not qualify as independent validation reference sources. No field records, expert photographs, restricted reference layers or commercial sub-3 m imagery were used or assumed; nothing from those source types was invented.
8. **Scope.** Dry-window 2018 pilot cell at 20 m only; no national processing, no LOK/NGU work and no additional CDSE/openEO jobs were run for Task 41.

## 10. Tests, integrity, commit and push

- **Task 41 tests:** `tests/test_task41_exploratory.py` — **15 tests OK** under the GIS/matplotlib dependency environment (8.951 s), covering: exact 13-feature contract and leakage-token denylist; frozen seed/config; SHA-verified stack/manifest loading; VH/support invalid-pixel withholding and no-imputation map semantics; label schema/confidence/provisional/validation-exclusion rules; spatial split and block disjointness; end-to-end synthetic fit with deterministic refit, joblib artifact, full-grid probability/map/entropy consistency and manifest hashes; gate-failure refusal with zero outputs; explicit legend (code 0 is not frozen “evidence withheld”); map guard refusals; committed output integrity (hashes, sizes, grid, tags, map counts, area/threshold tables, label counts, split/gates, holdout role, provenance, wet/dry audit); and matplotlib renderer alignment/legend/sample counts. On the system Python without matplotlib the renderer test is skipped cleanly and the other 14 tests pass.
- **Full suite (system Python 3.12):** **578 tests in 559.415 s, OK (569 passed, 9 skipped, 0 failed)** via `python -u -X utf8 -m unittest discover -s tests -v`. The nine skips are eight pre-existing optional-dependency/state skips (unavailable matplotlib in the system interpreter for `test_classification`/`test_map_products`, optional vector/state/dependency skips) plus the Task 41 matplotlib renderer test. An earlier non-verbose background invocation was terminated by the harness after the server restart/timeout without producing a log; the verbose unbuffered rerun above is the authoritative result and completed normally.
- **Prior products and integrity:** verified before commit: dry stack manifest **12/12**, wet openEO stack manifest **38/38**, Task 38 processing outputs **39/39** and Task 38 outputs manifest **40/40**, Task 39 output audit **110/110** staged products, and all **28/28** Task 39 watched input digests match recorded size/SHA-256. Task 39 audit reports `accepted_labels=0`, `human_submissions=0`, `partition_status=no_accepted_records`; the Task 39 reference register is untouched. Task 41 writes only new Task 41 directories and reference tables; no prior Task 20–40 tracked product was modified (`git status` shows only intended Task 41 paths and report/log edits).
- **Git:** only intended code, tests, docs, Task 41 reference CSVs/JSON and Task 41 outputs/model assets are staged by explicit path; `data/`, `.env`, temp files, raw imagery and `result-of-blind review/` are never staged. Commit and push to `origin/main`; the commit hash, push status and staged-file audit are recorded in the session hand-off and `git log`.
