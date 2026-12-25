# Task 33 - Sentinel-1 backend failure diagnosis and low-memory processing design

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018-2025)
**Cell:** `PILOT-OBU-2018-WET` (wet-season window 2018-07-01 .. 2018-10-31, inclusive)
**Date:** 2026-12-25
**Starting commit:** `d8328c13bebcb341dd16b33d4d17fbd4c422626f` (= `origin/main`, clean tree)
**Failed job:** `j-2612250821474e9ea4a1559a6bb4c5db` (Task 32, Sentinel-1 attempt 4)
**Current S1 graph SHA-256:** `b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f`
**Status:** **DIAGNOSTIC AND DESIGN ONLY - no remote job submitted, no data downloaded or
processed, no counter changed, no export modified, nothing assembled, no classifier fitted,
no workflow code changed.** The Task 32 Sentinel-1 backend failure is **not definitively
diagnosed** (the CDSE openEO API exposes no error message, no logs and no stage-level
telemetry for the failed job); the confirmed facts, the ruled-out/supported hypotheses and
the limits of the usage metrics are separated below. The recommended low-memory design is
**ten sequential single-date jobs (Option 2)**, presented here for researcher review and
approval and **not implemented** in Task 33.

> **Update (Task 34):** Option 2 as specified in section 4.2 has since been implemented,
> unit/stub-tested, documented and non-submitting preflighted (not executed): see the
> [Task 34 report](task34_sequential_per_date_s1_openeo_implementation.md). No remote job
> was submitted in Task 34 either; the failure cause remains unresolved.

| Item | Task 33 result |
|---|---|
| Remote jobs submitted | **0** (only read-only metadata `GET` calls; `GET /jobs` = 7 total, 0 active, unchanged from the Task 32 closing state) |
| Sentinel-1 data downloaded / processed | **0** |
| `s1_stack` counter | **4** (unchanged; state `updated_at_utc = 2026-12-25T08:47:57Z` unchanged) |
| Accepted S2 export | unchanged: sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793` |
| Rejected exports | preserved: S1 attempts 1-3 (10 GeoTIFFs each, sample sha256 `59e303fc6d963732...`), S2 attempts 1-2 |
| Dry outputs / ledger / lock | 143/143 baseline files unchanged (678,848,152 B); 12/12 Task 22 outputs unchanged; ledger 480,352,344 B; no lock |
| Wet stack | absent (0/38 rasters; no manifest; no `data/processed/PILOT-OBU-2018-WET/`) |
| Backend failure cause | **unresolved** - no error text, logs `[]`, no stage telemetry; confirmed facts and hypotheses separated in section 2 |
| Recommended design | **Option 2: ten sequential single-date jobs** (1 job per pinned acquisition, same frozen grid/RTC/bands), subject to fresh researcher approval |
| Tests / secret scan | full suite **489 tests OK / 5 skipped** (255.2 s; code unchanged); secret scan clean (see section 9) |

---

## 1. Scope, sources and authorization boundary

This task is diagnostic and design work only. The following were **not** done: no remote job
submitted, no job started, no data downloaded or processed, no attempt counter changed, no
accepted or rejected export modified or deleted, no frozen research parameter changed, no wet
stack assembled, no classifier fitted, no workflow code or test changed. The only remote
interactions were read-only metadata requests needed for the diagnosis (section 5).

Evidence inspected:

- `data/openeo/PILOT-OBU-2018-WET/state.json` (gitignored) and `logs/s1_stack_attempt_4.log`
  (611 B); Task 32 report `docs/reports/task32_wet_season_execution_s1_backend_error.md`.
- CDSE openEO backend job records (`GET /jobs/{job_id}`) for the failed Task 32 S1 job, the
  three Task 30 S1 jobs, the accepted Task 30 S2 job and the two Task 28 S2 jobs; job logs
  (`GET /jobs/{job_id}/logs`), results metadata (`GET /jobs/{job_id}/results`) and the
  backend root document (`GET /`) for deployment/version metadata.
- The process graphs stored on the backend for the Task 32 and Task 30 S1 jobs (canonical
  SHA-256 recomputed and diffed node by node).
- Local workflow source `pilot/processing/openeo_wet_workflow.py` (read-only): `build_s1_graph`,
  `validate_s1_export`, `validate_exports_step`, `assemble_wet_stack`, `_remote_step_locked`,
  `plan_wet_processing`, `run_preflight`, `graph_audit`, state schema and manifest provenance.
- openEO API 1.2.0 specification (`https://api.openeo.org/1.2.0/openapi.yaml`, public) for the
  meaning of the usage metrics.
- Pinned dates, orbit/platform predicates and product sizes from `pilot/processing/openeo_wet_workflow.py`
  and `docs/datasets/task19_stac_candidate_index.json`.

## 2. Part 1 - Diagnosis of the failed Sentinel-1 job

### 2.1 What is confirmed (observed facts)

