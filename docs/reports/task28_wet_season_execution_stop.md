# Task 28 - Executed CDSE openEO Wet-Season Run: STOPPED ON EXPORT VALIDATION

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018-2025)
**Cell:** `PILOT-OBU-2018-WET` (wet-season window 2018-07-01 .. 2018-10-31, inclusive)
**Date:** 2026-12-23
**Status:** **STOPPED.** The approved run was executed exactly as authorised. Both Sentinel-2
fallback jobs reached `finished` at CDSE and both exports were downloaded, but **both exports
were rejected by the frozen grid contract** and the workflow halted itself. **0 of 38 rasters
were assembled; no wet observation stack and no stack manifest exist.**

Machine-readable/state artefacts (all under gitignored `data/`, none committed):

| Artefact | Path | State |
|---|---|---|
| Workflow state | `data/openeo/PILOT-OBU-2018-WET/state.json` | written; `s2_fallback = failed (2 attempts)`, `s1_stack/validate_exports/assemble = pending` |
| Per-step logs | `data/openeo/PILOT-OBU-2018-WET/logs/s2_fallback_attempt_{1,2}.log` | written (backend logs captured) |
| Rejected export 1 | `data/openeo/PILOT-OBU-2018-WET/exports/s2_fallback/attempt_1_rejected/` | quarantined |
| Rejected export 2 | `data/openeo/PILOT-OBU-2018-WET/exports/s2_fallback/attempt_2_rejected/` | quarantined |
| Wet stack manifest | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` | **absent** (correctly withheld) |
| Wet stack rasters | `data/processed/PILOT-OBU-2018-WET/` | **absent** (nothing assembled) |

---

## 1. Starting state and approval

| Check | Result |
|---|---|
| Branch / HEAD | `main` at `452dbe5` ("Implement the direct CDSE openEO wet-season processing workflow (Task 27)") = `origin/main` |
| Working tree at start | clean; no `data/openeo/`, no `data/single_job.lock`, no wet processed directory |
| Task 27 plan | present, 5 steps, remote steps `s2_fallback`, `s1_stack` |
| Task 27 preflight | present, **16/16 gates** (offline + read-only remote), `jobs_created = 0`, `submission_performed = false` |
| Backend before run | `GET /jobs`: **total 0, active 0** |
| Dry outputs | **143/143** baseline files byte-identical; **12/12** Task 22 dry stack outputs match |
| Ledger | 480,352,344 of 260,000,000,000 bytes, unchanged |
| Approval | researcher explicitly approved `..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote`; `state["remote_execution_approved"] = true` |

The approved command was executed **exactly as written**, unmodified.

---

## 2. What executed (remote operations)

Six billable operations were performed, all for `s2_fallback`. **No `s1_stack` job was ever
created.**

| # | UTC | Method | Path | Job |
|---|---|---|---|---|
| 1 | 2026-12-23T06:27:30Z | POST | `/jobs` | `j-26122306273047e48d56bcd259ee186e` |
| 2 | 2026-12-23T06:27:34Z | POST | `/jobs/{id}/results` | `j-26122306273047e48d56bcd259ee186e` |
| 3 | 2026-12-23T06:28:59Z | GET | `/jobs/{id}/results` | `j-26122306273047e48d56bcd259ee186e` |
| 4 | 2026-12-23T06:29:00Z | POST | `/jobs` | `j-26122306290040b4b1c2bb9a7aefb70f` |
| 5 | 2026-12-23T06:29:03Z | POST | `/jobs/{id}/results` | `j-26122306290040b4b1c2bb9a7aefb70f` |
| 6 | 2026-12-23T06:31:00Z | GET | `/jobs/{id}/results` | `j-26122306290040b4b1c2bb9a7aefb70f` |

| Job ID | Attempt | Backend status | Graph SHA-256 (first 16) | Export verdict |
|---|---|---|---|---|
| `j-26122306273047e48d56bcd259ee186e` | 1 | `finished` (created 06:27:30, started 06:27:34, finished 06:28:59, ~89 s) | `b3d22b2bb832a276` | **REJECTED** |
| `j-26122306290040b4b1c2bb9a7aefb70f` | 2 | `finished` (created 06:29:00, started 06:29:03, finished 06:30:51, ~111 s) | `b3d22b2bb832a276` | **REJECTED** |

Backend job list after the run: **total 2, active 0** — one job per attempt, no duplicates,
no orphan jobs.

### Products and assets processed

| Item | Value |
|---|---|
| Products processed by the S2 job | **1** - `S2A_MSIL2A_20181027T094101_N0500_R036_T32NMM_20230705T032459` (2018-10-27, descending R036, tile T32NMM, 57.97 % cloud) |
| STAC assets on that item | **47** (backend asset table: 35 assets, `items with len(band_assets)=37`) |
| Bands read by the graph | `B02`, `B03`, `B04`, `B08`, `B11`, `B12`, `SCL` (7) + derived `valid_fraction` = **8 export bands** |
| Products processed by the S1 job | **0** - `s1_stack` never started (0 attempts) |
| S1 looks downloaded | **0 of 10** |

### Downloaded export sizes

| Attempt | File | Bytes | SHA-256 |
|---|---|---|---|
| 1 | `openEO_2018-10-27Z.tif` | 3,206,963 | `8800b838bec790fc601d27b2246975cee3f5bc1c79b660b44a7fc16e4be89632` |
| 1 | `job-results.json` | 15,991 | (STAC job result metadata) |
| 2 | `openEO_2018-10-27Z.tif` | 3,206,963 | `8800b838bec790fc601d27b2246975cee3f5bc1c79b660b44a7fc16e4be89632` |
| 2 | `job-results.json` | 15,991 | (STAC job result metadata) |
| **Total downloaded** | | **6,445,908** | two attempts **byte-identical** (deterministic backend output) |

File integrity: both downloads completed with 2 assets each, recorded checksums matched the
files on disk, and no partial/extra files were present.

---

## 3. The exact failure (why the workflow stopped)

```text
ERROR: ExportValidationError: s2_fallback: export rejected after 2 attempt(s):
S2 export openEO_2018-10-27Z.tif: shape (576, 438) != frozen (575, 437);
transform [20.0, 0.0, 799345.3857125767, 0.0, -20.0, 779994.5040824267]
      != frozen [20.0, 0.0, 799360.0, 0.0, -20.0, 779980.0]
