# Progress report - Nigeria freshwater dynamics 2018-2025

**As of:** 2026-12-23 (Task 28)
**Repository:** `001lowizi/nigeria-freshwater-dynamics-2018-2025` (branch `main`)
**Current scope:** first freshwater research maps for `PILOT-OBU-2018-DRY` and the executed (stopped) direct CDSE openEO wet-season run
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
| Direct CDSE openEO wet-season workflow (Task 27) | Complete - **implemented, 33 offline tests, 16/16 read-only preflight gates; 0 remote jobs submitted, 0 credits** | `docs/reports/task27_openeo_wet_workflow.md`, `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json`, `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` |
| Executed direct openEO wet-season run (Task 28) | **STOPPED on export validation** - approved command run verbatim; 2 S2 jobs `finished` at CDSE, both exports rejected (grid mismatch); `s1_stack` never started; **0/38 rasters, no wet stack manifest** | `docs/reports/task28_wet_season_execution_stop.md`, `data/openeo/PILOT-OBU-2018-WET/state.json` (gitignored) |
| Wet-season download and local ingestion | **Waiting on researcher** (manual download of 11 products) | `docs/datasets/task25_PILOT-OBU-2018-WET_manual_download_register.md`, `docs/datasets/task26_PILOT-OBU-2018-WET_wet_workflow_plan.json` |
| Independent reference-sample collection | **Not started** - workflow and header-only template ready; 0 samples | `docs/reports/task25_reference_sample_collection_workflow.md` |
| Wet-season processing | **Run attempted and STOPPED (Task 28)** - local manual route still prepared, not run (0/11 downloaded); direct openEO route executed but S2 export rejected by the frozen grid contract, 0/38 rasters | `docs/reports/task28_wet_season_execution_stop.md`, `docs/reports/task27_openeo_wet_workflow.md` |
| Wet-season classification fit | **Not authorised / not ready** | `docs/reports/task25_classification_readiness_assessment.md` |

## 2. Pilot observations

| Window | Cell | Products | State |
|---|---|---|---|
| Dry 2018-01-01..2018-03-31 | `PILOT-OBU-2018-DRY` | Acquired, RTC'd and stacked (12/12 outputs SHA-256 verified) | Complete; frozen 437x575 grid, EPSG:6933, 20 m, AOI 251,275 px |
| Wet 2018-07-01..2018-10-31 | `PILOT-OBU-2018-WET` | 11 registered (10 Sentinel-1 core looks ascending R030 + 1 Sentinel-2 fallback), 0 verified locally; direct openEO run executed 2026-12-23 and **stopped** after 2 rejected S2 exports | **Blocked** - export rejected by frozen grid contract; researcher decision required |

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

## 5. Wet-season direct openEO workflow (Task 27)

- `pilot/processing/openeo_wet_workflow.py` implements the alternative direct CDSE openEO route for the same 11 pinned wet-season products: `--plan`, `--status`, `--preflight [--remote]`, `--run [--approve-remote]`.
- Five steps: `preflight`, `s2_fallback` (SENTINEL2_L2A, 2018-10-27, 8 AOI-clipped bands), `s1_stack` (SENTINEL1_GRD, 10 ascending R030 looks, VV/VH), `validate_exports`, `assemble` (38 frozen-layout rasters + stack manifest). Two sequential remote batch jobs, at most one active at a time; only AOI-clipped derived GeoTIFFs leave the backend.
- `--run` refuses before any remote call without `--approve-remote`, naming exactly `POST /jobs`, `POST /jobs/{job_id}/results` and `GET /jobs/{job_id}/results`. Persistent state, job ids, per-step logs, export validation/quarantine and resume without duplicate jobs are implemented and tested with a stub adapter.
- Read-only remote preflight on 2026-12-22 passed **16/16 gates** (9 offline + 7 remote; backend `GET /jobs` total 0, active 0; both graphs valid via non-submitting `POST /validation`; 147 processes; GTiff supported; 11 STAC items verified). **No job was created, 0 credits used, no wet stack or stack manifest exists.**
- The wet stack manifest `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` is written only by a real `assemble` after accepted exports; it is intentionally absent.
- Backend differences (single accepted-SCL fraction replicated across bands, backend S2 scaling, backend `sar_backscatter` with `COPERNICUS_30` not byte-identical to local `sarsen`/GLO-30 RTC, lattice alignment unverified until a real job runs) are recorded as explicit limitations. The S2 usable-observation floor remains unmet (1 acquisition / 1 bin, 57.97 % cloud) and is report-only; no wet classification is included.

