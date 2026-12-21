# Progress report - Nigeria freshwater dynamics 2018-2025

**As of:** 2026-12-21 (Task 26)
**Repository:** `001lowizi/nigeria-freshwater-dynamics-2018-2025` (branch `main`)
**Current scope:** first freshwater research maps for `PILOT-OBU-2018-DRY` and prepared wet-season processing workflow
**Classification state:** **not fitted** - pre-fit refusal stands (Task 24); no classification raster exists.

## 1. Status at a glance

| Stage | State | Evidence |
|---|---|---|
| Protocol, readiness and pilot design (Tasks 8-12) | Complete | `docs/reports/controlled_pilot_design.md`, `docs/reports/final_technical_methodology_review.md`, `docs/reports/decision_log.md` |
| Platform assessment and local CDSE pipeline (Tasks 15-17) | Complete - local CDSE primary; openEO route stopped pre-submission | `docs/reports/alternative_platform_assessment.md`, `docs/reports/local_cdse_acquisition_pipeline.md`, `docs/reports/bounded_cdse_access_and_storage_controls.md` |
| `PILOT-OBU-2018-DRY` discovery, acquisition, RTC, stack (Tasks 19-22) | Complete - 12/12 stack outputs verified | `docs/datasets/task22_PILOT-OBU-2018-DRY_observation_stack.json` |
| Paired-route comparison (Task 23) | Stopped pre-submission (openEO budget cannot be bounded) - 0 jobs, 0 credits | `docs/reports/decision_log.md` (Task 23) |
| Classification stage and first fit attempt (Task 24) | Complete - **fit refused**, label-free intermediates only | `docs/reports/decision_log.md` (Task 24) |
| `PILOT-OBU-2018-WET` preparation and reference workflow (Task 25) | Complete - **stopped after preparation**; 11 products registered for manual download, 0 downloaded | `docs/reports/task25_obu_wet_season_data_preparation.md` |
| First freshwater research maps and wet-season processing workflow (Task 26) | Complete - **3 map sheets (A, B, C) + GIS companions + statistics; wet workflow prepared, not run** | `docs/reports/task26_freshwater_research_maps.md`, `outputs/maps/PILOT-OBU-2018-DRY/map_products_manifest.json` |
| Wet-season download and local ingestion | **Waiting on researcher** (manual download of 11 products) | `docs/datasets/task25_PILOT-OBU-2018-WET_manual_download_register.md`, `docs/datasets/task26_PILOT-OBU-2018-WET_wet_workflow_plan.json` |
| Independent reference-sample collection | **Not started** - workflow and header-only template ready; 0 samples | `docs/reports/task25_reference_sample_collection_workflow.md` |
| Wet-season processing | **Prepared** (`pilot/processing/wet_workflow.py`, 24 steps, refuses while 0/11 verified) | `docs/reports/task26_freshwater_research_maps.md` |
| Wet-season classification fit | **Not authorised / not ready** | `docs/reports/task25_classification_readiness_assessment.md` |

## 2. Pilot observations

| Window | Cell | Products | State |
|---|---|---|---|
| Dry 2018-01-01..2018-03-31 | `PILOT-OBU-2018-DRY` | Acquired, RTC'd and stacked (12/12 outputs SHA-256 verified) | Complete; frozen 437x575 grid, EPSG:6933, 20 m, AOI 251,275 px |
| Wet 2018-07-01..2018-10-31 | `PILOT-OBU-2018-WET` | 11 registered (10 Sentinel-1 core looks ascending R030 + 1 Sentinel-2 fallback), 0 verified locally | Missing - manual download required |

- Wet-season Sentinel-2 availability: 23 candidates, **0 at or below the 40 % cloud planning limit**; lowest 57.97 % (2018-10-27) registered as an evidence-only fallback.
- Permanence needs at least **2 distinct seasons** (frozen `MIN_DISTINCT_SEASONS = 2`); with the wet window absent it stays `INSUFFICIENT`.
- Observed dry-season surface water (Task 26 Map A; Task 24 observed-state layer): 18,643 px observed open water = 7.4572 km2 (7.42 %) and 232,632 px observed no open water = 93.0528 km2 (92.58 %) over 251,275 AOI pixels = 100.51 km2; 0 unsupported and 0 outside-AOI pixels. This is an observation layer, **not** a six-class classification.

