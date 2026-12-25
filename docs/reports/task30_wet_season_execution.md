# Task 30 - Execute the corrected CDSE openEO wet-season processing: S2 accepted on the frozen grid, S1 stopped on the frozen-grid transform

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018-2025)
**Cell:** `PILOT-OBU-2018-WET` (wet-season window 2018-07-01 .. 2018-10-31, inclusive)
**Date:** 2026-12-25
**Status:** **STOPPED AT `s1_stack` - SENTINEL-2 GATE PASSED, SENTINEL-1 GATE FAILED.**
The researcher-authorised command was executed once. The Sentinel-2 fallback attempt 3
(graph `5112f2eb7aa933e7`) finished and its export was **accepted** by the frozen-grid gate:
EPSG:6933, 437 x 575, transform `(20, 0, 799360, 0, -20, 779980)`, eight bands, reflectance
`[-0.0913, 0.98]` exactly equal to `(DN - 1000) / 10000` for raw DN 87..10800. This is the
first empirical confirmation of both Task 29 fixes. The Sentinel-1 stack was then started,
only because S2 passed, and all three of its attempts were **rejected by the frozen-grid
transform gate**: the S1 exports are EPSG:6933 and 437 x 575, but anchored at
`(799365.3857125767, 779974.5040824267)` - 5.39 m east and 5.50 m south of the frozen origin -
because the S1 graph still requests the WGS84 AOI extent (left out of scope in Task 29).
**0 of 38 wet rasters were assembled; no wet observation stack and no stack manifest exist.**

| Artefact | Path | State |
|---|---|---|
| Accepted S2 export (attempt 3) | `data/openeo/PILOT-OBU-2018-WET/exports/s2_fallback/attempt_3/` (gitignored) | `openEO_2018-10-27Z.tif`, 3,689,601 B, sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793`; `validation.json`; `job-results.json` |
| Rejected S1 exports (attempts 1-3) | `data/openeo/.../exports/s1_stack/attempt_{1,2,3}_rejected/` (gitignored) | 10 GeoTIFFs + `job-results.json` each, ~18.0 MB per attempt, preserved; all 3 attempts byte-identical |
| Workflow state | `data/openeo/PILOT-OBU-2018-WET/state.json` (gitignored) | `s2_fallback = complete (attempts 3, accepted attempt_3)`, `s1_stack = failed (attempts 3)`, `active_job = null`, `validate_exports/assemble = pending` |
| Per-step logs | `data/openeo/.../logs/` (gitignored) | `s2_fallback_attempt_3.log`, `s1_stack_attempt_{1,2,3}.log` added; Task 28 logs and both `s2_fallback/attempt_{1,2}_rejected/` untouched |
| Wet stack manifest | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` | **absent** (correctly withheld) |
| Wet stack rasters | `data/processed/PILOT-OBU-2018-WET/` | **absent** (only `PILOT-OBU-2018-DRY` exists) |
| Dry outputs | `data/processed/PILOT-OBU-2018-DRY/` | **unchanged**: 143/143 baseline files match (678,848,152 B); ledger 480,352,344 B |

---

## 1. Preconditions

| Check | Result |
|---|---|
| Branch / HEAD at start | `main` at `92f7a3f3a5b91edd16c1e9e4ac81acc0c3b9621a` = `origin/main`; working tree clean |
| Approved graph hashes | `build_s2_graph()` = `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd` (19 nodes) and `build_s1_graph()` = `da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc` (5 nodes); `graph_audit` passes for both; plan/preflight manifests embed the same hashes |
| Workflow state before | `s2_fallback failed, attempts 2`, `active_job = null`; Task 28 attempt history intact |
| Backend jobs before (`GET /jobs`) | **total 2, active 0**, both `finished` and titled with the old graph `b3d22b2bb832`: `j-26122306273047e48d56bcd259ee186e`, `j-26122306290040b4b1c2bb9a7aefb70f` |
| Dry outputs before | 143/143 baseline files matched; ledger 480,352,344 B; no lock; no wet stack or manifest |

## 2. Executed command and job accounting

The exact approved command was run from `nigeria-freshwater-dynamics-2018-2025`:

