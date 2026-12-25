# Task 35 - Execute ten sequential single-date Sentinel-1 openEO jobs, validate exports and assemble the wet-season observation stack

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018-2025)
**Cell:** `PILOT-OBU-2018-WET` (wet-season window 2018-07-01 .. 2018-10-31, inclusive)
**Date:** 2026-12-25
**Status:** **Complete - execution successful.** All ten single-date Sentinel-1 openEO jobs
finished and were accepted on attempt 1, the accepted Sentinel-2 export was reused without a
new job, the ten-date aggregate validation gate passed, and the **38-output wet-season
observation stack plus its stack manifest** were assembled. **No classifier was fitted and
no wet-season classification exists.**

**Starting point:** HEAD `b9a952ea48ed7b75731c37a467a339cea00d1a8f` (= `origin/main`, clean
tree), the Task 34 implementation commit. `pilot/processing/openeo_wet_workflow.py` was not
changed in Task 35.

**Machine-readable companions:**

| Artefact | Path | State after Task 35 |
|---|---|---|
| Wet stack manifest | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` | **written by the Task 35 `assemble` step**: 110,165 B, sha256 `ff285ff1abbb2f498adbbefe376ccda72e1910dea0c5c4bd3fa509ac55e159e4`, generated `2026-12-25T19:42:04Z`, 38 outputs |
| Aggregate validation record | `data/openeo/PILOT-OBU-2018-WET/validation.json` (gitignored) | written `2026-12-25T19:41:44Z`, sha256 `c9fe98aa86dc9eaa55bd9a757b1db9300481575bd193d17a1fe5298ea2f5e6fe`, `all_valid = true` |
| Preflight record | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` | refreshed by the Task 35 read-only preflight (`2026-12-25T19:25:04Z`, 17/17 gates); identical to the Task 34 record except the timestamp |
| Workflow plan | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` | unchanged Task 34 plan (`2026-12-25T18:42:46Z`); graphs unchanged |
| Persistent state | `data/openeo/PILOT-OBU-2018-WET/state.json` (gitignored) | schema 2.0, sha256 `4aa032fec939add6671cf6f9db035c5721b645b2ba0dec3169ff8690ce4c0a08`, updated `2026-12-25T19:42:04Z`, `active_job = null` |

---

## 1. Scope, authorisation boundary and preconditions

Task 35 was authorised to execute the Task 34 sequential per-date workflow once, exactly as
approved, and then verify, document and commit the results. The approved command was run
**exactly once**:

```text
..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 1
```

Execution rules observed:

- one active remote job at a time, strictly sequential across the ten dates;
- one attempt per S1 date (`--max-attempts 1`), no automatic retries;
- stop at the first failure and do not submit later dates (not triggered - all ten passed);
- do not resubmit Sentinel-2 (reused and revalidated without a new job);
- no change to parameters, dates, frozen grid, products, validation rules, state counters or
  legacy rejected records; no bypassing validation; no partial assembly; no classifier fit.

The read-only preflight initially hit a transient `502 Bad Gateway` on the remote graph
validation check; **zero jobs were created** by that attempt. The read-only preflight was
retried and passed **17/17 gates** at `2026-12-25T19:25:04Z`; the refreshed preflight JSON in
`docs/datasets/` records that successful attempt.

### Starting integrity baseline (verified before execution)

| Item | State |
|---|---|
| Git | HEAD `b9a952ea48ed7b75731c37a467a339cea00d1a8f` = `origin/main`, clean tree |
| `state.json` | schema `1.0` on disk, sha256 `7b8f3bd1f9bd22747a090511ca6cdea088acac18151ee08ff3a7d02c046e6ecf`; `s2_fallback` complete/attempts 3; legacy `s1_stack` `failed`, attempts 4, four `job_history` entries; `active_job = null`; `validate_exports`/`assemble` pending |
| Accepted S2 export | `exports/s2_fallback/attempt_3/openEO_2018-10-27Z.tif`, 3,689,601 B, sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793`, `valid: true` |
| Legacy rejected exports | `exports/s1_stack/attempt_{1,2,3}_rejected/` (11 files each, 10 GeoTIFFs + metadata) and `exports/s2_fallback/attempt_{1,2}_rejected/` present and untouched |
| Backend jobs | `GET /jobs` 7 total / 0 active |
| Dry baseline / ledger / lock | 143/143 baseline files present and unchanged before the run; ledger `used_bytes = 480,352,344`; no `data/single_job.lock`; no wet stack or wet manifest |

---

## 2. Execution outcome

