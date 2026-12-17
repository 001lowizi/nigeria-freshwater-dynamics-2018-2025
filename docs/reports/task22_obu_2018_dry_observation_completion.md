# Task 22 — G7 observation-stack completion for the first pilot cell (PILOT-OBU-2018-DRY)

Status: **observation stack complete; the cell is ready for the paired-route
comparison**. The G7 usable-observation minimum is met for both sensors with
the frozen scorer's own primitives. No accuracy, validation, national or
causal claim is made: route agreement needs the second (openEO) route, which
is specified but **not executed** in this task.

Baseline commit: `66cbc69` (`Task 21 — gamma-nought RTC with sarsen on the
first pilot cell`).

Generated or changed artefacts:

- `pilot/acquisition/pilot_cell.py` — `resolve_item_pins` (one already-vetted
  shortlist item → the same bounded pin set as the primary route, with the
  frozen per-sensor selection guards) and `acquire_cell(pins=, guard_dir=)` so
  a per-product staging subdirectory still charges the whole cell.
- `pilot/processing/pipeline.py` — `process_sigma0`, the radar-only entry
  point (same verification, calibration recipe and storage controls) so every
  acquired look keeps its preserved σ° before RTC; the optical/radar decode
  helpers extracted for reuse; `_write_raster` now returns replaced bytes to
  the aggregate ledger (replace semantics, so a re-run does not inflate
  usage).
- `pilot/processing/rtc.py` — the σ° preservation check discriminates the
  Task 20 output directory from per-datatake output directories (no false
  mismatch); the manual pre-subtract moved into `_write_raster`.
- `pilot/processing/stack.py` — `process_stack`: window/bin filtering,
  read-back of the primary optical date, per-date decode of the new optical
  dates, γ° assembly from the RTC manifests, the frozen compositing recipe,
  per-pixel G7 observation support, the unfitted engineering water diagnostic
  and the stack manifest with the readiness assessment.
- `tests/test_stack.py` (18) — compositing/bin/support unit tests, the happy
  path with numeric assertions, byte-identical re-run, and eight guard tests
  (tampering, missing/duplicate/broken-chain RTC manifests, off-lattice
  rasters, out-of-window exclusion, single-job lock, unknown cell).
- Nine manifests under `docs/datasets/` (4 acquisition, 2 σ°, 2 γ°, 1 stack).

Staging and outputs (ignored by `.gitignore`, never committed):

- `data/interim/PILOT-OBU-2018-DRY` — 566,003,591 bytes
  (Task 20/21 content + the four new AOI-clipped products + DEM copies);
- `data/rtcw/{S1_20180131,S1_20180224}` — 336,122,422 bytes (RTC working
  copies, see §4);
- `data/processed/PILOT-OBU-2018-DRY` — 91,345,029 bytes (Task 20/21 outputs
  preserved + per-date σ°/γ° + the two new per-date optical products + the
  four stack rasters).

## 1. Scope and constraints

In scope:

- **One cell only**: `PILOT-OBU-2018-DRY`, window 2018-01-01 … 2018-03-31.
- Two additional Sentinel-1 and two additional Sentinel-2 observations,
  selected from the Task 19 shortlist under the frozen per-sensor rules, to
  bring the cell to the G7 minimum of 3 acquisitions **and** ≥2 distinct bins
  per sensor.
- The existing bounded CDSE S3 pipeline: required assets only, AOI-clipped
  staging, one acquisition at a time, integrity + SHA-256 provenance, per-cell
  guard and aggregate ledger, single-job lock. No whole-product ZIP, no
  national acquisition.
- Processing with the approved unified optical–SAR methodology unchanged:
  DN→SR exactly once, SCL/cloud rules, approved indices, frozen 20 m
  EPSG:6933 grid; thermal-noise and RTC decisions inherited unchanged from
  Task 21 (same engine, parameters and evidence), approved 2021 GLO-30 DEM
  for this cell only, original σ° products preserved with provenance,
  co-registration uncertainty documented.
- The G7 assessment with the actual `pilot/scoring` primitives (unmodified),
  reporting exclusions, spatial coverage, valid masks, grid consistency,
  provenance and reproducibility.
