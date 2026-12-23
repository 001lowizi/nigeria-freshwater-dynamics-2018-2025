# Task 29 - Repair the two CDSE openEO export failures (target grid + L2A reflectance scaling)

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018-2025)
**Cell:** `PILOT-OBU-2018-WET` (wet-season window 2018-07-01 .. 2018-10-31, inclusive)
**Date:** 2026-12-23
**Status:** **GRAPH AND VALIDATION REVISED - NO REMOTE EXECUTION.** The two Task 28 export
failures (frozen-grid mismatch, unscaled Sentinel-2 L2A reflectance) have been diagnosed from
the Task 28 backend log, the pinned product's own metadata and the rejected exports, and the
Sentinel-2 fallback graph has been revised to fix both at the source, offline and read-only.
**No job was created, started or downloaded; no `POST /jobs`, no `POST /jobs/{job_id}/results`,
no `GET /jobs/{job_id}/results`.** The attempt budget stays exhausted (2/2), both Task 28
rejected exports stay quarantined, and the revised graph needs a new explicit researcher
approval before it can run. **0 of 38 wet rasters exist; no wet observation stack, no stack
manifest.**

| Artefact | Path | State |
|---|---|---|
| Revised S2 graph SHA-256 | `build_s2_graph()` | `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd` (19 nodes; was `b3d22b2b...`, 18 nodes) |
| S1 graph SHA-256 | `build_s1_graph()` | `da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc` (5 nodes; **unchanged**) |
| Plan (regenerated) | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` | revised S2 graph, extent and SHA embedded |
| Preflight (regenerated) | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` | offline + read-only remote, **16/16 gates**, `jobs_created = 0` |
| Workflow state | `data/openeo/PILOT-OBU-2018-WET/state.json` (gitignored) | **unchanged**: `s2_fallback = failed (2 attempts)`, `active_job = null`, `s1_stack/validate_exports/assemble = pending` |
| Rejected exports | `data/openeo/.../exports/s2_fallback/attempt_{1,2}_rejected/` (gitignored) | preserved, never accepted or modified |
| Wet stack manifest | `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json` | **absent** (correctly withheld) |
| Wet stack rasters | `data/processed/PILOT-OBU-2018-WET/` | **absent** (nothing assembled) |

---

## 1. Starting state and constraints

| Check | Result |
|---|---|
| Branch / HEAD at start | `main` at `525bb32` ("Report the stopped CDSE openEO wet-season run (Task 28)") = `origin/main`; working tree clean |
| Workflow state | `s2_fallback = failed, attempts = 2`, `active_job = null`, `updated_at_utc = 2026-12-23T06:37:34Z` |
| Backend jobs before | `GET /jobs`: **total 2, active 0** - `j-26122306273047e48d56bcd259ee186e`, `j-26122306290040b4b1c2bb9a7aefb70f`, both `finished`, both titled with old graph `b3d22b2bb832` |
| Dry outputs | **143/143** baseline files byte-identical (678,848,152 bytes); **12/12** Task 22 dry stack outputs match |
| Ledger | `data/aggregate_ledger.json` `used_bytes = 480,352,344` of 260,000,000,000, unchanged |
| Permitted operations | offline code/tests/docs; read-only CDSE GETs; non-submitting `POST /validation`; read-only MTD fetch. **No job creation, start, result request or download.** |

---

## 2. Diagnosis (evidence from Task 28)

### 2.1 Frozen-grid failure (deterministic, offset 0.73 px)

Backend log (`data/openeo/PILOT-OBU-2018-WET/logs/s2_fallback_attempt_2.log`) shows every
direct `load_collection` is laid out with `upperLeft = (799365.3857125767, 779974.5040824267)`,
which is exactly the EPSG:6933 reprojection of the **WGS84 AOI north-west corner**
(8.284757, 6.125283) - a raw, fractional corner that is not on the frozen 20 m lattice.
`resample_spatial(projection = 6933, resolution = 20, align = "upper-left")` keeps that same
origin (the log shows the identical `upperLeft` after resampling), so `align = "upper-left"`
only preserves the incoming origin; it cannot move it onto the frozen lattice. The subsequent
`filter_bbox` to the exact frozen extent `(799360, 768480, 808100, 779980)` then has to be
snapped outward to the anchor's pixel lattice:

