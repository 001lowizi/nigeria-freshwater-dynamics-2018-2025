# Local Dataset Provenance Checklist

**Scope:** Local assets previously inventoried for possible reuse in the all-Nigeria
2018–2025 study. Paths in the table are relative to `flood cross river/data/` in
the sibling project, except rows added for the pilot cells (Task 21 onward),
whose paths are relative to this repository (`data/` is gitignored; the
committed processing manifests carry the hashes). Numbered source notes below
distinguish the current copies from the older, larger sibling inventory. Bounds
are in longitude/latitude
(west, south, east, north) unless otherwise stated. “Candidate” means eligible
for the stated role after the checks below; it is not a national data clearance.

## Assets present in this workspace

| Local asset | Original source and version | Geographic coverage of local copy | Temporal coverage | Spatial resolution or scale | CRS of local copy | Licensing | Suitable for national analysis? |
|---|---|---|---|---|---|---|---|
| `raw/chirps/chirps-v2.0.2016.tif` | UCSB Climate Hazards Center, CHIRPS v2.0 global annual GeoTIFF [1] | 180°W–180°E, 50°S–50°N; includes Nigeria | Annual total for 2016 | 0.05° | WGS 84, EPSG:4326 | Public domain; cite provider | **No for 2018–2025.** Earlier contextual baseline only if needed. |
| `raw/rainfall/chirps-v2.0.{2020,2024,2025}.days_p25.nc` | UCSB Climate Hazards Center, CHIRPS v2.0 global daily `p25` NetCDF [1] | 180°W–180°E, 50°S–50°N; includes Nigeria | Files for 2020, 2024 and 2025 (366, 366 and 365 time bands at header check); verify decoded dates and valid coverage | **0.25°**, daily | Geographic longitude/latitude axes; no explicit CRS reported by the raster reader | Public domain; cite provider | **Conditional for the three years only.** National-footprint precipitation context, at the coarser grid. Years 2018–2019 and 2021–2023 are absent. |
| `raw/era5hourly/reanalysis-era5-land_tp_*_benue.nc` (43 files) | ECMWF/Copernicus Climate Change Service (C3S), CDS ERA5-Land hourly reanalysis, total precipitation `tp`; no numeric release ID recorded for the local files [2] | Benue-area request [7.4, 6.2, 10.1, 8.75]; sampled file header shows cell-edge bounds [7.35, 6.15, 10.15, 8.75] | Selected months from Jan 2015 to Nov 2025; 32 filenames in 2018–2025 (listed below), no full year in that window | 0.1°, hourly | Geographic longitude/latitude axes; no explicit CRS reported in sampled NetCDF | CDS lists CC BY 4.0; record C3S/ECMWF attribution and verify terms linked to the original retrieval | **No.** Benue-area only, with time gaps. |
| `raw/wapor/reanalysis-era5-land-monthly-means-9d3c9153c57c6a4b8c489f7698f80ab3.nc` | ECMWF/C3S ERA5-Land monthly means via WEkEO HDA; `tp` per manifest; no local release ID recorded [2] | Benue-area header bounds [7.35, 6.15, 10.15, 8.75] | 2020–2024 per manifest; 60 time bands in header. Verify time axis and monthly aggregation option | 0.1°, monthly | Geographic longitude/latitude axes; no explicit CRS reported | C3S/WEkEO attribution terms per manifest; CDS product lists CC BY 4.0; confirm terms for the WEkEO copy | **No.** Benue-area extract. The folder name does not identify a separate FAO WaPOR product. |
| `raw/glofas/cems-glofas-historical_benue_{2015,2020,2021,2022,2024,2025}.nc` | CEMS GloFAS / ECMWF via EWDS, consolidated **v4.0**, LISFLOOD river discharge (daily mean), per request manifest [2] | Benue-area request [7.4, 6.2, 10.1, 8.75]; consistent with the sampled 2025 header | Six named years; 2018, 2019 and 2023 absent; verify decoded time axes | 0.05°, daily | Geographic longitude/latitude axes; no explicit CRS reported in sampled NetCDF | CEMS-FLOODS datasets licence; include Copernicus/EWDS attribution | **No.** Regional modelled discharge, not national coverage or observed discharge. |
| `raw/surfacewater/occurrence_0E_10Nv1_3_2020.tif` and `occurrence_10E_10Nv1_3_2020.tif` | EC Joint Research Centre/Google Global Surface Water Occurrence, **v1.3** [3] | Header bounds [0, 0, 10, 10] and [10, 0, 20, 10], respectively. Both stop at 10°N | Cumulative occurrence, 1984–2020; not two annual observations | 0.00025° (nominal 30 m) | WGS 84, EPSG:4326 | Copernicus/JRC free use with dataset and publication attribution; attribute EC JRC/Google | **No.** Neither provides national coverage. Confirm exact asset IDs before any regional comparison; both differ in vintage from v1.5. |
| `raw/surfacewater/seasonality_10E_0Nv1_3_2020.tif` | EC JRC/Google Global Surface Water Seasonality, **v1.3** [3] | Header bounds [10, −10, 20, 0]; the sibling manifest instead describes a 0–10°N file with the same name | 2020 seasonality layer per source/filename; no annual sequence | 0.00025° (nominal 30 m) | WGS 84, EPSG:4326 | Copernicus/JRC free use with attribution, as above | **No.** Header footprint does not intersect Nigeria. Resolve the discrepancy before any reuse. |
| `raw/hydrology/HydroRIVERS_v10_af.gdb/` and its companion `HydroRIVERS_TechDoc_v10.pdf` | HydroSHEDS/HydroRIVERS Africa distribution, **v1.0** [4] | Intended Africa coverage. The local directory did not open; contents do not establish an intact database or Nigerian reach coverage | Static reference network derived from HydroSHEDS terrain, not an annual product | Vector reaches derived from 15 arc-second input grid; no pixel size for the lines | Publisher specifies WGS 84 geographic for the product; local layer CRS unverified | HydroSHEDS/HydroRIVERS licence; use is free under its terms, with attribution and redistribution conditions | **Hold.** An intact Africa distribution can provide national static hydrography after validation. The PDF is documentation, not a spatial layer. |
| `raw/dem/DEM1_SAR_DGE_30_*.zip` (seven archives) | Copernicus DEM GLO-30 DGED (TanDEM-X/WorldDEM-based), obtained via WEkEO HDA; **2023_1** per sibling manifest [5] | Regional 1° tile IDs from archive directories (southwest corners): N06E007, N06E008, N06E009, N07E007, N07E009, N08E007, N08E009 | Static surface model. Archive identifiers include 2011–2014 dates; nominal mosaic acquisition dates are not annual study observations | 1 arc second (nominal 30 m) for DEM; preview/ancillary layers may differ | WGS 84, EPSG:4326 for source DEM (product/sibling audit); EGM2008 vertical reference per product | Copernicus DEM Licence for GLO-30; credit source and account for modifications per licence | **No as a national mosaic.** Regional tiles only; usable after checking product metadata, coverage and masks. |
| `interim/terrain/elevation_conditioned_90m_context.tif` | Sibling-project Copernicus GLO-30 derivative; depression-filled DEM from Phase 4 (2026-11-15), no separate product version [5] | Benue State plus 25 km context; finite coverage along upstream paths | Static derivative from local DEM inputs | 90 m | WGS 84 / UTM zone 32N, EPSG:32632 | Inherited Copernicus DEM terms; credit and document conditioning/adaptation | **No.** Benue pilot context only, with conditioning and edge effects. |
| `interim/terrain/d8_90m_context.tif` | Sibling-project Phase 4 D8 flow direction derived from the conditioned DEM above (2026-11-15) [5] | Same Benue context grid, incomplete upstream catchments | Static derived routing layer | 90 m | WGS 84 / UTM zone 32N, EPSG:32632 | Document lineage and applicable underlying Copernicus DEM terms before redistribution | **No.** Regional derivative; not a national flow network. |
| `raw/admin/geoboundaries_Nigeria_ADM1.geojson` | WmGeoLab geoBoundaries **gbOpen**, simplified ADM1 snapshot at commit `9469f09`; underlying source GRID3; boundary ID `NGA-ADM1-27671186` [6] | Nigeria ADM1, 37 features including FCT. Local bounds approximately [2.693, 4.270, 14.678, 13.886] | Static snapshot representing 2022; build Dec 2023 | Vector polygons (simplified); no fixed pixel size; check fit for coastline/border use | WGS 84, EPSG:4326 | CC BY 4.0; attribute geoBoundaries and underlying source | **Conditional national reporting layer.** Check geometry, topology and agreement with the selected national boundary before using it to define the study mask. |
| `raw/admin/grid3_operational_wards_v4_makurdi.geojson` | CIESIN/GRID3, national **v4.0** FeatureServer extract; provider says Benue retains **v1.0** geometry [6] | Makurdi LGA, Benue State only; 11 operational wards. The administrative layer is operational, not gazetted | 2026 v4.0 delivery, using legacy ward geometry of unconfirmed observation date | Vector polygons; no fixed pixel size | WGS 84, EPSG:4326 | CC BY-SA 4.0; credit CIESIN/GRID3 and mark changes | **No.** Makurdi pilot context only. |
| `raw/groundwater/Water_points_in_Nigeria_-5607678253567755189.geojson`, `Water_points_in_Nigeria_-8965908392333722789.gpkg` and `Water_points_in_Nigeria_-8754067715923038833.csv` | eHealth Africa and Proxy Logics via GRID3 *Water Points in Nigeria*, September 2020 release; no separate version number stated. GPKG layer name and vector footprint match the provider layer metadata [7] | Provider labels coverage incomplete for Nigeria. GeoJSON/GPKG bounds approximately [2.708, 4.330, 11.825, 11.177]; each has 28,967 features. Confirm the CSV duplicates the vector export | 2020 release; collection/survey dates unverified. CSV `timestamp` needs interpretation before use | Point inventory; no grid resolution; positional accuracy unverified | Vectors EPSG:4326; CSV has `x`/`y` but no embedded CRS, so verify against the vector export | GRID3 item grants use, copying, redistribution and adaptation with clear attribution | **No as a complete national layer.** Local/supplementary inventory; absence of a point is not evidence of absence. |
| `raw/landcover/LCFM_LCM-10_V100_2020_N06E006_MAP.tif` | European Commission JRC/CLMS global 10 m Land Cover Map (VITO processor), **V100**, via WEkEO HDA [8] | One 3° tile [6, 6, 9, 9] | 2020 map | 0.00008333° (nominal 10 m) | WGS 84, EPSG:4326 | CLMS data policy, linked by the CDSE collection; cite CLMS and confirm terms for the local release | **No.** One regional comparison tile for 2020, distinct from ESA WorldCover and from independent reference labels. |
| `data/interim/PILOT-OBU-2018-DRY/dem/Copernicus_DSM_COG_10_N06_00_E008_00_DEM.tif` and its prepared copy `..._DEM_20m_6933_ellipsoidal.tif` (gitignored; sizes and SHA-256 in the Task 21 manifest) | Copernicus DEM GLO-30 COG from the public Copernicus DEM bucket, tile **`N06E008`**, **2021 release** — the approved `2024_1` release is not anonymously obtainable for this AOI, recorded as a documented deviation in `task21_PILOT-OBU-2018-DRY_processing.json` [9] | 1° tile [7.9999, 6.0001, 8.9999, 7.0001]; covers the OBU pilot AOI only | Static surface model (not an annual observation) | 1 arc second (nominal 30 m) source; prepared copy resampled in a single bilinear step onto the frozen 20 m EPSG:6933 pilot lattice | Source WGS 84, EPSG:4326, EGM2008 orthometric heights converted to ellipsoidal (+21.1 to +22.1 m, PROJ `us_nga_egm08_25.tif`); prepared copy EPSG:6933 | Copernicus DEM licence, free for general public with attribution; cite `https://doi.org/10.5270/ESA-c5d3d65` | **No for national use.** Single 1° tile for the OBU 2018 dry pilot cell only; full provenance (URL, ETag, size, SHA-256, NoData, vertical grid, licence) in the Task 21 manifest. |
| `data/interim/PILOT-OBU-2018-DRY/{S1_20180131,S1_20180224}/` (staged `S1_vv.tif`, `S1_vh.tif`, annotation/schema subsets, manifest) and `data/interim/PILOT-OBU-2018-DRY/{S2_20180105,S2_20180130}/` (staged band subsets; gitignored — per-record sizes and SHA-256 in the Task 22 acquisition manifests) | Copernicus Sentinel-1 IW GRDH (dual-pol COG, IPF-era, ascending R030) and Sentinel-2 L2A (`N0500`, `R036`, tile `T32NMM`) read from CDSE S3 with bounded AOI-window range reads and staged as tile-granular subsets — four items pinned from the Task 19 vetted shortlist [10] | OBU pilot AOI only (clipped subsets; no full scenes, no product ZIPs) | 2018-01-31 and 2018-02-24 (S1); 2018-01-05 and 2018-01-30 (S2) — all inside the 2018 dry cell window | 10 m optical / ~10–40 m radar as delivered; subsets retain source pixel spacing | S2: UTM 32N (T32NMM, as delivered); S1: radar geometry with product geolocation | Copernicus data space access terms; attribute Copernicus/Sentinel per licence | **No for national use.** Four AOI-clipped pilot subsets for the OBU 2018 dry cell only; product identity (item id, baseline, orbit, tile, revision) and per-record SHA-256 in the Task 22 manifests. Derived σ°/γ° and stack outputs are recorded in the processing manifests, not re-listed here. |
| `data/processed/PILOT-OBU-2018-DRY/classification/` (`observed_dry_surface_state_20m.tif`, `pilot_feature_stack_20m.tif`, `pilot_classification_decision.json`, `observed_dry_surface_state_area_statistics.csv`; gitignored — sizes and SHA-256 in `docs/datasets/task24_PILOT-OBU-2018-DRY_classification.json`) [12] | Derived locally in Task 24 from the Task 22 stack rasters and the staged Copernicus DEM, every input re-hashed against the stack manifest and checked against the frozen grid before use | OBU pilot AOI only (437×575 lattice, 251,275 AOI pixels) | Window 2018-01-01..2018-03-31 (dry season only) | 20 m | EPSG:6933 | Copernicus data terms for the underlying Sentinel-1/Sentinel-2 and Copernicus DEM inputs; derived outputs carry the same attribution | **No for national use.** Observed surface state and feature layers only: **no classification, no reference labels and no accuracy figures exist** — the pre-fit decision refused the fit (no independent reference samples, no per-class dry-window evidence). |