- **Authorised command exit code 0**; stderr empty. New remote operations: 30 for the ten S1
  jobs (one `POST /jobs`, one `POST /jobs/{job_id}/results` and one
  `GET /jobs/{job_id}/results` per date). No S2 job was created or resumed remotely.
- **Ten S1 jobs, all `finished` and accepted on attempt 1**, from first job creation
  `2026-12-25T19:25:44Z` to last export accepted `2026-12-25T19:41:43Z`.
- **Aggregate validation** (`validate_exports`) completed at `2026-12-25T19:41:44Z`, attempts 1.
- **Assembly** (`assemble`) completed at `2026-12-25T19:42:04Z`, attempts 1, producing 38
  outputs and the stack manifest.
- **Sentinel-2:** accepted attempt 3 export reused; sha256 unchanged (`943a00f1...`); no new
  S2 job; no new S2 remote operation.
- **No S1 export was rejected or quarantined in Task 35.** No per-date `attempt_*_rejected/`
  directory exists; the legacy rejected directories remain unchanged.
- **Backend job accounting after the run:** `GET /jobs` **17 total / 0 active** (the 7 prior
  jobs + 10 Task 35 S1 jobs, all finished; one prior legacy job `j-2612250821474e9ea4a1559a6bb4c5db`
  remains `error` as historical provenance). `active_job = null`; no lock file.
- **State after the run:** schema `2.0` (`migrated_from_schema_version = "1.0"`), sha256
  `4aa032fec939add6671cf6f9db035c5721b645b2ba0dec3169ff8690ce4c0a08`, updated
  `2026-12-25T19:42:04Z`; all 14 plan steps complete (preflight, S2, ten S1 dates,
  validate_exports, assemble); legacy `s1_stack` record still `failed` / attempts 4 / four
  history entries with `accepted_dir = null`; no step counter was reset.

### 2.1 Per-acquisition job, graph and timing evidence

All ten steps are `complete`, `attempts = 1`, remote status `finished`, and were accepted on
attempt 1. Graph SHA-256s recomputed from `build_s1_date_graph(day)` match the plan
`graph_register`, the aggregate validation, and the stack manifest `qc.openeo_exports` /
`per_date.S1` entries.

| Date | Step | Graph SHA-256 | CDSE job ID | Created | Start requested | Job finished (log) | Accepted | Job duration (s) | Wall created-to-accepted (s) | Costs |
|---|---|---|---|---|---|---|---|---:|---:|---:|
| 2018-07-06 | `s1_20180706` | `219183fae1c20bf34abdf3b4a1eefe27cb93fb4a54148b9ddc90cb1b9d81ccd3` | `j-2612251925444c7b9b06516550bd756c` | 2026-12-25T19:25:44Z | 2026-12-25T19:25:48Z | 2026-12-25T19:26:50Z | 2026-12-25T19:27:00Z | 61 | 76 | 5 |
| 2018-07-18 | `s1_20180718` | `a184ec345d8d9cc88252c915162d52da531597354e010fd515b453c1c36a3099` | `j-261225192701473b9927c11dc60bde68` | 2026-12-25T19:27:01Z | 2026-12-25T19:27:05Z | 2026-12-25T19:28:24Z | 2026-12-25T19:28:46Z | 67 | 105 | 5 |
| 2018-07-30 | `s1_20180730` | `e7a6669f52e64029e35eaf249df788344ba8e0f09f6c01cf140da14aef2febaf` | `j-26122519284845ceb2ef01315effd025` | 2026-12-25T19:28:48Z | 2026-12-25T19:28:54Z | 2026-12-25T19:29:58Z | 2026-12-25T19:30:14Z | 54 | 86 | 5 |
| 2018-08-11 | `s1_20180811` | `77127263172ad24cb65bcb84c482b51695cba9142904efd9214a0173424e296c` | `j-2612251930164adb82ef3b79f3a2572d` | 2026-12-25T19:30:18Z | 2026-12-25T19:30:24Z | 2026-12-25T19:31:43Z | 2026-12-25T19:31:51Z | 74 | 93 | 4 |
| 2018-08-23 | `s1_20180823` | `279ac7de6e57ea8bfe08ac8feee35065bcfefe9f1f8958a0363473354188dedb` | `j-2612251931524ba2adfd283cacc03b38` | 2026-12-25T19:31:52Z | 2026-12-25T19:31:55Z | 2026-12-25T19:33:20Z | 2026-12-25T19:33:33Z | 63 | 101 | 5 |
| 2018-09-04 | `s1_20180904` | `31eb2307f674212c56be410f4b2cc7be60d506dc01f49faef605d5733d53e16d` | `j-2612251933344cc3b68adc26454a26b4` | 2026-12-25T19:33:35Z | 2026-12-25T19:33:37Z | 2026-12-25T19:34:59Z | 2026-12-25T19:35:10Z | 65 | 95 | 5 |
| 2018-09-16 | `s1_20180916` | `6fb4fea574d1982bd3cb5cb7d9f9a80647624755f1c908e291b5f28cabf839b4` | `j-26122519351145138d4b02b1356b7f27` | 2026-12-25T19:35:12Z | 2026-12-25T19:35:16Z | 2026-12-25T19:36:25Z | 2026-12-25T19:36:55Z | 56 | 103 | 5 |
| 2018-09-28 | `s1_20180928` | `eb139467bcc8fb10a4f5f76ebb23cdf446a4fd362eb4f4dfab3307ba6d5d9ae4` | `j-2612251936564e3fb1c0341ff1a7ae68` | 2026-12-25T19:36:57Z | 2026-12-25T19:37:00Z | 2026-12-25T19:38:03Z | 2026-12-25T19:38:12Z | 56 | 75 | 5 |
| 2018-10-10 | `s1_20181010` | `51d7bc2ac117312557d92b75602f36145da89fe4f3a9208d6e205f188e6035e9` | `j-26122519381440ddb75b3613052c5183` | 2026-12-25T19:38:14Z | 2026-12-25T19:38:17Z | 2026-12-25T19:39:52Z | 2026-12-25T19:40:07Z | 79 | 113 | 5 |
| 2018-10-22 | `s1_20181022` | `f605706419c1a78d8b8b612331096989ee0cd82310a3f27d2a6e1b2113d0fbd9` | `j-2612251940114b229410969617e9ae4c` | 2026-12-25T19:40:12Z | 2026-12-25T19:40:15Z | 2026-12-25T19:41:36Z | 2026-12-25T19:41:43Z | 73 | 91 | 5 |

