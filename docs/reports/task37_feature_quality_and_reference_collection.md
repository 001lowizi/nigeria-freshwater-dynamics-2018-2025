# Task 37 - Wet optical feature-quality repair, observed-window water diagnostic and unlabelled reference-candidate frame

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland Freshwater Ecosystems in Nigeria (2018-2025)
**Cells:** `PILOT-OBU-2018-WET` (primary), using existing `PILOT-OBU-2018-DRY` and `PILOT-OBU-2018-WET` products read-only
**Date:** 2026-12-26
**Status:** **Local derivation, diagnostic and reference-frame preparation only.** No classification was produced; no classifier was fitted or used to predict; no ecosystem labels were created or downloaded; no remote job, satellite download, remote processing or external paid service occurred. All original stacks, manifests, raw exports and source rasters are unchanged.

**Starting point:** HEAD `075f7f8ce4f108426c17918af39fe843da021538` (`origin/main`), clean working tree. Commit `075f7f8` is the Task 36 readiness reassessment.

---

## 1. Scope and deliverables

Task 37 addresses the three local, evidence-based gaps identified by Task 36 without
expanding into classification:

1. measure the wet optical index defect, record its cause and derive a separately
   saved repaired wet optical index product under an explicit bounded ratio rule;
2. freeze an observed-window S1 open-water diagnostic for the 2018 dry and wet
   seasons using existing composites only, with state codes, threshold sensitivity and
   near-threshold counts;
3. build a spatially balanced, deterministic **unlabelled** reference-candidate
   frame, provisional spatial partition and evidence-collection register for the six
   OBU targets, using independent terrain context only.

**No classifier was fitted or executed; no prediction or six-class map was generated;
no satellite data were downloaded; no CDSE/openEO request was made; no external map,
database or field record was queried; no workflow `--run` command was invoked; no
original raster, manifest or raw export was modified.**

### 1.1 New and updated artefacts

| Artefact | Path | Size (B) | SHA-256 |
|---|---|---|---|
| Optical repair module | `pilot/processing/optical_repair.py` | 8,050 | `cd6ef38fc5c91586cc7885b62a864fc9805605e0b87fc06bd3767b037ac36804` |
| Observed-window module | `pilot/classification/observed_water.py` | 8,101 | `c3ba65e0a8da48a1f6e39ff1bbc2df113258c9341950d65e440d53f8c1e274d4` |
| Reference-frame module | `pilot/classification/reference_frame.py` | 37,927 | `7c3f821e10eaf3e3b48c3b51cfdad4573adacd14416ac865cf0e862102c2c42d` |
| Local builder / audit | `pilot/processing/task37_products.py` | 57,769 | `275058edf7fe9fc474f8a1a27e3fed2b1471fbf9864f1305f827f78e4f08bfca` |
| Offline tests | `tests/test_task37.py` | 40,332 | `1c7961dd968051192b88a705945d0ad694a3e9037bf4bfb555251958d3283d41` |
| Optical repair provenance | `docs/datasets/task37_PILOT-OBU-2018-WET_optical_repair.json` | 28,139 | `4fa5cbac4d9a176d69d1cb0c32e67bd267843e19490f917f80e632645912e5c2` |
| Observed-window provenance | `docs/datasets/task37_PILOT-OBU-2018-WET_observed_window_water.json` | 17,466 | `16f7b0e1443b91ba82d4612f636cbff50f8e9323eebfd45f52c8a26173919592` |
| Sampling-frame provenance | `docs/datasets/task37_PILOT-OBU-2018-WET_spatial_sampling_frame.json` | 26,954 | `5a9c12c0d3be9a7265251a427a2559a90fedefd31c82b452f2e25eec747d994e` |
| Unlabelled candidate register | `docs/datasets/task37_PILOT-OBU-2018-WET_reference_candidates.csv` | 126,878 | `fdbfab5b867e97c68401a7d4680519c3cbb6a79012bc1af279454fad387b17df` |
| Repaired wet indices (gitignored derived output) | `data/derived/task37/PILOT-OBU-2018-WET/S2_20181027/S2_indices_repaired_20m.tif` | 291,876 | `540227029063a70de5769e0dbc8c70004b6f044d421f1d70a13a4f41bd9bf82c` |
| Repaired wet index validity masks (gitignored derived output) | `data/derived/task37/PILOT-OBU-2018-WET/S2_20181027/S2_indices_repaired_valid_20m.tif` | 17,112 | `b34c902336449e48624eabb7cf6bef69e302b3ee62a1cd2da5633aa3d7f3030a` |
| Observed-window state raster (gitignored derived output) | `data/derived/task37/PILOT-OBU-2018-WET/observed_window_water_state_20m.tif` | 12,334 | `67775bd9178f23bcaa46cfeb21a8c08e2a736fffa12ec58aa89ec93b87694f39` |

