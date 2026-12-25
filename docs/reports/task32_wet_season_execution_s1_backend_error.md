# Task 32 - Execute repaired Sentinel-1 wet-season processing: S1 backend job errored, nothing exported, nothing assembled

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018-2025)
**Cell:** `PILOT-OBU-2018-WET` (wet-season window 2018-07-01 .. 2018-10-31, inclusive)
**Date:** 2026-12-25
**Starting commit:** `aabf1c32c32f5fa7ec222ec98c5fb88586d96b04` (= `origin/main`, clean tree)
**Status:** **STOPPED - Sentinel-1 remote job ended with backend status `error`.** The
researcher-authorised command was executed; the accepted Sentinel-2 export was revalidated
and reused without a new S2 job; one new Sentinel-1 job (attempt 4, repaired graph
`b017629c...`) was created and ended with backend status **`error`** after ~16 minutes with
no export produced. **No Sentinel-1 export exists to validate** (the acceptance gate could
not run on data), **0 of 38 wet rasters were assembled**, no wet stack manifest exists, and
no classifier was fitted. No code, graph, product identity, date, AOI, grid or processing
parameter was changed.

| Item | Result |
|---|---|
| Approved command | `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 4` |
| Exit code (authorised run) | **1** - `RemoteJobFailed: s1_stack: remote job j-2612250821474e9ea4a1559a6bb4c5db ended with status error after 4 attempt(s)` |
| Sentinel-2 | revalidated and re-hashed, **reused without a new S2 job** (sha256 `943a00f1...` unchanged, `valid: true`) |
| Sentinel-1 new job | `j-2612250821474e9ea4a1559a6bb4c5db`, graph `b017629c76a2933d...`, attempt 4, **status `error`** |
| S1 export files | **0** (no attempt-4 export directory; nothing downloaded, nothing to quarantine) |
| S1 acceptance gate | **not reached** - no export data exists (graph validated in Task 31, but real-data validation did not occur) |
| Assembly | **withheld** - 0/38 wet rasters, no `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json`, no `data/processed/PILOT-OBU-2018-WET/` |
| Counters | `s1_stack = failed, attempts = 4` (exhausted at approved max 4, **not reset**); `s2_fallback = complete, attempts = 3` |
| Jobs after | **7 total, 0 active** (6 previous + 1 new errored S1 job) |
| State after | `updated_at_utc = 2026-12-25T08:47:57Z`, `active_job = null`, `validate_exports`/`assemble` pending |
| Integrity | S2 accepted export sha256 unchanged; rejected S1 attempts 1-3 and S2 attempts 1-2 preserved; dry outputs 143/143 (678,848,152 B); ledger 480,352,344 B; no lock; no wet stack |

---

## 1. Preconditions (verified before execution)

