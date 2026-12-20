# Progress report - Nigeria freshwater dynamics 2018-2025

**As of:** 2026-12-19 (Task 25)
**Repository:** `001lowizi/nigeria-freshwater-dynamics-2018-2025` (branch `main`)
**Current scope:** `PILOT-OBU-2018-WET` wet-season preparation and independent reference sampling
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
| Wet-season download and local ingestion | **Waiting on researcher** (manual download of 11 products) | `docs/datasets/task25_PILOT-OBU-2018-WET_manual_download_register.md` |
| Independent reference-sample collection | **Not started** - workflow and header-only template ready; 0 samples | `docs/reports/task25_reference_sample_collection_workflow.md` |
| Wet-season processing / classification fit | **Not authorised / not ready** | `docs/reports/task25_classification_readiness_assessment.md` |

## 2. Pilot observations

| Window | Cell | Products | State |
|---|---|---|---|
| Dry 2018-01-01..2018-03-31 | `PILOT-OBU-2018-DRY` | Acquired, RTC'd and stacked (12/12 outputs SHA-256 verified) | Complete; frozen 437x575 grid, EPSG:6933, 20 m, AOI 251,275 px |
| Wet 2018-07-01..2018-10-31 | `PILOT-OBU-2018-WET` | 11 registered (10 Sentinel-1 core looks ascending R030 + 1 Sentinel-2 fallback), 0 verified locally | Missing - manual download required |

- Wet-season Sentinel-2 availability: 23 candidates, **0 at or below the 40 % cloud planning limit**; lowest 57.97 % (2018-10-27) registered as an evidence-only fallback.
- Permanence needs at least **2 distinct seasons** (frozen `MIN_DISTINCT_SEASONS = 2`); with the wet window absent it stays `INSUFFICIENT`.

## 3. Classification readiness (Task 25 assessment)

- `fit_permitted = false`. No class is claimable from current evidence.
- Reference register: **0 rows**; minimums (>= 30 train / >= 15 validation per claimed class, spatially separated with a buffer) unmet for all six classes.
- Per-class gaps: class 1 sub-pixel channels + missing network context; classes 2/3 need structure evidence for the origin split; class 4 mixed water-vegetation pixels; class 5 sub-canopy water outside C-band capability (risk R9); class 6 unobservable without wet-season observations.
- No model was fitted and no classification raster was produced.

## 4. Resources and controls

| Item | State |
|---|---|
| Aggregate storage ledger | 480,352,344 of 260,000,000,000 bytes (0.18 %) |
| Per-cell guard | 20 GB per cell; single-job lock `data/single_job.lock` |
| openEO credits | 0 used of 500; no jobs submitted; comparison route abandoned |
| Credentials | Present only in gitignored `.env`; never printed or committed |
| Git | Code, tests and docs only; `data/` and `.env` ignored |

## 5. Test state

- Full suite: **411 tests OK, 4 matplotlib skips** (system Python 3.12) - 319 pre-Task-25 + 92 added in Task 25 (24 inventory, 26 manual ingestion, 27 reference register, 15 readiness).
- The project venv (Python 3.10) lacks `sarsen`/`xarray-sentinel`, so the pre-existing RTC engine-version pin test fails there only (environment, not code).

## 6. Open items and next actions

1. **Researcher:** manually download the 11 registered wet-season products into `data/downloads/PILOT-OBU-2018-WET/<item_id>/` following the register; then run `python -m pilot.acquisition.manual_ingest --verify` (expects `verified`, zero problems) and `--stage` (AOI clip only); delete raw downloads after staging.
2. **Researcher:** start the independent reference-sample campaign using the workflow document and header-only template; no samples may be model-derived.
3. **Later authorised task:** process the staged wet-season observations on the frozen grid and re-run the readiness assessment.
4. **Before any fit:** wet window verified, >= 2 classes meeting the reference minimums, and remaining structural gaps (origin split, sub-canopy water) addressed or explicitly scoped out.
5. No national, LOK or NGU acquisition until the pilot gates pass.