| Fact | Value |
|---|---|
| Job id / step / attempt | `j-2612250821474e9ea4a1559a6bb4c5db`; `s1_stack`; attempt 4 (Task 32) |
| Title / description | `task27 PILOT-OBU-2018-WET s1_stack b017629c76a2` / `task27:PILOT-OBU-2018-WET:s1_stack:b017629c76a2933d attempt=4 AOI-clipped derived exports only` |
| Submitted graph | canonical SHA-256 `b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f`, recomputed from the backend-stored `process.process_graph` (identical to the approved local graph); 5 nodes (`load_s1_grd`, `s1_sar_backscatter`, `s1_resampled`, `s1_clipped`, `save_result_s1`) |
| Backend timeline | `created = 2026-12-25T08:21:47Z`; workflow log: created `08:21:48Z`, start requested `08:21:51Z` (queued), re-observed `created` `08:21:51Z`, `queued` `08:22:07Z`, **`error` `08:37:48Z`**; backend `updated = 2026-12-25T08:37:47Z` |
| Status | **`error`** |
| Progress field | **absent** (`describe_job()` has no `progress` key; all six finished jobs report `progress = 100`) |
| Error text | **none exposed**: job record keys are `costs, created, description, id, log_level, process, status, title, updated, usage` - no error/message/reason field |
| Logs | `GET /jobs/{id}/logs` -> HTTP 200 `{"level": "debug", "logs": [], "links": []}`; client `job.logs()` -> `[]`; probing `level=error` and `level=warning` also returns `[]` |
| Results | `GET /jobs/{id}/results` -> HTTP 400 `JobNotFinished` ("Batch job has not finished computing the results yet. Please try again later or contact our support.", ref `r-261225115021442c921ef9cb04096327`); no result files; no local export directory created |
| Usage | `duration` 955 s; `cpu` 870 cpu-seconds; `memory` 8,017,920 mb-seconds; `memory_requested` 4,915,200 mb-seconds; `costs` 6 (credits) |
| Missing usage fields | `max_executor_memory`, `input_pixel`, `cpu_utilization_ratio`, `network_received`, `total_stage_failures` are absent (all six finished jobs report all five) |
| Backend deployment | `GET /` -> API 1.2.0, `backend_version 0.75.0a1.dev20261206+492`, `backend_config_id os_creodias_openeo_k8s:prod`, deployment date `2026-12-18T13:13:42Z` - i.e. the **same deployment version** served the Task 30 S1 jobs (2026-12-25 01:13-01:20Z) and the Task 32 job (2026-12-25 08:21-08:37Z) |
| Graph difference vs Task 30 S1 jobs | **exactly 5 scalar values**, all in `load_s1_grd.arguments.spatial_extent`: `crs` 6933 vs 4326, `west` 799360.0 vs 8.284757, `south` 768480.0 vs 6.034714, `east` 808100.0 vs 8.375235, `north` 779980.0 vs 6.125283. Every other node, argument, temporal extent, property filter, band list and RTC parameter is identical; the three Task 30 S1 graphs are mutually identical |

The backend-stored Task 30 S1 graph hashes to `da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc`
(rejected on transform, Task 30); the Task 32 graph hashes to `b017629c...` (the Task 31 repair).

### 2.2 Comparison table - all seven backend jobs

All values as returned by `GET /jobs/{id}` on 2026-12-25 (Task 33); "avg memory" = `memory` /
`duration` (an arithmetic derivation from the reported time-integrated metric, **not** a peak
RAM measurement - see section 2.3).

| Job | Step / graph | Status | Duration (s) | CPU (cpu-s) | Memory (mb-s) | Memory requested (mb-s) | mem/req | Avg memory (GB) | Max executor memory (GB) | Input (MP) | Network recv (B) | Stage failures | Costs | Progress |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Task 32 S1 a4 `j-2612250821474e9ea4a1559a6bb4c5db` | `s1_stack` / `b017629c` | **error** | 955 | 870 | 8,017,920 | 4,915,200 | 1.63 | 8.40 | - | - | - | - | 6 | (null) |
| Task 30 S1 a1 `j-261225011355453fbfe5baacac9010eb` | `s1_stack` / `da527911` | finished -> rejected (transform) | 85 | 1800 | 5,529,600 | 860,160 | 6.43 | 65.05 | 2.300 | 4.79 | 66,508,325 | 0 | 5 | 100 |
| Task 30 S1 a2 `j-2612250116124befb7cfa5603f8876ce` | `s1_stack` / `da527911` | finished -> rejected (transform) | 69 | 1800 | 5,529,600 | 860,160 | 6.43 | 80.14 | 2.078 | 4.79 | 20,785,594 | 0 | 5 | 100 |
| Task 30 S1 a3 `j-2612250118184721b25dd9c6ad08150c` | `s1_stack` / `da527911` | finished -> rejected (transform) | 70 | 1800 | 5,529,600 | 307,200 | 18.00 | 78.99 | 0.512 | 4.79 | 8,919,857 | 0 | 5 | 100 |
| Task 30 S2 a3 `j-2612250112184b6db863a1b43455f48f` | `s2_fallback` / `5112f2eb` | finished -> **accepted** | 63 | 108 | 860,160 | 307,200 | 2.80 | 13.65 | 0.706 | 3.19 | 878,745 | 0 | 4 | 100 |
| Task 28 S2 a1 `j-26122306273047e48d56bcd259ee186e` | `s2_fallback` / `b3d22b2b` | finished -> rejected (grid) | 73 | 1800 | 5,529,600 | 2,549,760 | 2.17 | 75.75 | - | 3.19 | 343,949 | 0 | 5 | 100 |
| Task 28 S2 a2 `j-26122306290040b4b1c2bb9a7aefb70f` | `s2_fallback` / `b3d22b2b` | finished -> rejected (grid) | 91 | 108 | 860,160 | 860,160 | 1.00 | 9.45 | 0.513 | 3.19 | 1,766,773 | 0 | 4 | 100 |

Reading of the table (confirmed observations, not causes):

- The failed job ran **955 s** (~16 min) versus **63-91 s** for every finished job. Its backend
  record spans `created` to `updated` **exactly 960 s**; whether that corresponds to a backend
  timeout cannot be determined from the API.
- Its measured usage is **not** an outlier on the high side: average aggregate memory 8.40 GB
  is below the 65-80 GB of the three finished Task 30 S1 jobs; the `memory / memory_requested`
  ratio (1.63) is lower than five of the six finished jobs (1.00-18.00). Its CPU figure
  (870 cpu-s over 955 s) is the lowest per-second rate among the S1 jobs (~0.91 vs 21-26
  cpu-s per second for Task 30 S1).
- `cpu = 1800` cpu-seconds and `memory = 5,529,600` mb-seconds appear identically in four
  finished jobs of different durations (69-91 s), which suggests these are **capped or
  normalised accounting values**, not raw measured integrals; the API does not document the
  backend-specific metrics, so they are used here only as reported.
- All five executor/stage-level telemetry fields present for every finished job are absent
  for the failed job, and `progress` is absent. The openEO API specification states that
  usage metrics "can only be available after the job has finished or has stopped due to an
  error" and that back-ends are not expected to update them while processing, so partial
  usage is not by itself proof of the failure mode; it is consistent with a job that stopped
  before its executor stages completed.
- The network and input-volume fields are absent, so it cannot be confirmed how much source
  data the failed job read.

