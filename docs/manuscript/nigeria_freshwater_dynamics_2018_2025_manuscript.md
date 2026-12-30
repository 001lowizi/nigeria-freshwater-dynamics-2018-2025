# Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland Freshwater Ecosystems in Nigeria (2018–2025)

**First research manuscript: national study design and exploratory Obubra (OBU) 2018 pilot**

**Draft status:** Complete first draft (Task 43), 30 December 2026. Internal scientific review draft. Not validated for submission: **0 independently accepted references and 0 independent validation sites**. No national classification, national reference set, 2018–2025 time series or causal pressure attribution was produced.

**Companion records:** [claim–evidence ledger](claim_evidence_ledger.csv) · [figure and table register](figure_table_register.csv) · [scientific readiness and manuscript gate](../reports/task43_final_scientific_readiness_and_manuscript_gate.md) · [Task 38](../reports/task38_reference_data_acquisition_and_obu_mapping.md) · [Task 39](../reports/task39_reference_acquisition_and_interpretation.md) · [Task 41](../reports/task41_exploratory_model_training.md) · [Task 42](../reports/task42_remaining_class_models.md)

---

## Abstract

Inland freshwater ecosystems sustain water supply, agriculture, fisheries and biodiversity in Nigeria, yet their extent, seasonal behaviour and exposure to environmental pressures remain poorly constrained by consistent, independently validated observations. The national project *Spatiotemporal Dynamics, Classification and Environmental Pressures of Inland Freshwater Ecosystems in Nigeria (2018–2025)* was designed to address that gap through a six-class inland freshwater ecosystem typology and a multi-year, national analysis. Here we report the study design and the first bounded pilot for the Obubra (OBU) cell (100.31 km²) in Cross River and Ebonyi states, using two 2018 Sentinel-1 and Sentinel-2 observation windows and publicly available context layers. **The national 2018–2025 objectives were not executed**: no national classification, national reference set, multi-year time series or environmental-pressure attribution exists. At OBU, **0 independently accepted references and 0 independent validation sites** were obtained; the authoritative public reference release therefore remains unlabelled. A descriptive Sentinel-1 VV threshold diagnostic (< −17.0 dB) identified water signatures in 18,643 pixels in the dry window and 21,803 in the wet window (7.42% and 8.68% of the 251,275-pixel grid), a net difference of +3,160 pixels whose sign reversed at −16 dB and which cannot be attributed to environmental change. From 126 provisional, AI-assisted labels, an exploratory random-forest baseline for class 1 (rivers and streams) produced 28/28 agreement with provisional labels in a spatially separated holdout; this is a label-agreement check, not accuracy. Weak-label exploratory models for class 4 (freshwater marshes) and class 6 (seasonally inundated floodplains) produced weak holdout agreement of 168/174 (96.55%) and 119/123 (96.75%), used only as label consistency diagnostics, not accuracy. Classes 2 (natural lakes and ponds), 3 (reservoirs and artificial impoundments) and 5 (freshwater swamps and vegetated wetlands) were not modelled because class-specific evidence was absent. In a conflict-handled combined exploratory map, 5,844 pixels remained unresolved model conflicts and 5,741 represented candidate evidence only for the unfitted classes. Wet-season optical support covered 22.22% of the grid and 0 pixels met the optical support floor; stored wet indices were physically invalid and repaired indices covered only 4.78–10.57%. Dry and wet Sentinel-1 radar had been processed through different terrain-correction chains and were not combined. The pilot demonstrates a reproducible, gated pipeline, reveals where the evidence base fails and defines the reference, seasonal, processing and sampling requirements for the national 2018–2025 assessment. Its outputs must not be read as a validated freshwater ecosystem map, an unbiased area estimate, a measure of water permanence or hydroperiod, or evidence of causal environmental pressure.

**Keywords:** inland freshwater ecosystems; Nigeria; wetlands; rivers and streams; floodplains; Sentinel-1; Sentinel-2; reference sampling; exploratory classification; reproducibility

---

## 1. Introduction

### 1.1 Inland freshwater ecosystems in Nigeria: significance and evidence needs

Inland freshwater ecosystems are among the most ecologically and socio-economically important components of Nigerian landscapes. They include rivers and streams, natural lakes and ponds, reservoirs and other impoundments, freshwater marshes, freshwater swamps and vegetated wetlands, and seasonally inundated floodplains. They regulate hydrology, store carbon, sustain fisheries and agriculture, and provide habitat for freshwater biota. Their condition is also entangled with land-use change: wetland areas are converted or degraded as cropland and settlements expand, and riparian corridors are modified by deforestation and other land uses.

National-scale evidence is, however, fragmented. Garba et al. (2023) mapped wetlands at 10 m resolution across southern Nigeria (147,094 km²) using Sentinel-1 and Sentinel-2 imagery with 1,500 control points and reported 29,924 km² of swamps, marshes, mangroves and shallow-water wetlands (with a 2% uncertainty estimate of 460 km²). Their map revealed substantial fragmentation, with about 20% of wetland patches smaller than 1 km², and demonstrated that Sentinel fusion can resolve wetland patterns that coarser products miss. It did not, however, cover all of Nigeria, distinguish the six inland freshwater classes used in the present project, or provide a 2018–2025 time series. Akinyemi and Ifejika Speranza (2025) analysed land transformation across Nigeria's seven agroecological zones between 2000 and 2022 using 30 m Landsat-derived land cover and reported wetland cover declining from 7% to 3.7% and cropland increasing from 22% to 37%; those national change estimates motivate concern but use a different land-cover typology, period and resolution from the present design. Sogno et al. (2024) characterised African surface-water trends from 2003 to 2020, reporting decreasing surface-water areas in more than 42% of countries and more than 34% of ecoregions, and identified candidate drivers for selected major lakes and reservoirs, not for Nigerian freshwater ecosystems generally. Li et al. (2026) mapped African wetlands over nine periods between 1984 and 2021 using 30 m Landsat data and about 270,000 interpreted sample points, reporting a net +0.50% change in inland wetland area alongside a −9.64% change in coastal wetland area; their continental scope, definitions and periods differ from a Nigerian national 2018–2025 assessment. Akinpelu et al. (2025) is cited here only as a bibliographic pointer to research on riparian deforestation, land use and freshwater macroinvertebrates in Nigerian streams; its abstract and full text were not retrieved in the project's literature review and no findings from it are used.

Riparian and catchment studies provide additional, locally specific evidence. In Osun State, Borisade et al. (2021) reported about a 69% decline in mapped riparian forest area between 1986 and 2016. In the 80 km² Nkisi River watershed, Okeke et al. (2022) measured mean bank recession at monitored reaches rising from 10.7 cm in 2017–2018 to 17.5 cm in 2019–2020, and linked bank stability to land use, riparian vegetation and lithology. In Lagos, Koko et al. (2021) reported built-up expansion alongside declines in mapped vegetation and water between 1990 and 2020; in Abakaliki, Onuegbu and Egbu (2024) reported vegetation loss and built-up/bare-land gain between 2000 and 2022. These studies are valuable but site- or city-specific, use differing class schemes and do not establish national freshwater ecosystem dynamics or causal pressure–response relationships.

Remote sensing offers the only practical route to repeated national observation, but it carries well-documented limitations. Dense Sentinel-1 and Sentinel-2 time series improved wetland characterisation in South Africa, although performance declined in densely vegetated wetlands and sub-canopy inundation remained hard to detect with the tested C-band configuration (Slagter et al., 2019). A continental-scale Sentinel-1/2 wetland classification reported 90.0% ± 0.5% overall agreement for broad classes but lower agreement for several detailed classes, with transferability to Nigeria untested (Peng et al., 2023). Cloud and data gaps complicate optical monitoring of surface water and drought (Bhaga et al., 2020), and surface-water accuracy can vary between wet and dry years (Tulbure et al., 2016). Coarse passive-microwave inundation products perform less well in densely vegetated areas (Du et al., 2018). Global land-cover products are inconsistent with one another and their agreement is class-specific: in a global comparison, overall agreement against reference samples was 75% for Esri Land Cover, 72% for Dynamic World and 65% for ESA WorldCover, with flooded vegetation among the weaker classes, and the ranking changed under a different regional reference sample (Venter et al., 2022; Chaaban et al., 2022). The Global Lakes and Wetlands Database version 2 (GLWD v2) provides a harmonised 15 arc-second inland-water and wetland typology, but it is a static, multi-period composite rather than an annual 2018–2025 time series (Lehner et al., 2025a).

The methodological consequences are clear. Valid accuracy and area statements require a probability-based reference sample and independent reference observations (Stehman, 2000; Olofsson et al., 2014), and spatially or temporally structured data require explicit separation of training and evaluation units (Roberts et al., 2017). Spatial stratification can improve the precision of accuracy estimates (Dong et al., 2022), but no sampling design can compensate for the absence of independent labels. Landscape metrics are also easily over-interpreted because many are correlated with habitat amount; area and configuration should be separated (Hargis et al., 1998; Wang et al., 2014).

### 1.2 Project objectives and what this manuscript reports

The national project has three linked objectives: (i) to characterise the spatiotemporal dynamics of inland freshwater ecosystems in Nigeria over 2018–2025; (ii) to classify those ecosystems into a six-class inland freshwater typology; and (iii) to examine associations between those dynamics and candidate environmental pressures. A complete treatment of those objectives would require, at minimum, national multi-year observation coverage with consistent sensor processing, a six-class classification validated against independent reference data, and a separately designed analysis of pressure associations.

**None of the three national objectives has been completed.** No national classification, national reference set, 2018–2025 time series, causal or correlational pressure analysis, or validated national map was produced. The evidence available consists of a single 100.31 km² pilot cell (OBU) in 2018, the public-source context layers assembled for it, a documented reference-design and interpretation effort that has not yet yielded accepted independent labels, a descriptive observed-window water diagnostic, and exploratory models fitted to provisional or weak labels. This manuscript reports that work in full and labels every product by its evidential status.

The manuscript makes the following contributions:

1. It sets out the national design and distinguishes it explicitly from the executed pilot (**Table 1**).
2. It documents the OBU data, observation windows, support and processing differences, including the failure of the wet optical data to meet the project's support floor and the incompatibility of the dry and wet Sentinel-1 chains.
3. It reports a reproducible observed-window water-signature diagnostic with threshold-sensitivity information, while making clear that observed water is not a freshwater ecosystem class, permanence or hydroperiod.
4. It reports the exploratory class-1 baseline fitted to provisional AI-assisted labels, and the weak-label exploratory models for classes 4 and 6, with explicit statements that holdout and weak-label agreement are not accuracy and that **0 independent validation sites** exist.
5. It reports the refusal to model classes 2, 3 and 5, the conflict-handled combined exploratory map and its unresolved conflicts, and the contextual co-locations that are relevant to, but do not test, pressure hypotheses.
6. It specifies the independent reference, seasonal feature, harmonised processing, sampling and validation requirements that must be met before the national 2018–2025 assessment or any six-class map can be considered scientifically defensible.

**Table 1. Separation of national objectives, executed pilot evidence and evidential status.**

| National objective or component | Planned scope | What was actually executed (through Task 42) | Evidential status and permitted use |
|---|---|---|---|
| Spatiotemporal dynamics, 2018–2025 | Nigeria; multi-year, seasonal observation and change analysis | One pilot cell (OBU), two 2018 windows; a descriptive two-window VV threshold diagnostic | Descriptive pilot only; no national or multi-year trend, no change attribution, not flood extent or permanence |
| Six-class ecosystem classification | National inland freshwater ecosystem map | Exploratory class-1 binary response at OBU; weak exploratory class-4 and class-6 responses; classes 2, 3 and 5 refused; combined exploratory map with explicit conflict and non-class codes | Exploratory and unvalidated; not a six-class map, not an accuracy-assessed product, not an unbiased area estimate |
| Independent reference data | Probability-based reference sample for training and validation | 150 legacy sites inspected (unlabelled); expanded 1,810-site frame; two-reading blind protocol; 0 accepted labels | **0 independently accepted references; 0 independent validation sites**; no accuracy statistic may be reported |
| Environmental pressures | National association analysis between freshwater dynamics and candidate pressures | Context layers assembled for OBU (land cover, hydrography, barriers, wetland typology) and descriptive co-location counts | No pressure analysis executed; no causal claim; context layers differ in date, scale and legend |
| National data coverage | National tiling and consistent source coverage | Reusable national configuration and coverage matrix; 1 of 17 intersecting WorldCover tiles acquired (N06E006) | Template/configuration only; no national run; 16 WorldCover tiles missing |

