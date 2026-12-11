# Independent Validation — Final V4 Specification for Approval

**Date:** 2026-12-12. **Status:** Proposed response and sampling protocol; no labels or samples
generated. The approved three-AOI pilot can compare routes and diagnose feature support. Its
purposive sites do not support design-based accuracy or area inference for Nigeria. Apply this
specification to a separately authorised assessment of a frozen map and classifier.

## 1. Frame and two-stage selection

- **Unit:** an exact 20 m EPSG:6933 footprint, interpreted in each of the 16 year-season windows
  at the same panel location. Use 400 m² for a full pixel and the in-domain intersection area
  for a boundary pixel. Freeze the grid, inland/tidal rule, frame version, class rules and
  change contrasts before selection. The approved boundary is a containment check; a national
  reporting mask must be fit for the intended inference. Include no-map cells and all potential
  cover types. Missing independent imagery is nonresponse, never a frame exclusion.
- **Spatial separation:** use nonoverlapping **10 × 10 km** blocks on the same origin lattice.
  Reserve development blocks (training/calibration) before fitting. Exclude them and a buffer
  at least as wide as the spatial error-correlation range estimated on development data, with
  a **2 km planning minimum**. Keep materially connected reaches or the same interpreted flood
  event on one side of the split. If dependence extends beyond the proposed blocks, adjust
  block/buffer size before the draw and freeze it. The held-out portion is the design-based
  target; tabulate the excluded national area by reporting domain.
- **Stage 1:** assign each eligible block to the ecological-zone × major-basin group covering
  its largest eligible area (fixed tie order). Use a predeclared merge of sparse groups within
  the same ecological zone where possible; retain original zones and basins as reporting
  domains. Draw `m_h` blocks uniformly without replacement from `B_h` in geographic stratum
  `h`. Plan for at least four blocks per stratum when available; census smaller retained
  strata. Draw after the model and map are locked, without reference labels.
- **Stage 2:** within each sampled block, partition by first matching rule across the 16 map
  windows: (1) any detectable vegetated inundation; (2) any mapped open-to/from-non-open
  transition on comparable mapped windows; (3) other mapped open water; (4) any no-map or
  radar-only window; (5) remaining wetland-likely context using an approved static layer or
  prespecified covariate rule; (6) remaining land. Keep all class and availability flags for
  analysis. Select `n_bg` pixels by simple random sampling without replacement from `N_bg`
  in each nonempty block group `g`, with at least two where possible or take all in singleton
  groups. Fix `n_bg` by block/group before stage 1, independent of which blocks are drawn, and
  give every eligible pixel nonzero probability. Retain denominators, seed, group, versions and
  sample ID without showing the map or selection stratum to interpreters.

The unconditional inclusion probability for a pixel is `π_i = (m_h/B_h) × (n_bg/N_bg)`
under these fixed allocation rules. Its area expansion weight is `a_i/π_i`, where `a_i` is the
pixel's in-frame area. The same spatial draw serves every window; repeated observations never
count as extra independent samples. This design protects separation from training without
conditioning on the availability of a particular sensor or reference scene.

## 2. Sample size, rare states and precision

**Proposed planning targets:** two-sided 95% intervals with half-width ≤5 percentage points
for overall accuracy and priority paired area-change fractions, and ≤10 points for each
reported class's user's and producer's accuracy in its declared reporting domain. For a
proportion near 0.5, `ceil(1.96² × 0.25 / d²)` gives **385** and **97** independent evaluable
units, respectively. The latter refers to the relevant class denominator, not total draws.
Inflate by design effect and inverse reference-response rate before allocation. For example,
design effect 1.5 and response 0.75 give planning counts of 770 overall and 194 **candidate
denominator** units per class; these assumptions are provisional and those counts are not
claimed as achieved or sufficient for every class. Use development-only support/response
assumptions, and the expected reference-class prevalence as well when planning producer's
accuracy. Set the final counts with the frozen frame and evaluation budget before drawing.

Oversample groups 1–3 and likely omission areas (group 5); include no-map and radar-only
support explicitly. Spread rare groups across blocks; inability to find reference-confirmed
vegetated inundation is evidence of inadequate evaluability. Do not replace with convenient
sites or pool an unsupported zone/window after seeing results. If a denominator or independent
block count is too small, report the actual interval or “not estimable” and retain the gap.