### 2.3 What the memory metrics mean - and what they do not mean

The openEO API 1.2.0 `usage` schema defines a generic metric map (`value` + `unit`):

- `memory` - "memory usage, usually in a unit such as `mb-seconds` or `gb-hours`": a
  **time-integrated** memory quantity (memory x time), not a peak.
- `duration` - "wall time, usually in a unit such as `seconds`".
- `cpu` - "CPU usage, usually in a unit such as `cpu-seconds`".
- `memory_requested`, `max_executor_memory`, `input_pixel`, `network_received`,
  `cpu_utilization_ratio` and `total_stage_failures` are **backend-specific additions** (the
  core specification allows additional metrics but does not define their computation).

Consequences for this diagnosis:

1. **`memory` is not peak RAM.** 8,017,920 mb-seconds over 955 s means an average aggregate of
   about 8,396 MB (~8.4 GB, decimal) over the job's lifetime. It gives no information about
   the peak at any instant, the peak of any single executor, or whether any container hit a
   limit. Dividing by duration only recovers a lifetime average.
2. **`memory_requested` is also an integral** (4,915,200 mb-seconds over 955 s = ~5.15 GB
   average). The ratio `memory / memory_requested` (1.63) compares two integrals, not usage
   against a container limit.
3. **Exceeding `memory_requested` did not cause the finished jobs to fail:** the six finished
   jobs report ratios of 1.00, 2.17, 2.80, 6.43, 6.43 and 18.00 with
   `total_stage_failures = 0`, and the accepted Task 30 S2 export came from a job with ratio
   2.80. The Task 32 ratio of 1.63 is therefore **not evidence of an out-of-memory kill**.
4. **`max_executor_memory`** (0.51-2.30 GB for the finished jobs) is the only reported
   per-executor peak-like quantity; it is **absent for the failed job**, so no per-executor
   peak can be checked.
5. **`cpu = 870 cpu-seconds` over 955 s** means the reported CPU-time is slightly below one
   CPU-second per wall second for the whole run - a long, low-throughput execution compared
   with the ~70-85 s Task 30 S1 runs. The identical `cpu = 1800` / `memory = 5,529,600`
   values across finished jobs suggest accounting caps/normalisation, so these figures
   should not be converted into precise executor counts.
6. **`costs = 6`** is the billed credit amount for the failed job (credits currency, per the
   backend root document). It is an accounting outcome, not a failure indicator.

Any statement of the form "the job used 8.4 GB against a 5 GB limit and was OOM-killed" would
be **unsupported** by these metrics. The data neither establishes nor excludes an OOM kill.

### 2.4 Confirmed causes vs hypotheses

**Confirmed:**

- The backend accepted, queued and ran the approved 5-node graph `b017629c...` (whose only
  difference from the earlier S1 graph is the EPSG:6933 load extent) and terminated it with
  `status = error` after 955 s, with no error message and no logs exposed by the API.
- No export was produced or is retrievable (`GET /jobs/{id}/results` -> 400).
- The job ran on the same backend deployment version as the Task 30 S1 jobs that finished in
  69-85 s (and produced shifted exports that were rejected on transform).
- The job's missing progress and executor/stage telemetry distinguish it from every finished
  job; its reported memory total is lower than the finished Task 30 S1 jobs; its ratio to
  requested memory is within the range seen in finished jobs.
- The Sentinel-1 acceptance gate (grid, dates, bands, dtypes, values, nodata, RTC provenance)
  was never reached on data; the repaired graph's exact frozen-grid alignment remains
  **unverified on real Sentinel-1 data**.

**Hypotheses (not confirmed - the available API evidence cannot separate them):**

| Hypothesis | For | Against / limits | Status |
|---|---|---|---|
| **H1 - Memory/resource limit hit** (e.g. executor OOM or allocation exceeded at a stage peak) | The job stopped abnormally; executor/stage telemetry and progress are absent; the workload is large (ten ~1.25 GB GRD scenes; a single native IW scene is ~4.25e8 px per band, i.e. order 1.7 GB per band as float32 if fully materialised) | `memory / memory_requested` = 1.63 is well inside the range of jobs that finished (up to 18.00); lifetime-average memory 8.40 GB is **lower** than the 65-80 GB of the finished Task 30 S1 jobs; peak RAM is not reported for the failed job; no OOM/kill message is exposed | **Unconfirmed, not the leading explanation on the numbers alone** |
| **H2 - Backend execution path changed by the EPSG:6933 load extent** (e.g. the S1 `load_collection` with a non-native-CRS bbox loads/reprojects differently, runs far longer or hits a backend bug/limit in that path) | The only graph difference vs the three finished Task 30 S1 jobs is the 5-value `spatial_extent` change; wall time jumped from 69-85 s to 955 s; **all else (deployment version, temporal window, properties, bands, RTC, resample, clip, save) is identical** | The intended effect of the Task 31 change is a load-time layout anchor in the target CRS; the same extent works for S2 (accepted); the backend internals are opaque and no stage-level information exists; the API exposes no error text | **Leading hypothesis to raise with CDSE support; unconfirmed** |
| **H3 - RTC (`sar_backscatter`) failure** (orphan/DEM retrieval, terrain-correction stage error) | RTC is the heaviest S1-specific node and is the only process not exercised by the accepted S2 job | The same RTC node with identical parameters (`gamma0-terrain`, `COPERNICUS_30`, `noise_removal=True`) completed 3x in 69-85 s on the same deployment 7 h earlier (Task 30 S1, even though the export grid was shifted by 5 m); no RTC error message exists (`logs = []`) | **Possible contributor to a slow/failed stage; not confirmed** |
| **H4 - Temporal aggregation (ten-date cube in one job)** | The job requested a 10-date cube; wall time is ~11-14x the single-attempt Task 30 time; if the backend materialises dates concurrently, the temporal fan-out multiplies memory | The same 10-date temporal extent, properties and graph structure finished 3x in 69-85 s and produced 10 GeoTIFFs in Task 30; no temporal reducer exists in the graph, so the backend is free to evaluate per date and was able to produce per-date files before; no direct measurement of per-date memory exists | **Unconfirmed; addressed directly by the Option 2 design** |
| **H5 - Output writing failure** (GTiff write/save_result) | `save_result` is the last stage; a failed write would leave no export | No output-side message exists; the AOI raster is tiny (437 x 575 px, ~1.0 MB per float32 band, ~2 MB per date, ~20 MB for ten dates), so output buffering is negligible; `save_result` is identical to the Task 30 graph that wrote 10 files; `GET /results` returns `JobNotFinished` (generic message for a non-finished job), not a partial result | **Unlikely as the primary cause; unconfirmed** |
| **H6 - Transient backend/infrastructure failure** (executor loss, preemption, cluster issue) | Common cause of `error` without logs; would explain missing telemetry; backend offers no diagnosis | Cannot be confirmed or excluded from the API; no other jobs were running and the deployment version is unchanged; the job's long runtime and low CPU rate could also reflect a stuck/starved stage | **Cannot be excluded** |