---

## 2. Study Area

### 2.1 National setting

Nigeria's national boundary used in this project is the geoBoundaries NGA ADM0 feature (boundaryID NGA-ADM0-39225661, boundaryYear 2022, build 2026-11-02), which measures 912,722.24 km² on that geometry and contains 36 states and the Federal Capital Territory at ADM1 (geoBoundaries, 2026). The country spans a wide range of hydrological and agroecological settings; Akinyemi and Ifejika Speranza (2025) analysed seven agroecological zones. The national inland freshwater typology used here is restricted to inland systems; coastal, saline and brackish systems are outside its primary classes.

For national scaling, the project defined a reusable template of 100 km square EPSG:6933 tiles snapped to the origin, with 20 m cells, a 2 km initial halo and clipping to tile core and national boundary. This template was not executed as a national classification or observed-water run. Of the 20 possible 3° land-cover tiles intersecting Nigeria's bounding rectangle, 17 have positive overlap with the national geometry; only WorldCover tile N06E006 (6–9°E, 6–9°N) was acquired, leaving 16 missing tiles. The national coverage figure (**Figure 1**) therefore shows source coverage and location context, not national observations or results.

### 2.2 The Obubra (OBU) pilot cell

The pilot cell is located in southern Nigeria around Obubra, spanning 8.284757–8.375235°E and 6.034714–6.125283°N. The approved AOI polygon has an area of 100.3144 km²; 84.4844 km² (124 centres) fall in Cross River State and 15.8300 km² (26 centres) in Ebonyi State. The snapped analysis grid is 437 columns × 575 rows of 20 m pixels in EPSG:6933 (equal-area projection), with affine transform `(20, 0, 799360, 0, -20, 779980)` and bounds `(799360, 768480, 808100, 779980)`. The grid contains 251,275 pixels, corresponding to 100.5100 km²; the small excess over the polygon area reflects snapped edges. Raster summaries in this manuscript use the full 251,275-pixel grid, whereas vector intersections use the approved polygon.

Hydrographic context is drawn from independent vector layers. RiverATLAS contributes 28 clipped reaches, totalling 55.12 grid kilometres (53.74 km in local UTM), within five level-12 basins. LakeATLAS has no polygons intersecting the AOI; its nearest feature is about 3.58 km away (3,579.3 grid m; 3,493.4 UTM m). Global Dam Watch records no barriers or reservoirs intersecting the AOI; the nearest mapped barrier is Obudu (`GDW_ID=6612`, dam year 1996), about 98.7 grid km (103.3 UTM km) away. GLWD v2 provides complete grid coverage but at a much coarser, static 15 arc-second resolution, and ESA WorldCover 2021 covers the cell through the single tile N06E006 at 10 m. None of these context layers provides a dated 2018 observation of ecosystem class at 20 m.

The OBU cell is a bounded pilot chosen as the first area for which the project could assemble paired dry/wet Sentinel stacks, terrain, public context and historical optical imagery under its open-source rules. It is a single 10 km-scale cell and is **not** a probability sample of Nigeria or of any national agroecological stratum. Nothing in this manuscript should be read as representative of Nigeria as a whole. **Figure 2** locates the pilot within Nigeria.

---

## 3. Data

### 3.1 Sentinel observations and terrain derivatives

The primary observations are two cloud-masked, 20 m Sentinel-1 and Sentinel-2 composites on the frozen OBU grid, generated in earlier project tasks and treated as read-only inputs:

- **Dry window:** 2018-01-01 to 2018-03-31. Sentinel-1 contributes 3 acquisitions in 3 half-month bins; Sentinel-2 contributes 3 scenes in 2 half-month bins. Both meet the project's seasonal support floor.
- **Wet window:** 2018-07-01 to 2018-10-31. Sentinel-1 contributes 10 acquisitions (5–10 acquisitions and 4–8 bins per pixel), with 8 distinct bins across the window. Sentinel-2 contributes a single scene on 2018-10-27 with 57.97% cloud cover, in 1 bin; it fails the support floor (minimum 3 acquisitions and 2 bins).

The dry Sentinel-2 composite supplies six spectral bands (B02, B03, B04, B08, B11, B12) and the indices NDWI, MNDWI and NDVI; the dry Sentinel-1 composite supplies VV and VH backscatter in dB. A Copernicus GLO-30 digital elevation model (Copernicus DEM, 2022) was prepared on the same grid and supplies elevation and slope; `tpi_m`, a terrain position index computed as elevation minus its 5×5 local mean, was added for the Task 42 exploratory models. The frozen 14-band dry feature stack also contained a `channel_proximity_m` band; this was excluded from all models because it is derived from the dry observed-water/engineering diagnostic and would leak the river target.

A critical processing difference affects the wet window. The dry Sentinel-1 composite was produced locally with `sarsen` version 0.9.6 radiometric terrain correction (RTC) using the prepared GLO-30 DEM and 3 looks/3 bins. The wet Sentinel-1 composite was produced by openEO `sar_backscatter` (`gamma0-terrain`, optional `COPERNICUS_30` DEM, noise removal enabled) with bilinear resampling, 5–10 looks and 4–8 bins. Radiometric terrain correction is a substantive processing step (Small, 2011); because the backends, DEM resampling and look counts differ, the dry and wet radar values are **not treated as interchangeable or combined** in any primary feature frame. A harmonised reprocessing would be required before seasonal radar features could be used for classification.

### 3.2 Public context and historical reference layers

**Table 2** summarises the data sources, coverage, versions and licences. Independent vector and raster context layers are strictly separated from reference labels: a context layer can support screening or description but cannot validate a map, and satellite-derived products (including WorldCover and GWL_FCS30D) are never independent validation.

**Table 2. Data sources, coverage, versions and licences.**

| Source and version | Coverage acquired | Role in pilot | Licence / terms |
|---|---|---|---|
| Sentinel-1 and Sentinel-2 2018 dry and wet composites (project-processed) | OBU grid, 251,275 px, 20 m | Primary spectral and radar observations | Contains modified Copernicus Sentinel data (2018) |
| Copernicus DEM GLO-30 (`10.5270/ESA-c5d3d65`), prepared 20 m tile | OBU grid | Terrain predictors (elevation, slope, `tpi_m`) | Copernicus DEM, ESA/Airbus; open licence with attribution |
| geoBoundaries NGA ADM0 and ADM1 (boundaryYear 2022, build 2026-11-02) | Nigeria | National boundary, state context and location | CC BY 4.0 |
| HydroATLAS Nigeria package (`hydroatlas-nga`, v1.0): RiverATLAS, LakeATLAS, BasinATLAS | Nigeria; 28 OBU reaches, 0 lakes, 5 level-12 basins | Independent hydrography and basin context | CC BY 4.0 collective database; attributes CC BY 4.0 or ODbL 1.0 (Linke et al., 2019; Lehner et al., 2022; Messager et al., 2016) |
| Global Dam Watch database v1.0 (2024) | Global; 0 OBU barriers/reservoirs | Documented barriers and reservoirs | CC BY 4.0; © Global Dam Watch (2024) (Lehner et al., 2024; Global Dam Watch, 2024) |
| GLWD v2.0 combined classes (2025) | Global; complete OBU grid | Wetland and inland-water typology context (static, ~1984–2020) | CC BY 4.0 (Lehner et al., 2025a, 2025b) |
| ESA WorldCover 2021 v200, 10 m, tile N06E006 | 1 of 17 Nigeria-intersecting 3° tiles | Land-cover context only (Sentinel-derived 2021) | CC BY 4.0; © ESA WorldCover project 2021 (Zanaga et al., 2022) |
| Landsat 7 ETM+ and Landsat 8 OLI Collection 2 Level-2; Landsat Collection 1 pan | 46 QA dates; 15 spectral dates; 4 pan windows | Historical optical context for visual screening and alignment | US public domain (USGS EROS, 2020a, 2020b) |
| CBERS-4 PAN5M, PAN10M and MUX (INPE) | March, August, October 2018; four products rejected for artefacts | Historical optical context for visual screening | CC BY 4.0 (INPE) |
| ALOS-2 PALSAR-2 v200 mosaic (JAXA/EORC), tile N07E008 | Local dates 1 and 29 August 2018 | Historical L-band structural context | JAXA ownership; results acknowledged |
| OpenStreetMap snapshots (31 December 2017 and 31 December 2018) | Two identical bank/river snapshots; ~8.924 km² bank polygon inside AOI | Historical bank geometry and access cue | ODbL 1.0, © OpenStreetMap contributors |
| GWL_FCS30D 2018 (tile E005N010) | **Not acquired** (Zenodo HTTP 403) | None; optional weak context only | Not used, not redistributed |

Several access gaps constrained the work. Ramsar Sites Information Service endpoints returned HTTP 403 to automated requests, so no Ramsar geometry, designation intersection or inference of site absence is possible. Esri Wayback metadata for sampled 2018 releases returned source dates of 2010, 2019 and 2020 rather than 2018. OpenAerialMap returned zero records for the pilot and GBIF/iNaturalist returned zero qualifying 2018 occurrences. GWL_FCS30D was identified as the priority optional weak-context dataset for Task 42, but Zenodo returned HTTP 403 for the archive; no GWL tile was acquired and GWL is not used anywhere in the analysis. All acquired Task 39 historical images and their licences are documented in the Task 39 report.

### 3.3 Reference data, reference status and blind-review intake

The project's reference design is deliberately independent of Sentinel predictors. Candidate sites were drawn without using Sentinel-1/2 or existing water diagnostics: 150 initial candidates (25 per target class) were generated in Task 37 from terrain-based macro-blocks, and Task 39 expanded the frame to 1,810 unique candidate sites (150 legacy + 1,276 probability-arm draws + 384 targeted enrichment sites) covering 638 distinct 20-pixel spatial blocks. Of these, 1,607 have dry Tier 1 Landsat support, 1,350 wet Tier 1 support, 1,225 both, and 655 both with a full 5×5 support neighbourhood. Candidate counts are **not** labels.

Each site requires two independent, named human interpretations supported by dated, licensed evidence; disagreements require a separate adjudicator; only sites with positive class evidence, sufficient confidence and low uncertainty can be accepted. The minimum for any validated fit is 30 usable training records and 15 independent held-out validation records per class (45 per class; 270 usable records across six classes before buffers and exclusions). Across all six classes, **the number of accepted reference labels is 0 and the number of independent validation sites is 0**. The public release tables under Task 39 remain empty; the authoritative public reference status is 150 unresolved original sites and 1,660 queued sites, with 0 accepted labels.

A later local blind-review intake (29 December 2026) processed submissions covering four candidate sites: all entries had blank proposed class, low confidence and high uncertainty, with no positive human class opinion and no evidence/release rows. After intake, 0 labels were accepted, 151 sites remained unresolved and 1,659 remained queued. This private intake is not part of the public release, no reviewer identities or private submissions are reproduced here, and it does not change the scientific status: **0 accepted references, 0 independent validation sites**.

---

## 4. Methods

### 4.1 Study design and readiness gates

The project distinguished four readiness levels: **A** open-water detection, **B** observed-window occurrence, **C** six-class ecosystem classification and **D** independent accuracy assessment. Before the pilot models, the project's readiness reassessment found A and B conditionally ready for descriptive analysis, and C and D not ready. The OBU work therefore proceeded as (i) descriptive observed-window diagnostics, (ii) exploratory modelling used only to test pipeline mechanics and expose evidence gaps, and (iii) explicit refusal where class-specific evidence was inadequate. No step was permitted to substitute model output for independent reference evidence.

### 4.2 Frozen six-class legend

The legend is hierarchical and separates ecosystem class from water-permanence attribute (**Table 3**). The six ecosystem classes are defined by process and origin criteria that go beyond spectral water presence: connectivity and channel form for rivers, natural closed-basin origin for lakes and ponds, engineered structures for reservoirs, herbaceous wetland with shallow inundation for marshes, woody canopy over hydric soils for swamps, and seasonal overbank inundation for floodplains. Because origin, canopy structure, network context or seasonality define the classes, no single dry-season window can evidence all six. Coastal and saline/brackish systems are excluded from the primary legend. Water permanence (permanent, seasonal, intermittent, insufficient) is a separate attribute that requires at least two distinct seasons before any non-insufficient value could be assigned; **no permanence value was assigned to any pixel in this work**.

**Table 3. Frozen six-class inland freshwater ecosystem legend and pilot status.**

