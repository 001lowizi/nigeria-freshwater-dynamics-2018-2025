# Paired Route Comparison Specification — PILOT-OBU-2018-DRY

**Date:** 2026-12-17 (Task 22). **Status: SPECIFICATION ONLY — no openEO job was
submitted, no process graph was executed, 0 of the 500 pilot credits were consumed.**
This document is the frozen contract for the **next execution task**: run the second
(openEO) route over the same pinned inputs as the completed local observation stack,
decode both routes through the same handoff, and evaluate the G7 route-agreement
tolerances with the existing `pilot/agreement.py` comparator.

Prepared against the local stack provenance
[`task22_PILOT-OBU-2018-DRY_stack.json`](../datasets/task22_PILOT-OBU-2018-DRY_stack.json)
(SHA-256 `7cff3847cc6011cee7746c3f60cda9e3590ac01ee0126e9b831216ae961fcca7`), the
[clip-safe route specification](clip_safe_route_implementation_specification.md) (§1 shared
contract, §3 openEO route, §4 permission-first preflight rules) and the frozen G7 tolerances
in the [gate checklist](pre_pilot_gate_checklist.md) G7 row. Nothing here changes the AOIs,
windows, workload, grid, caps, tolerances, scorer or the approved unified optical–SAR
methodology.

## 1. Scope and sequencing

In scope for execution:

- **One window, one cell first:** `PILOT-OBU-2018-DRY`, 2018-01-01 … 2018-03-31 — the cell
  whose observation stack already satisfies G7 (S2 3 acquisitions / 2 bins, S1 3 / 3).
- The paired comparison of the two routes on that window: observation-inventory parity,
  valid-mask agreement, index parity, engineering class agreement, determinism and
  100 % provenance (§5, phase 1).
- Credit accounting against the 500-credit hard aggregate ceiling with pre-submission cost
  estimation and the recorded stop conditions (§6).

Sequenced, not executed now:

- **Change agreement (≥95 %)** compares2018 against 2025 for one AOI and season. It
  therefore needs `PILOT-OBU-2025-DRY` (workload cell #3) processed on **both** routes.
  That cell does not exist yet; phase 2 of this specification becomes executable only after
  it does. `pilot.agreement.compare_changes` enforces the 2018→2025 ordering, same AOI and
  season, identical grid/AOI mask, identical manifest/recipe/scorer digests and identical
  runtime IDs — this spec pins those digests (§3) so both years can satisfy the equality.

Explicitly out of scope: any scientific accuracy claim, any fitted-model scoring, any
second AOI, any national run, any credit spend in this task, and any change to the frozen
tolerances after results are seen.

## 2. Route definitions

| | Local route (reference, already executed) | openEO route (to be built and run in the next task) |
|---|---|---|
| Sources | Bounded CDSE S3 reads of the pinned products (§3), AOI-clipped staging | openEO load constrained **at load time** to the same AOI/halo, window, bands and exact product revisions/tiles; backend source IDs logged (route spec §3) |
| Radar | sarsen 0.9.6 RTC, frozen `RTC_PARAMETERS`, SNAP-style single thermal-noise subtraction, approved 2021 GLO-30 `N06E008` DEM for this cell, γ° VV/VH | `sar_backscatter` with terrain correction; the backend must evidence γ° convention, orbit/noise handling and **DEM identity** — an unspecified DEM or a σ° substitution cannot pass the common freeze |
| Optical | DN→SR exactly once, SCL before resampling, 0.80 joint support, NDWI/MNDWI/NDVI on the joint mask | Same chain semantics; masking before temporal reduction; alignment of categorical flags verified |
| Compositing | Frozen recipe (§3): half-month bins, median in bin, equal-weight median across bins; radar linear→dB once at the end | Identical recipe on the exported feature cube; no backend-side reinterpretation |
| Outputs | Stack rasters + `S1_engineering_water_class_20m.tif` (already produced) | Exported clipped feature cube + engineering class decode over the same window; graph/options checksum recorded |

The openEO route exports a **feature cube**, not a cloud classification: the common offline
diagnostic and comparator run locally on both routes' decoded payloads (route spec §3,
frozen scoring spec §3).

## 3. Frozen window contract (pinned separately from both routes)

The comparison is driven by `pilot.agreement.WindowContract`, constructed **before** either
route's payload is inspected. Grid and AOI come from the completed stack:

