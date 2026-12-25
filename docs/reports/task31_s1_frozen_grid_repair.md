# Task 31 - Repair Sentinel-1 frozen-grid alignment (graph repair and read-only preflight, no remote execution)

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018-2025)
**Cell:** `PILOT-OBU-2018-WET` (wet-season window 2018-07-01 .. 2018-10-31, inclusive)
**Date:** 2026-12-25
**Status:** **GRAPH REPAIRED AND PREFLIGHTED - NO REMOTE EXECUTION.** Starting from
`ab492fdc3ea8e96627eede08fa83594da266892f`, the Sentinel-1 `load_s1_grd` node now requests
the frozen target extent in EPSG:6933 instead of the WGS84 AOI extent, exactly as the
accepted Sentinel-2 graph already does. The S1 graph SHA-256 is now
`b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f` (was
`da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc`). The Sentinel-2 graph
(`5112f2eb7aa933e7...`) and its accepted export are untouched. Both graphs pass the CDSE
non-submitting `POST /validation` with zero errors; the read-only remote preflight passes
**16/16 gates** with **0 jobs created**. **No openEO job was submitted, no Sentinel-1 data
were downloaded or processed, no counter was reset, no rejected export was deleted or
overwritten, no wet stack was assembled and no classifier was fitted.** The next remote
execution requires a new explicit researcher approval.