## 5a. Executed openEO run - stopped (Task 28, 2026-12-23)

- The researcher-approved command `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote` was executed **exactly as written**. Preflight passed (9/9 offline gates).
- Two sequential `s2_fallback` jobs were created and both reached `finished` at CDSE: `j-26122306273047e48d56bcd259ee186e` (attempt 1) and `j-26122306290040b4b1c2bb9a7aefb70f` (attempt 2), same graph SHA-256 `b3d22b2bb832a276`. **No `s1_stack` job was ever created** (backend: total 2, active 0 after the run).
- Both exports (3,206,963 bytes each, byte-identical SHA-256 `8800b838…`) were **rejected by the frozen grid contract**: `shape (576, 438) != frozen (575, 437); transform [...] != frozen [20, 0, 799360, 0, -20, 779980]` - origin offset 14.61 m east / 14.50 m north (0.73 px), because backend `resample_spatial(..., align="upper-left")` anchors to the reprojected native MGRS extent, which does not contain the frozen lattice origin. Quarantined under `data/openeo/.../exports/s2_fallback/attempt_{1,2}_rejected/`.
- A second, independent violation would have rejected any grid-aligned export next: reflectance arrives as unscaled L2A DN (87..10800) instead of physical `[-0.5, 2.0]`.
- Resume verified: re-running the command raises `RemoteJobFailed: ... exhausted 2 attempt(s)` after a read-only `GET /jobs` - **no third job created**.
- Outcome: **0/38 rasters**, `data/processed/PILOT-OBU-2018-WET/` absent, `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` absent, `validate_exports`/`assemble` pending. Dry outputs unchanged (143/143 baseline, 12/12 dry stack), ledger unchanged at 480,352,344 bytes, no credentials printed or staged. Full evidence: [Task 28 report](task28_wet_season_execution_stop.md).

## 5b. OpenEO export repair - revised graph, not re-run (Task 29, 2026-12-23)

- Diagnosis from the Task 28 backend log: every S2 `load_collection` anchors its layout on the reprojected WGS84 AOI north-west corner `(799365.3857125767, 779974.5040824267)`; `resample_spatial(..., align="upper-left")` keeps that origin, so `filter_bbox` to the frozen extent must snap outward by one pixel west and north -> 438x576 at `(799345.3857125767, 779994.5040824267)`. Scaling: the pinned product's `MTD_MSIL2A.xml` (SHA-256 `c78fdd25...`) gives PB 05.00, `BOA_QUANTIFICATION_VALUE = 10000`, `BOA_ADD_OFFSET = -1000` for bands 0..12 -> `rho = (DN - 1000) / 10000` (the STAC `raster:bands` scale 0.0001 / offset 0 is a simplification that disagrees).
- Revised S2 graph (SHA-256 `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd`, 19 nodes; was `b3d22b2b...`, 18 nodes): all four S2 loads request the frozen extent in EPSG:6933 (`west 799360, south 768480, east 808100, north 779980`) so the layout origin is exactly the frozen origin; `resample_spatial(6933, 20, average|near, align="upper-left")` and the exact `filter_bbox` are kept; one new `apply` node `s2_reflectance_scaled` over `merge_reflectance` applies `add(x, -1000)` -> `divide(x, 10000)` to the six reflectance bands only. SCL (nearest, unscaled) and valid_fraction (averaged, unchanged callback) bypass it. S1 graph unchanged (`da5279110b5fc460`).
- The first formulation (top-level `add`/`divide` nodes) failed the CDSE non-submitting `POST /validation` dry run with `Exception('Datatype unknown.')`; six formulations were probed through `POST /validation` only and the `apply` callback was chosen (also valid: `linear_scale_range`; invalid: any cube-level `add`/`divide`).
- Validation: `validate_s2_export` keeps the `[-0.5, 2.0]` range check (raw DN rejected) and adds the metadata-derived offset-corrected envelope `[-0.15, 1.05]` (correct scene range `[-0.0913, 0.98]`; divide-only max 1.08 and sign-flipped max 1.18 rejected) and records the scaling provenance. Both real Task 28 rejected exports and both failure modes are reproduced as rejection tests.
- Verifications (offline / read-only only): workflow test module **40 OK** (33 prior + 7 new); full suite **488 OK / 5 skipped**; read-only remote preflight **16/16 gates** (both graphs valid via non-submitting `POST /validation`, `jobs_created = 0`); `GET /jobs` before and after identical (**total 2, active 0**, both Task 28 jobs); dry outputs **143/143** baseline and **12/12** Task 22 outputs unchanged; ledger 480,352,344 bytes unchanged; secret scan clean; state unchanged (`s2_fallback failed, attempts 2`, `active_job null`).
- **No remote job was created, no export downloaded, nothing assembled.** Exact grid alignment remains unverified until an approved job runs; a new explicit researcher approval is required and the exhausted counter (2/2) means the next approved command must pass `--max-attempts 3`. Full evidence: [Task 29 report](task29_wet_season_export_fix.md).