| Code | Class | Defining criteria (abbreviated) | Key evidence needed | Pilot status |
|---:|---|---|---|---|
| 1 | Rivers and streams | Inland freshwater in a confined, connected channel; wet-season overbank water belongs to class 6 | Network connectivity, channel geometry, banks; dated high-resolution or hydrographic evidence | Exploratory binary response only (Task 41); no independent validation |
| 2 | Natural lakes and ponds | Natural standing freshwater in a closed basin, not impounded | Basin origin excluding engineered works; independent structure/origin evidence | Not modelled; 74 candidate sites all excluded; no natural-origin evidence |
| 3 | Reservoirs and artificial impoundments | Freshwater stored behind an engineered structure or in a constructed impoundment | Documented dam, embankment, weir or constructed basin | Not modelled; 0 documented candidates intersect AOI |
| 4 | Freshwater marshes | Non-forested herbaceous wetland, shallowly or periodically inundated, no tree canopy | Wet-season fine optical or vegetation-structure evidence plus hydric context | Weak-label exploratory model only; no independent validation |
| 5 | Freshwater swamps and vegetated wetlands | Forested or woody wetland with persistent canopy over hydric soils | Corroborated woody canopy over hydric soils; sub-canopy water beyond C-band | Not modelled; 10 candidates, 0 included; no corroborated swamp sites |
| 6 | Seasonally inundated floodplains | Low-lying ground beside a channel inundated during part of the year | Seasonal expansion and retreat; wet-season observation; floodplain landform | Weak-label exploratory model only; no independent validation; seasonal dynamics not learned from wet optical data |

### 4.3 Observed-window water diagnostic

A simple, reproducible threshold diagnostic was used to characterise low-backscatter surface signatures in each window. A pixel is classified as an observed water signature in a given window if finite Sentinel-1 VV gamma0 backscatter is strictly below −17.0 dB. The rule was applied independently to the dry and wet composites, producing four observed-state combinations: both windows, dry only, wet only, neither; pixels lacking finite VV in either window would be coded insufficient (0 pixels occurred). The −17.0 dB threshold was pre-specified and not fitted to outcomes. To characterise sensitivity, the net wet-minus-dry difference was recomputed across thresholds from −22 to −14 dB, and pixels with VV within ±1 dB of −17 dB in either window were flagged as near-threshold. The diagnostic is a descriptive statement about backscatter, not a validated water map; it has no accuracy estimate and cannot establish permanence, seasonality or ecosystem class.

### 4.4 Context screening and candidate registers

For the 150 legacy sites, independent context layers were used to screen whether external evidence was compatible with a target class: RiverATLAS distance, GLWD v2 main class, LakeATLAS intersections, Global Dam Watch barriers and reservoirs. A match was recorded only as an indication for expert review, never as a verified label. For Task 42, candidate registers for classes 2–6 were generated as 8-connected components of class-specific evidence footprints, then filtered by inclusion rules:

- **Class 2:** WorldCover permanent water (80) and both-window observed water, excluding GLWD large river (4), sites within 100 m of a mapped reach and saline/built-up/open-water classes; inclusion would require natural-origin evidence, which was absent (no LakeATLAS lake, no GLWD lake/pond, no GDW barrier/reservoir).
- **Class 3:** only documented GDW barrier or reservoir records intersecting the AOI were admissible; none existed, so no shape-based candidates were created.
- **Class 4:** WorldCover herbaceous wetland (90), excluding saline, built-up, open-water and GLWD rice-paddy (33) classes; inclusion additionally required observed wet or both-window water signatures and slope < 5° under a site-majority rule.
- **Class 5:** GLWD forested-wetland classes 12, 14 and 26, excluding saline, built-up and open water; inclusion required a majority of WorldCover tree cover (10) under a site-majority rule.
- **Class 6:** sites within 100 m of RiverATLAS or GLWD class 12, with observed wet or both-window water, excluding saline, built-up, open water, GLWD rice (33) and WorldCover tree cover, and with slope < 10° under a site-majority rule.

Every candidate row records its source classes, evidence, dates, temporal-compatibility note, confidence, uncertainty, inclusion decision and separate weak-training/expert-review/independent-validation usability flags. `usable_for_independent_validation` is false for every row. GLWD class 33 (rice paddy/main wetland component) is never treated as marsh or swamp: it is a managed land class, and its coarse, static attribution cannot establish wetland type.

### 4.5 Reference frame, spatial separation and weak labels

The spatial split was fixed a priori on grid rows before any fitting: training rows < 411; a 20-row buffer (rows 411–430) dropped from both fitting and evaluation; southern holdout rows ≥ 431. The 20-pixel spatial blocks are disjoint between training and holdout by construction, following the principle that spatially structured data require explicit separation of evaluation units (Roberts et al., 2017). For Task 42, candidate components were assigned to a zone by centroid and train/holdout pixels were restricted to their row bands, so the two zones share no spatial blocks.

Task 41 provisional labels came from AI-assisted visual screening of 186 candidate sites using dated historical displays (CBERS-4 PAN, Landsat Tier 1 and pan, PALSAR-2). Screening was conducted without Sentinel predictors and yielded 126 retained provisional labels: 53 High-confidence class-1 labels, 69 High-confidence training-background labels and 4 Medium-confidence class-6 candidates. Confidence bands are bounded visual judgements (High ≥ 0.90; Medium 0.70–0.89; Low < 0.70), not calibrated probabilities. Medium/Low labels were excluded from primary training by rule. Two class-1 labels failed feature gates at their pixels and were excluded, leaving 51 feature-valid class-1 labels. The class-1 shortlist was purposive (69 of 106 bank-interior candidates screened; 37 unadjudicated) and the background sample was a random non-bank subset; neither is a probability sample. These are **provisional AI-assisted labels**, not independent human readings, and every row is marked `independent_validation_eligible=false`.

For Task 42, weak training data for classes 4 and 6 were built from valid pixels inside included candidate components. One-vs-rest background points were sampled deterministically at a 2:1 background:positive ratio from valid pixels outside all class 2–6 candidate footprints, using per-class seeds `20180331 + 1000 + class_code`; Task 41 class-1 response pixels were retained as hard negatives. Every weak-label row is marked `independent_validation_eligible=false`; background points are not negative references. Weak labels derive from layers with mixed dates (2018 observation windows, WorldCover 2021, static GLWD v2) and are not independent evidence.

### 4.6 Exploratory class-1 baseline (Task 41)

The Task 41 model used only dry-window features: B02, B03, B04, B08, B11, B12, NDWI, MNDWI, NDVI, VV_dB, VH_dB, elevation_m and slope_deg. Wet-window features, `channel_proximity_m`, support counts, identifiers, labels, strata, blocks and external context layers were excluded. Value bounds were applied as gates, not predictors: reflectance in [0, 1]; NDWI, MNDWI and NDVI in [−1, 1]; VV in [−40, 25] dB; VH in [−40, 10] dB; elevation in [0, 1000] m; slope in [0, 90]°. Support floors were optical acquisitions ≥ 3, optical bins ≥ 2, radar acquisitions ≥ 3 and radar bins ≥ 2. Pixels failing any gate were withheld (coded 255) and never imputed.

The estimator was a frozen random forest (500 trees, Gini criterion, no depth limit, `min_samples_leaf=1`, `max_features='sqrt'`, bootstrap, `n_jobs=1`, random state 20180331) fitted to two classes: provisional class 1 (code 1) and a training background role (code −1, not an OBU class and not a negative reference). The minimum training sample per class was 30. A six-class fit was refused in code because classes 2–5 had no labels and class 6 had only four Medium candidates. Model gates required the exact 13-feature contract, both classes present in training and holdout, at least 30 training labels per class, disjoint spatial blocks, a valid buffer and no invalid training labels. Output probabilities are uncalibrated mean forest class probabilities; the uncertainty raster is binary entropy in bits, a relative diagnostic, not a confidence interval. A deterministic refit was used to verify bitwise reproducibility.

### 4.7 Weak exploratory models and combined conflict handling (Task 42)

Task 42 added `tpi_m` to the 13 Task 41 features, giving 14 predictors, and applied the same value and support gates. Class-specific gates required at least 30 training pixels, 15 holdout pixels, 10 training sites, 3 holdout sites, 10 training blocks, 3 holdout blocks and finite features in both partitions. In addition, class-specific evidence adequacy had to be demonstrable. The independent-validation target of 15 references per class was reported but never treated as satisfied by weak labels.

Classes 4 and 6 passed the weak-label statistical gates and were fitted as one-vs-rest random forests (300 trees, Gini, same leaf/feature settings, seed 20180331, one-vs-rest classes [0, 1], positive probability column 1, threshold 0.5). No tuning or probability calibration was performed. Classes 2, 3 and 5 were refused with explicit evidence-gap records. Holdout comparisons for classes 4 and 6 are described only as **weak-label agreement**; they are not independent validation and not scientific accuracy.

The combined exploratory map applied these rules on the frozen grid (threshold 0.5; conflict-resolving margin 0.20):

1. Outside valid support → **255** withheld.
2. Exactly one trained model responds (p ≥ 0.5) → that class code (1, 4 or 6).
3. Two or three trained models respond → conflict. The top class is assigned only if the difference between the top two probabilities is at least 0.20; otherwise the pixel is coded **254** (ambiguous/unresolved conflict).
4. No trained model responds: if the pixel lies within candidate evidence for an unsupported class (class 2 standing-water footprint or class 5 forested-wetland footprint; class 3 has none) → **253** (candidate evidence only, no model fitted); otherwise → **0** background response.

Code 0 is never an ecosystem class, an OBU class or a negative reference; code 253 is evidence only, not a class response; code 254 is an unresolved non-class; code 255 is withheld. The rules are explicit conflict handling, not simple probability stacking or raw highest-probability assignment.

### 4.8 Wet-window feature audit

Before modelling, the wet optical and radar layers were audited against the same feature and support gates used for the dry window. The audit counted finite pixels, physically valid index values, pixels meeting the optical support floor, and wet radar acquisition/bin counts, and it recorded the processing chains used for both radar windows. Wet layers were excluded from all primary predictor frames.

### 4.9 Evaluation policy and prohibition of unsupported claims

No overall accuracy, user's accuracy, producer's accuracy, precision, recall, F1, IoU, kappa, bias-corrected area or confidence interval is reported for any OBU product. The reasons are structural: there are no independent reference labels, no probability sample of reference sites, and the provisional and weak labels were generated from data that also feed, or are contemporaneous with, the feature and context layers. Agreement with provisional or weak labels is reported only as a label-consistency diagnostic. Area totals are pixel counts on the 20 m grid converted to km²; they are descriptive model-response totals, not design-based estimates of ecosystem area. No causal or correlational pressure effect is estimated.

### 4.10 Planned pressure framework (not executed)

For the national phase, candidate environmental pressures identified from the literature are: conversion of wetlands and riparian corridors to cropland and settlements (Akinyemi and Ifejika Speranza, 2025; Borisade et al., 2021; Koko et al., 2021); riparian vegetation loss, bank instability and land-use intensification (Okeke et al., 2022; Akinpelu et al., 2025, bibliographic only); upstream surface-water and agricultural drivers identified for selected African water bodies (Sogno et al., 2024); and hydroclimatic variability (Shen et al., 2020; Bhaga et al., 2020). These are hypotheses for a future national design, not results. The pilot assembled some context layers relevant to those hypotheses, but no pressure model, attribution or change analysis was run.

---

## 5. Results

### 5.1 Observation support and feature validity

The snapped grid contains 251,275 pixels (100.5100 km²). Dry-window optical acquisitions are sufficient (≥ 3 acquisitions and ≥ 2 bins) at 250,584 pixels (99.725%); radar acquisitions and bins are sufficient at all 251,275 pixels. VH backscatter fails the value gate at 362 pixels (below −40 dB), and 691 pixels fail the optical support floor; with 19 pixels overlapping both failures, **1,034 pixels are withheld** and **250,241 pixels (99.588%) form the valid support** used by all models. Withheld pixels are coded 255 in maps and are NaN in probability and uncertainty rasters; no imputation was performed.

The feature-validity audit shows that dry spectral and index bands are finite at all 251,275 pixels; optical support values are 1 acquisition at 40 px, 2 at 651 px and 3 at 250,584 px, and 1 bin at 628 px and 2 at 250,647 px. Dry VV ranges from −39.32 to 19.92 dB (272 px above 0 dB remain within the approved value bound); dry VH ranges from −104.81 to 3.27 dB; elevation ranges from 34.30 to 136.39 m and slope from 0.0001° to 33.08°. Surface reflectance and indices are used only within their approved physical range.

