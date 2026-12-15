# Task 20 — First pilot cell: live bounded CDSE acquisition and unified optical–SAR processing (PILOT-OBU-2018-DRY)

Status: **cell complete for engineering purposes**; scientific validation not performed.

Baseline commit: `70e4fbbcd804b2c92d498d2794460dfb173a9a37`
(`Task 19 — public CDSE STAC candidate discovery`).

Generated artefacts:

- `pilot/acquisition/bounded.py` — bounded range reader (chunked reads with prefix
  resume), JP2 tile-block subsetting with SOD re-emission and `asoc` GML patching.
- `pilot/acquisition/pilot_cell.py` — pin resolution, credential loading, live signed
  HEAD validation, Sentinel-2 GML/tile windows, Sentinel-1 geolocation-tiepoint window
  inversion, bounded acquisition and the acquisition manifest writer.
- `pilot/processing/` — `grid`, `optical`, `radar`, `pipeline`: the approved clip-safe
  route from staged subsets to feature rasters plus the processing manifest.
- `docs/datasets/task20_PILOT-OBU-2018-DRY_acquisition.json` — 20-record acquisition
  provenance (identity, ranges, byte counts, ETags, SHA-256, windows, blocks).
- `docs/datasets/task20_PILOT-OBU-2018-DRY_processing.json` — processing provenance
  (recipe, decoded inputs, output hashes, QC, storage, limitations).
- `tests/test_acquisition_bounded.py` (19), `tests/test_pilot_cell.py` (15),
  `tests/test_processing.py` (33).

Staging and outputs (both ignored by `.gitignore`, never committed):

- staging `data/interim/PILOT-OBU-2018-DRY` — 107,556,047 bytes;
- outputs `data/processed/PILOT-OBU-2018-DRY` — 24,302,284 bytes.

## 1. Scope and constraints

In scope:

- The frozen workload cell `PILOT-OBU-2018-DRY` (OBU AOI
  `8.284757, 6.034714, 8.375235, 6.125283`, 1 Jan – 31 Mar 2018, tile `T32NMM`).
- Live authenticated CDSE S3 acquisition of the exact assets pinned from the Task 19
  index, using the local credential file (never committed, never printed).
- AOI-bounded subsetting **before** retention; no full-scene or whole-product ZIP
  retention.
- The approved unified optical–SAR recipe on the frozen 20 m EPSG:6933 lattice.
- Engineering QC against the G7 tolerances that are meaningful for a single cell.

Out of scope and not performed:

- No water classification, no change detection, no G7 route comparison (one route only).
- No openEO job, no credit consumption (0 of 500 credits used).
- No second cell, no national production, no causal or accuracy claim.
- No change to AOIs, windows, workload, grid, tolerances or the approved methodology.

## 2. Live CDSE access

**Live CDSE S3 access: yes.**

- Endpoint `https://eodata.dataspace.copernicus.eu`, path-style `/eodata/<key>`.
- Credentials read from the local `.env`; a signed `HEAD` returned **200 before any
  acquisition**, so the server — not the local expiry variable — is the authority on
  key validity. The manifest records `server_validated: true` and
  `values_recorded: false`; no credential value appears in any artefact.
- SigV4 signs lower-case header names; the transports look up headers
  case-insensitively and strip quotes from `ETag`.
- No 401/403 occurred during the run. Had one occurred, acquisition would have stopped.

## 3. Products and assets accessed

Two products, 20 objects, all resolved from
`docs/datasets/task19_stac_candidate_index.json` (catalogue metadata only until this
task proved object existence).

| Sensor | Product | Date | Notes |
|---|---|---|---|
| Sentinel-2 L2A | `S2B_MSIL2A_20180125T094249_N0500_R036_T32NMM_20230806T022639.SAFE` | 2018-01-25 | baseline `N0500` / PB `05.00`, tile `T32NMM`, relative orbit 36, scene cloud cover 0.24 % (planning indicator only) |
| Sentinel-1 IW GRD | `S1A_IW_GRDH_1SDV_20180212T174508_20180212T174533_020577_02336C_FC68_COG` | 2018-02-12 | **ascending, relative orbit 30, IW, VV+VH** — the approved core look |

Asset kinds: 6 S2 bands (`B02/B03/B04/B08` 10 m, `B11/B12` 20 m), `SCL_20m`,
`CLD_20m`, S2 product/granule metadata, S2 `manifest.safe`; S1 `vv`/`vh` measurement
COGs, calibration/noise/product annotations for both polarisations, S1 `manifest.safe`.