Totals: remote job duration **648 s** (54-79 s per job; sum of `usage.duration`); wall
created-to-accepted **938 s** summed (75-113 s per job; 959 s first creation to last
acceptance including inter-job validation/startup); sum of `costs` fields **49** (4-5 per
job; the platform cost accounting is reported as returned, no billing investigation).

### 2.2 Backend diagnostics

Every job reported **9 stages**, `total_stage_failures = 0`, and backend log status
`finished`; each per-date log has **6 benign backend metadata warnings and 0 errors**
(identical warning set across jobs: STAC band-listing fallback, absent cube dimensions,
spatial-dimension detection warning, hardcoded 10 m cellsize fallback, legacy target EPSG
32632 heuristic). No job failed, retried at workflow level, or was cancelled.

| Date | Stage runtime (s) | Executor allocation (s) | CPU util (log) | CPU util (API) | CPU (cpu-s) | Memory (mb-s) | Memory requested (mb-s) | Max executor mem (GB) | Input (MP) | Network (B) | Stage failures | Warnings / errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 2018-07-06 | 12.183 | 41 | 0.2945 | 0.3007 | 1800 | 5529600 | 860160 | 0.480 | 0.4793 | 571054 | 0 | 6 / 0 |
| 2018-07-18 | 8.615 | 29 | 0.2938 | 0.3001 | 1800 | 5529600 | 307200 | n/a | 0.4793 | 356 | 0 | 6 / 0 |
| 2018-07-30 | 7.080 | 32 | 0.2186 | 0.2266 | 1800 | 5529600 | 860160 | n/a | 0.4793 | 90 | 0 | 6 / 0 |
| 2018-08-11 | 7.071 | 48 | 0.1453 | 0.1496 | 60 | 552960 | 307200 | n/a | 0.4793 | 386026 | 0 | 6 / 0 |
| 2018-08-23 | 7.713 | 32 | 0.2383 | 0.2661 | 1800 | 5529600 | 860160 | 0.663 | 0.4793 | 266 | 0 | 6 / 0 |
| 2018-09-04 | 13.439 | 48 | 0.2764 | 0.2928 | 1800 | 5529600 | 1136640 | 0.607 | 0.4793 | 45245 | 0 | 6 / 0 |
| 2018-09-16 | 11.206 | 38 | 0.2897 | 0.2973 | 1800 | 5529600 | 860160 | n/a | 0.4793 | 0 | 0 | 6 / 0 |
| 2018-09-28 | 8.112 | 32 | 0.2479 | 0.2532 | 1800 | 5529600 | 860160 | n/a | 0.4793 | 90 | 0 | 6 / 0 |
| 2018-10-10 | 9.050 | 42 | 0.2133 | 0.2170 | 1800 | 5529600 | 307200 | n/a | 0.4793 | 2964 | 0 | 6 / 0 |
| 2018-10-22 | 8.578 | 35 | 0.2424 | 0.2470 | 1800 | 5529600 | 307200 | n/a | 0.4793 | 389103 | 0 | 6 / 0 |