### 5.2 Wet-window feature audit

The wet optical composite is severely limited. Only **55,833 pixels (22.22% of the grid)** have finite reflectance; the joint-valid wet optical support is absent in the north-west quadrant (0%) and sparse in the north-east (9.19%), south-west (39.01%) and south-east (40.54%). Wet optical support counts reach at most 1 acquisition and 1 bin, so **0 pixels meet the project's optical support floor** (3 acquisitions, 2 bins). The stored wet indices are physically invalid: NDWI is outside [−1, 1] at 28,078 of 55,832 finite pixels (50.29%; range −1,221 to 607), MNDWI at 28,276 of 55,824 (50.65%; range −675 to 1,037), and NDVI at 42,723 of 55,830 (76.52%; range −1,559 to 833). This pattern is inconsistent with valid surface reflectance and reflects the failure of the single 57.97%-cloud scene and the processing route.

A bounded index repair (`wet_optical_index_repair_v1`) restored physical values within [−1, 1] and removed out-of-range pixels, but did not create new valid observations: repaired NDWI is finite at 26,570 pixels (10.57%), MNDWI at 26,221 (10.44%) and NDVI at 12,018 (4.78%). These repaired indices are audit evidence only and are not used as predictors. Wet Sentinel-1 is numerically complete (100% finite; VV −24.47 to 21.41 dB, VH −34.19 to 3.99 dB; 5–10 acquisitions and 4–8 bins per pixel), but was produced with a different RTC chain as described in Section 3.1. It is therefore not combined with dry radar in any model. The practical consequence is that wet-season floodplain dynamics, canopy or sub-canopy water and seasonal class 6 could not be learned from the primary feature frame.

**Table 4. Observation windows, support and feature status at OBU.**

| Window or layer | Acquisitions / bins | Coverage and validity | Status |
|---|---|---|---|
| Dry Sentinel-1 (2018-01-01–03-31) | 3 looks / 3 bins | VV finite at all pixels; 362 VH pixels below −40 dB | Sufficient for gated dry frame; local `sarsen` 0.9.6 RTC |
| Dry Sentinel-2 (2018-01-01–03-31) | 3 scenes / 2 bins | Optical support ≥ floor at 250,584 px (99.725%) | Sufficient |
| Wet Sentinel-1 (2018-07-01–10-31) | 10 looks; 5–10 acquisitions and 4–8 bins per pixel | 100% finite | Excluded from primary frame: different RTC chain |
| Wet Sentinel-2 (2018-07-01–10-31) | 1 scene (2018-10-27, 57.97% cloud) / 1 bin | 55,833 px (22.22%) finite; 0 px meet floor | Unusable as a primary feature frame |
| Repair of wet indices | — | NDWI 10.57%, MNDWI 10.44%, NDVI 4.78% finite, bounded | Audit evidence only |
| Combined value/support gates (dry) | — | 250,241 px valid (99.588%); 1,034 withheld (362 VH + 691 optical − 19 overlap) | Never imputed |

### 5.3 Observed-window water signatures and threshold sensitivity

With the pre-specified threshold of −17.0 dB, observed water signatures occupy 18,643 pixels in the dry window (7.42% of the grid; 7.4572 km²) and 21,803 pixels in the wet window (8.68%; 8.7212 km²). In the 251,275-pixel grid, 14,479 pixels show the signature in both windows (5.76%; 5.7916 km²), 4,164 in the dry window only (1.66%; 1.6656 km²), 7,324 in the wet window only (2.91%; 2.9296 km²) and 225,308 in neither (89.67%; 90.1232 km²); no pixel has insufficient radar support. The wet-minus-dry difference is +3,160 pixels (+1.2640 km²; +16.95% relative to the dry-window total; +1.26 percentage points of the grid). The recomputed state map has 0 pixel mismatches with the earlier Task 37 diagnostic.

This net difference is not robust to threshold choice. Across the sensitivity sweep, the wet-minus-dry net difference is −4,795 pixels at −22 dB, +7,689 at −19 dB, +6,197 at −18 dB, +3,160 at −17 dB, −1,858 at −16 dB and −18,646 at −14 dB. Pixels within ±1 dB of the threshold in at least one window total 9,475 (3.77% of the grid; 3.7900 km²); 53.75% of the dry-only pixels lie within 1 dB of the threshold in at least one window. The −17 dB operating point was not optimised for these outcomes. In addition, the dry and wet radar were terrain-corrected by different chains, and radar roughness, geometry and mixed pixels affect backscatter. The difference is therefore a descriptive, threshold-sensitive observation about two window composites, **not** a measured flood extent, a change in water area, a permanence or hydroperiod measure, or evidence of environmental change.

**Table 5. Observed-window Sentinel-1 VV water signatures at −17.0 dB and threshold sensitivity.**

| Observed state | Pixels | % of grid | Area (km²) | Share within ±1 dB of threshold |
|---|---:|---:|---:|---:|
| Both windows | 14,479 | 5.76 | 5.7916 | 9.73% |
| Dry window only | 4,164 | 1.66 | 1.6656 | 53.75% |
| Wet window only | 7,324 | 2.91 | 2.9296 | 23.18% |
| Neither window | 225,308 | 89.67 | 90.1232 | 1.83% |
| Insufficient radar support | 0 | 0.00 | 0.0000 | — |
| **Grid total** | **251,275** | **100.00** | **100.5100** | **3.77%** |

Dry-window water signature: 18,643 pixels (7.42%; 7.4572 km²). Wet-window water signature: 21,803 pixels (8.68%; 8.7212 km²). Net wet minus dry: +3,160 pixels (+1.2640 km²; +16.95% relative to dry; +1.26 percentage points of grid). Near-threshold union: 9,475 pixels (3.77%; 3.7900 km²). Net difference by threshold: −22 dB −4,795 px; −19 dB +7,689 px; −18 dB +6,197 px; −17 dB +3,160 px; −16 dB −1,858 px; −14 dB −18,646 px. Descriptive only; not flood extent, permanence or change attribution.

### 5.4 Reference status and context screening

All 150 original candidate sites were inspected on dated non-Sentinel imagery. Of the 2,250 optical records in the native observation table, 1,501 failed the display screen. Initial support across the 150 sites was 129 with a passing dry Tier 1 Landsat observation, 100 with a passing wet Tier 1 observation, 87 with both, 42 dry-only, 13 wet-only, 8 neither, and 52 with a full passing 5×5 neighbourhood in both windows. All 150 remained unresolved; none was formally rejected as a site, but **0 qualified as an accepted label**. The expanded reference frame contains 1,810 sites across 638 distinct blocks, with Tier 1 support counts of 1,607 dry, 1,350 wet, 1,225 both and 655 both with full 5×5 support. Independent interpretation requires two independent human readings plus adjudication where needed; as of the latest state, no site has completed that process.

Context screening of the 150 sites found 34 with any non-rice indicator (a reach within 100 grid m, a relevant non-rice GLWD code, a LakeATLAS/GDW reservoir intersection or a barrier within 100 m) and 116 with rice context alone. Five sites were flagged as river/stream review matches (25 target-1 sites screened): three were close to a mapped reach and in a coarse river or riverine cell, and two were hundreds of metres from the nearest mapped line; none was independently verified because no source resolved banks and channel geometry at 2018 sample centres. There were no matches for classes 2–6: 0 GLWD standing-water or non-forested inland-wetland hits, 0 LakeATLAS or GDW reservoir intersections and 0 GDW barriers within 100 m. GLWD large river context occurred at 23 sites and seasonally flooded riverine forest at 1 site.

**Table 6. Independent reference status and candidate frame.**

| Item | Count or value | Status |
|---|---:|---|
| Independently accepted reference labels | **0** | No accepted label in any class |
| Independent validation sites | **0** | No independent validation possible |
| Public Task 39 reference release | 150 unresolved; 1,660 queued | Authoritative public status; 0 accepted |
| Local blind-review intake (29 December 2026) | 4 candidate sites represented; 0 accepted; 151 unresolved; 1,659 queued | Private local intake; not a public release; no names reported |
| Initial 150 sites: dry Tier 1 / wet Tier 1 / both | 129 / 100 / 87 | Support only; not labels |
| Initial 150 sites: both with full 5×5 support | 52 | Support only |
| Expanded reference frame | 1,810 sites; 638 distinct blocks | 150 legacy + 1,276 probability + 384 enrichment |
| Expanded frame Tier 1 support: dry / wet / both / both full 5×5 | 1,607 / 1,350 / 1,225 / 655 | Candidate counts only |
| Minimum required per class | 30 training + 15 independent validation | 270 usable records across six classes before buffers |
| Task 41 provisional labels | 126 labels in 186 screened sites | 53 class-1 High; 69 background High; 4 class-6 Medium; all non-independent |
| Task 42 weak-label candidates | 272 sites across classes 2–6 | Weak satellite-derived candidates; not reference labels |

### 5.5 Exploratory Task 41 class-1 baseline

Task 41 retained 126 provisional labels from 186 screened sites: 53 High-confidence class-1 (rivers and streams) labels, 69 High-confidence training-background labels and 4 Medium-confidence class-6 candidates (confidence distribution: High 122, Medium 4, Low 0). Two class-1 labels failed feature gates and were excluded. The fixed spatial split allocated 83 labels to training (42 class 1, 41 background), 9 background labels to the dropped buffer, and 28 labels to the southern holdout (9 class 1, 19 background); no spatial block was shared between training and holdout. The binary model fitted the 13-feature dry frame with 500 trees. A second fit reproduced bitwise-identical full-grid probabilities and feature importances.

At p ≥ 0.5, the supported-class map contains **22,102 pixels (8.8408 km²; 8.83% of valid support)** as a provisional class-1 response, **228,139 pixels (91.2556 km²)** as background response and **1,034 pixels (0.4136 km²)** as withheld. Code 0 is background response only; it is not class 1, not an OBU class, not a negative reference and not "evidence withheld". Probability-threshold sensitivity is exploratory: class-1 pixels fall from 22,102 at p ≥ 0.5 to 21,096 at p ≥ 0.6, 20,552 at p ≥ 0.7, 19,816 at p ≥ 0.8 and 17,175 at p ≥ 0.9. These are model-response counts, not unbiased area estimates.

The model agrees with all 28 provisional labels in the spatial holdout (9/9 class-1 and 19/19 background); training resubstitution was 83/83. **Neither figure is a performance estimate**: both measure agreement with provisional AI-assisted labels generated in the same project, the holdout is small and spatially restricted, and the labels are not independent. The highest impurity-based feature importances are NDVI (0.200285), elevation (0.194326), NDWI (0.130325) and slope (0.107733); because bank-interior positives and non-bank background points differ in terrain and sampling context, these importances may reflect a terrain/position shortcut and collinearity and are not causal. The map visually follows the main channel and nearby water-like features, which is a consistency check only. **Figure 6** shows the map; **Figure S1** shows the provisional sample locations.

**Table 7. Task 41 provisional labels, spatial split and exploratory class-1 model.**

| Element | Value |
|---|---|
| Sites screened / provisional labels retained | 186 / 126 |
| Label composition | 53 class-1 High; 69 background High; 4 class-6 Medium |
| Confidence distribution (all 126) | High 122; Medium 4; Low 0 |
| Training / buffer / holdout labels | 83 (42 class 1 + 41 background) / 9 / 28 (9 class 1 + 19 background) |
| Feature-gate exclusions | 2 class-1 labels |
| Shared spatial blocks (train vs holdout) | 0 |
| Model | Random forest, 500 trees, seed 20180331, 13 dry features |
| Map: provisional class-1 response (p ≥ 0.5) | 22,102 px; 8.8408 km²; 8.83% of valid support |
| Map: background response (p < 0.5) | 228,139 px; 91.2556 km² |
| Map: withheld | 1,034 px; 0.4136 km² |
| Holdout agreement with provisional labels | 28/28 (agreement check only; not independent validation or accuracy) |
| Training resubstitution | 83/83 (label-fit check only) |
| Top impurity importances | NDVI 0.200285; elevation 0.194326; NDWI 0.130325; slope 0.107733 |

### 5.6 Task 42 candidate registers and model gates

