# Task 34 - Ten sequential single-date Sentinel-1 openEO jobs (implementation, tests, docs and non-submitting preflight only)

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018-2025)
**Cell:** `PILOT-OBU-2018-WET` (wet-season window 2018-07-01 .. 2018-10-31, inclusive)
**Date:** 2026-12-25
**Status:** Option 2 from Task 33 is **implemented, unit/stub-tested, documented and
non-submitting preflighted**. It has **not been executed against the remote backend**: zero
new openEO jobs were created, no data were downloaded, no per-date S1 export exists, nothing
was assembled on real data and no classifier was fitted. The remote processing outcome is
unknown; this task does not claim remote processing success.

**Starting point:** HEAD `4f030cc15d60c8f796ccea5bfe07b26e4e3d989d` (= `origin/main`, clean
tree), the Task 33 diagnostic/design commit.

---

## 1. Scope and authorisation boundary

Task 34 was authorised for **local implementation, tests, documentation and non-submitting
preflight only** (Option 2 of the Task 33 report, section 4.2). The following were
**not** authorised and **not** performed:

- no `--run` invocation and no workflow execution on the real repository;
- no `POST /jobs` and no `POST /jobs/{id}/results` (no job created or started anywhere);
- no result download, no raster export, no wet-stack assembly, no manifest written on real
  data, no classifier fitted;
- no change to frozen scientific parameters, the existing accepted S2 export, the legacy
  `s1_stack` state record, the rejected legacy export directories, or any `data/` file.

The only remote requests were the non-submitting read-only preflight checks described in
section 7: `GET` metadata plus eleven `POST /validation` graph checks (openEO's
non-submitting validation endpoint; it creates no job and consumes no credits).

### Starting integrity baseline (verified before and after the work)