Stage runtime range **7.071-13.439 s** (sum 93.047 s); executor allocation range **29-48 s**;
backend log CPU utilisation range **0.1453-0.2945** (API ratio range **0.1496-0.3007**).
`max_executor_memory` is backend-specific and reported for only three jobs (0.480, 0.663,
0.607 GB); its absence on the other jobs is not a job failure. All jobs completed within
54-79 s, far below the legacy Task 32 job's 955 s `error`; this confirms the per-date route
worked operationally but **does not establish the cause of the Task 32 backend error**
(OOM remains neither established nor excluded; no cause is inferred).

### 2.3 Per-acquisition export validation and pixel quality

All ten exports are single-file GeoTIFF directories:
`data/openeo/PILOT-OBU-2018-WET/exports/s1_<yyyymmdd>/attempt_1/openEO_<date>Z.tif`,
accompanied by `validation.json` and `job-results.json`. Each `validation.json` reports
`valid: true`, all **7/7 checks true** (`bands`, `count`, `dates`, `dtypes`, `grid`, `sha256`,
`value_ranges`), `warnings: []`, and exact date match. Files were independently re-read with
`rasterio` and `numpy`: **all ten** are EPSG:6933, **437 x 575**, transform
`(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)`, bounds
`(799360.0, 768480.0, 808100.0, 779980.0)`, bands **VV, VH**, dtype **float32**, nodata
**NaN**. The grid matches the frozen contract exactly. Every band has 251,275 pixels
(437 x 575), **0 NaN / 0 Inf**, so finite-value coverage is 100 % in both bands; validity
below means finite and strictly positive (linear gamma0 backend export), with exact zeros
counted as non-positive.

