# Task 21 — γ° radiometric terrain correction for the first pilot cell (PILOT-OBU-2018-DRY)

Status: **RTC complete for engineering purposes**; scientific validation not performed.

Baseline commit: `600d855b341724d9cb25b846ddfdd4eda73c84c4`
(`Task 20 — acquire and process the first pilot cell with live CDSE S3`).

Generated artefacts:

- `pilot/acquisition/dem.py` — bounded GLO-30 tile fetch (per-object caps,
  SHA-256, acquisition record).
- `pilot/processing/safe_subset.py` — synthetic subset SAFE builder (full
  annotation width, rows cropped to the staged canvas, annotation patched only
  inside `rtc_safe`).
- `pilot/processing/thermal_noise.py` — evidence-based thermal-noise decision
  and the SNAP `Sentinel1RemoveThermalNoiseOp` subtraction semantics.
- `pilot/processing/dem_prep.py` — GLO-30 tile preparation onto the frozen
  lattice with the EGM2008→ellipsoidal vertical conversion and the recorded
  DEM-version deviation.
- `pilot/processing/rtc.py` — `process_rtc`: sarsen terrain correction with
  frozen parameters, output-geometry checks, Task 20 σ° preservation proof and
  the paired γ°/σ° QC including the orbit-vs-tiepoint frame check.
- `docs/datasets/task21_PILOT-OBU-2018-DRY_processing.json` — processing
  provenance (recipe, DEM, engine versions, output hashes, QC, storage,
  limitations).
- `tests/test_rtc.py` (38).

Staging and outputs (both ignored by `.gitignore`, never committed):