Task 42 generated 272 candidate sites across classes 2–6 (**Table 8**). For class 2, 74 standing-water components (1,281 pixels) were found, but none was included because no LakeATLAS lake, GLWD lake/pond class or GDW barrier/reservoir existed and natural origin could not be established. Class 3 had zero documented candidates. Class 4 yielded 129 components (1,425 pixels), of which 81 (735 pixels) met inclusion criteria; 48 were excluded for lacking wet/both-window observed water (45), slope ≥ 5° (2) or mixed majority failure (1). Class 5 yielded 10 GLWD forested-wetland components (5,927 pixels), none of which met the majority WorldCover tree-cover rule; only 2 components contained any tree pixels. Class 6 yielded 59 components (511 pixels), of which 46 (481 pixels) were included; 13 were excluded for WorldCover tree cover (12) or mixed majority failure (1).

**Table 8. Task 42 candidate registers, evidence gates and model decisions.**

| Class | Candidates: total / included / excluded | Pixels: total / included | Train px / sites / blocks | Holdout px / sites / blocks | Gate decision | Independent validation sites |
|---:|---|---|---|---|---|---:|
| 2 Natural lakes and ponds | 74 / 0 / 74 | 1,281 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | Refused: no natural-origin evidence | 0 |
| 3 Reservoirs and impoundments | 0 / 0 / 0 | 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | Refused: no documented impoundment record | 0 |
| 4 Freshwater marshes | 129 / 81 / 48 | 1,425 / 735 | 640 / 66 / 54 | 58 / 10 / 9 | Fitted weak exploratory model | 0 |
| 5 Freshwater swamps and vegetated wetlands | 10 / 0 / 10 | 5,927 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | Refused: no corroborated swamp sites | 0 |
| 6 Seasonally inundated floodplains | 59 / 46 / 13 | 511 / 481 | 422 / 38 / 33 | 41 / 5 / 5 | Fitted weak exploratory model | 0 |

Class 4's buffer contained 5 sites/17 pixels/3 blocks and class 6's buffer 3 sites/14 pixels/2 blocks; neither buffer was trained or evaluated. Classes 4 and 6 passed all weak-label statistical gates, but the independent-validation target of 15 references per class was met for no class (0 references). Classes 2, 3 and 5 were refused with recorded evidence gaps; no model was forced.

### 5.7 Weak-label exploratory models for classes 4 and 6

The class-4 model (training: 640 positive pixels from 66 sites and 1,280 background pixels in 54 blocks; holdout: 58 positive pixels from 10 sites and 116 background pixels in 9 blocks) and the class-6 model (training: 422 positive pixels from 38 sites and 844 background pixels in 33 blocks; holdout: 41 positive pixels from 5 sites and 82 background pixels in 5 blocks) each used 300 trees and the 14-feature frame. On the holdout, the class-4 model predicted 53 of 58 weak-positive pixels as present and 115 of 116 weak-background pixels as absent, giving weak agreement of 168/174 (96.55%); the class-6 model predicted 41 of 41 weak-positive pixels and 78 of 82 weak-background pixels correctly, giving weak agreement of 119/123 (96.75%). Training resubstitution was 1,920/1,920 and 1,266/1,266, respectively. These figures are **weak-label agreement**, inflated by spatial autocorrelation and easy background sampling, and are **not accuracy, not validation and not generalisation estimates**.

The highest impurity importances for class 4 were elevation (0.197408), NDVI (0.186089), NDWI (0.129424) and VH_dB (0.091649); for class 6 they were NDVI (0.194335), elevation (0.181139), VH_dB (0.133591) and NDWI (0.098572). These are uncalibrated descriptive statistics from weak labels and are not causal. The weak models produced 8,830 class-4 pixels and 9,385 class-6 pixels at p ≥ 0.5 before conflict handling, but most of those responses overlapped other model responses (Section 5.8); only 83 class-4 pixels and 311 class-6 pixels survived as mapped classes. **Figures 9 and 10** show the class-4 and class-6 weak probability surfaces.

**Table 9. Task 42 weak-label holdout agreement (not independent validation and not accuracy).**

| Class | Holdout positive pixels predicted present (p ≥ 0.5) | Holdout background pixels predicted absent (p < 0.5) | Weak agreement | Train resubstitution (weak labels) |
|---:|---|---|---|---|
| 4 Freshwater marshes | 53 / 58 | 115 / 116 | 168 / 174 = 96.55% | 1,920 / 1,920 = 100% |
| 6 Seasonally inundated floodplains | 41 / 41 | 78 / 82 | 119 / 123 = 96.75% | 1,266 / 1,266 = 100% |

### 5.8 Combined exploratory map and conflict structure

The combined exploratory map uses only the three fitted responses (class 1 from Task 41 re-prediction, class 4 and class 6). Task 41's stored probability was reproduced to a maximum absolute difference of 2.956 × 10⁻⁸ and the stored map codes were reproduced exactly. Classes 2, 3 and 5 have no model and therefore NaN probability and uncertainty bands.

**Table 10. Task 42 combined exploratory map: areas and conflict structure.**

| Code | Meaning | Pixels | Area (km²) | Share of valid support |
|---:|---|---:|---:|---:|
| 0 | Background response (p < 0.5; not an ecosystem class, not a negative reference) | 221,954 | 88.7816 | 88.70% |
| 1 | Class 1 Rivers and streams (Task 41 baseline, provisional) | 16,308 | 6.5232 | 6.52% |
| 4 | Class 4 Freshwater marshes (weak exploratory model, provisional) | 83 | 0.0332 | 0.03% |
| 6 | Class 6 Seasonally inundated floodplains (weak exploratory model, provisional) | 311 | 0.1244 | 0.12% |
| 253 | Candidate evidence for unsupported classes 2/3/5 (no model fitted) | 5,741 | 2.2964 | 2.29% |
| 254 | Ambiguous / unresolved conflict among model responses | 5,844 | 2.3376 | 2.34% |
| 255 | Withheld: value-invalid or insufficient dry observation support | 1,034 | 0.4136 | 0.41% of grid |
| — | **Total grid** | **251,275** | **100.5100** | — |

Valid support is 250,241 pixels. The combined map's class-1 area (16,308 pixels) is much smaller than the standalone Task 41 response (22,102 pixels) because 5,794 class-1 pixels were removed by conflicts or ambiguity. The class-4 and class-6 weak models likewise retain only 83 and 311 pixels as mapped classes from 8,830 and 9,385 responses at p ≥ 0.5. In total, 11,343 pixels had two or more trained models responding (4.53% of valid support); 5,499 were resolved by the 0.20 margin and 5,844 remained unresolved (code 254). By responding-class combination, the 1+4+6 conflict involved 6,428 pixels (1,727 resolved, 4,701 unresolved); 1+6, 2,568 (2,106 resolved, 462 unresolved); 1+4, 2,156 (1,642 resolved, 514 unresolved); and 4+6, 191 (24 resolved, 167 unresolved). The dominance of conflicts and ambiguity is a central result: at this evidence level, the weak class-4 and class-6 models frequently cannot be separated from the class-1 river baseline or from each other. Class-1 mean probability over valid support is 0.1183 with mean uncertainty 0.1955 bits; class 4 has mean probability 0.0445 and uncertainty 0.0813 bits; class 6 has mean probability 0.0449 and uncertainty 0.0912 bits. **Figure 7** shows the combined map and **Figure 8** shows the unsupported-class candidate-evidence map.

### 5.9 Context evidence and descriptive co-location

GLWD v2's main class across the grid is code 33 at 220,050 pixels (87.57% of grid positions), with large river (code 4) at 24,755, seasonally flooded riverine forest (12) at 5,370, tropical/subtropical forested peatland (26) at 540, dryland at 520 and seasonally saturated riverine forest (14) at 40. Code 33 denotes the largest wetland component and is **not** a statement that 87.57% of the cell is rice: the mean combined wetland percentage in those cells is 60.8%, and 196,318 positions retain code 33 when the product is restricted to cells with more than 50% total wetland. Of the 220,050 code-33 positions, 36,039 fall on WorldCover cropland, 114,065 on tree cover and 53,342 on grassland; of 126 legacy candidates with code 33, only 34 have WorldCover cropland. WorldCover 2021 reports tree cover at 119,114 pixels, grassland at 58,348, cropland at 38,838 (15.46%), permanent water at 19,738 (7.86%), herbaceous wetland at 5,554 (2.21%), built-up at 5,226, shrubland at 4,013 and bare/sparse at 444. "Permanent water" is WorldCover's 2021 legend label, not an inference about 2018. GLWD (1984–2020 composite, ~500 m) and WorldCover (2021, 10 m) differ in date, scale and legend; their co-location cannot decide what a site was in 2018 and is not a pressure measurement. **Figures 3–5** show observed-window water, independent context and candidate screening; **Figure 1** shows the national coverage context.

### 5.10 National scope: what was not executed

National work was not executed. Only 1 of 17 intersecting WorldCover tiles was acquired (N06E006), and 16 remain missing. No national observed-water diagnostic, national classification, national reference collection, annual or multi-year time series for 2018–2025, bias-corrected area estimate, or environmental-pressure analysis was produced. The national configuration is a reusable template and coverage audit only. Any statement in this manuscript about national patterns, trends or pressures is either sourced to the published literature or explicitly identified as a hypothesis or requirement.

---

## 6. Discussion

### 6.1 What the pilot demonstrates and what it does not

The OBU pilot demonstrates that the project's end-to-end workflow can run reproducibly under explicit gates: frozen grids, versioned inputs, documented support and value rules, withheld pixels rather than imputation, exact spatial separation, deterministic refits, pinned model artifacts and explicit refusal when class evidence is inadequate. The deterministic reproduction of the Task 41 probabilities and of 29 of 36 Task 42 outputs (the remaining seven differed only in embedded timestamps) shows that the computational pipeline is controlled.

The pilot does **not** demonstrate a validated six-class classification, an unbiased area estimate, a water-permanence map, a flood extent, a multi-year trend or any pressure effect. The binding constraint is evidence, not code. **0 independently accepted references and 0 independent validation sites** remain. Provisional AI-assisted labels and weak satellite-derived candidates cannot substitute for independent human-verified or authoritative reference data, and the project correctly refused to convert them into an accuracy claim.

### 6.2 Observed water is not an ecosystem classification

The observed-window diagnostic shows how much information about surface state can be obtained from a simple, pre-specified radar threshold, and also how fragile that information is. At −17 dB the wet-window signature covers 2.91 percentage points more of the grid than the dry-window signature, but the net difference changes sign at −16 dB, and more than half of the dry-only pixels lie within 1 dB of the threshold. The operating point was not tuned, yet the sensitivity analysis shows that a defensible statement must be limited to "low-backscatter signatures under this threshold and this processing" rather than "water area changed". The dry and wet radar processing chains also differ in RTC backend, DEM resampling and look count; terrain correction materially affects backscatter (Small, 2011), so even the observed-window contrast is not a clean seasonal comparison. Radar geometry, shadow, speckle, mixed pixels and sub-canopy water further limit interpretation. These cautions mirror wider findings that water-detection performance varies with sensor, season and vegetation (Tulbure et al., 2016; Slagter et al., 2019; Bhaga et al., 2020).

Most importantly, observed water is not an ecosystem class. A low-backscatter pixel in two 2018 windows cannot establish whether the ecosystem is a river, a natural pond, a reservoir, a marsh, a swamp or a seasonally inundated floodplain. Those classes are distinguished by connectivity, origin, engineering, canopy structure and seasonality, none of which is resolved by a two-window backscatter threshold. Nor can two windows establish water permanence or hydroperiod; the project's permanence attribute requires at least two distinct seasons and was never assigned. A descriptive difference between wet and dry signatures must not be reported as flood extent, seasonal water-area change, drought impact or climate-change effect.

### 6.3 Weak labels, separability and explicit refusal

The Task 42 experiment shows why weak-label modelling cannot be treated as a shortcut to a six-class map. The weak class-4 and class-6 labels are satellite-derived candidates from layers with different dates and legends (2018 observed windows, WorldCover 2021, static GLWD v2 composite). The models achieve high agreement with those weak labels in a spatially held-out band (168/174, 96.55%; 119/123, 96.75%), but this is agreement with labels generated from related evidence, not accuracy against reality. In the combined map, most weak-model responses are absorbed into conflicts with the Task 41 class-1 baseline or with each other: 5,844 pixels remain unresolved and only 83 class-4 and 311 class-6 pixels survive as mapped classes. That is an honest statement of weak separability among channels, marshes and floodplains under the available features; it is not a map of where marshes or floodplains are.