| Check | Result |
|---|---|
| HEAD / origin | `aabf1c32c32f5fa7ec222ec98c5fb88586d96b04` = `origin/main`; working tree clean |
| S1 graph SHA-256 | `b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f` = approved hash |
| S2 graph SHA-256 | `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd` = unchanged |
| Accepted S2 export | `data/openeo/PILOT-OBU-2018-WET/exports/s2_fallback/attempt_3/openEO_2018-10-27Z.tif` exists, sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793` |
| Rejected attempts | S1 `attempt_{1,2,3}_rejected/` (10 GeoTIFFs each, sample sha256 `59e303fc6d963732...`); S2 `attempt_{1,2}_rejected/` present |
| State before | `s2_fallback complete, attempts 3` (accepted `exports/s2_fallback/attempt_3`); `s1_stack failed, attempts 3`; `active_job = null`; `validate_exports`/`assemble pending`; `updated_at_utc = 2026-12-25T01:20:14Z` |
| Remote jobs before | `GET /jobs`: **6 total, 0 active** (2 Task 28 S2, 1 Task 30 S2 accepted, 3 Task 30 S1 rejected) |
| Dry baseline | **143/143** files match (678,848,152 B); ledger 480,352,344 B; no lock |

## 2. Execution and outcome

### 2.1 Authorised run

Command (exactly as approved, run once):

```
..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 4
```

- **Sentinel-2:** the resume path revalidated and re-hashed the accepted `attempt_3` export
  (`valid: true`, sha256 `943a00f1...` unchanged) and **created no new S2 job**.
- **Sentinel-1:** one new job was created with the repaired graph
  `b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f`:

| Field | Value |
|---|---|
| Job id | `j-2612250821474e9ea4a1559a6bb4c5db` |
| Title | `task27 PILOT-OBU-2018-WET s1_stack b017629c76a2` |
| Description | `task27:PILOT-OBU-2018-WET:s1_stack:b017629c76a2933d attempt=4 AOI-clipped derived exports only` |
| Created (backend) | `2026-12-25T08:21:47Z` |
| Start requested | `2026-12-25T08:21:51Z` |
| Status sequence (log) | created 08:21:51Z -> queued 08:22:07Z -> **error 08:37:48Z** |
| Updated (backend) | `2026-12-25T08:37:47Z` |
| Final status | **`error`** |
| Usage | duration 955 s; cpu 870 cpu-s; memory 8,017,920 mb-s; memory requested 4,915,200 mb-s; costs 6 |
| Backend logs | `job.logs()` returns `[]` - no error text exposed by the API |
| Export | none produced (`exports/s1_stack/` still contains only `attempt_{1,2,3}_rejected/`) |

- Submitted graph confirmed from the backend job record: five nodes (`load_s1_grd`,
  `s1_sar_backscatter`, `s1_resampled`, `s1_clipped`, `save_result_s1`); `load_s1_grd`
  `spatial_extent = {west 799360.0, south 768480.0, east 808100.0, north 779980.0, crs 6933}`;
  bands `["VV", "VH"]`; properties unchanged (ascending, relative orbit 30, IW, IW_GRDH_1S,
  processing version 01.00, sentinel-1a).
- Workflow log `data/openeo/PILOT-OBU-2018-WET/logs/s1_stack_attempt_4.log` (611 B) records
  the job creation, queue, status `error` and `ended with status error`.
- Workflow exit: **1**, `ERROR: RemoteJobFailed: s1_stack: remote job j-2612250821474e9ea4a1559a6bb4c5db ended with status error after 4 attempt(s).`
- State after the authorised run: `s1_stack = failed, attempts = 4` (exhausted at the
  approved `--max-attempts 4`; history `job_failed` at 08:37:48Z), `s2_fallback = complete,
  attempts = 3`, `active_job = null`, `validate_exports`/`assemble = pending`. The final
  `updated_at_utc = 2026-12-25T08:47:57Z` is the timestamp of the second invocation's
  offline-preflight history entry (see 2.2); no job or counter changed after the authorised
  run.

### 2.2 Accidental second invocation (reported transparently)

After the failure above, the same command was invoked a **second time** by the assistant
(not a new authorisation, not a deliberate retry). It exited 1 with:

```
ERROR: RemoteAuthError: CDSE openEO authentication failed: OidcException: Failed to obtain OIDC discovery document from 'https://identity.dataspace.copernicus.eu/auth/realms/CDSE/.well-known/openid-configuration': ConnectionError(... Failed to resolve 'identity.dataspace.copernicus.eu' ... getaddrinfo failed ...)
```

- This was a transient DNS failure on the CDSE identity host (the same intermittent DNS
  failure affected the precondition `GET /jobs` and one job-details query; connectivity was
  confirmed OK between failures and retries succeeded).
- The second invocation ran the offline preflight (9/9 gates; history entry
  `offline_gates_passed` at 08:47:57Z, which is also the state's final `updated_at_utc`),
  revalidated the accepted S2 export locally (log rewritten), and then failed at OIDC
  authentication **before any remote call that could create a job**: `GET /jobs` before and
  after shows the same 7 jobs (6 previous + 1 new errored job), 0 active; `s1_stack`
  attempts stayed **4**; no new job, no counter change.
- It only rewrote two local logs (`logs/preflight_attempt_1.log`, 575 B, and
  `logs/s2_fallback_attempt_3.log`); the accepted S2 export was re-hashed and is unchanged
  (sha256 `943a00f1...`).

### 2.3 Why the S1 job errored - what is known and what is not

- **Known:** the job was accepted by the backend, queued, ran for 955 s (cpu 870 s), and
  ended with `status = error`; the API exposes no error message (`job.logs()` = `[]`) and no
  export was produced. The job record reports memory usage of 8,017,920 mb-s against
  4,915,200 mb-s requested (average ~8.4 GB vs ~5.1 GB over 955 s, about 1.6x the requested
  allocation).
- **Not confirmed (hypotheses only):** the usage pattern is consistent with the job being
  terminated for exceeding its memory allocation (OOM-like), which would be a backend
  resource/environment failure rather than a grid-contract failure; a backend-side failure
  specific to the S1 collection with the new EPSG:6933 load extent cannot be excluded from
  the available evidence. The S2 graph requests the same EPSG:6933 extent and was accepted,
  and the earlier S1 runs (WGS84 extent, graph `da527911...`) reached `finished` in ~2 min,
  so the cause is not established. A definitive diagnosis needs the backend job logs
  (currently empty via the API) or a CDSE support query.
- **What this does NOT show:** no export was produced, so the repaired graph's exact
  frozen-grid alignment remains **unverified on real Sentinel-1 data**. Task 31's
  non-submitting graph validation (zero errors) is a graph check only and is not evidence
  about the exported raster.

## 3. Sentinel-1 acceptance gate

**Not reached - no export exists.** The gate requires an actual export (CRS, 437 x 575,
transform `(20, 0, 799360, 0, -20, 779980)`, bounds `(799360, 768480, 808100, 779980)`, ten
dates 2018-07-06 .. 2018-10-22, VV/VH float32, nodata, pixel values, provenance). None of
these could be checked on data because the backend job produced no output. Nothing was
resampled, reinterpreted or substituted to make a check pass.

## 4. Conditional validation and assembly

**Withheld** (only to run if S1 passes):

- `validate_exports` remains `pending` (attempts 0); `assemble` remains `pending` (attempts 0).
- **0 of 38** wet-season rasters assembled; `data/processed/PILOT-OBU-2018-WET/` absent;
  `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` absent.
- No classifier fitted, no reference samples invented, no six-class classification accuracy
  claimed; the existing processing/classification framework is unchanged.

## 5. Job accounting (after)

`GET /jobs`: **7 total, 0 active**:

| Job id | Step | Graph | Outcome |
|---|---|---|---|
| `j-2612250821474e9ea4a1559a6bb4c5db` | `s1_stack` | `b017629c76a2` | **error** (Task 32, attempt 4) |
| `j-2612250118184721b25dd9c6ad08150c` | `s1_stack` | `da5279110b5f` | finished -> rejected (Task 30, attempt 3) |
| `j-2612250116124befb7cfa5603f8876ce` | `s1_stack` | `da5279110b5f` | finished -> rejected (Task 30, attempt 2) |
| `j-261225011355453fbfe5baacac9010eb` | `s1_stack` | `da5279110b5f` | finished -> rejected (Task 30, attempt 1) |
| `j-2612250112184b6db863a1b43455f48f` | `s2_fallback` | `5112f2eb7aa9` | finished -> accepted (Task 30, attempt 3) |
| `j-26122306290040b4b1c2bb9a7aefb70f` | `s2_fallback` | `b3d22b2bb832` | finished -> rejected (Task 28, attempt 2) |
| `j-26122306273047e48d56bcd259ee186e` | `s2_fallback` | `b3d22b2bb832` | finished -> rejected (Task 28, attempt 1) |

Job history is preserved and appended: S1 `job_history` has attempts 1-3 `rejected`
(Task 30) and attempt 4 `error` (Task 32); S2 `job_history` unchanged (2 rejected + 1
accepted). Counters were not reset: `s1_stack` attempts = 4 (failed), `s2_fallback`
attempts = 3 (complete).

## 6. Integrity

| Check | Result |
|---|---|
| Accepted S2 export | unchanged: sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793`; `validation.json` `valid: true`, `warnings: []` |
| Rejected S1 exports | preserved: `attempt_{1,2,3}_rejected/`, 10 GeoTIFFs each, byte-identical (sample `openEO_2018-07-06Z.tif` sha256 `59e303fc6d963732...`) |
| Rejected S2 exports | preserved: `attempt_{1,2}_rejected/` |
| Attempt-4 export | none produced; no quarantine directory needed |
| Dry outputs | **143/143** baseline files unchanged (678,848,152 B); 12/12 Task 22 dry stack outputs unchanged |
| Ledger / lock | `used_bytes = 480,352,344` unchanged; no `data/single_job.lock`; `active_job = null` |
| Wet stack | absent (no manifest, no `data/processed/PILOT-OBU-2018-WET/`) |
| Secrets | credentials never printed; no signed URLs copied into tracked files; `data/` and `.env` gitignored; secret scan clean (see section 7) |