The three provenance JSON files were generated at `2026-12-26T06:00:53Z`. The three
derived rasters live under the gitignored `data/derived/task37/` tree and are **new
files**, not replacements. The candidate CSV and provenance JSON files are tracked under
`docs/datasets/`. Outputs were produced by
`python -m pilot.processing.task37_products --write`; a second full `--write` run
reproduced the three rasters and the CSV byte-for-byte (identical SHA-256 and size).

---

## 2. Wet optical defect: cause, evidence and repaired indices

### 2.1 Confirmed cause

The wet Sentinel-2 L2A export uses the approved metadata-derived processing-baseline
05.00 scaling `(DN - 1000) / 10000`. The builder verified this independently against the
raw wet export `data/openeo/PILOT-OBU-2018-WET/exports/s2_fallback/attempt_3/openEO_2018-10-27Z.tif`
(3,689,601 B, sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793`):
the first six bands match the processed `S2_reflectance_20m.tif` bands with **maximum
absolute difference 0.0** (float32), well within the `<= 1e-6` expectation. **The scaling
is correct and is not the defect.** Negative or zero offset-corrected reflectances over
dark targets are physically valid L2A observations and were retained on the existing
`joint_valid` mask.

The defect is in the stored index calculation. `pilot.processing.optical._ratio` only
rejected denominators with `abs(denominator) <= 1e-6`; it had no non-negativity,
reflectance-range or physically meaningful denominator-floor check. On dark pixels where
the two-band sum is negative or near zero, the ratio explodes. The stored wet index
bands reproduce that old rule to float32 rounding (max abs differences `5.89e-5`,
`8.95e-5` and `2.98e-5` for NDWI, MNDWI and NDVI) and are therefore unsafe as stored.

Input support on the frozen AOI grid (437 x 575 = 251,275 px): `joint_valid` is 55,833 px
(22.22 % of AOI). SCL rejected 193,556 px (77.03 %); accepted SCL classes were 2, 4, 5 and
6; 57,719 px passed SCL but 1,886 accepted pixels had a valid fraction below the 0.80
support floor. Only 9,132 `joint_valid` pixels (3.63 % of AOI; 16.36 % of valid pixels)
have all six reflectances non-negative. Negative reflectance shares among the 55,833
`joint_valid` pixels: B02 43,296 px (77.55 %), B03 29,009 px (51.96 %), B04 43,477 px
(77.87 %), B08 1,391 px (2.49 %), B11 1,890 px (3.39 %), B12 7,639 px (13.68 %).

**Stored wet indices as found (unchanged files):**

| Index | Finite px | Out of range [-1,1] | Out-of-range % of finite | Min | Median | Max | Denominator < 0 px | `abs(denominator) <= 1e-6` px |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NDWI | 55,832 | 28,078 | 50.29 % | -1,221.02 | -0.9994 | 607.00 | 1,500 | 1 |
| MNDWI | 55,824 | 28,276 | 50.65 % | -675.01 | -0.9754 | 1,037.02 | 3,245 | 9 |
| NDVI | 55,830 | 42,723 | 76.52 % | -1,558.97 | 1.2374 | 832.99 | 1,549 | 3 |

Finite values outside the `joint_valid` mask: 0 for all three. Joint-valid pixels where
the stored index is non-finite (NaN): NDWI 1, MNDWI 9, NDVI 3.

### 2.2 Repair rule (`wet_optical_index_repair_v1`)

The repair was implemented in `pilot/processing/optical_repair.py` and applied by the
builder only on the existing wet 2018-10-27 scene; formulas and input bands are unchanged:

| Index | Inputs | Formula | Per-index valid mask |
|---|---|---|---|
| NDWI | B03, B08 | `(B03 - B08) / (B03 + B08)` | `joint_valid` AND both inputs finite AND both in `[0.0, 1.0]` AND `(a + b) > 0.01` |
| MNDWI | B03, B11 | `(B03 - B11) / (B03 + B11)` | same rule on its own two inputs |
| NDVI | B08, B04 | `(B08 - B04) / (B08 + B04)` | same rule on its own two inputs |

Encoding: invalid pixels are **NaN** in `S2_indices_repaired_20m.tif` (float32, bands
`NDWI`, `MNDWI`, `NDVI`, nodata NaN) and **0** in
`S2_indices_repaired_valid_20m.tif` (uint8, bands `NDWI_valid`, `MNDWI_valid`,
`NDVI_valid`). Both rasters preserve the frozen EPSG:6933 grid (437 x 575, transform
`(20, 0, 799360, 0, -20, 779980)`). Zero repaired values fall outside `[-1, 1]`, and zero
finite values fall outside their per-index validity mask.

**Repaired results (chosen denominator floor 0.01):**

| Index | Valid px | % of AOI | Min | p05 | Median | p95 | Max | Negative px | Positive px | Out of range | Finite outside mask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NDWI | 26,570 | 10.574 % | -1.0000 | -0.9867 | -0.8406 | -0.5133 | 0.9601 | 26,422 | 147 | 0 | 0 |
| MNDWI | 26,221 | 10.435 % | -1.0000 | -0.9765 | -0.7457 | -0.3977 | 0.9585 | 26,090 | 130 | 0 | 0 |
| NDVI | 12,018 | 4.783 % | -0.9712 | 0.3983 | 0.8550 | 0.9885 | 1.0000 | 180 | 11,837 | 0 | 0 |

Repaired-minus-stored maximum absolute difference where both are finite is
`1.19e-07` (float32 rounding), confirming the repair changes only validity and masking,
not the formula for surviving pixels. Mask overlap: any index valid 26,827 px (10.68 % of
AOI), all three valid 11,455 px (4.56 %), none valid 224,448 px (89.32 %).

**Denominator-floor sensitivity (counts only; all bounded in [-1, 1]):**

| Floor | NDWI valid | MNDWI valid | NDVI valid |
|---:|---:|---:|---:|
| 1e-6 | 26,591 | 26,240 | 12,034 |
| 1e-4 | 26,591 | 26,240 | 12,034 |
| 1e-3 | 26,591 | 26,240 | 12,034 |
| **0.01 (chosen)** | **26,570** | **26,221** | **12,018** |
| 0.05 | 26,306 | 26,049 | 11,790 |

The counts are stable from 1e-6 through 0.01, and 0.01 is retained as the approved
"0.5 % mean-reflectance floor across the two-band denominator".

### 2.3 Support bias and limits of the repair

Repaired support remains constrained by the same single high-cloud scene:

| Quadrant | AOI px | `joint_valid` px (%) | Repaired NDWI valid | Repaired MNDWI valid | Repaired NDVI valid |
|---|---:|---:|---:|---:|---:|
| NW | 62,566 | 0 (0.00 %) | 0 | 0 | 0 |
| NE | 62,853 | 5,775 (9.19 %) | 1,421 | 1,283 | 905 |
| SW | 62,784 | 24,489 (39.01 %) | 10,308 | 10,097 | 4,126 |
| SE | 63,072 | 25,569 (40.54 %) | 14,841 | 14,841 | 6,987 |

Limits: the repair creates no new optical observations and does not meet the G7 wet
optical floor; bounded `[-1, 1]` ratios are a numerical validity property, not an accuracy
claim; per-index masks differ because each index has different input bands; invalid
pixels do not mean "no water" or "no vegetation"; no threshold, class or label was
inferred from the repaired indices; no corrected wet feature stack was built; no
classifier was fitted or applied.

---

## 3. S1 comparability statement (carried forward, unchanged)

The dry and wet S1 composites share the frozen output lattice but **not** an identical
processing chain:

- **Dry S1 (`PILOT-OBU-2018-DRY`):** local `sarsen` 0.9.6 gamma0-terrain terrain
  correction with the prepared Copernicus GLO-30 DEM and noise removal.
- **Wet S1 (`PILOT-OBU-2018-WET`):** openEO `sar_backscatter(gamma0-terrain,
  COPERNICUS_30, noise_removal=True)` with bilinear resampling to 20 m.

Consequently dry-vs-wet radar and observed-water-window differences confound possible
seasonal or hydrological change with processing-chain differences (RTC implementation,
DEM source, noise-removal implementation and resampling). They support **descriptive
observed-window statements only**, are not a harmonised two-season retrievability
dataset, and cannot support an environmental-change attribution. The observed-window
diagnostic below is reported with that limitation.

---

## 4. Observed-window water diagnostic (`task37_vv_gamma0_db_lt_threshold_v1`)

### 4.1 Rule and frozen inputs

Existing dry and wet `S1_gamma0_composite_db.tif` VV gamma0 composites were read with the
existing dry/wet engineering-water diagnostics and obs support layers for cross-checking
only. Rule: a pixel is **observed water** in a window when its finite VV gamma0 (dB) is
**strictly below -17.0 dB**; the test is evaluated independently in the dry window
(2018-01-01..2018-03-31, 3 S1 looks) and the wet window (2018-07-01..2018-10-31, 10 S1
looks). State codes are descriptive only:

| Code | State key | Meaning |
|---:|---|---|
| 0 | `neither_observed` | VV at or above threshold in both observed windows |
| 1 | `dry_window_only` | VV below threshold in dry window only |
| 2 | `wet_window_only` | VV below threshold in wet window only |
| 3 | `both_observed_windows` | VV below threshold in both observed windows |
| 255 | `insufficient` | no valid observation in at least one window |

Codes are written as uint8 to the gitignored derived raster
`observed_window_water_state_20m.tif` on the frozen grid. They are **not**
water-permanence, hydroperiod or ecosystem-class labels and must never be copied into
`ecosystem_class` or `water_permanence`.

### 4.2 Measured counts (2018 AOI, 251,275 px)

| State / metric | Pixels | % of AOI |
|---|---:|---:|
| Valid in both windows | 251,275 | 100.00 % |
| Insufficient | 0 | 0.00 % |
| Dry-window water observed | 18,643 | 7.42 % |
| Wet-window water observed | 21,803 | 8.68 % |
| Both observed windows | 14,479 | 5.76 % |
| Dry window only | 4,164 | 1.66 % |
| Wet window only | 7,324 | 2.91 % |
| Neither observed | 225,308 | 89.67 % |

Wet minus dry observed-water difference: **+3,160 px (+16.95 % relative to dry observed
water)**. This is a two-window descriptive difference, not a validated flood extent,
inundation frequency or environmental-change attribution.

Near-threshold pixels: dry 8,826 px within 1 dB and 18,873 px within 2 dB of -17 dB;
wet 771 px within 1 dB and 2,101 px within 2 dB. The unfitted existing engineering-water
diagnostic (1=water, 2=non-water, 255=unsupported) was reproduced **exactly**: 0
mismatches and 0 unsupported pixels in both dry and wet windows.

### 4.3 Threshold sensitivity and spatial distribution

| Threshold (dB) | Dry water | Wet water | Neither | Dry only | Wet only | Both | Insufficient | Wet - dry (px) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| -22.0 | 6,153 | 1,358 | 244,180 | 5,737 | 942 | 416 | 0 | -4,795 |
| -20.0 | 10,793 | 15,998 | 232,605 | 2,672 | 7,877 | 8,121 | 0 | +5,205 |
| -19.0 | 12,710 | 20,399 | 229,598 | 1,278 | 8,967 | 11,432 | 0 | +7,689 |
| -18.0 | 15,169 | 21,366 | 227,810 | 2,099 | 8,296 | 13,070 | 0 | +6,197 |
| -17.5 | 16,775 | 21,601 | 226,717 | 2,957 | 7,783 | 13,818 | 0 | +4,826 |
| **-17.0 (chosen)** | **18,643** | **21,803** | **225,308** | **4,164** | **7,324** | **14,479** | **0** | **+3,160** |
| -16.5 | 21,162 | 21,970 | 223,423 | 5,882 | 6,690 | 15,280 | 0 | +808 |
| -16.0 | 23,995 | 22,137 | 221,178 | 7,960 | 6,102 | 16,035 | 0 | -1,858 |
| -15.0 | 31,583 | 22,500 | 215,002 | 13,773 | 4,690 | 17,810 | 0 | -9,083 |
| -14.0 | 41,553 | 22,907 | 206,392 | 21,976 | 3,330 | 19,577 | 0 | -18,646 |

The sign and magnitude of the wet-minus-dry difference change materially across a 4 dB
span (-4,795 px at -22 dB to +7,689 px at -19 dB to -18,646 px at -14 dB). The fixed
-17 dB rule remains an unfitted, unvalidated diagnostic; the sensitivity profile is part
of the record and forbids reading the chosen-threshold number as an accuracy-tested
change estimate.

| Quadrant | Grid px | Dry water | Wet water | Both | Dry only | Wet only | Neither | Insufficient |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NW | 62,566 | 7,172 | 8,679 | 5,217 | 1,955 | 3,462 | 51,932 | 0 |
| NE | 62,853 | 5,442 | 6,733 | 4,819 | 623 | 1,914 | 55,497 | 0 |
| SW | 62,784 | 5,995 | 6,391 | 4,443 | 1,552 | 1,948 | 54,841 | 0 |
| SE | 63,072 | 34 | 0 | 0 | 34 | 0 | 63,038 | 0 |

Observed water in the wet window is absent from the SE quadrant under this rule and
highly concentrated in the NW/NE/SW; this is reported as observed spatial structure, not
as absence of water or a verified label.

Limits: two 2018 seasonal windows only; one year cannot establish permanence,
seasonality, intermittence or annual hydroperiod; no independent reference observations
were collected; no accuracy figure is claimed; dry and wet RTC/DEM chains differ;
C-band radar can miss sub-canopy or herbaceous inundation; not a validated water map,
flood map, classifier output or ecosystem classification.

---

## 5. Unlabelled spatially balanced reference-candidate frame

### 5.1 Design

`pilot/classification/reference_frame.py` builds a candidate search frame that uses
**only independent Copernicus GLO-30 DEM terrain context** (prepared tile
`data/interim/PILOT-OBU-2018-DRY/dem/Copernicus_DSM_COG_10_N06_00_E008_00_DEM_20m_6933_ellipsoidal.tif`,
644,787 B, sha256 `f9d800e6f6392018a544960e8b44074123f86d12daed25cd4f7f01ab4b65d389`).
No reference row, S1/S2 feature, index, engineering-water diagnostic, model prediction
or classifier output selected or labelled any candidate.

- AOI partition: 5 x 5 = 25 macro-blocks; 6 target strata (the frozen six classes).
- One candidate per (target, macro-block) cell: up to **150** candidates; classes drawn
  in order 1..6, macro-blocks in row-major order, with the same pixel removed before the
  next target's draw in that block.
- Deterministic RNG: private `random.Random(20180331)`.
- Conditional inclusion probability recorded per row:
  `1 / eligible_remaining_at_draw` after earlier sequential draws in the macro-block.
  This is explicitly **not** an equal-probability sample and is not intended for
  design-based area estimation; it is a conditional candidate-selection probability.

**Eligibility rules and counts (independent terrain context only):**

| Target | Target name | Eligibility rule (DEM-derived; context only) | Eligible px | % AOI |
|---:|---|---|---:|---:|
| 1 | River and stream ecosystems | within 2 px (40 m) of D8 drainage proxy (accumulation >= 500 cells) and slope <= 15 deg | 33,967 | 13.52 % |
| 2 | Natural lakes and ponds | local valley depth >= AOI p80, slope <= 5 deg, > 1 px from drainage proxy | 33,508 | 13.34 % |
| 3 | Reservoirs and artificial freshwater impoundments | 1-8 px from drainage proxy, slope <= 3 deg, valley depth >= AOI p50 | 43,145 | 17.17 % |
| 4 | Freshwater marshes | slope <= 2 deg and valley depth >= AOI p50 | 76,189 | 30.32 % |
| 5 | Freshwater swamps and vegetated wetlands | slope <= 1.5 deg and valley depth >= AOI p75 | 25,830 | 10.28 % |
| 6 | Seasonally inundated freshwater floodplains | within 6 px (120 m) of drainage proxy, slope <= 5 deg, valley depth >= AOI p30 | 73,054 | 29.07 % |

Terrain context uses 8.0 px smoothing of the prepared GLO-30 tile and a D8 flow
accumulation threshold of 500 cells. Valley-depth thresholds: p30 -0.7106 m,
p50 0.3600 m, p75 1.5354 m, p80 1.8801 m. Context value ranges across the AOI: elevation
34.30-136.39 m (median 46.43 m), slope up to 33.08 deg (median 1.81 deg), valley depth
-27.77 to 17.65 m, flow accumulation 1-101,781 cells, drainage distance 0-57.78 px.
**This terrain context is static geography for stratification only: it is not
hydrography, not authoritative evidence, and cannot satisfy any class evidence
requirement.**

### 5.2 Selected frame, provisional partition and verification

- Candidates selected: **150** (25 per target; 0 skipped cells; all in AOI; all unique
  pixels).
- Conditional inclusion probabilities: all 150 min 0.000191791331, median
  0.000592769061, max 0.008695652174.
- Provisional spatial partition uses the frozen contiguous 20 px block rule:
  `block_size=20`, `val_fraction=0.3`, `seed=20180331`, `buffer_blocks=1`; only
  `planned_partition` is populated. Every row's final `partition` remains `unassigned`;
  the final split must be recomputed on included, independently evidence-supported
  reference rows.
- Planned counts: **train 98 / validation 45 / buffer 7**.

| Target | Train | Validation | Buffer | Total |
|---:|---:|---:|---:|---:|
| 1 | 15 | 10 | 0 | 25 |
| 2 | 19 | 5 | 1 | 25 |
| 3 | 16 | 8 | 1 | 25 |
| 4 | 16 | 8 | 1 | 25 |
| 5 | 16 | 7 | 2 | 25 |
| 6 | 16 | 7 | 2 | 25 |
| **Total** | **98** | **45** | **7** | **150** |

Planned separation was verified on the frozen 20 px block grid: validation block count
37, train block count 88, buffer block count 5; validation row span 9 blocks, column span
22 blocks; train-validation block violations **0**; `separation_verified=true`.

### 5.3 Unlabelled candidate register

`docs/datasets/task37_PILOT-OBU-2018-WET_reference_candidates.csv` has **150 rows x 42
columns**, SHA-256 `fdbfab5b...`, and is an additive superset of the frozen 19-field
`reference_register_v1` schema (all 19 frozen fields present; 23 candidate-frame fields
added, including `candidate_target_class`, `candidate_status`, `label_status`,
`evidence_status`, terrain context, `planned_partition`, frame-stratum and inclusion
probability fields). Every row was validated as unlabelled:

| Field | Value on all 150 rows |
|---|---|
| `cell_id` | `PILOT-OBU-2018-WET` |
| `ecosystem_class` | `0` (not ecosystem-labelled) |
| `water_permanence` | `255` (not assigned) |
| `candidate_target_class` | 1-6 target search stratum (25 rows each); **not** an ecosystem label |
| `candidate_status` | `unlabelled_candidate_pending_evidence` |
| `label_status` | `unlabelled` |
| `evidence_status` | `not_collected` |
| `evidence_source`, `evidence_date`, `evidence_reference`, `interpreter`, `interpretation_date_utc`, `confidence`, `uncertainty` | empty |
| `inclusion_decision` | `pending` |
| `inclusion_reason`, `exclusion_reason` | empty |
| `partition` | `unassigned` |
| `planned_partition` | provisional train / validation / buffer only |
| `frame_inclusion_probability` | `1 / eligible_remaining_at_draw` |
| `frame_seed` | `20180331` |

**Labels and verified reference rows: 0.** No reference target is met. Every class has
**0 verified train / 0 verified validation** rows against the frozen minimum of >= 30
train and >= 15 validation per claimed class. `candidate_rows_are_usable_reference_samples=false`;
candidates are a collection frame, not reference samples. Tamper and validation tests
reject any candidate carrying a label, evidence, assigned decision or assigned partition.

### 5.4 Evidence requirements, external sources and licence/recording protocol

Each target carries an explicit independent-evidence requirement and a list of
insufficient-alone signals (all recorded in the frame JSON): independent hydrography /
connected-channel evidence for class 1; standing water in a closed natural basin with
natural origin and no dam/embankment for class 2; independent dam, embankment, weir or
constructed-basin record for class 3; non-forested herbaceous wetland vegetation with
shallow seasonal inundation or hydric soils for class 4; woody/forested wetland canopy
over hydric soils with persistent or sub-canopy inundation for class 5; low-lying
floodplain geomorphology adjacent to a drainage network with seasonal inundation for
class 6. Terrain proxies, S1/S2 indices, the engineering-water diagnostic and this frame's
target stratum are never sufficient evidence by themselves.

Recommended external sources are listed in the frame JSON with status "not queried or
downloaded in Task 37": national hydrography and hydrological records (e.g. NIHSA /
OSGOF), HydroSHEDS/HydroRIVERS/HydroATLAS, Global Dam Watch and national dam/reservoir
registers, GLWD and national wetland maps, Copernicus Global Land Cover / ESA WorldCover
(context screening only), licensed sub-metre to sub-3 m VHR imagery and field/photo
records. Dynamic World, JRC Global Surface Water and engineering-water diagnostics are
not independent labels. Natural Earth 50 m rivers/lakes extracts available locally had
no features intersecting this AOI in exploratory checks and were not used.

Licence and recording rules: record the source licence/terms and redistribution
permission before collecting; record the actual image capture or record date, not the
interpretation date; a different season cannot evidence 2018 hydroperiod; record a named
interpreter person/role and documented protocol, never a model or classifier; record
confidence (`low|medium|high`) and residual uncertainty separately from any model score;
set an exclusion reason and keep the candidate out of reference counts when evidence
does not meet the requirement.

Limits: the 150 candidates are 25 macro-blocks x 6 target strata and are not a formal
equal-probability sample of all AOI pixels; inclusion probabilities are conditional on
earlier sequential draws and vary by target/block; the partition is provisional; no
external evidence was downloaded or queried; no label was assigned; no classifier was
fitted or predicted.

---

## 6. Readiness consequences (Task 36 decisions unchanged)

Task 36 decisions remain in force:

- **A Open-water detection: conditionally ready** (assessed on 100 % two-season S1
  coverage); still blocked from a validated product by 0 independent reference labels,
  the unfitted threshold, 20 m mixed pixels, wet optical sparsity and dry/wet RTC-chain
  differences.
- **B Seasonal water-occurrence characterization: conditionally ready**; the
  observed-window diagnostic now freezes an explicit deterministic rule, state codes,
  threshold sensitivity and near-threshold counts from existing data only. It remains
  unfitted and unvalidated, covers two 2018 windows only, and makes no permanence claim.
- **C Six-class ecosystem classification: not ready**; no class is identifiable from
  current evidence, and repaired wet indices do not create a wet feature frame or close
  the missing hydrography, impoundment-origin, vegetation-structure or floodplain-adjacency
  evidence gaps.
- **D Independent accuracy assessment: not ready**; the independently verified
  reference-label count is still **0**.

The repaired wet optical rasters are bounded and separately saved, but they are not an
accuracy claim and do not meet the G7 wet optical floor (one high-cloud acquisition,
22.22 % joint-valid support, NW quadrant 0 %).

**Recommended next approved step:** collect independent evidence for the 150 frozen
candidates using the evidence matrix and licence/recording protocol (authoritative
hydrography and floodplain layers, dam/impoundment registers, wetland/land-cover
context, licensed VHR imagery interpretation and field/photo records) under a separate
task with explicit source approval and licensing; validate and record rows with
`validate_register_rows`; recompute the final spatial partition on included labelled
rows. Any separate wet/seasonal feature frame, adequacy assessment or classifier fit
requires fresh approval only after the reference minima and adequacy gates pass. None of
that occurred here.

---

## 7. Integrity, reproducibility and tests

### 7.1 Input integrity and original products

- `python -m pilot.processing.task37_products --write` checked **20 inputs**: all 15
  pinned baseline digests matched their expected Task 36 SHA-256 values, all 20 matched
  before and after output generation (`inputs_unchanged=true`, 0 changed, 0 missing).
  The watched set includes the dry and wet stack manifests, wet S2 reflectance, stored
  indices, quality and valid-fraction rasters, the raw wet S2 export, the wet S2
  composite and observation support, dry/wet S1 composites and engineering-water
  diagnostics, and the prepared DEM.
- Independent manifest verification: dry manifest `task22_PILOT-OBU-2018-DRY_stack.json`
  (42,098 B, sha256 `7cff3847...`) **12/12** outputs present with matching size and
  SHA-256 (21,793,904 B); wet manifest
  `task27_PILOT-OBU-2018-WET_openeo_stack.json` (110,165 B, sha256 `ff285ff1...`)
  **38/38** outputs present with matching size and SHA-256 (38,182,108 B).
- Dry baseline helper: **143 rows checked, 142 matched, 1 expected mismatch only
  (`data/aggregate_ledger.json`), 0 missing, 678,848,152 B**. The unchanged baseline
  includes 12/12 dry Task 22 outputs.
- Provenance JSONs record matching sizes and SHA-256 for the repaired index raster,
  repaired validity raster, observed-window state raster and candidate CSV. A second
  `--write` run reproduced all three derived rasters and the CSV byte-for-byte.
- `data/` and `.env` remain gitignored/untracked; no original product was overwritten;
  the only new raster files are the three derived files under `data/derived/task37/`.

### 7.2 Tests

- `python -m unittest tests.test_task37 -v`: **22 tests, OK**. Coverage: optical input
  mapping and unchanged formulas; bounded `[-1, 1]` repair and NaN/mask encoding;
  negative and near-zero denominator exclusion; strict floor and sensitivity; repaired
  summary and error contracts; observed-window point/near-threshold masks, state codes,
  threshold sensitivity, no hydroperiod/permanence language; terrain context and
  eligibility; candidate determinism, spatial balance, conditional probabilities and
  unlabelled invariants; rejection of any labelled/tampered candidate; contiguous
  buffered planned partition; register-schema compatibility; evidence requirements and
  source coverage; generated provenance/candidate assets and pinned-baseline manifest
  hashes.
- Relevant existing modules
  (`tests.test_classification tests.test_readiness tests.test_reference_register
  tests.test_processing`): **135 tests, OK (skipped=4)**.
- Full suite (system Python 3.12, `python -m unittest discover -s tests -v`): **523 tests OK (skipped=6)** in 646.203 s (517 passed, 0 failures).

### 7.3 Explicit negative confirmations

No classifier was fitted, no classifier was executed, no prediction was produced, no
classification raster or six-class map exists, and no reference label or verified
sample was generated. No satellite data were downloaded, no CDSE/openEO job was
created, no remote processing or external paid service was used, no external reference
source was queried or downloaded, and no workflow `--run` command was invoked. No
original manifest, raster, stack or raw export was modified. No national-scale
processing was performed.

---

## 8. Blockers and next step

Remaining blockers for the six-class OBU product: **0 independently verified reference
labels** (all six classes 0 train / 0 validation against >= 30 + >= 15 minima); no
independent hydrography/network, impoundment-origin, vegetation-structure/canopy or
floodplain-adjacency evidence; wet optical support limited to one high-cloud scene
(22.22 % joint-valid, NW quadrant 0 %); dry/wet S1 processing chains differ; observed
water windows cover only 2018 and the -17 dB rule is unfitted and unvalidated. The
spatial sampling frame and provisional partition are ready as a collection design, not
as training data.

**Next approved step:** an independently approved reference-evidence collection task
using the 150 unlabelled candidates and the recorded evidence/source/licence protocol
(external authoritative layers, licensed VHR imagery interpretation, field/photo
records), followed by register validation and final partition recomputation on included
labelled rows. Only after reference minima and feature-adequacy gates pass may a
separate feature-frame and classifier-fit task be proposed. No further remote job,
download or classifier fit is authorised by Task 37.