| Date | File | Size (B) | SHA-256 | Grid / CRS / bands / nodata (shared by all ten) | Valid pixels VV / VH / both | Valid fraction both | VV finite; positive; min..max | VH finite; positive; min..max | Checks | Valid | Disposition |
|---|---|---:|---|---|---|---:|---|---|---|---|---|
| 2018-07-06 | `openEO_2018-07-06Z.tif` | 1,794,987 | `9b0bf8701a75604083e18a19b72d6e305ef69ed0403d7ba53cb322bbd3346cf7` | EPSG:6933, 437x575, transform `(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)`, bounds `(799360.0, 768480.0, 808100.0, 779980.0)`, `VV, VH`, nodata `NaN`, float32 | 251,274 / 250,648 / 250,647 | 0.997501 | 251,275; 251,274; 0..121.298 (NaN 0, <=0 1) | 251,275; 250,648; 0..1.59543 (NaN 0, <=0 627) | 7/7 true | True | accepted attempt 1; no quarantine |
| 2018-07-18 | `openEO_2018-07-18Z.tif` | 1,795,063 | `b7dbf16ee90222c832061125c244f4847c0dca6e39b532889b9b52149d341f05` | EPSG:6933, 437x575, transform `(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)`, bounds `(799360.0, 768480.0, 808100.0, 779980.0)`, `VV, VH`, nodata `NaN`, float32 | 251,275 / 250,727 / 250,727 | 0.997819 | 251,275; 251,275; 0.000141218..116.97 (NaN 0, <=0 0) | 251,275; 250,727; 0..1.71764 (NaN 0, <=0 548) | 7/7 true | True | accepted attempt 1; no quarantine |
| 2018-07-30 | `openEO_2018-07-30Z.tif` | 1,803,563 | `24f432c8167107b52568acf3d1e797aa6738be3c549cac2c5f7806bcef04fa53` | EPSG:6933, 437x575, transform `(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)`, bounds `(799360.0, 768480.0, 808100.0, 779980.0)`, `VV, VH`, nodata `NaN`, float32 | 251,274 / 250,031 / 250,030 | 0.995045 | 251,275; 251,274; 0..163.5 (NaN 0, <=0 1) | 251,275; 250,031; 0..1.62937 (NaN 0, <=0 1244) | 7/7 true | True | accepted attempt 1; no quarantine |
| 2018-08-11 | `openEO_2018-08-11Z.tif` | 1,795,089 | `1e5c94e59a3fae317e764fd43db08a6653fcd1f5a929c83ee2010b64c46e7330` | EPSG:6933, 437x575, transform `(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)`, bounds `(799360.0, 768480.0, 808100.0, 779980.0)`, `VV, VH`, nodata `NaN`, float32 | 251,275 / 250,734 / 250,734 | 0.997847 | 251,275; 251,275; 5.84446e-05..140.06 (NaN 0, <=0 0) | 251,275; 250,734; 0..1.77165 (NaN 0, <=0 541) | 7/7 true | True | accepted attempt 1; no quarantine |
| 2018-08-23 | `openEO_2018-08-23Z.tif` | 1,795,148 | `a2184c769304b24a0a175fdc0c457f4fd4861140eba342e534f7bac1c655951b` | EPSG:6933, 437x575, transform `(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)`, bounds `(799360.0, 768480.0, 808100.0, 779980.0)`, `VV, VH`, nodata `NaN`, float32 | 251,275 / 250,804 / 250,804 | 0.998126 | 251,275; 251,275; 0.000539178..156.107 (NaN 0, <=0 0) | 251,275; 250,804; 0..2.17795 (NaN 0, <=0 471) | 7/7 true | True | accepted attempt 1; no quarantine |
| 2018-09-04 | `openEO_2018-09-04Z.tif` | 1,793,743 | `d981a9ad025a5225045e10bfa118b5de5693819dc8e3de88bea80756135890c1` | EPSG:6933, 437x575, transform `(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)`, bounds `(799360.0, 768480.0, 808100.0, 779980.0)`, `VV, VH`, nodata `NaN`, float32 | 251,275 / 250,884 / 250,884 | 0.998444 | 251,275; 251,275; 0.00044401..140.718 (NaN 0, <=0 0) | 251,275; 250,884; 0..3.71343 (NaN 0, <=0 391) | 7/7 true | True | accepted attempt 1; no quarantine |
| 2018-09-16 | `openEO_2018-09-16Z.tif` | 1,799,866 | `70b57478670205892400838096d7779dc0a5ce502dc0afbede06c951eb3c0c0b` | EPSG:6933, 437x575, transform `(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)`, bounds `(799360.0, 768480.0, 808100.0, 779980.0)`, `VV, VH`, nodata `NaN`, float32 | 251,275 / 250,558 / 250,558 | 0.997147 | 251,275; 251,275; 0.000159334..95.5019 (NaN 0, <=0 0) | 251,275; 250,558; 0..4.06076 (NaN 0, <=0 717) | 7/7 true | True | accepted attempt 1; no quarantine |
| 2018-09-28 | `openEO_2018-09-28Z.tif` | 1,796,101 | `0151746340bcb3898b43caa859c5afd513149dbbb11d6490c119600bb904c52a` | EPSG:6933, 437x575, transform `(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)`, bounds `(799360.0, 768480.0, 808100.0, 779980.0)`, `VV, VH`, nodata `NaN`, float32 | 251,273 / 250,876 / 250,874 | 0.998404 | 251,275; 251,273; 0..100.829 (NaN 0, <=0 2) | 251,275; 250,876; 0..6.86322 (NaN 0, <=0 399) | 7/7 true | True | accepted attempt 1; no quarantine |
| 2018-10-10 | `openEO_2018-10-10Z.tif` | 1,797,213 | `8192e5ac830510e48473eca825c76470bcdb5c2a7bbb4d1b66a52d97e4149c80` | EPSG:6933, 437x575, transform `(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)`, bounds `(799360.0, 768480.0, 808100.0, 779980.0)`, `VV, VH`, nodata `NaN`, float32 | 251,273 / 250,806 / 250,804 | 0.998126 | 251,275; 251,273; 0..136.958 (NaN 0, <=0 2) | 251,275; 250,806; 0..6.48859 (NaN 0, <=0 469) | 7/7 true | True | accepted attempt 1; no quarantine |
| 2018-10-22 | `openEO_2018-10-22Z.tif` | 1,797,096 | `7e335a97121a7ffb4f8a6b99b08c87a885c12090e0b316d292406911a05c4179` | EPSG:6933, 437x575, transform `(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)`, bounds `(799360.0, 768480.0, 808100.0, 779980.0)`, `VV, VH`, nodata `NaN`, float32 | 251,272 / 250,799 / 250,796 | 0.998094 | 251,275; 251,272; 0..104.573 (NaN 0, <=0 3) | 251,275; 250,799; 0..5.87362 (NaN 0, <=0 476) | 7/7 true | True | accepted attempt 1; no quarantine |