## 7. Tests and secret scan

- Code and graphs are unchanged from Task 31 (no code edit in Task 32); the full test suite
  was re-run: **489 tests OK, 5 skipped** (297.6 s, system Python 3.12) - identical to the
  Task 31 baseline (`tests/test_openeo_wet_workflow.py` 41 tests).
- Secret scan: 217 tracked files - clean (no `.env` secret value; `.env` and `data/` ignored
  and untracked; only pre-existing benign `X-Amz-Security-Token` header-name prose and dummy
  test fixtures).

## 8. Remaining scientific limitations

- Wet-season openEO stack does not exist: 0/38 rasters; no wet-season classification, no
  wet-season readiness re-run; the dry-season outputs are unchanged.
- The repaired S1 graph's frozen-grid alignment is **unverified on real data** (Task 31
  graph validation only; the Task 32 backend job errored with no export).
- Existing limitations stand unchanged: single S2A 2018-10-27 fallback is 57.97 % cloudy so
  the G7 S2 usable-observation floor (>= 3 acquisitions, >= 2 half-month bins) is not met
  (report-only flag); backend `sar_backscatter(gamma0-terrain, COPERNICUS_30,
  noise_removal=True)` is not byte-identical to the local `sarsen`/GLO-30 RTC chain; the
  engineering water class (VV < -17 dB) is an unfitted diagnostic; the six-class legend is
  unchanged and no accuracy claim is made; the manual route and reference-sample campaign
  remain independent paths.