```
..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 3
```

It exited with code 1 and the message
`ERROR: ExportValidationError: s1_stack: export rejected after 3 attempt(s): S1 export openEO_2018-07-06Z.tif: transform [20.0, 0.0, 799365.3857125767, 0.0, -20.0, 779974.5040824267] != frozen [20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0]`.

| Job id | Step | Attempt | Graph | Created (UTC) | Result (UTC) | Outcome |
|---|---|---|---|---|---|---|
| `j-2612250112184b6db863a1b43455f48f` | `s2_fallback` | 3 | `5112f2eb...` | 01:12:18 | 01:13:54 | finished -> **accepted** (`exports/s2_fallback/attempt_3`) |
| `j-261225011355453fbfe5baacac9010eb` | `s1_stack` | 1 | `da527911...` | 01:13:55 | 01:16:11 | finished -> **rejected** (transform) |
| `j-2612250116124befb7cfa5603f8876ce` | `s1_stack` | 2 | `da527911...` | 01:16:12 | 01:18:17 | finished -> **rejected** (transform) |
| `j-2612250118184721b25dd9c6ad08150c` | `s1_stack` | 3 | `da527911...` | 01:18:18 | 01:20:14 | finished -> **rejected** (transform) |

- `GET /jobs` after: **total 6, active 0** - the 2 Task 28 jobs plus the 4 jobs above (1 S2 + 3 S1); all 6 `finished`; no duplicate or orphan job.
- `remote_operations` recorded: `POST /jobs`, `POST /jobs/{id}/results` and `GET /jobs/{id}/results` once per job above.
- **Note on job count:** the approved command's `--max-attempts 3` is the workflow's per-step attempt budget. The S1 transform mismatch is deterministic, and the built-in retry loop therefore submitted three S1 attempts (attempts 1-3, byte-identical) before stopping. The S1 step had never been submitted before (Task 28 stopped at S2), so this is the first S1 observation. No job was created outside the command, and none after it failed.
- Attempt history is preserved and appended to, never reset: the S2 `job_history` keeps the two Task 28 rejections and adds the accepted attempt 3; both `s2_fallback/attempt_{1,2}_rejected/` directories and the Task 28 logs are untouched. The S1 `job_history` holds the three rejected attempts; `attempt_{1,2,3}_rejected/` are preserved.
- The attempt counters now read `s2_fallback attempts = 3` (complete; S2 needs no further attempt) and `s1_stack attempts = 3` (failed; exhausted at `--max-attempts 3`).

## 3. Sentinel-2 acceptance gate - PASSED

Independently re-read from the accepted GeoTIFF with `rasterio` and cross-checked against
`validation.json` (`valid: true`, `warnings: []`, all seven checks `true`):

| Gate item | Required | Actual | Result |
|---|---|---|---|
| CRS | EPSG:6933 | **EPSG:6933** | PASS |
| Dimensions | 437 x 575 (width x height) | **width 437, height 575** | PASS |
| Transform | `(20, 0, 799360, 0, -20, 779980)` | **`(20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0)`** | PASS |
| Bounds | `(799360, 768480, 808100, 779980)` | **exactly that** | PASS |
| Bands | 6 reflectance + SCL + valid_fraction | **B02, B03, B04, B08, B11, B12, SCL, valid_fraction** (GeoTIFF descriptions, float32) | PASS |
| Reflectance scaling | `(DN - 1000) / 10000` | **min -0.0913 (B12), max 0.98 (B02)**; per band: B02 -0.0753..0.98, B03 -0.0669..0.9168, B04 -0.0805..0.8653, B08 -0.0752..0.9283, B11 -0.0878..0.6452, B12 -0.0913..0.5148. Recovered DN `rho * 10000 + 1000` is integer-valued over **87..10800** - the same DN range as the Task 28 rejected exports, now mapped exactly by the metadata formula | PASS |
| SCL | integer categorical codes | **integer-valued, only codes 2, 3, 4, 5, 6, 7, 8, 9, 10**; all finite | PASS |
| valid_fraction | within [0, 1] | **min 0.0, max 1.0** (15 unique levels); all finite | PASS |
| AOI coverage / nodata | full frozen grid, nodata NaN | bounds equal the frozen extent (the reprojected AOI bbox lies inside it); NaN nodata declared; **0 NaN cells in any band**; finite reflectance fraction 1.0 | PASS |
| Provenance | STAC metadata, validation record, state, MTD constants | `job-results.json` and `validation.json` present; `reflectance_scaling` records `(DN + BOA_ADD_OFFSET) / BOA_QUANTIFICATION_VALUE`, offset -1000, quantification 10000, PB `05.00`, MTD sha256 `c78fdd25...`; job `j-2612250112184b6db863a1b43455f48f`, graph `5112f2eb...`; stats: accepted SCL fraction 0.229705, dark-flag fraction 0.000024 | PASS |

