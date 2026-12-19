# Task 24 Report - Scientific Classification Stage for the First Pilot Cell

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018-2025)
**Cell:** `PILOT-OBU-2018-DRY` (window 2018-01-01..2018-03-31, dry season)
**Date:** 2026-12-19
**Status:** **Controlled, evidence-driven stop inside the classification stage.** The legend,
feature pipeline, reference-sample schema, pre-fit decision, intermediate observation layers
and tests are complete. The pre-fit adequacy decision **refused the first supervised fit**,
so **no Random Forest classification, no class raster, no accuracy figures and no
classification map exist** - by rule, not by oversight.

Methodology: [classification_methodology.md](classification_methodology.md).
Decision log: [decision_log.md](decision_log.md).
Manifest: `docs/datasets/task24_PILOT-OBU-2018-DRY_classification.json`.

---

## 1. Starting state

- Repository `001lowizi/nigeria-freshwater-dynamics-2018-2025`, branch `main`;
  `HEAD = f13ec6a` = `origin/main`; clean tree before work began.
- Frozen digests verified as in Task 23 (workload, recipe, scoring, config, stack, agreement)
  - the stage re-hashes the six stack inputs it reads on every run instead of trusting them.
- Reused existing outputs only: `docs/datasets/task22_PILOT-OBU-2018-DRY_stack.json` and its
  twelve recorded rasters, the staged DEM, `pilot/processing/pipeline.py` writers and the
  frozen `pilot/scoring.py` encodings. No acquisition, no reprocessing, no openEO job.

## 2. What was implemented (`pilot/classification/`)

| Module | Contents |
|---|---|
| `legend.py` | Frozen six-class legend (`EcosystemClass` 1-6), per-class `ClassDefinition` with the four evidence dimensions plus a dry-window support note, `WaterPermanence` 1-4 as a **separate** attribute, `EXCLUSION_RULES` (coastal/saline excluded), `DRY_WINDOW_PIXEL_LEVEL_SUPPORTED = frozenset()` and `DRY_WINDOW_LIMITATION` |
| `features.py` | `build_feature_frame`: 14 feature columns from hash-verified stack outputs + staged DEM on the frozen grid; grid/digest/nodata/finite-value refusal; `MISSING_FEATURES` (8 entries) recorded with reasons and required evidence; support counts excluded as predictors |
| `samples.py` | `reference_samples_v1` schema, `ALLOWED_EVIDENCE_SOURCES`, `FORBIDDEN_EVIDENCE` (no model/classifier/engineering-class labels), `SAMPLING_REQUIREMENTS`, `validate_reference_samples`, `spatial_partition` (contiguous block-band hold-out with buffer, seed 20180331), `partition_report`, `requirements_document()` |
| `adequacy.py` | `assess_pilot_adequacy`: the pre-fit decision (reference evidence + per-class window support + feature frame), persisted before any fit |
| `model.py` | Frozen `RandomForestConfig` (500 trees, gini, sqrt features, `random_state=20180331`), refusal paths (<2 classes, <30 samples/class, non-finite), `predict_block`, `model_manifest` |
| `evaluation.py` | Confusion matrix (rows = reference), per-class producer's/user's accuracy, F1, support, overall accuracy |
| `runner.py` | `run_pilot_classification`: single entry point, ordered decision-first flow, guard/ledger/lock accounting, area statistics, stage manifest |
| `maps.py` | Publication PNG/PDF rendering (frozen colours, boundary, scale bar, north arrow, CRS/resolution, period, provenance, observed-vs-inferred footnote); refuses a raster with no legend class, unknown code or multiple bands |

## 3. Pre-fit decision: REFUSED (both evidence gaps)

Persisted first, in
`data/processed/PILOT-OBU-2018-DRY/classification/pilot_classification_decision.json`
(`schema_version: classification_decision_v1`, `stage: pre_fit_decision`, `fit_permitted: false`):

1. **Independent reference samples: none exist.** No labelled reference set for the six
   classes exists anywhere in the repository (the Garba et al., Ramsar and NIHSA assets are
   approved *comparison* layers that may never be reference; nothing was downloaded, and no
   label was fabricated or derived from a model).
2. **Per-class dry-window evidence: none.** `DRY_WINDOW_PIXEL_LEVEL_SUPPORTED` is empty -
   one dry season cannot evidence seasonality (class 6), origin (2 vs 3), network context
   (1) or canopy structure (4 vs 5).

Consequently the stage **withheld** `pilot_ecosystem_class_20m.tif`,
`pilot_class_probability_20m.tif`, `pilot_class_area_statistics.csv`,
`pilot_validation_accuracy.json` and the preliminary map, and recorded the refusal reasons
verbatim in the decision file and the stage manifest. The fit branch is implemented and
tested on synthetic fixtures (section 7) but was **not** run on real data.

## 4. Outputs produced (label-free, defensible)

All under `data/processed/PILOT-OBU-2018-DRY/classification/`:

| File | Bytes | SHA-256 (first 12) | What it is |
|---|---|---|---|
| `pilot_classification_decision.json` | 6,709 | timestamped | the persisted pre-fit decision, legend, exclusions, requirements and withheld list (`generated_at_utc`, so the digest is run-specific) |
| `observed_dry_surface_state_20m.tif` | 10,539 | `37ad04fd4497` | uint8, nodata 255: **observed** dry-window surface state from the frozen Sentinel-1 engineering class - an intermediate observation layer, explicitly not a classification |
| `observed_dry_surface_state_area_statistics.csv` | 397 | `b975f6b3154a` | area statistics for the observed layer |
| `pilot_feature_stack_20m.tif` | 10,663,093 | `ef9a934a51a9` | 14-band float32 feature stack (nodata NaN), band descriptions = the frozen feature order |

