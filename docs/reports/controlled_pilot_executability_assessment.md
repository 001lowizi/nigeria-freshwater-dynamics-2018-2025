# Controlled Pilot Executability Assessment — Task 12

**Date:** 2026-12-12. **Recommendation: NOT READY.** The approved geography and catalogue
footprints support the route comparison. The remaining blockers are listed in §2. No project
access test, asset download, processing, validation sampling or credit-consuming operation was
performed.

## 1. What is confirmed

- The [approved manifest](../datasets/pilot_workload_manifest_proposal.md) has twelve primary
  cells per route (OBU, LOK and NGU × 2018/2025 × dry/wet) and one exact LOK 2025 dry replay
  of entry 7. Preserve the exact AOIs, UTC date windows and national-containment-only
  boundary approval; national acquisition and processing remain prohibited. The replay uses
  the original pinned IDs, parameters and scorer, and counts against the caps.
- [Sentinel-1 catalogue evidence](final_technical_methodology_review.md#1-sentinel-1-feasibility)
  includes a full-AOI dual-VV/VH ascending series at each site in both pilot seasons. The radar
  archive does not offer complete two-direction coverage, which the approved inventory does
  not require. The proposed fixed look can be tested without moving an AOI or changing a window.
- A 2026-12-12 anonymous CDSE STAC `sentinel-2-l2a` AOI-intersection check returned both
  LOK tiles in all four cells. There were **18, 25, 20 and 36** distinct date–relative-orbit
  keys (2018 dry/wet, 2025 dry/wet respectively), each with both tiles listed and with a
  union of window footprints covering the AOI. These are current AOI metadata counts, not the
  earlier centre-probe counts or counts of usable pixels. Both routes must still verify the
  executed inventory, west strip and valid-pixel coverage. Never substitute a one-tile mosaic.
- The [Task 11 disk snapshot](pre_pilot_infrastructure_readiness_update.md#1-g4--current-storage-snapshot)
  supports single-cell planning on `C:\`; it is historical. G1 is approved; G2's one-test scope
  is closed and G3 records provisioning. Neither confers current clipping/compute entitlement.

## 2. Blocking issues

1. **Clipped route and runtime controls are unverified.** Pin compatible CDSE local and openEO
   paths for windowed assets, the exact grid, calibrated radar and quality masks. CDSE documents
   SAFE COG for S1 and S3; GDAL supports range reads. Neither means S2 JP2 assets can be read
   boundedly on this setup, or that the openEO implementation can pin the same products, DEM,
   terrain correction and mask/warp recipe. Whole SAFE, whole-scene and full-tile band staging
   are excluded. Require a documented bounded plan before requesting execution; after separate
   authorisation, measure actual reading, alignment, peak bytes and footprint integrity in the
   first applicable cell before continuing. If the plan cannot satisfy these constraints, stop.
2. **Aggregate spend and execution-time capacity are unsigned.** Public prices and the API's
   `budget` field are not evidence of an enforceable CDSE spending guard for this account;
   neither balance/compute entitlement nor job bounds are recorded. Confirm a backend-enforced
   allowance or verified per-job ceilings, including cancellation, overhead, repeat, and any
   explicitly approved retries. Forecast all 13 entries. Sign G4 with current staging/scratch
   capacity and a 20 GB peak bound per cell. Do not submit jobs with unbounded spend.
3. **Class and change scoring are not frozen.** A–C specify composites and change, while G7
   also requires a classified water/non-water comparison. The records contain no fitted,
   approved scorer or pinned change representation. Adopt the V3 recipe and register a single
   runnable, unchanged model artifact, calibration/masks, runtime and class/change encoding.
   A practical candidate is to score both output cubes with one pinned local scorer, recording
   that this tests route features plus a common scorer rather than full cloud inference. Do not
   replace the class test with a water-index plot or silently omit it. If no scorer is available,
   only an explicitly authorised narrower comparison could proceed; the approved full pilot
   cannot close G7 on inventory and composites alone.

## 3. QC split: preflight versus measurement

| Approved check | Freeze/check before execution | Measure only during the authorised pilot |
|---|---|---|
| Inventory parity = **0** key differences | Pin per-sensor product versions, dates and `(UTC date, relative orbit)` rule; inspect public footprints and both LOK tiles | Exact executed key-set comparison for each sensor/cell before downstream work; source IDs, collisions and LOK west-strip reconciliation |
| Valid-mask agreement **≥99%** | Pin designated output mask, shared grid, AOI denominator, validity rules and missing-value encoding | Pixel-level valid/invalid agreement over the whole AOI, with per-sensor counts and seam/edge diagnostics |
| NDWI median absolute difference **≤0.02**; **≥95%** within ±0.05 | Pin NDWI formula, calibrated units, warp, valid denominator and compositing order | Both statistics on the shared valid NDWI mask, with count and area; empty intersection is **not estimable** |
| Water/non-water agreement **≥98%** | Pin identical model, calibrator and decision rule. Proposed binary QC crosswalk: open water or detectable vegetated inundation = water; observed no detected inundation = non-water; indeterminate is masked | Score fused and naturally radar-only support where present; apply the paired null-optical diagnostic on shared support. Compare binary results on the shared scorable mask, report class/confidence flips and exclusions. This is engineering agreement. |
| Change agreement **≥95%** | Pin same-season 2018 vs 2025 intersection; proposed categorical change for G7: gain, loss, stable water and stable non-water, alongside the design's feature/index differences | Compare change codes on both routes' intersected valid support in both years and report regime changes and exclusions. Missing pixels are not stable. |
| Determinism; **100% provenance** | Pin replay (#13 repeats #7), IDs, bands, DEM, model/config checksums, scaling, masks, grids and versions | Compare each route to its own replay (byte-identical or within the existing G7 tolerances with explanation). Verify complete provenance on every output, including contributing tile and pass. |
| Usable-observation floor (report-only) | Record expected optical scarcity at OBU and expected absent/non-core descending observations; pin the separate V3 prediction support rules | Report actual counts, no-map area and mask reasons. `<3` by itself is not a G7 failure. Missing expected footprints or unexpected sensor gaps invoke §4. |

Complete mask/coverage reporting even when a metric is not estimable on the planned optical
stress case. Do not treat no-overlap as a pass, reduce the AOI, or tune tolerances after seeing
results. The engineering pilot can test availability, reproducibility and stability; actual
fused/radar-only **accuracy** and learning shortcuts require admissible labels and blocked
evaluation ([V3](final_technical_methodology_review.md#4-how-the-bounded-pilot-tests-the-recipe),
[V4](independent_validation_final_specification.md)). V4 sampling and V1/V2/V5, ancillary source
selection and national production decisions are outside the engineering pilot gate unless a
dependency is explicitly selected for the bounded run.

## 4. Stop conditions and controls

After any authorised start, stop affected work, prevent further submissions and report the
AOI/window, reason, measured/committed budget and next decision. Apply the following before
staging or launching each stage as well as during execution:

- **Credit:** stop at 500 credits or when forecast to exceed it. Maintain one ledger for billed,
  outstanding committed charges and conservative bounds for the remaining work. Submit at most
  one job at a time and only when its enforced maximum fits the available balance and remaining
  pilot allowance, with the entire remaining forecast within 500. Include the repeat, transfer
  or other billable overhead and cancellation tail. No automatic retry or top-up. If reliable
  bounds or balance cannot be established, do not launch; billing updates alone cannot enforce
  the hard limit.
- **Storage:** stop at 20 GB staged for a cell or when forecast to exceed it. Use sequential
  cells and a write/cache bound that accounts for clip, processing halo, work files and retry
  overhead; check retained outputs against actual free capacity. Record compressed/uncompressed
  bytes and peak scratch. Do not evict the problem into full-scene or full-tile staging.
- **Scope/coverage:** stop on any unapproved geography, date, tile substitution or extra cell;
  stop on omitted AOI extent, missing required LOK tile contribution in a listed window, or
  truncation of the declared common grid. The catalogue inventory gives the required support;
  expected masks stay in the output extent as missing. No manual shrinking of an AOI.
- **Unexpected sensor support:** stop on unexplained nulls/gaps in the pinned inventory or
  masks, loss of required VV/VH or the core radar look, or unexpected full-window loss of a
  sensor. Document the cause before proceeding. Expected optical scarcity at OBU and optional
  descending gaps are planned observations, subject to the same recorded mask/coverage checks.
- **QC/access/secrets:** halt downstream work on any G7 failure, access/entitlement failure,
  or credential appearing outside approved secret storage. Record explanation without exposing
  secrets. No bypass, tolerance change or unapproved retry.

## 5. Prioritised actions before execution

| Order | Type | Action |
|---|---|---|
| A | Documentation — completed now | Record fixed-track candidates, 20 m recipe, QC tests, independent V4 protocol, cap controls and blockers; preserve the approved manifest and QC tolerances. |
| B | Local security/infrastructure — separate permission | Obtain permission for any private credential relocation or runtime/environment change if needed. Existing ignored `.env` handling stands; no move performed. Prepare the two clip-safe paths, frozen scorer and verifiable budget control within the current scope. |
| C | Immediately before execution | Re-measure staging/scratch capacity and sign G4. Under separately authorised access scope, confirm entitlement and balance. Verify clip path, approved IDs/grid/parameters, scorer hashes, LOK/replay and charge/byte reservations; stop if the readiness evidence remains incomplete. |
| D | Researcher approval | Accept the bounded V3 freeze and its scorer/QC encoding; separately authorise any new preflight access. Grant **explicit pilot execution authorisation** only after applicable checks close. Approve V4's frame, precision budget and reference protocol separately before scientific validation. |

**Sources (accessed 2026-12-12):** [CDSE STAC](https://stac.dataspace.copernicus.eu/v1/search),
[S1 COG/SAFE delivery](https://dataspace.copernicus.eu/explore-data/data-collections/sentinel-data/sentinel-1),
[CDSE S3](https://documentation.dataspace.copernicus.eu/APIs/S3.html),
[GDAL range-capable virtual file systems](https://gdal.org/en/stable/user/virtual_file_systems.html),
[CDSE openEO credits](https://documentation.dataspace.copernicus.eu/APIs/openEO/credit_usage.html),
[openEO API 1.2](https://api.openeo.org/1.2.0/), and [binding QC](controlled_pilot_design.md#5-pre-agreed-qc-tolerances).