**ERA5-Land hourly filenames**, grouped by year (month numbers; every file uses the
Benue request, even where the original provider has a global product):

| Year | Months present |
|---|---|
| 2015 (before study) | 01, 06, 08, 11 |
| 2016 (before study) | 03, 04, 06, 07 |
| 2017 (before study) | 01, 04, 10 |
| 2018 | 04, 07, 11 |
| 2019 | 02, 07, 10, 11, 12 |
| 2020 | 02, 03, 05, 08, 10 |
| 2021 | 04, 07, 11, 12 |
| 2022 | 02 |
| 2023 | 01, 02, 03, 05, 06, 07, 10, 12 |
| 2024 | 11 |
| 2025 | 01, 04, 06, 07, 11 |

The earlier sibling manifest also records a WorldPop Nigeria 2025 constrained
100 m GeoTIFF (`R2025A v1`, EPSG:4326, CC BY 4.0), additional climate files and
other sibling inputs. The WorldPop file was not found in this workspace copy;
it is recorded here as prior provenance, not as an available local asset.

## Before approving reuse at acquisition

- [ ] Record the exact source URL or product/item ID, version, request parameters,
  download record and checksum for each admitted file; resolve conflicting tags,
  filenames and manifest entries with provider metadata.
- [ ] Verify actual readable extent, valid observations inside the national
  boundary, dates/calendar, spatial resolution, units, CRS and any vertical datum.
  For NetCDF, confirm the coordinate reference and decoded time axis; a band
  count or file name does not establish temporal completeness.
