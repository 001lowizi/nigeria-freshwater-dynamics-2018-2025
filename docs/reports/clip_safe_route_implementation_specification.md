# Clip-Safe Route Implementation Specification — Tasks 13–14

**Date:** 2026-12-12. **Status:** Proposed implementation; neither route is runtime-qualified.
No authenticated access, staging, job or imagery processing was performed. The
[approved manifest](../datasets/pilot_workload_manifest_proposal.md), AOIs, ceilings and
[G7 tolerances](controlled_pilot_design.md#5-pre-agreed-qc-tolerances) remain unchanged.

## 1. Shared route contract

- **Pin inputs before execution.** Resolve both routes to the same immutable revisions of
  S1 IW GRDH VV/VH and S2 Collection-1 L2A. Include both radar passes in the inventory; for
  the proposed core features use S1A ascending relative orbit 30 at OBU/LOK and 59 at NGU
  ([Task 12 evidence](final_technical_methodology_review.md#1-sentinel-1-feasibility)).
  Retain sensing timestamps, absolute and relative orbit, platform, datatake/slice, processing
  baseline, asset/subdataset and footprint IDs. Check exactly the same UTC date–relative-orbit
  keys per sensor/cell; a different revision is not a parity success merely because the keys
  match. Reuse the pinned assets and settings for entry 13, the exact replay of entry 7.
- **Freeze geometry.** Use the approved AOI polygons and UTC half-open dry `[Jan 1, Apr 1)` or
  wet `[Jul 1, Nov 1)` windows for 2018 and 2025. Propose the Task 12 **20 m EPSG:6933** lattice:
  edges at multiples of 20 m, north-up affine `(20, 0, xmin, 0, -20, ymax)` on outward-snapped
  bounds. Preserve the same positive-area AOI mask and fractions on both routes; export no
  analysis pixels outside the AOIs. Do not let each tile or collection choose its own origin.
- **Bound input halos.** Processing halos are approved computation support, not extra map area.
  Before a run derive and record optical halo metres from source cell footprints and the warp
  kernel. Derive radar measurement and DEM windows from the acquisition geolocation, slope,
  interpolation and terrain-correction requirements; a bounding box in map coordinates is
  not a radar sample window. Pin the smallest sufficient halo and a hard upper bound per
  operation. Count halo bytes and abort if adequate support would require more than the
  authorised extent or resource bound. Crop after geocoding/warping and test halo edge effects.
- **Match radiometry and validity.** Radar: linear terrain-corrected gamma nought, valid paired
  VV/VH, plus local incidence angle and shadow/layover/border/noise flags; use the same pinned
  DEM release (Task 12 candidate GLO-30 `2024_1`), geoid-to-engine height treatment, orbit file
  policy and RTC implementation or demonstrate equivalence. Optical: B02, B03, B04, B08, B11,
  B12, SCL and provider validity. Mask fill/saturation and SCL 0, 1, 3, 7–11 before interpolation;
  flag SCL 2. Record whether values are encoded or already surface reflectance and apply
  product quantification/BOA offset exactly once. Preserve real zero and valid negative
  reflectance. Warp continuous values in physical units (linear SAR power) by valid-area
  weighting, with separate joint valid fraction **≥0.80** under the proposed recipe. Categorical
  quality/source codes use nearest neighbour. Convert positive SAR power to dB after the warp.
- **Mosaic before reduction.** Rejoin radar slices of one datatake. For LOK load both
  `T32NKP` and `T31NHJ` separately until source selection: valid complete primary band group
  first, valid complete fallback group second, else null. Do not mix bands from different
  tiles. Store source tile per pixel and west-strip support; count one S2 observation per key.
  Use the same acquisition filters and half-month medians on both routes. An unresolved
  collision, omitted required footprint or coordinate shift stops the comparison.

## 2. Local route — CDSE objects and bounded RTC

| Component | Documented or verified offline | Implementation requirement still to verify |
|---|---|---|
| Entitlement and object access | CDSE provides S3 access to unpacked products and an S1 COG-SAFE archive. Earlier limited S2 HEAD entitlement is recorded separately. | Verify entitlement to the pinned S1/S2 assets and auxiliary DEM/orbit objects under a new access authorisation. Use `/vsis3` or a range-backed reader of individual objects. A ZIP/SAFE product download or whole-tile band staging is outside scope. |
| S1 reads and corrections | Bundled GDAL registers GTiff/COG and SAFE. GRDH is detected ground-range data; COG packaging does not perform RTC. | Resolve required VV/VH objects and calibration, thermal/border noise, geolocation and orbit annotations without a complete local SAFE mirror. Verify that one pinned processor reads only the bounded sensor windows and finite ancillary files, applies noise handling and calibration once, geocodes with the agreed DEM and exports required validity layers. An installed compatible RTC engine was not established; no `gpt` was found on PATH and the inspected SAR packages are absent. |
| S2 JP2 reads and QA | `JP2OpenJPEG` and `SENTINEL2` drivers register offline. GDAL documents virtual I/O but warns that JPEG2000 network reads depend on layout. | Check image and SCL objects separately. Windowed API requests do not prove windowed transfer or bounded decoding. Require valid range responses and bounded bytes/decoder scratch for the actual JP2 layout; mask raw fill and preserve scene offsets and source tile identity. |
| Work space and grid | Python 3.10.11, rasterio 1.4.4 with GDAL 3.10.3, pyproj and Shapely are present. | Pin output transform/mask and resampling kernel; validate stable edges and seam alignment. Direct archives, caches, spill and writes only to the [bounded cell workspace](pilot_resource_enforcement_plan.md#3-peak-staging-and-scratch-control). No assumption that default caches are bounded. |

Before reading a payload, bind a finite **aggregate range-byte limit per object** and finite
ancillary limits, including metadata reads and any header/table seeks. Validate a ranged
response (`206`, matching `Content-Range` and length); refuse a full-body fallback before
consuming it. Even successful ranges must not cumulatively fetch the complete image object.
Disable unbounded read-ahead, per-file VSI caches and implicit retries. Pin memory budgets for
GDAL block/cache and JP2/RTC buffers, cap open files and use one window at a time. Trace byte
counts, allocation and scratch paths without recording credential-bearing URLs or headers.

**Task 16 acquisition addendum (2026-12-13):** the implemented local downloader in
`pilot/acquisition/download.py` streams HTTPS assets with a cell/aggregate guard, range resume
and checksum enforcement, but it does **not** perform the bounded per-object reads required by
this section. OData delivers whole-product ZIPs; CDSE S3 `eodata` exposes unpacked objects but
requires SigV4 signing and a range-capable reader, neither of which was implemented in Task 16.
See the [Task 16 report](local_cdse_acquisition_pipeline.md#6-download-path-and-the-bounded-access-question).

**Task 17 addendum (2026-12-13):** `pilot/acquisition/s3.py` now **implements offline** the
CDSE path-style SigV4 signer, HEAD metadata/revision checks, per-object range planning, a
bounded reader with `206`/`Content-Range` validation, `If-Match`, short-body retry, byte budget
and a credential-free provenance trace. It refuses a full-object plan and a `200` full-body
fallback by default. This closes the *code* gap for signed object/range access; it does **not**
prove entitlement, actual COG/JP2 block layout, GDAL's issued ranges, RTC/DEM processing or peak
bytes. The first authorised step is a HEAD and one small range, not a windowed read assumed to
be bounded. The S1 staging decision now adopts bounded ranges as the required path and rejects a
whole-product ZIP as a default; see the
[Task 17 report](bounded_cdse_access_and_storage_controls.md#8-sentinel-1-staging-decision).
Per-band S2 asset availability remains **Catalogue-verified: no**.

## 3. openEO route — pinned feature-cube export

| Component | Documented support | Actual CDSE setup still to verify |
|---|---|---|
| Source selection and clipping | openEO data loading accepts space/time/band constraints; CDSE describes native collections and external `load_stac`. | Constrain the native `SENTINEL1_GRD`/`SENTINEL2_L2A` load **at load time** to bounded AOI/halo, windows, bands, and exact product revisions and tiles; log backend source IDs. Do not request broad cubes then clip the result. `load_stac` documentation for supported external formats is not proof it can pin these authenticated SAFE/JP2 assets, and no new staging route is selected. |
| RTC and DEM | The openEO backscatter process proposal exposes coefficient, DEM, `mask` and local incidence angle; a CDSE example uses `sar_backscatter` with `sigma0-ellipsoid`. | Verify actual `gamma0-terrain`, orbit and noise conventions, exact DEM identity/release and vertical handling, invalid flags and output units. An unspecified backend DEM or a sigma-nought substitution cannot pass the proposed common freeze. |
| S2 scaling, alignment and mosaics | openEO describes reprojection/resampling and datacube operations. | Pin the exact target lattice and valid-area kernel, verify masking before averaging and alignment of categorical flags. Establish whether collection reflectance is already harmonised. Preserve or isolate the two LOK tile streams through masks, then apply primary/fallback before temporal reduction. If the backend has already combined the tiles or cannot report source IDs, provenance and reconciliation are unverified. |
| Caches and outputs | Clips and output formats can be requested at graph level. Resource settings are documented. | Constrain all pilot-controlled staged and exported data and confirm backend handling of requested windows/halo, scratch and output bytes. A clipped `save_result`, graph setting or memory request does not bound backend reads, temporary files, or credits. Export clipped feature, count, mask and provenance outputs for a common offline scorer; full cloud inference is not assumed. |

If one backend operation cannot reproduce the approved clip constraints or agreed inputs,
record the minimal incompatibility and seek a new implementation decision. Do not change the
AOI, silently substitute products/DEM, or add a third route.

## 4. Small paired preflight — specification only

**Permission first.** Obtain specific approval for authenticated access, any imagery preflight
and any chargeable operation, separate from Task 14's diagnostic approval. Establish the
resource guards and G4 headroom before staging, and enforce the 500-credit ceiling before any cloud submission. No
live preflight is authorised. Pin exact inputs, upper bounds and the test decision without
submitting work merely to see what it costs.

1. **Use one common patch inside cell 7 (LOK 2025 dry).** Choose an aligned west-side patch of
   at most **50 × 50** target pixels (1 km square maximum) from the *pinned* two-tile overlap.
   Select one S1A ascending 30 dual-pol datatake and one S2 date–orbit with both required
   tiles. Record patch geometry, pinned IDs, expected byte caps, halo ceilings justified
   by the algorithms, requested bands and transform. This is a proposed subset check within
   the approved scope, not a new cell or the determinism replay. Charge all preflight work
   to the existing limits if separately authorised.
2. **Local expected output:** object IDs and range/byte log, processing/DEM and orbit IDs,
   calibrated VV/VH and quality flags, bands with decoded reflectance and SCL validity, two
   S2 source IDs under one key, one target-grid patch, recorded local peak bytes and a
   retained source tile mask. A small synthetic mask case (primary valid, fallback only,
   both invalid) can verify selector behaviour where actual overlap has no fallback pixel.
3. **openEO expected output:** the same pins and output contract, graph/options checksum,
   backend/version/DEM and coefficient evidence, source choice layer, billed/held cost and
   backend clipping/scratch evidence. Compare matching shapes, affine, CRS, pixel validity,
   finite common samples, units, NDWI and seams. Record the shared valid denominator on each
   sensor; an empty comparison is inconclusive and cannot qualify the paths. Explain any
   differences and use G7 for the full workload. One acquired sample cannot establish seasonal
   feature support or scientific accuracy.
4. **Fail and stop** on full-file or unbounded reads/staging, insufficient halo or clipped
   coverage, missing VV/VH or quality metadata, unknown footprint/DEM/product IDs, unexpected
   tile loss, invalid pixel alignment/radiometry, incompatible masks, unauthorised scope,
   access failure, credential leakage, or a resource guard that cannot bound the work. No
   scientific scoring, retries or wider fetches to work around a failed test.

## 5. Task 14 static checks and runtime evidence

The repository specifies both routes' geometry, source constraints, masks, clipping and
RTC/DEM requirements. It does not implement a live reader, bounded RTC processor integration,
openEO graph runner or output adapter. The [offline comparator](../../pilot/agreement.py)
verified on synthetic inputs that differing measured extents, transforms, CRS, dimensions,
AOI masks, nodata or asset revisions cannot pass by agreement between two incorrect outputs.

For a future paired preflight, the adapters must record **observed** CRS, bounds, pixel size,
affine, dimensions, raw nodata/mask semantics and immutable source IDs/revisions from each
route. Preserve both LOK tiles, tile-selection evidence and actual intrinsic validity masks;
record the DEM/version and RTC/mask options. Decode unavailable classes to null while keeping
the same AOI mask, then record a handoff SHA-256 before comparison against the separately
pinned grid/mask and asset contract. Copying expected metadata onto an output is not evidence.
Validated metadata and digests are part of G7; actual clips still require transfer/storage
traces from local CDSE and evidence of bounded loads and equivalent processing on openEO.
See the [current readiness decision](pre_pilot_blocker_register.md).

**Sources (accessed 2026-12-12):** [CDSE S3](https://documentation.dataspace.copernicus.eu/APIs/S3.html),
[CDSE S1 archive](https://dataspace.copernicus.eu/explore-data/data-collections/sentinel-data/sentinel-1),
[ESA S2 products and scaling](https://sentiwiki.copernicus.eu/web/s2-products),
[GDAL network reads](https://gdal.org/en/stable/user/virtual_file_systems.html),
[GDAL JP2](https://gdal.org/en/stable/drivers/raster/jp2openjpeg.html),
[CDSE DEM](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM),
[openEO API](https://api.openeo.org/1.2.0/),
[openEO SAR proposal](https://raw.githubusercontent.com/Open-EO/openeo-processes/master/proposals/sar_backscatter.json)
and [CDSE import requirements](https://documentation.dataspace.copernicus.eu/APIs/openEO/openeo-backend/docs/load_stac.html).