| Axis | Requested bound | Index against anchor `(799365.3857125767, 779974.5040824267)` | Snapped bound |
|---|---|---|---|
| West | 799360 | `floor((799360 - 799365.3857125767) / 20) = floor(-0.26929) = -1` | 799345.3857125767 |
| East | 808100 | `ceil((808100 - 799365.3857125767) / 20) = ceil(436.73071) = 437` | 808105.3857125767 |
| North | 779980 | `floor((779974.5040824267 - 779980) / 20) = floor(-0.27480) = -1` | 779994.5040824267 |
| South | 768480 | `ceil((779974.5040824267 - 768480) / 20) = ceil(574.72520) = 575` | 768474.5040824267 |

Width `437 - (-1) = 438`, height `575 - (-1) = 576`: this reproduces both rejected exports
exactly - `shape (576, 438)`, transform `(20, 0, 799345.3857125767, 0, -20, 779994.5040824267)`.
The frozen extent is the outward 20 m snap of the reprojected AOI bbox
`(799365.3857126, 768483.5867224, 808095.2713771, 779974.5040824)` -> `(799360, 768480, 808100, 779980)`,
i.e. the AOI sits 5.39 m inside the frozen west edge and 5.50 m inside the frozen north edge;
anchored on the AOI corner, those two frozen edges fall across a lattice line and each gains
one full pixel.

### 2.2 Reflectance-scaling failure (deterministic)

The Task 28 exports carried raw Sentinel-2 L2A DN, not reflectance (band 1 min 247, max 10800;
all six reflectance bands across both rejected exports min 87, max 10800), so the pre-existing
physical range check `[-0.5, 2.0]` rejected them (failure 1 fires first, so this was latent).

The pinned product's own metadata (`MTD_MSIL2A.xml`, asset href on the pinned STAC item,
54,944 bytes, SHA-256 `c78fdd25860ac2d70becaf0aee3f2c1f7a188ab50f8f136050e8961699a28a1b`) gives:

| Field | Value |
|---|---|
| `PROCESSING_BASELINE` | `05.00` |
| `BOA_QUANTIFICATION_VALUE` | `10000` (unit `none`) |
| `BOA_ADD_OFFSET` (band_id 0..12) | **-1000** for every band |

So for this product the physical reflectance is **`rho = (DN + BOA_ADD_OFFSET) / BOA_QUANTIFICATION_VALUE = (DN - 1000) / 10000`**.
The top-level STAC `raster:bands` summary on the CDSE collection reports `scale = 0.0001`,
`offset = 0`; that is a simplification which contradicts the product metadata, and dividing
by 10000 alone would bias every value by +0.1 (DN 10800 -> 1.08 instead of 0.98, DN 247 ->
0.0247 instead of -0.0753).

---

## 3. What changed

### 3.1 Sentinel-2 target grid: request the frozen extent in EPSG:6933 *before* resampling

The layout origin of the backend cube is the **north-west corner of the requested
`spatial_extent`, reprojected into the working CRS** (proved by the Task 28 log: the
reprojected WGS84 corner equals `layoutLeft` to the last digit, and `resample_spatial`
carries that origin through). Therefore the only way to put the cube on the frozen lattice
is to make the requested extent itself the frozen lattice extent in the target CRS, so that
the reprojection is the identity:

