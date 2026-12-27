# Dataset Availability Catalogue

Project: Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025). **Approved extent: all Nigeria.**

Availability evidence comes from the [original endpoint probes](dataset_endpoint_probe_raw.json)
and the provider documentation linked below. Product catalogue coverage, working access,
and the coverage of individual local files are distinct. The
[local dataset provenance checklist](local_dataset_provenance_checklist.md) records the
extent and reuse limits of the files in the sibling project.

**Reachable** records an HTTP 200 response during the readiness checks. It does not
establish asset access or usable coverage. The prior limited G2 tests verified CDSE login and
HEAD access to one S2 asset and openEO login and job-list access. The
[current access record](../reports/pre_pilot_infrastructure_readiness_update.md#3-access-status--reused-g2-evidence-no-re-authentication)
distinguishes those outcomes, still-unverified entitlements and zero imagery downloaded.

See the [reference and licensing review](../reports/reference_dataset_and_licensing_review.md)
for current release, role and reuse evidence. Dataset selection, acquisition and project
redistribution require separate decisions.

### Task 39 — dated, non-Sentinel interpretation evidence (2026-12-27)

The [investigation register](task39_source_investigation.csv) records publishers, query or source URLs, dates, resolution, access and terms. [Native window receipts](task39_acquisition_manifest.json) record transfer ranges, original unsigned URLs and SHA-256 digests for 160 native band windows and 37 metadata/browse files. The [scene inventory](../../outputs/reference/PILOT-OBU-2018-TASK39/scene_inventory.csv) separates imagery from QA-only, off-window and rejected views. All are **pilot extracts**.

| Source | Local acquisition and role | Limit |
|---|---|---|
| INPE CBERS-4 L2, CC BY 4.0 | 5 m PAN and 10 m green/red/NIR on 20 March and 14 October 2018; 20 m MUX on 20 August and 14 October. The XML viewing dates precede reception by one day. | March PAN products were translated independently against Landsat for visual review. Wet CBERS views rejected for obscuration or saturation. No sub-3 m imagery obtained. |
| USGS Landsat 7/8, public domain | 46 Collection 2 QA windows at WRS 188/056, 15 Level 2 multispectral subsets, four historical Collection 1 pan subsets at 15 m. | Only 87/150 initial centres have a passing Tier 1 observation in both windows. QA flags, resolution and scan gaps limit pixel interpretation. |
| JAXA/EORC PALSAR-2 v200 | 25 m HH/HV, acquisition date and mask. Centre dates 1 or 29 August 2018. Ownership retained by JAXA; acknowledge results; raw data local. | L-band texture is context. It does not establish saturation or ecosystem type. |
| OpenStreetMap via Overpass, ODbL 1.0 | Historical Cross River bank and line snapshots plus access/road context near OBU. © OpenStreetMap contributors. | Snapshot dates are not capture dates. Used for connectivity checks and enrichment only. |

The [Task 39 report](../reports/task39_reference_acquisition_and_interpretation.md) records unsuccessful VHR, aerial, hydrological and field searches as well as the acquired assets. The [blind hand-off](../../outputs/reference/PILOT-OBU-2018-TASK39/blind/) is distinct from the coordinator's 150-site image readings. No source is automatically promoted to reference truth.

### Task 38 acquisition update — 2026-12-26 to 2026-12-27

The [source inventory](../../outputs/tables/PILOT-OBU-2018-TASK38/source_inventory.csv) and
[manifest](task38_source_manifest.json) record **11 actual public acquisitions** (eight spatial
assets and three technical PDFs, 1,288,128,626 bytes), including direct URLs, UTC dates,
versions, licence qualifications, sizes, SHA-256 and provider MD5 checks. The [Task 38 report](../reports/task38_reference_data_acquisition_and_obu_mapping.md)
and [coverage table](../../outputs/tables/PILOT-OBU-2018-TASK38/national_coverage_matrix.csv)
distinguish national inventory extent from OBU intersections. This update supersedes earlier
metadata-only status for the listed versions. Original files are local under `data/raw/task38/`.

| Acquired product | Extent and use | Licence / limitations |
|---|---|---|
| [geoBoundaries gbOpen](https://www.geoboundaries.org/) NGA ADM0/ADM1, GRID3 2022, build 2026-11-02 | Nigeria and 37 administrative features. OBU crosses Cross River and Ebonyi. | CC BY 4.0. Administrative and clip geometry. |
| [HydroATLAS v1.0 Nigeria](https://data.humdata.org/dataset/hydroatlas-nga) LakeATLAS, RiverATLAS, BasinATLAS + technical document v1.0.1 | 710 lake polygons, 59,914 reaches and 7,142 level-12 sub-basins nationally. OBU: 0, 28 and 5 respectively. | CC BY 4.0 collective database; attribute-level CC BY 4.0 or ODbL 1.0 (§4.1). Generalised static geometry. |
| [Global Dam Watch v1.0](https://doi.org/10.6084/m9.figshare.25988293.v1) file geodatabase + PDF | Global. Nigeria `COUNTRY`: 102 barriers and 94 reservoirs; 0/0 intersect OBU. | Database CC BY 4.0. Small unrecorded works may exist. This product incorporates data from the GDW database © Global Dam Watch (2024). |
| [GLWD v2.0](https://doi.org/10.6084/m9.figshare.28519994.v1) combined GeoTIFFs + PDF | Global 15 arc-second static composite, c. 1984–2020. Wetland context; `main_class` ranks only wetland components. | Database CC BY 4.0. A code's footprint is not the area of that wetland type. No Ramsar designation inference. |
| [ESA WorldCover 2021 v200](https://doi.org/10.5281/zenodo.7254221) | Tile N06E006 covers OBU. 16 further tiles would be needed for national land-cover context. | CC BY 4.0. Sentinel-1/2-derived comparison only. © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. |

The three documents are source-method references; the GDW/GLWD database terms do not establish
a separate licence for their PDFs. Direct Ramsar RSIS access returned HTTP 403 on 2026-12-26.
No site geometry was acquired. No source intersection was accepted as an ecosystem label.

---

## 1. Precipitation / hydroclimate

| Dataset | Product | Resolution | Coverage | Access (this run) | Notes |
|---|---|---|---|---|---|
| CHIRPS v2.0 / v3.0 | UCSB Climate Hazards Center: [v2](https://www.chc.ucsb.edu/data/chirps), [v3](https://www.chc.ucsb.edu/data/chirps3) | 0.05° standard grid; v2 also has a 0.25° daily distribution | 1981 onward, 50°S–50°N (v2), 60°S–60°N (v3); both cover Nigeria in 2018–2025 | Provider metadata and v3 monthly indexes verified | Final v3 monthly at 0.05° is recommended, not yet selected. Keep one version and aggregation for all years. |
| ERA5-Land | [CDS hourly](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land) and [monthly means](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-monthly-means) | 0.1° distribution grid | 1950 onward; global land | **Catalogue reachable (200)**; authenticated access untested | Reanalysis covariates. Confirm the precipitation accumulation and monthly aggregation convention before use. |
| CHIRPS local copies | `flood cross river/data/raw/chirps/` and `rainfall/` | 0.05° annual; 0.25° daily | 2016 annual GeoTIFF; daily NetCDF files for 2020, 2024, 2025; all have footprints encompassing Nigeria | Local; partial set | The 2016 file is outside the study window. The three daily files do not make a complete 2018–2025 series. |
| ERA5-Land local copies | `flood cross river/data/raw/era5hourly/` and `wapor/` | 0.1°; hourly and monthly | Selected Benue-area hourly months, 2015–2025; Benue-area monthly means for 2020–2024 | Local; **regional only** | Both are Benue-area extracts. See the provenance checklist for dates and bounds. |
| GloFAS local river discharge | `flood cross river/data/raw/glofas/` via [CEMS/EWDS](https://ewds.climate.copernicus.eu/datasets/cems-glofas-historical) | 0.05°, daily | Benue bounding box; 2015, 2020–2022, 2024–2025 files | Local; **regional only** | Modelled discharge; 2018, 2019, and 2023 are absent from the workspace. |

## 2. Surface water / wetlands

| Dataset | Product | Resolution | Coverage | Access (this run) | Notes |
|---|---|---|---|---|---|
| JRC Global Surface Water v1.4 (deprecated) | [JRC data access and release notes](https://global-surface-water.appspot.com/download) | Nominal 30 m | **Historical Yearly History: 1984–2021** | **Catalogue reachable (200)** | Landsat Collection 1 era; no annual observations after 2021 in v1.4. |
| JRC Global Surface Water v1.5 | [JRC data access and release notes](https://global-surface-water.appspot.com/download) | Nominal 30 m | **Updated historical product: 1984–2024** | **Catalogue reachable (200)** | Separate 2022–2024 history assets use Landsat Collection 2. Long-period summaries cover 1984–2024. **No JRC annual observation for 2025.** Use v1.5 for separate open-water comparison only. |
| JRC local tiles | `flood cross river/data/raw/surfacewater/` | Nominal 30 m | v1.3 Occurrence through 2020; 2020 Seasonality; partial tiles | Local | Earlier release and regional coverage at best. The seasonality file's header footprint differs from the prior manifest; see the provenance checklist. |
| Dynamic World | [Project site](https://dynamicworld.app/) and [data catalogue](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1) | 10 m; per-scene class predictions and probabilities | 27 June 2015 onward; coverage follows eligible Sentinel-2 scenes | **Project site reachable (200)** | Comparison layer only; Dynamic World is **not ground truth** or independent validation for a Sentinel-based map. |
| HydroLAKES | [HydroLAKES](https://www.hydrosheds.org/products/hydrolakes) | Vector lake polygons; source inventory threshold 10 ha (0.1 km²) | Static | **Product page reachable (200)** | Context for larger lakes and reservoirs. |
| HydroRIVERS / HydroSHEDS | [HydroRIVERS](https://www.hydrosheds.org/products/hydrorivers) and [HydroSHEDS](https://www.hydrosheds.org/) | HydroRIVERS vectors derived from 15 arc-second grid; HydroSHEDS core available at 3 arc seconds | Static | Product documentation available | An Africa v1.0 geodatabase directory exists locally; it did not open in the metadata check. Verify completeness before reuse. |
| GLWD v2 (2025) | figshare DOI 10.6084/m9.figshare.28519994 (from matrix S11) | 15 arc-sec fractional | ~1984–2020 static | Combined classes and technical PDF verified in Task 38 | Reference typology only; static map — cannot serve change detection. |
| Ramsar RSIS | [Ramsar Sites Information Service](https://rsis.ramsar.org/) | Site records and designation boundaries | Current records; designation dates vary | Prior 418; Task 38 direct access **403** | No licensed geometry obtained. Site designation is not an annual water observation. |

### Interpreting JRC across the Landsat transition

- **Asset selection.** The JRC release notes distinguish the stand-alone 2022–2024
  Seasonality, Monthly History and Yearly History assets from summaries such as
  Occurrence and Transitions that aggregate 1984–2024. JRC also recomputed
  Seasonality and the derived Yearly History for **2016–2021 using Collection 1** to
  correct occasional overestimation of seasonal water. For project-year annual
  comparisons, use the documented revised v1.5 Yearly History for 2018–2021 and
  the separate v1.5 Yearly History for 2022–2024. If a longer **JRC-only** history is
  needed, assemble the documented historical and extension assets for the layer
  in question, preserving its collection and processing version for each year.
- **Comparability.** [Landsat Collection 2 calibration and processing updates](https://www.usgs.gov/landsat-missions/landsat-collection-2)
  and JRC's 2016–2021 reprocessing can affect water detection. JRC documents a spatially
  variable co-registration offset at the Collection 1/2 transition, typically
  subpixel but reaching or exceeding one 30 m pixel in some Landsat path/rows.
  Shifts can create apparent gains and losses along shorelines or narrow channels
  and affect patch or area estimates. A common grid alone cannot eliminate these
  effects. The magnitude and direction of any discontinuity in Nigeria have not
  been measured. JRC also flags a downward Monthly Recurrence bias where observations
  are sparse and documents the November 2026 fix to out-of-range Occurrence values.
  If needed, record the corrected Occurrence asset version separately.
- **Comparison protocol.** Compare mapped **open surface water** for the 2018–2024
  overlap on a common spatial support (e.g. a 30 m comparison grid), with compatible
  water definitions, calendar/season windows and valid-observation masks. Keep
  `no observation` distinct from `non-water`. Record asset IDs, dates and Landsat
  collection; report agreement for 2018–2021 and 2022–2024 separately and check
  sensitivity around 2021/2022 and narrow water features. JRC does not validate the
  full freshwater ecosystem typology, and 2025 has no JRC counterpart.

**Primary series:** use the approved unified Sentinel-1/Sentinel-2 direction across all Nigeria
for **2018–2025** with one classification framework across seasons. The [Task 11 methodology
proposal](../reports/unified_optical_sar_methodology_proposal.md) documents implementation and
missing-observation choices still to be approved. JRC remains a separate comparison dataset;
it supplies no years, pixels or gap fills to the primary series.

## 3. Land cover

| Dataset | Product | Resolution | Coverage | Access (this run) | Notes |
|---|---|---|---|---|---|
| ESA WorldCover | [ESA WorldCover data access](https://esa-worldcover.org/en/data-access) (2020 v100, 2021 v200) | 10 m (S1+S2) | **2020 and 2021 only** | **Reachable (200)** for site and S3 bucket | Comparison at two epochs. ESA notes that differences reflect both actual change and the change of algorithm. |
| Esri/Impact Observatory Land Cover | [ArcGIS Living Atlas item](https://www.arcgis.com/home/item.html?id=cfcb7609de5f478eb7666240902d4d3d) | 10 m | Annual 2017–2025 in current product metadata | Public item metadata checked | Candidate comparison only; Sentinel-2-derived, not independent reference. Separate terms apply to source data and hosted service. |
| Copernicus LCM tile (local) | `flood cross river/data/raw/landcover/LCFM_LCM-10_V100_2020_N06E006_MAP.tif` | Nominal 10 m | One 2020 tile, 6–9°E and 6–9°N | Local | Regional comparison candidate; distinct from ESA WorldCover. |

## 4. Terrain / hydrography enablers

| Dataset | Product | Resolution | Access (this run) | Notes |
|---|---|---|---|---|
| Copernicus DEM 30 m | [Copernicus DEM](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) | 30 m (GLO-30) | **Public bucket reachable (200)** | The local ZIPs cover part of the Benue region; the 90 m conditioned DEM and D8 derivatives cover the sibling project's Benue context only. |
| HydroSHEDS flow | See above | 3 arc seconds | Product documentation available | Static hydrography context. Confirm product coverage and topology for the intended use. |

## 5. Population / anthropogenic pressure

| Dataset | Product | Coverage | Access (this run) | Notes |
|---|---|---|---|---|
| WorldPop | [Global2 R2025A v1 country 100 m catalogue](https://hub.worldpop.org/geodata/listing?id=135) | Single release of constrained Nigeria annual estimates covers 2018–2025 | Product listing reachable; CC BY 4.0 | Candidate population pressure covariate. Verify exact annual items if selected; the prior sibling manifest's 2025 grid is not in this workspace copy. |
| Groundwater points (local) | `flood cross river/data/raw/groundwater/Water_points_in_Nigeria_*` | Documented incomplete point inventory | Local | Supplementary context only after confirming survey vintage and licence. No national completeness assumption. |
| Admin boundaries (local) | `geoboundaries_Nigeria_ADM1.geojson` and `grid3_operational_wards_v4_makurdi.geojson` | National ADM1; Makurdi LGA only, respectively | Local | ADM1 is a candidate for national reporting after boundary checks. The ward extract is regional and operational. |

## 6. Copernicus data access (summary of API probes)

See the [API readiness note](../api/copernicus_api_readiness.md) for the original anonymous
probes and the [access record](../reports/pre_pilot_infrastructure_readiness_update.md) for
the later limited G2 evidence.

- **OData product search (unauthenticated):** `catalogue.dataspace.copernicus.eu/odata/v1/Products`
  returned HTTP 200 with `$count=true` for three test years. Counts intersect the screening rectangle
  (2.68–14.68°E, 4.27–13.86°N): Sentinel-2 L2A — 19,907 (2018), 20,704 (2024),
  27,839 (2025); Sentinel-1 IW GRD — 2,090 (2018), 2,086 (2024), 2,256 (2025).
  These are product counts, not evidence of year-by-year usable national coverage.
- **STAC:** `stac.dataspace.copernicus.eu/v1/` — HTTP 200, 443 collections paginated;
  June 2024 searches for `sentinel-2-l2a` and `sentinel-1-grd` returned metadata items.
- **Token endpoint:** returns 401 `invalid_client` without credentials — credentials were
  never read, printed or stored.
- **openEO:** `openeo.dataspace.copernicus.eu/openeo/1.2/` — API 1.2.0, 138 collections
  including `SENTINEL2_L2A`, `SENTINEL1_GRD`, `ESA_WORLDCOVER_10M_2020_V1`,
  `ESA_WORLDCOVER_10M_2021_V2`, `COPERNICUS_30`, `CLMS_LC_GLOBAL_100M_YEARLY_V3`;
  account/processing requires login.
- **Sentinel Hub:** `/api/v1/process` — 401 Bearer token required.
- **CDS:** ERA5-Land catalogue reachable; authenticated access untested.
- **Task 25 OBU wet-season re-check (2026-12-19, anonymous STAC only):** the recorded
  Task 19 candidate set for `PILOT-OBU-2018-WET` (window 2018-07-01..2018-10-31, OBU AOI)
  was re-queried and returned **identical item-ID sets** — 23 Sentinel-1 IW GRD ascending
  R030 candidates and 23 Sentinel-2 L2A T32NMM candidates
  ([inventory](task25_PILOT-OBU-2018-WET_candidate_inventory.json)). All required assets
  are listed for every candidate. **Local verification: 0 downloaded, 0 verified**; no
  scene is assumed present. **0 Sentinel-2 scenes meet the <= 40 % cloud planning limit**
  (lowest 57.97 %, 2018-10-27, evidence fallback only). The vetted 11-product shortlist
  (10 S1 core looks + 1 S2 fallback) is recorded in the
  [manual-download register](task25_PILOT-OBU-2018-WET_manual_download_register.md) for
  **manual researcher download**; no automatic download, no authenticated call and no
  openEO job was made in Task 25. Local verification/ingestion is
  `python -m pilot.acquisition.manual_ingest --verify|--stage`; reference-sample
  collection is specified in
  [the workflow](../reports/task25_reference_sample_collection_workflow.md) with a
  header-only [template](task25_reference_register_template.csv).

---

## 7. Temporal-coverage verdicts (critical for 2018–2025)

| Variable | Verdict | Evidence |
|---|---|---|
| Primary annual freshwater series 2018–2025 | Consistent Sentinel-based methodology for all years. Verify valid observations by tile, year and season under the national boundary before production. | Round-8 metadata spot checks; [decision log](../reports/decision_log.md) |
| JRC Yearly History 2018–2021 | Comparison using the corrected, Collection 1-based v1.5 annual history assets for these years. | JRC release notes |
| JRC Yearly History 2022–2024 | Comparison using the Collection 2-based v1.5 extension. Assess agreement separately from the historical epoch. | JRC release notes |
| JRC Yearly History 2025 | No corresponding annual observation in the documented release. | JRC release notes |
| WorldCover 2018–2025 | Comparison at 2020 and 2021 only. Keep independent reference observations separate. | ESA data access |
| CHIRPS and ERA5-Land 2018–2025 | Provider periods encompass the window. Local CHIRPS years are incomplete; local ERA5-Land is regional. Exact product/coverage checks remain for acquisition. | Provider catalogues and local checklist |
| River network / basins | Static national context is possible from suitable regional or global products; local GDB usability remains unconfirmed. | HydroSHEDS documentation and local checklist |
