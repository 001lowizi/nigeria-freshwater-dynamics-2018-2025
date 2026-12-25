# Task 27 - Direct CDSE openEO Wet-Season Processing Workflow

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018-2025)
**Cell:** `PILOT-OBU-2018-WET` (wet-season window 2018-07-01 .. 2018-10-31, inclusive)
**Date:** 2026-12-22
**Status:** Workflow implemented, offline-tested, read-only remote-preflighted and - after
later tasks - **executed successfully in Task 35**: all ten sequential single-date Sentinel-1
jobs were accepted on attempt 1, the accepted Sentinel-2 export was reused without a new job,
the ten-date aggregate gate passed, and the **38-output wet-season observation stack and
stack manifest were assembled** (`docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json`).
**No classifier was fitted and no wet-season classification exists.** The sections below
retain the Task 27 starting record; see the update history and section 11 for the current
state.

Machine-readable companions:

| Artefact | Path | State |
|---|---|---|
| Workflow plan | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` | written by `--plan --plan-out` (Task 34: 14 steps, 11 remote, per-date register) |
| Preflight report | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` | written by `--preflight --remote --preflight-out` (Task 27 initial: 16/16 gates; Task 34: 17/17 gates; Task 35 refreshed read-only preflight: 17/17 gates at `2026-12-25T19:25:04Z`) |
| Wet stack manifest | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` | **written by the Task 35 real `assemble`**: 110,165 B, sha256 `ff285ff1...`, 38 outputs |
| Module | `pilot/processing/openeo_wet_workflow.py` | unchanged since Task 34 |
| Tests | `tests/test_openeo_wet_workflow.py` | 53 tests, offline stub backend |

> **Update history (this document describes the Task 27 starting implementation; later
> tasks superseded parts of it, see section 10 and section 11):** Task 29 fixed the S2
> scaling/validity graph; Task 31 changed the S1 load extent to the frozen EPSG:6933 extent
> (S1 graph sha256 `b017629c...`); Task 34 replaced the single 10-date `s1_stack` remote step
> with ten sequential single-date S1 jobs (`s1_20180706` .. `s1_20181022`) with per-date
> state, validation, quarantine and resume, preserving the legacy `s1_stack` record
> read-only; **Task 35 executed the Task 34 workflow successfully**: ten S1 jobs accepted on
> attempt 1, S2 reused, aggregate gate passed, 38/38 wet outputs and the stack manifest
> assembled, no classifier fitted. **Current** state after Task 35: wet observation stack
> complete (manifest sha256 `ff285ff1...`), legacy `s1_stack` record preserved, no wet
> classification. Authoritative details:
> [Task 35 report](task35_wet_season_execution_and_assembly.md),
> [Task 34 report](task34_sequential_per_date_s1_openeo_implementation.md),
> [Task 33 report](task33_s1_backend_failure_diagnosis_and_low_memory_design.md),
> [Task 31 report](task31_s1_frozen_grid_repair.md).

---

## 1. Starting state and scope

| Check | Result |
|---|---|
| Repository | `001lowizi/nigeria-freshwater-dynamics-2018-2025`, branch `main` |
| HEAD at task start | `7498713` ("Produce the first freshwater research maps and prepare the wet-season processing workflow (Task 26)") = `origin/main` |
| Dry-season outputs unchanged | **12/12** Task 22 dry stack outputs match the committed manifest SHA-256; the full pre-task baseline of **143/143** tracked data/output files is byte-identical after the work |
| Frozen grid | EPSG:6933, 437 x 575 px, 20 m, transform `[20, 0, 799360, 0, -20, 779980]`, extent `(799360, 768480, 808100, 779980)`, AOI 251,275 px = 100.51 km2 |
| Frozen window | 2018-07-01 .. 2018-10-31 inclusive (openEO interval `["2018-07-01", "2018-11-01"]`) |
| Six-class legend | unchanged; no class label, accuracy figure or classification raster produced |
| Local Task 26 workflow | `pilot/processing/wet_workflow.py` left intact as the alternative manual-download route |
| Aggregate storage ledger | 480,352,344 of 260,000,000,000 bytes, unchanged |
| Remote state | `data/openeo/` absent, `data/single_job.lock` absent, `data/processed/PILOT-OBU-2018-WET/` absent, backend `GET /jobs` total = 0, active = 0 |

Task 27 adds the **direct CDSE openEO route** as an alternative to the Task 25/26 manual
download of 13 GB of Sentinel products. It processes the same 11 frozen products remotely
and exports only AOI-clipped derived GeoTIFFs on the frozen lattice. It does not revive the
abandoned Task 23 paired-route comparison, performs no billing investigation or cost
estimation, and changes no grid, window, quality mask, feature definition, legend or
methodology.

---

## 2. Deliverables

- `pilot/processing/openeo_wet_workflow.py` - lazy `openeo` import, plan/status/preflight/run
  CLI, pinned product identity checks, deterministic process graphs, remote adapter, export
  validation, resumable state machine, frozen-layout assembly, manifest writer and
  classification/mapping compatibility check.
- `tests/test_openeo_wet_workflow.py` - 33 offline tests using a stub adapter and a temporary
  repository fixture (no network, no real `data/` writes): product pins and substitution
  refusal, graph structure/hashes, export validation (S2/S1 grid, bands, ranges, dates,
  STAC asset size/checksum, extra files), offline and remote preflight paths, approval
  refusal with zero side effects, end-to-end stub run, 38-output raster semantics, manifest
  provenance, idempotent rerun, pending/created job resume without duplicate jobs, adoption
  of an active job by description marker, foreign active job refusal, local lock refusal,
  remote job error retry, export rejection quarantine/retry/tamper detection, attempt budget
  exhaustion, error redaction and CLI modes.
- `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` - deterministic 5-step plan.
- `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` - offline + read-only
  remote preflight evidence (16/16 gates pass, `jobs_created = 0`,
  `submission_performed = false`).

Commands (run from the repository root; `--plan`, `--status` and offline `--preflight`
need only the system Python; `--remote` preflight and `--run` need the project venv with
`openeo 0.55.1`):

```text
python -m pilot.processing.openeo_wet_workflow --plan
python -m pilot.processing.openeo_wet_workflow --status
python -m pilot.processing.openeo_wet_workflow --preflight
..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --preflight --remote
..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote
```

`--run` without `--approve-remote` exits with code 2 and a `REFUSED:` message naming the
exact billable operations, before any network call, state write, lock or output.

---

## 3. Workflow plan and state machine

The plan has five ordered steps; only `s2_fallback` and `s1_stack` are remote batch jobs,
run sequentially with **at most one active remote job** at a time.

| Order | Step | Kind | Depends on | Outputs |
|---|---|---|---|---|
| 1 | `preflight` | local + optional read-only remote | - | `data/openeo/PILOT-OBU-2018-WET/preflight.json` (not written by default CLI preflight) |
| 2 | `s2_fallback` | remote job (requires `--approve-remote`) | `preflight` | `data/openeo/PILOT-OBU-2018-WET/exports/s2_fallback/attempt_<n>/` |
| 3 | `s1_stack` | remote job (requires `--approve-remote`) | `s2_fallback` | `data/openeo/PILOT-OBU-2018-WET/exports/s1_stack/attempt_<n>/` |
| 4 | `validate_exports` | local | `s2_fallback`, `s1_stack` | `data/openeo/PILOT-OBU-2018-WET/validation.json` |
| 5 | `assemble` | local | `validate_exports` | 38 rasters under `data/processed/PILOT-OBU-2018-WET/` + `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` |

The workflow stops at the verified wet-season observation stack. Classification is not a
step; `pilot/classification/features.py` remains dry-season pinned.

Controls and persistence:

- **Approval gate:** `BILLABLE_OPERATIONS` is fixed to `POST /jobs`,
  `POST /jobs/{job_id}/results` and `GET /jobs/{job_id}/results`. Read-only account, job
  list, collection/process/format metadata, STAC item and non-submitting `POST /validation`
  checks are listed separately as non-billable.
- **Single active job:** enforced by `state["active_job"]`, the `SingleJobLock` at
  `data/single_job.lock`, and a remote `GET /jobs` active-status check before any
  `POST /jobs`. A foreign active job aborts the run before any job is created.
- **Persistent state:** `data/openeo/PILOT-OBU-2018-WET/state.json` records per-step status,
  attempt count, job id/title/description marker (`task27:<cell>:<step>:<sha16>`), accepted
  directory and validation, job history, remote operations, and an append-only history.
  Per-step logs are under `data/openeo/PILOT-OBU-2018-WET/logs/<step>_attempt_<n>.log`.
- **Resume and retry:** an interrupted run leaves state saved. On rerun, a saved job id is
  verified against `GET /jobs` by its description marker and adopted without creating a new
  job; a created-but-not-started job is started without re-posting creation; a still-active
  job is polled to completion; a remote `error`/`canceled` job is retried up to
  `--max-attempts` (default 2); `--max-wait-seconds 0` waits until terminal and a positive
  timeout raises `JobPendingError` (CLI exit code 3) after saving state.
- **Export acceptance:** every download is validated (file count, exact frozen grid, CRS,
  transform, band names/count, dtypes, value ranges, pinned dates, STAC asset size and
  checksum) before acceptance. A rejected attempt is quarantined as `attempt_<n>_rejected`;
  nothing is assembled. `validate_exports` re-validates and re-hashes both accepted
  directories before assembly.
- **Secrets:** OIDC authentication uses the existing local token cache with bounded device
  fallback (5 s) and captured stdout/stderr; adapter errors and logs are redacted, and no
  credential value is printed or written.
- **Storage:** assembly writes through the existing per-cell guard, aggregate ledger and
  empty staging directory `data/interim/PILOT-OBU-2018-WET/`, using the same
  `pipeline._write_raster` / `_write_optical_rasters` helpers as the dry stack.

---

## 4. Pinned products and remote process graphs

### 4.1 Products

The 11 products from the Task 25 register are pinned in the module (not re-typed by the
operator): 10 Sentinel-1A IW GRDH ascending R030 looks (`S1_20180706` ... `S1_20181022`,
anchor `S1_20180904`, absolute orbits 22677-24252, processing version `01.00`) and the one
Sentinel-2A fallback scene `S2A_MSIL2A_20181027T094101_N0500_R036_T32NMM_20230705T032459`
(UUID `d8c3aadf-57f0-4678-afbe-b455b9d71564`, 549,835,277 bytes, 57.97 % cloud, descending
R036, tile T32NMM, `S2MSI2A`, processing version `05.00`).

`verify_register_products` compares item id, sensor, product name, product UUID, platform,
acquisition date, orbit state, relative orbit, processing version, tile, polarisations,
cloud cover, expected total bytes and anchor flag against
`manual_ingest.required_products`. Any drift, substitution, extra or missing product raises
`ProductMismatchError` before a graph is built. The plan records the pins and the
substitution rule.

### 4.2 Graph A - `s2_fallback` (SENTINEL2_L2A)

- One collection load pinned to `2018-10-27` (temporal extent `["2018-10-27", "2018-10-28"]`),
  AOI WGS 84 bounds `{west: 8.284757, south: 6.034714, east: 8.375235, north: 6.125283}`,
  and properties `platform=sentinel-2a`, `sat:orbit_state=descending`,
  `sat:relative_orbit=36`, `product:type=S2MSI2A`, `grid:code=MGRS-32NMM`,
  `processing:version=05.00`.
- Four parallel loads/branches: reflectance B02/B03/B04/B08 averaged to 20 m; reflectance
  B11/B12 averaged to 20 m; SCL nearest-neighbour; SCL converted to an accepted-SCL valid
  fraction (1.0 accepted, 0.0 rejected for `optical.REJECT_SCL` plus null code 255).
- Each branch is reprojected to EPSG:6933 at 20 m with `align="upper-left"` and clipped by
  `filter_bbox` to the exact frozen extent, then merged into 8 bands (`B02`, `B03`, `B04`,
  `B08`, `B11`, `B12`, `SCL`, `valid_fraction`) and saved as GTiff (`save_result_s2`).
- Result node: `save_result_s2`. Expected export: one 8-band AOI-clipped GTiff for
  2018-10-27. Canonical graph SHA-256:
  `b3d22b2bb832a2765c4d54605bfd28f0f31d6c7283beef6b0af9fbe7744c05c9`.

### 4.3 Graph B - `s1_stack` (SENTINEL1_GRD)

- One collection load pinned to `["2018-07-01", "2018-11-01"]`, the same AOI WGS 84 bounds,
  bands `["VV", "VH"]`, and properties `platform=sentinel-1a`, `sat:orbit_state=ascending`,
  `sat:relative_orbit=30`, `sar:instrument_mode=IW`, `product:type=IW_GRDH_1S`,
  `processing:version=01.00`.
- `sar_backscatter(coefficient="gamma0-terrain", elevation_model="COPERNICUS_30",
  noise_removal=True)`, bilinear `resample_spatial` to 20 m EPSG:6933 with
  `align="upper-left"`, exact frozen-extent `filter_bbox`, then `save_result` as GTiff
  (`save_result_s1`): one 2-band file per pinned look (10 dates).
- Result node: `save_result_s1`. Expected export: 10 AOI-clipped 2-band GTiffs
  (`VV`, `VH`). Canonical graph SHA-256:
  `da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc`.

Both graphs are deterministic (identical canonical SHA-256 on every build) and are audited
by `graph_audit` (pinned collections, dates, properties, AOI, grid, clip extent, bands,
result nodes, process ids). Only AOI-clipped derived rasters leave the backend; no full
Sentinel scene is downloaded.

---

## 5. Preflight results (2026-12-22)

Offline preflight: **9/9 gates pass**.

| Gate | Result | Evidence |
|---|---|---|
| `offline/register_pins` | PASS | 11 products (10 S1, 1 S2) match the frozen pins; substitution refused |
| `offline/frozen_grid_and_window` | PASS | 437 x 575 EPSG:6933 20 m, 251,275 AOI px, all pinned dates inside window |
| `offline/process_graphs` | PASS | both graphs deterministic, audited and matching the plan hashes |
| `offline/dry_outputs_unchanged` | PASS | 12/12 Task 22 dry outputs match the manifest SHA-256 |
| `offline/credentials_configured_names_only` | PASS | configured variable names only, no values read or returned |
| `offline/gitignore_rules` | PASS | `.env` and `data/` ignored, `outputs/` not ignored |
| `offline/storage_and_lock` | PASS | aggregate ledger 480,352,344 / 260,000,000,000 B, lock absent, no active job |
| `offline/approval_gate_self_test` | PASS | three billable operations require `--approve-remote`; refusal creates nothing |
| `offline/state_readable` | PASS | no state file yet; state path is `data/openeo/PILOT-OBU-2018-WET/state.json` |

Read-only remote preflight (project venv, cached OIDC refresh token, no job created):
**16/16 gates pass** (9 offline + 7 remote).

| Remote gate | Result | Evidence |
|---|---|---|
| `remote/remote_account` | PASS | authenticated; account field names `info`, `name`, `user_id` (no values logged) |
| `remote/remote_single_active_job` | PASS | backend `GET /jobs`: total jobs 0, active jobs 0; preflight created 0 |
| `remote/remote_collections` | PASS | `SENTINEL1_GRD` and `SENTINEL2_L2A` present with all required bands |
| `remote/remote_processes` | PASS | 147 processes; all 14 required process ids present |
| `remote/remote_file_formats` | PASS | GTiff is a supported output format |
| `remote/remote_graph_validation` | PASS | non-submitting `POST /validation`: both graphs valid, no errors, no job created |
| `remote/remote_stac_items` | PASS | all 11 pinned STAC items re-verified (identity, bbox coverage, assets) |

The remote preflight is read-only with respect to jobs: it calls `GET /me`, `GET /jobs`,
collection/process/file-format metadata, the 11 STAC items and non-submitting
`POST /validation`; it never calls `POST /jobs` or `POST /jobs/{id}/results`. The real
repository still has no `data/openeo/`, no `data/single_job.lock` and no wet processed
directory after preflight. Exact alignment of the backend GTiff export with the frozen
lattice cannot be proven by `POST /validation`; it is enforced when a real job's export is
validated (section 7), which is why remote execution is required before any output exists.

---

## 6. Wet stack assembly contract (implemented and stub-tested, not yet run on real data)

`assemble_wet_stack` consumes only the accepted, re-hashed exports and writes the same
frozen-layout observation stack as the local pipeline:

- **S2 (one acquisition, 2018-10-27):** SCL rounded to uint8; rejected classes
  `optical.REJECT_SCL` plus null 255; `valid_fraction` replicated across the six band keys;
  joint support `in_aoi & ~rejected & fraction >= 0.80` via `optical.joint_support`;
  reflectance masked to NaN outside joint support; indices NDWI/MNDWI/NDVI via
  `optical.compute_indices`; quality bands `SCL`, `dark_flag`, `joint_valid`, `in_aoi`.
- **S1 (10 looks):** linear VV/VH gamma nought masked where both bands are finite and > 0
  inside the AOI; single dB conversion `10*log10` once; quality bands `in_aoi`, `vv_valid`,
  `vh_valid`, `both_valid`.
- **Compositing:** `stack._composite` over half-month bins, executed twice for a determinism
  check; radar combined in linear power and converted to dB once; support rasters via
  `stack._support_counts`.
- **G7 and engineering diagnostic:** frozen `stack._support`, `_sufficient_mask`,
  `scoring.MIN_ACQUISITIONS`/`MIN_BINS`/`MAX_BINS`; per-pixel radar geometry validity;
  unfitted `engineering_water_class` (VV < -17 dB) diagnostic only, with class codes
  `0 unsupported`, `1 water`, `2 non_water`, `255 outside AOI` and nodata 255.
- **38 outputs:** 30 S1 per-look rasters (`S1_<YYYYMMDD>/{S1_gamma0_linear.tif,
  S1_gamma0_db.tif, S1_gamma0_quality.tif}`), 4 S2 per-date rasters
  (`S2_20181027/{S2_reflectance_20m.tif, S2_indices_20m.tif, S2_valid_fraction_20m.tif,
  S2_quality_20m.tif}`) and 4 top-level rasters (`S2_features_composite_20m.tif` 9 bands,
  `S1_gamma0_composite_db.tif` 2 bands `VV`/`VH`, `observation_support_20m.tif` 4 bands,
  `S1_engineering_water_class_20m.tif` 1 band).
- **Manifest:** `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` mirrors the dry
  stack schema (`schema_version`, `cell_id`, `stage = "observation_stack"`, `window`,
  `recipe` with frozen `target_grid`, `sources`, `observations`, `per_date`, `g7_assessment`,
  `qc`, `outputs`, `storage`, `limitations`). Every output record carries `name`, `path`,
  `bands`, `dtype`, `size_bytes`, `sha256`, `crs`, `transform`, `gcps_carried`; every
  per-date record carries item id, acquisition date, bin, identity, export outputs, job id
  and graph SHA-256. `g7_assessment.claims_made` is false for accuracy, validation,
  national and causal claims; the S2 usable-observation shortfall is a report-only flag.
- **Classification/mapping compatibility:** `WET_FEATURE_BANDS` mirrors the frozen
  `pilot.classification.features._FEATURE_BANDS` paths and band contracts for the wet cell.
  `verify_feature_compatibility()` calls the existing `_stack_grid`, `_verify_grid` and
  `_read_stack_outputs` with the wet mapping swapped in temporarily (restored in `finally`)
  and never calls the dry-pinned `build_feature_frame`. Stub tests confirm the wet stack
  passes these checks while `features._FEATURE_BANDS` remains dry-only and the dry outputs
  are byte-identical before and after.

---

## 7. Backend differences and limitations (recorded, not hidden)

- **Optical valid-footprint approximation:** the openEO route uses one accepted-SCL valid
  fraction per pixel (SCL nearest, validity mask averaged to 20 m) replicated across all six
  bands; there is no per-band `DN != 0` mask, and reprojection/resampling is done by the
  backend rather than the local chain.
- **Sentinel-2 scaling:** L2A reflectance scaling/offset and PB 05.00 handling are the
  backend collection's own; the local XML-derived scaling chain is not re-executed.
- **Sentinel-1 RTC:** backend `sar_backscatter(gamma0-terrain, COPERNICUS_30,
  noise_removal=True)` uses the backend implementation and `COPERNICUS_30` elevation model;
  it is not byte-identical to the local `sarsen` RTC chain with the Task 20 GLO-30 DEM, and
  its thermal-noise algorithm differs from the local per-pixel noise-removal note. The
  GLO-30 DEM deviation stays restricted to OBU; no new DEM is acquired.
- **Grid alignment unverified until a real job runs:** `POST /validation` cannot prove the
  export lattice; export validation rejects any dimension, CRS, transform or band-contract
  mismatch and nothing is assembled in that case.
- **G7 Sentinel-2 floor not met:** the only approved optical fallback (S2A 2018-10-27) is
  57.97 % cloudy; the wet window has 1 optical acquisition in 1 half-month bin, below the
  floor of 3 acquisitions and 2 bins. The floor remains report-only; no wet-season
  classification is fitted. Radar support (10 looks, 8 bins) meets the floor at cell level.
- **Engineering water class** is an unfitted diagnostic for route agreement only; it is not
  validated and is not filtered.
- **Non-claims:** one cell in one window; no accuracy, validation, national or causal claim;
  observed water is not a validated ecosystem classification; the six-class legend is
  unchanged; no labels or accuracy values were fabricated; Dynamic World is not used as
  ground truth.
- **No hard filesystem cap** exists on this host; repo-side guards only (per-cell guard,
  aggregate ledger, single-job lock).
- The Task 23 findings stand: `/jobs/{id}/estimate` returns 501 FeatureUnsupported and no
  documented per-job credit ceiling exists. No billing investigation, cost estimation or
  paired-route comparison was performed in Task 27.

---

## 8. Verification and tests

| Check | Result |
|---|---|
| `python -B -m unittest tests.test_openeo_wet_workflow -v` (system Python 3.12) | **33 tests OK** in 201.8 s |
| Full suite `python -B -m unittest discover -s tests -q` (system Python 3.12) | **481 tests OK, 5 skipped** - 448 pre-Task-27 + 33 new; skips are the pre-existing matplotlib/render skips |
| Project venv targeted tests | **70 tests OK** (`tests.test_openeo_wet_workflow` 33 + `tests.test_wet_workflow` 19 + `tests.test_map_products` 18) |
| Offline preflight on the real repository | 9/9 PASS, exit 0 |
| Read-only remote preflight on the real repository (project venv) | 16/16 PASS, exit 0, backend jobs total 0 / active 0, `jobs_created = 0`, `submission_performed = false` |
| `--run` without `--approve-remote` on the real repository | exit 2, `REFUSED:` names `POST /jobs`, `POST /jobs/{job_id}/results`, `GET /jobs/{job_id}/results`; no network call, state, lock or output written |
| Dry outputs unchanged | 12/12 Task 22 outputs and 143/143 baseline data/output files byte-identical |
| Ledger and locks | ledger 480,352,344 bytes unchanged; `data/single_job.lock`, `data/openeo/` and `data/processed/PILOT-OBU-2018-WET/` absent in the real repository |
| Secret scan | no credential values, tokens or `.env`/`data/` content in changed/tracked files; `.env` and `data/` remain gitignored |
| Line endings | new/updated Markdown, Python and JSON docs use LF |

The 33 tests cover: product pins and substitution/drift refusal, deterministic graph
structure and hashes, STAC item verification, S2/S1 export acceptance and every rejection
case (band count/names, CRS, transform, shape, date, ranges, SCL codes, fraction, extra
files, STAC size/checksum), offline and remote preflight success/failure paths, approval
refusal with zero side effects, a full stub end-to-end run producing all 38 rasters and the
manifest, raster semantics against the frozen quality masks/composites, G7 assessment and
provenance, feature compatibility and dry-output immutability, idempotent rerun, pending
and created-job resume without duplicate jobs, adoption of an active remote job by marker,
foreign active job refusal, local lock refusal, remote job error retry, rejected-export
quarantine and retry, tamper detection, exhausted attempt budget, sanitized error
redaction, and CLI plan/status/preflight/run outputs.

---

## 9. What remains blocked and the exact approval needed

**No wet-season processing, export, stack or classification exists yet.** The wet stack
manifest `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` is intentionally absent.

The next operation requires explicit researcher approval because it creates billable remote
batch jobs on the Copernicus Data Space Ecosystem openEO backend:

```text
..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote
```

Approving that command authorises exactly:

1. `POST /jobs` - create one batch job for `s2_fallback` (`SENTINEL2_L2A`, 2018-10-27,
   8 AOI-clipped bands) and, after it finishes and its export validates, one batch job for
   `s1_stack` (`SENTINEL1_GRD`, 10 pinned looks, VV/VH).
2. `POST /jobs/{job_id}/results` - start each created job (remote processing on CDSE).
3. `GET /jobs/{job_id}/results` - download each finished job's AOI-clipped derived GTiff
   export.

No full Sentinel scene is downloaded. After approval, the workflow validates each export,
re-validates and re-hashes accepted exports, assembles the 38-output frozen-layout wet stack
and writes the stack manifest. Any failure or pending job can be resumed with the same
command without creating duplicate jobs; rejected exports are quarantined and never
assembled.

Remaining scientific and operational limits after a successful run:

- The wet stack will be an observation stack only; no wet-season classification is
  authorised or fitted, and the six-class legend and reference-sample gap are unchanged.
- The S2 optical floor remains unmet (1 acquisition / 1 bin, 57.97 % cloud); permanence
  still needs at least two distinct seasons, so a wet-only stack cannot resolve it alone.
- Backend RTC/optical differences listed in section 7 remain; the direct openEO stack is
  not byte-identical to a local `sarsen`/GLO-30 stack and must be reported as such.
- The local manual-download route (`pilot/processing/wet_workflow.py`) remains available
  and unchanged; choosing between the two routes after seeing the openEO export is a
  separate decision.

---

## 10. Task 34 update - ten sequential single-date S1 jobs (implemented, not executed)

Task 34 implemented Option 2 of the Task 33 design. The sections above are kept as the
Task 27 historical record; the following points supersede them.

- **Remote steps:** `s2_fallback` (unchanged graph `5112f2eb...`) followed by ten
  first-class per-date S1 steps `s1_20180706`, `s1_20180718`, `s1_20180730`, `s1_20180811`,
  `s1_20180823`, `s1_20180904`, `s1_20180916`, `s1_20180928`, `s1_20181010`, `s1_20181022`,
  then local `validate_exports` and `assemble` (14 steps; 11 remote). Each per-date graph
  is the frozen five-node S1 chain with `load_s1_grd.temporal_extent = [day, day+1)` and is
  otherwise identical to the legacy graph (`S1_PROPERTIES`, VV/VH, frozen EPSG:6933
  extent, `sar_backscatter(gamma0-terrain, COPERNICUS_30, noise_removal=True)`, bilinear
  20 m resample, exact clip, GTiff). The ten graph SHA-256s are listed in the
  [Task 34 report](task34_sequential_per_date_s1_openeo_implementation.md) section 3 and in
  `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` (`graph_register`).
- **Legacy graph and record:** `build_s1_graph()` (sha256 `b017629c...`) is retained only
  as an audit reference and is never submitted. The existing `steps.s1_stack` state record
  (status `failed`, attempts 4, four `job_history` entries) and the
  `exports/s1_stack/attempt_{1,2,3}_rejected/` directories are preserved unchanged and
  read-only: state schema `2.0` adds the ten per-date steps alongside it, `load_state`
  migrates in memory, and `save_state` refuses any change to the legacy record.
- **Execution semantics:** one job per date, strictly sequential, one active job at a time
  (state `active_job`, `SingleJobLock`, `GET /jobs` active-job check before any
  `POST /jobs`); each export is validated immediately after download and rejected exports
  are quarantined per date (`exports/s1_<day>/attempt_<n>_rejected/`); `--max-attempts` is
  an independent per-date budget; the run stops at the first date that exhausts it; an
  accepted S2 export is re-validated and reused without a new S2 job; a resume re-validates
  and skips accepted dates.
- **Aggregate gate and assembly:** after all ten dates pass their single-date validation
  (`validate_s1_single_export`: exactly one GeoTIFF, exact pinned date, all frozen checks),
  `validate_exports_step` rebuilds `exports/s1_stack/accepted/` with byte-identical copies
  (`openEO_<day>Z.tif`), runs the unchanged 10-file `validate_s1_export` as the aggregate
  gate, and writes `validation.json`. `assemble_wet_stack` refuses unless all ten dates are
  complete and valid, and produces the same 38 outputs; manifest provenance is per date
  (`per_date.S1[*].openeo_job_id`/`graph_sha256`, `sources.exports.s2_fallback` /
  `s1_stack` aggregate / `s1_per_date`, `qc.openeo_exports.s1_job_ids` /
  `s1_graph_sha256s` / `s1_legacy_reference_graph_sha256`).
- **Preflight / plan:** offline preflight is **10/10** gates (new `legacy_s1_reference`
  gate) and read-only remote preflight is **17/17** gates, calling the non-submitting
  `POST /validation` 11 times (one per active graph, legacy graph never submitted). Both
  JSON records in `docs/datasets/` were regenerated on 2026-12-25 with 0 jobs created.
- **Not executed:** no `--run`, no `POST /jobs`, no download, no real export, no assembly,
  no classifier. The memory benefit of per-date jobs remains conditional on the backend's
  execution strategy and is not guaranteed; the Task 32 backend error cause is unresolved.
  The next step is a fresh explicit researcher approval of an execution command, e.g.
  `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 1`
  (at most ten S1 jobs, one per date, stopping at the first failure). Full details:
  [Task 34 report](task34_sequential_per_date_s1_openeo_implementation.md).

---

## 11. Task 35 update - executed and wet observation stack assembled (2026-12-25)

Task 35 executed the Task 34 workflow from HEAD `b9a952ea48ed7b75731c37a467a339cea00d1a8f`
(clean tree) with the approved command run exactly once:

```text
..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 1
```

The sections above are kept as the historical Task 27 record; the following points
supersede them for the current state.

- **Execution:** exit code 0, empty stderr; read-only preflight passed 17/17 gates at
  `2026-12-25T19:25:04Z` (after one transient `502 Bad Gateway` on a non-submitting graph
  validation, 0 jobs created by that attempt; preflight JSON refreshed). All ten single-date
  S1 jobs (`s1_20180706` .. `s1_20181022`) `finished` and were **accepted on attempt 1**,
  strictly sequential, one active job at a time, no retry, no rejection/quarantine; first
  creation `19:25:44Z`, last acceptance `19:41:43Z`; job duration 54-79 s (sum 648 s),
  wall created-to-accepted 75-113 s per date, 9 stages, 0 stage failures, 6 benign backend
  metadata warnings and 0 errors per job, API-reported costs 4-5 per job (sum 49). **No S2
  job was created or resumed remotely**; accepted `exports/s2_fallback/attempt_3` was
  revalidated/re-hashed (`943a00f1...` unchanged). `GET /jobs` after: **17 total / 0
  active** (7 prior + 10 new S1 jobs).
- **Per-date validation:** each export is one GeoTIFF `openEO_<date>Z.tif`, EPSG:6933,
  437 x 575, transform `(20, 0, 799360, 0, -20, 779980)`, bounds
  `(799360, 768480, 808100, 779980)`, bands `VV`/`VH`, float32, nodata NaN; 0 NaN/Inf
  pixels; both-valid coverage 250,030-250,884 of 251,275 px (99.50-99.84 %); 7/7 checks
  true. **Frozen-grid alignment of the per-date S1 route is empirically verified** on all
  ten exports and all 38 outputs; the manifest limitation item that still says S1
  alignment awaits an approved export is preserved unmodified as executed provenance and is
  superseded by this empirical verification.
- **Aggregate gate:** `validate_exports` complete `19:41:44Z`, `validation.json` sha256
  `c9fe98aa...`, `all_valid = true`, 9/9 checks true (11 expected/validated export files,
  ten-date exact coverage, fresh SHA-256 match); `exports/s1_stack/accepted/` rebuilt with
  ten byte-identical copies; combined 10-file `validate_s1_export` valid (10 looks /
  8 bins; expected `STAC job result metadata absent; dates resolved from file names`
  warning for the ten-GeoTIFF combined view).
- **Assembly:** `assemble` complete `19:42:04Z`, **38 outputs** in
  `data/processed/PILOT-OBU-2018-WET/` (38,182,108 B), 38/38 manifest names/sizes/SHA-256/
  grid verified on disk; manifest `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json`
  110,165 B, sha256 `ff285ff1abbb2f498adbbefe376ccda72e1910dea0c5c4bd3fa509ac55e159e4`,
  generated `2026-12-25T19:42:04Z`. QC: `grid_consistency` 38/38 frozen lattice, AOI masks
  match, `determinism.identical = true`, `input_integrity.all_sha256_match = true` (11/11),
  feature-compatibility 11/11 true (`build_feature_frame_executed = false`, finite NDWI
  pixels 55,832). Radar valid fraction 1.0; optical and both-sensor fraction 0.222199.
- **Scientific status:** observation stack only; `scientific_validation.performed = false`;
  G7 S1 10 acquisitions / 8 bins sufficient, S2 1 acquisition / 1 bin insufficient,
  `cell_ready_for_paired_route_comparison = false`; unfitted engineering water-class
  diagnostic (VV < -17 dB) water 21,803 / non-water 229,472 / unsupported 0 px; six-class
  legend unchanged; **no classifier was fitted and no wet-season classification exists**.
  Backend RTC/DEM/noise-removal and S2 valid-fraction differences remain; Task 35 does not
  establish the cause of the legacy Task 32 backend error (OOM neither established nor
  excluded).
- **State / preservation / integrity:** `state.json` migrated 1.0 -> 2.0 (sha256
  `4aa032fe...`, `19:42:04Z`), all 14 steps complete, `active_job = null`, no lock; legacy
  `s1_stack` record untouched (failed, attempts 4, four history entries, `accepted_dir =
  null`) and legacy rejected directories unchanged; assembly updated
  `data/aggregate_ledger.json` `used_bytes` 480,352,344 -> **518,534,452 B** (+38,182,108 B);
  baseline 143 rows -> 142 matched, 1 expected mismatch (ledger only), 0 missing; 12/12
  Task 22 dry outputs unchanged.
- **Checks:** full suite (system Python 3.12) **501 tests in 461.693 s, OK (skipped=6)** -
  495 passed, 0 failures (5 pre-existing skips + the state-dependent refusal-test skip; two
  earlier Task 35 failures were test-only issues fixed without product or validation
  changes); `tests/test_openeo_wet_workflow.py` 53 tests passed. Secret scan: 221 tracked
  files, no credential values/tokens; only pre-existing benign hits (S3 header-name prose in
  7 docs, dummy fixture strings in 2 tests); `.env`/`data/` ignored and untracked. Full
  evidence: [Task 35 report](task35_wet_season_execution_and_assembly.md).