Stage manifest `docs/datasets/task24_PILOT-OBU-2018-DRY_classification.json`
(17,059 bytes; digest run-specific because it embeds the run timestamp) records grid,
input digests, missing features, the decision, area rows, storage and the withheld list.

**Observed surface-state area statistics** (AOI 251,275 px = 100.51 km2, 400 m2/px):

| Code | Label | Pixels | Area (km2) | Share |
|---|---|---|---|---|
| 0 | unsupported_observation | 0 | 0.0000 | 0.00 % |
| 1 | observed_open_water | 18,643 | 7.4572 | 7.42 % |
| 2 | observed_no_open_water | 232,632 | 93.0528 | 92.58 % |
| 255 | outside_aoi | 0 | 0.0000 | 0.00 % |

These are **observed states**, not ecosystem classes: no per-class accuracy, confusion
matrix or classification area table exists, and none is reported.

## 5. Reference samples

**None exist** (section 3). Task 24 therefore delivers the reproducible schema
`reference_samples_v1`, the independence rules, the sampling requirements (>= 30 train /
>= 15 validation per claimed class, spatially balanced probability sampling, no pixel
splits, no model-derived labels) and the blocked, buffered partitioner - ready for a future
researcher-approved interpretation campaign. Fixtures used by tests are synthetic, live only
in `tests/test_classification.py`, and are labelled as schema fixtures.

## 6. Feature inventory (used vs missing)

Used (14): `B02 B03 B04 B08 B11 B12 NDWI MNDWI NDVI VV_dB VH_dB elevation_m slope_deg
channel_proximity_m`. Excluded as predictors by the frozen rule (recorded): observation
counts, valid fraction, SCL/quality bands, `VV-VH` ratio (needs blocked skill evidence),
coherence/texture. Missing and recorded with the evidence needed (8 entries): seasonal water
occurrence, wet-season floodplain expansion, hydrological network context, land-cover/
canopy structure, engineered-structure layer, plus the three exclusions above. Nothing was
substituted or imputed.

## 7. Tests and verification

- `python -B -m unittest discover -s tests -q` -> **319 tests OK (4 skipped)**; baseline was
  259, so 60 new tests. The 4 skips are the matplotlib map tests, which were additionally
  run green under the project venv (`..\.venv`, matplotlib present): **7/7 OK** including
  PNG+PDF rendering and the fit branch.
- Covered: class codes and evidence fields; permanence rules (dry window -> `INSUFFICIENT`);
  schema validation and rejection of model-derived labels; split determinism/disjointness/
  buffer/refusals; confusion-matrix layout and metric arithmetic; all four adequacy states;
  model refusal paths and seeded reproducibility; feature-frame refusal of modified,
  off-grid, missing and non-finite inputs; runner refusal branch (no classification file,
  decision persisted, nodata/grid/area/reproducibility, ledger-neutral re-run); fit branch
  on synthetic fixtures; map rendering refusals.
- Re-running the stage on the real cell is deterministic: identical raster digests and a
  **ledger delta of 0** (replace semantics).

## 8. Storage and enforcement

Single-job lock held for the whole stage; every retained byte charged to the per-cell guard
and the aggregate ledger before retention (sidecars included). After Task 24: aggregate
ledger **480,352,344 / 260,000,000,000 bytes (0.18 %)**; per-cell guard
**112,706,505 / 20,000,000,000 bytes (0.56 %)**; staged cell 566,003,591 bytes; free disk
~134 GB. No hard filesystem cap exists on this host (application-level controls only), as
recorded in the blocker register. No credential was printed or committed; `.env` untouched.

## 9. Boundaries respected

0 openEO jobs, 0 sync requests, 0 credits consumed; the paired-route comparison remains
abandoned and is not cited as pending work; no new acquisition; no national classification;
no change to the frozen protocol, scoring configuration or 20 m grid; Sentinel-1
co-registration (+/-3 px) and C-band sub-canopy limits preserved in every product note;
coastal/saline exclusion enforced in the legend; no fabricated label, accuracy value or
map.

## 10. Blockers and next step

- **Blockers A, B, C unchanged** and not touched by this stage (B still lacks a
  provider-side bound or defensible credit estimate; A still has no executed openEO route;
  C's offline engineering comparison remains resolved for its limited purpose).
- **New classification-stage gap (not a blocker register entry):** two evidence items are
  required before any supervised pilot fit can be attempted - (1) a researcher-approved,
  independently interpreted reference set matching `reference_samples_v1` with >= 30/15
  samples per claimed class, and (2) wet-season observation for the cell so that seasonality
  (and thus permanence and class 6) becomes observable. Until both exist, the correct
  product remains the observable surface-state layer produced here.
- Next step for the researcher: decide whether to fund/perform the reference-interpretation
  campaign and the wet-season window acquisition for `PILOT-OBU-2018-DRY` (or approve a
  narrower second-tier claim that the dry window *can* support). No further classification
  work is attempted in this task.
