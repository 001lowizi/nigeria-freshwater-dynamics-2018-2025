# Independent Validation Design Proposal — V4

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)

**Review:** Task 11, 2026-12-11 · **Proposal for researcher review. No samples drawn or interpreted.**

**Evidence key:** **[V] Verified evidence** · **[I] Scientific interpretation** ·
**[R] Recommended approach** · **[U] Unresolved limitation** · **[A] Researcher approval required**.

## 1. What is being validated

**[V]** Unified Sentinel-1/Sentinel-2 fusion is the approved direction. S1, S2, products
derived from either, and joint interpretation using either sensor cannot define independent
reference labels for the fused output. Dynamic World uses Sentinel-2; ESA WorldCover uses
Sentinel-1 and Sentinel-2. JRC Global Surface Water is Landsat-derived, but the approved
use is a separate open-water comparison through 2024, with different support, dates and water
definitions. It supplies no 2025 observation. Garba's map shares Sentinel inputs; its
original held-out points are not this project's probability sample. Details are in the
[reference review](reference_dataset_and_licensing_review.md).

**[V]** Prior point metadata show Landsat scenes with ≤20% scene cloud at OBU in **0/6** wet
2018 and **1/11** wet 2025; LOK had **0/12** wet 2018 and NGU **4/11** wet 2025
([Task 8 assessment](../datasets/validation_reference_assessment.md)). USGS supplies independent
30 m Landsat 8/9 Collection 2 surface reflectance. Neither a clear scene-level threshold nor a
different mission guarantees valid, scale-compatible pixel evidence.

**[I]** The pilot is a route-reproducibility test. Three purposive AOIs cannot estimate national
accuracy. Humid-south wet-season and detectable vegetated-inundation assessments are particularly
vulnerable to missing or ambiguous reference. Same-input agreement and gauge-only event timing
cannot resolve this gap.

**[R]** Primary estimands: per-window, area-weighted accuracy of the *observable states* in the
[methodology proposal](unified_optical_sar_methodology_proposal.md); reference-adjusted state
areas with design-based uncertainty where the reference supports them; and paired changes for
comparable windows. State target support, national domain, boundary treatment and no-map area.
Assess a freshwater ecosystem-type layer only if a repeatable, independently supported type
crosswalk is approved. Surface-water persistence and class accuracy are different estimands.

## 2. Probability sample and spatial holdout

1. **[R] Frame and separation.** Freeze a versioned national inland mask, equal-area target
   grid, boundary treatment, and observation windows. The unit is a grid footprint observed
   repeatedly over time; keep fringe intersection area in the weights. Include all mapped
   classes, difficult interfaces, no-map areas and land with no mapped water. Predefine the
   development-only blocks for training and calibration and a buffer justified by spatial
   autocorrelation and watershed connectivity, using development information only. Group
   connected sites and common source scenes where interpretation could leak. Lock this division
   before fitting or model selection; log its area by reporting domain. The national frame
   accounts for the whole study extent; the independent estimator's target is its held-out
   portion. No area is excluded for lack of clear reference; that is a response outcome.
2. **[R] First stage: geographically spread blocks.** After freezing the map, partition the
   eligible held-out portion into non-overlapping blocks, stratified by broad ecological zone
   and major basin/floodplain setting. Merge sparsely populated zone–basin combinations by a
   predeclared rule where necessary and carry them as reporting fields. Draw within each stratum
   with known positive inclusion probability and enough independent blocks for design variance.
   Fixing the development exclusion before selection and drawing against a frozen map keeps
   the draw from influencing the map under assessment. Do not drop atypical sampled sites.
3. **[R] Second stage: class-aware pixel selection.** Use a label-blind, documented partition
   within sampled blocks. Oversample rare mapped classes,
   candidate transitions and independently defined wetland-likely context (to find land mapped
   as non-water where omissions could occur); priority groups may include map no-data and
   radar-only support, using fixed rules for groups that overlap. Draw uniformly without
   replacement within each nonempty group, with nonzero probability for all eligible units.
   Use one panel of footprints for the **16 pixel-windows** at each sampled footprint. Record
   frame counts, random seeds, first-stage and conditional second-stage inclusion probabilities
   and nonresponse codes; preserve panel IDs for paired change and replicate variance.