## 3. Map products (Task 26)

- Published under `outputs/maps/PILOT-OBU-2018-DRY/` (not charged to the data ledger): Map A (observed dry-season surface water), Map B (observed surface water + six-panel supported-feature overview), Map C (Nigeria / Cross River State / Africa location reference, Natural Earth v5.1.2 public domain), each as 300 dpi PNG + PDF.
- GIS companions: `observed_dry_surface_water_20m.tif` (Task 24 pixels unchanged, legend palette added), `map_B_feature_overview_20m.tif` (6 bands, values identical to sources), `PILOT-OBU-2018-DRY_aoi_boundary.geojson`, `observed_dry_surface_water_area_statistics.csv`, `map_B_feature_summary_statistics.csv`, `map_products_manifest.json` (19/19 post-write checks pass; 45/45 input checks pass).
- Map A/B legends match the raster codes exactly; statistics equal the Task 24 CSV and the raster; Map C carries no surface-water data. Maps A and B are labelled observed / context only - **not a classification**; no ecosystem labels, reference samples, accuracy values or national results.

## 4. Classification readiness (Task 25 assessment)

- `fit_permitted = false`. No class is claimable from current evidence.
- Reference register: **0 rows**; minimums (>= 30 train / >= 15 validation per claimed class, spatially separated with a buffer) unmet for all six classes.
- Per-class gaps: class 1 sub-pixel channels + missing network context; classes 2/3 need structure evidence for the origin split; class 4 mixed water-vegetation pixels; class 5 sub-canopy water outside C-band capability (risk R9); class 6 unobservable without wet-season observations.
- No model was fitted and no classification raster was produced. The wet workflow stops at the verified observation stack; any wet-season classification attempt is a separate authorised task.

## 5. Resources and controls

| Item | State |
|---|---|
| Aggregate storage ledger | 480,352,344 of 260,000,000,000 bytes (0.18 %) - unchanged by Task 26 (map outputs under `outputs/` are not charged to the data ledger) |
| Per-cell guard | 20 GB per cell; single-job lock `data/single_job.lock` |
| openEO credits | 0 used of 500; no jobs submitted; comparison route abandoned; no acquisition or billing work in Task 26 |
| Credentials | Present only in gitignored `.env`; never printed or committed |
| Git | Code, tests, docs, Natural Earth extracts and map outputs only; `data/` and `.env` ignored |

## 6. Test state

- Full suite: **448 tests OK, 5 matplotlib/render skips** (system Python 3.12) - 411 pre-Task-26 + 37 added in Task 26 (19 wet workflow, 18 map products). The map render/rebuild test skips where matplotlib is absent.
- Project venv (Python 3.10): the 37 new tests OK (18 map products including the render/rebuild witness + 19 wet workflow). The pre-existing RTC engine-version pin test fails in the venv only because `sarsen`/`xarray-sentinel` are not installed there (environment, not code).

## 7. Open items and next actions

1. **Researcher:** manually download the 11 registered wet-season products into `data/downloads/PILOT-OBU-2018-WET/<item_id>/` following the register; then run `python -m pilot.processing.wet_workflow --run` (equivalently `python -m pilot.acquisition.manual_ingest --verify` then `--stage`). The workflow refuses while fewer than 11 products verify, stages AOI-clipped subsets only, reuses the verified dry-season DEM unchanged and stops at the verified wet-season stack.
2. **Researcher:** start the independent reference-sample campaign using the workflow document and header-only template; no samples may be model-derived.
3. **Later authorised task:** after the wet-season stack exists, re-run the readiness assessment and decide separately on any wet-season classification work.
4. **Before any fit:** wet window verified, >= 2 classes meeting the reference minimums, and remaining structural gaps (origin split, sub-canopy water) addressed or explicitly scoped out.
5. No national, LOK or NGU acquisition until the pilot gates pass.