| Item | State |
|---|---|
| `state.json` | schema `1.0` on disk, sha256 `7b8f3bd1f9bd22747a090511ca6cdea088acac18151ee08ff3a7d02c046e6ecf`; `s2_fallback` complete, attempts 3, accepted `exports/s2_fallback/attempt_3`; legacy `s1_stack` status `failed`, attempts 4, four-entry `job_history` (attempts 1-3 `rejected`, attempt 4 `error`); `active_job = null`; `validate_exports`/`assemble` pending |
| Accepted S2 export | `exports/s2_fallback/attempt_3/openEO_2018-10-27Z.tif`, 3,689,601 B, sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793`, `valid: true` |
| Rejected legacy exports | `exports/s1_stack/attempt_{1,2,3}_rejected/` (10 GeoTIFFs each) and `exports/s2_fallback/attempt_{1,2}_rejected/` present and untouched |
| Backend jobs | `GET /jobs` 7 total / 0 active before and after (no new job) |
| Dry baseline / ledger / lock | 143/143 baseline files and 12/12 Task 22 outputs unchanged; ledger `used_bytes = 480,352,344`; no `data/single_job.lock`; no `data/processed/PILOT-OBU-2018-WET/`; no wet manifest |

---

## 2. What was implemented

### 2.1 Ten per-date graphs with the frozen Sentinel-1 chain

- New `build_s1_date_graph(day)` (plus shared `_s1_graph_for_temporal_extent`) builds the
  same five-node chain as the legacy `build_s1_graph()`:
  `load_s1_grd -> s1_sar_backscatter -> s1_resampled -> s1_clipped -> save_result_s1`.
- The **only** difference from the legacy 10-date graph is
  `load_s1_grd.temporal_extent = [day, day+1)` (left-closed single-day window). Every other
  node and argument is identical: collection `SENTINEL1_GRD`, the frozen `S1_PROPERTIES`
  (`platform=sentinel-1a`, `sat:orbit_state=ascending`, `sat:relative_orbit=30`,
  `sar:instrument_mode=IW`, `product:type=IW_GRDH_1S`, `processing:version=01.00`), bands
  `VV`/`VH`, the frozen EPSG:6933 extent `{west 799360.0, south 768480.0, east 808100.0,
  north 779980.0, crs 6933}`, `sar_backscatter(gamma0-terrain, COPERNICUS_30,
  noise_removal=True)`, `resample_spatial(6933, 20, bilinear, upper-left)`, exact frozen
  `filter_bbox` and GTiff `save_result_s1`.
- `build_s1_graph()` is kept unchanged (canonical sha256
  `b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f`) as the legacy
  10-date audit/regression reference graph. It is **not** a plan step, is **not** submitted
  and is **not** accepted as a substitute for any per-date graph.
- `build_graphs()` now returns `s2_fallback` (unchanged, sha256
  `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd`) plus the ten
  per-date graphs. `S1_EXPECTED_DATES`, `S1_PROPERTIES`, `GRID_EXTENT`, `S1_EXPORT_BANDS`
  and all other frozen constants are unchanged.

### 2.2 Plan, graph audit and preflight

- `plan_wet_processing` now produces **14 steps**:
  `preflight`, `s2_fallback`, `s1_20180706`, ..., `s1_20181022`, `validate_exports`,
  `assemble`. `remote_step_ids` has **11** entries (`s2_fallback` + ten `s1_<yyyymmdd>`).
  Each per-date step depends on the previous one (sequential); `validate_exports` depends on
  `s2_fallback` + all ten dates; `assemble` depends on `validate_exports`.
  `expected_exports`, `graph_register` (active graphs plus the legacy reference entry with
  role `legacy_10_date_reference_not_submitted`) and `legacy_s1_reference` were updated.
- `graph_audit` runs all existing S2/S1 checks on each of the 11 active graphs, with a new
  per-date check `s1_single_date_window` requiring `[day, day+1)` and `acquisition_date`
  equal to a pinned date. The legacy graph is audited separately by preflight gate
  `legacy_s1_reference` (hash must equal `LEGACY_S1_GRAPH_SHA256`, `submitted: false`,
  legacy state summary reported).
- Offline preflight now has **10 gates** (the new `legacy_s1_reference` gate is the fourth);
  read-only remote preflight has **17 gates** (10 offline + 7 remote) and calls the
  non-submitting `POST /validation` **11 times** (one per active graph). It records
  `active_graphs_validated` and `legacy_s1_graph_submitted: false`.
- `run_preflight` still writes no state or data; `state_readable` reports the in-memory
  migration (schema 2.0, `migrated_from_schema_version: "1.0"`) and the read-only legacy
  summary.

### 2.3 State schema 2.0 and read-only legacy `s1_stack` record

- `STATE_SCHEMA_VERSION = "2.0"`. `_default_state()` creates per-date steps
  `s1_<yyyymmdd>` (status `pending`, attempts 0) alongside `preflight`, `s2_fallback`,
  `validate_exports` and `assemble`.
- `load_state()` migrates in memory: missing default steps are added with
  `setdefault` (so an existing `steps.s1_stack` record is kept exactly as stored, not
  rewritten or reset), `schema_version` becomes `2.0`, and
  `migrated_from_schema_version: "1.0"` is recorded. The on-disk file is only written by a
  later `save_state()` (i.e. by a future authorised run), never by plan/status/preflight.
- `save_state()` refuses with `StateError` if the state file already has a
  `steps.s1_stack` record and the state being saved would change or remove it. The legacy
  record therefore cannot be overwritten, reset, incremented or dropped by the new workflow.
- The legacy record (status `failed`, attempts 4, four `job_history` entries: attempts 1-3
  `rejected` on the frozen-grid transform, attempt 4 `error` job
  `j-2612250821474e9ea4a1559a6bb4c5db`) is **not** copied into any per-date step and does
  **not** count toward any per-date attempt budget: every date starts at attempts 0.
  `legacy_s1_stack_record()` / `legacy_s1_stack_summary()` expose it read-only in the plan,
  the preflight gates, `--status` and the run result.
- `--status` on the real repository (read-only) shows the ten per-date steps pending, S2
  complete, and the line `legacy s1_stack record (read-only, never submitted): status=failed
  attempts=4 job_history=4`.

### 2.4 Sequential single-active-job execution, per-date retries and quarantine

- `run_wet_openeo` loops over `REMOTE_STEP_IDS` in order: `s2_fallback` first, then the ten
  dates in ascending order. Each remote step runs under the existing `SingleJobLock`
  (`data/single_job.lock`); before creating any job the adapter is asked for `GET /jobs` and
  the step refuses (`ActiveJobError`) if **any** other job is active; a job carrying this
  step's own description marker is adopted instead of duplicated. `_remote_step_locked` is
  generic over the step id: marker `task27:{cell}:{step_id}:{graph_sha[:16]}`, title
  `task27 {cell} {step_id} {graph_sha[:12]}`, state `active_job = {step, job_id, status}`.
  Only one job is created, started, polled, downloaded and validated at a time.
- Immediately after each job's results are downloaded, `validate_export_dir(step_id, dest)`
  validates that date's export (`validate_s1_single_export`): exactly one GeoTIFF, all
  frozen checks, acquisition date exactly the pinned day. On acceptance the export stays in
  `exports/s1_<yyyymmdd>/attempt_<n>/` with its `validation.json` and a `finished`
  `job_history` entry. On rejection the directory is quarantined as
  `exports/s1_<yyyymmdd>/attempt_<n>_rejected/`, a `rejected` `job_history` entry is
  appended with the sanitised error, the step is marked `failed`, and the loop retries that
  date while `attempts < max_attempts`.
- `--max-attempts` is now explicitly a **per-step / per-date** budget: each of the ten S1
  dates and `s2_fallback` has its own independent counter starting at 0. The run stops at
  the **first date that exhausts its budget** (`ExportValidationError` after a rejected
  export, `RemoteJobFailed` after a terminal failed job): later dates stay `pending` with
  attempts 0 and `validate_exports`/`assemble` are never reached. Raising the budget and
  resuming retries only the exhausted date.
- Resume/recovery: complete steps are re-validated and re-hashed (`_recheck_step_complete`)
  and skipped without any remote call; a `pending` active job (`JobPendingError`), a
  created-but-not-started job, or an active remote job found by marker is adopted on the
  next run without creating a duplicate. A state `active_job` for a different step or a
  held local lock refuses the run before any remote call.
- Accepted S2 is reused: when `s2_fallback` is complete, its accepted export is re-hashed
  and re-validated locally and no S2 graph validation, job creation, start or download is
  performed (the S2 graph is unchanged and is never resubmitted).

### 2.5 Validation, combined accepted view, aggregate gate and assembly

- `_validate_s1_file` holds the per-file checks shared by the legacy and per-date
  validators. `validate_s1_single_export(export_dir, expected_date)` requires exactly one
  GeoTIFF, the exact pinned date (from STAC asset/item metadata or filename, whichever is
  present, and they must agree with the expected day), and every existing frozen check:
  GTiff, EPSG:6933, 437 x 575, frozen transform, 2 bands `VV`/`VH` in order, floating dtype,
  no inf, positive finite gamma nought in both bands, STAC asset size/checksum integrity.
  No check was relaxed. `validate_export_dir` dispatches on the step id (`s2_fallback`,
  legacy `s1_stack`, or `s1_<yyyymmdd>`).
- The existing 10-file `validate_s1_export` is retained unchanged as the **aggregate gate**
  (exactly the ten pinned dates, one file each, no duplicates, no missing/unexpected dates).
- After all ten dates are accepted, `materialize_s1_combined_view` rebuilds
  `data/openeo/PILOT-OBU-2018-WET/exports/s1_stack/accepted/` with a byte-identical copy of
  each accepted per-date GeoTIFF (`openEO_<day>Z.tif`), re-hashes each copy and its size
  against the per-date acceptance record, then runs `validate_s1_export` on the ten-file
  view and cross-checks every digest. The legacy `attempt_{1,2,3}_rejected` directories are
  never touched.
- `validate_exports_step` re-validates and re-hashes the accepted S2 export and all ten
  per-date exports, requires the exact ten pinned dates (missing, duplicate or substituted
  dates fail), builds the combined view, and writes `validation.json` with per-date
  provenance (job id, attempt, accepted dir, graph SHA-256, source/view file, SHA-256, size)
  and explicit checks `ten_single_date_s1_exports_valid` and `s1_aggregate_ten_dates_exact`.
- `assemble_wet_stack` refuses with `ExportValidationError` unless all ten per-date steps
  are complete and valid; it decodes the S1 per-look rasters from the combined accepted
  view, leaving the numerically sensitive assembly code unchanged, and still produces the
  same **38 outputs** with the same top-level manifest keys. Provenance changes:
  - `per_date.S1[*]` carries that date's `openeo_job_id` and per-date `graph_sha256` (ten
    distinct job ids and ten distinct graph hashes in a full run);
  - `sources.exports` = `s2_fallback` + `s1_stack` (aggregate metadata: kind
    `aggregate_of_ten_per_date_exports`, `legacy_reference_graph_sha256`, `combined_view`,
    `dates`, `per_date_steps`, `job_ids`, `attempts`, `accepted_dirs`, `graph_sha256`,
    `validation`, `files`, `warnings`) + `s1_per_date` (per-step job id, attempt, accepted
    dir, validation, graph SHA-256, files);
  - `qc.input_integrity.stac_metadata_files` / `band_names_source` are keyed by
    `s2_fallback` + the ten step ids;
  - `qc.openeo_exports` = `route`, `s2_job_id`, `s2_graph_sha256`, `s1_job_ids`,
    `s1_graph_sha256s`, `s1_legacy_reference_graph_sha256`,
    `s1_jobs_sequential_single_active`, `export_policy`, `warnings`.

### 2.6 Memory scope and limitations of the design

- Each remote job's graph loads and processes **one** acquisition on `[day, day+1)`; no
  graph, and no step of the workflow, loads all ten dates into one cube. Assembly still
  reads the ten small AOI-clipped accepted rasters locally, as before.
- **No spatial tiling** was added (Task 33 found no evidence it is needed for a 437 x 575 px
  AOI).
- **No guaranteed memory reduction is claimed.** The memory benefit of Option 2 is
  conditional on the backend's undocumented execution strategy; the Task 33 finding that
  the failed 10-date job's time-integrated memory metrics do not establish an OOM stands,
  and the backend cause of the Task 32 error remains unresolved. Peak memory depends on
  backend execution and can only be observed by an approved run.

---

## 3. Ten per-date graph register (canonical JSON SHA-256)

Canonical graph SHA-256 = `canonical_graph_sha256(graph)` (sorted-key compact JSON,
UTF-8). The same hashes are embedded in
`docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` (`graph_register`) and enforced
by `plan_wet_processing`, `graph_audit` and the tests.

| # | Acquisition date | Step id | Temporal extent | Graph SHA-256 |
|---|---|---|---|---|
| 1 | 2018-07-06 | `s1_20180706` | `["2018-07-06", "2018-07-07")` | `219183fae1c20bf34abdf3b4a1eefe27cb93fb4a54148b9ddc90cb1b9d81ccd3` |
| 2 | 2018-07-18 | `s1_20180718` | `["2018-07-18", "2018-07-19")` | `a184ec345d8d9cc88252c915162d52da531597354e010fd515b453c1c36a3099` |
| 3 | 2018-07-30 | `s1_20180730` | `["2018-07-30", "2018-07-31")` | `e7a6669f52e64029e35eaf249df788344ba8e0f09f6c01cf140da14aef2febaf` |
| 4 | 2018-08-11 | `s1_20180811` | `["2018-08-11", "2018-08-12")` | `77127263172ad24cb65bcb84c482b51695cba9142904efd9214a0173424e296c` |
| 5 | 2018-08-23 | `s1_20180823` | `["2018-08-23", "2018-08-24")` | `279ac7de6e57ea8bfe08ac8feee35065bcfefe9f1f8958a0363473354188dedb` |
| 6 | 2018-09-04 | `s1_20180904` | `["2018-09-04", "2018-09-05")` | `31eb2307f674212c56be410f4b2cc7be60d506dc01f49faef605d5733d53e16d` |
| 7 | 2018-09-16 | `s1_20180916` | `["2018-09-16", "2018-09-17")` | `6fb4fea574d1982bd3cb5cb7d9f9a80647624755f1c908e291b5f28cabf839b4` |
| 8 | 2018-09-28 | `s1_20180928` | `["2018-09-28", "2018-09-29")` | `eb139467bcc8fb10a4f5f76ebb23cdf446a4fd362eb4f4dfab3307ba6d5d9ae4` |
| 9 | 2018-10-10 | `s1_20181010` | `["2018-10-10", "2018-10-11")` | `51d7bc2ac117312557d92b75602f36145da89fe4f3a9208d6e205f188e6035e9` |
| 10 | 2018-10-22 | `s1_20181022` | `["2018-10-22", "2018-10-23")` | `f605706419c1a78d8b8b612331096989ee0cd82310a3f27d2a6e1b2113d0fbd9` |

Reference hashes: `s2_fallback` (unchanged) `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd`;
legacy 10-date `s1_stack` reference graph (not submitted) `b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f`.

---

## 4. Scientific parameter preservation

| Frozen element | Value | How it is preserved / checked |
|---|---|---|
| AOI / grid | EPSG:6933, 437 x 575, 20 m, transform `(20, 0, 799360, 0, -20, 779980)`, bounds `(799360, 768480, 808100, 779980)`, 251,275 AOI px | `GRID_EXTENT`, `frozen_geometry()` unchanged; every per-date graph loads the exact EPSG:6933 extent; export validator rejects any CRS/dimension/transform mismatch |
| Window | 2018-07-01 .. 2018-10-31 (openEO `["2018-07-01", "2018-11-01"]`); pinned looks 2018-07-06 .. 2018-10-22 | `S1_EXPECTED_DATES` unchanged (ten dates, exact order); each graph uses `[day, day+1)` for its pinned day |
| Sensor / orbit | `sentinel-1a`, ascending, relative orbit 30, IW, `IW_GRDH_1S`, processing version `01.00` | `S1_PROPERTIES` and `_properties_graph` unchanged; test asserts each per-date graph's property graph equals the legacy graph's |
| Bands | `VV`, `VH` | `S1_EXPORT_BANDS` unchanged; validator requires exactly two bands `VV`, `VH` in order |
| RTC / resampling | `sar_backscatter(gamma0-terrain, COPERNICUS_30, noise_removal=True)`; `resample_spatial(6933, 20, bilinear, upper-left)`; exact `filter_bbox` | Nodes identical to the legacy graph; test compares every non-load node for equality |
| Nodata / outputs | existing NaN nodata and output definitions, 38-raster layout, six-class legend | assembly code and output writers unchanged; `legend_unchanged`; 38 outputs in stub end-to-end run |
| Validation | every existing S1 check, no weakening | `_validate_s1_file` shared; single-date validator adds an exact-one-file and exact-date requirement; 10-file aggregate gate retained |
| Classification | none | no classifier fitted, no wet stack produced; `classification_performed = false` |

No resolution reduction, date omission, orbit/sensor substitution or validation weakening was
introduced.

---

## 5. Legacy `s1_stack` history preservation

- On the real repository the state file is **byte-identical** to the Task 33 closing state
  (sha256 `7b8f3bd1...`, schema `1.0` on disk, `s1_stack` failed / attempts 4 / four
  `job_history` entries, `s2_fallback` complete / attempts 3, `active_job = null`): Task 34
  only ever loaded it in memory (`--plan`, `--status`, `--preflight`).
- The legacy `exports/s1_stack/attempt_{1,2,3}_rejected/` directories are untouched. The
  new combined view is a new subdirectory `exports/s1_stack/accepted/` created only by a
  future authorised run after all ten per-date exports are accepted.
- `save_state` enforces read-only provenance for `steps.s1_stack`; `load_state` migration
  never alters it; per-date counters are independent of it.
- The legacy 10-date graph remains audited by preflight gate `legacy_s1_reference`
  (`graph_sha256 = b017629c...`, `submitted = false`, state summary reported) and is never
  validated remotely or submitted.
- Stub tests seed a schema-1.0 state with the legacy record and rejected directories, run
  the full per-date workflow, and assert the record and directory hashes are unchanged and
  that no job, graph validation or remote operation refers to `s1_stack`.

---

## 6. Tests

`tests/test_openeo_wet_workflow.py` now has **53 tests** (was 41; 12 added; all existing
tests updated for the 14-step plan, 11 active graphs, 10 offline / 17 remote gates and the
new manifest provenance). New/changed coverage:

| Requirement | Test(s) |
|---|---|
| All ten exact dates; one date per graph; `[day, day+1)`; ascending R030 properties; VV/VH; frozen EPSG:6933 extent; identical RTC/resampling | `PinAndGraphTests.test_task34_per_date_graphs_keep_frozen_s1_contract`, `test_s1_graph_loads_frozen_epsg6933_extent`, `test_graphs_are_deterministic_and_match_plan`, `test_plan_shape_and_expected_contracts` |
| Single-date validator accept/reject (wrong date, 2 files, missing, grid, descriptors, dtype, non-finite, non-positive, STAC size/checksum) and legacy 10-file gate | `ExportValidationTests.test_s1_single_date_export_valid_and_date_sources`, `test_s1_single_date_export_rejections` |
| Sequential submission only; one active job; 11 jobs in order; per-date job id + graph SHA | `EndToEndStubTests.test_run_completes_sequential_single_active_jobs` |
| Single-active-job enforcement across dates (foreign active job mid-run, state `active_job` for another step, local lock) | `Task34PerDateWorkflowTests.test_foreign_active_job_between_dates_blocks_next_creation_then_resume`, `ResumeAndGateTests.test_remote_active_foreign_job_blocks_creation`, `test_state_active_job_for_other_step_and_local_lock_block_run` |
| Immediate export validation after each job, before the next job exists | `Task34PerDateWorkflowTests.test_immediate_export_validation_after_each_job` |
| Per-date retry limits, independent budgets, quarantine, tamper detection | `Task34PerDateWorkflowTests.test_per_date_retry_quarantine_independent_budgets_and_tamper`, `ResumeAndGateTests.test_remote_job_error_is_retried_once_then_succeeds`, `test_rejected_export_retry_quarantine_and_tamper_detection` |
| Stop at first exhausted date; later dates pending; no validation/assembly/manifest | `Task34PerDateWorkflowTests.test_exhausted_date_stops_workflow_before_later_dates_and_assembly`, `ResumeAndGateTests.test_rejected_export_with_exhausted_budget_stops_before_assembly` |
| Resume without duplicate submissions (pending middle date, created-not-started job, completed dates skipped) | `Task34PerDateWorkflowTests.test_middle_date_pending_adopts_and_resume_skips_accepted_dates`, `test_created_but_not_started_date_job_recovers_on_resume`, `ResumeAndGateTests.test_pending_job_saves_state_then_resumes_without_new_job`, `test_created_but_not_started_job_is_started_on_resume` |
| Accepted S2 reused without new submission (no S2 validation/job/start/download on resume) | `Task34PerDateWorkflowTests.test_accepted_s2_export_is_reused_without_new_submission`, `EndToEndStubTests.test_rerun_is_idempotent_and_creates_no_new_job` |
| Legacy `s1_stack` record read-only, schema migration, rejected dirs, no legacy submission | `Task34PerDateWorkflowTests.test_legacy_s1_stack_record_preserved_read_only_and_migrated` |
| Aggregate gate requires exactly ten dates; missing/duplicate/unexpected/tampered rejected; no assembly before all ten pass; combined view byte-identical hashes | `Task34PerDateWorkflowTests.test_aggregate_gate_requires_exact_ten_dates_and_combined_view_hashes`, `EndToEndStubTests.test_run_completes_sequential_single_active_jobs` |
| Manifest provenance: ten distinct job ids/graph SHAs, per-date `validation.json`, `sources.exports`, `qc` maps, 38 outputs | `EndToEndStubTests.test_manifest_schema_and_outputs`, `test_g7_assessment_qc_provenance_and_limitations` |
| Offline 10 gates / remote 17 gates, 11 non-submitting validations, legacy gate | `PreflightAndApprovalTests.test_offline_preflight_gates_and_no_side_effects`, `test_remote_preflight_is_read_only_and_validates_active_graphs` |

All tests use the in-process `StubAdapter` and synthetic rasters in temporary directories;
no test contacts the network, writes to the real `data/` directory or touches real exports.

---

## 7. Non-submitting preflight and integrity results

Regenerated with the real repository (offline `--plan`; read-only remote `--preflight
--remote` with the project venv `..\.venv\Scripts\python.exe`):

| Check | Result |
|---|---|
| `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` | regenerated (`generated_at_utc = 2026-12-25T18:42:46Z`): 14 steps, 11 remote steps, 11 active graph hashes + legacy reference, ten per-date expected exports |
| Offline preflight | **10/10 gates PASS** (including `legacy_s1_reference`) |
| Read-only remote preflight | **17/17 gates PASS** (`generated_at_utc = 2026-12-25T18:45:06Z`), `all_passed = true`, `failed_gates = []` |
| Non-submitting `POST /validation` | 11 calls (S2 + ten per-date graphs), all `valid: true, errors: []`; `legacy_s1_graph_submitted = false` |
| Jobs | `jobs_created = 0`, `submission_performed = false`, `remote_submission_authorised = false`; `GET /jobs` 7 total / 0 active before and after |
| State / data integrity | `state.json` sha256 unchanged `7b8f3bd1...`; accepted S2 sha256 unchanged `943a00f1...`; legacy record and rejected dirs unchanged; dry baseline 143/143 and 12/12 Task 22 outputs unchanged; ledger 480,352,344 B; no lock; no wet stack/manifest/`data/processed/PILOT-OBU-2018-WET/` |
| Full test suite | see section 8 |
| Secret scan | clean apart from the pre-existing benign items (S3 security-token header-name prose in reports; dummy credential-variable fixture strings in `tests/test_acquisition_auth.py` and `tests/test_pilot_cell.py`); `.env` and `data/` remain ignored and untracked |

---

## 8. Checks (final state)

- `tests.test_openeo_wet_workflow`: **53 OK** (456.4 s, system Python 3.12).
- Full suite (`python -m unittest discover -s tests`): **501 OK / 5 skipped** (539.1 s,
  system Python 3.12; 489 baseline + 12 new tests).
- Secret scan: 218 tracked files before this commit's docs - clean except the pre-existing
  benign items (S3 security-token header-name prose in `decision_log.md` and the
  Task 28-33 reports; dummy credential-variable fixture strings in
  `tests/test_acquisition_auth.py` and `tests/test_pilot_cell.py`); `.env` and `data/`
  ignored and untracked; re-run after staging the Task 34 docs (219 tracked files):
  **no new hits** - only the same pre-existing benign items, no `.env` value and no
  tracked `.env`/`data/` file.
- Baseline / dry-output check (`t30_check_baseline.py`): **143/143** baseline files matched,
  0 mismatched, 0 missing, 678,848,152 B.
- Git: commit and push to `origin/main` after these checks; clean tree; `HEAD == origin/main`.

---

## 9. Remaining limitations

- **Not executed remotely.** No per-date S1 job has run; whether the backend can complete a
  single-date S1 job on the frozen EPSG:6933 extent is **unknown**. The cause of the Task 32
  error remains unresolved (Task 33: OOM neither established nor excluded; leading
  hypothesis H2, the EPSG:6933 S1 load path). Task 34 is an implementation and preflight
  milestone only.
- **Memory benefit conditional.** Each job carries one acquisition instead of ten, which
  reduces temporal fan-out if the backend materialises dates concurrently; it is not
  guaranteed to reduce peak memory or to cure a failure unrelated to temporal fan-out.
  Peak memory depends on backend execution. Per-scene RTC/DEM/auxiliary retrieval cost
  remains in every job.
- **Higher overhead:** ten job set-up/queue/start/download cycles, ten per-date validations
  plus one aggregate validation, and repeated auxiliary-data retrieval per job; the exports
  are tiny (~2 MB/date), so the added latency is dominated by scheduling.
- **Frozen-grid alignment of the per-date graphs is unverified on real Sentinel-1 data**;
  the single-date validator will reject any CRS/dimension/transform/date/band/value
  mismatch and quarantine the export.
- **Legacy record stays failed** (attempts 4, four history entries) as read-only provenance;
  it is not a substitute for any per-date export.
- Existing scientific limitations stand: one S2A 2018-10-27 fallback is 57.97 % cloudy (G7
  S2 usable-observation floor unmet, report-only flag); backend `sar_backscatter` is not
  byte-identical to the local `sarsen`/GLO-30 chain; the engineering water class is an
  unfitted diagnostic; six-class legend unchanged; no accuracy/validation/national/causal
  claim; wet-season classification remains unauthorised and blocked until an accepted wet
  stack exists; the manual route and reference-sample campaign remain independent paths.

---

## 10. Exact next step - requires fresh explicit researcher approval

**Nothing may be submitted without a new explicit researcher approval.** After reviewing
this implementation, the recommended next approval is a single execution of the per-date
workflow with the smallest meaningful exposure, one attempt per date:

```text
..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 1
```

Approving that command would authorise, at most: reuse of the accepted S2 export (no new
S2 job), then up to ten sequential single-date S1 jobs (one per pinned date, created and
started one at a time, stopping at the first rejected/failed date because the per-date
budget is 1), and - only if all ten dates are accepted and pass the ten-date aggregate gate
- local assembly of the 38-output wet stack and its manifest. Each accepted export would be
validated immediately; rejected exports would be quarantined per date. A resume with the
same command would skip accepted dates and retry only incomplete ones. If a higher retry
budget is preferred, `--max-attempts 2` bounds each date to two attempts while still
stopping at the first date that exhausts its budget.

Optionally, before any execution, the researcher may still open a CDSE support query for
the failed Task 32 job `j-2612250821474e9ea4a1559a6bb4c5db` (status `error`, logs empty,
memory 8,017,920 mb-s vs 4,915,200 mb-s requested) to learn whether the failure was a
memory/resource limit or another backend cause; if a different cause is identified, follow
that finding first.

---

## 11. Files changed

| File | Change |
|---|---|
| `pilot/processing/openeo_wet_workflow.py` | per-date graph builder, 14-step plan, schema-2.0 state with read-only legacy record, single-date validator, combined accepted view and aggregate gate, per-date run loop with sequential single-active-job execution, manifest provenance, preflight gates, CLI text |
| `tests/test_openeo_wet_workflow.py` | 12 new tests; existing tests updated for the 14-step plan, 11 active graphs, 10/17 gates and new provenance |
| `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` | regenerated offline: 14 steps, 11 remote steps, per-date graph register + legacy reference |
| `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` | regenerated with read-only remote preflight: 17/17 gates, 11 non-submitting graph validations, 0 jobs created |
| `docs/reports/task34_sequential_per_date_s1_openeo_implementation.md` | this report |
| `docs/reports/task27_openeo_wet_workflow.md` | Task 34 update section appended; stale pointers annotated |
| `docs/reports/progress_report.md` | Task 34 section (§5g) appended; resources, test state and open items updated |
| `docs/reports/decision_log.md` | Task 34 section appended |

No `data/`, `.env`, state, export, credential or signed-URL content was staged or
committed.