- Wet-season classification fit remains unauthorised and blocked until an accepted wet
  stack exists.

## 9. Next step - requires fresh explicit researcher approval

**No further remote job may be submitted without a new approval.** The S1 counter is
exhausted at 4/4 (`--max-attempts 4`); the approved authorisation has been used and the run
failed. Options for the researcher:

1. **Diagnose the backend error first:** query CDSE support with job id
   `j-2612250821474e9ea4a1559a6bb4c5db` (status `error`, no logs exposed via API, usage
   8,017,920 mb-s vs 4,915,200 mb-s requested) to establish whether the termination was a
   memory/resource limit or another backend failure.
2. **If a retry is decided** (e.g. the error is judged transient), approve a new run with a
   higher budget, e.g.
   `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 5`
   (the S1 counter stands at 4 and is not reset; a resume re-validates the accepted S2
   export without a new S2 job and submits one S1 job with graph `b017629c...`; if it passes
   the frozen-grid gate the workflow validates and assembles 38 wet rasters + manifest,
   otherwise it quarantines and stops).
3. **If a resource/backend cause is confirmed**, a separately approved task may consider
   execution-side options (e.g. backend job options for memory) without changing the frozen
   research design; the manual route (download the 11 registered products and run
   `python -m pilot.processing.wet_workflow --run`) and the reference-sample campaign remain
   independent alternatives.

## 10. Files changed

| File | Change |
|---|---|
| `docs/reports/task32_wet_season_execution_s1_backend_error.md` | this report |
| `docs/reports/progress_report.md` | Task 32 section appended; resources/test/open-items updated |
| `docs/reports/decision_log.md` | Task 32 section appended |

No code, graph, test, manifest or `data/` file was changed or staged.