- all four `load_collection` nodes (`load_s2_reflectance_10m`, `load_s2_reflectance_20m`,
  `load_s2_scl_near`, `load_s2_scl_validity`) now request
  `{"west": 799360.0, "south": 768480.0, "east": 808100.0, "north": 779980.0, "crs": 6933}`
  instead of the WGS84 AOI `{"west": 8.284757, ..., "crs": 4326}`. The pinned collection
  `SENTINEL2_L2A`, temporal extent `["2018-10-27", "2018-10-28"]`, band lists and `properties`
  pins are unchanged.
- `resample_spatial(projection = 6933, resolution = 20, method = average|near, align = "upper-left")`
  is unchanged (the explicit `align` was already present); it now only pins projection,
  resolution and alignment on an already lattice-aligned cube.
- `filter_bbox` to the exact frozen extent is unchanged; on the frozen-anchored cube the
  bounds land on integer pixel indices.

With the anchor at `(799360.0, 779980.0)` (both exact doubles, no reprojection) the same
index arithmetic gives `floor(0) = 0` .. `ceil(8740 / 20 = 437.0) = 437` columns and
`floor(0) = 0` .. `ceil(11500 / 20 = 575.0) = 575` rows: **437 x 575, transform
`(20, 0, 799360, 0, -20, 779980)`, EPSG:6933** - the frozen grid, with no expansion possible.

### 3.2 Sentinel-2 reflectance: explicit metadata-derived scaling inside the graph

Reflectance is now converted from DN inside the graph with the product's own constants,
carried in the module with provenance:

| Constant | Value | Source |
|---|---|---|
| `S2_MTD_SHA256` | `c78fdd25860ac2d70becaf0aee3f2c1f7a188ab50f8f136050e8961699a28a1b` | pinned product `MTD_MSIL2A.xml` |
| `S2_BOA_QUANTIFICATION_VALUE` | `10000.0` | `BOA_QUANTIFICATION_VALUE` (PB 05.00) |
| `S2_BOA_ADD_OFFSET` | `-1000.0` | `BOA_ADD_OFFSET`, band_id 0..12 |
| `S2_REFLECTANCE_MIN`, `S2_REFLECTANCE_MAX` | `-0.15`, `1.05` | export-validation envelope (see 3.3) |