4. **[R] Information firewall.** A design analyst can use map strata for selection; interpreters
   receive footprint, dates and permitted source packets without the predicted class, input
   Sentinel imagery, model confidence or sampling group. Quarantine validation labels, nearby
   labelled sources and adjudication notes from training, feature selection, calibration and
   threshold adjustment. If findings motivate a new model trained or tuned using that holdout,
   arrange a new independent assessment. Report realised geographic separation and applicable
   map/holdout versions; an assessment of the locked model cannot validate a later refit.

**[U/A]** Approve frame and stratum boundaries, block size, buffer justification, first-/second-
stage selection, budget and the panel schedule before sample generation. Sparse domains, temporal
reference availability and number of independent blocks are unmeasured. Report the assessed
support, development-buffer area and other unsupported areas separately. A national point
estimate that includes those areas would require a separately justified design or assumptions;
do not generalise silently from the held-out portion or substitute accessible sites.

## 3. Sample-size planning and rare classes

**[R]** Set desired precision for overall and class-level user's and producer's accuracy, class
area and priority change contrasts before setting a total. For illustration only, a simple
random estimate of a proportion with 95% half-width `d` requires approximately
`1.96² × p(1 − p) / d²` independent, assessable units before finite-population correction.
With `p = 0.5`, ±5 percentage points requires **385** such units; ±10 points requires **97**
for the relevant accuracy denominator (e.g. mapped rare class for user's accuracy). These are
not proposed fixed totals or quotas. Inflate for cluster/design effects and anticipated response
(`n_draw ≈ n_effective × design effect / interpretable fraction`). Plan with conservative scenarios
and a development-only feasibility exercise about evidence quality, not with validation labels.

**[R]** Allocate across strata using area, variance and labelling cost (a starting allocation is
proportional to area-weight × expected standard deviation / square root of cost), then reserve
minimum independent blocks and viable comparison counts for rare classes and key zones. Expected
reference-class denominators matter for producer's accuracy; oversampling mapped rare cells only
misses rare-class omissions in other strata. Quantify effective sample size and precision per
class/domain/window; if infeasible, widen the interval, predefine pooling for a different
estimand, or report that the estimate is unsupported. Use actual inclusion probabilities in
estimation, including every supplementary probability draw. Do not include purposive examples
as statistical substitutes. A reserve, if needed, must be randomised in advance with documented
activation and weights; retain records of unavailable observations.

**[U/A]** Precision targets, allocated counts and nonresponse/design-effect assumptions need V4
approval. Repeated visits to the same location do not increase the number of independent blocks.

## 4. Independent interpretation and response design

| Priority | **[R] Evidence to use** | **[I/U] Limit and action** |
|---|---|---|
| Direct observations | Dated, geolocated historical field observations, aerial/VHR imagery, surveyed high-water marks or mapped event footprints with known independent source; if available, non-Sentinel radar judged fit for the class and date | Verify lineage, terms, coverage, vertical/positional accuracy and readability. A label digitised from Sentinel or a derivative cannot be made independent by a second interpreter. Historical examples and access are unverified. |
| Independent optical | Cloud/shadow-free, radiometrically suitable Landsat 8 throughout and Landsat 9 after launch where available, with quality layers and compatible dates | A 30 m mixed Landsat footprint is not a 20 m label. Accept only homogeneous surroundings at the target footprint and compatible effective support; otherwise mark unknown at 20 m or evaluate a separately approved, coarser like-for-like estimand. |
| Hydrological corroboration | Matched NIHSA measured stage/discharge, dated high-water observations and reach context, if V2 and use terms are agreed | Gauge timing supports event interpretation; stage or modelled GloFAS discharge cannot alone assign inundation or ecosystem type to a pixel. A forecast outlook or flood-prone designation is neither an observed footprint nor independent truth. |
| Insufficient evidence | Record reference unknown (cloud, mixed footprint, bad location, date mismatch, missing source, uncertain class, disagreement) | Keep the selected unit, its weight and reason. Do not fill from Sentinel, Dynamic World, Ramsar designations, JRC, Garba or a convenient nearby pixel. |

**[R] Dating.** Require interpretable evidence within the same Jan–Mar or Jul–Oct window and
sample comparable portions of it. To label a typical-window state, seek repeated independent
observations across early and late portions and require temporal agreement or a justified
dominance rule. For a single flood/date assertion use a pre-agreed event-specific maximum lag
(test a ±5-day candidate; shorten for rapidly changing stage; reject if the hydrograph or event
reports indicate a different state). A lone clear day does not label a variable season. For
change, interpret both matched windows separately and document their support; never borrow an
adjacent year's label. For the humid-south wet season, use admissible independent evidence when
available; otherwise record the unsupported class/window rather than substitute SAR labels.

**[R] Registration and mixed pixels.** Inspect co-registration on stable independent control
features; record positional uncertainty, land fraction, minimum mapping unit, date, native
resolution and interpretation footprint. Use a fixed class dominance/mixture rule (for example,
predefine class labels for predominantly single-state cells and a separate ambiguity rule for
mixed support). Check sensitivity to credible position shifts, especially near narrow channels
and the coastline. Do not simply move sampled locations off boundaries or drop ambiguous fringe
cells; account for their weight. Record reference lineage, method, confidence, and any separation
between independent data source and map/support grid.

**[R] Agreements.** Use a common class handbook, worked examples from separate development sites,
and two independently blinded interpreters for each selected footprint/window. Preserve initial
labels, evidentiary notes and confidence. Report agreement overall and by class and availability;
have a third blinded adjudicator evaluate conflicts with existing admissible evidence. If the
conflict is unresolved, leave it unknown. Archive source IDs/date, decisions, metadata and any
licence restrictions without distributing restricted evidence. Keep the protocol fixed across
years and zones; training examples may not migrate to validation.

**[U/A]** Confirm admissible sources, support/registration tolerance, date windows, footprint
dominance and confidence rules, adjudication and handling of missingness. V1/V2/V5 findings do
not supply a ready independent archive. Acquisition of reference material requires its own
authorisation.

## 5. Accuracy, adjusted areas and uncertainty

- **[R]** For each window and supported reporting domain, construct an area-weighted error
  matrix. A unit contributes its area divided by its probability of inclusion (product of the
  block and conditional within-block selection probabilities), not one unweighted vote.
  Sum joint map/reference area totals with the design weights; calculate overall, user's
  (commission) and producer's (omission) accuracy from the appropriate weighted denominators,
  reference-adjusted state areas from reference totals, and change areas from paired transition
  tables. Report both mapped and adjusted areas, class/transition estimates, weighted assessed
  coverage and an explicit map-no-data category. Where there is verified independent reference
  on no-map units, show separately what was missed by map coverage.
- **[R]** Obtain 95% intervals with a design-based multistage variance estimator or survey
  replicate weights reflecting stratification, block clustering and within-block selection.
  Keep blocks and all windows at a footprint together for paired change and trend covariance;
  never treat pixels from the same block or repeated windows as independent. Disclose realised
  sample and block counts, design effects and any ratio or adjustment assumptions. Add a
  sensitivity analysis for interpreter disagreement and positional/temporal compatibility.
- **[I/R]** Unknown reference is likely systematic under persistent cloud. Report weighted
  response by class, region, basin, season and sensor availability. Complete-case estimates apply
  to assessable support only. Separate them from a national claim; present sensitivity ranges
  (including assigning unknown eligible area to versus away from the class as bounds) and use
  nonresponse modelling only if assumptions can be supported and transparently tested. Calculate
  any full-extent bounds with explicit allowance for development-buffer areas. Publish no
  precise national estimate for an unsupported class or window.
- **[A]** V4 sign-off requires the coverage rule for reportable estimates, weighted estimator,
  uncertainty and nonresponse protocol, and an independently supervised lock before labels are
  read. Pilot QC agreement remains a separate report.

## 6. Sources

Consulted **2026-12-11** (public documentation, article or bibliographic records, and project
metadata):

- Olofsson et al. (2014), [Good practices for estimating area and assessing accuracy of land change](https://doi.org/10.1016/j.rse.2014.02.015)
  — probability sampling, response design, error-adjusted areas and uncertainty.
- Roberts et al. (2017), [Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure](https://doi.org/10.1111/ecog.02881)
  — spatial/temporal separation in model development.
- USGS [Landsat Collection 2 Level-2 Science Products](https://www.usgs.gov/landsat-missions/landsat-collection-2-level-2-science-products);
  [Landsat 8/9 product DOI](https://doi.org/10.5066/P9OGBGM6).
- [Dynamic World V1 product metadata](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1);
  [ESA WorldCover](https://esa-worldcover.org/en/data-access);
  [JRC Global Surface Water](https://global-surface-water.appspot.com/download).
- Project: [reference assessment (Task 8)](../datasets/validation_reference_assessment.md),
  [approval register V1–V5](researcher_approval_register.md#4-validation-approval-register-v1v5)
  and the [infrastructure update](pre_pilot_infrastructure_readiness_update.md).
