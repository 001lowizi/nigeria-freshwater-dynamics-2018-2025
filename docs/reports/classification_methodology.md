# Freshwater Ecosystem Classification Methodology (Pilot Stage)

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018-2025)
**Task:** 24 - scientific classification stage for `PILOT-OBU-2018-DRY`
**Date:** 2026-12-19
**Status:** methodology frozen and implemented; **the pre-fit adequacy decision refused the
first supervised fit** (no independent reference samples, no per-class dry-window evidence).
The stage produced the legend, the feature pipeline, the reference-sample schema, the
persisted decision and defensible intermediate observation layers - **no classification map
was produced** and none may be implied.

Companion documents: [validation reference assessment](../datasets/validation_reference_assessment.md),
[Task 24 report](task24_freshwater_classification_pilot.md),
[decision log](decision_log.md), [blocker register](pre_pilot_blocker_register.md).

---

## 1. Scope and ordering rule

This stage runs only on the approved pilot cell `PILOT-OBU-2018-DRY` (window
2018-01-01..2018-03-31, dry season) on the frozen 437 x 575, 20 m, EPSG:6933 lattice. It
creates no openEO job, performs no route comparison (the paired-route comparison is
abandoned), acquires no new data, and does not touch the frozen research protocol, the
frozen scoring configuration (`ENGINEERING_CONFIGURATION_SHA256`) or the grid.

The stage executes in a fixed evidence-first order (`pilot.classification.runner`):

1. assemble the feature frame from hash-verified outputs of the Task 22 observation stack;
2. take the **pre-fit adequacy decision** and persist it before anything is fitted;
3. write the label-free intermediate layers (observed dry-window surface state with area
   statistics, and the feature stack);
4. only if the decision permits it, fit the frozen Random Forest configuration on a
   spatially separated split and write the classified raster, probability raster, class
   statistics, validation accuracy and map.

## 2. Frozen legend

Six primary classes, hierarchical, coded 1-6; `0` = evidence withheld; `255` = nodata /
outside the AOI. Water permanence is a **separate attribute**, never a class. Coastal and
saline ecosystems are excluded (section 2.3). Machine-readable source:
`pilot/classification/legend.py` (`LEGEND`, `ClassDefinition`).

### 2.1 Classes and how each is distinguished

| # | Class | Definition | Satellite features | Hydrological context | Temporal observations | Independent reference |
|---|---|---|---|---|---|---|
| 1 | River and stream ecosystems | Inland freshwater in a confined, connected channel; wet-season spread beyond banks belongs to class 6 | Narrow, linear, connected low-backscatter corridor (VV/VH) with open-water index response along the centreline; banks break the signature laterally | Position on a connected drainage network with bank-to-bank continuity - **connectivity is decisive, not the pixel value** | Present through the window; stage/width vary with discharge; a dry window records low-flow channel only | Independently mapped hydrography or higher-resolution imagery dated to the window, interpreted without the map |
| 2 | Natural lakes and ponds | Natural standing water in a closed basin, not impounded | Contiguous open-water body with a closed shoreline (high MNDWI, low NDVI over water, very low VV/VH); shore geometry closes on itself | Depressional/basin setting with no engineered works | Water across observed seasons; natural ponds retain a persistent core; dry-window presence does not establish natural origin | Structure/origin evidence (absence of engineered works, basin geomorphology) from higher-resolution imagery or published lake inventories |
| 3 | Reservoirs and artificial impoundments | Freshwater stored behind an engineered structure | Standing water with impoundment shoreline morphology (drowned-valley fingers, flat water level) and very low radar return | Impounds a valley behind a discrete engineered structure - **the structure is decisive** | Managed level through the year; drawdown exposes former submerged terrain; dry-season presence is common but insufficient | Dam/embankment records or imagery showing the structure; where origin is unsupported the type stays unresolved |
| 4 | Freshwater marshes | Non-forested herbaceous freshwater wetland, shallowly/periodically inundated | Intermediate index response: water signature mixed with vegetation (MNDWI not consistently high, NDVI moderately high), moderate radar return from inundation/moisture rather than specular water | Depressional, floodplain-margin or palustrine setting with a shallow water table; not a confined channel, not a deep closed basin | Seasonal inundation with dry-phase contraction; vegetation persists while open water comes and goes - **hydroperiod across seasons is required** | Wetland vegetation/extent evidence or dated field/photo records compatible with the support |
| 5 | Freshwater swamps and vegetated wetlands | Forested/woody freshwater wetland with persistent canopy over hydric soils | Persistently high NDVI with canopy-like spectra, depressed open-water indices, volume-scattering radar; sub-canopy water is largely invisible to C-band | Low-lying, poorly drained floodplain margin, riverine fringe or depressional setting with persistent saturation | Vegetation persistent across the window; inundation under canopy can be confirmed by neither sensor (risk R9) | Independent forest/wetland mapping or field evidence of hydric soils and woody wetland vegetation |
| 6 | Seasonally inundated freshwater floodplains | Low ground beside a freshwater channel inundated part of the year | Dry-phase surface (soil/vegetation) beside the channel in the dry window; wet-season expansion expected beyond the mapped channel | Contiguous low ground beside a connected drainage network, below bank level - **adjacency is decisive** | The defining evidence is seasonal expansion/retreat, which requires wet-season observation | Floodplain delineation, independent wet-season imagery or dated inundation records |