### 2.5 What the failure does **not** establish

- It does **not** show that the repaired graph is wrong: the graph is byte-identical to the
  approved one and all other nodes match the Task 30 graph; no export was produced, so the
  grid alignment of `b017629c...` on real S1 data is **unverified**, not disproved.
- It does **not** establish an OOM kill or any specific memory limit (section 2.3).
- It does **not** show that the S1 collection, RTC processing or the 10-date export are
  intrinsically broken on CDSE: the Task 30 S1 jobs finished and produced ten GeoTIFFs each
  (rejected only on a 5 m grid shift) on the same deployment.
- The absence of logs is an API observation, not a statement that the backend recorded no
  diagnostics internally; CDSE support may be able to see more for job
  `j-2612250821474e9ea4a1559a6bb4c5db`.

## 3. Part 2 - Can the ten pinned acquisitions be processed independently?

### 3.1 Scientific feasibility: yes

- **RTC is per acquisition.** `sar_backscatter` (gamma0-terrain, COPERNICUS_30,
  noise_removal=True) is an element-wise operation over the cube's time dimension; the graph
  has no temporal reducer, composite or cross-date operation. The existing implementation
  already receives **one GeoTIFF per date** from the backend (`save_result` on a 10-date cube)
  and composites the dates locally only during `assemble`.
- **Each pinned date isolates exactly one product.** The ten pinned looks are S1A ascending
  relative-orbit 30 IW GRDH acquisitions at ~17:45 UTC on 2018-07-06, 07-18, 07-30, 08-11,
  08-23, 09-04, 09-16, 09-28, 10-10 and 10-22. A single-day left-closed window
  `[day, day+1)` combined with the **unchanged** frozen `S1_PROPERTIES` (`platform =
  sentinel-1a`, `sat:orbit_state = ascending`, `sat:relative_orbit = 30`,
  `sar:instrument_mode = IW`, `product:type = IW_GRDH_1S`, `processing:version = 01.00`)
  matches exactly the pinned item for that date. The other S1 candidates in the window are
  excluded by these same frozen predicates: the descending R124 passes (wrong orbit state and
  relative orbit) and the S1B ascending pass on 2018-09-22 (wrong platform).
- **No scientific parameter needs to change.** Target grid (EPSG:6933, 437 x 575, 20 m,
  transform `(20, 0, 799360, 0, -20, 779980)`, bounds `(799360, 768480, 808100, 779980)`),
  load extent (`{west 799360.0, south 768480.0, east 808100.0, north 779980.0, crs 6933}`),
  bands (`VV`, `VH`), RTC parameters and DEM, resample (`bilinear`, 20 m, upper-left),
  `filter_bbox` and `save_result` GTiff stay exactly as in graph `b017629c...`; the only
  parameter that differs per job is the **load window**, narrowed from the full wet window to
  one pinned date (the union of the ten single-day windows is exactly the ten pinned looks).
- **Caveat on equivalence:** because the same RTC and resampling operations are applied to
  the same single acquisition, the scientific method is unchanged. Byte-identical output to a
  hypothetical successful 10-date run cannot be asserted without backend documentation or a
  test, and is not required: each per-date export is subjected to the same frozen-grid export
  gate before it is accepted. No accepted S1 export exists yet to compare against.

### 3.2 What the current workflow supports today

| Component | Current behaviour | Supports single-date jobs today? |
|---|---|---|
| `build_s1_graph()` / `build_graphs()` | One flat 5-node graph with `temporal_extent = ("2018-07-01", "2018-11-01")` (10 dates); SHA `b017629c...` | **No** - no per-date parameterisation in the workflow |
| `plan_wet_processing()` | 5 steps: `preflight`, `s2_fallback`, `s1_stack`, `validate_exports`, `assemble`; `remote_step_ids = ["s2_fallback", "s1_stack"]`; one `expected_exports.s1_stack` block | **No** - one S1 step / one S1 job |
| `run_preflight()` / `graph_audit()` | Audits two graphs; remote gate posts both to non-submitting `POST /validation`; plan records two graph SHAs | **No** - would need ten per-date graphs audited/validated |
| `_remote_step_locked()` | Generic per-step lifecycle: marker/title from `(step_id, graph_sha)`, `POST /validation`, claim/adopt active job, start, poll, download, validate, accept, quarantine, retry to `max_attempts`, resume without duplicate jobs | **Mechanically reusable** as-is for any new `step_id` |
| State (`state.json`) | Five fixed steps, one `s1_stack` record with `attempts = 4` and 4-entry `job_history`; `active_job`; single-job lock | **No** - one S1 step; no per-date records |
| `validate_s1_export(export_dir)` | Requires **exactly 10 GeoTIFFs** in one directory covering exactly the ten pinned dates; per-file grid/band/dtype/value/date/sha checks | **No** - single-date export would fail the count check; per-file checks are reusable by refactoring |
| `validate_exports_step()` | Re-validates/re-hashes one accepted dir per step, compares to recorded digests; writes `validation.json` | **No** - expects one `s1_stack` accepted dir |
| `assemble_wet_stack()` | Reads one accepted `s1_stack` dir (`_accepted_export(root, state, "s1_stack")`), indexes files by `acquisition_date`, writes 38 rasters + manifest; direct provenance fields `openeo_job_id`, `graph_sha256`, `sources.exports.s1_stack`, `qc.openeo_exports.s1_job_id/s1_graph_sha256` | **No** - one job id / one graph SHA per S1 export |
| `assemble_wet_stack()` + manifest schema | Per-look `openeo_job_id`/`graph_sha256`, `sources.exports.s1_stack`, `qc.input_integrity`, `qc.openeo_exports` | Single-value fields would need to become per-date maps/lists |
| Lock / active-job guard | One active job at a time enforced by `state.active_job`, `SingleJobLock`, and remote `GET /jobs` active check before `POST /jobs` | **Yes** - unchanged and sufficient for ten sequential jobs |
| Tests `tests/test_openeo_wet_workflow.py` (41 tests) | Assert 5-step plan, one S1 step/graph, single S1 job lifecycle, manifest single `s1_job_id`, etc. | **No** - would need updating plus new per-date tests |