## 5c. OpenEO execution - S2 accepted on the frozen grid, S1 stopped on the frozen-grid transform (Task 30, 2026-12-25)

- Executed the researcher-authorised command exactly once from HEAD `92f7a3f` (clean tree, approved graph hashes confirmed: S2 `5112f2eb...`, S1 `da527911...`): `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 3`. Outcome: **STOPPED at `s1_stack`** - **Sentinel-2 gate PASSED**, **Sentinel-1 gate FAILED**; 0 of 38 wet rasters assembled, no wet stack, no stack manifest.
- **Sentinel-2 attempt 3 accepted** (job `j-2612250112184b6db863a1b43455f48f`, graph `5112f2eb7aa933e7`): export `exports/s2_fallback/attempt_3/openEO_2018-10-27Z.tif` (3,689,601 B, sha256 `943a00f1...`) re-read with rasterio: **EPSG:6933, 437 x 575, transform `(20, 0, 799360, 0, -20, 779980)`**, bounds `(799360, 768480, 808100, 779980)`, bands B02/B03/B04/B08/B11/B12/SCL/valid_fraction (float32, nodata NaN, 0 NaNs). Reflectance `[-0.0913 (B12), 0.98 (B02)]`; recovered DN `rho*10000+1000` is integer-valued over **87..10800** - the metadata formula `(DN - 1000) / 10000` is empirically confirmed. SCL integer codes 2..10; valid_fraction [0, 1] (15 levels); accepted SCL fraction 0.2297; provenance `validation.json` + `job-results.json` (MTD sha256 `c78fdd25...`). Backend log: layout `Extent(799360.0, 767180.0, 809600.0, 779980.0)` -> written `Extent(799360.0, 768480.0, 808100.0, 779980.0), GridBounds(0,0,436,574)`. **Both Task 28 failures are fixed and empirically confirmed for Sentinel-2.**
- **Sentinel-1 rejected on all 3 attempts** (jobs `j-261225011355453fbfe5baacac9010eb`, `j-2612250116124befb7cfa5603f8876ce`, `j-2612250118184721b25dd9c6ad08150c`, graph `da5279110b5fc460`): ten pinned dates 2018-07-06..2018-10-22, VV/VH float32, nodata NaN, CRS EPSG:6933, 437 x 575, but transform **`(20, 0, 799365.3857125767, 0, -20, 779974.5040824267)`** (bounds `(799365.3857125767, 768474.5040824267, 808105.3857125767, 779974.5040824267)`; +5.3857 m east, -5.4959 m south of the frozen lattice). Backend log: layout anchored at the reprojected WGS84 AOI NW corner `Extent(799365.3857125767, 767174.5040824267, 809605.3857125767, 779974.5040824267)` -> written at the same shifted origin. Cause: the single S1 `load_collection` (`load_s1_grd`) still requests the WGS84 AOI extent (left out of scope in Task 29); the S2 result proves the remedy. Attempts byte-identical; exports quarantined in `exports/s1_stack/attempt_{1,2,3}_rejected/`.
- Job accounting: `GET /jobs` before 2 (Task 28) / 0 active; after **6 total / 0 active** (2 Task 28 + 1 S2 + 3 S1), all finished. `--max-attempts 3` is a per-step budget, so the deterministic S1 rejection was retried 3 times by the existing retry loop. Attempt history preserved and appended; `active_job = null`; `validate_exports`/`assemble` remain pending.
- Integrity: dry outputs **143/143** baseline files unchanged (678,848,152 B); ledger 480,352,344 B unchanged; no lock; no wet stack/manifest; credentials never printed, pre-signed URLs not copied into tracked files; secret scan clean. Full evidence: [Task 30 report](task30_wet_season_execution.md).