Both-band valid coverage ranges **250,030-250,884 pixels** of 251,275 =
**0.995045-0.998444** fraction (99.50-99.84 %); the remaining cells are exact zeros in one
or both polarisations. Neither band is negative; no NaN or Inf was observed. Pixel-level
details: VV-only valid 391-1,244 px (VH non-positive), VH-only valid 0-3 px, neither-valid 0 px on
every date.
Per-date validation sha256 values equal freshly recomputed on-disk hashes, and the aggregate
validation re-hashed all ten files with `recorded_sha256_match = true`.

---

## 3. Aggregate gate and wet-stack assembly

### 3.1 Aggregate validation (`validate_exports`)

- Completed `2026-12-25T19:41:44Z`, attempts 1; aggregate record
  `data/openeo/PILOT-OBU-2018-WET/validation.json`, sha256
  `c9fe98aa86dc9eaa55bd9a757b1db9300481575bd193d17a1fe5298ea2f5e6fe`.
- `all_valid = true`; all **9/9 top-level checks true**: `s2_export_valid`,
  `ten_single_date_s1_exports_valid`, `s1_aggregate_ten_dates_exact`,
  `sha256_recorded_match_fresh`, `grid`, `bands`, `dates`, `value_ranges`,
  `aoi_clipped_extent`.
- S2 accepted export revalidated and re-hashed: `valid: true`, all 7 checks true, warnings
  `[]`, sha256 `943a00f1...` unchanged; `recorded_sha256_match = true`.
- Ten single-date S1 exports revalidated and re-hashed: all `valid: true`, 7/7 checks each,
  `recorded_sha256_match = true`. S2 combined per-date metadata:
  `expected_export_files = 11`, `validated_export_files = 11`.
- `exports/s1_stack/accepted/` rebuilt with ten byte-identical copies
  (`openEO_<date>Z.tif`); combined-view hashes match the per-date files. The unchanged
  10-file `validate_s1_export` aggregate check: `valid = true`, 7/7 checks true, dates
  exactly the ten pinned dates, 10 looks, 8 distinct half-month bins. Its single warning
  `STAC job result metadata absent; dates resolved from file names` is expected for the
  combined view (which contains only the ten GeoTIFFs); every per-date export directory has
  its own `job-results.json` and no per-date warning.

### 3.2 Assembly (`assemble`) and manifest verification

- Completed `2026-12-25T19:42:04Z`, attempts 1, `outputs = 38`,
  `classification_performed = false`.
- **Manifest:** `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json`, **110,165 B**,
  sha256 **`ff285ff1abbb2f498adbbefe376ccda72e1910dea0c5c4bd3fa509ac55e159e4`**,
  `generated_at_utc = 2026-12-25T19:42:04Z`, `schema_version = 1`, `stage = observation_stack`.
  It carries `cell_id`, `window`, `sources` (`s1_per_date`, `s1_stack`, `s2_fallback`,
  11 validated export files), `recipe`, `outputs`, `per_date`, `observations`, `qc`,
  `g7_assessment`, `limitations` and `storage`.
- **38-output layout verified independently against disk:**
  - 10 S1 date folders x 3 outputs = 30 (`S1_<yyyymmdd>/`: `S1_gamma0_linear.tif`,
    `S1_gamma0_db.tif`, `S1_gamma0_quality.tif`; dates 2018-07-06 .. 2018-10-22);
  - 1 S2 date folder x 4 outputs = 4 (`S2_20181027/`: `S2_reflectance_20m.tif`,
    `S2_indices_20m.tif`, `S2_valid_fraction_20m.tif`, `S2_quality_20m.tif`);
  - 4 top-level outputs (`S2_features_composite_20m.tif`,
    `S1_gamma0_composite_db.tif`, `observation_support_20m.tif`,
    `S1_engineering_water_class_20m.tif`);
  - **38 manifest names = 38 expected names = 38 files on disk** in
    `data/processed/PILOT-OBU-2018-WET/`, in the same order, no missing/extra file.
  - **0 size mismatches, 0 SHA-256 mismatches, 0 frozen-grid mismatches**; total output bytes
    **38,182,108 B**. Every output is EPSG:6933, 437 x 575, 20 m, transform
    `(20, 0, 799360, 0, -20, 779980)`.
- **Manifest QC:** `qc.grid_consistency` 38 files checked, `all_on_frozen_lattice = true`,
  `aoi_masks_match = true`; `qc.determinism` `performed = true`, `identical = true` (full
  composite/support computation executed twice from the same verified exports);
  `qc.input_integrity.all_sha256_match = true`, `expected_export_files = 11`,
  `validated_export_files = 11`, `rehashed_at_assembly = true`; `assemble.feature_compatibility`
  all **11/11 checks true** (`build_feature_frame_executed = false`,
  `finite_ndwi_pixels_in_aoi = 55,832`, AOI 251,275 px).