The current workflow therefore **cannot** execute the proposed ten-job approach without code
changes; Task 33 makes none (Part 5).

## 4. Part 4 - Evaluation of the implementation options

### 4.1 Option 1 - one job processing all ten acquisitions (current workflow)

- **Expected memory benefit:** none relative to the current design - it is the current
  design, and its most recent execution (graph `b017629c...`) ended in backend `error`.
  Repeating it is justified only if the failure is shown to be transient (H6) and not tied
  to the graph/load extent; at present that is not known.
- **Remote jobs:** 1 S1 job per attempt (plus 0 S2 jobs; the accepted S2 export is reused).
- **Processing / export overhead:** lowest - one job set-up, one queue/start cycle, one
  download, one 10-file validation pass.
- **Failure and recovery:** all-or-nothing. The Task 32 failure delivered 0/10 dates, used
  955 s and 6 credits, and exhausted attempt 4. Any single-date or stage failure loses the
  whole attempt; a retry repeats all ten acquisitions.
- **Current workflow support:** **yes**, fully implemented and tested; no change needed.
- **Required changes:** none for the code path - but a fresh approval would be needed to
  re-run the same graph (counter 4 is exhausted at `--max-attempts 4`), and no new
  information would be produced unless the failure cause is first addressed.
- **Assessment:** not recommended as the next step while the cause is unresolved.

### 4.2 Option 2 - ten sequential single-date jobs (recommended)

- **Expected memory benefit:** if the backend materialises the temporal cube (multiple dates
  loaded/processed concurrently within one job), each job now carries one acquisition instead
  of ten - up to ~10x less temporal fan-out for the source-scene working set. Order-of-magnitude
  scale: one native IW GRDH scene is ~250 km x 170 km at 10 m (~4.25e8 px per band; ~1.7 GB
  per band as float32, ~3.4 GB for VV+VH if fully materialised), whereas the AOI output is
  only 437 x 575 px (~1.0 MB per float32 band). If, instead, the backend already evaluates
  dates independently inside one job, the per-job peak is set by one acquisition and the
  benefit is small; the benefit is therefore **conditional on the backend's execution
  strategy, which is not documented**, and the design does not assume it. Per-acquisition
  source-scene/RTC/DEM cost remains in every job.
- **Remote jobs:** **10** nominal S1 jobs (one per pinned date) in the happy path; 0 new S2
  jobs. With a per-date attempt budget of `M` (`--max-attempts M`), a failing date may add up
  to `M - 1` extra jobs for that date; the workflow stops at the first date that exhausts
  its budget. Example budgets: `M = 1` -> at most 10 jobs, no retries; `M = 2` -> at most 20
  jobs in the pathological case (workflow stops at the first date that fails twice).
  Ten non-submitting `POST /validation` calls (one per per-date graph) precede submission;
  they are not jobs.
- **Processing / export overhead:** higher than Option 1: ten job creations, queue/start
  cycles and downloads, ten per-date validations plus one aggregate validation, and possibly
  repeated back-end retrieval of DEM/orbit auxiliary data per job. The AOI-clipped exports
  are small (~2 MB per date based on the rejected Task 30 GeoTIFFs, ~1.8 MB each), so
  download and validation cost is negligible; the added latency is dominated by 10x job
  start-up/queueing and scheduling.
- **Failure and recovery:** per-date isolation. Nine accepted dates survive a failure of the
  tenth; failed downloads are quarantined per date (`.../attempt_<n>_rejected/`), and a
  resumed run re-validates/re-hashes completed dates without re-submitting them and retries
  only the incomplete date(s). The workflow stops at the first date that exhausts its budget
  and does not submit later dates, so a systematic failure (e.g. one that affects every
  single-date job in the same way) costs one date's budget, not ten. The number of
  independent failure events is higher (10 jobs -> more chances of a transient failure), but
  each failure is cheap and localised; no assembly occurs until all ten dates are accepted.
