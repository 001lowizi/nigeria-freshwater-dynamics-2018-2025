# Task 38 — Public reference data and mapping of the 2018 Obubra pilot cell

**Completed locally:** 2026-12-27 · **Source acquisition:** 2026-12-26 UTC · **Base:** `70758b31d1f484b3beb5fc403ec9afd9d75766fd` on `main`

**Five of 150 sites warrant river/stream review. None qualifies as a verified reference label.** Three of the five are close to a mapped reach and in a coarse river or riverine cell. Two are hundreds of metres from the nearest mapped line. No source resolves the banks and channel geometry at those 2018 sample centres. The review uncovered no site-specific evidence sufficient for the other five classes either.

The two-window Sentinel-1 diagnostic reproduces [Task 37](task37_feature_quality_and_reference_collection.md) at **all 251,275 pixels**. At the fixed −17 dB threshold, observed water signatures occupy 7.4572 km² in the dry window and 8.7212 km² in the wet window. The difference is **+1.2640 km²**; its sign reverses at −16 dB. Of the dry-only cells, **53.75%** lie within 1 dB of the threshold in at least one window. Treat this as a descriptive observation with sensitivity information, not a measured flood extent.

**Start here:** [Map A: observations](../../outputs/maps/PILOT-OBU-2018-TASK38/map_A_observed_window_water_and_support.pdf) · [Map B: public context](../../outputs/maps/PILOT-OBU-2018-TASK38/map_B_independent_hydrography_and_wetland_context.pdf) · [Map C: candidates](../../outputs/maps/PILOT-OBU-2018-TASK38/map_C_candidate_independent_context_screening.pdf) · [Map D: national coverage](../../outputs/maps/PILOT-OBU-2018-TASK38/map_D_national_context_and_source_coverage.pdf) · [Blind interpretation worksheet](../../outputs/tables/PILOT-OBU-2018-TASK38/blind_review_worksheet.csv) · [All output checksums](../../outputs/tables/PILOT-OBU-2018-TASK38/task38_outputs_manifest.json)

## 1. Acquisition and provenance

Task 38 authorised free public downloads and local analysis for the Obubra (OBU) pilot. It superseded Task 37's download restriction for this work. There were **no purchases, paid services, new CDSE/openEO jobs or remote processing charges**. The 11 originals below comprise eight spatial assets and three technical documents, **1,288,128,626 bytes** in all. They are under `data/raw/task38/sources/`; the entire local Task 38 raw tree, including extractions, was 2,447,167,590 bytes. It is excluded from Git. The earlier pilot acquisition ledger still records 518,534,452 bytes; the new public data footprint is reported separately.

Each file name below links to its acquisition URL. The date on every row is **2026-12-26**; times are UTC acquisition records, not dates of observation at a site. The [CSV inventory](../../outputs/tables/PILOT-OBU-2018-TASK38/source_inventory.csv) and [reviewed source manifest](../datasets/task38_source_manifest.json) give exact URLs, dates, publishers, versions, licences, citations, checksums and inspections. The reviewed inventory keeps the original file records and clarifies registry attribution and coverage. Its SHA-256 is `ea97029ff1b4b1d2111e3cdd0e4e927bc255441d7070b51bfc6cc4ce847243a6`; the original local acquisition manifest is `70b2f9ca22f524c30f6cfdec8590dcfb2c86d43dab2027dc1357e208699625e3`.