### 2.2 Dry-window support (the binding constraint)

`DRY_WINDOW_PIXEL_LEVEL_SUPPORTED` is **empty**: no class can be assigned per pixel from the
single approved dry-season window. Every class's defining evidence is something this window
does not observe - seasonality (class 6), origin (2 vs 3), network context (1), canopy
structure (4 vs 5). The consequence is enforced in code: the pre-fit decision refuses the
fit, and the workflow reports observable surface states instead of forcing pixel
distinctions the imagery cannot support. `DRY_WINDOW_LIMITATION` carries the one-line
statement used in reports.

### 2.3 Exclusions (frozen protocol)

- Coastal and saline/brackish ecosystems are excluded from the primary legend; the fixed
  inland/coastal rule applies and tidal or brackish transitions stay flagged and
  unclassified rather than forced into a freshwater class.
- Flooded crops, brief event water and forest canopy require independent context before any
  ecosystem label is assigned.
- Persistence alone never establishes ecosystem type; where evidence is insufficient the
  pixel is withheld (code 0), not guessed.

## 3. Water permanence attribute (separate from the class)

`WaterPermanence`: `1` permanent, `2` seasonal, `3` intermittent, `4` insufficient,
`255` nodata/does not apply. Assignment (`permanence_from_counts`) requires at least
`MIN_DISTINCT_SEASONS = 2` seasons of valid observation; **with the approved window alone
every pixel resolves to `INSUFFICIENT`** - the honest result, not a failure. The attribute
is only meaningful for pixels with detected water; pixels with no detected water get nodata.

## 4. Feature pipeline

Built by `pilot.classification.features.build_feature_frame` from hash-verified outputs of
the Task 22 stack plus the staged Copernicus DEM. Every input is re-hashed against
`docs/datasets/task22_PILOT-OBU-2018-DRY_stack.json` and must sit on the frozen lattice
(CRS, affine, shape) - a modified, missing or off-grid input aborts the stage before any
output exists. Nothing is resampled, substituted or imputed.

### 4.1 Features used (14 columns, frozen order)

| Column | Source | Notes |
|---|---|---|
| `B02`, `B03`, `B04`, `B08`, `B11`, `B12` | `S2_features_composite_20m.tif` | frozen optical chain: SCL mask before resampling, valid-pixel weighted aggregation, half-month bins then equal-weight median |
| `NDWI`, `MNDWI`, `NDVI` | same | frozen index definitions; NaN only outside valid support |
| `VV_dB`, `VH_dB` | `S1_gamma0_composite_db.tif` | linear gamma-nought median combined in linear power, single dB conversion |
| `elevation_m` | staged `Copernicus_..._DEM_20m_6933_ellipsoidal.tif` | same lattice, ellipsoidal heights |
| `slope_deg` | derived | numpy gradient of the DEM at 20 m spacing |
| `channel_proximity_m` | derived from `S1_engineering_water_class_20m.tif` | Euclidean distance to the nearest rasterised channel-proxy pixel inside the AOI; **a proxy** (may contain still water; +/-3 px Sentinel-1 geolocation limitation preserved) |

### 4.2 Available but excluded as predictors (recorded, not used)

`optical_acquisitions`, `optical_bins`, `radar_acquisitions`, `radar_bins`,
`valid_fraction`, `SCL`, `dark_flag`, `joint_valid`, `in_aoi` - frozen methodology:
observation support is a gating/evaluation variable, not a predictor. The polarisation
ratio `VV - VH` is excluded because the frozen rule keeps it only with blocked development
skill evidence, which does not exist. Coherence and texture are not in the baseline.