The refusal to fit classes 2, 3 and 5 follows directly from the evidence criteria. Standing-water geometry does not prove natural origin (class 2); no documented GDW barrier or reservoir intersects the cell (class 3; nearest barrier about 98.7 km away), and engineered origin cannot be inferred from shape; and ten GLWD forested-wetland components with at most minority WorldCover tree cover do not demonstrate woody canopy over hydric soils (class 5). Ordinary forest is not equated with swamp, and small unrecorded impoundments cannot be excluded. The difficulty of distinguishing detailed wetland classes is consistent with the literature: Garba et al. (2023) reported less certainty for small patches and some classes; Peng et al. (2023) reported lower agreement for detailed classes despite high broad-class agreement; Slagter et al. (2019) found reduced performance in densely vegetated wetlands. Global products cannot settle these distinctions because they disagree with one another in class-specific ways (Venter et al., 2022; Chaaban et al., 2022).

### 6.4 Seasonality, wet-window data quality and processing comparability

Seasonality defines class 6 and is central to marsh and floodplain behaviour, so wet-window observations are not optional. At OBU the only usable wet optical scene (2018-10-27) had 57.97% cloud and yielded finite reflectance over just 22.22% of the grid; no pixel met the optical support floor of three acquisitions and two bins. The stored indices were physically impossible (values in the hundreds or thousands), and even after bounded repair only 4.78–10.57% of the grid had finite indices. This failure is a data-quality finding, not evidence that wet optical data are generally unusable: it reflects one scene and one processing route under the project's constraints. It does mean that no wet-season optical feature frame existed for OBU and that seasonal class 6 could not be learned from primary features.

Wet Sentinel-1 was complete but came from a different processing backend than the dry data. The project's decision not to mix them is methodologically sound, but it leaves the pilot without a comparable seasonal radar pair. Cloud and data gaps are a recognised challenge for optical surface-water and drought monitoring (Bhaga et al., 2020), and Li et al. (2026) note that cloud and image gaps increase uncertainty in African wetland records, especially for earlier periods. For the national phase, a harmonised processing chain and a seasonal observation design with adequate support are prerequisites, not optional refinements.

### 6.5 Reference scarcity, open-source limits and design-based inference

The pilot's most important limitation is the absence of independent reference labels. The reference design was developed before modelling: a terrain-stratified candidate frame, an expanded spatially blocked frame of 1,810 sites, a blind interpretation package with two independent readings and adjudication, and an explicit minimum of 30 training and 15 independent validation records per class. Task 39 inspected all 150 original candidate sites on dated non-Sentinel imagery, found only five river/stream review matches and no class-2–6 matches, and accepted none, because visual questions about a channel thread, bar or seasonal contrast are not verified ecosystem labels. The later local blind-review submissions were similarly insufficient: blank proposed class, low confidence and high uncertainty. The public release therefore remains at 0 accepted.

This is not a temporary technical glitch. The project's open-source evidence rule excludes several sources that could otherwise help: CBERS-4, Landsat and PALSAR-2 displays are independent of Sentinel predictors and are useful for screening, but their resolution and lack of independent human readings mean they do not qualify as independent validation references; WorldCover is Sentinel-derived and therefore not independent of Sentinel observations; GLWD v2 is a harmonised static composite; global products are not reference truth (Venter et al., 2022; Chaaban et al., 2022). Dated 2018 open imagery at sub-3 m was not available for the pilot through the checked open archives: OpenAerialMap returned zero records, Esri Wayback metadata did not yield 2018 captures, and Maxar Open Data events did not cover OBU. Ramsar geometry was inaccessible (HTTP 403), and no field records were available. A defensible national assessment will require a funded, independent reference programme with field or expert image interpretation at appropriate scale and documented rights, or authoritative inventories that meet the same criteria.

Design-based inference also imposes requirements that are independent of label quality. A probability sample of reference units is needed to estimate accuracy and area without bias (Stehman, 2000; Olofsson et al., 2014). The Task 41 class-1 shortlist was purposive and its background was a non-bank subset, so the 22,102-pixel response cannot be converted into an unbiased area estimate. The 1,810-site frame includes a probability component and a spatially spaced enrichment component, but no accepted labels exist to re-partition or weight it. Spatial stratification can improve precision once a proper frame and labels exist (Dong et al., 2022); it cannot correct for their absence.

### 6.6 Contribution relative to the literature

The mandated papers frame the problem but do not resolve it for a Nigerian national 2018–2025 assessment. Garba et al. (2023) provides the regional reference for 10 m Sentinel-based wetland mapping in southern Nigeria (29,924 km² of wetlands, 88% reported wetland/non-wetland accuracy with 900 training and 600 held-out points, about 20% of patches smaller than 1 km²) and shows both the value of Sentinel fusion and the uncertainty attached to small patches and classes. Its scope is southern Nigeria, its classification is not the six-class inland scheme, and it is not a 2018–2025 time series. Akinyemi and Ifejika Speranza (2025) supplies national-scale motivation through reported wetland decline from 7% to 3.7% and cropland expansion from 22% to 37% between 2000 and 2022 across seven agroecological zones; it uses 30 m Landsat-derived land cover, and its abstract does not establish an accuracy design or annual maps. Sogno et al. (2024) adds continental surface-water trends and a driver-discovery framework for selected major lakes and reservoirs; it does not license extrapolating driver findings to Nigerian freshwater ecosystems. Li et al. (2026) reports a net +0.50% inland wetland change and −9.64% coastal change for Africa, with a 70/30 training/held-out design and about 270,000 sample points, demonstrating that inland and coastal trajectories can diverge and that validation design matters; its continental scale, 30 m resolution, periods and definitions differ from the present project. Akinpelu et al. (2025) is recorded only as a bibliographic reference to Nigerian stream macroinvertebrate and riparian land-use research; because its abstract and full text were not obtained, no result from it is used.

The supporting literature reinforces three design choices in this manuscript. First, multi-sensor time series improve wetland characterisation over single dates, but class- and vegetation-specific limitations persist (Slagter et al., 2019; Peng et al., 2023; Tulbure et al., 2016). Second, independent validation and probability sampling are not optional add-ons; they determine what can be claimed about accuracy and area (Stehman, 2000; Olofsson et al., 2014; Dong et al., 2022). Third, area and configuration should be treated separately, and many landscape metrics are redundant or scale-dependent (Hargis et al., 1998; Wang et al., 2014), so a national fragmentation or dynamics analysis must build on a validated map rather than precede it. The present work adds value less by claiming a new product than by making these constraints explicit and reproducible for the Nigerian setting.

### 6.7 Environmental pressures: what can and cannot be said

The national objective includes environmental pressures, and the literature supports plausible pressure domains: conversion of wetlands to cropland and settlements (Akinyemi and Ifejika Speranza, 2025), loss of riparian forest (Borisade et al., 2021), land-use effects on bank stability (Okeke et al., 2022), urban expansion (Koko et al., 2021), local land-cover change (Onuegbu and Egbu, 2024), upstream surface-water and agricultural drivers for selected water bodies (Sogno et al., 2024), hydroclimatic variability and drought (Bhaga et al., 2020), and precipitation-product limitations relevant to climate covariates (Shen et al., 2020). These establish why pressures matter and how a future national analysis might be designed; they do not establish which pressures affect Nigerian inland freshwater ecosystems, where, or by how much.

The OBU pilot cannot answer any pressure question. Its only relevant observation is descriptive co-location: 36,039 of 220,050 GLWD code-33 positions coincide with WorldCover cropland, and 34 of 126 legacy candidates with code 33 have WorldCover cropland. Those layers date from different periods (GLWD v2 ~1984–2020 composite; WorldCover 2021) and scales (~500 m vs 10 m), use different class concepts, and include no temporal sequence of land conversion or hydrological response. The co-location is therefore a prompt for a properly designed analysis, not evidence of wetland conversion or of cropland pressure. Nor can this pilot test fragmentation or connectivity effects, since the exploratory maps are unvalidated and dominated by non-class codes.

A future national pressure design should: (i) map freshwater ecosystem states and classes with validated, harmonised time series; (ii) define pressure indicators temporally matched to those observations (cropland and settlement cover, riparian canopy loss, upstream surface-water change, precipitation and drought indices, water infrastructure); (iii) account for spatial and hydrological dependence; and (iv) avoid causal language unless the design supports identification. Treating associations as causal will be especially tempting where wetland decline and cropland expansion co-occur in national land-cover statistics (Akinyemi and Ifejika Speranza, 2025); the pilot's own experience shows why that temptation must be resisted.

### 6.8 Requirements for the national 2018–2025 assessment

Scaling from one 100.31 km² pilot to Nigeria requires addressing five independent bottlenecks:

1. **National observation design.** The national template needs tiles spanning all intersections of Nigeria's area, with adequate dry and wet-season observations per tile. The WorldCover coverage audit already shows 16 of 17 tiles unacquired; analogous completeness checks are needed for every primary source. One cell cannot support national inference, and national vector coverage cannot substitute for complete observation coverage.
2. **Harmonised preprocessing.** Dry and wet Sentinel-1 must use a single comparable RTC chain, DEM and resampling; Sentinel-2 seasonal compositing must meet explicit acquisition, bin and cloud criteria. The current wet optical scene and the wet radar chain are not adequate.
3. **Independent reference data.** The 30 training + 15 independent validation records per class target implies 270 usable records across six classes before buffers and exclusions; with real-world attrition, the frame must be expanded accordingly. The 1,810-site frame is a start, but every record needs two independent, documented human interpretations with dated evidence and rights. Funding and governance for this work, not additional modelling, are the critical near-term need.
4. **Validation-led reporting.** Accuracy, class areas and change estimates must come from a probability-based design with independent labels, analysed with established design-based methods (Stehman, 2000; Olofsson et al., 2014). Until then, only descriptive diagnostic statements are permissible.
5. **Separate pressure analysis.** Pressure attribution must be a distinct, clearly labelled component with temporally matched covariates and an identification strategy; it should be published only after the underlying state and class products are validated.

### 6.9 Implications for practice and policy

Because no validated map exists, no operational, regulatory or investment decision should rely on the OBU exploratory maps, the weak probability surfaces or the observed-window diagnostic as if they were an ecosystem inventory. Their value is diagnostic and methodological: they show where the pipeline works, where evidence fails and what data must be acquired. A national monitoring programme would benefit from treating reference collection and harmonised preprocessing as long-term infrastructure rather than one-off project tasks, and from publishing provenance, uncertainty and non-class codes alongside any future map so that users can see unresolved conflicts instead of mistaking them for data.

---

## 7. Limitations

1. **National objectives were not executed.** No national classification, national reference set, 2018–2025 time series, national map or pressure analysis was produced. The single OBU cell is not a probability sample of Nigeria.
2. **Zero independent reference evidence.** Independently accepted reference labels = 0 and independent validation sites = 0. No accuracy, precision, recall, F1, IoU, kappa, unbiased area or validated change statistic can be reported for any OBU model.
3. **Provisional and weak labels are not validation.** Task 41 labels are AI-assisted provisional interpretations; Task 42 labels are weak satellite-derived candidates built from layers with mixed dates. Holdout agreements (28/28; 168/174, 96.55%; 119/123, 96.75%) measure consistency with those non-independent labels, not accuracy or generalisation.
4. **Non-probability sampling in Task 41.** The class-1 shortlist was purposive (69 of 106 bank-interior candidates screened; 37 unadjudicated) and the background sample was a random non-bank subset; areas and threshold sensitivities are exploratory model responses, not unbiased estimates.
5. **Three of six classes were not modelled.** Classes 2 (natural origin not evidenced), 3 (no documented impoundment) and 5 (no corroborated swamp sites) were refused; the combined map contains no class-2, class-3 or class-5 responses.
6. **Wet-season data are inadequate for classification.** Wet optical cover is 22.22% finite, 0 pixels meet the optical floor, stored indices are physically invalid and repaired indices cover 4.78–10.57%. Wet radar uses an incompatible RTC chain and was not combined with dry radar. Seasonal dynamics, sub-canopy water and hydroperiod were not learned or mapped.
7. **Observed water is descriptive and threshold-sensitive.** The −17 dB diagnostic is not a validated water map; the net wet-minus-dry difference reverses at −16 dB, 9,475 pixels are within ±1 dB of the threshold and 53.75% of dry-only pixels are near threshold. It cannot establish permanence, hydroperiod or change attribution.
8. **Class separability is weak.** The combined exploratory map leaves 5,844 pixels in unresolved conflict (2.34% of valid support) and only 83 class-4 and 311 class-6 pixels survive as mapped classes from 8,830 and 9,385 responses. The 0.20 probability-margin rule is a transparent heuristic, not a validated resolution of ecological ambiguity.
9. **Context layers differ in date, scale and legend.** GLWD v2 is a static multi-period 15 arc-second composite, WorldCover is 2021 and Sentinel-derived, and the WorldCover national coverage is 1 of 17 tiles. Co-location counts cannot be interpreted as 2018 conditions or as pressure measurements.
10. **Access constraints and source limits.** Ramsar endpoints returned HTTP 403 (no Ramsar geometry or designation inference); GWL_FCS30D 2018 was not acquired (Zenodo HTTP 403); the project used open-source evidence only, without field records, expert photographs, commercial sub-3 m imagery or restricted layers. OpenAerialMap, GBIF and iNaturalist yielded no qualifying 2018 site evidence for the checked searches.
11. **Statistical and causal limits.** Impurity-based feature importances may reflect sampling design, terrain shortcuts and collinearity and are not causal. No pressure association or causal effect was estimated. No uncertainty interval accompanies any area or pixel count because no probability-based reference design exists.
12. **Drafting and provenance.** This is a first complete draft; author contributions, funding and any institutional declarations must be finalised by the author team before submission. Numerical claims are tied to repository source files in the claim–evidence ledger, but the manuscript has not undergone external peer review.

