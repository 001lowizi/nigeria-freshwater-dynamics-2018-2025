# Reference Dataset and Licensing Review

**Project:** Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland
Freshwater Ecosystems in Nigeria (2018–2025)

**Review:** Task 11, 2026-12-11 · **Public metadata, research and terms only. No datasets acquired.**

**Evidence key:** **[V] Verified evidence** · **[I] Scientific interpretation** ·
**[R] Recommended approach** · **[U] Unresolved limitation** · **[A] Researcher approval required**.
Official and scholarly links in this review were checked or consulted through the cited project
records on **2026-12-11**; failed checks and prior evidence are identified where applicable.

## 1. V1 — Garba et al., southern Nigeria wetland data

- **[V] Identity and contents.** [Research Data Leeds](https://doi.org/10.5518/1314) links
  [Garba et al. (2023)](https://doi.org/10.1007/s11273-023-09919-2). The repository's
  [readme](https://archive.researchdata.leeds.ac.uk/1254/2/readme.txt) describes a 10 m wetland
  map and land-cover locations sourced from different literature/databases (spreadsheet and
  shapefile described). The paper mapped ~147,094 km² of southern Nigeria for 2018 using
  Sentinel-1 and Sentinel-2; the project assessment records 1,500 assembled controls, 900
  for training and 600 held out by the original authors. The archive was not opened.
- **[V] Reuse.** Leeds lists **CC BY 4.0**, “unless otherwise stated.” For material it covers,
  the [licence](https://creativecommons.org/licenses/by/4.0/) permits copying and sharing
  original material and making/sharing adaptations, including commercially, with appropriate
  credit, a licence link, indication of changes and preservation of notices as applicable.
  Cite the authors, University of Leeds and DOI; check for any item-level exceptions and rights
  of third-party inputs before republishing control points or derived material.
- **[I/R] Role.** **Restrict to regional 2018 comparison** after approval: compare compatible
  classes, observation windows and footprints in the south, and report disagreement separately.
  Both maps share Sentinel inputs; the points were assembled, are unaudited individually, and
  the authors' held-out set does not establish this study's independence. Do not include the
  map or points in a national independent error matrix, use 2018 to label later years, or
  transplant the reported 88% accuracy.
- **[U/A]** Asset-level lineage, class definitions, point dates/positional support, and any
  third-party rights exceptions need checking if material is later selected. The licence
  evidence is verified; **V1 stays open** for approval of the limited comparison, any future
  acquisition, and separately any release of original or adapted material.

## 2. V2 — Nigeria Hydrological Services Agency (NIHSA)

**[V]** The [NIHSA mandate](https://nihsa.gov.ng/) covers surface- and groundwater monitoring.
Its public [request page](https://nihsa.gov.ng/request-data) offers river levels and discharge
where held by station and period, and states that availability, timelines and fees depend on the
request. The public [publications directory](https://nihsa.gov.ng/publications) and flood-outlook
links establish an information route; they did not expose a confirmed, continuous 2018–2025
station archive or an event-scale inundation-footprint inventory in this review.

**[I/R]** Gauges can anchor event timing and corroborate seasonal interpretation, particularly
for the humid south. Gauge readings are not 20 m inundation labels. Use dated surveyed or
independently observed flood extent/high-water marks only where provenance, registration and
class/date compatibility are established; keep forecast/annual outlook products as context.

**Draft request outline (for review; not submitted):**

| Request element | What to ask NIHSA to confirm or provide |
|---|---|
| Purpose and coverage | Academic comparison of remotely observed inland water and independently recorded hydrological conditions. Ask for the national station inventory by basin, including closed or relocated stations. Prioritise stations on and upstream/downstream of the Cross River at Obubra, Niger and Benue branches and the confluence at Lokoja, and Hadejia–Nguru/connected Yobe reaches. Ask about actual monitoring coverage rather than assume a station exists inside each AOI. |
| Time | **2018-01-01 to 2025-12-31**, daily series where available (native readings/event timestamps if needed for dated flood peaks); flag Jan–Mar and Jul–Oct for comparability, particularly humid-south wet 2018 and 2025. Ask for missing periods and observation time zone. |
| Variables | Observed stage (m with datum/reference), discharge (m³/s; measured vs rating-curve derived), timestamps, station IDs/names, coordinates/CRS, river/reach/basin, catchment area, sampling interval, quality and gap flags, rating-curve versions and changes, datum/relocation history, documented regulation/flow releases when held. |
| Independent event evidence | Observed inundation dates and reach linkage, survey/high-water marks with time and method, and any independently derived event footprints with mapping sources, scale, location accuracy and boundaries. Distinguish observations from forecasts, model estimates and Sentinel-derived maps. |
| Delivery and rights | Request station inventory/coverage first; then tabular station/time series formats and GIS format for authorised geometry with metadata, conditions, fees, lead time and any confidentiality. Request separately the terms for internal research, credited figures/aggregate statistics, adapted products and raw-data redistribution. |

**[U/A]** Exact station coverage, completeness, location/scale fit, independent event evidence,
fees and licence are unknown. **V2 remains open:** researcher to approve request scope,
authorised sender, acceptable costs and subsequent use terms before any submission. No NIHSA
contact was made.

## 3. V5 — Ramsar site records, boundaries and rights

- **[V] Records and official source.** The Convention's [Ramsar Sites Information Service
  (RSIS)](https://rsis.ramsar.org/) is the source for site numbers, names, RIS descriptions,
  designation dates, reported area and designation maps. The prior
  [Nigeria annotated-summary check](../datasets/national_coverage_matrix.md#a8--ramsar-sites-rsis)
  recorded 18 sites and 1,109,169 ha on 2026-12-11; those are designation records, not mapped
  wetland area for each year. Article 2(1) of the [Convention text via UN InforMEA](https://www.informea.org/en/treaties/ramsar/text)
  requires site boundaries to be precisely described and delimited on a map. A required
  designation map does not guarantee an authoritative downloadable GIS polygon.
- **[V/U] Polygon availability.** Direct [RSIS search](https://rsis.ramsar.org/ris-search/)
  and a [site record](https://rsis.ramsar.org/ris/1162) returned HTTP 418 in this review;
  the prior official summary was accessed as text only. The presence, geometry type, vintage
  and completeness of authoritative **vector polygons for the Nigerian sites are unverified**,
  as are RSIS dataset-level reuse terms. The UN Environment Programme and IUCN
  [Protected Planet WDPCA catalogue](https://www.protectedplanet.net/en/data/wdpca) is a
  possible coverage/provenance cross-check. Its [Nigeria profile](https://www.protectedplanet.net/en/country/NGA)
  reports a mix of polygon and point records across **all** protected areas, not a polygon
  inventory of the Ramsar subset. If considered, trace each record to the designated authority
  and verify the geometry and approval; its own
  [terms](https://www.protectedplanet.net/en/legal) restrict commercial use and redistribution
  and require visible attribution, version and access/source information for permitted display.
- **[I] Centroids are unsuitable.** The prior RSIS PDF text shows an implausible offset for
  Baturiya Wetland (57°08′41″N, 16°23′41″E). Transcription/export error or a map record issue
  remains unresolved. Even a correct centroid says nothing about boundary extent, shoreline,
  polygon intersection or annual inundation. Do not buffer a coordinate or infer an AOI/site
  overlap from a designation or from the OSM wetland relation near Nguru.
- **[R/A]** Use site IDs and cited narrative as contextual information. Make Ramsar a
  **designation/context or sampling stratum only** if researcher-approved authority, geometry
  and terms are verified. Record site ID, source authority, effective date, CRS, geometry type,
  precision and designation/updated-boundary vintage; distinguish 2018 designations from later
  ones where the interpretation depends on timing. Cite the Convention/RSIS and each approved
  geometry's credited provider/date. Until source-specific permissions are confirmed, do not
  publish the boundary files, derived geometry or bulk extracted tables. **V5 remains open.**
  No geometry was acquired and no authority was contacted.

## 4. Supporting datasets — exact role, version and terms

Use this table with the [coverage matrix](../datasets/national_coverage_matrix.md) and
[local provenance checklist](../datasets/local_dataset_provenance_checklist.md). The official
products below have national or wider coverage where indicated. Several local Benue/Makurdi files
are partial regional subsets and cannot substitute. Unless expressly identified as an approved
design decision, each proposed role and source requires adoption and any acquisition/release
decision from the researcher. Acronyms and resolutions refer to provider grids; coarser
covariates do not gain information when mapped alongside 20 m water states.
The [CHIRPS v3 methods paper](https://doi.org/10.1038/s41597-026-07096-4), cited by the provider,
describes the rainfall reconstruction. CHIRPS, ERA5-Land and GloFAS represent related climate and
hydrology; review shared forcing and correlated covariates before fitting pressure associations.

| Dataset & official source **[V]** | Coverage, resolution, variables and version **[V]** | Licence and distribution **[V/U]** | Interpretation, role and remaining checks **[I/R/U]** |
|---|---|---|---|
| **CHIRPS**, UC Santa Barbara Climate Hazards Center: [v3](https://www.chc.ucsb.edu/data/chirps3), [v3 DOI](https://doi.org/10.15780/G2JQ0P), [v2](https://www.chc.ucsb.edu/data/chirps) | v3 quasi-global land 60°S–60°N, 0.05°, 1981–near present; rainfall from satellite plus stations, pentad/monthly basis. Prior indexes show final monthly/annual products for all eight years. v2 covers Nigeria at 0.05° and ends after December 2026; legacy local copies are incomplete. | CHC's v3 page states both a public-domain waiver to the extent possible and CC BY 4.0. Follow the published CC BY credit, release/DOI, access date and modification notice for reused/derived material. The v2 page states a public-domain waiver; cite its provider and version if used. Check terms of the exact distribution. | Prefer **v3 final 0.05° monthly** across 2018–2025; sum matched months for seasonal rainfall and calculate anomalies against one predeclared same-version baseline. Use monthly rather than switching between two disaggregated daily variants. CHIRPS vs ERA5-Land precipitation is a sensitivity comparison. Researcher must choose version, temporal aggregation, baseline and release. |
| **ERA5-Land**, C3S/ECMWF CDS: [hourly](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land), [monthly catalogue](https://cds.climate.copernicus.eu/api/catalogue/v1/collections/reanalysis-era5-land-monthly-means) | Global land, **1950–present**; ~9 km native, CDS 0.1°. Choose one final stream: temperature, soil moisture (specified layers), runoff or evaporation if justified; total precipitation as cross-check. Keep same product type, variable units and aggregation all years. Hourly and monthly DOIs differ (hourly `10.24381/cds.e2161bac`; monthly `10.24381/cds.68d2bb30`). | CDS lists **CC BY 4.0**. Credit Copernicus Climate Change Service and ECMWF, DOI/access date and modifications; the licence permits sharing/adaptation subject to its terms. Check delivery route terms for any WEkEO copy; CDS authenticated access is untested. | Hydroclimate covariates at basin/native support. Confirm accumulation vs monthly-mean daily totals and conversion (m vs mm, times/day counts and evaporation sign where relevant); do not publish rainfall estimates as gauges. Select variables to minimise redundancy and document reanalysis limitations. |
| **GloFAS historical**, CEMS/JRC, hosted by ECMWF EWDS: [product](https://ewds.climate.copernicus.eu/datasets/cems-glofas-historical), [catalogue metadata](https://ewds.climate.copernicus.eu/api/catalogue/v1/collections/cems-glofas-historical) | Global modelled daily (24-hour mean) river discharge (m³/s), runoff, root-zone wetness and static upstream area/drainage at 0.05° for v4.0/v5.0. Consolidated v5.0 from 1980; v4.0 from 1979; either spans 2018–2025. Archive and reanalysis-driven, not a station record. | **[CEMS-FLOODS rev. 1](https://ewds.climate.copernicus.eu/licences/cems-floods)** was read. It permits reproduction, distribution, public communication, adaptation and combination for covered data subject to terms; some designated data have access restrictions. Public original uses “Generated using Copernicus Emergency Management Service information [Year]”; adaptations use “Contains modified Copernicus Emergency Management Service information [Year]” or similar. Not an official flood warning. Exact asset and authenticated EWDS access unverified. | Prefer consolidated **v5.0** uniformly if selected; keep v4.0 comparisons separate. Use reach/basin-scale flow percentiles and anomalies, with drainage and calibration checks; not pixel-level validation. Do not splice intermediate, forecast or older regional products. |
| **WorldPop Global2**, University of Southampton: [R2025A v1 country 100 m catalogue](https://hub.worldpop.org/geodata/listing?id=135), [product selection guide](https://www.worldpop.org/choosing-the-right-worldpop-population-data-for-you/) | Annual 2015–2030 country estimates, 100 m suite. Prior metadata checks locate constrained Nigeria counts for each year 2018–2025 in one release. Modelled inhabitants per cell, not a new census each year. | The provider's **product listing** explicitly says **CC BY 4.0**. Cite WorldPop, institution, exact R2025A v1 data item and vintage, licence and changes. Sharing and adaptations permitted subject to terms. Retain the specific item citation/terms at acquisition. | Pressure/exposure proxy only. Choose one constrained family and aggregate population counts conservatively to basins without double counting or interpolating counts as densities. Document settlement-mask and upstream-model uncertainty; do not infer condition or causation. |
| **HydroSHEDS v1 / HydroRIVERS v1.0 / HydroBASINS**, [core](https://www.hydrosheds.org/products/hydrosheds), [rivers](https://www.hydrosheds.org/products/hydrorivers), [basins](https://www.hydrosheds.org/products/hydrobasins) | Static terrain/flow and network context for Nigeria; core flow direction/accumulation at 3 or 15 arc seconds where specified; product vectors derived from 15 arc-second core data. River links/reaches and upstream topology; select one basin level for analysis. | Provider states free scientific, educational and commercial use for these three products under the HydroSHEDS v1 agreement. Cite product/authors and version. Confirm detailed restrictions for redistributing original/derived data in the [technical/licence documentation](https://data.hydrosheds.org/file/technical-documentation/HydroSHEDS_TechDoc_v1_4.pdf) before release; do not assume CC BY for these products. | Use as basin/network context and sampling aid, with consistent versions. Not annual truth or a hard mask for small streams. Recheck local HydroRIVERS integrity, river order/coverage, basin outlets and analysis scale. |
| **HydroLAKES v1.0**, [HydroSHEDS product](https://www.hydrosheds.org/products/hydrolakes) | Global static vectors for lakes/reservoirs ≥10 ha; lake areas and hydrological connectivity where provided; no annual record. | Product **CC BY 4.0**. Credit authors/source and version, link licence and mark modifications for reuse or derivatives. | Larger waterbody context, no gap filling or absence inference below inventory threshold. Confirm alignment with classes and reference date. |
| **Copernicus DEM GLO-30 / GLO-90**, [CDSE product](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM), [public distribution information](https://registry.opendata.aws/copernicus-dem/) | Global static TanDEM-X/WorldDEM-derived **surface** model; nominal 30 m / 90 m (1 and 3 arc seconds north–south, respectively). Elevation and ancillary quality data; slope can be derived. Earlier checks spot-tested three Nigerian tiles. | Public GLO-30 and GLO-90 governed by the dedicated [Copernicus DEM terms](https://dataspace.copernicus.eu/sites/default/files/media/files/2025-06/copernicus_contributing_mission_data_access_v2_cop_dem_licenses.pdf); CDSE gives DOI `10.5270/ESA-c5d3d65` for citation and prescribes original and modified data notices (see below). Check edition/route-specific conditions for release. | Candidate single-vintage GLO-30 for SAR geometry/context; document vertical datum, resampling, water flattening, source gaps and exact tile coverage before selection. Benue-only local DEM/routing derivatives are not a national substitute. |
| **RSIS Ramsar designations**, [Convention RSIS](https://rsis.ramsar.org/) | Nigeria site records; spatial support is a designation boundary, not a nominal raster resolution. Static records with different designation/update dates, not 2018–2025 observations. | **Unverified** for RSIS geometry and bulk extracts, with separate conditions for alternate providers; see §3. | Conditional stratification or context; no area overlays before authoritative geometry and terms are verified. |

**[V] Copernicus DEM attribution.** CDSE gives the GLO-30 original-data public communication
notice: “© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under
COPERNICUS by the European Union and ESA; all rights reserved”. For adapted data the notice
starts “produced using Copernicus WorldDEM-30” or “produced using Copernicus WorldDEM-90”, as
applicable, followed by that credit. Record the exact notice with the selected edition.

### 4.1 Other documented context, comparison and local sources

| Provider and source **[V]** | Coverage, resolution, time and variables **[V/U]** | Use, terms and remaining issue **[R/U]** |
|---|---|---|
| EU JRC/Google [Global Surface Water v1.5](https://global-surface-water.appspot.com/download) | Near-global Landsat, nominal 30 m, open-water history/seasonality/occurrence. Use v1.5 corrected historical Collection 1 years 2018–2021 and Collection 2 extension 2022–2024; 2025 absent. | Approved separate comparison. Provider free use with dataset and product-paper acknowledgement; credit JRC/Google and applicable assets. Verify version and support/alignment and record release decision. Do not substitute older partial local versions or treat the cross-collection comparison as uniform accuracy truth. |
| Google/National Geographic Society/WRI [Dynamic World V1](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1); ESA [WorldCover](https://esa-worldcover.org/en/data-access) | Near-global 10 m Sentinel-derived class/probability comparison (Dynamic World eligible scenes since 2015); global 10 m v100 (2020) and v200 (2021) WorldCover land cover only, algorithms differ. | Both list CC BY 4.0 with provider-specific requested attribution and citation; disclose modifications. Comparison only; neither is independent for fusion, and WorldCover differences are not annual change. Confirm exact items and how mixed/flooded classes are crosswalked before use. |
| USGS [Landsat 8/9 Collection 2 Level-2](https://www.usgs.gov/landsat-missions/landsat-collection-2-level-2-science-products) | Global 30 m reflectance from Landsat 8 through the study and Landsat 9 in later years; use consistent Collection 2 processing, QA and offsets. | USGS lists no restriction on Landsat-product use and provides DOI citation/credit. Candidate independent **interpretation**, only with compatible support, dates and clear pixels; no authorisation to acquire. See [V4 design](independent_validation_design_proposal.md). |
| HydroSHEDS [GLWD v2](https://www.hydrosheds.org/products/glwd); [Lehner et al. (2025)](https://doi.org/10.5194/essd-17-2277-2025) | Global, 15 arc seconds (~500 m at equator), fractional water/wetland types; synthesises ~1984–2020 in a single static source. | CC BY 4.0 with product citation, licence and modifications. Typology/context, not an annual series or independent source for Sentinel classifications. |
| [geoBoundaries pinned ADM1 metadata](https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/9469f09/releaseData/gbOpen/NGA/ADM1/geoBoundaries-NGA-ADM1-metaData.json) / GRID3; [HDX Nigeria COD-AB](https://data.humdata.org/dataset/cod-ab-nga) | Static vector states (geoBoundaries simplified 2022); COD-AB official-source alternative with ADM0–ADM3. These are boundaries, not ecological observations. | geoBoundaries CC BY 4.0, cite GRID3 and geoBoundaries. COD-AB metadata lists CC BY-IGO; confirm applicable wording, permitted release and exact geometry if selected. The current local file is approved for national containment only; precise state attribution, coastline and operational national mask validation remain separate. |
| eHealth Africa/Proxy Logics [GRID3 water points](https://www.arcgis.com/home/item.html?id=1506e7ea8d98413a80fd6788b70ad2a4) and CIESIN [GRID3 operational wards](https://www.arcgis.com/home/item.html?id=74cf76766bec4481aa03523e0e1fdddc) | Incomplete 2020 Nigeria point inventory (survey dates/accuracy uncertain) and v4.0 operational ward polygons (local Makurdi subset; legacy Benue geometry). No fixed pixel resolution or annual change series. | GRID3 water-point item permits use, distribution and adaptation with clear source credit. Ward vectors have CC BY-SA 4.0 conditions, including share-alike for distributed adaptations. Supplementary water-infrastructure/administrative context only; no national completeness or gazetted ward inference. Confirm dates, licensing and source files before any extraction. |
| EU JRC/CLMS [10 m land-cover collection](https://stac.dataspace.copernicus.eu/v1/collections/clms_lcm_global_10m_yearly_v1_cog) | Global 10 m land-cover collection, 2020 base with annual updates; local file is one 2020 regional tile. Cannot provide a consistent 2018–2025 series. | Candidate comparison only. Check applicable [CLMS data policy](https://land.copernicus.eu/en/data-policy) and exact item/WEkEO terms; CDSE metadata says `other`, policy page not readable in this check. |
| Esri/Impact Observatory [Sentinel-2 land-use/land-cover time series](https://www.arcgis.com/home/item.html?id=cfcb7609de5f478eb7666240902d4d3d) | Global annual 10 m categorical land cover, nine classes, 2017–2025. The listed series covers 2018–2025; pin a single catalogue vintage and check exact years/semantics if selected. | Source land-cover data are CC BY 4.0; cite Esri and Impact Observatory, preserve terms and modifications. The hosted service has separate Esri terms. Candidate comparison only (shared Sentinel-2 sensor); confirm the exact download and release conditions separately. |

## 5. Publication and approvals

**[R]** Keep an asset-level record: official source and DOI/item ID, version, date, geographic
and temporal support, role, terms revision, required credit, modification statement, separate
rights for internal research and for original/derivative publication, and the researcher's
release decision. CC BY 4.0 often permits sharing with conditions; a public catalogue page,
an unread dataset or a modelled covariate is not evidence of project approval or quality.
For output tables/maps cross-check all input obligations including share-alike and restricted
components, and prefer a citation and processing metadata to shipping source copies unless release
is approved. For pressure analyses retain native/coarser sample support and report associations.

**[U/A]** Researcher decisions remain open on V1 comparison, V2 request, V5 polygon path and
terms, adopted releases/variables and each original or derivative product proposed for release.
The [approval register §5](researcher_approval_register.md#5-supporting-dataset-decision-register)
records current licence evidence; it grants no dataset acquisition or project redistribution.