- staging `data/interim/PILOT-OBU-2018-DRY` — 243,119,181 bytes
  (Task 20's 107,556,047 + DEM 48,892,788 + synthetic SAFE + gamma scratch);
- outputs `data/processed/PILOT-OBU-2018-DRY` — 27,633,640 bytes
  (Task 20's 24,302,284 + the three γ° rasters below).

## 1. Scope and constraints

In scope:

- **One RTC stack only**, on the existing `PILOT-OBU-2018-DRY` cell, starting
  from the pushed Task 20 state with every Task 20 output preserved.
- The approved target DEM version `2024_1`, subject to availability (deviation
  documented if unavailable).
- An evidence-based thermal-noise decision from authoritative documentation
  plus the product annotation; only the justified correction implemented.
- Resource controls: 20 GB per-cell guard, aggregate ledger, sequential
  processing, bounded temp storage, cleanup of disposable intermediates.
- Reproducible configuration, explicit orbit handling, DEM provenance,
  documented output geometry, no undocumented resampling, reproducible output
  hashes.

Out of scope and not performed:

- No national processing, no second cell, no next workload entry
  (`PILOT-OBU-2018-WET` untouched).
- No openEO job, no credit consumption (0 of 500 credits used).
- No water classification, no change detection, no G7 route comparison.
- No change to AOIs, windows, workload, grid, tolerances or the approved
  methodology.
- No elevation prompts, no diskpart/VHDX/NTFS-quota work (unchanged decision).

## 2. Engine and configuration

**Engine: `sarsen` 0.9.6** (Python API), the only locally available engine
with documented calibration, orbit handling, DEM handling and terrain
correction. Rejected alternatives, recorded in the manifest: ESA SNAP (no
`java`/`gpt`/`snappy` on this host), pyroSAR (delegates to SNAP/GAMMA), GDAL
CLI (absent).

The recipe is frozen in `rtc.py::RTC_PARAMETERS` and recorded verbatim in the
manifest:

```
correct_radiometry : gamma_bilinear
interp_method      : nearest
grouping_area_factor: (3, 3)          # 30 m γ0 spacing from 10 m input
chunks             : 1024
radiometry_chunks  : 2048
radiometry_bound   : 128
seed_step          : None             # deterministic, no stochastic seeding
```

Full dependency versions are pinned in the manifest (`engine.versions`):
sarsen 0.9.6, xarray-sentinel 0.9.7, GDAL 3.12.2, PROJ 9.8.1, rasterio 1.5.2,
pyproj 3.8.0, numpy 2.5.5, dask 2026.11.0, flox 0.11.2, scipy 1.18.1,
xarray 2026.12.0, rioxarray 0.23.0.

**Orbit handling.** Orbit state vectors are taken from the delivered product
annotation (`IW/orbit` group) via xarray-sentinel; no external orbit file is
required for GRD RTC. Zero-Doppler azimuth timing is simulated from those
state vectors; range timing goes through the annotation `coordinateConversion`
SRGR polynomial.

**Reproducibility.** Every completed `process_rtc` run produced
**byte-identical outputs** (same three SHA-256 values each time; four
completed runs, 48–234 s depending on host load) and left the aggregate
ledger unchanged after the idempotency fix in §8.

## 3. DEM acquisition and preparation

**Source.** The single intersecting tile from the public Copernicus DEM
bucket — no CDSE authentication needed for this route:

| Field | Value |
|---|---|
| Product / tile | Copernicus DEM GLO-30, `N06E008` |
| URL | `https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N06_00_E008_00_DEM/Copernicus_DSM_COG_10_N06_00_E008_00_DEM.tif` |
| Metadata URL | `.../Copernicus_DSM_10_N06_00_E008_00.xml` |
| Size / SHA-256 | 48,848,098 B / `9bd4d4ca9ae712c3a5d46eea4e908fc44883b129438ef1221e230375f1134741` |
| Metadata SHA-256 | `731da25e53a2f9d72757077fa9eba5d0c7f8d0eb12a6ec2605f854f44a5267bb` |
| Tile identity | ETag `3a1d09528de8ae1c7bdbd756645baa71`, Last-Modified 2022-05-09 |
| Shape / bounds | 3600 × 3600; 7.99986–8.99986 °E, 6.00014–7.00014 °N |
| NoData | none declared (`tile_nodata: null`) |
| Licence | Copernicus DEM licence, free with attribution; cite `https://doi.org/10.5270/ESA-c5d3d65` |
| Registration | GDAL corner convention; `AREA_OR_POINT=Point` recorded, no half-pixel shift applied (identical to how SNAP/sarsen read the file) |

**Version deviation (documented, not silent).** The approved `2024_1` release
is not obtainable for this AOI without CDSE authentication: the public bucket
serves the 2021 release (DGED source), the CDSE `2024_1` release covers
Spain-tile infilling only (tileVersion updates not applicable to Nigeria) and
`2023_1` is the restricted-countries release. The `2021`-release tile was
therefore used, byte-verified against the acquisition record; geometry and
vertical datum (EGM2008) are identical across these releases for this tile.
Recorded as `recipe.dem.dem_version` (`approved_version: 2024_1`,
`delivered_release`, `deviation`) with `APPROVED_DEM_VERSION` and the
deviation note in `dem_prep.py`; **researcher sign-off requested** (§10).

**Vertical conversion.** Orthometric (EGM2008) → ellipsoidal using PROJ's
`us_nga_egm08_25.tif` grid with the PROJ network enabled around both the grid
lookup and the transform (`EPSG:4326+3855` → `EPSG:4326+4979`): shift
**+21.14 to +22.10 m** (mean +21.47) over the tile.

**Prepared DEM** (`{tile}_20m_6933_ellipsoidal.tif`, 644,787 B, SHA-256
`f9d800e6f6392018a544960e8b44074123f86d12daed25cd4f7f01ab4b65d389`):
reprojected in a single bilinear step onto the exact frozen lattice
(437 × 575, EPSG:6933, extent `[799360, 768480, 808100, 779980]`), so the DEM
and the γ° outputs share one grid. AOI elevations 34.3–136.4 m
(mean 53.3), no NaN. No undocumented resampling: the single bilinear step is
recorded as `resampling_documented.dem_to_lattice`.

## 4. Thermal noise — evidence-based decision

**Decision: subtract, exactly once.** Evidence chain (recorded as
`THERMAL_NOISE_DECISION` in `thermal_noise.py` and in the manifest):

- The staged annotation carries **`thermalNoiseCorrectionPerformed=false`** →
  the product as delivered has **not** been denoised, so a correction is
  required; SNAP's operator refuses products whose flag is `true`, so
  double-correction risk on this path is **none**.
- IPF version **002.84** (TIFFTAG_SOFTWARE of the staged measurement) →
  ESA's operator semantics for non-calibrated IPF < 2.9: linear interpolation
  of the range `noiseVector` lattice in line and pixel, subtraction in linear
  DN², floor at 1e-5. Implementation follows SNAP `s1tbx
  Sentinel1RemoveThermalNoiseOp` @ `1daae60d572e3ad0ee98c0ce3538c61ad71d7fa1`,
  reference MPC-0392 DI-MPC-TN Issue 1.1 (2017-11-28), Eq-1 Section 6.
- Azimuth time ≡ line clock for this product (max deviation
  **4.77 × 10⁻⁷ s**), so the noise lattice maps onto measurement lines
  directly; `noiseAzimuthVectors` are not present and not applicable
  (IPF < 2.9).
- The annotation's `noisePowerCorrectionFactor` (6 values) is **recorded but
  not applied** — ESA's operator does not reference it on this code path;
  applying it anyway would be an undocumented extra correction.

Measured effect over the staged canvas (12,582,912 px per polarisation):

| | VV | VH |
|---|---|---|
| DN² p50 before → after | 25,600.0 → 25,300.9 | 6,724.0 → 6,408.5 |
| noise/signal power p50 / p90 | 0.0126 / 0.0357 | 0.0507 / 0.1665 |
| floored pixels (1e-5) | 606 (4.8 × 10⁻⁵) | 20,768 (1.65 × 10⁻³) |

The correction is applied to the measurement **before** β0 calibration;
Task 20's σ° rasters are untouched (§7).

## 5. Synthetic subset SAFE

`sarsen` needs a SAFE-shaped product; the staged subsets are tile COGs. The
builder creates `rtc_safe/` with:

- **Full product width** (25,249 px), rows cropped to **3,072 at row 0** —
  the staged block is the top of the product (`row0 = 0`), so the row clock
  stays on the product line clock. Subset origin **(row 0, col 19,456)**
  verified from the GCPs and the tile layout (`block.col0 = 19 × 1024`).
- Annotation patched **only** in `rtc_safe`, **only** two fields per
  polarisation: `numberOfLines` 16809 → 3072 and `productLastLineUtcTime`
  2018-02-12T17:45:33.617046 → 2018-02-12T17:45:13.185298 (the clock of line
  3072 on the product's own `azimuthTimeInterval`). No other annotation field
  is edited; the staged inputs are never modified (tests re-hash
  `S1_schema-product-{vv,vh}.xml` against the recorded pre-patch
  `source_sha256`).
- `manifest.safe` byte-identical to the staged one (SHA-256
  `fe8019e646aacff065dcf022496f356218eb4d7c427a0b86e7e83f0d7dfcfcf9`),
  every SAFE file hashed in `recipe.safe_construction.files`.

## 6. RTC execution

`pilot/processing/rtc.py::process_rtc` re-hashes all 20 staged inputs against
the Task 20 acquisition manifest **before any output exists**, then:

1. builds/validates the prepared DEM (§3);
2. builds the synthetic SAFE (§5);
3. subtracts thermal noise (§4), calibrates
   `β0 = (DN / β0-LUT)²` from the delivered calibration annotation;
4. runs sarsen terrain correction: `γ0 = β0 / β0-simulated` with
   `gamma_bilinear` weights (grouping area factor 3 × 3 → 30 m γ0 samples)
   and nearest-neighbour interpolation of β0 onto the frozen 20 m lattice;
5. re-expresses sarsen's south-up output north-up (row-flip + transform
   re-express) so the affine matches the frozen lattice exactly;
6. writes the three outputs through `.part` files, charging the guard/ledger
   before promotion, and records the manifest only after all checks pass.

**Outputs** (`data/processed/PILOT-OBU-2018-DRY/`, full hashes in the
manifest):

| File | Bands | Bytes | SHA-256 (first 12) |
|---|---|---|---|
| `S1_gamma0_linear.tif` | VV, VH | 1,720,117 | `d38c7b107f05` |
| `S1_gamma0_db.tif` | VV, VH | 1,605,515 | `7bfae1e2b60f` |
| `S1_gamma0_quality.tif` | in_aoi, vv_valid, vh_valid, both_valid | 5,724 | `c9f07805ba56` |

Geometry: EPSG:6933, transform `(20, 0, 799360, 0, -20, 779980)`,
437 × 575 — byte-for-byte the frozen lattice (`GridSpec` contract passes,
`output_equals_frozen_lattice: true`). Float32 with NaN nodata; quality band
uint8. No GCPs carried (the γ° grid is georeferenced by its affine).

## 7. QC: γ° vs the preserved σ°, and geolocation attribution

**Task 20 preservation proof.** All six Task 20 outputs re-hashed after the
run: `S1_sigma0_linear.tif` (`1be1a3b2…`), `S1_sigma0_db.tif`
(`1f6bf390…`) and the four S2 rasters **match** (`sigma0_preservation:
all_preserved: true`, per-file `expected == actual` in the manifest). Nothing
from Task 20 was overwritten or rewritten.

**Masks and distribution** (AOI = 251,275 px, identical to Task 20):

- valid VV = valid VH = both = 251,275; `unexpected_nodata_in_aoi: 0`;
  `aoi_pixels_without_gamma: 0`; every AOI pixel has a σ° pair
  (`paired_pixels_in_aoi: 251,275`, `aoi_pixels_without_sigma_pair: 0`).
- γ° dB percentiles — VV p1 −24.57 / p50 −10.50 / p99 −3.24;
  VH p1 −35.55 / p50 −16.57 / p99 −9.20 (VV−VH ≈ 6.1 dB, normal for
  vegetated terrain).
- Noise floor (γ < −60 dB): VV 22 px, VH 1,376 px — propagated floored
  pixels, counted not hidden.
- Terrain-simulated β0: mean 1.106, p50 1.201, std 0.224 — identical for VV
  and VH **by construction** (the simulated term depends on DEM geometry, not
  on the data), as expected.

**Paired γ°/σ° comparison** (per polarisation against its own band —
VV = band 1, VH = band 2 of the Task 20 rasters):

| | VV | VH |
|---|---|---|
| pairs in AOI | 251,275 | 251,275 |
| γ p50 / σ p50 (dB) | −10.50 / −11.68 | −16.57 / −17.54 |
| mean Δ (γ−σ) / p50 Δ | **+1.16** / +1.18 dB | **+0.32** / +0.85 dB |
| Pearson r at zero shift | 0.661 | 0.531 |
| best integer shift (σ→γ) | **[+1, −2] px** | **[+1, −2] px** |
| sub-pixel residual | (−0.47, +0.30) px | (−0.40, +0.19) px |
| Pearson r at best shift | 0.769 | 0.625 |

γ° and σ° differ physically (terrain correction + thermal noise + different
normalisation), so a small positive median Δ and r ≈ 0.5–0.8 between
spatially smooth fields is expected; the pairing displacement is the
quantity that needed attribution:

**σ° geolocation model.** Local cubic (degree 3) fitted to the Task 20 GCPs
near the AOI centre (±0.6°/±0.5°, 35 of 210 tiepoints), Newton inversion:
leave-one-out rms **0.0107 px (col) / 0.0020 px (row)**, max 0.0244 /
0.0046. All 210 σ° GCPs are **bit-identical** to the SAFE-subset GCPs under
the offset (−1143, −848), so the Task 20 tiepoint shift and pairing frame are
exactly right.

**Orbit-vs-tiepoint frame check** (new in `rtc.py::_geolocation_frame_check`;
attribution, not a pass/fail gate): every lattice pixel in the AOI is located
twice — (a) sarsen's zero-Doppler orbit simulation + SRGR conversion (the
chain that placed the γ° content) and (b) the annotation geolocation-grid
inversion (the σ° frame). For 251,275 pixels:

- **Azimuth:** median difference **0.19 lines (1.9 m)**, std 0.02 lines —
  the two frames agree almost exactly in azimuth; the cross-correlation's
  +1.3 px row component is therefore a content-warp artefact of correlating
  two differently-processed smooth fields, not a geolocation error.
- **Range:** median **+3.58 samples (35.8 m)**, spanning −59.2 … +49.3 m
  (≈ ±3 γ° pixels) across the AOI's 34–136 m elevations. The difference is
  explained by a two-term model:
  `d_col = 8.58 − 0.1075 · elevation_m`, **r² = 0.9935**, with a
  near-constant zero-height term of **8.32 ± 0.19 samples**.
  The elevation slope matches an ellipsoid-reference slant→ground conversion
  (predicted −0.107 samples/m; measured dr/dh ≈ −0.72 ≈ −cos 43°): sarsen's
  SRGR polynomial has **no point-height input**, so height does not cancel,
  while the annotation geolocation grid maps pixel to horizontal position
  height-self-consistently. The constant is the smooth SRGR-vs-geolocation-grid
  frame offset over this small window.
- **Honest limit:** annotation GCP `pixel`/`line` come straight from the
  `geolocationGridPoint` attributes; no external ground truth is available
  offline, so this is reported as a **documented γ°/σ° co-registration
  uncertainty in range (±3 pixels)**, not as a claim that either frame is
  wrong.

**Report-only flags (do not pass or fail):** usable-observation floor —
1 S1 look against a minimum of 3: **flagged** (G7 report-only condition).

**Scientific validation: not performed.** One cell, one look, no reference
labels, no second route. No accuracy, national, trend or causal claim.

## 8. Storage usage and enforcement evidence

| Quantity | Value | Limit | Share |
|---|---|---|---|
| Staged (incl. DEM 48,892,788) | 243,119,181 | — | — |
| Processed (incl. γ° 3,331,356) | 27,633,640 | — | — |
| Cell total | 270,752,821 | 20,000,000,000 | **1.35 %** |
| Aggregate ledger | 184,082,475 | 260,000,000,000 | **0.07 %** |
| DEM acquisition (charged once) | 48,892,788 | — | — |

Enforcement evidence:

- The per-cell guard covers staging plus outputs; the DEM fetch helper
  enforces its own byte caps (64 MiB tile / 4 MiB metadata) and charges the
  aggregate ledger **once** at acquisition.
- The ledger is now **idempotent**: `AggregateLedger.subtract` returns the
  previous charge when a re-run replaces its own outputs, so repeated runs
  charged the γ° outputs once — usage stayed at 184,082,475 bytes instead of
  growing per run.
- Sequential processing only; outputs promoted from `.part` after hashing;
  disposable intermediates cleaned (no scratch retained beyond the staged
  inputs and the synthetic SAFE, which are retained as reproducible inputs).
- **No hard filesystem cap exists on this host** (unchanged decision: the
  fixed-volume option was abandoned to avoid elevation prompts; no diskpart,
  no VHDX, no NTFS quota). Enforcement is repo-side only — per-cell guard,
  aggregate ledger, pre-write disk-free check — recorded as
  `hard_filesystem_cap_enforced: false` in the manifest and in the
  limitations list, not a silent bypass.

## 9. Tests

| Suite | Tests | Result |
|---|---|---|
| `tests.test_rtc` (new) | 38 | OK |
| `tests.test_processing` | 33 | OK |
| `tests.test_pilot_cell` | 15 | OK |
| `tests.test_acquisition_bounded` | 19 | OK |
| **Full suite** (`unittest discover -s tests`) | **241** | **OK** |

New coverage: frozen `RTC_PARAMETERS` and engine-version pins; thermal-noise
decision record (flag, operator commit, floor, IPF); geolocation-model
round-trip, refusal on too-few/far tiepoints; integer/sub-pixel shift search
(including the σ→γ sign convention); dB conversion and non-positive handling;
bilinear σ° band sampling and out-of-raster NaN (a bounds bug found by the
test and fixed — out-of-window positions previously clamped to the edge pixel
instead of returning NaN); ledger subtract-on-replace idempotency; manifest
cross-consistency (acquisition link, frozen lattice, output hashes, storage
limits, σ° preservation, SAFE patches, frame check, limitations, masks);
and on-disk re-hashing of outputs and the staged SAFE when `data/` is
present. No lint configuration exists in this repository; no formatter was
run.

## 10. Limitations recorded for researcher review

1. **DEM version deviation** — approved `2024_1` not anonymously obtainable;
   public-bucket 2021-release `N06E008` used (§3). **Sign-off requested.**
2. **Thermal noise** — SNAP operator semantics applied once;
   `noisePowerCorrectionFactor` recorded but not applied (§4).
3. **Subset SAFE** — full annotation width with
   `numberOfLines`/`productLastLineUtcTime` reduced to the staged row count;
   no other annotation field edited (§5).
4. **γ°/σ° range co-registration** — ±3 px pairing uncertainty with the
   two-term frame attribution; no external ground truth (§7).
5. **Below the usable-observation floor** (1 S1 look < 3): report-only flag.
6. **No scientific validation** from a single cell; no national or causal
   claim.
7. **No hard filesystem cap** on this host (§8).

## 11. Next concrete pilot step

The Task 20 item "qualify an RTC engine + pinned GLO-30 DEM" is now
**closed for this cell** (engine, DEM, γ° on the frozen lattice, provenance
and tests). In order:

1. Researcher sign-off on the documented DEM-version deviation (§3), or an
   authenticated `2024_1` fetch if preferred.
2. Acquire the remaining OBU 2018 dry-season observations (Task 19 already
   lists them) so the cell reaches the G7 floor of 3 usable observations.
3. Implement the paired openEO route for the same cell and run the G7
   tolerance comparison (mask, NDWI, class, change, determinism).
4. Only then the frozen scoring/classification for this cell, and only then
   the next of the 13 workload entries (`PILOT-OBU-2018-WET`), one cell at a
   time and only while the previous cell remains satisfactory.

No second cell was started. No national production was performed.