---

## 8. Conclusion

This manuscript set out the national design for assessing the spatiotemporal dynamics, classification and environmental pressures of inland freshwater ecosystems in Nigeria over 2018–2025, and reported the first bounded pilot in the Obubra cell. **The national objectives remain unexecuted**, and the pilot does not yield a validated six-class map. The decisive result is evidential: **0 independently accepted references and 0 independent validation sites** were obtained; the public reference release contains no accepted labels.

Within those limits, the pilot produced reproducible descriptive and exploratory results. A Sentinel-1 VV diagnostic at −17 dB found water signatures over 7.42% of the grid in the dry window and 8.68% in the wet window, with a threshold-sensitive net difference that reversed at −16 dB and cannot be attributed to environmental change. An exploratory class-1 model fitted to 126 provisional labels produced 22,102 pixels of class-1 response in a standalone map and 28/28 agreement with provisional holdout labels; weak-label exploratory models for freshwater marshes and floodplains produced weak agreement of 96.55% and 96.75%, but those figures are consistency checks, not accuracy. Natural lakes and ponds, reservoirs and impoundments, and freshwater swamps were not modelled because the required origin, infrastructure or canopy evidence was absent. The combined exploratory map left 5,844 pixels in unresolved conflict and 5,741 pixels as candidate evidence only for unfitted classes. Wet optical support covered 22.22% of the grid with 0 pixels meeting the optical floor, and dry and wet Sentinel-1 chains were not comparable.

The path to a defensible national 2018–2025 assessment is therefore clear even though the destination is not yet reached: complete national observation coverage; harmonised dry and wet processing; a funded, independent, two-reader reference programme meeting at least 30 training and 15 validation records per class; probability-based design-based estimation; and a separate, temporally matched pressure analysis. Until those conditions are met, the OBU maps and numbers should be cited only with their exploratory, unvalidated status and should not be used as an ecosystem inventory, an area estimate, a water-permanence measure or evidence of environmental pressure.

---

## Data availability

The analyses in this manuscript use publicly available data and project-generated products archived in the project repository `001lowizi/nigeria-freshwater-dynamics-2018-2025` (branch `main`). The repository state analysed here corresponds to code through Task 42 (commit `e8c17dc2821242500ba145bc092d42a6dcacb4b6`), with Task 43 adding this manuscript, the claim–evidence ledger, the figure/table register and the readiness gate. OBU processed rasters, tables, candidate registers, weak labels, models (joblib artifacts), maps and provenance files are stored under `outputs/{geotiffs,tables,reference,models,maps,geopackage}/PILOT-OBU-2018-*`. Task 38 public context layers and Task 39 historical visual evidence are described in their source manifests and reports. Primary third-party data are not redistributed in the repository where licence or size prevents it; they can be obtained from the original providers under the terms listed in **Table 2**:

- Copernicus Sentinel-1/2 (2018) and Copernicus DEM GLO-30: European Space Agency / Copernicus; DEM DOI `10.5270/ESA-c5d3d65`.
- geoBoundaries Nigeria ADM0/ADM1 (boundaryYear 2022, build 2026-11-02): `https://www.geoboundaries.org/` (CC BY 4.0).
- HydroATLAS Nigeria package (`hydroatlas-nga`): `https://data.humdata.org/dataset/hydroatlas-nga` (CC BY 4.0 collective database; attributes CC BY 4.0 or ODbL 1.0, per HydroATLAS technical documentation v1.0.1).
- Global Dam Watch database v1.0: `https://doi.org/10.6084/m9.figshare.25988293.v1` (CC BY 4.0; incorporates data from the GDW database © Global Dam Watch (2024)).
- GLWD v2.0 combined classes: `https://doi.org/10.6084/m9.figshare.28519994.v1` (CC BY 4.0).
- ESA WorldCover 2021 v200: `https://doi.org/10.5281/zenodo.7254221` (CC BY 4.0; © ESA WorldCover project 2021; contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium).
- Landsat Collection 2 Level-2: USGS EROS, `https://doi.org/10.5066/P9C7I13B` (Landsat 7 ETM+) and `https://doi.org/10.5066/P9OGBGM6` (Landsat 8–9 OLI/TIRS), public domain.
- CBERS-4 (INPE, Brazil Data Cube; CC BY 4.0), ALOS-2 PALSAR-2 (JAXA/EORC; ownership acknowledged), OpenStreetMap (ODbL 1.0, © OpenStreetMap contributors) and Copernicus DEM attribution requirements are recorded in the Task 39 report and the `outputs/reference/PILOT-OBU-2018-TASK39/` package.
- Ramsar Sites Information Service geometry: not used (HTTP 403 at the time of access; no geometry or designation inference).
- GWL_FCS30D 2018: not acquired, not used; optional weak context only.

Confidential human-review submissions and reviewer identities are not public and are not included in the repository. No new national data were generated.

## Code availability

All code required to reproduce the reported computations is in the project repository `001lowizi/nigeria-freshwater-dynamics-2018-2025` (branch `main`). Relevant modules include `pilot/classification/` (frozen legend, observed-water diagnostic, Task 39 review intake, Task 41 exploratory model, Task 42 candidate/gate/model/combined-map pipeline), `pilot/acquisition/` (Task 38, Task 39 and Task 42 acquisition/verification tools), `pilot/processing/` (feature quality, repair and products) and `pilot/cartography/` (Task 38 maps). Reproducible entry points include:

```text
python -X utf8 -m pilot.classification.task41_exploratory --root .
python -X utf8 -m pilot.classification.task42_remaining_classes --root .
python -X utf8 -m pilot.classification.task39_review --help
python -X utf8 -m unittest tests.test_task41_exploratory tests.test_task42_remaining_classes tests.test_task43_manuscript -v
```

The computational environment recorded for the model runs was Python 3.12.10, scikit-learn 1.10.0, NumPy 2.5.5, rasterio 1.5.2 and joblib 1.6.0. Output manifests pin byte sizes and SHA-256 hashes for every tracked Task 41 and Task 42 product; the ledger and register accompanying this manuscript pin the source of each reported number and each displayed figure/table.

## Declarations

**Ethics approval and consent to participate.** This study is a desk-based remote-sensing and public-data analysis and did not involve human-subject experiments, biological sampling or field interventions requiring ethics approval. The human blind-review workflow operated under the project's Task 39 protocol; no reviewer identities or private submissions are reported or committed.

**Consent for publication.** Not applicable; no individual person's data are included.

**Competing interests.** The author team has not recorded competing interests in the repository. A final competing-interests statement must be confirmed by all authors before submission.

**Funding.** No project-specific funding information is recorded in the repository at the time of drafting. A funding statement must be completed by the author team before submission.

**Authors' contributions.** The author list and CRediT contribution statement must be completed by the author team before submission. This draft was prepared within the project workflow and is accompanied by a claim–evidence ledger that maps numerical and interpretive claims to repository source files.

**Acknowledgements.** The study uses modified Copernicus Sentinel data (2018, 2021) and Copernicus DEM GLO-30. It incorporates data from the GDW database © Global Dam Watch (2024). ESA WorldCover 2021 v200: © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. HydroATLAS/HydroSHEDS data are used under CC BY 4.0 (collective database) with attribution to Linke et al. (2019), Lehner et al. (2022) and Messager et al. (2016). GLWD v2.0 data are used under CC BY 4.0. geoBoundaries data are used under CC BY 4.0. Landsat imagery is courtesy of the U.S. Geological Survey. CBERS-4 data are provided by INPE via Brazil Data Cube under CC BY 4.0. ALOS-2 PALSAR-2 data are © JAXA/EORC and are acknowledged accordingly. OpenStreetMap data are © OpenStreetMap contributors (ODbL 1.0). We thank the developers of the open-source geospatial and machine-learning tools used in the pipeline.

**Use of AI-assisted tools.** Provisional visual screening labels in Task 41 were produced with AI-assisted interpretation of historical displays and are explicitly not independent human readings; this draft was prepared with AI-assisted tooling. All numerical claims are tied to repository source files in the claim–evidence ledger, and AI assistance was not treated as a substitute for independent human reference interpretation or peer review.

---

## References

Akinyemi, F.O. and Ifejika Speranza, C. (2025) Land transformation across agroecological zones reveals expanding cropland and settlement at the expense of tree-cover and wetland areas in Nigeria. *Geo-spatial Information Science* 28(3), 945–965. https://doi.org/10.1080/10095020.2024.2362759 (published online 2024)

Akinpelu, O.T., Arimoro, F.O., Ayanwale, A.V., Chukwuemeka, V.I., Adedapo, A.M. and Akindele, E.O. (2025) Comparative investigation provides further insights on how riparian deforestation and different land uses impact the distribution of freshwater macroinvertebrates in Nigerian streams. *Ecohydrology & Hydrobiology* 25(1), 90–105. https://doi.org/10.1016/j.ecohyd.2024.01.006 (bibliographic record only; no findings used)

Bhaga, T.D., Dube, T., Shekede, M.D. and Shoko, C. (2020) Impacts of climate variability and drought on surface water resources in sub-Saharan Africa using remote sensing: a review. *Remote Sensing* 12(24), 4184. https://doi.org/10.3390/rs12244184

Borisade, T.V., Odiwe, A.I., Akinwumiju, A.S., Uwalaka, N.O. and Orimoogunje, O.O.I. (2021) Assessing the impacts of land use on riparian vegetation dynamics in Osun State, Nigeria. *Trees, Forests and People*. https://doi.org/10.1016/j.tfp.2021.100099

Chaaban, F., El Khattabi, J. and Darwishe, H. (2022) Accuracy assessment of ESA WorldCover 2020 and ESRI 2020 land cover maps for a region in Syria. *Journal of Geovisualization and Spatial Analysis* 6(2), 31. https://doi.org/10.1007/s41651-022-00126-w

Copernicus DEM (2022) *Copernicus Global Digital Elevation Model (GLO-30)*. European Space Agency and Airbus. https://doi.org/10.5270/ESA-c5d3d65

Dong, S., Guo, H., Chen, Z., Pan, Y. and Gao, B. (2022) Spatial stratification method for the sampling design of LULC classification accuracy assessment: a case study in Beijing, China. *Remote Sensing* 14(4), 865. https://doi.org/10.3390/rs14040865

Du, J., Kimball, J.S., Galantowicz, J.F., Kim, S.-B., Chan, S. and Reichle, R.H. (2018) Assessing global surface water inundation dynamics using combined satellite information from SMAP, AMSR2 and Landsat. *Remote Sensing of Environment*. https://doi.org/10.1016/j.rse.2018.04.054

Garba, S.I., Ebmeier, S.K., Bastin, J.-F., Mollicone, D. and Holden, J. (2023) Wetland mapping at 10 m resolution reveals fragmentation in southern Nigeria. *Wetlands Ecology and Management* 31(3), 329–345. https://doi.org/10.1007/s11273-023-09919-2

geoBoundaries (2026) *geoBoundaries Nigeria ADM0 and ADM1*, boundaryIDs NGA-ADM0-39225661 and NGA-ADM1-27671186 (source GRID3, boundaryYear 2022), buildDate 2026-11-02. https://www.geoboundaries.org/

Global Dam Watch (2024) *Global Dam Watch database version 1.0*. figshare. https://doi.org/10.6084/m9.figshare.25988293.v1