### 4.3 Missing features (explicit, never imputed)

| Feature | Why missing | Evidence needed |
|---|---|---|
| `seasonal_water_occurrence` | Permanence needs >= 2 distinct seasons; only the dry window exists | approved wet-season window(s) for the cell |
| `wet_season_floodplain_expansion` | Class 6 is defined by seasonal expansion; no wet-season observation | approved wet-season window(s) |
| `hydrological_network_context` | No vector river network in the repository; `channel_proximity_m` is only a rasterised proxy | cleared hydrography layer (e.g. HydroRIVERS/NIHSA) |
| `land_cover_canopy_structure` | No land-cover layer in the repository; needed for 4 vs 5 and the 2 vs 3 origin split | approved land-cover/canopy layer or wet-season vegetation evidence |
| `engineered_structure_layer` | No dam/embankment layer in the repository | dam records or structure mapping |
| `VV_minus_VH_ratio` | Frozen rule: requires blocked development skill evidence (not run) | blocked development skill evaluation |
| observation counts as predictors | excluded by the frozen specification | n/a |
| coherence and texture | not in the frozen baseline | n/a |

## 5. Reference samples

**Status: none exist.** The repository contains no labelled reference set for the six
classes; the only external point and polygon assets (Garba et al. 2023, Ramsar RSIS, NIHSA
records) are approved *comparison* layers that may never serve as reference, and no
downloaded labels exist anywhere in `data/`, `outputs/` or `docs/`. Nothing was fabricated,
and no model output was used as a label.

Because the set is absent, Task 24 delivers the reproducible **schema and requirements**
(`pilot.classification.samples`, schema id `reference_samples_v1`, also rendered by
`requirements_document()`):

- **Fields:** `sample_id`, `cell_id`, `row`, `col`, `x`, `y`, `ecosystem_class`,
  `water_permanence`, `evidence_source`, `evidence_reference`, `interpretation_date_utc`,
  `interpreter`, `confidence`, `notes`.
- **Independence:** `evidence_source` must be one of higher-resolution imagery
  interpretation, published reference layer, independent hydrography, field record or
  expert photo record; any label citing a model, classifier, prediction, the engineering
  water class or this workflow's outputs is rejected by `FORBIDDEN_EVIDENCE`.
- **Sampling requirements:** spatially balanced probability sampling inside the AOI;
  >= 30 training and >= 15 validation samples per claimed class; no random pixel splits;
  no model-derived labels; classes whose defining evidence is absent from the dry window
  (4, 5, 6 and the 2 vs 3 origin split) may not be claimed from dry-window interpretation
  alone.
- **Split:** `spatial_partition` holds out a **contiguous band of blocks** (orientation and
  start seeded, seed `20180331`) sized to ~30 % of samples and buffers the adjacent block
  band out of training, so train and validation are spatially separated and never leak
  through autocorrelation. It refuses a split that consumes every block, leaves no training
  sample, or leaves a training class absent from validation.
- Labels live only in tests as clearly synthetic fixtures; the module never writes a label
  file.

## 6. Pre-fit adequacy decision

`pilot.classification.adequacy.assess_pilot_adequacy` encodes the protocol's
decide-before-fitting rule as a pure function. A fit is permitted only when **all** hold:

1. independent reference samples exist, pass schema validation, and carry >= 30 training
   samples for every claimed class with >= 2 classes represented;
2. every claimed class has pixel-level support in the observed window
   (`DRY_WINDOW_PIXEL_LEVEL_SUPPORTED`);
3. the feature frame assembles cleanly on the frozen grid.

**Observed decision for `PILOT-OBU-2018-DRY`: REFUSED (`fit_permitted: false`)**, with both
evidence gaps recorded verbatim in
`data/processed/PILOT-OBU-2018-DRY/classification/pilot_classification_decision.json`
(persisted before any fit) and in the stage manifest
`docs/datasets/task24_PILOT-OBU-2018-DRY_classification.json`:

1. independent reference samples: none exist (section 5);
2. per-class dry-window evidence: no legend class is supported at pixel level from one dry
   season (section 2.2).

When the decision refuses, the classification outputs (`pilot_ecosystem_class_20m.tif`,
`pilot_class_probability_20m.tif`, `pilot_class_area_statistics.csv`,
`pilot_validation_accuracy.json`, preliminary map) are listed as **withheld** and are not
written.

## 7. Baseline model (implemented, not fitted)