## 3. Independent interpretation and date rules

- **Admissible evidence:** dated independent field, aerial/VHR or non-Sentinel radar records
  with known lineage, or clear Landsat 8/9 Collection 2 reflectance over homogeneous support.
  Landsat's 30 m observations cannot resolve a mixed 20 m shoreline. NIHSA stage and high-water
  evidence may corroborate event timing or a surveyed extent if separately approved; stage
  alone cannot label a pixel. Neither S1 nor S2, products derived from them (including Dynamic
  World and WorldCover), nor the approved separate JRC comparison or Garba 2018 comparison
  supplies independent truth for this design.
- **Window matching:** use the same half-month bins and season boundaries as the map. Label
  a typical window only with at least **three** independently interpretable matching bins,
  including one in each half of the window, and a strict majority state among those bins with
  comparable temporal support; flag evidence of an unresolved shift or event between observed
  dates. Archive which bins were matched. For a separately reported event comparison, use the
  same event within **±5 days** at most, tightening for rapid stage changes; reject unmatched
  floods and any cross-window or cross-year substitution. Only judge transitions with valid
  reference for both matched year-season windows.
- **Spatial match and labels:** apply the candidate **two-thirds footprint** dominance rule
  to the same observable state dictionary as the map. Record source resolution, footprint,
  acquisition/date uncertainty and co-registration against independent stable features. Reject
  an assignment that changes under credible registration shifts, depends on unresolved subpixel
  mixtures or infers dry ground from obscured canopy. Two blinded interpreters label separately;
  a third adjudicates disagreement without model outputs. Preserve both first labels, confidence,
  source provenance, adjudication and an unknown reason code.
- **Unavailable evidence:** keep the unit and weight for cloud, timing, access, positional,
  mixture and disagreement failures. Never impute absence from missing information or replace a
  hard case. The [earlier availability check](../datasets/validation_reference_assessment.md)
  found only 0/6 and 1/11 low-cloud Landsat scenes at OBU in wet 2018 and 2025. Historical
  humid-south radar-only accuracy may remain unqualified even if the engineering pilot runs.

## 4. Estimation and decision rule

Build a separate weighted map × reference matrix by window/domain using sums of `a_i/π_i`.
Retain map-indeterminate as a row and reference-unknown as a separate coverage column. Compute
class user's accuracy from the weighted map row, producer's accuracy from the reference column
(map abstentions are omissions), and overall accuracy with its stated assessable denominator.
Use the weighted reference totals for adjusted class areas and the paired panel for adjusted
transition areas. Report both mapped and adjusted areas, weighted valid and unknown fractions,
and response by region, window, rare class and sensor regime. Complete-case estimates are
conditional on assessable support; do not present those as full-extent estimates.

Use stratified two-stage SRS-without-replacement variance estimates, with finite-population
corrections at block and pixel stages and Taylor linearisation for accuracy ratios. Preserve
blocks and within-footprint pairing for changes; report 95% design-based intervals, effective
denominators and achieved precision. For sparse domains with undefined variance, give the
support counts and withhold numerical accuracy claims. For area inference, bound the contribution
of reference-unknown area by assigning none/all of it to the class in sensitivity scenarios;
include development/buffer exclusion when presenting national bounds. Report those scenarios
separately from sampling intervals. Radar-only release requires the [V3 acceptance conditions](final_technical_methodology_review.md#3-unified-classifier-and-missing-observations)
on real optical-insufficient samples; withhold release if plausible nonresponse changes the
conclusion.

**Researcher approval required:** approve V4's estimand/frame and precision/allocation budget,
the reference/date and adjudication rules, and any acquisition or reference access. Model
release decisions use separate V3 criteria; V4 sample generation is not a gate for an
engineering-only comparison under A–C. No samples, imagery or reference assets were acquired.

**Sources (accessed 2026-12-12):** [Olofsson et al. 2014](https://doi.org/10.1016/j.rse.2014.02.015),
[Roberts et al. 2017](https://doi.org/10.1111/ecog.02881), [USGS Landsat Collection 2 Level-2](https://www.usgs.gov/landsat-missions/landsat-collection-2-level-2-science-products)
(provider evidence recorded in [Task 11](independent_validation_design_proposal.md)), and the
[reference dataset review](reference_dataset_and_licensing_review.md).