Both dates fall inside the approved DRY window (1 Jan – 31 Mar 2018).

## 4. Bounded acquisition

| Quantity | Value | Limit | Share |
|---|---|---|---|
| Bytes read | 107,678,171 | 4,000,000,000 transfer budget | 2.69 % |
| Staged bytes | 107,556,047 | 20,000,000,000 per cell | 0.54 % |
| Smallest read fraction (any object) | 0.0152 (`CLD_20m`) | 1.0 | — |
| Largest imagery read fraction | 0.2360 (`B12_20m`) | 1.0 | — |
| S2 staged / read | 75,080,055 / 75,195,581 | — | — |
| S1 staged / read | 32,475,992 / 32,482,590 | — | — |
| Per-object cap | — | 256,000,000 | never reached |
| Metadata cap | — | 8,000,000 | never reached |
| openEO credits | 0 | 500 | 0 % |

Bounded reads are real: `vv` retains 14,146,390 of a 643,727,475-byte object after
reading 14,149,689 bytes (2.20 %), `vh` 2.21 % of 567,531,931 bytes, and each S2 band
13–24 % (e.g. `B02_10m` 14,231,126 of 101,661,939 bytes), achieved by reading only the
JPEG 2000 tiles (and Sentinel-1 1024 px tiles) that intersect the AOI-derived block.

**Transport defect found and fixed.** The provider truncates long single streams at
unobserved offsets (observed 1,556,013 and 1,568,301 bytes of a 1,580,189-byte
annotation). `S3ObjectClient.read` now reads in bounded 256 KiB chunks, resumes from
the prefix of a truncated response, re-accounts bytes as they arrive and only fails
after the configured retry budget. Three regression tests cover resume, chunking and a
stream that never completes.

**Geolocation.** Sentinel-2 windows come from the granule GML `asoc` box
(`EPSG:32632`, origin `399965 700015`, 10/20 m offset vectors); the JP2 `asoc` box and
`startPoint` are rewritten to the retained block so the subset is self-describing.
Sentinel-1 windows come from the 21 × 10 geolocation tiepoint array: a global affine
gave an 11 px systematic curvature that would have clipped the AOI's east edge, so
`s1_window_from_tiepoints` now inverts the bilinear lattice per grid cell
(live residual **4.05 × 10⁻¹¹ px** for VV, 0 for VH).

**Integrity.** For every object: pinned size vs live `Content-Length`, live ETag
(recorded as an opaque provider identity — both products carry multipart ETags such as
`045aceac187426c4d2486ebb1d080173-20`, so `etag_is_multipart: true`), `Last-Modified`,
exact byte count of the ranges read, and a locally computed SHA-256 of the retained
subset. The acquisition manifest is written **only after all 20 pins succeed**.

## 5. AOI clipping before retention

- Sentinel-2: only the tiles intersecting the AOI-derived window are retained
  (block `col0=1,row0=1,cols=4,rows=4` for 10 m; `col0=0,row0=0,cols=4,rows=4` for 20 m).
- Sentinel-1: the tile-granular block (`col0=19`, `4 × 3` tiles of 1024 px) is
  re-clipped to the acquisition window during processing, so the retained radar output
  is **1168 × 1183 px**, not the 4096 × 3072 px staged block; the carried tiepoints are
  re-expressed in the cropped frame and still return the product origin exactly
  (`tiepoint_origin_consistent: true` for both polarisations).
- No full scene, no whole-product ZIP, no `.SAFE` archive is retained anywhere.

## 6. Unified optical–SAR processing

`pilot/processing/pipeline.py::process_cell` re-hashes every staged subset against the
acquisition manifest **before any output exists**, then applies the approved recipe.

**Target lattice.** AOI bounds densified (65 samples per edge) and transformed to
EPSG:6933, snapped outward to integer 20 m edges:

```
width 437, height 575, transform (20, 0, 799360, 0, -20, 779980)
extent (799360, 768480, 808100, 779980)
```

Validated against the frozen `pilot.agreement.GridSpec` (EPSG:6933, integer metres,
`xmin % 20 == 0`, `ymax % 20 == 0`, extent/transform consistency, null nodata).

**Sentinel-2.**