| Field | Pinned value |
|---|---|
| `cell_id` | `PILOT-OBU-2018-DRY` |
| `grid` | width 437, height 575, transform `(20, 0, 799360, 0, -20, 779980)`, extent `(799360, 768480, 808100, 779980)`, EPSG:6933, nodata `None` (20 m integer lattice) |
| `in_aoi` | 251,275 `True` of 251,275 grid pixels (pixel-centre rule, AOI bbox `8.284757, 6.034714, 8.375235, 6.125283`) — recomputed from the frozen rule, never copied from an output |
| `manifest_sha256` | `4b496f880aea465e10e24fbbdb1feece6e0b6ec49184cf446df5f97b87a38d24` — SHA-256 of `docs/datasets/pilot_workload_manifest_proposal.md`, shared by all 12 cells so the 2018/2025 change equality holds |
| `feature_recipe_sha256` | `45223384f22589761338b10849fdb8274bfde46d8f72bb2ad6b25fb5aaa7cbfd` — canonical JSON (sorted keys, no spaces) of the stack recipe's frozen parts: `aoi_bounds_wgs84`, `aoi_mask_rule`, `aoi_source`, `compositing`, `target_grid`, plus `optical.chain` and `radar.source`. Per-window fields (primary-date manifest path, new-date list) are excluded so the 2025 cell reproduces the same digest |
| `scorer_source_sha256` | `fcee774cc77ac0d4bd1346ece2a0408c9a50f70190b580ccb02e08fb7d8d9f60` — SHA-256 of `pilot/scoring.py`; both routes and the repeat must match |
| `configuration_sha256` | `ENGINEERING_CONFIGURATION_SHA256` = `c072ee6532ded06b20f4fb7a1f0063ccaefd9c74234ea55f36b4b75e56d8f191` (engineering-only; the comparator rejects anything else) |

Comparator identity for the record: `pilot/agreement.py` SHA-256
`19f420002cbb5841a6fd61b49e1a45a5e9184bcbce013dbc2c0aadf9c77e548f` at specification time;
the execution task records it again at runtime and stops if it changed without a recorded
decision.

**Pinned source assets** (`AssetRevision` tuples, unique per `(product_id, asset_id)`;
product identities as recorded in the stack manifest):

| Product (product_id) | Assets | Revision |
|---|---|---|
| `S2B_MSIL2A_20180105T094359_N0500_R036_T32NMM_20230801T191656.SAFE` | `B02 B03 B04 B08 B11 B12 SCL` | baseline `N0500` / processing `05.00`, tile `T32NMM`, R036 |
| `S2B_MSIL2A_20180125T094249_N0500_R036_T32NMM_20230806T022639.SAFE` | same seven | same |
| `S2A_MSIL2A_20180130T094231_N0500_R036_T32NMM_20230824T140859.SAFE` | same seven | same |
| `S1A_IW_GRDH_1SDV_20180131T174508_20180131T174533_020402_022DCB_2827_COG.SAFE.zip` | `VV VH` (IW GRD) | processing `01.00`, ascending R030 |
| `S1A_IW_GRDH_1SDV_20180212T174508_20180212T174533_020577_02336C_FC68_COG.SAFE.zip` | `VV VH` | same |
| `S1A_IW_GRDH_1SDV_20180224T174508_20180224T174533_020752_023902_2264_COG.SAFE.zip` | `VV VH` | same |
| `COP-DEM GLO-30 N06E008` (2021 tile, researcher-approved pilot-only deviation) | `DEM` | 2021 public-bucket release; **must not auto-extend to other AOIs** |

Derived features (NDWI/MNDWI/NDVI, support counts, bin occupancy, γ°) are not assets and
carry no `AssetRevision`. Both routes must observe these revisions independently — the
openEO route logs backend source IDs; copying expected metadata onto an output is not
evidence (route spec §5).

## 4. Output and handoff contract

1. Each route decodes its window to row-major `WaterState | None` codes (251,275 values)
   plus its feature cube (six reflectance bands, three indices, VV/VH dB, support counts,
   bin occupancy, valid masks) on the pinned grid.
2. Each route builds `ClassOutput(route, runtime_id, window, values)`; `runtime_id`
   identifies the executed runtime (code revision + backend identity) and must be **stable
   across both years** for phase 2 (`compare_changes` rejects a runtime change).
3. `payload_sha256` is computed by `ClassOutput` itself; the handoff digests
   (`local_sha256`, `openeo_sha256`) are **recorded at handoff time, never regenerated at
   comparison time**. A digest mismatch fails `_verify_pair` before any metric is computed.
4. `PairedOutputs(expected, local, openeo, local_sha256, openeo_sha256)` is the only input
   to `compare_classes`; `compare_changes(before, after, comparable=…)` takes two pairs plus
   an explicit joint comparability mask (pixels valid in both years **and** both routes).

## 5. Evaluation — the frozen G7 tolerances

Binding, unchanged from [controlled pilot design §5](controlled_pilot_design.md) and the
gate checklist G7 row. Report every metric with its support counts; do not relax any
threshold after results are seen.