- A **prepared** paired openEO comparison specification; no job, no credit.

Out of scope and not performed:

- No openEO job, no credit consumption (0 of 500 credits used).
- No second cell, no other AOI, no national acquisition or processing
  (`PILOT-OBU-2018-WET`, LOK and NGU untouched).
- No water-classification product claim, no change detection, no accuracy or
  validation claim, no G7 route-comparison result (that is the next task).
- No change to AOIs, windows, workload, grid, tolerances, scorer or the
  approved methodology.
- No elevation prompts, no diskpart/VHDX/NTFS-quota work (unchanged
  decision); **no hard filesystem cap exists on this host** — repo-side
  guards only, as always recorded.

## 2. Candidate selection — why these four products

Selection rules applied (frozen; `resolve_item_pins` enforces them and was
run offline against the Task 19 index before any network call):

- **S1**: IW GRD VV+VH, ascending, **R030** (the OBU core look), full AOI
  coverage, sensing inside the cell window, distinct datatakes.
- **S2**: L2A, tile `T32NMM`, full AOI coverage, acceptable cloud/SCL,
  distinct dates, consistent processing revision.

**Added Sentinel-1** (both `S1A_IW_GRDH_1SDV`, ascending R030, IPF-era COG):

| Label | Item | Sensing date | Bin |
|---|---|---|---|
| `S1_20180131` | `S1A_IW_GRDH_1SDV_20180131T174508_20180131T174533_020402_022DCB_2827_COG` | 2018-01-31 | Jan 16–31 |
| `S1_20180224` | `S1A_IW_GRDH_1SDV_20180224T174508_20180224T174533_020752_023902_2264_COG` | 2018-02-24 | Feb 16–28 |

With the existing Task 20 look (2018-02-12, Feb 1–15) the cell reaches
**3 acquisitions in 3 distinct bins** — the temporal spread is the
scientifically meaningful part: three separate passes across the dry season,
all on the same look, so radiometry and geometry stay comparable.

Not selected, and why (recorded so the count is not reached "by any means"):

- 2018-01-07 and 2018-01-19: same look, but adding them would not change the
  support class (the floor is already met by 01-31/02-24) and would cluster
  two extra acquisitions into January while the February–March edge stays
  single-observed; they remain reserves.
- 2018-03-08 and 2018-03-20: adding them would exceed the minimum without a
  support need — deliberate count minimisation, keeping the acquisition
  bounded (P6-style byte discipline).
- 2018-03-15 and 2018-03-27 are **R124** (different look): excluded by the
  core-look rule, not by date.

**Added Sentinel-2** (both L2A `N0500`/`R036`/`T32NMM` — the same processing
revision as the existing primary, so no duplicate-revision arbitration was
needed):

| Label | Item | Sensing date | Cloud | Bin |
|---|---|---|---|---|
| `S2_20180105` | `S2B_MSIL2A_20180105T094359_N0500_R036_T32NMM_20230801T191656` | 2018-01-05 | 1.24 % | Jan 1–15 |
| `S2_20180130` | `S2A_MSIL2A_20180130T094231_N0500_R036_T32NMM_20230824T140859` | 2018-01-30 | 10.54 % | Jan 16–31 |

With the existing primary (2018-01-25, 0.24 % cloud, Jan 16–31) the cell
reaches **3 acquisitions in 2 distinct bins** — 2 ≥ the frozen `MIN_BINS`
floor, with the lowest-cloud January scene in the first half-month and two
scenes in the second. The reserve candidate 2018-02-04 (27.25 % cloud) was
left unacquired: the bin floor is already satisfied and its cloud load is
three times the added products'.

## 3. Acquisition — bounded, sequential, verified

Four `acquire_cell` runs, **one at a time**, each with explicit
`lock_path=data/single_job.lock`, `ledger_path=data/aggregate_ledger.json`
and `guard_dir` rooted at the cell directory; pins from `resolve_item_pins`;
manifests written per product.