Backend-log evidence (`logs/s2_fallback_attempt_3.log`):
`Created cube ... LayoutDefinition(Extent(799360.0, 767180.0, 809600.0, 779980.0), ...)`
(layout anchored on the frozen north-west corner `(799360.0, 779980.0)` by identity
reprojection) and `Write Geotiff per date Extent(799360.0, 768480.0, 808100.0, 779980.0), GridBounds(0,0,436,574)`
(437 x 575 at the frozen transform).

**Result:** both Task 28 failures are fixed and empirically confirmed for Sentinel-2:
the exact frozen grid was produced by the EPSG:6933 load extent, and the exported values are
`(DN - 1000) / 10000`, not raw DN and not a plain `/10000`.

## 4. Sentinel-1 acceptance gate - FAILED (export quarantined, nothing assembled)

The S1 stack was started only after the S2 export was accepted, as authorised.

| Gate item | Required | Actual (all 10 dates, all 3 attempts) | Result |
|---|---|---|---|
| CRS | EPSG:6933 | EPSG:6933 | pass |
| Dimensions | 437 x 575 | 437 x 575 | pass |
| Transform | `(20, 0, 799360, 0, -20, 779980)` | **`(20.0, 0.0, 799365.3857125767, 0.0, -20.0, 779974.5040824267)`** | **FAIL** |
| Bounds | `(799360, 768480, 808100, 779980)` | `(799365.3857125767, 768474.5040824267, 808105.3857125767, 779974.5040824267)` - +5.3857 m east, -5.4959 m south of the frozen bounds | FAIL |
| Bands / nodata (not reached by the gate) | 10 dated files, VV + VH | 10 dates `2018-07-06` .. `2018-10-22` (the ten pinned ascending R030 looks), bands `VV`, `VH`, float32, nodata NaN, 0 NaNs; observed VV 0..53.08, VH 0..2.32 | rejected at transform |

- Each S1 attempt contains the ten pinned dates `2018-07-06`, `2018-07-18`, `2018-07-30`,
  `2018-08-11`, `2018-08-23`, `2018-09-04`, `2018-09-16`, `2018-09-28`, `2018-10-10`, `2018-10-22`.
- The three attempts are **byte-identical** (e.g. `openEO_2018-07-06Z.tif` sha256
  `59e303fc6d9637327dcb2ca5f1e62f0cc940456934f7fc49f47c7fe8f4b81d6a`, 1,795,469 B in all three).

**Cause (backend log `logs/s1_stack_attempt_3.log`):**
`Created cube ... LayoutDefinition(Extent(799365.3857125767, 767174.5040824267, 809605.3857125767, 779974.5040824267), ...)`
- the layout north-west corner is the EPSG:6933 reprojection of the WGS84 AOI north-west
  corner, exactly as in the Task 28 S2 export. `sar_backscatter` and
  `resample_spatial(projection 6933, resolution 20, method bilinear, align "upper-left")`
  preserve that anchor; `filter_bbox` to the frozen extent then writes
  `Write Geotiff per date Extent(799365.3857125767, 768474.5040824267, 808105.3857125767, 779974.5040824267), GridBounds(0,0,436,574)`
  (the `save_result` request itself logged the intended bounds
  `Extent(799360.0, 768480.0, 808100.0, 779980.0)`). The S1 graph's single
  `load_collection` (`load_s1_grd`) still requests the WGS84 AOI extent
  `{west 8.284757, south 6.034714, east 8.375235, north 6.125283, crs 4326}` - the Task 29
  fix was deliberately applied to S2 only and S1 was left unchanged. The S2 result above
  proves the remedy: requesting the frozen extent in EPSG:6933 makes the layout anchor
  exactly `(799360.0, 779980.0)`.