Hargis, C.D., Bissonette, J.A. and David, J.L. (1998) The behavior of landscape metrics commonly used in the study of habitat fragmentation. *Landscape Ecology* 13(3), 167–186. https://doi.org/10.1023/A:1007965018633

Koko, A.F., Wu, Y., Abubakar, G.A., Hamed, R. and Alabsi, A.A.N. (2021) Analyzing urban growth and land cover change scenario in Lagos, Nigeria using multi-temporal remote sensing data and GIS to mitigate flooding. *Geomatics, Natural Hazards and Risk*. https://doi.org/10.1080/19475705.2021.1887940

Lehner, B. (2022) *HydroATLAS Technical Documentation v1.0.1*. HydroSHEDS / McGill University.

Lehner, B., Anand, M., Fluet-Chouinard, E., et al. (2025a) Mapping the world's inland surface waters: an upgrade to the Global Lakes and Wetlands Database (GLWD v2). *Earth System Science Data* 17, 2277–2329. https://doi.org/10.5194/essd-17-2277-2025

Lehner, B., Anand, M., Fluet-Chouinard, E., Tan, F., Aires, F., Allen, G.H., et al. (2025b) *Global Lakes and Wetlands Database (GLWD) version 2.0*. figshare. https://doi.org/10.6084/m9.figshare.28519994.v1

Lehner, B., Beames, P., Mulligan, M., Zarfl, C., De Felice, L., van Soesbergen, A., et al. (2024) The Global Dam Watch database of river barrier and reservoir information for large-scale applications. *Scientific Data* 11, 1069. https://doi.org/10.1038/s41597-024-03752-9

Lehner, B., Messager, M.L., Korver, M.C. and Linke, S. (2022) Global hydro-environmental lake characteristics at high spatial resolution. *Scientific Data* 9, 351. https://doi.org/10.1038/s41597-022-01425-z

Li, A., Chen, S., Song, K., Zhang, Y., Wang, Z. and Mao, D. (2026) African inland wetland area on the rise during the 21st century. *Nature Communications* 17(1), 3600. https://doi.org/10.1038/s41467-026-70480-6

Linke, S., Lehner, B., Ouellet Dallaire, C., et al. (2019) Global hydro-environmental sub-basin and river reach characteristics at high spatial resolution. *Scientific Data* 6, 283. https://doi.org/10.1038/s41597-019-0300-6

Messager, M.L., Lehner, B., Grill, G., Nedeva, I. and Schmitt, O. (2016) Estimating the volume and age of water stored in global lakes using a geo-statistical approach. *Nature Communications* 7, 13603. https://doi.org/10.1038/ncomms13603

Okeke, C.A.U., Uno, J., Academe, S., Emenike, P.C., Abam, T.K.S. and Omole, D.O. (2022) An integrated assessment of land use impact, riparian vegetation and lithologic variation on streambank stability in a peri-urban watershed (Nigeria). *Scientific Reports*. https://doi.org/10.1038/s41598-022-15008-w

Olofsson, P., Foody, G.M., Herold, M., Stehman, S.V., Woodcock, C.E. and Wulder, M.A. (2014) Good practices for estimating area and assessing accuracy of land change. *Remote Sensing of Environment* 148, 42–57. https://doi.org/10.1016/j.rse.2014.02.015

Onuegbu, F.E. and Egbu, A.U. (2024) Employing post classification comparison to detect land use cover change patterns and quantify conversions in Abakaliki LGA Nigeria from 2000 to 2022. *Scientific Reports*. https://doi.org/10.1038/s41598-024-59056-w

OpenStreetMap contributors (2017–2018) *OpenStreetMap* (snapshots of 31 December 2017 and 31 December 2018). Open Database License 1.0. https://www.openstreetmap.org/copyright

Peng, K., Jiang, W., Hou, P., Wu, Z., Ling, Z. and Wang, X. (2023) Continental-scale wetland mapping: a novel algorithm for detailed wetland types classification based on time series Sentinel-1/2 images. *Ecological Indicators*. https://doi.org/10.1016/j.ecolind.2023.110113

Roberts, D.R., Bahn, V., Ciuti, S., Boyce, M.S., Elith, J., Guillera-Arroita, G., et al. (2017) Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. *Ecography* 40(8), 913–929. https://doi.org/10.1111/ecog.02881

Shen, Z., Yong, B., Gourley, J.J., Qi, W., Lu, D. and Liu, J. (2020) Recent global performance of the Climate Hazards group Infrared Precipitation (CHIRP) with Stations (CHIRPS). *Journal of Hydrology*. https://doi.org/10.1016/j.jhydrol.2020.125284

Slagter, B., Tsendbazar, N.-E., Vollrath, A. and Reiche, J. (2019) Mapping wetland characteristics using temporally dense Sentinel-1 and Sentinel-2 data: a case study in the St. Lucia wetlands, South Africa. *International Journal of Applied Earth Observation and Geoinformation*. https://doi.org/10.1016/j.jag.2019.102009

Small, D. (2011) Flattening gamma: radiometric terrain correction for SAR imagery. *IEEE Transactions on Geoscience and Remote Sensing* 49(8), 3081–3093. https://doi.org/10.1109/TGRS.2011.2120616

Sogno, P., Klein, I., Uereyen, S., Bachofer, F. and Kuenzer, C. (2024) Surface water dynamics of Africa: analysing continental trends and identifying drivers for major lakes and reservoirs. *International Journal of Remote Sensing* 45(24), 9538–9568. https://doi.org/10.1080/01431161.2024.2412802

Stehman, S.V. (2000) Practical implications of design-based sampling inference for thematic map accuracy assessment. *Remote Sensing of Environment* 72(1), 35–45. https://doi.org/10.1016/S0034-4257(99)00090-5

Tulbure, M.G., Broich, M., Stehman, S.V. and Kommareddy, A.R. (2016) Surface water extent dynamics from three decades of seasonally continuous Landsat time series at subcontinental scale in a semi-arid region. *Remote Sensing of Environment* 178, 142–157. https://doi.org/10.1016/j.rse.2016.02.034

USGS EROS (2020a) *Landsat 7 Enhanced Thematic Mapper Plus Level-2, Collection 2*. U.S. Geological Survey. https://doi.org/10.5066/P9C7I13B

USGS EROS (2020b) *Landsat 8-9 Operational Land Imager / Thermal Infrared Sensor Level-2, Collection 2*. U.S. Geological Survey. https://doi.org/10.5066/P9OGBGM6

Venter, Z.S., Barton, D.N., Chakraborty, T., Simensen, T. and Singh, G. (2022) Global 10 m land use land cover datasets: a comparison of Dynamic World, World Cover and Esri Land Cover. *Remote Sensing* 14(16), 4101. https://doi.org/10.3390/rs14164101

Wang, X., Blanchet, F.G. and Koper, N. (2014) Measuring habitat fragmentation: an evaluation of landscape pattern metrics. *Methods in Ecology and Evolution*. https://doi.org/10.1111/2041-210X.12198

Zanaga, D., Van De Kerchove, R., Daems, D., et al. (2022) *ESA WorldCover 10 m 2021 v200*. Zenodo. https://doi.org/10.5281/zenodo.7254221

---

## Figure captions

**Figure 1.** National context and source coverage. Nigeria, state boundaries, WorldCover 3° tile coverage and the OBU pilot inset. This map shows the location and coverage status of source data only; it is not a national observation or classification product. Source: Task 38 Map D ([PNG](../../outputs/maps/PILOT-OBU-2018-TASK38/map_D_national_context_and_source_coverage.png), [PDF](../../outputs/maps/PILOT-OBU-2018-TASK38/map_D_national_context_and_source_coverage.pdf)).

**Figure 2.** Study-area location of the OBU pilot cell in Nigeria, with Cross River and Ebonyi state context. Source: Task 26 Map C ([PNG](../../outputs/maps/PILOT-OBU-2018-DRY/map_C_nigeria_study_area_location.png), [PDF](../../outputs/maps/PILOT-OBU-2018-DRY/map_C_nigeria_study_area_location.pdf)).

**Figure 3.** Observed-window water signatures and observation support at OBU. Descriptive Sentinel-1 VV threshold diagnostic only; not a validated water map, flood extent, permanence or ecosystem classification. Source: Task 38 Map A ([PNG](../../outputs/maps/PILOT-OBU-2018-TASK38/map_A_observed_window_water_and_support.png), [PDF](../../outputs/maps/PILOT-OBU-2018-TASK38/map_A_observed_window_water_and_support.pdf)).

**Figure 4.** Independent hydrography, GLWD v2 wetland context and ESA WorldCover 2021 land-cover context at OBU. Context layers only; not reference labels and not validation. Source: Task 38 Map B ([PNG](../../outputs/maps/PILOT-OBU-2018-TASK38/map_B_independent_hydrography_and_wetland_context.png), [PDF](../../outputs/maps/PILOT-OBU-2018-TASK38/map_B_independent_hydrography_and_wetland_context.pdf)).

**Figure 5.** Candidate strata and independent-context screening for the 150 legacy candidate sites. Candidate-target strata are screening categories, not ecosystem labels. Source: Task 38 Map C ([PNG](../../outputs/maps/PILOT-OBU-2018-TASK38/map_C_candidate_independent_context_screening.png), [PDF](../../outputs/maps/PILOT-OBU-2018-TASK38/map_C_candidate_independent_context_screening.pdf)).

**Figure 6.** Exploratory, unvalidated Task 41 supported-class map for provisional class 1 (rivers and streams) versus training background, with withheld pixels. Code 0 is background response only, not an ecosystem class. Source: Task 41 ([PNG](../../outputs/maps/PILOT-OBU-2018-TASK41/task41_supported_class1_map_exploratory.png), [PDF](../../outputs/maps/PILOT-OBU-2018-TASK41/task41_supported_class1_map_exploratory.pdf)).

**Figure 7.** Task 42 combined exploratory map for fitted classes 1, 4 and 6, with explicit non-class codes (253 unsupported-class candidate evidence; 254 unresolved conflict; 255 withheld). Provisional and unvalidated; not a six-class map. Source: Task 42 ([PNG](../../outputs/maps/PILOT-OBU-2018-TASK42/task42_combined_exploratory_map.png), [PDF](../../outputs/maps/PILOT-OBU-2018-TASK42/task42_combined_exploratory_map.pdf)).

**Figure 8.** Candidate evidence for unfitted classes 2, 3 and 5 at OBU. No model was fitted for these classes; this is evidence-only, not a class map. Source: Task 42 ([PNG](../../outputs/maps/PILOT-OBU-2018-TASK42/task42_unsupported_candidate_evidence.png), [PDF](../../outputs/maps/PILOT-OBU-2018-TASK42/task42_unsupported_candidate_evidence.pdf)).

**Figure 9.** Weak exploratory class-4 (freshwater marshes) probability surface at OBU. Uncalibrated model response to weak satellite-derived labels; not accuracy-assessed and not a validated marsh map. Source: Task 42 ([PNG](../../outputs/maps/PILOT-OBU-2018-TASK42/task42_class4_probability_map.png), [PDF](../../outputs/maps/PILOT-OBU-2018-TASK42/task42_class4_probability_map.pdf)).

**Figure 10.** Weak exploratory class-6 (seasonally inundated floodplains) probability surface at OBU. Uncalibrated model response to weak satellite-derived labels; not accuracy-assessed and not a validated floodplain map. Source: Task 42 ([PNG](../../outputs/maps/PILOT-OBU-2018-TASK42/task42_class6_probability_map.png), [PDF](../../outputs/maps/PILOT-OBU-2018-TASK42/task42_class6_probability_map.pdf)).

**Figure S1.** Locations of Task 41 provisional screening labels (training, buffer, holdout and feature-gated samples) for the exploratory class-1 baseline. Provisional labels only; not independent reference data and not validation. Source: Task 41 ([PNG](../../outputs/maps/PILOT-OBU-2018-TASK41/task41_training_sample_locations.png), [PDF](../../outputs/maps/PILOT-OBU-2018-TASK41/task41_training_sample_locations.pdf)).

---

*Manuscript drafted as Task 43. All numerical claims are linked to source files in [claim_evidence_ledger.csv](claim_evidence_ledger.csv); all figures and tables are indexed in [figure_table_register.csv](figure_table_register.csv). Scientific status: internal review draft; not submission-ready pending independent reference data and validation. See [task43_final_scientific_readiness_and_manuscript_gate.md](../reports/task43_final_scientific_readiness_and_manuscript_gate.md).*