- **Coverage flags from the manifest:** radar composite valid fraction of AOI **1.0**; optical
  composite valid fraction **0.222199**; both-sensors fraction **0.222199**; S2 acquisition
  valid pixels in AOI **55,833** (0.222199). These are observation-stack coverage metrics,
  not accuracy/validation results.
- **G7 / scientific status:** S1 10 acquisitions / 8 bins (`sufficient = true`), S2 1
  acquisition / 1 bin (`sufficient = false`), `cell_ready_for_paired_route_comparison = false`;
  `claims_made` accuracy/causal/national/validation all `false`;
  `scientific_validation.performed = false` (no reference labels; wet classification is not
  part of Task 27); the engineering water-class diagnostic is unfitted and not validated
  (`frozen_scorer_executed = false`; diagnostic pixels in AOI water 21,803, non-water 229,472,
  unsupported 0). The six-class legend is unchanged; **no classifier was fitted** and no
  classification raster was produced. The wet stack is an observation stack only.
- **Storage ledger:** assembly added the 38 processed outputs: `data/aggregate_ledger.json`
  `used_bytes` moved from 480,352,344 to **518,534,452 B** (+38,182,108 B); aggregate limit
  260,000,000,000 B; per-cell limit 20,000,000,000 B; no hard filesystem cap enforced
  (repo-side guards only); no staged bytes.

---

## 4. Preservation, integrity and checks

- **Legacy `s1_stack` state record untouched:** status `failed`, attempts 4, four-entry
  `job_history` (attempts 1-3 rejected on transform, attempt 4 backend `error`
  `j-2612250821474e9ea4a1559a6bb4c5db`), `accepted_dir = null`, `rejected_dir` still
  `exports/s1_stack/attempt_3_rejected`; never submitted in Task 35 and never counted toward
  per-date budgets.
- **Legacy rejected directories untouched:** `exports/s1_stack/attempt_{1,2,3}_rejected/`
  each still 11 files with sample `openEO_2018-07-06Z.tif` sha256 `59e303fc...`; latest
  mtimes remain 2026-12-25 01:16-01:20Z (before Task 35); S2 `attempt_{1,2}_rejected/`
  unchanged (mtimes 2026-12-23).
- **Accepted S2 unchanged:** file sha256 `943a00f1...`, 3,689,601 B; accepted dir mtime still
  the Task 30 acceptance; no new S2 job.
- **No new rejection/quarantine:** no per-date `rejected_dir`; no `attempt_*_rejected/` under
  any `exports/s1_<yyyymmdd>/`; all ten accepted attempt 1.
- **Lock and active job:** `data/single_job.lock` absent; state `active_job = null`.
- **Baseline check:** all pre-existing baseline files unchanged except the ledger expectedly
  updated by assembly: `t30_check_baseline.py` reports 143 baseline rows, **142 matched**,
  1 mismatched (`data/aggregate_ledger.json` only), 0 missing; the 142 unchanged baseline
  files total 678,848,152 B (including the 12/12 dry Task 22 outputs, independently re-hashed
  against `docs/datasets/task22_PILOT-OBU-2018-DRY_stack.json`: 0 mismatches). Task 35 did not
  modify any dry-season output.
- **Tests:** full suite with system Python 3.12 (`python -u -m unittest discover -s tests -v`):
  **Ran 501 tests in 461.693 s, OK (skipped=6)** - 495 passed, 0 failures/errors; skips are
  5 pre-existing (4 `matplotlib is not installed` map tests + 1 map-rebuild) plus the
  state-dependent `test_cli_run_refuses_with_zero_verified_products` skip guard adjusted in
  this task. `tests/test_openeo_wet_workflow.py` (53 tests, including the Task 34 per-date
  tests) passed. Earlier runs in this task are recorded honestly: (1) first run, 501 tests
  in 487.192 s, 1 failure - `test_wet_workflow.CliTests.test_cli_run_refuses_with_zero_verified_products`,
  because the real Task 35 assembly created `data/interim/PILOT-OBU-2018-WET/` and
  `data/processed/PILOT-OBU-2018-WET/` while its skip guard only checked downloads/verification
  report; fixed by extending the skip guard (test-only). (2) second run, 501 tests in
  494.980 s, 1 failure - `test_openeo_wet_workflow.Task34PerDateWorkflowTests.test_middle_date_pending_adopts_and_resume_skips_accepted_dates`,
  because its 0.01 s `max_wait_seconds` deadline used the real monotonic clock and elapsed
  during the earlier stub jobs; fixed by injecting a deterministic `clock` (test-only).
  (3) an additional run under the project venv (Python 3.10) gave 501 tests in 546.411 s
  with only the documented environment-only failure
  `test_rtc.RtcConfigTests.test_engine_versions_pin_every_dependency_that_determines_numerics`
  (`sarsen` not installed in the venv), with the wet-workflow tests passing. No product
  code, workflow graph, parameter or validation rule was changed by either test edit.
