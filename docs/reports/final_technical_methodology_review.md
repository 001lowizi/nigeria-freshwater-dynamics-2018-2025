# Final Technical Methodology Review — Task 12

**Date:** 2026-12-12. **Status:** Candidate V3 implementation for approval; no execution.
The [approved design](researcher_approval_register.md#2-task-10-approvals-and-pilot-scope)
retains one unified Sentinel-1/Sentinel-2 classifier, the exact AOIs and workload, both LOK
tiles, clip-only staging and existing caps and QC. The settings below are proposed for the
implementation freeze. They do not change the AOIs or authorise national work.

## 1. Sentinel-1 feasibility

**Verified catalogue evidence.** On 2026-12-12, anonymous CDSE STAC `sentinel-1-grd` search
covered 2018-01-01 through 2025-12-31 in each approved AOI bounding box. Results were paginated,
then restricted to IW GRDH items intersecting the published AOI polygons by positive area.
The catalogue listed VV and VH on every retained item. Grouping by platform, absolute orbit
and datatake ID and uniting slice footprints gave the counts below. No imagery or per-pixel
quality data were read. There were no distinct datatakes colliding on the same date/relative
orbit within a site in this check.

| AOI | IW GRDH items / distinct datatakes | Relative orbit and pass, all years | Full-AOI catalogue dates on proposed fixed look: 2018 dry / wet; 2025 dry / wet |
|---|---:|---|---|
| OBU | 479 / 470 | Ascending 30: 234; descending 124: 236, each with only partial AOI footprint | S1A ascending 30: **7 / 10; 7 / 9** |
| LOK | 240 / 235 | Ascending 30: 234; descending 22: one datatake (2018 wet) | S1A ascending 30: **7 / 10; 7 / 8** |
| NGU | 246 / 240 | Ascending 59: 240; no descending datatake listed | S1A ascending 59: **7 / 10; 6 / 10** |

Each AOI had at least one full-footprint dual-pol datatake in all **96 months**. The fixed S1A
ascending look at each has **6–11** full-footprint dates across **5–8** half-month bins per
seasonal window over the 16 windows. The largest gap between listed dates (any look) was 12
days at OBU and 24 days at LOK and NGU. The [Task 8 national probes](acquisition_readiness_verification.md#5-point-level-continuity-16-probe-sites)
show broad continuity but also a local BIR gap in June/July 2025. These results establish
catalogue continuity, not valid VV/VH coverage at every pixel or national availability of the
chosen tracks. Some individual ascending acquisitions are partial even when the seasonal
footprint covers the AOI.

**Recommended acquisition strategy.** Inventory the approved IW GRD intersects on both passes;
pin the available dual-VV/VH IW GRDH products. Retain other listed pilot looks/platforms in the
inventory and for coverage and comparability diagnostics under the same clip and cap rules.
Use **S1A ascending 30 for OBU/LOK and S1A ascending 59 for NGU** as the sole core radar view
for the pilot classifier. All three support the same VV/VH columns. Both-pass inventory means
checking both directions; it does not require a descending feature where no repeatable view
exists. Do not fill a missing ascending view with a descending or different-orbit value.

**Platform and processing choices.** ESA dates the S1B anomaly to 23 December 2021 (mission
end announced August 2022); S1C launched in December 2024 and S1D in November 2025. The AOI
listings are dominated by A: B contributed one OBU and two LOK datatakes, C three at NGU, and
D none in the study interval. A-only core features control a cadence and calibration confound;
the other platforms remain useful for same-look stable-target comparisons. For any later
production frame, choose a fixed look from geometric support over the whole series before
mapping; make a new platform eligible only after same-look calibration, georegistration and
support checks. No year-by-year track switching or implied national A-only coverage.

For the pilot, propose accurate orbit files, provider border/thermal-noise handling, linear
radiometric calibration, terrain geocoding and radiometric terrain correction to **gamma
nought** using the same versioned DEM (candidate Copernicus GLO-30 `2024_1`), vertical reference,
algorithm and processing halo on both routes. Apply corrections once. Mask swath edges,
invalid power, noise-dominated samples, layover and radar shadow. Retain local incidence angle
and look as QC fields; no pooled ascending/descending mean or scene-by-scene normalisation.
Use the temporal median in §2 for robustness to speckle; no extra spatial smoothing in the
baseline. ESA IW GRDH sampling is about 10 m; effective resolution is about **20 × 22 m**.
The generic openEO process proposal exposes a terrain coefficient, DEM and quality options.
The CDSE example uses `sigma0-ellipsoid`; it does not establish that the proposed coefficient,
DEM and validity layers can be matched on this backend. Verify the actual path during the
[route freeze](controlled_pilot_executability_assessment.md#2-blocking-issues).

## 2. Grid, compositing and provenance — proposed freeze

| Item | Specification for both routes |
|---|---|
| Grid and extent | **EPSG:6933** (WGS 84 / NSIDC EASE-Grid 2.0 Global), **20 m**, north-up. Pixel edges are multiples of 20 m on the lattice anchored at `(0, 0)`; centres are offset 10 m on both axes. Snap bounds outward, use the same affine transform, and retain every cell with positive AOI intersection area. Preserve the exact approved AOI; halo pixels supply computation support only. Record edge fractions for area estimation. Equal-area coordinates give common area weights across the UTM zones, without increasing native resolving power. |
| Warp and masks | Apply native validity masks before any interpolation. Use footprint-overlap weighted averages of valid source support for continuous reflectance and linear SAR power, including 20 m bands where grids differ. Report valid area fraction and require **≥0.80** of the target footprint for the joint band group; never let fill enter the average. Use nearest neighbour for categorical quality/source codes if a warp is required; retain masks for validity fractions separately. Align once to the declared lattice and verify registration/seams on common stable edges. |
| Optical preparation | Use L2A Collection-1 surface reflectance, pin versions per observation, decode the product-specific scale/BOA offset once and mask raw DN fill. Reject invalid/saturated pixels and SCL 0, 1, 3, 7–11. Retain SCL 2 eligible, flagged as dark/shadow-prone; no extra cloud dilation in the baseline. Audit mask and baseline differences, including cloud edges; scene cloud percentage is descriptive. |
| Windows and reduction | UTC half-open Jan 1–Apr 1 and Jul 1–Nov 1, the same every year. After masking, warping and mosaicking, reduce each feature by the median within days 1–15 and 16–end of each month, then the median across supported bins with equal bin weights. Empty bins stay empty. Convert valid positive SAR power to dB for each acquisition after spatial resampling. Count distinct acquisitions, supported bins, earliest/latest and longest gap by pixel and feature group. This describes typical observed conditions, not peak floods. |
| Identity and source | G7 compares distinct **(UTC sensing date, relative orbit)** sets per sensor and cell. For SAR, join slices of a physical datatake before counting it once; retain platform, pass, absolute orbit, processor, datatake/slice ID and source footprint. Audit a true same-key collision rather than conflating independent acquisitions. For S2, pin the same revision per datatake/tile, keep all contributing tile IDs under one date–orbit key and log revision conflicts. LOK requests `T32NKP` + `T31NHJ`; use a complete valid band group from the primary tile first, then the fallback, retaining the source tile and west-strip support. Two tiles cannot create two observations at the same key. |
| Change and missingness | The same schema and thresholds apply to all eight years. Compute change only on matching year-season support and report the excluded area and sensor regime of each window. Compare like radar looks; treat a regime switch as unresolved for scientific change unless independently qualified. No spatial/temporal fill, carry-forward, off-window borrowing or encoding no-observation as stable/dry. |

## 3. Unified classifier and missing observations

**Proposed fit:** one multiclass gradient-boosted tree model with native missing branches
(XGBoost candidate), one calibration fit on separate development blocks and a frozen model and
threshold across seasons, years and AOIs. Use physical units without per-window scaling. The
fixed feature columns are:

- **Optical:** B02, B03, B04, B08, B11, B12 reflectance; NDWI (green, NIR), MNDWI (green,
  SWIR1), NDVI (NIR, red). Compute each normalised difference `(a − b)/(a + b)` per valid
  acquisition, with nonnegative operands and denominator > `1e-6`; preserve valid dark or
  negative reflectance in the spectral columns. An unusable index is null.
- **Radar:** paired VV and VH dB on the fixed core view. Candidate derivative: per-acquisition
  `VV_dB − VH_dB` on the same valid support (log polarisation ratio); keep only if it adds
  blocked development skill beyond VV/VH. No coherence or texture in the baseline.
- **Support:** store eligible and valid acquisition counts, bin counts/fractions, time span,
  incidence-angle support, mask reason and sensor-availability pattern. Use them for gating and
  evaluation; exclude them, platform, orbit, AOI, date and season from baseline predictors.
  The missing pattern itself can still encode geography or cloud regime, so test it.

The candidate quality rule is **≥3 distinct valid acquisitions in ≥2 half-month bins** for
the core optical or paired radar group, applied per pixel-window before scoring. Optional
indices/contrast must meet that support on their own. Below support, encode that feature group
as explicit null/NaN in the dense model inputs; preserve genuine zero dB or zero reflectance.
This prediction rule is separate from the existing report-only G7 `<3` flag. Where both groups
qualify, use joint features. Where only radar qualifies, use the same frozen model with optical
columns null and apply the release rule below. Propose one confidence floor of **0.80** for both
prediction regimes. Assign **indeterminate/no observation** for untested regimes, inadequate
SAR support, ambiguity or below-floor confidence. Record reasons and a fixed class dictionary:
**open surface water, detectable vegetated inundation, observed no detected inundation**, and
**indeterminate** as a quality state. Ecosystem type remains a separate, evidence-dependent
interpretation; persistence alone cannot determine it.

**Radar-only minimum acceptance — proposed, untested.** Require the valid dual-pol sample
floor above, fixed look and geometry within the calibration support envelope, and calibrated
class probability **≥0.80** (candidate threshold, locked before validation). Only release a
class in a declared geometry/ecological domain if genuinely optical-insufficient held-out
reference meets the [V4 design](independent_validation_final_specification.md): both user's and
producer's accuracy have **95% lower limits ≥0.80** with the planned class precision. Assess
producer's accuracy against reference-confirmed members of the physically radar-supported
domain, counting abstentions as omissions; also report coverage over the entire
optical-insufficient domain. Test class separation under local shadow, vegetation and incidence
conditions. In particular, low return under dense canopy cannot justify “no inundation” in an
unqualified domain. With no adequate independent sample or without demonstrated separation from
availability/geometry alone, withhold that class/domain. The smallest adjustment if the model
fails is to narrow eligibility or raise abstention under V3 review, retaining one classifier.

## 4. How the bounded pilot tests the recipe

**Proposed within the existing cells and stages, after the execution gates close:** use A/B to
audit coverage and validate feature support. For B's class test, apply the *same frozen scorer*
to both route feature cubes, score the naturally fused and radar-only subsets, and rerun that
scorer with optical columns nulled on the **same jointly supported pixels** as a paired
diagnostic. Reuse the clipped inputs and outputs; charge all work to the existing caps. Record
class flips, confidence, supported/indeterminate area and G7 agreement by AOI, season and year.
Contrast the paired result with real optical insufficiency at OBU and inspect LOK's seam and
platform/look/angle bins on stable targets. C compares like season, 2018–2025, on shared support.

**Scientific checks and limits.** Use spatially separate development blocks and hold out
AOI/region and year blocks. Compare skill with a nuisance-only benchmark using availability,
angle and acquisition geometry on the same development folds; compare matched stable targets
and the paired null-optical predictions while holding radar signals fixed. Blind non-Sentinel
reference is needed for accuracy, including real radar-only
conditions; an optical-dropout stress test or high cross-route agreement is not that evidence.
No fitted scorer or admissible labelled reference set is recorded for the pilot. Without the
frozen scorer, the class/change tests cannot be signed; without independent labels the pilot
reports coverage, stability and engineering agreement only. It cannot qualify radar-only
release or validate national transfer. See the [executability assessment](controlled_pilot_executability_assessment.md).

**Approval required:** accept the bounded V3 settings and pin the implementation/model before
execution. Approve V4 and its independent sources separately for accuracy claims.

**Sources (accessed 2026-12-12):** [CDSE STAC](https://stac.dataspace.copernicus.eu/v1/search),
[catalogue guide](https://documentation.dataspace.copernicus.eu/APIs/STAC.html),
[ESA S1 products](https://sentiwiki.copernicus.eu/web/s1-products), [ESA mission chronology](https://www.esa.int/Applications/Observing_the_Earth/Copernicus/Sentinel-1),
[S1B anomaly](https://www.esa.int/Applications/Observing_the_Earth/Copernicus/Sentinel-1/Mission_ends_for_Copernicus_Sentinel-1B_satellite),
[ESA S2 products](https://sentiwiki.copernicus.eu/web/s2-products), [EPSG:6933](https://epsg.io/6933),
[CDSE DEM](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM),
[openEO backscatter process proposal](https://raw.githubusercontent.com/Open-EO/openeo-processes/master/proposals/sar_backscatter.json),
[CDSE openEO S1 example](https://documentation.dataspace.copernicus.eu/APIs/openEO/openeo-community-examples/python/30_openeo-processing/sentinel1-stats/sentinel1-stats.html),
[Small 2011](https://doi.org/10.1109/TGRS.2011.2120616),
[Tsyganskaya et al. 2018](https://www.mdpi.com/2072-4292/10/8/1286),
[Roberts et al. 2017](https://doi.org/10.1111/ecog.02881), and
[XGBoost missing-value behaviour](https://xgboost.readthedocs.io/en/stable/faq.html).
Index and class background: [Task 11 proposal](unified_optical_sar_methodology_proposal.md).