## 6. Resources and controls

| Item | State |
|---|---|
| Aggregate storage ledger | 480,352,344 of 260,000,000,000 bytes (0.18 %) - unchanged by Tasks 26-30 (rejected and accepted openEO exports sit in gitignored `data/openeo/`, outside the ledger) |
| Per-cell guard | 20 GB per cell; single-job lock `data/single_job.lock` (absent; no active job) |
| openEO credits | 6 batch jobs submitted and finished in total: 2 S2 on 2026-12-23 (Task 28, rejected), 1 S2 + 3 S1 on 2026-12-25 (Task 30, researcher-approved via the exact command with `--max-attempts 3`); the S1 step was submitted for the first time (3 identical attempts, all rejected on transform); no billing investigation or cost estimation |
| Credentials | Present only in gitignored `.env`; never printed or committed; openEO auth uses the local OIDC refresh-token cache |
| Git | Code, tests, docs, Natural Earth extracts and map outputs only; `data/` and `.env` ignored; `outputs/` tracked |

## 7. Test state

- Full suite after Task 30: **488 tests OK / 5 skipped** (293 s; identical to the Task 29 baseline - code and graphs were not edited in Task 30; `tests/test_openeo_wet_workflow.py` 40 tests).
- Project venv (Python 3.10): `test_openeo_wet_workflow` 40 tests pass under the venv as well (Task 29 verification); the Task 30 remote run used the venv with the cached OIDC session. The pre-existing RTC engine-version pin test fails in the venv only because `sarsen`/`xarray-sentinel` are not installed there (environment, not code).

## 8. Open items and next actions

1. **Researcher (blocking decision after Task 30):** the approved run confirmed the Task 29 S2 fix empirically - the accepted export is EPSG:6933, 437 x 575, transform `(20, 0, 799360, 0, -20, 779980)`, with reflectance `[-0.0913, 0.98]` equal to `(DN - 1000) / 10000` - but the Sentinel-1 export was rejected on the frozen-grid transform on 3 attempts (origin `(799365.3857125767, 779974.5040824267)`, +5.39 m east / 5.50 m south) because `build_s1_graph()` still requests the WGS84 AOI extent. **No wet stack exists and 0/38 rasters were assembled.** Recommended next task: apply the same frozen-extent-in-EPSG:6933 fix to `load_s1_grd` (changes the S1 graph SHA-256 `da527911...`), update audit/tests/plan/preflight and pass the non-submitting `POST /validation`, then approve a resume run with a higher S1 budget (e.g. `..\\.venv\\Scripts\\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 4`; the accepted S2 step is re-validated and re-hashed without a new S2 job; the S1 counter stands at 3/3 and is not reset). Nothing may re-run before that approval.
2. **Researcher:** the manual route remains available independently: download the 11 registered products into `data/downloads/PILOT-OBU-2018-WET/<item_id>/` and run `python -m pilot.processing.wet_workflow --run`.
3. **Researcher:** start the independent reference-sample campaign using the workflow document and header-only template; no samples may be model-derived.
4. **Later authorised task:** after a wet-season stack exists (and, if both routes are run, a separate decision on any route comparison), re-run the readiness assessment and decide separately on any wet-season classification work.
5. **Before any fit:** wet window verified, >= 2 classes meeting the reference minimums, and remaining structural gaps (origin split, sub-canopy water) addressed or explicitly scoped out.
6. No national, LOK or NGU acquisition until the pilot gates pass.
