# Unified Optical–SAR Methodology Proposal

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)

**Review:** Task 11, 2026-12-11 · **Implementation settings proposed; execution not authorised.**

**Researcher decision:** “Proceed with the unified optical–SAR framework. Do not use separate
seasonal classification systems.” The [approval register](researcher_approval_register.md#2-task-10-approvals-and-pilot-scope)
records the direction. This proposal replaces the seasonal dominance recommendation in the
[Task 10 note](sentinel1_methodology_decision_note.md). V3 remains open for the detailed method:
features, model, grid, thresholds and release criteria. The
[approved pilot manifest](../datasets/pilot_workload_manifest_proposal.md) is the scope for route
comparison; the national specification below does not amend it.

**Evidence key:** **[V] Verified evidence** · **[I] Scientific interpretation** ·
**[R] Recommended approach** · **[U] Unresolved limitation** · **[A] Researcher approval required**.

## 1. Scientific target and class definitions

**[V]** The approved extent is all Nigeria, 2018–2025 inclusive. The pilot cells span Obubra's
humid Cross River reach, Lokoja's Niger–Benue confluence and Nguru's drier wetland setting
([AOI review](aoi_scientific_representativeness_review.md)); they test contrasting conditions and
do not form a national sampling frame. Garba et al. demonstrate regional feasibility of combining
Sentinel radar and optical indices for wetland mapping. Their single-region, single-year accuracy
does not transfer to this study.

**[R]** Publish comparable dry- and wet-window **surface-state** maps for each of the eight years.
Use one class dictionary, measurement support (target pixel footprint), decision rule and fitted
classifier for all windows, ecological zones and basins, including the three pilot locations.
The approved pilot still compares routes; it does not fit or validate the national classifier.
The first tier is the dominant, observable surface state for the window, using this provisional
crosswalk:

| Output | Meaning at the target support | Main limitation |
|---|---|---|
| Open surface water | Visible liquid water dominates the footprint; river, lake and reservoir water use the same spectral/backscatter class | Narrow channels, turbid water, wind roughening and shoreline mixtures complicate measurement |
| Detectable vegetated inundation | Vegetation is present and inundation is supported at the reference scale by observations compatible with the window | C-band often misses water below dense canopy; saturated soil, crops and built structures can mimic inundation |
| Observed, no detected inundation | Adequate observations support a surface without detected open water or vegetated inundation in this window | Includes dry phases of wetlands; does not establish absence of a freshwater ecosystem |
| Indeterminate / no observation | Ambiguous or below validated support; preserve reason flags for lack of valid data, conflicting evidence and low confidence | Exclude from water/non-water decisions; account for its area and reference coverage separately |

**[I/R]** The time series can describe open-water occurrence and persistence **conditional on
observed support**, with numerator and denominator, and comparable state transitions on shared
valid support. Persistence alone cannot distinguish a river, reservoir, marsh, saturated wetland
or forested swamp, or establish salinity, ecological condition or species composition. For a
second-tier ecosystem-type layer, use the same proposed evidence requirements in every zone:

| Candidate ecosystem setting | Evidence required in addition to the mapped surface states |
|---|---|
| Riverine channel | Confined channel form and connected upstream/downstream network; wet-season expansion into the floodplain does not make the expanded surface a permanent channel |
| Lacustrine or impounded water | Basin or impoundment geometry plus independent location/structure evidence; separate natural lake from reservoir only where origin is supported |
| Floodplain or palustrine wetland | Floodplain connectivity or depressional setting, evidence of wetland vegetation or hydric conditions, and compatible hydroperiod evidence. Flooded crops, brief event water and forest canopy need independent context before an ecosystem label is assigned. A dry window does not erase a verified wetland type. |
| Type unresolved / tidal transition | Evidence insufficient or contradictory; follow a fixed inland/coastal rule and retain a flagged transition when tidal influence or brackish conditions are unclear |

Static hydrography can inform the crosswalk but cannot establish observed change. Aggregate
pressure covariates at their credible basin or native support and report associations; leave
them out of the primary classifier so they can be evaluated as potential pressures.

**[U/A]** Freeze the class dictionary, dominance/mixture rule, minimum mappable unit, inland/tidal
boundary treatment and eligible ecosystem crosswalk under V3, together with the V4 reference
definitions. If flooded vegetation or a subtype lacks adequate support, restrict the claim to
observable states and report the gap rather than assigning it from persistence.

## 2. Sentinel-1: consistent C-band evidence

**[V]** ESA specifies Sentinel-1 IW high-resolution Level-1 GRD at approximately **20 × 22 m**
effective resolution with **10 × 10 m** sampling; GRD has detected intensity and no phase.
[Task 8 verification §§3–5](acquisition_readiness_verification.md) found 17,657 GRD catalogue
products in the national screening rectangle across 2018–2025. Sixteen point probes had at least
one acquisition in every month except BIR in June and July 2025 (84-day gap there). National
catalogue rows include S1A/B through 2021, S1A alone in 2022–2024 and S1A/C in 2025; the probe
points do not necessarily see the national platform mix. Catalogue counts are neither a
dual-polarisation usable-coverage map nor a guarantee of uniform revisit or look direction.

**[R] Product and features.** Use archived IW GRD high-resolution, dual **VV/VH** only. Keep VV
and VH as physically calibrated power, with output features in dB. Smooth open water often has
low VV; VH responds to depolarising vegetation and has low signal-to-noise over dark water.
Wind, rough water, bare moist soil, slopes and urban double bounce can mimic or obscure water
signals. Add paired `VV_dB − VH_dB` (log ratio of linear powers) only from the same valid looks
above a documented noise floor. Retain it only if blocked evaluation improves separability.
Test temporal spread as a variability diagnostic with enough contributing bins. Omit coherence
(would require SLC), texture and extra polarimetric proxies from the core feature set until they
show added value without eroding small features or increasing coverage bias.

**[R] Preprocessing and geometry.** Adopt one versioned chain, in this order: pin source product,
processor and orbit files (precise when available under a documented rule); apply valid-data,
thermal-noise and border-noise treatment appropriate to the product, once; calibrate linear
power; terrain-geocode and perform radiometric terrain correction to **gamma nought** using a
single documented DEM, geoid and algorithm; retain local incidence angle and mask layover, radar
shadow, swath-edge contamination and invalid/noise-dominated features. Align and combine linear
power before conversion to dB. Do not apply a second correction to a backend product that already
has it. Use temporal robust aggregation for speckle as the first choice; test any necessary
spatial filter on narrow channels and boundaries with fixed parameters and margins.

**[R]** Keep ascending and descending summaries in separate feature columns of the **same**
classifier. Within each direction, prefer a fixed per-location relative-orbit stream with
comparable geometry and support across the window series; choose it by a predeclared,
availability-only rule and freeze the stream map. Audit angle ranges and biases across swaths,
streams and platforms on stable targets. Pool additional same-direction tracks only if a fixed,
tested geometry harmonisation removes material differences. An unsupported look is missing.
Retain time, direction, incidence-angle support, relative and absolute orbit, platform and
datatake/slice IDs. Mosaic adjacent or overlapping slices of the same datatake before counting
one acquisition; do not pool distinct passes as duplicate slices.

**[I/U/A]** Calibration and angle control reduce measurement shifts but cannot recover flooded
forest or fill gaps. Per-pixel dual-pol, angle and orbit continuity and local/openEO equivalence
are unmeasured. Approve the DEM, stream/geometry rule, masks, optional features and admissible
residuals under V3; check comparable look availability before committing to the national series.

## 3. Sentinel-2: optical evidence where valid

**[V]** ESA Level-2A is atmospherically corrected surface reflectance. Collection-1 includes
archival reprocessing and operational baselines. The Task 8 rectangle evidence spans N0500,
N0510 and N0511, with a small N0400 count in 2022; S2C contributes late in the series. Every
probed site-month had an L2A listing. At OBU the 2018 and 2025 wet **scene-level** metadata
contained zero scenes at or below 40% cloud (medians 93.6% and 98.1%). That does not establish
zero valid pixels inside the AOI. LOK 2018 wet had zero at that threshold; NGU 2025 wet had 11
([verification §§4–7](acquisition_readiness_verification.md)).

**[R] Reflectance and inputs.** Use a pinned consistent L2A Collection-1 selection on both
routes, including reprocessed early acquisitions where available. Use B02 (blue), B03 (green),
B04 (red), B08 (NIR) native 10 m, and B11/B12 (SWIR) native 20 m. Decode official DN scale and
band-specific offsets for each product (from PB 04.00, `SR = (DN + BOA_ADD_OFFSET) /
QUANTIFICATION_VALUE` where applicable; DN 0 is fill). Check the backend's delivered units
before applying an offset, and retain valid dark or negative reflectance separately from fill.
Compare reflectance and indices of stable targets across baselines/platform overlaps; do not
normalise per image or treat offsets as complete removal of baseline-related mask and geometry
changes. Compute on co-registered, jointly valid pixels per acquisition:

| Feature | Definition | What it adds |
|---|---|---|
| NDWI | `(B03 − B08) / (B03 + B08)` | Open-water contrast; confusable with built or shadowed surfaces |
| MNDWI | `(B03 − B11) / (B03 + B11)` | SWIR absorption contrast helpful for water separation |
| NDVI | `(B08 − B04) / (B08 + B04)` | Vegetation evidence for mixed or inundated vegetation states |

**[R] Mask before resampling and indexing.** Use SCL and provider validity, band footprint and
defective/saturated-pixel masks. Reject no-data, saturated/defective, cloud shadow, unclassified,
medium/high cloud, cirrus and snow/ice (SCL 0, 1, 3, 7–11 as a conservative starting rule).
Evaluate separate treatment of topographic shadows/dark pixels (SCL 2 changes interpretation
across baselines), haze and cloud margins with a fixed metric buffer if needed. Do not use SCL's
water label as truth or discard water solely because it is dark. Test omission/commission over
turbid water, haze and cloud edges. Keep indices missing when inputs are invalid or their
denominator is unstable. Tile-wide cloud percentage is a planning indicator; use actual
pixel-level validity to retain clear patches. Measure counts of distinct eligible and valid
observations after mosaicking, per pixel and feature group.

**[U/A]** Per-pixel AOI validity, residual baseline discontinuities and cross-route masks are
unverified. Freeze the masking recipe, seasonal support and denominator guard using design and
calibration evidence before evaluating held-out data. Do not substitute L1C or a neighbouring
season for missing L2A without a separately reviewed method change.

## 4. Shared grid, temporal support and inventory

| Choice | **[R] Proposed specification** | **[I/U] Consequence or test** |
|---|---|---|
| National target grid | **20 m, EPSG:6933** (WGS 84 / NSIDC EASE-Grid 2.0 Global); north-up square pixels snapped to a fixed `(0 m, 0 m)` edge lattice with integer metre offsets in multiples of 20. Pin CRS/WKT, affine transform, extent and national mask vintage. | Nigeria crosses native MGRS/UTM zones 31–33. A common equal-area grid provides consistent areas (full pixel 400 m²); treat national edge fractions explicitly. Scale/shape distortion and 20 m sampling still limit narrow features. Approved pilot AOI polygons keep EPSG:32632 construction; any pilot analysis-grid setting belongs to its separate freeze. |
| Continuous values and masks | Mask native observations first. Use valid-area weighted aggregation for finer optical bands and SAR linear power; for comparable-scale continuous reprojection use a fixed mask-aware bilinear rule. Carry a separate valid-footprint fraction and require a predeclared minimum support. Use nearest neighbour for categorical masks, classes and source IDs, never interpolate those codes. Reproject once to the target grid wherever possible; count observations after alignment. | Test co-registration on stable shorelines and landmarks and check seam and partial-pixel effects. Pin the resampling kernels, categorical/continuous split, support threshold and equivalent parameters per route. A 20 m grid does not improve the effective SAR or SWIR resolution. |
| Season and within-season balance | Use UTC half-open windows `[Jan 1, Apr 1)` and `[Jul 1, Nov 1)` every year. Within each month group valid observations on days 1–15 and 16–month end (six dry or eight wet half-month bins); calculate an in-bin median, then the median of supported bins with equal weight. Compute optical index features per acquisition first, then summarise. Keep bin counts, dates, largest gap and early/late-window support. | Dampens platform/cadence effects, using the same number of bins in leap years. This measures typical conditions under observed support, can miss short flood peaks, and does not describe April–June or November–December. Check sensitivity to unequal bin support, timing and cloud-induced selection before claiming a trend. |
| Overlap and provenance | Use one S2 inventory entry per **(UTC sensing date, relative orbit)**. Keep all tile assets and baseline/platform/time IDs; pin the product revision per datatake/tile and use a reproducible overlap order. Use one valid contributing tile's complete band set per pixel/acquisition, preserving source. LOK uses **T32NKP + T31NHJ** with approved AOI mosaic and west-side reporting. | Multiple rows do not multiply observations; same day/different orbit is distinct. Inspect collision candidates via acquisition IDs and flag genuine independent same-key acquisitions before any rule changes. Keep both routes on the approved parity key; no replacement for unobserved pixels. |

**[U/A]** Approve the national reference mask, grid, resampling/registration tolerances,
coverage threshold, compositing and inventory/revision rules under V3. The local boundary's
containment approval does not establish coastline detail or authoritative state attribution.

## 5. One feature schema and one classification model

**[R]** Each pixel-window has the same columns, with the same units and construction order:

| Group | Fixed candidate features | Missingness and interpretation |
|---|---|---|
| Optical | Window medians of B02/B03/B04/B08/B11/B12 and NDWI/MNDWI/NDVI | Missing where there is no reliable optical summary. Same feature slots in clear and cloudy windows. |
| Radar | Per-look median VV and VH (dB); paired contrast if justified in testing | Unsupported direction or polarisation group is missing. Terrain, incidence angle and gap metadata accompany the features. |
| Observation support | Distinct eligible and valid acquisitions, valid-bin counts/fractions, temporal spread/gaps, optical/each-SAR-look availability and mask reasons | Mandatory quality layers and decision support. Candidate model inputs limited to group availability flags and valid-bin fraction after testing for bias; actual count zero is meaningful here only. |

Encode missing measurements as **null/NaN plus explicit validity**, never `0`, zero dB, zero
reflectance or a dry/non-water code. For national development, start by testing a minimum of
three distinct valid acquisitions across at least two bins per core sensor/look group. A group
below the eventual approved support remains missing; optional features may have higher support
requirements. This candidate is distinct from the pilot G7 report-only `<3` flag. Score with the
same model wherever there is at least one supported feature group and the class prediction is
within a tested availability regime. If optical is missing, use the radar measurements through
the model's learned missing branches; no calendar-based switch. If only optical is supported,
apply the same regime-evidence test. If neither is supported, the regime is untested, or the
signals do not support a class, emit an indeterminate/no-observation code and reason. Learn
probability calibration and an abstention rule from separate calibration blocks; report
coverage and confidence by regime. In particular, a radar observation over dense canopy is
not sufficient to infer absence of inundation where that class/context lacks separability
evidence. Do not reconstruct optical from radar or past/future years.

| Architecture considered | **[I] Trade-off** | **[R] Disposition** |
|---|---|---|
| One gradient-boosted tree model with native missing branches | Learns nonlinear cross-sensor relationships and handles absent values; missingness can still proxy geography or land cover | **Preferred.** Fit one multiclass model (e.g. XGBoost), with fixed columns, shared training and one decision/calibration procedure. |
| Random forest with fixed, training-only imputation and explicit masks | Strong comparison with local literature precedent; imputation can create plausible but unobserved values and hide availability drift | Development benchmark, with a fixed missingness-aware recipe; keep resulting imputation out of delivered observations. |
| Availability-aware late fusion or masked neural temporal model | Sensor encoders plus a shared output can use acquisition sequences, but calibration with missing channels and limited labels is harder; higher reproducibility burden | Reconsider only if matched development evidence shows a material improvement with manageable support and cost. |

**[R]** Train jointly using dated labels across both windows, ecological/hydrological settings,
years and real sensor-availability regimes. Use blocked development splits, including held-out
regions, years, platform transitions and OBU-like optical gaps. Compare joint vs single-sensor
information in development ablations and test with/without support features for availability
shortcuts. Real cloud/missing scenes are not random; simulated optical dropout can stress-test
robustness, but cannot substitute for observed training and evaluation. Keep year, date-window
label, AOI and site ID out of core predictors. Tree features use physical reflectance, dB and
dimensionless indices with no per-year, per-region or per-season scaling. If another approved
model needs scaling, fit one transform on training data and freeze it across the entire series.
Freeze one model version, decision thresholds, training/reference partitions, random seeds,
software, product/auxiliary versions and parameter records across all 16 windows.

**[I/U/A]** An ensemble that accepts NaN is not evidence of transferability. Report held-out
error, confidence and no-map area by class, region, basin, year, window and sensor support.
Quantify change only on comparable observations and report coverage differences and sensitivity
to platform/cadence and masks separately. Keep the approved JRC v1.5 open-water comparison
through 2024 separate. Approve the model, calibration, support and abstention criteria under V3
after relevant evidence and lock them before V4 independent assessment. Neither Sentinel sensor
nor a derivative such as Dynamic World provides independent labels for that assessment. Pilot
G7 route parity measures reproducibility, not map accuracy.

## 6. Sources

All sources and project evidence below were consulted on **2026-12-11** (provider documentation,
public article text or bibliographic records; no imagery acquired).

- ESA: [Sentinel-1 products and IW resolution](https://sentiwiki.copernicus.eu/web/s1-products),
  [Sentinel-2 L2A, offsets and baselines](https://sentiwiki.copernicus.eu/web/s2-products);
  [EPSG:6933 definition](https://epsg.io/6933).
- Small (2011), [Flattening Gamma: Radiometric Terrain Correction for SAR Imagery](https://doi.org/10.1109/TGRS.2011.2120616);
  Tsyganskaya et al. (2018), [Detection of Temporary Flooded Vegetation Using Sentinel-1 Time Series Data](https://www.mdpi.com/2072-4292/10/8/1286).
- McFeeters (1996), [NDWI for open water](https://doi.org/10.1080/01431169608948714);
  Xu (2006), [modified NDWI](https://doi.org/10.1080/01431160600589179).
- Garba et al. (2023), [Wetland mapping at 10 m resolution reveals fragmentation in southern Nigeria](https://doi.org/10.1007/s11273-023-09919-2);
  Chen and Guestrin (2016), [XGBoost: A Scalable Tree Boosting System](https://doi.org/10.1145/2939672.2939785);
  Roberts et al. (2017), [Cross-validation strategies for structured data](https://doi.org/10.1111/ecog.02881).
- Project: [Task 8 coverage verification](acquisition_readiness_verification.md),
  [independent validation proposal](independent_validation_design_proposal.md) and
  [reference and licensing review](reference_dataset_and_licensing_review.md).