```

### Frozen-contract verdict for the rejected export

| Check | Result |
|---|---|
| CRS | **PASS** - EPSG:6933 |
| Resolution | **PASS** - 20 m x 20 m, no rotation |
| Dimensions | **FAIL** - 438 x 576 vs frozen 437 x 575 (1 extra column, 1 extra row) |
| Transform (origin) | **FAIL** - origin `(799345.3857125767, 779994.5040824267)` vs frozen `(799360.0, 779980.0)` |
| Origin on frozen lattice | **FAIL** - offset **dx = 14.6143 m (0.7307 px)**, **dy = 14.5041 m (0.7252 px)** |
| Bounds | actual `(799345.3857, 768474.5041, 808105.3857, 779994.5041)` vs frozen `(799360, 768480, 808100, 779980)` |
| AOI fully covered | **PASS** - the frozen extent lies inside the export bounds |
| Nodata | **PASS** - NaN on all 8 bands |
| Band count / names | **PASS** - 8 bands: `B02`, `B03`, `B04`, `B08`, `B11`, `B12`, `SCL`, `valid_fraction` |
| SCL codes | **PASS** - codes present `{2,3,4,5,6,7,8,9,10}`, all in the allowed set; no unexpected code |
| `valid_fraction` range | **PASS** - 0.0000 .. 1.0000, within [0, 1] |
| +/- inf | **PASS** - none |

### Root cause (from the captured backend log, attempt 2)

The backend loaded the scene on the **native MGRS tile grid** and reported:

```text
initial layout: LayoutDefinition(Extent(799365.3857125767, 767174.5040824267,
                                       809605.3857125767, 779974.5040824267),
                                CellSize(20.0,20.0), 4x5 tiles, 512x640 pixels)