Single documented configuration, no tuning loop
(`pilot.classification.model.RandomForestConfig`): `sklearn.ensemble.RandomForestClassifier`
with `n_estimators=500`, `criterion=gini`, `max_depth=None`, `min_samples_leaf=1`,
`max_features=sqrt`, `bootstrap=True`, `n_jobs=1`, `random_state=20180331`. The fit refuses
fewer than two classes, non-finite features, shape mismatches and any class below 30
training samples. Probabilities are recorded as uncalibrated impurity-based outputs, never
as confidence. `model_manifest()` records the parameters, scikit-learn version, fitted
classes and feature order.

## 8. Evaluation design (applies only when a fit is permitted)

- Split by contiguous block band with buffer (section 5); no random pixel split.
- Confusion matrix with **rows = reference, columns = predicted**, over the frozen class
  order 1-6 (withheld/nodata excluded from scoring and accounted separately).
- Per-class producer's accuracy (recall), user's accuracy (precision), F1, support, and
  overall accuracy, computed by tested code (`pilot.classification.evaluation`).
- Validation sample pixels falling on nodata abort the write before any output is retained.

## 9. Map production (only from a valid classification)

`pilot.classification.maps.write_classification_map` renders PNG (and optional PDF) with the
frozen legend colours (section: `CLASS_COLOURS`), the study-area boundary (AOI bounds
projected from WGS84), scale bar, north arrow, CRS and resolution, data period, acquisition
provenance, legend title "Legend (inferred classes)" and an explicit observed-vs-inferred
footnote. It **refuses** a raster with no legend class, an unknown code or more than one
band, so an intermediate layer can never be presented as a classification. matplotlib is
imported lazily (Agg backend); if it is absent the stage records `rendered: false` with the
reason instead of hiding the gap. Under the current refusal, no map is produced at all.

## 10. Outputs produced by this stage (no classification)

| Output | Kind | Path |
|---|---|---|
| Pre-fit decision | JSON, persisted before any fit | `data/processed/PILOT-OBU-2018-DRY/classification/pilot_classification_decision.json` |
| Observed dry-window surface state | uint8 GeoTIFF, codes 0/1/2, nodata 255 - **an observation layer, not a classification** | `data/processed/PILOT-OBU-2018-DRY/classification/observed_dry_surface_state_20m.tif` |
| Surface-state area statistics | CSV | `data/processed/PILOT-OBU-2018-DRY/classification/observed_dry_surface_state_area_statistics.csv` |
| Feature stack (14 bands) | float32 GeoTIFF, nodata NaN | `data/processed/PILOT-OBU-2018-DRY/classification/pilot_feature_stack_20m.tif` |
| Stage manifest | JSON with grid, digests, decision, missing features, storage | `docs/datasets/task24_PILOT-OBU-2018-DRY_classification.json` |

Observed surface state over the AOI (251,275 pixels = 100.51 km2 at 400 m2/pixel):
18,643 px observed open water (7.4572 km2, 7.42 %) and 232,632 px observed no open water
(93.0528 km2, 92.58 %); 0 unsupported, 0 outside AOI.

## 11. Storage and boundaries

Every retained byte is charged to the per-cell guard and the aggregate ledger before it is
kept, under the single-job lock, with replace semantics (a re-run is ledger-neutral, verified
by test). Stage totals after Task 24: aggregate ledger 480,352,344 / 260,000,000,000 bytes
(0.18 %); per-cell guard 112,706,505 / 20,000,000,000 bytes (0.56 %). No openEO job, no
credit use, no new acquisition, no national classification, no change to the protocol or
grid; Sentinel-1 resolution and geolocation limits are carried in every product note.

## 12. Tests

`tests/test_classification.py` (60 tests) pins: the six class codes and per-class evidence
fields; permanence rules including the dry-window `INSUFFICIENT` result; reference-sample
schema validation and rejection of model-derived labels; the blocked/buffered split
(determinism, disjointness, buffer distance, refusal cases); confusion-matrix layout and
metric arithmetic; the adequacy decision in all four states (no samples, samples without
window support, samples with support, below-minimum samples); model refusal paths and
seeded reproducibility; feature-frame assembly, missing-feature recording, and refusal of
modified/off-grid/missing/non-finite inputs; the runner's refusal branch (no classification
file, decision persisted, nodata/grid/area/reproducibility/ledger neutrality); the fit branch
on synthetic fixtures; and map rendering rules (skipped where matplotlib is absent).