- DN → surface reflectance `(DN + BOA_ADD_OFFSET) / BOA_QUANTIFICATION_VALUE` applied
  **exactly once**, with `BOA_QUANTIFICATION_VALUE = 10000` and all thirteen
  `BOA_ADD_OFFSET = -1000` decoded from the pinned `S2_MTD_MSIL2A.xml`. The MTD keys
  offsets by numeric `band_id` and resolves them through the product's own
  `Spectral_Information` list (`1 → B02`, `7 → B08`, `11 → B11`, `12 → B12`); a
  baseline/offset contradiction is refused rather than guessed. PB `05.00`.
- SCL masking **before** resampling: classes 0, 1, 3, 7–11 rejected, class 2 kept and
  flagged, DN 0 treated as fill. SCL is warped to the target lattice with **nearest
  neighbour** (categorical), never interpolated.
- Per-band validity is aggregated onto the lattice with GDAL's sum kernel over
  (value × valid, valid, ones), giving a weighted mean plus a separately carried valid
  footprint fraction. A pixel joins the joint mask only when it is inside the AOI,
  its target SCL class is accepted, and **all six** bands contribute ≥ 0.80 valid
  footprint.
- `NDWI = (B03 − B08)/(B03 + B08)`, `MNDWI = (B03 − B11)/(B03 + B11)`,
  `NDVI = (B08 − B04)/(B08 + B04)` computed on the joint mask with an explicit
  `|denominator| > 1e-6` guard; unsupported pixels are NaN, never a substituted value.

**Sentinel-1.** `σ0 = (DN / σ0-LUT)²` (SNAP amplitude branch, absolute calibration
constant 1.0) with bilinear interpolation of the 27-entry calibration vector lattice in
**original product pixel/line coordinates** (subset block origin × tile size + AOI
offset), then `dB = 10·log10(σ0)`. Output stays in radar ground-range geometry with the
geolocation tiepoints preserved; no warp, no resampling.

**Outputs** (`data/processed/PILOT-OBU-2018-DRY/`, all hashed in the processing manifest):

| File | Bytes | SHA-256 (first 12) |
|---|---|---|
| `S2_reflectance_20m.tif` (B02 B03 B04 B08 B11 B12) | 4,430,870 | `6d3d1eebc14e` |
| `S2_indices_20m.tif` (NDWI MNDWI NDVI) | 2,246,837 | `ccdb35498e8d` |
| `S2_valid_fraction_20m.tif` (six bands) | 19,876 | `36095bc74b83` |
| `S2_quality_20m.tif` (SCL, dark_flag, joint_valid, in_aoi) | 8,197 | `989dafcf97b8` |
| `S1_sigma0_linear.tif` (VV VH, +210 GCPs) | 9,134,426 | `1be1a3b2c59a` |
| `S1_sigma0_db.tif` (VV VH, +210 GCPs) | 8,462,078 | `1f6bf390b9d9` |

Processing wall time 36.4 s; acquisition wall time 1,532.8 s.

## 7. QC and validation

Engineering checks (all pass):

- **Input integrity** — 20/20 staged files re-hashed; every size and SHA-256 matches
  the acquisition manifest (`all_sha256_match: true`).
- **Provenance completeness** — **100 %**: 6/6 outputs carry size, SHA-256 and band
  names; 20/20 inputs carry path, size, SHA-256, product ID, date and URI.
- **Grid contract** — `GridSpec` validation passes for the produced lattice.
- **Scaling applied once** — `applied_count: 1`, offsets decoded from the product.
- **Masking** — SCL histogram inside the AOI `{5: 238782, 6: 12479, 7: 13, 8: 1}`;
  the unclassified (13 px) and medium-cloud (1 px) pixels are excluded from the joint
  mask; 12,479 water-class pixels are retained.
- **Support** — 251,275 pixels inside the AOI; 251,252 jointly valid
  (**0.999908 ≥ 0.99**); 9 pixels below the 0.80 support floor, all caused by the
  deliberate DN-0 fill or AOI-edge partial coverage; median worst-band fraction 1.0.
- **Radiometry sanity** — reflectance medians B02 0.098, B03 0.114, B04 0.122,
  B08 0.228, B11 0.239, B12 0.172 (dry-season vegetation signature);
  NDVI median 0.285; SCL-6 pixels show MNDWI median **+0.033** (positive, as water
  should) while NDWI median is −0.055 — a real observation to hand to the researcher,
  consistent with turbid/shallow dry-season water where NIR is not strongly absorbed.
- **Radar sanity** — VV median −11.69 dB, VH median −17.59 dB, VV−VH ≈ 5.9 dB,
  within the normal range for vegetated terrain; both polarisations clip to the same
  1168 × 1183 window and both tiepoint frames return the product origin.