| Label | Objects | Bytes read | Staged bytes | % of 4 GB run budget |
|---|---|---|---|---|
| `S1_20180131` | 9 | 32,552,658 | 32,546,060 | 0.81 % |
| `S1_20180224` | 9 | 32,820,360 | 32,813,762 | 0.82 % |
| `S2_20180105` | 11 | 80,612,578 | 80,496,064 | 2.02 % |
| `S2_20180130` | 11 | 76,137,623 | 76,021,856 | 1.90 % |
| **Total** | **40** | **222,123,219** | **221,877,742** | — |

- Every object was HEAD-checked against the pinned size before reading; only
  the bounded asset keys (11 per S2 product, 9 per S1 product) were
  requested; reads are AOI-window range reads (1.5–2.4 % of each object's
  bytes), staged as tile-granular subsets — no whole-product ZIP, no full
  scene retained.
- SHA-256 recorded per retained subset in each manifest; all four manifests
  re-verify inside `process_stack` (60/60 records match, §6).
- Product identity preserved: item id, sensing date, tile, orbit, baseline
  (`N0500`/`R036` for S2; `R030` ascending for S1) recorded per record.
- Per-cell guard and aggregate ledger held for every run; the ledger moved
  184,082,475 → 405,960,217 bytes across the four acquisitions (+221,877,742
  staged, exactly the staged total).

## 4. Processing — σ° then γ° per new look, then the stack

**σ° (2 runs).** `process_sigma0` for each new look, writing
`data/processed/PILOT-OBU-2018-DRY/{S1_20180131,S1_20180224}/S1_sigma0_{linear,db}.tif`
(35,249,647 bytes total) with a radar-only manifest each. The Task 20 σ°
outputs in their own directory were not touched; the stack re-hashes them as
an explicit preservation proof (§6).

**γ° (2 runs).** `process_rtc` for each new look with the same frozen recipe
as Task 21 (sarsen 0.9.6, `RTC_PARAMETERS`, SNAP-style single thermal-noise
subtraction, prepared 2021 GLO-30 `N06E008` DEM on the frozen lattice — the
researcher-approved, pilot-only deviation stands). The DEM directory was
copied into each look's staging area. Outputs (6,667,838 bytes):
`S1_gamma0_{linear,db,quality}.tif` per look, plus the γ°/σ° pairing QC and
the orbit-vs-tiepoint frame check (±3 px range co-registration uncertainty,
inherited unchanged from Task 21).

*Path-length workaround (recorded, not silent):* the nested synthetic SAFE
(`…\S1_20180131\rtc_safe\annotation\calibration\<75-char ESA name>`) is 263
characters on this host — over the Windows 260-char `MAX_PATH` — so the RTC
stage ran from short working copies `data/rtcw/<label>` containing the same
staged bytes and DEM. Inputs are still verified against the original
acquisition-manifest records (record paths win), and the SAFE/DEM paths
recorded in the γ° manifests point at the working copies. A partial
`rtc_safe` from the first, failed attempt remains in the cell staging
directory (a few KB, pipeline-generated, counted in staged bytes).

**Stack (1 run).** `process_stack`:

- groups all five acquisition manifests per item, verifies every staged
  record (60/60), filters to the window (0 exclusions — all five products
  are in-window);
- **reads back** the primary optical date (2018-01-25) from the Task 20
  processing manifest, re-hashing all six recorded outputs — never
  recomputing it — and decodes the two new dates exactly once through the
  approved chain (SCL before resampling, 0.80 joint support, NDWI/MNDWI/NDVI
  on the joint mask) into `S2_{20180105,20180130}/`;
- assembles γ° from the three RTC manifests (Task 21 + the two new ones),
  each chain-checked to its acquisition manifest SHA-256, masked to
  `both_valid ∧ in_aoi ∧ finite`;
- composites per the frozen methodology (§5) and evaluates the G7 contract.

## 5. Compositing — the frozen recipe, applied unchanged

From `unified_optical_sar_methodology_proposal.md` §2/§4/§5 (recorded
verbatim in the stack manifest):

- window **[2018-01-01, 2018-04-01)**; half-month bins days 1–15 / 16–end;
- median of the supported acquisitions **inside** each bin, then the
  **equal-weight median across bins with ≥1 supported acquisition**;
- optical indices are computed per acquisition and summarised exactly like
  the bands;