- **Current workflow support:** **no** (section 3.2).
- **Required changes (for a later, separately approved implementation task):**
  1. **Graph builder:** `build_s1_date_graph(day)` - the same five nodes and arguments as
     `build_s1_graph()`, with `load_s1_grd.temporal_extent = [day, day+1)`; keep
     `build_s1_graph()` (10-date reference graph, `b017629c...`) for audit/regression and
     record the ten deterministic per-date graph SHA-256s in the plan.
  2. **Plan:** replace the single `s1_stack` remote step with ten first-class remote steps
     (`s1_20180706`, ..., `s1_20181022`) plus the existing local `validate_exports` and
     `assemble`; update `remote_step_ids`, `expected_exports`, `step_count` and output paths.
  3. **Preflight / audit:** `graph_audit` (or a per-date variant) runs all existing S1 checks
     on every per-date graph, with `load_temporal_pinned` requiring `[day, day+1)` and the
     day matching a pinned date; the remote non-submitting `POST /validation` gate validates
     the ten per-date graphs (plus S2); plan/preflight JSON regenerated.
  4. **State management:** new state schema (e.g. schema 2) with per-date step records
     (`status`, `attempts`, `job_id`, `accepted_dir`, `validation`, `job_history`), one
     `active_job` (step id = date step id) and the existing lock. **Migration without
     resetting history:** preserve the existing `steps.s1_stack` record unchanged (status
     `failed`, attempts 4, 4-entry `job_history`) as a read-only legacy record (e.g.
     `s1_stack_legacy` or `steps.s1_stack` kept alongside the new `s1_<date>` steps); the
     four old attempts stay attributed to the single 10-date graph and are **not** copied to
     any date step, whose counters start at 0. `max_attempts` applies **per date**; this
     semantics change must be documented in `--help`, the plan and the run log.
  5. **Validation:** refactor the per-file checks of `validate_s1_export` into a reusable
     single-file validator and add `validate_s1_single_export(export_dir, expected_date)`:
     exactly one GeoTIFF, all existing checks (GTiff, EPSG:6933, 437 x 575, frozen transform,
     2 bands VV/VH in order, float dtype, no inf, positive finite pixels in both bands,
     exactly the pinned acquisition date from STAC metadata or filename, SHA-256 / STAC asset
     integrity); no check relaxed. Each date export is validated immediately after download
     and only then accepted, mirroring the current S1 success/rejection branch. The existing
     10-file `validate_s1_export` remains the aggregate gate (exactly the ten pinned dates,
     one file each, no duplicates, no missing/unexpected dates).
  6. **Aggregate accepted view and assembly:** after all ten dates are accepted, form the
     stack input from the ten per-date accepted exports - recommended: a combined accepted
     directory under `exports/s1_stack/accepted/` holding byte-identical copies (or hard
     links) of the ten accepted GeoTIFFs, each re-hashed against its per-date acceptance
     digest, plus the aggregate `validation.json`; then the existing `validate_s1_export` and
     `assemble_wet_stack` run on a single directory with the numerically sensitive assembly
     code unchanged. Alternative: pass ten `(dir, validation)` records into
     `assemble_wet_stack` and adapt its S1 decode loop (slightly more code in the assembly
     path).
  7. **`validate_exports_step`:** re-validate S2 and all ten per-date exports, re-hash every
     file, confirm the union covers exactly the ten pinned dates, and write `validation.json`
     with per-date provenance (job id, attempt, graph SHA, accepted dir, file SHA-256).
  8. **Manifest provenance:** replace the single-value S1 fields with per-date records:
     `radar` per-look `openeo_job_id`/`graph_sha256`, `sources.exports.s1_stack` (list or
     `per_date` map with job id, attempt, accepted dir, validation sha, graph sha, file),
     `qc.openeo_exports.s1_job_id`/`s1_graph_sha256` (lists/maps), and the `sources.state_file`
     / validation SHA-256 references; all 38 raster definitions, `qc`, `g7_assessment`,
     `recipe` and `limitations` content stay unchanged. Decide explicitly whether the
     manifest `schema_version` stays 1 (additive fields) or increments to 2.
  9. **CLI / docs / `LIMITATIONS`:** describe the ten-step S1 route, the per-date budget, the
     legacy counter note and the expected job count; update `STOPPED_AT` wording if needed.
  10. **Tests:** add per-date graph determinism/audit tests; single-date validator
      accept/reject cases (grid shift, wrong date, missing band, non-float, inf, non-positive
      pixels, 2-file directory); partial progress and resume (completed dates not
      re-submitted; failed date quarantined and retried; stop at exhausted date); legacy
      `s1_stack` history preserved; manifest provenance for ten job ids; update the existing
      tests that assert the 5-step plan / single S1 step (`test_plan_shape_and_expected_contracts`,
      `test_run_completes_sequential_single_active_jobs`, manifest/CLI tests, etc.).
      Full suite baseline before the change: 489 OK / 5 skipped (module 41).

### 4.3 Option 3 - smaller spatial chunks (tiling), if supported and justified

- **Expected memory benefit:** low for this AOI. The frozen grid is 437 x 575 px
  (251,275 px, 100.51 km2; the AOI spans 8.74 km x 11.5 km at 20 m). One float32 band is
  ~1.0 MB (437 x 575 x 4 B = 1,005,100 B); both VV/VH bands and all ten dates total
  ~20 MB. Dividing that output buffer into tiles cannot explain or fix a memory problem. A
  benefit would exist only if the backend pushes the sub-extent down to the **source GRD
  read** so each chunk reads a smaller window of the native scene and the RTC/reprojection
  is windowed per chunk - plausible in principle, undocumented for this backend, and
  unverified; the per-scene RTC/DEM work would otherwise still run per chunk. Splitting
  into, say, 4 tiles per date yields 40 jobs, each still needing source-scene access.
- **Remote jobs:** 10 x N (N = number of chunks; e.g. 40 for 4 tiles) per full pass, plus
  retries - each an independent failure point.
- **Processing / export overhead:** highest: N times more job set-up, queueing, polling,
  downloads and validations; repeated DEM/orbit auxiliary fetches; plus a local mosaic step
  and seam checks. Every chunk must keep the exact frozen lattice: chunk extents would have
  to be aligned to the 20 m frozen lattice so that the backend's "requested corner anchors
  the layout" behaviour (Task 31 evidence) still places every pixel on the frozen grid
  (`(20, 0, 799360, 0, -20, 779980)`); any rounding to tile-friendly extents would shift or
  resample pixels and break the frozen-grid contract.
- **Failure and recovery:** finest granularity (a failed chunk only blocks its date), but
  many more failure events; recovery needs per-chunk state; the mosaic must be bit-exact
  (no resampling, no overlap/gap) and is an additional place where a silent seam error could
  pass unnoticed unless separately validated.
- **Current workflow support:** **no** - nothing supports sub-AOI extents, chunk grids,
  mosaicking or seam validation.
- **Required changes:** all Option 2 changes, plus a frozen chunk definition (aligned to
  20 m), per-chunk graph extents, per-chunk validation (including anchoring), an exact
  mosaic + seam validation step, manifest changes for chunks and mosaic provenance, and
  tests. Substantially more complexity for an unproven benefit on a 100 km2 AOI.
- **Assessment:** **not recommended** now. Revisit only if per-date jobs fail with evidence
  (e.g. backend stage diagnostics) that spatial windowing reduces the failing resource.

### 4.4 Comparison summary

