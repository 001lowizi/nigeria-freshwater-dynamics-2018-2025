# Literature Matrix and Publication Verification

**Scope:** 22 records (5 mandated and 17 supporting) for the all-Nigeria inland
freshwater study. The [CSV matrix](literature_matrix.csv) holds the structured
extractions. Publication dates and issue assignments were checked for the five
mandated papers on 2026-12-09; the CSV leaves the date-verification columns blank
for supporting papers.

## Mandated publication records

“Publication year” below refers to the first-online year. Study citations use the
issue year once assigned. The DOI suffix and a DOI deposit timestamp do not, by
themselves, establish a publisher's first-online date.

| ID | Study and DOI | Publication year | First online | Journal issue of record | Source for the bibliographic check |
|---|---|---|---|---|---|
| M1 | Garba et al., [10.1007/s11273-023-09919-2](https://doi.org/10.1007/s11273-023-09919-2) | 2023 | 31 Mar 2023 | **2023**, *Wetlands Ecology and Management* 31(3), 329–345; June issue | [Springer article](https://link.springer.com/article/10.1007/s11273-023-09919-2) and [Crossref](https://api.crossref.org/works/10.1007/s11273-023-09919-2) |
| M2 | Akinyemi & Ifejika Speranza, [10.1080/10095020.2024.2362759](https://doi.org/10.1080/10095020.2024.2362759) | 2024 | 21 Jun 2024 | **2025**, *Geo-spatial Information Science* 28(3), 945–965; 4 May per Crossref | [Taylor & Francis deposit in Crossref](https://api.crossref.org/works/10.1080/10095020.2024.2362759) and [DOAJ record](https://doaj.org/api/articles/a86e22684bdd41f78e58bac931abea0e) |
| M3 | Sogno et al., [10.1080/01431161.2024.2412802](https://doi.org/10.1080/01431161.2024.2412802) | 2024 | 18 Oct 2024 | **2024**, *International Journal of Remote Sensing* 45(24), 9538–9568; 16 Dec per Crossref | [Crossref](https://api.crossref.org/works/10.1080/01431161.2024.2412802) (final issue pagination) and [DLR repository](https://elib.dlr.de/207572/) (publication date) |
| M4 | Li et al., [10.1038/s41467-026-70480-6](https://doi.org/10.1038/s41467-026-70480-6) | 2026 | 6 Mar 2026 | **2026**, *Nature Communications* 17, article 3600 (issue 1 in Crossref) | [Nature Communications article](https://www.nature.com/articles/s41467-026-70480-6) and [Crossref](https://api.crossref.org/works/10.1038/s41467-026-70480-6) |
| M5 | Akinpelu et al., [10.1016/j.ecohyd.2024.01.006](https://doi.org/10.1016/j.ecohyd.2024.01.006) | 2024 (indexed) | Feb 2024; exact day **unverified** | **2025**, *Ecohydrology & Hydrobiology* 25(1), 90–105; January issue | [Elsevier deposit in Crossref](https://api.crossref.org/works/10.1016/j.ecohyd.2024.01.006) (issue, no `published-online` field), [OpenAlex](https://api.openalex.org/works/https://doi.org/10.1016/j.ecohyd.2024.01.006) and [Unpaywall](https://api.unpaywall.org/v2/10.1016/j.ecohyd.2024.01.006?email=research.readiness%40example.org) (2 Feb), [Semantic Scholar record](https://api.semanticscholar.org/graph/v1/paper/58f0dcf7541234b0dfd1fefc5d7e86aafde8cfa9?fields=publicationDate,journal) (1 Feb). |

M2 and M5 are cited as 2025 in the matrix because their final issues are dated 2025.
For M5, Crossref's 2 February 2024 registration date is a separate event. The
publisher article could not be accessed, so the exact first-online day is left
open rather than inferred from that timestamp or the DOI.

## Access and evidence quality

**Retrieved** records what was examined for this review. **Not retrieved** means
the review has no full text for that record; an abstract was sufficient for some
entries and access was not necessarily tested. Unreported details are marked as
unknown. Only verified content supports the [gap assessment](gap_assessment.md).

| ID | Abstract | Full text | Source or access note |
|---|---|---|---|
| M1 | Retrieved | Retrieved | Publisher abstract and full HTML |
| M2 | Retrieved | Not retrieved | DOAJ abstract; publisher full-text route returned HTTP 403 |
| M3 | Retrieved | Not retrieved | DLR abstract and link to a published PDF; full text not reviewed |
| M4 | Retrieved | Retrieved | Publisher abstract and full HTML |
| M5 | **Not retrieved** | **Not retrieved** | Bibliographic record only; ScienceDirect returned HTTP 400. No findings used. |
| S1 | Retrieved | Not retrieved | OpenAlex abstract |
| S2 | Retrieved | Not retrieved | OpenAlex abstract |
| S3 | Retrieved | Retrieved | MDPI publisher HTML |
| S4 | Retrieved | Not retrieved | [OpenAIRE abstract](https://api.openaire.eu/search/publications?doi=10.1016%2Fj.rse.2016.02.034&format=json); ScienceDirect returned HTTP 400 |
| S5 | Retrieved | Not retrieved | [OpenAIRE abstract](https://api.openaire.eu/search/publications?doi=10.1016%2Fs0034-4257%2899%2900090-5&format=json); ScienceDirect returned HTTP 400 |
| S6 | Retrieved | Retrieved | MDPI publisher HTML |
| S7 | Retrieved | Not retrieved | Springer publisher abstract; subscription preview |
| S8 | Retrieved | Not retrieved | OpenAlex abstract |
| S9 | Retrieved | Not retrieved | Semantic Scholar abstract |
| S10 | Retrieved | Retrieved | MDPI publisher HTML |
| S11 | Retrieved | Retrieved | Copernicus publisher HTML |
| S12 | Retrieved | Not retrieved | Semantic Scholar abstract |
| S13 | Retrieved | Not retrieved | OpenAlex abstract |
| S14 | Retrieved | Retrieved | Scientific Reports publisher HTML |
| S15 | Retrieved | Retrieved | Scientific Reports publisher HTML |
| S16 | Retrieved | Not retrieved | OpenAlex abstract |
| S17 | Retrieved | Not retrieved | Springer publisher abstract; subscription preview |

## Mandated study extracts

### M1 — Garba et al. (2023), Wetland mapping at 10 m resolution reveals fragmentation in southern Nigeria

- **Objective and coverage:** Describe wetland types, extent and patch configuration
  over 147,094 km² of southern Nigeria, including coastal classes.
- **Period, data and approach:** 2018 only; 10 m output grid. Seasonal Sentinel-1/
  Sentinel-2 composites, Random Forest and connected-patch metrics.
- **Validation:** 900 training and 600 held-out points; 88% wetland/non-wetland mapping
  accuracy. The reported 460 km² uncertainty comes from comparing classifications
  built using different training subsets.
- **Findings and limits:** Reported 29,924 km² of southern wetlands, with about 20% of
  patches below 1 km² and small patches clustering near urban areas. The authors
  describe higher uncertainty for small patches and note that their area-disagreement
  estimate does not cover systematic uncertainty from the choice of classes.
- **Relevance:** Regional Sentinel and fragmentation precedent. Coverage, class scope
  and uncertainty estimates apply to that map, not to national interannual change.

### M2 — Akinyemi & Ifejika Speranza (2025), Land transformation across agroecological zones in Nigeria

- **Objective and coverage:** Assess transitions among seven land-cover classes across
  seven Nigerian agroecological zones.
- **Period, data and approach:** 30 m Landsat-derived cover over 2000–2022; change
  intensity assessed over 2000–2013 and 2013–2022. Wetland and waterbody are distinct
  classes in their classification.
- **Validation:** Not stated in the retrieved abstract.
- **Findings and limits:** The abstract reports wetland cover decreasing from 7% to
  3.7% and cropland increasing from 22% to 37%. The two intervals do not establish the
  availability of a comparable annual map series, and the study ends in 2022.
- **Relevance:** National precedent for stratification and land-cover context.

### M3 — Sogno et al. (2024), Surface water dynamics of Africa

- **Objective and coverage:** Assess continental surface-water trends and identify
  candidate drivers for selected major lakes and reservoirs.
- **Period, data and approach:** Daily Global WaterPack and environmental time series
  for 2003–2020; spatial grid size not specified in the retrieved abstract. The study
  used trend analysis and PCMCI causal discovery for its defined system.
- **Validation:** The abstract cites regional studies as corroboration; the independent
  validation design was not verified.
- **Findings and limits:** The authors report declines in surface-water area in over
  42% of African countries and over 34% of ecoregions. Their
  driver analysis concerns selected water bodies and is conditional on its model and
  covariates. It cannot establish national Nigerian pressure effects for 2018–2025.
- **Relevance:** Helps frame covariates and scales for the project's association analysis.

### M4 — Li et al. (2026), African inland wetland area on the rise during the 21st century

- **Objective and coverage:** Map African inland and coastal wetlands, assess historical
  change and explore future scenarios.
- **Period, data and approach:** Nine 30 m mapped periods within 1984–2021 using Landsat
  and roughly 270,000 interpreted points. Random Forest mapping, historical time-series
  comparison and TOPMODEL projections to 2100 with 14 CMIP6 models.
- **Validation:** A 70/30 split of interpreted points for training and validation; reported
  confusion matrices and comparisons with other products.
- **Findings and limits:** Reported +0.50% net inland and −9.64% net coastal wetland
  change for the historical period. The authors note cloud/image gaps and greater
  uncertainty before 2000; projections and historical associations are separate evidence.
- **Relevance:** Context for class definitions and inland/coastal contrasts. The period
  and geography do not determine the sign of Nigerian change in 2018–2025.

### M5 — Akinpelu et al. (2025), Comparative investigation of riparian land use and macroinvertebrates

- **Objective and coverage:** The title places the topic in Nigerian streams. Specific
  objectives or sampling sites are unverified.
- **Period, resolution, data, approach, validation and findings:** Unverified; neither
  abstract nor full text was retrieved.
- **Relevance:** Bibliographic lead only. No characterisation of ecological response
  or validation design is included in the gap assessment.

## Supporting study extracts

| ID and study | Coverage, data and approach | Supported result and relevance |
|---|---|---|
| S1 · [Slagter et al.](https://doi.org/10.1016/j.jag.2019.102009) | St. Lucia, South Africa; dense S1/S2 time series and Random Forest for delineation, vegetation and water dynamics. | Fusion improved case-study performance; C-band VV/VH had limited detection in densely vegetated areas. A class-specific pilot is needed. |
| S2 · [Peng et al.](https://doi.org/10.1016/j.ecolind.2023.110113) | Northern, Central and Southern Asia; 10 m wetland mapping from S1/S2 with broad-to-detailed classification. | Reported 90.0% overall accuracy (±0.5%) and lower performance for some classes. Method precedent only. |
| S3 · [Venter et al.](https://doi.org/10.3390/rs14164101) | Three 10 m land-cover products for 2020; global and European reference samples. | Rankings and class errors differed by reference set. Supports independent reference sampling and error-adjusted area estimation. |
| S4 · [Tulbure et al.](https://doi.org/10.1016/j.rse.2016.02.034) | Murray–Darling Basin, 1986–2011; seasonal Landsat water mapping and a 500-pixel stratified probability sample across time. | Water accuracy varied by Landsat sensor and was lower in wet years. Supports tracking seasonal observation and validation support. |
| S5 · [Stehman](https://doi.org/10.1016/s0034-4257%2899%2900090-5) | Methodological paper on design-based inference in map accuracy assessment. | Discusses the target population, probability sampling, variability and spatial correlation; use the full text before citing specific estimators. |
| S6 · [Dong et al.](https://doi.org/10.3390/rs14040865) | 2017 Beijing data; compared spatial sampling designs with an existing map as reference. | Stratification improved accuracy-estimation precision in this case. Reference-map design does not establish ground truth for Nigeria. |
| S7 · [Hargis et al.](https://doi.org/10.1023/A:1007965018633) | Experimental landscape series; tested sensitivity of six metrics to simulated fragmentation. | Many metrics were correlated, and attainable values depended on patch size/shape. Compare patch trends at fixed grain. |
| S8 · [Wang et al.](https://doi.org/10.1111/2041-210x.12198) | Tested 64 class metrics against aggregation and abundance using simulated and real landscapes. | Many metrics co-varied with abundance; nine met the authors' criteria. Separate area and configuration. |
| S9 · [Shen et al.](https://doi.org/10.1016/j.jhydrol.2020.125284) | Quasi-global, 1981–2016; monthly CHIRP/CHIRPS comparison against GPCC. | Improvement with gauge adjustment varied by region and period; national and daily accuracy needs separate evidence. |
| S10 · [Bhaga et al.](https://doi.org/10.3390/rs12244184) | Review of drought and surface-water monitoring in sub-Saharan Africa. | Reviews indices and sensor options and documents data gaps; informs candidate indicator selection. |
| S11 · [Lehner et al.](https://doi.org/10.5194/essd-17-2277-2025) | GLWD v2; global fractional coverage at 15 arc seconds, synthesising approximately 1984–2020. | Useful typology and context. The map is static despite containing seasonality classes. |
| S12 · [Du et al.](https://doi.org/10.1016/j.rse.2018.04.054) | Global passive microwave retrievals at 36 km; empirical 30 m downscaling in three North American regions. | Reported lower water detectability under dense vegetation. Does not establish the performance of Sentinel-1 SAR. |
| S13 · [Borisade et al.](https://doi.org/10.1016/j.tfp.2021.100099) | Landsat riparian mapping in Osun State, 1986–2016. | Reported a regional decline in mapped riparian forest; informs candidate pressure indicators. |
| S14 · [Okeke et al.](https://doi.org/10.1038/s41598-022-15008-w) | Nkisi River watershed; 2003–2019 Landsat dates and 2017–2020 field monitoring. | Measured bank erosion provides local geomorphic context. This does not measure national biotic outcomes. |
| S15 · [Onuegbu & Egbu](https://doi.org/10.1038/s41598-024-59056-w) | Abakaliki LGA; Landsat comparisons for 2000 and 2022. | Reported local changes in vegetation, built-up and bare land and reported map accuracy per date. |
| S16 · [Koko et al.](https://doi.org/10.1080/19475705.2021.1887940) | Lagos; land-cover comparisons at 10-year intervals, 1990–2020. | Mapped urban expansion alongside reduced vegetation and water area; association at city scale. |
| S17 · [Chaaban et al.](https://doi.org/10.1007/s41651-022-00126-w) | Tartous, Syria; ESA WorldCover and Esri 10 m maps for 2020 with two sampling designs. | Map ranking varied by sampling design; results apply to the tested area and reference. |