- radar is combined in **linear γ° and converted to dB once, at the end**
  (§2: combine linear power before conversion);
- missing observations are encoded as **NaN** and counted explicitly in
  `observation_support_20m.tif` — no silent fill value.

Bins actually used: S2 `(2018,1,0)` and `(2018,1,1)`; S1 `(2018,1,1)`,
`(2018,2,0)`, `(2018,2,1)`.

## 6. G7 assessment — actual qualifying observations

Run with the **unmodified** `pilot.scoring` primitives. The frozen
`FrozenScorer` itself was **not** executed: it requires the frozen model and
calibration artefacts, which do not exist yet (recorded in the manifest as
`frozen_scorer_executed: false` with the reason). The observation-support
contract (`ObservationSupport`, `MIN_ACQUISITIONS=3`, `MIN_BINS=2`,
`MAX_BINS=8`) and the unfitted engineering diagnostic are the same code the
scorer uses.

**Cell level — the minimum is met for both sensors:**

| Sensor | Acquisitions | Distinct bins | Sufficient |
|---|---|---|---|
| S2 | 3 | 2 (Jan 1–15, Jan 16–31) | **yes** |
| S1 | 3 | 3 (Jan 16–31, Feb 1–15, Feb 16–28) | **yes** |

**Per pixel** (251,275 pixels in the AOI): radar-sufficient 251,275 (100 %),
optically sufficient 250,584 (99.72 %), both 250,584; radar geometry valid
251,275. The optical shortfall is the staged fill/cloud footprint of the
individual dates, counted, not hidden.

**Checks requested by the task:**

- **Exclusions:** none — all five products are inside the window;
  candidate-level rejections (why other shortlisted products were not
  selected) are in §2 and the Task 19 index, not re-derived here.
- **Spatial coverage:** any optical date 1.000000 of the AOI, any radar date
  1.000000, both sensors 1.000000.
- **Valid masks:** optical composite valid 1.000000 of the AOI, radar
  composite valid 1.000000; per-acquisition valid counts recorded per date.
- **Grid consistency:** 9 rasters re-read against the frozen lattice
  (437×575, transform `[20, 0, 799360, 0, -20, 779980]`, EPSG:6933), all on
  lattice; every `in_aoi` band equals the recomputed AOI mask.
- **Acquisition provenance:** 60/60 staged records re-hashed, 15 processing
  outputs re-hashed, every γ° manifest's source-acquisition SHA-256 found
  among the supplied manifests; 100 % provenance.
- **Reproducibility:** the full composite + support computation is executed
  twice from the identical verified inputs and compared element-wise
  (`qc.determinism.identical: true`); `tests/test_stack.py` additionally
  proves a second run writes byte-identical stack outputs, and the real
  re-run in this task left the aggregate ledger unchanged (Δ0 bytes).
- **Report-only flags:** usable-observation floor — S2 3, S1 3, minimum 3 →
  **not flagged**; scope `cell_observation_stack`, report, never pass/fail.
- **Readiness:** `cell_ready_for_paired_route_comparison: **true**` — both
  sensors satisfy the frozen contract at cell level with all engineering
  checks passing. Route agreement against the frozen G7 tolerances (≥98 %
  class, ≥95 % change, ≥99 % valid mask, ≤0.02 median |Δindex|, parity 0,
  determinism, 100 % provenance) is **not** evaluated here: it needs the
  second route (next task).

**No accuracy or validation claim.** The unfitted engineering water
diagnostic (VV < −17 dB, `ENGINEERING_CONFIGURATION_SHA256`) was produced
only as the route-agreement payload: 18,643 water, 232,632 non-water, 0
unsupported pixels — a comparison input, not a validated product. Scientific
validation awaits reference labels; national/causal claims remain out of
scope.

## 7. Storage usage and enforcement evidence

- **Direct scan:** cell interim 566,003,591 + RTC working copies 336,122,422
  + processed 91,345,029 = **993,471,042 bytes retained** (~4.97 % of the
  20,000,000,000-byte per-cell ceiling).
- **Aggregate ledger:** 469,671,606 of 260,000,000,000 bytes (0.18 %),
  unchanged by the verification re-run (replace semantics: Δ0).