Stage ... resample_spatial, SCL, 20, 6933, average, upper-left
```

`resample_spatial(projection=6933, resolution=20, align="upper-left")` anchors the new grid
to the **reprojected native extent**, not to a requested origin: there is no openEO parameter
that pins an arbitrary grid origin. The frozen lattice origin `(799360, 779980)` is not a
grid line of that reprojection (nearest native line `799365.3857`, 5.386 m east of frozen
west; `779974.5041`, 5.496 m south of frozen north). The subsequent `filter_bbox` to the
exact frozen extent therefore had to extend one pixel west and one pixel north to cover the
requested bounds, keeping the backend's own grid lines and yielding origin
`799345.3857` / `779994.5041` with 438 x 576 pixels.

**Consequence:** with the graph as frozen, the backend can cover the AOI but can never place
its pixels on the frozen 437 x 575 EPSG:6933 lattice. This is exactly the risk Task 27
recorded as limitation 5 ("Exact alignment of the backend GTiff export with the frozen
437x575 EPSG:6933 lattice is unverified until a job actually runs; export validation rejects
any dimension, CRS, transform or band-contract mismatch and nothing is assembled in that
case"). The safeguard behaved as designed.

### Second, independent violation (would have been rejected next)

The same validator checks value ranges immediately after the grid. Reflectance bands carry
**raw unscaled DN: min 87.0, max 10800.0** (BOA reflectance x 10000, scaling not applied by
the backend collection), which is far outside the accepted physical range `[-0.5, 2.0]` and
would raise `reflectance values fall outside the accepted physical range [-0.5, 2.0]
(scaling not applied?)`. So even a grid-aligned export would have been rejected for
unscaled reflectance. Both violations are deterministic - the two attempts are byte-identical.

Nothing was reprojected, resampled, substituted or accepted. Both attempts were quarantined
as `attempt_1_rejected` and `attempt_2_rejected`.

---

## 4. Safeguards confirmed during the run

| Safeguard | Result |
|---|---|
| Export validation before acceptance | **ENFORCED** - both attempts rejected; no accepted export, no assembly |
| One active remote job at a time | **ENFORCED** - jobs sequential; backend active 0 throughout |
| No duplicate jobs on resume | **VERIFIED** - re-running `--run --approve-remote` after the stop raised `RemoteJobFailed: Remote step s2_fallback exhausted 2 attempt(s)` after a single read-only `GET /jobs`; backend still **total 2, active 0** |
| Attempt budget | **ENFORCED** - default `--max-attempts 2` reached; step marked `failed`, `job_id` cleared, `rejected_dir` recorded |
| State persistence / provenance | **PRESENT** - `state.json` records both attempts, job ids, graph SHA-256, timestamps, 6 remote operations and a 7-event history; per-step logs include full backend logs |
| Rejected-export quarantine | **ENFORCED** - `attempt_1_rejected`, `attempt_2_rejected` |
| No wet outputs written | **CONFIRMED** - `data/processed/PILOT-OBU-2018-WET/` absent, `data/interim/PILOT-OBU-2018-WET/` absent, stack manifest absent, 0/38 rasters |
| Dry outputs unchanged | **CONFIRMED** - 143/143 baseline files and 12/12 Task 22 dry stack outputs byte-identical after the run |
| Storage ledger unchanged | **CONFIRMED** - 480,352,344 bytes (rejected exports sit in gitignored `data/openeo/`, outside the ledger) |
| Credentials | **NEVER PRINTED** - OIDC cache used; adapter output captured; state/log files contain no credential values; `data/` and `.env` gitignored and not staged |
| No classifier fitted | **CONFIRMED** - no classification code path exists in this workflow; no class raster, no accuracy figure |

### Security note (handling caution, not a leak)

Each `job-results.json` contains the backend's **pre-signed S3 asset URLs including a short
`X-Amz-Security-Token` JWT**. These are time-limited download credentials returned by CDSE.
Both files live under `data/openeo/`, which is **gitignored** (`git check-ignore` confirms)
and were **not staged or committed**. They must not be copied out of `data/` into tracked
directories, reports or issue trackers.

---

## 5. What did NOT happen

- **`s1_stack` was never submitted** - 0 attempts, 0 of 10 Sentinel-1 looks processed, 0 S1
  job IDs exist. The workflow correctly stopped before the second job.
- **`validate_exports` and `assemble` never ran** - both remain `pending`.
- **0 of 38 rasters** were assembled; no per-look S1 rasters, no `S2_20181027/` rasters, no
  composites, no support raster, no engineering class.
- **No wet observation stack manifest** was generated.
- **Feature compatibility with classification/mapping modules was not exercised** (nothing to
  check).
- **No wet-season classification** was attempted, fitted or produced.
- **No accuracy, validation, national or causal claim** of any kind is made.

---

## 6. Scientific limitations preserved (unchanged, not relaxed)

- **Sentinel-2 cloud:** the only approved optical fallback (S2A 2018-10-27) is **57.97 %
  cloudy**; the wet window has 1 optical acquisition in 1 half-month bin against a G7 floor of
  3 acquisitions and 2 bins. The floor remains **report-only**; no wet classification may be
  inferred from it even after a stack exists.
- **Sentinel-1 backend differences:** not yet exercised - no S1 job ran. When run, backend
  `sar_backscatter(gamma0-terrain, COPERNICUS_30, noise_removal=True)` is **not byte-identical**
  to the local `sarsen` RTC chain with the Task 20 GLO-30 DEM, and its thermal-noise algorithm
  differs from the local per-pixel note. The GLO-30 deviation stays restricted to OBU.
- **Backend optical approximations:** one accepted-SCL valid fraction replicated across all six
  bands, no per-band `DN != 0` mask, backend-side reprojection/resampling.
- **Six-class legend unchanged**; observed water is **not** a validated freshwater ecosystem
  classification; no labels or accuracy values were fabricated; Dynamic World is not used as
  ground truth; permanence still needs >= 2 distinct seasons.

---

## 7. Verification and tests

| Check | Result |
|---|---|
| Full suite (system Python 3.12) | see section 9 note below |
| Export file integrity | both downloads complete, recorded checksums match files on disk, 2 assets each |
| Frozen grid check | 7 PASS / 3 FAIL (dimensions, transform, origin) as tabulated in section 3 |
| Dry outputs unchanged | 143/143 baseline + 12/12 dry stack outputs byte-identical |
| Ledger | unchanged at 480,352,344 bytes |
| Backend job state | total 2, active 0; no duplicate or orphan jobs |
| Resume safeguard | refuses without creating a new job (verified) |
| Secret scan | no credential values in any staged/tracked file; `data/` and `.env` gitignored and unstaged; only pre-existing test-fixture dummy literals |
| Wet outputs | 0 rasters, no manifest - correctly withheld |

---

## 8. Decision and the exact next step

**Decision: stop.** The run was executed exactly as approved and the frozen validation
contract rejected the export. Fixing this requires a **researcher decision**, not a silent
code change, because every available remedy changes either the processing graph or the output
contract - both explicitly out of scope for Task 28 ("do not change product identities,
processing parameters, temporal windows, AOI or output grid to force success"; "do not
silently reproject, resample ... or accept a failed output").

Two independent blockers must be resolved, in this order, by an explicitly approved follow-up
task:

1. **Grid-origin strategy** (the blocking failure). Options, each requiring approval:
   - pin the export to the frozen lattice inside the openEO graph itself (e.g. resample
     against a reference cube carrying the frozen grid), which changes the graph and its
     SHA-256; or
   - add an explicit, documented local regrid step onto the frozen lattice, which changes the
     export contract and introduces an interpolation the frozen recipe does not contain; or
   - abandon the openEO route for this cell and use the already-frozen Task 26 local
     manual-download workflow (`pilot/processing.wet_workflow.py`), which produces outputs on
     the exact lattice but requires the 13 GB manual download.
2. **Reflectance scaling strategy** (would reject immediately after #1): either apply the
   L2A BOA scaling in the graph so reflectance arrives in `[-0.5, 2.0]`, or explicitly
   redefine the accepted physical range with a recorded justification.

Until both are decided and an accepted wet stack exists, **no wet-season classification work
can proceed**: there is no stack, no manifest, no feature-compatibility evidence and no
permanence/observation basis. The immediate next step is therefore a researcher decision on
items 1 and 2 above - after that, a revised graph plus a fresh approval to re-run, then
re-run the readiness assessment before any classification is considered.