| # | Tolerance | Exact rule | Where evaluated |
|---|---|---|---|
| 1 | **Observation-inventory parity = 0** | For every AOI pixel and each sensor: local and openEO counts of distinct valid acquisitions and the occupied half-month bin sets must be identical — maximum absolute difference exactly 0 | Execution harness (phase 1); counts come from the shared feature contract |
| 2 | **Valid-mask agreement ≥99 %** | Fraction of AOI pixels where the routes' composite valid masks agree ≥ 0.99, reported per sensor with the shared valid denominator | Execution harness (phase 1) |
| 3 | **Index parity** | On common valid pixels: median \|Δindex\| ≤ **0.02** and ≥ **95 %** of pixels within **±0.05**, for each of NDWI, MNDWI, NDVI (and the reflectance bands reported for diagnosis) | Execution harness (phase 1) |
| 4 | **Class agreement ≥98 %** | `pilot.agreement.compare_classes` → `Agreement.meets_threshold` with `minimum_percentage=98` on pixels both routes scored | `pilot/agreement.py` (phase 1) |
| 5 | **Change agreement ≥95 %** | `compare_changes` on the 2018/2025 pair with the joint comparability mask → threshold 95 | `pilot/agreement.py` (phase 2, needs `PILOT-OBU-2025-DRY`) |
| 6 | **Determinism** | Each route's full comparison run repeated from identical pinned inputs → identical payload SHA-256 and identical metrics (local byte-identical re-run already evidenced in Task 22 tests) | Execution harness (both phases) |
| 7 | **100 % provenance** | Every staged/exported record re-hashes to its manifest; every γ° manifest chain-links to its acquisition manifest; every asset revision observed from both routes matches §3 | Execution harness (both phases) |

Class/change outputs are labelled **`engineering_only`** (frozen scoring spec §3): the
diagnostic is the fixed VV < −17.0 dB cut with `ENGINEERING_CONFIGURATION_SHA256`, reported
with support, per-class counts and exclusions. Empty overlap is not estimable
(`meets_threshold` is `None`); a one-class comparison is trivial and must be identified as
such. The usable-observation floor stays **report-only** (S2 3, S1 3, minimum 3 — not
flagged). No accuracy, validation or ecological claim may be attached to these outputs.

## 6. Credits, ceilings and stop conditions

- **Hard aggregate: 500 credits for the whole pilot, no top-up** (gate G6). Balance at
  specification time: **0 consumed**.
- **Before any submission**, record a cost estimate from the documented CDSE factors (sync
  request = 7 credits; batch job fixed = 2 credits; conversion factors in
  [controlled pilot design §6](controlled_pilot_design.md)) and confirm
  `estimate + consumed ≤ 500`. An estimate that breaks the ceiling stops the task — do not
  submit "to see what it costs".
- Record **billed and held credits per job**, remaining balance, and the measured rate
  (credits per cell, credits per km²) — the reporting rule requires a measured rate, never
  an extrapolation from the 10 ha example.
- Prefer one batch job per route run; a sync request costs a flat 7 credits before compute.
- **Stop conditions** (inherited from route spec §4 and the pilot design): full-file or
  unbounded reads, unknown/changed product or DEM identity, clipped coverage failure,
  incompatible masks or grid, credential leakage, any resource guard that cannot bound the
  work, a failed job with unknown billing, or a guard/lock/ledger failure. No retries or
  wider fetches to work around a failed test; no scientific scoring of a failed route.
- The per-cell storage guard, aggregate ledger, single-job lock and disk-free checks apply
  to the openEO route's local decode/export exactly as to the local route. **No hard
  filesystem cap exists on this host** (recorded limitation, unchanged).

## 7. Preconditions for the execution task

1. Specific researcher permission for authenticated openEO access and any chargeable
   operation — separate from Task 14's diagnostic approval (route spec §4, "permission
   first"). This document does not grant it.
2. G4 free-disk re-measurement and headroom check before staging.
3. Ledger/lock state read (`data/aggregate_ledger.json`, `data/single_job.lock`); the
   single-job lock held for the whole comparison run.
4. §3 digests recomputed and compared to this specification; any mismatch stops the run
   until a recorded decision exists.
5. The openEO process graph, options checksum, backend/version/DEM evidence and source
   choice layer prepared and reviewed **before** submission — the graph is validated
   offline first, exactly as the local route's inputs were.

## 8. Evidence the execution task must record

- Per route: graph/options checksum, backend and version, DEM identity, source IDs logged
  at load time, observed CRS/transform/dimensions/nodata (not copied expectations),
  transfer/storage traces, billed/held credits, `runtime_id`.
- Handoff: `local_sha256`, `openeo_sha256` recorded before comparison.
- Metrics: all seven rows of §5 with support counts, per-class counts, exclusions, and
  explicit `engineering_only` labelling; determinism repeat digests; 100 % provenance
  re-verification.
- Failures: the minimal incompatibility recorded and escalated for a new implementation
  decision — never a silent product/DEM substitution, never a third route.