- **Free disk (G4):** measured **133,998,415,872 bytes** on `C:` immediately
  after the second γ° run and **134,218,698,752 bytes** at report time
  (transient scratch accounts for the small rise); for reference Task 20's
  start-of-run snapshot was ≈129 GB and the Task 11 gate snapshot 138.47 GB
  (2026-12-11). Headroom stayed orders of magnitude above the 20 GB per-cell
  requirement throughout — no pre-acquisition snapshot was taken in this task,
  so no consumption delta is claimed.
- Every retained byte was charged before promotion (`_charge` → per-cell
  guard, `ledger.account` → aggregate); the RTC writes additionally count
  the working-copy directory against the per-cell ceiling at charge time.
  *Accounting nuance recorded:* `data/rtcw` sits outside the cell directory
  the guard recomputes from, so a later `recompute` of the cell directory
  alone would not see those copies — they are covered at write time, not by
  recomputation.
- **No hard filesystem cap exists on this host** (unchanged, by decision:
  no elevation prompts, no diskpart). `hard_filesystem_cap_enforced: false`
  in every manifest. Sequential processing, single-job lock held for every
  run and released (no stale lock), no control bypassed.

## 8. Tests

- `tests/test_stack.py` — 18 new tests: half-month bin boundaries and
  rejection of non-dates; bin-median → across-bin-median semantics with NaN
  handling; per-pixel support counts; the frozen sufficiency truth table;
  the full happy path with numeric assertions (composite VV/VH reproduce
  `10·log10` of the input power exactly; support rasters 3/3 inside the AOI;
  class codes 2 inside / 255 outside); byte-identical second run; the
  engineering water cut (all-water fixture → code 1 everywhere in AOI); and
  eight guard tests (tampered staged input, tampered primary output,
  missing γ° manifest, out-of-window exclusion accounting, duplicate γ°
  coverage, broken provenance chain, off-lattice γ° raster, held single-job
  lock, unknown cell).
- Full suite: **259 tests OK** (241 at the Task 21 baseline, +18), run with
  `python -B -m unittest discover -s tests -q`.

## 9. Limitations recorded for researcher review

1. **One cell, one window.** G7 minimum met for `PILOT-OBU-2018-DRY` only;
   no second cell, no LOK/NGU verification, no national statement.
2. **Route agreement outstanding.** The frozen tolerances are evaluated only
   when the openEO route exists; the paired comparison is specified
   ([spec](paired_route_comparison_specification.md)) but not executed — 0 of
   500 credits used.
3. **Frozen scorer not executed** (no model/calibration artefacts yet);
   support contract and engineering diagnostic evaluated with the same
   unmodified primitives.
4. **DEM deviation unchanged:** the 2021 public-bucket GLO-30 `N06E008` tile
   stands in for the approved `2024_1` release for this cell (researcher
   approval recorded; must not auto-extend to other AOIs or national
   production).
5. **Thermal noise** subtracted exactly once per the Task 21 evidence;
   γ°/σ° co-registration uncertainty ±3 px in range (documented, not
   corrected).
6. **Windows `MAX_PATH`:** RTC ran from `data/rtcw` working copies (§4); a
   partial failed-attempt `rtc_safe` remains in cell staging (KB-scale,
   pipeline-generated).
7. **No hard filesystem cap** on this host; enforcement is repo-side only
   (per-cell guard, aggregate ledger, single-job lock, disk-free checks).
8. **Engineering class is unfitted** (VV < −17 dB) and exists solely for the
   paired comparison; it is not a water-mapping product.

## 10. Next concrete pilot step

Execute the paired openEO comparison exactly as specified in
[paired_route_comparison_specification.md](paired_route_comparison_specification.md):
build the openEO process graph over the same pinned inputs, run the local
route's payloads and the openEO payloads through `pilot.agreement`
(`WindowContract`/`AssetRevision`/`ClassOutput`/`PairedOutputs`,
`compare_classes`, `compare_changes`) against the frozen tolerances, record
determinism and 100 % provenance, and stay inside the 500-credit aggregate
ceiling with the stop conditions in force — then classification, then the
next of the 13 cells.
