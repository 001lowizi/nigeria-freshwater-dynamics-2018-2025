# Frozen Scoring Implementation Specification — Tasks 13–14

**Date:** 2026-12-12. **Status:** Offline scoring and agreement verified on synthetic fixtures.
Task 14 approves the fixed diagnostic for G7 class and change route agreement only; it does
not authorise runtime preflight or pilot execution. Scientific model, calibration and radar-
release evidence remain open.

## 1. Training and runtime inventory

The tracked repository at `237bbc9` contained readiness records, catalogue/probe metadata and
literature tables, not dated pixel/window labels, training feature tables, fitted model files,
calibration artifacts or release evidence. No additional non-ignored files were present. The
class dictionary and proposed binary/change mappings were written in the
[Task 12 review](final_technical_methodology_review.md#3-unified-classifier-and-missing-observations)
and [executability assessment](controlled_pilot_executability_assessment.md#3-qc-split-preflight-versus-measurement).
They did not specify an executable model.

| Source or dependency | Consequence |
|---|---|
| **Admissible training data** | No representative, dated and approved labels across seasons, regimes, AOIs and classes were found. There is insufficient evidence to fit or calibrate the unified model. No model was fitted or serialized. |
| **Garba 2018** | The [review](reference_dataset_and_licensing_review.md#1-v1--garba-et-al-southern-nigeria-wetland-data) records the regional, Sentinel-derived archive and CC BY 4.0 terms subject to exceptions. Current project recommendation is comparison only. Any training use requires explicit review of lineage, licence, class/date crosswalk and leakage, and separate approval; it cannot supply independent validation or 2025 labels. |
| **JRC / Dynamic World** | JRC remains a separate comparison; neither it nor the Sentinel-derived Dynamic World is independent validation under the approved project design. Neither was used to fit or calibrate this scorer. |
| **Installed local environment** | Python 3.10.11, NumPy 2.2.6 and scikit-learn 1.7.2 are available; **XGBoost is not installed**. The implementation uses the Python standard library. Library availability does not justify substituting or training another model. |
| **Fixtures** | Synthetic inputs and a test adapter provide only a software check, not training, independent reference or evidence of classification accuracy. |

## 2. Scoring contract

The offline [module](../../pilot/scoring.py) consumes one aligned pixel/window at a time in this
fixed order: **B02, B03, B04, B08, B11, B12, NDWI, MNDWI, NDVI, VV_dB, VH_dB**. The first six
are surface reflectance, the indices are dimensionless, and the last two are dB from positive
calibrated linear SAR power. The optional polarization contrast remains out of this version.
The upstream [feature contract](clip_safe_route_implementation_specification.md#1-shared-route-contract)
supplies counts of distinct valid acquisitions and occupied half-month bins for optical and
paired radar, a fixed-look/geometry validity flag and, for a released model, a domain key. It
sets an individual index to null wherever that index lacks its own support. Sensor metadata,
counts, time and domain do not become fit features.

- `PixelFeatures` requires every named column. `None` and NaN denote missing observations;
  numerical zero remains numerical zero. Infinity, missing/unexpected columns and invalid
  counts fail. Optical group support requires **≥3 valid acquisitions in ≥2 bins** and all
  six reflectance bands; otherwise all nine optical inputs become NaN in the dense vector.
  Paired VV/VH, the same count/bin floor and valid geometry are required in both regimes.
  Without supported radar the result is indeterminate, even if optical inputs are present.
- `FrozenScorer` accepts immutable model and calibration bytes and an explicit adapter loader.
  The intended later adapter loads an approved portable model (e.g. XGBoost JSON/UBJ) and its
  separately fitted calibrator, and returns three finite probabilities summing to one in
  `CLASS_ORDER`. There is no shipped fitted model, calibrator or production adapter. The
  interface checks input/output contract and artifact checksums, not calibration validity.
- The ordered states are `open_surface_water`, `detectable_vegetated_inundation`, and
  `observed_no_detected_inundation`; `indeterminate` is a quality state. Proposed calibrated
  confidence floor is **0.80** (inclusive). Below it, withhold the class. Radar-only uses
  the same scorer; a high score still abstains without an explicit release for its exact
  domain and class. Releases default empty. Task 12/V4 independent support and **95% lower
  limits ≥0.80 for both user's and producer's accuracy** must be evidenced before recording a
  release; the code cannot assess that evidence.
- `water_class` maps open water and vegetated inundation to `water`, observed no inundation
  to `non_water`, and indeterminate to null. `categorical_change` takes an explicit common
  comparability mask and two binary states. Non-water → water is `gain`, water → non-water
  `loss`, water → water `stable_water`, and non-water → non-water `stable_non_water`. If either
  state is null, or the pair is not comparable, the result is null. Across-route change
  comparison uses only pixels valid in both years **and** both routes on the same season/grid.

## 3. Approved engineering-only diagnostic for G7

**Approved for engineering route-agreement testing only:** call `engineering_water_class` explicitly on both routes'
aligned feature cubes. For an eligible paired radar observation with valid geometry, return
binary `water` when the window VV feature is **strictly below −17.0 dB**, else `non_water`.
Insufficient radar support returns null. This fixed diagnostic cut exercises classification
codes, nodata and categorical change; it is an unfitted probe value, used identically in every
cell and season. It has no calibrated probability, vegetated inundation class or ecological
interpretation. It does not select a separate seasonal model, train the approved classifier
or activate automatically when the fitted scorer is missing.

Keep **G7's existing class ≥98% and change ≥95%** on their respective common valid masks;
label these outputs `engineering_only` and report support, per-class counts and exclusions.
Empty overlap is not estimable. A one-class comparison can be trivial and must be identified;
do not tune the cut retrospectively. This baseline can test route parity and all encoding paths
on fixtures. It cannot establish fused accuracy, qualify radar-only release or satisfy a
scientific classifier requirement. Obtaining labels and freezing a trained scientific scorer
remains a separate effort for **V3/V4**. The approval leaves the unified scientific framework
unchanged.

[`pilot/agreement.py`](../../pilot/agreement.py) takes two decoded row-major route outputs per
window, a separately pinned `WindowContract` and the handoff payload SHA-256 for each route.
It verifies the grid, allowed cell ID, AOI/nodata mask, source revisions and manifest, recipe
and scorer identities before comparison. It returns explicit `engineering_agreement` results
with common, one-sided, missing and excluded counts. A wrong contract or changed payload fails;
zero common pixels returns no estimate. Change uses the two primary 2018/2025 windows of one
AOI and season plus a joint comparability mask. The checks do not prove the backend actually
used the reported assets; runtime traces and the existing G7 provenance requirement still apply.

## 4. Reproducibility and tests

Freeze the adapter and runtime identity (versions and source revision), `configuration_sha256`,
feature/order and input/manifest digests. `FrozenScorer` rejects a mismatch in either raw artifact
SHA-256 **before** passing bytes to the loader. The canonical configuration hash covers schema,
class/crosswalk and change encodings, support and confidence thresholds, release rules, runtime
identity and both artifact digests. The engineering baseline has its own
`ENGINEERING_CONFIGURATION_SHA256` and no model digest. The current candidate digest is
`c072ee6532ded06b20f4fb7a1f0063ccaefd9c74234ea55f36b4b75e56d8f191`.
Compare the expected configuration and scorer source digests for both routes and again for
the repeat; do not compare across scorer kinds. Keep the calibrated-model adapter and
artifacts pinned together if later supplied.

Run from the repository root with the existing Python environment:

```text
python -B -m unittest discover -s tests -v
```

The [synthetic suite](../../tests/test_pilot_scoring.py) covers fixed order and real zeros, NaN
masking, support and geometry, release gates, confidence and probability validation, hash
mismatch and immutability, the engineering cut, all four change codes and missing pairs. Task 14's
[agreement fixtures](../../tests/test_pilot_agreement.py) exercise both route outputs, hard threshold
boundaries, guard failures and canonical repeats. **30 tests passed** in Task 14 (15 new, 15
existing). Repeatability of actual route cubes remains a separately authorised measurement.
The [XGBoost FAQ](https://xgboost.readthedocs.io/en/stable/faq.html)
and [model IO guide](https://xgboost.readthedocs.io/en/stable/tutorials/saving_model.html) were
consulted on 2026-12-12 for dense missing values and portable model formats.