- [ ] Attach the source licence, required attribution, redistribution terms and
  processing lineage. Mark unresolved provenance and regional assets separately
  from assets approved for national use.

## Evidence sources

- Local: `flood cross river/docs/download_manifest.csv`, `flood cross river/docs/data_audit.md`,
  and `flood cross river/docs/phase4_terrain.md` in the sibling workspace, checked against
  this copy's file listing, archive member names and read-only file metadata.
- [1] [CHIRPS product and terms](https://www.chc.ucsb.edu/data/chirps).
- [2] [CDS ERA5-Land hourly](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land),
  [ERA5-Land monthly means](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-monthly-means),
  and [EWDS GloFAS](https://ewds.climate.copernicus.eu/datasets/cems-glofas-historical).
- [3] [EC JRC GSW data access, version notes and terms](https://global-surface-water.appspot.com/download).
- [4] [HydroRIVERS product and licence](https://www.hydrosheds.org/products/hydrorivers)
  and the local technical document.
- [5] [Copernicus DEM product](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)
  and `flood cross river/docs/phase8_terrain_quality.md` in the sibling workspace.
- [6] [geoBoundaries pinned ADM1 metadata](https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/9469f09/releaseData/gbOpen/NGA/ADM1/geoBoundaries-NGA-ADM1-metaData.json)
  and [GRID3 wards item record](https://www.arcgis.com/home/item.html?id=74cf76766bec4481aa03523e0e1fdddc).
- [7] [GRID3 water points item record](https://www.arcgis.com/home/item.html?id=1506e7ea8d98413a80fd6788b70ad2a4)
  and [service layer metadata](https://services3.arcgis.com/BU6Aadhn6tbBEdyk/arcgis/rest/services/Water_points_in_Nigeria/FeatureServer/0).
- [8] [CLMS Land Cover 10 m collection metadata](https://stac.dataspace.copernicus.eu/v1/collections/clms_lcm_global_10m_yearly_v1_cog)
  and its linked [CLMS data policy](https://land.copernicus.eu/en/data-policy).
- [9] [Copernicus DEM public bucket](https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N06_00_E008_00_DEM/)
  (tile and product XML for `N06E008`), the [Copernicus DEM licence](https://doi.org/10.5270/ESA-c5d3d65),
  and `docs/datasets/task21_PILOT-OBU-2018-DRY_processing.json` for the recorded
  sizes, SHA-256, vertical conversion and the `2024_1` deviation note.
- [10] `docs/datasets/task22_PILOT-OBU-2018-DRY_acquisition_{S1_20180131,S1_20180224,S2_20180105,S2_20180130}.json`
  for the four item pins, object lists, byte counts, per-record SHA-256 and product
  identity, and `docs/datasets/task19_stac_candidate_index.json` for the vetted
  candidate shortlist the pins were selected from.
- [11] `docs/reports/task23_paired_route_comparison_controlled_stop.md` for the Task 23
  re-verification of all six frozen WindowContract digests (workload manifest, frozen recipe
  subset, `pilot/scoring.py`, `ENGINEERING_CONFIGURATION_SHA256`, stack manifest and
  `pilot/agreement.py`) against the paired comparison specification, and for the
  authenticated backend identity used by the read-only inspection. Task 23 created **no new
  local asset, raster or manifest** and consumed **0 openEO credits** (no job submitted), so
  no asset row is added here.
- [12] `docs/datasets/task24_PILOT-OBU-2018-DRY_classification.json` for the Task 24
  classification stage: the frozen 14-column feature order, per-input SHA-256 of the six
  stack rasters and the staged DEM it re-hashed, the grid contract, the eight recorded
  missing features, the persisted pre-fit decision (`fit_permitted: false` with both
  evidence gaps), the observed surface-state area rows and the withheld classification
  outputs. Its label-free outputs (`observed_dry_surface_state_20m.tif`,
  `pilot_feature_stack_20m.tif`, decision JSON and area CSV) are gitignored data under
  `data/processed/PILOT-OBU-2018-DRY/classification/`; **no reference labels, no classified
  raster and no accuracy figures exist**. Consumed **0 openEO credits** (no job submitted).