Report-only flags (do **not** pass or fail):

- **Usable-observation floor** — 1 S2 acquisition and 1 S1 look against a minimum of 3:
  **flagged**. G7 treats this as a report-only condition; the cell is not promoted to
  classification on this evidence.

Scientific validation: **not performed.** One cell, one scene, one look, no reference
labels, no second route to compare. No accuracy, national, trend or causal claim is
made. G7 route tolerances (mask ≥ 99 %, NDWI median |Δ| ≤ 0.02, class ≥ 98 %,
change ≥ 95 %) require the paired openEO route and remain untested.

## 8. Storage usage and enforcement evidence

| Quantity | Value | Limit | Share |
|---|---|---|---|
| Staged | 107,556,047 | — | — |
| Processed | 24,302,284 | — | — |
| Cell total | 131,858,331 | 20,000,000,000 | **0.66 %** |
| Aggregate ledger | 131,858,331 | 260,000,000,000 | **0.05 %** |
| Free disk at start | ≈ 129 GB on `C:` | — | — |

Enforcement evidence:

- Every output byte is charged to `CellStorageGuard` and `AggregateLedger`
  **before** the temporary file is promoted to its final name; a failure deletes the
  `.part` file and writes no manifest.
- `SingleJobLock` held for the whole run (`data/single_job.lock`, removed on exit).
- A regression test patches the per-cell ceiling to 1,024 bytes and asserts
  `StorageLimitExceeded` with no manifest and no leftover output.
- **No hard filesystem cap exists on this host.** The fixed 20 GB volume option was
  abandoned by explicit user decision (it required repeated UAC elevation prompts);
  no diskpart, no VHDX, no NTFS quota was created. Enforcement is repo-side only —
  per-cell guard, aggregate ledger, pre-write disk-free check. This is recorded as a
  **documented limitation** in both manifests (`hard_filesystem_cap_enforced: false`)
  and in the limitations list, not a silent bypass.

## 9. Tests

| Suite | Tests | Result |
|---|---|---|
| `tests.test_acquisition_bounded` | 19 | OK |
| `tests.test_pilot_cell` | 15 | OK |
| `tests.test_processing` | 33 | OK |
| **Full suite** (`unittest discover -s tests`) | **203** | **OK** |

New coverage: bilinear tiepoint inversion regression, chunked/truncated transport
contract, JP2 SOD and `asoc` patching, band-id offset mapping and its refusals,
masking before resampling, joint 0.80 support, denominator guards, calibration-lattice
sampling in product coordinates, AOI clip of the radar subset, end-to-end processing on
synthetic staging, tamper refusal, cell/AOI refusal, ceiling refusal and stale-lock
refusal.

No lint configuration exists in this repository; no formatter was run.

## 10. Limitations recorded for researcher review

1. **RTC/gamma0 not executed.** No RTC engine (`gpt` absent, no SAR package) and no
   DEM in this workspace, so the approved gamma0 radiometric terrain correction with
   the pinned GLO-30 `2024_1` DEM was **not** run. Sentinel-1 features are calibrated
   linear σ0 in dB in radar ground-range geometry. Not a substitution: the approved
   DEM-based RTC remains outstanding.
2. **Thermal noise not subtracted.** The noise annotations are staged but not applied;
   whether the archived COG already carries noise removal cannot be established, and a
   second correction is forbidden. Double-correction risk is unresolved.
3. **Below the usable-observation floor** (1 S2 + 1 S1 < 3): report-only flag.
4. **No scientific validation** from a single cell; no national or causal claim.
5. **No hard filesystem cap** on this host (see §8).

## 11. Next concrete pilot step

Extend the pipeline to the second route and the observation floor before any
classification:

1. Provision or qualify the missing pieces for the approved recipe — a local RTC engine
   and the pinned GLO-30 `2024_1` DEM — then re-run this cell's Sentinel-1 stage to
   produce gamma0 and re-record the processing manifest; decide the thermal-noise
   question from the product documentation.
2. Acquire the remaining dry-season observations for OBU 2018 (the Task 19 index
   already lists them) so the cell reaches the G7 floor of 3 usable observations.
3. Implement the paired openEO route for the same cell and run the G7 tolerance
   comparison (mask, NDWI, class, change, determinism).
4. Only then run the frozen scoring/classification for this cell, and only then
   consider the next of the 13 workload entries (`PILOT-OBU-2018-WET`), one cell at a
   time and only while the previous cell remains satisfactory.

No second cell was started. No national production was performed.