The 5.4 m / 5.5 m shift is a quarter of a 20 m cell on every pixel, so the export is not on
the frozen lattice and was correctly rejected. No S1 data were accepted; nothing was
assembled. The remote RTC/backend differences (backend `sar_backscatter(gamma0-terrain,
COPERNICUS_30, noise_removal=True)`, bilinear 20 m resample, linear gamma0 values, no local
`sarsen` RTC chain) remain documented as in the Task 27/29 limitations; the export failed
before value validation.

## 5. Assembly and integrity

- `validate_exports` and `assemble` remain `pending`; **0 of 38 wet rasters**; no
  `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json`; no `data/processed/PILOT-OBU-2018-WET/`.
  No classification, mapping compatibility check or classifier fit was run.
- Dry outputs unchanged: **143/143** baseline files match (678,848,152 B), including the
  Task 22/26 dry-season products; `data/processed/` contains only `PILOT-OBU-2018-DRY`.
- Aggregate ledger unchanged: `used_bytes = 480,352,344` of 260,000,000,000 (the rejected
  exports and the accepted S2 export live under gitignored `data/openeo/`, outside the
  ledger, as in Task 28).
- No `data/single_job.lock` left behind; `active_job = null`.
- Credentials were never printed; the pre-signed URLs inside `job-results.json` (under
  gitignored `data/`) were not copied into any tracked file.

## 6. Tests and secret scan

- Full suite after Task 30: **488 tests OK, 5 skipped** (293 s, system Python 3.12) - unchanged
  from the Task 29 baseline; no code or graph was edited in Task 30.
- Workflow module unchanged from Task 29 (no code or graph was edited in Task 30).
- Secret scan of tracked files against `.env` values: clean (no secret value; only the
  pre-existing benign `X-Amz-Security-Token` header-name notes and dummy test fixtures);
  `.env` and `data/` ignored and untracked.

## 7. Outcome and next step

1. **Sentinel-2 (done):** accepted export on the exact frozen grid with metadata-derived
   scaling: frozen grid, dimensions, CRS, transform and `(DN - 1000) / 10000` are now
   demonstrated on real data, not just predicted. The accepted export is kept at
   `data/openeo/PILOT-OBU-2018-WET/exports/s2_fallback/attempt_3/`.
2. **Sentinel-1 (blocked):** rejected at the frozen-grid transform gate because
   `load_s1_grd` still requests the WGS84 AOI extent. The residue is the same one-line-class
   cause that was fixed for S2 in Task 29, but changing it changes the S1 graph SHA-256 and
   was not authorised in Task 30, so the graph was not touched and the run stopped.
3. **Recommendation (needs a new explicit researcher approval, e.g. Task 31):** apply the
   same target-grid fix to `build_s1_graph()` - request the frozen extent in EPSG:6933
   (`{west 799360.0, south 768480.0, east 808100.0, north 779980.0, crs 6933}`) in
   `load_s1_grd` instead of the WGS84 AOI - re-run `graph_audit`, update tests, plan and
   preflight, verify with the non-submitting `POST /validation` (still read-only), then
   approve one new S1 execution. A resume run would skip the accepted S2 step (it is
   re-validated and re-hashed without a new S2 job) and go straight to S1. Because the S1
   attempt counter stands at 3 with `--max-attempts 3`, that approved command must carry an
   explicit higher budget (e.g. `--max-attempts 4`); nothing was reset or deleted.
   Until then: no wet stack, no wet classification, and the reference-sample work remains the
   independent path.

## 8. Files changed

| File | Change |
|---|---|
| `docs/reports/task30_wet_season_execution.md` | this report |
| `docs/reports/progress_report.md` | Task 30 section appended |
| `docs/reports/decision_log.md` | Task 30 section appended |

No code, tests, manifests, products, credentials or `data/` files are committed.