New node `s2_reflectance_scaled` (process `apply` over `merge_reflectance`) whose callback
`process_graph` is the literal formula: `offset1: add(x = from_parameter "x", y = -1000.0)` ->
`scale1: divide(x = from_node "offset1", y = 10000.0, result = true)`. It sits between
`merge_reflectance` and `merge_with_scl`; `merge_with_scl.cube1` now points at
`s2_reflectance_scaled`. Node count 18 -> 19; `GRAPH_PROCESS_IDS` gains `add` and `divide`
(both inside the callback; both present in the backend's 147 processes).

**Why an `apply` callback and not two top-level nodes.** The first formulation used
top-level `add` (node `s2_reflectance_offset`) then `divide` (node `s2_reflectance_scaled`)
directly on the merged cube (20 nodes, SHA `b08ae30cec406d57169049510dbd81a270fbb01636b3f95963a48e2e7b872ba8`).
The **non-submitting `POST /validation`** dry-run rejected it:

```
Unexpected error during 'add' (node id 's2_reflectance_offset'): Exception('Datatype unknown.').
The process had these arguments: {'x': DryRunDataCube(metadata=CollectionMetadata(...)), 'y': -1000.0}
```

The CDSE validator cannot type cube-level arithmetic in its dry run. Six formulations were
probed through the same non-submitting `POST /validation` endpoint only (no job, no state
write):

| Variant | Where the arithmetic sits | Nodes | `POST /validation` |
|---|---|---|---|
| v1 top-level `add` -> `divide` after `merge_reflectance` | cube-level | 20 | **invalid** (`Datatype unknown`) |
| v2 `apply(add -> divide)` after `merge_reflectance` | per-pixel callback | 19 | **valid** |
| v3 `linear_scale_range(x, 0, 65535, -0.1, 6.4535)` after `merge_reflectance` | cube-level unary | 19 | valid |
| v4 `apply(add -> divide)` on each reflectance load | per-pixel callback | 20 | valid |
| v5 top-level `add` -> `divide` on each reflectance load | cube-level | 22 | **invalid** (`Datatype unknown`) |
| v6 `linear_scale_range` on each reflectance load | cube-level unary | 20 | valid |

**v2 was chosen**: it is the only valid variant that states the MTD formula with its own two
constants (`-1000` offset, `10000` quantification) rather than as affine end-points, it needs
one node, and the `apply` per-pixel path is the one the validity mask already used in
production in Task 28. (`linear_scale_range` with inputMin 0 / inputMax 65535 / outputMin
-0.1 / outputMax 6.4535 is algebraically identical and clips nothing for uint16 DN, but hides
the offset in magic numbers; it is recorded here as a fallback if ever needed.)

**SCL and masks untouched**: the SCL branch (`load_s2_scl_near` -> `resample_spatial(method = "near")`
-> `filter_bbox` -> merged into `merge_with_scl.cube2`) is byte-identical to Task 27; the
valid-fraction branch (`load_s2_scl_validity` -> `apply` callback of `eq`/`or`/`not`/`and`/`is_valid`/`if`
-> `resample_spatial(method = "average")` -> `filter_bbox` -> `rename_labels` -> merged) is
byte-identical to Task 27; both bypass the scaling node entirely. SCL stays categorical
(nearest neighbour, integer codes), `valid_fraction` stays the averaged accepted-SCL fraction
in [0, 1]. `s2_valid_fraction_apply` still checks the validity-mask callback, now alongside
the new `s2_validity_mask_categorical` check.

### 3.3 Graph audit, export validation and limitations

- `graph_audit`: `load_spatial_pinned` is now per step - S2 loads must equal the frozen
  EPSG:6933 extent, S1 keeps its Task 27 WGS84 extent (out of scope, unchanged). New checks
  `s2_reflectance_scaling` (exactly one `apply` over `merge_reflectance`; callback has exactly
  one `add` with `S2_BOA_ADD_OFFSET` on `from_parameter "x"` and one `divide` with
  `S2_BOA_QUANTIFICATION_VALUE` feeding `merge_with_scl.cube1`; **no top-level arithmetic
  node anywhere**), `s2_validity_mask_categorical`, updated `s2_valid_fraction_apply`
  (exactly two `apply` nodes: validity mask and scaling) and `s2_scl_unscaled`. All 17 S2
  checks and all S1 checks pass.
- `validate_s2_export`: the physical range check `[-0.5, 2.0]` is kept (rejects raw DN,
  Task 28 failure 2) and a metadata-derived offset-corrected envelope `[-0.15, 1.05]` is
  added: DN >= 0 maps to >= -0.1, and this pinned scene's DN range 87..10800 maps to
  `[-0.0913, 0.98]`; a plain divide-by-10000 (max 1.08) and a sign-flipped offset (min
  0.1087, max 1.18) are rejected with an explicit "wrong DN->reflectance conversion" message.
  The validation statistics now record `reflectance_min`, `reflectance_max` and
  `reflectance_scaling` (formula, both constants, processing baseline `05.00`, MTD SHA-256).
- `LIMITATIONS` updated: the reflectance scaling is now explicit in the graph from the
  product's MTD, and exact lattice alignment is stated as **unverified until an approved job
  actually runs** - the graph anchors the backend grid on the frozen origin by construction
  and validation rejects any dimension, CRS, transform or band mismatch, but only a real
  export can demonstrate it.

Graph SHA-256: S2 `5112f2eb7aa933e7880b9f99ebef6fd147ebfe17ddd1c915dcbf715d1bbf85bd`
(19 nodes, process ids `add, and, apply, divide, eq, filter_bbox, if, is_valid,
load_collection, merge_cubes, not, or, rename_labels, resample_spatial, save_result`);
S1 `da5279110b5fc460650d3a8f70a901d3c9d5c2b98bc8347b25f3ede7c55ab8cc` (5 nodes, unchanged).

---

## 4. Verifications (all offline / read-only)

| # | Verification | Result |
|---|---|---|
| 1 | Revised graph construction | `test_s2_graph_explicit_target_grid_before_resampling`, `test_s2_graph_metadata_scaling_chain_and_categorical_paths` OK; deterministic; audit 19 S2 nodes / 5 S1 nodes all checks pass; **40 tests OK** in `tests/test_openeo_wet_workflow.py` (33 prior + 7 new) |
| 2 | Exact bounds / width / height / transform / CRS vs frozen lattice | S2 loads request `{west 799360.0, south 768480.0, east 808100.0, north 779980.0, crs 6933}`; `(east-west)/20 = 437`, `(north-south)/20 = 575`, west/north multiples of 20; `filter_bbox` extent equals `_grid_extent_6933()`; frozen constants `(20, 0, 799360, 0, -20, 779980)`, `EPSG:6933`; S1 load extent still WGS84 `(8.284757, 6.034714, 8.375235, 6.125283)` |
| 3 | S2 scaling formula vs product metadata and representative DN | `S2_MTD_SHA256` = MTD file hash; `BOA_QUANTIFICATION_VALUE = 10000`, `BOA_ADD_OFFSET = -1000`, `processing:version = 05.00`; `(87 - 1000)/10000 = -0.0913`, `(247 - 1000)/10000 = -0.0753`, `(1000 - 1000)/10000 = 0.0`, `(10800 - 1000)/10000 = 0.98`; divide-only max 1.08 and sign-flipped max 1.18 rejected |
| 4 | SCL / mask categorical semantics | SCL nearest-neighbour, merged unscaled (`s2_scl_unscaled`); valid-fraction mask callback unchanged and free of arithmetic (`s2_validity_mask_categorical`); all six reflectance bands are the only path through `s2_reflectance_scaled` |
| 5 | Export validation against both Task 28 failure cases | `test_task28_grid_mismatch_failure_case_is_rejected` reproduces `shape (576, 438) != frozen (575, 437)` and the snapped origin; `test_task28_unscaled_dn_failure_case_is_rejected` reproduces the raw-DN rejection; `test_real_task28_rejected_exports_fail_validation` runs `validate_s2_export` on both real quarantined exports (both reject with the grid error); `test_offset_corrected_scaling_envelope_rejects_wrong_conversions` also covers divide-only, sign-flipped and the correct round-trip |
| 6 | CDSE non-submitting `POST /validation` | both graphs **valid, 0 errors** (`remote_graph_validation` gate: `submitting = false`, `creates_job = false`, `post_validation_calls = 2`) |
| 7 | Read-only remote preflight | `--preflight --remote`: **16/16 gates pass** (9 offline + 7 remote); `all_passed = true`, `submission_performed = false`, `jobs_created = 0`; 147 processes incl. `add`, `divide`; GTiff supported; 11 STAC items verified; collections present with required bands |
| 8 | No remote jobs created | `GET /jobs` before and after: **both total 2, active 0**, identical ids `j-26122306273047e48d56bcd259ee186e` and `j-26122306290040b4b1c2bb9a7aefb70f`, both `finished`, both old graph `b3d22b2bb832`; `state.json` unchanged (`updated_at_utc 2026-12-23T06:37:34Z`) |
| 9 | Task 26 dry outputs / data unchanged | baseline hashes **143/143 match** (678,848,152 bytes); preflight `dry_outputs_unchanged` **12/12** Task 22 stack outputs; ledger `used_bytes` 480,352,344 unchanged; no lock; wet processed dir and stack manifest still absent |
| 10 | Full test suite + secret scan | **488 tests OK, 5 skipped** (system Python 3.12; 481 baseline + 7 new); targeted workflow module 40 OK; secret scan of 213 tracked files: no `.env` secret value present, `.env` and `data/` ignored and untracked, only pre-existing benign mentions (the header name `X-Amz-Security-Token` in the Task 28 report/decision log note and dummy fixtures in `tests/`) |

### Honest status of the two fixes

- **Scaling is solved at the graph level and enforced in code and validation**: the graph
  explicitly computes `(DN - 1000) / 10000` from the pinned product's MTD inside an `apply`
  callback that the CDSE validator accepts (v2), the constants are pinned with MTD SHA-256,
  the structural audit asserts the chain, and export validation rejects raw DN, divide-only
  and sign-flipped variants. It has not been observed on a real export because no job may be
  submitted.
- **Grid alignment is engineered, not empirically observed**: the Task 28 log proves the
  backend layout origin is the requested extent's NW corner, and the revised graph requests
  the frozen extent in the layout CRS so that this corner is exactly `(799360.0, 779980.0)`
  by identity reprojection; the pixel arithmetic then yields exactly 437 x 575 at the frozen
  transform. The CDSE validator accepts the graph, the read-only preflight passes and
  `validate_s2_export` will reject any residual mismatch (dimension, CRS, transform, bands)
  without assembling anything. But exact alignment rests on graph construction + validation +
  the non-submitting `/validation` dry run + read-only preflight - **no empirical job run is
  permitted in this task**.

---

## 5. Attempt budget, approval and next step

- Attempt history is preserved: `s2_fallback` stays `failed` with `attempts = 2`, both
  rejected exports stay in `attempt_{1,2}_rejected/`, `active_job = null`, no third job was
  created, and the counter was not reset.
- Because the counter is exhausted (2/2), a plain re-run would raise
  `RemoteJobFailed: ... exhausted 2 attempt(s)`. A new approved run must explicitly raise the
  budget by one attempt. **Exact command for the next approved remote execution:**

```
..\.venv\Scripts\python.exe -m pilot.processing.openeo_wet_workflow --run --approve-remote --max-attempts 3
```

This authorises (for researcher approval before use): non-submitting `POST /validation`
again inside `--run`, then `POST /jobs` + `POST /jobs/{job_id}/results` for one `s2_fallback`
attempt (attempt 3, graph `5112f2eb7aa933e7`), its `GET /jobs/{job_id}/results` download,
export validation, and - only if the S2 export is accepted - the `s1_stack` job (10 pinned
ascending R030 looks, graph `da5279110b5fc460`), then `validate_exports` and `assemble`.
If the S2 export fails validation again it is quarantined and nothing is assembled.

---

## 6. Files changed

| File | Change |
|---|---|
| `pilot/processing/openeo_wet_workflow.py` | S2 load extent -> frozen EPSG:6933 extent; `_reflectance_scaling_process_graph()` + `s2_reflectance_scaled` apply node; MTD scaling constants; `GRAPH_PROCESS_IDS` += `add`, `divide`; per-step `load_spatial_pinned`; new audit checks; metadata-derived reflectance envelope and scaling provenance in `validate_s2_export`; updated limitations |
| `tests/test_openeo_wet_workflow.py` | 7 new tests (target grid before resampling, scaling chain and categorical paths, MTD formula with representative DN, both Task 28 failure cases, wrong-conversion envelope, real rejected exports) and updated load-extent expectations |
| `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_plan.json` | regenerated: revised S2 graph, extent and SHA-256 |
| `docs/datasets/task27_PILOT-OBU-2018-WET_openeo_preflight.json` | regenerated: 16/16 gates, both graphs valid, `jobs_created = 0` |
| `docs/reports/task29_wet_season_export_fix.md` | this report |
| `docs/reports/progress_report.md`, `docs/reports/decision_log.md` | Task 29 section appended |

No file under `data/` or `.env` is tracked or staged.