| File / source URL | Publisher and version | Terms | UTC | Bytes | SHA-256 |
|---|---|---|---|---:|---|
| [NGA ADM0 GeoJSON](https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/NGA/ADM0/geoBoundaries-NGA-ADM0.geojson) | geoBoundaries / William & Mary geoLab, GRID3; `NGA-ADM0-39225661`, 2022, build 2026-11-02 | CC BY 4.0 | 08:19:43 | 311,634 | `6a01e0b075ae00fd9c11e2196794eb0fde9e73ae3110e055f569d0e09330854a` |
| [NGA ADM1 GeoJSON](https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/NGA/ADM1/geoBoundaries-NGA-ADM1.geojson) | geoBoundaries / William & Mary geoLab, GRID3; `NGA-ADM1-27671186`, 2022, build 2026-11-02 | CC BY 4.0 | 08:19:43 | 2,301,348 | `8ee6ff535c6b56ff4455dd45c851bde96b91870255a1176c55457dfb4b4fc8d7` |
| [Nigeria LakeATLAS GPKG](https://data.humdata.org/dataset/133ed255-5559-45db-a92a-a67b15d9ac5f/resource/9d60a473-b308-44f1-90bd-8d4efffa5449/download/nga_lakeatlas.gpkg) | HydroSHEDS / McGill, HDX `hydroatlas-nga`, v1.0 | CC BY 4.0¹ | 07:21:19 | 2,043,904 | `c4cd379b6d2f95243ecf3065f7353a49f07c1cd09faced4496a8faafc6795972` |
| [Nigeria RiverATLAS GPKG](https://data.humdata.org/dataset/133ed255-5559-45db-a92a-a67b15d9ac5f/resource/39dc402a-e9a2-474b-b882-04ff9a1d4ec8/download/nga_riveratlas.gpkg) | HydroSHEDS / McGill, HDX `hydroatlas-nga`, v1.0 | CC BY 4.0¹ | 08:19:51 | 55,844,864 | `7ed2a1db7a64dc3474465c295861bca39591616d189cde76b0a4863427413b73` |
| [Nigeria BasinATLAS GPKG](https://data.humdata.org/dataset/133ed255-5559-45db-a92a-a67b15d9ac5f/resource/e4d6e6e9-c603-474c-8e7b-a10f04b34b13/download/nga_basinatlas.gpkg) | HydroSHEDS / McGill, HDX `hydroatlas-nga`, v1.0 | CC BY 4.0¹ | 08:20:19 | 74,366,976 | `2044a49513eb425f6354266054e720603777e6781be18791f38359538e24f125` |
| [HydroATLAS technical PDF](https://data.humdata.org/dataset/133ed255-5559-45db-a92a-a67b15d9ac5f/resource/34b68458-763e-42bb-bf93-ee2accb5ed95/download/hydroatlas_techdoc_v10_1.pdf) | HydroSHEDS / McGill, B. Lehner, v1.0.1, June 2022 | HDX CC BY¹ | 07:21:31 | 3,656,999 | `0ad77c88140d8a0b569d79d5cceadf727b558a7e422a36b9c394cc593db2ccab` |
| [GDW file geodatabase ZIP](https://ndownloader.figshare.com/files/47913742) | Global Dam Watch consortium, v1.0, 2024-07-25 | CC BY 4.0² | 08:20:44 | 57,476,758 | `5ebb1092e355f1833132be8a16340da7de979314d06aba00e57eb7412884f09f` |
| [GDW technical PDF](https://ndownloader.figshare.com/files/47913739) | Global Dam Watch consortium, v1.0, 2024-07-25 | Database CC BY 4.0² | 07:21:34 | 716,288 | `b299aacbd4744ccf7cd4be7aae1fe0e6f691b9269a02e407a55e87d45cdc1889` |
| [GLWD combined GeoTIFFs ZIP](https://ndownloader.figshare.com/files/54001814) | HydroSHEDS / McGill, GLWD v2.0, 2025-05-23 | CC BY 4.0² | 08:59:46 | 925,253,756 | `5003d9e6603efd5b2e97ab91ef5e4a33c7ada544c73b7fe74d22a08847d88236` |
| [GLWD technical PDF](https://ndownloader.figshare.com/files/54001697) | HydroSHEDS / McGill, GLWD v2.0, 2025-05-23 | Database CC BY 4.0² | 08:20:48 | 2,495,028 | `55c0b22ef0b619da2f6a25239d05df51ac467cf5c959666ababa2d966a30efe8` |
| [WorldCover N06E006 GeoTIFF](https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N06E006_Map.tif) | European Space Agency, 10 m map 2021 v200 | CC BY 4.0 | 09:00:38 | 163,661,071 | `f5c33a6ab42afaffee0e96103e44dd236bf2678eb71b9e17b0a31e83dcac4630` |

¹ The [HDX Nigeria package](https://data.humdata.org/dataset/hydroatlas-nga) lists 2000–2019. Its static networks, water-body inventory and mixed-vintage attributes do not document conditions on a specific 2018 date. [HydroATLAS](https://www.hydrosheds.org/products/hydroatlas) technical documentation §4.1 distinguishes the collective database ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) from individual attributes (CC BY 4.0 or [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) per attribute catalogue). The pilot uses the network and water-body geometry and core identifiers/attributes. See [Linke et al. 2019](https://doi.org/10.1038/s41597-019-0300-6), [Lehner et al. 2022](https://doi.org/10.1038/s41597-022-01425-z) and [Messager et al. 2016](https://doi.org/10.1038/ncomms13603).

² Both technical documents specify the **database** licence in §4.1. The figshare licence fields were empty; no separate PDF redistribution licence was inferred. The three PDFs are local method references without independent spatial coverage. See [GDW v1.0](https://doi.org/10.6084/m9.figshare.25988293.v1), [Lehner et al. 2024](https://doi.org/10.1038/s41597-024-03752-9), [GLWD v2.0](https://doi.org/10.6084/m9.figshare.28519994.v1) and [Lehner et al. 2025](https://doi.org/10.5194/essd-17-2277-2025). **This product incorporates data from the GDW database © Global Dam Watch (2024).**

[WorldCover terms](https://esa-worldcover.org/en/data-access) and [Zanaga et al. 2022](https://doi.org/10.5281/zenodo.7254221): **© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium.** The OBU analysis also contains modified Copernicus Sentinel data (2018). Changes here include spatial selection, reprojection, aggregation, extraction of context fields, diagnostics and rendering. The original source archives are not redistributed.

**Verification.** Local files matched all 11 recorded sizes and SHA-256 values. The four provider MD5 values also matched the local files: GDW ZIP `410d1ed16312ac613975fd092c193c65`, GDW PDF `5b2fc93c384f674414fa711b657bef5e`, GLWD ZIP `aea80ff46211b349ffbaa871442fd0ed`, GLWD PDF `3fbf94b5b6c175dc0cd795eecb4b9ee5`. No provider checksum is implied for the other seven. The acquisition check reopened each container (ZIP CRCs, GeoPackage SQLite checks and layer counts, GeoJSON feature inspection, GeoTIFF metadata, PDF signatures). Processing checked the extracted members against ZIP sizes and CRCs and checked the GLWD class names against the supplied legend. The local acquisition manifest records the original chunked transfers and UTC dates; continuation reused those files.

**Alternatives and access gaps.** Nigeria's LakeATLAS and RiverATLAS subsets supply the relevant HydroLAKES/HydroRIVERS-derived context. A second 763–820 MB global HydroLAKES archive was unnecessary. On 2026-12-26 [RSIS](https://rsis.ramsar.org/), its [export endpoint](https://rsis.ramsar.org/RIS/app/export/) and the [Convention site](https://www.ramsar.org/) returned HTTP 403 to automated requests. There is no Ramsar geometry, designation intersection or inferred site absence here. GLWD supplies a wetland typology, not Ramsar designations. Previously reported problematic Ramsar centroids were not converted to boundaries.

## 2. Spatial coverage and method

The [approved AOI polygon](../../outputs/maps/PILOT-OBU-2018-DRY/PILOT-OBU-2018-DRY_aoi_boundary.geojson) spans **8.284757–8.375235°E, 6.034714–6.125283°N**. Its projected area is **100.3144 km²**. The snapped observation grid is **437 columns × 575 rows**, EPSG:6933, 20 m, affine `(20, 0, 799360, 0, -20, 779980)`, bounds `(799360, 768480, 808100, 779980)`. Raster summaries use **251,275 × 400 m² = 100.5100 km²**. The small excess reflects snapped edges. Vector intersections use the approved polygon. Do not scale the full-grid results to the smaller polygon.

| Source | Nigeria coverage of acquired file | OBU result |
|---|---|---|
| geoBoundaries gbOpen | One ADM0 feature; measured 912,722.24 km² on this boundary. ADM1: 36 states and the FCT. | Fully inside ADM0. Cross River **84.4844 km²** / **124** centres, Ebonyi **15.8300 km²** / **26** centres. |
| LakeATLAS | 710 polygons and 710 companion points, 54 GRanD-linked polygons. | **0** polygons intersect; nearest `Hylak_id=1405745`, type 1, about 0.58 km². A generalised inventory with an approximately 10 ha inclusion threshold misses small water bodies. |
| RiverATLAS | **59,914** reaches in the national package, derived from a 15 arc-second network. | **28** clipped reaches, **55.12 grid km** or **53.74 km in local UTM**. Lines represent generalised paths, not banks or widths. |
| BasinATLAS | 12 levels; **7,142** level-12 polygons. | **5** level-12 basins, combined overlap **100.314 km²**. All 150 sites have a basin ID. |
| Global Dam Watch | Global 41,145 barriers and 35,295 reservoirs. `COUNTRY` containing Nigeria: **102 / 94**, not a boundary clip. | **0 / 0** intersect. Nearest mapped barrier and reservoir are Obudu, `GDW_ID=6612`, dam year 1996. Small unrecorded impoundments remain possible. |
| GLWD v2 | Global 15 arc-second source. Native centres inside ADM0: **4,333,313**; 3,246,041 dryland, 1,085,638 with 30 wetland codes, 1,634 no data. Code 33: 277,309 centres. | Complete grid coverage. Six main codes including dryland. Coarse, static composite representing approximately 1984–2020. |
| WorldCover v200 | Partial: **1 of 17** intersecting 3° tiles. | `N06E006` spans 6–9°E and 6–9°N, including all of OBU. Eight classes on the grid. 2021 Sentinel-1/2 land-cover context only. |

The [national coverage table](../../outputs/tables/PILOT-OBU-2018-TASK38/national_coverage_matrix.csv) and [OBU vector summary](../../outputs/tables/PILOT-OBU-2018-TASK38/obu_independent_context_summary.csv) keep inventory coverage separate from feature presence. GLWD counts are native cell counts inside ADM0, not the surrounding rectangle, equal-area estimates or a national prediction.

### Distance and alignment checks

- Candidate positions use frozen 20 m pixel centres. Nearest joins use vector geometry, including features just outside the AOI; ties are ordered by source ID. Source reads include a 0.3° reach buffer, 0.25° basin buffer and 2° GDW buffer. The river-distance raster uses nearest vector distance from every centre. Its companion mask marks all cells touched by a line. A line can pass through a cell without passing through its centre.
- **EPSG:6933 preserves area, not distance.** The reproducible screen uses distances on the frozen grid. Local UTM zone 32N (EPSG:32632) provides a distance sensitivity check. The nearest lake is **3,579.3 grid m / 3,493.4 UTM m** from the AOI boundary, the barrier **98,705.0 / 103,300.3 m**, and the reservoir **97,291.7 / 102,120.3 m**. Within 20 / 50 / 100 grid metres of a reach: **5 / 9 / 19** centres; using UTM: **5 / 8 / 16**. The three target-1 sites within 50 m remain the same. These are inspection radii, not channel-width or positional-accuracy estimates.
- GLWD main codes and majority-wetland codes use nearest-neighbour alignment; combined wetland percentage uses area averaging with source no-data masked. WorldCover uses the modal class. Alignment creates no new fine-scale wetland detail. The 20 m products are for overlay, not independent observations of 20 m wetland cover.

### The apparent rice-paddy conflict

The GLWD technical document distinguishes **the largest wetland component** (`main_class`) from **the percentage of the cell occupied by all wetlands combined** (`area_pct`). Code 33 is the main wetland component at **220,050** aligned cells (87.57% of grid positions). It does **not** imply 87.57% rice cover. The mean combined wetland percentage in those cells is 60.8%; **196,318** positions still have code 33 in the product restricted to cells with more than 50% total wetland. Other main codes: large river 24,755, seasonally flooded riverine forest 5,370, tropical/subtropical forested peatland 540, dryland 520, seasonally saturated riverine forest 40.

WorldCover reports 119,114 tree-cover, 58,348 grassland, **38,838 cropland (15.46%)**, **19,738 permanent-water (7.86%)**, **5,554 herbaceous-wetland (2.21%)**, 5,226 built-up, 4,013 shrubland and 444 bare/sparse positions. “Permanent water” is WorldCover's own 2021 legend text, not an inference about 2018. Of the 220,050 GLWD code-33 positions, 36,039 fall on WorldCover cropland, 114,065 on tree cover and 53,342 on grassland. Of **126** candidates with code 33, only **34** have WorldCover cropland. The [co-location table](../../outputs/tables/PILOT-OBU-2018-TASK38/obu_context_overlap.csv) shows the mismatch in date, scale and legend. It cannot decide which layer describes a site in 2018.

## 3. The 150 candidates

[Frozen Task 37 register](../datasets/task37_PILOT-OBU-2018-WET_reference_candidates.csv) → [enriched evidence table](../datasets/task38_PILOT-OBU-2018-WET_candidate_evidence_enriched.csv). The latter retains **150 rows in order and all 42 original fields** and appends **59 `t38_*` fields** (101 total). The original is 126,878 bytes, SHA-256 `fdbfab5b867e97c68401a7d4680519c3cbb6a79012bc1af279454fad387b17df`; the enriched file is 213,233 bytes, SHA-256 `e8965b9e60910335c8a4ec824875ebe97f705077b175bf386a91968b4374098e`.

`candidate_target_class` records a search stratum. The `t38_ind_*` flags refer to **external context relative to the OBU radar rule**; they do not certify source independence from one another, temporal coincidence or suitability as reference labels. The screening function accepts no optical, radar or WorldCover value. Sentinel columns are present for later analysis and withheld from the blind worksheet. `t38_glwd_area_pct` is the combined wetland fraction, not the fraction belonging to the named class. The flag columns, `t38_ind_target_support_components`, `t38_screening_outcome` and `t38_evidence_gap` document each decision.

| Target stratum | Sites | Non-rice context¹ | Target match | No match | Verified | Train / validation | Missing evidence at a site |
|---|---:|---:|---:|---:|---:|---:|---|
| 1 Rivers and streams | 25 | 9 | **5** | 20 | 0 | 0 / 0 | Confined banks, channel geometry and connections upstream/downstream |
| 2 Natural lakes and ponds | 25 | 5 | 0 | 25 | 0 | 0 / 0 | Natural closed basin with standing water; exclude engineering independently |
| 3 Reservoirs and artificial impoundments | 25 | 5 | 0 | 25 | 0 | 0 / 0 | Dam, weir, embankment or constructed-basin evidence controlling water |
| 4 Freshwater marshes | 25 | 5 | 0 | 25 | 0 | 0 / 0 | Herbaceous vegetation with shallow inundation or hydric soils |
| 5 Freshwater swamps and vegetated wetlands | 25 | 6 | 0 | 25 | 0 | 0 / 0 | Woody canopy over hydric soils with saturation or sub-canopy inundation |
| 6 Seasonally inundated floodplains | 25 | 4 | 0 | 25 | 0 | 0 / 0 | Floodplain landform, connection to drainage and a dated inundation sequence |
| **All** | **150** | **34** | **5** | **145** | **0** | **0 / 0** | **0 of 6 classes at minimum** |

¹ Any non-rice indicator includes a reach within 100 grid m, a relevant non-rice GLWD code, a LakeATLAS or GDW reservoir intersection, or a GDW barrier within 100 grid m. Including rice, all 150 have some static context; **116 have rice alone**. Counts overlap: GLWD large river **23**, seasonally flooded riverine forest **1**, rice **126**. The one forested site also counts in the 24 river/riverine sites. There are **0** GLWD standing-water or non-forested inland wetland hits, **0** LakeATLAS or GDW reservoir point intersections, and **0** GDW barriers within 100 m. See [all indicators by target](../../outputs/tables/PILOT-OBU-2018-TASK38/candidate_indicator_counts.csv).

**Screen rules.** T1 uses RiverATLAS ≤50 grid m **or** GLWD 4, 7 or 10–15. T2 checks an intersecting lake or GLWD 1/6 without reservoir flags. T3 checks a mapped reservoir, GLWD 3 or a GDW barrier ≤100 grid m. T4 and T5 use non-forested and forested inland wetland codes, respectively, as broad proxies; rice, coastal and saline codes cannot qualify them. T6 requires both a reach ≤100 grid m and GLWD 10–15. No rule establishes a verified ecosystem class. A negative screen cannot establish absence.

### What the five matches mean

| Candidate | Grid distance to reach (m) | GLWD code | Interpretation limit |
|---|---:|---:|---|
| `T37-B01-T1` | 6.310 | 12 | Near a line, but the coarse cell denotes seasonally flooded forest; open channel versus bank remains unresolved. |
| `T37-B10-T1` | 370.953 | 4 | Coarse river footprint only. Verify channel geometry and geolocation. |
| `T37-B12-T1` | 616.023 | 4 | Coarse footprint only. WorldCover shows tree cover; the radar rule fires in neither window. Neither comparison settles the label. |
| `T37-B13-T1` | 3.977 | 4 | Reach and river context coincide; no dated bank delineation at the sample centre. |
| `T37-B20-T1` | 14.887 | 4 | Reach and river context coincide; no dated bank delineation at the sample centre. |

The [candidate summary](../../outputs/tables/PILOT-OBU-2018-TASK38/candidate_evidence_summary.csv) also tabulates the separate observed-state fields: 17 both, 2 dry-only, 9 wet-only and 122 neither across the 150 sites. Six sites are near threshold. These counts do not constitute validation. The candidate frame was drawn sequentially within 25 terrain-stratified macro-blocks and is not a self-weighting area sample.

**Reference decision:** All rows retain `ecosystem_class=0` (withheld), `water_permanence=255`, `label_status=unlabelled`, `evidence_status=not_collected`, blank reference evidence, interpreter, date, confidence and uncertainty fields, `inclusion_decision=pending`, `partition=unassigned` and `t38_verified_label=0`. Static context is separate from the evidence required for admission. The provisional `planned_partition` (98 train / 45 validation / 7 buffer) has no status as a labelled split. The frozen register validator rejects the enriched candidates as reference records. No eligible rows exist to repartition. See the [verified-label ledger](../../outputs/tables/PILOT-OBU-2018-TASK38/verified_labels_summary.csv).

## 4. Observed-window water and sensitivity

The [Task 37 rule](../../pilot/classification/observed_water.py) compares the finite Sentinel-1 VV gamma-zero composite **strictly below −17.0 dB** independently for **2018-01-01–03-31** (3 looks) and **2018-07-01–10-31** (10 looks). Both composites are finite everywhere. The recomputed map has **0 pixel mismatches** with the [frozen diagnostic](../datasets/task37_PILOT-OBU-2018-WET_observed_window_water.json); its counts, ten-threshold sweep and near-threshold totals all agree.

| Code / observed state | Pixels | % grid | km² | Clear code / pixels | Near threshold | Near share of state |
|---|---:|---:|---:|---:|---:|---:|
| 3 Both windows | 14,479 | 5.76 | 5.7916 | 10 / 13,070 | 1,409 | 9.73% |
| 1 Dry only | 4,164 | 1.66 | 1.6656 | 11 / 1,926 | 2,238 | 53.75% |
| 2 Wet only | 7,324 | 2.91 | 2.9296 | 12 / 5,626 | 1,698 | 23.18% |
| 0 Neither | 225,308 | 89.67 | 90.1232 | 13 / 221,178 | 4,130 | 1.83% |
| 255 Insufficient | 0 | 0 | 0 | — | 0 | — |
| **Total** | **251,275** | **100** | **100.5100** | **241,800** | **9,475** | **3.77%** |

Dry signatures: **18,643 (7.42%)**. Wet signatures: **21,803 (8.68%)**. Wet minus dry: **+3,160 pixels**, **+16.95% relative to dry**, or **+1.26 percentage points of the grid**. The near-threshold diagnostic is an additional layer: no sites or pixels were removed from these counts.

1. Non-finite in either window → `255`, insufficient.
2. Otherwise, a VV value in **[−18, −16] dB**, endpoints included, in either window → `5`, near threshold. Dry: 8,826; wet: 771; overlap: 122; union: **9,475 (3.7900 km²)**. At ±2 dB the single-window counts are 18,873 dry and 2,101 wet.
3. All other cells have both signed margins outside ±1 dB. Negative margins indicate VV below threshold. Codes 10–13 are the four clear states above. “Clear” means separated from the threshold, not a confidence rating.

[Sensitivity sweep](../../outputs/tables/PILOT-OBU-2018-TASK38/observed_water_threshold_sensitivity.csv): the net count ranges from −4,795 at −22 dB to +7,689 at −19 dB, +6,197 at −18 dB, +3,160 at −17 dB, −1,858 at −16 dB and −18,646 at −14 dB. The operating point was neither fitted nor selected for these outcomes. The local dry `sarsen`/GLO-30 and wet openEO `gamma0-terrain`/`COPERNICUS_30` terrain-correction chains differ. Radar roughness, shadow and mixed pixels can affect signatures. The one wet optical date (2018-10-27, 57.97% scene cloud) provides only 22.22% joint-valid support and 0% in the north-west quadrant. Task 37's bounded index repair does not meet the G7 optical floor. Two observation windows cannot establish permanence, seasonal recurrence, hydroperiod or the cause of a difference.

## 5. Products and GIS guide

The [processing audit](../datasets/task38_PILOT-OBU-2018-TASK38_processing.json) records inputs, diagnostics, limitations and product digests. The [delivery inventory](../../outputs/tables/PILOT-OBU-2018-TASK38/task38_outputs_manifest.json) lists **40 files / 10,787,908 bytes** excluding itself. Its SHA-256 is `34f9168d64436986b3bc3d8037b38751ba7bf155ab1e22a0f01158f735c14bff`. This is a compact derived research package. All paths below are relative to the repository root.

### Maps

Four 16 × 10 inch sheets, each **4800 × 3000 PNG at 300 dpi** and a one-page PDF with vector text and linework. A–C use EPSG:6933 with WGS 84 graticules and horizontal scales corrected at 6.08°N. D uses WGS 84 with a horizontal scale at 9°N. The [map manifest](../../outputs/maps/PILOT-OBU-2018-TASK38/map_products_manifest.json) contains both file records per sheet.

| Under `outputs/maps/PILOT-OBU-2018-TASK38/` | PNG | PDF |
|---|---|---|
| `map_A_observed_window_water_and_support` | [Observation and ambiguity](../../outputs/maps/PILOT-OBU-2018-TASK38/map_A_observed_window_water_and_support.png) | [PDF](../../outputs/maps/PILOT-OBU-2018-TASK38/map_A_observed_window_water_and_support.pdf) |
| `map_B_independent_hydrography_and_wetland_context` | [Hydrography, GLWD and WorldCover](../../outputs/maps/PILOT-OBU-2018-TASK38/map_B_independent_hydrography_and_wetland_context.png) | [PDF](../../outputs/maps/PILOT-OBU-2018-TASK38/map_B_independent_hydrography_and_wetland_context.pdf) |
| `map_C_candidate_independent_context_screening` | [Candidate strata and review matches](../../outputs/maps/PILOT-OBU-2018-TASK38/map_C_candidate_independent_context_screening.png) | [PDF](../../outputs/maps/PILOT-OBU-2018-TASK38/map_C_candidate_independent_context_screening.pdf) |
| `map_D_national_context_and_source_coverage` | [Nigeria, states, tile coverage, OBU inset](../../outputs/maps/PILOT-OBU-2018-TASK38/map_D_national_context_and_source_coverage.png) | [PDF](../../outputs/maps/PILOT-OBU-2018-TASK38/map_D_national_context_and_source_coverage.pdf) |

### GeoTIFFs

All eight are tiled, DEFLATE-compressed and aligned to the frozen OBU grid. State/support `255` is an explicit insufficient-observation code, not a mask. Class tables and band descriptions are included with the products.

| Under `outputs/geotiffs/PILOT-OBU-2018-TASK38/` | Data and interpretation |
|---|---|
| [observed_water_state_20m.tif](../../outputs/geotiffs/PILOT-OBU-2018-TASK38/observed_water_state_20m.tif) | UInt8; 0 / 1 / 2 / 3 / 255 as in §4 |
| [observed_water_support_20m.tif](../../outputs/geotiffs/PILOT-OBU-2018-TASK38/observed_water_support_20m.tif) | UInt8; 5 / 10 / 11 / 12 / 13 / 255 as in §4 |
| [observed_water_margin_db_20m.tif](../../outputs/geotiffs/PILOT-OBU-2018-TASK38/observed_water_margin_db_20m.tif) | Float32; signed VV minus threshold in dB, band 1 dry / 2 wet; NaN no-data |
| [glwd_v2_main_class_20m.tif](../../outputs/geotiffs/PILOT-OBU-2018-TASK38/glwd_v2_main_class_20m.tif) | UInt8; source wetland main code; 0 dryland, 255 no-data |
| [glwd_v2_area_pct_20m.tif](../../outputs/geotiffs/PILOT-OBU-2018-TASK38/glwd_v2_area_pct_20m.tif) | Float32; all wetlands combined, 0–100%, NaN no-data |
| [riveratlas_distance_20m.tif](../../outputs/geotiffs/PILOT-OBU-2018-TASK38/riveratlas_distance_20m.tif) | Float32; centre to nearest vector reach in grid metres; NaN no-data |
| [riveratlas_reach_mask_20m.tif](../../outputs/geotiffs/PILOT-OBU-2018-TASK38/riveratlas_reach_mask_20m.tif) | UInt8; 1 line touches cell, 0 otherwise |
| [worldcover_2021_mode_20m.tif](../../outputs/geotiffs/PILOT-OBU-2018-TASK38/worldcover_2021_mode_20m.tif) | UInt8; modal WorldCover 2021 class; 0 no-data; comparison only |

### GeoPackage and tables

Open [PILOT-OBU-2018-TASK38_context.gpkg](../../outputs/geopackage/PILOT-OBU-2018-TASK38/PILOT-OBU-2018-TASK38_context.gpkg) at the extent of `aoi_boundary`. The entire package also includes full intersecting states and distant features. The **12 EPSG:6933 layers** are:

- `aoi_boundary` (1), `adm1_states_intersecting_aoi` (2 full state features with overlap areas), `basinatlas_lev12_obu` (5 clipped polygons), `riveratlas_obu` (28 clipped lines; full-source and clipped length fields differ).
- `lakeatlas_nearest_context`, `gdw_nearest_barrier`, `gdw_nearest_reservoir` (1 each, **outside** the AOI).
- `glwd_v2_obu_main_class` (6), `worldcover_2021_obu_mode` (8), `observed_water_state_polygons` (4), `observed_water_support_polygons` (5). Each feature groups the pixel footprints for one present code, including dryland/neither. All four layers rasterise back to the original grids with zero differing cells.
- `candidates_enriched_context_only` (150 points). The target field controls the Map C symbol, never an assigned ecosystem class.

The [tables directory](../../outputs/tables/PILOT-OBU-2018-TASK38/) contains **18 CSVs** plus the delivery inventory: source inventory, national coverage, ADM1 overlap, local vector summary, GLWD national and local counts, WorldCover local counts, GLWD–WorldCover co-locations, six observation and sensitivity tables, three screening/label tables and the blind worksheet. The enriched CSV is separately tracked in `docs/datasets/`.

## 6. National reuse

[National configuration](../../pilot/acquisition/task38_national_config.json) · [coverage matrix](../datasets/national_coverage_matrix.md) · [dataset catalogue](../datasets/dataset_availability_catalogue.md)

The national template proposes 100 km square EPSG:6933 tiles snapped to `(0, 0)`, 20 m cells, a 2 km initial halo and clipping to the tile core and ADM0. Expand the halo if nearest-feature searches reach its edge. Audit distance distortion locally. The configuration includes source versions, extent, URL, size, digest, acquisition status, alignment rules, example observation windows and missing-tile URLs. It does not execute a national classification or observed-water run.

Nigeria's ADM0 bounding rectangle spans 20 possible 3° tiles, but **17** have positive overlap with its geometry. `N03E000`, `N03E012` and `N12E000` do not. Only `N06E006` was acquired. To reproduce **land-cover context** nationally, the 16 missing tiles are:

| Latitude band | Missing tile IDs |
|---|---|
| 3–6°N | `N03E003`, `N03E006`, `N03E009` |
| 6–9°N | `N06E000`, `N06E003`, `N06E009`, `N06E012` |
| 9–12°N | `N09E000`, `N09E003`, `N09E006`, `N09E009`, `N09E012` |
| 12–15°N | `N12E003`, `N12E006`, `N12E009`, `N12E012` |

The land-cover tiles are not inputs to the VV rule. Applying a diagnostic elsewhere requires separate authorisation, paired region/year composites with comparable processing and support masks, a justified threshold and independent validation across hydrological settings. National vector availability does not establish local completeness or 2018–2025 annual coverage. Cross-boundary features need checking against unclipped source geometry at borders.

## 7. Reproduction and integrity

The source tool is [task38_sources.py](../../pilot/acquisition/task38_sources.py), processing is in [task38_core.py](../../pilot/processing/task38_core.py) and [task38_products.py](../../pilot/processing/task38_products.py), and the four sheets are rendered by [task38_maps.py](../../pilot/cartography/task38_maps.py). From the repository root, with the original local stacks, Task 37 products and public files available:

```powershell
# This workstation uses a separate mapping dependency directory.
$previousPythonPath = $env:PYTHONPATH
if (Test-Path "$env:TEMP\opencode\t38_pydeps") { $env:PYTHONPATH = "$env:TEMP\opencode\t38_pydeps" }
python -X utf8 -m pilot.acquisition.task38_sources --verify-only
python -X utf8 -m pilot.processing.task38_products --write
python -X utf8 -m unittest tests.test_task38 -v
# Run the project-wide check in the normal project interpreter.
$env:PYTHONPATH = $previousPythonPath
python -X utf8 -m unittest discover -s tests
```

`--verify-only` rechecks existing bytes and containers offline. The acquisition module without that flag is the separate public retrieval/resume command for a new data cache; it is unnecessary for the completed acquisition. `task38_products` without `--write` verifies local prerequisites only. The CLI requires the frozen pre-existing products, including original manifest bytes and line endings. An outputs-only checkout can inspect the maps, tables and GIS layers without downloading imagery. The tracked delivery inventory hashes the actual delivered bytes, not future regeneration timestamps in PDFs, JSON or the GeoPackage.

Runtime: Windows, Python 3.12.10; NumPy 2.5.5, SciPy 1.18.1, Rasterio 1.5.2, Shapely 2.2.0, pyproj 3.8.0, GeoPandas 1.2.1, pyogrio 0.13.0, pandas 3.1.2, Matplotlib 3.11.2. The mapping packages were exposed via a local `PYTHONPATH` for rendering and the targeted run. Neither that cache nor data, credentials or temporary files are part of the deliverables.

- All **15** Task 37 input pins matched, as did the added AOI, three audits and four Task 37 product pins. Including five watched inputs, **28/28** matched before/after, with zero missing or changed. The original three Task 37 rasters and candidate CSV remain intact.
- Dry [Task 22 manifest](../datasets/task22_PILOT-OBU-2018-DRY_stack.json): SHA-256 `7cff3847cc6011cee7746c3f60cda9e3590ac01ee0126e9b831216ae961fcca7`, **12/12** outputs, 21,793,904 bytes. Wet [Task 27/35 manifest](../datasets/task27_PILOT-OBU-2018-WET_openeo_stack.json): SHA-256 `ff285ff1abbb2f498adbbefe376ccda72e1910dea0c5c4bd3fa509ac55e159e4`, **38/38**, 38,182,108 bytes. Both matched before and after generation.
- Broader historical dry baseline: **143 checked, 142 matched**, zero missing, 678,848,152 bytes. Only `data/aggregate_ledger.json` differed from the old pre-wet baseline, as already recorded in Task 37.
- [Task 38 offline suite](../../tests/test_task38.py): **18/18 passed** with vector readers available. Checks include support boundaries, same-size source substitution, unlabelled and blind-review contracts, actual tile intersections, all delivery hashes, coordinate sampling, all 12 layers' CRS and geometry validity, GeoPackage SQLite integrity, four raster–vector round trips and map pairs. Visual review checked the graticules, legends, direction of north, scale bars, candidate overlays, inset and page margins. PDF inspection confirmed one 1152 × 720 pt page per sheet.
- Full repository discovery in the normal system Python 3.12 environment: **541 tests in 522.918 s, OK (534 passed, 7 skipped, 0 failures or errors)**. The optional GeoPandas/pyogrio round-trip test skipped in that environment passed in the 18-test targeted run with the mapping dependencies loaded.
- The **40/40** staged product blobs also matched the delivery inventory by byte count and SHA-256. Including the self-excluded inventory (8,876 bytes), the package occupies **10,796,784 bytes**. A staged-file and intended-report scan found no credentials, local absolute paths, scratch files or raw-data files. The scoped `.gitattributes` keeps the new text product hashes stable across Git checkouts.

## 8. Readiness and the shortest next step

[Task 36 decisions](task36_classification_readiness_reassessment.md) stand: **A** open-water detection and **B** observed-window occurrence are **conditionally ready** for descriptive analysis. **C** six-class ecosystem classification and **D** independent accuracy assessment are **not ready**. No classifier was fitted or run; no classification, prediction, independent accuracy statistic or hydroperiod label was produced.

1. Give an independent interpreter **only** the [blind worksheet](../../outputs/tables/PILOT-OBU-2018-TASK38/blind_review_worksheet.csv) and the [collection protocol](task25_reference_sample_collection_workflow.md). Use dated, appropriately licensed 2018 high-resolution imagery, records or geolocated field/photo evidence. Keep the five suggested sites and ordinal targets out of the blind hand-off. Preserve source terms and redistribution permission, capture/record date, source locator, named human interpreter, interpretation date, confidence, uncertainty and an explicit include/exclude reason. Leave unresolved sites withheld.
2. Reconcile via `t38_review_id` only after interpretation. Validate a separate reference register with `validate_register_rows`. Recompute the frozen 20-pixel spatial blocks, 30% validation, seed `20180331` and one-block buffer **only on included labelled rows**. The six-class minimum is 30 train + 15 held-out validation per class: **270 usable records before buffers**, at least **120 more sites even if all 150 candidates eventually qualify**. Expand the spatially balanced frame for underrepresented classes; restrict claims where a class is absent or unresolvable.
3. Resolve remaining feature and acquisition gaps on training blocks, including origin, structure, canopy, hydroperiod and optical support. Freeze an adequate seasonal feature frame and obtain separate approval before fitting. Keep spatially held-out records for independent assessment only. Acquiring more WorldCover tiles alone cannot fix the missing reference evidence.