| Criterion | Option 1: one 10-date job (current) | Option 2: ten sequential single-date jobs | Option 3: spatial chunks (10 x N jobs) |
|---|---|---|---|
| Expected memory benefit | None vs current; same graph already errored | Up to ~10x less temporal fan-out **if** the backend holds multiple dates concurrently; modest/none if it already evaluates per date; per-scene RTC cost remains | Negligible for the output (437 x 575 px, ~2 MB/date); only helps if source reads are windowed per chunk - unproven |
| Remote jobs | 1 per attempt (S2 reused) | **10** nominal; +1 per retry of a date; stops at first exhausted date (budget `M` per date, max 10 x `M`) | 10 x N (e.g. 40) nominal; + retries; many more failure points |
| Processing / export overhead | Lowest (1 set-up, 1 download, 1 validation) | Moderate: 10x set-up/queue/download; 10 per-date validations + 1 aggregate; exports tiny | Highest: N x Option 2 overhead + mosaic + seam validation + repeated aux fetches |
| Failure / recovery | All-or-nothing; 1 failure loses all 10 dates (Task 32: 0/10, 955 s, 6 credits) | Per-date isolation; accepted dates preserved; resume retries only incomplete dates; systematic failure costs one date's budget | Finest isolation but most failure events and seam/mosaic risk |
| Current workflow support | Yes | No | No |
| Required changes | None (needs diagnosis + fresh approval; repeats failed graph) | Graph builder per date, 10 plan steps + preflight audit, per-date state (legacy S1 record preserved), per-date validation, aggregate gate + combined accepted view, manifest provenance, tests, plan/preflight regeneration | All of Option 2 + chunk grid, per-chunk anchoring checks, exact mosaic + seam validation, manifest/tests |
| Verdict | Not recommended while cause unresolved | **Recommended - safest technically feasible low-memory option** | Not recommended now |

### 4.5 Recommendation

**Adopt Option 2 (ten sequential single-date jobs) for a later, separately approved
implementation and execution task**, provided the researcher accepts that:

- the memory benefit is **conditional** on the backend's undocumented execution strategy
  (it directly targets temporal fan-out and strictly reduces per-job input scope without
  touching any scientific parameter);
- it is **not guaranteed to cure** a failure whose cause is unrelated to temporal fan-out
  (e.g. a backend bug in the EPSG:6933 S1 load path or an RTC-stage issue);
- the first execution should use a deliberately small exposure - e.g. `--max-attempts 1`
  per date so that a systematic failure stops after **one** job - and CDSE support should be
  asked about job `j-2612250821474e9ea4a1559a6bb4c5db` (and, if it recurs, the first
  per-date job) before any further retries;
- the current 10-date graph `b017629c...` and its counter (4) are preserved as history and
  not reused or reset.

## 5. Scientific consistency safeguards (Part 3)

Unchanged by the proposed design - all are frozen constants or graph parameters in
`pilot/processing/openeo_wet_workflow.py`:

| Element | Frozen value (unchanged) | How the per-date design keeps it |
|---|---|---|
| Target CRS / grid | EPSG:6933, 437 x 575, 20 m, transform `(20, 0, 799360, 0, -20, 779980)`, bounds `(799360, 768480, 808100, 779980)` | Same `resample_spatial`, `filter_bbox`, and EPSG:6933 load extent in every per-date graph; per-file validator checks the exact grid/transform |
| Acquisition dates | `2018-07-06, 2018-07-18, 2018-07-30, 2018-08-11, 2018-08-23, 2018-09-04, 2018-09-16, 2018-09-28, 2018-10-10, 2018-10-22` | One job and one `[day, day+1)` window per date; aggregate gate rejects missing, duplicate or unexpected dates; no date dropped or substituted |
| Orbit / platform predicates | `sentinel-1a`, `ascending`, relative orbit `30`, `IW`, `IW_GRDH_1S`, processing version `01.00` | Identical `_properties_graph(S1_PROPERTIES)` in every per-date graph; per-date export date must equal the pinned date |
| Bands | `VV`, `VH` (both retained, float32 linear gamma nought) | Same `bands: ["VV", "VH"]` and `save_result`; per-file validator checks 2 float bands, names/order VV then VH, no inf, positive finite pixels |
| RTC and DEM | `sar_backscatter(coefficient="gamma0-terrain", elevation_model="COPERNICUS_30", noise_removal=True)` | Same single `sar_backscatter` node between load and resample in every per-date graph; `graph_audit` re-checks it per date |
| Nodata / output definitions | Gamma nought linear GTiff export with NaN nodata; local dB conversion, quality masks, compositing, 38-raster layout, six-class legend, `STOPPED_AT` and classification note unchanged | No change to `assemble_wet_stack`, export decoding or output definitions; assembly consumes the same 10 files/values |
| Resolution / validation | 20 m; frozen-grid gate, date/count gate, band/dtype gate, value gate, SHA-256 and STAC integrity checks | No resolution reduction; every existing per-file check is applied to each single-date export and the aggregate 10-file gate remains; no tolerance widened |
| Classification framework | Not fitted; `fit_permitted = false`; no reference samples | Not touched; Task 33 and any future execution remain pre-classification |

Explicitly **not** proposed: reducing resolution, dropping dates, changing orbit direction,
substituting sensors, weakening validation, or altering the RTC/DEM chain.

## 6. Authorization boundary and integrity confirmations (Parts 5 and 6)