| Artefact | Path | State |
|---|---|---|
| Revised S1 graph SHA-256 | `build_s1_graph()` | `b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f` (5 nodes; was `da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc`) |
| S2 graph SHA-256 | `build_s2_graph()` | `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd` (19 nodes; **unchanged**) |
| S2 accepted export | `data/openeo/.../exports/s2_fallback/attempt_3/` (gitignored) | untouched, sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793` |
| Rejected S1 exports | `data/openeo/.../exports/s1_stack/attempt_{1,2,3}_rejected/` (gitignored) | untouched (10 GeoTIFFs each; byte-identical to Task 30) |
| Plan (regenerated) | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` | new S1 graph, extent and SHA embedded |
| Preflight (regenerated) | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` | 16/16 gates, both graphs valid, `jobs_created = 0` |
| Workflow state | `data/openeo/PILOT-OBU-2018-WET/state.json` (gitignored) | **unchanged** (`updated_at_utc = 2026-12-25T01:20:14Z`): `s2_fallback = complete (attempts 3)`, `s1_stack = failed (attempts 3)`, `active_job = null`, `validate_exports/assemble = pending` |
| Wet stack manifest / rasters | `docs/datasets/task27_..._openeo_stack.json`, `data/processed/PILOT-OBU-2018-WET/` | **absent** (correctly withheld) |

---

## 1. Preconditions

| Check | Result |
|---|---|
| Branch / HEAD at start | `main` at `ab492fdc3ea8e96627eede08fa83594da266892f` = `origin/main`; working tree clean |
| Task 30 outcome inspected | S2 accepted on the frozen grid (EPSG:6933, 437 x 575, transform `(20, 0, 799360, 0, -20, 779980)`, reflectance `[-0.0913, 0.98]`); S1 rejected on transform `(20, 0, 799365.3857125767, 0, -20, 779974.5040824267)` on attempts 1-3 for graph `da527911...` |
| Backend jobs before | `GET /jobs`: **total 6, active 0**, all `finished` (2 Task 28 S2, 1 Task 30 S2 accepted, 3 Task 30 S1 rejected) |
| Dry outputs | **143/143** baseline files match (678,848,152 B); ledger 480,352,344 B; no lock |

## 2. Change: `load_s1_grd` requests the frozen EPSG:6933 extent

**Diagnosis carried from Task 30:** the backend anchors the layout of every
`load_collection` on the north-west corner of the requested `spatial_extent`, reprojected
into the working CRS. With the WGS84 AOI extent that corner becomes
`(799365.3857125767, 779974.5040824267)`; `sar_backscatter` and
`resample_spatial(6933, 20, bilinear, align="upper-left")` preserve it, and `filter_bbox`
to the frozen extent writes 437 x 575 at that shifted origin (+5.3857 m east, -5.4959 m
south). The accepted S2 Task 30 export proved the remedy: requesting the frozen extent in
the target CRS makes the reprojection the identity, so the anchor is exactly
`(799360.0, 779980.0)` and the written extent is the frozen extent.

**Edit in `pilot/processing/openeo_wet_workflow.py` (`build_s1_graph()`):**

```json
"load_s1_grd": {
  "process_id": "load_collection",
  "arguments": {
    "id": "SENTINEL1_GRD",
    "spatial_extent": {"west": 799360.0, "south": 768480.0, "east": 808100.0, "north": 779980.0, "crs": 6933},
    "temporal_extent": ["2018-07-01", "2018-11-01"],
    "bands": ["VV", "VH"],
    "properties": { ... unchanged S1_PROPERTIES ... }
  }
}
```

- **Old S1 graph SHA-256:** `da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc`
  (5 nodes, WGS84 load extent `{west 8.284757, south 6.034714, east 8.375235, north 6.125283, crs 4326}`).
- **New S1 graph SHA-256:** `b017629c76a2933d28a3636cc1c1aa209b59dd64bf13830a29daf5a776b51f1f`
  (5 nodes, frozen EPSG:6933 load extent above).
- **Unchanged in S1:** the ten pinned ascending R030 acquisitions (`PINNED_PRODUCTS`:
  2018-07-06, 2018-07-18, 2018-07-30, 2018-08-11, 2018-08-23, 2018-09-04, 2018-09-16,
  2018-09-28, 2018-10-10, 2018-10-22), the property constraints (`platform = sentinel-1a`,
  `sat:orbit_state = ascending`, `sat:relative_orbit = 30`, `sar:instrument_mode = IW`,
  `product:type = IW_GRDH_1S`, `processing:version = 01.00`), temporal extent
  `["2018-07-01", "2018-11-01"]`, bands `["VV", "VH"]`, the `sar_backscatter` node
  (`gamma0-terrain`, `COPERNICUS_30`, `noise_removal = true`), the `resample_spatial` node
  (`projection 6933`, `resolution 20`, `method bilinear`, `align upper-left`), the exact
  `filter_bbox` extent and the `save_result` GTiff node.
- `_spatial_extent_wgs84()` is retained only for WGS84 pin/bbox coverage checks (and as a
  reference for tests); it is no longer used as a load anchor in either graph.

## 3. Graph audit changes

- `graph_audit` `load_spatial_pinned` now requires the frozen `_grid_extent_6933()`
  extent on **both** steps (S2 since Task 29, S1 since Task 31); the per-step WGS84
  exemption for `s1_stack` is removed.
- New S1-specific check `s1_load_frozen_extent_6933`: `load_s1_grd` is a `load_collection`
  whose `spatial_extent` equals `_grid_extent_6933()` and is **not** `_spatial_extent_wgs84()`.
- Audit results: `s1_stack` `passed = true`, 14/14 checks true (incl. `load_spatial_pinned`,
  `s1_load_frozen_extent_6933`, `s1_resample_bilinear`, `s1_sar_backscatter_pinned`,
  `clip_frozen_extent`, `load_bands_pinned`, `load_properties_pinned`, `load_temporal_pinned`);
  `s2_fallback` `passed = true`, 18/18 checks true (unchanged).

## 4. Grid arithmetic

| Item | Value |
|---|---|
| Requested S1 extent | west **799360.0**, south **768480.0**, east **808100.0**, north **779980.0**, crs **6933** |
| Width | `(808100 - 799360) / 20 = 8740 / 20 = 437` |
| Height | `(779980 - 768480) / 20 = 11500 / 20 = 575` |
| Lattice alignment | west and north are exact multiples of 20 -> anchor `(799360.0, 779980.0)` |
| Transform | `(20, 0, 799360, 0, -20, 779980)` |
| CRS | EPSG:6933 |
| WGS84 anchor in S1 graph | **none** (no `crs: 4326`, no AOI coordinates in the serialized graph) |

This is the same extent that produced the accepted Task 30 S2 export (EPSG:6933, 437 x 575,
frozen transform). The S1 graph is anchored on the frozen origin by construction; exact S1
alignment remains unverified until an approved S1 job actually runs, and
`validate_s1_export` rejects any dimension, CRS, transform, band, date or nodata mismatch
without assembling anything.

## 5. Tests

- **New:** `test_s1_graph_loads_frozen_epsg6933_extent` - asserts the exact `load_s1_grd`
  extent `{west 799360.0, south 768480.0, east 808100.0, north 779980.0, crs 6933}` equals
  `_grid_extent_6933()` and the frozen extent constants, differs from `_spatial_extent_wgs84()`,
  no WGS84 extent remains in the S1 graph, exact grid arithmetic (437 x 575, integer 20 m
  offsets, frozen transform), preserved 5-node chain / RTC / resample / clip / save, pinned
  ten ascending R030 dates, properties and VV/VH, audit pass including
  `s1_load_frozen_extent_6933`, the new S1 SHA-256 and the unchanged S2 SHA-256.
- **Updated:** `test_s2_graph_explicit_target_grid_before_resampling` (the S1 load is now the
  same frozen extent, not WGS84); `test_s2_graph_metadata_scaling_chain_and_categorical_paths`
  (expected S1 audit hash -> `b017629c...`).
- `PinAndGraphTests`: 9 tests OK (fast).
- `tests.test_openeo_wet_workflow`: **41 tests OK** (module grew from 40 to 41 with the new
  test; re-run after the final `LIMITATIONS` wording update, 209.8 s).
- Full suite: **489 tests OK, 5 skipped** (409.7 s, system Python 3.12) - 488 baseline + 1 new
  Task 31 test. The full suite was started before the final `LIMITATIONS` wording edit (a
  text-only change to one limitation sentence that is not part of any process graph); the
  workflow module's 41 tests were re-run after that edit and pass.

## 6. Read-only validation (no remote jobs)

The read-only remote preflight (`--preflight --remote`, final file generated `2026-12-25T02:26:26Z`)
passed **16/16 gates** (9 offline + 7 remote), `all_passed = true`, `failed_gates = []`,
`jobs_created = 0`, `submission_performed = false`, `remote_submission_authorised = false`:

- **`remote_graph_validation`** (CDSE non-submitting `POST /validation`, `submitting = false`,
  `creates_job = false`, 2 calls): `s1_stack {valid: true, errors: []}` (graph
  `b017629c...`, 5 nodes) and `s2_fallback {valid: true, errors: []}` (graph `5112f2eb...`,
  19 nodes) - **zero graph validation errors**.
- `process_graphs` (offline): both graphs pass all audit checks; S1 `b017629c...`, S2
  `5112f2eb...`.
- `remote_single_active_job`: total 6, active 0; `remote_processes`: 147, none missing;
  `remote_file_formats`: GTiff supported; `remote_collections`: S1/S2 bands present;
  `remote_stac_items`: 11/11 items verified; `dry_outputs_unchanged`: 12/12 Task 22 outputs.
- `GET /jobs` before and after the whole task: **identical**, total 6, active 0, same ids and
  statuses - **no remote job was submitted**.

## 7. Preservation, counters and integrity

| Check | Result |
|---|---|
| Sentinel-2 graph hash | unchanged `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd` (19 nodes) |
| Sentinel-2 accepted export | untouched: `exports/s2_fallback/attempt_3/openEO_2018-10-27Z.tif` sha256 `943a00f1a462e18a6c1fa12ba8ba3c8560c4255bbf30c691d0d7389a536e1793` |
| Rejected S2 Task 28 exports | preserved: `attempt_{1,2}_rejected/openEO_2018-10-27Z.tif` (sha256 `8800b838bec790fc...`) |
| Rejected S1 Task 30 exports | preserved: `attempt_{1,2,3}_rejected/`, 10 GeoTIFFs each, byte-identical (`openEO_2018-07-06Z.tif` sha256 `59e303fc6d963732...`) |
| S1 attempt counter | **not reset**: `s1_stack = failed, attempts = 3`, `job_history` still 3 rejected attempts |
| S2 counter / state | `s2_fallback = complete, attempts = 3`, accepted `attempt_3`; `active_job = null`; `validate_exports/assemble = pending`; state file unchanged (`updated_at_utc = 2026-12-25T01:20:14Z`) |
| Dry-season outputs | **143/143** baseline files unchanged (678,848,152 B); ledger `used_bytes = 480,352,344` unchanged; no lock; no wet stack, no manifest, no `data/processed/PILOT-OBU-2018-WET/` |
| Secret scan | clean (no `.env` value in tracked files; `.env` and `data/` ignored and untracked; only pre-existing benign `X-Amz-Security-Token` header-name notes and dummy test fixtures) |

## 8. Next step - requires new explicit researcher approval

**The previous approval does not authorise another run.** After this graph repair, the next
remote execution command would be:

```
..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 4
```

- `--max-attempts 4` is required because the S1 attempt counter stands at 3 (exhausted at the
  Task 30 budget of 3) and is not reset; attempt 4 of `s1_stack` uses the revised graph
  `b017629c76a2933d...`.
- A resume run re-validates and re-hashes the accepted S2 export (`status = complete`) and
  creates **no new S2 job**; it submits **one** S1 job (10 pinned ascending R030 looks, VV/VH).
- If the S1 export passes the frozen-grid gate (EPSG:6933, 437 x 575, transform
  `(20, 0, 799360, 0, -20, 779980)`, ten dates, VV/VH, nodata NaN), the workflow proceeds to
  `validate_exports` and `assemble` (38 wet-season rasters + wet stack manifest); any
  mismatch is quarantined and nothing is assembled. No classifier is fitted and no six-class
  ecosystem classification is claimed.

## 9. Files changed

| File | Change |
|---|---|
| `pilot/processing/openeo_wet_workflow.py` | `build_s1_graph()`: `load_s1_grd.spatial_extent` -> frozen EPSG:6933 extent; docstring/comment; `graph_audit`: `load_spatial_pinned` both steps frozen, new `s1_load_frozen_extent_6933` check; `_spatial_extent_wgs84` docstring; `LIMITATIONS` alignment entry now states S2 verified empirically (Task 30) and S1 anchored by construction (Task 31) |
| `tests/test_openeo_wet_workflow.py` | new `test_s1_graph_loads_frozen_epsg6933_extent`; updated S1 extent assertion and S1 audit hash |
| `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` | regenerated with new S1 graph, extent and SHA |
| `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` | regenerated: 16/16 gates, both graphs valid, `jobs_created = 0` |
| `docs/reports/task31_s1_frozen_grid_repair.md` | this report |
| `docs/reports/progress_report.md`, `docs/reports/decision_log.md` | Task 31 sections appended |

No file under `data/` or `.env` is tracked or staged.
