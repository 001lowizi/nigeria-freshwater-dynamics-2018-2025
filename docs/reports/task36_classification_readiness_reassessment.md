# Task 36 - Classification readiness reassessment after wet-season observation assembly

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland Freshwater Ecosystems in Nigeria (2018-2025)
**Cells:** `PILOT-OBU-2018-DRY` and `PILOT-OBU-2018-WET` (same frozen OBU lattice)
**Date:** 2026-12-26
**Status:** **Assessment and planning only.** The wet-season observation stack now exists alongside the dry-season stack, but no classifier was fitted, no prediction was made, no reference label or sample was generated, and no raster or manifest was modified. No remote job, satellite download or remote processing occurred.

**Starting point:** HEAD `2f730418b1258b495464620b3f164422c2bbc39a` (`origin/main`), clean working tree. The Task 35 wet-stack assembly commit is the baseline.

**Machine-readable and supporting assets checked:**

| Artefact | Path | Measured state |
|---|---|---|
| Dry stack manifest | `docs/datasets/task22_PILOT-OBU-2018-DRY_stack.json` | 42,098 B, sha256 `7cff3847cc6011cee7746c3f60cda9e3590ac01ee0126e9b831216ae961fcca7`, generated `2026-12-17T02:16:30Z` |
| Wet stack manifest | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` | 110,165 B, sha256 `ff285ff1abbb2f498adbbefe376ccda72e1910dea0c5c4bd3fa509ac55e159e4`, generated `2026-12-25T19:42:04Z` |
| Task 25 readiness record | `docs/datasets/task25_PILOT-OBU-2018-WET_classification_readiness.json` | 13,493 B, sha256 `2fb7e5f03fc6f28a26ed062dabecf26fdb067b12546cf3db12ecee21f06f646f`; records the earlier wet-missing state, 0 reference rows, `fit_permitted=false` |
| Reference register template | `docs/datasets/task25_reference_register_template.csv` | 223 B, sha256 `bbf90f0e483c36cad7e566471d8fd6e07f84d431e0005fc97f3d12e74c799d1b`; 19-column header only, 0 data rows |
| Task 24 dry feature stack | `data/processed/PILOT-OBU-2018-DRY/classification/pilot_feature_stack_20m.tif` | 10,663,093 B, sha256 `ef9a934a51a976a64bfe94aa0be04a513f61e88da53f6d4f25ee8873e40c920e`; 14 bands, dry-only |
| Staged DEM | `data/interim/PILOT-OBU-2018-DRY/dem/Copernicus_DSM_COG_10_N06_00_E008_00_DEM_20m_6933_ellipsoidal.tif` | 644,787 B, sha256 `f9d800e6f6392018a544960e8b44074123f86d12daed25cd4f7f01ab4b65d389` |
| Persistent wet state (gitignored) | `data/openeo/PILOT-OBU-2018-WET/state.json` | 73,768 B, sha256 `4aa032fec939add6671cf6f9db035c5721b645b2ba0dec3169ff8690ce4c0a08`; schema 2.0, all 14 steps complete, `active_job=null` |
| Wet aggregate validation (gitignored) | `data/openeo/PILOT-OBU-2018-WET/validation.json` | 47,729 B, sha256 `c9fe98aa86dc9eaa55bd9a757b1db9300481575bd193d17a1fe5298ea2f5e6fe`; `all_valid=true` |

---

## 1. Scope, evidence basis and method

Task 36 re-asks the Task 25 classification-readiness question now that the wet-season stack
has been assembled. It is **not** a classification task and does not authorise one.

Read-only checks performed for this reassessment:

- re-hashed and re-read every output recorded in both stack manifests, compared byte size,
  SHA-256, CRS, width/height, transform, bounds, band descriptions, dtypes and nodata metadata;
- measured actual raster content (finite/NaN counts, value ranges, categorical counts,
  cross-season overlap, cloud/SCL masks, support-count distributions, engineering-water
  cross-tabulation and feature correlations) with system Python 3.12 / rasterio 1.5.2 / numpy
  2.5.5, using temporary read-only scripts outside the repository;
- scanned the repository for reference-label assets and verified the reference schema,
  validation and spatial-partition rules in `pilot/classification/samples.py`,
  `pilot/classification/reference_register.py` and
  `pilot/classification/readiness.py`;
- inspected actual feature code and rasters (`pilot/classification/features.py`,
  `pilot/classification/legend.py`, `pilot/classification/adequacy.py`), not only schemas;
- ran the dry baseline integrity helper, targeted classification/readiness/reference tests and
  a tracked-file secret scan after staging the documentation changes.

No file under `data/` was written during Task 36. No workflow `--run` command was invoked. No
remote service was contacted. No classifier was fitted, no prediction was made, no reference
sample or label was generated, and no raster was reprocessed or modified.

---

## 2. Integrity and common-grid verification (measured facts)

### 2.1 Manifests and outputs

| Check | Dry (`PILOT-OBU-2018-DRY`) | Wet (`PILOT-OBU-2018-WET`) |
|---|---|---|
| Outputs listed in manifest | 12 | 38 |
| Outputs present on disk matching manifest | **12 / 12** | **38 / 38** |
| Byte-size mismatches | 0 | 0 |
| SHA-256 mismatches | 0 | 0 |
| Grid/CRS/transform mismatches | 0 | 0 |
| Band-name or dtype mismatches | 0 | 0 |
| Missing outputs | 0 | 0 |
| Sum of manifest output bytes | 21,793,904 B | 38,182,108 B |
| Files on disk in processed cell directory | 35 files, 102,025,767 B | 38 files, 38,182,108 B |
| Extra files beyond manifest list | 23 intermediate/classification files (including Task 24 outputs and per-date inputs); expected, not missing outputs | 0 extra files |

Dry and wet manifests therefore describe their complete processed observation stacks without
missing, altered or unexpected outputs. The 23 extra dry files include the Task 24
classification intermediates and are covered by the dry baseline check (Section 9); they are
not unrecorded corruption.

### 2.2 Common frozen grid

All 50 manifest outputs (12 dry + 38 wet) share the same grid and pixel alignment:

- CRS `EPSG:6933`;
- width **437**, height **575** (251,275 pixels);
- transform `(20, 0, 799360, 0, -20, 779980)`;
- bounds `(799360, 768480, 808100, 779980)`;
- resolution 20 m; AOI mask `in_aoi = 1` on all 251,275 pixels in the measured dry and wet
  quality rasters and in the S1 quality rasters. No pixel lies outside the AOI.

Band names and dtypes match the manifests on every output. Wet per-date S1 GeoTIFFs declare
`nodata=NaN`; the composite rasters have `nodata=None` in their headers while storing NaN
where data are missing. In the wet optical composite, unsupported pixels are explicit NaN
(195,442 NaNs in each reflectance band; index bands have 195,443 / 195,451 / 195,445 NaNs
for NDWI/MNDWI/NDVI), so consumers must test finiteness rather than rely on a GeoTIFF nodata
tag.

Key measured output digests:

| Output | Bytes | SHA-256 |
|---|---:|---|
| Dry `S2_features_composite_20m.tif` | 6,675,767 | `69c20a3e02b89ca5d9bf09227cc7cf8ed35805240989a663d98769415adbf537` |
| Dry `S1_gamma0_composite_db.tif` | 1,590,079 | `6c9f171f19cd5e1b3ec95bc2ce918e2b62d25dabe9ee66151fecb5eb88c96655` |
| Dry `observation_support_20m.tif` | 6,444 | `57d69b56777c1706c05673bcda11be966358dc9ebb82df46bb51fef1527960da` |
| Dry `S1_engineering_water_class_20m.tif` | 10,540 | `6c995ff05b451159d8af77c46b7e382ca3a6cbc99886abecd2d60fb006f52d3c` |
| Wet `S2_features_composite_20m.tif` | 1,735,908 | `ceb28b0510b856d9b33864446c776902656f9a523f1ed4c2a9d98963acf6f128` |
| Wet `S1_gamma0_composite_db.tif` | 1,576,861 | `e49cba2c18096d3244266c4651a142d4a3846ed9921bcdc2e22631d0e8074149` |
| Wet `observation_support_20m.tif` | 19,177 | `d235f51b75a9e484f2251188b3c1431866e22b01c3a003c483e1e8fce0e59c84` |
| Wet `S1_engineering_water_class_20m.tif` | 3,788 | `24b13afdd447ee63d001297756007db23e634e04237804b3ea716042bed247ec` |
| Wet `S2_20181027/S2_indices_20m.tif` | 568,898 | `c574e048f5ca77f723fa17bf9de2e00a2bdee3eef603da0e46b0bcd1435d2d11` |
| Wet `S2_20181027/S2_quality_20m.tif` | 29,762 | `837533deca7b459d02b9994717dbc7b56f214ad5fbec2b9251e036dfd8abeef2` |

### 2.3 Inconsistencies and stale records found

1. **No data or manifest integrity failure exists** in either stack.
2. `pilot/classification/readiness.py` is still written around the Task 25 default state
   (`WET_PRODUCTS_VERIFIED_DEFAULT = 0`, "wet window not yet downloaded"), and the Task 25
   readiness JSON still records wet observations as missing. **That record is stale as a
   description of the wet stack**, although its reference state (0 rows, `fit_permitted=false`)
   is still correct. Task 36 report supersedes its observation statement; no production gate
   or code default was changed in this assessment-only task.
3. `pilot/classification/features.py` is hard-pinned to `PILOT-OBU-2018-DRY` and rejects a
   wet manifest. There is no wet feature frame and no materialised seasonal-occurrence
   feature layer; wet assembly only performed a layout/digest compatibility check
   (`build_feature_frame_executed=false`).
4. The dry manifest's 12-output list omits 23 intermediate files present in the dry directory;
   all 12 manifest outputs match, and the extra files include the Task 24 classification
   outputs. This is a manifest-scope note, not a missing-file error.
5. Wet backend processing used `sar_backscatter(gamma0-terrain, COPERNICUS_30,
   noise_removal=True)` while the dry stack used the local `sarsen`/GLO-30 chain. The stacks
   share a grid, not a byte-identical radar processing chain.

---

## 3. Dry, wet and joint observation support (measured facts)

### 3.1 Acquisition, temporal and spatial support

| Metric | Dry window 2018-01-01..2018-03-31 | Wet window 2018-07-01..2018-10-31 |
|---|---|---|
| S1 acquisitions / half-month bins | 3 / 3 | 10 / 8 |
| S1 dates | 2018-01-31, 2018-02-12, 2018-02-24 | 2018-07-06, 07-18, 07-30, 08-11, 08-23, 09-04, 09-16, 09-28, 10-10, 10-22 |
| S1 cadence in window | 12 days across the three looks | 12 days across all ten looks |
| S2 acquisitions / bins | 3 / 2 | 1 / 1 |
| S2 dates (scene cloud cover) | 2018-01-05 (1.24%), 2018-01-25 (0.24%), 2018-01-30 (10.54%) | 2018-10-27 (57.97%) |
| G7 cell-level floor (>=3 acquisitions, >=2 bins) | S1 pass, S2 pass | **S1 pass, S2 fail** (1 acquisition / 1 bin; scene cloud above 40% planning limit) |
| Radar composite support (finite VV and VH) | 251,275 px = 100% | 251,275 px = 100% |
| Per-date S1 both-polarisation valid coverage | 251,275 px on each of 3 dates = 100% | 250,030-250,884 px per date = 99.50-99.84% (7 of 7 validation checks passed per date) |
| Optical composite pixels with support | 251,275 finite (100%) | 55,833 px = **22.22%** of AOI |
| Grounded both-season overlap | S1: 251,275 px; S2 all 9 bands finite: 55,820 px (22.21%) | S2: 55,833 px supported; 55,820 all-band finite |

**Radar pixel support distribution (measured):**

- Dry: every AOI pixel has 3 radar acquisitions and 3 radar bins.
- Wet: `radar_acquisitions` is 10 for 246,039 px (97.92%), 9 for 4,623 px (1.84%), 8 for
  572 px (0.23%), 7 for 40 px (0.02%), 5 for 1 px; every pixel has at least 5 acquisitions.
  `radar_bins` is 8 for 248,442 px (98.87%), 7 for 2,651 px (1.06%), 6 for 177 px, 5 for
  4 px, 4 for 1 px; every pixel has at least 4 bins. No dry or wet pixel is radar-unsupported.

**Optical pixel support distribution (measured):**

- Dry: optical acquisitions = 3 on 250,584 px, 2 on 651 px, 1 on 40 px; optical bins = 2 on
  250,647 px, 1 on 628 px. Every pixel has at least one dry optical observation, but
  250,584 px (99.73%) are G7 optical-sufficient; 628 px have one bin.
- Wet: optical acquisitions = 1 and bins = 1 on 55,833 px; 0 on 195,442 px. Because the wet
  window has only one S2 acquisition, **0 wet pixels satisfy the G7 optical floor**
  (`optical_sufficient_pixels = 0`), even though 55,833 px have a single observation.

### 3.2 Cloud, shadow and valid-fraction limits

**Dry optical quality (measured):**

- 2018-01-05: accepted SCL 250,761 (including 11 dark-flag px flagged for review); rejected
  SCL 514 px (466 unclassified, 48 cirrus); 114 accepted-SCL px failed the >=0.80
  valid-fraction rule -> 250,647 jointly valid px (99.75%).
- 2018-01-30: accepted SCL 251,222; rejected SCL 53 px (unclassified); 27 accepted-SCL px
  failed valid fraction -> 251,195 jointly valid px (99.97%).
- Dry composite is finite everywhere because acquisitions cover each other's gaps; the
  dry-window cloud/shadow limitation is small (<=0.25% rejected or low-support on the
  measured dates).

**Wet optical quality (measured from `S2_20181027/S2_quality_20m.tif`, 251,275 px):**

| SCL code / mask | Pixels | % AOI |
|---|---:|---:|
| 2 dark/terrain-shadow (accepted, flagged) | 6 | 0.002% |
| 3 cloud shadow (rejected) | 1,449 | 0.58% |
| 4 vegetation (accepted) | 46,007 | 18.31% |
| 5 bare (accepted) | 9,216 | 3.67% |
| 6 water (accepted) | 2,490 | 0.99% |
| 7 unclassified (rejected) | 4,720 | 1.88% |
| 8 medium-probability cloud (rejected) | 55,350 | 22.03% |
| 9 high-probability cloud (rejected) | 104,944 | 41.76% |
| 10 thin cirrus (rejected) | 27,093 | 10.78% |
| **Accepted SCL total (2,4,5,6)** | **57,719** | **22.97%** |
| **Rejected SCL total (3,7,8,9,10)** | **193,556** | **77.03%** |
| Accepted SCL but valid fraction <0.80 | 1,886 | 0.75% |
| **Jointly valid optical pixels** | **55,833** | **22.22%** |

Cloud-related SCL classes 8+9+10 alone cover 187,387 px (74.57% of the AOI). The scene-level
57.97% cloud cover understates the usable-AOI shortfall because cloud, cirrus, shadow,
unclassified pixels and the 0.80 valid-fraction rule all remove pixels.

**Wet optical coverage is strongly spatially biased (measured):**

| Quadrant | Jointly valid pixels | Quadrant AOI pixels | Valid fraction |
|---|---:|---:|---:|
| NW | 0 | 62,566 | 0.00% |
| NE | 5,775 | 62,853 | 9.19% |
| SW | 24,489 | 62,784 | 39.01% |
| SE | 25,569 | 63,072 | 40.54% |

198 of 575 rows (34.4%) contain **zero** valid wet optical pixels; 351 rows (61.0%) have
<10% valid coverage; only 4 columns have <10% valid coverage. Optical coverage is therefore
not missing at random: the cloudy north-west, which contains 7,172 dry-season engineering
water pixels (38.5% of all dry water), has no wet optical observation at all.

Wet optical availability also tracks water state poorly: the fraction of pixels with valid
wet optical support is 13.22% for stable water (1,914/14,479), 17.48% for dry-only water
(728/4,164), **3.58% for wet-only water (262/7,324)** and 23.49% for stable non-water
(52,916/225,308). Wet-season optical data therefore under-represent exactly the seasonal
water expansion they would be needed to corroborate.

### 3.3 Wet optical value-integrity finding (measured; no files altered)

The wet S2 reflectances were produced with the metadata-derived processing-baseline 05.00
scaling `(DN - 1000) / 10000`. That scaling is empirically confirmed in Task 30/35 and is not
a validation failure. However, in the 55,833 jointly valid wet pixels, many dark targets have
negative BOA reflectance values, which makes stored normalised-difference indices exceed the
defined `[-1, 1]` range wherever denominators approach zero or are negative. Measured counts
inside `joint_valid`:

| Wet band | Negative pixels | % of 55,833 | Min | Median | Max |
|---|---:|---:|---:|---:|---:|
| B02 | 43,296 | 77.55% | -0.0753 | -0.0308 | 0.2735 |
| B03 | 29,009 | 51.96% | -0.0669 | -0.0016 | 0.2833 |
| B04 | 43,477 | 77.87% | -0.0805 | -0.0297 | 0.2902 |
| B08 | 1,391 | 2.49% | -0.0752 | 0.3112 | 0.5786 |
| B11 | 1,890 | 3.39% | -0.0878 | 0.1665 | 0.4852 |
| B12 | 7,639 | 13.68% | -0.0913 | 0.0379 | 0.4629 |

46,701 of 55,833 valid wet pixels (83.64%) have at least one negative reflectance band;
only 9,132 px (16.36%) have all six bands >= 0. Negative index denominators occur for NDWI
`B03+B08` in 1,500 px, MNDWI `B03+B11` in 3,245 px and NDVI `B08+B04` in 1,549 px; near-zero
denominators (|sum| < 0.01) occur in 334, 1,227 and 386 px respectively.

| Wet stored index | Finite pixels | Outside `[-1,1]` | % finite | `abs > 2` | Min | Median | Max |
|---|---:|---:|---:|---:|---:|---:|---:|
| NDWI ((B03-B08)/(B03+B08)) | 55,832 | 28,078 | 50.29% | 1,996 | -1,221.02 | -0.999 | 607.00 |
| MNDWI ((B03-B11)/(B03+B11)) | 55,824 | 28,276 | 50.65% | 3,959 | -675.01 | -0.975 | 1,037.02 |
| NDVI ((B08-B04)/(B08+B04)) | 55,830 | 42,723 | 76.52% | 3,534 | -1,558.97 | 1.237 | 832.99 |

For contrast, dry stored indices are mathematically in range on all 251,275 px: NDWI
-0.568..0.081 (median -0.381), MNDWI -0.619..0.211 (median -0.398), NDVI -0.105..0.592
(median 0.348). Dry index distributions are narrow (notably NDWI max 0.081 and MNDWI max
0.211), so thresholds calibrated on dry indices are not automatically transferable to wet
imagery even after wet indices are corrected.

**Interpretation:** as stored, the wet NDWI/MNDWI/NDVI bands are not analytically safe for
thresholding, feature importance or classifier input. The wet reflectances themselves may
still be used after a documented mask and recomputation rule, but that is a separate
processing/approval task. Task 36 did not recompute them.

### 3.4 Seasonal radar behaviour and engineering water diagnostic

The existing `S1_engineering_water_class_20m.tif` is an **unfitted diagnostic** defined as
water when composite `VV < -17 dB` (2 = non-water, 255 = outside AOI). It exactly reproduces
the threshold on all 251,275 px in both seasons (0 mismatches). It is not a validated label
and is not used here as truth.

| Diagnostic | Dry | Wet |
|---|---:|---:|
| Water (VV < -17 dB) | 18,643 px (7.42%) | 21,803 px (8.68%) |
| Non-water | 232,632 px (92.58%) | 229,472 px (91.32%) |
| Unsupported/outside | 0 | 0 |

Cross-season transition counts (dry -> wet):

| State | Pixels | % AOI |
|---|---:|---:|
| Water both seasons (stable observed water) | 14,479 | 5.76% |
| Water dry, non-water wet (dry-only water) | 4,164 | 1.66% |
| Non-water dry, water wet (wet-only water) | 7,324 | 2.91% |
| Non-water both seasons | 225,308 | 89.67% |

Net diagnostic water change is +3,160 px (+1.26 percentage points of AOI; +16.95% relative
to dry water): 7,324 pixels gained and 4,164 lost under the fixed threshold. This measures
that the two seasons differ in the S1 stack; it does not validate the change as flood extent,
because the diagnostic threshold is unfitted, the dry and wet RTC chains are not identical,
and no independent reference exists.

**Radar value-quality note (measured):** dry VH has 247 px < -45 dB (minimum -104.81 dB;
p01 -31.43 dB) and 891 px < -35 dB; dry VV is >0 dB on 272 px (max 19.92 dB). Wet VV is >0 dB
on 347 px (max 21.41 dB) though wet VH has no values below -34.19 dB. These tails are small
but real; robust outlier handling is needed before any model use and no values were altered.

### 3.5 What the combined observations do and do not support

Clinically separating the claims:

| Claim | What the current stacks support | Binding limits |
|---|---|---|
| **Open-water detection** | S1 has 100% AOI coverage in both seasons (3 dry, 10 wet looks), 20 m, with a clear low-VV separation of open-water candidates (diagnostic medians: dry stable water VV -21.57 dB vs wet-water-only dry VV -14.63 dB; wet stable water VV -20.63 dB); S2 dry gives full-coverage optical context, wet S2 adds only sparse optical support. | No independent water reference/accuracy; 20 m mixed pixels and narrow channels; C-band does not detect water beneath dense vegetation; threshold unfitted; dry/wet RTC chain difference; wet optical cannot validate 78% of AOI. |
| **Seasonal water-occurrence characterization** | Same-grid two-season S1 observations allow an observed-window water-state classification (both / dry-only / wet-only / neither) and observation-support counts; 10 wet looks over 8 bins give within-season temporal sampling; 3 dry looks over 3 bins give dry-phase sampling. | Only one year (2018) and two windows (late Jan-Feb and Jul-Oct), not a full annual hydroperiod or multi-year permanence; no independent occurrence reference; threshold unfitted; missed dates between looks; wet optical absent in 77.78% and biased; cross-season RTC differences. |
| **Vegetated-wetland discrimination** | S2 dry 9-band optical (100% support) and S1 multi-temporal VV/VH provide indirect seasonal and backscatter information; 4,164 dry-only and 7,324 wet-only diagnostic px show seasonal water change. | Wet optical is 1 scene/1 bin, 57.97% cloudy, 77.03% SCL-rejected, spatially biased (NW 0%), with out-of-range stored indices; no vegetation-structure/canopy layer; C-band cannot reliably detect sub-canopy water; no independent wetland reference. Cannot separate marsh vs swamp vs floodplain vs ordinary vegetation reliably. |
| **Ecosystem-type classification (six classes)** | The combined stacks contain useful surface-water/seasonal-change evidence for some classes, and terrain/DEM context exists on the same grid. | No class is fully supported: defining evidence for origin, structure, network connectivity, vegetation type and hydroperiod is missing or only proxy; zero reference samples; wet feature frame does not exist; three classes are unsupported by the current EO evidence. |

**No inference beyond the evidence:** water observed in one window is not an ecosystem class;
"permanent" in the frozen permanence rule can only mean water in every valid observation
used, and a single year with two windows cannot establish multi-year permanence. All
engineering water counts above are diagnostics, not labels or validated area estimates.

---

## 4. Feature readiness from actual code and rasters

### 4.1 What the code actually builds

- `pilot/classification/features.py` defines the dry feature frame with 14 columns:
  `B02, B03, B04, B08, B11, B12, NDWI, MNDWI, NDVI, VV_dB, VH_dB, elevation_m, slope_deg,
  channel_proximity_m`. `STACK_MANIFEST` is hard-coded to the dry manifest and the loader
  rejects any manifest whose `cell_id` is not `PILOT-OBU-2018-DRY`.
- The dry feature stack exists (14 float32 bands, 251,275 finite pixels per band) and is
  built from the dry optical composite, dry S1 dB composite, dry observation support, dry
  engineering water class, dry 2018-01-05 quality layer and staged DEM. Support counts are
  read into `context` but deliberately excluded from predictor columns.
- The wet stack has **no feature frame**. `pilot/processing/openeo_wet_workflow.py` checks
  layout/digest compatibility only and records `build_feature_frame_executed=false` and
  `finite_ndwi_pixels_in_aoi=55,832`; it does not call `build_feature_frame`.
- `pilot/classification/legend.py` keeps the six-class legend unchanged; no class definition
  or code threshold was changed.

### 4.2 Feature availability, coverage and limitations

| Feature | Available now? | Source / actual evidence | Coverage & missingness | Limitations and safe use |
|---|---|---|---|---|
| Dry optical bands B02/B03/B04/B08/B11/B12 | Yes | Dry `S2_features_composite_20m.tif` (3 S2 acquisitions / 2 bins) | 251,275 / 251,275 finite per band | 20 m, 2018 dry window only; all positive reflectances; 3 looks/2 bins is modest temporal support; use with dry-window scope and mixed-pixel caveat. |
| Wet optical bands B02/B03/B04/B08/B11/B12 | Yes, sparse | Wet `S2_features_composite_20m.tif` (1 S2 scene, 2018-10-27) | 55,833 finite px (22.22%); 195,442 NaN; 0 px meet G7 optical floor | 57.97% cloud scene; 77.03% SCL rejected; strong NW/NE bias; negative reflectances on 51.96-77.87% of valid pixels for B02/B03/B04; use only masked and after defining valid-value handling. |
| Dry NDWI / MNDWI / NDVI | Yes | Computed ratios in dry optical composite | 251,275 finite each; 0 outside `[-1,1]` | Deterministic functions of the optical bands (redundant/correlated); dry ranges are narrow; thresholds not transferable to wet data; no leakage of labels but strong multicollinearity. |
| Wet NDWI / MNDWI / NDVI | Present but not analytically reliable as stored | Computed ratios in wet optical composite | 55,832 / 55,824 / 55,830 finite; **28,078 / 28,276 / 42,723 outside [-1,1]** | 50.29% / 50.65% / 76.52% out of range; extreme values to +/-1,559; caused by near-zero/negative denominators on offset-corrected dark reflectances. Not safe as-is for thresholds, statistics or model input; requires separately approved mask/recompute rule. |
| Dry VV_dB / VH_dB | Yes | Dry `S1_gamma0_composite_db.tif` (local sarsen/GLO-30) | 251,275 finite each; 3 looks / 3 bins, 100% radar-valid | 20 m; local chain differs from wet backend RTC/DEM; dry VH extreme tail (247 px < -45 dB) needs robust handling; water signal is diagnostic only. |
| Wet VV_dB / VH_dB | Yes | Wet `S1_gamma0_composite_db.tif` (backend gamma0-terrain/COPERNICUS_30/noise_removal) | 251,275 finite; 5-10 looks and 4-8 bins per pixel, all radar-valid | Same grid but different RTC/DEM chain from dry; wet VV range -24.47..21.41 dB, VH -34.19..3.99 dB; unfitted thresholds and mixed pixels; suitable for open-water observation/seasonal-change analysis only with validation caveats. |
| VV/VH relation (polarisation ratio or VV-VH) | Derivable from bands, not in frozen frame | Dry and wet VV/VH composites | 251,275 px each season | Explicitly excluded from the frozen feature columns (`polarisation_ratio_included=false`); no blocked development skill evidence. Do not add silently. |
| Seasonal radar differences (wet minus dry) | Derivable, not materialised | Dry and wet S1 composites | 251,275 px both seasons | Dry local sarsen/GLO-30 vs wet backend COPERNICUS_30 RTC/DEM; difference confounds seasonal change with processing-chain change; no approved feature or validation; descriptive only until harmonised/approved. |
| Valid-observation counts / support | Yes for both seasons | `observation_support_20m.tif` both stacks | Dry: optical 1-3 acq / 1-2 bins, radar 3/3 all; wet: optical 0-1 acq/bin, radar 5-10 acq / 4-8 bins | Gating/evaluation variables only, excluded as predictors by frozen methodology. Wet optical support is spatially biased and must be reported alongside any optical statistic. |
| Elevation_m / slope_deg | Yes | Staged Copernicus DEM on frozen grid; slope derived by numpy gradient at 20 m | 251,275 finite each; elevation 34.30-136.39 m, slope 0.00006-33.08 deg | Static terrain context only; dry-frame provenance; does not provide hydrography, floodplain adjacency or vegetation type; no DEM accuracy claim in this task. |
| channel_proximity_m | Present in dry frame only | Euclidean distance to dry engineering water-class pixels (`VV < -17 dB`) | 251,275 finite; min 0 m, median 205.9 m, p95 1,075.2 m, max 2,352.6 m | **Proxy/leakage risk:** derived from the diagnostic water class of the same S1 data; it is zero on every detected dry water pixel, may include lakes/wetlands, inherits S1 geolocation limits, and is not independent hydrography. Not safe as river-network evidence. |
| Independent hydrological network / floodplain context | **No** | `features.py` `MISSING_FEATURES` (`hydrological_network_context`) | 0 pixels / absent | Requires independently mapped hydrography (e.g. HydroRIVERS/national hydrography) with licence and date review; none exists in repo. |
| Seasonal water occurrence / floodplain expansion derived layer | **No** | Raw dry+wet S1 observations now exist, but no approved derived feature; `features.py` still lists both as missing | Raw S1: 251,275 px both seasons; derived layer: absent | Could be derived from existing S1 without new downloads, but needs frozen definitions, support flags, validation and separate approval; not present in current feature code. |
| Land-cover / canopy / vegetation structure | **No** | `MISSING_FEATURES` (`land_cover_canopy_structure`) | Absent | Needed for marsh vs swamp and origin/vegetation context; no independent layer in repo. |
| Engineered structure layer | **No** | `MISSING_FEATURES` (`engineered_structure_layer`) | Absent | Needed for reservoir/dam origin (class 3 vs 2); no dam/embankment inventory in repo. |
| Coherence / texture | **No** | Not in frozen baseline feature set | Absent | Out of frozen specification; not derived here. |
| Dynamic World / JRC Global Surface Water | Not features, not truth | Prior reference assessment and governance rules | n/a | Comparison layers only; both are Sentinel/Landsat-derived and explicitly **never independent ground truth** (R4/R1/R5); never use as training/reference labels or as a substitute for independent samples. |

### 4.3 Leakage and correlation findings (measured)

- **Deterministic feature redundancy:** dry index-band correlations are very strong:
  B02-B03 r = 0.971, NDWI-NDVI r = -0.968, B03-B04 r = 0.959, B02-B04 r = 0.952,
  B08-NDWI r = -0.881, B11-B12 r = 0.878, B08-NDVI r = 0.814, NDWI-VV_dB r = -0.798.
  The three indices are exact ratios of the optical bands, so a model using all 14 columns
  has built-in collinearity; feature selection/regularisation is required and importance
  must not be interpreted naively.
- **Target/feature circularity:** `channel_proximity_m` is computed from the dry S1
  engineering water class (same threshold as the diagnostic). It is zero at every detected
  dry water pixel and partly encodes the same VV information. Using it as a predictor while
  evaluating against water-derived labels would be leakage. It is only a proxy, not a
  hydrography layer.
- **Support-mask confounding:** wet optical complete-case availability is strongly associated
  with location (NW 0%) and water state (wet-only water 3.58% observed vs stable non-water
  23.49%). Any optical-only analysis would silently drop most seasonal water and the entire
  north-west of the AOI.
- **Processing-chain confounding:** dry and wet S1 come from different RTC engines/DEMs;
  seasonal differences and radar-change features can include processing differences.
- **Excluded predictors:** observation counts and valid-fraction masks are excluded from the
  frozen feature columns; this is correctly enforced for the existing dry frame and must be
  preserved in any future wet frame.

---

## 5. Six-class readiness assessment (legend unchanged)

Status definitions used here:

- **Identifiable:** current observations and available features can evidence the class
  definition at 20 m without new context data (subject to the independent reference minima).
- **Conditionally identifiable:** the observation stack carries part of the defining signal,
  and a specified independent context/reference layer could resolve the class at an
  appropriate unit, but it is not currently claimable.
- **Unsupported:** the current sensor/context evidence cannot resolve a defining property of
  the class at 20 m (regardless of threshold tuning); it needs new evidence types or must
  remain unclassified/withheld.

**No class is currently "identifiable" from the available evidence.**

| Class | Expected characteristics / defining evidence | Helpful dry and wet features (available) | 20 m resolution sufficiency | Main confusion | Extra evidence needed before any claim | Status |
|---|---|---|---|---|---|---|
| **1 River and stream ecosystems** | Inland flowing confined channel with upstream/downstream continuity; wet-season spread belongs to floodplain, not this class | Dry+wet multi-temporal S1 low-VV linear corridors; dry S2 full coverage; wet S1 10 looks; S1 seasonal differences; terrain context | **Limited/marginal:** channels >= ~40 m or multi-pixel wide can be detected; narrower channels (<20-40 m) mix with banks/vegetation, typical narrow streams are sub-pixel | With lake/pond margins, canals/ditches, floodplain channels and vegetated drainage lines; linear low-VV can be a wet field edge or road-side ditch | Independent hydrography (HydroRIVERS/OSM/national network) for connectivity; high-resolution imagery to resolve channel width/geometry; independent reference samples; freeze linearity/connectivity rule | **Conditionally identifiable** (only with independent network context and adequate channel width; not claimable now) |
| **2 Natural lakes and ponds** | Natural standing freshwater in closed basin, not engineered; origin must be evidenced independently | Stable water both seasons (14,479 diagnostic px), low VV/VH; dry S2 indices (in-range), terrain/DEM basin context; seasonal S1 persistence/contraction | Good for water bodies wider than a pixel; small ponds <20 m are sub-pixel/mixed; shoreline geometry coarse at 20 m | With reservoirs/impoundments (origin split), river pools, seasonally flooded depressions, aquaculture/artificial ponds | Independent basin geomorphology/origin evidence, dam/embankment absence record, high-resolution imagery, or published lake inventory; reference samples independent of S1/S2 | **Conditionally identifiable** (standing-water form observable; natural origin not observable) |
| **3 Reservoirs and artificial freshwater impoundments** | Freshwater stored behind an engineered structure (dam, embankment, weir) or constructed impoundment; structure is decisive | Standing-water signal (both-season low VV/VH; dry S2 water indices; seasonal level change may appear in S1) | Standing water extent visible if >20 m, but the defining dam/embankment/well/weir structure is commonly narrow or sub-pixel and absent from the feature stack | With natural lakes/ponds (class 2); cannot evidence artificial origin from spectral/radar response alone | Dam/embankment/impoundment records or high-resolution structure imagery; approved engineered-structure layer; independent reference; where origin unsupported keep class unresolved | **Unsupported** by current EO/stack evidence (requires external structure evidence) |
| **4 Freshwater marshes** | Non-forested herbaceous wetland, shallowly or periodically inundated, without tree canopy | Dry/wet S1 seasonal change (4,164 dry-only, 7,324 wet-only diagnostic px); dry S2 full coverage; wet S1 10 dates; sparse wet S2 where clear; terrain only | 20 m mixes water, herbaceous vegetation and wet soil; small marsh patches and narrow fringes unresolved; strong scale limitation | With seasonal floodplain (6), wet grassland/cropland, swamp (5) and shallow open-water margins; canopy vs herbaceous not separable | Low-cloud wet-season optical or VHR imagery with interpreted vegetation structure; field/photo records or approved wetland/land-cover layer; independent reference samples; wet optical index fix if optical features used | **Unsupported** by current evidence (wet optical too sparse/corrupt; structure/context absent) |
| **5 Freshwater swamps and vegetated wetlands** | Forested/woody wetland with persistent canopy over hydric soils, with or without surface water | S1 VV/VH multi-temporal canopy/backscatter and dry S2 vegetation indices; stable-water context and terrain | 20 m cannot resolve canopy structure or sub-canopy water; C-band is largely insensitive to flooding beneath dense vegetation (risk R9) | With marsh (4), floodplain forest (6), upland forest and vegetated river margins; sub-canopy inundation may be invisible | Field/forest-wetland mapping, LiDAR/very-high-resolution canopy data, hydric-soil records, independent vegetation-structure layer; reference samples with explicit uncertainty | **Unsupported** by current C-band/S2 evidence |
| **6 Seasonally inundated freshwater floodplains** | Low ground adjacent to a freshwater channel inundated during part of the year and exposed/vegetated in the rest; adjacency and seasonal expansion define it | Dry+wet S1 100% coverage shows seasonal change (7,324 diagnostic wet-only px, 4,164 dry-only); 10 wet looks; dry S2 full; terrain context; sparse wet S2 in SE/SW only | Broad floodplains >= several pixels detectable; narrow floodplain fringes and channel-adjacent mixed pixels are sub-pixel; 20 m moderate for broad extents, poor for narrow fringes | With marsh (4), irrigated/seasonally wet cropland, wet grassland, river channel itself; adjacency to channel and inundation timing need independent context; S1 change can be confounded by RTC/speckle | Independent hydrography and floodplain delineation/adjacency layer; low-cloud wet-season optical or VHR/field evidence of vegetation and inundation timing; threshold/observation approval; independent reference samples | **Conditionally identifiable** (seasonal change is observed in S1; class definition not yet evidenced) |

### 5.1 Explicit sensor separability judgements

- **Ecosystem origin (classes 2 vs 3):** C-band S1 and available S2 show standing-water form
  and seasonal level/area change, but **cannot evidence whether a basin is natural or
  engineered**. No dam/embankment/structure feature exists, and the 20 m pixel cannot resolve
  most dams/weirs. Origin must come from external records or high-resolution structure
  imagery; otherwise the type must stay unresolved.
- **Vegetation structure (classes 4 vs 5 vs 6):** Available optical data are dry-season
  dominated; the only wet S2 is cloudy, spatially biased and has corrupt stored indices;
  there is no land-cover/canopy layer. C-band S1 has some VV/VH canopy sensitivity but cannot
  reliably detect water beneath dense vegetation and cannot resolve herbaceous vs woody
  structure per 20 m pixel. Marsh/swamp/floodplain separation is therefore **not supported**.
- **River-network identity (class 1, and class 6 adjacency):** S1 shows linear low-backscatter
  features and temporal change, and dry S2 is complete, but **network connectivity is not
  observed by pixel spectra/backscatter**; `channel_proximity_m` is only a proxy derived from
  S1 water pixels and is not independent. An approved hydrography layer and higher-resolution
  channel geometry are required. Narrow channels are below or near the 20 m resolution.
- **Floodplain context (class 6 and marsh margins):** The wet S1 stack now provides
  observation of seasonal water expansion/retreat, which is necessary but not sufficient.
  Adjacency to a connected channel, bank/basin setting and hydroperiod need independent
  hydrography/floodplain context. The wet optical cloud gap makes optical corroboration
  unavailable over 77.78% of the AOI and especially over wet-only water (96.42% unobserved).
- **Permanence vs type:** Water-occurrence persistence and ecosystem class remain separate.
  A pixel can be observed wet in both seasons and still be a river, pond, marsh, swamp or
  flooded field. Conversely, undetected sub-canopy or intermittent water does not become
  "non-wetland" by persistence alone.

---

## 6. Reference-sample verification and OBU reference-collection plan

### 6.1 Verified reference-sample counts (measured, no samples generated)

| Verification item | Result |
|---|---|
| `docs/datasets/task25_reference_register_template.csv` | 1 line: 19-column header only; **0 data rows**; sha256 `bbf90f0e483c36cad7e566471d8fd6e07f84d431e0005fc97f3d12e74c799d1b` |
| Repository-wide labelled/reference assets scan | No `data/reference/` directory, no `reference_samples.csv`, no reference GeoJSON/GPKG/SHP/KML/Parquet; only the header-only template matched reference/register naming; no labelled sample exists |
| Task 25 readiness record `reference` block | `rows_total=0`, `decisions include=0 exclude=0 unrecognised=0`, all partitions 0, `minimums={}`, `classes_meeting_minimums=[]`, status `none`, `fit_permitted=false` |
| `reference_register.register_summary([])` | 0 rows across all classes; `ready_for_fit=false`; all six per-class counts 0 train / 0 validation / 0 included / 0 excluded |
| **Class 1 River/stream** | **0 train / 0 validation / 0 total** (minimum 30 train + 15 validation unmet) |
| **Class 2 Lake/pond** | **0 / 0 / 0** (unmet) |
| **Class 3 Reservoir/impoundment** | **0 / 0 / 0** (unmet) |
| **Class 4 Freshwater marsh** | **0 / 0 / 0** (unmet) |
| **Class 5 Freshwater swamp** | **0 / 0 / 0** (unmet) |
| **Class 6 Seasonal floodplain** | **0 / 0 / 0** (unmet) |

No reference labels were generated, inferred, downloaded or copied in Task 36.

### 6.2 Schema, independence and interpretation protocol (verified in code)

- Base schema `reference_samples_v1` (`pilot/classification/samples.py`) requires per sample:
  `sample_id`, `cell_id`, `row`, `col`, `x`, `y`, `ecosystem_class` (1-6, 0 only for
  insufficient evidence), `water_permanence` (1-4 or 255 not applicable), `evidence_source`,
  `evidence_reference`, `interpretation_date_utc`, `interpreter`, `confidence`, `notes`.
- Collection register `reference_register_v1` (`pilot/classification/reference_register.py`)
  has 19 columns and adds `evidence_date`, `uncertainty`,
  `inclusion_decision` (include/exclude), `inclusion_reason`, and `partition`.
- Allowed independent evidence sources: higher-resolution imagery interpretation, published
  reference layer, independent hydrography layer, field record, expert photo record.
  Model/classifier/prediction/engineering-water-class/workflow-output evidence is forbidden
  by regex validators.
- `ecosystem_class=0` (withheld) rows cannot be included; excluded rows must state a reason;
  `evidence_date` is the source capture/record date and must not postdate interpretation;
  interpreter must be a person/role, not a model; confidence is low/medium/high and
  uncertainty none/low/medium/high.
- Dynamic World and JRC Global Surface Water are **not independent ground truth** for this
  project: Dynamic World is Sentinel-2-derived and JRC is a separate Landsat-derived
  comparison layer; neither may supply training or validation labels (R1/R4/R5).
- Spatial separation is fixed: 20-pixel blocks, a contiguous held-out band sized to ~30%
  validation (seed `20180331`), with a one-block buffer between training and validation;
  random pixel splits and duplicate pixels are rejected. `ready_for_fit` requires at least
  two classes meeting the per-class minimums **and** a valid spatially separated partition.
- Current minimum targets for every claimed class: **>=30 training and >=15 validation
  samples**, plus buffer/excluded rows as needed; none are met.

### 6.3 OBU reference-collection plan (planning only, no labels created)

1. **Approve the design and claim set first.** Decide which classes are realistically
   claimable in OBU under the legend and evidence availability. Do not collect labels for a
   class that cannot be evidenced (for example class 3 without structure records or class 5
   without canopy/field evidence). Keep open-water reference (A/B) separate from six-class
   ecosystem reference (C/D), even if the same field campaign serves both.
2. **Build a spatially balanced probability proposal frame over the 437 x 575 AOI.** Use
   explicit strata that counter known bias: S1 observed-water state (stable / dry-only /
   wet-only / non-water), landscape position, and spatial blocks including the cloudy NW.
   Allocate enough candidate points to survive exclusions and to reach >=30 train + >=15
   validation per claimed class after spatial partitioning. Never draw proposals from
   model outputs or engineering-water predictions; S1 diagnostic strata may be used only for
   sampling efficiency, not as labels.
3. **Collect independent evidence, by evidence type.**
   - *Higher-resolution imagery interpretation:* sub-metre to sub-3 m archive/aerial imagery
     dated to the 2018 dry/wet windows where possible; record provider, capture date,
     licence terms and viewing-only restrictions. Do not transfer a different-year image to
     a 2018 wet-season permanence claim.
   - *Hydrological/geomorphological records:* NIHSA/agency river stage/discharge and
     inundation reports, independent hydrography (HydroRIVERS/OSM/national network), and
     basin/valley morphology for origin/network/floodplain adjacency. These provide context,
     not a pixel water label by themselves.
   - *Authoritative maps/layers:* official published wetland/lake inventories, Ramsar
     boundaries (legal designation only, not annual water truth), peer-reviewed regional
     wetland mapping (after licence and class-definition compatibility review), dam/
     embankment records for class 3.
   - *Field and expert photo records:* dated geotagged field observations and expert photos
     covering vegetation structure, hydric indicators, channel form and inundation state;
     ideally repeated across dry and wet windows. Record owner/consent/redistribution terms.
   - *Dynamic World/JRC/WorldCover:* use only for comparison/stratification context, never
     as independent labels or accuracy truth.
4. **Apply the metadata and interpretation protocol.**
   Record exact coordinates on the frozen lattice, evidence date, citation/record id,
   interpreter identity/role, interpretation date, confidence and uncertainty; use class 0
   with a reason when evidence is insufficient; do not guess; keep type and permanence in
   separate fields; interpret blind to the map/classifier being developed.
5. **Validate, partition and freeze the register.**
   Run `validate_register_rows` (schema + independence checks), then `partition_register`
   with 20 px blocks, seed `20180331`, contiguous ~30% validation band and one-block buffer;
   inspect per-class train/validation counts and spatial coverage. Reject the register if any
   claimed class lacks >=30 train or >=15 validation, if spatial separation fails, or if
   evidence independence cannot be demonstrated. Keep excluded rows/reasons for audit.
6. **Use the reference set to close feature/class gaps.**
   Evaluate feature adequacy/separability only on training blocks; reserve validation blocks
   for independent accuracy assessment after a separately approved classifier exists.
   If class 1/6 need hydrography adjacency, class 2/3 need origin evidence, or class 4/5 need
   vegetation structure, record those as unresolved evidence gaps rather than forcing labels.
   Add wet-season optical work only if the reference plan shows it is the limiting evidence
   and it is separately approved.

---

## 7. Four separate readiness decisions

The four decisions below are independent; none implies any other.

| Decision | Verdict | One-line reason |
|---|---|---|
| **A. Open-water detection** | **Conditionally ready** | S1 provides complete dry+wet 20 m coverage (3 + 10 looks) with clear low-backscatter contrast; missing independent accuracy reference and an approved/validated decision rule; 20 m mixed-pixel/vegetation limits; wet optical cannot be the primary basis. |
| **B. Seasonal water-occurrence characterization** | **Conditionally ready** | Same-grid two-season S1 supports observed-window water-state/recurrence characterization with adequate look/bin counts; limited to two 2018 windows (not multi-year or full-year hydroperiod), no independent occurrence reference, unfitted thresholds and RTC-chain differences. |
| **C. Six-class ecosystem classification** | **Not ready** | Zero reference samples; defining origin/structure/network/vegetation evidence missing; three classes unsupported; wet optical fails observation floor and has corrupted indices; no wet feature frame; Task 24 fit refusal and Task 25 reference minima remain unmet. |
| **D. Independent accuracy assessment** | **Not ready** | Zero independent reference samples/labels and no spatial validation partition; all six classes 0/30 train and 0/15 validation; no accuracy, area-error or uncertainty estimate is possible until the reference collection and independent protocol are executed. |

### 7.1 A - Open-water detection

- **Evidence for:** Both seasons have 100% radar-valid 20 m composites with full AOI support;
  wet per-date S1 both-polarisation validity is 99.50-99.84%. Open water has a low-VV
  signature (dry diagnostic water median -20.73 dB vs non-water -9.85 dB; wet water median
  -20.57 dB vs non-water -7.04 dB); 13 S1 looks span both seasons. Dry S2 is full-coverage
  optical context (not required for cloud-penetrating open-water detection).
- **Blockers:** no independent water-presence reference or accuracy estimate; the VV
  threshold is an unfitted diagnostic; 20 m pixels mix narrow channels/banks and
  vegetation; C-band loses water beneath dense vegetation; dry and wet S1 use different RTC
  chains; radar outliers exist (dry VH min -104.81 dB; dry VV >0 on 272 px); wet S2 is too
  sparse/corrupt to validate 78% of the AOI.
- **Minimum next actions:** freeze a documented open-water observation rule and quality mask
  (including mixed/edge/outlier flags); collect independent water/non-water reference
  (high-resolution/field) stratified across both seasons and the cloudy NW; report
  uncertainty and per-stratum confusion; label outputs as observed open-water only, never
  as ecosystem class or validated flood extent. No classifier fit is required for a
  deterministic observation product, but accuracy claims still need D.

### 7.2 B - Seasonal water-occurrence characterization

- **Evidence for:** dry S1 3 acquisitions/3 bins and wet S1 10 acquisitions/8 bins are both
  above the G7 floor (>=3 acquisitions, >=2 bins) on the same frozen grid; every wet pixel
  has 5-10 looks and 4-8 bins; cross-season diagnostic states are measurable (14,479 stable
  water, 4,164 dry-only, 7,324 wet-only, 225,308 neither); 12-day S1 cadence within each
  window.
- **Blockers:** only one year and two windows (dry observations only 31 Jan-24 Feb; wet
  6 Jul-22 Oct) cannot establish full-year hydroperiod or multi-year permanence; no
  independent water-occurrence reference; no agreed recurrence definitions/thresholds;
  dry vs wet RTC/DEM processing differs; wet optical cannot corroborate most water (wet-only
  water optically observed on only 3.58% of pixels); speckle, mixed pixels and sub-canopy
  water remain.
- **Minimum next actions:** freeze observed-window definitions (e.g. observed in all valid
  looks vs wet-only vs dry-only vs neither) with observation-count/confidence flags;
  explicitly forbid multi-year "permanent" language beyond observed dates; validate the
  occurrence states against independent dry- and wet-season reference; test sensitivity to
  threshold/cadence/RTC differences. Keep water occurrence separate from ecosystem class
  and from permanence implied by longer records.

### 7.3 C - Six-class ecosystem classification

- **Evidence for:** dry+wet observation support now exists for surface-water and seasonal
  change, terrain context is on the same grid, and classes 1, 2 and 6 have conditional partial
  signals.
- **Blockers:** zero independent reference samples; all six classes fail per-class minima;
  class 2 vs 3 origin and class 4 vs 5 vegetation structure are not resolvable with current
  features; class 3, 4 and 5 are **unsupported**; class 1 requires independent hydrography
  and has 20 m narrow-channel limits; class 6 requires adjacency/floodplain reference;
  wet optical is one cloudy scene with 0 G7-sufficient pixels and invalid stored indices;
  there is no wet feature frame and `features.py` is dry-pinned; dry and wet RTC chains are
  not identical; no approved observation-count/seasonal-change feature product exists;
  Task 24 decision remains `fit_permitted=false`.
- **Minimum next actions:** first execute the reference-collection plan and resolve which
  classes are claimable in OBU; obtain independent hydrography and, if funded/available,
  land-cover/canopy/engineered-structure evidence; define and approve a wet feature frame
  (validity masks, safe optical handling, support flags, explicit missingness instead of
  imputation) and any seasonal-change features; test feature adequacy/separability only on
  training blocks with spatial separation; submit a new adequacy decision and obtain separate
  approval before any classifier fitting. Do not produce a six-class map now.

### 7.4 D - Independent accuracy assessment

- **Evidence for:** the assessment design and validators already exist (`reference_samples_v1`,
  `reference_register_v1`, spatial block partition with buffer, per-class minimums, 0
  reference rows verified).
- **Blockers:** there is no reference dataset at all: 0 rows, 0 labels, no held-out validation
  block, no field/VHR/hydrography evidence acquired. All accuracy metrics would currently be
  undefined. Dynamic World/JRC are not independent truth; engineering-water and stack
  summaries are not accuracy. Wet-season optical reference is scarce in the humid south.
- **Minimum next actions:** approve and execute the OBU reference-collection plan with
  independent probability sampling; complete evidence sourcing (VHR interpretation, field/
  photo records, hydrography and authoritative maps with licences); validate and partition
  the register; predefine accuracy/area-error metrics and uncertainty before seeing model
  outputs; require >=2 claimed classes meeting minima for a pilot fit claim; use held-out
  spatial blocks only and never use this workflow's outputs or the engineering water class
  as labels. Accuracy assessment can only follow a separately approved classifier or
  deterministic product that it is meant to evaluate.

---

## 8. Shortest scientifically defensible route

1. **Reference collection first (highest leverage).** Approve and run the OBU spatially
   balanced reference plan using independent high-resolution imagery interpretation,
   hydrological/geomorphological context, authoritative maps with cleared licences and
   field verification where available. Preserve blind interpretation, type vs permanence
   separation, and spatial block separation. Do not collect labels from Sentinel-derived
   model outputs, Dynamic World, JRC or the engineering water class.
2. **Use existing S1 to freeze observed-window open-water / seasonal-occurrence products
   (no new downloads).** Agree deterministic water/occurrence definitions, confidence and
   mixed-pixel flags, and validate against the reference set. This is the shortest route to
   useful evidence for decisions A and B.
3. **Add independent context layers before ecosystem claims.** Hydrography/network for
   classes 1 and 6, basin/engineered-structure evidence for classes 2 and 3, and
   vegetation-structure/field evidence for classes 4 and 5. Treat unsupported classes as
   withheld unless those evidence gaps are closed.
4. **Acquire optical observations only if the reference/context work proves them
   necessary.** If a low-cloud wet-season optical scene is needed for vegetation/wetland or
   floodplain interpretation, acquire/approve it selectively as a targeted gap-fill and fix
   the wet index computation/masking rule first. Do not bulk-download an archive and do not
   reopen manual-download route comparison or cost/billing comparison.
5. **Assess feature adequacy and separability only on approved, properly masked features.**
   Resolve wet optical index validity, report missingness, control deterministic
   collinearity, remove leakage-prone proxies (`channel_proximity_m` is not independent
   hydrography), and document dry-vs-wet RTC differences. Do not fit a classifier during
   this step.
6. **Seek separate approval to fit only after the adequacy gate and reference minimums
   pass.** Then use spatially independent training/validation partitions and report
   independent accuracy/uncertainty for only the classes that meet the frozen gates.
7. **Do not scale up (other cells, national, multi-year) until OBU validity is demonstrated**
   for the agreed product scope.

---

## 9. Integrity, tests and explicit negative confirmations

Task 36 final checks (documentation-only changes):

- Starting HEAD `2f730418b1258b495464620b3f164422c2bbc39a`; at assessment time working tree
  clean and `origin/main` at the same commit.
- Dry baseline helper: **143 rows checked, 142 matched, 1 expected mismatch only
  (`data/aggregate_ledger.json`), 0 missing, 678,848,152 B**; all 12 checkable dry manifest
  outputs unchanged and the Task 24 classification files present.
- Wet stack: **38 / 38 manifest outputs match SHA-256, byte size and grid**, total
  38,182,108 B; wet manifest sha256 unchanged `ff285ff1...`; state.json sha256 unchanged
  `4aa032fe...`; aggregate validation sha256 unchanged `c9fe98aa...`.
- Targeted tests: `python -m unittest tests.test_classification tests.test_readiness
  tests.test_reference_register` -> **102 tests, OK (skipped=4)**.
- Secret scan of tracked files after staging the Task 36 docs: **222 tracked files scanned;
  0 matches to `.env` secret values; only pre-existing benign pattern hits** (the S3
  security-token header name in 7 pre-existing docs and dummy fixture strings in
  `tests/test_acquisition_auth.py` and `tests/test_pilot_cell.py`); `git ls-files` contains no
  `.env` or `data/` path and `.gitignore` covers both; the staged diff is limited to the three
  Task 36 documentation files. No credential values, tokens, signed URLs or `.env` content
  staged.
- No remote job submitted, no satellite data downloaded, no remote processing, no classifier
  fitted or executed, no prediction generated, no reference sample/label generated, no
  raster or manifest modified, no six-class map generated, and no national-scale processing.
- No workflow `--run` command was invoked. No route comparison or cost/billing comparison was
  performed.

**Known limitations carried forward:** one pilot cell and one year; two seasonal windows only;
wet S2 is a single 57.97%-cloud scene with serious spatial and index-validity limits; dry/wet
S1 RTC chains differ; zero independent reference samples; classes 3, 4 and 5 unsupported by
current EO evidence; completeness of the wet observation stack does not imply readiness for
ecosystem classification or accuracy claims.

---

## 10. Recommendation / next task

**Recommended next task:** authorize and execute **Task 37 - OBU independent reference-sample
collection (assessment/proposal stage first, no classifier fit)**: freeze the probability
sampling frame, target classes/strata, minimum counts and evidence-source matrix; collect
independent VHR/field/hydrography/authoritative-map evidence under the negotiated metadata
protocol; validate the register with `validate_register_rows`; partition with the frozen
30% validation contiguous-block / one-block-buffer design; and report per-class counts. In
parallel (same task or immediately after), derive and freeze observed-window S1 open-water
and seasonal-occurrence definitions for decisions A/B using only existing data, with explicit
support/confidence flags and no new downloads. Only after the reference minimums and
adequacy gate are met should a separately approved feature/classification task be proposed.