| Check | Result |
|---|---|
| Remote jobs submitted in Task 33 | **0** - only read-only metadata requests: `GET /` (backend root), `GET /jobs` (list; within the comparison script, 7 total / 0 active - unchanged from the Task 32 closing state), `GET /jobs/{id}` (7 job records + re-fetch of 4 graphs), `GET /jobs/{id}/logs` (failed job; `[]`), `GET /jobs/{id}/results` (failed job; HTTP 400, no download). No `POST`, no job creation/start, no result download |
| Sentinel-1 data downloaded / processed | **0** |
| Attempt counters | `s1_stack = failed, attempts 4`; `s2_fallback = complete, attempts 3`; `validate_exports`/`assemble = pending, 0`; `active_job = null`; state `updated_at_utc = 2026-12-25T08:47:57Z` - **unchanged** since Task 32 (state file not rewritten) |
| Accepted S2 export | `exports/s2_fallback/attempt_3/openEO_2018-10-27Z.tif`, 3,689,601 B, sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793` unchanged; `validation.json` `valid: true`, `warnings: []` |
| Rejected exports | S1 `attempt_{1,2,3}_rejected/` (10 GeoTIFFs each, sample `openEO_2018-07-06Z.tif` sha256 `59e303fc6d963732...`, 1,795,469 B) and S2 `attempt_{1,2}_rejected/` preserved; no `s1_stack/attempt_4` directory exists (nothing to quarantine) |
| Dry outputs | **143/143** baseline files unchanged (678,848,152 B); **12/12** Task 22 dry stack outputs match their manifest |
| Ledger / lock | `used_bytes = 480,352,344` unchanged; no `data/single_job.lock`; no active job |
| Wet stack / classifier | no `data/processed/PILOT-OBU-2018-WET/`, no `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json`, 0/38 rasters, no classifier fitted |
| Source code / tests / graphs | unchanged from commit `d8328c1`; the S1 graph `b017629c...` and S2 graph `5112f2eb...` are unchanged (recomputed from the module) |
| Credentials / URLs | credentials never printed; no pre-signed URLs or secrets written to tracked files; `data/` and `.env` remain untracked/ignored |

## 7. Remaining limitations of this diagnosis and design

- **Cause unresolved.** The CDSE openEO API exposes no error message, no logs
  (`{"level":"debug","logs":[],"links":[]}`) and no stage/executor telemetry for
  `j-2612250821474e9ea4a1559a6bb4c5db`; the hypotheses in section 2.4 cannot be separated
  without backend-side information from CDSE support.
- **Memory metrics are integrals, not peaks** (section 2.3); the failed job's
  `max_executor_memory` is missing, so no peak comparison is possible. The reported
  `cpu`/`memory` values for finished jobs include apparent caps/normalisation whose meaning
  is not documented.
- **The repaired graph's frozen-grid alignment remains unverified on real Sentinel-1 data**;
  Task 31's graph validation and this diagnosis are not export validation.
- **The Option 2 memory benefit is a reasoned expectation, not a measurement.** It is not
  known whether the backend holds multiple dates concurrently or evaluates them separately;
  the native-scene arithmetic in section 4.2 is an order-of-magnitude scale argument, not
  backend telemetry. Per-date jobs could still hit the same failure if it is unrelated to
  temporal fan-out.
- **Spatial tiling was not tested** and the backend's bbox push-down behaviour for
  `SENTINEL1_GRD` with an EPSG:6933 load extent is undocumented.
- **Job count and credit exposure for Option 2** depend on the per-date attempt budget: 10
  jobs nominal (up to 10 x M before the workflow stops at the first exhausted date; the
  Task 30/32 jobs cost 4-6 credits each, so cost is not currently the limiting resource, but
  no billing investigation or cost estimate is made here).
- Existing scientific limitations stand unchanged: the single accepted S2 fallback
  (2018-10-27) is 57.97 % cloudy, so the G7 S2 usable-observation floor is not met
  (report-only flag); backend `sar_backscatter` is not byte-identical to the local
  `sarsen`/GLO-30 RTC chain; the engineering water class is an unfitted diagnostic; the
  six-class legend is unchanged and no accuracy claim is made; the manual route and
  reference-sample campaign remain independent paths; wet-season classification fit remains
  unauthorised.

## 8. Exact next step - requires fresh explicit researcher approval

**Nothing may be submitted, re-run or implemented before a fresh explicit researcher
decision.** Recommended sequence:

1. **Researcher / CDSE support (no new job needed):** open a CDSE support query for job
   `j-2612250821474e9ea4a1559a6bb4c5db` (Sentinel-1, graph `b017629c...`, status `error`,
   `created 2026-12-25T08:21:47Z`, `updated 08:37:47Z`, 955 s, cpu 870 cpu-s, memory
   8,017,920 mb-s vs memory_requested 4,915,200 mb-s, `progress` and executor telemetry
   absent, logs `[]`, results 400 `JobNotFinished`) and ask for the stage/executor failure
   reason (memory limit, backend error, timeout or infrastructure).
2. **Researcher decision on the design:** if the failure cause is a memory/resource limit
   tied to the ten-date cube (or remains unresolved and a lower-memory attempt is judged
   worthwhile), approve a separate **Task 34 implementation** of Option 2 (ten sequential
   single-date jobs, as specified in section 4.2) with **no remote job submission** in that
   implementation task; after review of its offline tests/preflight, approve execution with
   a small per-date exposure, e.g. `--max-attempts 1` first (at most 10 jobs, one per date,
   stopping at the first failure).
3. **If CDSE support identifies a different cause** (e.g. a backend-side defect in the
   EPSG:6933 S1 load path or an RTC-stage failure), follow that finding before any
   re-execution: a workaround or a fix from the backend side would be preferred to spending
   further attempts, and Option 1 (the unchanged graph) could only be re-run if the failure
   is confirmed transient. Tiling (Option 3) is not recommended unless diagnostics show
   spatial windowing reduces the failing resource.
4. **Independent alternatives remain available:** the manual route (download the 11
   registered products and run `python -m pilot.processing.wet_workflow --run`) and the
   reference-sample campaign. No wet-season classification fit is authorised until an
   accepted wet stack exists.

## 9. Files changed and checks

| File | Change |
|---|---|
| `docs/reports/task33_s1_backend_failure_diagnosis_and_low_memory_design.md` | this diagnostic/design report |
| `docs/reports/progress_report.md` | Task 33 section (§5f) appended; resources/test/open-items updated |
| `docs/reports/decision_log.md` | Task 33 section appended |

No code, graph, test, state, manifest or `data/` file was changed or staged. Checks run on
the unchanged code: full suite **489 tests OK / 5 skipped** (255.2 s, system Python 3.12;
`tests/test_openeo_wet_workflow.py` 41 tests); secret scan over tracked files clean except
the pre-existing benign items (`X-Amz-Security-Token` header-name prose in reports and dummy
fixture strings in two tests); `.env` and `data/` untracked/ignored.