- **Secret scan:** after staging all Task 35 files (221 tracked files scanned by
  `t29_secret_scan.py`): **no credential values or tokens found**, only the pre-existing
  benign hits (S3 security-token header-name prose in `decision_log.md` and the
  Task 28-33 reports; dummy credential-variable fixture strings in
  `tests/test_acquisition_auth.py` and `tests/test_pilot_cell.py`); no tracked `.env` or
  `data/` file (`git check-ignore` confirms both ignored); the new report and manifest have
  no hits.
- **Git:** Task 35 commits the Task 35 report and documentation updates, the new wet stack
  manifest, the refreshed preflight record, and the two test-only adjustments;
  `data/`, `.env` and credentials are not staged. Commit/push details: committed and pushed
  to `origin/main`; clean tree; `HEAD == origin/main` (commit hash in `git log`).

---

## 5. Limitations, interpretation and next steps

- **No classification, no accuracy claim.** The 38-output stack is an observation stack; no
  wet-season classifier was fitted, no ecosystem classes are assigned, and the six-class
  legend and Task 25 classification readiness refusal remain in force. `scientific_validation.performed`
  is `false`; reference samples are still absent.
- **G7 optical floor remains unmet.** One approved S2 fallback (2018-10-27) is 57.97 % cloudy
  (1 acquisition / 1 bin), so the S2 usable-observation floor and `cell_ready_for_paired_route_comparison`
  remain false. The engineering water class is an unfitted diagnostic for route agreement
  only, not a validated product.
- **Backend differences remain** as recorded in the manifest limitations: backend
  `sar_backscatter(gamma0-terrain, COPERNICUS_30, noise_removal=True)` is not byte-identical
  to the local `sarsen`/GLO-30 chain; S2 uses the backend-scaled reflectance with a single
  accepted-SCL valid fraction replicated across bands; reprojection/resampling is performed
  by the backend. No full scenes were downloaded.
- **Manifest limitation wording note:** the manifest was generated by the unchanged Task 34
  workflow at execution time. Its limitation item about alignment still says empirical
  Sentinel-1 verification awaited an approved S1 export; **Task 35 now supplies that
  empirical proof** for all ten single-date S1 exports and all 38 outputs (EPSG:6933,
  437 x 575, frozen transform and bounds, SHA-256 verified). The manifest is preserved
  unmodified as executed provenance; this report and the Task 27 update supersede that
  forward-looking clause.
- **Task 32 backend error cause remains unresolved.** Task 35 shows the ten single-date jobs
  completed in 54-79 s each with 0 stage failures, but this does not establish why the
  legacy ten-date Task 32 job ended `error` (OOM neither established nor excluded). No
  inference of OOM or cause is made.
- **Next steps:** separately decide whether to re-run the classification readiness
  assessment now that the wet observation stack exists (the Task 25 refusal and reference
  minima still apply); reference-sample collection and any classification fit remain
  unauthorised until explicitly approved; the manual-download route remains an independent
  verification option (still 0/11 downloaded); no national/LOK/NGU acquisition until pilot
  gates pass.

---

## 6. Files changed in Task 35

- `docs/reports/task35_wet_season_execution_and_assembly.md` (this report) - new.
- `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` - new wet stack manifest
  written by the real assembly step (38 outputs; included as provenance).
- `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` - refreshed Task 35
  read-only preflight (17/17; timestamp only vs Task 34).
- `docs/reports/progress_report.md`, `docs/reports/decision_log.md`,
  `docs/reports/task27_openeo_wet_workflow.md` - Task 35 updates.
- `tests/test_wet_workflow.py` - added existing wet interim/processed output directories to
  the skip guard of the state-dependent refusal test (test-only; no product code or
  validation changed).
- `tests/test_openeo_wet_workflow.py` - passed an injected deterministic clock to the
  `max_wait_seconds` pending-middle-date test so its 0.01 s deadline cannot be consumed by
  real wall-clock time during the earlier stub jobs (test-only; no product code or
  validation changed).
- Gitignored runtime evidence preserved locally (not committed): `data/openeo/PILOT-OBU-2018-WET/`
  state, logs, accepted exports and aggregate validation; `data/processed/PILOT-OBU-2018-WET/`
  38 outputs; legacy rejected exports; `.env` untouched.
